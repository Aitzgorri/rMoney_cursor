/**
 * Global application state.
 *
 * Tracks wizard completion so the router guard only needs one fetch
 * on startup rather than hitting the backend on every navigation.
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useAppStore = defineStore('app', () => {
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

  return { wizardCompleted, fetchWizardStatus, markCompleted }
})
