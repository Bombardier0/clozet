import { useRef, useState, type DragEvent } from 'react'

interface Props {
  onFiles: (files: File[]) => void
}

export default function UploadZone({ onFiles }: Props) {
  const fileInput = useRef<HTMLInputElement>(null)
  const cameraInput = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const accept = (list: FileList | null) => {
    const files = Array.from(list ?? []).filter((f) => f.type.startsWith('image/'))
    if (files.length) onFiles(files)
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    accept(e.dataTransfer.files)
  }

  return (
    <section
      className={`upload ${dragging ? 'dragging' : ''}`}
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
    >
      <p className="upload-title">Add clothes to your closet</p>
      <p className="muted">
        Take a photo or pick some from your library (or drop them here). We cut out the background for
        you.
      </p>
      <div className="upload-actions">
        <button className="primary" onClick={() => fileInput.current?.click()}>
          Choose photos
        </button>
        <button className="secondary" onClick={() => cameraInput.current?.click()}>
          Take a photo
        </button>
      </div>
      <input
        ref={fileInput}
        type="file"
        accept="image/*"
        multiple
        hidden
        data-testid="file-input"
        onChange={(e) => {
          accept(e.target.files)
          e.target.value = ''
        }}
      />
      <input
        ref={cameraInput}
        type="file"
        accept="image/*"
        capture="environment"
        hidden
        onChange={(e) => {
          accept(e.target.files)
          e.target.value = ''
        }}
      />
    </section>
  )
}
