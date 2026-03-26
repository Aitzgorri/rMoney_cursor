<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type CategoryOut } from '@/api/client'
import { indentedCategoryOptionLabel, parentCategoryChoicesTree } from '@/utils/categories'

const props = defineProps<{
  open: boolean
  item?: CategoryOut | null
  categories: CategoryOut[]
}>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
const form = ref({ name: '', type: 'expense' as 'income' | 'expense' })
const parentIdStr = ref('')

const isSubcategory = computed(() => !!props.item?.parent_id)

const parentChoices = computed(() =>
  parentCategoryChoicesTree(props.categories, props.item?.id ?? null, form.value.type),
)

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  if (props.item) {
    form.value = { name: props.item.name, type: props.item.type }
    const pid = props.item.parent_id
    parentIdStr.value = pid != null ? String(pid) : ''
  } else {
    form.value = { name: '', type: 'expense' }
    parentIdStr.value = ''
  }
})

watch(() => form.value.type, () => {
  if (!props.open || props.item) return
  const raw = parentIdStr.value.trim()
  if (raw === '') return
  const pid = Number(raw)
  const p = props.categories.find(c => c.id === pid)
  if (!p || p.type !== form.value.type) parentIdStr.value = ''
})

const { mutate, isPending } = useMutation({
  mutationFn: () => {
    const raw = parentIdStr.value.trim()
    const parent_id = raw === '' ? null : Number(raw)
    if (parent_id !== null && !Number.isFinite(parent_id)) {
      throw new Error('Invalid parent category')
    }
    const name = form.value.name.trim()
    if (props.item) {
      const body: Record<string, unknown> = { name, parent_id }
      if (!isSubcategory.value) body.type = form.value.type
      return apiPatch<CategoryOut>(`/categories/${props.item.id}`, body)
    }
    return apiPost<CategoryOut>('/categories/', {
      name,
      type: form.value.type,
      parent_id,
    })
  },
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['categories'] })
    emit('success')
    emit('close')
  },
  onError: (e: Error) => {
    errorMsg.value = e.message
  },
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
          <button type="button" @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" /></button>
        </div>
        <form @submit.prevent="mutate()" class="space-y-4">
          <div class="flex gap-2 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl">
            <button type="button" @click="form.type = 'expense'"
              :disabled="isSubcategory"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              :class="form.type === 'expense' ? 'bg-white dark:bg-gray-700 text-red-600 dark:text-red-400 shadow-sm' : 'text-gray-500'">
              Expense
            </button>
            <button type="button" @click="form.type = 'income'"
              :disabled="isSubcategory"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              :class="form.type === 'income' ? 'bg-white dark:bg-gray-700 text-emerald-600 dark:text-emerald-400 shadow-sm' : 'text-gray-500'">
              Income
            </button>
          </div>
          <p v-if="isSubcategory" class="text-xs text-gray-500 dark:text-gray-400">Type matches the parent category.</p>
          <div>
            <label for="category-parent" class="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Parent (optional)</label>
            <select id="category-parent" v-model="parentIdStr"
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100">
              <option value="">— Top level —</option>
              <option v-for="{ cat, depth } in parentChoices" :key="cat.id" :value="String(cat.id)">
                {{ indentedCategoryOptionLabel(depth, cat) }}
              </option>
            </select>
          </div>
          <div>
            <label for="category-name" class="block text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Name</label>
            <input id="category-name" v-model="form.name" placeholder="Category name" required
              class="w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100" />
          </div>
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
