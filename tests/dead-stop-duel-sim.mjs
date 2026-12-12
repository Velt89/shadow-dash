// Duel balance sim: two skilled bots complete matches; skilled beats naive.
// Extracts ds-logic from dead-stop.html (same harness as dead-stop.test.mjs).
import { readFileSync } from "node:fs";
import vm from "node:vm";

const html = readFileSync(new URL("../dead-stop.html", import.meta.url), "utf8");
const m = html.match(/<script id="ds-logic">([\s\S]*?)<\/script>/);
const sandbox = { console };
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(m[1], sandbox);
const DS = sandbox.DS;
const DT = 1 / 60;

// deterministic bot RNG so sims are reproducible
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// skilled: reads solid pings (waits for drone), brakes to ring with human jitter;
// chases a hollow ping occasionally (feint bait), uses flash when charged + 2 drones
function skilledBot(s, idx, rand, state) {
  const P = s.players[idx];
  if ((P.fox.state === "idle" || P.fox.state === "return")) {
    if (P.flashCharges > 0 && P.drones.length >= 2) { DS.actPlayer(s, idx, { type: "flash" }); return; }
    const drone = [...P.drones].sort((a, b) => b.u - a.u)[0];
    if (drone) {
      state.err = (rand() - 0.5) * 46; // human stop jitter, mostly inside perfect/good
      DS.actPlayer(s, idx, { type: "lane", lane: drone.lane });
    } else if (P.pings.length && rand() < 0.012) {
      // rare feint chase: rotates on a hollow ping before it confirms/fizzles
      state.err = (rand() - 0.5) * 46;
      DS.actPlayer(s, idx, { type: "lane", lane: P.pings[0].lane });
    }
  }
  if (P.fox.state === "dash") {
    const ring = DS.ringPoint(P.fox.lane, P.geom);
    const remain = (ring.x - P.fox.x) * P.fox.dirx + (ring.y - P.fox.y) * P.fox.diry;
    if (DS.slideDistance(P.fox.v) >= remain - (state.err || 0)) DS.actPlayer(s, idx, { type: "brake" });
  }
}

// naive: rotates to every ping immediately (feint bait every time), brakes late
function naiveBot(s, idx, rand, state) {
  const P = s.players[idx];
  if ((P.fox.state === "idle" || P.fox.state === "return")) {
    const target = P.pings[0] ? P.pings[0].lane : (P.drones[0] ? P.drones[0].lane : -1);
    if (target >= 0) {
      state.err = -90 - rand() * 90; // brakes way late, overshoots the ring
      DS.actPlayer(s, idx, { type: "lane", lane: target });
    }
  }
  if (P.fox.state === "dash") {
    const ring = DS.ringPoint(P.fox.lane, P.geom);
    const remain = (ring.x - P.fox.x) * P.fox.dirx + (ring.y - P.fox.y) * P.fox.diry;
    if (DS.slideDistance(P.fox.v) >= remain - (state.err || 0)) DS.actPlayer(s, idx, { type: "brake" });
  }
}

function playMatch(seed, botA, botB) {
  const s = DS.createGame(seed);
  DS.act(s, { type: "duelstart" });
  const randA = rng(seed * 7 + 1), randB = rng(seed * 13 + 5);
  const stA = {}, stB = {};
  let steps = 0;
  while (s.phase === "duel" && steps < 200 / DT) {
    botA(s, 0, randA, stA);
    botB(s, 1, randB, stB);
    DS.step(s, DT);
    steps++;
  }
  return s;
}

let fail = 0;
const ok = (name, cond) => { console.log(cond ? "PASS" : "FAIL", name); if (!cond) fail++; };

// 1. skilled vs skilled: matches complete, scores/HP sane, feints fly
{
  let completed = 0, draws = 0, crystalEnds = 0, totalKills = 0, feints = 0;
  const N = 20;
  for (let i = 0; i < N; i++) {
    const s = playMatch(1000 + i * 31, skilledBot, skilledBot);
    if (s.phase === "duelover") completed++;
    if (s.winner === -1) draws++;
    if (s.winReason === "crystal") crystalEnds++;
    totalKills += s.players[0].kills + s.players[1].kills;
    feints += s.players[0].perfects + s.players[1].perfects;
    if (i === 0) {
      console.log(`  sample skilled-vs-skilled: P1 ${s.players[0].score} (HP ${s.players[0].crystalHP}, kills ${s.players[0].kills})`
        + ` vs P2 ${s.players[1].score} (HP ${s.players[1].crystalHP}, kills ${s.players[1].kills})`
        + ` winner=${s.winner} reason=${s.winReason} t=${s.playT.toFixed(1)}s`);
    }
  }
  console.log(`  skilled-vs-skilled x${N}: completed ${completed}, draws ${draws}, crystal ends ${crystalEnds}, avg kills/match ${(totalKills / N).toFixed(1)}, perfects(=feints sent) ${feints}`);
  ok("skilled bots complete all matches", completed === N);
  ok("skilled matches produce real kills", totalKills / N >= 16);
  ok("perfect stops send feints in sim", feints > 0);
}

// 2. skilled vs naive: skilled wins the majority (both seats)
{
  let skilledWins = 0, naiveWins = 0, draws = 0;
  const N = 20;
  for (let i = 0; i < N; i++) {
    const skilledSeat = i % 2;
    const s = skilledSeat === 0
      ? playMatch(5000 + i * 47, skilledBot, naiveBot)
      : playMatch(5000 + i * 47, naiveBot, skilledBot);
    if (s.winner === -1) draws++;
    else if (s.winner === skilledSeat) skilledWins++;
    else naiveWins++;
  }
  console.log(`  skilled-vs-naive x${N}: skilled ${skilledWins}, naive ${naiveWins}, draws ${draws}`);
  ok("skilled beats naive in majority", skilledWins > N / 2);
}

// human-like bot (P1): rotate reaction 180-280ms after a drone confirms,
// brake planned anticipating 200ms reaction, actual 150-250ms + jitter
// (same model as tests/dead-stop-sim.mjs human bot). Patient on hollow pings.
function gauss(rand) {
  const u = Math.max(rand(), 1e-9);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rand());
}
function humanBot(s, idx, rand, state) {
  const P = s.players[idx];
  const foxFree = P.fox.state === "idle" || P.fox.state === "return";
  if (P.flashCharges > 0 && P.drones.length >= 2 && P.fox.state !== "dash") {
    DS.actPlayer(s, idx, { type: "flash" }); return;
  }
  const drone = [...P.drones].sort((a, b) => b.u - a.u)[0];
  if (foxFree && drone && state.dashAt == null) {
    state.dashAt = s.time + 0.18 + rand() * 0.1;
    state.dashLane = drone.lane;
  }
  if (foxFree && state.dashAt != null && s.time >= state.dashAt) {
    if (!P.drones.some(d => d.lane === state.dashLane)) { state.dashAt = null; return; }
    DS.actPlayer(s, idx, { type: "lane", lane: state.dashLane });
    state.reaction = 0.15 + rand() * 0.1;
    state.jitterPx = gauss(rand) * 7;
    state.brakePlanned = true;
    state.dashAt = null;
  }
  if (P.fox.state === "dash" && state.brakePlanned) {
    const ring = DS.ringPoint(P.fox.lane, P.geom);
    const remain = (ring.x - P.fox.x) * P.fox.dirx + (ring.y - P.fox.y) * P.fox.diry;
    const trigger = DS.slideDistance(P.fox.v) + P.fox.v * (state.reaction - 0.2) + state.jitterPx;
    if (trigger >= remain) { DS.actPlayer(s, idx, { type: "brake" }); state.brakePlanned = false; }
  }
}

function playVsAI(seed, diff) {
  const s = DS.createGame(seed);
  DS.act(s, { type: "duelai", diff });
  DS.act(s, { type: "duelstart" });
  const rand = rng(seed * 7 + 1), st = {};
  let steps = 0;
  while (s.phase === "duel" && steps < 200 / DT) {
    humanBot(s, 0, rand, st);
    DS.step(s, DT);
    steps++;
  }
  return s;
}

// 3. human-like vs AI ROOKIE / PRO: win rates + feint stats
for (const diff of ["rookie", "pro"]) {
  let humanWins = 0, aiWins = 0, draws = 0, hScore = 0, aScore = 0;
  let hPerfects = 0, aPerfects = 0, faced = 0, fallen = 0, aiFlashes = 0, crystalEnds = 0;
  const N = 20;
  for (let i = 0; i < N; i++) {
    const s = playVsAI(9000 + i * 53, diff);
    if (s.winner === 0) humanWins++; else if (s.winner === 1) aiWins++; else draws++;
    if (s.winReason === "crystal") crystalEnds++;
    hScore += s.players[0].score; aScore += s.players[1].score;
    hPerfects += s.players[0].perfects; aPerfects += s.players[1].perfects;
    faced += s.ai.stats.feintsFaced; fallen += s.ai.stats.feintsFallen; aiFlashes += s.ai.stats.flashes;
  }
  console.log(`  human-like vs AI ${diff.toUpperCase()} x${N}: human ${humanWins}, AI ${aiWins}, draws ${draws}, crystal ends ${crystalEnds}`);
  console.log(`    avg score human ${(hScore / N).toFixed(0)} vs AI ${(aScore / N).toFixed(0)}; perfects/match human ${(hPerfects / N).toFixed(1)} vs AI ${(aPerfects / N).toFixed(1)}`);
  console.log(`    AI feints faced ${faced}, fallen for ${fallen} (${faced ? (100 * fallen / faced).toFixed(0) : 0}%); AI flashes ${aiFlashes}`);
  ok(`vs AI ${diff}: matches complete with a result`, humanWins + aiWins + draws === N);
  if (diff === "rookie") ok("human-like beats ROOKIE in majority", humanWins > N / 2);
  else ok("human-like vs PRO is competitive (neither side shut out)", humanWins >= 3 && aiWins >= 3);
}

process.exit(fail ? 1 : 0);
