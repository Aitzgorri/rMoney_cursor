<script setup lang="ts">
import { ref, computed } from 'vue'
import { useQuery, useMutation, useQueryClient } from '@tanstack/vue-query'
import { Wallet, Building2, Tag as TagIcon, FolderTree, Repeat, Plus, Pencil, Trash2, ToggleLeft, ToggleRight, Search, ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { apiGet, apiPatch, apiDelete, type AccountOut, type CategoryOut, type CategoryDeletionImpactOut, type EnvelopeOut, type EnvelopeDeletionImpactOut, type PayeeOut, type RecurrenceOut, type TransactionOut, type TransactionListOut } from '@/api/client'
import { categoryLabel, categoryTreeSegment, flattenCategoriesTree } from '@/utils/categories'
import { envelopeLabel, envelopeTreeSegment, flattenEnvelopesTree } from '@/utils/envelopes'
import TransactionFormModal from '@/components/TransactionFormModal.vue'
import AccountFormModal from '@/components/AccountFormModal.vue'
import CategoryFormModal from '@/components/CategoryFormModal.vue'
import EnvelopeFormModal from '@/components/EnvelopeFormModal.vue'
import RecurrenceFormModal from '@/components/RecurrenceFormModal.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

// ── Tabs ──────────────────────────────────────────────────────────────────────
type Tab = 'transactions' | 'accounts' | 'categories' | 'envelopes' | 'recurrences'
const activeTab = ref<Tab>('transactions')
const tabs: { id: Tab; label: string; icon: typeof Wallet }[] = [
  { id: 'transactions', label: 'Transactions', icon: Wallet },
  { id: 'accounts',     label: 'Accounts',     icon: Building2 },
  { id: 'categories',   label: 'Categories',   icon: TagIcon },
  { id: 'envelopes',    label: 'Envelopes',    icon: FolderTree },
  { id: 'recurrences',  label: 'Recurring',    icon: Repeat },
]

const qc = useQueryClient()

// ── Shared queries ────────────────────────────────────────────────────────────
const { data: accounts   } = useQuery<AccountOut[]>({ queryKey: ['accounts'],    queryFn: () => apiGet('/accounts/') })
const { data: categories } = useQuery<CategoryOut[]>({ queryKey: ['categories'], queryFn: () => apiGet('/categories/') })
const { data: envelopes  } = useQuery<EnvelopeOut[]>({ queryKey: ['envelopes'],  queryFn: () => apiGet('/envelopes/') })
const { data: payees     } = useQuery<PayeeOut[]>({ queryKey: ['payees'],        queryFn: () => apiGet('/payees/') })
const { data: recurrences} = useQuery<RecurrenceOut[]>({ queryKey: ['recurrences'], queryFn: () => apiGet('/recurrences/') })

/** Envelope rows for Envelopes tab (defensive against undefined `envelopes` / missing `display_path`). */
const envelopesTree = computed(() => flattenEnvelopesTree(envelopes.value ?? []))

const expenseCategoryRows = computed(() => flattenCategoriesTree(categories.value ?? [], 'expense'))
const incomeCategoryRows = computed(() => flattenCategoriesTree(categories.value ?? [], 'income'))

function setFinanceTab(id: Tab) {
  activeTab.value = id
}

function transactionCategoryLabel(tx: TransactionOut): string {
  if (tx.type === 'transfer' || tx.type === 'envelope_transfer') return '—'
  const c = categories.value?.find(x => x.id === tx.category_id)
  return c ? categoryLabel(c) : '—'
}

function transactionEnvelopeLabel(tx: TransactionOut): string {
  if (tx.type === 'transfer') return '—'
  if (tx.type === 'envelope_transfer') {
    const src = envelopes.value?.find(e => e.id === tx.source_envelope_id)
    const dst = envelopes.value?.find(e => e.id === tx.envelope_id)
    const a = src ? envelopeLabel(src) : null
    const b = dst ? envelopeLabel(dst) : null
    if (a && b) return `${a} → ${b}`
    return b ?? a ?? '—'
  }
  const env = envelopes.value?.find(e => e.id === tx.envelope_id)
  return env ? envelopeLabel(env) : '—'
}

function txAmountClass(tx: TransactionOut): string {
  if (tx.type === 'transfer') return 'text-indigo-600 dark:text-indigo-400'
  if (tx.type === 'envelope_transfer') return 'text-amber-600 dark:text-amber-400'
  return tx.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-500'
}

function txAmountPrefix(tx: TransactionOut): string {
  if (tx.type === 'transfer') return '↔ '
  if (tx.type === 'envelope_transfer') return '⇄ '
  return tx.type === 'income' ? '+' : '−'
}

function transactionAccountLabel(tx: TransactionOut): string {
  if (tx.type === 'envelope_transfer') return '—'
  if (tx.type !== 'transfer' || !tx.counterparty_account_id) {
    return accounts.value?.find(a => a.id === tx.account_id)?.name ?? '—'
  }
  const from = accounts.value?.find(a => a.id === tx.account_id)?.name ?? '—'
  const to = accounts.value?.find(a => a.id === tx.counterparty_account_id)?.name ?? '—'
  return `${from} → ${to}`
}

/** Map recurrence sample payload to a transaction shape for shared label helpers. */
function recurrenceSampleAsTx(rec: RecurrenceOut): TransactionOut | null {
  const s = rec.sample_transaction
  if (!s) return null
  return {
    id: 0,
    date: '',
    amount: s.amount,
    currency: s.currency,
    type: s.type,
    notes: s.notes ?? null,
    category_id: s.category_id,
    envelope_id: s.envelope_id,
    source_envelope_id: s.source_envelope_id,
    account_id: s.account_id,
    payee_id: s.payee_id,
    recurrence_id: null,
    counterparty_account_id: s.counterparty_account_id,
    created_at: '',
    updated_at: '',
  }
}

function recurrenceTypeLabel(rec: RecurrenceOut): string {
  const s = rec.sample_transaction
  if (!s) return '—'
  if (s.type === 'envelope_transfer') return 'Env. transfer'
  return s.type.charAt(0).toUpperCase() + s.type.slice(1)
}

function recurrenceCategoryLabel(rec: RecurrenceOut): string {
  const tx = recurrenceSampleAsTx(rec)
  return tx ? transactionCategoryLabel(tx) : '—'
}

function recurrenceEnvelopeLabel(rec: RecurrenceOut): string {
  const tx = recurrenceSampleAsTx(rec)
  return tx ? transactionEnvelopeLabel(tx) : '—'
}

function recurrenceAccountLabel(rec: RecurrenceOut): string {
  const tx = recurrenceSampleAsTx(rec)
  return tx ? transactionAccountLabel(tx) : '—'
}

function recurrencePayeeLabel(rec: RecurrenceOut): string {
  const pid = rec.sample_transaction?.payee_id
  if (pid == null) return '—'
  return payees.value?.find((p) => p.id === pid)?.name ?? `#${pid}`
}

function recurrenceNotesPreview(rec: RecurrenceOut, maxLen = 40): string {
  const n = rec.sample_transaction?.notes?.trim()
  if (!n) return '—'
  return n.length <= maxLen ? n : `${n.slice(0, maxLen)}…`
}

function recurrenceAmountDisplay(rec: RecurrenceOut): { text: string; cls: string } {
  const tx = recurrenceSampleAsTx(rec)
  if (!tx) return { text: '—', cls: 'text-gray-400 dark:text-gray-500' }
  const cur = tx.currency || 'EUR'
  return {
    text: `${txAmountPrefix(tx)}${fmt(tx.amount, cur)}`,
    cls: txAmountClass(tx),
  }
}

// ── Transactions tab ──────────────────────────────────────────────────────────
const PAGE_SIZE = 20
const txPage    = ref(0)
const txSearch  = ref('')
const txType    = ref('')
const txAccount = ref<number | ''>('')
const txCat     = ref<number | ''>('')
const txDateFrom= ref('')
const txDateTo  = ref('')

function resetFilters() {
  txPage.value = 0; txSearch.value = ''; txType.value = ''; txAccount.value = ''; txCat.value = ''; txDateFrom.value = ''; txDateTo.value = ''
}

const txQueryKey = computed(() => ['transactions', txPage.value, txSearch.value, txType.value, txAccount.value, txCat.value, txDateFrom.value, txDateTo.value])

const { data: txData } = useQuery<TransactionListOut>({
  queryKey: txQueryKey,
  queryFn: () => {
    const p = new URLSearchParams()
    p.set('skip', String(txPage.value * PAGE_SIZE))
    p.set('limit', String(PAGE_SIZE))
    if (txSearch.value)  p.set('search', txSearch.value)
    if (txType.value)    p.set('type', txType.value)
    if (txAccount.value) p.set('account_id', String(txAccount.value))
    if (txCat.value)     p.set('category_id', String(txCat.value))
    if (txDateFrom.value)p.set('date_from', txDateFrom.value)
    if (txDateTo.value)  p.set('date_to', txDateTo.value)
    return apiGet<TransactionListOut>(`/transactions/?${p}`)
  },
})

const totalPages = computed(() => Math.ceil((txData.value?.total ?? 0) / PAGE_SIZE))

// ── Modal state ───────────────────────────────────────────────────────────────
type ModalState<T> = { open: boolean; item: T | null }

const txModal   = ref<ModalState<TransactionOut>>({ open: false, item: null })
const accModal  = ref<ModalState<AccountOut>>({ open: false, item: null })
const catModal  = ref<ModalState<CategoryOut>>({ open: false, item: null })
const envModal  = ref<ModalState<EnvelopeOut>>({ open: false, item: null })
const recModal  = ref<ModalState<RecurrenceOut>>({ open: false, item: null })
const confirm   = ref<{ open: boolean; message: string; title?: string; onConfirm: () => void }>({
  open: false,
  message: '',
  onConfirm: () => {},
})

function openConfirm(message: string, action: () => void, title?: string) {
  confirm.value = { open: true, message, onConfirm: action, title }
}
function runConfirm() { confirm.value.onConfirm(); confirm.value.open = false }

// ── Delete mutations ──────────────────────────────────────────────────────────
const delTx  = useMutation({ mutationFn: (id: number) => apiDelete(`/transactions/${id}`),   onSuccess: () => { qc.invalidateQueries({ queryKey: ['transactions'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }) } })
const delAcc = useMutation({ mutationFn: (id: number) => apiDelete(`/accounts/${id}`),       onSuccess: () => { qc.invalidateQueries({ queryKey: ['accounts'] }) } })
const delCat = useMutation({
  mutationFn: ({ id, cascade }: { id: number; cascade: boolean }) =>
    apiDelete(cascade ? `/categories/${id}?cascade_subcategories=true` : `/categories/${id}`),
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['categories'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  },
})
const delEnv = useMutation({
  mutationFn: ({ id, cascade }: { id: number; cascade: boolean }) =>
    apiDelete(cascade ? `/envelopes/${id}?cascade_subenvelopes=true` : `/envelopes/${id}`),
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['envelopes'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['plans'] })
  },
})

async function requestDeleteCategory(cat: CategoryOut) {
  try {
    const impact = await apiGet<CategoryDeletionImpactOut>(`/categories/${cat.id}/deletion-impact`)
    const multi = impact.categories.length > 1
    const bulletList = impact.categories.map(c => `• ${c.display_path}`).join('\n')
    const title = multi ? 'Delete categories?' : 'Delete category?'
    const message = multi
      ? `The following ${impact.categories.length} categories will be permanently deleted:\n\n${bulletList}\n\nTransactions and plans will keep their amounts but will no longer be linked to these categories.\n\nThis cannot be undone.`
      : `Delete "${impact.categories[0]!.display_path}"? This cannot be undone.`
    openConfirm(message, () => delCat.mutate({ id: cat.id, cascade: multi }), title)
  }
  catch {
    window.alert('Could not load which categories would be deleted. Check that the backend is running.')
  }
}

async function requestDeleteEnvelope(env: EnvelopeOut) {
  try {
    const impact = await apiGet<EnvelopeDeletionImpactOut>(`/envelopes/${env.id}/deletion-impact`)
    const multi = impact.envelopes.length > 1
    const bulletList = impact.envelopes.map(e => `• ${envelopeLabel(e)}`).join('\n')
    const title = multi ? 'Delete envelopes?' : 'Delete envelope?'
    const message = multi
      ? `The following ${impact.envelopes.length} envelopes will be permanently deleted:\n\n${bulletList}\n\nTransactions and plans will keep their amounts but will no longer be linked to these envelopes.\n\nThis cannot be undone.`
      : `Delete "${envelopeLabel(impact.envelopes[0])}"? This cannot be undone.`
    openConfirm(message, () => delEnv.mutate({ id: env.id, cascade: multi }), title)
  }
  catch {
    window.alert('Could not load which envelopes would be deleted. Check that the backend is running.')
  }
}
const delRec = useMutation({ mutationFn: (id: number) => apiDelete(`/recurrences/${id}`),    onSuccess: () => { qc.invalidateQueries({ queryKey: ['recurrences'] }) } })
const toggleAcc = useMutation({
  mutationFn: ({ id, active }: { id: number; active: boolean }) => apiPatch<AccountOut>(`/accounts/${id}`, { is_active: active }),
  onSuccess: () => qc.invalidateQueries({ queryKey: ['accounts'] }),
})

// ── Helpers ───────────────────────────────────────────────────────────────────
function fmt(amount: string | number, currency = 'EUR'): string {
  try { return new Intl.NumberFormat(undefined, { style: 'currency', currency, minimumFractionDigits: 2 }).format(Number(amount)) }
  catch { return `${currency} ${Number(amount).toFixed(2)}` }
}
function fmtDate(iso: string): string {
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(iso + 'T00:00:00'))
}

const inputClass = 'rounded-xl border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'
const btnSecondary = 'p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors'
const btnDanger    = 'p-1.5 rounded-lg text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors'
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <!-- ── Page header + Tab bar (shrink-0 + sticky so tabs stay clickable when the page scrolls) ── -->
    <div
      class="shrink-0 sticky top-0 z-20 px-4 sm:px-6 pt-6 pb-0 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-800"
    >
      <div class="flex items-center justify-between mb-4">
        <div class="flex items-center gap-3">
          <Wallet class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
          <h1 class="text-2xl font-bold tracking-tight">Finance</h1>
        </div>
        <button type="button" @click="txModal = { open: true, item: null }"
          class="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors">
          <Plus class="w-4 h-4" />
          <span class="hidden sm:inline">Add Transaction</span>
          <span class="sm:hidden">Add</span>
        </button>
      </div>
      <nav role="tablist" aria-label="Finance sections" class="flex flex-wrap gap-1 -mb-px">
        <button
          v-for="tab in tabs" :key="tab.id"
          type="button"
          role="tab"
          :aria-selected="activeTab === tab.id"
          @click.stop="setFinanceTab(tab.id)"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="activeTab === tab.id
            ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400 dark:border-indigo-400'
            : 'border-transparent text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'"
        >
          <component :is="tab.icon" class="w-4 h-4 shrink-0" aria-hidden="true" />
          {{ tab.label }}
        </button>
      </nav>
    </div>

    <!-- ── Tab content ────────────────────────────────────────────────────── -->
    <div class="flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 py-6 space-y-4">

      <!-- ═══ TRANSACTIONS ══════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'transactions'">
        <!-- Filter bar -->
        <div class="flex flex-wrap gap-2 items-center">
          <div class="relative">
            <Search class="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-400" />
            <input v-model="txSearch" @input="txPage = 0" placeholder="Search notes…"
              :class="inputClass" class="pl-8 w-44" />
          </div>
          <select v-model="txType" aria-label="Filter by type" @change="txPage = 0" :class="inputClass">
            <option value="">All types</option>
            <option value="income">Income</option>
            <option value="expense">Expense</option>
            <option value="transfer">Transfer</option>
            <option value="envelope_transfer">Envelope</option>
          </select>
          <select v-model="txAccount" aria-label="Filter by account" @change="txPage = 0" :class="inputClass">
            <option value="">All accounts</option>
            <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
          </select>
          <input v-model="txDateFrom" type="date" aria-label="Date from" @change="txPage = 0" :class="inputClass" />
          <span class="text-gray-400 text-xs" aria-hidden="true">to</span>
          <input v-model="txDateTo" type="date" aria-label="Date to" @change="txPage = 0" :class="inputClass" />
          <button @click="resetFilters" class="text-xs text-indigo-600 dark:text-indigo-400 hover:underline">Reset</button>
        </div>

        <!-- Table -->
        <div class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
          <div v-if="!txData || txData.items.length === 0" class="px-5 py-12 text-center">
            <p class="text-sm text-gray-400 dark:text-gray-500">No transactions found.</p>
            <button @click="txModal = { open: true, item: null }" class="mt-3 text-xs text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1 mx-auto">
              <Plus class="w-3.5 h-3.5" /> Add your first transaction
            </button>
          </div>
          <table v-else class="w-full text-sm">
            <thead>
              <tr class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500 border-b border-gray-50 dark:border-gray-800">
                <th class="px-4 py-2.5 text-left font-medium">Date</th>
                <th class="px-4 py-2.5 text-left font-medium">Notes / Payee</th>
                <th class="px-4 py-2.5 text-left font-medium hidden md:table-cell">Account</th>
                <th class="px-4 py-2.5 text-left font-medium hidden lg:table-cell">Category</th>
                <th class="px-4 py-2.5 text-left font-medium hidden lg:table-cell">Envelope</th>
                <th class="px-4 py-2.5 text-right font-medium">Amount</th>
                <th class="px-4 py-2.5 w-16"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
              <tr v-for="tx in txData.items" :key="tx.id" class="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                <td class="px-4 py-3 text-gray-500 dark:text-gray-400 whitespace-nowrap tabular-nums">{{ fmtDate(tx.date) }}</td>
                <td class="px-4 py-3 max-w-[160px]">
                  <p class="truncate text-gray-700 dark:text-gray-300">{{ tx.notes ?? '—' }}</p>
                </td>
                <td class="px-4 py-3 text-gray-500 dark:text-gray-400 hidden md:table-cell max-w-[200px] truncate" :title="transactionAccountLabel(tx)">
                  {{ transactionAccountLabel(tx) }}
                </td>
                <td class="px-4 py-3 text-gray-500 dark:text-gray-400 hidden lg:table-cell truncate max-w-[120px]">
                  {{ transactionCategoryLabel(tx) }}
                </td>
                <td class="px-4 py-3 text-gray-500 dark:text-gray-400 hidden lg:table-cell truncate max-w-[140px]">
                  {{ transactionEnvelopeLabel(tx) }}
                </td>
                <td class="px-4 py-3 text-right tabular-nums font-semibold whitespace-nowrap">
                  <span :class="txAmountClass(tx)">
                    {{ txAmountPrefix(tx) }}{{ fmt(tx.amount, tx.currency) }}
                  </span>
                </td>
                <td class="px-4 py-3">
                  <div class="flex gap-0.5 justify-end">
                    <button :class="btnSecondary" aria-label="Edit transaction" @click="txModal = { open: true, item: tx }"><Pencil class="w-3.5 h-3.5" /></button>
                    <button :class="btnDanger" aria-label="Delete transaction" @click="openConfirm('Delete this transaction?', () => delTx.mutate(tx.id))"><Trash2 class="w-3.5 h-3.5" /></button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>

          <!-- Pagination -->
          <div v-if="txData && txData.total > PAGE_SIZE"
            class="px-4 py-3 border-t border-gray-50 dark:border-gray-800 flex items-center justify-between">
            <p class="text-xs text-gray-400 dark:text-gray-500">
              {{ txPage * PAGE_SIZE + 1 }}–{{ Math.min((txPage + 1) * PAGE_SIZE, txData.total) }} of {{ txData.total }}
            </p>
            <div class="flex gap-1">
              <button :disabled="txPage === 0" @click="txPage--"
                class="p-1.5 rounded-lg text-gray-500 disabled:opacity-30 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors">
                <ChevronLeft class="w-4 h-4" />
              </button>
              <button :disabled="txPage + 1 >= totalPages" @click="txPage++"
                class="p-1.5 rounded-lg text-gray-500 disabled:opacity-30 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors">
                <ChevronRight class="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      </template>

      <!-- ═══ ACCOUNTS ══════════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'accounts'">
        <div class="flex justify-end">
          <button @click="accModal = { open: true, item: null }"
            class="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors">
            <Plus class="w-4 h-4" aria-hidden="true" /> Add Account
          </button>
        </div>
        <div class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
          <div v-if="!accounts || accounts.length === 0" class="px-5 py-12 text-center text-sm text-gray-400 dark:text-gray-500">No accounts yet.</div>
          <table v-else class="w-full text-sm">
            <thead>
              <tr class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500 border-b border-gray-50 dark:border-gray-800">
                <th class="px-5 py-2.5 text-left font-medium">Name</th>
                <th class="px-5 py-2.5 text-left font-medium hidden sm:table-cell">Type</th>
                <th class="px-5 py-2.5 text-left font-medium">Currency</th>
                <th class="px-5 py-2.5 text-center font-medium">Status</th>
                <th class="px-5 py-2.5 w-20"></th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
              <tr v-for="acc in accounts" :key="acc.id" class="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors"
                :class="!acc.is_active ? 'opacity-50' : ''">
                <td class="px-5 py-3 font-medium text-gray-700 dark:text-gray-300">{{ acc.name }}</td>
                <td class="px-5 py-3 text-gray-500 dark:text-gray-400 capitalize hidden sm:table-cell">{{ acc.account_type }}</td>
                <td class="px-5 py-3 font-mono text-gray-500 dark:text-gray-400">{{ acc.currency }}</td>
                <td class="px-5 py-3 text-center">
                  <button @click="toggleAcc.mutate({ id: acc.id, active: !acc.is_active })" :class="btnSecondary">
                    <component :is="acc.is_active ? ToggleRight : ToggleLeft"
                      :class="['w-5 h-5', acc.is_active ? 'text-emerald-500' : 'text-gray-400']" />
                  </button>
                </td>
                <td class="px-5 py-3">
                  <div class="flex gap-0.5 justify-end">
                    <button :class="btnSecondary" aria-label="Edit account" @click="accModal = { open: true, item: acc }"><Pencil class="w-3.5 h-3.5" /></button>
                    <button :class="btnDanger" aria-label="Delete account" @click="openConfirm('Delete this account? This only works if it has no transactions.', () => delAcc.mutate(acc.id))"><Trash2 class="w-3.5 h-3.5" /></button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>

      <!-- ═══ CATEGORIES ════════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'categories'">
        <div class="space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-gray-700 dark:text-gray-300">Categories</h2>
            <button type="button" @click="catModal = { open: true, item: null }"
              class="flex items-center gap-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline">
              <Plus class="w-3.5 h-3.5" /> New
            </button>
          </div>
          <div v-if="!categories || categories.length === 0"
            class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm px-5 py-8 text-center text-sm text-gray-400 dark:text-gray-500">
            No categories yet.
          </div>
          <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <section
              aria-label="Expense categories"
              class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden flex flex-col min-w-0"
            >
              <div class="px-4 py-2 text-[11px] font-semibold uppercase tracking-wide text-gray-400 dark:text-gray-500 bg-gray-50/80 dark:bg-gray-800/40 border-b border-gray-100 dark:border-gray-800">
                Expense
              </div>
              <ul class="divide-y divide-gray-50 dark:divide-gray-800 flex-1">
                <li v-if="expenseCategoryRows.length === 0" class="px-4 py-6 text-sm text-gray-400 dark:text-gray-500 text-center">
                  No expense categories.
                </li>
                <li v-for="{ cat, depth } in expenseCategoryRows" :key="cat.id"
                  class="px-4 py-3 flex items-center justify-between gap-2 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <div
                    class="flex items-center gap-2 min-w-0 flex-1"
                    :style="{ paddingLeft: `${depth * 14}px` }"
                  >
                    <span class="w-2 h-2 shrink-0 rounded-full bg-red-400" aria-hidden="true" />
                    <span class="text-sm text-gray-700 dark:text-gray-300 truncate">{{ categoryTreeSegment(cat) }}</span>
                  </div>
                  <div class="flex gap-0.5 shrink-0">
                    <button type="button" :class="btnSecondary" :aria-label="`Edit category ${categoryLabel(cat)}`" @click="catModal = { open: true, item: cat }"><Pencil class="w-3.5 h-3.5" /></button>
                    <button type="button" :class="btnDanger" :aria-label="`Delete category ${categoryLabel(cat)}`" @click="requestDeleteCategory(cat)"><Trash2 class="w-3.5 h-3.5" /></button>
                  </div>
                </li>
              </ul>
            </section>
            <section
              aria-label="Income categories"
              class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden flex flex-col min-w-0"
            >
              <div class="px-4 py-2 text-[11px] font-semibold uppercase tracking-wide text-gray-400 dark:text-gray-500 bg-gray-50/80 dark:bg-gray-800/40 border-b border-gray-100 dark:border-gray-800">
                Income
              </div>
              <ul class="divide-y divide-gray-50 dark:divide-gray-800 flex-1">
                <li v-if="incomeCategoryRows.length === 0" class="px-4 py-6 text-sm text-gray-400 dark:text-gray-500 text-center">
                  No income categories.
                </li>
                <li v-for="{ cat, depth } in incomeCategoryRows" :key="cat.id"
                  class="px-4 py-3 flex items-center justify-between gap-2 hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <div
                    class="flex items-center gap-2 min-w-0 flex-1"
                    :style="{ paddingLeft: `${depth * 14}px` }"
                  >
                    <span class="w-2 h-2 shrink-0 rounded-full bg-emerald-500" aria-hidden="true" />
                    <span class="text-sm text-gray-700 dark:text-gray-300 truncate">{{ categoryTreeSegment(cat) }}</span>
                  </div>
                  <div class="flex gap-0.5 shrink-0">
                    <button type="button" :class="btnSecondary" :aria-label="`Edit category ${categoryLabel(cat)}`" @click="catModal = { open: true, item: cat }"><Pencil class="w-3.5 h-3.5" /></button>
                    <button type="button" :class="btnDanger" :aria-label="`Delete category ${categoryLabel(cat)}`" @click="requestDeleteCategory(cat)"><Trash2 class="w-3.5 h-3.5" /></button>
                  </div>
                </li>
              </ul>
            </section>
          </div>
        </div>
      </template>

      <!-- ═══ ENVELOPES ═════════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'envelopes'">
        <div class="space-y-3">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-semibold text-gray-700 dark:text-gray-300">Envelopes</h2>
            <button type="button" @click="envModal = { open: true, item: null }"
              class="flex items-center gap-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline">
              <Plus class="w-3.5 h-3.5" /> New
            </button>
          </div>
          <div class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
            <div v-if="!envelopes || envelopes.length === 0" class="px-5 py-8 text-center text-sm text-gray-400 dark:text-gray-500">No envelopes yet.</div>
            <ul v-else class="divide-y divide-gray-50 dark:divide-gray-800">
              <li v-for="{ env, depth } in envelopesTree" :key="env.id"
                class="px-4 py-3 flex items-center justify-between hover:bg-gray-50 dark:hover:bg-gray-800/50">
                <span
                  class="text-sm text-gray-700 dark:text-gray-300 min-w-0 flex-1 truncate"
                  :style="{ paddingLeft: `${depth * 14}px` }"
                >{{ envelopeTreeSegment(env) }}</span>
                <div class="flex gap-0.5 shrink-0 items-center">
                  <button type="button" :class="btnSecondary" :aria-label="`Edit envelope ${envelopeLabel(env)}`" @click="envModal = { open: true, item: env }"><Pencil class="w-3.5 h-3.5" /></button>
                  <button
                    v-if="!env.system_role"
                    type="button"
                    :class="btnDanger"
                    :aria-label="`Delete envelope ${envelopeLabel(env)}`"
                    @click="requestDeleteEnvelope(env)"
                  >
                    <Trash2 class="w-3.5 h-3.5" />
                  </button>
                  <span
                    v-else
                    class="text-[10px] font-medium uppercase tracking-wide text-emerald-600/80 dark:text-emerald-400/80 px-1"
                    title="Built-in envelope — cannot be deleted"
                  >Built-in</span>
                </div>
              </li>
            </ul>
          </div>
        </div>
      </template>

      <!-- ═══ RECURRING ═════════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'recurrences'">
        <div class="flex justify-end">
          <button @click="recModal = { open: true, item: null }"
            class="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors">
            <Plus class="w-4 h-4" /> New Recurrence
          </button>
        </div>
        <div class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
          <div v-if="!recurrences || recurrences.length === 0" class="px-5 py-12 text-center text-sm text-gray-400 dark:text-gray-500">No recurring items yet.</div>
          <div v-else class="overflow-x-auto">
            <table class="w-full min-w-[64rem] text-sm">
              <thead>
                <tr class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500 border-b border-gray-50 dark:border-gray-800">
                  <th class="px-3 py-2.5 text-left font-medium whitespace-nowrap">Type</th>
                  <th class="px-3 py-2.5 text-right font-medium whitespace-nowrap">Amount</th>
                  <th class="px-3 py-2.5 text-left font-medium min-w-[7rem] hidden md:table-cell">Account</th>
                  <th class="px-3 py-2.5 text-left font-medium min-w-[6rem] hidden lg:table-cell">Category</th>
                  <th class="px-3 py-2.5 text-left font-medium min-w-[10rem]">Envelope / transfer</th>
                  <th class="px-3 py-2.5 text-left font-medium min-w-[6rem] hidden md:table-cell">Payee</th>
                  <th class="px-3 py-2.5 text-left font-medium min-w-[7rem] hidden xl:table-cell">Notes</th>
                  <th class="px-3 py-2.5 text-left font-medium whitespace-nowrap">Frequency</th>
                  <th class="px-3 py-2.5 text-left font-medium whitespace-nowrap">Next due</th>
                  <th class="px-3 py-2.5 text-left font-medium whitespace-nowrap hidden sm:table-cell">End</th>
                  <th class="px-3 py-2.5 w-20"></th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
                <tr v-for="rec in recurrences" :key="rec.id" class="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors align-top">
                  <td class="px-3 py-2.5 text-gray-700 dark:text-gray-300 whitespace-nowrap">{{ recurrenceTypeLabel(rec) }}</td>
                  <td class="px-3 py-2.5 text-right tabular-nums font-medium whitespace-nowrap" :class="recurrenceAmountDisplay(rec).cls">
                    {{ recurrenceAmountDisplay(rec).text }}
                  </td>
                  <td class="px-3 py-2.5 text-gray-600 dark:text-gray-400 min-w-0 max-w-[10rem] truncate hidden md:table-cell" :title="recurrenceAccountLabel(rec)">
                    {{ recurrenceAccountLabel(rec) }}
                  </td>
                  <td class="px-3 py-2.5 text-gray-600 dark:text-gray-400 min-w-0 max-w-[9rem] truncate hidden lg:table-cell" :title="recurrenceCategoryLabel(rec)">
                    {{ recurrenceCategoryLabel(rec) }}
                  </td>
                  <td class="px-3 py-2.5 text-gray-600 dark:text-gray-400 min-w-0 max-w-[14rem] truncate" :title="recurrenceEnvelopeLabel(rec)">
                    {{ recurrenceEnvelopeLabel(rec) }}
                  </td>
                  <td class="px-3 py-2.5 text-gray-600 dark:text-gray-400 min-w-0 max-w-[8rem] truncate hidden md:table-cell" :title="recurrencePayeeLabel(rec)">
                    {{ recurrencePayeeLabel(rec) }}
                  </td>
                  <td class="px-3 py-2.5 text-gray-500 dark:text-gray-500 min-w-0 max-w-[8rem] truncate hidden xl:table-cell" :title="rec.sample_transaction?.notes?.trim() || ''">
                    {{ recurrenceNotesPreview(rec) }}
                  </td>
                  <td class="px-3 py-2.5 capitalize text-gray-700 dark:text-gray-300 whitespace-nowrap">{{ rec.frequency }}</td>
                  <td class="px-3 py-2.5 tabular-nums text-gray-500 dark:text-gray-400 whitespace-nowrap">{{ rec.next_due_date }}</td>
                  <td class="px-3 py-2.5 tabular-nums text-gray-400 dark:text-gray-500 whitespace-nowrap hidden sm:table-cell">{{ rec.end_date ?? '—' }}</td>
                  <td class="px-3 py-2.5">
                    <div class="flex gap-0.5 justify-end">
                      <button :class="btnSecondary" aria-label="Edit recurrence" @click="recModal = { open: true, item: rec }"><Pencil class="w-3.5 h-3.5" /></button>
                      <button :class="btnDanger" aria-label="Delete recurrence" @click="openConfirm('Delete this recurrence?', () => delRec.mutate(rec.id))"><Trash2 class="w-3.5 h-3.5" /></button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="px-4 py-2 text-[11px] text-gray-400 dark:text-gray-500 border-t border-gray-50 dark:border-gray-800">
            Each schedule uses a <span class="font-medium text-gray-600 dark:text-gray-400">linked transaction</span> as the template (amount, account, envelopes, payee, etc.). New schedules get a zero-amount placeholder on your first active account until you edit it under <span class="font-medium">Transactions</span>.
          </p>
        </div>
      </template>

    </div>
  </div>

  <!-- ── Modals ──────────────────────────────────────────────────────────────── -->
  <TransactionFormModal
    :open="txModal.open" :item="txModal.item"
    :accounts="accounts ?? []" :categories="categories ?? []"
    :envelopes="envelopes ?? []" :payees="payees ?? []" :recurrences="recurrences ?? []"
    @close="txModal.open = false" @success="qc.invalidateQueries({ queryKey: ['transactions'] })" />

  <AccountFormModal   :open="accModal.open" :item="accModal.item" @close="accModal.open = false" @success="qc.invalidateQueries({ queryKey: ['accounts'] })" />
  <CategoryFormModal
    :open="catModal.open"
    :item="catModal.item"
    :categories="categories ?? []"
    @close="catModal.open = false"
    @success="qc.invalidateQueries({ queryKey: ['categories'] })"
  />
  <EnvelopeFormModal  :open="envModal.open" :item="envModal.item" :envelopes="envelopes ?? []"
    @close="envModal.open = false" @success="qc.invalidateQueries({ queryKey: ['envelopes'] })" />
  <RecurrenceFormModal :open="recModal.open" :item="recModal.item" @close="recModal.open = false" @success="qc.invalidateQueries({ queryKey: ['recurrences'] })" />

  <ConfirmDialog :open="confirm.open" :message="confirm.message" :title="confirm.title"
    @confirm="runConfirm" @cancel="confirm.open = false" />
</template>
