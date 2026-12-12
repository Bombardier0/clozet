import type { Anchor, Category, Garment, ModelView } from './api'

/** Default stacking order, closest to the body first. Mirrors the backend. */
export const CATEGORY_LAYER: Record<Category, number> = {
  shoes: 0,
  bottom: 1,
  dress: 2,
  top: 3,
  outerwear: 4,
  accessory: 5,
}

export interface Placement {
  /** Percentages of the model image. */
  left: number
  top: number
  width: number
  height: number
  mirror: boolean
}

/**
 * Where a garment cut-out goes on a model view. Same maths as
 * `place_garment` in backend/app/pipeline/outfit.py, so the live preview and
 * the rendered image line up.
 */
export function placeGarment(
  garment: Pick<Garment, 'width' | 'height' | 'category'>,
  view: ModelView,
  aspectRatio: number,
): Placement {
  const anchor: Anchor = view.anchors[garment.category] ?? view.anchors.top
  const { scale_x, mirror } = view.transform
  // Work in pixels of a 1-unit-wide image so the aspect ratio is right.
  const W = 1
  const H = 1 / aspectRatio
  const boxW = anchor.w * W
  const boxH = anchor.h * H
  const scale = Math.min(boxW / scale_x / garment.width, boxH / garment.height)
  const w = garment.width * scale * scale_x
  const h = garment.height * scale
  const x = anchor.x * W + (boxW - w) / 2
  const y = anchor.y * H + (anchor.align === 'bottom' ? boxH - h : 0)
  return {
    left: (x / W) * 100,
    top: (y / H) * 100,
    width: (w / W) * 100,
    height: (h / H) * 100,
    mirror,
  }
}

/** Insert a garment where its category usually goes in the layer stack. */
export function insertByLayer(stack: Garment[], garment: Garment): Garment[] {
  const layer = CATEGORY_LAYER[garment.category]
  let i = stack.length
  while (i > 0 && CATEGORY_LAYER[stack[i - 1].category] > layer) i--
  return [...stack.slice(0, i), garment, ...stack.slice(i)]
}
