// Cloudflare Pages Function: proxy /api/* to the Render backend.
// Keeps the browser on the Pages origin so Django session cookies and CSRF work.

const DEFAULT_BACKEND_URL = 'https://firvefold-backend.onrender.com'

export async function onRequest(context) {
  const { request, env } = context
  const incomingUrl = new URL(request.url)
  const backendBase = (env.BACKEND_URL || DEFAULT_BACKEND_URL).replace(/\/+$/, '')
  const targetUrl = new URL(`${incomingUrl.pathname}${incomingUrl.search}`, `${backendBase}/`)

  const method = request.method.toUpperCase()
  const headers = new Headers(request.headers)
  headers.delete('host')

  try {
    const response = await fetch(targetUrl.toString(), {
      method,
      headers,
      body: method === 'GET' || method === 'HEAD' ? undefined : await request.arrayBuffer(),
      redirect: 'manual',
    })
    return response
  } catch {
    return Response.json({ detail: 'Backend unavailable.' }, { status: 502 })
  }
}
