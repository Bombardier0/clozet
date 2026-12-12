import { useCallback, useEffect, useRef, useState } from 'react'
import type { Turnaround } from '../api'

interface Props {
  turn: Turnaround
  aspectRatio: number
}

/** Pixels of horizontal drag per frame. */
const DRAG_PX_PER_FRAME = 10
/** Auto-spin speed, in frames per second. */
const SPIN_FPS = 12

/**
 * 360° turn of the dressed model from a sequence of frames. Drag sideways,
 * use the arrow keys or buttons, or press play to spin it. Works with any
 * number of frames, so the turnaround workflow decides how smooth it is.
 * Give it a `key` per turnaround so a new one starts from the front.
 */
export default function TurnViewer({ turn, aspectRatio }: Props) {
  const frames = turn.frames
  const n = frames.length
  const [index, setIndex] = useState(0)
  const [loaded, setLoaded] = useState(0)
  const [spinning, setSpinning] = useState(false)
  const drag = useRef<{ x: number; index: number } | null>(null)

  const go = (i: number) => setIndex(((i % n) + n) % n)
  const step = useCallback((delta: number) => setIndex((i) => (((i + delta) % n) + n) % n), [n])

  // Preload every frame so scrubbing does not flicker.
  useEffect(() => {
    let alive = true
    const images = frames.map((f) => {
      const img = new Image()
      img.onload = img.onerror = () => alive && setLoaded((c) => c + 1)
      img.src = f.image_url
      return img
    })
    return () => {
      alive = false
      images.forEach((img) => (img.onload = img.onerror = null))
    }
  }, [frames])

  useEffect(() => {
    if (!spinning) return
    const t = window.setInterval(() => step(1), 1000 / SPIN_FPS)
    return () => window.clearInterval(t)
  }, [spinning, step])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLElement && e.target.closest('input, select, textarea')) return
      const d = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0
      if (d) {
        setSpinning(false)
        step(d)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [step])

  const ready = loaded >= n

  return (
    <div className="turn-viewer">
      <div
        className="stage turn-stage"
        style={{ aspectRatio }}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          drag.current = { x: e.clientX, index }
          setSpinning(false)
        }}
        onPointerMove={(e) => {
          if (!drag.current) return
          go(drag.current.index + Math.round((e.clientX - drag.current.x) / DRAG_PX_PER_FRAME))
        }}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
      >
        <img
          className="stage-model"
          src={frames[index].image_url}
          alt={`Outfit turned ${frames[index].angle}°`}
          draggable={false}
        />
        <span className="stage-badge">
          {ready ? `360° · ${frames[index].angle}°` : `Loading ${loaded}/${n}`}
        </span>
      </div>
      <button className="turn left" onClick={() => step(-1)} aria-label="Turn left">
        ‹
      </button>
      <button className="turn right" onClick={() => step(1)} aria-label="Turn right">
        ›
      </button>
      <div className="turn-controls">
        <button className="secondary small" onClick={() => setSpinning((s) => !s)} disabled={!ready}>
          {spinning ? 'Pause' : 'Spin'}
        </button>
        <input
          type="range"
          min={0}
          max={n - 1}
          value={index}
          onChange={(e) => {
            setSpinning(false)
            go(Number(e.target.value))
          }}
          aria-label="Turn angle"
        />
      </div>
    </div>
  )
}
