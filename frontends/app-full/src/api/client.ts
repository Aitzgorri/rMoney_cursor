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
    throw new ApiError(res.status, detail || `POST ${path} failed: ${res.status}`)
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
    throw new ApiError(res.status, detail || `PATCH ${path} failed: ${res.status}`)
  }
  return res.json() as Promise<T>
}

export async function apiDelete(path: string): Promise<void> {
  const res = await fetch(`${baseUrl()}${path}`, { method: 'DELETE' })
  if (!res.ok && res.status !== 204) {
    const detail = await res.text()
    throw new ApiError(res.status, detail || `DELETE ${path} failed: ${res.status}`)
  }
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
  type: 'income' | 'expense'
  notes: string | null
  account_name: string
  category_name: string | null
  envelope_name: string | null
  payee_name: string | null
}

export interface EnvelopeBudget {
  envelope_id: number
  envelope_name: string
  planned: string
  spent: string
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
  month: string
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
  account_id: number
  date: string
  amount: string
  currency: string
  type: 'income' | 'expense'
  notes?: string | null
  category_id?: number | null
  envelope_id?: number | null
  payee_id?: number | null
  recurrence_id?: number | null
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
  created_at: string
  updated_at: string
}

export interface EnvelopeOut {
  id: number
  name: string
  created_at: string
  updated_at: string
}

export interface PayeeOut {
  id: number
  name: string
  created_at: string
  updated_at: string
}

export interface RecurrenceOut {
  id: number
  frequency: 'daily' | 'weekly' | 'monthly' | 'yearly'
  next_due_date: string
  end_date: string | null
  created_at: string
  updated_at: string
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
