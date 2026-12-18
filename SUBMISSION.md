# Devpost Submission — paste-ready (Shadow Dash: Dead Stop)

> Internal prep. TODO placeholders must be replaced before submitting. Deadline: Jan 12, 2027 11:00 PT (Jan 13, 02:00 WIB). Category: **3 — Event Mini Game**.

## Project name
Shadow Dash: Dead Stop

## Tagline
Watch the map. Stop in the ring. A 75-second booth game that trains minimap awareness and counter-strafe discipline.

## Links
- Play (demo): https://velt89.github.io/shadow-dash/
- Code repository: https://github.com/Velt89/shadow-dash
- Demo video (YouTube, ≤3 min, public): https://youtu.be/XdIX1LD3o2Q

## Description (features)

Shadow Dash: Dead Stop is a booth mini game built around the two skills that separate ranks in competitive games: reading the minimap and stopping dead to shoot accurately.

A ping appears on the minimap before the drone is visible on the main screen. Tap the lane and your fox dashes with real momentum; tap BRAKE to stop inside the golden ring. Stop quality is the shot — perfect stops kill and build combo, sloppy stops spray and miss. Hollow pings might be fakes, so rotating on every ping is a trap. Kills scored before the drone even appears ("Map Reads") pay double. Three perfect stops earn a flash that blinds every drone on your side for two seconds. Survive 75 seconds and protect the crystal.

Three modes, labeled plainly on the title screen: **START** (1 player solo), **DUEL vs AI** (1 player vs an AI fox that reads pings, brakes with human-like timing error, earns flash, and can be fooled by your feints), and **2P HUMAN** (2 players, 1 screen — a booth duel where perfect stops send fake pings to your opponent). Sessions run 75 seconds with an explicit 3-step how-to-play panel, so a stranger is playing within seconds.

Booth-ready by design: an **offline leaderboard** (top 10, stored locally, tagged by mode, arcade initials, no Wi-Fi), a **QR code** on the attract and score screens so spectators can play on their phones, a 10-second idle auto-reset between players, and fully visual cues so the game reads perfectly muted. Original painterly art, an original sampled-instrument music loop, touch/mouse/keyboard input, landscape phone or booth screen.

## Methodology

The game was built playtest-first on a real phone: every mechanic had to be taught in-game, feel right under a thumb, and survive a screenshot-vs-mock art check. Brake physics (two-phase bite + skid) came from a playtest verdict — "after brake it still slides more" — and was tuned until a human-timing bot (150–250 ms reactions) landed 98% perfect/good stops while a naive bot still died 18/20 runs. Difficulty is verified by simulation, not vibes: naive, human-like, and skilled bots play the exact code path humans do (pure logic separated from rendering), including duel win-rate tuning (human-like bot vs AI: 19–1 on ROOKIE, ~even on PRO).

Booth suitability was treated as a testable spec: 10 back-to-back sessions headless with leaderboard updates and idle resets, cramped-viewport checks (mobile browser chrome eating height) after a real phone screenshot caught buttons below the fold, QR decode verification, and a fresh-path end-to-end run with zero console errors. 185 automated tests cover solo, duel, the AI opponent, leaderboard, QR generation, and the Junie pattern tables.

## JetBrains tools used

- **Junie** (JetBrains' coding agent) designed the enemy. Guided by `.junie/guidelines.md`, Junie received the spawner's real constraints from the code (75s session, 4 lanes, 0.55s confirm / 1.4s feint-fizzle timings, gap and feint-ratio ramps, duel gap scaling) and produced `patterns.json`: 29 named ping-pattern tables across four phases — stair climbs that teach rotation, feint-then-real same-lane traps, cross-map baits, finale pincer blitzes — each with a written design intent, under hard validator bounds (gap feasibility, per-phase feint ratios, lane balance). Junie wrote its own Python constraint checker, self-validated ("ALL VALIDATIONS PASSED"), and ran the existing test suite before reporting. The tables were integrated **unmodified** behind a shuffle-bag spawner with a random fallback; balance sims before/after are recorded in the repo.
- **All Products Pack + AI Ultimate** licences covered Junie access for the build. This was a genuine first JetBrains workflow (survey answered honestly: no prior IDE/Air experience), documented end to end in `AI_SHOWCASE.md` — including the failures: Junie's first generation task failed twice on connection, and the Dec 12 retry failed again until TLS debugging showed the build VM's proxy CA had rotated and Junie's truststore held a stale CA. Fix, retry, and results are all logged.
- Honest split: game code, art pipeline, music rendering, tests, and integration were hand-built with AI assistance outside JetBrains tooling; the pattern design — the part players feel as "the enemy has a brain" — is Junie's, verified but unedited.

## Best AI-Powered Workflow Story (bonus text)

I had never used a JetBrains tool before this hackathon. The entry documents the whole first workflow in `AI_SHOWCASE.md`: licence activation, Junie CLI install, a secure-token connection, and then the part most write-ups skip — the failures. Junie's first real task (generating game layouts) authenticated, then died with "Connection failed" twice. TLS handshake debugging found the cause: the build VM's egress proxy re-signs TLS with its own CA, which Junie's bundled Java runtime didn't trust. Extending the truststore fixed the smoke test. When the game pivoted to Dead Stop and Junie was retried on the real task — designing the ping/feint pattern tables — it failed again the same way, because the proxy CA had rotated in the meantime. Re-importing the current CA fixed it, and Junie then did the best work in the project: 29 named pattern tables from the code's real constraints, self-validated with its own checker, test suite run before reporting, integrated unmodified. The lesson the log proves: an AI workflow you can trust is one where the agent validates its own output, the human verifies independently (185 tests, before/after balance sims), and the failures stay in the record instead of being edited out.

## Devpost gallery screenshots (upload in this order)
1. `screenshots/lb-title-915x412.png` — title, leaderboard, QR
2. `screenshots/dead-stop-gameplay.png` — solo gameplay
3. `screenshots/ai-gameplay.png` — duel vs AI, feint sent
4. `screenshots/duel-gameplay.png` — 2P same-screen
5. `screenshots/lb-score-newbest.png` — score screen, new best, initials

## Publish checklist
1. ~~Decide repo name and license~~ — `shadow-dash`, MIT.
2. ~~Fresh repo from current tree (no history)~~ — reference audio and proof renders excluded.
3. ~~Create public GitHub repo, push source + assets (`.junie/` included)~~.
4. ~~Enable GitHub Pages (main, root); `index.html` is the game~~.
5. ~~Set `PLAY_URL`, rebuild, re-verify QR decodes to the Pages URL~~.
6. ~~Record demo video per `VIDEO-SCRIPT.md`, upload public to YouTube (≤3 min)~~ — https://youtu.be/XdIX1LD3o2Q
7. Fill Devpost fields from this file, pick Category 3, submit before Jan 12, 2027 11:00 PT. **TODO**
