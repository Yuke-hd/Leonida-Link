# Leonida Link

English | [简体中文](README.zh-CN.md)

Leonida Link links the in-game 2D map of **GTA VI**, as shown on an LG webOS TV,
with the interactive map on [GTABase](https://www.gtabase.com/gta-6/map/) in
your browser. It works in both directions:

- **Game → GTABase**: with the 2D map open in the game, one click (or
  `Alt+Shift+L`) finds where the map cursor is in the current TV picture and
  moves your GTABase tab to that spot.
- **GTABase → game**: pick a destination on GTABase. The program watches the TV
  picture, works out which part of the map you are looking at, and an overlay on
  the TV shows which way to move the map cursor.

All image matching runs locally on your computer with OpenCV, against a
reference index built from the in-game map tiles published by
[gtadb.org](https://github.com/rolux/gtadb.org) under CC BY 4.0.

> Unofficial fan project. It is not affiliated with Rockstar Games, Take-Two or
> GTABase. Map tiles are pulled from the gtadb.org Git repository on first use and
> cached locally.

## Preview

[![Leonida Link preview video](https://img.youtube.com/vi/t-OP3DloJZQ/hqdefault.jpg)](https://youtube.com/shorts/t-OP3DloJZQ)

Click the thumbnail to watch the video on YouTube.

## Features

- **TV guide** (`desktop/tv_guide.py`): receives the HDMI picture of an LG webOS
  TV from [PicCap](https://github.com/TBSniller/piccap), detects the 2D map
  screen, locates the map cursor and guides you to the target.
- **Browser extension** (`desktop/browser-extension/`): the core of the
  browser side. A Chrome / Edge extension that moves the attached GTABase tab to
  your in-game spot, and sends targets to the TV with Shift + click or by
  clicking a GTABase pin.
- **webOS overlay** (`desktop/webos-overlay/`): a transparent app that draws the
  target icon and a direction hint on top of the game picture, installed
  through the Homebrew Channel.
- **Map registration** (`desktop/matcher.py`): SIFT feature matching and a
  MAGSAC homography between a TV frame and the map tile index give the game
  coordinates under the cursor.
- Interface in Chinese and English.

## Requirements

| Component | Needed for |
| --- | --- |
| Python 3.9+ | TV guide and index build |
| Git and access to GitHub | first index build (tiles are cached afterwards) |
| Chrome or Edge | browser extension |
| LG webOS TV, rooted, with [Homebrew Channel](https://github.com/webosbrew/webos-homebrew-channel) and [PicCap](https://github.com/TBSniller/piccap) | TV picture and overlay |

The computer and the TV must be on the same local network.

## Installation

```bash
git clone https://github.com/Yuke-hd/Leonida-Link.git
cd Leonida-Link
python3 -m venv .venv
source .venv/bin/activate
pip install -r desktop/tv-requirements.txt
```

### Build the map index

The TV guide needs a reference index under `.map-cache/`. Build it once before
the first run:

```bash
python desktop/matcher.py
```

By default this makes a shallow sparse checkout of the zoom 3 and zoom 4 tiles
of [gtadb.org](https://github.com/rolux/gtadb.org) into `.map-cache/gtadb`
(about 30 MB), as gtadb.org asks, instead of fetching tiles from any website. It
then writes `.map-cache/z3.npz` and `.map-cache/z4.npz`. Use `--update` to pull
newer tiles and rebuild, `--zoom 3` (repeatable) to build only some levels, or
`--cache DIR` to use another cache folder.

## Usage

Run the commands below from the repository root with the virtual environment
active.

### 1. Install the browser extension

The browser extension is the link between the GTABase map in your browser and
the TV guide on your computer. Install it before anything else:

1. Open `chrome://extensions` (or `edge://extensions`) and turn on
   **Developer mode**.
2. Download `leonida-link-extension-vX.Y.Z.zip` from
   [Releases](https://github.com/Yuke-hd/Leonida-Link/releases) and unzip it
   (or use `desktop/browser-extension` from your clone).
3. Click **Load unpacked** and select the unzipped folder. Allow access to
   `127.0.0.1` and `www.gtabase.com` when Chrome asks.
4. Open the [GTABase map](https://www.gtabase.com/gta-6/map/) and click the
   extension icon to attach that tab (clicking the page's **📍 Locate** button
   attaches it too).

Only one map tab is attached at a time; attaching another tab detaches the
previous one. The attached tab stays attached when you reload it.

The extension popup shows the state of the map tab and the TV guide, and links
to the TV guide settings page.

After updating the extension files, click the reload icon on the extension in
`chrome://extensions`, then reload the GTABase tab.

### 2. Set up the TV

#### Install the overlay app

The TV guide shows the target and direction hints through a transparent webOS
overlay app drawn on top of the game picture. It is published on GitHub; install
it once:

1. Open **Homebrew Channel** on the TV and select the gear icon in the top-right
   corner to open **Settings**.
2. Under **Repositories**, select **Add repository** and enter
   `https://yuke-hd.github.io/Leonida-Link/apps.json`. The default webosbrew
   repositories can stay on or off; Leonida Link does not need them.
3. Go back to the app list. **Leonida Link** (`io.github.yuke-hd.leonidalink`)
   now appears there: select it and choose **Install**. New versions show up in
   the same place.

<p>
  <img src="docs/images/homebrew-settings.png" alt="Homebrew Channel settings with the Leonida Link repository added" width="49%">
  <img src="docs/images/homebrew-apps.png" alt="Leonida Link in the Homebrew Channel app list" width="49%">
</p>

You can also download the `.ipk` from
[Releases](https://github.com/Yuke-hd/Leonida-Link/releases) and install it
with `ares-install` or Homebrew Channel.

The package contains no computer address. The TV guide passes its address
when it opens the overlay, and the overlay remembers it for manual launches.

#### Configure PicCap

PicCap sends the TV picture to the computer. Open **PicCap** on the TV, go to
the **Settings** tab and set:

| Setting | Value |
| --- | --- |
| Local socket | off |
| Address | the computer's LAN IPv4 address (the one `tv_guide.py` prints as *PicCap receive address*) |
| Port | `19400` |
| Hyperion priority | `150` (default) |
| Resolution | **Manual**, width `640`, height `360` (the size Leonida Link is developed and tested with) |
| Maximal FPS | `5` (the guide scans at most a few frames per second, so more only adds load) |
| Video / Graphical capture backend | **Automatic detection** |
| VSync | on |
| NV12 | off |
| Autostart | optional: on starts capturing when the TV boots |

<img src="docs/images/piccap-settings.png" alt="PicCap service settings" width="560">

Select **Save**, then go to the **Service** tab and select **Start**. With the
TV guide running on the computer, the status bar at the bottom reads
`Receiver: Connected` and the service shows **Capturing**.

<img src="docs/images/piccap-service.png" alt="PicCap capturing with the receiver connected" width="560">

### 3. Run the TV guide

1. On the TV, make sure PicCap is capturing (section 2).
2. Start the guide:

   ```bash
   python desktop/tv_guide.py --tv <TV-IP>
   ```

   The first time, the TV asks for permission; see *Pairing with the TV* below.
3. **GTABase → game.** Choose a target on the attached GTABase map: hold **Shift** and click the
   target, or click a GTABase pin. You can also paste a GTABase location link
   into the settings page at `http://127.0.0.1:8766` and click **Send to TV**.
4. In the game, open the 2D map. The overlay opens while the map is on screen
   and shows which way to move the cursor until you are close enough to set the
   waypoint. It closes a few seconds after you leave the map.

**Game → GTABase.** With the 2D map open in the game, do one
of the following. The program matches the current TV picture and moves the
attached GTABase tab to the spot under the map cursor (or opens a new map tab):

- click the floating **📍 Locate** button in the bottom-right corner of any
  GTABase map page. It appears on every map page as soon as the page loads; the
  tab you click it in becomes the attached tab and moves to the spot. Drag the
  button to move it; its position is remembered across pages and reloads;
- click **Show my in-game spot on GTABase** in the extension popup;
- press `Alt+Shift+L` (change it at `chrome://extensions/shortcuts`);
- click the same button on the settings page at `http://127.0.0.1:8766`.

| Option | Description |
| --- | --- |
| `--tv IP` | the LG TV's IPv4 address (required) |
| `--address IP` | the computer's LAN IPv4 address that receives PicCap frames (detected automatically) |
| `--capture-port N` | PicCap receive port (default `19400`) |

#### Pairing with the TV

The TV guide opens and closes the overlay app through the TV's webOS control
interface, which needs a one-time pairing:

1. Start `tv_guide.py`. Within 30 seconds the TV shows a prompt asking whether
   to allow the connection. Accept it with the remote.
2. The terminal prints `TV overlay connected`. The TV's pairing key (client
   key) is saved to `.map-cache/webos-tv-client.json` and reused on later runs,
   so the prompt does not appear again.

Notes:

- The key file is stored per TV IP address and readable only by your user
  (mode `600`). It lets any program control your TV, so do not share it;
  `.map-cache/` is excluded from Git.
- If the TV's IP address changes, the guide pairs again. Reserve a fixed
  address for the TV in your router to avoid this.
- If the prompt is declined or times out, the guide exits with an error;
  start it again and accept the prompt.
- To pair from scratch (for example after resetting the TV), delete
  `.map-cache/webos-tv-client.json` and start the guide again.

The settings page also adjusts the overlay icon and hint position and size,
the language, a fast mode (higher scan rate) and the matching sensitivity.
Settings are saved to `.map-cache/overlay-settings.json`.

If the position is not found, zoom the in-game map out a little so roads or
coastline surround the cursor.

## Ports

| Port | Bound to | Used by |
| --- | --- | --- |
| 8766 | `127.0.0.1` | TV guide settings page |
| 8767 | LAN address | overlay data (TV and local only) |
| 19400 | LAN address | PicCap frames |

## Releasing

The browser extension and the TV app share one version, `X.Y.Z` (numbers only:
Chrome and webOS accept no suffix such as `-beta`). Bump the minor version
(major after 1.0) when the local interface between the extension, the overlay
and `tv_guide.py` changes incompatibly, and the patch version for fixes.

To publish a release:

```bash
python scripts/bump_version.py 0.2.0
git commit -am "chore(release): v0.2.0"
git push origin main
```

`bump_version.py` sets the version in `desktop/browser-extension/manifest.json`
and `desktop/webos-overlay/appinfo.json`. The [Release](.github/workflows/release.yml)
workflow publishes when the shared version changes on main (including PR merges), creates or reuses the matching tag, checks that both versions match, attaches the overlay `.ipk` and
the extension `.zip` to a GitHub Release, and publishes the Homebrew Channel
feed on GitHub Pages. In the repository settings, **Pages → Source** must be set
to **GitHub Actions**. Tag pushes still work; do not manually create a Release. To recover an existing tag, run Release from the Actions tab and enter its tag. Existing assets are never overwritten, and older releases cannot replace the latest feed.

To build the overlay locally instead, install the
[webOS CLI](https://webostv.developer.lge.com/develop/tools/cli-installation)
and run `python desktop/package_overlay.py`, which writes the package and feed
to `dist/webos`.

## Project layout

```
desktop/
  matcher.py           map index and frame registration
  receiver.py          photo upload backend for a phone client (not covered here)
  tv_guide.py          LG TV guide
  piccap.py            PicCap / Hyperion FlatBuffer receiver
  map_ui.py            detects the in-game 2D map screen
  package_overlay.py   packages the webOS overlay and Homebrew feed
  browser-extension/   Chrome / Edge extension
  webos-overlay/       webOS overlay app
.github/workflows/     release workflow
scripts/               version bump script
docs/images/           README screenshots
.map-cache/            downloaded tiles, indexes and local settings (not committed)
```

## Acknowledgements

- **Map tiles**: [gtadb.org](https://gtadb.org) and all contributors,
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Leonida Link builds
  its reference index from the in-game map tile set (`maps/tiles/6/day`) in the
  [gtadb.org repository](https://github.com/rolux/gtadb.org).
- **Interactive map**: [GTA 6 Interactive Map by GTABase](https://www.gtabase.com/gta-6/map/).
  Every match opens on the GTABase map, and the browser extension and TV guide
  pick targets there.

## License

The source code is released under the [MIT License](LICENSE).

The license covers only the code in this repository. It does not cover:

- Map tiles from gtadb.org. They are pulled at run time into the local
  `.map-cache/` folder, are not redistributed here, and stay under CC BY 4.0
  with attribution to gtadb.org and all contributors.
- The GTABase website and its data.
- `desktop/map-ui-sidebar.png`, a small crop of the GTA VI map screen used as a
  detection template. It is © Rockstar Games.
- Grand Theft Auto and related names, which are trademarks of Take-Two
  Interactive.
