/* The newest build of each app, from releases.json (scripts/releases.py keeps it up to date).

   On any page:  <p data-release="angelfish"></p>
   becomes "Build 100 · 24 December 2026 · 225 MB · What's new", followed by a "Check your download"
   box with the file's SHA-256. If anything goes wrong it stays empty and out of sight.
   On news.html it also draws the list of changes, in place of the plain links in the page.

   Release notes are someone else's text: they only ever go in through textContent. */
(() => {
  const here = document.currentScript.src;
  const root = new URL('../', here);
  const list = document.getElementById('news');
  const lines = document.querySelectorAll('[data-release]');
  if (!list && !lines.length) return;

  if (!document.querySelector('link[href*="assets/news.css"]')) {
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = new URL('assets/news.css' + new URL(here).search, root);
    document.head.append(css);
  }

  const longDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'long' });
  const date = iso => longDate.format(new Date(iso));
  const size = bytes => new Intl.NumberFormat(undefined, { style: 'unit', unit: 'megabyte', maximumFractionDigits: 0 }).format(bytes / 1e6);
  const ours = url => /^https:\/\/github\.com\/[\w-]+\/(squill|angelfish|butterflyfish|shoal)\/releases\//.test(url) ? url : null;

  function make(tag, props = {}, ...children) {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...children.filter(Boolean));
    return el;
  }
  function when(iso) {
    return make('time', { dateTime: iso, textContent: date(iso) });
  }
  function link(url, text, className = '') {
    return ours(url) && make('a', { href: url, textContent: text, className });
  }

  /* The file the big button gives: the small one for most phones if there is one, or else the only one. */
  const main = app => app.latest.phone && ours(app.latest.phone.url) ? app.latest.phone : app.latest;

  /* One line about the newest build */
  function checksum(files) {
    const sums = files.map(sum).filter(Boolean);
    return sums.length ? make('details', { className: 'release-check' },
      make('summary', { textContent: 'Check your download' }), ...sums.flat()) : null;
  }
  function sum({ sha256, url }) {
    if (!/^[0-9a-f]{64}$/.test(sha256)) return null;
    const file = url.split('/').pop();
    const code = make('code', { textContent: sha256 });
    const said = make('span', { className: 'release-said' });
    said.setAttribute('role', 'status');
    const copy = make('button', { type: 'button', textContent: 'Copy' });
    copy.setAttribute('aria-label', `Copy the SHA-256 of ${file}`);
    copy.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(sha256);
        said.textContent = 'Copied';
      } catch {
        // No clipboard here: select it, ready to copy by hand.
        getSelection().selectAllChildren(code);
        said.textContent = 'Selected, ready to copy';
      }
      setTimeout(() => { said.textContent = ''; }, 4000);
    });
    return [
      make('p', { textContent: `The SHA-256 of ${file} should be exactly this:` }),
      code,
      make('div', { className: 'release-copy' }, copy, said)];
  }
  function fill(el, app, slug) {
    const { build, date: iso, url } = app.latest;
    if (!ours(url)) return;
    const file = main(app);
    const bytes = file.size;
    const parts = [make('span', { textContent: `Build ${build}` }), when(iso), make('span', { textContent: size(bytes) })];
    if (!list) {
      const more = make('a', { href: new URL(`news.html#${slug}`, root).href, textContent: 'What’s new' });
      more.setAttribute('aria-label', `What’s new in ${app.name}`);
      parts.push(more);
    }
    el.replaceChildren(...parts.flatMap((part, i) => i ? [' · ', part] : [part]));
    el.classList.add('release-line');
    el.hidden = false;
    const every = file !== app.latest && make('p', { className: 'release-every' },
      'This one is for most phones. If it won’t install, ',
      link(url, `get the one for every device (${size(app.latest.size)})`), '.');
    const extra = [every, checksum(every ? [file, app.latest] : [file])].filter(Boolean);
    // A paragraph can't hold these, so they go straight after it.
    el.localName === 'p' ? el.after(...extra) : el.append(...extra);
  }

  function show(slug, app) {
    for (const el of lines) if (el.dataset.release === slug) fill(el, app, slug);
    // The links in the page use a file name that always exists; swap in the newest build itself.
    for (const el of document.querySelectorAll('a[data-apk]')) {
      const url = el.dataset.apk === slug && ours(main(app).url);
      if (url) el.href = url;
    }
  }
  /* releases.json can be hours behind, as GitHub runs its schedule when it has time. So the home page asks
     GitHub itself, which already serves this page, and shows anything newer. If that fails, nothing changes. */
  function newest(apps) {
    for (const [slug, app] of Object.entries(apps)) {
      const [, owner] = app.latest.url.match(/^https:\/\/github\.com\/([\w-]+)\//) || [];
      if (!owner) continue;
      fetch(`https://api.github.com/repos/${owner}/${slug}/releases/latest`)
        .then(response => response.ok ? response.json() : null)
        .then(release => {
          const build = Number(/^build-(\d+)$/.exec(release?.tag_name)?.[1]);
          if (!(build > app.latest.build)) return;
          const file = old => {
            const found = old && release.assets.find(a => a.name === old.url.split('/').pop() && a.state === 'uploaded');
            return found && ours(found.browser_download_url)
              && { url: found.browser_download_url, size: found.size, sha256: (found.digest || '').replace(/^sha256:/, '') };
          };
          const every = file(app.latest);
          if (!every) return;
          show(slug, { ...app, latest: { ...every, build, date: release.published_at, page: release.html_url, phone: file(app.latest.phone) } });
        })
        .catch(() => {});
    }
  }

  /* The list on news.html */
  function entry(app, slug, note) {
    const items = make('ul', {}, ...note.items.map(item => make('li', {},
      item.title && make('strong', { textContent: item.body ? `${item.title}:` : item.title }),
      item.title && item.body && ' ',
      item.body && make('span', { textContent: item.body }))));
    const newest = note.build === app.latest.build;
    return make('article', { className: 'news-entry' },
      make('h3', {}, app.name, ' ', make('span', { className: 'news-build', textContent: `build ${note.build}` })),
      items,
      make('p', { className: 'news-links' },
        link(app.latest.url, newest ? `Download ${app.name}` : `Download the newest ${app.name}, build ${app.latest.build}`),
        link(note.page, `Build ${note.build} on GitHub`)));
  }
  function empty(app, slug) {
    const releases = app.latest.page.replace(/releases\/.*/, 'releases/');
    return make('div', { className: 'news-entry' },
      make('p', {}, `No notes for ${app.name} yet. The newest is build ${app.latest.build}, from `, when(app.latest.date), '.'),
      make('p', { className: 'news-links' },
        link(app.latest.url, `Download ${app.name}`), link(releases, `Every ${app.name} build on GitHub`)));
  }
  function news(apps) {
    const slugs = Object.keys(apps);
    const all = slugs
      .flatMap(slug => apps[slug].notes.map(note => ({ slug, note })))
      .sort((a, b) => b.note.date.localeCompare(a.note.date));
    const status = document.getElementById('news-status');
    const buttons = [...document.querySelectorAll('[data-filter]')];
    const wanted = () => { const slug = location.hash.slice(1); return Object.hasOwn(apps, slug) ? slug : ''; };

    function show(announce) {
      const slug = wanted();
      for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.filter === slug));
      const shown = all.filter(one => !slug || one.slug === slug);
      const out = [];
      let day = null, group = null;
      for (const one of shown) {
        if (date(one.note.date) !== day) {
          day = date(one.note.date);
          group = make('section', {}, make('h2', {}, when(one.note.date)));
          out.push(group);
        }
        group.append(entry(apps[one.slug], one.slug, one.note));
      }
      if (!shown.length && slug) out.push(empty(apps[slug], slug));
      list.replaceChildren(...out);
      if (announce) {
        status.textContent = `${shown.length} ${shown.length === 1 ? 'update' : 'updates'} for ${slug ? apps[slug].name : 'every app'}`;
      }
    }
    for (const button of buttons) button.addEventListener('click', () => {
      // Not location.hash: choosing a filter shouldn't fill up the Back button.
      history.replaceState(null, '', button.dataset.filter ? `#${button.dataset.filter}` : location.pathname + location.search);
      show(true);
    });
    addEventListener('hashchange', () => show(true));
    show(false);
    document.getElementById('news-filter').hidden = false;
  }

  fetch(new URL('releases.json', root), { cache: 'no-cache' })
    .then(response => { if (!response.ok) throw new Error(response.status); return response.json(); })
    .then(apps => {
      for (const slug of Object.keys(apps)) show(slug, apps[slug]);
      if (list) news(apps);
      else newest(apps);
    })
    .catch(error => console.warn('Couldn’t load the newest builds.', error));
})();
