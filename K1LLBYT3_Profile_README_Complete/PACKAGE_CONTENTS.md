# K1LLBYT3 profile package

This folder contains the profile README, original artwork and the scripts used by GitHub Actions to refresh the data and images.

```text
.
├── README.md
├── SETUP.md
├── PACKAGE_CONTENTS.md
├── SHA256SUMS.txt
├── verify_package.py
├── requirements.txt
├── .gitignore
├── .github/
│   └── workflows/
│       └── sync-profile.yml
├── assets/
│   ├── README.md
│   ├── banner.png
│   ├── intro-typewriter.gif
│   ├── footer-background.png
│   └── footer-endcap.png
├── profile/
│   ├── contributions.json
│   ├── contributions.gif
│   ├── activity-overview.json
│   ├── activity-overview.png
│   ├── achievements.json
│   ├── repositories.json
│   └── repositories/
│       ├── repo-01.gif
│       ├── repo-02.gif
│       ├── repo-03.gif
│       ├── repo-04.gif
│       ├── repo-05.gif
│       └── repo-06.gif
└── scripts/
    ├── sync_profile.py
    └── build_profile_animations.py
```

## What appears on the profile

- Six featured public repositories, chosen dynamically from GitHub and shown as animated cards.
- A **View All Repositories** link with the live public repository count.
- A rolling one-year contribution calendar built from GitHub GraphQL data.
- A four-direction activity overview matching the profile reference: code reviews above, commits left, issues right and pull requests below. Percentages come from GitHub contribution totals.
- GitHub's own earned achievement badges, loaded only from the account's public Achievements page. GitHub's REST/GraphQL APIs do not expose these badges directly.
- A small set of practical engineering notes, one toolbox dropdown and a terminal-style daily note.
- The original banner and matching folded-corner footer.

## Data and refresh

The **Update profile** GitHub Action uses GitHub REST and GraphQL for the repository list and contributions. It checks the public profile HTML for official GitHub achievement artwork. It never creates badge awards or contribution counts from repository totals. The action refreshes daily and can also be started manually from the Actions tab.

The README itself is static Markdown. GitHub Actions builds the images and writes the updated content before visitors see it.
