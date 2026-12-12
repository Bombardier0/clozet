import type { ReactNode } from 'react'
import { CATEGORY_LABELS, type Category, type Garment, type TagGroup } from '../api'
import { NO_FILTERS, isFiltering, type Filters } from '../filters'

function used(garments: Garment[], group: TagGroup): string[] {
  return [...new Set(garments.flatMap((g) => g.tags[group] ?? []))].sort()
}

const SEASON_ORDER = ['spring', 'summer', 'autumn', 'winter']

interface Props {
  garments: Garment[]
  filters: Filters
  onChange: (f: Filters) => void
}

/** Filter the closet by category, colour, season, or any tag. */
export default function ClosetFilters({ garments, filters, onChange }: Props) {
  const categories = (Object.keys(CATEGORY_LABELS) as Category[]).filter((c) =>
    garments.some((g) => g.category === c),
  )
  const colours = used(garments, 'colour')
  const swatches = new Map(
    garments.filter((g) => g.attributes.colour_hex).map((g) => [g.attributes.colour, g.attributes.colour_hex]),
  )
  const seasons = used(garments, 'season').sort(
    (a, b) => SEASON_ORDER.indexOf(a) - SEASON_ORDER.indexOf(b),
  )
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch })

  const row = (
    label: string,
    values: string[],
    current: string | null,
    pick: (v: string | null) => void,
    show: (v: string) => ReactNode = (v) => v,
  ) =>
    values.length > 0 && (
      <div className="filter-row" role="group" aria-label={label}>
        <span className="muted small filter-label">{label}</span>
        {values.map((v) => (
          <button
            key={v}
            className={current === v ? 'chip active' : 'chip'}
            aria-pressed={current === v}
            onClick={() => pick(current === v ? null : v)}
          >
            {show(v)}
          </button>
        ))}
      </div>
    )

  if (!garments.length) return null
  return (
    <div className="filters">
      <div className="filter-row">
        <input
          className="search"
          type="search"
          placeholder="Search names and tags"
          value={filters.text}
          onChange={(e) => set({ text: e.target.value })}
          aria-label="Search names and tags"
        />
        {isFiltering(filters) && (
          <button className="link small" onClick={() => onChange(NO_FILTERS)}>
            Clear filters
          </button>
        )}
      </div>
      {row('Type', categories, filters.category, (v) => set({ category: v as Category | null }), (v) =>
        CATEGORY_LABELS[v as Category],
      )}
      {row('Colour', colours, filters.colour, (v) => set({ colour: v }), (v) => (
        <>
          {swatches.get(v) && <span className="swatch small-swatch" style={{ background: swatches.get(v) }} />}
          {v}
        </>
      ))}
      {row('Season', seasons, filters.season, (v) => set({ season: v }))}
    </div>
  )
}
