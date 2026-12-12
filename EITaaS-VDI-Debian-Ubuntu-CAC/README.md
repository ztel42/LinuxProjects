# EITaaS VDI on Debian/Ubuntu Linux with DoD CAC

How to reach a US Air Force **EITaaS virtual desktop** (Azure Virtual Desktop in the Azure US Government cloud) from a **.deb-based Linux machine (Debian, Ubuntu, Pop!_OS, Mint …) with your CAC working inside the Windows session**. This is a field guide written after getting it working on a real machine, including the dead ends.

> [!WARNING]
> **Unofficial.** This guide is not produced, endorsed or supported by the Department of the Air Force, the DoD, Microsoft or the EITaaS program. Nothing here is official DoD guidance. **Ask your unit's cybersecurity office / ISSM whether you may reach the VDI from this device with a non-Microsoft client**, and follow your organization's policy and STIGs where they conflict with this guide. Don't ask the EITaaS Service Center to support any of this. Use official DoD sources for certificates. Never paste your CAC PIN anywhere except the PIN prompt.

## Credits

The heavy lifting is other people's work; this guide ties it together for .deb distros.

- **[Athesias/eitaas-vdi-linux](https://github.com/Athesias/eitaas-vdi-linux)** (MIT): the `eitaas-vdi` launcher used here. It starts FreeRDP, does the Entra ID sign-in in a dedicated Chrome window with your CAC, and feeds the result back to FreeRDP. Read its README and SOP; this guide adds what is missing for Debian/Ubuntu.
- **[sjtrotter/EITaaS-Linux](https://github.com/sjtrotter/EITaaS-Linux)** (MIT): first worked out the Azure Government sign-in values.
- [FreeRDP](https://github.com/FreeRDP/FreeRDP), [SDL](https://github.com/libsdl-org/SDL), [OpenSC](https://github.com/OpenSC/OpenSC), pcsc-lite, and the DoD Cyber Exchange PKI/PKE page for the CA bundle.

## What works and what doesn't

| Route | Result |
|---|---|
| **FreeRDP 3.x (SDL client) + `eitaas-vdi` launcher + native Google Chrome** (this guide) | ✅ Works. Sign-in with CAC, CAC redirected into the Windows session, CAC-gated DoD sites inside the VDI. |
| Browser web client (`client.wvd.azure.us` / `rdweb.wvd.azure.us`) | ⚠️ Fine for sign-in and **downloading your workspace profile**, but it **cannot redirect a smart card** into the session. Not enough on its own. |
| Microsoft "Windows App" | ❌ No Linux version. (It's what you'd use on a Windows PC for CAC redirection.) |
| Windows 11 VM in VirtualBox with USB-passthrough of the reader | ❌ Dead end, see [Dead ends](#dead-ends). |
| Distro FreeRDP (`freerdp3-x11`) or FreeRDP older than 3.16 | ❌ No SDL client package on Ubuntu 24.04, and older releases lack the Azure Government sign-in options. See step 4. |
| Flatpak/Snap **Chrome/Chromium** as the sign-in browser | ❌ Can't see the CAC module in `~/.pki/nssdb`. (Flatpak Brave/Edge can be made to work for *everyday browsing*, step 3B, but not as the launcher's sign-in browser.) |

## Tested on

| | |
|---|---|
| OS | Pop!_OS 24.04 LTS (Ubuntu 24.04 "noble" base), COSMIC desktop, Wayland, single monitor |
| FreeRDP | **3.31.1**, built from source with the SDL3 client, AAD and PC/SC support |
| SDL | 3.4.18 (`release-3.4.18`) and SDL3_ttf 3.2.2, built from source |
| Launcher | Athesias/eitaas-vdi-linux, commit `4e93398` (2 Oct 2026), unmodified |
| Sign-in browser | Google Chrome 159 (official .deb) |
| Smart card stack | pcsc-lite 2.0.3, libccid 1.5.5, OpenSC 0.25.0~rc1 (all from the Ubuntu repos) |
| Reader | Alcor Micro USB reader (`058f:9520`). **Works, but flaky**; see [Readers](#a-note-on-readers) |
| Browsers (CAC for normal web use) | Flatpak Brave 1.101 and Flatpak Edge 159; native Chrome |

Other .deb releases (Debian 12/13, Ubuntu 22.04/26.04, Mint, …) are **untested** by the author; the steps should carry over, package names may differ.

## Contents

0. [Prerequisites](#0-prerequisites)
1. [Reader and CAC basics](#1-reader-and-cac-basics)
2. [DoD certificates](#2-dod-certificates)
3. [CAC in browsers](#3-cac-in-browsers) (A native Chrome — required; B Flatpak Brave/Edge — optional)
4. [Build the VDI client (FreeRDP 3 + SDL3)](#4-build-the-vdi-client-freerdp-3--sdl3)
5. [Install the launcher and import your profile](#5-install-the-launcher-and-import-your-profile)
6. [Connect and verify](#6-connect-and-verify)
- [Troubleshooting](#troubleshooting) · [A note on readers](#a-note-on-readers) · [Dead ends](#dead-ends) · [Uninstall / rollback](#uninstall--rollback) · [Open items](#what-the-author-could-not-verify)

Helper scripts live in [`scripts/`](scripts/) (they mirror the commands below).

**Scripts (untested):** the scripts in [`scripts/`](scripts/) were syntax-checked but have never been run end to end, so review them before use.

---

## 0. Prerequisites

You need: a CAC, a USB CCID smart-card reader, an EITaaS account with an assigned virtual desktop, `sudo`, and about 2 GB of free disk for the build.

```bash
sudo apt update
sudo apt install -y pcscd pcsc-tools libccid opensc opensc-pkcs11 libnss3-tools \
  p11-kit p11-kit-modules openssl curl unzip git patchelf \
  python3 zenity libnotify-bin
```

- `python3`, `zenity` (popups) and `notify-send` (from `libnotify-bin`) are used by the launcher.
- **Google Chrome**: download the **.deb** from <https://www.google.com/chrome/> and install it with `sudo apt install ./google-chrome-stable_current_amd64.deb`. On Ubuntu the `chromium` package is a **Snap**, and Snap/Flatpak browsers will not work for the launcher's sign-in.

## 1. Reader and CAC basics

Enable the PC/SC service, plug in the reader, insert the CAC (chip toward the reader's contacts):

```bash
sudo systemctl enable --now pcscd.socket
systemctl is-active pcscd.socket          # -> active
opensc-tool -l                            # reader listed, "Card present: Yes"
pcsc_scan                                 # Ctrl-C to quit; should show the card and its ATR
pkcs11-tool --module /usr/lib/x86_64-linux-gnu/opensc-pkcs11.so -O --type cert
```

The last command lists the certificates on the card (PIV Authentication, Digital Signature, Key Management, Card Authentication) and **needs no PIN**. If it prints nothing, fix this layer first; nothing later will work. Try another USB port (preferably directly on the machine, not a hub), re-seat the card, and see [Readers](#a-note-on-readers).

## 2. DoD certificates

Your browsers need the DoD root and intermediate CAs to build the chain for the certificates on your card and for DoD sites.

1. Download the **DoD PKI CA bundle** (PKCS#7, "unclass-certificates_pkcs7_DoD.zip") **only from the DoD Cyber Exchange**: <https://public.cyber.mil/pki-pke/>. Verify it against the checksum file shipped in the zip. (The author used bundle **v5.14**, which includes DoD Root CA 3, 4, 5 and 6.)
2. Unzip it and use the `*.pem.p7b` file (the all-in-one bundle).
3. Import into the system trust store **and** the NSS database that Chrome uses:

```bash
mkdir -p ~/dod-certs
unzip ~/Downloads/unclass-certificates_pkcs7_DoD.zip -d ~/dod-certs
# adjust the folder name to whatever the zip contains
scripts/import-dod-certs.sh ~/dod-certs/Certificates_PKCS7_*/Certificates_PKCS7_*_DoD.pem.p7b ~/.pki/nssdb
```

(Run it from this repo's folder, or give the full path to the script.) It splits the bundle, installs each CA into `/usr/local/share/ca-certificates/dod/`, runs `update-ca-certificates`, and adds each CA to the NSS DB as `DoD-<name>` with trust flags `CT,C,C` (the flags used on the working machine).

Check: `certutil -L -d sql:$HOME/.pki/nssdb | grep -c '^DoD-'` should print about 50. Re-run the script (it's idempotent) when DoD publishes a new bundle.

> The launcher's own sign-in does not strictly require these (Microsoft's endpoints use public certificates), and upstream calls them optional. They were installed on the working machine and are needed for DoD sites in your browser, so install them.

## 3. CAC in browsers

### 3A. Native Chrome (required: this is what the launcher uses for sign-in)

Chrome/Chromium on Linux find smart cards through the shared NSS database `~/.pki/nssdb`. Register OpenSC there once, with Chrome **fully closed**:

```bash
mkdir -p ~/.pki/nssdb
[ -f ~/.pki/nssdb/cert9.db ] || certutil -N -d sql:$HOME/.pki/nssdb --empty-password
modutil -dbdir sql:$HOME/.pki/nssdb -add "OpenSC" \
  -libfile /usr/lib/x86_64-linux-gnu/onepin-opensc-pkcs11.so      # press Enter at the warning
modutil -dbdir sql:$HOME/.pki/nssdb -list | grep -A1 OpenSC
```

`onepin-opensc-pkcs11.so` (shipped by `opensc-pkcs11`) asks for the PIN once per session instead of once per key use, which is what you want. "There are no slots attached to this module" is normal when listed from the command line.

> **Don't remove this OpenSC entry later** (e.g. while "cleaning up" Flatpak/NSS experiments). The launcher's sign-in depends on it, and the launcher's `doctor` command checks for it.

Test: open Chrome, go to <https://public.cyber.mil/> or any CAC-gated DoD site, pick the **PIV Authentication** certificate when asked, and enter your PIN in the "Unlock Security Device" prompt.

### 3B. Flatpak Brave / Edge (optional: for everyday CAC browsing, not needed for the VDI itself)

Flatpak sandboxes can't read the host's `/usr`, so an NSS entry pointing at `/usr/lib/…/onepin-opensc-pkcs11.so` is invisible to them (symptom: no PIN prompt, or "Unexpected error occurred validating your certificate"). The fix is to put a **copy** of the module and its libraries somewhere the sandbox may read, and point the browser's own NSS DB at it.

```bash
# Quit the browser completely first.
scripts/flatpak-cac-setup.sh com.brave.Browser   ~/.var/app/com.brave.Browser/.pki/nssdb
scripts/flatpak-cac-setup.sh com.microsoft.Edge  ~/.var/app/com.microsoft.Edge/data/pki/nssdb
# then give each browser's NSS DB the DoD CAs:
scripts/import-dod-certs.sh <bundle.pem.p7b> ~/.var/app/com.brave.Browser/.pki/nssdb ~/.var/app/com.microsoft.Edge/data/pki/nssdb
```

What the script does (do it by hand if you prefer):

1. Copies `onepin-opensc-pkcs11.so`, `opensc-pkcs11.so`, `libopensc.so*`, `libpcsclite.so*` (and `libeac.so*`) into `~/cac-setup/pkcs11-libs/` and sets `RUNPATH=$ORIGIN` with `patchelf`.
2. Writes `~/cac-setup/pkcs11-libs/opensc-flatpak.conf`:

   ```
   app default {
     reader_driver pcsc {
       disconnect_action = reset;
     }
   }
   ```

   **This one matters.** With OpenSC's default (`leave`), the card went "Card absent or mute" on every other PC/SC session, and the browser showed a PIN prompt, accepted the PIN, then said it couldn't find a valid certificate. `reset` on disconnect makes every session succeed.
3. Applies the Flatpak overrides (shown with `flatpak override --user --show <app-id>`):

   ```
   [Context]
   filesystems=$HOME/cac-setup/pkcs11-libs:ro;xdg-run/p11-kit/pkcs11;
   [Environment]
   LD_LIBRARY_PATH=$HOME/cac-setup/pkcs11-libs
   OPENSC_CONF=$HOME/cac-setup/pkcs11-libs/opensc-flatpak.conf
   ```

   (`flatpak override` itself stores expanded absolute paths.)
4. Replaces the `OpenSC` entry in the browser's **own** NSS DB (Brave: `~/.var/app/com.brave.Browser/.pki/nssdb`, Edge: `~/.var/app/com.microsoft.Edge/data/pki/nssdb`) with the copy in `pkcs11-libs`.

Notes:

- The `xdg-run/p11-kit/pkcs11` socket override is only useful if a user-level p11-kit server is running. The working machine had one (`p11-kit-server.socket` active). If you add the units yourself, the service **must** run in the foreground (`-f`) or it exits immediately and hits the start limit:

  ```ini
  # ~/.config/systemd/user/p11-kit-server.socket
  [Unit]
  Description=p11-kit server socket
  [Socket]
  ListenStream=%t/p11-kit/pkcs11
  SocketMode=0600
  [Install]
  WantedBy=sockets.target

  # ~/.config/systemd/user/p11-kit-server.service
  [Unit]
  Description=p11-kit server
  Requires=p11-kit-server.socket
  [Service]
  Type=simple
  ExecStart=/usr/libexec/p11-kit/p11-kit-server -f -n %t/p11-kit/pkcs11 pkcs11:
  Restart=on-failure
  RestartSec=1
  ```

  then `systemctl --user daemon-reload && systemctl --user enable --now p11-kit-server.socket`.
- After an OpenSC upgrade or a Flatpak change, re-run the script so the bundled copy matches the host.
- **Verify inside the sandbox** (don't trust the host check): the host's `pkcs11-tool` isn't in the sandbox, so run a copy from a shared folder:

  ```bash
  T=$HOME/cac-setup/tmp-test; mkdir -p $T; cp /usr/bin/pkcs11-tool $T/
  flatpak run --filesystem=$T:ro --command=$T/pkcs11-tool com.brave.Browser \
    --module $HOME/cac-setup/pkcs11-libs/onepin-opensc-pkcs11.so -O --type cert
  rm -rf $T
  ```

  Then open a CAC site in the browser and confirm the PIN prompt **and** a successful login.
- Prefer less friction? Install the native .deb of Brave/Edge instead and reuse `~/.pki/nssdb`.

## 4. Build the VDI client (FreeRDP 3 + SDL3)

**Why build?** The launcher drives `sdl-freerdp3`, the SDL client of FreeRDP, and needs **FreeRDP ≥ 3.16** (first release with configurable Azure Government sign-in scope/redirect) compiled with **AAD** and **PC/SC** support. On Ubuntu 24.04:

- the base repo has FreeRDP 3.5 (too old);
- at the time of writing, a newer `freerdp3-x11` (3.33.x) was offered by `noble-updates/security`, but it only ships `xfreerdp3` (X11); there is **no SDL client package** (`apt-cache search freerdp3` lists only `freerdp3-x11`, `freerdp3-wayland`, libs and dev packages);
- upstream notes that FreeRDP 3.32 changed sign-in behavior, so the launcher was validated on **3.31.1**.

Building 3.31.1 into `/usr/local` is the path that was verified. (SDL3 isn't packaged for noble either, so it is built too.)

```bash
scripts/build-freerdp.sh        # ~10-20 min; asks for sudo for apt and the install steps
```

The script is the exact sequence used: apt build dependencies → SDL `release-3.4.18` → SDL3_ttf `release-3.2.2` (`-DSDLTTF_VENDORED=OFF -DSDLTTF_PLUTOSVG=OFF`) → FreeRDP `3.31.1` configured with:

```
-DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DWITH_BINARY_VERSIONING=ON
-DWITH_AAD=ON -DWITH_PCSC=ON
-DWITH_CLIENT_SDL=ON -DWITH_CLIENT_SDL2=OFF -DWITH_CLIENT_SDL3=ON -DWITH_SDL_IMAGE_DIALOGS=OFF
-DWITH_WEBVIEW=OFF -DWITH_SERVER=OFF -DWITH_SAMPLE=OFF -DWITH_FFMPEG=OFF -DWITH_SWSCALE=OFF
-DWITH_DSP_FFMPEG=OFF -DWITH_FUSE=OFF -DWITH_CUPS=OFF -DWITH_MANPAGES=OFF
-DCHANNEL_URBDRC=OFF -DWITH_KRB5=OFF -DWITH_VERBOSE_WINPR_ASSERT=OFF
```

(`WITH_BINARY_VERSIONING=ON` is what names the binary `sdl-freerdp3`, which is what the launcher looks for.)

Verify:

```bash
command -v sdl-freerdp3                 # /usr/local/bin/sdl-freerdp3
sdl-freerdp3 --version | head -1        # This is FreeRDP version 3.31.1 ...
sdl-freerdp3 /buildconfig 2>&1 | grep -oE 'WITH_(AAD|PCSC)=[A-Z]+' | sort -u    # both =ON
```

> **Heads-up:** the install also drops `xfreerdp3`, `wlfreerdp3` and `winpr-*` tools in `/usr/local/bin`, which shadow the distro's `xfreerdp3` in your `PATH`. If that bothers you, call the distro one by full path (`/usr/bin/xfreerdp3`). The launcher finds its libraries through RUNPATH; if you ever see `libfreerdp3.so.3: not found`, run `sudo ldconfig`.

## 5. Install the launcher and import your profile

```bash
git clone https://github.com/Athesias/eitaas-vdi-linux.git
cd eitaas-vdi-linux
git checkout 4e93398          # optional: the commit this guide was verified with
./install.sh                  # per-user: ~/.local/bin/eitaas-vdi + an "EITaaS VDI" launcher entry
eitaas-vdi doctor             # fix anything marked with an X
```

(Make sure `~/.local/bin` is in your `PATH`, or run `~/.local/bin/eitaas-vdi`.) "Profile: missing" is expected until the next step.

**Import your workspace profile (once).** The profile is a small `.rdpw` file that tells FreeRDP where *your* virtual desktop is. It contains your tenant/workspace identifiers, so it is **personal: never post or commit it**, and never put its contents (workspace, host-pool, tenant IDs) in a public issue.

1. Insert your CAC, then run `eitaas-vdi setup` (or launch **EITaaS VDI** and choose "Open web client").
2. A Chrome window opens the AVD web client (`https://rdweb.wvd.azure.us/arm/webclient`). Sign in with your CAC: choose the **PIV Authentication** certificate (not Signature/Encryption) and enter the PIN.
3. In the web client click the **settings cog (top right) → "Download the rdp file"**, then click your **Desktop**. A `Desktop.rdpw` file downloads; the launcher detects it, moves it to `~/.config/eitaas-vdi/profile.rdpw` (mode 0600) and starts connecting.
4. Already have the file? `eitaas-vdi setup ~/Downloads/Desktop.rdpw`.

Your workspace URL/feed, if you're asked for one by an admin or an onboarding doc, is `<YOUR-WORKSPACE-URL>` — get it from your EITaaS onboarding instructions or service desk; this guide doesn't need it because the profile carries it.

## 6. Connect and verify

Optional tuning (both files live in `~/.config/eitaas-vdi/`):

- `freerdp-args`: extra FreeRDP arguments, one per line. The working machine has a single line, `/timeout:180000` (3-minute connect timeout; the launcher's default is 60 s, and the ARM gateway can hold the request while your session host starts). Extra args are appended after the launcher's own, so yours is the later duplicate. To pin a specific reader (useful when you have more than one), add `/smartcard:<reader name>` with a fragment of the name shown by `opensc-tool -l`.
- `settings`: `start = windowed` for a window instead of fullscreen (fullscreen autostart only applies on Hyprland).

Connect:

1. Plug in the reader and insert the CAC **before** launching.
2. Launch **EITaaS VDI** from the app menu (or `eitaas-vdi`).
3. A small "Sign in to your account" window opens (`login.microsoftonline.us`). Pick **PIV Authentication**, enter your PIN **once**. Leave that window open until the desktop appears.
4. After a little while (30–60 s, sometimes minutes) the desktop opens. You may see a Windows "**Please wait for the FSLogix Apps Services**" screen after login. That is the server loading your profile; **just wait**, it is not a client fault.

Verify the CAC actually works **inside** the VDI: open a browser in the session and log in to a CAC-gated DoD site, or check that a certificate prompt shows your certs. A successful run looks like: sign-in completes, Windows logs on, and the CAC prompt works inside the session.

Ending a session: **Start → profile picture → Sign out** inside Windows when done for the day; **Right Shift + D** disconnects but leaves your session running; **Right Shift + G** releases/grabs the keyboard (Windows-key shortcuts go to the VDI while grabbed).

On a non-Hyprland desktop (e.g. COSMIC/GNOME) the desktop opens in a window; if it's a small box inside a big window, resize the window once. Multi-monitor and FreeRDP's own `/f` currently fail on Wayland (64×64 monitor bug), so use a single monitor.

---

## Troubleshooting

Start with `eitaas-vdi doctor` and `journalctl -u pcscd -n 50` (look for "Card absent or mute"). The launcher's log is `~/.local/state/eitaas-vdi/last.log` (tokens and your identity are redacted; **review before sharing**).

| Symptom | Likely cause | Fix |
|---|---|---|
| `opensc-tool -l`: "No smart card readers found" | Reader not detected, or `pcscd` not running | Replug into a direct USB port; `sudo systemctl enable --now pcscd.socket` |
| Reader found, "Card present: No" / "Card absent or mute" in pcscd log | Card not seated, card gone mute, flaky reader | Re-seat the CAC; different USB port; unplug the reader for 10 s; see [Readers](#a-note-on-readers) |
| Sign-in window never asks for a certificate, or "no certificate found" | OpenSC not in `~/.pki/nssdb`, or the sign-in browser is Flatpak/Snap | Redo step 3A with Chrome closed; use the official Chrome .deb |
| PIN accepted, but "no valid certificates" / sign-in error | Picked Signature/Encryption cert; or card went mute | Pick **PIV Authentication**; `eitaas-vdi signout` then retry; re-seat card |
| Flatpak Brave/Edge: PIN prompt, PIN accepted, then no valid certs (works every other time) | Card goes mute after the first PC/SC session | `OPENSC_CONF` override with `disconnect_action = reset` (step 3B); fully restart the browser; re-seat the card |
| Flatpak browser: no PIN prompt at all / "Unexpected error validating your certificate" | NSS entry points at host `/usr` path invisible in the sandbox | Step 3B: bundled copy + overrides + browser's own NSS DB |
| Flatpak browser worked, then broke after an update | Override lost or bundled libs stale | `flatpak override --user --show <id>`; re-run `flatpak-cac-setup.sh` |
| `sdl-freerdp3: command not found` / launcher says FreeRDP too old | Not built/installed, or `/usr/local/bin` not in PATH | Step 4; `eitaas-vdi doctor` shows the version; `EITAAS_VDI_FREERDP=/path/to/sdl-freerdp3` to point elsewhere |
| `AADSTS…` error in the notification/log | Microsoft refused the sign-in | Note the code; retry; try `eitaas-vdi signout`; if `AADSTS50011/700016` the Gov endpoints may have changed. Open an issue upstream |
| FreeRDP popup: certificate **name mismatch** | A gateway cert the launcher didn't pre-verify | **Don't accept blindly.** Cancel and report the hostname upstream |
| "error retrieving ARM configuration" / long hang at connect | Gateway is waiting for your session host to start | Wait a minute and retry; raise `/timeout:` in `freerdp-args` |
| After sign-in: "**Please wait for the FSLogix Apps Services**" | Server-side profile load | Wait; it finishes by itself |
| Inside the VDI: "**The smart card cannot perform the requested operation**" (or DoD sites can't see the card) | Card/reader went mute mid-session (pcscd: "Card absent or mute") | **Re-seat the CAC** (pull it out fully and reinsert firmly). This is what fixed it for the author. Disconnect (Right Shift + D), re-seat, reconnect. If it keeps happening: direct USB port, close other apps that poll the card, or use a known-good reader |
| Card works at first, then flaky when other apps run | Another program is holding/polling the card through PC/SC | Quit Electron/Chromium-based desktop apps that load OpenSC via NSS (an untested fallback; re-seating the card fixed it for the author) and `pcsc_scan` before connecting |
| PIN asked twice | Sign-in window was closed between the two sign-in steps | Leave it open until the desktop appears |
| Desktop is a tiny box in a big window | Window resized before session ready | Resize once, or `start = windowed` |
| Windows-key shortcuts go to Linux/VDI unexpectedly | Keyboard grab | Right Shift + G toggles |
| "A connection is already starting or running" | Stale instance | End it (`pkill -x sdl-freerdp3`) and relaunch |

### A note on readers

The reader that was used here (a cheap Alcor Micro `058f:9520`) *works* but periodically reports "Card absent or mute", so it was the main source of pain. If you're shopping, buy a reader with a reputation for CAC use, e.g. **Identiv SCR3310v2** or **HID Omnikey 3121** (suggestions only; not tested by the author). Plug it into a port on the laptop itself, not an unpowered hub, and keep the card fully inserted.

## Dead ends

Saved you the time:

1. **Windows 11 guest in VirtualBox with USB passthrough of the reader.** The VM could be made to see the reader and even the certificates, but the VDI sign-in from inside the VM ended in an error loop ("not seeing the CAC but seeing the certs"). Passthrough of this class of reader is unreliable, and you'd be debugging two operating systems. Abandoned.
2. **The browser web client for the whole job.** Great for sign-in and downloading the `.rdpw`, but it can't redirect a smart card into the session, so CAC sites **inside** the VDI won't work. For CAC redirection on Windows people use the Windows App; there's no Linux build.
3. **Flatpak/Snap Chrome (or Ubuntu's Snap `chromium`) as the sign-in browser.** They can't load the OpenSC module from `~/.pki/nssdb`.
4. **Distro FreeRDP.** Ubuntu 24.04 base has FreeRDP 3.5 (no Azure Government sign-in options); the SDL client isn't packaged; FreeRDP 2.x is out. Build 3.31.1 (step 4). The author's shell history also shows an earlier attempt to configure the FreeRDP build against SDL2; the working build uses SDL3.
5. **Pointing a Flatpak browser's NSS DB at a `/usr/…` module path**, and a **p11-kit-server unit without `-f`** (exits instantly). See step 3B.
6. **Removing the OpenSC module from `~/.pki/nssdb`** while tidying up — breaks the launcher's sign-in.

## Uninstall / rollback

```bash
# launcher
cd eitaas-vdi-linux && ./install.sh --uninstall      # keep profile + logs
./install.sh --purge                                  # also profile, sign-in browser data, logs

# FreeRDP / SDL built into /usr/local  (re-run from each build dir; installs a manifest)
sudo xargs rm -v < ~/src/eitaas-vdi-build/FreeRDP/build/install_manifest.txt
sudo xargs rm -v < ~/src/eitaas-vdi-build/SDL_ttf/build/install_manifest.txt
sudo xargs rm -v < ~/src/eitaas-vdi-build/SDL/build/install_manifest.txt
sudo ldconfig

# Flatpak overrides
flatpak override --user --reset com.brave.Browser
flatpak override --user --reset com.microsoft.Edge
rm -rf ~/cac-setup/pkcs11-libs

# DoD CAs
sudo rm -rf /usr/local/share/ca-certificates/dod && sudo update-ca-certificates --fresh
# NSS: certutil -D -d sql:$HOME/.pki/nssdb -n "DoD-<name>"   (one per cert), or just leave them
```

`flatpak override --reset` removes **all** your overrides for that app, not only the CAC ones; use `flatpak override --user --unset-env=OPENSC_CONF <id>` to undo only the `OPENSC_CONF` change. To remove the browser module registration: `modutil -dbdir sql:$HOME/.pki/nssdb -delete OpenSC` (this disables CAC in native Chrome and the launcher's sign-in).

## What the author could not verify

Be aware when relying on this guide:

- The build and install steps are reconstructed from the author's shell history and the resulting installed files, and the helper scripts were syntax-checked but **not run end-to-end on a clean machine**. Expect small fixes (package names) on other releases. The apt build-dependency list is the union of the two lists used, minus the SDL2 packages from the abandoned SDL2 attempt.
- Whether Ubuntu's own newer `freerdp3-x11` (`xfreerdp3`, 3.33.x), pointed to with `EITAAS_VDI_FREERDP`, would work with the launcher was **not tested**.
- The `/timeout:180000` line in `freerdp-args` is what the working machine uses; whether it is *required* wasn't isolated.
- DoD CAs in the NSS DB: kept on the working machine; whether sign-in works without them was not tested.
- For the card going mute **inside** the VDI, re-seating the CAC is what fixed it for the author. The other suggestions (direct USB port, closing other apps that poll the card, a better reader) are untested fallbacks.
- Other distros/versions, multi-monitor, and non-Wayland sessions are untested.

## License / contributing

Documentation only; commands are provided as-is, without warranty. Corrections welcome via issues/PRs. Upstream project licenses apply to the software named above (`eitaas-vdi-linux` is MIT).
