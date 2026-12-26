/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_PYODIDE_URL?: string;
  readonly VITE_WHEELS?: string;
}

/** Version of the app, with the commit it was built from. */
declare const __APP_VERSION__: string;

/** Names of the prepared engine files, or null when the site was built without them (engine/pack.ts). */
declare module "virtual:engine-pack" { const pack: import("./engine/pack").EnginePack | null; export default pack; }

/** All texts of one language (i18n/plugin.ts). */
declare module "virtual:texts/en" { const texts: Record<string, unknown>; export default texts; }
declare module "virtual:texts/tr" { const texts: Record<string, unknown>; export default texts; }
