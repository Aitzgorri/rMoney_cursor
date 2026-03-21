<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type RecurrenceOut } from '@/api/client'

const props = defineProps<{ open: boolean; item?: RecurrenceOut | null }>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
const today = new Date().toISOString().slice(0, 10)

const form = ref({ frequency: 'monthly' as RecurrenceOut['frequency'], next_due_date: today, end_date: '' })

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  form.value = props.item
    ? { frequency: props.item.frequency, next_due_date: props.item.next_due_date, end_date: props.item.end_date ?? '' }
    : { frequency: 'monthly', next_due_date: today, end_date: '' }
})

const { mutate, isPending } = useMutation({
  mutationFn: () => {
    const payload = { ...form.value, end_date: form.value.end_date || null }
    return props.item
      ? apiPatch<RecurrenceOut>(`/recurrences/${props.item.id}`, payload)
      : apiPost<RecurrenceOut>('/recurrences/', payload)
  },
  onSuccess: () => { qc.invalidateQueries({ queryKey: ['recurrences'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); emit('success'); emit('close') },
  onError: (e: Error) => { errorMsg.value = e.message },
})

const FREQUENCIES: RecurrenceOut['frequency'][] = ['daily', 'weekly', 'monthly', 'yearly']
const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div role="dialog" aria-modal="true" aria-labelledby="recurrence-modal-title" class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-sm p-6 space-y-5">
        <div class="flex items-center justify-between">
          <h2 id="recurrence-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Recurrence' : 'New Recurrence' }}</h2>
          <button @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" /></button>
        </div>
        <form @submit.prevent="mutate()" class="space-y-4">
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Frequency</label>
            <select v-model="form.frequency" :class="inputClass">
              <option v-for="f in FREQUENCIES" :key="f" :value="f" class="capitalize">{{ f }}</option>
            </select>
          </div>
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Next due date</label>
            <input v-model="form.next_due_date" type="date" :class="inputClass" required />
          </div>
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">End date <span class="normal-case font-normal">(optional)</span></label>
            <input v-model="form.end_date" type="date" :class="inputClass" />
          </div>
          <p v-if="errorMsg" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="!form.next_due_date || isPending"
            class="w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50">
            {{ isPending ? 'Saving…' : item ? 'Save' : 'Create' }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
