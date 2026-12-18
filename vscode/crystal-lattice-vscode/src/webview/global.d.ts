/** The part of the webview runtime that a page uses to reach its extension. */
interface CrystalLatticeVsCodeApi {
  postMessage(message: unknown): void;
}

/** Provided to a webview page by VS Code. */
declare function acquireVsCodeApi(): CrystalLatticeVsCodeApi;
