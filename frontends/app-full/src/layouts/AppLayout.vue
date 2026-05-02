<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import {
  LayoutDashboard,
  Wallet,
  PiggyBank,
  Tags,
  Settings,
  WifiOff,
  Download,
  X,
} from 'lucide-vue-next'
import { useSettingsStore } from '@/stores/settings'
import { useAppStore } from '@/stores/app'
import { computed, watch } from 'vue'
import { RouterView, RouterLink, useRoute } from 'vue-router'

const store    = useSettingsStore()
const appStore = useAppStore()
const route    = useRoute()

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
// Update check — runs once per session after the first successful health ping
// ---------------------------------------------------------------------------
watch(healthData, (data) => {
  if (data?.version) {
    appStore.checkUpdate(data.version)
  }
}, { once: true })

// Open the release URL in the system browser.
// In Tauri, uses the opener plugin; in a plain browser uses window.open.
async function openReleaseUrl(): Promise<void> {
  const url = appStore.releaseUrl
  if (!url) return
  try {
    // tauri-plugin-opener is only available inside the packaged Tauri app.
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    if ((window as any).__TAURI_INTERNALS__) {
      const { openUrl } = await import('@tauri-apps/plugin-opener')
      await openUrl(url)
    } else {
      window.open(url, '_blank', 'noopener,noreferrer')
    }
  } catch {
    // Fallback if the import fails (e.g. plugin not registered in dev mode).
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}

// ---------------------------------------------------------------------------
// Navigation items
// ---------------------------------------------------------------------------
const navItems = [
  { to: '/',         name: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/finance',  name: 'finance',   label: 'Finance',   icon: Wallet },
  { to: '/budget',           name: 'budget',           label: 'Budget',         icon: PiggyBank },
  { to: '/category-budget', name: 'category-budget', label: 'Cat. budget',    icon: Tags },
  { to: '/settings', name: 'settings',  label: 'Settings',  icon: Settings },
]

function isActive(name: string) {
  return route.name === name
}
</script>

<template>
  <div
    class="flex h-full min-h-0 min-w-0 flex-1 flex-row overflow-hidden bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100"
  >

    <!-- Skip-to-main-content link (visible only on keyboard focus) -->
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:absolute focus:z-100 focus:top-2 focus:left-2
             focus:px-4 focus:py-2 focus:bg-indigo-600 focus:text-white focus:rounded-lg
             focus:text-sm focus:font-semibold"
    >
      Skip to main content
    </a>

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
      <nav aria-label="Main navigation" class="flex-1 px-2 py-4 space-y-0.5">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :aria-current="isActive(item.name) ? 'page' : undefined"
          class="flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors"
          :class="isActive(item.name)
            ? 'bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300'
            : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 hover:text-gray-900 dark:hover:text-gray-100'"
        >
          <component :is="item.icon" class="w-4 h-4 shrink-0" aria-hidden="true" />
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

    <!-- ── Main column (`min-h-0` lets `flex-1` main shrink so nested pages scroll in WebView/flex) ── -->
    <div class="flex flex-col flex-1 min-w-0 min-h-0">

      <!-- Backend offline banner -->
      <Transition
        enter-active-class="transition-all duration-200"
        enter-from-class="-translate-y-full opacity-0"
        leave-active-class="transition-all duration-200"
        leave-to-class="-translate-y-full opacity-0"
      >
        <div
          v-if="backendOffline"
          role="alert"
          aria-live="assertive"
          class="flex items-center gap-3 px-4 py-2.5 bg-red-600 text-white text-sm font-medium shrink-0"
        >
          <WifiOff class="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>
            Cannot reach the backend at
            <code class="font-mono font-bold">{{ store.backendUrl }}</code>.
            Make sure <strong>rMoney-backend</strong> is running.
          </span>
        </div>
      </Transition>

      <!-- Update available banner -->
      <Transition
        enter-active-class="transition-all duration-200"
        enter-from-class="-translate-y-full opacity-0"
        leave-active-class="transition-all duration-200"
        leave-to-class="-translate-y-full opacity-0"
      >
        <div
          v-if="appStore.updateAvailable && !appStore.updateDismissed"
          role="status"
          aria-live="polite"
          class="flex items-center gap-3 px-4 py-2.5 bg-amber-500 text-white text-sm font-medium shrink-0"
        >
          <Download class="w-4 h-4 shrink-0" aria-hidden="true" />
          <span class="flex-1">
            rMoney v{{ appStore.latestVersion }} is available.
            <button
              @click="openReleaseUrl"
              class="underline underline-offset-2 hover:no-underline font-semibold ml-1"
            >
              Download
            </button>
          </span>
          <button
            @click="appStore.dismissUpdate()"
            class="p-0.5 rounded hover:bg-amber-400 transition-colors"
            aria-label="Dismiss update notification"
          >
            <X class="w-4 h-4" />
          </button>
        </div>
      </Transition>

      <!-- Mobile top bar -->
      <header
        class="md:hidden flex items-center justify-between h-14 px-4 bg-white dark:bg-gray-900
               border-b border-gray-100 dark:border-gray-800 shrink-0"
      >
        <span class="text-lg font-bold text-indigo-600 dark:text-indigo-400">rMoney</span>
      </header>

      <!--
        Nested flex + scroll: `main` gets a definite height from flex-1; inner scrolls.
        Route views use flex-1 min-h-0 (from App.vue) so nested page scroll regions get a real height.
      -->
      <main
        id="main-content"
        class="flex flex-1 flex-col min-h-0 min-w-0 overflow-hidden bg-gray-50 dark:bg-gray-950 text-gray-900 dark:text-gray-100 outline-none"
        tabindex="-1"
      >
        <!-- `flex flex-col` + child `min-h-0` lets route views with `h-full`/`flex-1` get a real height (WebView / nested flex). -->
        <div
          class="flex min-h-0 w-full flex-1 flex-col items-stretch justify-start overflow-y-auto overscroll-y-contain"
        >
          <!-- :key forces a full teardown/remount per child route so queries/watchers do not stack or go stale. -->
          <RouterView v-slot="{ Component }">
            <component
              :is="Component"
              :key="route.fullPath"
              class="flex min-h-0 min-w-0 w-full flex-1 flex-col"
            />
          </RouterView>
        </div>
      </main>

      <!-- ── Bottom nav (mobile) ────────────────────────────────────────── -->
      <nav
        aria-label="Main navigation"
        class="md:hidden flex border-t border-gray-100 dark:border-gray-800
               bg-white dark:bg-gray-900 shrink-0"
      >
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :aria-current="isActive(item.name) ? 'page' : undefined"
          class="flex flex-col items-center gap-0.5 flex-1 py-2 text-[11px] font-medium transition-colors"
          :class="isActive(item.name)
            ? 'text-indigo-600 dark:text-indigo-400'
            : 'text-gray-500 dark:text-gray-500 hover:text-gray-900 dark:hover:text-gray-100'"
        >
          <component :is="item.icon" class="w-5 h-5" aria-hidden="true" />
          {{ item.label }}
        </RouterLink>
      </nav>

    </div>
  </div>
</template>
