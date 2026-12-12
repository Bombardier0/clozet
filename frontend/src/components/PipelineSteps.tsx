import type { StepRun } from '../api'

/** The workflow steps a garment went through, with the model each one used. */
export default function PipelineSteps({ runs }: { runs: StepRun[] }) {
  if (!runs.length) return null
  return (
    <details className="pipeline">
      <summary>How it was made</summary>
      <ol>
        {runs.map((r) => (
          <li key={`${r.block}.${r.step}`} title={r.note}>
            <span className="pipeline-step">{r.step.replaceAll('_', ' ')}</span>
            <code>{r.model}</code>
            <span className={`badge ${r.status}`}>
              {r.status === 'ok' ? `${r.engine} · ${r.duration_ms} ms` : r.status}
            </span>
          </li>
        ))}
      </ol>
    </details>
  )
}
