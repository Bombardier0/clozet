/** Longest side, in pixels, of a photo we send to the API. */
export const MAX_UPLOAD_SIDE = 2048
/** Photos smaller than this (and within MAX_UPLOAD_SIDE) are sent as they are. */
const SEND_AS_IS_BYTES = 1.5 * 1024 * 1024

/**
 * Shrink a phone photo before it is uploaded. An iPhone photo is 3 to 25 MB
 * (and sometimes HEIC, which the API cannot read); the cut-out needs far
 * less. The browser decodes the photo, applies its EXIF rotation, and we send
 * a JPEG at most MAX_UPLOAD_SIDE pixels on its longest side. If the browser
 * cannot decode it, the original file goes up unchanged.
 */
export async function prepareUpload(file: File): Promise<File> {
  const isHeic = /image\/hei[cf]/i.test(file.type) || /\.hei[cf]$/i.test(file.name)
  if (!isHeic && file.size <= SEND_AS_IS_BYTES && file.type !== '') {
    const small = await fitsWithin(file, MAX_UPLOAD_SIDE)
    if (small !== false) return file
  }
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
    const scale = Math.min(1, MAX_UPLOAD_SIDE / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    const ctx = canvas.getContext('2d')
    if (!ctx) return file
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    bitmap.close()
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
    if (!blob) return file
    const name = file.name.replace(/\.[^.]+$/, '') + '.jpg'
    return new File([blob], name, { type: 'image/jpeg', lastModified: file.lastModified })
  } catch {
    return file
  }
}

/** True if the image is at most `side` px on both sides, null if unknown. */
async function fitsWithin(file: File, side: number): Promise<boolean | null> {
  try {
    const bitmap = await createImageBitmap(file)
    const ok = bitmap.width <= side && bitmap.height <= side
    bitmap.close()
    return ok
  } catch {
    return null
  }
}

/**
 * A unique key. crypto.randomUUID only exists on https and localhost, and an
 * iPhone opening the dev server at http://192.168.x.x:5173 is neither.
 */
export function uniqueKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function' && window.isSecureContext) {
    return crypto.randomUUID()
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
}
