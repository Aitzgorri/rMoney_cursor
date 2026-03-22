<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import {
  apiPost, apiPatch,
  type TransactionOut, type AccountOut, type CategoryOut,
  type EnvelopeOut, type PayeeOut, type RecurrenceOut,
} from '@/api/client'
import { envelopeLabel, envelopeSortKey } from '@/utils/envelopes'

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

// ── Form ──────────────────────────────────────────────────────────────────────
const form = ref({
  account_id: 0,
  date: today,
  amount: '',
  currency: 'EUR',
  type: 'expense' as 'income' | 'expense',
  category_id: null as number | null,
  envelope_id: null as number | null,
  recurrence_id: null as number | null,
  notes: '',
})

// Payee is handled as a name string; resolved to ID on submit.
const payeeName = ref('')

// Filtered categories by current type.
const filteredCategories = computed(() =>
  props.categories.filter(c => c.type === form.value.type),
)

const envelopesSorted = computed(() =>
  [...props.envelopes].sort((a, b) =>
    envelopeSortKey(a).localeCompare(envelopeSortKey(b), undefined, { sensitivity: 'base' }),
  ),
)

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  if (props.item) {
    const tx = props.item
    form.value = {
      account_id: tx.account_id,
      date: tx.date,
      amount: tx.amount,
      currency: tx.currency,
      type: tx.type,
      category_id: tx.category_id ?? null,
      envelope_id: tx.envelope_id ?? null,
      recurrence_id: tx.recurrence_id ?? null,
      notes: tx.notes ?? '',
    }
    const existing = props.payees.find(p => p.id === tx.payee_id)
    payeeName.value = existing?.name ?? ''
  } else {
    form.value = {
      account_id: props.accounts[0]?.id ?? 0,
      date: today,
      amount: '',
      currency: props.accounts[0]?.currency ?? 'EUR',
      type: 'expense',
      category_id: null,
      envelope_id: null,
      recurrence_id: null,
      notes: '',
    }
    payeeName.value = ''
  }
})

watch(() => form.value.account_id, (id) => {
  const acc = props.accounts.find(a => a.id === id)
  if (acc) form.value.currency = acc.currency
})

// Clear category when type changes (avoid income category on expense).
watch(() => form.value.type, () => { form.value.category_id = null })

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
const { mutate, isPending } = useMutation({
  mutationFn: async () => {
    const payee_id = await resolvePayeeId()
    const payload = {
      ...form.value,
      amount: String(Number(form.value.amount).toFixed(6)),
      notes: form.value.notes || null,
      payee_id,
    }
    return props.item
      ? apiPatch<TransactionOut>(`/transactions/${props.item.id}`, payload)
      : apiPost<TransactionOut>('/transactions/', payload)
  },
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['transactions'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    emit('success')
    emit('close')
  },
  onError: (e: Error) => { errorMsg.value = e.message },
})

const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div role="dialog" aria-modal="true" aria-labelledby="transaction-modal-title" class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-md p-6 space-y-5 my-auto">

        <div class="flex items-center justify-between">
          <h2 id="transaction-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Transaction' : 'New Transaction' }}</h2>
          <button @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" /></button>
        </div>

        <div v-if="accounts.length === 0" class="text-center py-4 text-sm text-gray-500 dark:text-gray-400">
          Create an account before adding transactions.
        </div>

        <form v-else @submit.prevent="mutate()" class="space-y-4">
          <!-- Type toggle -->
          <div class="flex gap-2 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl">
            <button type="button" @click="form.type = 'expense'"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors"
              :class="form.type === 'expense' ? 'bg-white dark:bg-gray-700 text-red-600 dark:text-red-400 shadow-sm' : 'text-gray-500'">Expense</button>
            <button type="button" @click="form.type = 'income'"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors"
              :class="form.type === 'income' ? 'bg-white dark:bg-gray-700 text-emerald-600 dark:text-emerald-400 shadow-sm' : 'text-gray-500'">Income</button>
          </div>

          <!-- Amount + currency -->
          <div class="flex gap-2">
            <input v-model="form.amount" type="number" min="0.01" step="0.01" placeholder="0.00" required
              class="flex-1 rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100" />
            <span class="px-3 py-2.5 rounded-xl bg-gray-100 dark:bg-gray-800 text-sm font-mono font-semibold text-gray-600 dark:text-gray-300 border border-gray-200 dark:border-gray-700 shrink-0">{{ form.currency }}</span>
          </div>

          <!-- Account + Date -->
          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Account</label>
              <select v-model="form.account_id" :class="inputClass">
                <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date</label>
              <input v-model="form.date" type="date" :class="inputClass" required />
            </div>
          </div>

          <!-- Payee (autocomplete) -->
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Payee <span class="normal-case font-normal">(optional)</span></label>
            <input v-model="payeeName" list="payee-list" :class="inputClass" placeholder="Type or select…" autocomplete="off" />
            <datalist id="payee-list">
              <option v-for="p in payees" :key="p.id" :value="p.name" />
            </datalist>
          </div>

          <!-- Category + Envelope -->
          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Category</label>
              <select v-model="form.category_id" :class="inputClass">
                <option :value="null">— none —</option>
                <option v-for="c in filteredCategories" :key="c.id" :value="c.id">{{ c.name }}</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Envelope</label>
              <select v-model="form.envelope_id" :class="inputClass">
                <option :value="null">— none —</option>
                <option v-for="e in envelopesSorted" :key="e.id" :value="e.id">{{ envelopeLabel(e) }}</option>
              </select>
            </div>
          </div>

          <!-- Notes -->
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Notes <span class="normal-case font-normal">(optional)</span></label>
            <input v-model="form.notes" :class="inputClass" placeholder="e.g. Grocery run, Monthly salary…" maxlength="200" />
          </div>

          <!-- Recurrence -->
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Recurrence <span class="normal-case font-normal">(optional)</span></label>
            <select v-model="form.recurrence_id" :class="inputClass">
              <option :value="null">— none —</option>
              <option v-for="r in recurrences" :key="r.id" :value="r.id">{{ r.frequency }} — next: {{ r.next_due_date }}</option>
            </select>
          </div>

          <p v-if="errorMsg" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="!form.amount || form.account_id === 0 || isPending"
            class="w-full py-3 rounded-xl font-semibold text-sm text-white transition-colors disabled:opacity-50"
            :class="form.type === 'income' ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-red-500 hover:bg-red-600'">
            {{ isPending ? 'Saving…' : item ? 'Save Changes' : `Add ${form.type === 'income' ? 'Income' : 'Expense'}` }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
