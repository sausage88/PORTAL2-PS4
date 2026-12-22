# Portal 2 for PlayStation 4

**Portal 2, running natively on PlayStation 4.**

Portal 2 never had a native PlayStation 4 version. This one is not an emulator and not a stream: it is the Source engine and Valve's own game code, running on the PS4's CPU and GPU, with your DualShock 4 in hand. The Aperture test chambers, from one app on your home screen.

> 🧪 **Early release.** This port has not been through full testing. Expect bugs: crashes, graphical glitches, a chamber that misbehaves. Reports help a lot (see *Contact* below).

---

## ⚡ What You Get

* **The real game.** Valve's menus, chapters, saves and loading, the way they play on PC.
* **The single-player campaign**, including the extra chambers that ship with the game.
* **A controller layout that feels right.** Radial dead zones, a response curve and turn acceleration for the right stick.
* **DualShock 4 rumble and light bar.** The portal gun and the game's own rumbles reach the pad; damage flashes the light bar.
* **Your language.** Text follows the files in your game folder when the localized folders are there.

The PC controls, mapped to the pad:

* Left stick moves, right stick looks.
* **R2** fires the blue portal, **L2** the orange portal, **R1** zooms.
* **Cross** jumps, **Circle** crouches, **Square** uses, **Triangle** is the remote view, **L1** pings.

---

## ⚠️ Read Before Installing: No Game Content Included

The PKG contains **only** the engine and game binaries, a few configuration files, fonts, and the home-screen icon.
* **No game content** (maps, models, textures, sounds) from Valve is included.
* You **must** use your own files from a legally purchased copy of **Portal 2** on Steam.

---

## 🚀 Installation

You need: a PS4 with **GoldHEN**, a Windows PC or a Mac, and a Steam account that owns **Portal 2**.

### The easy way: the installer (recommended)

1. From the **Releases** section of this repository download `SourceEngPortal2.pkg` and the installer for your computer:
   `PORTAL2-PS4-Installer-Windows.exe` or `PORTAL2-PS4-Installer-Mac.zip`.
2. Install the PKG on the PS4 with GoldHEN: **Settings → Debug Settings → Game → Package Installer**.
3. On the PS4, turn on the GoldHEN **FTP server** (GoldHEN menu → Server Settings → FTP).
4. Run the installer on your computer and answer its questions. It:
   * finds your PS4 on the network by itself;
   * downloads Portal 2 with **SteamCMD**, Valve's official command-line Steam client.
     You type your Steam password and Steam Guard code into SteamCMD itself: the installer never sees or keeps them;
   * checks the files and uploads them to the PS4. If something breaks off, run it again: it continues where it
     stopped.
5. Start **Portal 2** on the PS4.

The download is about 12 GB, and the upload over Wi-Fi takes a while. The next time the installer remembers your
answers (never your password). Saves already on the console are left alone.

> **Windows:** SmartScreen may say *"Windows protected your PC"*, because the installer is not signed. Click
> **More info → Run anyway**.
>
> **Mac (Apple Silicon):** unzip, then right-click the file → **Open** → **Open**. If macOS still blocks it:
> System Settings → Privacy & Security → **Open Anyway**. SteamCMD needs Rosetta; the installer tells you if it is
> missing. On an Intel Mac, or if you prefer, run `installer/install_mac.command` from this repository (needs Python 3).

### The manual way

You can do the same by hand.

In the end the console must have this:

```
/data/portal2/portal2         ← Portal 2 maps, models, sounds
/data/portal2/platform        ← Portal 2
/data/portal2/portal2_dlc1    ← extra chambers that ship with the game
/data/portal2/portal2_dlc2    ← extra chambers that ship with the game
/data/portal2/update          ← Portal 2 update files, if Steam downloaded them
```

Language folders (`portal2_russian`, `portal2_french`, …) go next to these when you have them.

Do **not** copy Steam's `bin` folder. The PKG already supplies the libraries the console needs.

### Step 1. Download the LINUX version of Portal 2
Steam on Windows downloads the Windows files. Use **SteamCMD**, Valve's official command-line Steam client:

1. Download SteamCMD for Windows: <https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip>
2. Unpack it to `C:\steamcmd`.
3. Open **Command Prompt** (press Win+R, type `cmd`, press Enter) and run:
   ```
   cd C:\steamcmd
   steamcmd +@sSteamCmdForcePlatformType linux +force_install_dir C:\portal2_linux +login YOUR_STEAM_LOGIN +app_update 620 validate +quit
   ```
   Replace `YOUR_STEAM_LOGIN` with your Steam login. SteamCMD asks for your password and, if you use it, the Steam Guard code.
4. Wait until it says `Success! App '620' fully installed.` In `C:\portal2_linux` you now have `portal2`, `platform`, and the DLC folders.

### Step 2. Install the PKG on the PS4
1. Download `SourceEngPortal2.pkg` from the **Releases** section of this repository.
2. Put it on a USB stick (FAT32 or exFAT) or send it to the console over FTP.
3. Install it with GoldHEN: **Settings → Debug Settings → Game → Package Installer**.

### Step 3. Copy the game files to the PS4
1. On the PS4, enable the GoldHEN **FTP server** (GoldHEN menu → Server Settings → FTP).
2. Find the console's IP address: **Settings → Network → View Connection Status**.
3. On the PC, open an FTP client such as [FileZilla](https://filezilla-project.org/) and connect:
   * Host: the PS4's IP address
   * Port: `2121`
   * No user name or password.
4. Go to `/data/` and create a folder named **`portal2`**.
5. Upload `portal2`, `platform`, `portal2_dlc1`, `portal2_dlc2` and `update` from `C:\portal2_linux` into `/data/portal2/`. Skip `portal2\bin`.

   This is several gigabytes. Wait until FileZilla reports that every transfer finished.

**Prefer USB?** FTP is not required: the game only needs the folders in `/data/portal2/`, however they get there.
Copy them to a USB stick (FAT32 or exFAT), plug it into the PS4 and use a homebrew file manager (for example
Itemzflow) to copy them from `/mnt/usb0/` into `/data/portal2/`, keeping the same folder names. The game cannot
run straight from the USB stick. The installer from *The easy way* always uploads over FTP.

### Step 4. Play
1. Start **Portal 2** from the PS4 home screen.
2. Choose **New Game** or load a save, and play.

### Something went wrong?

| What you see | What to do |
|---|---|
| The game starts and then stops, or a chamber is missing | The copy is incomplete. Run the installer again, or upload the missing folder. |
| *"missing … .vpk"* from the installer | The SteamCMD download did not finish. Run the installer again. |
| Black screen, missing text | `platform` or the PKG fonts did not land. Repeat the install of the PKG and of `platform`. |
| The installer cannot find the PS4 | Turn on GoldHEN FTP, and keep the PC and the PS4 on the same network. |

---

## 🛠️ Status & Compatibility

* **PlayStation 4 Slim (GoldHEN):** tested.
* **Other consoles (original PS4, PS4 Pro, PS5):** not tested. It may work, but nobody has tried yet. If you run it on one of them, please let me know how it went.
* **Known issues:** this is an early release. Some scenes can drop below 60 fps, and there are graphical glitches on some materials. The Puzzle Maker is not available. Split-screen co-op is unfinished.

The Half-Life games live in their own apps: [Orange Box SP for PS4](https://github.com/sausage88/OrangeBox-PS4) and [Counter-Strike: Source for PS4](https://github.com/sausage88/CSS-PS4).

---

## 🗺️ Roadmap

What we want to work on next. These are directions, not promises or dates.

* **Stability and graphics.** Fewer crashes, fewer material glitches, steadier frame rate in busy chambers.
* **Split-screen co-op.**
* **Trophies** for the game's achievements.
* **More hardware.** Testing on the original PS4, PS4 Pro and PS5; 4K output on PS4 Pro and PS5.
* **Keyboard and mouse** support.

---

## ✉️ Contact
Questions, bug reports, results on other consoles: **apsausage@gmail.com**

---

## ⚖️ Disclaimer
This is a non-commercial fan project. It is not affiliated with, endorsed by, or connected to Valve Corporation or Sony Interactive Entertainment. Portal, Portal 2 and Steam are trademarks of Valve Corporation. PlayStation is a trademark of Sony Interactive Entertainment.

---

## Support the Project ☕
If you appreciate my work and want to support the development of this port and future homebrew projects for the PlayStation scene, feel free to drop a donation! It is completely optional but highly appreciated.

* USDT (Network: TRC-20): `TTWDNBNeMJmLyzf5CxhUqrgQynZDgAUZCz`
* Bitcoin (Network: BTC): `1NbMq2pqSR8zdFpLB4H4nQXbxPwzZctaVL`
* Ethereum (Network: ERC-20): `0x93cd7ebc2204a59d6ddd14870470b9069d3666ad`
* Litecoin (Network: LTC): `LN4L3zbrkmGyGKJjG97oWwQXq8ojZSWJAC`

Thank you for supporting the PlayStation Homebrew community! 🎮
