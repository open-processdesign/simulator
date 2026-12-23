import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import "./i18n";
import { App } from "./App";
import { EngineProvider } from "./engine/EngineProvider";
import { Documents } from "./state/Documents";
import { UnitSetProvider } from "./units/UnitSetProvider";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <UnitSetProvider>
    <EngineProvider>
      <Documents><App /></Documents>
    </EngineProvider>
    </UnitSetProvider>
  </StrictMode>,
);
