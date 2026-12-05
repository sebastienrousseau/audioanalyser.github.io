// SPDX-License-Identifier: Apache-2.0 OR MIT
// Runs before the static assets (assets.run_worker_first in
// wrangler.jsonc) so that it can:
// - send every other host it is routed for (www.audioanalyser.co, the
//   former audioanalyser.pro and its www) to the same path on the
//   canonical host, with a 301;
// - answer a missing path, /404 and /404/ with the site's 404 page and a
//   404 status: served as a plain asset, /404/ would answer 200, which
//   search engines report as a soft 404.
// Hosts not listed in REDIRECT_HOSTS (workers.dev, wrangler dev) are
// served as they are.
const CANONICAL = "audioanalyser.co";
const REDIRECT_HOSTS = new Set([
  "www.audioanalyser.co",
  "audioanalyser.pro",
  "www.audioanalyser.pro",
]);

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (REDIRECT_HOSTS.has(url.hostname)) {
      url.protocol = "https:";
      url.hostname = CANONICAL;
      url.port = "";
      return Response.redirect(url.toString(), 301);
    }
    if (url.pathname !== "/404" && url.pathname !== "/404/") {
      const response = await env.ASSETS.fetch(request);
      if (response.status !== 404) return response;
    }
    const page = await env.ASSETS.fetch(new URL("/404/", url));
    return new Response(page.body, { status: 404, headers: page.headers });
  },
};
