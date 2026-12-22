import { watch, searchPlayers, sides } from './feed.js';
import { demoMatch, DEMO_ID } from './demo.js';

const $app = document.getElementById('app');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(`civplan-${k}`)); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(`civplan-${k}`, JSON.stringify(v)); } catch { /* private mode */ } },
};
const D = await (await fetch('data/civs.json')).json();

// ---------- State ----------
let player = store.get('player');           // { id, name }
let feed = null, net = 'connecting';
let match = null, ended = false, opened = store.get('opened');
let screen = 'wait';                        // setup | wait | pick | plan
let view = null;                            // civ shown on the plan screen
let demo = false, page = 0, water = false;

// ---------- Small helpers ----------
const civIcon = (c, cls = 'civ') => (D.civs[c] ? `<img class="${cls}" src="img/civ/${c}.png" alt="">` : `<span class="${cls} noicon">?</span>`);
const unitIcon = (id) => `<img class="unit" src="img/unit/${id}.png" alt="" onerror="this.style.visibility='hidden'">`;
const techs = (ids) => ids.map((t) => D.techs[t]);
const missing = (l) => [...l.noU.map((u) => D.units[u]), ...techs(l.noT)];
const lost = (l) => l.noU.length + l.noT.length;
const isWater = (l) => l.g === 'Dock';
const myId = () => (demo ? DEMO_ID : player?.id);
const clock = () => {
  const s = Math.max(0, (Date.now() - Date.parse(match.started)) / 1000 * (match.speedFactor || 1.7));
  const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return `${h ? `${h}:${String(m).padStart(2, '0')}` : m}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
};
// Main army for the Plan card: the units that gain the most from the civ's own bonuses and the team bonuses.
// A direct boost counts 1; one against some targets, or cheaper, earlier or faster production, 0.5; sight 0.25.
// The civ's type and missing upgrades only separate units with similar gains. Trash units get their own row.
// Siege is listed only when something boosts it. Trebuchets never are, nearly everyone has them.
const weight = (t) => (/line of sight/.test(t) ? 0.25 : / vs\.? |^trains |upgrades$|^early|^free|^from |minimum range|gold per kill/.test(t) && !/doubled/.test(t) ? 0.5 : 1);
const gain = (l) => [...(l.up || []), ...(l.tu || []).map((b) => b.t)].reduce((n, t) => n + weight(t), 0);
const MINOR = [602, 215, 39]; // Arson, Squires, Husbandry
const SIEGE = 'Siege Workshop';
const TYPE = {
  Infantry: (l) => l.g === 'Barracks' || l.c === 'Infantry', Cavalry: (l) => (l.g === 'Stable' && l.k !== 'elephant') || l.c === 'Cavalry',
  Archer: (l) => l.k === 'archer' || l.c === 'Foot Archer', 'Cavalry Archer': (l) => l.k === 'cavarcher' || l.c === 'Mounted Archer',
  Camel: (l) => l.k === 'camel' || /Camel|Mameluke/.test(l.n), Elephant: (l) => /^el/.test(l.k) || /Elephant/.test(l.n),
  Gunpowder: (l) => ['handcannon', 'bbc', 'rocket'].includes(l.k) || /Gun/.test(l.c), Siege: (l) => l.g === SIEGE || /^Siege/.test(l.c),
};
const typical = (civ, l) => civ.type.replace('Foot Archer', 'Archer').split(' and ').some((t) => TYPE[t]?.(l));
const score = (civ, l) => gain(l) + 0.25 * typical(civ, l) + 0.1 * !!l.uu - 0.1 * (lost(l) - 0.5 * l.noT.filter((t) => MINOR.includes(t)).length);
const usable = (l) => l.uu || (!isWater(l) && !['treb', 'trac'].includes(l.k) && (l.g !== SIEGE || gain(l) >= 0.5)
  && l.noU.length <= (gain(l) >= 1 ? 1 : 0) && l.noT.length < (gain(l) >= 1 ? 4 : 3));
// Every land unit with its team boosts; `civs` are the civs whose team bonus applies (the same civ twice does not stack).
function army(civ, civs) {
  const tb = [...new Set(civs)].flatMap((c) => (D.civs[c]?.tb || []).map((b) => ({ ...b, c })));
  return [...civ.uu.filter((u) => u.main).map((u) => ({ ...u, top: u.id, noU: [], uu: true })), ...civ.lines]
    .map((l) => ({ ...l, trash: l.trash || l.up?.includes('no gold cost'), tu: tb.filter((b) => b.k.some((k) => (l.uu ? l.k.includes(k) : l.k === k))) }))
    .filter(usable).sort((a, b) => score(civ, b) - score(civ, a));
}
// The civ's own two strongest gains as text; team gains as small civ emblems, their text is in the team bonus list below.
const gains = (l) => {
  const own = (l.up || []).filter((t) => weight(t) >= 0.5).sort((a, b) => weight(b) - weight(a)).slice(0, 2).map(esc).join(', ');
  const from = [...new Set(l.tu.filter((b) => weight(b.t) >= 0.5).map((b) => b.c))];
  return [own, from.length ? `<span class="tm">tim ${from.map((c) => civIcon(c, 'mini')).join('')}</span>` : ''].filter(Boolean).join(' · ');
};
const unitName = (l) => l.n || D.units[l.top];

let lock = null;
async function keepAwake(on) {
  try {
    if (on && !lock) { lock = await navigator.wakeLock?.request('screen'); lock?.addEventListener('release', () => { lock = null; }); }
    if (!on) { await lock?.release(); lock = null; }
  } catch { /* not supported, or not https */ }
}

// ---------- Screens ----------
function setup(note = '') {
  $app.innerHTML = `<main class="setup">
    <h1>Civ Plan</h1>
    <p>Upiši svoj nick iz igre. Kad ti počne meč, ovdje se pojavi dugme sa planom za tvoju civilizaciju.</p>
    <form id="find"><input name="q" required minlength="2" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Nick ili profile ID" aria-label="Nick ili profile ID"><button>Nađi</button></form>
    <p class="note" role="status">${esc(note)}</p><div id="found"></div>
    ${links()}</main>`;
  const choose = (id, name) => { player = { id, name }; store.set('player', player); connect(); go('wait'); };
  document.getElementById('find').onsubmit = async (e) => {
    e.preventDefault();
    const q = e.target.q.value.trim(), out = document.getElementById('found'), say = document.querySelector('.note');
    if (/^\d{5,}$/.test(q)) { choose(Number(q), `#${q}`); return; }
    say.textContent = 'Tražim…'; out.innerHTML = '';
    try {
      const list = await searchPlayers(q);
      say.textContent = list.length ? 'Koji si ti?' : 'Nema igrača sa tim nickom. Provjeri kako je napisan u igri.';
      out.innerHTML = list.map((p) => `<button class="player" data-id="${p.profileId}" data-name="${esc(p.name)}"><b>${esc(p.name)}</b><span>${esc((p.country || '').toUpperCase())} · ${esc(p.games)} mečeva</span></button>`).join('');
      out.querySelectorAll('.player').forEach((b) => { b.onclick = () => choose(Number(b.dataset.id), b.dataset.name); });
    } catch {
      say.textContent = 'Pretraga trenutno ne radi. Sačekaj minut, ili upiši profile ID (broj iz adrese tvog profila na aoe2companion.com).';
    }
  };
}

const links = () => `<nav class="links"><button data-go="pick">Izaberi civilizaciju</button><button data-go="demo">Primjer meča</button>${player && screen !== 'setup' ? '<button data-go="setup">Promijeni nalog</button>' : ''}</nav>`;

function wait() {
  const me = match && !ended && sides(match, myId()).me;
  if (me) {
    const c = D.civs[me.civ];
    $app.innerHTML = `<main class="wait"><button id="big" class="ready" style="--me:${esc(me.colorHex)}">
      ${civIcon(me.civ, 'huge')}<strong>${c ? esc(c.name) : 'Meč je počeo'}</strong>
      <span>${esc(match.mapName)} · <span id="clock">${clock()}</span></span><em>Pokaži plan</em></button>${links()}</main>`;
    document.getElementById('big').onclick = () => { opened = match.matchId; store.set('opened', opened); view = c ? me.civ : null; page = 0; go(c ? 'plan' : 'pick'); };
  } else {
    const [t, s] = net === 'offline' ? ['Nema veze', 'Pokušavam ponovo. Dodirni za odmah.'] : ['Čekam meč', net === 'live' ? 'Javiću čim počne. Dodirni za provjeru.' : 'Povezujem se…'];
    $app.innerHTML = `<main class="wait"><button id="big" class="${net}"><i class="pulse"></i><strong>${t}</strong><span>${esc(player.name)}</span><em>${s}</em></button>${links()}</main>`;
    document.getElementById('big').onclick = () => feed?.refresh();
  }
}

function pick() {
  $app.innerHTML = `<main class="pick"><header><button class="back" data-go="wait" aria-label="Nazad">‹</button><h1>Izaberi civilizaciju</h1></header>
    <div class="civs">${Object.entries(D.civs).map(([k, c]) => `<button data-civ="${k}">${civIcon(k)}<span>${esc(c.name)}</span></button>`).join('')}</div></main>`;
}

const lineRow = (l) => {
  const miss = missing(l);
  const pips = Array.from({ length: l.tiers }, (_, i) => `<i class="${i < l.have ? 'on' : ''}"></i>`).join('');
  return `<li class="${miss.length ? (l.noU.length || miss.length > 2 ? 'weak' : 'near') : 'full'}">${unitIcon(l.top)}<div><b>${esc(D.units[l.top])}</b>${l.tiers > 1 ? `<span class="pips">${pips}</span>` : ''}
    ${l.up ? `<small class="up">${l.up.map(esc).join(', ')}</small>` : ''}${miss.length ? `<small>Nema: ${miss.map(esc).join(', ')}</small>` : ''}</div></li>`;
};
const bonusList = (list) => `<ul class="bonus">${list.map((b) => `<li>${esc(b.t)}</li>`).join('')}</ul>`;

function planPage(c, s) {
  const eco = c.bonuses.filter((b) => b.eco), mil = c.bonuses.filter((b) => !b.eco);
  const mates = s && view === s.me?.civ ? s.mates : [], all = army(c, [view, ...mates.map((p) => p.civ)]);
  const top = all.filter((l) => !l.trash).slice(0, mates.length ? 4 : 6), weak = all.filter((l) => l.trash); // everything on one phone screen
  return `${eco.length ? `<h2>Ekonomija</h2>${bonusList(eco)}` : ''}${mil.length ? `<h2>Vojska</h2>${bonusList(mil)}` : ''}
    <h2>Glavne jedinice</h2><ul class="top">${top.map((l) => `<li class="${lost(l) ? 'near' : 'full'}">${unitIcon(l.top)}<div><b>${esc(unitName(l))}</b>${l.uu || gains(l) ? `<small class="up">${[l.uu ? '<i>unique</i>' : '', gains(l)].filter(Boolean).join(' · ')}</small>` : ''}${lost(l) ? `<small>bez ${missing(l).map(esc).join(', ')}</small>` : gains(l) ? '' : '<small>sve nadogradnje</small>'}</div></li>`).join('')}</ul>
    ${weak.length ? `<p class="trash"><b>Trash:</b> ${weak.map((l) => `<span class="${lost(l) ? 'near' : 'full'}">${esc(unitName(l))}</span>`).join(', ')}</p>` : ''}
    <h2>Team bonus</h2><ul class="team${mates.length ? ' tight' : ''}"><li class="mine">${civIcon(view)}<div>${esc(c.team)}</div></li>
    ${mates.map((p) => `<li style="--c:${esc(p.colorHex)}">${civIcon(p.civ)}<div>${esc(D.civs[p.civ]?.team || 'Civilizacija je skrivena')}</div></li>`).join('')}</ul>`;
}

function unitsPage(c) {
  const lines = c.lines.filter((l) => isWater(l) === water);
  const has = new Set(c.lines.map((l) => l.k));
  const none = ['knight', 'camel', 'scout', 'cavarcher', 'mxbow', 'handcannon', 'bbc', 'eagle', 'ram', 'militia'].filter((k) => !has.has(k)).map((k) => D.lines[k].n);
  const groups = [...new Set(lines.map((l) => l.g))];
  return `<h2>Unique</h2><ul class="uniq">${c.uu.map((u) => `<li>${u.id ? unitIcon(u.id) : ''}<div><b>${esc(u.n)}</b> <span>${esc(u.c)}</span>${u.up ? `<small class="up">${u.up.map(esc).join(', ')}</small>` : ''}${u.noT.length ? `<small class="miss">Nema: ${techs(u.noT).map(esc).join(', ')}</small>` : ''}</div></li>`).join('')}
    ${c.ut.map((t) => `<li class="ut"><div><b>${esc(t.n)}</b> ${esc(t.t)}</div></li>`).join('')}</ul>
    <div class="seg" role="group" aria-label="Kopno ili voda"><button data-water="0" aria-pressed="${!water}">Kopno</button><button data-water="1" aria-pressed="${water}">Voda</button></div>
    ${groups.map((g) => `<h3>${esc(g)}</h3><ul class="lines">${lines.filter((l) => l.g === g).map(lineRow).join('')}</ul>`).join('')}
    ${!water && none.length ? `<p class="none">Ne postoji: ${none.map(esc).join(', ')}</p>` : ''}`;
}

function upgradesPage(c) {
  const no = new Set(c.no);
  return `<h2>Blacksmith</h2><table class="smith"><thead><tr><th></th><th>Feudal</th><th>Castle</th><th>Imperial</th></tr></thead><tbody>
    ${D.blacksmith.map(([n, ids]) => `<tr><th>${esc(n)}</th>${ids.map((t) => `<td class="${no.has(t) ? 'no' : ''}"><img src="img/tech/${t}.png" alt=""><span>${esc(D.techs[t].replace(/ Armor$/, ''))}</span></td>`).join('')}</tr>`).join('')}</tbody></table>
    <h2>Ostale nadogradnje</h2><ul class="groups">${D.groups.map(([n, ids]) => {
      const miss = ids.filter((t) => no.has(t));
      return `<li class="${miss.length ? '' : 'full'}"><b>${esc(n)}</b><span>${ids.length - miss.length}/${ids.length}</span><div>${miss.length ? `Nema: ${techs(miss).map(esc).join(', ')}` : 'Sve'}</div></li>`;
    }).join('')}</ul>`;
}

function teamsPage(s) {
  if (!s?.me) return '<p class="none">Igrači se vide kad je meč u toku.</p>';
  const row = (p, foe) => {
    const c = D.civs[p.civ];
    return `<li style="--c:${esc(p.colorHex)}"><button data-civ="${esc(p.civ)}" ${c ? '' : 'disabled'}>${civIcon(p.civ)}<div><b>${esc(c?.name || 'Skriveno')}</b> <span>${esc(p.name)}</span>
      <small>${c ? (foe ? `${esc(c.type)} · ${c.uu.map((u) => esc(u.n)).join(', ')}` : esc(c.team)) : ''}</small></div></button></li>`;
  };
  return `<h2>Tvoj tim</h2><ul class="players">${[s.me, ...s.mates].map((p) => row(p, false)).join('')}</ul>
    <h2>Protivnici</h2><ul class="players">${s.foes.map((p) => row(p, true)).join('')}</ul>`;
}

const TABS = ['Plan', 'Jedinice', 'Nadogradnje', 'Timovi'];
function plan() {
  const c = D.civs[view], s = match ? sides(match, myId()) : null, mine = s?.me?.civ === view;
  const color = mine ? s.me.colorHex : '#8fa398';
  $app.innerHTML = `<main class="plan" style="--me:${esc(color)}">
    <header>${s?.me && !mine && D.civs[s.me.civ] ? `<button class="back" data-civ="${esc(s.me.civ)}" aria-label="Nazad na moju civilizaciju">‹</button>` : '<button class="back" data-go="wait" aria-label="Nazad">‹</button>'}
      ${civIcon(view)}<div><h1>${esc(c.name)}</h1><p>${esc(c.type)}</p></div>
      ${match ? `<div class="game"><b id="clock">${ended ? 'Kraj' : clock()}</b><span>${esc(match.mapName)}</span></div>` : ''}</header>
    <div class="pages" id="pages">${[planPage(c, s), unitsPage(c), upgradesPage(c), teamsPage(s)].map((h, i) => `<section aria-label="${TABS[i]}">${h}</section>`).join('')}</div>
    <nav class="tabs">${TABS.map((t, i) => `<button data-page="${i}" aria-current="${i === page}">${t}</button>`).join('')}</nav></main>`;
  const box = document.getElementById('pages');
  box.scrollLeft = page * box.clientWidth;
  box.onscroll = () => {
    if (box.scrollWidth <= box.clientWidth + 4) return;
    const p = Math.round(box.scrollLeft / box.clientWidth);
    if (p !== page) { page = p; markTab(); }
  };
}
const markTab = () => document.querySelectorAll('.tabs button').forEach((b, i) => b.setAttribute('aria-current', i === page));

function go(to) {
  if (to === 'demo') { demo = true; match = demoMatch(); ended = false; to = 'wait'; }
  else if (to === 'wait' && screen === 'wait' && demo) { /* stay */ }
  else if (to === 'setup' || (to === 'wait' && screen === 'plan' && demo)) { demo = false; match = null; feed?.refresh(); }
  if (to === 'wait' && !player && !demo) to = 'setup';
  screen = to;
  ({ setup, wait, pick, plan })[to]();
  keepAwake(to === 'plan');
}

// ---------- Live feed ----------
function connect() {
  feed?.stop();
  if (!player) return;
  match = null; ended = false;
  feed = watch(player.id, {
    onState(s) { if (s === net) return; net = s; if (screen === 'wait' && !demo) wait(); },
    onMatch(m) {
      if (demo) return;
      const fresh = !match || ended || m.matchId !== match.matchId;
      const changed = fresh || JSON.stringify(m.players) !== JSON.stringify(match.players);
      match = m; ended = false;
      const name = sides(m, player.id).me?.name;
      if (name && name !== player.name) { player.name = name; store.set('player', player); }
      if (!changed) return;
      if (fresh && m.matchId === opened && screen === 'wait' && D.civs[sides(m, player.id).me?.civ]) { view = sides(m, player.id).me.civ; go('plan'); return; } // page was reloaded mid-game
      if (fresh && screen !== 'setup') { if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.([200, 100, 200]); go('wait'); return; }
      if (screen === 'wait') wait(); else if (screen === 'plan') plan();
    },
    onEnd(id) {
      if (demo || match?.matchId !== id) return;
      ended = true;
      if (screen === 'wait') wait(); else if (screen === 'plan') document.getElementById('clock').textContent = 'Kraj';
    },
  });
}

$app.addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.go) go(b.dataset.go);
  else if (b.dataset.civ) { view = b.dataset.civ; page = 0; go('plan'); }
  else if (b.dataset.page) { page = Number(b.dataset.page); const box = document.getElementById('pages'); box.scrollTo({ left: page * box.clientWidth }); markTab(); }
  else if (b.dataset.water) { water = b.dataset.water === '1'; const sec = document.querySelectorAll('#pages section')[1], y = sec.scrollTop; sec.innerHTML = unitsPage(D.civs[view]); sec.scrollTop = y; }
});
document.addEventListener('visibilitychange', () => { if (!document.hidden && screen === 'plan') keepAwake(true); });
setInterval(() => { const el = document.getElementById('clock'); if (el && match && !ended) el.textContent = clock(); }, 1000);

const url = new URLSearchParams(location.search);
if (/^\d+$/.test(url.get('id') || '')) { player = { id: Number(url.get('id')), name: `#${url.get('id')}` }; store.set('player', player); }
connect();
go(url.has('demo') ? 'demo' : 'wait');
