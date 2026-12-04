// RainPulse map cache (Cloudflare Worker).
//
// Phones ask this worker for OpenWeather map images instead of OpenWeather itself.
// Each image is fetched from OpenWeather once per 10-minute update and then served to every
// user from Cloudflare's cache, so OpenWeather sees a handful of requests per minute no
// matter how many people use the app. The OpenWeather key lives here as a secret, not in the app.
//
// GET /map/<layer>/<z>/<x>/<y>.png?t=<10-minute stamp>

const LAYERS = new Set(["precipitation_new", "clouds_new", "wind_new", "temp_new", "pressure_new"]);
const MAX_Z = 6;           // the app never asks for more detail than this
const FRESH = 900;         // seconds a 10-minute image stays in the cache
const STALE = 6 * 3600;    // a last-known copy, served if OpenWeather is busy or down

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method !== "GET") return text("Method not allowed", 405);
    if (url.pathname === "/health") return text("ok", 200);

    const m = url.pathname.match(/^\/map\/([a-z_]+)\/(\d+)\/(\d+)\/(\d+)\.png$/);
    if (!m) return text("Not found", 404);
    const [, layer, zs, xs, ys] = m;
    const z = +zs, x = +xs, y = +ys, n = 1 << z;
    if (!LAYERS.has(layer) || z > MAX_Z || x >= n || y >= n) return text("Not found", 404);

    // Only the current update (or the one either side) is allowed, so nobody can flood
    // OpenWeather by inventing new stamps.
    const now = Math.floor(Date.now() / 600000);
    let t = parseInt(url.searchParams.get("t") || `${now}`, 10);
    if (!Number.isFinite(t) || Math.abs(t - now) > 1) t = now;

    const cache = caches.default;
    const freshKey = new Request(`https://cache.rainpulse/${layer}/${z}/${x}/${y}/${t}`);
    const staleKey = new Request(`https://cache.rainpulse/${layer}/${z}/${x}/${y}/latest`);

    const hit = await cache.match(freshKey);
    if (hit) return hit;

    const origin = `https://tile.openweathermap.org/map/${layer}/${z}/${x}/${y}.png?appid=${env.OWM_API_KEY}`;
    let res;
    try {
      res = await fetch(origin, { cf: { cacheTtl: 0 } });
    } catch (e) {
      res = null;
    }
    if (res && res.ok) {
      const body = await res.arrayBuffer();
      const fresh = png(body, FRESH);
      ctx.waitUntil(Promise.all([cache.put(freshKey, fresh.clone()), cache.put(staleKey, png(body, STALE))]));
      return fresh;
    }
    // OpenWeather busy (429), down, or key problem: serve the last good copy if there is one.
    const stale = await cache.match(staleKey);
    if (stale) return stale;
    return text("Map image unavailable", res ? (res.status === 401 ? 502 : res.status) : 502);
  },
};

function png(body, maxAge) {
  return new Response(body, {
    headers: {
      "content-type": "image/png",
      "cache-control": `public, max-age=${maxAge}`,
      "access-control-allow-origin": "*",
    },
  });
}

function text(s, status) {
  return new Response(s, { status, headers: { "content-type": "text/plain" } });
}
