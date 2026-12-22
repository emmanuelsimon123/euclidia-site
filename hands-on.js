// Hands-on homepage demos: the draggable triangle and the answer key reveal.
// Without JavaScript the finished figure and the full worked answer stay on the page.
(function () {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const lab = document.querySelector('[data-triangle-lab]');
  const sheet = document.querySelector('[data-answer-lab]');
  if (lab) triangleLab(lab);
  if (sheet) answerLab(sheet);

  function triangleLab(figure) {
    // One grid square is one unit: 42 drawing units wide, with the origin at (112, 300).
    const UNIT = 42, X0 = 112, Y0 = 300;
    const START = { b: 8, h: 5, a: 0 };
    const LIMIT = { bMin: 2, bMax: 10, hMin: 2, hMax: 6 };
    const X = u => X0 + UNIT * u;
    const Y = u => Y0 - UNIT * u;
    const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
    const svg = figure.querySelector('svg');
    const part = name => svg.querySelector('.' + name);
    const sum = figure.querySelector('[data-lab-sum]');
    const note = figure.querySelector('[data-lab-note]');
    const restart = figure.querySelector('.diagram-replay');
    const hint = figure.querySelector('[data-lab-hint]');
    hint.textContent = 'Drag the gold corners';

    // goal holds whole units and drives every number shown. shown glides toward it.
    let goal = { ...START };
    let shown = { ...START, half: 1 };
    let touched = false;
    let frame = 0;
    let lastTime = 0;
    let nudges = [];

    // The area number sits in the wider half, clear of the dashed height line: 1 is right, -1 is left.
    const widerHalf = s => (s.b - s.a >= s.a ? 1 : -1);

    svg.setAttribute('role', 'group');
    figure.classList.add('is-live');
    const top = makeHandle('Top corner. Up and down change the height. Left and right slide it along.', LIMIT.hMin, LIMIT.hMax, 'vertical');
    const side = makeHandle('Right corner. Left and right change the base.', LIMIT.bMin, LIMIT.bMax, 'horizontal');
    const tag = make('g', { class: 'lab-tag', 'aria-hidden': 'true' });
    tag.append(make('rect', { x: 0, y: 0, width: 88, height: 32 }), make('text', { x: 44, y: 21, 'text-anchor': 'middle' }));
    tag.lastChild.textContent = 'Drag me';
    svg.append(tag);

    drag(top, p => ({ a: Math.round(p.x), h: Math.round(p.y) }));
    drag(side, p => ({ b: Math.round(p.x) }));
    keys(top, { ArrowUp: g => ({ h: g.h + 1 }), ArrowDown: g => ({ h: g.h - 1 }), ArrowLeft: g => ({ a: g.a - 1 }), ArrowRight: g => ({ a: g.a + 1 }) });
    keys(side, { ArrowUp: g => ({ b: g.b + 1 }), ArrowDown: g => ({ b: g.b - 1 }), ArrowLeft: g => ({ b: g.b - 1 }), ArrowRight: g => ({ b: g.b + 1 }) });

    // main.js hides this button when motion is reduced, but starting over is useful to everyone.
    const showRestart = () => { restart.hidden = false; };
    showRestart();
    reduceMotion.addEventListener('change', showRestart);
    restart.addEventListener('click', () => {
      stopNudge();
      touched = false;
      figure.classList.remove('is-touched');
      goal = { ...START };
      shown = { ...START, half: 1 };
      say('The triangle is always half of the rectangle.');
      render();
    });

    // Once the figure has drawn itself, slide the top corner to show that it moves.
    figure.addEventListener('animationend', event => {
      if (!event.target.closest('.math-result') || touched || reduceMotion.matches) return;
      stopNudge();
      nudges = [
        setTimeout(() => move({ a: 1 }), 500), setTimeout(() => move({ a: 2 }), 720), setTimeout(() => move({ a: 3 }), 940)
      ];
    });

    render();

    function make(name, attrs) {
      const node = document.createElementNS('http://www.w3.org/2000/svg', name);
      Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
      return node;
    }

    function makeHandle(label, min, max, orientation) {
      const g = make('g', { class: 'lab-handle', role: 'slider', tabindex: '0', 'aria-label': label, 'aria-valuemin': min, 'aria-valuemax': max, 'aria-orientation': orientation });
      g.append(make('circle', { class: 'lab-hit', r: 38 }), make('circle', { class: 'lab-pulse', r: 13 }), make('circle', { class: 'lab-ring', r: 21 }), make('circle', { class: 'lab-dot', r: 11 }));
      svg.append(g);
      g.addEventListener('focus', () => { if (g.matches(':focus-visible')) hint.textContent = 'Use the arrow keys'; });
      g.addEventListener('blur', () => { hint.textContent = 'Drag the gold corners'; });
      return g;
    }

    function stopNudge() { nudges.forEach(clearTimeout); nudges = []; }

    function begin() {
      stopNudge();
      touched = true;
      figure.classList.add('is-touched');
      figure.classList.remove('is-drawing');
    }

    function move(change) {
      const next = { ...goal, ...change };
      next.b = clamp(next.b, LIMIT.bMin, LIMIT.bMax);
      next.h = clamp(next.h, LIMIT.hMin, LIMIT.hMax);
      next.a = clamp(next.a, 0, next.b);
      const resized = next.b !== goal.b || next.h !== goal.h;
      if (!resized && next.a === goal.a) return;
      goal = next;
      const area = goal.b * goal.h / 2;
      say(resized
        ? 'Rectangle: ' + goal.b * goal.h + '. Triangle: ' + area + '. Always half.'
        : (touched ? 'You moved the top. ' : 'The top moved. ') + 'The area is still ' + area + '.');
      if (reduceMotion.matches) {
        shown = { ...goal, half: widerHalf(goal) };
        render();
      } else if (!frame) {
        lastTime = 0;
        frame = requestAnimationFrame(glide);
      }
    }

    function glide(time) {
      const step = lastTime ? 1 - Math.exp(-(time - lastTime) / 55) : 0.25;
      lastTime = time;
      const target = { ...goal, half: widerHalf(goal) };
      let moving = false;
      Object.keys(target).forEach(key => {
        const gap = target[key] - shown[key];
        if (Math.abs(gap) < 0.004) shown[key] = target[key];
        else { shown[key] += gap * step; moving = true; }
      });
      render();
      frame = moving ? requestAnimationFrame(glide) : 0;
    }

    function say(text) { note.textContent = text; }

    function render() {
      const { b, h, a, half } = shown;
      const area = goal.b * goal.h / 2;
      part('math-outline').setAttribute('d', `M${X(0)} ${Y(h)} H${X(b)} V${Y(0)} H${X(0)} Z`);
      part('math-shade').setAttribute('d', `M${X(a)} ${Y(h)} L${X(b)} ${Y(0)} H${X(0)} Z`);
      part('math-diagonal').setAttribute('d', `M${X(a)} ${Y(h)} L${X(b)} ${Y(0)}`);
      part('math-base').setAttribute('d', `M${X(a)} ${Y(h)} L${X(0)} ${Y(0)} H${X(b)}`);
      // The height line meets the base at a right angle. The mark turns inward at the right edge.
      const mark = Math.min(b, h) < 2.6 ? 11 : 18;
      const turn = b - a < 0.6 ? -mark : mark;
      part('math-height').setAttribute('d', `M${X(a)} ${Y(h)} V${Y(0)}`);
      part('math-height').style.opacity = a > 0.05 && b - a > 0.05 ? 1 : 0;
      part('math-square').setAttribute('d', `M${X(a)} ${Y(0) - mark} h${turn} v${mark}`);
      place(part('math-corner-top'), X(a), Y(h));
      place(part('math-corner-side'), X(b), Y(0));
      const result = part('math-result').querySelector('text');
      result.textContent = area;
      // Shrink the number until its top edge clears the slanted side. If it would be too small to
      // read, leave it out: the same number is always printed under the drawing.
      const tall = h * UNIT, wide = Math.max(a, b - a) * UNIT, foot = tall * 0.24;
      const perPixel = result.getComputedTextLength() / parseFloat(getComputedStyle(result).fontSize);
      let size = parseFloat(getComputedStyle(result.parentNode).fontSize);
      const across = () => wide * (1 - (foot + size * 0.72) / tall);
      while (size > 8 && size * perPixel > across() - 16) size -= 1;
      result.style.fontSize = size + 'px';
      result.style.visibility = size * svg.getScreenCTM().a < 16 ? 'hidden' : '';
      result.setAttribute('x', X(a) + half * across() / 2);
      result.setAttribute('y', Y(0) - foot);
      const base = part('label-base');
      base.setAttribute('x', X(b / 2));
      base.textContent = 'base = ' + goal.b;
      const height = part('label-height');
      height.setAttribute('x', 78);
      height.setAttribute('y', Y(h / 2));
      height.setAttribute('transform', `rotate(-90 78 ${Y(h / 2)})`);
      height.textContent = 'height = ' + goal.h;
      top.setAttribute('transform', `translate(${X(a)} ${Y(h)})`);
      side.setAttribute('transform', `translate(${X(b)} ${Y(0)})`);
      tag.setAttribute('transform', `translate(${X(a) + 24} ${Y(h) - 46})`);
      sum.innerHTML = `<span>½ × ${goal.b} × ${goal.h}</span> = <strong>${area}</strong> square units`;
      top.setAttribute('aria-valuenow', goal.h);
      top.setAttribute('aria-valuetext', `Height ${goal.h}, ${goal.a} from the left. Area ${area} square units.`);
      side.setAttribute('aria-valuenow', goal.b);
      side.setAttribute('aria-valuetext', `Base ${goal.b}. Area ${area} square units.`);
    }

    function place(circle, x, y) { circle.setAttribute('cx', x); circle.setAttribute('cy', y); }

    function drag(handle, read) {
      let grab = null;
      const at = event => {
        const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
        return { x: (p.x - X0) / UNIT, y: (Y0 - p.y) / UNIT };
      };
      handle.addEventListener('pointerdown', event => {
        if (event.button !== 0) return;
        event.preventDefault();
        begin();
        const p = at(event);
        const corner = handle === top ? { x: goal.a, y: goal.h } : { x: goal.b, y: 0 };
        grab = { x: corner.x - p.x, y: corner.y - p.y };
        handle.setPointerCapture(event.pointerId);
        handle.classList.add('is-held');
        handle.focus({ preventScroll: true, focusVisible: false });
      });
      handle.addEventListener('pointermove', event => {
        if (!grab) return;
        const p = at(event);
        move(read({ x: p.x + grab.x, y: p.y + grab.y }));
      });
      ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(name => handle.addEventListener(name, () => {
        grab = null;
        handle.classList.remove('is-held');
      }));
    }

    function keys(handle, actions) {
      handle.addEventListener('keydown', event => {
        const action = actions[event.key];
        if (!action || event.ctrlKey || event.metaKey || event.altKey) return;
        event.preventDefault();
        begin();
        move(action(goal));
      });
    }
  }

  function answerLab(root) {
    const button = root.querySelector('[data-answer-toggle]');
    const label = button.querySelector('span');
    root.classList.add('is-enhanced');
    button.hidden = false;
    button.addEventListener('click', () => {
      const open = root.classList.toggle('is-open');
      button.setAttribute('aria-expanded', String(open));
      label.textContent = open ? 'Back to the student page' : 'Show the answer key';
    });
  }
})();
