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

/** All column ids (for validation / merging stored visibility). */
const RECENT_TX_COLUMN_IDS: RecentTxColumnId[] = [
  'date',
  'notes',
  'account',
  'category',
  'envelope',
  'amount',
]

/** Default left-to-right order in the table and in Settings. */
export const RECENT_TX_COLUMN_ORDER: RecentTxColumnId[] = [
  'date',
  'envelope',
  'category',
  'notes',
  'account',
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

/** Runtime check for `data-rtx-col-id` / JSON; keeps validation off UI labels. */
export function isRecentTxColumnId(s: string): s is RecentTxColumnId {
  return (RECENT_TX_COLUMN_IDS as readonly string[]).includes(s)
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
      // Corrupt localStorage / future enum value — fail visible rather than hidden-broken layout.
      return 'hidden md:table-cell'
  }
}

const ORDER_SET = new Set<RecentTxColumnId>(RECENT_TX_COLUMN_ORDER)

function normalizeOrder(order: unknown): RecentTxColumnId[] {
  const fallback = [...RECENT_TX_COLUMN_ORDER]
  if (!Array.isArray(order) || order.length !== ORDER_SET.size) return fallback
  const seen = new Set<RecentTxColumnId>()
  for (const x of order) {
    if (!ORDER_SET.has(x as RecentTxColumnId) || seen.has(x as RecentTxColumnId)) return fallback
    seen.add(x as RecentTxColumnId)
  }
  if (seen.size !== ORDER_SET.size) return fallback
  return order as RecentTxColumnId[]
}

function parseStored(raw: string | null): {
  columns: Record<RecentTxColumnId, RecentTxColumnMinWidth>
  order: RecentTxColumnId[]
} | null {
  if (!raw) return null
  try {
    const o = JSON.parse(raw) as {
      columns?: Partial<Record<RecentTxColumnId, RecentTxColumnMinWidth>>
      order?: unknown
    }
    const columns: Record<RecentTxColumnId, RecentTxColumnMinWidth> = { ...RECENT_TX_COLUMN_DEFAULTS }
    if (o.columns && typeof o.columns === 'object') {
      for (const id of RECENT_TX_COLUMN_IDS) {
        const v = o.columns[id]
        if (v === 'hidden' || v === 'md' || v === 'lg' || v === 'xl') columns[id] = v
      }
    }
    const order = normalizeOrder(o.order)
    return { columns, order }
  } catch {
    return null
  }
}

/**
 * Remove the item at `from`, then insert it at index `to` in that shortened array
 * (equivalent to `splice(from, 1)` then `splice(to, 0, item)`). Valid `to` is `0..order.length - 1`.
 */
export function moveRecentTxColumnInOrder(
  order: RecentTxColumnId[],
  from: number,
  to: number,
): RecentTxColumnId[] {
  if (from === to || from < 0 || to < 0 || from >= order.length || to >= order.length) {
    return [...order]
  }
  const next = [...order]
  const [item] = next.splice(from, 1)
  next.splice(to, 0, item)
  return next
}

export const useDashboardUiStore = defineStore('dashboardUi', () => {
  const loaded = parseStored(localStorage.getItem(STORAGE_KEY))

  const recentTxTableColumns = ref<Record<RecentTxColumnId, RecentTxColumnMinWidth>>(
    loaded?.columns ?? { ...RECENT_TX_COLUMN_DEFAULTS },
  )

  const recentTxTableColumnOrder = ref<RecentTxColumnId[]>(
    loaded?.order ?? [...RECENT_TX_COLUMN_ORDER],
  )

  watch(
    [recentTxTableColumns, recentTxTableColumnOrder],
    () => {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          columns: recentTxTableColumns.value,
          order: recentTxTableColumnOrder.value,
        }),
      )
    },
    { deep: true },
  )

  function setRecentTxTableColumn(id: RecentTxColumnId, minWidth: RecentTxColumnMinWidth) {
    recentTxTableColumns.value = { ...recentTxTableColumns.value, [id]: minWidth }
  }

  function moveRecentTxColumn(fromIndex: number, toIndex: number) {
    recentTxTableColumnOrder.value = moveRecentTxColumnInOrder(
      recentTxTableColumnOrder.value,
      fromIndex,
      toIndex,
    )
  }

  function resetRecentTxTableColumns() {
    recentTxTableColumns.value = { ...RECENT_TX_COLUMN_DEFAULTS }
    recentTxTableColumnOrder.value = [...RECENT_TX_COLUMN_ORDER]
  }

  return {
    recentTxTableColumns,
    recentTxTableColumnOrder,
    setRecentTxTableColumn,
    moveRecentTxColumn,
    resetRecentTxTableColumns,
  }
})
