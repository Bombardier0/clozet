import type { Category, Garment } from './api'

export interface Filters {
  category: Category | null
  colour: string | null
  season: string | null
  /** Any tag in any group, or a word in the name. */
  text: string
}

export const NO_FILTERS: Filters = { category: null, colour: null, season: null, text: '' }

export function isFiltering(f: Filters) {
  return !!(f.category || f.colour || f.season || f.text.trim())
}

export function matches(g: Garment, f: Filters): boolean {
  if (f.category && g.category !== f.category) return false
  if (f.colour && !(g.tags.colour ?? []).includes(f.colour)) return false
  if (f.season && !(g.tags.season ?? []).includes(f.season)) return false
  const text = f.text.trim().toLowerCase()
  if (text) {
    const haystack = [g.name.toLowerCase(), ...Object.values(g.tags).flat()]
    if (!haystack.some((h) => h?.includes(text))) return false
  }
  return true
}
