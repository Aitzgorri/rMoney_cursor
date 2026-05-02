<script setup lang="ts">
/**
 * Phase 15 — Envelope budget worksheet + vs actual (planning period).
 * Legacy /plans UI removed; planned amounts come from GET /envelope-budget/sheet leaf rows.
 */
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { storeToRefs } from 'pinia'
import { useSettingsStore } from '@/stores/settings'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { RouterLink } from 'vue-router'
import { PiggyBank, BarChart3, Plus, Loader, ChevronRight, ChevronDown, ChevronUp, Info } from 'lucide-vue-next'
import {
  apiGet, apiPut, apiPost,
  type AppSettingOut,
  type EnvelopeBudgetExpenseOut,
  type EnvelopeBudgetIncomeOut,
  type EnvelopeBudgetSheetOut,
  type DashboardData,
  type EnvelopeOut,
  type AccountOut,
  type CategoryOut,
  type TransactionListOut,
  type TransactionOut,
} from '@/api/client'
import { categoryLabel } from '@/utils/categories'
import {
  envelopeLabel,
  flattenEnvelopesTree,
  indentedEnvelopeOptionLabel,
  orderAllEnvelopeDashboardRows,
} from '@/utils/envelopes'

type Tab = 'worksheet' | 'report'
type PlanFreq = 'monthly' | 'quarterly' | 'yearly'
type IncomePlanFreq = 'monthly' | 'quarterly' | 'yearly' | 'once'

const activeTab = ref<Tab>('worksheet')
const qc = useQueryClient()
const { backendUrl } = storeToRefs(useSettingsStore())

const { data: envelopes } = useQuery<EnvelopeOut[]>({ queryKey: ['envelopes'], queryFn: () => apiGet('/envelopes/') })
const { data: categories } = useQuery<CategoryOut[]>({ queryKey: ['categories'], queryFn: () => apiGet('/categories/') })
const { data: accounts } = useQuery<AccountOut[]>({ queryKey: ['accounts'], queryFn: () => apiGet('/accounts/') })
const { data: appSettings } = useQuery<AppSettingOut>({
  queryKey: computed(() => ['settings', backendUrl.value]),
  queryFn: () => apiGet<AppSettingOut>('/settings/'),
})
const { data: dashboard } = useQuery<DashboardData>({
  queryKey: computed(() => ['dashboard', backendUrl.value]),
  queryFn: () => apiGet('/dashboard/'),
})

const { data: sheet, isError: sheetError, refetch: refetchSheet } = useQuery({
  queryKey: computed(() => ['envelope-budget-sheet', backendUrl.value]),
  queryFn: () => apiGet<EnvelopeBudgetSheetOut>('/envelope-budget/sheet'),
})

type IncomeEdit = {
  id: number | undefined
  name: string
  /** Amount in `planning_frequency` units (matches API `amount`). */
  amount_input: string
  planning_frequency: IncomePlanFreq
  envelope_id: number
  sort_order: number
  recurrence_id: number | null
  account_id: number | null
}

type ExpenseEdit = {
  id: number | undefined
  parentIndex: number | null
  name: string
  amount_input: string
  planning_frequency: PlanFreq
  envelope_id: number | null
  /** One-time lump transfer to envelope (base currency). */
  one_time_input: string
  sort_order: number
  recurrence_id: number | null
  /**
   * New row is a group shell (no envelope yet). Choosing an envelope clears this and makes a budget leaf.
   */
  isStructuralGroup?: boolean
}

const incomeRows = ref<IncomeEdit[]>([])
const expenseRows = ref<ExpenseEdit[]>([])

function toMonthly(amount: number, f: PlanFreq): number {
  if (f === 'monthly') return amount
  if (f === 'quarterly') return amount / 3
  return amount / 12
}

function fromMonthly(m: number, f: PlanFreq): string {
  if (f === 'monthly') return m.toFixed(2)
  if (f === 'quarterly') return (m * 3).toFixed(2)
  return (m * 12).toFixed(2)
}

function incomeToMonthlyEquiv(amount: number, f: IncomePlanFreq): number {
  if (f === 'monthly') return amount
  if (f === 'quarterly') return amount / 3
  if (f === 'yearly') return amount / 12
  return amount / 12 /* once: annual lump → monthly planning slice */
}

function incomeFromMonthlyEquiv(m: number, f: IncomePlanFreq): string {
  if (f === 'monthly') return m.toFixed(2)
  if (f === 'quarterly') return (m * 3).toFixed(2)
  if (f === 'yearly') return (m * 12).toFixed(2)
  return (m * 12).toFixed(2) /* once: show annual lump */
}

function parseIncomeFreq(s: string | undefined): IncomePlanFreq {
  const v = (s ?? 'monthly').toLowerCase()
  if (v === 'quarterly' || v === 'yearly' || v === 'once') return v
  return 'monthly'
}

function onIncomeFreqChange(row: IncomeEdit, newFreq: IncomePlanFreq): void {
  const m = incomeToMonthlyEquiv(Number(row.amount_input) || 0, row.planning_frequency)
  row.planning_frequency = newFreq
  row.amount_input = incomeFromMonthlyEquiv(m, newFreq)
}

function expensesFromApi(list: EnvelopeBudgetExpenseOut[]): ExpenseEdit[] {
  const sorted = [...list].sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
  const idToIdx = new Map(sorted.map((e, i) => [e.id, i]))
  const idsWithChildren = new Set<number>()
  for (const e of sorted) {
    if (e.parent_id != null) idsWithChildren.add(e.parent_id)
  }
  return sorted.map((e) => {
    const hasChildren = idsWithChildren.has(e.id)
    const isStructuralGroup =
      !hasChildren && e.envelope_id == null && (e.amount_monthly == null || String(e.amount_monthly) === '')
    return {
      id: e.id,
      parentIndex: e.parent_id == null ? null : idToIdx.get(e.parent_id) ?? null,
      name: e.name,
      amount_input: e.amount_monthly != null ? fromMonthly(Number(e.amount_monthly), e.planning_frequency as PlanFreq) : '',
      planning_frequency: (e.planning_frequency as PlanFreq) || 'monthly',
      envelope_id: e.envelope_id,
      one_time_input:
        e.one_time_transfer_amount != null && e.one_time_transfer_amount !== ''
          ? String(e.one_time_transfer_amount)
          : '',
      sort_order: e.sort_order,
      recurrence_id: e.recurrence_id,
      isStructuralGroup: isStructuralGroup || undefined,
    }
  })
}

/**
 * After PUT, the API returns structural rows with null amount; the sheet watcher would wipe in‑UI drafts.
 * Preserve local amount / one-time / frequency when both sides are still structural at the same preorder index.
 */
function mergeExpenseStructuralDrafts(prev: ExpenseEdit[], incoming: ExpenseEdit[]): ExpenseEdit[] {
  return incoming.map((inc, i) => {
    const p = prev[i]
    if (!p?.isStructuralGroup || !inc.isStructuralGroup) return inc
    const amt = p.amount_input?.trim() ?? ''
    const ott = p.one_time_input?.trim() ?? ''
    return {
      ...inc,
      amount_input: amt !== '' ? p.amount_input : inc.amount_input,
      one_time_input: ott !== '' ? p.one_time_input : inc.one_time_input,
      planning_frequency: p.planning_frequency,
    }
  })
}

/** >0 while applying server sheet to local rows — skips debounced autosave. */
const suppressSheetAutosave = ref(0)

const undistributedId = computed(() => envelopes.value?.find((e) => e.system_role === 'undistributed_income')?.id ?? null)

const baseCurrency = computed(() => (appSettings.value?.base_currency ?? 'EUR').toUpperCase())

const oneTimeModalOpen = ref(false)
const oneTimeLeafIndex = ref<number | null>(null)
const otAmount = ref('')
const otFrom = ref<number | null>(null)
const otTo = ref<number | null>(null)
const otDate = ref('')
const oneTimeSaving = ref(false)
const oneTimeError = ref<string | null>(null)

function openOneTimeModal(leafIndex: number): void {
  const row = expenseRows.value[leafIndex]
  if (!row || !isLeafExpense(leafIndex) || row.envelope_id == null) return
  const amt = Number(row.one_time_input)
  if (!(amt > 0)) return
  oneTimeLeafIndex.value = leafIndex
  otAmount.value = row.one_time_input.trim() || String(amt)
  otTo.value = row.envelope_id
  otFrom.value = undistributedId.value ?? envRows.value[0]?.env.id ?? null
  const start = dashboard.value?.planning_period_start
  otDate.value = start ? start.slice(0, 10) : new Date().toISOString().slice(0, 10)
  oneTimeError.value = null
  oneTimeModalOpen.value = true
}

function closeOneTimeModal(): void {
  oneTimeModalOpen.value = false
  oneTimeLeafIndex.value = null
  oneTimeError.value = null
}

async function confirmOneTimeTransfer(): Promise<void> {
  if (otFrom.value == null || otTo.value == null) {
    oneTimeError.value = 'Choose both envelopes.'
    return
  }
  if (otFrom.value === otTo.value) {
    oneTimeError.value = 'From and to envelopes must differ.'
    return
  }
  const amt = Number(otAmount.value)
  if (!(amt > 0)) {
    oneTimeError.value = 'Amount must be greater than zero.'
    return
  }
  const row = oneTimeLeafIndex.value != null ? expenseRows.value[oneTimeLeafIndex.value] : null
  oneTimeSaving.value = true
  oneTimeError.value = null
  try {
    await apiPost<TransactionOut>('/transactions/', {
      type: 'envelope_transfer',
      date: otDate.value,
      amount: String(amt.toFixed(6)),
      currency: baseCurrency.value,
      source_envelope_id: otFrom.value,
      envelope_id: otTo.value,
      notes: row?.name?.trim() ? `One-time budget: ${row.name.trim()}` : 'One-time budget transfer',
      account_id: null,
    })
    closeOneTimeModal()
    qc.invalidateQueries({ queryKey: ['transactions'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['budget-report-period-txs'] })
  } catch (e) {
    oneTimeError.value = e instanceof Error ? e.message : String(e)
  } finally {
    oneTimeSaving.value = false
  }
}

/** All envelopes in tree order; planned/spent zero when absent from dashboard slice. */
const allEnvelopeBudgetRows = computed(() =>
  dashboard.value
    ? orderAllEnvelopeDashboardRows(dashboard.value.envelope_budgets ?? [], envelopes.value ?? [])
    : [],
)

/** Envelope ids that have at least one child (for tree expand + leaf tx section). */
const envelopeIdsWithChildren = computed(() => {
  const s = new Set<number>()
  for (const e of envelopes.value ?? []) {
    if (e.parent_id != null) s.add(e.parent_id)
  }
  return s
})

function isLeafEnvelope(envId: number): boolean {
  return !envelopeIdsWithChildren.value.has(envId)
}

/** Parents user collapsed — descendants are hidden until expanded again. */
const collapsedTreeParents = ref<Set<number>>(new Set())

function toggleTreeBranch(envId: number): void {
  const next = new Set(collapsedTreeParents.value)
  if (next.has(envId)) next.delete(envId)
  else next.add(envId)
  collapsedTreeParents.value = next
}

function treeBranchCollapsed(envId: number): boolean {
  return collapsedTreeParents.value.has(envId)
}

function isDescendantOf(envId: number, ancestorId: number): boolean {
  const byId = new Map((envelopes.value ?? []).map((e) => [e.id, e]))
  let pid = byId.get(envId)?.parent_id ?? null
  while (pid != null) {
    if (pid === ancestorId) return true
    pid = byId.get(pid)?.parent_id ?? null
  }
  return false
}

/** Hide row if any collapsed ancestor sits above it in the tree. */
function envelopeRowVisibleInTree(envId: number): boolean {
  for (const collapsedId of collapsedTreeParents.value) {
    if (envId !== collapsedId && isDescendantOf(envId, collapsedId)) return false
  }
  return true
}

const visibleEnvelopeBudgetRows = computed(() =>
  allEnvelopeBudgetRows.value.filter((r) => envelopeRowVisibleInTree(r.budget.envelope_id)),
)

/** Leaf envelopes with transactions section expanded (default: none). */
const expandedTxEnvelopes = ref<Set<number>>(new Set())

function toggleTxSection(envId: number): void {
  const next = new Set(expandedTxEnvelopes.value)
  if (next.has(envId)) {
    next.delete(envId)
    clearEnvelopeTxVisible(envId)
  } else {
    next.add(envId)
    setEnvelopeTxVisibleDefault(envId)
  }
  expandedTxEnvelopes.value = next
}

function txSectionOpen(envId: number): boolean {
  return expandedTxEnvelopes.value.has(envId)
}

const { data: reportPeriodTransactions, isLoading: reportTxLoading } = useQuery({
  queryKey: computed(() => [
    'budget-report-period-txs',
    backendUrl.value,
    dashboard.value?.planning_period_start,
    dashboard.value?.planning_period_end,
  ]),
  queryFn: () => {
    const d = dashboard.value!
    return apiGet<TransactionListOut>(
      `/transactions/?date_from=${encodeURIComponent(d.planning_period_start)}&date_to=${encodeURIComponent(d.planning_period_end)}&limit=500`,
    )
  },
  enabled: computed(
    () =>
      (activeTab.value === 'report' || activeTab.value === 'worksheet') &&
      !!dashboard.value?.planning_period_start &&
      !!dashboard.value?.planning_period_end,
  ),
})

function transactionsTouchingEnvelope(envId: number): TransactionOut[] {
  const items = reportPeriodTransactions.value?.items ?? []
  return items.filter(
    (tx) => tx.envelope_id === envId || tx.source_envelope_id === envId,
  )
}

/** Newest first (planning period); tie-break by id. */
function sortedEnvelopeTransactions(envId: number): TransactionOut[] {
  return [...transactionsTouchingEnvelope(envId)].sort((a, b) => {
    const c = b.date.localeCompare(a.date)
    if (c !== 0) return c
    return b.id - a.id
  })
}

const TX_PAGE_SIZE = 20

/** Visible slice per envelope when the tx section is open (default 20 on open). */
const envelopeTxVisibleCount = ref<Map<number, number>>(new Map())

function setEnvelopeTxVisibleDefault(envId: number): void {
  const m = new Map(envelopeTxVisibleCount.value)
  m.set(envId, TX_PAGE_SIZE)
  envelopeTxVisibleCount.value = m
}

function clearEnvelopeTxVisible(envId: number): void {
  const m = new Map(envelopeTxVisibleCount.value)
  m.delete(envId)
  envelopeTxVisibleCount.value = m
}

function bumpEnvelopeTxVisible(envId: number): void {
  const m = new Map(envelopeTxVisibleCount.value)
  const cur = m.get(envId) ?? TX_PAGE_SIZE
  m.set(envId, cur + TX_PAGE_SIZE)
  envelopeTxVisibleCount.value = m
}

function visibleEnvelopeTransactions(envId: number): TransactionOut[] {
  const sorted = sortedEnvelopeTransactions(envId)
  const n = envelopeTxVisibleCount.value.get(envId) ?? TX_PAGE_SIZE
  return sorted.slice(0, n)
}

function envelopeTxHasMore(envId: number): boolean {
  const sorted = sortedEnvelopeTransactions(envId)
  const n = envelopeTxVisibleCount.value.get(envId) ?? TX_PAGE_SIZE
  return sorted.length > n
}

const reportTxTruncated = computed(
  () => (reportPeriodTransactions.value?.total ?? 0) > (reportPeriodTransactions.value?.items.length ?? 0),
)

function txTypeLabel(t: TransactionOut): string {
  if (t.type === 'envelope_transfer') return 'Env. transfer'
  return t.type.charAt(0).toUpperCase() + t.type.slice(1)
}

const categoryById = computed(() => {
  const m = new Map<number, CategoryOut>()
  for (const c of categories.value ?? []) m.set(c.id, c)
  return m
})

function txCategoryLabel(tx: TransactionOut): string {
  const id = tx.category_id
  if (id == null) return '—'
  const c = categoryById.value.get(id)
  if (!c) return `Category #${id}`
  return categoryLabel(c)
}

function txAmountClass(t: TransactionOut): string {
  if (t.type === 'transfer') return 'text-indigo-600 dark:text-indigo-400'
  if (t.type === 'envelope_transfer') return 'text-amber-600 dark:text-amber-400'
  return t.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'
}

const incomeTotal = computed(() =>
  incomeRows.value.reduce(
    (s, r) => s + incomeToMonthlyEquiv(Number(r.amount_input) || 0, r.planning_frequency),
    0,
  ),
)

function hasExpenseChildren(i: number): boolean {
  return expenseRows.value.some((r) => r.parentIndex === i)
}

/** Group row: has child lines and/or a new structural shell (no envelope yet). */
function expenseRowIsParent(i: number): boolean {
  const r = expenseRows.value[i]
  if (!r) return false
  if (hasExpenseChildren(i)) return true
  return !!r.isStructuralGroup
}

/** Budget leaf: carries envelope + planned amounts (not a structural-only group row). */
function isLeafExpense(i: number): boolean {
  return !expenseRowIsParent(i)
}

/** Red outline: real budget leaf missing envelope (not structural placeholders). */
function expenseEnvelopeMissing(i: number): boolean {
  const r = expenseRows.value[i]
  if (!r || hasExpenseChildren(i) || r.isStructuralGroup) return false
  return r.envelope_id == null
}

function onExpenseEnvelopeChange(i: number, ev: Event): void {
  const el = ev.target as HTMLSelectElement
  const raw = el.value
  const v = raw === '' || raw === 'null' ? null : Number(raw)
  const row = expenseRows.value[i]
  if (!row) return
  row.envelope_id = v
  if (row.isStructuralGroup && v != null) {
    row.isStructuralGroup = false
    if (!String(row.amount_input ?? '').trim()) row.amount_input = '0'
  }
}

const expenseMonthlyTotal = computed(() =>
  expenseRows.value.reduce((s, r, i) => {
    if (!isLeafExpense(i)) return s
    return s + toMonthly(Number(r.amount_input) || 0, r.planning_frequency)
  }, 0),
)

function depthOf(i: number): number {
  let d = 0
  let p = expenseRows.value[i]?.parentIndex
  while (p != null) {
    d++
    p = expenseRows.value[p]?.parentIndex ?? null
  }
  return d
}

const envelopeTransferTotals = computed(() => {
  const m = new Map<number, number>()
  for (let i = 0; i < expenseRows.value.length; i++) {
    const r = expenseRows.value[i]!
    if (!isLeafExpense(i)) continue
    if (r.envelope_id == null) continue
    const mo = toMonthly(Number(r.amount_input) || 0, r.planning_frequency)
    m.set(r.envelope_id, (m.get(r.envelope_id) ?? 0) + mo)
  }
  return m
})

/** Expense group rows (by index): collapsed ⇒ descendants hidden on worksheet. */
const collapsedExpenseParents = ref<Set<number>>(new Set())

/**
 * Flat list must be preorder (parent before descendants) for correct display and PUT `parent_index`.
 * New rows are often appended at the end, which breaks order when a second sibling group is added before leaves under the first.
 */
function reorderExpenseRowsInPreorder(rows: ExpenseEdit[]): {
  rows: ExpenseEdit[]
  oldToNew: Map<number, number>
} {
  const n = rows.length
  if (n === 0) return { rows: [], oldToNew: new Map() }

  const childrenByParent = new Map<number | null, number[]>()
  for (let i = 0; i < n; i++) {
    const p = rows[i]!.parentIndex
    const list = childrenByParent.get(p)
    if (list) list.push(i)
    else childrenByParent.set(p, [i])
  }

  const out: ExpenseEdit[] = []
  const oldToNew = new Map<number, number>()

  function visit(oldIdx: number) {
    oldToNew.set(oldIdx, out.length)
    out.push({ ...rows[oldIdx]! })
    const ch = childrenByParent.get(oldIdx)
    if (ch) for (const c of ch) visit(c)
  }

  const roots = childrenByParent.get(null) ?? []
  for (const r of roots) visit(r)

  for (const r of out) {
    if (r.parentIndex != null) r.parentIndex = oldToNew.get(r.parentIndex) ?? null
  }

  return { rows: out, oldToNew }
}

/** Apply preorder and keep collapsed-branch indices aligned with the new positions. */
function applyExpenseRowPreorder(rows: ExpenseEdit[]): ExpenseEdit[] {
  const { rows: ordered, oldToNew } = reorderExpenseRowsInPreorder(rows)
  const nextCollapsed = new Set<number>()
  for (const oldIdx of collapsedExpenseParents.value) {
    const ni = oldToNew.get(oldIdx)
    if (ni != null) nextCollapsed.add(ni)
  }
  collapsedExpenseParents.value = nextCollapsed
  return ordered
}

/** Apply server sheet to local income/expense rows (used by watcher + mount guard). */
function applyEnvelopeBudgetSheetToLocal(s: EnvelopeBudgetSheetOut): void {
  suppressSheetAutosave.value++
  try {
    const prevExpenses = expenseRows.value.map((r) => ({ ...r }))
    incomeRows.value = s.incomes.map((r: EnvelopeBudgetIncomeOut) => {
      const pf = parseIncomeFreq(r.planning_frequency)
      return {
        id: r.id,
        name: r.name,
        amount_input:
          r.amount != null && r.amount !== ''
            ? String(r.amount)
            : incomeFromMonthlyEquiv(Number(r.amount_monthly) || 0, pf),
        planning_frequency: pf,
        envelope_id: r.envelope_id,
        sort_order: r.sort_order,
        recurrence_id: r.recurrence_id,
        account_id: r.account_id,
      }
    })
    const fromApi = applyExpenseRowPreorder(expensesFromApi(s.expenses))
    expenseRows.value = mergeExpenseStructuralDrafts(prevExpenses, fromApi)
    remapWorksheetTxRowState(prevExpenses, expenseRows.value)
  } finally {
    nextTick(() => {
      suppressSheetAutosave.value--
    })
  }
}

watch(
  sheet,
  (s) => {
    if (!s) return
    applyEnvelopeBudgetSheetToLocal(s)
  },
  { immediate: true, flush: 'sync' },
)

/**
 * If the reactive `sheet` ref is still unset while the query client already has data (rare timing
 * on remount), hydrate once from the cache. When `sheet.value` exists, the sync watcher above already ran.
 */
onMounted(() => {
  if (sheet.value) return
  const cached = qc.getQueryData<EnvelopeBudgetSheetOut>([
    'envelope-budget-sheet',
    backendUrl.value,
  ])
  if (!cached) return
  if (incomeRows.value.length > 0 || expenseRows.value.length > 0) return
  applyEnvelopeBudgetSheetToLocal(cached)
})

function expenseAncestorChain(j: number): number[] {
  const chain: number[] = []
  let p = expenseRows.value[j]?.parentIndex
  while (p != null) {
    chain.push(p)
    p = expenseRows.value[p]?.parentIndex ?? null
  }
  return chain
}

function expenseRowVisibleOnSheet(i: number): boolean {
  for (const a of expenseAncestorChain(i)) {
    if (collapsedExpenseParents.value.has(a)) return false
  }
  return true
}

function toggleExpenseBranch(i: number): void {
  const next = new Set(collapsedExpenseParents.value)
  if (next.has(i)) next.delete(i)
  else next.add(i)
  collapsedExpenseParents.value = next
}

function expenseBranchCollapsed(i: number): boolean {
  return collapsedExpenseParents.value.has(i)
}

const visibleExpenseRows = computed(() =>
  expenseRows.value
    .map((row, index) => ({ row, index }))
    .filter(({ index }) => expenseRowVisibleOnSheet(index)),
)

function directChildExpenseIndices(parentIdx: number): number[] {
  const out: number[] = []
  expenseRows.value.forEach((r, i) => {
    if (r.parentIndex === parentIdx) out.push(i)
  })
  return out
}

function leafMonthlyAt(i: number): number {
  const r = expenseRows.value[i]!
  return toMonthly(Number(r.amount_input) || 0, r.planning_frequency)
}

/** Sum of monthly equivalents for all leaf descendants of `parentIdx`. */
function expenseParentMonthlyTotal(parentIdx: number): number {
  let sum = 0
  const stack = [...directChildExpenseIndices(parentIdx)]
  while (stack.length) {
    const j = stack.pop()!
    if (isLeafExpense(j)) sum += leafMonthlyAt(j)
    else stack.push(...directChildExpenseIndices(j))
  }
  return sum
}

function expenseParentOneTimeTotal(parentIdx: number): number {
  let sum = 0
  const stack = [...directChildExpenseIndices(parentIdx)]
  while (stack.length) {
    const j = stack.pop()!
    if (isLeafExpense(j)) {
      sum += Math.max(0, Number(expenseRows.value[j]!.one_time_input) || 0)
    } else {
      stack.push(...directChildExpenseIndices(j))
    }
  }
  return sum
}

function onExpenseFreqChange(row: ExpenseEdit, newFreq: PlanFreq): void {
  const m = toMonthly(Number(row.amount_input) || 0, row.planning_frequency)
  row.planning_frequency = newFreq
  row.amount_input = fromMonthly(m, newFreq)
}

/** Worksheet transaction panel: one open state per expense row (not per envelope — many lines can share an envelope). */
const expandedWorksheetTxRowIndices = ref<Set<number>>(new Set())

/** Pagination for worksheet tx table, keyed by expense row index. */
const worksheetTxVisibleCountByRow = ref<Map<number, number>>(new Map())

function setWorksheetTxVisibleDefaultRow(rowIndex: number): void {
  const m = new Map(worksheetTxVisibleCountByRow.value)
  m.set(rowIndex, TX_PAGE_SIZE)
  worksheetTxVisibleCountByRow.value = m
}

function clearWorksheetTxVisibleRow(rowIndex: number): void {
  const m = new Map(worksheetTxVisibleCountByRow.value)
  m.delete(rowIndex)
  worksheetTxVisibleCountByRow.value = m
}

function bumpWorksheetTxVisibleRow(rowIndex: number): void {
  const m = new Map(worksheetTxVisibleCountByRow.value)
  const cur = m.get(rowIndex) ?? TX_PAGE_SIZE
  m.set(rowIndex, cur + TX_PAGE_SIZE)
  worksheetTxVisibleCountByRow.value = m
}

function visibleWorksheetTransactions(rowIndex: number, envId: number): TransactionOut[] {
  const sorted = sortedEnvelopeTransactions(envId)
  const n = worksheetTxVisibleCountByRow.value.get(rowIndex) ?? TX_PAGE_SIZE
  return sorted.slice(0, n)
}

function worksheetTxHasMoreForRow(rowIndex: number, envId: number): boolean {
  const sorted = sortedEnvelopeTransactions(envId)
  const n = worksheetTxVisibleCountByRow.value.get(rowIndex) ?? TX_PAGE_SIZE
  return sorted.length > n
}

function toggleWorksheetTxRow(rowIndex: number): void {
  const next = new Set(expandedWorksheetTxRowIndices.value)
  if (next.has(rowIndex)) {
    next.delete(rowIndex)
    clearWorksheetTxVisibleRow(rowIndex)
  } else {
    next.add(rowIndex)
    setWorksheetTxVisibleDefaultRow(rowIndex)
  }
  expandedWorksheetTxRowIndices.value = next
}

function worksheetTxRowOpen(rowIndex: number): boolean {
  return expandedWorksheetTxRowIndices.value.has(rowIndex)
}

function worksheetTxToggleTitle(rowIndex: number, envId: number): string {
  const n = transactionsTouchingEnvelope(envId).length
  return worksheetTxRowOpen(rowIndex)
    ? `Collapse: hide ${n} planning-period transaction(s) for this envelope.`
    : `Expand: show ${n} planning-period transaction(s) for this envelope.`
}

/** After sheet reload or row reorder, keep expansion tied to expense line id. */
function remapWorksheetTxRowState(prev: ExpenseEdit[], nextRows: ExpenseEdit[]): void {
  const nextExp = new Set<number>()
  const nextVis = new Map<number, number>()
  for (const oldIdx of expandedWorksheetTxRowIndices.value) {
    const id = prev[oldIdx]?.id
    if (id == null) continue
    const nidx = nextRows.findIndex((r) => r.id === id)
    if (nidx >= 0) nextExp.add(nidx)
  }
  for (const [oldIdx, vis] of worksheetTxVisibleCountByRow.value) {
    const id = prev[oldIdx]?.id
    if (id == null) continue
    const nidx = nextRows.findIndex((r) => r.id === id)
    if (nidx >= 0) nextVis.set(nidx, vis)
  }
  expandedWorksheetTxRowIndices.value = nextExp
  worksheetTxVisibleCountByRow.value = nextVis
}

const saveError = ref<string | null>(null)
const autosaveState = ref<'idle' | 'saving' | 'saved'>('idle')
let autosaveTimer: ReturnType<typeof setTimeout> | null = null
let autosaveSavedClearTimer: ReturnType<typeof setTimeout> | null = null

function clearAutosaveTimers(): void {
  if (autosaveTimer != null) {
    clearTimeout(autosaveTimer)
    autosaveTimer = null
  }
  if (autosaveSavedClearTimer != null) {
    clearTimeout(autosaveSavedClearTimer)
    autosaveSavedClearTimer = null
  }
}

function buildPutPayload() {
  const inc = incomeRows.value.map((r, i) => ({
    id: r.id,
    name: r.name.trim() || 'Income',
    envelope_id: r.envelope_id,
    sort_order: i,
    planning_frequency: r.planning_frequency,
    amount: String(Math.max(0, Number(r.amount_input) || 0).toFixed(6)),
  }))
  const exp: {
    id?: number
    parent_index: number | null
    name: string
    amount_monthly: string | null
    planning_frequency: PlanFreq
    envelope_id: number | null
    one_time_transfer_amount: string | null
    sort_order: number
  }[] = []
  for (let i = 0; i < expenseRows.value.length; i++) {
    const r = expenseRows.value[i]!
    const hasChild = expenseRows.value.some((x) => x.parentIndex === i)
    const structural = !!r.isStructuralGroup && !hasChild
    let amount_monthly: string | null = null
    let env_id: number | null = null
    let ott: string | null = null
    if (!hasChild && !structural) {
      amount_monthly = String(toMonthly(Number(r.amount_input) || 0, r.planning_frequency).toFixed(6))
      env_id = r.envelope_id
      const o = Number(r.one_time_input)
      ott = o > 0 ? String(o.toFixed(6)) : null
    }
    exp.push({
      id: r.id,
      parent_index: r.parentIndex,
      name: r.name.trim() || 'Expense',
      amount_monthly,
      planning_frequency: r.planning_frequency,
      envelope_id: env_id,
      one_time_transfer_amount: ott,
      sort_order: i,
    })
  }
  return { incomes: inc, expenses: exp }
}

/** Expense leaves must have an envelope before we PUT (server + UI agree). */
function worksheetExpensesReadyToPersist(): boolean {
  for (let i = 0; i < expenseRows.value.length; i++) {
    const r = expenseRows.value[i]!
    const hasChild = expenseRows.value.some((x) => x.parentIndex === i)
    const structural = !!r.isStructuralGroup && !hasChild
    if (hasChild || structural) continue
    if (r.envelope_id == null) return false
  }
  return true
}

async function persistSheetToServer(): Promise<void> {
  if (!worksheetExpensesReadyToPersist()) return
  const body = buildPutPayload()
  const out = await apiPut<EnvelopeBudgetSheetOut>('/envelope-budget/sheet', body)
  qc.setQueryData(['envelope-budget-sheet', backendUrl.value], out)
  await qc.invalidateQueries({ queryKey: ['dashboard'] })
}

function scheduleAutosave(): void {
  if (activeTab.value !== 'worksheet') return
  if (suppressSheetAutosave.value > 0) return
  if (sheet.value == null) return
  if (autosaveTimer != null) clearTimeout(autosaveTimer)
  autosaveTimer = setTimeout(() => {
    autosaveTimer = null
    void runAutosave()
  }, 900)
}

async function runAutosave(): Promise<void> {
  if (activeTab.value !== 'worksheet') return
  if (suppressSheetAutosave.value > 0) return
  if (sheet.value == null) return
  if (!worksheetExpensesReadyToPersist()) {
    autosaveState.value = 'idle'
    saveError.value = null
    return
  }
  autosaveState.value = 'saving'
  saveError.value = null
  try {
    await persistSheetToServer()
    autosaveState.value = 'saved'
    if (autosaveSavedClearTimer != null) clearTimeout(autosaveSavedClearTimer)
    autosaveSavedClearTimer = setTimeout(() => {
      autosaveSavedClearTimer = null
      if (autosaveState.value === 'saved') autosaveState.value = 'idle'
    }, 2500)
  } catch (e) {
    autosaveState.value = 'idle'
    saveError.value = e instanceof Error ? e.message : String(e)
  }
}

watch(
  [incomeRows, expenseRows, activeTab],
  () => {
    scheduleAutosave()
  },
  { deep: true },
)

async function flushWorksheetIfDirty(): Promise<void> {
  clearAutosaveTimers()
  if (suppressSheetAutosave.value > 0 || sheet.value == null) return
  if (!worksheetExpensesReadyToPersist()) return
  autosaveState.value = 'saving'
  saveError.value = null
  try {
    await persistSheetToServer()
    autosaveState.value = 'idle'
  } catch (e) {
    autosaveState.value = 'idle'
    saveError.value = e instanceof Error ? e.message : String(e)
  }
}

watch(activeTab, (_t, prev) => {
  if (prev === 'worksheet') void flushWorksheetIfDirty()
})

onUnmounted(() => {
  clearAutosaveTimers()
  if (activeTab.value === 'worksheet') void flushWorksheetIfDirty()
})

const publishIncomeOpen = ref(false)
const publishExpenseOpen = ref(false)
const publishIncomeId = ref<number | null>(null)
const publishExpenseId = ref<number | null>(null)
const pubAccountId = ref<number | null>(null)
const pubNextDue = ref(new Date().toISOString().slice(0, 10))
const pubSourceEnv = ref<number | null>(null)
const pubSince = ref(new Date().toISOString().slice(0, 10))
const publishPending = ref(false)

function openPublishIncome(row: IncomeEdit) {
  if (!row.id || row.planning_frequency !== 'monthly') return
  publishIncomeId.value = row.id
  pubAccountId.value = row.account_id ?? accounts.value?.[0]?.id ?? null
  publishIncomeOpen.value = true
}

const publishExpenseRow = computed(() => {
  const id = publishExpenseId.value
  if (id == null) return null
  return expenseRows.value.find((r) => r.id === id) ?? null
})

const publishExpenseMonthlyAmount = computed(() => {
  const row = publishExpenseRow.value
  if (!row) return 0
  return toMonthly(Number(row.amount_input) || 0, row.planning_frequency)
})

function publishExpenseTargetEnvelopeLabel(): string {
  const row = publishExpenseRow.value
  if (row?.envelope_id == null) return '—'
  const env = envelopes.value?.find((e) => e.id === row.envelope_id)
  return env ? envelopeLabel(env) : `#${row.envelope_id}`
}

function openPublishExpense(i: number) {
  const row = expenseRows.value[i]
  if (!row?.id || !isLeafExpense(i)) return
  publishExpenseId.value = row.id
  pubSourceEnv.value = undistributedId.value
  const start = dashboard.value?.planning_period_start
  pubSince.value = start ? start.slice(0, 10) : new Date().toISOString().slice(0, 10)
  publishExpenseOpen.value = true
}

async function confirmPublishIncome() {
  if (!publishIncomeId.value || pubAccountId.value == null) return
  publishPending.value = true
  try {
    await apiPost(`/envelope-budget/incomes/${publishIncomeId.value}/publish`, {
      account_id: pubAccountId.value,
      frequency: 'monthly',
      next_due_date: pubNextDue.value,
      end_date: null,
    })
    publishIncomeOpen.value = false
    qc.invalidateQueries({ queryKey: ['envelope-budget-sheet'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['transactions'] })
  } finally {
    publishPending.value = false
  }
}

async function confirmPublishExpense() {
  if (!publishExpenseId.value || pubSourceEnv.value == null) return
  publishPending.value = true
  try {
    await apiPost(`/envelope-budget/expenses/${publishExpenseId.value}/publish`, {
      source_envelope_id: pubSourceEnv.value,
      since_date: pubSince.value,
    })
    publishExpenseOpen.value = false
    qc.invalidateQueries({ queryKey: ['envelope-budget-sheet'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['transactions'] })
  } finally {
    publishPending.value = false
  }
}

function addIncome() {
  const eid = undistributedId.value ?? envelopes.value?.[0]?.id ?? 0
  incomeRows.value.push({
    id: undefined,
    name: '',
    amount_input: '0',
    planning_frequency: 'monthly',
    envelope_id: eid,
    sort_order: incomeRows.value.length,
    recurrence_id: null,
    account_id: null,
  })
}

function addExpenseRoot() {
  const prevSnap = expenseRows.value.map((r) => ({ ...r }))
  expenseRows.value.push({
    id: undefined,
    parentIndex: null,
    name: '',
    amount_input: '',
    planning_frequency: 'monthly',
    envelope_id: null,
    one_time_input: '',
    sort_order: expenseRows.value.length,
    recurrence_id: null,
    isStructuralGroup: true,
  })
  expenseRows.value = applyExpenseRowPreorder(expenseRows.value)
  remapWorksheetTxRowState(prevSnap, expenseRows.value)
}

function addExpenseChild(parentIdx: number) {
  const prevSnap = expenseRows.value.map((r) => ({ ...r }))
  expenseRows.value.push({
    id: undefined,
    parentIndex: parentIdx,
    name: '',
    amount_input: '',
    planning_frequency: 'monthly',
    envelope_id: null,
    one_time_input: '',
    sort_order: expenseRows.value.length,
    recurrence_id: null,
    isStructuralGroup: true,
  })
  expenseRows.value = applyExpenseRowPreorder(expenseRows.value)
  remapWorksheetTxRowState(prevSnap, expenseRows.value)
}

function removeExpenseSimple(i: number) {
  const prevSnap = expenseRows.value.map((r) => ({ ...r }))
  const kill = new Set<number>()
  function mark(j: number) {
    kill.add(j)
    expenseRows.value.forEach((r, idx) => {
      if (r.parentIndex === j) mark(idx)
    })
  }
  mark(i)
  const kept: ExpenseEdit[] = []
  const oldToNew = new Map<number, number>()
  expenseRows.value.forEach((r, idx) => {
    if (!kill.has(idx)) {
      oldToNew.set(idx, kept.length)
      kept.push({ ...r })
    }
  })
  kept.forEach((r) => {
    if (r.parentIndex != null) r.parentIndex = oldToNew.get(r.parentIndex) ?? null
  })
  expenseRows.value = applyExpenseRowPreorder(kept)
  remapWorksheetTxRowState(prevSnap, expenseRows.value)
}

const envRows = computed(() => flattenEnvelopesTree(envelopes.value ?? []))

const publishExpenseSourceEnvelopeLabel = computed(() => {
  const id = pubSourceEnv.value
  if (id == null) return '—'
  const hit = envRows.value.find((x) => x.env.id === id)
  return hit ? indentedEnvelopeOptionLabel(hit.depth, hit.env) : `#${id}`
})

function fmt(amount: string | number): string {
  return new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(amount))
}

function planningPeriodRangeLabel(startIso: string, endIso: string): string {
  const d0 = new Date(startIso + 'T12:00:00')
  const d1 = new Date(endIso + 'T12:00:00')
  const sameYear = d0.getFullYear() === d1.getFullYear()
  const optStart: Intl.DateTimeFormatOptions = {
    month: 'short',
    day: 'numeric',
    ...(sameYear ? {} : { year: 'numeric' }),
  }
  const optEnd: Intl.DateTimeFormatOptions = { month: 'short', day: 'numeric', year: 'numeric' }
  return `${new Intl.DateTimeFormat(undefined, optStart).format(d0)} – ${new Intl.DateTimeFormat(undefined, optEnd).format(d1)}`
}

const progressColor = (pct: number) => pct >= 100 ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-emerald-500'
const progressBg = (pct: number) => pct >= 100 ? 'bg-red-100 dark:bg-red-900/20' : pct >= 80 ? 'bg-amber-100 dark:bg-amber-900/20' : 'bg-emerald-100 dark:bg-emerald-900/20'

const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm text-gray-900 dark:text-gray-100'
const btnPrimary = 'flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50'
const btnOutline = 'px-3 py-1.5 rounded-lg border border-gray-200 dark:border-gray-700 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800'
const thSheet = 'text-left text-[11px] font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400 px-3 py-2.5 border-b border-gray-100 dark:border-gray-800 bg-gray-50/80 dark:bg-gray-800/50'
/** Visual break between row actions (after Frequency) and one-time transfer columns. */
const tdSepBeforeOneTime = 'border-l-2 border-gray-200 dark:border-gray-600 pl-3'
/** Expense worksheet: consistent row height + vertical centering. */
const exTd = 'px-3 py-2 align-middle'
const exNumTd = `${exTd} text-right tabular-nums`
const exInput =
  'w-full h-10 min-h-10 rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 text-sm text-gray-900 dark:text-gray-100 box-border'
const exNumRead =
  'flex h-10 min-h-10 w-full items-center justify-end tabular-nums text-gray-600 dark:text-gray-400'
const exBtnRow = 'flex h-10 min-h-10 items-center justify-end gap-1.5 flex-nowrap'
const exActBtn =
  'inline-flex h-9 shrink-0 items-center rounded-lg border border-gray-200 dark:border-gray-700 px-2 text-xs font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 disabled:pointer-events-none disabled:opacity-40'
const rowParent = 'bg-gray-100/90 dark:bg-gray-800/70'
const rowLeaf = 'bg-white dark:bg-gray-900'
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="shrink-0 px-4 sm:px-6 pt-6 pb-0 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-800">
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div class="flex items-center gap-3">
          <PiggyBank class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
          <h1 class="text-2xl font-bold tracking-tight">Envelope budget</h1>
          <div class="relative inline-flex group">
            <button
              type="button"
              class="rounded-lg p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              aria-label="How the envelope budget worksheet works"
            >
              <Info class="w-5 h-5" aria-hidden="true" />
            </button>
            <div
              role="tooltip"
              class="pointer-events-none invisible absolute left-0 top-full z-50 mt-2 w-[min(22rem,calc(100vw-3rem))] rounded-xl border border-gray-200 bg-white p-3 text-xs leading-relaxed text-gray-700 shadow-lg opacity-0 transition-opacity duration-150 group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-200"
            >
              Changes save automatically when every budget line has an envelope. Grey rows are groups (add <strong class="font-medium text-gray-900 dark:text-gray-100">+ Sub</strong> or choose an envelope to make a line). Amount defaults to 0 for new lines. One-time is planned only until you <span class="font-medium text-gray-900 dark:text-gray-100">Post transfer</span>. Recurring still uses Save in Actions.
            </div>
          </div>
        </div>
        <RouterLink to="/category-budget" class="text-sm text-indigo-600 dark:text-indigo-400 hover:underline">
          Category budget →
        </RouterLink>
      </div>
      <nav class="flex gap-1 -mb-px">
        <button type="button" @click="activeTab = 'worksheet'"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="activeTab === 'worksheet' ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400' : 'border-transparent text-gray-500 hover:text-gray-700'">
          <PiggyBank class="w-4 h-4" /> Worksheet
        </button>
        <button type="button" @click="activeTab = 'report'"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="activeTab === 'report' ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400' : 'border-transparent text-gray-500 hover:text-gray-700'">
          <BarChart3 class="w-4 h-4" /> vs Actual
        </button>
      </nav>
    </div>

    <div class="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-6 space-y-6">
      <template v-if="activeTab === 'worksheet'">
        <!-- Prefer cached `sheet` when present (TanStack Query v5: `isLoading` can be true during refetch while data exists). -->
        <template v-if="sheet">
          <div class="flex flex-wrap items-center gap-3">
            <div class="flex flex-wrap gap-2 items-center">
              <span v-if="autosaveState === 'saving'" class="inline-flex items-center gap-1 text-xs text-gray-500">
                <Loader class="w-3.5 h-3.5 animate-spin" /> Saving…
              </span>
              <span v-else-if="autosaveState === 'saved'" class="text-xs text-emerald-600 dark:text-emerald-400">Saved</span>
              <p v-if="saveError" class="text-sm text-red-500">{{ saveError }}</p>
            </div>
          </div>

          <!-- Income -->
          <div class="rounded-2xl border border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-sm overflow-hidden">
            <div class="px-5 py-3 border-b border-gray-100 dark:border-gray-800 bg-indigo-50/40 dark:bg-indigo-950/20">
              <h2 class="text-sm font-bold uppercase tracking-wide text-gray-700 dark:text-gray-200">Income</h2>
              <p class="text-xs text-gray-500 mt-0.5">Expected inflows and which envelope they land in first.</p>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-sm min-w-[640px]">
                <thead>
                  <tr>
                    <th :class="thSheet">Source</th>
                    <th :class="thSheet + ' w-36'">Frequency</th>
                    <th :class="thSheet + ' w-32 text-right'">Amount</th>
                    <th :class="thSheet + ' min-w-[12rem]'">Envelope</th>
                    <th :class="thSheet + ' w-36'"></th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
                  <tr v-for="(row, i) in incomeRows" :key="'inc'+i" class="align-middle hover:bg-gray-50/80 dark:hover:bg-gray-800/40">
                    <td :class="exTd">
                      <input v-model="row.name" placeholder="e.g. Employment" :class="exInput" />
                    </td>
                    <td :class="exTd">
                      <select
                        :class="exInput"
                        :value="row.planning_frequency"
                        @change="onIncomeFreqChange(row, ($event.target as HTMLSelectElement).value as IncomePlanFreq)"
                      >
                        <option value="monthly">Monthly</option>
                        <option value="quarterly">Quarterly</option>
                        <option value="yearly">Yearly</option>
                        <option value="once">Once / year</option>
                      </select>
                    </td>
                    <td :class="exTd">
                      <input v-model="row.amount_input" type="number" step="0.01" min="0" :class="exInput + ' font-mono text-right'" />
                    </td>
                    <td :class="exTd">
                      <select v-model.number="row.envelope_id" :class="exInput">
                        <option v-for="{ env, depth } in envRows" :key="env.id" :value="env.id">{{ indentedEnvelopeOptionLabel(depth, env) }}</option>
                      </select>
                    </td>
                    <td :class="exTd">
                      <div class="flex h-10 min-h-10 items-center">
                        <button
                          v-if="row.id && row.planning_frequency === 'monthly'"
                          type="button"
                          :class="exActBtn"
                          title="Create recurring bank income (monthly lines only)"
                          @click="openPublishIncome(row)"
                        >
                          Save…
                        </button>
                        <span v-else-if="row.id" class="text-[11px] leading-none text-gray-400">Save: monthly only</span>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="px-4 py-3 border-t border-gray-100 dark:border-gray-800 bg-gray-50/30 dark:bg-gray-800/20">
              <button type="button" :class="btnOutline" @click="addIncome"><Plus class="w-4 h-4 inline" /> Add income line</button>
            </div>
          </div>

          <!-- Expenses -->
          <div class="rounded-2xl border border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-sm overflow-hidden">
            <div class="px-5 py-3 border-b border-gray-100 dark:border-gray-800 bg-indigo-50/40 dark:bg-indigo-950/20">
              <h2 class="text-sm font-bold uppercase tracking-wide text-gray-700 dark:text-gray-200">Expenses</h2>
              <p class="text-xs text-gray-500 mt-0.5">
                Groups (grey) roll up leaves. The <strong class="font-medium text-gray-600 dark:text-gray-300">one-time</strong> amount is saved with your plan automatically. Use <strong class="font-medium text-gray-600 dark:text-gray-300">Post transfer</strong> in the last column only when you want to book a real envelope transfer (confirmation dialog). Recurring lines use <strong class="font-medium text-gray-600 dark:text-gray-300">Save</strong> in Actions to create the monthly recurrence.
              </p>
            </div>
            <div class="overflow-x-auto">
              <table class="w-full text-sm min-w-[64rem]">
                <thead>
                  <tr>
                    <th :class="thSheet + ' w-10'"></th>
                    <th :class="thSheet">Expense</th>
                    <th :class="thSheet + ' min-w-[10rem]'">Envelope</th>
                    <th :class="thSheet + ' w-9 px-1'" aria-label="Planning period transactions"></th>
                    <th :class="thSheet + ' w-28 text-right'">Yearly</th>
                    <th :class="thSheet + ' w-28 text-right'">Quarterly</th>
                    <th :class="thSheet + ' w-28 text-right'">Monthly</th>
                    <th :class="thSheet + ' w-36'">Frequency</th>
                    <th :class="thSheet + ' w-44'">Actions</th>
                    <th :class="[thSheet, 'w-32 text-right', tdSepBeforeOneTime]" title="Planned lump — saved automatically; Post transfer posts a real movement">One-time</th>
                    <th :class="thSheet + ' w-24'"></th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-gray-100 dark:divide-gray-800">
                  <template v-for="{ row, index: i } in visibleExpenseRows" :key="'exp'+i">
                    <tr
                      :class="[
                        hasExpenseChildren(i) || row.isStructuralGroup ? rowParent : rowLeaf,
                        'align-middle',
                      ]"
                    >
                      <td class="w-10 align-middle px-1 py-0">
                        <div class="flex h-10 min-h-10 items-center justify-center">
                          <button
                            v-if="hasExpenseChildren(i)"
                            type="button"
                            class="rounded-md p-1 text-gray-500 hover:bg-gray-200/80 dark:hover:bg-gray-700"
                            :aria-expanded="!expenseBranchCollapsed(i)"
                            @click="toggleExpenseBranch(i)"
                          >
                            <ChevronRight v-if="expenseBranchCollapsed(i)" class="h-4 w-4" />
                            <ChevronDown v-else class="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                      <td :class="exTd" :style="{ paddingLeft: `${12 + depthOf(i) * 14}px` }">
                        <input
                          v-model="row.name"
                          placeholder="Group or line name"
                          :class="[
                            exInput,
                            hasExpenseChildren(i) || row.isStructuralGroup
                              ? 'font-semibold !border-transparent bg-transparent dark:!border-transparent dark:bg-transparent'
                              : '',
                          ]"
                        />
                      </td>
                      <td :class="exTd + ' text-gray-500'">
                        <template v-if="!hasExpenseChildren(i)">
                          <select
                            :class="[
                              exInput,
                              expenseEnvelopeMissing(i)
                                ? 'border-red-500 dark:border-red-500 ring-1 ring-red-500/35'
                                : '',
                            ]"
                            :value="row.envelope_id ?? ''"
                            @change="onExpenseEnvelopeChange(i, $event)"
                          >
                            <option value="">Choose envelope…</option>
                            <option v-for="{ env, depth } in envRows" :key="env.id" :value="env.id">{{ indentedEnvelopeOptionLabel(depth, env) }}</option>
                          </select>
                        </template>
                        <span v-else class="flex h-10 min-h-10 items-center text-xs">—</span>
                      </td>
                      <td class="w-9 px-1 py-2 align-middle text-center">
                        <div class="flex h-10 min-h-10 items-center justify-center">
                          <button
                            v-if="isLeafExpense(i) && row.envelope_id != null"
                            type="button"
                            class="rounded-md p-1.5 text-gray-500 hover:bg-gray-200/80 dark:hover:bg-gray-700 dark:text-gray-400"
                            :title="worksheetTxToggleTitle(i, row.envelope_id!)"
                            :aria-expanded="worksheetTxRowOpen(i)"
                            aria-label="Toggle planning-period transactions for this expense line"
                            @click="toggleWorksheetTxRow(i)"
                          >
                            <ChevronDown v-if="!worksheetTxRowOpen(i)" class="h-4 w-4" />
                            <ChevronUp v-else class="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                      <!-- Parent rollups (rows that have child lines only) -->
                      <template v-if="hasExpenseChildren(i)">
                        <td :class="exNumTd + ' font-semibold text-gray-800 dark:text-gray-100'">
                          <div class="flex h-10 min-h-10 w-full items-center justify-end font-semibold tabular-nums">
                            {{ fmt(expenseParentMonthlyTotal(i) * 12) }}
                          </div>
                        </td>
                        <td :class="exNumTd + ' font-semibold text-gray-800 dark:text-gray-100'">
                          <div class="flex h-10 min-h-10 w-full items-center justify-end font-semibold tabular-nums">
                            {{ fmt(expenseParentMonthlyTotal(i) * 3) }}
                          </div>
                        </td>
                        <td :class="exNumTd + ' font-semibold text-gray-800 dark:text-gray-100'">
                          <div class="flex h-10 min-h-10 w-full items-center justify-end font-semibold tabular-nums">
                            {{ fmt(expenseParentMonthlyTotal(i)) }}
                          </div>
                        </td>
                        <td :class="exTd + ' text-xs text-gray-400'">
                          <div class="flex h-10 min-h-10 items-center">Auto</div>
                        </td>
                      </template>
                      <!-- Leaf editors -->
                      <template v-else>
                        <td :class="exNumTd">
                          <span v-if="row.planning_frequency === 'yearly'" class="block w-full">
                            <input v-model="row.amount_input" type="number" step="0.01" min="0" :class="exInput + ' font-mono text-right'" />
                          </span>
                          <span v-else :class="exNumRead">{{ fmt(toMonthly(Number(row.amount_input) || 0, row.planning_frequency) * 12) }}</span>
                        </td>
                        <td :class="exNumTd">
                          <span v-if="row.planning_frequency === 'quarterly'" class="block w-full">
                            <input v-model="row.amount_input" type="number" step="0.01" min="0" :class="exInput + ' font-mono text-right'" />
                          </span>
                          <span v-else :class="exNumRead">{{ fmt(toMonthly(Number(row.amount_input) || 0, row.planning_frequency) * 3) }}</span>
                        </td>
                        <td :class="exNumTd">
                          <span v-if="row.planning_frequency === 'monthly'" class="block w-full">
                            <input v-model="row.amount_input" type="number" step="0.01" min="0" :class="exInput + ' font-mono text-right'" />
                          </span>
                          <span v-else :class="exNumRead">{{ fmt(toMonthly(Number(row.amount_input) || 0, row.planning_frequency)) }}</span>
                        </td>
                        <td :class="exTd">
                          <select
                            :class="exInput"
                            :value="row.planning_frequency"
                            @change="onExpenseFreqChange(row, ($event.target as HTMLSelectElement).value as PlanFreq)"
                          >
                            <option value="monthly">Monthly</option>
                            <option value="quarterly">Quarterly</option>
                            <option value="yearly">Yearly</option>
                          </select>
                        </td>
                      </template>
                      <td :class="exTd">
                        <div :class="exBtnRow">
                          <button type="button" :class="exActBtn" @click="addExpenseChild(i)">+ Sub</button>
                          <button
                            v-if="row.id && isLeafExpense(i)"
                            type="button"
                            :class="exActBtn"
                            title="Recurring monthly envelope transfer"
                            @click="openPublishExpense(i)"
                          >
                            Save
                          </button>
                          <button
                            type="button"
                            class="inline-flex h-9 shrink-0 items-center rounded-lg px-2 text-xs font-medium text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20"
                            @click="removeExpenseSimple(i)"
                          >
                            Remove
                          </button>
                        </div>
                      </td>
                      <template v-if="hasExpenseChildren(i)">
                        <td :class="[exNumTd, 'font-semibold text-gray-800 dark:text-gray-100', tdSepBeforeOneTime]">
                          <div class="flex h-10 min-h-10 w-full items-center justify-end font-semibold tabular-nums">
                            {{ fmt(expenseParentOneTimeTotal(i)) }}
                          </div>
                        </td>
                        <td class="px-2 py-2 align-middle"></td>
                      </template>
                      <template v-else>
                        <td :class="exTd + ' ' + tdSepBeforeOneTime">
                          <input
                            v-model="row.one_time_input"
                            type="number"
                            step="0.01"
                            min="0"
                            placeholder="0"
                            :class="exInput + ' font-mono text-right'"
                            title="Planned one-time amount (base currency); saves automatically with the worksheet"
                          />
                        </td>
                        <td class="px-2 py-2 align-middle">
                          <div class="flex h-10 min-h-10 items-center justify-start">
                            <button
                              v-if="row.envelope_id != null"
                              type="button"
                              :class="exActBtn"
                              :disabled="!(Number(row.one_time_input) > 0)"
                              title="Create a one-time envelope transfer transaction (optional)"
                              @click="openOneTimeModal(i)"
                            >
                              Post transfer
                            </button>
                          </div>
                        </td>
                      </template>
                    </tr>
                    <tr
                      v-if="isLeafExpense(i) && row.envelope_id != null && worksheetTxRowOpen(i)"
                      class="bg-white dark:bg-gray-900"
                    >
                      <td class="w-10 border-b border-gray-100 p-0 align-top dark:border-gray-800"></td>
                      <td
                        colspan="3"
                        class="border-b border-gray-100 px-3 py-2 align-top dark:border-gray-800"
                        :style="{ paddingLeft: `${12 + depthOf(i) * 14}px` }"
                      >
                        <p class="text-xs font-medium text-gray-500 mb-2">Transactions in the planning period for this envelope</p>
                        <div v-if="reportPeriodTransactions == null && reportTxLoading" class="text-xs text-gray-400">Loading…</div>
                        <div v-else-if="transactionsTouchingEnvelope(row.envelope_id!).length === 0" class="text-xs text-gray-500">No matching transactions.</div>
                        <template v-else>
                          <table class="w-full table-fixed text-xs">
                            <thead>
                              <tr class="text-left text-gray-400 border-b border-gray-200 dark:border-gray-600">
                                <th class="w-[5.25rem] pb-1.5 pr-1 font-medium">Date</th>
                                <th class="w-[4.5rem] pb-1.5 pr-1 font-medium">Type</th>
                                <th class="min-w-0 pb-1.5 pr-1 font-medium">Category</th>
                                <th class="w-16 pb-1.5 pr-1 text-right font-medium">Amt</th>
                                <th class="pb-1.5 pl-1 font-medium">Notes</th>
                              </tr>
                            </thead>
                            <tbody>
                              <tr v-for="tx in visibleWorksheetTransactions(i, row.envelope_id!)" :key="tx.id" class="border-b border-gray-100 dark:border-gray-700/80">
                                <td class="py-1 pr-1 tabular-nums whitespace-nowrap">{{ tx.date }}</td>
                                <td class="py-1 pr-1 truncate" :title="txTypeLabel(tx)">{{ txTypeLabel(tx) }}</td>
                                <td class="min-w-0 py-1 pr-1 truncate" :title="txCategoryLabel(tx)">{{ txCategoryLabel(tx) }}</td>
                                <td class="py-1 pr-1 text-right tabular-nums font-medium" :class="txAmountClass(tx)">{{ fmt(tx.amount) }}</td>
                                <td class="py-1 pl-1 truncate" :title="tx.notes ?? ''">{{ tx.notes || '—' }}</td>
                              </tr>
                            </tbody>
                          </table>
                          <button
                            v-if="worksheetTxHasMoreForRow(i, row.envelope_id!)"
                            type="button"
                            class="mt-2 text-xs text-indigo-600 dark:text-indigo-400 hover:underline"
                            @click="bumpWorksheetTxVisibleRow(i)"
                          >
                            Show more
                          </button>
                        </template>
                      </td>
                      <td colspan="7" class="border-b border-gray-100 p-0 align-top dark:border-gray-800"></td>
                    </tr>
                  </template>
                </tbody>
              </table>
            </div>
            <div class="px-4 py-3 border-t border-gray-100 dark:border-gray-800 bg-gray-50/30 dark:bg-gray-800/20 flex flex-wrap gap-2">
              <button type="button" :class="btnOutline" @click="addExpenseRoot"><Plus class="w-4 h-4 inline" /> Add top-level group</button>
            </div>
          </div>

          <!-- Summary -->
          <div class="rounded-2xl border border-gray-100 dark:border-gray-800 bg-gradient-to-br from-white to-gray-50 dark:from-gray-900 dark:to-gray-950 shadow-sm overflow-hidden">
            <div class="px-5 py-3 border-b border-gray-100 dark:border-gray-800">
              <h2 class="text-sm font-bold uppercase tracking-wide text-gray-700 dark:text-gray-200">Summary (monthly equivalent)</h2>
            </div>
            <div class="p-5 grid sm:grid-cols-3 gap-6 text-sm">
              <div class="rounded-xl bg-emerald-50/80 dark:bg-emerald-950/30 border border-emerald-100 dark:border-emerald-900/40 px-4 py-3">
                <p class="text-xs font-medium text-emerald-700 dark:text-emerald-400 uppercase tracking-wide">Income</p>
                <p class="text-2xl font-bold tabular-nums text-emerald-800 dark:text-emerald-300 mt-1">{{ fmt(incomeTotal) }}</p>
              </div>
              <div class="rounded-xl bg-amber-50/80 dark:bg-amber-950/30 border border-amber-100 dark:border-amber-900/40 px-4 py-3">
                <p class="text-xs font-medium text-amber-800 dark:text-amber-400 uppercase tracking-wide">Expenses</p>
                <p class="text-2xl font-bold tabular-nums text-amber-900 dark:text-amber-200 mt-1">{{ fmt(expenseMonthlyTotal) }}</p>
              </div>
              <div
                class="rounded-xl border px-4 py-3"
                :class="incomeTotal - expenseMonthlyTotal >= 0
                  ? 'bg-indigo-50/80 dark:bg-indigo-950/30 border-indigo-100 dark:border-indigo-900/40'
                  : 'bg-red-50/80 dark:bg-red-950/30 border-red-100 dark:border-red-900/40'"
              >
                <p
                  class="text-xs font-medium uppercase tracking-wide"
                  :class="incomeTotal - expenseMonthlyTotal >= 0 ? 'text-indigo-700 dark:text-indigo-300' : 'text-red-700 dark:text-red-300'"
                >
                  Left to allocate
                </p>
                <p
                  class="text-2xl font-bold tabular-nums mt-1"
                  :class="incomeTotal - expenseMonthlyTotal >= 0 ? 'text-indigo-800 dark:text-indigo-200' : 'text-red-700 dark:text-red-300'"
                >
                  {{ fmt(incomeTotal - expenseMonthlyTotal) }}
                </p>
              </div>
            </div>
            <div v-if="envelopeTransferTotals.size > 0" class="px-5 pb-5">
              <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">Planned monthly transfer per envelope (from leaves)</p>
              <div class="flex flex-wrap gap-2">
                <span
                  v-for="[eid, mo] in [...envelopeTransferTotals.entries()]"
                  :key="eid"
                  class="inline-flex items-center gap-2 rounded-lg bg-gray-100 dark:bg-gray-800 px-3 py-1.5 text-xs"
                >
                  <span class="font-medium text-gray-700 dark:text-gray-200">{{ envelopes?.find(e => e.id === eid)?.name ?? eid }}</span>
                  <span class="tabular-nums text-gray-600 dark:text-gray-400">{{ fmt(mo) }}/mo</span>
                </span>
              </div>
            </div>
          </div>
        </template>
        <div
          v-else-if="sheetError"
          class="rounded-2xl border border-red-100 dark:border-red-900/40 bg-red-50/80 dark:bg-red-950/30 px-6 py-8 text-center space-y-3"
        >
          <p class="text-sm font-medium text-red-700 dark:text-red-400">Could not load the budget worksheet.</p>
          <button
            type="button"
            class="text-xs text-red-600 dark:text-red-400 underline underline-offset-2"
            @click="() => void refetchSheet()"
          >
            Try again
          </button>
        </div>
        <p v-else class="text-sm text-gray-500">Loading worksheet…</p>
      </template>

      <template v-else-if="activeTab === 'report'">
        <div v-if="dashboard" class="space-y-4">
          <p class="text-sm font-medium text-gray-500 dark:text-gray-400">
            {{ planningPeriodRangeLabel(dashboard.planning_period_start, dashboard.planning_period_end) }}
          </p>
          <p v-if="reportTxLoading" class="text-xs text-gray-500">Loading period transactions…</p>
          <p v-else-if="reportTxTruncated" class="text-xs text-amber-600 dark:text-amber-400">
            Showing the {{ reportPeriodTransactions?.items.length ?? 0 }} most recent transactions in this period (list capped at 500). Use Finance for the full list.
          </p>
          <div v-if="!(envelopes?.length)"
            class="rounded-2xl bg-white dark:bg-gray-900 border border-dashed border-gray-200 dark:border-gray-700 px-6 py-12 text-center">
            <p class="text-sm text-gray-500 dark:text-gray-400">No envelopes yet.</p>
            <p class="text-xs text-gray-400 mt-1">Create envelopes under Finance.</p>
          </div>
          <div v-else class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
            <table class="w-full text-sm">
              <thead>
                <tr class="text-[11px] uppercase tracking-wider text-gray-400 border-b border-gray-50 dark:border-gray-800">
                  <th class="px-3 py-2.5 text-left font-medium w-10"></th>
                  <th class="px-5 py-2.5 text-left font-medium">Envelope</th>
                  <th class="px-5 py-2.5 text-right font-medium">Planned</th>
                  <th class="px-5 py-2.5 text-right font-medium">Spent</th>
                  <th class="px-5 py-2.5 text-right font-medium">Remaining</th>
                  <th class="px-5 py-2.5 text-left font-medium w-36 hidden md:table-cell">Progress</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
                <template v-for="row in visibleEnvelopeBudgetRows" :key="row.budget.envelope_id">
                  <tr class="hover:bg-gray-50 dark:hover:bg-gray-800/50 align-top">
                    <td class="px-1 py-2.5 w-10 align-middle">
                      <button
                        v-if="envelopeIdsWithChildren.has(row.budget.envelope_id)"
                        type="button"
                        class="p-1 rounded-md text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-800"
                        :aria-expanded="!treeBranchCollapsed(row.budget.envelope_id)"
                        :aria-label="treeBranchCollapsed(row.budget.envelope_id) ? 'Expand envelope group' : 'Collapse envelope group'"
                        @click="toggleTreeBranch(row.budget.envelope_id)"
                      >
                        <ChevronRight v-if="treeBranchCollapsed(row.budget.envelope_id)" class="w-4 h-4" />
                        <ChevronDown v-else class="w-4 h-4" />
                      </button>
                    </td>
                    <td class="px-5 py-3 font-medium text-gray-700 dark:text-gray-300 min-w-0">
                      <div class="flex items-center gap-2 min-w-0" :style="{ paddingLeft: `${row.depth * 14}px` }">
                        <span class="truncate">{{ row.label }}</span>
                        <button
                          v-if="isLeafEnvelope(row.budget.envelope_id)"
                          type="button"
                          class="shrink-0 text-xs font-normal text-indigo-600 dark:text-indigo-400 hover:underline"
                          :aria-expanded="txSectionOpen(row.budget.envelope_id)"
                          @click="toggleTxSection(row.budget.envelope_id)"
                        >
                          Transactions ({{ transactionsTouchingEnvelope(row.budget.envelope_id).length }})
                          <ChevronRight v-if="!txSectionOpen(row.budget.envelope_id)" class="w-3 h-3 inline align-middle" />
                          <ChevronDown v-else class="w-3 h-3 inline align-middle" />
                        </button>
                      </div>
                    </td>
                    <td class="px-5 py-3 text-right tabular-nums text-gray-500">{{ fmt(row.budget.planned) }}</td>
                    <td class="px-5 py-3 text-right tabular-nums font-semibold"
                      :class="row.budget.percent_used >= 100 ? 'text-red-500' : row.budget.percent_used >= 80 ? 'text-amber-500' : 'text-gray-700 dark:text-gray-300'">
                      {{ fmt(row.budget.spent) }}
                    </td>
                    <td class="px-5 py-3 text-right tabular-nums"
                      :class="Number(row.budget.planned) - Number(row.budget.spent) < 0 ? 'text-red-500' : 'text-emerald-600'">
                      {{ fmt(Number(row.budget.planned) - Number(row.budget.spent)) }}
                    </td>
                    <td class="px-5 py-3 hidden md:table-cell">
                      <div class="flex items-center gap-2">
                        <div :class="['flex-1 h-2 rounded-full overflow-hidden', progressBg(row.budget.percent_used)]">
                          <div :class="['h-full rounded-full', progressColor(row.budget.percent_used)]"
                            :style="{ width: `${Math.min(row.budget.percent_used, 100)}%` }" />
                        </div>
                        <span class="text-xs tabular-nums w-10 text-right text-gray-400">{{ row.budget.percent_used.toFixed(0) }}%</span>
                      </div>
                    </td>
                  </tr>
                  <tr
                    v-if="isLeafEnvelope(row.budget.envelope_id) && txSectionOpen(row.budget.envelope_id)"
                    class="bg-gray-50/80 dark:bg-gray-800/40"
                  >
                    <td class="w-10"></td>
                    <td class="px-5 py-3 align-top" :style="{ paddingLeft: `${20 + row.depth * 14}px` }">
                      <div v-if="transactionsTouchingEnvelope(row.budget.envelope_id).length === 0" class="text-xs text-gray-500">
                        No transactions in this planning period reference this envelope.
                      </div>
                      <template v-else>
                        <table class="w-full max-w-xl table-fixed text-xs">
                          <thead>
                            <tr class="text-left text-gray-400 border-b border-gray-200 dark:border-gray-700">
                              <th class="w-[5.25rem] pb-2 pr-2 font-medium">Date</th>
                              <th class="w-[4.5rem] pb-2 pr-2 font-medium">Type</th>
                              <th class="min-w-0 pb-2 pr-2 font-medium">Category</th>
                              <th class="w-16 pb-2 pr-2 text-right font-medium">Amt</th>
                              <th class="pb-2 font-medium">Notes</th>
                            </tr>
                          </thead>
                          <tbody>
                            <tr
                              v-for="tx in visibleEnvelopeTransactions(row.budget.envelope_id)"
                              :key="tx.id"
                              class="border-b border-gray-100 dark:border-gray-700/80"
                            >
                              <td class="py-1.5 pr-2 tabular-nums whitespace-nowrap">{{ tx.date }}</td>
                              <td class="py-1.5 pr-2 truncate" :title="txTypeLabel(tx)">{{ txTypeLabel(tx) }}</td>
                              <td class="min-w-0 py-1.5 pr-2 truncate" :title="txCategoryLabel(tx)">{{ txCategoryLabel(tx) }}</td>
                              <td class="py-1.5 pr-2 text-right tabular-nums font-medium" :class="txAmountClass(tx)">{{ fmt(tx.amount) }}</td>
                              <td class="py-1.5 truncate text-gray-600 dark:text-gray-400" :title="tx.notes ?? ''">{{ tx.notes || '—' }}</td>
                            </tr>
                          </tbody>
                        </table>
                        <button
                          v-if="envelopeTxHasMore(row.budget.envelope_id)"
                          type="button"
                          class="mt-2 text-xs text-indigo-600 dark:text-indigo-400 hover:underline"
                          @click="bumpEnvelopeTxVisible(row.budget.envelope_id)"
                        >
                          Show more
                        </button>
                      </template>
                    </td>
                    <td colspan="4" class="p-0"></td>
                  </tr>
                </template>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </div>

    <!-- Save regular income (recurrence) modal -->
    <div v-if="publishIncomeOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40" @click.self="publishIncomeOpen = false">
      <div class="bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 p-6 max-w-md w-full space-y-4">
        <h3 class="font-semibold text-lg">Save regular income</h3>
        <p class="text-xs text-gray-500">Creates a monthly recurrence and first income transaction on the due date.</p>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">Account</label>
          <select v-model.number="pubAccountId" :class="inputClass">
            <option v-for="a in accounts ?? []" :key="a.id" :value="a.id">{{ a.name }} ({{ a.currency }})</option>
          </select>
        </div>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">First / next due date</label>
          <input v-model="pubNextDue" type="date" :class="inputClass" />
        </div>
        <div class="flex gap-2 justify-end">
          <button type="button" :class="btnOutline" @click="publishIncomeOpen = false">Cancel</button>
          <button type="button" :class="btnPrimary" :disabled="publishPending" @click="confirmPublishIncome">Save</button>
        </div>
      </div>
    </div>

    <!-- One-time envelope transfer confirmation -->
    <div v-if="oneTimeModalOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40" @click.self="closeOneTimeModal">
      <div class="bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 p-6 max-w-md w-full space-y-4">
        <h3 class="font-semibold text-lg">One-time transfer</h3>
        <p class="text-xs text-gray-500">Your planned one-time amount is already stored on the worksheet. Confirm only if you want to record this as a real envelope transfer (single transaction, not a recurrence).</p>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">Amount ({{ baseCurrency }})</label>
          <input v-model="otAmount" type="number" step="0.01" min="0" :class="inputClass + ' font-mono'" />
        </div>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">From envelope</label>
          <select v-model.number="otFrom" :class="inputClass">
            <option v-for="{ env, depth } in envRows" :key="'otf'+env.id" :value="env.id">{{ indentedEnvelopeOptionLabel(depth, env) }}</option>
          </select>
        </div>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">To envelope</label>
          <select v-model.number="otTo" :class="inputClass">
            <option v-for="{ env, depth } in envRows" :key="'ott'+env.id" :value="env.id">{{ indentedEnvelopeOptionLabel(depth, env) }}</option>
          </select>
        </div>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">Date</label>
          <input v-model="otDate" type="date" :class="inputClass" />
        </div>
        <p v-if="oneTimeError" class="text-sm text-red-500">{{ oneTimeError }}</p>
        <div class="flex gap-2 justify-end">
          <button type="button" :class="btnOutline" @click="closeOneTimeModal">Cancel</button>
          <button type="button" :class="btnPrimary" class="gap-2" :disabled="oneTimeSaving" @click="confirmOneTimeTransfer">
            <Loader v-if="oneTimeSaving" class="w-4 h-4 animate-spin" />
            Post transfer
          </button>
        </div>
      </div>
    </div>

    <!-- Save envelope transfer (recurrence) modal -->
    <div v-if="publishExpenseOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40" @click.self="publishExpenseOpen = false">
      <div class="bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 p-6 max-w-md w-full space-y-4">
        <h3 class="font-semibold text-lg">Save envelope transfer</h3>
        <p class="text-xs text-gray-500">
          Creates a <span class="font-medium text-gray-700 dark:text-gray-300">monthly</span> recurrence. Planned worksheet amounts (e.g. quarterly/yearly) are converted to a monthly transfer amount below.
        </p>
        <div class="space-y-3 rounded-xl border border-gray-100 dark:border-gray-800 bg-gray-50/80 dark:bg-gray-800/40 px-3 py-3 text-sm">
          <div class="flex justify-between gap-3">
            <span class="text-gray-500 dark:text-gray-400">Frequency</span>
            <span class="font-medium text-gray-900 dark:text-gray-100 tabular-nums">Monthly</span>
          </div>
          <div class="flex justify-between gap-3">
            <span class="text-gray-500 dark:text-gray-400">Since</span>
            <span class="font-mono text-gray-900 dark:text-gray-100 tabular-nums">{{ pubSince }}</span>
          </div>
          <div class="flex justify-between gap-3">
            <span class="text-gray-500 dark:text-gray-400">From</span>
            <span
              class="min-w-0 text-right font-medium text-gray-900 dark:text-gray-100 truncate"
              :title="publishExpenseSourceEnvelopeLabel"
            >
              {{ publishExpenseSourceEnvelopeLabel }}
            </span>
          </div>
          <div class="flex justify-between gap-3">
            <span class="text-gray-500 dark:text-gray-400">To</span>
            <span class="min-w-0 text-right font-medium text-gray-900 dark:text-gray-100 truncate" :title="publishExpenseTargetEnvelopeLabel()">
              {{ publishExpenseTargetEnvelopeLabel() }}
            </span>
          </div>
          <div class="flex justify-between gap-3">
            <span class="text-gray-500 dark:text-gray-400">Amount</span>
            <span class="font-mono font-medium text-gray-900 dark:text-gray-100 tabular-nums">
              {{ fmt(publishExpenseMonthlyAmount) }} {{ baseCurrency }} / mo
            </span>
          </div>
        </div>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">Since (first transfer date)</label>
          <input v-model="pubSince" type="date" :class="inputClass" />
        </div>
        <div class="space-y-2">
          <label class="text-xs text-gray-500">From envelope</label>
          <select v-model.number="pubSourceEnv" :class="inputClass">
            <option v-for="{ env, depth } in envRows" :key="env.id" :value="env.id">{{ indentedEnvelopeOptionLabel(depth, env) }}</option>
          </select>
        </div>
        <div class="flex gap-2 justify-end">
          <button type="button" :class="btnOutline" @click="publishExpenseOpen = false">Cancel</button>
          <button type="button" :class="btnPrimary" :disabled="publishPending" @click="confirmPublishExpense">Save</button>
        </div>
      </div>
    </div>
  </div>
</template>
