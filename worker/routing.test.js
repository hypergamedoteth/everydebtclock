import assert from "node:assert/strict";
import test from "node:test";
import { cacheControlFor, contentTypeFor, locationFor, parseRedirects } from "./routing.js";

test("parseRedirects skips comments and keeps the status", () => {
  const rules = parseRedirects("# note\n\n/old /new 301\n/plain /next\n");
  assert.equal(rules.get("/old").to, "/new");
  assert.equal(rules.get("/old").code, 301);
  assert.equal(rules.get("/plain").code, 302);
  assert.equal(rules.size, 2);
});

test("locationFor keeps the request query when the target has none", () => {
  assert.equal(
    locationFor("/privacy/", "https://everydebtclock.com/privacy.html?x=1"),
    "https://everydebtclock.com/privacy/?x=1",
  );
  assert.equal(
    locationFor("/", "https://everydebtclock.com/advertise?x=1"),
    "https://everydebtclock.com/?x=1",
  );
  assert.equal(
    locationFor("/states/texas/", "http://127.0.0.1:8787/states/texas?x=1"),
    "http://127.0.0.1:8787/states/texas/?x=1",
  );
});

test("cache and content types follow the live GitHub Pages headers", () => {
  assert.equal(cacheControlFor("/robots.txt", 200), "max-age=14400");
  assert.equal(cacheControlFor("/llms.txt", 200), "max-age=600");
  assert.equal(cacheControlFor("/style.css", 200), "max-age=14400");
  assert.equal(cacheControlFor("/widget", 200), "max-age=600");
  assert.equal(cacheControlFor("/", 200), "max-age=600");
  assert.equal(cacheControlFor("/missing.js", 404), "max-age=14400");
  assert.equal(cacheControlFor("/no-such", 404), null);
  assert.equal(cacheControlFor("/missing.json", 404), null);
  assert.equal(contentTypeFor("/app.js"), "application/javascript; charset=utf-8");
  assert.equal(contentTypeFor("/favicon.ico"), "image/vnd.microsoft.icon");
  assert.equal(contentTypeFor("/sitemap.xml"), "application/xml");
  assert.equal(contentTypeFor("/CNAME"), "application/octet-stream");
  assert.equal(contentTypeFor("/states/texas/index.html"), "text/html; charset=utf-8");
});
