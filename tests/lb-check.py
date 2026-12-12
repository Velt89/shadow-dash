import asyncio, os, threading, http.server, functools, json
from playwright.async_api import async_playwright

ROOT = os.path.expanduser("~/workspace/cloud9-event-mini-game")
PORT = 8877

def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    httpd.serve_forever()

async def main():
    threading.Thread(target=serve, daemon=True).start()
    async with async_playwright() as p:
        exe = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
        browser = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        errors = []
        page = await browser.new_page(viewport={"width": 915, "height": 412}, has_touch=True)
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto(f"http://127.0.0.1:{PORT}/dead-stop.html")
        await page.wait_for_timeout(1500)

        # seed a booth board (today) so panels render populated, then reload
        await page.evaluate("""() => {
          const now = new Date().toISOString();
          const entries = [
            {id:'s1',name:'VLT',score:7250,mode:'SOLO',perfects:21,mapReads:6,date:now},
            {id:'s2',name:'AI·PRO',score:6734,mode:'DUEL·AI',perfects:22,mapReads:4,date:now},
            {id:'s3',name:'P1',score:6100,mode:'2P',perfects:18,mapReads:5,date:now},
            {id:'s4',name:'FOX',score:5492,mode:'SOLO',perfects:15,mapReads:3,date:now},
            {id:'s5',name:'ANA',score:4800,mode:'DUEL·AI',perfects:12,mapReads:2,date:now},
          ];
          localStorage.setItem('deadstop.lb.v1', JSON.stringify({v:1,entries}));
        }""")
        await page.reload()
        await page.wait_for_timeout(1500)
        print("seeded board:", await page.evaluate("() => window.__DS_LB().list().map(e=>e.name+':'+e.score+':'+e.mode)"))
        await page.screenshot(path="screenshots/lb-title-915x412.png")

        # cramped viewport: buttons + subtitles unobstructed
        await page.set_viewport_size({"width": 915, "height": 300})
        await page.wait_for_timeout(400)
        for bid in ("startBtn", "duelBtn", "humanBtn"):
            box = await page.eval_on_selector(f"#{bid}",
                "e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,display:getComputedStyle(e).display,text:e.textContent}}")
            inside = box["display"] != "none" and box["y"] >= 0 and box["y"] + box["h"] <= 300 and box["x"] + box["w"] <= 915
            print(f"cramped {bid}: '{box['text']}' in-viewport={inside}")
        await page.screenshot(path="screenshots/lb-title-915x300-cramped.png")
        await page.set_viewport_size({"width": 915, "height": 412})
        await page.wait_for_timeout(300)

        # solo run -> NEW BEST score screen + initials entry
        await page.click("#startBtn")
        await page.wait_for_timeout(300)
        await page.evaluate("""() => { const s = window.__DS_STATE();
          s.phase='play'; s.playT=74.9; s.score=9900; s.perfects=30; s.mapReads=9; s.kills=38; s.bestCombo=12; }""")
        await page.wait_for_timeout(600)
        print("phase after solo end:", await page.evaluate("() => window.__DS_STATE().phase"))
        print("initials visible:", await page.eval_on_selector("#initials", "e=>getComputedStyle(e).display"))
        print("initials label:", await page.eval_on_selector("#initialsLabel", "e=>e.textContent"))
        await page.screenshot(path="screenshots/lb-score-newbest.png")
        await page.fill("#initialsInput", "vlt")
        await page.click("#initialsSave")
        await page.wait_for_timeout(200)
        print("board top after initials save:", await page.evaluate(
            "() => window.__DS_LB().list().slice(0,2).map(e=>e.name+':'+e.score+':'+e.mode)"))
        # idle reset -> title with board
        await page.evaluate("() => { window.__DS_STATE().idleTime = 11; }")
        await page.wait_for_timeout(400)
        print("after idle reset phase:", await page.evaluate("() => window.__DS_STATE().phase"))

        # booth reset verification: 10 back-to-back sessions, mix solo/duel.
        # Scores auto-save as FOX/winner label; idle reset (fast-forwarded)
        # must return to title with no state leak each time.
        for i in range(10):
            if i % 2 == 0:  # solo
                await page.click("#startBtn")
                await page.wait_for_timeout(200)
                await page.evaluate(f"""() => {{ const s = window.__DS_STATE();
                  s.phase='play'; s.playT=74.9; s.score={1000 + i * 137}; s.perfects=5; s.mapReads=1; }}""")
                await page.wait_for_timeout(500)
                ph = await page.evaluate("() => window.__DS_STATE().phase")
            else:  # duel vs AI, human wins on time
                await page.click("#duelBtn")
                await page.wait_for_timeout(200)
                await page.click("#duelBtn")  # START DUEL
                await page.wait_for_timeout(200)
                await page.evaluate(f"""() => {{ const s = window.__DS_STATE();
                  s.players[0].score={2000 + i * 111}; s.players[1].score=900; s.playT=74.9; }}""")
                await page.wait_for_timeout(500)
                ph = await page.evaluate("() => window.__DS_STATE().phase + ' winner=' + window.__DS_STATE().winner")
            board = await page.evaluate("() => window.__DS_LB().list().map(e=>e.name+':'+e.score+':'+e.mode)")
            print(f"session {i+1}: end phase={ph} board[{len(board)}]={board[:3]}")
            # idle reset (entry screen included) -> title
            await page.evaluate("() => { window.__DS_STATE().idleTime = 11; }")
            await page.wait_for_timeout(400)
            st = await page.evaluate("""() => { const s = window.__DS_STATE();
              return {phase:s.phase, score:s.score, players:s.players===null,
                      initials:getComputedStyle(document.getElementById('initials')).display}; }""")
            print(f"  reset -> {st}")
            assert st["phase"] == "title" and st["score"] == 0 and st["players"], f"state leak session {i+1}"

        final = await page.evaluate("() => window.__DS_LB().list()")
        print("final board:", json.dumps(final))
        # persistence across reload
        await page.reload()
        await page.wait_for_timeout(1200)
        print("after reload board size:", await page.evaluate("() => window.__DS_LB().list().length"))
        await page.screenshot(path="screenshots/lb-title-final.png")
        print("console errors:", errors)
        await browser.close()

asyncio.run(main())
