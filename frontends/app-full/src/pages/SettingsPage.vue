<script setup lang="ts">
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useQuery, useMutation, useQueryClient } from '@tanstack/vue-query'
import {
  Settings, CheckCircle, RotateCcw, Wand2, Download, Upload,
  HardDrive, Copy, AlertCircle, ArrowLeft,
  FileText, Loader, GripVertical, Plus, Minus,
} from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useSettingsStore } from '@/stores/settings'
import { useAppStore } from '@/stores/app'
import {
  useDashboardUiStore,
  moveRecentTxColumnInOrder,
  isRecentTxColumnId,
  RECENT_TX_COLUMN_LABELS,
  RECENT_TX_MIN_WIDTH_OPTIONS,
  type RecentTxColumnId,
  type RecentTxColumnMinWidth,
} from '@/stores/dashboardUi'
import {
  apiGet, apiPost, apiPatch, apiUpload, getBaseUrl,
  type AppSettingOut, type BackendInfoOut, type BackupOut,
  type BackupListItem, type AccountOut, type ImportPreviewOut,
  type ImportResultOut, type CsvColumnMapping, type TransactionCreate,
} from '@/api/client'
import { applyThemeClass } from '@/composables/useThemeClass'
import {
  DEFAULT_ENVELOPE_USAGE_DOT_RULES,
  ENVELOPE_DOT_COLOR_SLUGS,
  envelopeUsageDotTailwind,
} from '@/utils/envelopeUsageDot'

const router   = useRouter()
const store    = useSettingsStore()
const { backendUrl } = storeToRefs(store)
const appStore = useAppStore()
const dashboardUi = useDashboardUiStore()
const qc       = useQueryClient()

function onRecentTxColumnChange(id: RecentTxColumnId, e: Event) {
  const v = (e.target as HTMLSelectElement).value as RecentTxColumnMinWidth
  dashboardUi.setRecentTxTableColumn(id, v)
}

/** Pointer-driven reorder (HTML5 DnD is unreliable in Tauri / many WebViews). */
const rtxDragFrom = ref<number | null>(null)
const rtxDragOver = ref<number | null>(null)
/** Order at pointerdown; indices stay stable while the live preview reorders. */
const rtxOrderSnapshot = ref<RecentTxColumnId[] | null>(null)
/** List root for row-geometry hit testing (see `rtxDragTargetColIdAtClientY`). */
const rtxColumnListRef = ref<HTMLElement | null>(null)
let rtxReorderAbort: AbortController | null = null

/**
 * Target column from pointer Y: first row (by visual top) whose bottom is below Y.
 * Includes the dragged row. If Y lies inside the dragged row, use the row’s vertical midpoint to pick the
 * neighbour above or below — excluding the dragged row made the band under that card map to the next row
 * and skipped a snapshot index (e.g. 3 → 5).
 */
function rtxDragTargetColIdAtClientY(clientY: number): RecentTxColumnId | null {
  const root = rtxColumnListRef.value
  const snap = rtxOrderSnapshot.value
  const from = rtxDragFrom.value
  if (!root || snap === null || from === null) return null
  const draggedId = snap[from]

  const all = Array.from(root.querySelectorAll<HTMLElement>('li[data-rtx-col-id]'))
  if (all.length === 0) return null

  type Pair = { el: HTMLElement; id: RecentTxColumnId; rect: DOMRect }
  const paired: Pair[] = []
  for (const el of all) {
    const raw = el.dataset.rtxColId
    if (raw === undefined || !isRecentTxColumnId(raw)) continue
    paired.push({ el, id: raw, rect: el.getBoundingClientRect() })
  }
  if (paired.length === 0) return null
  paired.sort((a, b) => a.rect.top - b.rect.top)

  let i = 0
  for (; i < paired.length; i++) {
    if (clientY < paired[i].rect.bottom) break
  }
  if (i >= paired.length) i = paired.length - 1

  let targetId = paired[i].id
  if (targetId === draggedId) {
    const r = paired[i].rect
    const midY = r.top + r.height / 2
    if (clientY < midY && i > 0) {
      targetId = paired[i - 1].id
    } else if (clientY >= midY && i < paired.length - 1) {
      targetId = paired[i + 1].id
    }
  }

  return targetId
}

function rtxApplyDragOverFromClientY(clientY: number) {
  const snapNow = rtxOrderSnapshot.value
  if (!snapNow) return
  const id = rtxDragTargetColIdAtClientY(clientY)
  if (id === null) return
  const idx = snapNow.indexOf(id)
  if (idx !== -1) rtxDragOver.value = idx
}

/** Live preview order while dragging (no extra gap row — drop chrome is on the moved row). */
const rtxDisplayColumnOrder = computed((): RecentTxColumnId[] => {
  const snap = rtxOrderSnapshot.value
  const from = rtxDragFrom.value
  const to = rtxDragOver.value
  if (snap !== null && from !== null && to !== null) {
    return moveRecentTxColumnInOrder([...snap], from, to)
  }
  return [...dashboardUi.recentTxTableColumnOrder]
})

/** Dashed “drop here” outline is drawn on the column being moved, not a separate block above it. */
const rtxShowDropChromeOnDraggedRow = computed(
  () =>
    rtxOrderSnapshot.value !== null &&
    rtxDragFrom.value !== null &&
    rtxDragOver.value !== null &&
    rtxDragFrom.value !== rtxDragOver.value,
)

const rtxDraggedColId = computed((): RecentTxColumnId | null => {
  const snap = rtxOrderSnapshot.value
  const from = rtxDragFrom.value
  if (snap === null || from === null || from < 0 || from >= snap.length) return null
  return snap[from] ?? null
})

function rtxGripPointerDown(colId: RecentTxColumnId, e: PointerEvent) {
  if (e.button !== 0) return
  e.preventDefault()
  rtxReorderAbort?.abort()
  const snap = [...dashboardUi.recentTxTableColumnOrder]
  const from = snap.indexOf(colId)
  if (from === -1) return
  rtxOrderSnapshot.value = snap
  rtxDragFrom.value = from
  rtxDragOver.value = from

  const ac = new AbortController()
  rtxReorderAbort = ac
  const { signal } = ac

  const onMove = (ev: PointerEvent) => {
    ev.preventDefault()
    if (!rtxOrderSnapshot.value) return
    rtxApplyDragOverFromClientY(ev.clientY)
  }

  const onUp = () => {
    const from = rtxDragFrom.value
    const to = rtxDragOver.value
    rtxDragFrom.value = null
    rtxDragOver.value = null
    rtxOrderSnapshot.value = null
    rtxReorderAbort = null
    ac.abort()
    if (from !== null && to !== null && from !== to) {
      dashboardUi.moveRecentTxColumn(from, to)
    }
  }

  document.addEventListener('pointermove', onMove, { signal, passive: false })
  document.addEventListener('pointerup', onUp, { signal })
  document.addEventListener('pointercancel', onUp, { signal })
}

// ── Tabs ──────────────────────────────────────────────────────────────────────
type Tab = 'general' | 'widget' | 'data' | 'connection' | 'about'
const activeTab = ref<Tab>('general')

/** Avoid TypeScript `as` in the template (Tauri WebView / dev compiler can choke on it). */
function setSettingsTab(id: string) {
  if (id === 'general' || id === 'widget' || id === 'data' || id === 'connection' || id === 'about') {
    activeTab.value = id
  }
}

// ── Queries ───────────────────────────────────────────────────────────────────
const { data: appSetting } = useQuery<AppSettingOut>({
  queryKey: computed(() => ['app-setting', backendUrl.value]),
  queryFn: () => apiGet('/settings/'),
})
const { data: backendInfo } = useQuery<BackendInfoOut>({
  queryKey: ['backend-info'],
  queryFn: () => apiGet('/settings/info'),
})

type BackendPathKey = 'db_path' | 'backup_dir' | 'log_dir'

const BACKEND_PATH_ENTRIES: { label: string; key: BackendPathKey }[] = [
  { label: 'Database', key: 'db_path' },
  { label: 'Backups', key: 'backup_dir' },
  { label: 'Logs', key: 'log_dir' },
]

function backendPathDisplay(key: BackendPathKey): string {
  const b = backendInfo.value
  if (!b) return '—'
  const s = b[key]
  return typeof s === 'string' && s.length > 0 ? s : '—'
}

function backendPathCopyValue(key: BackendPathKey): string {
  const b = backendInfo.value
  if (!b) return ''
  const s = b[key]
  return typeof s === 'string' ? s : ''
}
const { data: backups, refetch: refetchBackups } = useQuery<BackupListItem[]>({
  queryKey: ['backups'],
  queryFn: () => apiGet('/backup/'),
})
const { data: accounts } = useQuery<AccountOut[]>({
  queryKey: ['accounts'],
  queryFn: () => apiGet('/accounts/'),
})

// ── General settings ──────────────────────────────────────────────────────────
const generalForm = ref<AppSettingOut>({
  base_currency: 'EUR',
  locale: 'en-GB',
  date_format: 'YYYY-MM-DD',
  theme: 'system',
  planning_period_start_day: 1,
  envelope_usage_dot_rules: structuredClone(DEFAULT_ENVELOPE_USAGE_DOT_RULES),
})
const generalSaved = ref(false)

/** Field-wise copy so missing / malformed `envelope_usage_dot_rules` never breaks the template. */
function mergeRemoteSettingsIntoForm(v: AppSettingOut): void {
  const raw = v.envelope_usage_dot_rules
  const rules =
    raw != null &&
    Array.isArray(raw.bands) &&
    raw.bands.length > 0 &&
    typeof raw.negative_balance_color === 'string'
      ? {
          negative_balance_color: raw.negative_balance_color,
          bands: raw.bands.map(b => ({
            max_percent: b.max_percent,
            color: b.color,
            _rowId: crypto.randomUUID(),
          })),
        }
      : structuredClone(DEFAULT_ENVELOPE_USAGE_DOT_RULES)

  generalForm.value = {
    base_currency: v.base_currency,
    locale: v.locale,
    date_format: v.date_format,
    theme: v.theme,
    planning_period_start_day: v.planning_period_start_day,
    envelope_usage_dot_rules: rules,
  }
  sortEnvelopeDotFiniteBandsInPlace()
  ensureEnvelopeDotBandRowIds()
}

watch(appSetting, (v) => {
  if (v) mergeRemoteSettingsIntoForm(v)
}, { immediate: true })

function ensureEnvelopeDotBandRowIds(): void {
  const bands = generalForm.value.envelope_usage_dot_rules?.bands
  if (!bands) return
  for (const b of bands) {
    if (!b._rowId) b._rowId = crypto.randomUUID()
  }
}

/** Finite bands must be strictly ascending by max_percent; catch-all stays last. */
function sortEnvelopeDotFiniteBandsInPlace(): void {
  const rules = generalForm.value.envelope_usage_dot_rules
  const bands = rules?.bands
  if (!bands || bands.length < 2) return
  const catchAll = bands[bands.length - 1]!
  if (catchAll.max_percent !== null) return
  const finite = bands.slice(0, -1).filter((b): b is { max_percent: number; color: string; _rowId?: string } => b.max_percent !== null)
  finite.sort((a, b) => a.max_percent - b.max_percent)
  rules.bands = [...finite, catchAll]
}

const canAddEnvelopeDotBand = computed(() => {
  const bands = generalForm.value.envelope_usage_dot_rules?.bands
  if (!bands || bands.length < 2) return false
  const catchAll = bands[bands.length - 1]
  if (!catchAll || catchAll.max_percent !== null) return false
  const finite = bands
    .slice(0, -1)
    .filter((b): b is { max_percent: number; color: string } => b.max_percent !== null)
  const sorted = [...finite].sort((a, b) => a.max_percent - b.max_percent)
  if (sorted.length < 2) return false
  const prev = sorted[sorted.length - 1]!
  const before = sorted[sorted.length - 2]!
  const lo = before.max_percent
  const hi = prev.max_percent
  const mid = (lo + hi) / 2
  return mid > lo && mid < hi
})

function resetEnvelopeDotRules() {
  generalForm.value.envelope_usage_dot_rules = structuredClone(DEFAULT_ENVELOPE_USAGE_DOT_RULES)
  ensureEnvelopeDotBandRowIds()
  sortEnvelopeDotFiniteBandsInPlace()
}

function addEnvelopeDotBand() {
  sortEnvelopeDotFiniteBandsInPlace()
  const bands = generalForm.value.envelope_usage_dot_rules?.bands
  if (!bands || bands.length < 2) return
  const prevFinite = bands[bands.length - 2]!
  if (prevFinite.max_percent === null) return
  const before = bands[bands.length - 3]
  const lo = before?.max_percent ?? 0
  const hi = prevFinite.max_percent
  const mid = Math.round(((lo + hi) / 2) * 10) / 10
  if (!(mid > lo && mid < hi)) return
  bands.splice(bands.length - 1, 0, {
    max_percent: mid,
    color: 'amber',
    _rowId: crypto.randomUUID(),
  })
}

function removeEnvelopeDotBand(index: number) {
  const bands = generalForm.value.envelope_usage_dot_rules?.bands
  if (!bands || bands.length <= 2) return
  if (index < 1 || index >= bands.length - 1) return
  bands.splice(index, 1)
  sortEnvelopeDotFiniteBandsInPlace()
}

watch(() => generalForm.value.theme, (t) => applyThemeClass(t))

onBeforeUnmount(() => {
  rtxReorderAbort?.abort()
  rtxReorderAbort = null
  rtxDragFrom.value = null
  rtxDragOver.value = null
  rtxOrderSnapshot.value = null
  applyThemeClass(appSetting.value?.theme)
})

const { mutate: saveGeneral, isPending: savingGeneral, error: generalError } = useMutation({
  mutationFn: () => {
    const f = generalForm.value
    const r = f.envelope_usage_dot_rules
    const bandsPayload = r.bands.map(({ max_percent, color }) => ({ max_percent, color }))
    return apiPatch<AppSettingOut>('/settings/', {
      ...f,
      envelope_usage_dot_rules: {
        negative_balance_color: r.negative_balance_color,
        bands: bandsPayload,
      },
    })
  },
  onSuccess: () => {
    qc.invalidateQueries({ queryKey: ['app-setting'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
    generalSaved.value = true
    setTimeout(() => (generalSaved.value = false), 2500)
  },
})

const generalErrorMessage = computed(() => {
  const e = generalError.value
  return e instanceof Error ? e.message : ''
})

const LOCALES = [
  { value: 'en-GB', label: 'English (UK)' },
  { value: 'en-US', label: 'English (US)' },
  { value: 'de-DE', label: 'Deutsch (Germany)' },
  { value: 'fr-FR', label: 'Français (France)' },
  { value: 'es-ES', label: 'Español (Spain)' },
  { value: 'it-IT', label: 'Italiano (Italy)' },
  { value: 'nl-NL', label: 'Nederlands (Netherlands)' },
  { value: 'pt-BR', label: 'Português (Brazil)' },
  { value: 'pl-PL', label: 'Polski (Poland)' },
  { value: 'cs-CZ', label: 'Čeština (Czech Republic)' },
  { value: 'sk-SK', label: 'Slovenčina (Slovakia)' },
]
const DATE_FORMATS = ['YYYY-MM-DD', 'DD/MM/YYYY', 'MM/DD/YYYY', 'DD.MM.YYYY', 'D MMM YYYY']

// ── Backup ────────────────────────────────────────────────────────────────────
const { mutate: runBackup, isPending: backingUp, error: backupError, data: lastBackupResult } = useMutation({
  mutationFn: () => apiPost<BackupOut>('/backup/', {}),
  onSuccess: () => refetchBackups(),
})

const backupErrorMessage = computed(() => {
  const e = backupError.value
  return e instanceof Error ? e.message : ''
})

function fmtBytes(b: number): string {
  if (b < 1024) return `${b} B`
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / 1024 / 1024).toFixed(2)} MB`
}

function fmtIso(iso: string): string {
  try { return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso)) }
  catch { return iso }
}

// ── Export ────────────────────────────────────────────────────────────────────
const exportCsvUrl  = computed(() => `${getBaseUrl()}/export/transactions.csv`)
const exportJsonUrl = computed(() => `${getBaseUrl()}/export/transactions.json`)

// ── Import wizard ─────────────────────────────────────────────────────────────
type ImportStep = 'idle' | 'config' | 'preview' | 'done'
type ImportFormat = 'csv' | 'ofx' | 'json'

const importStep   = ref<ImportStep>('idle')
const importFile   = ref<File | null>(null)
const importFormat = ref<ImportFormat | null>(null)
const csvHeaders   = ref<string[]>([])
const importError  = ref('')

// CSV mapping
const csvMap = ref<CsvColumnMapping>({
  account_id: 0,
  date_col: '',
  amount_col: '',
  date_format: '%Y-%m-%d',
  currency: 'EUR',
  type_col: null,
  income_value: 'income',
  description_col: null,
  payee_col: null,
  notes_col: null,
})
// OFX / JSON shared config
const genericAccount = ref<number>(0)
const genericCurrency = ref('EUR')

const preview  = ref<ImportPreviewOut | null>(null)
const importResult = ref<ImportResultOut | null>(null)

const importPreviewSampleRows = computed((): TransactionCreate[] => {
  const v = preview.value?.valid
  return Array.isArray(v) ? v.slice(0, 10) : []
})

function detectFormat(file: File): ImportFormat | null {
  const ext = file.name.split('.').pop()?.toLowerCase()
  if (ext === 'csv') return 'csv'
  if (ext === 'ofx' || ext === 'qfx') return 'ofx'
  if (ext === 'json') return 'json'
  return null
}

async function parseCsvHeaders(file: File): Promise<string[]> {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = (e) => {
      const text = e.target?.result as string
      const firstLine = (text ?? '').split(/\r?\n/)[0]
      const cols = firstLine.split(',').map(h => h.trim().replace(/^["']|["']$/g, ''))
      resolve(cols.filter(Boolean))
    }
    reader.readAsText(file)
  })
}

async function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0] ?? null
  if (!file) return
  importFile.value = file
  importError.value = ''
  const fmt = detectFormat(file)
  if (!fmt) { importError.value = 'Unsupported file type. Use CSV, OFX, QFX, or JSON.'; return }
  importFormat.value = fmt
  if (fmt === 'csv') {
    csvHeaders.value = await parseCsvHeaders(file)
    csvMap.value.account_id = accounts.value?.[0]?.id ?? 0
    if (csvHeaders.value.length > 0) {
      // Try to auto-detect common column names
      const headers = csvHeaders.value.map(h => h.toLowerCase())
      const guess = (names: string[]) => {
        for (const n of names) {
          const idx = headers.findIndex(h => h.includes(n))
          if (idx >= 0) return csvHeaders.value[idx]
        }
        return csvHeaders.value[0]
      }
      csvMap.value.date_col   = guess(['date', 'datum', 'data'])
      csvMap.value.amount_col = guess(['amount', 'betrag', 'montant', 'sum'])
      csvMap.value.description_col = headers.findIndex(h => h.includes('desc') || h.includes('note') || h.includes('memo')) >= 0
        ? csvHeaders.value[headers.findIndex(h => h.includes('desc') || h.includes('note') || h.includes('memo'))]
        : null
    }
  } else {
    genericAccount.value = accounts.value?.[0]?.id ?? 0
  }
  importStep.value = 'config'
}

const { mutate: runPreview, isPending: previewing } = useMutation({
  mutationFn: async () => {
    if (!importFile.value) throw new Error('No file selected')
    const fd = new FormData()
    fd.append('file', importFile.value)
    if (importFormat.value === 'csv') {
      const m = { ...csvMap.value }
      if (!m.type_col)        delete m.type_col
      if (!m.description_col) delete m.description_col
      if (!m.payee_col)       delete m.payee_col
      if (!m.notes_col)       delete m.notes_col
      fd.append('mapping', JSON.stringify(m))
      return apiUpload<ImportPreviewOut>('/import/transactions/csv/preview', fd)
    } else if (importFormat.value === 'ofx') {
      fd.append('account_id', String(genericAccount.value))
      fd.append('currency', genericCurrency.value)
      return apiUpload<ImportPreviewOut>('/import/transactions/ofx/preview', fd)
    } else {
      if (genericAccount.value) fd.append('account_id', String(genericAccount.value))
      return apiUpload<ImportPreviewOut>('/import/transactions/json/preview', fd)
    }
  },
  onSuccess: (data) => { preview.value = data; importStep.value = 'preview' },
  onError: (e: Error) => { importError.value = e.message },
})

const { mutate: confirmImport, isPending: confirming } = useMutation({
  mutationFn: () => apiPost<ImportResultOut>('/import/transactions/confirm', {
    transactions: preview.value!.valid,
  }),
  onSuccess: (data) => {
    importResult.value = data
    importStep.value = 'done'
    qc.invalidateQueries({ queryKey: ['transactions'] })
    qc.invalidateQueries({ queryKey: ['dashboard'] })
  },
  onError: (e: Error) => { importError.value = e.message },
})

function resetImport() {
  importStep.value = 'idle'; importFile.value = null; importFormat.value = null
  csvHeaders.value = []; preview.value = null; importResult.value = null; importError.value = ''
}

// ── Connection ────────────────────────────────────────────────────────────────
const urlDraft = ref(store.backendUrl)
const urlSaved = ref(false)
function saveUrl() {
  if (!urlDraft.value.trim()) return
  store.setBackendUrl(urlDraft.value)
  urlSaved.value = true
  setTimeout(() => (urlSaved.value = false), 2500)
}

function resetUrlDraft() {
  store.resetBackendUrl()
  urlDraft.value = store.backendUrl
}

// ── Copy to clipboard ─────────────────────────────────────────────────────────
const copied = ref('')
async function copyText(text: string, key: string) {
  await navigator.clipboard.writeText(text)
  copied.value = key
  setTimeout(() => (copied.value = ''), 1500)
}

// ── Shared classes ────────────────────────────────────────────────────────────
const card    = 'rounded-2xl bg-white dark:bg-gray-900 border border-gray-100 dark:border-gray-800 shadow-sm overflow-hidden'
const section = 'divide-y divide-gray-50 dark:divide-gray-800'
const inputClass = 'w-full rounded-xl border border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-gray-900 dark:text-gray-100'
const btnPrimary = 'flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors disabled:opacity-50'
const btnOutline = 'flex items-center gap-2 px-4 py-2 rounded-xl border border-gray-200 dark:border-gray-700 text-sm font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors'
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <!-- ── Header + Tabs ─────────────────────────────────────────────────── -->
    <div class="shrink-0 px-4 sm:px-6 pt-6 pb-0 bg-white dark:bg-gray-900 border-b border-gray-100 dark:border-gray-800">
      <div class="flex items-center gap-3 mb-4">
        <Settings class="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
        <h1 class="text-2xl font-bold tracking-tight">Settings</h1>
      </div>
      <nav role="tablist" aria-label="Settings sections" class="flex gap-1 -mb-px">
        <button
          v-for="[id, label] in [['general','General'],['widget','Widget'],['data','Data'],['connection','Connection'],['about','About']]"
          :key="id"
          role="tab"
          :aria-selected="activeTab === id"
          @click="setSettingsTab(id)"
          class="px-4 py-2.5 text-sm font-medium border-b-2 transition-colors"
          :class="activeTab === id
            ? 'border-indigo-600 text-indigo-600 dark:text-indigo-400 dark:border-indigo-400'
            : 'border-transparent text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'"
        >
          {{ label }}
        </button>
      </nav>
    </div>

    <div class="min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-6">
      <div class="max-w-2xl mx-auto space-y-5">

        <!-- ═══ GENERAL ═══════════════════════════════════════════════════════ -->
        <template v-if="activeTab === 'general'">
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Preferences</p>
              <p class="text-xs text-gray-400 mt-0.5">Regional and display settings.</p>
            </div>
            <div class="px-5 py-5 space-y-4">
              <div class="space-y-1.5">
                <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Base currency</label>
                <input v-model="generalForm.base_currency" :class="inputClass" maxlength="3" placeholder="EUR" class="font-mono uppercase w-28" />
              </div>
              <div class="space-y-1.5">
                <label for="settings-locale" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Locale</label>
                <select id="settings-locale" v-model="generalForm.locale" :class="inputClass">
                  <option v-for="l in LOCALES" :key="l.value" :value="l.value">{{ l.label }}</option>
                </select>
              </div>
              <div class="space-y-1.5">
                <label for="settings-date-format" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date format</label>
                <select id="settings-date-format" v-model="generalForm.date_format" :class="inputClass">
                  <option v-for="f in DATE_FORMATS" :key="f" :value="f">{{ f }}</option>
                </select>
              </div>
              <div class="space-y-1.5">
                <label for="settings-planning-start-day" class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                  Planning period starts on day
                </label>
                <input
                  id="settings-planning-start-day"
                  v-model.number="generalForm.planning_period_start_day"
                  type="number"
                  min="1"
                  max="31"
                  :class="inputClass"
                  class="w-24 max-w-full font-mono tabular-nums"
                />
                <p class="text-xs text-gray-500 dark:text-gray-400 leading-relaxed max-w-none">
                  Budget vs actual on the Dashboard and Budget page use this window (e.g.
                  <span class="font-mono">15</span> → 15th through 14th next month). Day
                  <span class="font-mono">31</span> clamps in shorter months. Default
                  <span class="font-mono">1</span> = calendar month.
                </p>
              </div>

              <div class="space-y-1.5">
                <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Theme</label>
                <div class="flex gap-2 p-1 bg-gray-100 dark:bg-gray-800 rounded-xl w-fit">
                  <button v-for="t in ['light','system','dark']" :key="t" type="button"
                    @click="generalForm.theme = t" class="px-4 py-1.5 rounded-lg text-sm font-medium capitalize transition-colors"
                    :class="generalForm.theme === t ? 'bg-white dark:bg-gray-700 text-indigo-600 shadow-sm' : 'text-gray-500'">
                    {{ t }}
                  </button>
                </div>
              </div>
              <p v-if="generalErrorMessage" class="text-sm text-red-500">{{ generalErrorMessage }}</p>
              <button :class="btnPrimary" :disabled="savingGeneral" @click="saveGeneral()">
                <CheckCircle v-if="generalSaved" class="w-4 h-4" />
                <Loader v-else-if="savingGeneral" class="w-4 h-4 animate-spin" />
                {{ generalSaved ? 'Saved!' : savingGeneral ? 'Saving…' : 'Save preferences' }}
              </button>
            </div>
          </div>

          <!-- Re-run wizard -->
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Setup Wizard</p>
              <p class="text-xs text-gray-400 mt-0.5">Re-run the first-run wizard to change locale, currency, or access mode.</p>
            </div>
            <div class="px-5 py-4">
              <button :class="btnOutline" @click="appStore.wizardCompleted = false; router.push('/wizard')">
                <Wand2 class="w-4 h-4 text-indigo-500" /> Re-run setup wizard
              </button>
            </div>
          </div>
        </template>

        <!-- ═══ WIDGET ═══════════════════════════════════════════════════════ -->
        <template v-if="activeTab === 'widget'">
          <section aria-labelledby="settings-widgets-dashboard-heading" class="space-y-5">
            <div>
              <h2 id="settings-widgets-dashboard-heading" class="text-lg font-semibold text-gray-900 dark:text-gray-100">
                Dashboard
              </h2>
              <p class="text-xs text-gray-500 dark:text-gray-400 mt-1">
                Widgets and layout for the Dashboard page. Other app pages can appear here when they gain widget options.
              </p>
            </div>

            <div :class="[card, section]">
              <div class="px-5 py-4">
                <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Envelope usage dot</p>
                <p class="text-xs text-gray-400 mt-0.5">
                  Next to each rolled balance, a dot reflects period spending vs plan. The last row is always the catch-all
                  (e.g. over 100% or no plan). Thresholds must increase; the server rejects invalid rules.
                </p>
              </div>
              <div class="px-5 py-5 space-y-4">
                <div class="space-y-1.5">
                  <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                    Dot when rolled balance is negative
                  </label>
                  <div class="flex items-center gap-2">
                    <select
                      v-model="generalForm.envelope_usage_dot_rules.negative_balance_color"
                      :class="inputClass"
                      class="max-w-xs"
                    >
                      <option v-for="c in ENVELOPE_DOT_COLOR_SLUGS" :key="c" :value="c">{{ c }}</option>
                    </select>
                    <span
                      class="inline-block w-2.5 h-2.5 shrink-0 rounded-full"
                      :class="envelopeUsageDotTailwind(generalForm.envelope_usage_dot_rules.negative_balance_color)"
                      aria-hidden="true"
                    />
                  </div>
                </div>
                <ul class="space-y-3 list-none p-0 m-0">
                  <li
                    v-for="(band, idx) in generalForm.envelope_usage_dot_rules.bands"
                    :key="band._rowId ?? idx"
                    class="flex flex-wrap items-end gap-2"
                  >
                    <template v-if="band.max_percent !== null">
                      <div class="space-y-1 min-w-32 flex-1">
                        <label class="text-xs text-gray-500 dark:text-gray-400">Up to % (inclusive)</label>
                        <input
                          v-model.number="band.max_percent"
                          type="number"
                          step="0.1"
                          min="0.1"
                          :class="inputClass"
                          class="font-mono tabular-nums"
                          @change="sortEnvelopeDotFiniteBandsInPlace"
                        />
                      </div>
                      <div class="space-y-1 min-w-32">
                        <label class="text-xs text-gray-500 dark:text-gray-400">Color</label>
                        <div class="flex items-center gap-2">
                          <select
                            v-model="band.color"
                            :class="inputClass"
                            class="flex-1 min-w-0"
                            @change="sortEnvelopeDotFiniteBandsInPlace"
                          >
                            <option v-for="c in ENVELOPE_DOT_COLOR_SLUGS" :key="c" :value="c">{{ c }}</option>
                          </select>
                          <span
                            class="inline-block w-2.5 h-2.5 shrink-0 rounded-full"
                            :class="envelopeUsageDotTailwind(band.color)"
                            aria-hidden="true"
                          />
                        </div>
                      </div>
                      <button
                        v-if="idx > 0 && idx < generalForm.envelope_usage_dot_rules.bands.length - 1"
                        type="button"
                        :class="btnOutline"
                        class="shrink-0 mb-0.5"
                        title="Remove this threshold"
                        @click="removeEnvelopeDotBand(idx)"
                      >
                        <Minus class="w-4 h-4" />
                      </button>
                    </template>
                    <template v-else>
                      <div class="space-y-1 flex-1 min-w-40">
                        <label class="text-xs text-gray-500 dark:text-gray-400">Above last threshold (catch-all)</label>
                        <p class="text-sm text-gray-600 dark:text-gray-300 py-2">All remaining usage %</p>
                      </div>
                      <div class="space-y-1 min-w-32">
                        <label class="text-xs text-gray-500 dark:text-gray-400">Color</label>
                        <div class="flex items-center gap-2">
                          <select v-model="band.color" :class="inputClass" class="flex-1 min-w-0">
                            <option v-for="c in ENVELOPE_DOT_COLOR_SLUGS" :key="c" :value="c">{{ c }}</option>
                          </select>
                          <span
                            class="inline-block w-2.5 h-2.5 shrink-0 rounded-full"
                            :class="envelopeUsageDotTailwind(band.color)"
                            aria-hidden="true"
                          />
                        </div>
                      </div>
                    </template>
                  </li>
                </ul>
                <div class="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    :class="btnOutline"
                    :disabled="!canAddEnvelopeDotBand"
                    title="Inserts a threshold between the last two upper bounds (needs a gap)"
                    @click="addEnvelopeDotBand()"
                  >
                    <Plus class="w-4 h-4" />
                    Add threshold
                  </button>
                  <button type="button" :class="btnOutline" @click="resetEnvelopeDotRules()">
                    <RotateCcw class="w-4 h-4" />
                    Reset dot rules to defaults
                  </button>
                </div>
                <p v-if="!canAddEnvelopeDotBand && generalForm.envelope_usage_dot_rules.bands.length >= 2" class="text-xs text-gray-400">
                  To add another band, widen the gap between two consecutive “up to %” values (e.g. change 80 and 100 to 80 and 95, then add 97.5).
                </p>
                <div class="pt-4 mt-2 border-t border-gray-100 dark:border-gray-800 space-y-2">
                  <p v-if="generalErrorMessage" class="text-sm text-red-500">{{ generalErrorMessage }}</p>
                  <button type="button" :class="btnPrimary" :disabled="savingGeneral" @click="saveGeneral()">
                    <CheckCircle v-if="generalSaved" class="w-4 h-4" />
                    <Loader v-else-if="savingGeneral" class="w-4 h-4 animate-spin" />
                    {{ generalSaved ? 'Saved!' : savingGeneral ? 'Saving…' : 'Save envelope dot rules' }}
                  </button>
                  <p class="text-xs text-gray-500 dark:text-gray-400">
                    Persists usage dot colors and thresholds to the server. Locale, theme, and other options stay under General.
                  </p>
                </div>
              </div>
            </div>

            <div :class="[card, section]">
              <div class="px-5 py-4">
                <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Recent transactions table</p>
                <p class="text-xs text-gray-400 mt-0.5">
                  Applies to the Dashboard table from tablet width upward (Tailwind <span class="font-mono">md</span> / <span class="font-mono">lg</span> / <span class="font-mono">xl</span>). Each column uses the smallest breakpoint at which it appears. Press the grip and drag: other rows shift into a live preview; the row you are moving shows a dashed outline where it will land. Release to apply. Saved on this device only.
                </p>
              </div>
              <div class="px-5 py-5 space-y-2">
                <ul
                  ref="rtxColumnListRef"
                  class="flex flex-col gap-2 list-none p-0 m-0"
                  role="list"
                >
                  <li
                    v-for="colId in rtxDisplayColumnOrder"
                    :key="colId"
                    :data-rtx-col-id="colId"
                    class="list-none shrink-0 flex items-stretch gap-0 rounded-xl overflow-hidden"
                    :class="[
                      rtxOrderSnapshot ? 'transition-none' : 'transition-all duration-200 ease-out',
                      rtxShowDropChromeOnDraggedRow && colId === rtxDraggedColId
                        ? 'border-2 border-dashed border-indigo-400/75 bg-indigo-50/55 dark:bg-indigo-950/40 dark:border-indigo-500/60 shadow-md z-1'
                        : 'border border-gray-200 dark:border-gray-700 bg-gray-50/80 dark:bg-gray-800/50',
                    ]"
                  >
                    <span
                      class="cursor-grab active:cursor-grabbing touch-none select-none inline-flex items-center justify-center px-2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-300 shrink-0 border-r border-gray-200 dark:border-gray-700 bg-gray-100/80 dark:bg-gray-800/80"
                      role="button"
                      tabindex="0"
                      aria-label="Drag to reorder column"
                      @pointerdown.prevent="rtxGripPointerDown(colId, $event)"
                    >
                      <GripVertical class="w-4 h-4 pointer-events-none" aria-hidden="true" />
                    </span>
                    <div class="flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-4 flex-1 min-w-0 py-3 pr-3 pl-3 sm:pl-4">
                      <label
                        :for="`rtx-col-${colId}`"
                        class="text-sm text-gray-700 dark:text-gray-200 sm:w-40 shrink-0"
                      >
                        {{ RECENT_TX_COLUMN_LABELS[colId] }}
                      </label>
                      <select
                        :id="`rtx-col-${colId}`"
                        :value="dashboardUi.recentTxTableColumns[colId]"
                        :class="inputClass"
                        class="sm:flex-1 sm:min-w-0"
                        :aria-label="`Recent transactions: ${RECENT_TX_COLUMN_LABELS[colId]} column visibility`"
                        @change="onRecentTxColumnChange(colId, $event)"
                      >
                        <option
                          v-for="opt in RECENT_TX_MIN_WIDTH_OPTIONS"
                          :key="opt.value"
                          :value="opt.value"
                        >
                          {{ opt.label }}
                        </option>
                      </select>
                    </div>
                  </li>
                </ul>
                <button type="button" :class="btnOutline" class="mt-3" @click="dashboardUi.resetRecentTxTableColumns()">
                  Reset columns to defaults
                </button>
              </div>
            </div>
          </section>
        </template>

        <!-- ═══ DATA ══════════════════════════════════════════════════════════ -->
        <template v-if="activeTab === 'data'">

          <!-- Backup -->
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Backup</p>
              <p class="text-xs text-gray-400 mt-0.5">Daily automatic backups are already scheduled. Trigger a manual backup here.</p>
            </div>
            <div class="px-5 py-4 space-y-3">
              <button :class="btnPrimary" :disabled="backingUp" @click="runBackup()">
                <HardDrive v-if="!backingUp" class="w-4 h-4" />
                <Loader v-else class="w-4 h-4 animate-spin" />
                {{ backingUp ? 'Creating backup…' : 'Create backup now' }}
              </button>
              <p v-if="lastBackupResult" class="text-xs text-emerald-600 dark:text-emerald-400">
                ✓ Backup saved: {{ lastBackupResult.backup }} ({{ fmtBytes(lastBackupResult.size_bytes) }})
              </p>
              <p v-if="backupErrorMessage" class="text-xs text-red-500">{{ backupErrorMessage }}</p>
            </div>
            <div v-if="backups && backups.length > 0" class="px-5 py-3">
              <p class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide mb-2">Recent backups</p>
              <ul class="space-y-1">
                <li v-for="b in backups.slice(0, 5)" :key="b.path"
                  class="flex items-center justify-between text-xs text-gray-600 dark:text-gray-400 py-1 border-b border-gray-50 dark:border-gray-800 last:border-0">
                  <span class="font-mono truncate mr-4">{{ b.name }}</span>
                  <span class="shrink-0 text-gray-400">{{ fmtBytes(b.size_bytes) }} · {{ fmtIso(b.created_at) }}</span>
                </li>
              </ul>
            </div>
          </div>

          <!-- Export -->
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Export</p>
              <p class="text-xs text-gray-400 mt-0.5">Download all transactions. No filters applied — full export.</p>
            </div>
            <div class="px-5 py-4 flex flex-wrap gap-3">
              <a :href="exportCsvUrl" download :class="btnOutline">
                <FileText class="w-4 h-4 text-emerald-600" /> Export CSV
              </a>
              <a :href="exportJsonUrl" download :class="btnOutline">
                <Download class="w-4 h-4 text-indigo-500" /> Export JSON
              </a>
            </div>
          </div>

          <!-- Import wizard -->
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Import</p>
              <p class="text-xs text-gray-400 mt-0.5">Import transactions from a CSV, OFX/QFX bank export, or rMoney JSON file.</p>
            </div>

            <!-- Step: idle -->
            <div v-if="importStep === 'idle'" class="px-5 py-4">
              <label :class="[btnPrimary, 'cursor-pointer w-fit']">
                <Upload class="w-4 h-4" /> Select file to import
                <input type="file" class="hidden" accept=".csv,.ofx,.qfx,.json" @change="onFileChange" />
              </label>
              <p v-if="importError" class="mt-2 text-sm text-red-500">{{ importError }}</p>
            </div>

            <!-- Step: config -->
            <div v-else-if="importStep === 'config'" class="px-5 py-5 space-y-4">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <FileText class="w-4 h-4 text-indigo-500" />
                  <span class="text-sm font-medium text-gray-700 dark:text-gray-300">{{ importFile?.name }}</span>
                  <span class="text-xs px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400 uppercase font-mono">{{ importFormat }}</span>
                </div>
                <button @click="resetImport" class="text-xs text-gray-400 hover:text-gray-600 dark:hover:text-gray-200">Change file</button>
              </div>

              <!-- CSV mapping -->
              <template v-if="importFormat === 'csv'">
                <div class="grid grid-cols-2 gap-3">
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Account <span class="normal-case font-normal text-red-500">*</span></label>
                    <select v-model="csvMap.account_id" :class="inputClass">
                      <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
                    </select>
                  </div>
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Currency <span class="normal-case font-normal text-red-500">*</span></label>
                    <input v-model="csvMap.currency" :class="inputClass" maxlength="3" class="font-mono uppercase" />
                  </div>
                </div>
                <div class="grid grid-cols-2 gap-3">
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date column <span class="normal-case font-normal text-red-500">*</span></label>
                    <select v-model="csvMap.date_col" :class="inputClass">
                      <option v-for="h in csvHeaders" :key="h" :value="h">{{ h }}</option>
                    </select>
                  </div>
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Amount column <span class="normal-case font-normal text-red-500">*</span></label>
                    <select v-model="csvMap.amount_col" :class="inputClass">
                      <option v-for="h in csvHeaders" :key="h" :value="h">{{ h }}</option>
                    </select>
                  </div>
                </div>
                <div class="space-y-1.5">
                  <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Date format <span class="normal-case text-gray-400 font-normal">(Python strptime)</span></label>
                  <input v-model="csvMap.date_format" :class="inputClass" placeholder="%Y-%m-%d" class="font-mono" />
                </div>
                <div class="grid grid-cols-2 gap-3">
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Type column <span class="normal-case font-normal">(optional)</span></label>
                    <select v-model="csvMap.type_col" :class="inputClass">
                      <option :value="null">— auto from sign —</option>
                      <option v-for="h in csvHeaders" :key="h" :value="h">{{ h }}</option>
                    </select>
                  </div>
                  <div v-if="csvMap.type_col" class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Income value</label>
                    <input v-model="csvMap.income_value" :class="inputClass" placeholder="income" />
                  </div>
                </div>
                <div class="grid grid-cols-2 gap-3">
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Notes column <span class="normal-case font-normal">(optional)</span></label>
                    <select v-model="csvMap.notes_col" :class="inputClass">
                      <option :value="null">— none —</option>
                      <option v-for="h in csvHeaders" :key="h" :value="h">{{ h }}</option>
                    </select>
                  </div>
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Payee column <span class="normal-case font-normal">(optional)</span></label>
                    <select v-model="csvMap.payee_col" :class="inputClass">
                      <option :value="null">— none —</option>
                      <option v-for="h in csvHeaders" :key="h" :value="h">{{ h }}</option>
                    </select>
                  </div>
                </div>
              </template>

              <!-- OFX / JSON config -->
              <template v-else>
                <div class="grid grid-cols-2 gap-3">
                  <div class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">
                      {{ importFormat === 'ofx' ? 'Target account *' : 'Account override (optional)' }}
                    </label>
                    <select v-model="genericAccount" :class="inputClass">
                      <option v-if="importFormat === 'json'" :value="0">— use file's account_id —</option>
                      <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
                    </select>
                  </div>
                  <div v-if="importFormat === 'ofx'" class="space-y-1.5">
                    <label class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">Currency *</label>
                    <input v-model="genericCurrency" :class="inputClass" maxlength="3" class="font-mono uppercase" />
                  </div>
                </div>
              </template>

              <p v-if="importError" class="text-sm text-red-500">{{ importError }}</p>
              <div class="flex gap-3 pt-1">
                <button :class="btnOutline" @click="resetImport"><ArrowLeft class="w-4 h-4" /> Back</button>
                <button :class="btnPrimary" :disabled="previewing" @click="runPreview()">
                  <Loader v-if="previewing" class="w-4 h-4 animate-spin" />
                  {{ previewing ? 'Analysing…' : 'Preview import' }}
                </button>
              </div>
            </div>

            <!-- Step: preview -->
            <div v-else-if="importStep === 'preview' && preview" class="px-5 py-5 space-y-4">
              <!-- Summary pills -->
              <div class="flex flex-wrap gap-2">
                <span class="px-3 py-1 rounded-full text-xs font-semibold bg-gray-100 dark:bg-gray-800 text-gray-600 dark:text-gray-300">
                  Total: {{ preview.rows_total }}
                </span>
                <span class="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-400">
                  ✓ Valid: {{ preview.rows_valid }}
                </span>
                <span v-if="preview.rows_duplicate > 0" class="px-3 py-1 rounded-full text-xs font-semibold bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-amber-400">
                  ⚠ Duplicates skipped: {{ preview.rows_duplicate }}
                </span>
                <span v-if="preview.rows_invalid > 0" class="px-3 py-1 rounded-full text-xs font-semibold bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400">
                  ✗ Invalid: {{ preview.rows_invalid }}
                </span>
              </div>

              <!-- Errors -->
              <div v-if="preview.errors.length > 0" class="rounded-xl bg-red-50 dark:bg-red-900/20 p-3 space-y-1">
                <p class="text-xs font-semibold text-red-700 dark:text-red-400 flex items-center gap-1">
                  <AlertCircle class="w-3.5 h-3.5" /> Parse errors (rows will be skipped)
                </p>
                <ul class="space-y-0.5 mt-1">
                  <li v-for="err in preview.errors.slice(0, 5)" :key="err.row" class="text-xs text-red-600 dark:text-red-400 font-mono">
                    Row {{ err.row }}: {{ err.message }}
                  </li>
                  <li v-if="preview.errors.length > 5" class="text-xs text-red-500">… and {{ preview.errors.length - 5 }} more</li>
                </ul>
              </div>

              <!-- Valid rows preview table -->
              <div v-if="preview.valid.length > 0" class="rounded-xl border border-gray-100 dark:border-gray-800 overflow-hidden">
                <table class="w-full text-xs">
                  <thead class="bg-gray-50 dark:bg-gray-800/50">
                    <tr class="text-[10px] uppercase tracking-wide text-gray-400">
                      <th class="px-3 py-2 text-left">Date</th>
                      <th class="px-3 py-2 text-left">Type</th>
                      <th class="px-3 py-2 text-right">Amount</th>
                      <th class="px-3 py-2 text-left hidden sm:table-cell">Notes</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-gray-50 dark:divide-gray-800">
                    <tr v-for="(tx, i) in importPreviewSampleRows" :key="i" class="text-gray-600 dark:text-gray-400">
                      <td class="px-3 py-1.5 tabular-nums">{{ tx.date }}</td>
                      <td class="px-3 py-1.5">
                        <span
                          :class="tx.type === 'income'
                            ? 'text-emerald-600 dark:text-emerald-400'
                            : tx.type === 'transfer'
                              ? 'text-indigo-600 dark:text-indigo-400'
                              : 'text-red-500'"
                        >{{ tx.type }}</span>
                      </td>
                      <td class="px-3 py-1.5 text-right tabular-nums font-mono">{{ Number(tx.amount).toFixed(2) }} {{ tx.currency }}</td>
                      <td class="px-3 py-1.5 truncate max-w-[120px] hidden sm:table-cell">{{ tx.notes ?? '—' }}</td>
                    </tr>
                    <tr v-if="preview.valid.length > 10">
                      <td colspan="4" class="px-3 py-1.5 text-center text-gray-400">… and {{ preview.valid.length - 10 }} more rows</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="text-sm text-gray-400 py-2">No valid rows to import.</div>

              <p v-if="importError" class="text-sm text-red-500">{{ importError }}</p>
              <div class="flex gap-3 pt-1">
                <button :class="btnOutline" @click="importStep = 'config'"><ArrowLeft class="w-4 h-4" /> Back</button>
                <button v-if="preview.rows_valid > 0" :class="btnPrimary" :disabled="confirming" @click="confirmImport()">
                  <Loader v-if="confirming" class="w-4 h-4 animate-spin" />
                  {{ confirming ? 'Importing…' : `Import ${preview.rows_valid} transactions` }}
                </button>
              </div>
            </div>

            <!-- Step: done -->
            <div v-else-if="importStep === 'done' && importResult" class="px-5 py-5 space-y-3">
              <div class="rounded-xl bg-emerald-50 dark:bg-emerald-900/20 p-4 space-y-1">
                <p class="font-semibold text-sm text-emerald-700 dark:text-emerald-400">Import complete!</p>
                <p class="text-xs text-emerald-600 dark:text-emerald-400">
                  {{ importResult.inserted }} transactions imported · {{ importResult.skipped_duplicates }} duplicates skipped
                </p>
              </div>
              <button :class="btnOutline" @click="resetImport">Import another file</button>
            </div>
          </div>
        </template>

        <!-- ═══ CONNECTION ════════════════════════════════════════════════════ -->
        <template v-if="activeTab === 'connection'">
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">Backend connection</p>
              <p class="text-xs text-gray-400 mt-0.5">The URL where rMoney-backend is running.</p>
            </div>
            <div class="px-5 py-5 space-y-3">
              <div class="flex gap-2">
                <input v-model="urlDraft" type="url" placeholder="http://127.0.0.1:8000" :class="inputClass" @keyup.enter="saveUrl" />
                <button @click="saveUrl" :class="btnPrimary" class="shrink-0">
                  <CheckCircle v-if="urlSaved" class="w-4 h-4" />
                  {{ urlSaved ? 'Saved' : 'Save' }}
                </button>
                <button type="button" @click="resetUrlDraft" title="Reset to default"
                  class="p-2.5 rounded-xl border border-gray-200 dark:border-gray-700 text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors">
                  <RotateCcw class="w-4 h-4" />
                </button>
              </div>
              <p class="text-xs text-gray-400">
                Default: <code class="font-mono">http://127.0.0.1:8000</code>
                &nbsp;·&nbsp; Change to your NAS IP for remote access.
              </p>
            </div>
          </div>
        </template>

        <!-- ═══ ABOUT ═════════════════════════════════════════════════════════ -->
        <template v-if="activeTab === 'about'">
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">About rMoney</p>
            </div>
            <div class="px-5 py-4 space-y-2.5 text-sm">
              <div class="flex justify-between">
                <span class="text-gray-500 dark:text-gray-400">App version</span>
                <span class="font-mono font-semibold text-gray-800 dark:text-gray-200">{{ backendInfo?.version ?? '—' }}</span>
              </div>
              <div class="flex justify-between">
                <span class="text-gray-500 dark:text-gray-400">Network mode</span>
                <span class="font-semibold" :class="backendInfo?.network_mode ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'">
                  {{ backendInfo?.network_mode ? 'Enabled' : 'Localhost only' }}
                </span>
              </div>
            </div>
          </div>

          <!-- File paths -->
          <div :class="[card, section]">
            <div class="px-5 py-4">
              <p class="font-semibold text-sm text-gray-900 dark:text-gray-100">File locations</p>
              <p class="text-xs text-gray-400 mt-0.5">Paths used by the backend. Click the copy icon to copy to clipboard.</p>
            </div>
            <div class="px-5 py-4 space-y-3">
              <div v-for="row in BACKEND_PATH_ENTRIES" :key="row.key" class="space-y-1">
                <p class="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wide">{{ row.label }}</p>
                <div class="flex items-center gap-2">
                  <code class="flex-1 text-xs font-mono text-gray-700 dark:text-gray-300 bg-gray-50 dark:bg-gray-800 border border-gray-100 dark:border-gray-800 rounded-lg px-3 py-2 truncate">
                    {{ backendPathDisplay(row.key) }}
                  </code>
                  <button
                    type="button"
                    @click="copyText(backendPathCopyValue(row.key), row.key)"
                    class="shrink-0 p-2 rounded-lg text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
                  >
                    <CheckCircle v-if="copied === row.key" class="w-4 h-4 text-emerald-500" />
                    <Copy v-else class="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </template>

      </div>
    </div>
  </div>
</template>
