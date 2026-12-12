/** URL of a file in public/. Serve the public/ folder at the site root (Vite does this by default). */
export const staticFile = (path: string): string => "/" + path.replace(/^\/+/, "");
