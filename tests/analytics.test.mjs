// GoatCounter analytics tests: extract the GC block from the template and
// exercise it with fake browser globals (host guard, DNT, placeholder,
// gc-test override, beacon URL shape, score buckets). No network.
import { readFileSync } from "node:fs";
import vm from "node:vm";

const tpl = readFileSync(new URL("../dead-stop.template.html", import.meta.url), "utf8");
let pass = 0, fail = 0;
const ok = (name, cond) => { if (cond) { pass++; console.log("PASS", name); } else { fail++; console.log("FAIL", name); } };

// static wiring checks
ok("GC_CODE live site code present", /const GC_CODE = "shadowdash";/.test(tpl));
for (const ev of ["play-solo", "play-ai-", "play-2p", "finish-solo-", "finish-ai-", "finish-2p-",
                  "survived", "crystal-down", '"win"', '"lose"', '"draw"'])
  ok(`template emits ${ev}`, tpl.includes(ev));
ok("pageview on load", tpl.includes("GC.pageview();"));

const m = tpl.match(/\/\/ == GC-ANALYTICS-BEGIN ==([\s\S]*?)\/\/ == GC-ANALYTICS-END ==/);
ok("GC block extractable", !!m);

function loadGC({ hostname = "velt89.github.io", search = "", dnt = null, code = "testcode" } = {}) {
  const imgs = [];
  const sandbox = {
    console, URLSearchParams,
    GC_CODE: code,
    location: { hostname, search, pathname: "/shadow-dash/" },
    navigator: { doNotTrack: dnt },
    window: { doNotTrack: null, devicePixelRatio: 2 },
    document: { title: "Shadow Dash: Dead Stop", referrer: "https://devpost.com/" },
    screen: { width: 915, height: 412 },
    Image: class { set src(u) { imgs.push(u); } },
  };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(m[1] + "\n;globalThis.__GC = GC;", sandbox);
  return { GC: sandbox.__GC, imgs };
}

// host guard + placeholder
ok("public host + real code: enabled", loadGC().GC.enabled === true);
ok("localhost: disabled", loadGC({ hostname: "127.0.0.1" }).GC.enabled === false);
ok("file/other host: disabled", loadGC({ hostname: "" }).GC.enabled === false);
ok("placeholder code on public host: inert", loadGC({ code: "GC_CODE_PLACEHOLDER" }).GC.enabled === false);
ok("?gc-test=1 forces on localhost", loadGC({ hostname: "127.0.0.1", search: "?gc-test=1" }).GC.enabled === true);
ok("?gc-test=1 forces with placeholder", loadGC({ search: "?gc-test=1", code: "GC_CODE_PLACEHOLDER" }).GC.enabled === true);
ok("DNT respected on public host", loadGC({ dnt: "1" }).GC.enabled === false);
ok("DNT wins over gc-test", loadGC({ dnt: "1", search: "?gc-test=1" }).GC.enabled === false);

// beacon shape
{
  const { GC, imgs } = loadGC();
  GC.pageview();
  GC.event("play-solo");
  GC.event("finish-ai-pro-score-4-6k-win");
  ok("3 beacons sent", imgs.length === 3 && GC.sent.length === 3);
  ok("pageview URL", imgs[0].startsWith("https://testcode.goatcounter.com/count?p=%2Fshadow-dash%2F")
     && !imgs[0].includes("e=true") && imgs[0].includes("s=915,412,2") && imgs[0].includes("r="));
  ok("event URL has e=true + path", imgs[1].includes("p=play-solo") && imgs[1].includes("e=true"));
  ok("finish event path intact", imgs[2].includes("p=finish-ai-pro-score-4-6k-win"));
  ok("no cookies/personal fields", !/cookie|initials|name=/i.test(imgs.join(" ")));
}
{
  const { GC, imgs } = loadGC({ hostname: "localhost" });
  GC.pageview(); GC.event("play-solo");
  ok("disabled: zero beacons", imgs.length === 0 && GC.sent.length === 0);
}

// buckets
{
  const { GC } = loadGC();
  ok("bucket 0", GC.bucket(0) === "score-0-2k");
  ok("bucket 1999", GC.bucket(1999) === "score-0-2k");
  ok("bucket 2000", GC.bucket(2000) === "score-2-4k");
  ok("bucket 3999", GC.bucket(3999) === "score-2-4k");
  ok("bucket 4000", GC.bucket(4000) === "score-4-6k");
  ok("bucket 5999", GC.bucket(5999) === "score-4-6k");
  ok("bucket 6000+", GC.bucket(6000) === "score-6k+" && GC.bucket(99999) === "score-6k+");
}

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
