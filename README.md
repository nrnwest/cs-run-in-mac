<div align="center">

# CS Mac

**Play Counter-Strike 1.6, Condition Zero and Counter-Strike 2 on Mac without paid emulators.**<br>Windows Steam and open-source Wine 11.0, on Apple Silicon. No games are included.

[![release](https://img.shields.io/github/v/release/nrnwest/cs-run-in-mac?style=flat-square&label=release&color=0969da)](https://github.com/nrnwest/cs-run-in-mac/releases/latest) ![macOS 27.2+](https://img.shields.io/badge/macOS-27.2%2B-59636e?style=flat-square) ![Apple Silicon](https://img.shields.io/badge/Mac-Apple%20Silicon-59636e?style=flat-square) ![Wine 11.0](https://img.shields.io/badge/Wine-11.0-9a6700?style=flat-square) [![MIT](https://img.shields.io/badge/license-MIT-1a7f37?style=flat-square)](LICENSE)

**[Install the app](#install-the-app)** &nbsp;·&nbsp; **[Build from source](#build-from-source)** &nbsp;·&nbsp; **[Known limits](#known-limits)** &nbsp;·&nbsp; [Українською](README.uk.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/how-it-works-en-dark.svg">
  <img src="docs/images/how-it-works-en-light.svg" alt="The Windows game and Steam run on Wine, which passes everything to macOS" width="800">
</picture>

</div>

You need an internet connection and a Steam account. Add each game you want to play to your Steam library and install it through Steam. The three games share one Steam library: choose one, and CS Mac uses the right graphics for it.

| Game | Graphics | Good to know |
|---|---|---|
| **Counter-Strike&nbsp;1.6** | 32-bit OpenGL, with grouped drawing | Set the resolution in the game. 1920 × 1080 worked well on the test Mac |
| **Condition Zero** | 32-bit OpenGL, with grouped drawing | Same as CS 1.6 |
| **Counter-Strike&nbsp;2** | DXMT, which turns Direct3D 11 into Metal | Limited to 120 FPS |

> [!WARNING]
> **VAC has not been tested in 1.1.5.** Read the [known limits](#known-limits) before you play online.

## Which one do I choose?

| | [CS Mac app](#install-the-app) | [Build from source](#build-from-source) |
|---|---|---|
| **Best for** | Playing soon | Checking exactly what goes into your Wine |
| **You need** | macOS 27.2 or later | Xcode, Homebrew and time to compile |
| **You get** | **CS Mac.app** | A **Steam Wine.app** shortcut on your desktop |
| **Checked by Apple** | No, macOS may block the first launch | No, you compile it yourself |

Both need Rosetta. The app can install it from Apple with your consent. Each one keeps its own Steam installation, so you can use them independently.

## Install the app

[![Download CS Mac 1.1.5 for Apple Silicon (DMG)](https://img.shields.io/badge/Download-CS%20Mac%201.1.5%20(DMG)-0969da?style=for-the-badge)](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/CS-Mac-1.1.5.dmg)

The app is ad hoc signed. It has no Developer ID signature or Apple notarization.

1. Save the DMG in Downloads. Run this in Terminal and continue only if it prints `CS-Mac-1.1.5.dmg: OK`.

   ```sh
   cd ~/Downloads && printf '%s  %s\n' 'e20909a1a4cee626f1f210efd904957f9b7762a165c47c1909cc3131c937b21e' 'CS-Mac-1.1.5.dmg' | shasum -a 256 -c -
   ```

2. Open the DMG, drag **CS Mac.app** into **Applications**, then open the installed copy.
3. If macOS cannot verify the developer and you trust this build, go to **System Settings → Privacy & Security → Open Anyway** and confirm **Open**. Keep Gatekeeper enabled. Stop if macOS reports malware or a damaged app. [Apple’s instructions](https://support.apple.com/en-us/102445).
4. **If Rosetta is missing**, CS Mac offers to install it from Apple. Connect to the internet, open **Apple License Terms**, then choose **Agree and Install** if you agree. CS Mac checks Rosetta again before continuing. **Cancel** stops this launch. Reopen CS Mac to try again. [Apple’s Rosetta guide](https://support.apple.com/en-us/102527).
5. On first launch, CS Mac downloads Steam from Valve and checks its SHA-256 and Authenticode signature. The progress window disappears when Steam Setup opens. Keep the default installation folder and finish setup.
6. Steam opens automatically. Sign in and choose your game in Steam. Next time, open **CS Mac.app** to start Steam or bring its existing window to the front.

**Updating from an earlier version?** Quit Steam and CS Mac, then replace only **CS Mac.app**. Your Steam installation and games stay in the same folder. The update uses available macOS fonts for Chinese, Japanese and Korean text.

<details>
<summary><b>Files of this release, and where the app keeps Steam</b></summary>
<br>

[Build commit](https://github.com/nrnwest/cs-run-in-mac/commit/ee0e6881d84acdffac6412caa80cfa8ce1da49f2) · [Patches](https://github.com/nrnwest/cs-run-in-mac/tree/ee0e6881d84acdffac6412caa80cfa8ce1da49f2/patches) · [sources.lock](https://github.com/nrnwest/cs-run-in-mac/blob/ee0e6881d84acdffac6412caa80cfa8ce1da49f2/sources.lock) · [Manifest](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/manifest.json) · [SBOM](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/sbom.cdx.json) · [Checksums](https://github.com/nrnwest/cs-run-in-mac/releases/download/v1.1.5/SHA256SUMS) · [All assets](https://github.com/nrnwest/cs-run-in-mac/releases/tag/v1.1.5)

The app keeps its own Steam installation under `~/Library/Application Support/CS Mac/prefix`. It won't reuse a source build's prefix. Wine runs with your account's permissions. [Packaging and test notes in Ukrainian](docs/release-115.md).

</details>

## Build from source

You need an Apple Silicon Mac, internet access and the game in your Steam library. For CS2, install Metal Toolchain in Xcode → Settings → Components. The [tested tool versions](docs/steam-unified.md) matter for the DXMT build. Use your regular macOS account. Your home directory path must have no spaces.

1. Install the full **Xcode** app, open it once, and finish setup. The scripts expect Xcode in `/Applications/Xcode.app`. For another location, set `DEVELOPER_DIR` to its `Contents/Developer` directory.
2. In Terminal, check Rosetta with `/usr/bin/arch -x86_64 /usr/bin/true`. No output means success. If it fails, run `softwareupdate --install-rosetta` and review Apple's license terms.
3. Install [Homebrew](https://brew.sh/) in its default Apple Silicon location (`/opt/homebrew`). Install the build and verification tools. Check that Python is 3.9 or newer.

   ```sh
   brew install bison mingw-w64 cmake pkgconf gnupg osslsigncode ca-certificates llvm
   python3 --version
   ```

4. Copy this repository's HTTPS clone URL. Replace `<repository-url>` below with that URL. If you already have a copy, open its root directory and skip the first two commands.

   ```sh
   git clone "<repository-url>" cs-run-in-mac
   cd cs-run-in-mac
   ./install.sh --verify
   ./install.sh --unified
   ```

5. Run the scripts without `sudo`. Keep Terminal open while the libraries and Wine compile. It shows the dependency log path and Wine build progress.
6. In Steam Setup, keep the default installation folder. Uncheck **Run Steam** before clicking **Finish**.
7. Double-click **Steam Wine.app** on your desktop, sign in, and install **Counter-Strike**, **Condition Zero** or **Counter-Strike 2** from your Steam library. Click **Play**. Set the resolution in the game. 1920 × 1080 worked well on the test Mac.

For future sessions, open the shortcut and choose the game in Steam. The original GoldSrc-only installer remains available as `./install.sh`. You only need to build Wine once. Keep `~/.cs-run-in-mac-unified` in place because Wine uses absolute library paths. The installer stops if the app or desktop shortcut already exists.

<details>
<summary><b>Build in stages, and tool versions</b></summary>
<br>

- To build in stages, run `./install.sh --unified --deps-only`, then `./install.sh --unified --build-only`. Neither downloads Steam. Run `./install.sh --unified` afterwards to reuse the completed build and install Steam. The installer checks Valve's download against the pinned SHA-256 and Authenticode signature. If Valve changes the file, installation stops until the new version is verified.
- [CS Mac 1.1.5 build instructions and Metal compiler selection](docs/release-115.md#відтворення), in Ukrainian.

</details>

## Every day

| I want to | Do this |
|---|---|
| Open Steam | Open **CS Mac.app**, or click its icon in the Dock. From source, open **Steam Wine.app** |
| Leave CS 1.6 or Condition Zero | Use the in-game menu or `quit`. Closing the window can trigger a Steam error |
| Close Steam and Wine | Choose **Quit** from the CS Mac Dock menu, or press **⌘Q** while CS Mac is active. If a game is running, you can cancel |
| Close Steam in the source build | Choose **Steam → Exit**. Closing its window can leave Steam running |

Once the Wine server exits, CS Mac and the Steam Wine shortcuts check for leftover services in that profile and close them.

<details>
<summary><b>Something is stuck? Commands to see and close Wine</b></summary>
<br>

Run these commands from the repository root without sudo. They cover **all Wine sessions for your macOS user**, including other Wine apps.

| Command | What it does |
|---|---|
| `make status` | Lists matching Wine, Windows Steam, CS 1.6, CS2, CS Mac and Wine background services |
| `make stop` | Sends SIGTERM to those processes. Check again with `make status` |
| `make kill` | Sends SIGKILL. Use it only if processes are stuck. Unsaved progress may be lost |
| `make help` | Lists the commands |

</details>

## How much faster is it?

A recorded CS 1.6 match on `aim_mansion2`, measured by the game on an M4 Pro:

| Change | Before | After | Details |
|---|---:|---:|---|
| `sin`, `cos` and `sqrt` with SSE2 | 101 FPS | **146 FPS** | [UCRT results](docs/ucrt-107.md) |
| `acos`, zero angles and inlining | 149 FPS | **160 FPS** | [FPS research log](docs/fps-research.md) |

The rows come from different sessions, so compare each one only with its own "before". Both launchers also [group the drawing calls](docs/gl-106.md) of 32-bit `hl.exe`.

## Known limits

| | What is known |
|---|---|
| **VAC** | Not tested in 1.1.5 |
| **Online play** | In [earlier tests](patches/experimental/README.md), one server stayed connected for 20 minutes without player input. Another disconnected after about 100 seconds, with and without the graphics changes |
| **Crashes** | An intermittent `libcef` crash remains unresolved |
| **Your files** | Wine runs with your account's permissions. It is **not a security sandbox** |
| **Tested on** | Earlier builds of CS 1.6 on my M4 Pro. Steam login, local and online play, sound, keyboard and mouse all worked |

More in the [build and test results](docs/release-115.md), in Ukrainian.

## Check what you build

We designed this project so you can **check exactly what goes into your Wine build** and look for unwanted additions yourself. The repository includes the [original source archives](sources/) for Wine, FreeType, GMP, Nettle, libtasn1, and GnuTLS. You can inspect [the Wine patches](patches/wine/), the [installer](scripts/install.py), [build commands](scripts/wine.py), and [launcher](scripts/steam-app.swift) before running them. No prebuilt Wine package, Steam client, game, or login data is bundled.

- [sources.lock](sources.lock) records upstream URLs, versions, SHA-256 hashes, signing fingerprints, and patch order. Compare them with upstream sources independently. [Public keys and signatures](verification/) and [dependency licenses](licenses/) are included.
- `./install.sh --verify` checks the archives, signatures, and patches offline. These checks detect differences from the recorded inputs. They cannot prove that the code is harmless or that the repository itself is authentic.
- The Wine prefix at `~/.cs-run-in-mac-unified/prefix` is **not a security sandbox**. The installer removes external drive mappings before starting Steam Setup. Wine processes still run with your account's permissions.
- Two clean builds of 1.1.5 produced different [DMG files](docs/release-115.md).

## For developers

Run `python3 -B -m unittest discover -s tests` to test the project. [Installer test notes in Ukrainian](docs/install-tests.md).

<details>
<summary><b>Tests for each patch, frame logs and CS2 tools</b></summary>
<br>

Replace the example paths with your own. The Wine tests need `i686-w64-mingw32-gcc` and use separate temporary prefixes. The linked notes are in Ukrainian.

- **Model geometry, patches 0001–0017.** Run `sh tests/test-gl-geometry.sh /absolute/path/to/wine`. Since 1.0.4, geometry batching is also on in the normal launchers. [Measurements and limits](docs/stage-4.md#оптимізація-opengl-для-моделей).
- **Patches 0012–0017.** Run `python3 -B tests/check-gl-paths.py ~/wine-work/wine`. Compare two builds with `sh tests/test-gl-heavy.sh /path/to/base/bin/wine /path/to/new/bin/wine`. The script compiles a synthetic test, checks the RGBA output, and prints the median submission time, median total time and p95 in ms. [Method and limits](docs/gl-106.md).
- **Patch 0017.** Run `sh tests/test-gl-stack.sh /path/to/opengl32.so`. Check frame times in a CSV with `python3 -B tests/check-timedemo.py /path/to/frames.csv --frames 6500`. [Commands, control samples and results](docs/gl-107.md).
- **Diagnostic CSV files with timers.** Add `--profile 108000 110000` to compare fast and slow frames with a similar number of calls. [Two control runs](docs/gl-107.md#експеримент-i386).
- **The two slow sections of the recorded match.** Reproduce them with `python3 -B tests/check-timedemo.py tests/fixtures/timedemo/phase-mansion.csv --mansion`. Compare x87 and SSE2 math on synthetic scenes with `sh tests/test-gl-fp.sh /path/to/bin/wine`. [Results](docs/gl-107.md#час-між-викликами-wine).
- **Patch 0018.** Run `sh tests/test-ucrt-trig.sh /path/to/1.0.6/bin/wine /path/to/1.0.7/bin/wine`. [UCRT and timedemo results](docs/ucrt-107.md).
- **Patches 0019–0021.** The [FPS research log for 32-bit hl.exe](docs/fps-research.md) has the instructions and [repeated measurements](docs/fps-research.md#контроль-для-108). Variant E, a separate memset optimization, is still experimental. To compare UCRT, run `sh tests/test-ucrt-slerp.sh "$BASE" "$CANDIDATE"`. For variant E only, run `sh tests/test-ucrt-fill.sh "$BASE" "$CANDIDATE"`. To compare releases, use the absolute paths to `bin/wine` in 1.0.7 (`BASE`) and 1.1.0 (`CANDIDATE`). The long test is `python3 -I -B tests/run-ucrt-soak.py "$BASE" "$CANDIDATE"`.
- **Patch 0011.** Check an unstripped x86_64 module with `sh tests/test-gl-copy.sh /path/to/opengl32.so`. This needs `otool` and the `_cs_submit` symbol. [Test results after 1.0.4](docs/stage-4.md#перевірка-оптимізацій-після-104).
- **Frame logging in CS 1.6.** Create a separate app with `sh scripts/build-steam-app.sh "/path/Steam Wine FPS.app" "/path/to/bin/wine" "/path/to/prefix" --fps-test`. Quit Steam completely before you switch shortcuts. The test shortcut starts CS 1.6 and records up to 120,000 frames in `drive_c/CSMac-frames-*.csv`. Read the result with `python3 -B scripts/frame_report.py /path/to/file.csv`. The normal shortcut turns frame logging off.
- **CS2 smoothness.** For a saved Metal HUD log, run `python3 -B .agents/skills/cs2-mac-research/scripts/analyze.py run.log`. The analyzer does not start Steam or the game. [Log formats, metrics and limits](.agents/skills/cs2-mac-research/SKILL.md).
- **A separate copy of Steam Wine.** Before you test it, check its paths with `python3 -B .agents/skills/cs2-mac-research/scripts/isolation.py profiles.json`. The [sample local manifest](.agents/skills/cs2-mac-research/SKILL.md#перевір-шляхи-steam-wine) covers separate DXMT and Metal caches.

</details>

<details>
<summary><b>CS2 local experiment</b></summary>
<br>

[DXMT results and limits](docs/cs2-dxmt.md). If you already have Wine and a prefix prepared for a separate test build, create a shortcut with `sh scripts/build-steam-app.sh "$HOME/Applications/CS2 Wine.app" "$HOME/wine-work/cs2-lab/dxmt/bin/wine" "$HOME/wine-work/cs2-lab/prefix" --cs2`. It starts CS2 in a borderless 1920×1080 window. Steam starts with `-silent`. DXMT limits only cs2.exe to 120 FPS. [FPS and load measurements](docs/cs2-power.md). This command does not install DXMT. VAC has not been tested.

</details>

<details>
<summary><b>One Steam for three games in the source build</b></summary>
<br>

In the unified local build, open **Steam Wine.app** and choose a game in your library. CS 1.6 and Condition Zero use 32-bit OpenGL. CS2 uses DXMT with a 120 FPS limit. Before you switch from another copy of Steam, close that one from the Steam menu. You do not need separate shortcuts for each game.

[Prototype measurements](docs/steam-unified.md) · [Release build and limits](docs/release-115.md)

</details>

## License

The project's original launcher, scripts, tests, and documentation are available under the [MIT License](LICENSE). You may use, modify, and distribute them, including commercially. Keep the copyright notice for **nrnwest** and the MIT permission notice in all copies or substantial portions.

Wine and its patches remain under LGPL-2.1-or-later. Other dependencies retain their [original licenses](licenses/). See [sources.lock](sources.lock) for details.

## Contact

For questions or suggestions, email me at [nrnwest@gmail.com](mailto:nrnwest@gmail.com).
