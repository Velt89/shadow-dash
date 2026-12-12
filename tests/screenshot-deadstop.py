import asyncio, os
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
        browser = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto("http://127.0.0.1:8765/dead-stop.html")
        await page.wait_for_timeout(1400)
        await page.screenshot(path="screenshots/dead-stop-howto.png")

        # Deterministic photogenic state (frozen): fox mid-slide into the lane-1 ring,
        # targeted drone with reticle + searchlight, second drone approaching,
        # hollow ping on lane 3, combo x6, MAP READ badge up — mirrors the mock.
        await page.evaluate("""() => {
          const s = window.__DS_STATE();
          window.__DS_FREEZE = true;
          s.phase = 'play'; s.teachStep = 4;
          s.time = 40; s.playT = 57; s.score = 6840; s.combo = 6; s.bestCombo = 6;
          s.kills = 14; s.perfects = 9; s.mapReads = 3; s.crystalHP = 3;
          s.flashCharges = 2; s.lastMapReadT = s.time;
          s.drones = [
            { id: 1, lane: 1, u: 0.72, speed: 120, alive: true, teach: false, blindT: 0 },
            { id: 2, lane: 0, u: 0.30, speed: 120, alive: true, teach: false, blindT: 0 },
          ];
          s.pings = [{ lane: 3, fake: true, teach: false, t: 0.4, confirmed: false }];
          const ring = DS.ringPoint(1);
          const dx = ring.x - DS.CONFIG.HOME.x, dy = ring.y - DS.CONFIG.HOME.y;
          const len = Math.hypot(dx, dy);
          s.fox.x = ring.x - dx / len * 30; s.fox.y = ring.y - dy / len * 30;
          s.fox.dirx = dx / len; s.fox.diry = dy / len;
          // mid-bite: brake pose + paw sparks, short skid about to stop in the ring
          s.fox.lane = 1; s.fox.state = 'slide'; s.fox.stateT = 0.05; s.fox.v = 380;
          s.lastStop = { quality: 'perfect', lane: 1, mapRead: true };
          s.lastStopT = s.time - 2.0; // center banner faded; badge stays via lastMapReadT
        }""")
        await page.wait_for_timeout(150)
        await page.screenshot(path="screenshots/dead-stop-gameplay.png")
        state = await page.evaluate("""() => { const s = window.__DS_STATE();
          return {phase: s.phase, foxState: s.fox.state, foxLane: s.fox.lane, combo: s.combo,
                  drones: s.drones.map(d => ({lane: d.lane, u: +d.u.toFixed(2)})), hp: s.crystalHP, score: s.score}; }""")
        print("STATE", state)

        # score screen
        await page.evaluate("""() => { const s = window.__DS_STATE();
          s.phase = 'score'; s.cleared = true; s.crystalHP = 4; s.score += 400; }""")
        await page.wait_for_timeout(150)
        await page.screenshot(path="screenshots/dead-stop-score.png")

        # portrait rotate prompt
        page2 = await browser.new_page(viewport={"width": 412, "height": 915})
        page2.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page2.on("pageerror", lambda e: errors.append(str(e)))
        await page2.goto("http://127.0.0.1:8765/dead-stop.html")
        await page2.wait_for_timeout(900)
        await page2.screenshot(path="screenshots/dead-stop-rotate.png")
        rot = await page2.evaluate("() => getComputedStyle(document.getElementById('rotate')).display")
        print("ROTATE DISPLAY (portrait):", rot)

        print("ERRORS", errors if errors else "none")
        await browser.close()

asyncio.run(main())
