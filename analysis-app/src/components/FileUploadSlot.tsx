import { AlertCircle, FileText, RefreshCw, Trash2, UploadCloud } from 'lucide-react'
import { useId, useRef, useState, type DragEvent } from 'react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'
import { formatFileSize } from '../utils/files'
import { Button } from './Button'
import { Spinner } from './Spinner'

export type UploadSlotState = 'empty' | 'uploading' | 'uploaded' | 'error'

interface FileUploadSlotProps {
  label: string
  required?: boolean
  helperText?: string
  state: UploadSlotState
  fileName?: string
  fileSize?: number
  error?: string
  accept?: string
  disabled?: boolean
  onSelect: (file: File) => void
  onRemove: () => void
}

export function FileUploadSlot({
  label,
  required = false,
  helperText,
  state,
  fileName,
  fileSize,
  error,
  accept,
  disabled = false,
  onSelect,
  onRemove,
}: FileUploadSlotProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const labelId = useId()
  const helperId = useId()
  const locked = disabled || state === 'uploading'

  function browse() {
    if (!locked) inputRef.current?.click()
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault()
    setDragging(false)
    if (locked) return
    const file = event.dataTransfer.files[0]
    if (file) onSelect(file)
  }

  function handleDragOver(event: DragEvent) {
    event.preventDefault()
    if (!locked) setDragging(true)
  }

  const hasFile = state === 'uploaded' || state === 'uploading'

  return (
    <div className="flex flex-col gap-1.5">
      <span id={labelId} className="text-sm font-medium text-text">
        {label}
        {required && (
          <span className="ms-1 text-danger" aria-label={strings.common.required}>
            *
          </span>
        )}
      </span>

      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        tabIndex={-1}
        aria-hidden
        onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) onSelect(file)
          // Reset so choosing the same file again still fires onChange.
          event.target.value = ''
        }}
      />

      <div
        onDragOver={handleDragOver}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={cn(
          'rounded-xl border-2 transition-colors',
          hasFile ? 'border-solid' : 'border-dashed',
          dragging
            ? 'border-primary bg-primary-soft'
            : state === 'error'
              ? 'border-danger bg-danger/5'
              : state === 'uploaded'
                ? 'border-border bg-surface'
                : 'border-border bg-surface hover:border-primary',
        )}
      >
        {hasFile ? (
          <div className="flex flex-wrap items-center gap-3 p-4">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary-soft text-primary">
              {state === 'uploading' ? <Spinner className="size-5" /> : <FileText aria-hidden className="size-5" />}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-text" dir="auto" title={fileName}>
                {fileName}
              </p>
              <p className="text-xs text-muted">
                {state === 'uploading' ? strings.upload.uploading : fileSize !== undefined && formatFileSize(fileSize)}
              </p>
            </div>
            {state === 'uploaded' && (
              <div className="flex gap-1">
                <Button
                  variant="ghost"
                  size="sm"
                  icon={<RefreshCw aria-hidden className="size-4" />}
                  onClick={browse}
                  disabled={disabled}
                >
                  {strings.upload.replace}
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-danger hover:bg-danger/10"
                  icon={<Trash2 aria-hidden className="size-4" />}
                  onClick={onRemove}
                  disabled={disabled}
                >
                  {strings.upload.remove}
                </Button>
              </div>
            )}
          </div>
        ) : (
          <button
            type="button"
            onClick={browse}
            disabled={locked}
            aria-labelledby={labelId}
            aria-describedby={helperId}
            className="flex w-full flex-col items-center gap-2 rounded-xl px-4 py-6 text-center focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50"
          >
            {state === 'error' ? (
              <AlertCircle aria-hidden className="size-7 text-danger" />
            ) : (
              <UploadCloud aria-hidden className="size-7 text-muted" />
            )}
            <span className="text-sm text-muted">
              {strings.upload.dropPrompt} <span className="font-medium text-primary">{strings.upload.browse}</span>
            </span>
          </button>
        )}
      </div>

      {state === 'error' && error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      {helperText && (
        <p id={helperId} className="text-xs text-muted">
          {helperText}
        </p>
      )}
    </div>
  )
}
