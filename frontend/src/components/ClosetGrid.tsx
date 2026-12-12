import type { Garment } from '../api'

export interface PendingUpload {
  key: string
  name: string
  previewUrl: string
}

interface Props {
  garments: Garment[]
  pending: PendingUpload[]
  onSelect: (g: Garment) => void
  /** True when filters hide some garments. */
  filtered?: boolean
}

export default function ClosetGrid({ garments, pending, onSelect, filtered = false }: Props) {
  if (!garments.length && !pending.length && filtered) {
    return <p className="muted center">Nothing in your closet matches these filters.</p>
  }
  if (!garments.length && !pending.length) {
    return <p className="muted center">Your closet is empty. Add a photo of a garment to start.</p>
  }

  return (
    <ul className="grid">
      {pending.map((p) => (
        <li key={p.key} className="tile pending" aria-busy="true">
          <img src={p.previewUrl} alt="" />
          <div className="tile-overlay">
            <span className="spinner" />
            Removing background…
          </div>
        </li>
      ))}
      {garments.map((g) => (
        <li key={g.id} className="tile">
          <button className="tile-button" onClick={() => onSelect(g)} title={g.name}>
            <img src={g.cutout_url} alt={g.name} loading="lazy" />
            <span className="tile-name">{g.name}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
