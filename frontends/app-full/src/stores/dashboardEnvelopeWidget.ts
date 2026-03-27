import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

const COLLAPSED_KEY = 'rmoney_dash_env_collapsed_v1'
const DAILY_KEY = 'rmoney_dash_env_daily_v1'

function loadCollapsedIds(): number[] {
  try {
    const raw = localStorage.getItem(COLLAPSED_KEY)
    if (!raw) return []
    const x = JSON.parse(raw) as unknown
    if (!Array.isArray(x) || !x.every(n => Number.isInteger(n))) return []
    return x as number[]
  } catch {
    return []
  }
}

function loadDailyFlags(): Record<number, boolean> {
  try {
    const raw = localStorage.getItem(DAILY_KEY)
    if (!raw) return {}
    const o = JSON.parse(raw) as Record<string, unknown>
    if (typeof o !== 'object' || o === null) return {}
    const out: Record<number, boolean> = {}
    for (const [k, v] of Object.entries(o)) {
      const id = Number(k)
      if (Number.isInteger(id) && typeof v === 'boolean' && v) out[id] = true
    }
    return out
  } catch {
    return {}
  }
}

export const useDashboardEnvelopeWidgetStore = defineStore('dashboardEnvelopeWidget', () => {
  const collapsedParentIds = ref<number[]>(loadCollapsedIds())
  /** Envelope ids for which the widget shows “balance ÷ days left in period”. */
  const showDailyRemainderById = ref<Record<number, boolean>>(loadDailyFlags())

  watch(
    collapsedParentIds,
    v => {
      localStorage.setItem(COLLAPSED_KEY, JSON.stringify(v))
    },
    { deep: true },
  )

  watch(
    showDailyRemainderById,
    v => {
      localStorage.setItem(DAILY_KEY, JSON.stringify(v))
    },
    { deep: true },
  )

  function collapsedSet(): Set<number> {
    return new Set(collapsedParentIds.value)
  }

  function toggleCollapsed(envelopeId: number) {
    const i = collapsedParentIds.value.indexOf(envelopeId)
    const next = [...collapsedParentIds.value]
    if (i >= 0) next.splice(i, 1)
    else next.push(envelopeId)
    collapsedParentIds.value = next
  }

  function isCollapsedParent(envelopeId: number): boolean {
    return collapsedParentIds.value.includes(envelopeId)
  }

  function setShowDailyRemainder(envelopeId: number, show: boolean) {
    const next = { ...showDailyRemainderById.value }
    if (show) next[envelopeId] = true
    else delete next[envelopeId]
    showDailyRemainderById.value = next
  }

  function showDailyRemainder(envelopeId: number): boolean {
    return !!showDailyRemainderById.value[envelopeId]
  }

  return {
    collapsedParentIds,
    showDailyRemainderById,
    collapsedSet,
    toggleCollapsed,
    isCollapsedParent,
    setShowDailyRemainder,
    showDailyRemainder,
  }
})
