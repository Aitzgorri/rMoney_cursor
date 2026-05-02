# First-time GitHub connection and push

This project already uses Git locally (integration branch: `develop`). Use the steps below to publish it to GitHub.

## 1. Create an empty repository on GitHub

1. Open [github.com/new](https://github.com/new).
2. Choose a repository name (this project is published as **`rMoney_cursor`** under the `Aitzgorri` account; examples: `rMoney`, `rmoney`).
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

If `origin` already exists and points elsewhere (for example after renaming the repo on GitHub):

```powershell
git remote set-url origin https://github.com/OWNER/REPO.git
# or SSH: git remote set-url origin git@github.com:OWNER/REPO.git
git push -u origin develop
```

To replace the remote entirely:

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

## 4. Troubleshooting: `failed to push some refs` / non-fast-forward

This usually means **the remote already has commits** (for example you added a README, license, or `.gitignore` when creating the repo on GitHub) that your local branch does not include. Git refuses to overwrite that history.

### A. You only care about your local code (recommended for this project)

Your day-to-day branch is **`develop`**. Pushing **`develop`** often works even when **`main`** on GitHub has only the initial README, because you are adding a **new** branch name:

```powershell
git push -u origin develop
```

Then in GitHub: **Settings → General → Default branch**, switch the default to **`develop`** if you want that to be the main line of work.

### B. You are pushing `main` and GitHub’s `main` has an extra commit

Integrate the remote history, then push:

```powershell
git fetch origin
git checkout main
git pull origin main --allow-unrelated-histories
```

Resolve any merge conflicts, commit if needed, then:

```powershell
git push -u origin main
```

*(If your local default branch is still named `master`, use `master` instead of `main` in the commands above, or rename first: `git branch -M main`.)*

### C. Remote must match your local `develop` history exactly (discard remote’s only commit)

Only if the remote has **no work you need** (e.g. a single “Initial commit” / README) and you are sure:

```powershell
git push -u origin develop --force
```

Do **not** use `--force` on `main` if others already use the repo.

### D. Wrong branch

Confirm what you are pushing:

```powershell
git branch
git status
```

This repo’s latest work is on **`develop`**. Pushing **`main`** without merging **`develop`** into **`main`** first will leave GitHub without your current work.
