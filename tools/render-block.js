  // ---- painted assets (generated in the locked painterly style, chroma-keyed) ----
  const IMG = {};
  let assetsReady = false;
  {
    let pending = 0;
    for (const [k, src] of Object.entries(ASSET_DATA)) {
      pending++;
      const im = new Image();
      im.onload = () => { if (--pending === 0) assetsReady = true; };
      im.onerror = () => { if (--pending === 0) assetsReady = true; };
      im.src = src;
      IMG[k] = im;
    }
  }
  function drawImg(name, cx, bottomY, h, alpha) {
    const im = IMG[name];
    if (!im || !im.naturalWidth) return;
    const w = h * im.naturalWidth / im.naturalHeight;
    ctx.save();
    if (alpha !== undefined) ctx.globalAlpha = alpha;
    ctx.drawImage(im, cx - w / 2, bottomY - h, w, h);
    ctx.restore();
  }

  function rr(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }

  function drawSky(t) {
    if (IMG.bg && IMG.bg.naturalWidth) ctx.drawImage(IMG.bg, 0, 0, W, H);
    else { ctx.fillStyle = "#16265c"; ctx.fillRect(0, 0, W, H); }
  }
  function drawRoof() { /* rooftop floor is part of the painted background plate */ }

  function drawCover(c, front) {
    const h = front ? 62 : 78;
    drawImg("cloud", c.x, GROUND_Y + 12, h, front ? 0.94 : 1);
  }

  function drawGem(x, y, t, risky) {
    const bob = Math.sin(t * 3 + x) * 3;
    ctx.save();
    ctx.shadowColor = risky ? "#ffd76a" : "#9fd8ff"; ctx.shadowBlur = 14;
    drawImg(risky ? "gem-gold" : "gem-blue", x, y + 14 + bob, 30);
    ctx.restore();
  }

  function drawTrophy(t) {
    const x = SD.CONFIG.TROPHY_X + 20;
    const glow = ctx.createRadialGradient(x, GROUND_Y - 44, 4, x, GROUND_Y - 44, 66);
    glow.addColorStop(0, "rgba(255,215,106,.5)"); glow.addColorStop(1, "rgba(255,215,106,0)");
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(x, GROUND_Y - 44, 66, 0, 7); ctx.fill();
    drawImg("trophy", x, GROUND_Y + 4, 84);
  }

  function drawFox(s) {
    const x = s.foxX;
    const hiding = !s.dashing && SD.inCover(x);
    // soft contact shadow
    ctx.fillStyle = "rgba(5,10,30,.35)";
    ctx.beginPath(); ctx.ellipse(x, GROUND_Y + 5, 30, 6, 0, 0, 7); ctx.fill();
    ctx.save();
    if (s.invuln > 0 && Math.floor(s.t * 14) % 2 === 0) ctx.globalAlpha = 0.55;
    if (s.caughtFlash > 0) {
      drawImg("fox-caught", x, GROUND_Y + 4, 104);
    } else if (s.dashing) {
      const f = Math.floor(s.runPhase / 2.2) % 4;
      drawImg("fox-run-" + f, x, GROUND_Y + 4, 112);
    } else if (hiding) {
      drawImg("fox-hide", x, GROUND_Y + 6, 84);
    } else {
      drawImg("fox-sneak", x, GROUND_Y + 4, 100);
    }
    ctx.restore();
    // detection ring
    if (s.detect > 0.02) {
      const p = s.detect / SD.CONFIG.DETECT_SECONDS;
      ctx.strokeStyle = "rgba(255,255,255,.4)"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(x, GROUND_Y - 126, 12, 0, 7); ctx.stroke();
      ctx.strokeStyle = p > 0.6 ? "#ff5d5d" : "#ffd76a";
      ctx.beginPath(); ctx.arc(x, GROUND_Y - 126, 12, -Math.PI / 2, -Math.PI / 2 + p * Math.PI * 2); ctx.stroke();
    }
    if (s.nearMissFlash > 0) {
      ctx.fillStyle = "#ffe9a8"; ctx.font = "bold 17px system-ui"; ctx.textAlign = "center";
      ctx.fillText("NEAR MISS +50", x, GROUND_Y - 150);
    }
  }

  function drawLight(s) {
    const L = SD.CONFIG.LAMP;
    const a = s.lampAngle;
    const len = 560;
    const x1 = L.x + Math.sin(a - L.halfAngle) * len, y1 = L.y + Math.cos(a - L.halfAngle) * len;
    const x2 = L.x + Math.sin(a + L.halfAngle) * len, y2 = L.y + Math.cos(a + L.halfAngle) * len;
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    const g = ctx.createLinearGradient(L.x, L.y, L.x, L.y + len);
    g.addColorStop(0, "rgba(255,224,138,.42)"); g.addColorStop(1, "rgba(255,224,138,.08)");
    ctx.fillStyle = g;
    ctx.beginPath(); ctx.moveTo(L.x, L.y); ctx.lineTo(x1, y1); ctx.lineTo(x2, y2); ctx.closePath(); ctx.fill();
    ctx.restore();
    ctx.strokeStyle = "rgba(255,236,170,.75)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(L.x, L.y); ctx.lineTo(x1, y1); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(L.x, L.y); ctx.lineTo(x2, y2); ctx.stroke();
    // painted lamp housing, tilted with the sweep
    const im = IMG.lamp;
    if (im && im.naturalWidth) {
      const h = 64, w = h * im.naturalWidth / im.naturalHeight;
      ctx.save();
      ctx.translate(L.x, L.y - 6);
      ctx.rotate(a * 0.85);
      ctx.drawImage(im, -w / 2, -h / 2, w, h);
      ctx.restore();
    }
    ctx.strokeStyle = "#2c3a66"; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.moveTo(L.x, L.y - 34); ctx.lineTo(L.x, 0); ctx.stroke();
  }
