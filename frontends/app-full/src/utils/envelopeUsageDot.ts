import type { EnvelopeBudget, EnvelopeUsageDotBand, EnvelopeUsageDotRules } from '@/api/client'

/** Must match backend `ALLOWED_DOT_COLORS` (order = Settings UI). */
export const ENVELOPE_DOT_COLOR_SLUGS = [
  'red',
  'orange',
  'amber',
  'yellow',
  'lime',
  'emerald',
  'teal',
  'cyan',
  'sky',
  'blue',
  'indigo',
  'violet',
  'pink',
  'rose',
  'gray',
] as const

export type EnvelopeDotColorSlug = (typeof ENVELOPE_DOT_COLOR_SLUGS)[number]

export const DEFAULT_ENVELOPE_USAGE_DOT_RULES: EnvelopeUsageDotRules = {
  negative_balance_color: 'red',
  bands: [
    { max_percent: 80, color: 'emerald' },
    { max_percent: 100, color: 'orange' },
    { max_percent: null, color: 'red' },
  ],
}

const COLOR_TO_TW: Record<string, string> = {
  red: 'bg-red-500 dark:bg-red-400',
  orange: 'bg-orange-500 dark:bg-orange-400',
  amber: 'bg-amber-500 dark:bg-amber-400',
  yellow: 'bg-yellow-500 dark:bg-yellow-400',
  lime: 'bg-lime-500 dark:bg-lime-400',
  emerald: 'bg-emerald-500 dark:bg-emerald-400',
  teal: 'bg-teal-500 dark:bg-teal-400',
  cyan: 'bg-cyan-500 dark:bg-cyan-400',
  sky: 'bg-sky-500 dark:bg-sky-400',
  blue: 'bg-blue-500 dark:bg-blue-400',
  indigo: 'bg-indigo-500 dark:bg-indigo-400',
  violet: 'bg-violet-500 dark:bg-violet-400',
  pink: 'bg-pink-500 dark:bg-pink-400',
  rose: 'bg-rose-500 dark:bg-rose-400',
  gray: 'bg-gray-500 dark:bg-gray-400',
}

export function envelopeUsageDotTailwind(colorSlug: string): string {
  return COLOR_TO_TW[colorSlug] ?? 'bg-gray-500 dark:bg-gray-400'
}

function pickBandColor(percentUsed: number, bands: EnvelopeUsageDotBand[]): string {
  for (const b of bands) {
    if (b.max_percent === null) return b.color
    if (percentUsed <= b.max_percent) return b.color
  }
  return bands[bands.length - 1]!.color
}

function usageTitle(percentUsed: number, spent: number, usageBasis: number): string {
  if (usageBasis > 0) {
    return `Period spending ${percentUsed.toFixed(1)}% of opening balance plus deposits (${usageBasis.toFixed(2)})`
  }
  if (spent > 0) {
    return 'Period spending with no opening balance or deposits in this period (100% for display)'
  }
  return `${percentUsed.toFixed(1)}%`
}

/**
 * Colored dot next to rolled balance: negative balance uses `negative_balance_color`;
 * otherwise bands apply to rolled `percent_used` (spent ÷ usage_basis from the API).
 */
export function resolveEnvelopeUsageDot(
  rolledBalance: number,
  budget: EnvelopeBudget,
  rules: EnvelopeUsageDotRules,
): { dotClass: string; title: string } {
  if (rolledBalance < 0) {
    return {
      dotClass: envelopeUsageDotTailwind(rules.negative_balance_color),
      title: 'Rolled envelope balance is below zero',
    }
  }
  const spent = Number(budget.spent)
  const usageBasis = Number(budget.usage_basis)
  let pct = Number(budget.percent_used)
  if (!Number.isFinite(pct)) pct = 0
  const slug = pickBandColor(pct, rules.bands)
  return {
    dotClass: envelopeUsageDotTailwind(slug),
    title: usageTitle(pct, spent, usageBasis),
  }
}
