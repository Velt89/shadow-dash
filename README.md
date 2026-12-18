# Shadow Dash: Dead Stop

**Watch the map. Stop in the ring.**

A 75-second booth mini game for the **Cloud9 x JetBrains: Sky's The Limit Hackathon 2026, Category 3 — Event Mini Game**. It trains the two skills that separate ranks in competitive games: **minimap awareness** and **counter-strafe discipline**.

A ping appears on the minimap before the drone is visible on the main screen. Tap the lane, your fox dashes with real momentum — then tap **BRAKE** to stop dead inside the golden ring. Stop quality is the shot: perfect = kill + combo, sloppy = spray miss. Hollow pings might be fakes. Three perfect stops earn a **flash** that blinds every drone on your side for 2 seconds. Survive 75 seconds, protect the crystal.

**▶ [Watch the demo video](https://youtu.be/XdIX1LD3o2Q)** · **Play:** https://velt89.github.io/shadow-dash/


## Modes

| Mode | Players | What happens |
|---|---|---|
| **START** | 1 player · solo | Defend the crystal for 75s. Map Reads (kills before the drone appears) score double. |
| **DUEL vs AI** | 1 player vs AI fox | Two crystals, one shared minimap. Your perfect stops send fake pings to the AI — and it falls for them. ROOKIE / PRO difficulty. |
| **2P HUMAN** | 2 players · 1 screen | Booth duel: left player gold, right player blue, simultaneous thumbs. Perfect stops send feint pings to your opponent. First crystal down loses. |


## How to play

1. **Watch the map** — solid ping = real drone, hollow = maybe fake.
2. **Tap the lane** — on the minimap or the roof. The fox dashes with momentum.
3. **Brake in the ring** — stop dead in the gold ring. Perfect stops build combo and charge your flash.

Touch, mouse, or keyboard (P1: `Q W E R` lanes, `Space` brake, `F` flash; 2P right player: arrow keys, `Enter` brake, `.` flash). Landscape phone or booth screen; portrait shows a rotate prompt.

## Booth features

- **Offline leaderboard** — top 10 stored locally (`localStorage`), tagged by mode, no Wi-Fi needed. Scores auto-save; top-10 players can add 3-letter initials. The attract screen shows **TODAY'S BEST**.
- **QR code** — "Scan to play on your phone", generated in-game from one `PLAY_URL` constant, no network.
- **Clean reset** — 10s idle auto-reset to the attract screen; verified over 10 back-to-back sessions.
- **Readable muted** — every cue is visual; music/SFX are a bonus layer with a mute button.


## Run it

No install, no server needed:

- **Play:** open `index.html` (or `dead-stop.html`) in any modern browser (single self-contained file, ~4.5 MB), or use the hosted demo link on the Devpost page.
- **Build from source:** `python3 tools/build_deadstop.py` — inlines `deadstop-assets.js`, `deadstop-audio.js`, and `patterns.json` into `dead-stop.template.html` to produce `dead-stop.html`.
- **Tests:** `node tests/dead-stop.test.mjs` (185 tests: solo, duel, AI opponent, leaderboard, QR, Junie patterns). Sims: `node tests/dead-stop-sim.mjs`, `node tests/dead-stop-duel-sim.mjs`.

## JetBrains tooling — Junie designed the enemy

The ping patterns are not random. **Junie** (JetBrains' coding agent, guided by `.junie/guidelines.md`) was given the real spawner constraints from the code — session length, lane count, confirm/fizzle timings, gap and feint-ratio ramps — and designed `patterns.json`: 29 named pattern tables across four phases (stair climbs teaching rotation, feint-then-real same-lane traps, cross-map baits, finale pincer blitzes), each with a written design intent. Junie self-validated the tables with its own constraint checker and ran the test suite before reporting; the tables were integrated unmodified behind a shuffle-bag spawner with a random fallback. The full, honest workflow log — including connection failures and fixes — is in [AI_SHOWCASE.md](AI_SHOWCASE.md).

## Tech notes

- Pure game logic separated from rendering, so bots, sims, and tests drive the exact code path humans play. The AI opponent uses the same input path as a human — no physics cheats; it reads pings after a human-like delay, brakes with timing error, earns flash, and can be fooled by feints.
- Brake physics tuned from phone playtests: two-phase bite + skid, stop-dead feel, perfect reachable at human reaction times (human-timing bot: 98% perfect/good).
- Painted original art (painterly dusk rooftops, navy fox with gold scarf; white/blue rival fox), sliced from generated sheets in `assets-src/` by `tools/slice_*.py`.
- Music is an original loop rendered from real sampled instruments, seamless-loop verified against a bar-line loudness gate.
- Play analytics via [GoatCounter](https://www.goatcounter.com): cookieless, no personal data, Do Not Track respected, counts only on the public site, and fails silently offline — booth play never depends on it. Events are aggregate only (mode started, score bucket, win/lose).

## Credits & licensing

- Code, game design, art direction: Filla Amer (Velt89). Ping pattern design: Junie (JetBrains), integrated unmodified.
- Music: original composition rendered with FluidR3 GM sampled instruments via the MIT-licensed [gleitz/midi-js-soundfonts](https://github.com/gleitz/midi-js-soundfonts) per-note samples.
- Artwork: original, generated for this entry. No Riot Games IP; names, characters, and assets are original.
- License: [MIT](LICENSE).
