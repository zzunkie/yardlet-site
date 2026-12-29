// Yardlet site: the sidebar and the title bar follow the answer in view, recordings play only while they are
// on screen, and the button on the first one pauses them all. Without this file the page is plain links and
// recordings that autoplay.
const turns = [...document.querySelectorAll('.turn')];
const links = new Map([...document.querySelectorAll('.tasks a.task[href^="#"]')].map((a) => [a.hash.slice(1), a]));
const titles = [...document.querySelectorAll('.jump-title')];
const jump = document.querySelector('.jump');

function select(turn) {
  for (const [id, link] of links) {
    if (id === turn.id) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
  const link = links.get(turn.id);
  if (link) for (const title of titles) title.textContent = link.textContent.trim();
}

if (turns.length) {
  // The current answer is the last one whose question has passed the upper third of the screen.
  let queued = false;
  const update = () => {
    queued = false;
    const line = innerHeight / 3;
    let current = turns[0];
    for (const turn of turns) if (turn.getBoundingClientRect().top <= line) current = turn;
    select(current);
  };
  addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(update); } }, { passive: true });
  addEventListener('resize', update);
  update();
}

if (jump) jump.addEventListener('click', (event) => { if (event.target.closest('a')) jump.open = false; });

const langSwitch = document.querySelector('.lang-switch');
if (langSwitch) {
  document.addEventListener('click', (event) => {
    if (langSwitch.open && !langSwitch.contains(event.target)) langSwitch.open = false;
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && langSwitch.open) langSwitch.open = false;
  });
}

const videos = [...document.querySelectorAll('.shot video')];
const button = document.querySelector('.pause');
const onScreen = new Map();
let paused = false;

function sync() {
  for (const video of videos) {
    if (!video.currentSrc) continue;
    if (paused || onScreen.get(video) === false) video.pause();
    else video.play().catch(() => {});
  }
}

if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) onScreen.set(entry.target, entry.isIntersecting);
    sync();
  });
  videos.forEach((video) => observer.observe(video));
}

if (button && videos.length && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
  button.hidden = false;
  const playLabel = button.dataset.labelPlay || 'Play';
  const pauseLabel = button.dataset.labelPause || 'Pause';
  button.addEventListener('click', () => {
    paused = !paused;
    button.setAttribute('aria-pressed', String(paused));
    button.querySelector('.label').textContent = paused ? playLabel : pauseLabel;
    sync();
  });
}

// Copy buttons beside the Homebrew command. They show only where the clipboard can be written.
if (navigator.clipboard) {
  for (const copy of document.querySelectorAll('button.copy[data-copy]')) {
    copy.hidden = false;
    const copyLabel = copy.dataset.labelCopy || 'Copy';
    const copiedLabel = copy.dataset.labelCopied || 'Copied';
    const fallbackLabel = copy.dataset.labelFallback || 'Select and copy';
    copy.addEventListener('click', async () => {
      if ((copy.dataset.copy || '').includes('brew install')) trackAction('copy_brew');
      try {
        await navigator.clipboard.writeText(copy.dataset.copy);
        copy.textContent = copiedLabel;
      } catch {
        copy.textContent = fallbackLabel;
      }
      setTimeout(() => { copy.textContent = copyLabel; }, 1600);
    });
  }
}

// Copy buttons on the blog's code blocks.
if (navigator.clipboard) {
  for (const copy of document.querySelectorAll('.code .copy')) {
    copy.hidden = false;
    const copyLabel = copy.dataset.labelCopy || 'Copy';
    const copiedLabel = copy.dataset.labelCopied || 'Copied';
    const fallbackLabel = copy.dataset.labelFallback || 'Select and copy';
    copy.addEventListener('click', async () => {
      const code = copy.closest('.code').querySelector('pre code');
      try {
        await navigator.clipboard.writeText(code.innerText);
        copy.textContent = copiedLabel;
      } catch {
        copy.textContent = fallbackLabel;
      }
      setTimeout(() => { copy.textContent = copyLabel; }, 1600);
    });
  }
}

// Lightweight first-party conversion counter (no cookies, no third-party requests, tab-only sessionStorage).
function normalizePath(pathname) {
  if (!pathname || pathname === '/index.html') return '/';
  if (pathname.endsWith('/index.html')) return pathname.slice(0, -'index.html'.length);
  return pathname;
}

function initAttribution() {
  const page = normalizePath(location.pathname);
  const params = new URLSearchParams(location.search);
  const rawUtm = (params.get('utm_source') || '').trim().toLowerCase();
  const utm = /^[a-z0-9._-]{1,32}$/.test(rawUtm) ? `utm:${rawUtm}` : '';

  let refHost = '';
  if (document.referrer) {
    try {
      const ref = new URL(document.referrer);
      const h = ref.hostname.toLowerCase().replace(/^(?:www\.|m\.|mobile\.)/, '');
      if (h && h !== 'yardlet.app' && !h.endsWith('.yardlet.app')) refHost = h;
    } catch {}
  }

  let src = utm || refHost || 'direct';
  let land = page;
  try {
    const savedSrc = sessionStorage.getItem('y_src');
    const savedLand = sessionStorage.getItem('y_land');
    if (utm) {
      sessionStorage.setItem('y_src', utm);
      sessionStorage.setItem('y_land', page);
      src = utm;
      land = page;
    } else if (savedSrc) {
      src = savedSrc;
      land = savedLand || page;
    } else {
      sessionStorage.setItem('y_src', src);
      sessionStorage.setItem('y_land', land);
    }
  } catch {}
  return { src, land, page };
}

const attribution = initAttribution();

function trackAction(action) {
  if (location.hostname !== 'yardlet.app') return;
  const body = JSON.stringify({
    e: action,
    s: attribution.src,
    l: attribution.land,
    p: normalizePath(location.pathname),
  });
  try {
    if (navigator.sendBeacon && navigator.sendBeacon('/_e', body)) return;
  } catch {}
  try {
    fetch('/_e', { method: 'POST', body, keepalive: true }).catch(() => {});
  } catch {}
}

function classifyLink(href) {
  if (!href) return null;
  if (href.startsWith('https://dl.yardlet.app/site/arm64')) return 'dl_arm64';
  if (href.startsWith('https://dl.yardlet.app/site/x86_64')) return 'dl_x86_64';
  if (href.startsWith('https://github.com/zzunkie/yardlet/releases/download/') && href.endsWith('.apk')) return 'dl_apk';
  if (href.startsWith('https://apps.apple.com/app/id6830269853')) return 'click_appstore';
  if (href.startsWith('https://github.com/zzunkie/yardlet')) return 'click_github';
  return null;
}

function handleLinkEvent(event) {
  if (event.type === 'auxclick' && event.button !== 1) return;
  const link = event.target && event.target.closest ? event.target.closest('a[href]') : null;
  if (!link) return;
  const action = classifyLink(link.getAttribute('href') || '');
  if (action) trackAction(action);
}

document.addEventListener('click', handleLinkEvent);
document.addEventListener('auxclick', handleLinkEvent);

// When embedded in an iframe on another site, keep home/blog reading inside the frame and open external,
// download, language, and standalone document links in a new tab.
let inFrame = false;
try {
  inFrame = window.self !== window.top;
} catch {
  inFrame = true;
}

if (inFrame) {
  document.addEventListener('click', (event) => {
    const link = event.target instanceof Element ? event.target.closest('a[href]') : null;
    if (!link || (link.protocol !== 'http:' && link.protocol !== 'https:')) return;
    const reads =
      link.origin === location.origin &&
      !link.hreflang &&
      !link.pathname.endsWith('.xml') &&
      (link.pathname.endsWith('/') || link.pathname.endsWith('/index.html') || link.pathname.includes('/blog/'));
    if (reads) {
      link.removeAttribute('target');
    } else {
      link.target = '_blank';
      const rel = new Set((link.getAttribute('rel') || '').split(/\s+/).filter(Boolean));
      rel.add('noopener');
      link.setAttribute('rel', [...rel].join(' '));
    }
  }, true);
}
