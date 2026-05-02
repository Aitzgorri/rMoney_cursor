/**
 * Typed API client helpers.
 *
 * All functions read the backend URL from the settings store so callers
 * never have to think about it.  Use these inside TanStack Query queryFn /
 * mutationFn callbacks.
 */
import { useSettingsStore } from '@/stores/settings'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

/** Turn FastAPI `{ detail: [...] }` JSON into a short line for UI. */
export function humanizeApiErrorBody(raw: string): string {
  const t = raw.trim()
  if (!t.startsWith('{')) return raw
  try {
    const data = JSON.parse(t) as { detail?: unknown }
    const d = data.detail
    if (typeof d === 'string') return d
    if (Array.isArray(d)) {
      const msgs = d
        .map((item: { msg?: string }) => (item && typeof item.msg === 'string' ? item.msg : null))
        .filter(Boolean) as string[]
      if (msgs.length) return msgs.join(' ')
    }
  } catch {
    /* keep raw */
  }
  return raw
}

function baseUrl(): string {
  return useSettingsStore().backendUrl
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`)
  if (!res.ok) throw new ApiError(res.status, `GET ${path} failed: ${res.status}`)
  return res.json() as Promise<T>
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new ApiError(
      res.status,
      humanizeApiErrorBody(detail) || `POST ${path} failed: ${res.status}`,
    )
  }
  return res.json() as Promise<T>
}

export async function apiPatch<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new ApiError(
      res.status,
      humanizeApiErrorBody(detail) || `PATCH ${path} failed: ${res.status}`,
    )
  }
  return res.json() as Promise<T>
}

export async function apiPut<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new ApiError(
      res.status,
      humanizeApiErrorBody(detail) || `PUT ${path} failed: ${res.status}`,
    )
  }
  return res.json() as Promise<T>
}

export async function apiDelete(path: string): Promise<void> {
  const res = await fetch(`${baseUrl()}${path}`, { method: 'DELETE' })
  if (!res.ok && res.status !== 204) {
    const detail = await res.text()
    throw new ApiError(
      res.status,
      humanizeApiErrorBody(detail) || `DELETE ${path} failed: ${res.status}`,
    )
  }
}

/** Upload a file via multipart/form-data (POST). */
export async function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  const res = await fetch(`${baseUrl()}${path}`, {
    method: 'POST',
    body: formData,
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new ApiError(
      res.status,
      humanizeApiErrorBody(detail) || `POST ${path} failed: ${res.status}`,
    )
  }
  return res.json() as Promise<T>
}

/** Return the configured backend base URL (for building download links). */
export function getBaseUrl(): string {
  return baseUrl()
}

// ── Domain types ──────────────────────────────────────────────────────────────

export interface AccountBalance {
  id: number
  name: string
  currency: string
  account_type: string
  balance: string
}

export interface RecentTransaction {
  id: number
  date: string
  amount: string
  currency: string
  type: 'income' | 'expense' | 'transfer' | 'envelope_transfer'
  notes: string | null
  /** Absent for `envelope_transfer` rows (no bank account). */
  account_name: string | null
  /** Present when `type` is `transfer` (destination account). */
  counterparty_account_name?: string | null
  category_name: string | null
  envelope_name: string | null
  /** Present when `type` is `envelope_transfer` (source envelope path). */
  source_envelope_name?: string | null
  payee_name: string | null
}

export interface EnvelopeBudget {
  envelope_id: number
  envelope_name: string
  planned: string
  spent: string
  /** Opening at period start + income and envelope transfers in during the period. */
  usage_basis: string
  percent_used: number
}

export interface UpcomingRecurrence {
  id: number
  frequency: string
  next_due_date: string
  days_until_due: number
  last_amount: string | null
  last_currency: string | null
  last_notes: string | null
  account_name: string | null
}

export interface DashboardData {
  as_of: string
  /** Inclusive planning/reporting window for envelope budgets (ISO dates). */
  planning_period_start: string
  planning_period_end: string
  accounts: AccountBalance[]
  recent_transactions: RecentTransaction[]
  envelope_budgets: EnvelopeBudget[]
  upcoming_recurrences: UpcomingRecurrence[]
}

export interface AccountOut {
  id: number
  name: string
  currency: string
  account_type: string
  description: string | null
  is_active: boolean
}

export interface TransactionCreate {
  /** Omit for `envelope_transfer`. */
  account_id?: number | null
  date: string
  amount: string
  currency: string
  type: 'income' | 'expense' | 'transfer' | 'envelope_transfer'
  notes?: string | null
  category_id?: number | null
  envelope_id?: number | null
  /** Required when `type` is `envelope_transfer` (source envelope). */
  source_envelope_id?: number | null
  payee_id?: number | null
  recurrence_id?: number | null
  /** Required when `type` is `transfer`. */
  counterparty_account_id?: number | null
}

export interface TransactionOut extends TransactionCreate {
  id: number
  created_at: string
  updated_at: string
}

export interface TransactionListOut {
  total: number
  items: TransactionOut[]
}

export interface CategoryOut {
  id: number
  name: string
  type: 'income' | 'expense'
  parent_id: number | null
  /** Full path e.g. `Car › Gas`; older backends may omit (use `name`). */
  display_path?: string | null
  created_at: string
  updated_at: string
}

export interface CategoryDeletionItem {
  id: number
  display_path: string
}

export interface CategoryDeletionImpactOut {
  categories: CategoryDeletionItem[]
}

export interface EnvelopeOut {
  id: number
  name: string
  parent_id: number | null
  /** May be missing from older backends; UI falls back to `name`. */
  display_path?: string | null
  /** Built-in: `undistributed_income` | `general_expenses`; user envelopes omit. */
  system_role?: string | null
  /** Ledger-derived available amount (income + transfers in − expenses − transfers out). */
  available_balance?: string
  created_at: string
  updated_at: string
}

export interface EnvelopeDeletionItem {
  id: number
  display_path: string
}

/** Result of GET /envelopes/{id}/deletion-impact */
export interface EnvelopeDeletionImpactOut {
  envelopes: EnvelopeDeletionItem[]
}

export interface PayeeOut {
  id: number
  name: string
  created_at: string
  updated_at: string
}

/** Earliest linked transaction for this recurrence (list/detail); explains what repeats. */
export interface RecurrenceSampleTransaction {
  type: 'income' | 'expense' | 'transfer' | 'envelope_transfer'
  amount: string
  currency: string
  notes: string | null
  account_id: number | null
  category_id: number | null
  envelope_id: number | null
  source_envelope_id: number | null
  payee_id: number | null
  counterparty_account_id: number | null
}

export interface RecurrenceOut {
  id: number
  frequency: 'daily' | 'weekly' | 'monthly' | 'yearly'
  next_due_date: string
  end_date: string | null
  created_at: string
  updated_at: string
  sample_transaction?: RecurrenceSampleTransaction | null
}

export interface PlanOut {
  id: number
  name: string
  envelope_id: number | null
  category_id: number | null
  plan_type: 'recurring' | 'one_off'
  period_type: 'week' | 'month' | 'quarter' | 'year'
  amount: string
  start_date: string
  end_date: string | null
  created_at: string
  updated_at: string
}

/** Dashboard envelope usage dot: ordered bands; last band must have max_percent null (catch-all). */
export interface EnvelopeUsageDotBand {
  max_percent: number | null
  color: string
  /** Client-only stable key for Settings list rows (strip before API). */
  _rowId?: string
}

export interface EnvelopeUsageDotRules {
  negative_balance_color: string
  bands: EnvelopeUsageDotBand[]
}

export interface AppSettingOut {
  base_currency: string
  locale: string
  date_format: string
  theme: string
  /** 1–31; first day of each planning period (default 1 = calendar month). */
  planning_period_start_day: number
  envelope_usage_dot_rules: EnvelopeUsageDotRules
}

export interface BackendInfoOut {
  version: string
  db_path: string
  backup_dir: string
  log_dir: string
  network_mode: boolean
}

export interface BackupOut {
  backup: string
  path: string
  size_bytes: number
  pruned_old_backups: number
}

export interface BackupListItem {
  name: string
  path: string
  size_bytes: number
  created_at: string
}

export interface CsvColumnMapping {
  account_id: number
  date_col: string
  amount_col: string
  date_format?: string
  currency?: string
  type_col?: string | null
  income_value?: string
  description_col?: string | null
  payee_col?: string | null
  notes_col?: string | null
}

export interface ImportRowError {
  row: number
  message: string
}

export interface ImportPreviewOut {
  rows_total: number
  rows_valid: number
  rows_duplicate: number
  rows_invalid: number
  valid: TransactionCreate[]
  duplicate_indices: number[]
  errors: ImportRowError[]
}

export interface ImportResultOut {
  inserted: number
  skipped_duplicates: number
}

/** Phase 15 — category budget */
export interface CategoryBudgetEntryOut {
  id: number
  category_id: number
  entry_kind: 'period' | 'year'
  year_value: number
  amount: string
  created_at: string
  updated_at: string
}

export interface CategoryBudgetReportRowOut {
  category_id: number
  category_name: string
  category_type: string
  planned: string
  actual: string
  variance: string
}

export interface CategoryBudgetReportOut {
  view: string
  calendar_year: number | null
  period_start: string | null
  period_end: string | null
  rows: CategoryBudgetReportRowOut[]
}

/** Phase 15 — envelope worksheet */
export interface EnvelopeBudgetIncomeOut {
  id: number
  name: string
  /** monthly | quarterly | yearly | once */
  planning_frequency: string
  /** Monthly equivalent (persisted). */
  amount_monthly: string
  /** Amount in `planning_frequency` units (computed on read). */
  amount: string
  envelope_id: number
  sort_order: number
  recurrence_id: number | null
  account_id: number | null
  created_at: string
  updated_at: string
}

export interface EnvelopeBudgetExpenseOut {
  id: number
  parent_id: number | null
  name: string
  amount_monthly: string | null
  planning_frequency: string
  envelope_id: number | null
  /** Lump one-time transfer (base currency); leaves only. */
  one_time_transfer_amount?: string | null
  sort_order: number
  recurrence_id: number | null
  created_at: string
  updated_at: string
}

export interface EnvelopeBudgetSheetOut {
  incomes: EnvelopeBudgetIncomeOut[]
  expenses: EnvelopeBudgetExpenseOut[]
}
