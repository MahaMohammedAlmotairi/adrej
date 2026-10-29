import { useCallback, useEffect, useRef, useState } from 'react'

type Settled<T> = { status: 'success'; data: T; error?: undefined } | { status: 'error'; data?: undefined; error: unknown }

type AsyncState<T> = { status: 'loading'; data?: undefined; error?: undefined } | Settled<T>

/**
 * Runs `load` on mount and whenever `key` changes; exposes loading/success/error plus `reload`.
 * Loading is derived (the last result belongs to an older request) rather than set in the effect.
 */
export function useAsync<T>(load: () => Promise<T>, key = '') {
  const [attempt, setAttempt] = useState(0)
  const [settled, setSettled] = useState<{ requestKey: string; result: Settled<T> } | null>(null)
  const loadRef = useRef(load)
  const requestKey = `${key}#${attempt}`

  useEffect(() => {
    loadRef.current = load
  })

  useEffect(() => {
    let cancelled = false
    loadRef.current().then(
      (data) => !cancelled && setSettled({ requestKey, result: { status: 'success', data } }),
      (error: unknown) => !cancelled && setSettled({ requestKey, result: { status: 'error', error } }),
    )
    return () => {
      cancelled = true
    }
  }, [requestKey])

  const reload = useCallback(() => setAttempt((n) => n + 1), [])
  const state: AsyncState<T> = settled?.requestKey === requestKey ? settled.result : { status: 'loading' }
  return { ...state, reload }
}
