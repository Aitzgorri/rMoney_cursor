<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type EnvelopeOut } from '@/api/client'
import { envelopeLabel, parentOptionsForEnvelope } from '@/utils/envelopes'

const props = defineProps<{
  open: boolean
  item?: EnvelopeOut | null
  envelopes: EnvelopeOut[]
}>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
const name = ref('')
/** null = top-level envelope */
const parentId = ref<number | ''>('')

const parentChoices = computed(() =>
  parentOptionsForEnvelope(props.envelopes, props.item?.id ?? null),
)

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  name.value = props.item?.name ?? ''
  parentId.value = props.item?.parent_id ?? ''
})

const { mutate, isPending } = useMutation({
  mutationFn: () => {
    const pid = parentId.value === '' ? null : Number(parentId.value)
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
    emit('close')
  },
  onError: (e: Error) => { errorMsg.value = e.message },
})
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div role="dialog" aria-modal="true" aria-labelledby="envelope-modal-title"
        class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-sm p-6 space-y-5">
        <div class="flex items-center justify-between">
          <h2 id="envelope-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Envelope' : 'New Envelope' }}</h2>
          <button type="button" @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" /></button>
        </div>
        <form class="space-y-4" @submit.prevent="mutate()">
          <div>
            <label for="env-parent" class="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Parent (optional)</label>
            <select id="env-parent" v-model="parentId"
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100">
              <option value="">— Top level —</option>
              <option v-for="e in parentChoices" :key="e.id" :value="e.id">{{ envelopeLabel(e) }}</option>
            </select>
          </div>
          <div>
            <label for="env-name" class="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Name</label>
            <input id="env-name" v-model="name" placeholder="Envelope name" required
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100" />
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
