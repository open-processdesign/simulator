import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import "./i18n";
import { App } from "./App";
import { PageGuard } from "./components/CrashScreen";
import { EngineProvider } from "./engine/EngineProvider";
import { Documents } from "./state/Documents";
import { registerServiceWorker } from "./sw/offline";
import { UnitSetProvider } from "./units/UnitSetProvider";

registerServiceWorker();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <PageGuard>
    <UnitSetProvider>
    <EngineProvider>
      <Documents><App /></Documents>
    </EngineProvider>
    </UnitSetProvider>
    </PageGuard>
  </StrictMode>,
);
