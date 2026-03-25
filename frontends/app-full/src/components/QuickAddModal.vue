<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { X, Plus } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, type AccountBalance, type TransactionOut, type TransactionCreate } from '@/api/client'

const props = defineProps<{
  open: boolean
  accounts: AccountBalance[]
}>()

const emit = defineEmits<{
  close: []
}>()

const queryClient = useQueryClient()

// ── Form state ────────────────────────────────────────────────────────────────
const today = new Date().toISOString().slice(0, 10)

const form = ref({
  account_id: 0,
  counterparty_account_id: null as number | null,
  date: today,
  amount: '',
  currency: 'EUR',
  type: 'expense' as 'income' | 'expense' | 'transfer',
  notes: '',
})

const errorMsg = ref('')

const transferToChoices = computed(() =>
  props.accounts.filter(a => a.id !== form.value.account_id),
)

function ensureTransferCounterparty() {
  if (form.value.type !== 'transfer') return
  const choices = transferToChoices.value
  if (!choices.length) {
    form.value.counterparty_account_id = null
    return
  }
  const cp = form.value.counterparty_account_id
  if (cp === null || cp === form.value.account_id || !choices.some(a => a.id === cp)) {
    form.value.counterparty_account_id = choices[0]!.id
  }
}

// Auto-set currency when account changes.
watch(() => form.value.account_id, (id) => {
  const acc = props.accounts.find(a => a.id === id)
  if (acc) form.value.currency = acc.currency
  ensureTransferCounterparty()
})

watch(() => form.value.type, (t) => {
  if (t === 'transfer') {
    ensureTransferCounterparty()
  } else {
    form.value.counterparty_account_id = null
  }
})

// Pre-select first account when modal opens and has accounts.
watch(() => props.open, (isOpen) => {
  if (isOpen && props.accounts.length > 0 && form.value.account_id === 0) {
    form.value.account_id = props.accounts[0].id
    form.value.currency = props.accounts[0].currency
  }
  errorMsg.value = ''
  ensureTransferCounterparty()
})

const isValid = computed(() => {
  if (form.value.account_id <= 0 || form.value.date === '' || Number(form.value.amount) <= 0) {
    return false
  }
  if (form.value.type === 'transfer') {
    return (
      props.accounts.length >= 2
      && form.value.counterparty_account_id != null
      && form.value.counterparty_account_id !== form.value.account_id
    )
  }
  return true
})

// ── Mutation ──────────────────────────────────────────────────────────────────
const { mutate, isPending } = useMutation({
  mutationFn: (data: TransactionCreate) =>
    apiPost<TransactionOut>('/transactions/', data),
  onSuccess: () => {
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    resetForm()
    emit('close')
  },
  onError: (err: Error) => {
    errorMsg.value = err.message
  },
})

function submit() {
  if (!isValid.value) return
  errorMsg.value = ''
  const amount = String(Number(form.value.amount).toFixed(6))
  if (form.value.type === 'transfer') {
    mutate({
      account_id: form.value.account_id,
      counterparty_account_id: form.value.counterparty_account_id!,
      date: form.value.date,
      amount,
      currency: form.value.currency,
      type: 'transfer',
      notes: form.value.notes || null,
      category_id: null,
      envelope_id: null,
      payee_id: null,
      recurrence_id: null,
    })
    return
  }
  mutate({
    account_id: form.value.account_id,
    date: form.value.date,
    amount,
    currency: form.value.currency,
    type: form.value.type,
    notes: form.value.notes || null,
    counterparty_account_id: null,
  })
}

function resetForm() {
  form.value = {
    account_id: props.accounts[0]?.id ?? 0,
    counterparty_account_id: null,
    date: new Date().toISOString().slice(0, 10),
    amount: '',
    currency: props.accounts[0]?.currency ?? 'EUR',
    type: 'expense',
    notes: '',
  }
}

function close() {
  errorMsg.value = ''
  emit('close')
}

function onKeydown(e: KeyboardEvent) {
  if (props.open && e.key === 'Escape') close()
}
onMounted(() => document.addEventListener('keydown', onKeydown))
onUnmounted(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <!-- Backdrop -->
  <Transition
    enter-active-class="transition-opacity duration-200"
    enter-from-class="opacity-0"
    leave-active-class="transition-opacity duration-200"
    leave-to-class="opacity-0"
  >
    <div
      v-if="open"
      class="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm"
      @click="close"
    />
  </Transition>

  <!-- Panel -->
  <Transition
    enter-active-class="transition-all duration-200"
    enter-from-class="opacity-0 translate-y-4"
    leave-active-class="transition-all duration-200"
    leave-to-class="opacity-0 translate-y-4"
  >
    <div
      v-if="open"
      role="dialog"
      aria-modal="true"
      aria-labelledby="quick-add-title"
      class="fixed inset-x-4 bottom-4 sm:inset-auto sm:bottom-auto sm:top-1/2 sm:left-1/2
             sm:-translate-x-1/2 sm:-translate-y-1/2 z-50
             bg-white dark:bg-gray-900 rounded-2xl shadow-2xl
             border border-gray-100 dark:border-gray-800
             w-full sm:w-[420px] p-6"
    >
      <!-- Header -->
      <div class="flex items-center justify-between mb-5">
        <h2 id="quick-add-title" class="text-base font-bold text-gray-900 dark:text-gray-100">Quick Add Transaction</h2>
        <button
          @click="close"
          aria-label="Close"
          class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
        >
          <X class="w-4 h-4" />
        </button>
      </div>

      <!-- No accounts state -->
      <div v-if="accounts.length === 0" class="text-center py-6 space-y-2">
        <p class="text-sm text-gray-500 dark:text-gray-400">
          You need at least one account before adding a transaction.
        </p>
        <p class="text-xs text-gray-400 dark:text-gray-500">
          Account management will be available in the Finance section.
        </p>
      </div>

      <!-- Form -->
      <form v-else @submit.prevent="submit" class="space-y-4">

        <!-- Type toggle -->
        <div
          role="group"
          aria-label="Transaction type"
          class="flex gap-1.5 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl"
        >
          <button
            type="button"
            @click="form.type = 'expense'"
            :aria-pressed="form.type === 'expense'"
            class="flex-1 py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
            :class="form.type === 'expense'
              ? 'bg-white dark:bg-gray-700 text-red-600 dark:text-red-400 shadow-sm'
              : 'text-gray-500 dark:text-gray-400'"
          >
            Expense
          </button>
          <button
            type="button"
            @click="form.type = 'income'"
            :aria-pressed="form.type === 'income'"
            class="flex-1 py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
            :class="form.type === 'income'
              ? 'bg-white dark:bg-gray-700 text-emerald-600 dark:text-emerald-400 shadow-sm'
              : 'text-gray-500 dark:text-gray-400'"
          >
            Income
          </button>
          <button
            type="button"
            @click="form.type = 'transfer'"
            :aria-pressed="form.type === 'transfer'"
            class="flex-1 py-2 rounded-lg text-xs sm:text-sm font-semibold transition-colors"
            :class="form.type === 'transfer'
              ? 'bg-white dark:bg-gray-700 text-indigo-600 dark:text-indigo-400 shadow-sm'
              : 'text-gray-500 dark:text-gray-400'"
          >
            Transfer
          </button>
        </div>

        <!-- Amount + currency -->
        <div class="space-y-1.5">
          <label
            for="quick-add-amount"
            class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide"
          >Amount</label>
          <div class="flex gap-2">
            <input
              id="quick-add-amount"
              v-model="form.amount"
              type="number"
              min="0.01"
              step="0.01"
              placeholder="0.00"
              class="flex-1 rounded-xl border border-gray-200 dark:border-gray-700
                     bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm font-mono
                     focus:outline-none focus:ring-2 focus:ring-indigo-500
                     text-gray-900 dark:text-gray-100"
              required
            />
            <span
              class="px-3 py-2.5 rounded-xl bg-gray-100 dark:bg-gray-800
                     text-sm font-mono font-semibold text-gray-600 dark:text-gray-300
                     border border-gray-200 dark:border-gray-700 shrink-0"
            >
              {{ form.currency }}
            </span>
          </div>
        </div>

        <!-- Transfer: From / To -->
        <template v-if="form.type === 'transfer'">
          <p v-if="accounts.length < 2" class="text-sm text-amber-600 dark:text-amber-400">
            Add another account in Finance to transfer between accounts.
          </p>
          <div class="space-y-1.5">
            <label for="quick-add-from" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">From</label>
            <select
              id="quick-add-from"
              v-model="form.account_id"
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                     bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                     focus:outline-none focus:ring-2 focus:ring-indigo-500
                     text-gray-900 dark:text-gray-100"
            >
              <option v-for="acc in accounts" :key="acc.id" :value="acc.id">
                {{ acc.name }} ({{ acc.currency }})
              </option>
            </select>
          </div>
          <div class="space-y-1.5">
            <label for="quick-add-to" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">To</label>
            <select
              id="quick-add-to"
              v-model="form.counterparty_account_id"
              :disabled="transferToChoices.length === 0"
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                     bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                     focus:outline-none focus:ring-2 focus:ring-indigo-500
                     text-gray-900 dark:text-gray-100 disabled:opacity-50"
            >
              <option v-for="acc in transferToChoices" :key="acc.id" :value="acc.id">
                {{ acc.name }} ({{ acc.currency }})
              </option>
            </select>
          </div>
        </template>

        <!-- Account (income / expense) -->
        <div v-else class="space-y-1.5">
          <label for="quick-add-account" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Account</label>
          <select
            id="quick-add-account"
            v-model="form.account_id"
            class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                   bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                   focus:outline-none focus:ring-2 focus:ring-indigo-500
                   text-gray-900 dark:text-gray-100"
          >
            <option v-for="acc in accounts" :key="acc.id" :value="acc.id">
              {{ acc.name }} ({{ acc.currency }})
            </option>
          </select>
        </div>

        <!-- Date -->
        <div class="space-y-1.5">
          <label for="quick-add-date" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date</label>
          <input
            id="quick-add-date"
            v-model="form.date"
            type="date"
            class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                   bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                   focus:outline-none focus:ring-2 focus:ring-indigo-500
                   text-gray-900 dark:text-gray-100"
            required
          />
        </div>

        <!-- Notes -->
        <div class="space-y-1.5">
          <label for="quick-add-notes" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Notes <span class="normal-case font-normal">(optional)</span></label>
          <input
            id="quick-add-notes"
            v-model="form.notes"
            type="text"
            placeholder="e.g. Coffee, Salary, Rent…"
            maxlength="200"
            class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                   bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                   focus:outline-none focus:ring-2 focus:ring-indigo-500
                   text-gray-900 dark:text-gray-100"
          />
        </div>

        <!-- Error -->
        <p
          v-if="errorMsg"
          role="alert"
          aria-live="assertive"
          class="text-sm text-red-500"
        >{{ errorMsg }}</p>

        <!-- Submit -->
        <button
          type="submit"
          :disabled="!isValid || isPending"
          class="w-full py-3 rounded-xl font-semibold text-sm text-white transition-colors
                 flex items-center justify-center gap-2
                 disabled:opacity-50 disabled:cursor-not-allowed"
          :class="form.type === 'income'
            ? 'bg-emerald-600 hover:bg-emerald-700'
            : form.type === 'transfer'
              ? 'bg-indigo-600 hover:bg-indigo-700'
              : 'bg-red-500 hover:bg-red-600'"
        >
          <span v-if="isPending">Saving…</span>
          <span v-else class="flex items-center gap-2">
            <Plus class="w-4 h-4" />
            Add {{ form.type === 'transfer' ? 'transfer' : form.type === 'income' ? 'Income' : 'Expense' }}
          </span>
        </button>
      </form>
    </div>
  </Transition>
</template>
