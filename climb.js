// The homepage climb: three questions, three jumps, then the toolkit at the summit.
// Without JavaScript the first scene, the headline and every link still work.
(function () {
  const hero = document.querySelector('[data-climb]');
  if (!hero) return;
  const QUESTIONS = [
    { cue: 'Answer to jump. Three questions to the top.', ask: 'Solve for x.', math: 'x + 7 = 12', answers: ['4', '5', '19'], right: '5', yes: 'Yes. Take 7 from both sides and x = 5.', hint: 'Not quite. Take 7 away from both sides.' },
    { cue: 'Nice jump. Two more to the top.', figure: true, ask: 'Find the triangle’s area.', math: 'base 8, height 5', answers: ['13', '40', '20'], right: '20', yes: 'Yes. Half of 8 × 5 is 20.', hint: 'Close. 8 × 5 is the rectangle. The triangle is half of it.' },
    { cue: 'Last one. The summit is next.', ask: 'Solve for x.', math: '2x − 6 = 10', answers: ['8', '16', '2'], right: '8', yes: 'Yes. Add 6, then divide by 2. x = 8.', hint: 'Not yet. Add 6 to both sides, then divide by 2.' }
  ];
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const narrow = window.matchMedia('(max-width: 800px), (max-width: 1100px) and (orientation: portrait)');
  const find = name => hero.querySelector('[data-climb-' + name + ']');
  const world = find('world'), hero_ = find('character'), card = find('card');
  const form = find('form'), summit = find('summit'), label = find('label'), ask = find('ask'), math = find('math'), choices = find('choices'), say = find('say');
  const stages = [...hero.querySelectorAll('.climb-stage')];
  const skies = [...hero.querySelectorAll('.climb-sky')];
  const flags = [...hero.querySelectorAll('.climb-progress i')];
  const air = find('air');

  let step = 0;          // questions answered, which is also the ledge we stand on
  let camera = 0;        // the ledge the view is centred on; glides between whole numbers
  let spot = { x: 0, y: 0 };
  let busy = false;
  let poseTimer = 0;

  hero.classList.add('is-live');
  find('fallback').hidden = true;
  form.hidden = false;
  for (let i = 0; i < 14; i++) air.append(document.createElement('i'));
  // A picture that fails to load leaves a gap instead of its label.
  const drop = img => { img.style.visibility = 'hidden'; };
  world.addEventListener('error', event => drop(event.target), true);
  world.addEventListener('load', event => { event.target.style.visibility = ''; }, true);
  world.querySelectorAll('img').forEach(img => { if (img.complete && !img.naturalWidth) drop(img); });
  layout();
  showQuestion();
  arrive();
  new ResizeObserver(layout).observe(hero);
  new ResizeObserver(layout).observe(card);
  // Rest the falling leaves and snow when the climb is off screen.
  if ('IntersectionObserver' in window) new IntersectionObserver(entries => hero.classList.toggle('is-away', !entries[0].isIntersecting)).observe(hero);
  // The higher worlds are only needed after the first answer, so they wait for the page to finish.
  const fetchRest = () => { hero.classList.add('is-loaded'); hero.querySelectorAll('img[loading="lazy"]').forEach(img => { img.loading = 'eager'; }); };
  if (document.readyState === 'complete') fetchRest(); else window.addEventListener('load', fetchRest);

  choices.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button || busy || button.getAttribute('aria-disabled') === 'true') return;
    answer(button);
  });
  find('again').addEventListener('click', restart);

  function layout() {
    // On phones the card sits under the scene, so the ledge rests just above it.
    hero.style.setProperty('--card', card.offsetHeight + 'px');
    hero.style.setProperty('--copy', find('copy').getBoundingClientRect().bottom - hero.getBoundingClientRect().top + 'px');
    if (busy) return;
    spot = standing(step);
    camera = step;
    draw();
  }

  function standing(n) {
    const stage = stages[n], mark = stage.querySelector('.climb-spot');
    return { x: stage.offsetLeft + mark.offsetLeft, y: stage.offsetTop };
  }

  function draw() {
    const gap = stages[0].offsetTop - stages[1].offsetTop;
    world.style.transform = `translate3d(0, ${camera * gap}px, 0)`;
    hero_.style.transform = `translate3d(${spot.x}px, ${spot.y}px, 0)`;
    skies.forEach((sky, n) => {
      sky.style.opacity = n === 0 ? 1 : clamp((camera - n + 0.75) / 0.6);
      sky.style.transform = `translate3d(0, ${(Math.min(camera, 2.4) - n) * 5}%, 0) scale(1.16)`;
    });
  }

  // The character drops in once its picture is ready.
  async function arrive() {
    const body = hero_.firstElementChild;
    if (reduceMotion.matches || !body.animate) return;
    body.style.visibility = 'hidden';
    try { await body.firstElementChild.decode(); } catch {}
    body.style.visibility = '';
    if (busy || step) return;
    pose('jump');
    await body.animate([{ translate: '0 -90vh' }, { translate: '0 0' }], { duration: 620, delay: 250, fill: 'backwards', easing: 'cubic-bezier(.5,0,.9,.6)' }).finished;
    if (!busy && !step) land(0);
  }

  function clamp(n) { return Math.min(1, Math.max(0, n)); }

  function pose(name, forMs) {
    clearTimeout(poseTimer);
    hero_.dataset.pose = name;
    if (forMs) poseTimer = setTimeout(() => { hero_.dataset.pose = 'idle'; }, forMs);
  }

  function showQuestion() {
    const q = QUESTIONS[step];
    label.textContent = 'Try Sky Climb · ' + (step + 1) + ' of ' + QUESTIONS.length;
    ask.textContent = q.ask;
    math.textContent = q.math;
    find('figure').toggleAttribute('hidden', !q.figure);
    say.textContent = q.cue;
    say.className = 'climb-say';
    choices.replaceChildren(...q.answers.map(text => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = text;
      button.setAttribute('aria-label', (q.math.includes('x') ? 'x = ' : '') + text);
      return button;
    }));
  }

  async function answer(button) {
    const q = QUESTIONS[step];
    if (button.textContent !== q.right) {
      button.setAttribute('aria-disabled', 'true');
      button.classList.add('is-wrong');
      say.textContent = q.hint;
      say.className = 'climb-say is-hint';
      pose('oops', 1100);
      return;
    }
    busy = true;
    const hadFocus = card.contains(document.activeElement);
    button.classList.add('is-right');
    choices.querySelectorAll('button').forEach(b => b.setAttribute('aria-disabled', 'true'));
    say.textContent = q.yes;
    say.className = 'climb-say is-yes';
    flags[step].classList.add('is-done');
    await jump(step, step + 1);
    step += 1;
    hero.dataset.step = step;
    if (step === QUESTIONS.length) {
      pose('cheer');
      burst(spot, 22);
      form.hidden = true;
      summit.hidden = false;
      if (hadFocus) summit.querySelector('h2').focus({ preventScroll: true });
    } else {
      pose('cheer', 900);
      showQuestion();
      if (hadFocus) ask.focus({ preventScroll: true });
    }
    busy = false;
    layout();
  }

  function restart() {
    step = 0;
    hero.dataset.step = 0;
    flags.forEach(flag => flag.classList.remove('is-done'));
    stages.forEach((stage, n) => { stage.classList.remove('is-taken'); stage.classList.toggle('is-near', n === 0); });
    hero_.classList.remove('is-left');
    summit.hidden = true;
    form.hidden = false;
    pose('idle');
    showQuestion();
    layout();
    ask.focus({ preventScroll: true });
  }

  function jump(from, to) {
    const a = standing(from), b = standing(to);
    hero_.classList.toggle('is-left', b.x < a.x);
    stages[to].classList.add('is-near');
    if (reduceMotion.matches) {
      spot = b;
      camera = to;
      draw();
      land(to);
      return wait(900);
    }
    // On phones the view moves first, so the jump stays below the headline.
    const CROUCH = 170, FLIGHT = 780, CAMERA = narrow.matches ? 600 : 1050;
    const lift = narrow.matches ? 72 : Math.abs(a.y - b.y) * 0.32 + 60;
    hero_.classList.add('is-crouched');
    return new Promise(done => {
      let start = 0, landed = false;
      requestAnimationFrame(function frame(now) {
        start = start || now;
        const t = now - start;
        const fly = clamp((t - CROUCH) / FLIGHT);
        if (fly > 0 && !landed) { hero_.classList.remove('is-crouched'); if (hero_.dataset.pose !== 'jump') { pose('jump'); burst(a, 6); } }
        // Rise past the ledge, then drop onto it.
        spot = { x: a.x + (b.x - a.x) * ease(fly), y: a.y + (b.y - a.y) * fly - lift * 4 * fly * (1 - fly) };
        const pan = clamp((t - CROUCH) / CAMERA);
        camera = from + (to - from) * ease(pan);
        draw();
        if (fly === 1 && !landed) { landed = true; land(to); }
        if (pan < 1 || fly < 1) requestAnimationFrame(frame); else done();
      });
    });
  }

  function ease(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
  function wait(ms) { return new Promise(done => setTimeout(done, ms)); }

  function land(n) {
    stages[n].classList.add('is-taken');
    pose('cheer', 1000);
    if (!reduceMotion.matches) {
      hero_.classList.add('is-landing');
      setTimeout(() => hero_.classList.remove('is-landing'), 260);
    }
    burst(standing(n), 12);
  }

  function burst(at, count) {
    if (reduceMotion.matches || !world.animate) return;
    for (let i = 0; i < count; i++) {
      const bit = document.createElement('i');
      bit.className = 'climb-spark';
      bit.style.left = at.x + 'px';
      bit.style.top = at.y - 20 + 'px';
      world.append(bit);
      const angle = Math.PI * (1 + (i + 0.5) / count), reach = 70 + Math.random() * 120;
      const dx = Math.cos(angle) * reach, dy = Math.sin(angle) * reach;
      bit.animate([
        { transform: 'translate(-50%, -50%) scale(.4)', opacity: 1 },
        { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(1) rotate(120deg)`, opacity: 1, offset: 0.55 },
        { transform: `translate(calc(-50% + ${dx * 1.15}px), calc(-50% + ${dy + 70}px)) scale(.3) rotate(220deg)`, opacity: 0 }
      ], { duration: 850 + Math.random() * 350, easing: 'cubic-bezier(.2,.7,.4,1)' }).finished.finally(() => bit.remove());
    }
  }
})();
