# Publish a GitHub Release (after pushing a tag)

The tag **`v1.0.1`** is created on the release commit and pushed to `origin`. GitHub’s **`releases/latest`** API (used by the in-app update check) requires a **published Release**, not only a tag.

## One-time: finish the release on GitHub

1. Open: [Create release for tag v1.0.1](https://github.com/Aitzgorri/rMoney_cursor/releases/new?tag=v1.0.1)
2. **Title:** e.g. `rMoney v1.0.1`
3. **Describe** changes (changelog).
4. **Attach binaries** if you ship them (e.g. from `npm run tauri build` under `src-tauri/target/release/bundle/`).
5. Click **Publish release**.

## Optional: GitHub CLI

If `gh` is installed and authenticated:

```powershell
gh release create v1.0.1 --title "rMoney v1.0.1" --notes "Patch release." PATH\TO\installer.exe
```

## Verify

After publishing, open:

`https://api.github.com/repos/Aitzgorri/rMoney_cursor/releases/latest`

Confirm `tag_name` is `v1.0.1`.
