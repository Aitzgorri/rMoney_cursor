<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'

const props = defineProps<{
  open: boolean
  title?: string
  message?: string
  confirmLabel?: string
}>()

const emit = defineEmits<{ confirm: []; cancel: [] }>()

function onKeydown(e: KeyboardEvent) {
  if (props.open && e.key === 'Escape') emit('cancel')
}
onMounted(() => document.addEventListener('keydown', onKeydown))
onUnmounted(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Transition enter-active-class="transition-opacity duration-150" enter-from-class="opacity-0"
              leave-active-class="transition-opacity duration-150" leave-to-class="opacity-0">
      <div
        v-if="open"
        class="fixed inset-0 z-50 flex items-center justify-center p-4"
      >
        <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('cancel')" />
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-dialog-title"
          aria-describedby="confirm-dialog-desc"
          class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800
                 w-full max-w-sm p-6 space-y-4"
        >
        <h3 id="confirm-dialog-title" class="text-base font-bold text-gray-900 dark:text-gray-100">
          {{ title ?? 'Are you sure?' }}
        </h3>
        <p id="confirm-dialog-desc" class="text-sm text-gray-500 dark:text-gray-400 whitespace-pre-line">
          {{ message ?? 'This action cannot be undone.' }}
        </p>
        <div class="flex gap-3 pt-1">
          <button
            @click="emit('cancel')"
            class="flex-1 py-2.5 rounded-xl border border-gray-200 dark:border-gray-700 text-sm font-medium
                   text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors"
          >
            Cancel
          </button>
          <button
            @click="emit('confirm')"
            class="flex-1 py-2.5 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-semibold transition-colors"
          >
            {{ confirmLabel ?? 'Delete' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>
