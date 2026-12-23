import { jsx as _jsx } from "react/jsx-runtime";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../index.css";
import "../i18n";
import { EngineTestPage } from "./EngineTestPage";
createRoot(document.getElementById("root")).render(_jsx(StrictMode, { children: _jsx(EngineTestPage, {}) }));
