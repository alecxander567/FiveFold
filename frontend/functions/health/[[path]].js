// Cloudflare Pages Function: proxy /health/* to the Render backend.

const DEFAULT_BACKEND_URL = 'https://firvefold-backend.onrender.com'

export async function onRequest(context) {
  const { request, env } = context
  const incomingUrl = new URL(request.url)
  const backendBase = (env.BACKEND_URL || DEFAULT_BACKEND_URL).replace(/\/+$/, '')
  const targetUrl = new URL(`${incomingUrl.pathname}${incomingUrl.search}`, `${backendBase}/`)

  const headers = new Headers(request.headers)
  headers.delete('host')

  try {
    const response = await fetch(targetUrl.toString(), {
      method: request.method,
      headers,
      redirect: 'manual',
    })
    return response
  } catch {
    return Response.json({ detail: 'Backend unavailable.' }, { status: 502 })
  }
}
