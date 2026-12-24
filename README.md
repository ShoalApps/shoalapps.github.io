<p align="center"><img src="assets/readme/shoalapps.github.io.svg" alt="Cuttle Apps - by the community, for the community" width="100%"></p>

The website for [Cuttle Apps](https://github.com/ShoalApps): open-source Android apps, formerly Shoal, that take on your
wallpaper's colours with Material You.

Plain HTML, CSS and JavaScript with nothing to build. Pushing to `main` publishes it with GitHub Pages.

| Page | What it's for |
| --- | --- |
| `index.html` | The apps, the people and the ideas behind them |
| `news.html` | What's new in each app, also as an Atom feed in `feed.xml` |
| `help.html` | Installing, updating, checking a download and fixing problems |
| `privacy.html`, `legal.html` | The policies the apps link to |
| `404.html` | Lost at sea |

`assets/shoal.css` holds the shared colours, sizes and parts. `assets/palette.js` works out a Material You
palette from a wallpaper colour, and `assets/theme.js` applies the saved one to every page before it's drawn.

## Working on it

Run `python3 -m http.server` and open <http://localhost:8000>. Run `python3 scripts/check-site.py` before
you push: it finds broken links, missing files, repeated ids and invalid data. Pull requests run it too.

When you change a stylesheet or script, change the `?v=` after its name wherever it's used, so browsers
fetch the new one.

## Data that updates itself

GitHub Actions keeps `releases.json` and `feed.xml` (hourly, `scripts/releases.py`), `contributors.json`
(daily) and `followers.json` (hourly) up to date, so the site never calls GitHub's API from a visitor's browser.

Free software under the GPL-3.0.

## Roadmap

See the [Cuttle Apps roadmap](ROADMAP.md) for shipped features and planned work across the apps.

## Support

Cuttle Apps is free, open source and has no ads. If you'd like to help it keep going, you can [support Cuttle Apps on Liberapay](https://liberapay.com/ShoalApps).

## Fish motion

Fish motion is in `assets/ocean.css` and `assets/ocean.js`. It honours reduced motion, includes a persistent pause control, and pauses decorative motion when the page is hidden.

## README headers

The app README headers use self-contained SVGs in `assets/readme/`. An hourly workflow discovers Android repositories in ShoalApps and regenerates every app's header, including the icons of its siblings. New Android apps with the standard launcher vector and colour files are included automatically. `.shoal-app.json` can supply a display name, description or alternative icon paths. Run `python scripts/readme-headers.py --local-root /path/to/checkouts` for a local preview. GitHub may cache README images briefly.
