/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Address of a simulator server. Left out of the published site, which simulates in the browser. */
  readonly VITE_API_URL?: string;
}
