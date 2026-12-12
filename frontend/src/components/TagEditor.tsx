import { useState, type FormEvent } from 'react'
import { TAG_GROUPS, TAG_GROUP_LABELS, type TagGroup, type Tags } from '../api'

interface Props {
  tags: Tags
  onChange: (update: Tags) => Promise<void>
}

/** Tags by group. Auto-tags come from the Describe step; every tag can be changed. */
export default function TagEditor({ tags, onChange }: Props) {
  const [adding, setAdding] = useState<TagGroup | null>(null)
  const [value, setValue] = useState('')
  const [error, setError] = useState<string | null>(null)

  const save = async (group: TagGroup, values: string[]) => {
    setError(null)
    try {
      await onChange({ [group]: values })
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const add = async (e: FormEvent) => {
    e.preventDefault()
    if (!adding) return
    const v = value.trim().toLowerCase()
    if (v) await save(adding, [...(tags[adding] ?? []), v])
    setValue('')
    setAdding(null)
  }

  return (
    <div className="tag-editor">
      {TAG_GROUPS.map((group) => {
        const values = tags[group] ?? []
        return (
          <div key={group} className="tag-row">
            <span className="muted small tag-group">{TAG_GROUP_LABELS[group]}</span>
            <span className="tag-values">
              {values.map((v) => (
                <span key={v} className="tag">
                  {v}
                  <button
                    onClick={() => save(group, values.filter((x) => x !== v))}
                    aria-label={`Remove ${v}`}
                    title="Remove"
                  >
                    ×
                  </button>
                </span>
              ))}
              {adding === group ? (
                <form onSubmit={add} className="tag-add">
                  <input
                    autoFocus
                    value={value}
                    onChange={(e) => setValue(e.target.value)}
                    onBlur={add}
                    onKeyDown={(e) => e.key === 'Escape' && (e.stopPropagation(), setAdding(null))}
                    maxLength={30}
                    aria-label={`New ${TAG_GROUP_LABELS[group].toLowerCase()} tag`}
                  />
                </form>
              ) : (
                <button
                  className="tag add"
                  onClick={() => {
                    setAdding(group)
                    setValue('')
                  }}
                  aria-label={`Add ${TAG_GROUP_LABELS[group].toLowerCase()} tag`}
                >
                  +
                </button>
              )}
            </span>
          </div>
        )
      })}
      {error && <p className="danger-text small">{error}</p>}
    </div>
  )
}
