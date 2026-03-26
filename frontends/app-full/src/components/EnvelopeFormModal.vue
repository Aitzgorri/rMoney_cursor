<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { X, CheckCircle2 } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type EnvelopeOut } from '@/api/client'
import { indentedEnvelopeOptionLabel, parentEnvelopeChoicesTree } from '@/utils/envelopes'

const props = defineProps<{
  open: boolean
  item?: EnvelopeOut | null
  envelopes: EnvelopeOut[]
}>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
/** Brief confirmation screen after successful save (before auto-close). */
const saveSucceeded = ref(false)
const name = ref('')
/**
 * Parent id as string — native `<select>` always uses string values; mixing number
 * from the API with string option values breaks matching so the UI resets to "Top level"
 * and PATCH sends parent_id: null.
 */
const parentIdStr = ref('')

const parentChoices = computed(() =>
  parentEnvelopeChoicesTree(props.envelopes, props.item?.id ?? null),
)

const SUCCESS_MS = 1300
/** Browser `setTimeout` id (Node typings use `Timeout`; avoid mismatch under `vue-tsc`). */
let autoCloseTimer: number | null = null

function clearAutoCloseTimer() {
  if (autoCloseTimer != null) {
    clearTimeout(autoCloseTimer)
    autoCloseTimer = null
  }
}

watch(() => props.open, (v) => {
  if (!v) {
    clearAutoCloseTimer()
    saveSucceeded.value = false
    return
  }
  clearAutoCloseTimer()
  errorMsg.value = ''
  saveSucceeded.value = false
  name.value = props.item?.name ?? ''
  const pid = props.item?.parent_id
  parentIdStr.value = pid != null ? String(pid) : ''
})

const { mutate, isPending } = useMutation({
  mutationFn: () => {
    const raw = parentIdStr.value.trim()
    const pid = raw === '' ? null : Number(raw)
    if (pid !== null && !Number.isFinite(pid)) {
      throw new Error('Invalid parent envelope')
    }
    if (props.item) {
      return apiPatch<EnvelopeOut>(`/envelopes/${props.item.id}`, {
        name: name.value.trim(),
        parent_id: pid,
      })
    }
    return apiPost<EnvelopeOut>('/envelopes/', {
      name: name.value.trim(),
      parent_id: pid,
    })
  },
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['envelopes'] })
    emit('success')
    saveSucceeded.value = true
    clearAutoCloseTimer()
    autoCloseTimer = window.setTimeout(() => {
      autoCloseTimer = null
      saveSucceeded.value = false
      emit('close')
    }, SUCCESS_MS)
  },
  onError: (e: Error) => { errorMsg.value = e.message },
})
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="envelope-modal-title"
        class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-sm p-6 space-y-5"
      >
        <div class="flex items-center justify-between">
          <h2 id="envelope-modal-title" class="font-bold text-gray-900 dark:text-gray-100">
            {{ item ? 'Edit Envelope' : 'New Envelope' }}
          </h2>
          <button
            type="button"
            :disabled="isPending || saveSucceeded"
            class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-40 disabled:pointer-events-none"
            @click="emit('close')"
          >
            <X class="w-4 h-4" />
          </button>
        </div>

        <Transition
          enter-active-class="transition duration-200 ease-out"
          enter-from-class="opacity-0 scale-95"
          enter-to-class="opacity-100 scale-100"
          leave-active-class="transition duration-150 ease-in"
          leave-from-class="opacity-100"
          leave-to-class="opacity-0"
        >
          <div
            v-if="saveSucceeded"
            class="py-5 px-4 text-center space-y-3 rounded-xl bg-emerald-100/80 dark:bg-emerald-900/35 border border-emerald-200/90 dark:border-emerald-600/50"
            role="status"
            aria-live="polite"
            aria-labelledby="envelope-saved-title"
          >
            <CheckCircle2 class="w-14 h-14 text-emerald-600 dark:text-emerald-400 mx-auto drop-shadow-sm" aria-hidden="true" />
            <p id="envelope-saved-title" class="text-lg font-semibold text-emerald-800 dark:text-emerald-200">
              {{ item ? 'Envelope saved' : 'Envelope created' }}
            </p>
            <p class="text-sm text-emerald-700/90 dark:text-emerald-300/90">You can close this window or wait — it will close automatically.</p>
          </div>
        </Transition>

        <form v-if="!saveSucceeded" class="space-y-4" @submit.prevent="mutate()">
          <div>
            <label for="env-parent" class="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Parent (optional)</label>
            <p v-if="item?.system_role" class="text-xs text-gray-500 dark:text-gray-400 mb-1">
              Built-in envelopes stay at the top level.
            </p>
            <select id="env-parent" v-model="parentIdStr"
              :disabled="isPending || !!item?.system_role"
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100 disabled:opacity-60">
              <option value="">— Top level —</option>
              <option v-for="{ env, depth } in parentChoices" :key="env.id" :value="String(env.id)">
                {{ indentedEnvelopeOptionLabel(depth, env) }}
              </option>
            </select>
          </div>
          <div>
            <label for="env-name" class="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Name</label>
            <input id="env-name" v-model="name" placeholder="Envelope name" required
              :disabled="isPending"
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100 disabled:opacity-60" />
          </div>
          <p v-if="errorMsg" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="!name.trim() || isPending"
            class="w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50">
            {{ isPending ? 'Saving…' : item ? 'Save' : 'Create' }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
