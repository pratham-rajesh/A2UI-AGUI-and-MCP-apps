// Replays the recorded runs in data.js. Everything is inserted as text, never as markup.
(() => {
  'use strict';
  const REPO = 'https://github.com/pratham-rajesh/A2UI-AGUI-and-MCP-apps/tree/main/';
  const STEP_MS = 120;
  const $ = (id) => document.getElementById(id);
  const make = (tag, text) => {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    return el;
  };
  let current = null;
  let timer = null;

  // A run as a list of steps: log lines, with each screenshot where the log says it was saved.
  // Screenshots the log does not mention go at the end.
  function steps(lab) {
    const out = [];
    const seen = new Set();
    for (const line of lab.log) {
      out.push({ line });
      const shot = lab.shots.find((name) => line.includes(`runs/${lab.id}/${name}`));
      if (shot) {
        seen.add(shot);
        out.push({ shot });
      }
    }
    return out.concat(lab.shots.filter((name) => !seen.has(name)).map((shot) => ({ shot })));
  }

  function draw(step) {
    const box = $('replay');
    if (step.shot) {
      const figure = make('figure');
      const img = make('img');
      img.src = `shots/${current.id}/${step.shot}`;
      img.alt = `Screenshot ${step.shot} from the ${current.part} ${current.mode} run`;
      figure.append(img, make('figcaption', step.shot));
      box.append(figure);
      return;
    }
    let pre = box.lastElementChild;
    if (!pre || pre.tagName !== 'PRE') box.append((pre = make('pre')));
    pre.append(step.line + '\n');
  }

  function replay(animate) {
    clearInterval(timer);
    $('replay').replaceChildren();
    const queue = steps(current);
    if (!animate) return queue.forEach(draw);
    draw(queue.shift());
    timer = setInterval(() => (queue.length ? draw(queue.shift()) : clearInterval(timer)), STEP_MS);
  }

  function open() {
    current = window.LABS.find((lab) => '#' + lab.id === location.hash) ?? window.LABS[0];
    $('title').textContent = `${current.part}: ${current.mode}`;
    $('goal').textContent = current.goal;
    $('code').href = REPO + current.id;
    $('tests').textContent = current.tests;
    for (const link of $('menu').querySelectorAll('a')) {
      if (link.hash === '#' + current.id) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
    replay(false);
  }

  let part = null;
  for (const lab of window.LABS) {
    if (lab.part !== part) $('menu').append(make('h3', (part = lab.part)));
    const link = make('a', lab.mode);
    link.href = '#' + lab.id;
    $('menu').append(link);
  }
  $('play').addEventListener('click', () => replay(true));
  $('all').addEventListener('click', () => replay(false));
  window.addEventListener('hashchange', open);
  open();
})();
