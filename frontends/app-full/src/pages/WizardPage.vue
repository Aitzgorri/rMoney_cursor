<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { CheckCircle, ChevronLeft, ChevronRight, Globe, Coins, Network, Sparkles } from 'lucide-vue-next'
import { useSettingsStore } from '@/stores/settings'
import { useAppStore } from '@/stores/app'

const router  = useRouter()
const store   = useSettingsStore()
const appStore = useAppStore()

// ── Wizard state ─────────────────────────────────────────────────────────────
const step = ref(0)           // 0 = welcome, 1-3 = steps, 4 = done
const saving = ref(false)
const error  = ref('')

const form = ref({
  locale:       'en-GB',
  base_currency: 'EUR',
  date_format:  'YYYY-MM-DD',
  theme:        'system',
  network_mode: false,
})

// ── Options ──────────────────────────────────────────────────────────────────
const locales = [
  { value: 'en-GB', label: 'English (UK)' },
  { value: 'en-US', label: 'English (US)' },
  { value: 'de-DE', label: 'Deutsch (DE)' },
  { value: 'fr-FR', label: 'Français (FR)' },
  { value: 'es-ES', label: 'Español (ES)' },
  { value: 'it-IT', label: 'Italiano (IT)' },
  { value: 'pt-PT', label: 'Português (PT)' },
  { value: 'nl-NL', label: 'Nederlands (NL)' },
  { value: 'pl-PL', label: 'Polski (PL)' },
  { value: 'cs-CZ', label: 'Čeština (CZ)' },
  { value: 'sk-SK', label: 'Slovenčina (SK)' },
  { value: 'hu-HU', label: 'Magyar (HU)' },
  { value: 'hr-HR', label: 'Hrvatski (HR)' },
  { value: 'ro-RO', label: 'Română (RO)' },
  { value: 'sv-SE', label: 'Svenska (SE)' },
  { value: 'da-DK', label: 'Dansk (DK)' },
  { value: 'nb-NO', label: 'Norsk (NO)' },
  { value: 'fi-FI', label: 'Suomi (FI)' },
]

const currencies = [
  { value: 'EUR', label: '€  Euro (EUR)' },
  { value: 'USD', label: '$  US Dollar (USD)' },
  { value: 'GBP', label: '£  British Pound (GBP)' },
  { value: 'CHF', label: 'Fr Swiss Franc (CHF)' },
  { value: 'CZK', label: 'Kč Czech Koruna (CZK)' },
  { value: 'PLN', label: 'zł Polish Zloty (PLN)' },
  { value: 'HUF', label: 'Ft Hungarian Forint (HUF)' },
  { value: 'RON', label: 'lei Romanian Leu (RON)' },
  { value: 'SEK', label: 'kr Swedish Krona (SEK)' },
  { value: 'DKK', label: 'kr Danish Krone (DKK)' },
  { value: 'NOK', label: 'kr Norwegian Krone (NOK)' },
  { value: 'HRK', label: 'kn Croatian Kuna (HRK)' },
  { value: 'BGN', label: 'lv Bulgarian Lev (BGN)' },
  { value: 'CAD', label: 'C$ Canadian Dollar (CAD)' },
  { value: 'AUD', label: 'A$ Australian Dollar (AUD)' },
  { value: 'JPY', label: '¥  Japanese Yen (JPY)' },
]

const dateFormats = [
  { value: 'YYYY-MM-DD', label: '2026-03-17  (ISO 8601)' },
  { value: 'DD.MM.YYYY', label: '17.03.2026  (European)' },
  { value: 'DD/MM/YYYY', label: '17/03/2026  (UK / EU)' },
  { value: 'MM/DD/YYYY', label: '03/17/2026  (US)' },
]

// ── Progress bar ─────────────────────────────────────────────────────────────
const TOTAL_STEPS = 3
const progress = computed(() =>
  step.value === 0 ? 0 : Math.min((step.value / TOTAL_STEPS) * 100, 100),
)

// ── Navigation ────────────────────────────────────────────────────────────────
function next() { step.value++ }
function back() { if (step.value > 1) step.value-- }

async function finish() {
  saving.value = true
  error.value  = ''
  try {
    const res = await fetch(`${store.backendUrl}/wizard/complete`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(form.value),
    })
    if (!res.ok) throw new Error(`Server returned ${res.status}`)
    appStore.markCompleted()
    step.value = 4          // show "done" screen
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : 'Unknown error'
  } finally {
    saving.value = false
  }
}

function goToDashboard() {
  router.replace('/')
}
</script>

<template>
  <div
    class="flex min-w-0 w-full min-h-screen flex-1 items-center justify-center bg-linear-to-br from-indigo-50 via-white to-purple-50 p-4
           dark:from-gray-950 dark:via-gray-900 dark:to-indigo-950"
  >
    <div class="w-full max-w-lg">

      <!-- ── Card ──────────────────────────────────────────────────────────── -->
      <div
        class="bg-white dark:bg-gray-900 rounded-3xl shadow-xl
               border border-gray-100 dark:border-gray-800 overflow-hidden"
      >
        <!-- Progress bar (hidden on welcome + done) -->
        <div
          v-if="step > 0 && step <= TOTAL_STEPS"
          class="h-1 bg-gray-100 dark:bg-gray-800"
        >
          <div
            class="h-full bg-indigo-500 transition-all duration-500 ease-out"
            :style="{ width: `${progress}%` }"
          />
        </div>

        <div class="px-8 py-10">

          <!-- ══ Step 0 — Welcome ════════════════════════════════════════════ -->
          <Transition name="fade" mode="out-in">
          <div v-if="step === 0" key="welcome" class="text-center space-y-6">
            <div class="flex justify-center">
              <div
                class="w-16 h-16 rounded-2xl bg-indigo-600 flex items-center justify-center
                       shadow-lg shadow-indigo-200 dark:shadow-indigo-900/40"
              >
                <span class="text-2xl font-black text-white">r</span>
              </div>
            </div>
            <div>
              <h1 class="text-3xl font-black text-gray-900 dark:text-gray-100 tracking-tight">
                Welcome to rMoney
              </h1>
              <p class="mt-2 text-gray-500 dark:text-gray-400 text-sm leading-relaxed">
                Your local-first personal finance tracker.<br>
                Let's take two minutes to set things up.
              </p>
            </div>
            <button
              @click="next"
              class="w-full py-3 px-6 rounded-xl bg-indigo-600 hover:bg-indigo-700
                     text-white font-semibold text-sm transition-colors
                     flex items-center justify-center gap-2"
            >
              Get started
              <ChevronRight class="w-4 h-4" />
            </button>
          </div>
          </Transition>

          <!-- ══ Step 1 — Locale & Date format ══════════════════════════════ -->
          <Transition name="fade" mode="out-in">
          <div v-if="step === 1" key="locale" class="space-y-6">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-lg bg-indigo-50 dark:bg-indigo-900/30 flex items-center justify-center">
                <Globe class="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
              </div>
              <div>
                <h2 class="font-bold text-gray-900 dark:text-gray-100">Language &amp; Region</h2>
                <p class="text-xs text-gray-500 dark:text-gray-400">Step 1 of {{ TOTAL_STEPS }}</p>
              </div>
            </div>

            <div class="space-y-4">
              <div class="space-y-1.5">
                <label class="text-sm font-medium text-gray-700 dark:text-gray-300">Language</label>
                <select
                  v-model="form.locale"
                  class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                         bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                         focus:outline-none focus:ring-2 focus:ring-indigo-500
                         text-gray-900 dark:text-gray-100"
                >
                  <option v-for="opt in locales" :key="opt.value" :value="opt.value">
                    {{ opt.label }}
                  </option>
                </select>
              </div>

              <div class="space-y-1.5">
                <label class="text-sm font-medium text-gray-700 dark:text-gray-300">Date format</label>
                <select
                  v-model="form.date_format"
                  class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                         bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm
                         focus:outline-none focus:ring-2 focus:ring-indigo-500
                         text-gray-900 dark:text-gray-100"
                >
                  <option v-for="opt in dateFormats" :key="opt.value" :value="opt.value">
                    {{ opt.label }}
                  </option>
                </select>
              </div>
            </div>

            <div class="flex gap-3">
              <button
                @click="back"
                class="flex-1 py-2.5 rounded-xl border border-gray-200 dark:border-gray-700
                       text-sm font-medium text-gray-600 dark:text-gray-400
                       hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors
                       flex items-center justify-center gap-2"
              >
                <ChevronLeft class="w-4 h-4" /> Back
              </button>
              <button
                @click="next"
                class="flex-2 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700
                       text-white text-sm font-semibold transition-colors
                       flex items-center justify-center gap-2"
              >
                Next <ChevronRight class="w-4 h-4" />
              </button>
            </div>
          </div>
          </Transition>

          <!-- ══ Step 2 — Currency ══════════════════════════════════════════ -->
          <Transition name="fade" mode="out-in">
          <div v-if="step === 2" key="currency" class="space-y-6">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-lg bg-emerald-50 dark:bg-emerald-900/30 flex items-center justify-center">
                <Coins class="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
              </div>
              <div>
                <h2 class="font-bold text-gray-900 dark:text-gray-100">Base Currency</h2>
                <p class="text-xs text-gray-500 dark:text-gray-400">Step 2 of {{ TOTAL_STEPS }}</p>
              </div>
            </div>

            <div class="space-y-1.5">
              <label class="text-sm font-medium text-gray-700 dark:text-gray-300">
                Your main currency
              </label>
              <select
                v-model="form.base_currency"
                class="w-full rounded-xl border border-gray-200 dark:border-gray-700
                       bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm font-mono
                       focus:outline-none focus:ring-2 focus:ring-emerald-500
                       text-gray-900 dark:text-gray-100"
              >
                <option v-for="opt in currencies" :key="opt.value" :value="opt.value">
                  {{ opt.label }}
                </option>
              </select>
              <p class="text-xs text-gray-400 dark:text-gray-500">
                Used as the default for new accounts and for totals on the dashboard.
                You can still record transactions in any currency.
              </p>
            </div>

            <div class="flex gap-3">
              <button
                @click="back"
                class="flex-1 py-2.5 rounded-xl border border-gray-200 dark:border-gray-700
                       text-sm font-medium text-gray-600 dark:text-gray-400
                       hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors
                       flex items-center justify-center gap-2"
              >
                <ChevronLeft class="w-4 h-4" /> Back
              </button>
              <button
                @click="next"
                class="flex-2 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700
                       text-white text-sm font-semibold transition-colors
                       flex items-center justify-center gap-2"
              >
                Next <ChevronRight class="w-4 h-4" />
              </button>
            </div>
          </div>
          </Transition>

          <!-- ══ Step 3 — Network mode ══════════════════════════════════════ -->
          <Transition name="fade" mode="out-in">
          <div v-if="step === 3" key="network" class="space-y-6">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-lg bg-violet-50 dark:bg-violet-900/30 flex items-center justify-center">
                <Network class="w-5 h-5 text-violet-600 dark:text-violet-400" />
              </div>
              <div>
                <h2 class="font-bold text-gray-900 dark:text-gray-100">Access Mode</h2>
                <p class="text-xs text-gray-500 dark:text-gray-400">Step 3 of {{ TOTAL_STEPS }}</p>
              </div>
            </div>

            <!-- Mode cards -->
            <div class="space-y-3">
              <!-- Local only -->
              <button
                @click="form.network_mode = false"
                class="w-full text-left rounded-xl border-2 p-4 transition-all"
                :class="!form.network_mode
                  ? 'border-indigo-500 bg-indigo-50 dark:bg-indigo-900/20'
                  : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600'"
              >
                <div class="flex items-start gap-3">
                  <span
                    class="mt-0.5 w-4 h-4 rounded-full border-2 flex items-center justify-center shrink-0"
                    :class="!form.network_mode ? 'border-indigo-500' : 'border-gray-300 dark:border-gray-600'"
                  >
                    <span
                      v-if="!form.network_mode"
                      class="w-2 h-2 rounded-full bg-indigo-500"
                    />
                  </span>
                  <div>
                    <p class="text-sm font-semibold text-gray-900 dark:text-gray-100">
                      This device only <span class="text-xs font-normal text-gray-400">(recommended)</span>
                    </p>
                    <p class="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
                      Backend listens on localhost only. No password required.
                      Most secure option for a single-user setup.
                    </p>
                  </div>
                </div>
              </button>

              <!-- Network mode -->
              <button
                @click="form.network_mode = true"
                class="w-full text-left rounded-xl border-2 p-4 transition-all"
                :class="form.network_mode
                  ? 'border-indigo-500 bg-indigo-50 dark:bg-indigo-900/20'
                  : 'border-gray-200 dark:border-gray-700 hover:border-gray-300 dark:hover:border-gray-600'"
              >
                <div class="flex items-start gap-3">
                  <span
                    class="mt-0.5 w-4 h-4 rounded-full border-2 flex items-center justify-center shrink-0"
                    :class="form.network_mode ? 'border-indigo-500' : 'border-gray-300 dark:border-gray-600'"
                  >
                    <span
                      v-if="form.network_mode"
                      class="w-2 h-2 rounded-full bg-indigo-500"
                    />
                  </span>
                  <div>
                    <p class="text-sm font-semibold text-gray-900 dark:text-gray-100">
                      Network access
                    </p>
                    <p class="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
                      Backend accepts connections from your local network.
                      A password will be required on all devices.
                      Set your password in Settings after setup.
                    </p>
                  </div>
                </div>
              </button>
            </div>

            <p v-if="error" class="text-sm text-red-500">{{ error }}</p>

            <div class="flex gap-3">
              <button
                @click="back"
                :disabled="saving"
                class="flex-1 py-2.5 rounded-xl border border-gray-200 dark:border-gray-700
                       text-sm font-medium text-gray-600 dark:text-gray-400
                       hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors
                       flex items-center justify-center gap-2
                       disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <ChevronLeft class="w-4 h-4" /> Back
              </button>
              <button
                @click="finish"
                :disabled="saving"
                class="flex-2 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700
                       text-white text-sm font-semibold transition-colors
                       flex items-center justify-center gap-2
                       disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <span v-if="saving">Saving…</span>
                <span v-else class="flex items-center gap-2">
                  Finish setup <Sparkles class="w-4 h-4" />
                </span>
              </button>
            </div>
          </div>
          </Transition>

          <!-- ══ Step 4 — Done ══════════════════════════════════════════════ -->
          <Transition name="fade" mode="out-in">
          <div v-if="step === 4" key="done" class="text-center space-y-6">
            <div class="flex justify-center">
              <CheckCircle class="w-16 h-16 text-emerald-500" />
            </div>
            <div>
              <h2 class="text-2xl font-black text-gray-900 dark:text-gray-100">
                You're all set!
              </h2>
              <p class="mt-2 text-sm text-gray-500 dark:text-gray-400 leading-relaxed">
                rMoney is ready. Start by adding your first account
                and recording a transaction.
              </p>
              <div
                class="mt-4 mx-auto max-w-xs text-xs text-left bg-gray-50 dark:bg-gray-800
                       rounded-xl px-4 py-3 space-y-1 text-gray-600 dark:text-gray-400"
              >
                <p><span class="font-semibold text-gray-700 dark:text-gray-300">Language:</span>
                   {{ locales.find(l => l.value === form.locale)?.label }}</p>
                <p><span class="font-semibold text-gray-700 dark:text-gray-300">Currency:</span>
                   {{ form.base_currency }}</p>
                <p><span class="font-semibold text-gray-700 dark:text-gray-300">Date format:</span>
                   {{ dateFormats.find(d => d.value === form.date_format)?.label }}</p>
                <p><span class="font-semibold text-gray-700 dark:text-gray-300">Access mode:</span>
                   {{ form.network_mode ? 'Network' : 'Local only' }}</p>
              </div>
            </div>
            <button
              @click="goToDashboard"
              class="w-full py-3 px-6 rounded-xl bg-indigo-600 hover:bg-indigo-700
                     text-white font-semibold text-sm transition-colors"
            >
              Open rMoney
            </button>
          </div>
          </Transition>

        </div>
      </div>

      <!-- Step indicator dots (visible during steps 1-3) -->
      <div v-if="step >= 1 && step <= TOTAL_STEPS" class="flex justify-center gap-2 mt-5">
        <span
          v-for="i in TOTAL_STEPS"
          :key="i"
          class="w-2 h-2 rounded-full transition-all duration-300"
          :class="i === step
            ? 'bg-indigo-500 w-4'
            : i < step
              ? 'bg-indigo-300 dark:bg-indigo-700'
              : 'bg-gray-200 dark:bg-gray-700'"
        />
      </div>

    </div>
  </div>
</template>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.fade-enter-from {
  opacity: 0;
  transform: translateX(12px);
}
.fade-leave-to {
  opacity: 0;
  transform: translateX(-12px);
}
</style>
