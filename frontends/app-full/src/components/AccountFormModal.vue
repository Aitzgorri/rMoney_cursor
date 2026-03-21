<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type AccountOut } from '@/api/client'

const props = defineProps<{ open: boolean; item?: AccountOut | null }>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')

const ACCOUNT_TYPES = ['bank', 'cash', 'credit', 'savings', 'investment', 'other']

const form = ref({ name: '', account_type: 'bank', currency: 'EUR', description: '' })

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  form.value = props.item
    ? { name: props.item.name, account_type: props.item.account_type, currency: props.item.currency, description: props.item.description ?? '' }
    : { name: '', account_type: 'bank', currency: 'EUR', description: '' }
})

const { mutate, isPending } = useMutation({
  mutationFn: (f: typeof form.value) =>
    props.item
      ? apiPatch<AccountOut>(`/accounts/${props.item.id}`, f)
      : apiPost<AccountOut>('/accounts/', f),
  onSuccess: () => { qc.invalidateQueries({ queryKey: ['accounts'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); emit('success'); emit('close') },
  onError: (e: Error) => { errorMsg.value = e.message },
})

const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="account-modal-title"
        class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-md p-6 space-y-5"
      >
        <div class="flex items-center justify-between">
          <h2 id="account-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Account' : 'New Account' }}</h2>
          <button @click="emit('close')" aria-label="Close" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"><X class="w-4 h-4" /></button>
        </div>
        <form @submit.prevent="mutate(form)" class="space-y-4">
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Name</label>
            <input v-model="form.name" :class="inputClass" required placeholder="e.g. Main Checking" />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Type</label>
              <select v-model="form.account_type" :class="inputClass">
                <option v-for="t in ACCOUNT_TYPES" :key="t" :value="t" class="capitalize">{{ t }}</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Currency</label>
              <input v-model="form.currency" :class="inputClass" maxlength="3" placeholder="EUR" class="font-mono uppercase" />
            </div>
          </div>
          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Description <span class="normal-case font-normal">(optional)</span></label>
            <input v-model="form.description" :class="inputClass" placeholder="Optional note" />
          </div>
          <p v-if="errorMsg" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="!form.name.trim() || isPending"
            class="w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50">
            {{ isPending ? 'Saving…' : item ? 'Save Changes' : 'Create Account' }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
