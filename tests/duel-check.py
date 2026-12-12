import asyncio, os
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
        browser = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 915, "height": 412}, has_touch=True)
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto("http://127.0.0.1:8765/dead-stop.html")
        await page.wait_for_timeout(1400)
        await page.screenshot(path="screenshots/duel-title.png")
        print("title buttons:", await page.text_content("#startBtn"), "/", await page.text_content("#duelBtn"))

        # fresh path: tap 2P DUEL -> duel how-to
        await page.click("#duelBtn")
        await page.wait_for_timeout(400)
        print("after 2P DUEL tap:", await page.evaluate("() => window.__DS_STATE().phase"),
              "button:", await page.text_content("#duelBtn"))
        await page.screenshot(path="screenshots/duel-howto.png")

        # tap START DUEL -> duel play
        await page.click("#duelBtn")
        await page.wait_for_timeout(600)
        print("after START DUEL:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.phase + ' players=' + s.players.length; }"))
        print("brake buttons visible:", await page.evaluate(
            "() => [getComputedStyle(document.getElementById('brake1')).display,"
            "      getComputedStyle(document.getElementById('brake2')).display]"))

        # simultaneous dual inputs: two pointerdowns (distinct pointerIds) on
        # opposite canvas halves in the same tick -> both foxes dash
        await page.evaluate("""() => {
          const cv = document.getElementById('game');
          const r = cv.getBoundingClientRect();
          const mk = (id, cx, cy) => new PointerEvent('pointerdown', {
            pointerId: id, pointerType: 'touch', isPrimary: false, bubbles: true,
            clientX: r.left + cx / 1280 * r.width, clientY: r.top + cy / 720 * r.height });
          // P1 taps near own lane-1 ring (199,174); P2 near own lane-1 ring (1081,174)
          cv.dispatchEvent(mk(101, 199, 174));
          cv.dispatchEvent(mk(102, 1081, 174));
        }""")
        await page.wait_for_timeout(200)
        print("after dual lane taps:", await page.evaluate(
            "() => window.__DS_STATE().players.map(P => P.fox.state + '/lane' + P.fox.lane)"))

        # simultaneous BRAKE taps on both buttons
        await page.evaluate("""() => {
          const mk = (id) => new PointerEvent('pointerdown', {
            pointerId: id, pointerType: 'touch', isPrimary: false, bubbles: true });
          document.getElementById('brake1').dispatchEvent(mk(103));
          document.getElementById('brake2').dispatchEvent(mk(104));
        }""")
        await page.wait_for_timeout(150)
        print("after dual brake taps:", await page.evaluate(
            "() => window.__DS_STATE().players.map(P => P.fox.state)"))

        # keyboard: P1 Q lane, P2 ArrowUp lane (after foxes settle home)
        await page.evaluate("""async () => {
          const s = window.__DS_STATE();
          const sleep = ms => new Promise(r => setTimeout(r, ms));
          for (let i = 0; i < 160 && s.players.some(P => P.fox.state !== 'idle'); i++) await sleep(50);
        }""")
        await page.keyboard.press("q")
        await page.keyboard.press("ArrowUp")
        await page.wait_for_timeout(200)
        print("after keyboard Q + ArrowUp:", await page.evaluate(
            "() => window.__DS_STATE().players.map(P => P.fox.state + '/lane' + P.fox.lane)"))

        # photogenic frozen duel state vs mock: both foxes mid-slide into rings,
        # drones targeted, hollow pings both colors on shared map, combos up
        await page.evaluate("""() => {
          const s = window.__DS_STATE();
          window.__DS_FREEZE = true;
          s.time = 40; s.playT = 41;
          const setup = (P, lane, score, combo, hp, flash) => {
            P.score = score; P.combo = combo; P.bestCombo = combo; P.crystalHP = hp;
            P.flashCharges = flash; P.perfectsSinceFlash = 2;
            P.drones = [{ id: 500 + P.idx, lane, u: 0.66, speed: 90, alive: true, teach: false, blindT: 0 }];
            P.pings = [{ lane: (lane + 2) % 4, fake: true, teach: false, t: 0.4, confirmed: false, sentBy: 1 - P.idx }];
            const ring = DS.ringPoint(lane, P.geom);
            const dx = ring.x - P.geom.home.x, dy = ring.y - P.geom.home.y;
            const len = Math.hypot(dx, dy);
            P.fox.x = ring.x - dx / len * 34; P.fox.y = ring.y - dy / len * 34;
            P.fox.dirx = dx / len; P.fox.diry = dy / len;
            P.fox.lane = lane; P.fox.state = 'slide'; P.fox.stateT = 0.05; P.fox.v = 380;
            P.lastStop = { quality: 'perfect', lane, mapRead: P.idx === 0 };
            P.lastStopT = s.time - 0.2;
            P.feintSentT = P.idx === 0 ? s.time - 0.2 : -9;
          };
          setup(s.players[0], 1, 12840, 6, 3, 1);
          setup(s.players[1], 1, 11950, 4, 4, 0);
        }""")
        await page.wait_for_timeout(200)
        await page.screenshot(path="screenshots/duel-gameplay.png")

        # winner screen: P1 wins on crystal
        await page.evaluate("""() => {
          const s = window.__DS_STATE();
          s.winner = 0; s.winReason = 'crystal'; s.phase = 'duelover'; s.idleTime = 0;
          s.players[1].crystalHP = 0;
          for (const P of s.players) { P.perfects = 9 - P.idx * 3; P.mapReads = 3 - P.idx; P.fox.state = 'hero'; }
        }""")
        await page.wait_for_timeout(200)
        await page.screenshot(path="screenshots/duel-winner.png")
        print("winner buttons:", await page.text_content("#duelBtn"), "/", await page.text_content("#soloBtn"))

        # rematch resets clean (unfreeze first)
        await page.evaluate("() => { window.__DS_FREEZE = false; }")
        await page.click("#duelBtn")
        await page.wait_for_timeout(400)
        print("after REMATCH:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.phase + ' scores=' +"
            " s.players.map(P => P.score) + ' hp=' + s.players.map(P => P.crystalHP); }"))

        # back out to solo title via duelover -> SOLO
        await page.evaluate("""() => {
          const s = window.__DS_STATE();
          s.winner = 1; s.winReason = 'time'; s.phase = 'duelover'; s.idleTime = 0;
        }""")
        await page.wait_for_timeout(200)
        await page.click("#soloBtn")
        await page.wait_for_timeout(300)
        print("after SOLO:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.mode + '/' + s.phase; }"))
        await page.click("#startBtn")
        await page.wait_for_timeout(300)
        print("solo restart:", await page.evaluate("() => window.__DS_STATE().phase"))

        print("ERRORS", errors if errors else "none")
        await browser.close()

asyncio.run(main())
