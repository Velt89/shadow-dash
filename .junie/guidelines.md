# Junie Guidelines — Shadow Dash: Dead Stop

## Project

Booth mini game for the Cloud9 x JetBrains: Sky's The Limit Hackathon 2026, Category 3 (Event Mini Game). Solo entry (Velt89). Deadline Jan 13, 2027, 02:00 WIB.

**One line:** Watch the map. Stop in the ring. A minimap ping precedes each drone; tap the lane to dash with momentum, tap BRAKE to stop dead in the golden ring — stop quality is the shot. Hollow pings may be feints. Three perfect stops earn a flash (blind own-side drones 2s). 75-second sessions, crystal defense.

## Modes (all shipped)

- **START** — 1 player solo.
- **DUEL vs AI** — 1 player vs AI fox (ROOKIE/PRO); two crystals, one shared minimap; perfect stops send feint pings to the opponent; the AI can fall for them.
- **2P HUMAN** — 2 players, 1 screen (booth duel, simultaneous touch).

Plus: offline localStorage leaderboard (top 10, mode-tagged, initials), in-game QR to the play URL, 10s idle auto-reset attract screen.

## Hard constraints

- **Session:** understood in seconds, full loop (title → how-to → play → score → reset) inside ~90 seconds. Explicit 3-step HOW TO PLAY panel before play.
- **Original IP only:** original names/art; no Riot Games assets or recreations.
- **Input:** touch + mouse + keyboard; landscape phone and booth screen; buttons must stay visible with mobile browser chrome present (test cramped viewports, e.g. 915×300).
- **Tech:** single self-contained HTML file (`dead-stop.html`) built from `dead-stop.template.html` by `python3 tools/build_deadstop.py`. No runtime network. Pure logic separated from rendering; AI/bots/tests use the same input path as humans.
- **Active play only:** spectator becomes player; no autoplay/watch-only phases.
- **Sound:** original sampled-instrument loop, seamless; no noise beds, no long pitch sweeps; SFX varied with pitch jitter; readable muted.

## Junie's role

- Designed `patterns.json` (29 ping/feint pattern tables, 4 phases) from the spawner's real constraints; self-validated with a constraint checker; integrated unmodified. See `AI_SHOWCASE.md` for the full log, including failures.
- Future Junie tasks must respect: gap feasibility vs dash+brake time, per-phase feint ratios, lane balance, teach-phase gentleness; validate before reporting; run `node tests/dead-stop.test.mjs` (182 tests) and the sims after any balance change.

## Quality bar

- Human phone playtest is the decisive gate; screenshot-vs-mock art fidelity; mechanics taught in-game and forgiving; every skill described plainly with real numbers.
- Verify end-to-end on a fresh path (no saved state) before calling anything done.
- Log AI-assisted work in `AI_SHOWCASE.md` honestly, including rejected outputs and failures.
