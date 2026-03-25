import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

/** Columns in the Dashboard “Recent transactions” table (md+ only; mobile uses cards). */
export type RecentTxColumnId =
  | 'date'
  | 'notes'
  | 'account'
  | 'category'
  | 'envelope'
  | 'amount'

/** Smallest viewport at which the column is shown (Tailwind breakpoints). */
export type RecentTxColumnMinWidth = 'hidden' | 'md' | 'lg' | 'xl'

const STORAGE_KEY = 'rmoney_recent_tx_table_columns_v1'

export const RECENT_TX_COLUMN_ORDER: RecentTxColumnId[] = [
  'date',
  'notes',
  'account',
  'category',
  'envelope',
  'amount',
]

export const RECENT_TX_COLUMN_LABELS: Record<RecentTxColumnId, string> = {
  date: 'Date',
  notes: 'Notes / Payee',
  account: 'Account',
  category: 'Category',
  envelope: 'Envelope',
  amount: 'Amount',
}

export const RECENT_TX_COLUMN_DEFAULTS: Record<RecentTxColumnId, RecentTxColumnMinWidth> = {
  date: 'md',
  notes: 'md',
  account: 'md',
  category: 'lg',
  envelope: 'md',
  amount: 'md',
}

export const RECENT_TX_MIN_WIDTH_OPTIONS: { value: RecentTxColumnMinWidth; label: string }[] = [
  { value: 'hidden', label: 'Hidden' },
  { value: 'md', label: 'Tablet and up (md, 768px+)' },
  { value: 'lg', label: 'Desktop and up (lg, 1024px+)' },
  { value: 'xl', label: 'Wide and up (xl, 1280px+)' },
]

/** Tailwind classes: column hidden until the chosen breakpoint, then table-cell. */
export function recentTxCellShowClass(minWidth: RecentTxColumnMinWidth): string {
  switch (minWidth) {
    case 'hidden':
      return 'hidden'
    case 'md':
      return 'hidden md:table-cell'
    case 'lg':
      return 'hidden lg:table-cell'
    case 'xl':
      return 'hidden xl:table-cell'
    default:
      return 'hidden md:table-cell'
  }
}

function parseStored(raw: string | null): Record<RecentTxColumnId, RecentTxColumnMinWidth> | null {
  if (!raw) return null
  try {
    const o = JSON.parse(raw) as { columns?: Partial<Record<RecentTxColumnId, RecentTxColumnMinWidth>> }
    if (!o.columns || typeof o.columns !== 'object') return null
    const out: Record<RecentTxColumnId, RecentTxColumnMinWidth> = { ...RECENT_TX_COLUMN_DEFAULTS }
    for (const id of RECENT_TX_COLUMN_ORDER) {
      const v = o.columns[id]
      if (v === 'hidden' || v === 'md' || v === 'lg' || v === 'xl') out[id] = v
    }
    return out
  } catch {
    return null
  }
}

export const useDashboardUiStore = defineStore('dashboardUi', () => {
  const recentTxTableColumns = ref<Record<RecentTxColumnId, RecentTxColumnMinWidth>>(
    parseStored(localStorage.getItem(STORAGE_KEY)) ?? { ...RECENT_TX_COLUMN_DEFAULTS },
  )

  watch(
    recentTxTableColumns,
    (cols) => {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ columns: cols }))
    },
    { deep: true },
  )

  function setRecentTxTableColumn(id: RecentTxColumnId, minWidth: RecentTxColumnMinWidth) {
    recentTxTableColumns.value = { ...recentTxTableColumns.value, [id]: minWidth }
  }

  function resetRecentTxTableColumns() {
    recentTxTableColumns.value = { ...RECENT_TX_COLUMN_DEFAULTS }
  }

  return {
    recentTxTableColumns,
    setRecentTxTableColumn,
    resetRecentTxTableColumns,
  }
})
