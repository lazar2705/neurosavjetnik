import { renderShell, markAuth } from './shell.js';
import { start, go } from './router.js';
import { initShortcuts } from './shortcuts.js';
import { auth } from './api.js';
import { reset, set } from './store.js';
import { toast } from './ui/toast.js';

renderShell();
markAuth(!!auth.token);
if (auth.token) set({ user: auth.user() });
initShortcuts();
window.addEventListener('auth:expired', () => { reset(); markAuth(false); toast('Sesija je istekla. Prijavite se ponovo.', 'error'); go('#/prijava'); });
window.addEventListener('error', (e) => console.warn('Neuhvaćena greška:', e.message));
start();
window.addEventListener('auth:logout', async () => (await import('./views/account.js')).logout());
