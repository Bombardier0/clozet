import { useCallback, useEffect, useState } from 'react'
import {
  deleteGarment,
  listGarments,
  updateGarment,
  uploadGarment,
  type Garment,
  type GarmentPatch,
} from './api'
import UploadZone from './components/UploadZone'
import ClosetGrid, { type PendingUpload } from './components/ClosetGrid'
import GarmentDialog from './components/GarmentDialog'
import OutfitBuilder from './components/OutfitBuilder'

type Tab = 'closet' | 'outfits'

export default function App() {
  const [garments, setGarments] = useState<Garment[]>([])
  const [pending, setPending] = useState<PendingUpload[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Garment | null>(null)
  const [tab, setTab] = useState<Tab>(() =>
    window.location.hash === '#outfits' ? 'outfits' : 'closet',
  )

  const switchTab = (t: Tab) => {
    setTab(t)
    window.history.replaceState(null, '', t === 'closet' ? '#' : `#${t}`)
  }

  useEffect(() => {
    listGarments()
      .then(setGarments)
      .catch((e: Error) => setError(`Could not load your closet: ${e.message}`))
      .finally(() => setLoading(false))
  }, [])

  const handleFiles = useCallback((files: File[]) => {
    setError(null)
    for (const file of files) {
      const item: PendingUpload = {
        key: crypto.randomUUID(),
        name: file.name,
        previewUrl: URL.createObjectURL(file),
      }
      setPending((p) => [item, ...p])
      uploadGarment(file)
        .then((g) => setGarments((gs) => [g, ...gs]))
        .catch((e: Error) => setError(`${file.name}: ${e.message}`))
        .finally(() => {
          URL.revokeObjectURL(item.previewUrl)
          setPending((p) => p.filter((x) => x.key !== item.key))
        })
    }
  }, [])

  const handleUpdate = async (id: string, patch: GarmentPatch) => {
    const updated = await updateGarment(id, patch)
    setGarments((gs) => gs.map((g) => (g.id === id ? updated : g)))
    setSelected(updated)
  }

  const handleDelete = async (id: string) => {
    await deleteGarment(id)
    setGarments((gs) => gs.filter((g) => g.id !== id))
    setSelected(null)
  }

  return (
    <div className="app">
      <header className="header">
        <h1 className="logo">clozet</h1>
        <nav className="tabs" aria-label="Sections">
          <button
            className={tab === 'closet' ? 'tab active' : 'tab'}
            aria-current={tab === 'closet'}
            onClick={() => switchTab('closet')}
          >
            Closet <span className="count">{garments.length}</span>
          </button>
          <button
            className={tab === 'outfits' ? 'tab active' : 'tab'}
            aria-current={tab === 'outfits'}
            onClick={() => switchTab('outfits')}
          >
            Outfits
          </button>
        </nav>
      </header>

      {tab === 'outfits' ? (
        <OutfitBuilder garments={garments} onEditGarment={setSelected} />
      ) : (
      <main>
        <UploadZone onFiles={handleFiles} />
        {error && (
          <div className="error" role="alert">
            {error}
            <button className="link" onClick={() => setError(null)}>
              Dismiss
            </button>
          </div>
        )}
        {loading ? (
          <p className="muted center">Loading your closet…</p>
        ) : (
          <ClosetGrid garments={garments} pending={pending} onSelect={setSelected} />
        )}
      </main>
      )}

      {selected && (
        <GarmentDialog
          garment={selected}
          onClose={() => setSelected(null)}
          onUpdate={handleUpdate}
          onDelete={handleDelete}
        />
      )}
    </div>
  )
}
