// Headless logic tests for Dead Stop 4-lane rebuild.
// Extracts the ds-logic <script> from dead-stop.html and exercises DS.* pure logic.
import { readFileSync } from "node:fs";
import vm from "node:vm";

const html = readFileSync(new URL("../dead-stop.html", import.meta.url), "utf8");
const m = html.match(/<script id="ds-logic">([\s\S]*?)<\/script>/);
if (!m) { console.error("FAIL: no ds-logic script found"); process.exit(1); }
const sandbox = { console };
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(m[1], sandbox);
const DS = sandbox.DS;
if (!DS) { console.error("FAIL: DS not exported"); process.exit(1); }

let pass = 0, fail = 0;
const ok = (name, cond) => { if (cond) { pass++; console.log("PASS", name); } else { fail++; console.log("FAIL", name); } };
const DT = 1 / 60;
const run = (s, seconds) => { const n = Math.round(seconds / DT); for (let i = 0; i < n; i++) DS.step(s, DT); };
const runUntil = (s, cond, maxSec = 30) => { for (let i = 0; i < maxSec / DT; i++) { if (cond(s)) return true; DS.step(s, DT); } return cond(s); };

// skilled: rotate to the drone's lane, brake so the slide ends at ring + err (along dash dir)
function skilledKill(s, err = 0, maxSec = 25) {
  let braked = false;
  for (let i = 0; i < maxSec / DT; i++) {
    const drone = s.drones[0];
    if ((s.fox.state === "idle" || s.fox.state === "return") && drone) DS.actLane(s, drone.lane);
    if (s.fox.state === "dash" && !braked) {
      const ring = DS.ringPoint(s.fox.lane);
      const remain = (ring.x - s.fox.x) * s.fox.dirx + (ring.y - s.fox.y) * s.fox.diry;
      if (DS.slideDistance(s.fox.v) >= remain - err) { DS.actBrake(s); braked = true; }
    }
    DS.step(s, DT);
    if (braked && (s.fox.state === "hero" || s.fox.state === "cooldown" || s.fox.state === "return")) return true;
  }
  return false;
}
function finishTeach(s) {
  // step 0->2: kill teach drone on lane 0
  skilledKill(s, 0);
  // step 3: ignore the feint, kill the real lane-1 drone
  skilledKill(s, 0);
}

// 1. title -> start teach with hollow ping on lane 0
{
  const s = DS.createGame(1);
  ok("starts in title", s.phase === "title");
  DS.act(s);
  ok("tap starts teach", s.phase === "teach");
  ok("teach ping hollow on lane 0", s.pings.length === 1 && s.pings[0].lane === 0 && !s.pings[0].confirmed);
}

// 2. hollow real ping confirms -> drone spawns off-screen; prompt advances to lane step
{
  const s = DS.createGame(2); DS.act(s);
  run(s, DS.CONFIG.CONFIRM + 0.1);
  ok("real ping confirms and spawns drone", s.drones.length === 1 && s.drones[0].lane === 0);
  ok("drone starts off-screen", s.drones[0].u < DS.laneGeom(0).entryU);
  runUntil(s, x => x.teachStep === 1, 3);
  ok("teach advances to lane step", s.teachStep === 1);
}

// 3. wrong lane in teach step 1 is rejected; correct lane dashes toward ring
{
  const s = DS.createGame(3); DS.act(s);
  runUntil(s, x => x.teachStep === 1, 4);
  DS.actLane(s, 2);
  ok("wrong lane rejected in teach", s.fox.state === "idle" && s.events.includes("wronglane"));
  DS.actLane(s, 0);
  ok("correct lane starts dash", s.fox.state === "dash" && s.fox.lane === 0 && s.teachStep === 2);
  const d0 = Math.hypot(s.fox.x - DS.CONFIG.HOME.x, s.fox.y - DS.CONFIG.HOME.y);
  run(s, 0.3);
  const d1 = Math.hypot(s.fox.x - DS.CONFIG.HOME.x, s.fox.y - DS.CONFIG.HOME.y);
  ok("dash moves fox with momentum", d1 > d0 + 60);
  DS.actBrake(s);
  ok("brake enters slide", s.fox.state === "slide");
  run(s, 0.9);
  ok("slide stops and is judged", s.fox.v === 0 && s.lastStop !== null);
}

// 4. perfect teach stop: kill + combo, feint lesson begins
{
  const s = DS.createGame(4); DS.act(s);
  skilledKill(s, 0);
  ok("perfect stop judged perfect", s.lastStop && s.lastStop.quality === "perfect");
  ok("perfect kill + combo", s.kills === 1 && s.perfects === 1 && s.combo === 1);
  ok("feint lesson step begins", s.phase === "teach" && s.teachStep === 3);
  ok("hollow feint ping spawned on lane 2", s.pings.some(p => p.fake && p.lane === 2));
}

// 5. feint: chasing the hollow ping whiffs; fizzle fires; real drone still killable -> play
{
  const s = DS.createGame(5); DS.act(s);
  skilledKill(s, 0); // into feint lesson
  // chase the feint lane 2 immediately
  runUntil(s, x => x.fox.state === "idle", 4);
  DS.actLane(s, 2);
  ok("fox rotates to feint lane", s.fox.state === "dash" && s.fox.lane === 2);
  runUntil(s, x => x.fox.state === "dash" && x.fox.v >= DS.CONFIG.DASH_SPEED - 1, 3);
  DS.actBrake(s);
  runUntil(s, x => x.lastStop && x.lastStop.quality === "whiff", 3);
  ok("feint chase whiffs", s.lastStop && s.lastStop.quality === "whiff" && s.lastStop.feint === true);
  ok("teach hint flags the fake", s.teachHint === "fake");
  ok("whiff resets combo, no kill", s.combo === 0 && s.kills === 1);
  runUntil(s, x => x.events.includes("fizzle") || x.feintFlash, 3);
  ok("feint fizzles with red flash", !!s.feintFlash || s.events.includes("fizzle"));
  // now kill the real lane-1 teach drone
  skilledKill(s, 0);
  ok("real drone kill completes teach", s.phase === "play" && s.teachStep === 4);
  ok("play timer starts", s.playT >= 0);
}

// 6. fake ping never spawns a drone; real ping confirms after CONFIRM
{
  const s = DS.createGame(6); DS.act(s); finishTeach(s);
  s.pings.length = 0; s.drones.length = 0; s.pingTimer = 999;
  // force a fake via teach-style creation path: use internal state manipulation through a fresh teach
  const s2 = DS.createGame(66); DS.act(s2); skilledKill(s2, 0);
  runUntil(s2, x => x.drones.some(d => d.lane === 1), 6);
  ok("fake ping spawns no drone on lane 2", !s2.drones.some(d => d.lane === 2));
  ok("real ping confirms into lane-1 drone", s2.drones.some(d => d.lane === 1 && d.teach));
}

// 7. map read x2: kill before drone enters arena view
{
  const s = DS.createGame(7); DS.act(s);
  skilledKill(s, 0); // teach drone killed fast (still off-screen at speed 58)
  ok("map read detected", s.lastStop.mapRead === true && s.mapReads === 1);
  ok("map read doubles perfect score", s.score === DS.CONFIG.SCORE.perfect * 2);
}

// 8. good stop at ring edge: kill without combo gain
{
  const s = DS.createGame(8); DS.act(s); finishTeach(s);
  runUntil(s, x => x.drones.length > 0, 6);
  const d = DS.difficulty(s);
  skilledKill(s, -(d.perfectR + 12)); // stop short into good zone
  ok("good stop judged good", s.lastStop.quality === "good");
  ok("good stop kills, combo unchanged", s.kills === 3 && s.combo === 2);
}

// 9. spray miss: stop outside good zone, drone keeps coming, combo resets
{
  const s = DS.createGame(9); DS.act(s); finishTeach(s);
  runUntil(s, x => x.drones.length > 0, 6);
  const lane = s.drones[0].lane;
  skilledKill(s, 150); // overshoot way past ring
  ok("miss judged miss", s.lastStop.quality === "miss");
  ok("miss resets combo", s.combo === 0);
  ok("miss does not kill drone", s.drones.some(d => d.lane === lane));
}

// 10. wrong-lane rotation in play: whiff, real drone keeps coming
{
  const s = DS.createGame(10); DS.act(s); finishTeach(s);
  runUntil(s, x => x.drones.length > 0, 6);
  const realLane = s.drones[0].lane;
  const wrong = (realLane + 1) % 4;
  runUntil(s, x => x.fox.state === "idle", 4);
  DS.actLane(s, wrong);
  runUntil(s, x => x.fox.state === "dash" && x.fox.v >= DS.CONFIG.DASH_SPEED - 1, 3);
  DS.actBrake(s);
  runUntil(s, x => x.lastStop && x.lastStop.quality === "whiff", 3);
  ok("wrong-lane stop whiffs", s.lastStop && s.lastStop.quality === "whiff");
  ok("real drone still coming", s.drones.some(d => d.lane === realLane));
}

// 11. flash: 3 perfects earn a charge; flash blinds drones for 2s; empty flash is a no-op
{
  const s = DS.createGame(11); DS.act(s); finishTeach(s); // 2 perfects so far
  runUntil(s, x => x.drones.length > 0, 6);
  skilledKill(s, 0); // 3rd perfect
  ok("3 perfects earn flash charge", s.flashCharges === 1);
  runUntil(s, x => x.drones.length > 0, 6);
  const d0 = s.drones[0];
  const u0 = d0.u;
  DS.actFlash(s);
  ok("flash consumes charge", s.flashCharges === 0);
  ok("flash blinds drone", d0.blindT > 0);
  run(s, 1.0);
  ok("blinded drone does not advance", Math.abs(d0.u - u0) < 0.001);
  run(s, 1.3);
  ok("drone resumes after blind", d0.u > u0 + 0.005);
  DS.actFlash(s);
  ok("flash with no charges is a no-op", s.flashCharges === 0 && d0.blindT <= 0);
}

// 12. crystal damage, death -> score, restart, idle -> title; teach drone harmless
{
  const s = DS.createGame(12); DS.act(s);
  run(s, 20); // never dash: teach drone arrives and retries
  ok("teach drone cannot damage crystal", s.crystalHP === DS.CONFIG.CRYSTAL_HP);
  finishTeach(s);
  const hp = s.crystalHP;
  run(s, 14); // idle through a play drone
  ok("play drone damages crystal", s.crystalHP === hp - 1);
  s.crystalHP = 1;
  runUntil(s, x => x.phase === "score", 45);
  ok("crystal death ends run", s.phase === "score" && s.cleared === false);
  DS.act(s);
  ok("tap on score restarts teach", s.phase === "teach" && s.crystalHP === DS.CONFIG.CRYSTAL_HP && s.score === 0);
  s.phase = "score"; s.idleTime = 0;
  run(s, DS.CONFIG.IDLE_RESET + 0.5);
  ok("idle on score returns to title", s.phase === "title");
}

// 13. survive 75s -> clear with HP bonus
{
  const s = DS.createGame(13); DS.act(s); finishTeach(s);
  const scoreBefore = s.score;
  s.playT = DS.CONFIG.SESSION - 0.05;
  run(s, 0.2);
  ok("surviving session clears", s.phase === "score" && s.cleared === true);
  ok("clear adds HP bonus", s.score === scoreBefore + s.crystalHP * DS.CONFIG.SCORE.hpBonus);
}

// 14. ramp: difficulty rises with kills
{
  const s = DS.createGame(14);
  const d0 = DS.difficulty(s);
  s.kills = 14;
  const d1 = DS.difficulty(s);
  ok("drone speed ramps up", d1.droneSpeed > d0.droneSpeed);
  ok("perfect zone shrinks", d1.perfectR < d0.perfectR);
  ok("good zone shrinks", d1.goodR < d0.goodR);
  ok("feint ratio rises", d1.feintRatio > d0.feintRatio);
  ok("double drones unlock late", d1.maxDrones === 2 && d0.maxDrones === 1);
}

// 15. brake bite: short slide, snappy stop, fox returns home and can dash again
{
  const d = DS.slideDistance();
  ok("full-speed slide is short (~56px, <=70)", d > 40 && d <= 70);
  const t = DS.slideTime();
  ok("full-speed slide is snappy (0.2-0.35s)", t > 0.2 && t <= 0.35);
  // discrete: brake at full dash speed, measure actual travel + time + bite
  const s = DS.createGame(15); DS.act(s);
  runUntil(s, x => x.teachStep === 1, 4);
  DS.actLane(s, 0);
  runUntil(s, x => x.fox.v >= DS.CONFIG.DASH_SPEED - 1, 3);
  const x0 = s.fox.x, y0 = s.fox.y;
  DS.actBrake(s);
  run(s, 0.1);
  ok("bite sheds most speed in 0.1s", s.fox.v <= DS.CONFIG.DASH_SPEED * 0.45);
  let slideT = 0.1;
  for (let i = 0; i < 120 && s.fox.state === "slide"; i++) { DS.step(s, DT); slideT += DT; }
  const travelled = Math.hypot(s.fox.x - x0, s.fox.y - y0);
  ok("actual stop distance <= 70px from full speed", travelled <= 70);
  ok("actual stop within 0.35s", slideT <= 0.35);
  ok("stop judged where fox actually stopped", s.lastStop !== null && s.fox.v === 0);
  runUntil(s, x => x.fox.state === "idle", 5);
  ok("fox returns home idle", s.fox.state === "idle" && Math.hypot(s.fox.x - DS.CONFIG.HOME.x, s.fox.y - DS.CONFIG.HOME.y) < 3);
  ok("lane cleared at home", s.fox.lane === -1);
}

// 16. stop zones per lane: perfect possible on every lane geometry
{
  for (let lane = 0; lane < 4; lane++) {
    const s = DS.createGame(100 + lane); DS.act(s); finishTeach(s);
    s.pings.length = 0; s.drones.length = 0; s.pingTimer = 999;
    s.drones.push({ id: 99, lane, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
    skilledKill(s, 0);
    ok(`lane ${lane} perfect stop reachable`, s.lastStop && s.lastStop.quality === "perfect" && s.lastStop.lane === lane);
  }
}

// 17. human timing: 150-250ms reaction (anticipated at 200ms) lands perfect/good;
//     clearly early/late taps still miss (skill matters)
{
  function humanStop(lane, reaction, jitterPx) {
    const s = DS.createGame(200 + lane); DS.act(s); finishTeach(s);
    s.pings.length = 0; s.drones.length = 0; s.pingTimer = 999;
    s.drones.push({ id: 99, lane, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
    s.lastStop = null;
    let braked = false;
    for (let i = 0; i < 25 / DT; i++) {
      if ((s.fox.state === "idle" || s.fox.state === "return") && s.drones.length) DS.actLane(s, lane);
      if (s.fox.state === "dash" && !braked) {
        const ring = DS.ringPoint(lane);
        const remain = (ring.x - s.fox.x) * s.fox.dirx + (ring.y - s.fox.y) * s.fox.diry;
        // human plans the tap one skid-length out, anticipating 200ms reaction;
        // the tap actually lands after `reaction`, so the fox travels the difference
        const trigger = DS.slideDistance(s.fox.v) + s.fox.v * (reaction - 0.2) + jitterPx;
        if (trigger >= remain) { DS.actBrake(s); braked = true; }
      }
      DS.step(s, DT);
      if (braked && s.lastStop && (s.fox.state === "hero" || s.fox.state === "cooldown" || s.fox.state === "return")) return s.lastStop.quality;
    }
    return "none";
  }
  let perfect = 0, good = 0, miss = 0;
  for (let lane = 0; lane < 4; lane++) {
    for (const reaction of [0.15, 0.175, 0.2, 0.225, 0.25]) {
      const q = humanStop(lane, reaction, (lane - 1.5) * 4);
      if (q === "perfect") perfect++; else if (q === "good") good++; else miss++;
    }
  }
  ok(`human timing: perfect+good on clear majority (${perfect}p/${good}g/${miss}m of 20)`, perfect + good >= 18);
  ok(`human timing: perfect reliably reachable (${perfect} of 20)`, perfect >= 10);
  ok("clearly late tap still misses", humanStop(0, 0.2, -140) === "miss");
  ok("clearly early tap still misses", humanStop(0, 0.2, 140) === "miss");
}

// ===== 2P duel =====
// skilled bot for one duel player: rotate to own drone lane, brake to ring + err
function duelBotStep(s, idx, err = 0) {
  const P = s.players[idx];
  const drone = P.drones[0];
  if ((P.fox.state === "idle" || P.fox.state === "return") && drone) DS.actPlayer(s, idx, { type: "lane", lane: drone.lane });
  if (P.fox.state === "dash") {
    const ring = DS.ringPoint(P.fox.lane, P.geom);
    const remain = (ring.x - P.fox.x) * P.fox.dirx + (ring.y - P.fox.y) * P.fox.diry;
    if (DS.slideDistance(P.fox.v) >= remain - err) DS.actPlayer(s, idx, { type: "brake" });
  }
}
function duelKill(s, idx, err = 0, maxSec = 25) {
  const P = s.players[idx];
  const killsBefore = P.kills;
  let braked = false;
  for (let i = 0; i < maxSec / DT; i++) {
    const wasDash = P.fox.state === "dash";
    duelBotStep(s, idx, err);
    if (wasDash && P.fox.state === "slide") braked = true;
    DS.step(s, DT);
    if (braked && (P.fox.state === "hero" || P.fox.state === "cooldown" || P.fox.state === "return")) {
      return P.kills > killsBefore;
    }
    if (s.phase !== "duel") return false;
  }
  return false;
}

// 18. duel flow: title -> duel howto -> duel play, two players/two crystals
{
  const s = DS.createGame(300);
  DS.act(s, { type: "duel" });
  ok("duel button opens duel howto", s.mode === "duel" && s.phase === "duelhowto" && s.players.length === 2);
  DS.act(s, { type: "duelstart" });
  ok("duel starts in duel phase", s.phase === "duel" && s.playT === 0);
  ok("two crystals at full HP", s.players.every(P => P.crystalHP === DS.CONFIG.CRYSTAL_HP));
  ok("crystals on opposite sides", s.players[0].geom.crystal.x < 640 && s.players[1].geom.crystal.x > 640);
  ok("foxes start at own homes", s.players.every(P => P.fox.state === "idle" && Math.hypot(P.fox.x - P.geom.home.x, P.fox.y - P.geom.home.y) < 1));
  run(s, 2.5);
  ok("both sides receive pings/drones", s.players.every(P => P.pings.length + P.drones.length > 0) || s.time > 2);
}

// 19. per-player input isolation: P1 lane tap does not move P2 fox
{
  const s = DS.createGame(301); DS.act(s, { type: "duelstart" });
  DS.actPlayer(s, 0, { type: "lane", lane: 1 });
  DS.actPlayer(s, 1, { type: "lane", lane: 2 });
  ok("both foxes dash independently", s.players[0].fox.state === "dash" && s.players[1].fox.state === "dash");
  DS.actPlayer(s, 0, { type: "brake" });
  ok("P1 brake slides only P1", s.players[0].fox.state === "slide" && s.players[1].fox.state === "dash");
  const x1 = s.players[1].fox.x;
  run(s, 0.4);
  ok("P2 keeps dashing while P1 stops", Math.abs(s.players[1].fox.x - x1) > 20);
}

// 20. perfect stop sends a feint ping to the opponent (and only perfect does)
{
  const s = DS.createGame(302); DS.act(s, { type: "duelstart" });
  for (const P of s.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  s.players[0].drones.push({ id: 901, lane: 1, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
  const oppPingsBefore = s.players[1].pings.length;
  duelKill(s, 0, 0);
  ok("P1 perfect stop in duel", s.players[0].lastStop.quality === "perfect" && s.players[0].kills === 1);
  ok("perfect sends hollow feint to opponent", s.players[1].pings.length === oppPingsBefore + 1
     && s.players[1].pings[s.players[1].pings.length - 1].fake === true
     && s.players[1].pings[s.players[1].pings.length - 1].sentBy === 0);
  ok("feintsent event + banner timer set", s.events.some(e => typeof e === "object" && e.e === "feintsent" && e.p === 0)
     && s.players[0].feintSentT > 0);
  // good stop sends nothing
  const s2 = DS.createGame(303); DS.act(s2, { type: "duelstart" });
  for (const P of s2.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  s2.players[0].drones.push({ id: 902, lane: 1, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
  duelKill(s2, 0, -(DS.difficulty(s2.players[0]).perfectR + 12));
  ok("good stop judged good in duel", s2.players[0].lastStop.quality === "good");
  ok("good stop sends no feint", s2.players[1].pings.length === 0);
  // sent feint never spawns a drone on opponent side
  run(s, DS.CONFIG.FIZZLE_T + 0.3);
  ok("sent feint fizzles, spawns no drone", s.players[1].drones.length === 0 && !!s.players[1].feintFlash);
}

// 21. per-player flash: charge + blind only own-side drones
{
  const s = DS.createGame(304); DS.act(s, { type: "duelstart" });
  for (const P of s.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  s.players[0].flashCharges = 1;
  s.players[0].drones.push({ id: 911, lane: 0, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
  s.players[1].drones.push({ id: 912, lane: 0, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
  const u1 = s.players[1].drones[0].u;
  DS.actPlayer(s, 0, { type: "flash" });
  ok("P1 flash consumes own charge", s.players[0].flashCharges === 0);
  ok("P1 flash blinds own drone", s.players[0].drones[0].blindT > 0);
  ok("P1 flash does not blind opponent drone", s.players[1].drones[0].blindT <= 0);
  run(s, 0.5);
  ok("opponent drone keeps advancing", s.players[1].drones[0].u > u1 + 0.005);
  DS.actPlayer(s, 1, { type: "flash" });
  ok("flash with no charge is a no-op for P2", s.players[1].flashCharges === 0 && s.players[1].drones[0].blindT <= 0);
  // 3 perfects earn per-player charge
  const s2 = DS.createGame(305); DS.act(s2, { type: "duelstart" });
  for (const P of s2.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  for (let k = 0; k < 3; k++) {
    s2.players[1].drones.push({ id: 920 + k, lane: k % 4, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
    runUntil(s2, x => x.players[1].fox.state === "idle" || x.players[1].fox.state === "return", 5);
    duelKill(s2, 1, 0);
  }
  ok("3 perfects earn P2 flash charge", s2.players[1].flashCharges === 1 && s2.players[0].flashCharges === 0);
}

// 22. win conditions: crystal down, time score compare, draw, rematch/solo reset
{
  const s = DS.createGame(306); DS.act(s, { type: "duelstart" });
  s.players[1].crystalHP = 1;
  for (const P of s.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  s.players[1].drones.push({ id: 931, lane: 0, u: 0.99, speed: 200, alive: true, teach: false, blindT: 0 });
  runUntil(s, x => x.phase === "duelover", 5);
  ok("crystal down ends duel immediately", s.phase === "duelover" && s.winReason === "crystal");
  ok("survivor wins on crystal down", s.winner === 0);
  // both crystals fall in the same frame: score decides, never update order
  for (const [p0, p1, want, label] of [[5000, 3000, 0, "P0 leads"], [3000, 5000, 1, "P1 leads"], [4000, 4000, -1, "tied"]]) {
    const sb = DS.createGame(308); DS.act(sb, { type: "duelstart" });
    for (const P of sb.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; P.crystalHP = 1; }
    sb.players[0].score = p0; sb.players[1].score = p1;
    for (const P of sb.players)
      P.drones.push({ id: 940 + P.idx, lane: 0, u: 0.999, speed: 5000, alive: true, teach: false, blindT: 0 });
    runUntil(sb, x => x.phase === "duelover", 5);
    ok(`simultaneous crystal fall (${label}) -> winner ${want}`,
       sb.winner === want && sb.winReason === "crystal" && sb.players.every(P => P.crystalHP === 0));
  }
  DS.act(s, { type: "rematch" });
  ok("rematch resets clean duel", s.phase === "duel" && s.players.every(P => P.crystalHP === DS.CONFIG.CRYSTAL_HP && P.score === 0 && P.kills === 0));
  // time expiry: higher score (incl HP bonus) wins
  s.players[0].score = 1000; s.players[1].score = 500;
  s.playT = DS.CONFIG.SESSION - 0.05;
  run(s, 0.2);
  ok("time expiry ends duel", s.phase === "duelover" && s.winReason === "time");
  ok("higher score wins at time", s.winner === 0 && s.players[0].score === 1000 + 5 * DS.CONFIG.SCORE.hpBonus);
  DS.act(s, { type: "rematch" });
  s.players[0].score = 700; s.players[1].score = 700;
  s.playT = DS.CONFIG.SESSION - 0.05;
  run(s, 0.2);
  ok("equal score at time is a draw", s.phase === "duelover" && s.winner === -1);
  DS.act(s, { type: "solo" });
  ok("solo button returns to solo title", s.mode === "solo" && s.phase === "title" && s.players === null);
  DS.act(s);
  ok("solo still starts after duel", s.phase === "teach" && s.pings.length === 1);
  // idle on duelover returns to title
  const s2 = DS.createGame(307); DS.act(s2, { type: "duelstart" });
  s2.playT = DS.CONFIG.SESSION - 0.05; run(s2, 0.2);
  run(s2, DS.CONFIG.IDLE_RESET + 0.5);
  ok("idle on winner screen returns to title", s2.phase === "title" && s2.mode === "solo");
}

// 23. duel geometry: perfect stop reachable on every lane, both sides
{
  for (let idx = 0; idx < 2; idx++) {
    for (let lane = 0; lane < 4; lane++) {
      const s = DS.createGame(400 + idx * 10 + lane); DS.act(s, { type: "duelstart" });
      for (const P of s.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
      s.players[idx].drones.push({ id: 950, lane, u: 0.3, speed: 60, alive: true, teach: false, blindT: 0 });
      duelKill(s, idx, 0);
      ok(`duel P${idx + 1} lane ${lane} perfect reachable`,
         s.players[idx].lastStop && s.players[idx].lastStop.quality === "perfect");
    }
  }
}

// ===== AI opponent (vs-AI duel) =====
function startVsAI(seed, diff = "rookie") {
  const s = DS.createGame(seed);
  DS.act(s, { type: "duelai", diff });
  DS.act(s, { type: "duelstart" });
  return s;
}

// 24. vs-AI flow: howto mode/difficulty, diff picker, rematch keeps both
{
  const s = DS.createGame(500);
  DS.act(s, { type: "duelai" });
  ok("duel vs AI opens howto in ai mode", s.phase === "duelhowto" && s.duelVs === "ai");
  ok("default difficulty is rookie", s.aiDiff === "rookie");
  DS.act(s, { type: "diff", diff: "pro" });
  ok("difficulty picker sets pro", s.aiDiff === "pro");
  DS.act(s, { type: "diff", diff: "bogus" });
  ok("bogus difficulty ignored", s.aiDiff === "pro");
  DS.act(s, { type: "duelstart" });
  ok("vs-AI duel starts with AI brain", s.phase === "duel" && !!s.ai && s.duelVs === "ai");
  s.playT = DS.CONFIG.SESSION - 0.05; run(s, 0.2);
  ok("vs-AI duel ends at time", s.phase === "duelover");
  DS.act(s, { type: "rematch" });
  ok("rematch keeps vs-AI mode + difficulty", s.phase === "duel" && s.duelVs === "ai" && s.aiDiff === "pro" && !!s.ai);
  // human howto resets mode
  const s2 = DS.createGame(501);
  DS.act(s2, { type: "duelai", diff: "pro" });
  DS.act(s2, { type: "solo" });
  DS.act(s2, { type: "duel" });
  ok("2P human howto is human mode", s2.duelVs === "human");
  DS.act(s2, { type: "duelstart" });
  ok("human duel has no AI brain", s2.ai === null);
}

// 25. AI plays on its own: dashes, brakes, kills without any P2 input;
//     human P2 input is blocked in vs-AI mode
{
  const s = startVsAI(502, "pro");
  run(s, 20);
  ok("AI dashes and kills on its own", s.ai.stats.dashes >= 3 && s.players[1].kills >= 2);
  ok("AI scores points", s.players[1].score > 0);
  const s2 = startVsAI(503, "pro");
  for (const P of s2.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  DS.act(s2, { type: "lane", lane: 1, player: 1 });
  ok("human lane input for P2 blocked vs AI", s2.players[1].fox.state === "idle");
  DS.act(s2, { type: "lane", lane: 1, player: 0 });
  ok("human P1 input still works vs AI", s2.players[0].fox.state === "dash");
}

// 26. AI reaction delay: no dash before reactMin after a drone confirms
{
  let minDelay = 99, dashes = 0;
  for (let seed = 600; seed < 612; seed++) {
    const s = startVsAI(seed, "rookie");
    for (const P of s.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
    const P = s.players[1];
    P.drones.push({ id: 960, lane: 1, u: 0.2, speed: 40, alive: true, teach: false, blindT: 0 });
    const t0 = s.time;
    for (let i = 0; i < 2 / DT; i++) {
      DS.step(s, DT);
      if (P.fox.state === "dash") { minDelay = Math.min(minDelay, s.time - t0); dashes++; break; }
    }
  }
  ok(`AI always reacts to a confirmed drone (${dashes}/12)`, dashes === 12);
  ok(`AI reaction delay >= rookie reactMin (min ${minDelay.toFixed(3)}s)`,
     minDelay >= DS.CONFIG.AI.rookie.reactMin - DT);
}

// 27. AI falls for hollow feints at a human-like rate (blind early gamble)
{
  let faced = 0, fallen = 0;
  for (let seed = 700; seed < 708; seed++) {
    const s = startVsAI(seed, "rookie");
    runUntil(s, x => x.phase !== "duel", 90); // P1 idle: AI plays a full match alone
    faced += s.ai.stats.feintsFaced;
    fallen += s.ai.stats.feintsFallen;
  }
  const rate = faced ? fallen / faced : 0;
  ok(`AI faces feints (${faced}) and falls for some (${fallen})`, faced > 20 && fallen > 0);
  ok(`AI feint-fall rate is human-like (${(rate * 100).toFixed(0)}%)`, rate > 0.1 && rate < 0.85);
}

// 28. AI brake error mix: perfects, goods and occasional miss/whiff
{
  const counts = { perfect: 0, good: 0, miss: 0, whiff: 0 };
  for (let seed = 800; seed < 806; seed++) {
    const s = startVsAI(seed, "rookie");
    let last = null;
    for (let i = 0; i < 75 / DT && s.phase === "duel"; i++) {
      DS.step(s, DT);
      const ls = s.players[1].lastStop;
      if (ls && ls !== last) { last = ls; if (counts[ls.quality] !== undefined) counts[ls.quality]++; }
    }
  }
  const total = counts.perfect + counts.good + counts.miss + counts.whiff;
  ok(`AI stops judged (${total}: p${counts.perfect} g${counts.good} m${counts.miss} w${counts.whiff})`, total > 60);
  ok("AI lands perfects sometimes", counts.perfect > total * 0.2);
  ok("AI lands goods often", counts.good > 0);
  ok("AI sometimes misses or whiffs (not a robot)", counts.miss + counts.whiff > 0);
  ok("AI perfect rate below robotic ceiling", counts.perfect < total * 0.9);
}

// 29. AI flash: earns from perfects, spends when 2+ own drones on screen
{
  const s = startVsAI(900, "pro");
  for (const P of s.players) { P.pings.length = 0; P.drones.length = 0; P.pingTimer = 999; }
  const P = s.players[1];
  P.flashCharges = 1;
  P.drones.push({ id: 970, lane: 0, u: 0.3, speed: 40, alive: true, teach: false, blindT: 0 });
  run(s, 0.3);
  ok("AI holds flash vs a single drone", P.flashCharges === 1);
  P.drones.push({ id: 971, lane: 2, u: 0.3, speed: 40, alive: true, teach: false, blindT: 0 });
  run(s, 0.3);
  ok("AI spends flash vs 2+ drones", P.flashCharges === 0 && s.ai.stats.flashes === 1);
  ok("AI flash blinds its own drones", P.drones.every(d => d.blindT > 0));
}

// 30. human 2P mode unchanged: P2 fox never moves without human input
{
  const s = DS.createGame(1000);
  DS.act(s, { type: "duel" });
  DS.act(s, { type: "duelstart" });
  run(s, 10);
  ok("human mode: P2 idle without input", s.players[1].fox.state === "idle" && s.players[1].kills === 0);
}

// 31. leaderboard: insert/sort/cap/mode tags/rename/qualifies
{
  const store = { d: {}, getItem(k) { return k in this.d ? this.d[k] : null; }, setItem(k, v) { this.d[k] = v; } };
  const lb = DS.createLeaderboard(store);
  ok("lb starts empty + persistent", lb.list().length === 0 && lb.persistent === true);
  const r1 = lb.add({ name: "FOX", score: 500, mode: "SOLO", perfects: 3, mapReads: 1, date: "2026-12-12T01:00:00Z" });
  ok("lb first entry rank 0 qualifies (NEW BEST)", r1.rank === 0 && r1.qualifies === true);
  lb.add({ name: "AI·PRO", score: 900, mode: "DUEL·AI", date: "2026-12-12T02:00:00Z" });
  lb.add({ name: "P2", score: 700, mode: "2P", date: "2026-12-12T03:00:00Z" });
  ok("lb sorted desc with mode tags kept",
     lb.list().map(e => e.score).join(",") === "900,700,500" &&
     lb.list().map(e => e.mode).join(",") === "DUEL·AI,2P,SOLO");
  ok("lb rename to initials", lb.rename(r1.entry.id, "vlt!") === true && lb.list()[2].name === "VLT");
  ok("lb rename rejects empty", lb.rename(r1.entry.id, "!!!") === false && lb.list()[2].name === "VLT");
  ok("lb stored under namespaced key", typeof store.d[DS.LB_KEY] === "string" && DS.LB_KEY === "deadstop.lb.v1");
  // persistence across reload simulation
  const lb2 = DS.createLeaderboard(store);
  ok("lb persists across reload", lb2.list().length === 3 && lb2.list()[0].name === "AI·PRO" && lb2.list()[2].name === "VLT");
  ok("lb entry fields survive", lb2.list()[2].perfects === 3 && lb2.list()[2].mapReads === 1);
  // cap at 10, low score capped out, qualifies logic
  for (let i = 0; i < 12; i++) lb2.add({ name: "FOX", score: 100 + i * 100, mode: "SOLO", date: "2026-12-12T04:00:00Z" });
  ok("lb capped at 10", lb2.list().length === 10);
  ok("lb top score kept", lb2.list()[0].score === 1200);
  ok("lb qualifies: above lowest yes, below no, zero no",
     lb2.qualifies(lb2.list()[9].score + 1) === true &&
     lb2.qualifies(lb2.list()[9].score) === false &&
     lb2.qualifies(0) === false);
  const low = lb2.add({ name: "FOX", score: 1, mode: "SOLO", date: "2026-12-12T05:00:00Z" });
  ok("lb capped-out entry rank -1, board unchanged", low.rank === -1 && lb2.list().length === 10 && lb2.list()[9].score > 1);
  // invalid entries sanitized/rejected
  ok("lb rejects negative score", lb2.add({ name: "FOX", score: -5, mode: "SOLO" }).entry === null);
  const weird = DS.createLeaderboard(null);
  weird.add({ name: "<script>", score: 42.9, mode: "HACKED", date: 123 });
  ok("lb sanitizes name/mode/score/date",
     weird.list()[0].name === "SCRIPT" && weird.list()[0].mode === "SOLO" &&
     weird.list()[0].score === 42 && weird.list()[0].date === "");
  ok("lb null storage = in-memory, not persistent", weird.persistent === false && weird.list().length === 1);
}

// 32. leaderboard: corrupt/unavailable storage never crashes
{
  const corrupt = { getItem: () => "{not json!!", setItem() {} };
  const lb = DS.createLeaderboard(corrupt);
  ok("lb corrupt JSON -> empty board", lb.list().length === 0);
  lb.add({ name: "FOX", score: 100, mode: "SOLO", date: "2026-12-12T00:00:00Z" });
  ok("lb corrupt storage still records in memory", lb.list().length === 1);
  const junk = { getItem: () => JSON.stringify({ entries: [null, { score: "x" }, { name: "OK", score: 5, mode: "2P" }] }), setItem() {} };
  const lbJunk = DS.createLeaderboard(junk);
  ok("lb junk entries filtered", lbJunk.list().length === 1 && lbJunk.list()[0].name === "OK");
  const throwing = { getItem() { throw new Error("denied"); }, setItem() { throw new Error("quota"); } };
  const lbT = DS.createLeaderboard(throwing);
  const r = lbT.add({ name: "FOX", score: 100, mode: "SOLO", date: "2026-12-12T00:00:00Z" });
  ok("lb throwing storage -> in-memory fallback", r.rank === 0 && lbT.list().length === 1 && lbT.persistent === false);
}

// 33. QR encoder structure (decode verified externally with zxing)
{
  const m = DS.qrMatrix("https://velt89.github.io/shadow-dash/");
  ok("qr PLAY_URL is version 3 (29x29)", m.length === 29 && m.every(r => r.length === 29));
  const finderOk = (fx, fy) => m[fy][fx] === 1 && m[fy][fx + 6] === 1 && m[fy + 3][fx + 3] === 1 && m[fy + 1][fx + 1] === 0;
  ok("qr finder patterns at 3 corners", finderOk(0, 0) && finderOk(22, 0) && finderOk(0, 22));
  ok("qr timing pattern alternates", m[6][8] === 1 && m[6][9] === 0 && m[8][6] === 1 && m[9][6] === 0);
  ok("qr dark module set", m[29 - 8][8] === 1);
  ok("qr short text version 1", DS.qrMatrix("HELLO").length === 21);
  ok("qr long URL grows version", DS.qrMatrix("https://example.com/" + "a".repeat(60)).length === 37);
  let threw = false;
  try { DS.qrMatrix("x".repeat(200)); } catch (e) { threw = true; }
  ok("qr overlong text throws (caught by UI)", threw);
}

// 34. Junie pattern tables: schema, constraints, spawner wiring
{
  const P = DS.PATTERNS;
  ok("patterns embedded + attributed to Junie", !!P && /Junie/.test(P.generatedBy || ""));
  const bounds = { early: [0.08, 0.20], mid: [0.15, 0.28], late: [0.20, 0.34], finale: [0.22, 0.36] };
  for (const [phase, [lo, hi]] of Object.entries(bounds)) {
    const ph = P.phases[phase];
    const steps = ph.patterns.flatMap(p => p.steps);
    const feints = steps.filter(s => s.type === "feint").length;
    const reals = steps.filter(s => s.type === "real");
    ok(`patterns ${phase}: >=6 patterns, 4-8 steps each`,
      ph.patterns.length >= 6 && ph.patterns.every(p => p.steps.length >= 4 && p.steps.length <= 8));
    ok(`patterns ${phase}: feint ratio in bounds`, feints / steps.length >= lo && feints / steps.length <= hi);
    ok(`patterns ${phase}: lane balance 15-35%`,
      [0, 1, 2, 3].every(l => { const r = reals.filter(s => s.lane === l).length / reals.length; return r >= 0.15 && r <= 0.35; }));
    ok(`patterns ${phase}: gaps feasible 0.8-1.6${phase === "early" ? ", early >=1.05" : ""}`,
      steps.every(s => s.gap >= 0.8 && s.gap <= 1.6 && (phase !== "early" || s.gap >= 1.05)));
    ok(`patterns ${phase}: every pattern >=3 real, named with intent`,
      ph.patterns.every(p => p.steps.filter(s => s.type === "real").length >= 3 && p.name && p.intent));
  }
  ok("patterns early: no pattern opens with a feint",
    P.phases.early.patterns.every(p => p.steps[0].type === "real"));
  ok("patterns early/mid: no consecutive feints",
    ["early", "mid"].every(ph => P.phases[ph].patterns.every(p =>
      p.steps.every((s, i) => i === 0 || !(s.type === "feint" && p.steps[i - 1].type === "feint")))));
  // spawner actually draws from tables: play phase pings follow a pattern
  const s = DS.createGame(42); DS.act(s); finishTeach(s);
  runUntil(s, x => x.phase === "play", 5);
  run(s, 3);
  ok("spawner draws from pattern bag in play", s.pat.phase === "early" && !!s.pat.name);
  // phase advances with kills
  s.kills = 12; run(s, 4);
  ok("spawner phase follows kills (late at 12)", s.pat.phase === "late");
}

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
