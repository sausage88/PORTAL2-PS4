#!/usr/bin/env python3
"""Installer for Portal 2 for PS4.

Runs on the player's PC or Mac, Python 3.8+, standard library only:
  1. gets Valve's SteamCMD (official Steam command-line client) if it is not there yet;
  2. runs SteamCMD to download the player's own Portal 2 (Linux).
     The player types the Steam password and Steam Guard code into SteamCMD itself; this script never sees them;
  3. checks the files (whole VPKs, gameinfo, DLC folders);
  4. uploads the game folders to /data/portal2 on the PS4 over GoldHEN's FTP, skipping files already there.

  python3 portal2_install.py
  python3 portal2_install.py --ps4 192.168.1.50 --steam-user NAME
"""
import argparse, ftplib, ipaddress, json, os, platform, re, socket, ssl, struct, subprocess, sys, tarfile, time
import urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

STEAMCMD_URL = {
    'Windows': 'https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip',
    'Darwin': 'https://steamcdn-a.akamaihd.net/client/installer/steamcmd_osx.tar.gz',
    'Linux': 'https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz',
}

APP_ID = 620
TITLE = 'Portal 2 for PS4'
REMOTE_ROOT = '/data/portal2'
FTP_PORT = 2121
# Content the console needs. Valve's own bin/ is 32-bit and is not used: the PKG supplies the port's libraries.
CONTENT_DIRS = ('portal2', 'platform', 'portal2_dlc1', 'portal2_dlc2', 'update')
SKIP_PORTAL2_DIRS = {'bin', 'SAVE', 'save'}
SKIP_PORTAL2_FILES = {'console.log'}


def say(*a):
    print(*a, flush=True)


def ask(prompt, default=None):
    s = input('%s%s: ' % (prompt, ' [%s]' % default if default else '')).strip()
    return s or default


# ---------------------------------------------------------------- SteamCMD

def https_context():
    """Trust store for HTTPS.

    python.org's Mac Python and a frozen build (PyInstaller) ship no CA bundle, so OpenSSL
    rejects Valve's certificate ("unable to get local issuer certificate"). The OS keeps the
    roots. An SSL_CERT_FILE that points at a missing file (a frozen app often sets one) is ignored.
    """
    paths = []
    env = os.environ.get('SSL_CERT_FILE')
    if env and os.path.isfile(env):
        paths.append(env)
    if sys.platform == 'darwin':
        paths.append('/etc/ssl/cert.pem')
    elif sys.platform != 'win32':
        paths += ['/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt',
                  '/etc/ssl/cert.pem']
    for path in paths:
        try:
            return ssl.create_default_context(cafile=path)
        except (ssl.SSLError, OSError):
            continue
    return ssl.create_default_context()


def download(url, dest):
    with urllib.request.urlopen(url, context=https_context(), timeout=60) as r, open(dest, 'wb') as out:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)


def need_rosetta():
    """SteamCMD for Mac is an Intel program: on Apple Silicon it runs through Rosetta."""
    if platform.system() != 'Darwin' or platform.machine() != 'arm64':
        return False
    try:
        return subprocess.call(['/usr/bin/arch', '-x86_64', '/usr/bin/true'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0
    except OSError:
        return True


def steamcmd_path(work):
    if need_rosetta():
        sys.exit('SteamCMD needs Rosetta on this Mac. Open Terminal and run:\n'
                 '  softwareupdate --install-rosetta --agree-to-license\n'
                 'then start the installer again.')
    d = os.path.join(work, 'steamcmd')
    exe = os.path.join(d, 'steamcmd.exe' if platform.system() == 'Windows' else 'steamcmd.sh')
    if os.path.exists(exe):
        return exe
    url = STEAMCMD_URL.get(platform.system())
    if not url:
        sys.exit('This system is not supported by SteamCMD: %s' % platform.system())
    os.makedirs(d, exist_ok=True)
    say('Downloading SteamCMD from Valve: %s' % url)
    arc = os.path.join(d, os.path.basename(url))
    try:
        download(url, arc)
    except OSError as e:
        if os.path.exists(arc):
            os.remove(arc)
        sys.exit('Could not download SteamCMD from Valve: %s' % e)
    if arc.endswith('.zip'):
        with zipfile.ZipFile(arc) as z:
            z.extractall(d)
    else:
        with tarfile.open(arc) as t:
            t.extractall(d)
    os.remove(arc)
    if not exe.endswith('.exe'):
        os.chmod(exe, 0o755)
    # The first start updates SteamCMD itself; on macOS the restart after that update can crash (heap corruption in
    # Valve's client), the next start is fine. Do it here, before the player types a password.
    say('Updating SteamCMD (first start)...')
    for _ in range(3):
        if subprocess.call([exe, '+quit'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
            break
    return exe


def steamcmd_crashed(rc):
    return rc < 0 or rc in (134, 139)  # killed by a signal (via steamcmd.sh: 128 + SIGABRT / SIGSEGV)


def steamcmd_download(exe, user, dest):
    args = [exe, '+@sSteamCmdForcePlatformType', 'linux', '+force_install_dir', os.path.abspath(dest),
            '+login', user, '+app_update', str(APP_ID), 'validate', '+quit']
    say('\n=== Portal 2: SteamCMD (linux) ===')
    say('If SteamCMD asks for your password or Steam Guard code, type it there.')
    rc = subprocess.call(args)
    for _ in range(2):
        if not steamcmd_crashed(rc):
            break
        say('SteamCMD crashed (code %d); starting it again.' % rc)
        rc = subprocess.call(args)
    return rc == 0 and os.path.isdir(os.path.join(dest, 'portal2')) and os.path.isdir(os.path.join(dest, 'platform'))


# ---------------------------------------------------------------- checks

def vpk_check(folder, stem):
    """folder holds stem_dir.vpk and stem_NNN.vpk. -> problem string or None."""
    path = os.path.join(folder, stem + '_dir.vpk')
    if not os.path.exists(path):
        return 'missing %s/%s_dir.vpk' % (os.path.basename(folder), stem)
    with open(path, 'rb') as f:
        b = f.read()
    if len(b) < 12:
        return '%s_dir.vpk is damaged' % stem
    sig, ver, tree = struct.unpack_from('<III', b)
    start = 28 if ver == 2 else 12
    if sig != 0x55AA1234 or start + tree > len(b):
        return '%s_dir.vpk is damaged' % stem
    end_tree = start + tree
    p = start
    ends = {}

    def s():
        nonlocal p
        z = b.index(b'\0', p, end_tree) if b'\0' in b[p:end_tree] else end_tree
        r = b[p:z].decode('utf-8', 'replace')
        p = z + 1
        return r
    while p < end_tree:
        ext = s()
        if not ext:
            break
        while p < end_tree:
            d = s()
            if not d:
                break
            while p + 18 <= end_tree:
                name = s()
                if not name or p + 18 > end_tree:
                    break
                pre, arc, off, ln = struct.unpack_from('<HHII', b, p + 4)
                p += 18 + pre
                if arc != 0x7FFF and ln:
                    ends[arc] = max(ends.get(arc, 0), off + ln)
    for arc, e in sorted(ends.items()):
        a = os.path.join(folder, '%s_%03d.vpk' % (stem, arc))
        if not os.path.exists(a):
            return 'missing %s/%s_%03d.vpk' % (os.path.basename(folder), stem, arc)
        if os.path.getsize(a) < e:
            return '%s/%s_%03d.vpk is short (download incomplete?)' % (os.path.basename(folder), stem, arc)
    return None


def check(root):
    """root: SteamCMD install dir, laid out as Portal 2. -> list of problems."""
    bad = []
    gameinfo = os.path.join(root, 'portal2', 'gameinfo.txt')
    if not os.path.isfile(gameinfo):
        bad.append('missing portal2/gameinfo.txt')
    if not os.path.isdir(os.path.join(root, 'platform')):
        bad.append('missing platform')
    for folder, stem in (('portal2', 'pak01'), ('portal2_dlc1', 'pak01'), ('portal2_dlc2', 'pak01')):
        path = os.path.join(root, folder)
        if not os.path.isdir(path):
            bad.append('missing %s' % folder)
            continue
        why = vpk_check(path, stem)
        if why:
            bad.append(why)
    update = os.path.join(root, 'update')
    if os.path.isdir(update) and os.path.isfile(os.path.join(update, 'pak01_dir.vpk')):
        why = vpk_check(update, 'pak01')
        if why:
            bad.append(why)
    return bad


def language_dirs(root):
    """portal2_russian, portal2_dlc1_french, ... that actually contain files."""
    names = []
    try:
        entries = os.listdir(root)
    except OSError:
        return names
    for name in sorted(entries):
        if not (name.startswith('portal2_') and os.path.isdir(os.path.join(root, name))):
            continue
        if name in CONTENT_DIRS:
            continue
        path = os.path.join(root, name)
        has_file = False
        for _, _, files in os.walk(path):
            if files:
                has_file = True
                break
        if has_file:
            names.append(name)
    return names


def skip_portal2(rel):
    parts = rel.replace('\\', '/').split('/')
    if parts[0] in SKIP_PORTAL2_DIRS:
        return True
    if parts[-1] in SKIP_PORTAL2_FILES:
        return True
    if parts[-1].endswith('.so') or parts[-1].endswith('.dll'):
        return True
    return False


# ---------------------------------------------------------------- finding the PS4

def local_networks():
    """The /24 networks of this computer's private IPv4 addresses (from ipconfig / ifconfig: a VPN may own the
    default route, so the address of the route to the internet is not enough)."""
    cmd = ['ipconfig'] if platform.system() == 'Windows' else ['ifconfig']
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ''
    nets = []
    for a in re.findall(r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])', out):
        try:
            ip = ipaddress.IPv4Address(a)
        except ValueError:
            continue
        if ip in ipaddress.IPv4Network('198.18.0.0/15'):
            continue  # benchmark range VPN clients use for their tunnel, not a home network
        if ip.is_private and not ip.is_loopback and not ip.is_link_local and str(ip).split('.')[-1] not in ('0', '255'):
            n = ipaddress.IPv4Network(str(ip) + '/24', strict=False)
            if n not in nets:
                nets.append(n)
    return nets


def ftp_banner(host, timeout=0.5):
    try:
        with socket.create_connection((host, FTP_PORT), timeout=timeout) as s:
            s.settimeout(1.5)
            return s.recv(200).decode('ascii', 'replace').strip()
    except OSError:
        return None


def find_ps4():
    """-> [(ip, banner)] of the FTP servers on port FTP_PORT in the local networks, GoldHEN's first."""
    hosts = [str(h) for n in local_networks() for h in n.hosts()]
    if not hosts:
        return []
    say('Looking for the PS4 on your network (%d addresses)...' % len(hosts))
    with ThreadPoolExecutor(max_workers=128) as pool:
        banners = list(pool.map(ftp_banner, hosts))
    found = [(h, b) for h, b in zip(hosts, banners) if b and b.startswith('220')]
    found.sort(key=lambda f: 'goldhen' not in f[1].lower())
    return found


def pick_ps4(saved):
    if saved and ftp_banner(saved, 2):
        say('PS4: %s (from the last run)' % saved)
        return saved
    found = find_ps4()
    if len(found) == 1:
        say('PS4 found: %s (%s)' % found[0])
        return found[0][0]
    if len(found) > 1:
        for i, (h, b) in enumerate(found, 1):
            say('  %d. %s  %s' % (i, h, b))
        while True:
            c = ask('Which one is the PS4? Number or IP address', '1')
            if c.isdigit() and 1 <= int(c) <= len(found):
                return found[int(c) - 1][0]
            if re.match(r'^\d{1,3}(\.\d{1,3}){3}$', c):
                return c
    say('No PS4 found. On the PS4 turn on the GoldHEN FTP server (GoldHEN menu > Server Settings > FTP),\n'
        'and check that the PC and the PS4 are on the same network.')
    return ask('PS4 IP address (PS4: Settings > Network > View Connection Status), or Enter to search again') or \
        pick_ps4(None)


# ---------------------------------------------------------------- settings of the last run (no passwords)

def load_settings(work):
    try:
        with open(os.path.join(work, 'settings.json')) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(work, d):
    try:
        os.makedirs(work, exist_ok=True)
        with open(os.path.join(work, 'settings.json'), 'w') as f:
            json.dump(d, f, indent=1)
    except OSError:
        pass


def ftp_connect(host):
    f = ftplib.FTP()
    f.connect(host, FTP_PORT, timeout=30)
    f.login()  # GoldHEN takes any user
    f.set_pasv(True)
    return f


def ftp_size(f, path):
    try:
        f.voidcmd('TYPE I')
        r = f.size(path)
        return r if r is not None else -1
    except ftplib.all_errors:
        return -1


def ftp_mkdirs(f, path, made):
    parts = path.strip('/').split('/')
    cur = ''
    for p in parts:
        cur += '/' + p
        if cur in made:
            continue
        try:
            f.mkd(cur)
        except ftplib.error_perm:
            pass  # already there
        made.add(cur)


def upload(host, uploads):
    """uploads: list of (local folder, remote folder, skip_fn or None)."""
    files = []
    for local, remote, skip in uploads:
        for d, _, names in os.walk(local):
            for n in names:
                lp = os.path.join(d, n)
                rel = os.path.relpath(lp, local).replace(os.sep, '/')
                if skip and skip(rel):
                    continue
                files.append((lp, remote + '/' + rel, os.path.getsize(lp)))
    total = sum(s for _, _, s in files)
    say('\nUploading %d files, %.1f GB, to %s:%d%s' % (len(files), total / 1e9, host, FTP_PORT, REMOTE_ROOT))
    f = ftp_connect(host)
    made = set()
    done = sent = skipped = 0
    t0 = time.time()
    for i, (lp, rp, size) in enumerate(files):
        for attempt in range(3):
            try:
                if ftp_size(f, rp) == size:
                    skipped += 1
                    break
                ftp_mkdirs(f, rp.rsplit('/', 1)[0], made)
                with open(lp, 'rb') as fh:
                    f.storbinary('STOR ' + rp, fh, blocksize=1 << 20)
                sent += size
                break
            except (ftplib.all_errors + (OSError,)) as e:
                if attempt == 2:
                    sys.exit('\nUpload of %s failed: %s\nRun the installer again: it continues where it stopped.' % (rp, e))
                time.sleep(2)
                try:
                    f.close()
                except Exception:
                    pass
                f = ftp_connect(host)
        done += size
        rate = sent / max(1e-3, time.time() - t0)
        sys.stdout.write('\r  %5.1f%%  %d/%d files  %.1f MB/s   ' % (100.0 * done / max(1, total), i + 1, len(files),
                                                                 rate / 1e6))
        sys.stdout.flush()
    f.quit()
    say('\nUpload finished (%d files already on the console were skipped).' % skipped)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ps4', help='PS4 IP address (GoldHEN FTP on port %d)' % FTP_PORT)
    ap.add_argument('--steam-user', help='Steam login name (the password is typed into SteamCMD)')
    ap.add_argument('--work', default=os.path.join(os.path.expanduser('~'), 'Portal2PS4'),
                    help='where SteamCMD and the downloads go (default: %(default)s)')
    ap.add_argument('--check-only', metavar='DIR', help='only check a SteamCMD Portal 2 folder')
    ap.add_argument('--no-upload', action='store_true', help='download and check, do not upload')
    a = ap.parse_args()

    if a.check_only:
        bad = check(a.check_only)
        say('\n'.join(bad) if bad else 'OK')
        return 1 if bad else 0

    say('Portal 2 for PS4: installer\n')
    last = load_settings(a.work)
    host = a.ps4 or (None if a.no_upload else pick_ps4(last.get('ps4')))
    user = a.steam_user or ask('Steam login name', last.get('steam_user'))
    if not user:
        sys.exit('A Steam login name is needed.')

    if host:
        try:
            ftp_connect(host).quit()
        except ftplib.all_errors + (OSError,) as e:
            sys.exit('Cannot reach the PS4 over FTP (%s). Turn on the GoldHEN FTP server and check the IP.' % e)
    save_settings(a.work, {'ps4': host or last.get('ps4'), 'steam_user': user})

    os.makedirs(a.work, exist_ok=True)
    exe = steamcmd_path(a.work)
    dest = os.path.join(a.work, 'steam_portal2')
    if not steamcmd_download(exe, user, dest):
        sys.exit('\nPortal 2 was not downloaded.\n'
                 '  If SteamCMD said "No subscription": this Steam account does not own Portal 2. Buy it on Steam,\n'
                 '  or log in with the account that owns it.\n'
                 '  Otherwise (network, disk space, Steam Guard): run the installer again, it continues.')

    bad = check(dest)
    if bad:
        sys.exit('The downloaded files are not right:\n  ' + '\n  '.join(bad))
    say('\nFiles checked: OK.')

    uploads = []
    for name in CONTENT_DIRS:
        local = os.path.join(dest, name)
        if os.path.isdir(local):
            skip = skip_portal2 if name == 'portal2' else None
            uploads.append((local, REMOTE_ROOT + '/' + name, skip))
    for name in language_dirs(dest):
        uploads.append((os.path.join(dest, name), REMOTE_ROOT + '/' + name, None))

    if host and not a.no_upload:
        upload(host, uploads)
        say('\nDone. Start Portal 2 on the PS4.')
    else:
        say('\nDone. Files are in %s' % a.work)
    return 0


def run():
    code = 0
    try:
        code = main()
    except KeyboardInterrupt:
        code = '\nStopped. Run the installer again to continue.'
    except SystemExit as e:
        code = e.code
    # A double-clicked build closes its window at exit: keep it open to show how it ended.
    if getattr(sys, 'frozen', False):
        if isinstance(code, str):
            print(code, flush=True)
            code = 1
        try:
            input('\nPress Enter to close.')
        except EOFError:
            pass
    sys.exit(code)


if __name__ == '__main__':
    run()
