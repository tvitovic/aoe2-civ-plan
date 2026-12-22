// Made-up 4v4 so the screens can be seen without a live game.
const P = (profileId, name, civ, colorHex, team) => ({ profileId, name, civ, colorHex, team, status: 'player' });
export const DEMO_ID = 1;
export const demoMatch = () => ({
  matchId: -1, started: new Date(Date.now() - 95e3).toISOString(), mapName: 'Arabia', leaderboardName: 'Team Random Map', speedFactor: 1.7,
  players: [
    P(1, 'Ti', 'franks', '#3a7bff', 1), P(2, 'Saigrač 1', 'britons', '#ff3b30', 1), P(3, 'Saigrač 2', 'mongols', '#22d13a', 1), P(4, 'Saigrač 3', 'persians', '#ffe01a', 1),
    P(5, 'Protivnik 1', 'mayans', '#19e0e0', 2), P(6, 'Protivnik 2', 'hindustanis', '#c04be0', 2), P(7, 'Protivnik 3', 'georgians', '#a0a0a0', 2), P(8, 'Protivnik 4', 'khitans', '#ff8a1a', 2),
  ],
});
