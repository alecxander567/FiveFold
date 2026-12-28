// Cloudflare Worker: proxy /api/* and /health/* to the Render backend.
// Static assets (dist/) are served by Cloudflare; other routes fall back to index.html.

const DEFAULT_BACKEND_URL = 'https://firvefold-backend.onrender.com'

export default {
  async fetch(request, env) {
    const incomingUrl = new URL(request.url)
    const backendBase = (env.BACKEND_URL || DEFAULT_BACKEND_URL).replace(/\/+$/, '')
    const targetUrl = new URL(`${incomingUrl.pathname}${incomingUrl.search}`, `${backendBase}/`)

    const method = request.method.toUpperCase()
    const headers = new Headers(request.headers)
    headers.delete('host')

    try {
      return await fetch(targetUrl.toString(), {
        method,
        headers,
        body: method === 'GET' || method === 'HEAD' ? undefined : await request.arrayBuffer(),
        redirect: 'manual',
      })
    } catch {
      return Response.json({ detail: 'Backend unavailable.' }, { status: 502 })
    }
  },
}
