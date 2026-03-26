import type { CategoryOut } from '@/api/client'

/** Prefer API `display_path`, then `name`. */
export function categoryLabel(c: {
  id: number
  name?: string | null
  display_path?: string | null
}): string {
  const p = c.display_path?.trim()
  if (p) return p
  const n = c.name?.trim()
  if (n) return n
  return `Category #${c.id}`
}

export function categoryTreeSegment(c: CategoryOut): string {
  const n = (c.name ?? '').trim()
  if (n) return n
  return categoryLabel(c)
}

export function categorySiblingSortKey(c: CategoryOut): string {
  return categoryTreeSegment(c).toLowerCase()
}

const OPTION_INDENT_UNIT = '\u00A0\u00A0'

export function indentedCategoryOptionLabel(depth: number, c: CategoryOut): string {
  return `${OPTION_INDENT_UNIT.repeat(depth)}${categoryTreeSegment(c)}`
}

export function descendantCategoryIds(categories: CategoryOut[], rootId: number): Set<number> {
  const childrenByParent = new Map<number, number[]>()
  for (const c of categories ?? []) {
    if (c.parent_id == null) continue
    if (!childrenByParent.has(c.parent_id)) childrenByParent.set(c.parent_id, [])
    childrenByParent.get(c.parent_id)!.push(c.id)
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
 * Tree order within one type: roots first (alphabetical among siblings), then children.
 */
export function flattenCategoriesTree(
  categories: CategoryOut[],
  typeFilter: 'income' | 'expense',
): { cat: CategoryOut; depth: number }[] {
  const list = (categories ?? []).filter(c => c.type === typeFilter)
  const byParent = new Map<number | null, CategoryOut[]>()
  for (const c of list) {
    const p = c.parent_id ?? null
    if (!byParent.has(p)) byParent.set(p, [])
    byParent.get(p)!.push(c)
  }
  for (const group of byParent.values()) {
    group.sort((a, b) =>
      categorySiblingSortKey(a).localeCompare(categorySiblingSortKey(b), undefined, {
        sensitivity: 'base',
      }),
    )
  }
  const out: { cat: CategoryOut; depth: number }[] = []
  function walk(parentId: number | null, depth: number) {
    for (const c of byParent.get(parentId) ?? []) {
      out.push({ cat: c, depth })
      walk(c.id, depth + 1)
    }
  }
  walk(null, 0)
  return out
}

export function parentCategoryChoicesTree(
  categories: CategoryOut[],
  editingId: number | null,
  typeFilter: 'income' | 'expense',
): { cat: CategoryOut; depth: number }[] {
  const banned =
    editingId == null
      ? new Set<number>()
      : (() => {
          const s = descendantCategoryIds(categories, editingId)
          s.add(editingId)
          return s
        })()
  return flattenCategoriesTree(categories, typeFilter).filter(({ cat }) => !banned.has(cat.id))
}
