import { Navigate } from 'react-router-dom'
import heroImage from '../../assets/images/photo1.jpg'
import { useAuth } from '../../auth/useAuth'
import { Button } from '../../components/Button'
import { LoadingState } from '../../components/LoadingState'
import { PreferenceToggles } from '../../components/PreferenceToggles'
import { ROUTES } from '../../config/routes'
import { strings } from '../../config/strings'

/** Horizontal page padding shared by every landing section. */
const PAGE_X = 'px-[clamp(1.25rem,5vw,4rem)]'

// Getters: the labels are read when rendered, in the current language (config/strings.ts, rule 1).
const NAV_ITEMS = [
  { get label() { return strings.landing.nav.home }, href: '#home' },
  { get label() { return strings.landing.nav.services }, href: '#services' },
  { get label() { return strings.landing.nav.about }, href: '#about' },
]

// Computed once at load: calling Date during render makes rendering impure.
const CURRENT_YEAR = new Date().getFullYear()

/** Light text link on the dark hero, with a visible focus ring. */
const HERO_LINK = 'focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-on-primary'

/** Public page at "/". Signed-in users go straight to the dashboard. */
export function LandingPage() {
  const { account, status } = useAuth()

  if (status === 'loading') return <LoadingState />
  if (account) return <Navigate to={ROUTES.home} replace />

  return (
    <div className="bg-surface text-text">
      <div className="relative">
        {/* Navbar sits on top of the hero image. */}
        <header className={`absolute inset-x-0 top-0 z-10 flex items-center justify-between gap-6 py-5 ${PAGE_X}`}>
          <a href="#home" className={`text-2xl font-bold text-on-primary ${HERO_LINK}`}>
            {strings.appName}
          </a>
          <nav aria-label={strings.landing.navLabel}>
            {/* Mobile keeps only the brand and "Get started". */}
            <ul className="flex gap-8 max-sm:hidden">
              {NAV_ITEMS.map((item) => (
                <li key={item.href}>
                  <a
                    href={item.href}
                    className={`border-b border-transparent pb-1 text-[0.95rem] text-on-primary/85 hover:border-on-primary hover:text-on-primary ${HERO_LINK}`}
                  >
                    {item.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="flex items-center gap-2">
            <PreferenceToggles onDark />
            <Button to={ROUTES.register}>{strings.landing.getStarted}</Button>
          </div>
        </header>

        <section
          id="home"
          className={`relative flex min-h-screen items-center bg-sidebar bg-cover bg-[65%_center] pt-28 pb-16 ${PAGE_X}`}
          style={{ backgroundImage: `url(${heroImage})` }}
        >
          {/* Darkens the text side so white text stays readable on the photo. */}
          <div
            aria-hidden
            className="absolute inset-0 from-sidebar/85 via-sidebar/55 via-45% to-sidebar/15 ltr:bg-linear-to-r rtl:bg-linear-to-l max-sm:bg-sidebar/70 max-sm:bg-none"
          />
          <div className="relative max-w-[34rem] text-on-primary">
            <h1 className="mb-4 text-[clamp(2.4rem,5.5vw,4rem)] leading-[1.2] font-bold">{strings.landing.heroTitle}</h1>
            <p className="mb-8 text-lg leading-relaxed text-on-primary/85">{strings.landing.heroText}</p>
            <Button to={ROUTES.register} size="lg">
              {strings.landing.getStarted}
            </Button>
          </div>
        </section>
      </div>

      <section id="services" className={`py-20 ${PAGE_X}`}>
        <h2 className="mb-10 text-[clamp(1.8rem,3.5vw,2.4rem)] font-bold text-sidebar">
          {strings.landing.servicesTitle}
        </h2>
        <div className="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-10">
          {strings.landing.services.map((service) => (
            <article key={service.title} className="border-t-2 border-primary pt-5">
              <h3 className="mb-2.5 text-lg font-semibold text-sidebar">{service.title}</h3>
              <p className="leading-relaxed text-muted">{service.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="about" className={`bg-page py-20 ${PAGE_X}`}>
        <h2 className="mb-10 text-[clamp(1.8rem,3.5vw,2.4rem)] font-bold text-sidebar">{strings.landing.aboutTitle}</h2>
        <p className="max-w-[40rem] text-[1.05rem] leading-relaxed text-muted">{strings.landing.aboutText}</p>
      </section>

      {/* English lines inside <bdi> keep their left-to-right order in the RTL page. */}
      <footer className={`flex flex-col gap-1 bg-sidebar py-6 text-sm text-on-primary/70 ${PAGE_X}`}>
        <p>
          <bdi>{strings.landing.footerCopyright(CURRENT_YEAR, strings.landing.footerBrand)}</bdi>
        </p>
        <p>
          <bdi>{strings.landing.footerCredits}</bdi>
        </p>
      </footer>
    </div>
  )
}
