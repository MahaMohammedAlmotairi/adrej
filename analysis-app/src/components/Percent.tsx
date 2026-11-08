import { formatPercent } from '../utils/format'

/** A 0–100 value as a percentage, isolated so it reads the same in RTL and LTR text. */
export function Percent({ value }: { value: number }) {
  return <bdi>{formatPercent(value)}</bdi>
}
