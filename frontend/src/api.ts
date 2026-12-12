export interface StepRun {
  block: string
  step: string
  kind: string
  model: string
  engine: string
  status: 'ok' | 'mocked' | 'failed'
  duration_ms: number
  note: string
}

export type Category = 'top' | 'bottom' | 'dress' | 'outerwear' | 'shoes' | 'accessory'

export const CATEGORY_LABELS: Record<Category, string> = {
  top: 'Top',
  bottom: 'Bottom',
  dress: 'Dress',
  outerwear: 'Outerwear',
  shoes: 'Shoes',
  accessory: 'Accessory',
}

export interface Garment {
  id: string
  name: string
  category: Category
  workflow: string
  attributes: { colour?: string; colour_hex?: string; category?: string }
  pipeline: StepRun[]
  width: number
  height: number
  created_at: string
  original_url: string
  cutout_url: string
}

async function check<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* body was not JSON */
    }
    throw new Error(detail || `Request failed (${res.status})`)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

export async function listGarments(): Promise<Garment[]> {
  return check(await fetch('/api/garments'))
}

export async function uploadGarment(file: File): Promise<Garment> {
  const form = new FormData()
  form.append('file', file)
  return check(await fetch('/api/garments', { method: 'POST', body: form }))
}

export type GarmentPatch = Partial<Pick<Garment, 'name' | 'category'>>

export async function updateGarment(id: string, patch: GarmentPatch): Promise<Garment> {
  return check(await fetch(`/api/garments/${id}`, json('PATCH', patch)))
}

export async function deleteGarment(id: string): Promise<void> {
  return check(await fetch(`/api/garments/${id}`, { method: 'DELETE' }))
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

// --- Stock models -----------------------------------------------------------

/** A box in 0..1 image coordinates where garments of one category sit. */
export interface Anchor {
  x: number
  y: number
  w: number
  h: number
  align: 'top' | 'bottom'
}

export interface ModelView {
  id: string
  label: string
  /** Turn angle in degrees: 0 faces the camera, 180 is the back. */
  angle: number
  image_url: string
  /** How a front-facing garment cut-out is squeezed and mirrored at this angle. */
  transform: { scale_x: number; mirror: boolean }
  anchors: Record<Category, Anchor>
}

export interface StockModel {
  id: string
  name: string
  description: string
  tags: string[]
  aspect_ratio: number
  views: ModelView[]
}

export interface ModelLibrary {
  categories: { id: Category; layer: number }[]
  models: StockModel[]
}

export async function getModelLibrary(): Promise<ModelLibrary> {
  return check(await fetch('/api/models'))
}

// --- Outfits ----------------------------------------------------------------

export interface Outfit {
  id: string
  name: string
  model_id: string
  /** From the innermost layer to the outermost. */
  garment_ids: string[]
  created_at: string
  updated_at: string
}

export type OutfitDraft = Pick<Outfit, 'name' | 'model_id' | 'garment_ids'>

export async function listOutfits(): Promise<Outfit[]> {
  return check(await fetch('/api/outfits'))
}

export async function createOutfit(draft: OutfitDraft): Promise<Outfit> {
  return check(await fetch('/api/outfits', json('POST', draft)))
}

export async function updateOutfit(id: string, draft: Partial<OutfitDraft>): Promise<Outfit> {
  return check(await fetch(`/api/outfits/${id}`, json('PATCH', draft)))
}

export async function deleteOutfit(id: string): Promise<void> {
  return check(await fetch(`/api/outfits/${id}`, { method: 'DELETE' }))
}

// --- Renders ----------------------------------------------------------------

export interface Render {
  image_url: string
  workflow: string
  model_id: string
  view: string
  garment_ids: string[]
  pipeline: StepRun[]
}

export async function renderOutfit(req: {
  model_id: string
  view: string
  garment_ids: string[]
}): Promise<Render> {
  return check(await fetch('/api/renders', json('POST', req)))
}

// --- 360° turn --------------------------------------------------------------

export interface Turnaround {
  workflow: string
  model_id: string
  garment_ids: string[]
  /** Evenly spaced angles for a full turn, starting at the front (0°). */
  frames: { angle: number; image_url: string }[]
  pipeline: StepRun[]
}

export async function turnOutfit(req: { model_id: string; garment_ids: string[] }): Promise<Turnaround> {
  return check(await fetch('/api/turnarounds', json('POST', req)))
}
