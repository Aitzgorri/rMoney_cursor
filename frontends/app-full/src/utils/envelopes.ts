import type { EnvelopeBudget, EnvelopeOut } from '@/api/client'

/** Visible label: prefer API `display_path`, then `name` (e.g. older backends omit `display_path`). */
export function envelopeLabel(e: {
  id: number
  name?: string | null
  display_path?: string | null
}): string {
  const p = e.display_path?.trim()
  if (p) return p
  const n = e.name?.trim()
  if (n) return n
  return `Envelope #${e.id}`
}

/**
 * Short name for one row in a hierarchical list (parent/child already implied by indentation).
 * Uses the envelope's own `name`, falling back to `envelopeLabel`.
 */
export function envelopeTreeSegment(e: EnvelopeOut): string {
  const n = (e.name ?? '').trim()
  if (n) return n
  return envelopeLabel(e)
}

/** Sort key for siblings at the same tree level (alphabetical by local name). */
export function envelopeSiblingSortKey(e: EnvelopeOut): string {
  return envelopeTreeSegment(e).toLowerCase()
}

/** Legacy: full display path sort (flat lists). Prefer `flattenEnvelopesTree` for selects. */
export function envelopeSortKey(e: EnvelopeOut): string {
  return envelopeLabel(e).toLowerCase()
}

/** Non-breaking spaces so native `<option>` labels preserve indentation. */
const OPTION_INDENT_UNIT = '\u00A0\u00A0'

/** Label for `<select>` options: indented tree segment. */
export function indentedEnvelopeOptionLabel(depth: number, e: EnvelopeOut): string {
  return `${OPTION_INDENT_UNIT.repeat(depth)}${envelopeTreeSegment(e)}`
}

/** IDs of all descendants of `rootId` (not including `rootId`). */
export function descendantEnvelopeIds(envelopes: EnvelopeOut[], rootId: number): Set<number> {
  const childrenByParent = new Map<number, number[]>()
  for (const e of envelopes ?? []) {
    if (e.parent_id == null) continue
    if (!childrenByParent.has(e.parent_id)) childrenByParent.set(e.parent_id, [])
    childrenByParent.get(e.parent_id)!.push(e.id)
  }
  const out = new Set<number>()
  const stack = [...(childrenByParent.get(rootId) ?? [])]
  while (stack.length) {
    const id = stack.pop()!
    out.add(id)
    stack.push(...(childrenByParent.get(id) ?? []))
  }
  return out
}

/**
 * Depth-first: roots first (alphabetically among siblings), then children under each parent.
 * Sibling order uses **local name**, not full `display_path`.
 */
export function flattenEnvelopesTree(envelopes: EnvelopeOut[]): { env: EnvelopeOut; depth: number }[] {
  const list = envelopes ?? []
  const byParent = new Map<number | null, EnvelopeOut[]>()
  for (const e of list) {
    const p = e.parent_id ?? null
    if (!byParent.has(p)) byParent.set(p, [])
    byParent.get(p)!.push(e)
  }
  for (const group of byParent.values()) {
    group.sort((a, b) =>
      envelopeSiblingSortKey(a).localeCompare(envelopeSiblingSortKey(b), undefined, { sensitivity: 'base' }),
    )
  }
  const out: { env: EnvelopeOut; depth: number }[] = []
  function walk(parentId: number | null, depth: number) {
    for (const e of byParent.get(parentId) ?? []) {
      out.push({ env: e, depth })
      walk(e.id, depth + 1)
    }
  }
  walk(null, 0)
  return out
}

/**
 * Parent picker options in tree order, excluding `editingId` and its descendants.
 */
export function parentEnvelopeChoicesTree(
  envelopes: EnvelopeOut[],
  editingId: number | null,
): { env: EnvelopeOut; depth: number }[] {
  const banned =
    editingId == null
      ? new Set<number>()
      : (() => {
          const s = descendantEnvelopeIds(envelopes, editingId)
          s.add(editingId)
          return s
        })()
  return flattenEnvelopesTree(envelopes).filter(({ env }) => !banned.has(env.id))
}

/** @deprecated Use `parentEnvelopeChoicesTree` for indented parent selects. */
export function parentOptionsForEnvelope(envelopes: EnvelopeOut[], editingId: number | null): EnvelopeOut[] {
  return parentEnvelopeChoicesTree(envelopes, editingId).map(({ env }) => env)
}

/**
 * Dashboard / vs-actual rows: same order as the envelope tree; includes depth + cell label.
 * Budgets without a matching envelope in `envelopes` are appended with depth 0.
 */
export function orderEnvelopeBudgetRows(
  budgets: EnvelopeBudget[],
  envelopes: EnvelopeOut[],
): { budget: EnvelopeBudget; depth: number; label: string }[] {
  const budgetByEnvId = new Map(budgets.map(b => [b.envelope_id, b]))
  const envById = new Map(envelopes.map(e => [e.id, e]))
  const out: { budget: EnvelopeBudget; depth: number; label: string }[] = []
  const used = new Set<number>()
  for (const { env, depth } of flattenEnvelopesTree(envelopes)) {
    const b = budgetByEnvId.get(env.id)
    if (b) {
      out.push({ budget: b, depth, label: envelopeTreeSegment(env) })
      used.add(env.id)
    }
  }
  for (const b of budgets) {
    if (used.has(b.envelope_id)) continue
    const env = envById.get(b.envelope_id)
    out.push({
      budget: b,
      depth: 0,
      label: env ? envelopeTreeSegment(env) : b.envelope_name,
    })
  }
  return out
}
