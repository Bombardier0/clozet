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

// --- Tags -------------------------------------------------------------------

export const TAG_GROUPS = ['colour', 'season', 'material', 'occasion', 'style', 'other'] as const
export type TagGroup = (typeof TAG_GROUPS)[number]
export type Tags = Partial<Record<TagGroup, string[]>>

export const TAG_GROUP_LABELS: Record<TagGroup, string> = {
  colour: 'Colour',
  season: 'Season',
  material: 'Material',
  occasion: 'Occasion',
  style: 'Style',
  other: 'Other',
}

export interface Garment {
  id: string
  name: string
  category: Category
  workflow: string
  attributes: { colour?: string; colour_hex?: string; category?: string }
  tags: Tags
  pipeline: StepRun[]
  width: number
  height: number
  created_at: string
  original_url: string
  cutout_url: string
}

// --- Accounts ---------------------------------------------------------------

const TOKEN_KEY = 'clozet.token'

export interface User {
  id: string
  username: string
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

/** Called when the API says the session has ended. */
let onSignedOut: () => void = () => {}
export function setSignedOutHandler(fn: () => void) {
  onSignedOut = fn
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken()
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const res = await fetch(path, { ...init, headers })
  if (res.status === 401 && token && !path.startsWith('/api/auth/')) {
    localStorage.removeItem(TOKEN_KEY)
    onSignedOut()
  }
  return res
}

export async function signIn(mode: 'login' | 'register', username: string, password: string): Promise<User> {
  const body = await check<{ token: string; user: User }>(
    await request(`/api/auth/${mode}`, json('POST', { username, password })),
  )
  localStorage.setItem(TOKEN_KEY, body.token)
  return body.user
}

export async function getMe(): Promise<User> {
  return check(await request('/api/auth/me'))
}

export async function signOut(): Promise<void> {
  await request('/api/auth/logout', { method: 'POST' }).catch(() => undefined)
  localStorage.removeItem(TOKEN_KEY)
}

async function check<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
      // Validation errors: [{ msg: "Value error, ..." }]
      else if (Array.isArray(body.detail) && body.detail[0]?.msg)
        detail = String(body.detail[0].msg).replace(/^Value error, /, '')
    } catch {
      /* body was not JSON */
    }
    throw new Error(detail || `Request failed (${res.status})`)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

export async function listGarments(): Promise<Garment[]> {
  return check(await request('/api/garments'))
}

export async function uploadGarment(file: File): Promise<Garment> {
  const form = new FormData()
  form.append('file', file)
  return check(await request('/api/garments', { method: 'POST', body: form }))
}

export type GarmentPatch = Partial<Pick<Garment, 'name' | 'category' | 'tags'>>

export async function updateGarment(id: string, patch: GarmentPatch): Promise<Garment> {
  return check(await request(`/api/garments/${id}`, json('PATCH', patch)))
}

export async function deleteGarment(id: string): Promise<void> {
  return check(await request(`/api/garments/${id}`, { method: 'DELETE' }))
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
  return check(await request('/api/models'))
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
  return check(await request('/api/outfits'))
}

export async function createOutfit(draft: OutfitDraft): Promise<Outfit> {
  return check(await request('/api/outfits', json('POST', draft)))
}

export async function updateOutfit(id: string, draft: Partial<OutfitDraft>): Promise<Outfit> {
  return check(await request(`/api/outfits/${id}`, json('PATCH', draft)))
}

export async function deleteOutfit(id: string): Promise<void> {
  return check(await request(`/api/outfits/${id}`, { method: 'DELETE' }))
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
  return check(await request('/api/renders', json('POST', req)))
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
  return check(await request('/api/turnarounds', json('POST', req)))
}

// --- Social -----------------------------------------------------------------

export interface Profile {
  id: string
  username: string
  followers: number
  following: number
  posts: number
  followed_by_me: boolean
  is_me: boolean
}

export interface Post {
  id: string
  author: User
  caption: string
  model_id: string
  image_url: string
  garments: { name: string; category: Category; tags: Tags; image_url: string }[]
  likes: number
  liked_by_me: boolean
  created_at: string
}

export type FeedScope = 'following' | 'everyone' | 'mine'

export async function getFeed(opts: { scope?: FeedScope; user?: string; before?: string } = {}): Promise<Post[]> {
  const q = new URLSearchParams()
  for (const [k, v] of Object.entries(opts)) if (v) q.set(k, v)
  return check(await request(`/api/feed?${q}`))
}

export async function shareOutfit(outfit_id: string, caption: string): Promise<Post> {
  return check(await request('/api/posts', json('POST', { outfit_id, caption })))
}

export async function deletePost(id: string): Promise<void> {
  return check(await request(`/api/posts/${id}`, { method: 'DELETE' }))
}

export async function setLiked(id: string, liked: boolean): Promise<Post> {
  return check(await request(`/api/posts/${id}/like`, { method: liked ? 'PUT' : 'DELETE' }))
}

export async function listPeople(q = ''): Promise<Profile[]> {
  return check(await request(`/api/users?q=${encodeURIComponent(q)}`))
}

export async function getProfile(username: string): Promise<Profile> {
  return check(await request(`/api/users/${encodeURIComponent(username)}`))
}

export async function setFollowing(username: string, follow: boolean): Promise<Profile> {
  return check(
    await request(`/api/users/${encodeURIComponent(username)}/follow`, { method: follow ? 'PUT' : 'DELETE' }),
  )
}
