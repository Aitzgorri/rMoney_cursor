/**
 * Update check composable.
 *
 * Fetches the latest release from GitHub Releases and compares it with the
 * current backend version. Returns whether a newer version is available.
 *
 * Errors (network failure, 404, rate-limit) are swallowed silently — the
 * update notification is a convenience, not a critical feature.
 */

// Set this to the real repo once it is published.
// While it is a placeholder / returns 404, checkForUpdate() will quietly
// return { available: false } and the banner will never appear.
const GITHUB_RELEASES_API =
  'https://api.github.com/repos/rober/rmoney/releases/latest'

export interface UpdateInfo {
  available: boolean
  latestVersion: string
  releaseUrl: string
}

/**
 * Compare two semver strings (without leading "v").
 * Returns true if `latest` is strictly newer than `current`.
 */
function isNewer(current: string, latest: string): boolean {
  const parse = (v: string): [number, number, number] => {
    const parts = v.replace(/^v/, '').split('.').map(Number)
    return [parts[0] ?? 0, parts[1] ?? 0, parts[2] ?? 0]
  }
  const [cMaj, cMin, cPat] = parse(current)
  const [lMaj, lMin, lPat] = parse(latest)
  if (lMaj !== cMaj) return lMaj > cMaj
  if (lMin !== cMin) return lMin > cMin
  return lPat > cPat
}

/**
 * Check GitHub Releases for a version newer than `currentVersion`.
 *
 * @param currentVersion  The version string returned by GET /health
 *                        (e.g. "0.1.0").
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
    const latestVersion = (data.tag_name ?? '').replace(/^v/, '')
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
