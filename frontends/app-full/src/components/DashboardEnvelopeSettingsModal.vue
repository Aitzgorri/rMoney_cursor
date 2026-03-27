<script setup lang="ts">
import { onMounted, onUnmounted, computed } from 'vue'
import type { EnvelopeOut } from '@/api/client'
import { flattenEnvelopesTree, envelopeTreeSegment } from '@/utils/envelopes'
import { useDashboardEnvelopeWidgetStore } from '@/stores/dashboardEnvelopeWidget'

const props = defineProps<{
  open: boolean
  envelopes: EnvelopeOut[]
}>()

const emit = defineEmits<{ close: [] }>()

const envWidget = useDashboardEnvelopeWidgetStore()

const rows = computed(() => flattenEnvelopesTree(props.envelopes ?? []))

function onKeydown(e: KeyboardEvent) {
  if (props.open && e.key === 'Escape') emit('close')
}

onMounted(() => document.addEventListener('keydown', onKeydown))
onUnmounted(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Transition
    enter-active-class="transition-opacity duration-150"
    enter-from-class="opacity-0"
    leave-active-class="transition-opacity duration-150"
    leave-to-class="opacity-0"
  >
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="dash-env-settings-title"
        class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800
               w-full max-w-md max-h-[min(85vh,32rem)] flex flex-col"
      >
        <div class="px-5 py-4 border-b border-gray-100 dark:border-gray-800 shrink-0">
          <h2 id="dash-env-settings-title" class="text-base font-bold text-gray-900 dark:text-gray-100">
            Envelope widget
          </h2>
          <p class="text-xs text-gray-500 dark:text-gray-400 mt-1">
            For each envelope, show current envelope balance divided by days left in the planning period (including today).
          </p>
        </div>
        <ul class="overflow-y-auto divide-y divide-gray-50 dark:divide-gray-800 flex-1 min-h-0">
          <li
            v-for="{ env, depth } in rows"
            :key="env.id"
            class="px-5 py-2.5 flex items-center justify-between gap-3"
          >
            <label
              :for="'dash-env-daily-' + env.id"
              class="text-sm text-gray-700 dark:text-gray-300 min-w-0 cursor-pointer truncate"
              :style="{ paddingLeft: `${depth * 14}px` }"
            >
              {{ envelopeTreeSegment(env) }}
            </label>
            <input
              :id="'dash-env-daily-' + env.id"
              type="checkbox"
              class="rounded border-gray-300 dark:border-gray-600 text-indigo-600 focus:ring-indigo-500 shrink-0"
              :checked="envWidget.showDailyRemainder(env.id)"
              @change="envWidget.setShowDailyRemainder(env.id, ($event.target as HTMLInputElement).checked)"
            />
          </li>
        </ul>
        <div class="px-5 py-3 border-t border-gray-100 dark:border-gray-800 shrink-0">
          <button
            type="button"
            class="w-full py-2.5 rounded-xl border border-gray-200 dark:border-gray-700 text-sm font-medium
                   text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
            @click="emit('close')"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>
