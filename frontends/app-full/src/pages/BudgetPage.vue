<script setup lang="ts">
import { ref, computed } from 'vue'
import { storeToRefs } from 'pinia'
import { useSettingsStore } from '@/stores/settings'
import { useQuery, useMutation, useQueryClient } from '@tanstack/vue-query'
import { PiggyBank, Plus, Pencil, Trash2, BarChart3 } from 'lucide-vue-next'
import { apiGet, apiDelete, type PlanOut, type EnvelopeOut, type CategoryOut, type DashboardData } from '@/api/client'
import { envelopeTreeSegment, flattenEnvelopesTree, orderEnvelopeBudgetRows } from '@/utils/envelopes'
import PlanFormModal from '@/components/PlanFormModal.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

type Tab = 'plans' | 'report'
const activeTab = ref<Tab>('plans')

const qc = useQueryClient()
const { backendUrl } = storeToRefs(useSettingsStore())

const { data: envelopes  } = useQuery<EnvelopeOut[]>({ queryKey: ['envelopes'],   queryFn: () => apiGet('/envelopes/') })
const { data: categories } = useQuery<CategoryOut[]>({ queryKey: ['categories'],  queryFn: () => apiGet('/categories/') })
const { data: plans      } = useQuery<PlanOut[]>({ queryKey: ['plans'],           queryFn: () => apiGet('/plans/') })
const { data: dashboard  } = useQuery<DashboardData>({
  queryKey: computed(() => ['dashboard', backendUrl.value]),
  queryFn: () => apiGet('/dashboard/'),
})

// Plans grouped by envelope, in tree order with depth for indentation
const plansByEnvelope = computed(() => {
  if (!plans.value) return []
  const map = new Map<number | null, PlanOut[]>()
  for (const p of plans.value) {
    const key = p.envelope_id
    if (!map.has(key)) map.set(key, [])
    map.get(key)!.push(p)
  }
  const envs = envelopes.value ?? []
  const order: { envelope: EnvelopeOut | null; depth: number; plans: PlanOut[] }[] = []
  const seen = new Set<number>()
  for (const { env, depth } of flattenEnvelopesTree(envs)) {
    const ps = map.get(env.id)
    if (ps?.length) {
      order.push({ envelope: env, depth, plans: ps })
      seen.add(env.id)
    }
  }
  for (const [env_id, ps] of map) {
    if (env_id == null || !ps.length || seen.has(env_id)) continue
    const e = envs.find(x => x.id === env_id)
    if (e) order.push({ envelope: e, depth: 0, plans: ps })
  }
  const noEnv = map.get(null)
  if (noEnv?.length) order.push({ envelope: null, depth: 0, plans: noEnv })
  return order
})

const envelopeBudgetRows = computed(() =>
  dashboard.value
    ? orderEnvelopeBudgetRows(dashboard.value.envelope_budgets ?? [], envelopes.value ?? [])
    : [],
)

const planModal = ref({ open: false, item: null as PlanOut | null })
const confirm   = ref({ open: false, message: '', onConfirm: () => {} })

function openConfirm(message: string, action: () => void) {
  confirm.value = { open: true, message, onConfirm: action }
}
function runConfirm() { confirm.value.onConfirm(); confirm.value.open = false }

const delPlan = useMutation({
  mutationFn: (id: number) => apiDelete(`/plans/${id}`),
  onSuccess: () => qc.invalidateQueries({ queryKey: ['plans'] }),
})

function fmt(amount: string | number): string {
  return new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(amount))
}

function planningPeriodRangeLabel(startIso: string, endIso: string): string {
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

const progressColor = (pct: number) => pct >= 100 ? 'bg-red-500' : pct >= 80 ? 'bg-amber-500' : 'bg-emerald-500'
const progressBg    = (pct: number) => pct >= 100 ? 'bg-red-100 dark:bg-red-900/20' : pct >= 80 ? 'bg-amber-100 dark:bg-amber-900/20' : 'bg-emerald-100 dark:bg-emerald-900/20'

const btnSecondary = 'p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors'
const btnDanger    = 'p-1.5 rounded-lg text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors'
</script>

<template>
  <div class="flex flex-col h-full">
    <!-- ── Header + Tabs ─────────────────────────────────────────────────── -->
    <div class="px-4 sm:px-6 pt-6 pb-0 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-800">
      <div class="flex items-center justify-between mb-4">
        <div class="flex items-center gap-3">
          <PiggyBank class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
          <h1 class="text-2xl font-bold tracking-tight">Budget</h1>
        </div>
        <button v-if="activeTab === 'plans'" @click="planModal = { open: true, item: null }"
          class="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors">
          <Plus class="w-4 h-4" /> New Plan
        </button>
      </div>
      <nav class="flex gap-1 -mb-px">
        <button @click="activeTab = 'plans'"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="activeTab === 'plans' ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400 dark:border-indigo-400' : 'border-transparent text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'">
          <PiggyBank class="w-4 h-4" /> Plans
        </button>
        <button @click="activeTab = 'report'"
          class="flex items-center gap-1.5 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="activeTab === 'report' ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400 dark:border-indigo-400' : 'border-transparent text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'">
          <BarChart3 class="w-4 h-4" /> vs Actual
        </button>
      </nav>
    </div>

    <!-- ── Tab content ────────────────────────────────────────────────────── -->
    <div class="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-4">

      <!-- ═══ PLANS ══════════════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'plans'">
        <div v-if="!plans || plans.length === 0"
          class="rounded-2xl bg-white dark:bg-gray-900 border border-dashed border-gray-200 dark:border-gray-700 px-6 py-12 text-center space-y-3">
          <p class="text-sm text-gray-500 dark:text-gray-400">No budget plans yet.</p>
          <button @click="planModal = { open: true, item: null }"
            class="text-xs text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1 mx-auto">
            <Plus class="w-3.5 h-3.5" /> Create your first plan
          </button>
        </div>

        <div v-else class="space-y-4">
          <div v-for="group in plansByEnvelope" :key="group.envelope?.id ?? 'none'"
            class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
            <div class="px-5 py-3 border-b border-gray-50 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-800/30">
              <p
                class="text-sm font-semibold text-gray-700 dark:text-gray-300 truncate min-w-0"
                :style="{ paddingLeft: `${group.depth * 14}px` }"
              >
                {{ group.envelope ? envelopeTreeSegment(group.envelope) : 'No envelope' }}
              </p>
            </div>
            <table class="w-full text-sm">
              <thead>
                <tr class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500 border-b border-gray-50 dark:border-gray-800">
                  <th class="px-5 py-2 text-left font-medium">Name</th>
                  <th class="px-5 py-2 text-left font-medium hidden sm:table-cell">Type</th>
                  <th class="px-5 py-2 text-left font-medium hidden md:table-cell">Period</th>
                  <th class="px-5 py-2 text-right font-medium">Amount</th>
                  <th class="px-5 py-2 text-left font-medium hidden lg:table-cell">Start</th>
                  <th class="px-5 py-2 w-16"></th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
                <tr v-for="plan in group.plans" :key="plan.id" class="hover:bg-gray-50 dark:hover:bg-gray-800/50 transition-colors">
                  <td class="px-5 py-3 font-medium text-gray-700 dark:text-gray-300">{{ plan.name }}</td>
                  <td class="px-5 py-3 text-gray-500 dark:text-gray-400 capitalize hidden sm:table-cell">{{ plan.plan_type.replace('_', '-') }}</td>
                  <td class="px-5 py-3 text-gray-500 dark:text-gray-400 capitalize hidden md:table-cell">{{ plan.period_type }}</td>
                  <td class="px-5 py-3 text-right font-semibold tabular-nums text-gray-900 dark:text-gray-100">{{ fmt(plan.amount) }}</td>
                  <td class="px-5 py-3 text-gray-400 dark:text-gray-500 hidden lg:table-cell">{{ plan.start_date }}</td>
                  <td class="px-5 py-3">
                    <div class="flex gap-0.5 justify-end">
                      <button :class="btnSecondary" @click="planModal = { open: true, item: plan }"><Pencil class="w-3.5 h-3.5" /></button>
                      <button :class="btnDanger" @click="openConfirm(`Delete plan '${plan.name}'?`, () => delPlan.mutate(plan.id))"><Trash2 class="w-3.5 h-3.5" /></button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>

      <!-- ═══ BUDGET vs ACTUAL ════════════════════════════════════════════════ -->
      <template v-if="activeTab === 'report'">
        <div v-if="dashboard" class="space-y-4">
          <p class="text-sm font-medium text-gray-500 dark:text-gray-400">
            {{ planningPeriodRangeLabel(dashboard.planning_period_start, dashboard.planning_period_end) }}
          </p>

          <div v-if="dashboard.envelope_budgets.length === 0"
            class="rounded-2xl bg-white dark:bg-gray-900 border border-dashed border-gray-200 dark:border-gray-700 px-6 py-12 text-center">
            <p class="text-sm text-gray-500 dark:text-gray-400">No envelope data for this month.</p>
            <p class="text-xs text-gray-400 dark:text-gray-500 mt-1">Create budget plans and tag transactions with envelopes to see results here.</p>
          </div>

          <div v-else class="rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden">
            <table class="w-full text-sm">
              <thead>
                <tr class="text-[11px] uppercase tracking-wider text-gray-400 dark:text-gray-500 border-b border-gray-50 dark:border-gray-800">
                  <th class="px-5 py-2.5 text-left font-medium">Envelope</th>
                  <th class="px-5 py-2.5 text-right font-medium">Planned</th>
                  <th class="px-5 py-2.5 text-right font-medium">Spent</th>
                  <th class="px-5 py-2.5 text-right font-medium">Remaining</th>
                  <th class="px-5 py-2.5 text-left font-medium w-36 hidden md:table-cell">Progress</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
                <tr v-for="row in envelopeBudgetRows" :key="row.budget.envelope_id" class="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td
                    class="px-5 py-3 font-medium text-gray-700 dark:text-gray-300 min-w-0"
                    :style="{ paddingLeft: `${row.depth * 14 + 20}px` }"
                  >
                    <span class="truncate block">{{ row.label }}</span>
                  </td>
                  <td class="px-5 py-3 text-right tabular-nums text-gray-500 dark:text-gray-400">{{ fmt(row.budget.planned) }}</td>
                  <td class="px-5 py-3 text-right tabular-nums font-semibold"
                    :class="row.budget.percent_used >= 100 ? 'text-red-500' : row.budget.percent_used >= 80 ? 'text-amber-500' : 'text-gray-700 dark:text-gray-300'">
                    {{ fmt(row.budget.spent) }}
                  </td>
                  <td class="px-5 py-3 text-right tabular-nums"
                    :class="Number(row.budget.planned) - Number(row.budget.spent) < 0 ? 'text-red-500' : 'text-emerald-600 dark:text-emerald-400'">
                    {{ fmt(Number(row.budget.planned) - Number(row.budget.spent)) }}
                  </td>
                  <td class="px-5 py-3 hidden md:table-cell">
                    <div class="flex items-center gap-2">
                      <div :class="['flex-1 h-2 rounded-full overflow-hidden', progressBg(row.budget.percent_used)]">
                        <div :class="['h-full rounded-full', progressColor(row.budget.percent_used)]"
                          :style="{ width: `${Math.min(row.budget.percent_used, 100)}%` }" />
                      </div>
                      <span class="text-xs tabular-nums w-10 text-right"
                        :class="row.budget.percent_used >= 100 ? 'text-red-500' : 'text-gray-400 dark:text-gray-500'">
                        {{ row.budget.percent_used.toFixed(0) }}%
                      </span>
                    </div>
                  </td>
                </tr>
              </tbody>
              <!-- Totals row -->
              <tfoot>
                <tr class="bg-gray-50 dark:bg-gray-800/50 border-t border-gray-100 dark:border-gray-800">
                  <td class="px-5 py-3 text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">Total</td>
                  <td class="px-5 py-3 text-right tabular-nums font-semibold text-gray-700 dark:text-gray-300">
                    {{ fmt(dashboard.envelope_budgets.reduce((s, b) => s + Number(b.planned), 0)) }}
                  </td>
                  <td class="px-5 py-3 text-right tabular-nums font-semibold text-gray-700 dark:text-gray-300">
                    {{ fmt(dashboard.envelope_budgets.reduce((s, b) => s + Number(b.spent), 0)) }}
                  </td>
                  <td class="px-5 py-3 text-right tabular-nums font-semibold"
                    :class="dashboard.envelope_budgets.reduce((s, b) => s + Number(b.planned) - Number(b.spent), 0) < 0 ? 'text-red-500' : 'text-emerald-600 dark:text-emerald-400'">
                    {{ fmt(dashboard.envelope_budgets.reduce((s, b) => s + Number(b.planned) - Number(b.spent), 0)) }}
                  </td>
                  <td class="hidden md:table-cell" />
                </tr>
              </tfoot>
            </table>
          </div>
        </div>
      </template>

    </div>
  </div>

  <!-- ── Modals ──────────────────────────────────────────────────────────────── -->
  <PlanFormModal
    :open="planModal.open" :item="planModal.item"
    :envelopes="envelopes ?? []" :categories="categories ?? []"
    @close="planModal.open = false" @success="qc.invalidateQueries({ queryKey: ['plans'] })" />

  <ConfirmDialog :open="confirm.open" :message="confirm.message"
    @confirm="runConfirm" @cancel="confirm.open = false" />
</template>
