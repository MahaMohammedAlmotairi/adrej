import { AlertCircle, FileText, Plus, Trash2, UploadCloud } from 'lucide-react'
import { useId, useRef, useState, type DragEvent } from 'react'
import { strings } from '../config/strings'
import { cn } from '../utils/cn'
import { formatFileSize } from '../utils/files'
import { Button } from './Button'
import { Spinner } from './Spinner'

export type UploadSlotState = 'empty' | 'uploading' | 'uploaded' | 'error'

/** One accepted file shown in a slot. `key` must be unique within the slot. */
export interface SlotFile {
  key: string
  name: string
  size: number
}

interface FileUploadSlotProps {
  label: string
  /** Keeps the label for screen readers only, when the parent already shows the name. */
  hideLabel?: boolean
  required?: boolean
  helperText?: string
  state: UploadSlotState
  files: SlotFile[]
  /** Messages for files rejected in the last selection, one per file. */
  errors?: string[]
  accept?: string
  disabled?: boolean
  /** Every file picked or dropped in one go; the parent validates each one. */
  onSelect: (files: File[]) => void
  onRemove: (key: string) => void
}

export function FileUploadSlot({
  label,
  hideLabel = false,
  required = false,
  helperText,
  state,
  files,
  errors = [],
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
    const dropped = Array.from(event.dataTransfer.files)
    if (dropped.length > 0) onSelect(dropped)
  }

  function handleDragOver(event: DragEvent) {
    event.preventDefault()
    if (!locked) setDragging(true)
  }

  const hasFiles = files.length > 0

  return (
    <div className="flex flex-col gap-1.5">
      <span id={labelId} className={cn('text-sm font-medium text-text', hideLabel && 'sr-only')}>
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
        multiple
        className="hidden"
        tabIndex={-1}
        aria-hidden
        onChange={(event) => {
          const picked = Array.from(event.target.files ?? [])
          if (picked.length > 0) onSelect(picked)
          // Reset so choosing the same files again still fires onChange.
          event.target.value = ''
        }}
      />

      <div
        onDragOver={handleDragOver}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={cn(
          'rounded-xl border-2 transition-colors',
          hasFiles ? 'border-solid' : 'border-dashed',
          dragging
            ? 'border-primary bg-primary-soft'
            : state === 'error'
              ? 'border-danger bg-danger/5'
              : state === 'uploaded'
                ? 'border-border bg-surface'
                : 'border-border bg-surface hover:border-primary',
        )}
      >
        {hasFiles ? (
          <div className="flex flex-col p-2">
            <ul className="flex flex-col">
              {files.map((file) => (
                <li key={file.key} className="flex flex-wrap items-center gap-3 rounded-lg p-2">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary-soft text-primary">
                    {state === 'uploading' ? (
                      <Spinner className="size-5" />
                    ) : (
                      <FileText aria-hidden className="size-5" />
                    )}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-text" dir="auto" title={file.name}>
                      {file.name}
                    </p>
                    <p className="text-xs text-muted">
                      {state === 'uploading' ? strings.upload.uploading : formatFileSize(file.size)}
                    </p>
                  </div>
                  {state === 'uploaded' && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-danger hover:bg-danger/10"
                      icon={<Trash2 aria-hidden className="size-4" />}
                      aria-label={strings.upload.removeFile(file.name)}
                      onClick={() => onRemove(file.key)}
                      disabled={disabled}
                    >
                      {strings.upload.remove}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
            {state === 'uploaded' && (
              <Button
                variant="ghost"
                size="sm"
                icon={<Plus aria-hidden className="size-4" />}
                onClick={browse}
                disabled={disabled}
                className="m-2 self-start"
              >
                {strings.upload.addMore}
              </Button>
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

      {errors.map((error, index) => (
        <p key={index} role="alert" className="text-sm text-danger">
          {error}
        </p>
      ))}
      {helperText && (
        <p id={helperId} className="text-xs text-muted">
          {helperText}
        </p>
      )}
    </div>
  )
}
