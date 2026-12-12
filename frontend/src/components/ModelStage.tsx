import type { Garment, ModelView, StockModel } from '../api'
import { placeGarment } from '../layout'

interface Props {
  model: StockModel
  view: ModelView
  /** From the innermost layer to the outermost. */
  layers: Garment[]
}

/**
 * Live 2D preview: the model image for one view with garment cut-outs layered
 * on top. Garments are placed from the view's anchors and transform, so any
 * view the API adds (for example in-between angles for a 3D turn) works here.
 */
export default function ModelStage({ model, view, layers }: Props) {
  return (
    <div className="stage" style={{ aspectRatio: model.aspect_ratio }}>
      <img className="stage-model" src={view.image_url} alt={`${model.name}, ${view.label}`} />
      {layers.map((g, i) => {
        const p = placeGarment(g, view, model.aspect_ratio)
        return (
          <img
            key={g.id}
            className="stage-garment"
            src={g.cutout_url}
            alt={g.name}
            style={{
              left: `${p.left}%`,
              top: `${p.top}%`,
              width: `${p.width}%`,
              height: `${p.height}%`,
              transform: p.mirror ? 'scaleX(-1)' : undefined,
              zIndex: i + 1,
            }}
          />
        )
      })}
    </div>
  )
}
