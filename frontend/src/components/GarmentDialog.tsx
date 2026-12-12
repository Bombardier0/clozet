import { useEffect, useState, type FormEvent } from 'react'
import type { Garment } from '../api'
import PipelineSteps from './PipelineSteps'

interface Props {
  garment: Garment
  onClose: () => void
  onRename: (id: string, name: string) => Promise<void>
  onDelete: (id: string) => Promise<void>
}

export default function GarmentDialog({ garment, onClose, onRename, onDelete }: Props) {
  const [name, setName] = useState(garment.name)
  const [showOriginal, setShowOriginal] = useState(false)
  const [busy, setBusy] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const save = async (e: FormEvent) => {
    e.preventDefault()
    if (name.trim() === garment.name) return
    setBusy(true)
    await onRename(garment.id, name.trim()).finally(() => setBusy(false))
  }

  return (
    <div className="backdrop" onClick={onClose}>
      <div
        className="dialog"
        role="dialog"
        aria-modal="true"
        aria-label={garment.name}
        onClick={(e) => e.stopPropagation()}
      >
        <button className="close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <div className="dialog-image">
          <img
            src={showOriginal ? garment.original_url : garment.cutout_url}
            alt={garment.name}
          />
        </div>
        <label className="toggle">
          <input
            type="checkbox"
            checked={showOriginal}
            onChange={(e) => setShowOriginal(e.target.checked)}
          />
          Show original photo
        </label>
        <form onSubmit={save} className="rename">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            aria-label="Garment name"
            maxLength={80}
          />
          <button className="secondary" disabled={busy || name.trim() === garment.name}>
            Save
          </button>
        </form>
        {garment.attributes.colour && (
          <p className="attributes">
            <span className="swatch" style={{ background: garment.attributes.colour_hex }} />
            {garment.attributes.colour}
          </p>
        )}
        <PipelineSteps runs={garment.pipeline} />
        <div className="dialog-footer">
          <span />
          {confirmDelete ? (
            <span>
              <button className="danger" onClick={() => onDelete(garment.id)}>
                Delete for good
              </button>
              <button className="link" onClick={() => setConfirmDelete(false)}>
                Cancel
              </button>
            </span>
          ) : (
            <button className="link danger-text" onClick={() => setConfirmDelete(true)}>
              Remove from closet
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
