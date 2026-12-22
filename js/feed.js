// The player's own live game, from aoe2companion's ongoing-matches feed.
// With profile_ids the feed sends only that player's games (about 3 KB) and stays open:
// matchAdded when a game starts, matchRemoved when it ends.
const SOCKET = 'wss://socket.aoe2companion.com/listen?handler=ongoing-matches&profile_ids=';
const API = 'https://data.aoe2companion.com/api/profiles';
const MAX_AGE_H = 5; // older "ongoing" games crashed or were never reported

export function watch(profileId, { onMatch, onEnd, onState }) {
  let ws, timer, wait = 2000, closed = false;
  const games = new Map();
  const newest = () => [...games.values()].sort((a, b) => Date.parse(b.started) - Date.parse(a.started))[0] || null;

  function open() {
    clearTimeout(timer);
    onState('connecting');
    const sock = ws = new WebSocket(SOCKET + profileId);
    let first = true;
    sock.onmessage = (msg) => {
      if (sock !== ws) return;
      wait = 2000;
      const had = new Set(games.keys());
      if (first) games.clear(); // the first message is the full current state
      first = false;
      for (const ev of JSON.parse(msg.data)) {
        const id = ev.data?.matchId;
        if (ev.type === 'matchRemoved') games.delete(id);
        else if (ev.data?.players && !ev.data.finished && Date.now() - Date.parse(ev.data.started) < MAX_AGE_H * 3600e3) games.set(id, ev.data);
      }
      onState('live');
      for (const id of had) if (!games.has(id)) onEnd(id);
      const m = newest();
      if (m) onMatch(m);
    };
    sock.onclose = () => {
      if (closed || sock !== ws) return;
      onState('offline');
      timer = setTimeout(open, wait);
      wait = Math.min(wait * 2, 30000);
    };
  }
  const again = () => { const old = ws; ws = null; old?.close(); open(); };
  // Phones suspend the socket while the screen is off.
  const onShow = () => { if (!document.hidden && ws?.readyState !== WebSocket.OPEN) again(); };
  document.addEventListener('visibilitychange', onShow);
  open();
  return {
    refresh: again,
    stop() { closed = true; clearTimeout(timer); document.removeEventListener('visibilitychange', onShow); ws?.close(); },
  };
}

export async function searchPlayers(text) {
  const r = await fetch(`${API}?search=${encodeURIComponent(text)}&page=1`);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return (await r.json()).profiles.filter((p) => p.profileId > 0).slice(0, 8);
}

// A match seen from one player: me, my allies, the enemies.
export function sides(match, profileId) {
  const all = match.players.filter((p) => !p.status || p.status === 'player');
  const me = all.find((p) => p.profileId === profileId);
  const mates = me ? all.filter((p) => p !== me && me.team != null && p.team === me.team) : [];
  return { me, mates, foes: all.filter((p) => p !== me && !mates.includes(p)) };
}
