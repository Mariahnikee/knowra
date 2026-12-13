import { useId, useRef, useState, type DragEvent } from 'react'
import { useUploadDocument } from '../api/documents'
import { Button } from './Button'

const ACCEPTED = ['.pdf', '.docx', '.txt']
const MAX_BYTES = 20 * 1024 * 1024

interface Rejection {
  name: string
  reason: string
}

/** Problems worth catching before sending a file. The server checks everything again. */
function problemWith(file: File) {
  if (!ACCEPTED.some((ending) => file.name.toLowerCase().endsWith(ending))) {
    return 'Only PDF, DOCX and TXT files can be uploaded.'
  }
  if (file.size > MAX_BYTES) return 'Files can be up to 20 MB.'
  return null
}

export function UploadArea({ kbId }: { kbId: string }) {
  const upload = useUploadDocument(kbId)
  const input = useRef<HTMLInputElement>(null)
  const hintId = useId()
  const [dragging, setDragging] = useState(false)
  const [progress, setProgress] = useState<{ current: number; total: number } | null>(null)
  const [rejections, setRejections] = useState<Rejection[]>([])

  async function send(files: File[]) {
    if (files.length === 0 || progress) return
    const rejected: Rejection[] = []
    setRejections([])
    for (const [index, file] of files.entries()) {
      setProgress({ current: index + 1, total: files.length })
      let reason = problemWith(file)
      if (!reason) {
        try {
          await upload.mutateAsync(file)
        } catch (error) {
          reason = error instanceof Error ? error.message : 'The upload failed.'
        }
      }
      if (reason) rejected.push({ name: file.name, reason })
    }
    setRejections(rejected)
    setProgress(null)
  }

  function drop(event: DragEvent) {
    event.preventDefault()
    setDragging(false)
    void send([...event.dataTransfer.files])
  }

  return (
    <div>
      {/* Dropping files is an extra. The button does the same job for keyboards and touch. */}
      <div
        role="group"
        aria-label="Add documents"
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={drop}
        className={`flex flex-wrap items-center gap-x-5 gap-y-3 border-2 border-dashed px-5 py-6 sm:px-7 ${
          dragging ? 'border-link bg-link/8' : 'border-muted/40 bg-sheet'
        }`}
      >
        <Button
          onClick={() => input.current?.click()}
          disabled={progress !== null}
          aria-describedby={hintId}
        >
          {progress ? `Uploading ${progress.current} of ${progress.total}…` : 'Upload documents'}
        </Button>
        <p id={hintId} className="text-muted">
          Or drop files here. PDF, DOCX or TXT, up to 20 MB each. An outside AI service
          reads them, so don’t upload anything confidential.
        </p>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={ACCEPTED.join(',')}
          aria-label="Choose documents"
          onChange={(event) => {
            const files = [...(event.target.files ?? [])]
            // Lets the same file be chosen again after fixing a problem.
            event.target.value = ''
            void send(files)
          }}
        />
      </div>
      {rejections.length > 0 && (
        <div role="alert" className="mt-4 border-l-4 border-danger bg-danger/8 px-4 py-3">
          <p className="font-semibold text-danger">
            {rejections.length === 1 ? '1 file was not added' : `${rejections.length} files were not added`}
          </p>
          <ul className="mt-1 space-y-1">
            {rejections.map(({ name, reason }, index) => (
              <li key={index} className="wrap-anywhere">
                <strong>{name}:</strong> {reason}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
