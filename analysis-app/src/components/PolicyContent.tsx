import { strings } from '../config/strings'
import { getLanguage } from '../i18n/language'
import { cn } from '../utils/cn'

/** The section that ends with the link to OpenAI's data usage page (section 3, data processing). */
const OPENAI_SECTION = 2

/**
 * The terms of use and privacy policy text, in the current interface language. Shared by the consent modal
 * (PolicyConsentModal, with accept/decline) and the read-only view on the profile page (PolicyViewModal).
 * Numbered items are a real ordered list: Arabic-Indic numbers in Arabic, decimal in English.
 */
export function PolicyContent({ id }: { id?: string }) {
  const t = strings.policy
  const listStyle = getLanguage() === 'ar' ? 'list-[arabic-indic]' : 'list-decimal'
  return (
    <div id={id} className="text-sm leading-relaxed text-text">
      <div className="mb-5 flex flex-col gap-2 text-muted">
        {t.intro.map((paragraph) => (
          <p key={paragraph}>{paragraph}</p>
        ))}
      </div>
      <div className="flex flex-col gap-5">
        {t.sections.map((section, index) => (
          <section key={section.title}>
            <h3 className="font-semibold text-heading">{section.title}</h3>
            {section.paragraphs.map((paragraph) => (
              <p key={paragraph} className="mt-1">
                {paragraph}
              </p>
            ))}
            {section.items.length > 0 && (
              <ol className={cn('mt-1 flex flex-col gap-1.5 ps-6', listStyle)}>
                {section.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ol>
            )}
            {index === OPENAI_SECTION && (
              <a
                href={t.openAiPolicyUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 inline-block font-medium text-primary underline"
              >
                {t.openAiPolicyLink}
              </a>
            )}
          </section>
        ))}
      </div>
    </div>
  )
}
