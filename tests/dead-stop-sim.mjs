// Balance sim for Dead Stop 4-lane rebuild.
// Naive bot: ignores ping quality — rotates to a random lane on any ping, brakes
// at a random delay. Skilled bot: waits for solid pings (drones), rotates to the
// correct lane, brakes with ~9px stop error, flashes when a drone is close.
// Human bot: reads solid pings like a player — rotate reaction 180-280ms after a
// drone spawns; brake tap planned one skid-length before the ring anticipating a
// 200ms reaction, actual reaction 150-250ms + timing jitter, so stop error is
// v*(actual-200ms)+jitter. Gate: naive crystal dies; skilled clears; human lands
// PERFECT/GOOD on the clear majority of stops and clears 75s in most seeds.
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

function mulberry(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function gauss(rng) {
  const u = Math.max(rng(), 1e-9), v = rng();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

function runBot(kind, seed, maxSec = 130) {
  const s = DS.createGame(seed);
  const rng = mulberry(seed * 7919 + 13);
  DS.act(s);
  let brakeAt = null, err = 0, surviveT = 0, seenPing = null;
  // human bot state
  let dashAt = null, dashLane = -1, reaction = 0.2, jitterPx = 0, brakePlanned = false;
  const stops = { perfect: 0, good: 0, miss: 0, whiff: 0 };
  let lastStopSeen = null;
  for (let i = 0; i < maxSec / DT; i++) {
    if (s.phase === "score") break;
    const foxFree = s.fox.state === "idle" || s.fox.state === "return";
    if (kind === "naive") {
      const ping = s.pings[0];
      if (foxFree && ping && ping !== seenPing) {
        seenPing = ping;
        DS.actLane(s, (rng() * 4) | 0); // random lane, ignores hollow/solid
        brakeAt = s.time + 0.1 + rng() * 0.7;
      } else if (foxFree && s.drones.length && rng() < 0.01) {
        DS.actLane(s, (rng() * 4) | 0);
        brakeAt = s.time + 0.1 + rng() * 0.7;
      }
      if (s.fox.state === "dash" && brakeAt !== null && s.time >= brakeAt) { DS.actBrake(s); brakeAt = null; }
    } else if (kind === "human") {
      if (s.flashCharges > 0 && s.drones.some(d => d.u > 0.82) && !foxFree) DS.actFlash(s);
      const drone = [...s.drones].sort((a, b) => b.u - a.u)[0];
      // notice the drone, then rotate after a human reaction delay
      if (foxFree && drone && dashAt === null) { dashAt = s.time + 0.18 + rng() * 0.1; dashLane = drone.lane; }
      if (foxFree && dashAt !== null && s.time >= dashAt) {
        DS.actLane(s, dashLane);
        reaction = 0.15 + rng() * 0.1;         // actual 150-250ms
        jitterPx = gauss(rng) * 7;             // timing jitter, px
        brakePlanned = true; dashAt = null;
      }
      if (s.fox.state === "dash" && brakePlanned) {
        const ring = DS.ringPoint(s.fox.lane);
        const remain = (ring.x - s.fox.x) * s.fox.dirx + (ring.y - s.fox.y) * s.fox.diry;
        const trigger = DS.slideDistance(s.fox.v) + s.fox.v * (reaction - 0.2) + jitterPx;
        if (trigger >= remain) { DS.actBrake(s); brakePlanned = false; }
      }
      if (s.lastStop && s.lastStop !== lastStopSeen) {
        lastStopSeen = s.lastStop;
        if (stops[s.lastStop.quality] !== undefined) stops[s.lastStop.quality]++;
      }
    } else {
      // skilled: flash when a drone is about to hit and fox is busy
      if (s.flashCharges > 0 && s.drones.some(d => d.u > 0.8) && !foxFree) DS.actFlash(s);
      const drone = [...s.drones].sort((a, b) => b.u - a.u)[0];
      if (foxFree && drone) { DS.actLane(s, drone.lane); err = gauss(rng) * 9; }
      if (s.fox.state === "dash") {
        const ring = DS.ringPoint(s.fox.lane);
        const remain = (ring.x - s.fox.x) * s.fox.dirx + (ring.y - s.fox.y) * s.fox.diry;
        if (DS.slideDistance(s.fox.v) >= remain - err) DS.actBrake(s);
      }
    }
    DS.step(s, DT);
    surviveT = s.playT;
  }
  return { surviveT, score: s.score, kills: s.kills, perfects: s.perfects, hp: s.crystalHP, cleared: s.cleared, dead: s.phase === "score" && !s.cleared, stops };
}

const N = 20;
let naiveDead = 0, skilledClear = 0, humanClear = 0;
const naiveT = [], skilledScore = [], humanScore = [];
const hStops = { perfect: 0, good: 0, miss: 0, whiff: 0 };
for (let i = 0; i < N; i++) {
  const n = runBot("naive", 100 + i);
  const k = runBot("skilled", 100 + i);
  const h = runBot("human", 100 + i);
  if (n.dead) naiveDead++;
  if (k.cleared) skilledClear++;
  if (h.cleared) humanClear++;
  naiveT.push(n.surviveT); skilledScore.push(k.score); humanScore.push(h.score);
  for (const q of Object.keys(hStops)) hStops[q] += h.stops[q];
  console.log(`seed ${100 + i}: naive ${n.surviveT.toFixed(1)}s dead=${n.dead} score=${n.score} | skilled cleared=${k.cleared} score=${k.score} perfects=${k.perfects} hp=${k.hp} | human cleared=${h.cleared} score=${h.score} stops p${h.stops.perfect}/g${h.stops.good}/m${h.stops.miss}/w${h.stops.whiff} hp=${h.hp}`);
}
const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
const hAttempts = hStops.perfect + hStops.good + hStops.miss + hStops.whiff;
const hHitRate = hAttempts ? (hStops.perfect + hStops.good) / hAttempts : 0;
console.log(`\nnaive: crystal died in ${naiveDead}/${N} runs, avg survival ${avg(naiveT).toFixed(1)}s`);
console.log(`skilled: cleared 75s in ${skilledClear}/${N} runs, avg score ${avg(skilledScore).toFixed(0)}`);
console.log(`human: cleared 75s in ${humanClear}/${N} runs, avg score ${avg(humanScore).toFixed(0)}`);
console.log(`human stops: perfect ${hStops.perfect}, good ${hStops.good}, miss ${hStops.miss}, whiff ${hStops.whiff} -> perfect+good ${(hHitRate * 100).toFixed(1)}% of ${hAttempts} stops (perfect ${(100 * hStops.perfect / Math.max(1, hAttempts)).toFixed(1)}%)`);
const passGate = naiveDead >= 16 && skilledClear >= 16 && humanClear >= 12 && hHitRate >= 0.7;
console.log(passGate ? "BALANCE GATE PASS" : "BALANCE GATE FAIL");
process.exit(passGate ? 0 : 1);
