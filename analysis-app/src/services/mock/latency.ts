/** Simulated network round trip for mock calls. */
const MIN_MS = 250
const MAX_MS = 600

export function networkDelay(): Promise<void> {
  const ms = MIN_MS + Math.random() * (MAX_MS - MIN_MS)
  return new Promise((resolve) => setTimeout(resolve, ms))
}
