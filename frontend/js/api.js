/** Tanak sloj nad fetch-om: token, greške na srpskom, događaj kad sesija istekne. */
let token = null;
try { token = sessionStorage.getItem('ns:token'); } catch { /* ignore */ }

export const auth = {
  get token() { return token; },
  set(t, user) { token = t; try { sessionStorage.setItem('ns:token', t); if (user) sessionStorage.setItem('ns:user', user); } catch { /* ignore */ } },
  user() { try { return sessionStorage.getItem('ns:user'); } catch { return null; } },
  clear() { token = null; try { sessionStorage.removeItem('ns:token'); sessionStorage.removeItem('ns:user'); } catch { /* ignore */ } },
};

export class ApiError extends Error { constructor(msg, status) { super(msg); this.status = status; } }

async function request(path, { method = 'GET', body, raw = false } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  let res;
  try { res = await fetch('/api' + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) }); }
  catch { throw new ApiError('Server nije dostupan. Provjerite vezu.', 0); }
  if (res.status === 401 && token) { auth.clear(); window.dispatchEvent(new Event('auth:expired')); throw new ApiError('Sesija je istekla. Prijavite se ponovo.', 401); }
  if (raw) return res;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error || `Greška ${res.status}`, res.status);
  return data;
}

export const api = {
  get: (p) => request(p),
  post: (p, body = {}) => request(p, { method: 'POST', body }),
  put: (p, body = {}) => request(p, { method: 'PUT', body }),
  del: (p, body) => request(p, { method: 'DELETE', body }),
  raw: (p) => request(p, { raw: true }),
};
