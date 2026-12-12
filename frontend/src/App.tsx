import { useCallback, useEffect, useRef, useState } from 'react'
import {
  deleteGarment,
  getMe,
  getToken,
  listGarments,
  setSignedOutHandler,
  signOut,
  updateGarment,
  uploadGarment,
  type Garment,
  type GarmentPatch,
  type User,
} from './api'
import AuthScreen from './components/AuthScreen'
import ClosetFilters from './components/ClosetFilters'
import { NO_FILTERS, isFiltering, matches, type Filters } from './filters'
import Feed from './components/Feed'
import People from './components/People'
import UploadZone from './components/UploadZone'
import ClosetGrid, { type PendingUpload } from './components/ClosetGrid'
import GarmentDialog from './components/GarmentDialog'
import GarmentPage from './components/GarmentPage'
import OutfitBuilder from './components/OutfitBuilder'
import { prepareUpload, uniqueKey } from './upload'

type Tab = 'closet' | 'outfits' | 'feed' | 'people'

const TABS: { id: Tab; label: string }[] = [
  { id: 'closet', label: 'Closet' },
  { id: 'outfits', label: 'Outfits' },
  { id: 'feed', label: 'Feed' },
  { id: 'people', label: 'People' },
]

/**
 * Where the URL hash points: a tab, #user/<name> for someone's posts, or
 * #garment/<id> for a garment's detail page (over the closet).
 */
function fromHash(): { tab: Tab; user: string | null; garment: string | null } {
  const hash = window.location.hash.slice(1)
  if (hash.startsWith('user/')) return { tab: 'feed', user: decodeURIComponent(hash.slice(5)), garment: null }
  if (hash.startsWith('garment/')) return { tab: 'closet', user: null, garment: hash.slice(8) }
  const tab = TABS.find((t) => t.id === hash)?.id ?? 'closet'
  return { tab, user: null, garment: null }
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(() => !!getToken())

  useEffect(() => {
    setSignedOutHandler(() => setUser(null))
    if (!getToken()) return
    getMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setChecking(false))
  }, [])

  if (checking) return <p className="muted center">Loading…</p>
  if (!user) return <AuthScreen onSignedIn={setUser} />
  return (
    <Closet
      key={user.id}
      user={user}
      onSignOut={async () => {
        await signOut()
        setUser(null)
      }}
    />
  )
}

function Closet({ user, onSignOut }: { user: User; onSignOut: () => void }) {
  const [garments, setGarments] = useState<Garment[]>([])
  const [pending, setPending] = useState<PendingUpload[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Garment | null>(null)
  const [filters, setFilters] = useState<Filters>(NO_FILTERS)
  const [tab, setTab] = useState<Tab>(() => fromHash().tab)
  const [viewing, setViewing] = useState<string | null>(() => fromHash().user)
  const [detailId, setDetailId] = useState<string | null>(() => fromHash().garment)
  // True once a detail page was opened from inside the app, so Back can pop it.
  const pushedDetail = useRef(false)

  useEffect(() => {
    const onHash = () => {
      const h = fromHash()
      setDetailId(h.garment)
      if (!h.garment) pushedDetail.current = false
      if (h.garment) setTab('closet')
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const openDetail = (g: Garment) => {
    if (detailId) {
      window.history.replaceState(null, '', `#garment/${g.id}`)
    } else {
      window.history.pushState(null, '', `#garment/${g.id}`)
      pushedDetail.current = true
    }
    setDetailId(g.id)
  }

  const closeDetail = useCallback(() => {
    if (pushedDetail.current) {
      window.history.back() // hashchange clears detailId
    } else {
      window.history.replaceState(null, '', '#')
      setDetailId(null)
    }
  }, [])

  const switchTab = (t: Tab) => {
    setTab(t)
    setViewing(null)
    setDetailId(null)
    pushedDetail.current = false
    window.history.replaceState(null, '', t === 'closet' ? '#' : `#${t}`)
  }

  const openUser = (username: string | null) => {
    setTab('feed')
    setViewing(username)
    window.history.replaceState(null, '', username ? `#user/${encodeURIComponent(username)}` : '#feed')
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
        key: uniqueKey(),
        name: file.name,
        previewUrl: URL.createObjectURL(file),
      }
      setPending((p) => [item, ...p])
      prepareUpload(file)
        .then(uploadGarment)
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
    if (detailId === id) closeDetail()
  }

  const detail = detailId ? garments.find((g) => g.id === detailId) : undefined

  return (
    <div className="app">
      <header className="header">
        <h1 className="logo">clozet</h1>
        <nav className="tabs" aria-label="Sections">
          {TABS.map((t) => (
            <button
              key={t.id}
              className={tab === t.id ? 'tab active' : 'tab'}
              aria-current={tab === t.id}
              onClick={() => switchTab(t.id)}
            >
              {t.label}
              {t.id === 'closet' && <span className="count">{garments.length}</span>}
            </button>
          ))}
        </nav>
        <div className="account">
          <button className="link" onClick={() => openUser(user.username)} title="Your posts">
            @{user.username}
          </button>
          <button className="link" onClick={onSignOut}>
            Sign out
          </button>
        </div>
      </header>

      {tab === 'outfits' ? (
        <OutfitBuilder garments={garments} onEditGarment={setSelected} />
      ) : tab === 'feed' ? (
        <Feed username={viewing} onOpenUser={openUser} />
      ) : tab === 'people' ? (
        <People onOpenUser={openUser} />
      ) : detail ? (
        <GarmentPage
          garment={detail}
          garments={garments}
          onBack={closeDetail}
          onOpen={openDetail}
          onEdit={setSelected}
        />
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
            <>
              <ClosetFilters garments={garments} filters={filters} onChange={setFilters} />
              <ClosetGrid
                garments={garments.filter((g) => matches(g, filters))}
                pending={pending}
                onSelect={openDetail}
                filtered={isFiltering(filters)}
              />
            </>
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
