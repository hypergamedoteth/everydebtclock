import redirectsText from "../_redirects";
import { cacheControlFor, contentTypeFor, locationFor, parseRedirects } from "./routing.js";

const REDIRECTS = parseRedirects(redirectsText);

async function fetchAsset(request, env, pathname) {
  const url = new URL(request.url);
  url.pathname = pathname;
  const headers = new Headers(request.headers);
  headers.delete("host");
  const assetUrl = url.toString();
  return env.ASSETS.fetch(new Request(assetUrl, { method: "GET", headers, redirect: "manual" }));
}

function finish(request, asset, { contentType, cacheControl, status }) {
  const headers = new Headers(asset.headers);
  if (contentType) headers.set("Content-Type", contentType);
  if (cacheControl == null) headers.delete("Cache-Control");
  else headers.set("Cache-Control", cacheControl);
  const code = status ?? asset.status;
  if (request.method === "HEAD") {
    if (asset.body) asset.body.cancel();
    return new Response(null, { status: code, headers });
  }
  return new Response(asset.body, { status: code, headers });
}

function redirectResponse(request, location, kind, code) {
  const headers = new Headers();
  headers.set("Location", location);
  if (kind === "rule") {
    // Same shape as the live Cloudflare edge 301s.
    headers.set("Content-Type", "text/html; charset=UTF-8");
  } else {
    // Same shape as a GitHub Pages directory slash redirect.
    headers.set("Content-Type", "text/html");
    headers.set("Cache-Control", "max-age=600");
  }
  if (request.method === "HEAD") return new Response(null, { status: code, headers });
  const safe = location.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
  return new Response(`<!DOCTYPE html><html><body>Moved to <a href="${safe}">${safe}</a>.</body></html>`, {
    status: code,
    headers,
  });
}

async function notFound(request, env, publicPath) {
  const asset = await fetchAsset(request, env, "/404.html");
  return finish(request, asset, {
    contentType: "text/html; charset=utf-8",
    cacheControl: cacheControlFor(publicPath, 404),
    status: 404,
  });
}

async function route(request, env) {
  const url = new URL(request.url);
  const path = url.pathname;
  const rule = REDIRECTS.get(path);
  if (rule) {
    return redirectResponse(request, locationFor(rule.to, request.url), "rule", rule.code);
  }

  const exact = await fetchAsset(request, env, path);
  if (exact.status !== 404) {
    return finish(request, exact, {
      contentType: contentTypeFor(path),
      cacheControl: cacheControlFor(path, exact.status),
    });
  }
  if (exact.body) exact.body.cancel();

  if (path.endsWith("/")) {
    const indexPath = path + "index.html";
    const index = await fetchAsset(request, env, indexPath);
    if (index.status !== 404) {
      return finish(request, index, {
        contentType: contentTypeFor(indexPath),
        cacheControl: cacheControlFor(path, 200),
      });
    }
    if (index.body) index.body.cancel();
    return notFound(request, env, path);
  }

  // /file and /file.html are both 200 when file.html exists. A sibling
  // file/ directory does not win: /privacy serves privacy.html today.
  const htmlPath = path + ".html";
  const html = await fetchAsset(request, env, htmlPath);
  if (html.status !== 404) {
    return finish(request, html, {
      contentType: contentTypeFor(htmlPath),
      cacheControl: cacheControlFor(path, 200),
    });
  }
  if (html.body) html.body.cancel();

  const dirIndex = path + "/index.html";
  const dir = await fetchAsset(request, env, dirIndex);
  if (dir.status !== 404) {
    if (dir.body) dir.body.cancel();
    return redirectResponse(request, locationFor(path + "/", request.url), "slash", 301);
  }
  if (dir.body) dir.body.cancel();
  return notFound(request, env, path);
}

export default {
  async fetch(request, env) {
    try {
      return await route(request, env);
    } catch (err) {
      console.log(JSON.stringify({
        level: "error",
        message: "serve failed",
        error: String(err && err.stack ? err.stack : err),
      }));
      return new Response("Internal Server Error", {
        status: 500,
        headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
      });
    }
  },
};
