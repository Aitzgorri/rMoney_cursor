<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'

const API = 'http://127.0.0.1:8000'

type TxType = 'income' | 'expense'

interface Transaction {
  id: number
  account_id: number
  date: string
  amount: string
  type: TxType
  description: string
}

interface Account {
  id: number
  name: string
  currency: string
}

const accounts = ref<Account[]>([])
const transactions = ref<Transaction[]>([])
const error = ref<string | null>(null)
const submitting = ref(false)

const form = ref({
  account_id: 1,
  date: new Date().toISOString().slice(0, 10),
  amount: '',
  type: 'expense' as TxType,
  description: '',
})

const balance = computed(() => {
  return transactions.value.reduce((sum, tx) => {
    const amt = parseFloat(tx.amount)
    return tx.type === 'income' ? sum + amt : sum - amt
  }, 0)
})

const currency = computed(() => accounts.value[0]?.currency ?? 'EUR')

function fmt(amount: number) {
  return new Intl.NumberFormat('de-DE', {
    style: 'currency',
    currency: currency.value,
  }).format(amount)
}

async function load() {
  try {
    const [accs, txs] = await Promise.all([
      fetch(`${API}/accounts`).then(r => r.json()),
      fetch(`${API}/transactions`).then(r => r.json()),
    ])
    accounts.value = accs
    transactions.value = txs
    if (accs.length > 0) form.value.account_id = accs[0].id
  } catch {
    error.value = 'Cannot reach the backend. Make sure rMoney-backend is running on port 8000.'
  }
}

async function addTransaction() {
  if (!form.value.amount || isNaN(parseFloat(form.value.amount))) return
  submitting.value = true
  error.value = null
  try {
    const res = await fetch(`${API}/transactions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...form.value,
        amount: parseFloat(form.value.amount),
      }),
    })
    if (!res.ok) throw new Error(await res.text())
    const tx: Transaction = await res.json()
    transactions.value.unshift(tx)
    form.value.amount = ''
    form.value.description = ''
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : 'Unknown error'
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="min-h-screen bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 font-sans">
    <!-- Header -->
    <header class="bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800 px-6 py-4">
      <h1 class="text-2xl font-bold tracking-tight text-indigo-600 dark:text-indigo-400">rMoney</h1>
    </header>

    <main class="max-w-2xl mx-auto px-4 py-8 space-y-6">

      <!-- Error banner -->
      <div v-if="error" class="bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-700 text-red-700 dark:text-red-300 rounded-xl px-4 py-3 text-sm">
        {{ error }}
      </div>

      <!-- Balance card -->
      <div class="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-6">
        <p class="text-sm text-gray-500 dark:text-gray-400 uppercase tracking-widest font-medium mb-1">Balance</p>
        <p
          class="text-4xl font-bold tabular-nums"
          :class="balance >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'"
        >
          {{ fmt(balance) }}
        </p>
        <p v-if="accounts[0]" class="text-sm text-gray-400 dark:text-gray-500 mt-1">{{ accounts[0].name }}</p>
      </div>

      <!-- Add transaction form -->
      <div class="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 p-6">
        <h2 class="text-base font-semibold mb-4">New Transaction</h2>
        <form @submit.prevent="addTransaction" class="space-y-3">
          <!-- Type toggle -->
          <div class="flex rounded-lg overflow-hidden border border-gray-200 dark:border-gray-700 text-sm font-medium">
            <button
              type="button"
              @click="form.type = 'expense'"
              :class="form.type === 'expense'
                ? 'bg-red-500 text-white'
                : 'bg-white dark:bg-gray-800 text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-700'"
              class="flex-1 py-2 transition-colors"
            >Expense</button>
            <button
              type="button"
              @click="form.type = 'income'"
              :class="form.type === 'income'
                ? 'bg-emerald-500 text-white'
                : 'bg-white dark:bg-gray-800 text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-700'"
              class="flex-1 py-2 transition-colors"
            >Income</button>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <!-- Amount -->
            <input
              v-model="form.amount"
              type="number"
              min="0.01"
              step="0.01"
              placeholder="Amount"
              required
              class="col-span-1 rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
            <!-- Date -->
            <input
              v-model="form.date"
              type="date"
              required
              class="col-span-1 rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
          </div>

          <!-- Description -->
          <input
            v-model="form.description"
            type="text"
            placeholder="Description (optional)"
            class="w-full rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
          />

          <button
            type="submit"
            :disabled="submitting"
            class="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-sm font-semibold transition-colors"
          >
            {{ submitting ? 'Saving…' : 'Add Transaction' }}
          </button>
        </form>
      </div>

      <!-- Transaction list -->
      <div class="bg-white dark:bg-gray-900 rounded-2xl shadow-sm border border-gray-100 dark:border-gray-800 divide-y divide-gray-100 dark:divide-gray-800">
        <div v-if="transactions.length === 0" class="px-6 py-8 text-center text-sm text-gray-400 dark:text-gray-500">
          No transactions yet. Add one above.
        </div>
        <div
          v-for="tx in transactions"
          :key="tx.id"
          class="flex items-center justify-between px-6 py-4"
        >
          <div class="flex items-center gap-3 min-w-0">
            <span
              class="w-2 h-2 rounded-full shrink-0"
              :class="tx.type === 'income' ? 'bg-emerald-400' : 'bg-red-400'"
            />
            <div class="min-w-0">
              <p class="text-sm font-medium truncate">{{ tx.description || '—' }}</p>
              <p class="text-xs text-gray-400 dark:text-gray-500">{{ tx.date }}</p>
            </div>
          </div>
          <span
            class="text-sm font-semibold tabular-nums ml-4 shrink-0"
            :class="tx.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'"
          >
            {{ tx.type === 'income' ? '+' : '−' }}{{ fmt(parseFloat(tx.amount)) }}
          </span>
        </div>
      </div>

    </main>
  </div>
</template>
