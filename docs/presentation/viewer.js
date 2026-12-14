(() => {
  'use strict';
  const slides = window.footballSlides;
  const deck = document.getElementById('deck');
  const jump = document.getElementById('jump');
  const notes = document.getElementById('notes');
  const escape = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let current = 0;
  slides.forEach((s, i) => {
    const article = document.createElement('article');
    article.className = `slide${s.cover ? ' cover' : ''}`;
    article.setAttribute('aria-label', `Slide ${i + 1}: ${s.title.replace(/\n/g, ' ')}`);
    article.innerHTML = `<p class="section">${escape(s.section)}</p><h1>${escape(s.title)}</h1><div class="content">${
      s.subtitle ? `<p class="subtitle">${escape(s.subtitle)}</p>` : ''
    }${s.flow ? `<div class="flows">${s.flow.map(f => `<div><p class="flow-label">${escape(f.label)}</p><div class="flow-steps">${f.steps.map((v, j) => `${j ? '<span class="arrow" aria-hidden="true">→</span>' : ''}<div class="step">${escape(v)}</div>`).join('')}</div></div>`).join('')}</div>` : ''}${
      s.columns ? `<div class="columns">${s.columns.map(c => `<div class="column"><h2>${escape(c.heading)}</h2>${c.lines.map(l => `<p>${escape(l)}</p>`).join('')}</div>`).join('')}</div>` : ''
    }${s.rows ? `<table class="${s.rows[0].length === 2 ? 'two' : ''}" aria-label="${escape(s.title)}"><tbody>${s.rows.map(r => `<tr>${r.map(v => `<td>${escape(v)}</td>`).join('')}</tr>`).join('')}</tbody></table>` : ''}${s.takeaway ? `<p class="takeaway">${escape(s.takeaway)}</p>` : ''}${i === slides.length - 1 ? '<div class="credit"><img src="../statsbomb-credit.png" alt="StatsBomb"><span>Historical events: StatsBomb Open Data<br>Result cross-check: Football-Data.co.uk</span></div>' : ''}</div><footer><span>${s.cover ? 'Step-by-step technical walkthrough and startup tutorial' : escape(s.sources.join(' · '))}</span><span>${s.cover ? '' : `${i + 1} / ${slides.length}`}</span></footer>`;
    deck.append(article);
    jump.add(new Option(`${i + 1}. ${s.title.replace(/\n/g, ' ')}`, String(i)));
  });
  function show(index, updateHash = true) {
    current = Math.max(0, Math.min(slides.length - 1, index));
    [...deck.children].forEach((el, i) => {
      el.classList.toggle('active', i === current);
      // Do not hide from accessibility APIs in print, where all slides are visible.
    });
    jump.value = String(current);
    document.getElementById('previous').disabled = current === 0;
    document.getElementById('next').disabled = current === slides.length - 1;
    const s = slides[current];
    notes.innerHTML = `<h2>Presenter notes</h2><p>${escape(s.notes)}</p><h2>Source locations in the repository</h2><ul class="sources">${s.sources.map(p => `<li>${escape(p)}</li>`).join('')}</ul><p class="sources">Detailed companions: <a href="../DATA_WALKTHROUGH.md">data walkthrough</a> and <a href="../STARTUP_TUTORIAL.md">startup tutorial</a>. Use ← / → to navigate, N for notes, F for full screen. All slides are available when printing.</p>`;
    document.getElementById('announcement').textContent = `Slide ${current + 1} of ${slides.length}: ${s.title}`;
    if (updateHash) history.replaceState(null, '', `#${current + 1}`);
  }
  function toggleNotes() {
    notes.hidden = !notes.hidden;
    document.getElementById('notes-toggle').setAttribute('aria-pressed', String(!notes.hidden));
  }
  async function fullscreen() {
    try { if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen(); }
    catch { document.getElementById('announcement').textContent = 'Full screen is unavailable. Use your browser full-screen shortcut.'; }
  }
  document.getElementById('previous').onclick = () => show(current - 1);
  document.getElementById('next').onclick = () => show(current + 1);
  document.getElementById('notes-toggle').onclick = toggleNotes;
  document.getElementById('fullscreen').onclick = fullscreen;
  document.getElementById('print').onclick = () => window.print();
  jump.onchange = () => show(Number(jump.value));
  document.addEventListener('keydown', e => {
    if (/SELECT|INPUT|TEXTAREA|BUTTON/.test(e.target.tagName) || e.altKey || e.ctrlKey || e.metaKey) return;
    if (['ArrowRight', 'PageDown', ' '].includes(e.key)) { e.preventDefault(); show(current + 1); }
    if (['ArrowLeft', 'PageUp'].includes(e.key)) { e.preventDefault(); show(current - 1); }
    if (e.key === 'Home') show(0);
    if (e.key === 'End') show(slides.length - 1);
    if (e.key.toLowerCase() === 'n') toggleNotes();
    if (e.key.toLowerCase() === 'f') fullscreen();
  });
  const fromHash = () => { const n = Number(location.hash.slice(1)); show(Number.isInteger(n) && n > 0 ? n - 1 : 0, false); };
  window.addEventListener('hashchange', fromHash);
  fromHash();
})();
