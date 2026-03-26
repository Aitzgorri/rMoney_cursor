<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { X } from 'lucide-vue-next'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { apiPost, apiPatch, type PlanOut, type EnvelopeOut, type CategoryOut } from '@/api/client'
import { flattenEnvelopesTree, indentedEnvelopeOptionLabel } from '@/utils/envelopes'
import { categoryLabel } from '@/utils/categories'

const props = defineProps<{
  open: boolean
  item?: PlanOut | null
  envelopes: EnvelopeOut[]
  categories: CategoryOut[]
}>()
const emit = defineEmits<{ close: []; success: [] }>()

const qc = useQueryClient()
const errorMsg = ref('')
const today = new Date().toISOString().slice(0, 10)

const form = ref({
  name: '',
  plan_type: 'recurring' as 'recurring' | 'one_off',
  period_type: 'month' as 'week' | 'month' | 'quarter' | 'year',
  amount: '',
  envelope_id: null as number | null,
  category_id: null as number | null,
  start_date: today,
  end_date: '',
})

const envelopesTreeRows = computed(() => flattenEnvelopesTree(props.envelopes))

watch(() => props.open, (v) => {
  if (!v) return
  errorMsg.value = ''
  form.value = props.item
    ? { name: props.item.name, plan_type: props.item.plan_type, period_type: props.item.period_type, amount: props.item.amount, envelope_id: props.item.envelope_id, category_id: props.item.category_id, start_date: props.item.start_date, end_date: props.item.end_date ?? '' }
    : { name: '', plan_type: 'recurring', period_type: 'month', amount: '', envelope_id: null, category_id: null, start_date: today, end_date: '' }
})

const { mutate, isPending } = useMutation({
  mutationFn: () => {
    const payload = { ...form.value, end_date: form.value.end_date || null, amount: String(Number(form.value.amount).toFixed(6)) }
    return props.item ? apiPatch<PlanOut>(`/plans/${props.item.id}`, payload) : apiPost<PlanOut>('/plans/', payload)
  },
  onSuccess: () => { qc.invalidateQueries({ queryKey: ['plans'] }); qc.invalidateQueries({ queryKey: ['dashboard'] }); emit('success'); emit('close') },
  onError: (e: Error) => { errorMsg.value = e.message },
})

const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'
</script>

<template>
  <Transition enter-active-class="transition-all duration-200" enter-from-class="opacity-0 scale-95"
              leave-active-class="transition-all duration-200" leave-to-class="opacity-0 scale-95">
    <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4 overflow-y-auto">
      <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="emit('close')" />
      <div role="dialog" aria-modal="true" aria-labelledby="plan-modal-title" class="relative bg-white dark:bg-gray-900 rounded-2xl shadow-xl border border-gray-100 dark:border-gray-800 w-full max-w-md p-6 space-y-5 my-auto">
        <div class="flex items-center justify-between">
          <h2 id="plan-modal-title" class="font-bold text-gray-900 dark:text-gray-100">{{ item ? 'Edit Plan' : 'New Plan' }}</h2>
          <button @click="emit('close')" class="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"><X class="w-4 h-4" /></button>
        </div>
        <form @submit.prevent="mutate()" class="space-y-4">
          <input v-model="form.name" :class="inputClass" placeholder="Plan name" required />

          <div class="flex gap-2 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl">
            <button type="button" @click="form.plan_type = 'recurring'"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors"
              :class="form.plan_type === 'recurring' ? 'bg-white dark:bg-gray-700 text-indigo-600 shadow-sm' : 'text-gray-500'">Recurring</button>
            <button type="button" @click="form.plan_type = 'one_off'"
              class="flex-1 py-2 rounded-lg text-sm font-semibold transition-colors"
              :class="form.plan_type === 'one_off' ? 'bg-white dark:bg-gray-700 text-indigo-600 shadow-sm' : 'text-gray-500'">One-off</button>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Period</label>
              <select v-model="form.period_type" :class="inputClass">
                <option value="week">Week</option>
                <option value="month">Month</option>
                <option value="quarter">Quarter</option>
                <option value="year">Year</option>
              </select>
            </div>
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Amount</label>
              <input v-model="form.amount" type="number" min="0.01" step="0.01" :class="inputClass" placeholder="0.00" required />
            </div>
          </div>

          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Envelope <span class="normal-case font-normal">(optional)</span></label>
            <select v-model="form.envelope_id" :class="inputClass">
              <option :value="null">— none —</option>
              <option v-for="{ env, depth } in envelopesTreeRows" :key="env.id" :value="env.id">
                {{ indentedEnvelopeOptionLabel(depth, env) }}
              </option>
            </select>
          </div>

          <div class="space-y-1.5">
            <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Category <span class="normal-case font-normal">(optional)</span></label>
            <select v-model="form.category_id" :class="inputClass">
              <option :value="null">— none —</option>
              <option v-for="c in categories" :key="c.id" :value="c.id">{{ categoryLabel(c) }} ({{ c.type }})</option>
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Start date</label>
              <input v-model="form.start_date" type="date" :class="inputClass" required />
            </div>
            <div class="space-y-1.5">
              <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">End date <span class="normal-case font-normal">(optional)</span></label>
              <input v-model="form.end_date" type="date" :class="inputClass" />
            </div>
          </div>

          <p v-if="errorMsg" class="text-sm text-red-500">{{ errorMsg }}</p>
          <button type="submit" :disabled="!form.name.trim() || !form.amount || isPending"
            class="w-full py-3 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50">
            {{ isPending ? 'Saving…' : item ? 'Save Changes' : 'Create Plan' }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>
