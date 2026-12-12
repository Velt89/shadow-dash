import asyncio, os
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
        browser = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        # phone landscape
        page = await browser.new_page(viewport={"width": 915, "height": 412})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto("http://127.0.0.1:8765/dead-stop.html")
        await page.wait_for_timeout(1000)
        btn = await page.text_content("#startBtn")
        print("initial button:", btn)
        brake_label = await page.text_content("#brakeBtn")
        print("brake button label:", brake_label.strip())
        # real tap on START
        await page.click("#startBtn")
        await page.wait_for_timeout(300)
        st = await page.evaluate("() => window.__DS_STATE().phase")
        print("after START tap phase:", st)
        # real canvas taps: tap the pinged lane on the minimap (lane 0 = SW quadrant),
        # then real BRAKE button tap when the slide should start.
        await page.evaluate("""async () => {
          const s = window.__DS_STATE();
          const sleep = ms => new Promise(r => setTimeout(r, ms));
          for (let i = 0; i < 120 && s.teachStep < 1; i++) await sleep(50);
        }""")
        box = await page.evaluate("""() => { const r = document.getElementById('game').getBoundingClientRect();
          return {x: r.x, y: r.y, w: r.width, h: r.height}; }""")
        # minimap SW quadrant center in canvas coords: MAP x16 y518 size186 -> (60, 640)
        await page.mouse.click(box["x"] + 60 / 1280 * box["w"], box["y"] + 640 / 720 * box["h"])
        await page.wait_for_timeout(250)
        st = await page.evaluate("""() => { const s = window.__DS_STATE();
          return {foxState: s.fox.state, lane: s.fox.lane, teachStep: s.teachStep}; }""")
        print("after minimap lane tap:", st)
        # wait for brake moment, tap the real BRAKE button
        await page.evaluate("""async () => {
          const s = window.__DS_STATE();
          const sleep = ms => new Promise(r => setTimeout(r, ms));
          for (let i = 0; i < 200; i++) {
            if (s.fox.state === 'dash') {
              const ring = DS.ringPoint(s.fox.lane);
              const remain = (ring.x - s.fox.x) * s.fox.dirx + (ring.y - s.fox.y) * s.fox.diry;
              if (DS.slideDistance(s.fox.v) >= remain - 2) break;
            }
            await sleep(10);
          }
        }""")
        await page.click("#brakeBtn")
        await page.wait_for_timeout(900)
        st = await page.evaluate("""() => { const s = window.__DS_STATE();
          return {lastStop: s.lastStop, kills: s.kills, teachStep: s.teachStep, phase: s.phase}; }""")
        print("after BRAKE tap:", st)
        # skilled real-time play through teach into play
        await page.evaluate("""async () => {
          const s = window.__DS_STATE();
          const sleep = ms => new Promise(r => setTimeout(r, ms));
          for (let t = 0; t < 900; t++) {
            if (s.phase === 'play' && s.kills >= 4) break;
            if (s.phase === 'score') break;
            const drone = [...s.drones].sort((a, b) => b.u - a.u)[0];
            if ((s.fox.state === 'idle' || s.fox.state === 'return') && drone) window.__DS_LANE(drone.lane);
            else if (s.fox.state === 'dash') {
              const ring = DS.ringPoint(s.fox.lane);
              const remain = (ring.x - s.fox.x) * s.fox.dirx + (ring.y - s.fox.y) * s.fox.diry;
              if (DS.slideDistance(s.fox.v) >= remain - 2) window.__DS_ACT();
            }
            await sleep(16);
          }
        }""")
        st = await page.evaluate("""() => { const s = window.__DS_STATE();
          return {phase: s.phase, score: s.score, kills: s.kills, hp: s.crystalHP, flash: s.flashCharges}; }""")
        print("after play loop:", st)
        # force crystal death -> score -> restart via real button
        await page.evaluate("""async () => { const s = window.__DS_STATE(); s.crystalHP = 1;
          const sleep = ms => new Promise(r => setTimeout(r, ms));
          for (let i = 0; i < 300 && s.phase !== 'score'; i++) {
            if (s.drones[0]) s.drones[0].u = 0.999;
            await sleep(50);
          } }""")
        await page.wait_for_timeout(400)
        st = await page.evaluate("() => window.__DS_STATE().phase")
        print("phase after crystal hit:", st)
        await page.click("#startBtn")
        await page.wait_for_timeout(300)
        st = await page.evaluate("""() => { const s = window.__DS_STATE();
          return {phase: s.phase, hp: s.crystalHP, score: s.score}; }""")
        print("after restart tap:", st)
        print("ERRORS", errors if errors else "none")
        await browser.close()

asyncio.run(main())
