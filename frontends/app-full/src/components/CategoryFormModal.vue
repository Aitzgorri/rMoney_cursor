<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type CategoryOut } from '@/api/client'

const props = defineProps<{ open: boolean; item?: CategoryOut | null }>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
const form = ref({ name: '', type: 'expense' as 'income' | 'expense' })

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  form.value = props.item ? { name: props.item.name, type: props.item.type } : { name: '', type: 'expense' }
})

const { mutate, isPending } = useMutation({
  mutationFn: (f: typeof form.value) =>
    props.item ? apiPatch<CategoryOut>(`/categories/${props.item.id}`, f) : apiPost<CategoryOut>('/categories/', f),
  onSuccess: () => { qc.invalidateQueries({ queryKey: ['categories'] }); emit('success'); emit('close') },
  onError: (e: Error) => { errorMsg.value = e.message },
})
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div role="dialog" aria-modal="true" aria-labelledby="category-modal-title" class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-sm p-6 space-y-5">
        <div class="flex items-center justify-between">
          <h2 id="category-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Category' : 'New Category' }}</h2>
          <button @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" /></button>
        </div>
        <form @submit.prevent="mutate(form)" class="space-y-4">
          <div class="flex gap-2 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl">
            <button type="button" @click="form.type = 'expense'"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors"
              :class="form.type === 'expense' ? 'bg-white dark:bg-gray-700 text-red-600 dark:text-red-400 shadow-sm' : 'text-gray-500'">
              Expense
            </button>
            <button type="button" @click="form.type = 'income'"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors"
              :class="form.type === 'income' ? 'bg-white dark:bg-gray-700 text-emerald-600 dark:text-emerald-400 shadow-sm' : 'text-gray-500'">
              Income
            </button>
          </div>
          <input v-model="form.name" placeholder="Category name" required
            class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100" />
          <p v-if="errorMsg" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="!form.name.trim() || isPending"
            class="w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50">
            {{ isPending ? 'Saving…' : item ? 'Save' : 'Create' }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
