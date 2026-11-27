import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { LanguageRoot } from './i18n/LanguageRoot'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {/* A render function, not <App /> as a child: a child element would be reused and nothing would re-render
        when the language changes (see i18n/LanguageRoot.tsx). */}
    <LanguageRoot render={() => <App />} />
  </StrictMode>,
)
