/** Minimalan store + preference u localStorage (sa try/catch) + keš epizoda. */
import { api } from './api.js';

const listeners = new Set();
export const state = { user: null, profile: null, meds: null, episodes: null };
export const subscribe = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
export function set(patch) { Object.assign(state, patch); listeners.forEach((f) => f(state)); }

export const pref = {
  get(k, d) { try { const v = localStorage.getItem('ns:' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('ns:' + k, JSON.stringify(v)); } catch { /* privatni režim */ } },
  del(k) { try { localStorage.removeItem('ns:' + k); } catch { /* ignore */ } },
};

let inflight = null;
/** Lista epizoda se čita jednom i dijeli između ekrana; invalidate() je briše poslije svake izmjene. */
export function loadEpisodes(force = false) {
  if (state.episodes && !force) return Promise.resolve(state.episodes);
  if (!inflight) inflight = api.get('/episodes').then((e) => { set({ episodes: e }); return e; }).finally(() => { inflight = null; });
  return inflight;
}
export const invalidate = () => { state.episodes = null; };

export async function loadProfile(force = false) {
  if (state.profile && !force) return state.profile;
  const [profile, meds] = await Promise.all([api.get('/profile'), api.get('/meds')]);
  set({ profile, meds });
  return profile;
}
export const reset = () => set({ user: null, profile: null, meds: null, episodes: null });
