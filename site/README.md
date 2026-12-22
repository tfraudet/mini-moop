# Mini Moop presentation site

The site published on the repository's GitHub Pages (English at `/`, French at `/fr/`; the address is set by `site` and `base` in `astro.config.mjs`). It is a static [Astro](https://astro.build) site, built and deployed by `.github/workflows/pages.yml`. It is independent from the plugin build: the C++ project ignores this folder, and the plugin workflow does not run when only the site changes.

## Working on it

Needs Node.js 22.23 or later.

```sh
cd site
npm ci              # once
npm run dev         # live preview at http://localhost:4321/mini-moop/
npm run build       # static site in site/dist
npm run preview     # serves site/dist
```

| What | Where |
|---|---|
| Texts | `src/i18n/en.ts` (reference) and `src/i18n/fr.ts`. Both must have the same keys: the build stops on a missing or extra key. |
| Page sections | `src/components/` (`Hero`, `HowItWorks`, `Listen`, `Download`), assembled by `Home.astro`; header and footer in `src/layouts/Base.astro` |
| Styles | `src/styles/global.css` |
| Sound samples | `src/data/samples.ts` and the files in `public/audio/` (see below) |
| Panel screenshots | `src/assets/panel-classic.jpg`, `panel-re-front.jpg`, `panel-re-back.jpg` (see below) |
| Hardware comparison page (`/hardware/`, `/fr/hardware/`) | `src/components/HardwareCompare.astro`, data in `src/data/hardware-compare.json` (see below) |

## Sound samples

The Listen section shows the samples listed in `src/data/samples.ts`, in that order. Each one is played from `public/audio/<file>`; while the file is missing, its card shows "Recording coming soon". To add a recording, drop the file in `public/audio/` with the expected name. To use another preset, change its line in `samples.ts`, and its description in `listen.samples` in both `en.ts` and `fr.ts`.

Recording advice:
- 10 to 25 seconds, a short phrase that shows the sound, ending on a natural release rather than a cut.
- Peaks below -1 dBFS and a similar loudness for all six (about -16 LUFS), so that the visitor does not have to change the volume between samples.
- MP3 at 160 to 192 kbit/s, or AAC (`.m4a`, `afconvert -f m4af -d aac -b 192000 in.wav out.m4a` on macOS). With AAC, change the extension in `samples.ts`. Keep each file under 1 MB if possible: they are committed to the repository. WAV files are ignored by git (`.gitignore`).

## Panel screenshots

The plug-in panel (Classic theme) is rendered by the snapshot tool at scale 2, then converted to JPEG (the PNGs weigh several megabytes). Astro makes the resized WebP versions at build time.

```sh
S=build/release/MiniMoopSnapshot_artefacts/Release/MiniMoopSnapshot
$S /tmp/panel-classic.png 2 classic
sips -s format jpeg -s formatOptions 70 /tmp/panel-classic.png --out site/src/assets/panel-classic.jpg
```

`panel-re-front.jpg` and `panel-re-back.jpg` show the Rack Extension's front and back: screenshots of the device in Reason, cropped to its edges, without the selection frame.

## Hardware comparison

The page linked from "How the emulation works" shows Mini Moop against Starsky Carr's recordings of a real Model D, measured by the comparison tool (`tools/compare`, see its README). Only the measurements and, for each waveform, three periods drawn as curves (the scope view) are published: the recordings carry no licence and stay out of the repository. The export reads the scope view from the notes `compare.py` leaves in `build/compare`, so run both on the same machine. After a change to the model, measure again and export:

```sh
cd tools/compare
.venv/bin/python compare.py refs/starsky-carr-saw.json refs/starsky-carr-square.json refs/starsky-carr-triangle.json
.venv/bin/python export_site.py   # writes site/src/data/hardware-compare.json
```

The comments on each waveform (`hardware.waves` in `en.ts` and `fr.ts`) are written by hand: check that they still match the new figures.

## Downloads and releases

The platform download cards are filled at build time from the repository's latest GitHub Release (`src/lib/release.ts`). Upload the archives produced by the Build workflow to that release with these names (matching is case-insensitive):

```
MiniMoop-<version>-universal-macos.zip
MiniMoop-<version>-x64-windows.zip
```

The macOS ZIP contains the app, VST3 and AU; the Windows ZIP contains the executable and VST3. Actions artifacts alone are not public release downloads: upload the inner ZIPs, not the artifact wrappers. Old per-format ZIPs are not matched.

Publishing, editing or deleting a release rebuilds the site, so the cards follow the latest release. When an archive is missing, its card says so and opens the release page instead of claiming to download a ZIP. After adding assets to an already published release, manually run the Pages workflow (or edit the release to trigger a rebuild). To check the matching against another repository's releases: `MINIMOOP_RELEASE_REPO=owner/name npm run build`. Run `npm test` for the asset-matching and missing-release checks.

## Deployment

`.github/workflows/pages.yml` builds the site and deploys it with GitHub's own Pages actions (no `gh-pages` branch). It runs on every push to `main` that touches `site/`, on release events and by hand from the Actions tab. It needs **Settings > Pages > Source: GitHub Actions**, set once.

## Analytics

Visits are counted with [Umami Cloud](https://cloud.umami.is) (cookieless). The script is added in `src/layouts/Base.astro`, only in production builds where `UMAMI_WEBSITE_ID` is set (the Pages workflow reads it from the repository variable of the same name, Settings > Secrets and variables > Actions > Variables), and only on the host name of `site` in `astro.config.mjs` (`data-domains`), so `npm run dev`, local builds and forks are not counted. To test it locally: `UMAMI_WEBSITE_ID=<id> npm run build`. The website ID can be shared with other sites, so every pageview and event is tagged `mini-moop` (`data-tag`, filterable in the dashboard) and carries `site: "mini-moop"` and `lang` in its event data (added by the `beforeSend` hook in `window.umamiConfig`). Custom events: `download` / `download-pending` (with `platform` and `version`), `hero-download`, `hero-source`, `copy-quarantine` (`data-umami-event` attributes), and `play-sample` (with `preset`, sent from `Listen.astro` when a sample starts from the beginning).
