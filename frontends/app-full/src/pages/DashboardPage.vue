<script setup lang="ts">
import { ref, computed } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import {
  LayoutDashboard,
  Plus,
  TrendingUp,
  TrendingDown,
  CalendarClock,
  PiggyBank,
  ArrowRight,
  Loader2,
  Pencil,
} from 'lucide-vue-next'
import { useSettingsStore } from '@/stores/settings'
import {
  useDashboardUiStore,
  recentTxCellShowClass,
  RECENT_TX_COLUMN_LABELS,
  type RecentTxColumnId,
} from '@/stores/dashboardUi'
import {
  apiGet,
  type DashboardData,
  type EnvelopeOut,
  type RecentTransaction,
  type AccountOut,
  type CategoryOut,
  type PayeeOut,
  type RecurrenceOut,
  type TransactionOut,
} from '@/api/client'
import { orderEnvelopeBudgetRows } from '@/utils/envelopes'
import TransactionFormModal from '@/components/TransactionFormModal.vue'

const store = useSettingsStore()
const dashboardUi = useDashboardUiStore()
const qc = useQueryClient()

const txModal = ref<{ open: boolean; item: TransactionOut | null }>({ open: false, item: null })

const btnTxEdit =
  'p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors shrink-0'

function openNewTransaction() {
  txModal.value = { open: true, item: null }
}

async function openEditTransaction(id: number) {
  try {
    const tx = await apiGet<TransactionOut>(`/transactions/${id}`)
    txModal.value = { open: true, item: tx }
  } catch {
    /* optional: toast */
  }
}

function onTxModalSuccess() {
  qc.invalidateQueries({ queryKey: ['dashboard'] })
  qc.invalidateQueries({ queryKey: ['transactions'] })
}

function rtxShow(id: RecentTxColumnId) {
  return recentTxCellShowClass(dashboardUi.recentTxTableColumns[id])
}
function rtxThAlign(id: RecentTxColumnId) {
  return id === 'amount' ? 'text-right' : 'text-left'
}

function rtxTdBaseClass(id: RecentTxColumnId): string {
  switch (id) {
    case 'date':
      return 'px-5 py-3 text-gray-500 dark:text-gray-400 tabular-nums whitespace-nowrap'
    case 'notes':
      return 'px-5 py-3 text-gray-700 dark:text-gray-300 max-w-[200px] truncate'
    case 'account':
    case 'category':
    case 'envelope':
      return 'px-5 py-3 text-gray-500 dark:text-gray-400 truncate'
    case 'amount':
      return 'px-5 py-3 text-right tabular-nums font-semibold whitespace-nowrap'
    default:
      return 'px-5 py-3 text-gray-500 dark:text-gray-400'
  }
}

// ── Dashboard data ────────────────────────────────────────────────────────────
const { data, isLoading, isError, refetch } = useQuery<DashboardData>({
  queryKey: computed(() => ['dashboard', store.backendUrl]),
  queryFn: () => apiGet<DashboardData>('/dashboard/'),
  refetchInterval: 30_000,
  retry: 1,
})

const { data: envelopeList } = useQuery<EnvelopeOut[]>({
  queryKey: ['envelopes'],
  queryFn: () => apiGet('/envelopes/'),
})

const { data: accounts } = useQuery<AccountOut[]>({
  queryKey: ['accounts'],
  queryFn: () => apiGet('/accounts/'),
})

const { data: categories } = useQuery<CategoryOut[]>({
  queryKey: ['categories'],
  queryFn: () => apiGet('/categories/'),
})

const { data: payees } = useQuery<PayeeOut[]>({
  queryKey: ['payees'],
  queryFn: () => apiGet('/payees/'),
})

const { data: recurrences } = useQuery<RecurrenceOut[]>({
  queryKey: ['recurrences'],
  queryFn: () => apiGet('/recurrences/'),
})

const dashboardEnvelopeBudgetRows = computed(() =>
  data.value ? orderEnvelopeBudgetRows(data.value.envelope_budgets, envelopeList.value ?? []) : [],
)

// ── Helpers ───────────────────────────────────────────────────────────────────
function fmt(amount: string | number, currency = 'EUR'): string {
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
    }).format(Number(amount))
  } catch {
    return `${currency} ${Number(amount).toFixed(2)}`
  }
}

function recentTxAmountClass(tx: RecentTransaction): string {
  if (tx.type === 'transfer') return 'text-indigo-600 dark:text-indigo-400'
  if (tx.type === 'envelope_transfer') return 'text-amber-600 dark:text-amber-400'
  return tx.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-500'
}

function recentTxAmountPrefix(tx: RecentTransaction): string {
  if (tx.type === 'transfer') return '↔'
  if (tx.type === 'envelope_transfer') return '⇄'
  return tx.type === 'income' ? '+' : '−'
}

function recentTxEnvelopeLabel(tx: RecentTransaction): string {
  if (tx.type !== 'envelope_transfer') return tx.envelope_name ?? '—'
  const a = tx.source_envelope_name
  const b = tx.envelope_name
  if (a && b) return `${a} → ${b}`
  return tx.envelope_name ?? tx.source_envelope_name ?? '—'
}

function recentTxAccountLabel(tx: RecentTransaction): string {
  if (tx.type === 'transfer' && tx.counterparty_account_name) {
    return `${tx.account_name} → ${tx.counterparty_account_name}`
  }
  return tx.account_name
}

function fmtDate(iso: string): string {
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(iso + 'T00:00:00'))
}

/** Human-readable inclusive planning period (from GET /dashboard/). */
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
  const a = new Intl.DateTimeFormat(undefined, optStart).format(d0)
  const b = new Intl.DateTimeFormat(undefined, optEnd).format(d1)
  return `${a} – ${b}`
}

const progressColor = (pct: number) => {
  if (pct >= 100) return 'bg-red-500'
  if (pct >= 80)  return 'bg-amber-500'
  return 'bg-emerald-500'
}

const progressBg = (pct: number) => {
  if (pct >= 100) return 'bg-red-100 dark:bg-red-900/20'
  if (pct >= 80)  return 'bg-amber-100 dark:bg-amber-900/20'
  return 'bg-emerald-100 dark:bg-emerald-900/20'
}

/** Coerce API values so `.toFixed` / width math never throws if JSON types drift. */
function budgetPct(used: unknown): number {
  const n = Number(used)
  return Number.isFinite(n) ? n : 0
}
</script>

<template>
  <div class="px-4 sm:px-6 py-8 max-w-5xl mx-auto space-y-6">

    <!-- ── Header ───────────────────────────────────────────────────────────── -->
    <div class="flex items-center justify-between gap-3 text-gray-900 dark:text-gray-100">
      <div class="flex items-center gap-3">
        <LayoutDashboard class="w-6 h-6 text-indigo-600 dark:text-indigo-400 shrink-0" />
        <div>
          <h1 class="text-2xl font-bold tracking-tight text-gray-900 dark:text-gray-100">Dashboard</h1>
          <p v-if="data" class="text-xs text-gray-400 dark:text-gray-500">
            {{ planningPeriodRangeLabel(data.planning_period_start, data.planning_period_end) }}
          </p>
        </div>
      </div>
      <button
        type="button"
        @click="openNewTransaction"
        class="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700
               text-white text-sm font-semibold transition-colors shrink-0"
      >
        <Plus class="w-4 h-4" />
        <span class="hidden sm:inline">Add Transaction</span>
        <span class="sm:hidden">Add</span>
      </button>
    </div>

    <!-- ── Loading ──────────────────────────────────────────────────────────── -->
    <div v-if="isLoading" class="flex items-center justify-center py-20">
      <Loader2 class="w-8 h-8 text-indigo-500 animate-spin" />
    </div>

    <!-- ── Error ────────────────────────────────────────────────────────────── -->
    <div
      v-else-if="isError"
      class="rounded-2xl bg-red-50 dark:bg-red-900/20 border border-red-100 dark:border-red-800
             px-6 py-8 text-center space-y-3"
    >
      <p class="text-sm font-medium text-red-700 dark:text-red-400">Could not load dashboard data.</p>
      <button
        @click="refetch()"
        class="text-xs text-red-600 dark:text-red-400 underline underline-offset-2"
      >
        Try again
      </button>
    </div>

    <template v-else-if="data">

      <!-- ── Account cards ─────────────────────────────────────────────────── -->
      <section class="space-y-2">
        <h2 class="text-xs font-semibold uppercase tracking-widest text-gray-400 dark:text-gray-500">Accounts</h2>

        <!-- No accounts empty state -->
        <div
          v-if="data.accounts.length === 0"
          class="rounded-2xl bg-white dark:bg-gray-900 border border-dashed border-gray-200 dark:border-gray-700
                 px-6 py-8 text-center space-y-2"
        >
          <p class="text-sm text-gray-500 dark:text-gray-400">No accounts yet.</p>
          <p class="text-xs text-gray-400 dark:text-gray-500">
            Add your first account from the Finance section.
          </p>
        </div>

        <div v-else class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
          <div
            v-for="acc in data.accounts"
            :key="acc.id"
            class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800
                   shadow-sm px-5 py-4 space-y-2"
          >
            <div class="flex items-center justify-between gap-2">
              <p class="text-sm font-semibold text-gray-700 dark:text-gray-300 truncate">{{ acc.name }}</p>
              <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800
                           text-gray-500 dark:text-gray-400 shrink-0">
                {{ acc.account_type }}
              </span>
            </div>
            <p
              class="text-2xl font-black tabular-nums"
              :class="Number(acc.balance) >= 0
                ? 'text-gray-900 dark:text-gray-100'
                : 'text-red-600 dark:text-red-400'"
            >
              {{ fmt(acc.balance, acc.currency) }}
            </p>
          </div>
        </div>
      </section>

      <!-- ── Middle row: Budget + Upcoming ────────────────────────────────── -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">

        <!-- Budget overview -->
        <section
          class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden"
        >
          <div class="px-5 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center gap-2">
            <PiggyBank class="w-4 h-4 text-indigo-500 shrink-0" />
            <p class="font-semibold text-sm">Budget — {{ planningPeriodRangeLabel(data.planning_period_start, data.planning_period_end) }}</p>
          </div>

          <div v-if="data.envelope_budgets.length === 0" class="px-5 py-8 text-center">
            <p class="text-sm text-gray-400 dark:text-gray-500">No budget plans for this month.</p>
          </div>

          <ul v-else class="divide-y divide-gray-50 dark:divide-gray-800">
            <li
              v-for="row in dashboardEnvelopeBudgetRows"
              :key="row.budget.envelope_id"
              class="px-5 py-3 space-y-1.5"
            >
              <div class="flex items-center justify-between text-sm gap-2 min-w-0">
                <span
                  class="font-medium text-gray-700 dark:text-gray-300 truncate min-w-0"
                  :style="{ paddingLeft: `${row.depth * 14}px` }"
                >{{ row.label }}</span>
                <span class="text-xs tabular-nums text-gray-500 dark:text-gray-400 shrink-0">
                  {{ fmt(row.budget.spent) }} / {{ fmt(row.budget.planned) }}
                </span>
              </div>
              <div :class="['h-2 rounded-full overflow-hidden', progressBg(budgetPct(row.budget.percent_used))]">
                <div
                  :class="['h-full rounded-full transition-all', progressColor(budgetPct(row.budget.percent_used))]"
                  :style="{ width: `${Math.min(budgetPct(row.budget.percent_used), 100)}%` }"
                />
              </div>
              <p class="text-[11px] text-right"
                 :class="budgetPct(row.budget.percent_used) >= 100 ? 'text-red-500' : budgetPct(row.budget.percent_used) >= 80 ? 'text-amber-500' : 'text-gray-400 dark:text-gray-500'">
                {{ budgetPct(row.budget.percent_used).toFixed(0) }}% used
              </p>
            </li>
          </ul>
        </section>

        <!-- Upcoming recurrences -->
        <section
          class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden"
        >
          <div class="px-5 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center gap-2">
            <CalendarClock class="w-4 h-4 text-violet-500 shrink-0" />
            <p class="font-semibold text-sm">Upcoming</p>
          </div>

          <div v-if="data.upcoming_recurrences.length === 0" class="px-5 py-8 text-center">
            <p class="text-sm text-gray-400 dark:text-gray-500">Nothing due in the next 14 days.</p>
          </div>

          <ul v-else class="divide-y divide-gray-50 dark:divide-gray-800">
            <li
              v-for="rec in data.upcoming_recurrences"
              :key="rec.id"
              class="px-5 py-3 flex items-center justify-between gap-3"
            >
              <div class="min-w-0">
                <p class="text-sm font-medium text-gray-700 dark:text-gray-300 truncate">
                  {{ rec.last_notes ?? rec.frequency }}
                </p>
                <p class="text-xs text-gray-400 dark:text-gray-500 capitalize">
                  {{ rec.frequency }} · {{ rec.account_name ?? '—' }}
                </p>
              </div>
              <div class="text-right shrink-0">
                <p v-if="rec.last_amount" class="text-sm font-semibold tabular-nums text-gray-900 dark:text-gray-100">
                  {{ fmt(rec.last_amount, rec.last_currency ?? 'EUR') }}
                </p>
                <p
                  class="text-xs font-medium"
                  :class="rec.days_until_due === 0
                    ? 'text-red-500'
                    : rec.days_until_due <= 3
                      ? 'text-amber-500'
                      : 'text-gray-400 dark:text-gray-500'"
                >
                  {{ rec.days_until_due === 0 ? 'Today' : `in ${rec.days_until_due}d` }}
                </p>
              </div>
            </li>
          </ul>
        </section>
      </div>

      <!-- ── Recent transactions ───────────────────────────────────────────── -->
      <section
        class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden"
      >
        <div class="px-5 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center justify-between">
          <p class="font-semibold text-sm">Recent Transactions</p>
          <span class="text-xs text-gray-400 dark:text-gray-500">Last 10</span>
        </div>

        <!-- Empty state -->
        <div v-if="data.recent_transactions.length === 0" class="px-5 py-10 text-center space-y-3">
          <p class="text-sm text-gray-400 dark:text-gray-500">No transactions yet.</p>
          <button
            @click="openNewTransaction"
            class="inline-flex items-center gap-1.5 text-xs text-indigo-600 dark:text-indigo-400 font-medium"
          >
            <Plus class="w-3.5 h-3.5" />
            Add your first transaction
            <ArrowRight class="w-3.5 h-3.5" />
          </button>
        </div>

        <!-- Table (md+) / Cards (mobile) -->
        <div v-else>
          <!-- Desktop table -->
          <table class="hidden md:table w-full text-sm">
            <thead>
              <tr class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500">
                <th
                  v-for="colId in dashboardUi.recentTxTableColumnOrder"
                  :key="'rtx-h-' + colId"
                  :class="['px-5 py-2.5 font-medium', rtxThAlign(colId), rtxShow(colId)]"
                >
                  {{ RECENT_TX_COLUMN_LABELS[colId] }}
                </th>
                <th class="px-2 py-2.5 w-12 text-right font-medium text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500 hidden md:table-cell" />
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
              <tr
                v-for="tx in data.recent_transactions"
                :key="tx.id"
                class="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors"
              >
                <td
                  v-for="colId in dashboardUi.recentTxTableColumnOrder"
                  :key="colId + '-' + tx.id"
                  :class="[rtxTdBaseClass(colId), rtxShow(colId)]"
                >
                  <template v-if="colId === 'date'">{{ fmtDate(tx.date) }}</template>
                  <template v-else-if="colId === 'notes'">{{ tx.notes ?? '—' }}</template>
                  <template v-else-if="colId === 'account'">{{ recentTxAccountLabel(tx) }}</template>
                  <template v-else-if="colId === 'category'">{{ tx.category_name ?? '—' }}</template>
                  <template v-else-if="colId === 'envelope'">{{ recentTxEnvelopeLabel(tx) }}</template>
                  <template v-else-if="colId === 'amount'">
                    <span :class="recentTxAmountClass(tx)">
                      {{ recentTxAmountPrefix(tx) }}{{ fmt(tx.amount, tx.currency) }}
                    </span>
                  </template>
                </td>
                <td class="px-2 py-3 text-right hidden md:table-cell">
                  <button
                    type="button"
                    :class="btnTxEdit"
                    aria-label="Edit transaction"
                    @click="openEditTransaction(tx.id)"
                  >
                    <Pencil class="w-3.5 h-3.5" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>

          <!-- Mobile cards -->
          <ul class="md:hidden divide-y divide-gray-50 dark:divide-gray-800">
            <li
              v-for="tx in data.recent_transactions"
              :key="tx.id"
              class="px-5 py-3 flex items-center justify-between gap-3"
            >
              <div class="min-w-0">
                <p class="text-sm font-medium text-gray-700 dark:text-gray-300 truncate">
                  {{ tx.notes ?? tx.category_name ?? recentTxAccountLabel(tx) }}
                </p>
                <p class="text-xs text-gray-400 dark:text-gray-500">
                  {{ fmtDate(tx.date) }} · {{ recentTxAccountLabel(tx) }}
                </p>
              </div>
              <div class="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  :class="btnTxEdit"
                  aria-label="Edit transaction"
                  @click="openEditTransaction(tx.id)"
                >
                  <Pencil class="w-3.5 h-3.5" />
                </button>
                <span
                  class="text-sm font-bold tabular-nums"
                  :class="recentTxAmountClass(tx)"
                >
                  {{ recentTxAmountPrefix(tx) }}{{ fmt(tx.amount, tx.currency) }}
                </span>
              </div>
            </li>
          </ul>
        </div>

      </section>

      <!-- ── Income / expense summary row ─────────────────────────────────── -->
      <section class="grid grid-cols-2 gap-3">
        <div
          class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800
                 shadow-sm px-5 py-4 flex items-center gap-4"
        >
          <div class="w-9 h-9 rounded-xl bg-emerald-50 dark:bg-emerald-900/30 flex items-center justify-center shrink-0">
            <TrendingUp class="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
          </div>
          <div>
            <p class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500">This month income</p>
            <p class="text-lg font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
              {{
                fmt(
                  data.recent_transactions
                    .filter(t => t.type === 'income')
                    .reduce((s, t) => s + Number(t.amount), 0)
                )
              }}
            </p>
          </div>
        </div>
        <div
          class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800
                 shadow-sm px-5 py-4 flex items-center gap-4"
        >
          <div class="w-9 h-9 rounded-xl bg-red-50 dark:bg-red-900/30 flex items-center justify-center shrink-0">
            <TrendingDown class="w-5 h-5 text-red-500" />
          </div>
          <div>
            <p class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500">This month expenses</p>
            <p class="text-lg font-bold text-red-500 tabular-nums">
              {{
                fmt(
                  data.recent_transactions
                    .filter(t => t.type === 'expense')
                    .reduce((s, t) => s + Number(t.amount), 0)
                )
              }}
            </p>
          </div>
        </div>
      </section>

    </template>

    <!-- ── Fallback (avoids a blank main if query ends without data/error/loading) ── -->
    <div
      v-else
      class="rounded-2xl border border-dashed border-gray-200 dark:border-gray-700 bg-white/50 dark:bg-gray-900/50 px-6 py-16 text-center space-y-3"
    >
      <p class="text-sm text-gray-600 dark:text-gray-400">Dashboard could not be displayed.</p>
      <button
        type="button"
        class="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
        @click="refetch()"
      >
        Try again
      </button>
    </div>
  </div>

  <TransactionFormModal
    :open="txModal.open"
    :item="txModal.item"
    :accounts="accounts ?? []"
    :categories="categories ?? []"
    :envelopes="envelopeList ?? []"
    :payees="payees ?? []"
    :recurrences="recurrences ?? []"
    @close="txModal.open = false"
    @success="onTxModalSuccess"
  />
</template>
