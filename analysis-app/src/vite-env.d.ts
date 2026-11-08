/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend base URL. Defaults to "/api", which the dev server proxies to FastAPI. */
  readonly VITE_API_BASE_URL?: string
}
