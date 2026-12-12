import { useCallback, useEffect, useState } from 'react'
import { deleteGarment, listGarments, renameGarment, uploadGarment, type Garment } from './api'
import UploadZone from './components/UploadZone'
import ClosetGrid, { type PendingUpload } from './components/ClosetGrid'
import GarmentDialog from './components/GarmentDialog'

export default function App() {
  const [garments, setGarments] = useState<Garment[]>([])
  const [pending, setPending] = useState<PendingUpload[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Garment | null>(null)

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

  const handleRename = async (id: string, name: string) => {
    const updated = await renameGarment(id, name)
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
        <span className="count">
          {garments.length} {garments.length === 1 ? 'item' : 'items'}
        </span>
      </header>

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

      {selected && (
        <GarmentDialog
          garment={selected}
          onClose={() => setSelected(null)}
          onRename={handleRename}
          onDelete={handleDelete}
        />
      )}
    </div>
  )
}
