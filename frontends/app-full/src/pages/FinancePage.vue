<script setup lang="ts">
import { Wallet } from 'lucide-vue-next'
</script>

<template>
  <div class="px-6 py-8 max-w-5xl mx-auto space-y-6">
    <div class="flex items-center gap-3">
      <Wallet class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
      <h1 class="text-2xl font-bold tracking-tight">Finance</h1>
    </div>

    <div class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm">
      <div class="px-5 py-4 border-b border-gray-100 dark:border-gray-800 flex items-center justify-between">
        <p class="font-semibold text-sm">Transactions</p>
        <button
          class="text-xs font-medium text-indigo-600 dark:text-indigo-400
                 bg-indigo-50 dark:bg-indigo-900/30 px-3 py-1.5 rounded-lg
                 hover:bg-indigo-100 dark:hover:bg-indigo-900/50 transition-colors"
          disabled
        >
          + Add Transaction
        </button>
      </div>
      <div class="px-5 py-10 text-center text-sm text-gray-400 dark:text-gray-500">
        Full transaction management coming in Phase 10.
      </div>
    </div>
  </div>
</template>
