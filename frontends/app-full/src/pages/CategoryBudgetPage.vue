<script setup lang="ts">
/**
 * Phase 15 — Category budget: planned amounts per category (period or calendar year) vs actual.
 */
import { ref, computed, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useSettingsStore } from '@/stores/settings'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { RouterLink } from 'vue-router'
import { Tags, BarChart3, Plus, Trash2, Save, Loader } from 'lucide-vue-next'
import {
  apiGet,
  apiPost,
  apiPatch,
  apiDelete,
  type CategoryBudgetEntryOut,
  type CategoryBudgetReportOut,
  type CategoryOut,
} from '@/api/client'
import { categoryLabel, flattenCategoriesTree, indentedCategoryOptionLabel } from '@/utils/categories'
import { ApiError } from '@/api/client'

type Tab = 'entries' | 'report'
type ReportView = 'period' | 'year'

const activeTab = ref<Tab>('entries')
const qc = useQueryClient()
const { backendUrl } = storeToRefs(useSettingsStore())

const { data: categories } = useQuery<CategoryOut[]>({
  queryKey: ['categories'],
  queryFn: () => apiGet('/categories/'),
})

const { data: entries, isError: entriesError, refetch: refetchEntries } = useQuery<CategoryBudgetEntryOut[]>({
  queryKey: computed(() => ['category-budget-entries', backendUrl.value]),
  queryFn: () => apiGet('/category-budget/entries'),
})

type EntryRow = CategoryBudgetEntryOut & { amountEdit: string }

const entryRows = ref<EntryRow[]>([])

watch(
  entries,
  (list) => {
    if (!list) return
    entryRows.value = list.map((e) => ({
      ...e,
      amountEdit: e.amount,
    }))
  },
  { immediate: true, flush: 'sync' },
)

const expenseOptions = computed(() => flattenCategoriesTree(categories.value ?? [], 'expense'))
const incomeOptions = computed(() => flattenCategoriesTree(categories.value ?? [], 'income'))
const allCategoryOptions = computed(() => [...expenseOptions.value, ...incomeOptions.value])

const reportView = ref<ReportView>('period')
const reportYear = ref(new Date().getFullYear())

const { data: report, isError: reportError, refetch: refetchReport } = useQuery<CategoryBudgetReportOut>({
  queryKey: computed(() => [
    'category-budget-report',
    backendUrl.value,
    reportView.value,
    reportView.value === 'year' ? reportYear.value : null,
  ]),
  queryFn: () => {
    if (reportView.value === 'period') {
      return apiGet<CategoryBudgetReportOut>('/category-budget/report?view=period')
    }
    return apiGet<CategoryBudgetReportOut>(
      `/category-budget/report?view=year&calendar_year=${reportYear.value}`,
    )
  },
  enabled: computed(() => activeTab.value === 'report'),
})

const newCategoryId = ref<number | null>(null)
const newKind = ref<'period' | 'year'>('period')
const newYear = ref(new Date().getFullYear())
const newAmount = ref('0')
const addPending = ref(false)
const addError = ref<string | null>(null)

const savingId = ref<number | null>(null)
const rowError = ref<string | null>(null)

async function addEntry() {
  addError.value = null
  if (newCategoryId.value == null) {
    addError.value = 'Choose a category.'
    return
  }
  addPending.value = true
  try {
    await apiPost<CategoryBudgetEntryOut>('/category-budget/entries', {
      category_id: newCategoryId.value,
      entry_kind: newKind.value,
      year_value: newKind.value === 'period' ? 0 : newYear.value,
      amount: String(Math.max(0, Number(newAmount.value) || 0)),
    })
    qc.invalidateQueries({ queryKey: ['category-budget-entries'] })
    qc.invalidateQueries({ queryKey: ['category-budget-report'] })
    newAmount.value = '0'
  } catch (e) {
    addError.value = e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e)
  } finally {
    addPending.value = false
  }
}

async function saveEntry(row: EntryRow) {
  rowError.value = null
  savingId.value = row.id
  try {
    await apiPatch<CategoryBudgetEntryOut>(`/category-budget/entries/${row.id}`, {
      amount: String(Math.max(0, Number(row.amountEdit) || 0)),
    })
    qc.invalidateQueries({ queryKey: ['category-budget-entries'] })
    qc.invalidateQueries({ queryKey: ['category-budget-report'] })
  } catch (e) {
    rowError.value = e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e)
  } finally {
    savingId.value = null
  }
}

async function deleteEntry(id: number) {
  rowError.value = null
  try {
    await apiDelete(`/category-budget/entries/${id}`)
    qc.invalidateQueries({ queryKey: ['category-budget-entries'] })
    qc.invalidateQueries({ queryKey: ['category-budget-report'] })
  } catch (e) {
    rowError.value = e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e)
  }
}

function fmt(amount: string | number): string {
  return new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(
    Number(amount),
  )
}

function planningPeriodRangeLabel(startIso: string | null, endIso: string | null): string {
  if (!startIso || !endIso) return ''
  const d0 = new Date(startIso + 'T12:00:00')
  const d1 = new Date(endIso + 'T12:00:00')
  const sameYear = d0.getFullYear() === d1.getFullYear()
  const optStart: Intl.DateTimeFormatOptions = {
    month: 'short',
    day: 'numeric',
    ...(sameYear ? {} : { year: 'numeric' }),
  }
  const optEnd: Intl.DateTimeFormatOptions = { month: 'short', day: 'numeric', year: 'numeric' }
  return `${new Intl.DateTimeFormat(undefined, optStart).format(d0)} – ${new Intl.DateTimeFormat(undefined, optEnd).format(d1)}`
}

const inputClass =
  'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm text-gray-900 dark:text-gray-100'
const btnPrimary =
  'flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50'
const btnOutline =
  'px-3 py-1.5 rounded-lg border border-gray-200 dark:border-gray-700 text-sm text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800'
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="shrink-0 px-4 sm:px-6 pt-6 pb-0 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-800">
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div class="flex items-center gap-3">
          <Tags class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
          <h1 class="text-2xl font-bold tracking-tight">Category budget</h1>
        </div>
        <RouterLink to="/budget" class="text-sm text-indigo-600 dark:text-indigo-400 hover:underline">
          ← Envelope budget
        </RouterLink>
      </div>
      <nav class="flex gap-1 -mb-px">
        <button
          type="button"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="
            activeTab === 'entries'
              ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          "
          @click="activeTab = 'entries'"
        >
          <Tags class="w-4 h-4" />
          Entries
        </button>
        <button
          type="button"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="
            activeTab === 'report'
              ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          "
          @click="activeTab = 'report'"
        >
          <BarChart3 class="w-4 h-4" />
          vs Actual
        </button>
      </nav>
    </div>

    <div class="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-6 space-y-6">
      <template v-if="activeTab === 'entries'">
        <template v-if="entries">
          <div class="rounded-2xl border border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-sm overflow-hidden">
            <div class="px-5 py-3 border-b border-gray-50 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/30">
              <p class="text-sm font-semibold">Add budget line</p>
              <p class="text-xs text-gray-500 mt-1">One line per category per scope (planning period template or a calendar year).</p>
            </div>
            <div class="p-4 flex flex-wrap gap-3 items-end">
              <div class="flex-1 min-w-[12rem]">
                <label class="text-xs text-gray-500 block mb-1">Category</label>
                <select v-model.number="newCategoryId" :class="inputClass">
                  <option :value="null">— choose —</option>
                  <optgroup label="Expense">
                    <option
                      v-for="{ cat, depth } in expenseOptions"
                      :key="'e' + cat.id"
                      :value="cat.id"
                    >
                      {{ indentedCategoryOptionLabel(depth, cat) }}
                    </option>
                  </optgroup>
                  <optgroup label="Income">
                    <option
                      v-for="{ cat, depth } in incomeOptions"
                      :key="'i' + cat.id"
                      :value="cat.id"
                    >
                      {{ indentedCategoryOptionLabel(depth, cat) }}
                    </option>
                  </optgroup>
                </select>
              </div>
              <div>
                <label class="text-xs text-gray-500 block mb-1">Scope</label>
                <select v-model="newKind" :class="inputClass" class="min-w-[10rem]">
                  <option value="period">Planning period</option>
                  <option value="year">Calendar year</option>
                </select>
              </div>
              <div v-if="newKind === 'year'">
                <label class="text-xs text-gray-500 block mb-1">Year</label>
                <input v-model.number="newYear" type="number" min="1900" max="9999" :class="inputClass" class="w-28" />
              </div>
              <div>
                <label class="text-xs text-gray-500 block mb-1">Planned amount</label>
                <input v-model="newAmount" type="number" step="0.01" min="0" :class="inputClass" class="w-32 font-mono" />
              </div>
              <button type="button" :class="btnPrimary" :disabled="addPending" @click="addEntry">
                <Loader v-if="addPending" class="w-4 h-4 animate-spin" />
                <Plus v-else class="w-4 h-4" />
                Add
              </button>
            </div>
            <p v-if="addError" class="px-4 pb-3 text-sm text-red-500">{{ addError }}</p>
          </div>

          <div class="rounded-2xl border border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-sm overflow-hidden">
            <div class="px-5 py-3 border-b border-gray-50 dark:border-gray-800">
              <p class="text-sm font-semibold">Saved entries</p>
            </div>
            <p v-if="rowError" class="px-4 pt-3 text-sm text-red-500">{{ rowError }}</p>
            <div class="overflow-x-auto">
              <table class="w-full text-sm">
                <thead>
                  <tr class="text-left text-gray-400 border-b border-gray-100 dark:border-gray-800">
                    <th class="px-4 py-2">Category</th>
                    <th class="px-4 py-2">Scope</th>
                    <th class="px-4 py-2 text-right">Planned</th>
                    <th class="px-4 py-2 w-40"></th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="row in entryRows"
                    :key="row.id"
                    class="border-b border-gray-50 dark:border-gray-800"
                  >
                    <td class="px-4 py-2">
                      {{
                        categoryLabel(
                          allCategoryOptions.find((o) => o.cat.id === row.category_id)?.cat ?? {
                            id: row.category_id,
                          },
                        )
                      }}
                    </td>
                    <td class="px-4 py-2 text-gray-600 dark:text-gray-400">
                      <span v-if="row.entry_kind === 'period'">Planning period</span>
                      <span v-else>{{ row.year_value }}</span>
                    </td>
                    <td class="px-4 py-2 text-right">
                      <input v-model="row.amountEdit" type="number" step="0.01" min="0" :class="inputClass" class="w-28 font-mono inline-block" />
                    </td>
                    <td class="px-4 py-2">
                      <div class="flex flex-wrap gap-2 justify-end">
                        <button
                          type="button"
                          :class="btnOutline"
                          :disabled="savingId === row.id"
                          @click="saveEntry(row)"
                        >
                          <Loader v-if="savingId === row.id" class="w-4 h-4 animate-spin inline" />
                          <Save v-else class="w-4 h-4 inline" />
                          Save
                        </button>
                        <button type="button" class="text-red-500 p-1.5 rounded hover:bg-red-50 dark:hover:bg-red-900/20" title="Delete" @click="deleteEntry(row.id)">
                          <Trash2 class="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                  <tr v-if="entryRows.length === 0">
                    <td colspan="4" class="px-4 py-8 text-center text-gray-500">No category budget lines yet.</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </template>
        <div
          v-else-if="entriesError"
          class="rounded-2xl border border-red-100 dark:border-red-900/40 bg-red-50/80 dark:bg-red-950/30 px-6 py-8 text-center space-y-3"
        >
          <p class="text-sm font-medium text-red-700 dark:text-red-400">Could not load category budget entries.</p>
          <button
            type="button"
            class="text-xs text-red-600 dark:text-red-400 underline underline-offset-2"
            @click="() => void refetchEntries()"
          >
            Try again
          </button>
        </div>
        <p v-else class="text-sm text-gray-500">Loading entries…</p>
      </template>

      <template v-else>
        <div class="flex flex-wrap gap-3 items-end">
          <div>
            <label class="text-xs text-gray-500 block mb-1">View</label>
            <select v-model="reportView" :class="inputClass" class="min-w-[10rem]">
              <option value="period">Planning period</option>
              <option value="year">Calendar year</option>
            </select>
          </div>
          <div v-if="reportView === 'year'">
            <label class="text-xs text-gray-500 block mb-1">Year</label>
            <input v-model.number="reportYear" type="number" min="1900" max="9999" :class="inputClass" class="w-28" />
          </div>
        </div>

        <template v-if="report">
          <p v-if="report.view === 'period' && report.period_start && report.period_end" class="text-sm font-medium text-gray-500 dark:text-gray-400">
            {{ planningPeriodRangeLabel(report.period_start, report.period_end) }}
          </p>
          <p v-else-if="report.calendar_year != null" class="text-sm font-medium text-gray-500 dark:text-gray-400">
            Calendar year {{ report.calendar_year }}
          </p>

          <div class="rounded-2xl border border-gray-100 dark:border-gray-800 bg-white dark:bg-gray-900 shadow-sm overflow-hidden">
            <table class="w-full text-sm">
              <thead>
                <tr class="text-[11px] uppercase tracking-wider text-gray-400 border-b border-gray-50 dark:border-gray-800">
                  <th class="px-5 py-2.5 text-left font-medium">Category</th>
                  <th class="px-5 py-2.5 text-left font-medium">Type</th>
                  <th class="px-5 py-2.5 text-right font-medium">Planned</th>
                  <th class="px-5 py-2.5 text-right font-medium">Actual</th>
                  <th class="px-5 py-2.5 text-right font-medium">Variance</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
                <tr v-for="r in report.rows" :key="r.category_id" class="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td class="px-5 py-2.5 font-medium text-gray-800 dark:text-gray-200">{{ r.category_name }}</td>
                  <td class="px-5 py-2.5 text-gray-500 capitalize">{{ r.category_type }}</td>
                  <td class="px-5 py-2.5 text-right tabular-nums">{{ fmt(r.planned) }}</td>
                  <td class="px-5 py-2.5 text-right tabular-nums">{{ fmt(r.actual) }}</td>
                  <td
                    class="px-5 py-2.5 text-right tabular-nums font-medium"
                    :class="
                      r.category_type === 'expense'
                        ? Number(r.variance) >= 0
                          ? 'text-emerald-600'
                          : 'text-red-500'
                        : 'text-gray-700 dark:text-gray-300'
                    "
                  >
                    {{ fmt(r.variance) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
        <div
          v-else-if="reportError"
          class="rounded-2xl border border-red-100 dark:border-red-900/40 bg-red-50/80 dark:bg-red-950/30 px-6 py-8 text-center space-y-3"
        >
          <p class="text-sm font-medium text-red-700 dark:text-red-400">Could not load the category budget report.</p>
          <button
            type="button"
            class="text-xs text-red-600 dark:text-red-400 underline underline-offset-2"
            @click="() => void refetchReport()"
          >
            Try again
          </button>
        </div>
        <p v-else class="text-sm text-gray-500">Loading report…</p>
      </template>
    </div>
  </div>
</template>
