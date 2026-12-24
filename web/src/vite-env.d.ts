/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_PYODIDE_URL?: string;
  readonly VITE_WHEELS?: string;
}

/** Version of the app, with the commit it was built from. */
declare const __APP_VERSION__: string;
