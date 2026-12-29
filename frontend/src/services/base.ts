declare global {
  interface Window { __SMK_API__?: string }
}

export const desktop = Boolean(window.__SMK_API__);
export const baseUrl = window.__SMK_API__ ?? import.meta.env.VITE_API_BASE ?? "http://localhost:8000";
