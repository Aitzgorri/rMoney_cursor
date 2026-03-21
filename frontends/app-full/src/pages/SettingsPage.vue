<script setup lang="ts">
import { ref } from 'vue'
import { Settings, RotateCcw, CheckCircle, Wand2 } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { useSettingsStore } from '@/stores/settings'
import { useAppStore } from '@/stores/app'

const store    = useSettingsStore()
const appStore = useAppStore()
const router   = useRouter()

const urlDraft = ref(store.backendUrl)
const saved = ref(false)

function save() {
  if (!urlDraft.value.trim()) return
  store.setBackendUrl(urlDraft.value)
  saved.value = true
  setTimeout(() => (saved.value = false), 2000)
}

function reset() {
  store.resetBackendUrl()
  urlDraft.value = store.backendUrl
}

function reRunWizard() {
  appStore.wizardCompleted = false
  router.push('/wizard')
}
</script>

<template>
  <div class="px-6 py-8 max-w-2xl mx-auto space-y-6">
    <div class="flex items-center gap-3">
      <Settings class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
      <h1 class="text-2xl font-bold tracking-tight">Settings</h1>
    </div>

    <!-- Connection -->
    <section
      class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm divide-y divide-gray-100 dark:divide-gray-800"
    >
      <div class="px-5 py-4">
        <p class="font-semibold text-sm">Backend connection</p>
        <p class="text-xs text-gray-400 dark:text-gray-500 mt-0.5">
          The URL where rMoney-backend is running.
        </p>
      </div>

      <div class="px-5 py-5 space-y-3">
        <label class="block text-sm font-medium text-gray-700 dark:text-gray-300">
          Backend URL
        </label>
        <div class="flex gap-2">
          <input
            v-model="urlDraft"
            type="url"
            placeholder="http://127.0.0.1:8000"
            class="flex-1 rounded-lg border border-gray-200 dark:border-gray-700
                   bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm font-mono
                   focus:outline-none focus:ring-2 focus:ring-indigo-400
                   dark:text-gray-100 placeholder-gray-400"
            @keyup.enter="save"
          />
          <button
            @click="save"
            class="flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-semibold
                   bg-indigo-600 hover:bg-indigo-700 text-white transition-colors shrink-0"
          >
            <CheckCircle v-if="saved" class="w-4 h-4" />
            {{ saved ? 'Saved' : 'Save' }}
          </button>
          <button
            @click="reset"
            title="Reset to default"
            class="p-2 rounded-lg border border-gray-200 dark:border-gray-700
                   text-gray-500 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800
                   transition-colors"
          >
            <RotateCcw class="w-4 h-4" />
          </button>
        </div>
        <p class="text-xs text-gray-400 dark:text-gray-500">
          Default: <code class="font-mono">http://127.0.0.1:8000</code>
          &nbsp;·&nbsp; Change to your NAS IP for remote access.
        </p>
      </div>
    </section>

    <!-- Setup wizard -->
    <section
      class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm divide-y divide-gray-100 dark:divide-gray-800"
    >
      <div class="px-5 py-4">
        <p class="font-semibold text-sm">Setup Wizard</p>
        <p class="text-xs text-gray-400 dark:text-gray-500 mt-0.5">
          Re-run the first-run setup wizard to change your locale, currency, or access mode.
        </p>
      </div>
      <div class="px-5 py-4">
        <button
          @click="reRunWizard"
          class="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium
                 border border-gray-200 dark:border-gray-700
                 text-gray-700 dark:text-gray-300
                 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
        >
          <Wand2 class="w-4 h-4 text-indigo-500" />
          Re-run setup wizard
        </button>
      </div>
    </section>

    <!-- About -->
    <section
      class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm divide-y divide-gray-100 dark:divide-gray-800"
    >
      <div class="px-5 py-4">
        <p class="font-semibold text-sm">About</p>
      </div>
      <div class="px-5 py-4 space-y-1 text-sm text-gray-500 dark:text-gray-400">
        <p><span class="font-medium text-gray-700 dark:text-gray-300">App:</span> rMoney</p>
        <p><span class="font-medium text-gray-700 dark:text-gray-300">Version:</span> 0.1.0</p>
        <p>
          <span class="font-medium text-gray-700 dark:text-gray-300">Backend:</span>
          {{ store.backendUrl }}
        </p>
      </div>
    </section>
  </div>
</template>
