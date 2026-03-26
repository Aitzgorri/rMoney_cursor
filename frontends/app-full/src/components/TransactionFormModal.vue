<script setup lang="ts">
import { ref, watch, computed, onMounted, onUnmounted } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import {
  apiPost, apiPatch,
  type TransactionOut, type AccountOut, type CategoryOut,
  type EnvelopeOut, type PayeeOut, type RecurrenceOut,
} from '@/api/client'
import { flattenEnvelopesTree, indentedEnvelopeOptionLabel } from '@/utils/envelopes'
import { flattenCategoriesTree, indentedCategoryOptionLabel } from '@/utils/categories'

const props = defineProps<{
  open: boolean
  item?: TransactionOut | null
  accounts: AccountOut[]
  categories: CategoryOut[]
  envelopes: EnvelopeOut[]
  payees: PayeeOut[]
  recurrences: RecurrenceOut[]
}>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
const today = new Date().toISOString().slice(0, 10)

type TxFormType = 'income' | 'expense' | 'transfer' | 'envelope_transfer'

// ── Form ──────────────────────────────────────────────────────────────────────
const form = ref({
  account_id: 0,
  counterparty_account_id: null as number | null,
  date: today,
  amount: '',
  currency: 'EUR',
  type: 'expense' as TxFormType,
  category_id: null as number | null,
  envelope_id: null as number | null,
  source_envelope_id: null as number | null,
  recurrence_id: null as number | null,
  notes: '',
})

// Payee is handled as a name string; resolved to ID on submit.
const payeeName = ref('')

/** Tree order for category `<select>` (current transaction type). */
const categoryRows = computed(() => {
  if (form.value.type === 'transfer' || form.value.type === 'envelope_transfer') return []
  return flattenCategoriesTree(props.categories, form.value.type)
})

const transferToChoices = computed(() =>
  props.accounts.filter(a => a.id !== form.value.account_id),
)

function ensureTransferCounterparty() {
  if (form.value.type !== 'transfer') return
  const choices = transferToChoices.value
  const cp = form.value.counterparty_account_id
  if (!choices.length) {
    form.value.counterparty_account_id = null
    return
  }
  if (cp === null || cp === form.value.account_id || !choices.some(a => a.id === cp)) {
    form.value.counterparty_account_id = choices[0]!.id
  }
}

const envelopesTreeRows = computed(() => flattenEnvelopesTree(props.envelopes))

function defaultEnvelopeTransferPick(): { source_envelope_id: number | null; envelope_id: number | null } {
  const und = props.envelopes.find(e => e.system_role === 'undistributed_income')
  const rows = flattenEnvelopesTree(props.envelopes)
  const firstUser = rows.find(({ env }) => !env.system_role)?.env ?? rows[0]?.env
  const src = und?.id ?? firstUser?.id ?? null
  const destRow = rows.find(({ env }) => env.id !== src)
  return {
    source_envelope_id: src,
    envelope_id: destRow?.env.id ?? null,
  }
}

function ensureEnvelopeTransferPair() {
  if (form.value.type !== 'envelope_transfer') return
  const { source_envelope_id: src, envelope_id: dst } = form.value
  const rows = flattenEnvelopesTree(props.envelopes)
  if (!rows.length) {
    form.value.source_envelope_id = null
    form.value.envelope_id = null
    return
  }
  if (src === null || !props.envelopes.some(e => e.id === src)) {
    const d = defaultEnvelopeTransferPick()
    form.value.source_envelope_id = d.source_envelope_id
    form.value.envelope_id = d.envelope_id
    return
  }
  if (dst === null || dst === src || !props.envelopes.some(e => e.id === dst)) {
    const alt = rows.find(({ env }) => env.id !== src)?.env
    form.value.envelope_id = alt?.id ?? null
  }
}

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  if (props.item) {
    const tx = props.item
    form.value = {
      account_id: tx.account_id,
      counterparty_account_id: tx.counterparty_account_id ?? null,
      date: tx.date,
      amount: tx.amount,
      currency: tx.currency,
      type: tx.type as TxFormType,
      category_id: tx.category_id ?? null,
      envelope_id: tx.envelope_id ?? null,
      source_envelope_id: tx.source_envelope_id ?? null,
      recurrence_id: tx.recurrence_id ?? null,
      notes: tx.notes ?? '',
    }
    const existing = props.payees.find(p => p.id === tx.payee_id)
    payeeName.value = existing?.name ?? ''
  } else {
    form.value = {
      account_id: props.accounts[0]?.id ?? 0,
      counterparty_account_id: null,
      date: today,
      amount: '',
      currency: props.accounts[0]?.currency ?? 'EUR',
      type: 'expense',
      category_id: null,
      envelope_id: null,
      source_envelope_id: null,
      recurrence_id: null,
      notes: '',
    }
    payeeName.value = ''
  }
  ensureTransferCounterparty()
  ensureEnvelopeTransferPair()
})

watch(() => form.value.account_id, (id) => {
  const acc = props.accounts.find(a => a.id === id)
  if (acc) form.value.currency = acc.currency
  ensureTransferCounterparty()
})

// Clear category when type changes (avoid income category on expense).
watch(() => form.value.type, (t) => {
  form.value.category_id = null
  if (t === 'transfer') {
    payeeName.value = ''
    form.value.recurrence_id = null
    form.value.envelope_id = null
    form.value.source_envelope_id = null
    ensureTransferCounterparty()
  } else if (t === 'envelope_transfer') {
    payeeName.value = ''
    form.value.recurrence_id = null
    form.value.category_id = null
    form.value.counterparty_account_id = null
    const d = defaultEnvelopeTransferPick()
    form.value.source_envelope_id = d.source_envelope_id
    form.value.envelope_id = d.envelope_id
    ensureEnvelopeTransferPair()
  } else {
    form.value.counterparty_account_id = null
    form.value.source_envelope_id = null
  }
})

watch(
  () => [form.value.source_envelope_id, form.value.envelope_id, form.value.type] as const,
  () => ensureEnvelopeTransferPair(),
)

const expenseEnvelopeAvailableHint = computed(() => {
  if (form.value.type !== 'expense') return null
  let eid = form.value.envelope_id
  if (eid === null) {
    const g = props.envelopes.find(x => x.system_role === 'general_expenses')
    eid = g?.id ?? null
  }
  if (eid === null) return null
  const env = props.envelopes.find(x => x.id === eid)
  const bal = env?.available_balance
  if (bal == null || bal === '') return null
  try {
    const n = Number(bal)
    if (!Number.isFinite(n)) return `${bal} ${form.value.currency}`
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency: form.value.currency,
      minimumFractionDigits: 2,
    }).format(n)
  } catch {
    return `${bal} ${form.value.currency}`
  }
})

// ── Resolve or create payee ───────────────────────────────────────────────────
async function resolvePayeeId(): Promise<number | null> {
  const name = payeeName.value.trim()
  if (!name) return null
  const existing = props.payees.find(p => p.name.toLowerCase() === name.toLowerCase())
  if (existing) return existing.id
  const created = await apiPost<PayeeOut>('/payees/', { name })
  qc.invalidateQueries({ queryKey: ['payees'] })
  return created.id
}

// ── Mutation ──────────────────────────────────────────────────────────────────
const submitDisabled = computed(() => {
  if (!form.value.amount || form.value.account_id === 0) return true
  if (form.value.type === 'transfer') {
    return (
      !form.value.counterparty_account_id
      || form.value.counterparty_account_id === form.value.account_id
      || transferToChoices.value.length === 0
    )
  }
  if (form.value.type === 'envelope_transfer') {
    return (
      form.value.source_envelope_id === null
      || form.value.envelope_id === null
      || form.value.source_envelope_id === form.value.envelope_id
      || envelopesTreeRows.value.length < 2
    )
  }
  return false
})

const { mutate, isPending } = useMutation({
  mutationFn: async () => {
    const payee_id =
      form.value.type === 'transfer' || form.value.type === 'envelope_transfer'
        ? null
        : await resolvePayeeId()
    const amount = String(Number(form.value.amount).toFixed(6))
    const notes = form.value.notes || null
    if (form.value.type === 'transfer') {
      const payload = {
        account_id: form.value.account_id,
        counterparty_account_id: form.value.counterparty_account_id,
        date: form.value.date,
        amount,
        currency: form.value.currency,
        type: 'transfer' as const,
        notes,
        category_id: null,
        envelope_id: null,
        source_envelope_id: null,
        payee_id: null,
        recurrence_id: null,
      }
      return props.item
        ? apiPatch<TransactionOut>(`/transactions/${props.item.id}`, payload)
        : apiPost<TransactionOut>('/transactions/', payload)
    }
    if (form.value.type === 'envelope_transfer') {
      const payload = {
        account_id: form.value.account_id,
        counterparty_account_id: null,
        date: form.value.date,
        amount,
        currency: form.value.currency,
        type: 'envelope_transfer' as const,
        notes,
        category_id: null,
        envelope_id: form.value.envelope_id,
        source_envelope_id: form.value.source_envelope_id,
        payee_id: null,
        recurrence_id: null,
      }
      return props.item
        ? apiPatch<TransactionOut>(`/transactions/${props.item.id}`, payload)
        : apiPost<TransactionOut>('/transactions/', payload)
    }
    const payload = {
      account_id: form.value.account_id,
      counterparty_account_id: null,
      date: form.value.date,
      amount,
      currency: form.value.currency,
      type: form.value.type,
      notes,
      category_id: form.value.category_id,
      envelope_id: form.value.envelope_id,
      source_envelope_id: null,
      recurrence_id: form.value.recurrence_id,
      payee_id,
    }
    return props.item
      ? apiPatch<TransactionOut>(`/transactions/${props.item.id}`, payload)
      : apiPost<TransactionOut>('/transactions/', payload)
  },
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['transactions'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    qc.invalidateQueries({ queryKey: ['envelopes'] })
    emit('success')
    emit('close')
  },
  onError: (e: Error) => { errorMsg.value = e.message },
})

const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'

function onDocumentKeydown(e: KeyboardEvent) {
  if (props.open && e.key === 'Escape') emit('close')
}
onMounted(() => document.addEventListener('keydown', onDocumentKeydown))
onUnmounted(() => document.removeEventListener('keydown', onDocumentKeydown))
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div role="dialog" aria-modal="true" aria-labelledby="transaction-modal-title" class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-md p-6 space-y-5 my-auto">

        <div class="flex items-center justify-between">
          <h2 id="transaction-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Transaction' : 'New Transaction' }}</h2>
          <button type="button" aria-label="Close" @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" aria-hidden="true" /></button>
        </div>

        <div v-if="accounts.length === 0" class="text-center py-4 text-sm text-gray-500 dark:text-gray-400">
          Create an account before adding transactions.
        </div>

        <form v-else @submit.prevent="mutate()" class="space-y-4">
          <!-- Type toggle -->
          <div class="grid grid-cols-2 gap-1.5 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl">
            <button type="button" @click="form.type = 'expense'"
              class="py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
              :class="form.type === 'expense' ? 'bg-white dark:bg-gray-700 text-red-600 dark:text-red-400 shadow-sm' : 'text-gray-500'">Expense</button>
            <button type="button" @click="form.type = 'income'"
              class="py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
              :class="form.type === 'income' ? 'bg-white dark:bg-gray-700 text-emerald-600 dark:text-emerald-400 shadow-sm' : 'text-gray-500'">Income</button>
            <button type="button" @click="form.type = 'transfer'"
              class="py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
              :class="form.type === 'transfer' ? 'bg-white dark:bg-gray-700 text-indigo-600 dark:text-indigo-400 shadow-sm' : 'text-gray-500'">Transfer</button>
            <button type="button" @click="form.type = 'envelope_transfer'"
              class="py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
              :class="form.type === 'envelope_transfer' ? 'bg-white dark:bg-gray-700 text-amber-700 dark:text-amber-400 shadow-sm' : 'text-gray-500'">Envelope</button>
          </div>

          <!-- Amount + currency -->
          <div class="flex gap-2">
            <div class="flex-1 space-y-1.5 min-w-0">
              <label for="transaction-modal-amount" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Amount</label>
              <input id="transaction-modal-amount" v-model="form.amount" type="number" min="0.01" step="0.01" placeholder="0.00" required
                class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100" />
            </div>
            <span class="self-end px-3 py-2.5 rounded-xl bg-gray-100 dark:bg-gray-800 text-sm font-mono font-semibold text-gray-600 dark:text-gray-300 border border-gray-200 dark:border-gray-700 shrink-0 mb-px">{{ form.currency }}</span>
          </div>

          <!-- Transfer: From / To + Date -->
          <template v-if="form.type === 'transfer'">
            <p v-if="accounts.length < 2" class="text-sm text-amber-600 dark:text-amber-400">
              Add at least two accounts to move money between them.
            </p>
            <div class="space-y-1.5">
              <label for="transaction-modal-from-account" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">From</label>
              <select id="transaction-modal-from-account" v-model="form.account_id" :class="inputClass">
                <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label for="transaction-modal-to-account" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">To</label>
              <select id="transaction-modal-to-account" v-model="form.counterparty_account_id" :disabled="transferToChoices.length === 0" :class="inputClass">
                <option v-for="a in transferToChoices" :key="a.id" :value="a.id">{{ a.name }}</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label for="transaction-modal-date" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date</label>
              <input id="transaction-modal-date" v-model="form.date" type="date" :class="inputClass" required />
            </div>
          </template>

          <!-- Envelope transfer: bookkeeping account + From / To envelopes -->
          <template v-else-if="form.type === 'envelope_transfer'">
            <p v-if="envelopesTreeRows.length < 2" class="text-sm text-amber-600 dark:text-amber-400">
              Add at least two envelopes to move funds between them.
            </p>
            <p class="text-xs text-gray-500 dark:text-gray-400">
              Moves available balance between envelopes. Does not change your bank balance.
            </p>
            <div class="space-y-1.5">
              <label for="transaction-modal-envtx-account" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Account <span class="normal-case font-normal">(for the record)</span></label>
              <select id="transaction-modal-envtx-account" v-model="form.account_id" :class="inputClass">
                <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
              </select>
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div class="space-y-1.5">
                <label for="transaction-modal-env-from" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">From envelope</label>
                <select id="transaction-modal-env-from" v-model="form.source_envelope_id" :class="inputClass">
                  <option v-for="{ env, depth } in envelopesTreeRows" :key="env.id" :value="env.id">
                    {{ indentedEnvelopeOptionLabel(depth, env) }}
                  </option>
                </select>
              </div>
              <div class="space-y-1.5">
                <label for="transaction-modal-env-to" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">To envelope</label>
                <select id="transaction-modal-env-to" v-model="form.envelope_id" :class="inputClass">
                  <option v-for="{ env, depth } in envelopesTreeRows" :key="env.id" :value="env.id">
                    {{ indentedEnvelopeOptionLabel(depth, env) }}
                  </option>
                </select>
              </div>
            </div>
            <div class="space-y-1.5">
              <label for="transaction-modal-envtx-date" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date</label>
              <input id="transaction-modal-envtx-date" v-model="form.date" type="date" :class="inputClass" required />
            </div>
          </template>

          <!-- Income / expense: Account + Date -->
          <div v-else class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label for="transaction-modal-account" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Account</label>
              <select id="transaction-modal-account" v-model="form.account_id" :class="inputClass">
                <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label for="transaction-modal-date-ie" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date</label>
              <input id="transaction-modal-date-ie" v-model="form.date" type="date" :class="inputClass" required />
            </div>
          </div>

          <!-- Payee (autocomplete) -->
          <div v-if="form.type !== 'transfer' && form.type !== 'envelope_transfer'" class="space-y-1.5">
            <label for="transaction-modal-payee" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Payee <span class="normal-case font-normal">(optional)</span></label>
            <input id="transaction-modal-payee" v-model="payeeName" list="payee-list" :class="inputClass" placeholder="Type or select…" autocomplete="off" />
            <datalist id="payee-list">
              <option v-for="p in payees" :key="p.id" :value="p.name" />
            </datalist>
          </div>

          <!-- Category + Envelope -->
          <div v-if="form.type !== 'transfer' && form.type !== 'envelope_transfer'" class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label for="transaction-modal-category" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Category</label>
              <select id="transaction-modal-category" v-model="form.category_id" :class="inputClass">
                <option :value="null">— none —</option>
                <option v-for="{ cat, depth } in categoryRows" :key="cat.id" :value="cat.id">
                  {{ indentedCategoryOptionLabel(depth, cat) }}
                </option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label for="transaction-modal-envelope" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Envelope</label>
              <select id="transaction-modal-envelope" v-model="form.envelope_id" :class="inputClass">
                <option :value="null">— none —</option>
                <option v-for="{ env, depth } in envelopesTreeRows" :key="env.id" :value="env.id">
                  {{ indentedEnvelopeOptionLabel(depth, env) }}
                </option>
              </select>
              <p v-if="expenseEnvelopeAvailableHint" class="text-xs text-gray-500 dark:text-gray-400 mt-1">
                Available: {{ expenseEnvelopeAvailableHint }}
              </p>
            </div>
          </div>

          <!-- Notes -->
          <div class="space-y-1.5">
            <label for="transaction-modal-notes" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Notes <span class="normal-case font-normal">(optional)</span></label>
            <input id="transaction-modal-notes" v-model="form.notes" :class="inputClass" placeholder="e.g. Grocery run, Monthly salary…" maxlength="200" />
          </div>

          <!-- Recurrence -->
          <div v-if="form.type !== 'transfer' && form.type !== 'envelope_transfer'" class="space-y-1.5">
            <label for="transaction-modal-recurrence" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Recurrence <span class="normal-case font-normal">(optional)</span></label>
            <select id="transaction-modal-recurrence" v-model="form.recurrence_id" :class="inputClass">
              <option :value="null">— none —</option>
              <option v-for="r in recurrences" :key="r.id" :value="r.id">{{ r.frequency }} — next: {{ r.next_due_date }}</option>
            </select>
          </div>

          <p v-if="errorMsg" role="alert" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="submitDisabled || isPending"
            class="w-full py-3 rounded-xl font-semibold text-sm text-white transition-colors disabled:opacity-50"
            :class="form.type === 'income'
              ? 'bg-emerald-600 hover:bg-emerald-700'
              : form.type === 'transfer'
                ? 'bg-indigo-600 hover:bg-indigo-700'
                : form.type === 'envelope_transfer'
                  ? 'bg-amber-600 hover:bg-amber-700'
                  : 'bg-red-500 hover:bg-red-600'">
            {{ isPending ? 'Saving…' : item ? 'Save Changes' : form.type === 'transfer' ? 'Add transfer' : form.type === 'envelope_transfer' ? 'Move between envelopes' : `Add ${form.type === 'income' ? 'Income' : 'Expense'}` }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
