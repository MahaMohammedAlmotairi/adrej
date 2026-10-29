const ARABIC_INDIC_ZERO = 0x0660 // ٠
const PERSIAN_ZERO = 0x06f0 // ۰

/** Converts Arabic-Indic and Persian digits to 0-9 and drops everything that isn't a digit. */
export function toWesternDigits(text: string): string {
  return text
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - ARABIC_INDIC_ZERO))
    .replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - PERSIAN_ZERO))
    .replace(/\D/g, '')
}
