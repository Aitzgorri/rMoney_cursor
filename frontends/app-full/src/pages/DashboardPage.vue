<script setup lang="ts">
import { LayoutDashboard } from 'lucide-vue-next'
</script>

<template>
  <div class="px-6 py-8 max-w-5xl mx-auto space-y-6">
    <!-- Page header -->
    <div class="flex items-center gap-3">
      <LayoutDashboard class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
      <h1 class="text-2xl font-bold tracking-tight">Dashboard</h1>
    </div>

    <!-- Placeholder grid -->
    <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
      <div
        v-for="card in ['Net Worth', 'This Month', 'Upcoming', 'Envelopes']"
        :key="card"
        class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800
               p-5 flex flex-col gap-2 shadow-sm"
      >
        <p class="text-xs font-medium uppercase tracking-widest text-gray-400 dark:text-gray-500">
          {{ card }}
        </p>
        <div class="h-7 w-24 rounded bg-gray-100 dark:bg-gray-800 animate-pulse" />
      </div>
    </div>

    <!-- Recent transactions placeholder -->
    <div class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm">
      <div class="px-5 py-4 border-b border-gray-100 dark:border-gray-800">
        <p class="font-semibold text-sm">Recent Transactions</p>
      </div>
      <div class="px-5 py-10 text-center text-sm text-gray-400 dark:text-gray-500">
        Transaction list coming in Phase 10.
      </div>
    </div>
  </div>
</template>
