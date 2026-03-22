/**
 * Global application state.
 *
 * Tracks wizard completion so the router guard only needs one fetch
 * on startup rather than hitting the backend on every navigation.
 *
 * Also tracks in-app update notification state (checked once per session).
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { checkForUpdate, resolveCurrentVersionForUpdateCheck } from '@/composables/useUpdateCheck'

export const useAppStore = defineStore('app', () => {
  // ── Wizard ─────────────────────────────────────────────────────────────────
  /**
   * null  = not yet checked (backend may be offline)
   * false = wizard incomplete → redirect to /wizard
   * true  = wizard complete  → allow navigation
   */
  const wizardCompleted = ref<boolean | null>(null)

  async function fetchWizardStatus(backendUrl: string): Promise<void> {
    try {
      const res = await fetch(`${backendUrl}/wizard/status`)
      if (!res.ok) {
        wizardCompleted.value = null
        return
      }
      const data: { completed: boolean } = await res.json()
      wizardCompleted.value = data.completed
    } catch {
      // Backend offline — leave null so the offline banner handles it.
      wizardCompleted.value = null
    }
  }

  function markCompleted(): void {
    wizardCompleted.value = true
  }

  // ── Update notification ────────────────────────────────────────────────────
  const updateAvailable = ref(false)
  const latestVersion   = ref('')
  const releaseUrl      = ref('')
  const updateDismissed = ref(false)
  /** Prevents running the check more than once per session. */
  const updateChecked   = ref(false)

  async function checkUpdate(healthVersion: string): Promise<void> {
    if (updateChecked.value) return
    updateChecked.value = true
    const currentVersion = await resolveCurrentVersionForUpdateCheck(healthVersion)
    const info = await checkForUpdate(currentVersion)
    if (info.available) {
      updateAvailable.value = true
      latestVersion.value   = info.latestVersion
      releaseUrl.value      = info.releaseUrl
    }
  }

  function dismissUpdate(): void {
    updateDismissed.value = true
  }

  return {
    wizardCompleted, fetchWizardStatus, markCompleted,
    updateAvailable, latestVersion, releaseUrl, updateDismissed,
    checkUpdate, dismissUpdate,
  }
})
