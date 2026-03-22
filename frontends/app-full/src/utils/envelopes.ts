import type { EnvelopeOut } from '@/api/client'

/** IDs of all descendants of `rootId` (not including `rootId`). */
export function descendantEnvelopeIds(envelopes: EnvelopeOut[], rootId: number): Set<number> {
  const childrenByParent = new Map<number, number[]>()
  for (const e of envelopes) {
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

/** Depth-first list: roots first (sorted by name), then children, with depth for indentation. */
export function flattenEnvelopesTree(envelopes: EnvelopeOut[]): { env: EnvelopeOut; depth: number }[] {
  const byParent = new Map<number | null, EnvelopeOut[]>()
  for (const e of envelopes) {
    const p = e.parent_id ?? null
    if (!byParent.has(p)) byParent.set(p, [])
    byParent.get(p)!.push(e)
  }
  for (const list of byParent.values()) {
    list.sort((a, b) => a.display_path.localeCompare(b.display_path, undefined, { sensitivity: 'base' }))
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

/** Envelopes that may be chosen as parent for `editingId` (omit self and descendants). */
export function parentOptionsForEnvelope(envelopes: EnvelopeOut[], editingId: number | null): EnvelopeOut[] {
  if (editingId == null) return [...envelopes].sort((a, b) => a.display_path.localeCompare(b.display_path, undefined, { sensitivity: 'base' }))
  const banned = descendantEnvelopeIds(envelopes, editingId)
  banned.add(editingId)
  return envelopes
    .filter(e => !banned.has(e.id))
    .sort((a, b) => a.display_path.localeCompare(b.display_path, undefined, { sensitivity: 'base' }))
}
