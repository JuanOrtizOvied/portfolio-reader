/**
 * Generative UI component registry.
 *
 * Each key matches the first argument passed to push_ui_message() in
 * the LangGraph backend. The runtime calls the corresponding renderer
 * when it receives a UI message with that type.
 *
 * Components are implemented in Fase 4.
 */
export { uiComponents } from "./registry";
