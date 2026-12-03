/* Click any picture on a project page to see it large.
   Click the large picture to zoom in further; drag or scroll to move around.
   Arrows / swipe move between pictures; Esc, X or a click on the dark area closes. */
(function () {
  var imgs = Array.prototype.slice.call(document.querySelectorAll('.shot:not(.flip) img'));
  // business cards: click (or Enter / Space) flips the card instead of zooming
  Array.prototype.forEach.call(document.querySelectorAll('.shot.flip'), function (card) {
    function flip() {
      var on = card.classList.toggle('flipped');
      card.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    card.addEventListener('click', flip);
    card.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); }
    });
  });
  if (!imgs.length) return;
  var box = document.createElement('div');
  box.className = 'lb';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-label', 'Enlarged picture');
  box.hidden = true;
  box.innerHTML =
    '<div class="lb-stage"><div class="lb-frame"><img class="lb-img" alt=""></div></div>' +
    '<button class="lb-btn lb-close" aria-label="Close">×</button>' +
    '<button class="lb-btn lb-prev" aria-label="Previous picture">‹</button>' +
    '<button class="lb-btn lb-next" aria-label="Next picture">›</button>' +
    '<p class="lb-count"></p>';
  document.body.appendChild(box);
  var stage = box.querySelector('.lb-stage'), big = box.querySelector('.lb-img'), frame = box.querySelector('.lb-frame');
  var count = box.querySelector('.lb-count'), i = 0, last = null;

  // All pictures of a page open at the same size: each is shown with the same area
  // as the smallest one, so a big picture never looks bigger than its neighbours.
  var dims = imgs.map(function () { return null; });
  imgs.forEach(function (im, n) {
    if (im.closest('.fit-contain')) return; // the logo keeps its own white square
    var pre = new Image();
    pre.onload = function () {
      dims[n] = [pre.naturalWidth, pre.naturalHeight];
      if (!box.hidden && n === i) fitSize();
    };
    pre.dataset.src = im.getAttribute('data-full') || im.currentSrc || im.src;
    im._pre = pre;
  });
  function preload() {
    imgs.forEach(function (im) { if (im._pre && !im._pre.src) im._pre.src = im._pre.dataset.src; });
  }
  function fitSize() {
    if (box.classList.contains('lb-logo') || !dims[i]) return;
    var cs = getComputedStyle(stage);
    // pictures open at 80% of the room available; on phones, the full screen width
    var phone = window.matchMedia('(max-width: 640px)').matches, room = phone ? 1 : 0.8;
    var W = (stage.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)) * room;
    var H = (stage.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)) * room;
    function fitted(d) { var f = Math.min(1, W / d[0], H / d[1]); return [d[0] * f, d[1] * f]; }
    var smallest = Infinity;
    dims.forEach(function (d) { if (d) { var s = fitted(d); smallest = Math.min(smallest, s[0] * s[1]); } });
    var mine = fitted(dims[i]);
    var k = phone ? 1 : Math.min(1, Math.sqrt(smallest / (mine[0] * mine[1])));
    big.style.width = Math.round(mine[0] * k) + 'px';
  }

  function show(n) {
    i = (n + imgs.length) % imgs.length;
    var src = imgs[i];
    big.src = src.getAttribute('data-full') || src.currentSrc || src.src;
    big.alt = src.alt;
    box.classList.toggle('lb-logo', !!src.closest('.fit-contain'));
    box.classList.remove('zoomed', 'no-zoom');
    big.style.width = frame.style.width = frame.style.height = '';
    fitSize();
    count.textContent = imgs.length > 1 ? (i + 1) + ' / ' + imgs.length : '';
  }
  function open(n) {
    last = document.activeElement;
    preload();
    show(n);
    box.hidden = false;
    document.documentElement.classList.add('lb-open');
    box.querySelector('.lb-close').focus();
  }
  function close() {
    box.hidden = true;
    document.documentElement.classList.remove('lb-open');
    if (last) last.focus();
  }
  function zoom(e) {
    var on = !box.classList.contains('zoomed');
    var logo = box.classList.contains('lb-logo');
    var r = (logo ? frame : big).getBoundingClientRect();
    var fx = e ? (e.clientX - r.left) / r.width : .5, fy = e ? (e.clientY - r.top) / r.height : .5;
    // never enlarge past the picture's real pixels, so it stays crisp
    var room = /\.svg($|\?)/i.test(big.src) ? 2.5 : big.naturalWidth / big.getBoundingClientRect().width; // vectors stay sharp
    if (on && room < 1.15) { box.classList.add('no-zoom'); return; }
    var scale = Math.min(room, 2.5);
    if (logo) frame.style.width = frame.style.height = on ? (r.width * scale) + 'px' : '';
    else big.style.width = on ? (r.width * scale) + 'px' : '';
    box.classList.toggle('zoomed', on);
    if (!on) fitSize();
    if (on) {
      stage.scrollLeft = fx * stage.scrollWidth - stage.clientWidth / 2;
      stage.scrollTop = fy * stage.scrollHeight - stage.clientHeight / 2;
    }
  }

  imgs.forEach(function (im, n) {
    var fig = im.closest('.shot.overlap') ? im : im.closest('.shot'); // layered shirts: each one opens on its own
    fig.tabIndex = 0;
    fig.setAttribute('role', 'button');
    fig.setAttribute('aria-label', 'Enlarge picture: ' + (im.alt || (n + 1)));
    fig.addEventListener('click', function () { open(n); });
    fig.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(n); }
    });
  });

  var moved = false, sx, sy, sl, st, down = false;
  frame.addEventListener('mousedown', function (e) {
    down = true; moved = false; sx = e.clientX; sy = e.clientY; sl = stage.scrollLeft; st = stage.scrollTop;
    e.preventDefault();
  });
  window.addEventListener('mousemove', function (e) {
    if (!down || !box.classList.contains('zoomed')) return;
    if (Math.abs(e.clientX - sx) + Math.abs(e.clientY - sy) > 4) moved = true;
    stage.scrollLeft = sl - (e.clientX - sx);
    stage.scrollTop = st - (e.clientY - sy);
  });
  window.addEventListener('mouseup', function () { down = false; });
  frame.addEventListener('click', function (e) { e.stopPropagation(); if (!moved) zoom(e); moved = false; });
  stage.addEventListener('click', function (e) { if (e.target === stage) close(); });
  box.querySelector('.lb-close').addEventListener('click', close);
  // past the first or last picture, the arrows carry on into the previous / next project
  var pn = document.querySelectorAll('.crumb-pn a');
  function step(d) {
    var t = i + d;
    if (t >= 0 && t < imgs.length) return show(t);
    var a = pn[d < 0 ? 0 : pn.length - 1];
    if (!a) return show((t + imgs.length) % imgs.length);
    location.href = a.href.split('#')[0] + (d < 0 ? '#zoom-last' : '#zoom-first');
  }
  box.querySelector('.lb-prev').addEventListener('click', function () { step(-1); });
  box.querySelector('.lb-next').addEventListener('click', function () { step(1); });
  if (location.hash === '#zoom-first' || location.hash === '#zoom-last') {
    open(location.hash === '#zoom-last' ? imgs.length - 1 : 0);
    history.replaceState(null, '', location.pathname + location.search);
  }
  document.addEventListener('keydown', function (e) {
    if (box.hidden) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft') step(-1);
    else if (e.key === 'ArrowRight') step(1);
  });
  // swipe between pictures on phones (only when not zoomed)
  var tx = null;
  stage.addEventListener('touchstart', function (e) { tx = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
  stage.addEventListener('touchend', function (e) {
    if (tx === null || box.classList.contains('zoomed')) return;
    var dx = e.changedTouches[0].clientX - tx;
    if (Math.abs(dx) > 50) step(dx < 0 ? 1 : -1);
    tx = null;
  }, { passive: true });
})();

/* Previous | Next: when a name wraps onto two lines, shrink its box to the text,
   so the line between the two names stays close to both */
(function () {
  var links = document.querySelectorAll('.crumb-pn a');
  if (!links.length) return;
  function fit() {
    links.forEach(function (a) {
      a.style.width = '';
      var r = document.createRange(); r.selectNodeContents(a);
      var rects = r.getClientRects();
      var lines = {};
      for (var k = 0; k < rects.length; k++) {
        var q = rects[k]; if (!q.width) continue;
        var t = Math.round(q.top), L = lines[t] || (lines[t] = [Infinity, -Infinity]);
        L[0] = Math.min(L[0], q.left); L[1] = Math.max(L[1], q.right);
      }
      var keys = Object.keys(lines);
      if (keys.length < 2) return; // one line: nothing to do
      var w = 0; keys.forEach(function (t) { w = Math.max(w, lines[t][1] - lines[t][0]); });
      a.style.width = Math.ceil(w) + 1 + 'px';
    });
  }
  fit();
  window.addEventListener('resize', fit);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
})();
