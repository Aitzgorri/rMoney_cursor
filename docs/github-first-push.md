# First-time GitHub connection and push

This project already uses Git locally (integration branch: `develop`). Use the steps below to publish it to GitHub.

## 1. Create an empty repository on GitHub

1. Open [github.com/new](https://github.com/new).
2. Choose a repository name (e.g. `rMoney` or `rmoney`).
3. **Do not** add a README, `.gitignore`, or license if you want a clean first push from this folder.
4. Click **Create repository**.

If you already initialized the remote with a README, you will need `git pull --rebase origin <branch>` before the first push.

## 2. Add `origin` and push

From the repository root, replace `OWNER` and `REPO` with your GitHub username (or organization) and repository name.

**HTTPS** (you will be prompted for a [Personal Access Token](https://github.com/settings/tokens) as the password):

```powershell
git remote add origin https://github.com/OWNER/REPO.git
git push -u origin develop
```

**SSH** (after [adding an SSH key](https://docs.github.com/en/authentication/connecting-to-github-with-ssh) to GitHub):

```powershell
git remote add origin git@github.com:OWNER/REPO.git
git push -u origin develop
```

If `origin` already exists and points elsewhere:

```powershell
git remote remove origin
git remote add origin <URL>
git push -u origin develop
```

### Optional: push all local branches

```powershell
git push -u origin --all
```

### Optional: set default branch on GitHub

After the first push, in the GitHub repo **Settings → General → Default branch**, set the default to `develop` (or rename `master` → `main` locally and push if you prefer `main`).

## 3. Scripted helper (PowerShell)

From the repo root:

```powershell
.\scripts\push-to-github.ps1 -Owner YOUR_GITHUB_USER -Repo YOUR_REPO_NAME
```

Use `-UseSsh` for an SSH remote URL. The script adds `origin` and pushes `develop`.

Never commit or paste Personal Access Tokens or private SSH keys into the repository or chat.
