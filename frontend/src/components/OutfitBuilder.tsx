import { useEffect, useMemo, useRef, useState } from 'react'
import {
  CATEGORY_LABELS,
  createOutfit,
  deleteOutfit,
  getModelLibrary,
  listOutfits,
  renderOutfit,
  shareOutfit,
  turnOutfit,
  updateOutfit,
  type Category,
  type Garment,
  type ModelLibrary,
  type Outfit,
  type Render,
  type Turnaround,
} from '../api'
import { insertByLayer } from '../layout'
import ModelStage from './ModelStage'
import PipelineSteps from './PipelineSteps'
import TurnViewer from './TurnViewer'

interface Props {
  garments: Garment[]
  onEditGarment: (g: Garment) => void
}

type Filter = Category | 'all'

/** Horizontal distance that counts as a swipe on the preview. */
const SWIPE_PX = 40

export default function OutfitBuilder({ garments, onEditGarment }: Props) {
  const [library, setLibrary] = useState<ModelLibrary | null>(null)
  const [modelId, setModelId] = useState<string>('')
  const [viewIndex, setViewIndex] = useState(0)
  const [layerIds, setLayerIds] = useState<string[]>([])
  const [filter, setFilter] = useState<Filter>('all')
  const [outfits, setOutfits] = useState<Outfit[]>([])
  const [current, setCurrent] = useState<Outfit | null>(null)
  const [name, setName] = useState('')
  const [saving, setSaving] = useState(false)
  const [render, setRender] = useState<Render | null>(null)
  const [rendering, setRendering] = useState(false)
  const [turnaround, setTurnaround] = useState<Turnaround | null>(null)
  const [turning, setTurning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [caption, setCaption] = useState('')
  const [sharing, setSharing] = useState(false)
  const [shared, setShared] = useState(false)

  useEffect(() => {
    getModelLibrary()
      .then((lib) => {
        setLibrary(lib)
        setModelId((id) => id || lib.models[0]?.id || '')
      })
      .catch((e: Error) => setError(`Could not load the models: ${e.message}`))
    listOutfits()
      .then(setOutfits)
      .catch((e: Error) => setError(`Could not load your outfits: ${e.message}`))
  }, [])

  const byId = useMemo(() => new Map(garments.map((g) => [g.id, g])), [garments])
  // Garments can be deleted from the closet while an outfit is open.
  const layers = layerIds.map((id) => byId.get(id)).filter((g): g is Garment => !!g)
  const model = library?.models.find((m) => m.id === modelId)
  const views = model?.views ?? []
  const view = views[viewIndex % Math.max(views.length, 1)]

  const viewCount = Math.max(views.length, 1)
  const turn = (step: number) => setViewIndex((i) => (i + step + viewCount) % viewCount)

  // Swipe across the live preview to turn the model (phones have no arrow keys).
  const swipe = useRef<{ x: number; y: number } | null>(null)

  // The 360° turn stays on screen only while it matches the outfit being built.
  const layerKey = layers.map((g) => g.id).join(',')
  const currentTurn =
    turnaround && turnaround.model_id === modelId && turnaround.garment_ids.join(',') === layerKey
      ? turnaround
      : null
  const turnIsCurrent = currentTurn !== null

  useEffect(() => {
    if (turnIsCurrent) return // the turn viewer handles the arrow keys
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && e.target.closest('input, select, textarea')) return
      const step = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0
      if (step) setViewIndex((i) => (i + step + viewCount) % viewCount)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [viewCount, turnIsCurrent])

  const toggle = (g: Garment) => {
    setRender(null)
    setLayerIds((ids) =>
      ids.includes(g.id) ? ids.filter((id) => id !== g.id) : insertByLayer(layers, g).map((x) => x.id),
    )
  }

  const move = (index: number, delta: number) => {
    setRender(null)
    setLayerIds((ids) => {
      const next = [...ids]
      const j = index + delta
      if (j < 0 || j >= next.length) return ids
      ;[next[index], next[j]] = [next[j], next[index]]
      return next
    })
  }

  const open = (o: Outfit) => {
    setCurrent(o)
    setShared(false)
    setName(o.name)
    setModelId(o.model_id)
    setLayerIds(o.garment_ids)
    setRender(null)
  }

  const startNew = () => {
    setCurrent(null)
    setShared(false)
    setName('')
    setLayerIds([])
    setRender(null)
  }

  const save = async (asNew: boolean): Promise<Outfit | null> => {
    setSaving(true)
    setError(null)
    setShared(false)
    const draft = { name: name.trim(), model_id: modelId, garment_ids: layers.map((g) => g.id) }
    try {
      const saved =
        current && !asNew ? await updateOutfit(current.id, draft) : await createOutfit(draft)
      setCurrent(saved)
      setName(saved.name)
      setOutfits((os) => [saved, ...os.filter((o) => o.id !== saved.id)])
      return saved
    } catch (e) {
      setError(`Could not save the outfit: ${(e as Error).message}`)
      return null
    } finally {
      setSaving(false)
    }
  }

  /** Save the outfit as it is now, then post it to the feed. */
  const share = async () => {
    const saved = await save(false)
    if (!saved) return
    setSharing(true)
    try {
      await shareOutfit(saved.id, caption)
      setCaption('')
      setShared(true)
    } catch (e) {
      setError(`Could not share the outfit: ${(e as Error).message}`)
    } finally {
      setSharing(false)
    }
  }

  const remove = async (o: Outfit) => {
    try {
      await deleteOutfit(o.id)
      setOutfits((os) => os.filter((x) => x.id !== o.id))
      if (current?.id === o.id) startNew()
    } catch (e) {
      setError(`Could not delete the outfit: ${(e as Error).message}`)
    }
  }

  const runRender = async () => {
    if (!model || !view) return
    setRendering(true)
    setError(null)
    try {
      setRender(
        await renderOutfit({ model_id: model.id, view: view.id, garment_ids: layers.map((g) => g.id) }),
      )
    } catch (e) {
      setError(`Rendering failed: ${(e as Error).message}`)
    } finally {
      setRendering(false)
    }
  }

  const runTurnaround = async () => {
    if (!model) return
    setTurning(true)
    setError(null)
    try {
      setTurnaround(await turnOutfit({ model_id: model.id, garment_ids: layers.map((g) => g.id) }))
    } catch (e) {
      setError(`The 360° turn failed: ${(e as Error).message}`)
    } finally {
      setTurning(false)
    }
  }

  if (!library || !model || !view) {
    return error ? (
      <div className="error" role="alert">
        {error}
      </div>
    ) : (
      <p className="muted center">Loading models…</p>
    )
  }

  const shown = filter === 'all' ? garments : garments.filter((g) => g.category === filter)
  const usedCategories = new Set(garments.map((g) => g.category))
  const renderIsCurrent = render && render.view === view.id && render.model_id === model.id

  return (
    <main className="builder">
      <section className="builder-stage" aria-label="Model preview">
        <div className="model-picker" role="radiogroup" aria-label="Model">
          {library.models.map((m) => (
            <button
              key={m.id}
              role="radio"
              aria-checked={m.id === model.id}
              className={m.id === model.id ? 'model-chip active' : 'model-chip'}
              onClick={() => {
                setModelId(m.id)
                setRender(null)
              }}
              title={m.description}
            >
              <img src={m.views[0].image_url} alt="" />
              <span>{m.name}</span>
            </button>
          ))}
        </div>

        <div
          className={turnIsCurrent ? 'stage-wrap' : 'stage-wrap swipeable'}
          onPointerDown={(e) => {
            if (turnIsCurrent || (e.target as HTMLElement).closest('button')) return
            swipe.current = { x: e.clientX, y: e.clientY }
          }}
          onPointerUp={(e) => {
            const start = swipe.current
            swipe.current = null
            if (!start) return
            const dx = e.clientX - start.x
            if (Math.abs(dx) >= SWIPE_PX && Math.abs(dx) > Math.abs(e.clientY - start.y)) turn(dx < 0 ? 1 : -1)
          }}
          onPointerCancel={() => (swipe.current = null)}
        >
          {currentTurn ? (
            <TurnViewer key={currentTurn.frames[0]?.image_url} turn={currentTurn} aspectRatio={model.aspect_ratio} />
          ) : renderIsCurrent ? (
            <div className="stage" style={{ aspectRatio: model.aspect_ratio }}>
              <img className="stage-model" src={render.image_url} alt="Rendered outfit" />
              <span className="stage-badge">Rendered</span>
            </div>
          ) : (
            <ModelStage model={model} view={view} layers={layers} />
          )}
          {!turnIsCurrent && (
            <>
              <button className="turn left" onClick={() => turn(-1)} aria-label="Turn left">
                ‹
              </button>
              <button className="turn right" onClick={() => turn(1)} aria-label="Turn right">
                ›
              </button>
            </>
          )}
        </div>

        {!turnIsCurrent && (
          <div className="views" role="tablist" aria-label="View">
            {views.map((v, i) => (
              <button
                key={v.id}
                role="tab"
                aria-selected={v.id === view.id}
                className={v.id === view.id ? 'view-tab active' : 'view-tab'}
                onClick={() => setViewIndex(i)}
              >
                {v.label}
              </button>
            ))}
          </div>
        )}

        <div className="render-row">
          {!turnIsCurrent && (
            <button className="secondary" onClick={runRender} disabled={rendering || turning}>
              {rendering ? 'Rendering…' : `Render ${view.label.toLowerCase()} view`}
            </button>
          )}
          {!turnIsCurrent && (
            <button className="secondary" onClick={runTurnaround} disabled={rendering || turning}>
              {turning ? 'Turning…' : '360° turn'}
            </button>
          )}
          {(renderIsCurrent || turnIsCurrent) && (
            <button
              className="link"
              onClick={() => {
                setRender(null)
                setTurnaround(null)
              }}
            >
              Back to live preview
            </button>
          )}
        </div>
        {currentTurn ? (
          <PipelineSteps runs={currentTurn.pipeline} open />
        ) : (
          renderIsCurrent && <PipelineSteps runs={render.pipeline} open />
        )}
      </section>

      <section className="builder-side">
        {error && (
          <div className="error" role="alert">
            {error}
            <button className="link" onClick={() => setError(null)}>
              Dismiss
            </button>
          </div>
        )}

        <div className="panel">
          <div className="panel-head">
            <h2>{current ? 'Edit outfit' : 'New outfit'}</h2>
            {current && (
              <button className="link" onClick={startNew}>
                Start a new one
              </button>
            )}
          </div>
          <div className="rename">
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Outfit name"
              aria-label="Outfit name"
              maxLength={80}
            />
            <button className="primary" onClick={() => save(false)} disabled={saving}>
              {current ? 'Save' : 'Save outfit'}
            </button>
          </div>
          {current && (
            <button className="link small" onClick={() => save(true)} disabled={saving}>
              Save as a copy
            </button>
          )}

          {layers.length > 0 && (
            <div className="share">
              <h3>Share</h3>
              <div className="rename">
                <input
                  value={caption}
                  onChange={(e) => setCaption(e.target.value)}
                  placeholder="Say something (optional)"
                  aria-label="Caption"
                  maxLength={280}
                />
                <button className="secondary" onClick={share} disabled={saving || sharing}>
                  {sharing ? 'Sharing…' : 'Share to feed'}
                </button>
              </div>
              {shared && <p className="muted small">Shared. It is in your feed now.</p>}
            </div>
          )}

          <h3>Wearing</h3>
          {layers.length ? (
            <ol className="layers">
              {[...layers].reverse().map((g) => {
                const i = layers.indexOf(g)
                return (
                  <li key={g.id}>
                    <img src={g.cutout_url} alt="" />
                    <span className="layer-name">
                      {g.name}
                      <span className="muted small">{CATEGORY_LABELS[g.category]}</span>
                    </span>
                    <span className="layer-actions">
                      <button
                        onClick={() => move(i, 1)}
                        disabled={i === layers.length - 1}
                        aria-label={`Bring ${g.name} forward`}
                        title="Bring forward"
                      >
                        ↑
                      </button>
                      <button
                        onClick={() => move(i, -1)}
                        disabled={i === 0}
                        aria-label={`Send ${g.name} back`}
                        title="Send back"
                      >
                        ↓
                      </button>
                      <button onClick={() => toggle(g)} aria-label={`Take off ${g.name}`} title="Take off">
                        ×
                      </button>
                    </span>
                  </li>
                )
              })}
            </ol>
          ) : (
            <p className="muted small">Pick garments from your closet below.</p>
          )}
        </div>

        <div className="panel">
          <h3>Closet</h3>
          <div className="chips">
            <button className={filter === 'all' ? 'chip active' : 'chip'} onClick={() => setFilter('all')}>
              All
            </button>
            {(Object.keys(CATEGORY_LABELS) as Category[])
              .filter((c) => usedCategories.has(c))
              .map((c) => (
                <button
                  key={c}
                  className={filter === c ? 'chip active' : 'chip'}
                  onClick={() => setFilter(c)}
                >
                  {CATEGORY_LABELS[c]}
                </button>
              ))}
          </div>
          {garments.length ? (
            <ul className="mini-grid">
              {shown.map((g) => {
                const worn = layerIds.includes(g.id)
                return (
                  <li key={g.id} className={worn ? 'mini worn' : 'mini'}>
                    <button
                      onClick={() => toggle(g)}
                      aria-pressed={worn}
                      title={worn ? `Take off ${g.name}` : `Put on ${g.name}`}
                    >
                      <img src={g.cutout_url} alt={g.name} loading="lazy" />
                    </button>
                    <button className="mini-edit" onClick={() => onEditGarment(g)} title="Edit garment">
                      {CATEGORY_LABELS[g.category]}
                    </button>
                  </li>
                )
              })}
            </ul>
          ) : (
            <p className="muted small">Your closet is empty. Add garments in the Closet tab.</p>
          )}
        </div>

        <div className="panel">
          <h3>Saved outfits</h3>
          {outfits.length ? (
            <ul className="outfits">
              {outfits.map((o) => (
                <li key={o.id} className={current?.id === o.id ? 'active' : undefined}>
                  <button className="outfit-open" onClick={() => open(o)}>
                    <span className="outfit-thumbs">
                      {o.garment_ids
                        .map((id) => byId.get(id))
                        .filter((g): g is Garment => !!g)
                        .slice(-4)
                        .map((g) => (
                          <img key={g.id} src={g.cutout_url} alt="" />
                        ))}
                    </span>
                    <span>
                      {o.name}
                      <span className="muted small">
                        {' '}
                        on {library.models.find((m) => m.id === o.model_id)?.name ?? o.model_id}
                      </span>
                    </span>
                  </button>
                  <button className="link danger-text" onClick={() => remove(o)} aria-label={`Delete ${o.name}`}>
                    Delete
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted small">No saved outfits yet.</p>
          )}
        </div>
      </section>
    </main>
  )
}
