# K1LLBYT3 profile package

This folder contains the profile README, matching artwork and the GitHub Action that refreshes public GitHub data.

## Main files

- `README.md` — profile page with featured builds, contributions, activity overview, achievements, toolbox, terminal note and animated footer.
- `SETUP.md` — upload steps for the already-created `k1llbyt3` profile repository.
- `.github/workflows/sync-profile.yml` — runs on the first push, daily, or manually.
- `scripts/sync_profile.py` — fetches public repository metadata (including owned forks), exact pinned order, contribution data and official achievement artwork from both public profile views. It does not substitute unpinned repositories.
- `scripts/build_profile_animations.py` — generates the orange contribution animation, repository cards, terminal note, footer and wave dividers.
- `verify_package.py` — local package and asset verification.

## Artwork

- `assets/banner.png` — approved original banner; unchanged.
- `assets/intro-typewriter.gif` — animated intro line.
- `assets/terminal-note.gif` — animated charcoal/cream/rust terminal with the daily note.
- `assets/footer-endcap.png` — approved footer composition source.
- `assets/footer-endcap.gif` — subtle animated ember along the footer underline; the text and folded bottom corners stay still.
- `assets/wave-divider.png` — restrained wavy section break, used sparingly.
- `profile/contributions.gif` — generated from GitHub's real daily contribution data.
- `profile/activity-overview.gif` — animated animated four-way contribution overview from GitHub data.
- `profile/repositories/repo-01.gif` through `repo-06.gif` — animated cards generated from the six featured repositories' official names, languages, stars and forks. Their official descriptions appear beneath each card as normal-size README text.

## Data files

The JSON files in `profile/` start empty on purpose. The first GitHub Action replaces them with live account data. No placeholder repository descriptions, contribution counts or earned badges are included.
