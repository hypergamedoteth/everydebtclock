// Path, header, and redirect rules shared by the Worker and the node tests.
// GitHub Pages behavior this matches was measured on everydebtclock.com
// (HEAD, redirects not followed) on 2026-12-17.

export const LONG_CACHE_EXT = new Set([
  ".css",
  ".js",
  ".mjs",
  ".png",
  ".jpg",
  ".jpeg",
  ".gif",
  ".ico",
  ".svg",
  ".csv",
  ".webp",
  ".avif",
  ".woff",
  ".woff2",
  ".ttf",
  ".eot",
  ".otf",
  ".pdf",
  ".mp4",
  ".webm",
]);

const CONTENT_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".htm": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".xml": "application/xml",
  ".txt": "text/plain; charset=utf-8",
  ".svg": "image/svg+xml",
  ".ico": "image/vnd.microsoft.icon",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".webp": "image/webp",
  ".csv": "text/csv; charset=utf-8",
  ".pdf": "application/pdf",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
};

export function parseRedirects(text) {
  const rules = new Map();
  const lines = String(text).split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line || line.startsWith("#")) continue;
    const parts = line.split(/\s+/);
    if (parts.length < 2) {
      throw new Error(`_redirects:${i + 1} is not 'from to [code]'`);
    }
    const code = parts.length >= 3 ? Number(parts[2]) : 302;
    if (!Number.isInteger(code)) {
      throw new Error(`_redirects:${i + 1} has a bad status`);
    }
    rules.set(parts[0], { to: parts[1], code });
  }
  return rules;
}

export function extensionOf(path) {
  const clean = path.split("?")[0].split("#")[0];
  if (clean.endsWith("/")) return "";
  const base = clean.slice(clean.lastIndexOf("/") + 1);
  const dot = base.lastIndexOf(".");
  if (dot <= 0) return "";
  return base.slice(dot).toLowerCase();
}

export function contentTypeFor(filePath) {
  return CONTENT_TYPES[extensionOf(filePath)] || "application/octet-stream";
}

// Public URL, not the file that backs it. /widget is html served from
// widget.html, and GitHub Pages caches it like a page (max-age=600).
// /missing.js is a 404 and still takes the long asset cache.
export function cacheControlFor(publicPath, status) {
  const clean = publicPath.split("?")[0];
  const long = clean === "/robots.txt" || LONG_CACHE_EXT.has(extensionOf(clean));
  if (long) return "max-age=14400";
  if (status === 404) return null;
  return "max-age=600";
}

export function locationFor(dest, requestUrl) {
  const req = new URL(requestUrl);
  const absolute = /^https?:\/\//i.test(dest);
  const destUrl = absolute ? new URL(dest) : new URL(dest, req.origin);
  if (!dest.includes("?") && req.search) destUrl.search = req.search;
  return destUrl.toString();
}
