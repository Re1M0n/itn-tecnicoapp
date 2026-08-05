import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";

// Tipografías self-hosteadas, subset latino (español — la app funciona sin internet)
import "@fontsource/geist-sans/latin-400.css";
import "@fontsource/geist-sans/latin-500.css";
import "@fontsource/geist-sans/latin-600.css";
import "@fontsource/geist-sans/latin-700.css";
import "@fontsource/geist-mono/latin-400.css";
import "@fontsource/geist-mono/latin-500.css";
import "@fontsource/geist-mono/latin-600.css";
import "@fontsource/geist-mono/latin-700.css";

import "./styles.css";

createRoot(document.getElementById("root")).render(<App />);
