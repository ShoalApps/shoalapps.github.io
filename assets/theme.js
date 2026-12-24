/* Loaded in the head of every page, before anything is drawn, so a saved theme or wallpaper colour
   never flashes past in the wrong one. The home page works out the colours (palette.js) and saves
   both schemes here; every other page only has to read them. */
(() => {
  const root = document.documentElement;
  const system = matchMedia('(prefers-color-scheme: dark)');
  const get = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const set = (key, value) => {
    try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch {}
  };

  // The theme used to be saved under another app's name.
  const old = get('pufferfish-theme');
  if (old && !get('shoal-theme')) set('shoal-theme', old);
  if (old) set('pufferfish-theme', null);

  // 'light', 'dark', or null to follow the device.
  const choice = () => { const saved = get('shoal-theme'); return saved === 'light' || saved === 'dark' ? saved : null; };
  const isDark = () => choice() ? choice() === 'dark' : system.matches;

  function schemes() {
    try {
      const saved = JSON.parse(get('shoal-schemes'));
      return saved && saved.light && saved.dark ? saved : null;
    } catch { return null; }
  }
  function apply() {
    const dark = isDark();
    root.dataset.theme = dark ? 'dark' : 'light';
    if (get('shoal-motion') === 'off') root.dataset.motion = 'off';
    const colours = schemes()?.[dark ? 'dark' : 'light'];
    if (!colours) return;
    for (const [role, colour] of Object.entries(colours)) {
      if (/^[a-z-]+$/.test(role) && /^#[0-9a-f]{6}$/i.test(colour)) root.style.setProperty(`--${role}`, colour);
    }
    const bar = document.querySelector('meta[name="theme-color"]');
    if (bar && /^#[0-9a-f]{6}$/i.test(colours.surface)) bar.content = colours.surface;
  }
  apply();
  system.addEventListener('change', apply);
  // Another tab changed the theme or the colour.
  addEventListener('storage', event => { if (event.key?.startsWith('shoal-')) apply(); });
  window.shoalTheme = { apply, choice, isDark, set };
})();
