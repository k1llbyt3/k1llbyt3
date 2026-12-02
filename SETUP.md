# Put the profile on GitHub

Your public profile repository, `k1llbyt3`, has already been created. It is currently empty, so the next step is to upload the files below.

## 1. Download and extract

Download `K1LLBYT3_Profile_README_Complete_Package.zip` and extract it. Open the extracted `K1LLBYT3_Profile_README_Complete` folder in PowerShell or Terminal.

## 2. Upload the files

Run these commands from inside the extracted folder:

```powershell
git init -b main
git add -A
git commit -m "Add profile README and artwork"
git remote add origin https://github.com/k1llbyt3/k1llbyt3.git
git push -u origin main
```

The `.github` folder is hidden in some file explorers. Keep it: it contains the automatic profile update.

## 3. Check the first update

After the upload, open your repository on GitHub and select **Actions**. The `Update profile` workflow starts automatically after the first push. You can also run it manually with **Actions → Update profile → Run workflow**.

The first update reads your public GitHub profile and repositories, then creates the six featured repository cards, orange contribution heatmap, animated animated four-way activity overview, terminal note and earned-achievement row. The first update may take a little longer because it has to generate all the images.

If the workflow cannot save its refreshed files, open **Settings → Actions → General → Workflow permissions**, select **Read and write permissions**, save, and run the workflow again.

## What is taken from GitHub

- **Featured projects:** exactly the public repositories pinned on your GitHub profile, in the same order. Pinned forks such as `trustwrite-ai` remain eligible; unpinned repositories are never substituted.
- **View all:** the link and repository count are refreshed from the public repositories on your account.
- **Contributions:** daily counts and the rolling one-year date range come from GitHub's contribution calendar. Active days are coloured orange and the moving highlight follows real active days. An empty calendar stays still rather than showing made-up activity.
- **Activity overview:** the four directions in the graph show code reviews, commits, issues and pull requests, with their percentages and counts calculated from GitHub's contribution totals.
- **Achievements:** only official badges visible on your public GitHub profile are included. If no public badges can be read, the README links to the Achievements tab instead of showing a blank section.

The terminal note is original profile copy. It changes daily and types itself into the animated terminal; it is not presented as a GitHub activity record or a quote from someone else.

To choose the exact six projects, use **Your profile → Pinned → Customize your pins** on GitHub. The profile update follows that order automatically. The workflow refreshes daily and can also be run manually at any time from **Actions → Update profile → Run workflow**.

## Optional: rebuild artwork on your computer

You do not need Python on your computer for the automatic update. GitHub Actions runs the scripts for you. To rebuild images locally from the data already saved in the folder:

```powershell
python -m pip install -r requirements.txt
python scripts/build_profile_animations.py
```

This local command only rebuilds images; the GitHub Action fetches the live profile data first.
