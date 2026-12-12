import asyncio, os
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
        browser = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        errors = []

        # cramped viewport: all three title buttons visible + clickable
        page = await browser.new_page(viewport={"width": 915, "height": 300}, has_touch=True)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto("http://127.0.0.1:8765/dead-stop.html")
        await page.wait_for_timeout(1400)
        for bid in ("startBtn", "duelBtn", "humanBtn"):
            box = await page.eval_on_selector(
                f"#{bid}",
                "e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,display:getComputedStyle(e).display,text:e.textContent}}")
            inside = box["display"] != "none" and box["y"] >= 0 and box["y"] + box["h"] <= 300 and box["x"] + box["w"] <= 915
            print(f"cramped {bid}: {box['text']} visible-in-viewport={inside} y={box['y']:.0f} h={box['h']:.0f}")
        await page.screenshot(path="screenshots/ai-cramped-title.png")

        # fresh path: DUEL vs AI -> howto (diff picker) -> PRO -> START DUEL
        await page.click("#duelBtn")
        await page.wait_for_timeout(400)
        print("after DUEL vs AI tap:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.phase + ' vs=' + s.duelVs + ' diff=' + s.aiDiff; }"))
        await page.set_viewport_size({"width": 915, "height": 412})
        await page.wait_for_timeout(300)
        await page.screenshot(path="screenshots/ai-howto.png")
        await page.click("#proBtn")
        await page.wait_for_timeout(200)
        print("after PRO tap diff:", await page.evaluate("() => window.__DS_STATE().aiDiff"))
        await page.click("#duelBtn")  # START DUEL
        await page.wait_for_timeout(400)
        print("duel started:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.phase + ' vs=' + s.duelVs + ' diff=' + s.aiDiff; }"))
        print("brake buttons (P1,P2):", await page.evaluate(
            "() => [getComputedStyle(document.getElementById('brake1')).display,"
            "      getComputedStyle(document.getElementById('brake2')).display]"))

        # P1 plays alone (lane taps + brake via keyboard); AI must play P2 itself.
        # Right-half tap must be ignored (AI's side).
        for i in range(28):
            st = await page.evaluate(
                "() => { const s = window.__DS_STATE(); const P = s.players[0];"
                " return { phase: s.phase, fox: P.fox.state,"
                "          lane: P.drones.length ? [...P.drones].sort((a,b)=>b.u-a.u)[0].lane : -1,"
                "          aiKills: s.players[1].kills, aiScore: s.players[1].score,"
                "          aiFox: s.players[1].fox.state }; }")
            if st["phase"] != "duel":
                break
            if st["fox"] in ("idle", "return") and st["lane"] >= 0:
                await page.keyboard.press(["q", "w", "e", "r"][st["lane"]])
            elif st["fox"] == "dash":
                await page.wait_for_timeout(320)
                await page.keyboard.press("Space")
            await page.wait_for_timeout(300)
        st = await page.evaluate(
            "() => { const s = window.__DS_STATE(); return { phase: s.phase,"
            " p1: s.players[0].score, ai: s.players[1].score, aiKills: s.players[1].kills,"
            " aiDashes: s.ai.stats.dashes, aiFox: s.players[1].fox.state }; }")
        print("after ~9s P1-only play:", st)
        await page.screenshot(path="screenshots/ai-gameplay.png")

        # right-half canvas tap ignored: P2 fox must not dash from it
        await page.evaluate("""() => {
          const cv = document.getElementById('game');
          const r = cv.getBoundingClientRect();
          cv.dispatchEvent(new PointerEvent('pointerdown', {
            pointerId: 77, pointerType: 'touch', isPrimary: false, bubbles: true,
            clientX: r.left + 1000 / 1280 * r.width, clientY: r.top + 300 / 720 * r.height }));
        }""")
        await page.wait_for_timeout(150)
        print("P2 fox after right-half tap (AI-driven only):",
              await page.evaluate("() => window.__DS_STATE().players[1].fox.state"))

        # fast-forward to winner screen, screenshot, rematch keeps mode+diff
        await page.evaluate("() => { window.__DS_STATE().playT = 74.9; }")
        await page.wait_for_timeout(600)
        print("winner screen:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.phase + ' winner=' + s.winner; }"),
            "button:", await page.text_content("#duelBtn"))
        await page.screenshot(path="screenshots/ai-winner.png")
        await page.click("#duelBtn")  # REMATCH
        await page.wait_for_timeout(400)
        print("after REMATCH:", await page.evaluate(
            "() => { const s = window.__DS_STATE(); return s.phase + ' vs=' + s.duelVs + ' diff=' + s.aiDiff"
            " + ' scores=' + s.players.map(P => P.score).join('/'); }"))

        print("console errors:", errors if errors else "none")
        await browser.close()

asyncio.run(main())
