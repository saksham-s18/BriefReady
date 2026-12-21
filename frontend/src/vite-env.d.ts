/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the BriefReady backend. Public value — never a secret. */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
