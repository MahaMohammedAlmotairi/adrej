import { useRef, type KeyboardEvent, type ReactNode } from 'react'
import { cn } from '../utils/cn'

export interface TabItem<T extends string> {
  id: T
  label: string
}

interface TabsProps<T extends string> {
  tabs: TabItem<T>[]
  value: T
  onChange: (id: T) => void
  idPrefix: string
  /** Content of the selected tab. */
  children: ReactNode
}

export function Tabs<T extends string>({ tabs, value, onChange, idPrefix, children }: TabsProps<T>) {
  const tabId = (id: string) => `${idPrefix}-tab-${id}`
  const panelId = (id: string) => `${idPrefix}-panel-${id}`
  const refs = useRef<Array<HTMLButtonElement | null>>([])

  function handleKeyDown(event: KeyboardEvent, index: number) {
    // Next/previous follow reading direction, so the arrow keys flip in RTL.
    const rtl = document.dir === 'rtl'
    const nextKey = rtl ? 'ArrowLeft' : 'ArrowRight'
    const prevKey = rtl ? 'ArrowRight' : 'ArrowLeft'
    let target: number | null = null
    if (event.key === nextKey) target = (index + 1) % tabs.length
    else if (event.key === prevKey) target = (index - 1 + tabs.length) % tabs.length
    else if (event.key === 'Home') target = 0
    else if (event.key === 'End') target = tabs.length - 1
    if (target === null) return
    event.preventDefault()
    onChange(tabs[target].id)
    refs.current[target]?.focus()
  }

  return (
    <div className="flex flex-col gap-5">
      <div role="tablist" className="flex gap-1 overflow-x-auto rounded-xl border border-border bg-surface p-1">
        {tabs.map((tab, index) => {
          const selected = tab.id === value
          return (
            <button
              key={tab.id}
              ref={(el) => {
                refs.current[index] = el
              }}
              id={tabId(tab.id)}
              role="tab"
              type="button"
              aria-selected={selected}
              aria-controls={selected ? panelId(tab.id) : undefined}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(tab.id)}
              onKeyDown={(event) => handleKeyDown(event, index)}
              className={cn(
                'h-9 flex-1 whitespace-nowrap rounded-lg px-4 text-sm font-medium transition-colors',
                'focus-visible:outline-2 focus-visible:outline-primary',
                selected ? 'bg-primary-soft text-primary' : 'text-muted hover:text-text',
              )}
            >
              {tab.label}
            </button>
          )
        })}
      </div>
      <div role="tabpanel" id={panelId(value)} aria-labelledby={tabId(value)}>
        {children}
      </div>
    </div>
  )
}
