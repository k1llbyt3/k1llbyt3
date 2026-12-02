# Put your profile on GitHub

Create the profile repository first, then upload the files in this package. You do **not** need to create a separate README: the finished `README.md` is included.

## 1. Create the repository

1. Sign in to GitHub as `k1llbyt3`.
2. Choose **New repository**.
3. Name it exactly `k1llbyt3`.
4. Set it to **Public**.
5. Leave **Add a README**, `.gitignore` and licence unchecked, then create the empty repository.

GitHub displays a profile README when a public repository has the same name as the account.

## 2. Upload the package

Download and extract `K1LLBYT3_Profile_README_Complete_Package.zip`. Open the extracted `K1LLBYT3_Profile_README_Complete` folder in Terminal or PowerShell and run:

```powershell
git init -b main
git add -A
git commit -m "Add profile README and artwork"
git remote add origin https://github.com/k1llbyt3/k1llbyt3.git
git push -u origin main
```

Upload the whole folder contents, including the hidden `.github` folder. The README needs the images beside it to display correctly.

## 3. Run the first update

1. Open the new `k1llbyt3` repository.
2. Select **Actions**.
3. Choose **Update profile**.
4. Click **Run workflow**.

The action fetches your public repositories and contribution calendar from GitHub, rebuilds the orange heatmap, four-way activity overview and six repository cards, and checks the public Achievements page for earned GitHub badges. The contribution images are intentionally quiet until this first update supplies real data. The quote in the terminal is original profile copy and rotates by date; it is not presented as GitHub activity.

The workflow needs write permission to save the refreshed images. If it cannot push, open **Settings → Actions → General → Workflow permissions**, select **Read and write permissions**, save and run the workflow again.

## What updates automatically

- The contribution calendar covers the rolling year ending today, using GitHub's own contribution data.
- The four-way activity overview matches the cross-shaped reference: code review at the top, commits on the left, issues on the right and pull requests at the bottom. Percentages and counts come from GitHub's contribution totals.
- The six featured repositories are selected from your public, non-fork, non-archived repositories, ranked by stars and then recent activity. Their descriptions, languages, stars and forks come from GitHub.
- **View all repositories** uses the current public repository count.
- The achievements section uses only official GitHub achievement image URLs found on your public Achievements page (`?tab=achievements`). It does not invent badges from repository totals. GitHub's REST and GraphQL APIs do not expose achievement awards directly, so the update reads the public profile page instead. If achievements are hidden in GitHub settings, they will not be copied into the README. Check **Settings → Profile → Show Achievements on my profile** if you expect badges but none appear.
- The terminal note changes daily and is original copy, not an attributed quote.

The profile refreshes daily and can also be updated manually through **Actions → Update profile → Run workflow**.

## Optional: run the image builder locally

Python is not required on your computer for the automatic update. GitHub Actions runs it for you. To rebuild images locally from data already saved in the folder:

```powershell
python -m pip install -r requirements.txt
python scripts/build_profile_animations.py
```

The local image builder does not fetch GitHub data. The **Update profile** action performs the fetch first.
