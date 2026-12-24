import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../index.css";
import { languageReady } from "../i18n";
import { EngineTestPage } from "./EngineTestPage";

void languageReady.then(() => createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <EngineTestPage />
  </StrictMode>,
));
