import { useEffect, useRef, useState } from 'react'
import {
  CATEGORY_LABELS,
  getModelLibrary,
  renderOutfit,
  type Garment,
  type ModelLibrary,
  type ModelView,
  type StockModel,
} from '../api'
import ModelStage from './ModelStage'

/**
 * Mobile-first product page for one garment: a swipeable carousel with the
 * cut-out packshot first, then the chosen stock model wearing it from the
 * front, side and back. Model views show the live 2D layering at once and
 * swap to the rendered image from the outfit_preview workflow when it is ready.
 */

/** Model views shown after the packshot, in carousel order. */
const MODEL_VIEWS = ['front', 'left', 'back'] as const

const MODEL_KEY = 'clozet.detailModel'
const SAVED_KEY = 'clozet.saved'

function loadSaved(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(SAVED_KEY) ?? '[]') as string[])
  } catch {
    return new Set()
  }
}

// Renders survive switching between garments while the app stays open.
const renderCache = new Map<string, Promise<string>>()

function renderView(modelId: string, view: string, garmentId: string): Promise<string> {
  const key = `${modelId}/${view}/${garmentId}`
  let p = renderCache.get(key)
  if (!p) {
    p = renderOutfit({ model_id: modelId, view, garment_ids: [garmentId] }).then((r) => r.image_url)
    p.catch(() => renderCache.delete(key))
    renderCache.set(key, p)
  }
  return p
}

let libraryPromise: Promise<ModelLibrary> | null = null
function loadLibrary(): Promise<ModelLibrary> {
  libraryPromise ??= getModelLibrary().catch((e) => {
    libraryPromise = null
    throw e
  })
  return libraryPromise
}

interface Props {
  garment: Garment
  /** The rest of the closet, for the related strip. */
  garments: Garment[]
  onBack: () => void
  onOpen: (g: Garment) => void
  onEdit: (g: Garment) => void
}

type Slide = { kind: 'packshot'; label: string } | { kind: 'model'; label: string; view: ModelView }

export default function GarmentPage({ garment, garments, onBack, onOpen, onEdit }: Props) {
  const [library, setLibrary] = useState<ModelLibrary | null>(null)
  const [modelId, setModelId] = useState(() => localStorage.getItem(MODEL_KEY) ?? '')
  const [renders, setRenders] = useState<Record<string, string>>({})
  const [index, setIndex] = useState(0)
  const [savedIds, setSavedIds] = useState(loadSaved)
  const saved = savedIds.has(garment.id)
  const [toast, setToast] = useState<string | null>(null)
  const track = useRef<HTMLDivElement>(null)

  useEffect(() => {
    loadLibrary()
      .then(setLibrary)
      .catch(() => setLibrary({ categories: [], models: [] }))
  }, [])

  const model: StockModel | undefined = library?.models.find((m) => m.id === modelId) ?? library?.models[0]

  const slides: Slide[] = [{ kind: 'packshot', label: 'Garment' }]
  for (const id of MODEL_VIEWS) {
    const view = model?.views.find((v) => v.id === id)
    if (view) slides.push({ kind: 'model', label: view.label, view })
  }

  // New garment: back to the packshot, and pick up its saved state.
  useEffect(() => {
    track.current?.scrollTo({ left: 0 })
    window.scrollTo({ top: 0 })
  }, [garment.id])

  // Ask the workflow for each model view; the live preview stays until it lands.
  useEffect(() => {
    if (!model) return
    let live = true
    for (const id of MODEL_VIEWS) {
      if (!model.views.some((v) => v.id === id)) continue
      renderView(model.id, id, garment.id)
        .then((url) => live && setRenders((r) => ({ ...r, [`${model.id}/${id}/${garment.id}`]: url })))
        .catch(() => undefined)
    }
    return () => {
      live = false
    }
  }, [model, garment.id])

  useEffect(() => {
    // Escape closes the edit dialog first when it is open.
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !document.querySelector('.dialog') && onBack()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onBack])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 2000)
    return () => clearTimeout(t)
  }, [toast])

  const onScroll = () => {
    const el = track.current
    if (el) setIndex(Math.round(el.scrollLeft / el.clientWidth))
  }

  const goTo = (i: number) => {
    const el = track.current
    if (el) el.scrollTo({ left: i * el.clientWidth, behavior: 'smooth' })
  }

  const toggleSaved = () => {
    const all = loadSaved()
    if (all.has(garment.id)) all.delete(garment.id)
    else all.add(garment.id)
    localStorage.setItem(SAVED_KEY, JSON.stringify([...all]))
    setSavedIds(all)
  }

  const share = async () => {
    const url = window.location.href
    if (navigator.share) {
      await navigator.share({ title: garment.name, url }).catch(() => undefined)
      return
    }
    await navigator.clipboard
      ?.writeText(url)
      .then(() => setToast('Link copied'))
      .catch(() => setToast('Could not copy the link'))
  }

  const switchModel = () => {
    if (!library?.models.length || !model) return
    const i = library.models.findIndex((m) => m.id === model.id)
    const next = library.models[(i + 1) % library.models.length]
    setModelId(next.id)
    localStorage.setItem(MODEL_KEY, next.id)
  }

  const colour = garment.tags.colour?.[0] ?? garment.attributes.colour
  // Other pieces worn the same way: the closet's version of "other colours".
  const related = [garment, ...garments.filter((g) => g.id !== garment.id && g.category === garment.category)]
  const otherTags = Object.entries(garment.tags)
    .filter(([group]) => group !== 'colour')
    .flatMap(([, values]) => values ?? [])

  return (
    <main className="pdp" aria-label={garment.name}>
      <section className="pdp-hero" aria-roledescription="carousel" aria-label="Photos">
        <div className="pdp-track" ref={track} onScroll={onScroll}>
          {slides.map((s, i) => {
            const rendered = model && s.kind === 'model' ? renders[`${model.id}/${s.view.id}/${garment.id}`] : undefined
            return (
              <div
                key={s.kind === 'model' ? s.view.id : 'packshot'}
                className="pdp-slide"
                role="group"
                aria-roledescription="slide"
                aria-label={`${i + 1} of ${slides.length}: ${s.label}`}
              >
                {s.kind === 'packshot' ? (
                  <img className="pdp-packshot" src={garment.cutout_url} alt={garment.name} draggable={false} />
                ) : model && rendered ? (
                  <img
                    className="pdp-render"
                    src={rendered}
                    alt={`${model.name} wearing ${garment.name}, ${s.label.toLowerCase()}`}
                    draggable={false}
                  />
                ) : (
                  model && (
                    <div className="pdp-live">
                      <ModelStage model={model} view={s.view} layers={[garment]} />
                      <span className="pdp-rendering">
                        <span className="spinner" /> Rendering
                      </span>
                    </div>
                  )
                )}
              </div>
            )
          })}
        </div>

        <button className="pdp-icon pdp-back" onClick={onBack} aria-label="Back to closet">
          <BackIcon />
        </button>
        <button className="pdp-icon pdp-share" onClick={share} aria-label="Share">
          <ShareIcon />
        </button>

        <div className="pdp-dots" role="tablist" aria-label="Choose photo">
          {slides.map((s, i) => (
            <button
              key={i}
              role="tab"
              aria-selected={i === index}
              aria-label={s.label}
              className={i === index ? 'pdp-dot active' : 'pdp-dot'}
              onClick={() => goTo(i)}
            />
          ))}
        </div>

        {model && (library?.models.length ?? 0) > 1 && (
          <button className="pdp-model" onClick={switchModel} title="Show on another model">
            <img src={model.views[0]?.image_url} alt="" />
            On {model.name}
          </button>
        )}
      </section>

      <section className="pdp-body">
        <button className={saved ? 'pdp-save saved' : 'pdp-save'} onClick={toggleSaved} aria-pressed={saved}>
          <HeartIcon filled={saved} />
          <span>{saved ? 'Saved' : 'Save'}</span>
        </button>

        <div className="pdp-info">
          <h2 className="pdp-name">{garment.name}</h2>
          <p className="pdp-meta">
            {CATEGORY_LABELS[garment.category]}
            {otherTags.length > 0 && <> · {otherTags.join(', ')}</>}
          </p>
          <button className="link pdp-edit" onClick={() => onEdit(garment)}>
            Edit details
          </button>
        </div>

        <p className="pdp-label">
          <strong>Colour:</strong>
          {garment.attributes.colour_hex && (
            <span className="swatch" style={{ background: garment.attributes.colour_hex }} />
          )}
          {colour ?? 'Not set'}
        </p>
        <ul className="pdp-strip" aria-label={`Your ${CATEGORY_LABELS[garment.category].toLowerCase()}s`}>
          {related.map((g) => (
            <li key={g.id}>
              <button
                className={g.id === garment.id ? 'pdp-swatch current' : 'pdp-swatch'}
                aria-current={g.id === garment.id}
                onClick={() => g.id !== garment.id && onOpen(g)}
                title={g.name}
              >
                <img src={g.cutout_url} alt={g.name} loading="lazy" />
              </button>
            </li>
          ))}
        </ul>
        {related.length === 1 && (
          <p className="muted small pdp-hint">
            Add more {CATEGORY_LABELS[garment.category].toLowerCase()}s to see them here.
          </p>
        )}
      </section>

      {toast && (
        <div className="pdp-toast" role="status">
          {toast}
        </div>
      )}
    </main>
  )
}

function BackIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="24"
      height="24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M20 12H4M10 6l-6 6 6 6" />
    </svg>
  )
}

function ShareIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      width="24"
      height="24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M12 15V3M7 8l5-5 5 5M5 12v8h14v-8" />
    </svg>
  )
}

function HeartIcon({ filled }: { filled: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="28"
      height="28"
      fill={filled ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.3a4.3 4.3 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z" />
    </svg>
  )
}
