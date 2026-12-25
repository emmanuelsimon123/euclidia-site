// "Look inside": the real first page of each part of a lesson, from any link marked data-look.
// Without JavaScript the same link simply opens the picture of the student notes.
(function () {
  if (!('HTMLDialogElement' in window)) return;
  const LABEL = { notes: 'Student notes', teacher: 'Teacher notes', worksheet: 'Worksheet', key: 'Answer key' };
  // A kindergarten to 5th grade lesson names its own pages in data-pages.
  const YOUNG = { chart: 'Anchor chart', notes: 'Student notes', day2: 'Day 2 page', slides: 'Slides', practice: 'Practice page', play: 'Play page', teacher: 'Teacher page' };
  let dialog, page, image, title, about, buy, next, zoom, tabs, current, before;

  function build() {
    dialog = document.createElement('dialog');
    dialog.className = 'look';
    dialog.setAttribute('aria-labelledby', 'look-title');
    dialog.innerHTML = '<div class="look-bar"><h2 id="look-title"></h2><button type="button" class="look-close">Close <span aria-hidden="true">×</span></button></div>' +
      '<div class="look-page" tabindex="0" aria-label="Lesson page"><img alt="" width="800" height="1149"></div>' +
      '<div class="look-side"><div class="look-tabs" role="group" aria-label="Part of the lesson"></div>' +
      '<p class="look-about"></p>' +
      '<div class="look-foot"><button type="button" class="look-zoom">Zoom in</button><button type="button" class="look-next"></button><div class="look-buy"></div></div></div>';
    document.body.appendChild(dialog);
    page = dialog.querySelector('.look-page');
    image = dialog.querySelector('img');
    title = dialog.querySelector('h2');
    about = dialog.querySelector('.look-about');
    buy = dialog.querySelector('.look-buy');
    next = dialog.querySelector('.look-next');
    zoom = dialog.querySelector('.look-zoom');
    tabs = dialog.querySelector('.look-tabs');
    dialog.querySelector('.look-close').addEventListener('click', () => dialog.close());
    zoom.addEventListener('click', () => setZoom(!page.classList.contains('is-zoomed')));
    next.addEventListener('click', () => { const link = following(); if (link) open(link, current.key); });
    tabs.addEventListener('click', event => { const tab = event.target.closest('button'); if (tab) show(tab.dataset.key); });
    dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
    dialog.addEventListener('keydown', event => {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      if (page.classList.contains('is-zoomed')) return;
      const key = current.pages[current.pages.indexOf(current.key) + (event.key === 'ArrowRight' ? 1 : -1)];
      if (key) { event.preventDefault(); show(key); }
    });
    dialog.addEventListener('close', () => {
      document.documentElement.style.overflow = before;
      if (current.link.isConnected) current.link.focus({ preventScroll: true });
    });
  }

  function setZoom(on) {
    page.classList.toggle('is-zoomed', on);
    zoom.textContent = on ? 'Fit page' : 'Zoom in';
  }

  function show(key) {
    current.key = key;
    image.src = '/images/lessons/' + current.link.dataset.look + '/' + key + '.webp';
    image.alt = current.label[key] + ', page 1: ' + current.link.dataset.name;
    [...tabs.children].forEach(tab => tab.setAttribute('aria-pressed', String(tab.dataset.key === key)));
    page.scrollTop = 0;
    page.scrollLeft = 0;
  }

  // On a unit page and in search results the next lesson down the list is one click away.
  function following() {
    const list = [...document.querySelectorAll('.cur-lesson [data-look]')];
    const same = list.indexOf(current.link);
    const at = same !== -1 ? same : list.findIndex(link => link.dataset.look === current.link.dataset.look);
    return at === -1 ? null : list[at + 1] || null;
  }

  function open(link, key) {
    const young = Boolean(link.dataset.pages), label = young ? YOUNG : LABEL;
    const pages = young ? link.dataset.pages.split(' ') : Object.keys(LABEL);
    current = { link, pages, label };
    title.textContent = link.dataset.name;
    about.textContent = young ? 'Real pages from this lesson. The pages you download have no PREVIEW mark.'
      : 'This is page 1 of each part, exactly as it prints.';
    tabs.textContent = '';
    pages.forEach(name => {
      const tab = document.createElement('button');
      tab.type = 'button';
      tab.dataset.key = name;
      tab.textContent = label[name];
      tabs.append(tab);
    });
    buy.textContent = '';
    // Buy buttons come from the lesson's own row, so names and prices can never drift apart.
    const row = [...document.querySelectorAll('[data-buy]')].find(el => el.dataset.buy === link.dataset.look);
    if (row) row.querySelectorAll('a').forEach(a => buy.append(a.cloneNode(true)));
    if (link.dataset.more) {
      const more = document.createElement('a');
      more.className = 'cur-btn cur-btn-gold';
      more.href = link.dataset.more;
      more.textContent = link.dataset.moreLabel;
      if (more.hostname !== location.hostname) { more.target = '_blank'; more.rel = 'noopener'; }
      buy.append(more);
    }
    const after = following();
    next.hidden = !after;
    if (after) next.textContent = 'Next: ' + after.dataset.name + ' →';
    setZoom(false);
    show(pages.includes(key) ? key : pages[0]);
  }

  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-look]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    if (!dialog) build();
    open(link, link.dataset.page || 'notes');
    before = document.documentElement.style.overflow;
    document.documentElement.style.overflow = 'hidden';
    dialog.showModal();
    dialog.querySelector('.look-close').focus();
  });
})();
