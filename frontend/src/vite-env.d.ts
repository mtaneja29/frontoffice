/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Address of the live simulator. Left out of a build that has none. */
  readonly VITE_API_URL?: string;
}
