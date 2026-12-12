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

export interface Garment {
  id: string
  name: string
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

export async function renameGarment(id: string, name: string): Promise<Garment> {
  return check(
    await fetch(`/api/garments/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    }),
  )
}

export async function deleteGarment(id: string): Promise<void> {
  return check(await fetch(`/api/garments/${id}`, { method: 'DELETE' }))
}
