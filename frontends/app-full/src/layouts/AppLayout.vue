<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import {
  LayoutDashboard,
  Wallet,
  PiggyBank,
  Settings,
  WifiOff,
} from 'lucide-vue-next'
import { useSettingsStore } from '@/stores/settings'
import { computed } from 'vue'
import { RouterView, RouterLink, useRoute } from 'vue-router'

const store = useSettingsStore()
const route = useRoute()

// ---------------------------------------------------------------------------
// Health check — polls every 15 s; shows offline banner on failure
// ---------------------------------------------------------------------------
const { isError: backendOffline, data: healthData } = useQuery({
  queryKey: computed(() => ['health', store.backendUrl]),
  queryFn: async () => {
    const res = await fetch(`${store.backendUrl}/health`)
    if (!res.ok) throw new Error('Backend offline')
    return res.json() as Promise<{ status: string; version: string }>
  },
  refetchInterval: 15_000,
  retry: 1,
})

// ---------------------------------------------------------------------------
// Navigation items
// ---------------------------------------------------------------------------
const navItems = [
  { to: '/',         name: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/finance',  name: 'finance',   label: 'Finance',   icon: Wallet },
  { to: '/budget',   name: 'budget',    label: 'Budget',    icon: PiggyBank },
  { to: '/settings', name: 'settings',  label: 'Settings',  icon: Settings },
]

function isActive(name: string) {
  return route.name === name
}
</script>

<template>
  <div class="flex h-screen overflow-hidden bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100">

    <!-- ── Sidebar (md+) ─────────────────────────────────────────────────── -->
    <aside
      class="hidden md:flex flex-col w-56 shrink-0 bg-white dark:bg-gray-900
             border-r border-gray-100 dark:border-gray-800"
    >
      <!-- Logo -->
      <div class="px-5 h-14 flex items-center border-b border-gray-100 dark:border-gray-800">
        <span class="text-xl font-bold text-indigo-600 dark:text-indigo-400 tracking-tight">
          rMoney
        </span>
      </div>

      <!-- Nav links -->
      <nav class="flex-1 px-2 py-4 space-y-0.5">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors"
          :class="isActive(item.name)
            ? 'bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300'
            : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 hover:text-gray-900 dark:hover:text-gray-100'"
        >
          <component :is="item.icon" class="w-4 h-4 shrink-0" />
          {{ item.label }}
        </RouterLink>
      </nav>

      <!-- Backend status pill -->
      <div class="px-4 py-4 border-t border-gray-100 dark:border-gray-800">
        <div
          class="flex items-center gap-2 text-xs"
          :class="backendOffline ? 'text-red-500 dark:text-red-400' : 'text-emerald-600 dark:text-emerald-400'"
        >
          <span
            class="w-1.5 h-1.5 rounded-full"
            :class="backendOffline ? 'bg-red-500' : 'bg-emerald-500'"
          />
          <span v-if="backendOffline">Backend offline</span>
          <span v-else>v{{ healthData?.version ?? '…' }}</span>
        </div>
      </div>
    </aside>

    <!-- ── Main column ────────────────────────────────────────────────────── -->
    <div class="flex flex-col flex-1 min-w-0">

      <!-- Backend offline banner -->
      <Transition
        enter-active-class="transition-all duration-200"
        enter-from-class="-translate-y-full opacity-0"
        leave-active-class="transition-all duration-200"
        leave-to-class="-translate-y-full opacity-0"
      >
        <div
          v-if="backendOffline"
          class="flex items-center gap-3 px-4 py-2.5 bg-red-600 text-white text-sm font-medium shrink-0"
        >
          <WifiOff class="w-4 h-4 shrink-0" />
          <span>
            Cannot reach the backend at
            <code class="font-mono font-bold">{{ store.backendUrl }}</code>.
            Make sure <strong>rMoney-backend</strong> is running.
          </span>
        </div>
      </Transition>

      <!-- Mobile top bar -->
      <header
        class="md:hidden flex items-center justify-between h-14 px-4 bg-white dark:bg-gray-900
               border-b border-gray-100 dark:border-gray-800 shrink-0"
      >
        <span class="text-lg font-bold text-indigo-600 dark:text-indigo-400">rMoney</span>
      </header>

      <!-- Page content -->
      <main class="flex-1 overflow-y-auto">
        <RouterView />
      </main>

      <!-- ── Bottom nav (mobile) ────────────────────────────────────────── -->
      <nav
        class="md:hidden flex border-t border-gray-100 dark:border-gray-800
               bg-white dark:bg-gray-900 shrink-0"
      >
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="flex flex-col items-center gap-0.5 flex-1 py-2 text-[11px] font-medium transition-colors"
          :class="isActive(item.name)
            ? 'text-indigo-600 dark:text-indigo-400'
            : 'text-gray-500 dark:text-gray-500 hover:text-gray-900 dark:hover:text-gray-100'"
        >
          <component :is="item.icon" class="w-5 h-5" />
          {{ item.label }}
        </RouterLink>
      </nav>

    </div>
  </div>
</template>
