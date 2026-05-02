/**
 * Update check composable.
 *
 * Fetches the latest release from GitHub Releases and compares it with the
 * current app version. The effective version is the **higher** of
 * `GET /health` and Tauri `getVersion()` so a stale PyInstaller backend
 * does not trigger a false "update available" when the desktop shell
 * already matches the GitHub release.
 *
 * Errors (network failure, 404, rate-limit) are swallowed silently — the
 * update notification is a convenience, not a critical feature.
 */

// Public repo latest release (GitHub REST). If there is no release yet, or
// the request fails, checkForUpdate() returns { available: false } quietly.
const GITHUB_RELEASES_API =
  'https://api.github.com/repos/Aitzgorri/rMoney_cursor/releases/latest'

export interface UpdateInfo {
  available: boolean
  latestVersion: string
  releaseUrl: string
}

/**
 * Parse semver core (major.minor.patch) for comparison.
 * Strips optional leading "v", whitespace, and prerelease/build suffixes on the tag.
 * Missing minor/patch default to 0 so `1.0` and `1.0.0` compare equal.
 */
function parseSemverCore(version: string): [number, number, number] | null {
  const trimmed = version.replace(/^v/i, '').trim()
  if (!trimmed) return null
  const core = trimmed.split('-')[0].split('+')[0]
  const segments = core.split('.')
  const maj = Number.parseInt(segments[0] ?? '', 10)
  const min = Number.parseInt(segments[1] ?? '0', 10)
  const pat = Number.parseInt(segments[2] ?? '0', 10)
  if (Number.isNaN(maj) || Number.isNaN(min) || Number.isNaN(pat)) return null
  return [maj, min, pat]
}

/**
 * Returns true if `latest` is strictly newer than `current` (semver core).
 */
function isNewer(current: string, latest: string): boolean {
  const c = parseSemverCore(current)
  const l = parseSemverCore(latest)
  if (!c || !l) return false
  const [cMaj, cMin, cPat] = c
  const [lMaj, lMin, lPat] = l
  if (lMaj !== cMaj) return lMaj > cMaj
  if (lMin !== cMin) return lMin > cMin
  return lPat > cPat
}

/** Higher of two semver strings (invalid side ignored). */
function semverMax(a: string, b: string): string {
  const pa = parseSemverCore(a)
  const pb = parseSemverCore(b)
  if (!pa && !pb) return a
  if (!pa) return b
  if (!pb) return a
  if (isNewer(a, b)) return a
  if (isNewer(b, a)) return b
  return a
}

/**
 * Version to use when comparing against GitHub: max(health, Tauri bundle).
 * In the browser (Vite dev), only `healthVersion` is used.
 */
export async function resolveCurrentVersionForUpdateCheck(healthVersion: string): Promise<string> {
  try {
    const w = typeof window !== 'undefined' ? window as unknown as { __TAURI_INTERNALS__?: unknown } : null
    if (w?.__TAURI_INTERNALS__) {
      const { getVersion } = await import('@tauri-apps/api/app')
      const tauriVersion = await getVersion()
      return semverMax(healthVersion, tauriVersion)
    }
  } catch {
    /* not Tauri or API unavailable */
  }
  return healthVersion
}

/**
 * Check GitHub Releases for a version newer than `currentVersion`.
 *
 * @param currentVersion  Effective current semver (e.g. from {@link resolveCurrentVersionForUpdateCheck}).
 */
export async function checkForUpdate(currentVersion: string): Promise<UpdateInfo> {
  const empty: UpdateInfo = { available: false, latestVersion: '', releaseUrl: '' }
  try {
    const res = await fetch(GITHUB_RELEASES_API, {
      headers: { Accept: 'application/vnd.github.v3+json' },
      // Short timeout — we don't want to delay startup.
      signal: AbortSignal.timeout(8_000),
    })
    if (!res.ok) return empty

    const data = await res.json() as { tag_name: string; html_url: string }
    const latestVersion = (data.tag_name ?? '').replace(/^v/i, '').trim()
    if (!latestVersion) return empty

    return {
      available: isNewer(currentVersion, latestVersion),
      latestVersion,
      releaseUrl: data.html_url ?? GITHUB_RELEASES_API,
    }
  } catch {
    return empty
  }
}
