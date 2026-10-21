import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "@fontsource-variable/inter";
import "@fontsource-variable/open-sans";
import "@fontsource-variable/inconsolata";
import "./styles.css";
import "./workspace.css";
import "./product.css";
import "./minimal.css";
import "./coach.css";
import "./auth.css";
import "./polish.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode><App /></StrictMode>,
);

