/* Lafta posters: draws a ready-to-post property design on a canvas (story 1080x1920, post 1080x1350, square 1080x1080). */
(function (root) {
  'use strict';

  var HEAD = '"Noto Kufi Arabic", "IBM Plex Sans Arabic", Tahoma, Arial, sans-serif';
  var BODY = '"IBM Plex Sans Arabic", "Noto Kufi Arabic", Tahoma, Arial, sans-serif';
  var SERIF = 'Amiri, "Noto Kufi Arabic", serif';
  var SIZES = { story: [1080, 1920, 'ستوري'], post: [1080, 1350, 'منشور'], square: [1080, 1080, 'مربع'] };
  var TEMPLATES = [
    { id: 'bold', name: 'جريء', free: true }, { id: 'clean', name: 'أبيض', free: true },
    { id: 'sign', name: 'لافتة', free: false }, { id: 'lux', name: 'فاخر', free: false }, { id: 'photo', name: 'صورة كاملة', free: false }
  ];
  var SPEC_ORDER = ['المساحة', 'الواجهة', 'الشارع', 'الشوارع', 'غرف النوم', 'دورات المياه', 'مسطحات البناء', 'الدور', 'عمر العقار', 'الصالات', 'الدخل السنوي'];

  function F(w, px, fam) { return w + ' ' + Math.round(px) + 'px ' + (fam || BODY); }
  function fit(c, s, maxW, size, min, w, fam) {
    var px = size; c.font = F(w, px, fam);
    while (px > min && c.measureText(s).width > maxW) { px -= 2; c.font = F(w, px, fam); }
    return px;
  }
  function wrap(c, s, maxW) {
    var words = String(s).split(/\s+/), lines = [], line = '';
    words.forEach(function (w) { var t = line ? line + ' ' + w : w; if (line && c.measureText(t).width > maxW) { lines.push(line); line = w; } else line = t; });
    if (line) lines.push(line);
    return lines;
  }
  function rr(c, x, y, w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }
  function txt(c, s, x, y, o) {
    if (!s) return;
    c.save();
    c.direction = o.dir || 'rtl'; c.textAlign = o.align || 'right'; c.textBaseline = o.base || 'alphabetic';
    c.fillStyle = o.color; if (o.font) c.font = o.font; if (o.alpha !== undefined) c.globalAlpha = o.alpha;
    c.fillText(s, x, y); c.restore();
  }
  function cover(c, img, x, y, w, h) {
    var s = Math.max(w / img.width, h / img.height), iw = img.width * s, ih = img.height * s;
    c.drawImage(img, x + (w - iw) / 2, y + (h - ih) / 2, iw, ih);
  }
  function contain(c, img, x, y, w, h, align) {
    var s = Math.min(w / img.width, h / img.height), iw = img.width * s, ih = img.height * s;
    var dx = align === 'left' ? x : align === 'right' ? x + w - iw : x + (w - iw) / 2;
    c.drawImage(img, dx, y + (h - ih) / 2, iw, ih);
  }
  function hexRgb(h) { h = String(h || '#1c3fd1').replace('#', ''); if (h.length === 3) h = h.replace(/./g, '$&$&'); var n = parseInt(h, 16) || 0; return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function mix(a, b, t) { var x = hexRgb(a), y = hexRgb(b); return 'rgb(' + x.map(function (v, i) { return Math.round(v + (y[i] - v) * t); }).join(',') + ')'; }
  function lum(h) { var x = hexRgb(h).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * x[0] + 0.7152 * x[1] + 0.0722 * x[2]; }
  function onColor(h) { return lum(h) > 0.45 ? '#10131F' : '#FFFFFF'; }

  function data(f, o) {
    var C = root.LaftaCopy, v = C.view(f, o), D = function (s) { return C.digits(String(s || ''), o.digits); };
    var specs = v.specs.slice().sort(function (a, b) { return SPEC_ORDER.indexOf(a[0]) - SPEC_ORDER.indexOf(b[0]); })
      .map(function (s) { return [s[0] === 'مسطحات البناء' ? 'مسطح البناء' : s[0], D(s[1].replace(/ \(.*\)$/, ''))]; });
    return {
      badge: v.purposeKey === 'wanted' ? 'مطلوب' : v.purpose, title: v.typeFull, typeS: v.typeS,
      where: v.district ? 'حي ' + v.district + (v.city ? '  •  ' + v.city : '') : v.city,
      specs: specs, features: v.features.slice(0, 4),
      price: o.showPrice === false ? { main: '' } : { label: v.price.label, main: D(v.price.main), sub: D(v.price.sub) },
      phone: o.showPhone === false ? '' : v.phone, name: f.name || '',
      legal: [f.fal ? 'رخصة فال ' + f.fal : '', f.adLicense ? 'ترخيص الإعلان ' + f.adLicense : ''].filter(Boolean).join('     •     '),
      area: +f.area ? D(C.fmt(f.area)) : ''
    };
  }

  function watermark(c, d, o, color, y) {
    if (o.pro) return;
    var s = 'صُمّم بـ لافتة' + (o.domain ? '  •  ' + o.domain : '');
    txt(c, s, d.W / 2, y || d.H - 26, { align: 'center', color: color, font: F(600, 26), alpha: 0.8 });
  }

  function heroBox(c, d, o, x, y, w, h, S) {
    if (h < 40) return;
    if (o.photo) {
      c.save(); rr(c, x, y, w, h, S.radius); c.clip(); cover(c, o.photo, x, y, w, h); c.restore();
      return;
    }
    c.save(); rr(c, x, y, w, h, S.radius); c.fillStyle = S.heroBg; c.fill(); c.clip();
    c.strokeStyle = S.grid; c.lineWidth = 2;
    for (var gx = x + 40; gx < x + w; gx += 60) { c.beginPath(); c.moveTo(gx, y); c.lineTo(gx, y + h); c.stroke(); }
    for (var gy = y + 40; gy < y + h; gy += 60) { c.beginPath(); c.moveTo(x, gy); c.lineTo(x + w, gy); c.stroke(); }
    c.restore();
    var cx = x + w / 2;
    if (d.area) {
      var big = fit(c, d.area, w * 0.62, Math.min(h * 0.5, 260), 60, 900, S.heroFont || HEAD);
      var unit = Math.round(big * 0.38);
      c.font = F(900, big, S.heroFont || HEAD); var nw = c.measureText(d.area).width;
      c.font = F(800, unit, HEAD); var uw = c.measureText('م²').width;
      var total = nw + 18 + uw, base = y + h / 2 + big * 0.34;
      txt(c, 'المساحة', cx, base - big * 0.95, { align: 'center', color: S.heroSub, font: F(600, Math.max(28, big * 0.2)) });
      txt(c, d.area, cx + total / 2, base, { align: 'right', dir: 'ltr', color: S.heroInk, font: F(900, big, S.heroFont || HEAD) });
      txt(c, 'م²', cx - total / 2 + uw, base, { align: 'right', color: S.heroInk, font: F(800, unit, HEAD) });
    } else {
      var px = fit(c, d.typeS, w * 0.7, Math.min(h * 0.45, 220), 50, 900, HEAD);
      txt(c, d.typeS, cx, y + h / 2 + px * 0.35, { align: 'center', color: S.heroInk, font: F(900, px, HEAD) });
    }
  }

  function specGrid(c, d, specs, x, y, w, rows, S, k) {
    if (!specs.length || !rows) return 0;
    var cols = specs.length === 4 ? 2 : Math.min(3, specs.length), gap = 18 * k, ch = 128 * k;
    specs = specs.slice(0, cols * rows);
    var n = Math.ceil(specs.length / cols), cw = (w - gap * (cols - 1)) / cols;
    specs.forEach(function (s, i) {
      var r = Math.floor(i / cols), col = i % cols, cx = x + w - (col + 1) * cw - col * gap, cy = y + r * (ch + gap);
      if (S.chipBg) { rr(c, cx, cy, cw, ch, S.chipR); c.fillStyle = S.chipBg; c.fill(); }
      if (S.chipLine) { c.save(); c.strokeStyle = S.chipLine; c.lineWidth = 2; rr(c, cx + 1, cy + 1, cw - 2, ch - 2, S.chipR); c.stroke(); c.restore(); }
      var ax = S.chipAlign === 'center' ? cx + cw / 2 : cx + cw - 26 * k;
      txt(c, s[0], ax, cy + 46 * k, { align: S.chipAlign || 'right', color: S.chipLabel, font: F(500, 28 * k) });
      var px = fit(c, s[1], cw - 44 * k, 42 * k, 24, 800, HEAD);
      txt(c, s[1], ax, cy + 102 * k, { align: S.chipAlign || 'right', color: S.chipInk, font: F(800, px, HEAD) });
    });
    return n * ch + (n - 1) * gap;
  }

  function featureLine(c, d, x, y, w, S, k, align) {
    var list = d.features.slice();
    if (!list.length) return;
    var px = 32 * k, s;
    while (list.length) {
      s = list.join('   •   ');
      px = fit(c, s, w, 32 * k, 24, 600, BODY);
      if (c.measureText(s).width <= w) break;
      list.pop();
    }
    if (list.length) txt(c, s, align === 'center' ? x + w / 2 : x + w, y, { align: align || 'right', color: S.feat, font: F(600, px, BODY) });
  }

  function priceBlock(c, d, x, y, w, h, S, k) {
    var p = d.price;
    if (S.priceStyle === 'box') {
      rr(c, x, y, w, h, 30 * k); c.fillStyle = S.priceBg; c.fill();
      var ink = onColor(S.priceBg);
      txt(c, p.label, x + w - 36 * k, y + 50 * k, { color: ink, alpha: 0.85, font: F(600, 30 * k) });
      var maxW = p.sub ? w * 0.6 : w - 72 * k;
      var px = fit(c, p.main, maxW, 70 * k, 30, 900, HEAD);
      txt(c, p.main, x + w - 36 * k, y + h - 34 * k, { color: ink, font: F(900, px, HEAD) });
      if (p.sub) { var sp = fit(c, p.sub, w * 0.34, 30 * k, 20, 600, BODY); txt(c, p.sub, x + 36 * k, y + h - 38 * k, { align: 'left', color: ink, alpha: 0.9, font: F(600, sp, BODY) }); }
      return;
    }
    var center = S.priceStyle === 'center', ax = center ? x + w / 2 : x + w, al = center ? 'center' : 'right';
    txt(c, p.label, ax, y + 36 * k, { align: al, color: S.priceLabel, font: F(600, 30 * k) });
    var px2 = fit(c, p.main, w, 76 * k, 30, 900, S.priceFont || HEAD);
    txt(c, p.main, ax, y + 36 * k + px2 * 1.05, { align: al, color: S.priceInk, font: F(900, px2, S.priceFont || HEAD) });
    if (p.sub) txt(c, p.sub, ax, y + h - 6 * k, { align: al, color: S.priceLabel, font: F(500, 30 * k) });
  }

  function footer(c, d, o, x, y, w, S, k) {
    var center = S.align === 'center', qr = o.showQR !== false && o.qr, qs = 176 * k;
    if (qr) {
      var qx = x, qy = y;
      c.save(); rr(c, qx, qy, qs, qs, 16 * k); c.fillStyle = '#FFFFFF'; c.fill(); c.restore();
      contain(c, o.qr, qx + 10 * k, qy + 10 * k, qs - 20 * k, qs - 20 * k);
    }
    var ax = center ? x + w / 2 + (qr ? qs / 2 : 0) : x + w, al = center ? 'center' : 'right', yy = y + 34 * k;
    if (d.phone) {
      txt(c, 'للتواصل واتساب', ax, yy, { align: al, color: S.sub, font: F(600, 30 * k) });
      var px = fit(c, d.phone, w - (qr ? qs + 40 : 0), 68 * k, 36, 900, HEAD);
      txt(c, d.phone, ax, yy + 78 * k, { align: al, dir: 'ltr', color: S.phone, font: F(900, px, HEAD) });
      yy += 78 * k;
    }
    if (d.name) { txt(c, d.name, ax, yy + 48 * k, { align: al, color: S.sub, font: F(600, 30 * k) }); yy += 48 * k; }
    if (d.legal) {
      var lp = fit(c, d.legal, w - (qr ? qs + 30 : 0), 26 * k, 18, 500, BODY);
      txt(c, d.legal, ax, Math.max(yy + 46 * k, y + (qr ? qs - 4 : 0)), { align: al, color: S.sub, font: F(500, lp, BODY) });
    }
  }

  function logoAt(c, o, x, y, w, h, align) { if (o.pro && o.logo) contain(c, o.logo, x, y, w, h, align); }

  // Templates that share one vertical flow (bold, clean, lux).
  function flow(c, d, o, S) {
    var W = d.W, H = d.H, k = H >= 1900 ? 1 : H >= 1300 ? 0.9 : 0.82, M = 64 * k, w = W - 2 * M;
    var titlePx, titleLines, rows = d.H >= 1300 ? 2 : 1, showFeat = d.features.length > 0, hasPrice = !!d.price.main;
    c.font = F(900, 124 * k, S.titleFont);
    titlePx = fit(c, d.title, w, (S.titleMax || 124) * k, 70 * k, S.titleWeight || 900, S.titleFont);
    titleLines = c.measureText(d.title).width > w ? wrap(c, d.title, w).slice(0, 2) : [d.title];
    var hTop = 92 * k, hTitle = titleLines.length * titlePx * 1.22, hWhere = d.where ? 62 * k : 0;
    var hPrice = hasPrice ? (S.priceStyle === 'box' ? 150 * k : (d.price.sub ? 160 : 124) * k) : 0;
    var hFoot = (d.phone || d.name || d.legal || o.qr) ? 196 * k : 0, wm = o.pro ? 0 : S.frame ? 52 : 30;
    function specH(r) { var n = Math.min(d.specs.length, (d.specs.length === 4 ? 2 : 3) * r); var cols = d.specs.length === 4 ? 2 : 3; var rr2 = Math.ceil(n / cols); return rr2 ? rr2 * 128 * k + (rr2 - 1) * 18 * k : 0; }
    function used() { return M + hTop + 30 * k + hTitle + hWhere + 40 * k + 34 * k + specH(rows) + (showFeat ? 74 * k : 0) + (hPrice ? hPrice + 30 * k : 0) + (hFoot ? hFoot + 26 * k : 0) + M + wm; }
    // the area-led hero already shows the area, so its chip would repeat it
    var allSpecs = d.specs;
    if (!o.photo && d.area) d.specs = allSpecs.filter(function (s) { return s[0] !== 'المساحة'; });
    var minHero = H >= 1900 ? 460 : H >= 1300 ? 280 : 210;
    var ph = H - used();
    if (ph < minHero && showFeat) { showFeat = false; ph = H - used(); }
    if (ph < minHero && rows > 1) { rows = 1; ph = H - used(); }
    if (ph < 150) ph = 0;
    if (!ph && d.specs !== allSpecs) { d.specs = allSpecs; if (H - used() < 0) rows = 1; }

    var y = M;
    // background
    c.fillStyle = S.bg; c.fillRect(0, 0, W, H);
    if (S.frame) { c.save(); c.strokeStyle = S.frame; c.lineWidth = 3; c.strokeRect(30, 30, W - 60, H - 60); c.lineWidth = 1; c.strokeRect(42, 42, W - 84, H - 84); c.restore(); }
    var heroTop = M + hTop + 30 * k + hTitle + hWhere + 40 * k;
    if (S.band) { c.fillStyle = S.band; c.fillRect(0, 0, W, ph ? heroTop + ph * 0.55 : heroTop - 10 * k); }
    var headInk = S.band ? onColor(S.band) : S.ink;

    // top row: badge (right) + logo (left)
    var center = S.align === 'center';
    c.font = F(800, 42 * k, HEAD);
    var bw = c.measureText(d.badge).width + 64 * k, bh = 80 * k, bx = center ? (W - bw) / 2 : W - M - bw;
    if (S.badge === 'pill') {
      rr(c, bx, y, bw, bh, bh / 2); c.fillStyle = S.band ? onColor(S.band) === '#FFFFFF' ? '#FFFFFF' : '#10131F' : S.accent; c.fill();
      txt(c, d.badge, bx + bw / 2, y + bh / 2 + 15 * k, { align: 'center', color: S.band ? S.band : onColor(S.accent), font: F(800, 42 * k, HEAD) });
    } else {
      txt(c, d.badge, center ? W / 2 : W - M, y + 54 * k, { align: center ? 'center' : 'right', color: S.accent, font: F(800, 44 * k, HEAD) });
      c.fillStyle = S.accent; c.fillRect(center ? W / 2 - 40 * k : W - M - 80 * k, y + 74 * k, 80 * k, 8 * k);
    }
    logoAt(c, o, center ? M : M, y - 4 * k, 230 * k, 96 * k, 'left');
    y += hTop + 30 * k;

    titleLines.forEach(function (line, i) {
      txt(c, line, center ? W / 2 : W - M, y + titlePx * (0.98 + i * 1.22), { align: center ? 'center' : 'right', color: headInk, font: F(S.titleWeight || 900, titlePx, S.titleFont) });
    });
    y += hTitle;
    if (d.where) { var wp = fit(c, d.where, w, 46 * k, 28, 600, BODY); txt(c, d.where, center ? W / 2 : W - M, y + 44 * k, { align: center ? 'center' : 'right', color: S.band ? headInk : S.sub, alpha: S.band ? 0.88 : 1, font: F(600, wp, BODY) }); }
    y += hWhere + 40 * k;

    if (ph) {
      if (S.heroBorder) { rr(c, M - 10, y - 10, w + 20, ph + 20, S.radius + 10); c.fillStyle = S.heroBorder; c.fill(); }
      heroBox(c, d, o, M, y, w, ph, S);
      if (S.heroStroke) { c.save(); c.strokeStyle = S.heroStroke; c.lineWidth = 3; rr(c, M, y, w, ph, S.radius); c.stroke(); c.restore(); }
      y += ph + 34 * k;
    } else y += 34 * k;

    var sh = specGrid(c, d, d.specs, M, y, w, rows, S, k);
    y += sh;
    if (showFeat) { featureLine(c, d, M, y + 54 * k, w, S, k, center ? 'center' : 'right'); y += 74 * k; }
    if (hPrice) { y += 30 * k; priceBlock(c, d, M, y, w, hPrice, S, k); y += hPrice; }
    if (hFoot) {
      y += 26 * k;
      if (S.footLine) { c.fillStyle = S.footLine; c.fillRect(M, y - 12 * k, w, 2); }
      footer(c, d, o, M, y + 8 * k, w, S, k);
    }
    watermark(c, d, o, S.sub, S.frame ? H - 58 : undefined);
  }

  var DRAW = {
    bold: function (c, d, o) {
      var C = o.color || '#1C3FD1';
      flow(c, d, o, {
        bg: '#FFFFFF', band: C, ink: '#10131F', sub: '#5A6175', accent: o.accent || '#FF5A36', badge: 'pill',
        radius: 40, heroBorder: '#FFFFFF', heroBg: '#F3F5FB', grid: 'rgba(28,63,209,0.08)', heroInk: C, heroSub: '#5A6175',
        chipBg: '#F1F3F9', chipR: 24, chipLabel: '#5A6175', chipInk: '#10131F', feat: '#3B4254',
        priceStyle: 'box', priceBg: o.accent || '#FF5A36', phone: '#10131F'
      });
    },
    clean: function (c, d, o) {
      var C = o.color || '#1C3FD1';
      flow(c, d, o, {
        bg: '#FFFFFF', ink: '#111111', sub: '#6B6F7A', accent: C, badge: 'text', radius: 28, heroBg: '#F4F5F7',
        grid: 'rgba(0,0,0,0.05)', heroInk: '#111111', heroSub: '#6B6F7A', chipLine: '#E6E8EE', chipR: 20,
        chipLabel: '#6B6F7A', chipInk: '#111111', feat: '#4A4E59', priceStyle: 'text', priceLabel: '#6B6F7A', priceInk: C,
        phone: '#111111', footLine: '#E6E8EE'
      });
    },
    lux: function (c, d, o) {
      var G = '#C8A45D';
      flow(c, d, o, {
        bg: '#111111', ink: '#F4EFE6', sub: '#A89F8C', accent: G, badge: 'text', align: 'center', frame: 'rgba(200,164,93,0.7)',
        titleFont: SERIF, titleWeight: 700, titleMax: 132, radius: 10, heroBg: '#1A1917', grid: 'rgba(200,164,93,0.08)',
        heroInk: G, heroSub: '#A89F8C', heroFont: SERIF, heroStroke: G, chipLine: 'rgba(200,164,93,0.45)', chipR: 6, chipAlign: 'center',
        chipLabel: G, chipInk: '#F4EFE6', feat: '#CFC6B4', priceStyle: 'center', priceLabel: '#A89F8C', priceInk: G, phone: G,
        footLine: 'rgba(200,164,93,0.35)'
      });
    },
    sign: function (c, d, o) {
      var W = d.W, H = d.H, k = H >= 1900 ? 1 : H >= 1300 ? 0.9 : 0.8, C = o.color || '#1C3FD1', A = o.accent || '#FF5A36';
      var bx = 44 * k, by = 44 * k, bw = W - 2 * bx, bh = H - 2 * by - (o.pro ? 0 : 24), ink = '#10131F', sub = '#5A6175';
      c.fillStyle = C; c.fillRect(0, 0, W, H);
      rr(c, bx, by, bw, bh, 36 * k); c.fillStyle = '#FFFFFF'; c.fill();
      c.save(); c.strokeStyle = mix(C, '#FFFFFF', 0.6); c.lineWidth = 4; rr(c, bx + 22 * k, by + 22 * k, bw - 44 * k, bh - 44 * k, 24 * k); c.stroke(); c.restore();
      logoAt(c, o, bx + 50 * k, by + 46 * k, 200 * k, 84 * k, 'left');
      var cx = W / 2, y = by + 60 * k;
      var bp = fit(c, d.badge, bw - 160 * k, 290 * k, 120 * k, 900, HEAD);
      txt(c, d.badge, cx, y + bp * 0.92, { align: 'center', color: C, font: F(900, bp, HEAD) }); y += bp * 1.36;
      c.fillStyle = A; c.fillRect(cx - 80 * k, y, 160 * k, 14 * k); y += 46 * k;
      var tp = fit(c, d.title, bw - 140 * k, 96 * k, 56 * k, 800, HEAD);
      txt(c, d.title, cx, y + tp * 0.95, { align: 'center', color: ink, font: F(800, tp, HEAD) }); y += tp * 1.25;
      if (d.where) { var wp = fit(c, d.where, bw - 140 * k, 46 * k, 26, 600); txt(c, d.where, cx, y + 40 * k, { align: 'center', color: sub, font: F(600, wp) }); y += 66 * k; }
      var bandH = d.phone ? 230 * k : 0, footTop = by + bh - bandH;
      var legalH = d.legal ? 60 * k : 0, priceH = d.price.main ? 150 * k : 0;
      var midTop = y + 30 * k, midH = footTop - legalH - priceH - 30 * k - midTop;
      var facts = d.specs.filter(function (s) { return s[0] !== 'المساحة'; }).slice(0, 3).map(function (s) { return s[0] === 'الواجهة' ? 'واجهة ' + s[1] : s[0] === 'الشارع' ? 'شارع ' + s[1] : s[0] + ' ' + s[1]; }).join('   •   ');
      if (o.photo && midH > 260) {
        var phh = midH - (facts ? 80 * k : 0);
        c.save(); rr(c, bx + 70 * k, midTop, bw - 140 * k, phh, 24 * k); c.clip(); cover(c, o.photo, bx + 70 * k, midTop, bw - 140 * k, phh); c.restore();
        if (facts) { var fp = fit(c, facts, bw - 140 * k, 38 * k, 22, 600); txt(c, facts, cx, midTop + phh + 58 * k, { align: 'center', color: ink, font: F(600, fp) }); }
      } else if (midH > 120) {
        var ab = d.area ? d.area + ' م²' : d.typeS;
        var ap = fit(c, ab, bw - 200 * k, Math.min(midH * 0.55, 210 * k), 60, 900, HEAD);
        var ay = midTop + (facts ? midH * 0.45 : midH * 0.55) + ap * 0.3;
        if (d.area) txt(c, 'المساحة', cx, ay - ap * 0.95, { align: 'center', color: sub, font: F(600, 34 * k) });
        txt(c, ab, cx, ay, { align: 'center', color: ink, font: F(900, ap, HEAD) });
        if (facts) { var fp2 = fit(c, facts, bw - 140 * k, 40 * k, 22, 600); txt(c, facts, cx, ay + 90 * k, { align: 'center', color: sub, font: F(600, fp2) }); }
      }
      if (priceH) {
        var py = footTop - legalH - priceH;
        txt(c, d.price.label, cx, py + 40 * k, { align: 'center', color: sub, font: F(600, 32 * k) });
        var pp = fit(c, d.price.main, bw - 140 * k, 80 * k, 32, 900, HEAD);
        txt(c, d.price.main, cx, py + 40 * k + pp * 1.1, { align: 'center', color: A, font: F(900, pp, HEAD) });
        if (d.price.sub && priceH > 140) txt(c, d.price.sub, cx, py + priceH - 4 * k, { align: 'center', color: sub, font: F(500, 28 * k) });
      }
      if (legalH) { var lp = fit(c, d.legal, bw - 300 * k, 26 * k, 18, 500); txt(c, d.legal, cx, footTop - 24 * k, { align: 'center', color: sub, font: F(500, lp) }); }
      if (o.showQR !== false && o.qr) {
        var qs = 150 * k, qx = bx + 46 * k, qy = footTop - legalH - qs - 10 * k;
        c.save(); rr(c, qx, qy, qs, qs, 12); c.fillStyle = '#FFFFFF'; c.fill(); c.strokeStyle = '#E3E6EE'; c.lineWidth = 2; c.stroke(); c.restore();
        contain(c, o.qr, qx + 8, qy + 8, qs - 16, qs - 16);
      }
      if (bandH) {
        c.save(); rr(c, bx, by, bw, bh, 36 * k); c.clip(); c.fillStyle = C; c.fillRect(bx, footTop, bw, bandH); c.restore();
        var oc = onColor(C);
        txt(c, 'للتواصل واتساب' + (d.name ? '  •  ' + d.name : ''), cx, footTop + 62 * k, { align: 'center', color: oc, alpha: 0.85, font: F(600, 32 * k) });
        var php = fit(c, d.phone, bw - 120 * k, 112 * k, 50, 900, HEAD);
        txt(c, d.phone, cx, footTop + bandH - 44 * k, { align: 'center', dir: 'ltr', color: oc, font: F(900, php, HEAD) });
      }
      watermark(c, d, o, onColor(C), H - 18);
    },
    photo: function (c, d, o) {
      var W = d.W, H = d.H, k = H >= 1900 ? 1 : H >= 1300 ? 0.9 : 0.82, M = 64 * k, w = W - 2 * M, C = o.color || '#1C3FD1';
      if (o.photo) cover(c, o.photo, 0, 0, W, H);
      else {
        var g0 = c.createLinearGradient(0, 0, W, H); g0.addColorStop(0, C); g0.addColorStop(1, mix(C, '#000000', 0.55));
        c.fillStyle = g0; c.fillRect(0, 0, W, H);
        if (d.area) txt(c, d.area, W / 2, H * 0.36, { align: 'center', dir: 'ltr', color: '#FFFFFF', alpha: 0.1, font: F(900, 420 * k, HEAD) });
      }
      var g1 = c.createLinearGradient(0, 0, 0, 280 * k); g1.addColorStop(0, 'rgba(0,0,0,0.55)'); g1.addColorStop(1, 'rgba(0,0,0,0)');
      c.fillStyle = g1; c.fillRect(0, 0, W, 280 * k);
      var g2 = c.createLinearGradient(0, H * 0.28, 0, H); g2.addColorStop(0, 'rgba(0,0,0,0)'); g2.addColorStop(0.45, 'rgba(0,0,0,0.62)'); g2.addColorStop(1, 'rgba(0,0,0,0.92)');
      c.fillStyle = g2; c.fillRect(0, H * 0.28, W, H * 0.72);
      logoAt(c, o, M, M, 230 * k, 96 * k, 'left');
      var rows = H >= 1900 ? 2 : 1, wm = o.pro ? 0 : 34;
      var cols = d.specs.length === 4 ? 2 : 3, nSpecs = Math.min(d.specs.length, cols * rows), sRows = Math.ceil(nSpecs / cols);
      var hSpecs = sRows ? sRows * 128 * k + (sRows - 1) * 18 * k : 0;
      c.font = F(900, 120 * k, HEAD);
      var tp = fit(c, d.title, w, 120 * k, 64 * k, 900, HEAD);
      var hPrice = d.price.main ? (d.price.sub ? 150 : 120) * k : 0, hFoot = (d.phone || d.legal || o.qr) ? 190 * k : 0;
      var total = 80 * k + 26 * k + tp * 1.2 + (d.where ? 60 * k : 0) + 36 * k + hSpecs + (hPrice ? 30 * k + hPrice : 0) + (hFoot ? 28 * k + hFoot : 0);
      var y = H - M - wm - total;
      c.font = F(800, 42 * k, HEAD);
      var bw = c.measureText(d.badge).width + 64 * k;
      rr(c, W - M - bw, y, bw, 80 * k, 40 * k); c.fillStyle = C; c.fill();
      txt(c, d.badge, W - M - bw / 2, y + 55 * k, { align: 'center', color: onColor(C), font: F(800, 42 * k, HEAD) });
      y += 80 * k + 26 * k;
      txt(c, d.title, W - M, y + tp * 0.98, { color: '#FFFFFF', font: F(900, tp, HEAD) }); y += tp * 1.2;
      if (d.where) { var wp = fit(c, d.where, w, 46 * k, 26, 600); txt(c, d.where, W - M, y + 42 * k, { color: '#FFFFFF', alpha: 0.88, font: F(600, wp) }); y += 60 * k; }
      y += 36 * k;
      y += specGrid(c, d, d.specs, M, y, w, rows, { chipBg: 'rgba(255,255,255,0.14)', chipR: 22, chipLabel: 'rgba(255,255,255,0.78)', chipInk: '#FFFFFF' }, k);
      if (hPrice) { y += 30 * k; priceBlock(c, d, M, y, w, hPrice, { priceStyle: 'text', priceLabel: 'rgba(255,255,255,0.8)', priceInk: '#FFFFFF' }, k); y += hPrice; }
      if (hFoot) { y += 28 * k; c.fillStyle = 'rgba(255,255,255,0.25)'; c.fillRect(M, y - 10 * k, w, 2); footer(c, d, o, M, y + 6 * k, w, { sub: 'rgba(255,255,255,0.8)', phone: '#FFFFFF' }, k); }
      watermark(c, d, o, '#FFFFFF');
    }
  };

  function draw(canvas, f, o) {
    var sz = SIZES[o.size] || SIZES.story;
    canvas.width = sz[0]; canvas.height = sz[1];
    var c = canvas.getContext('2d');
    c.clearRect(0, 0, sz[0], sz[1]);
    var d = data(f, o); d.W = sz[0]; d.H = sz[1];
    (DRAW[o.tpl] || DRAW.bold)(c, d, o);
    return canvas;
  }

  function fontsReady() {
    if (!document.fonts || !document.fonts.load) return Promise.resolve();
    var list = ['900 80px "Noto Kufi Arabic"', '800 40px "Noto Kufi Arabic"', '600 30px "IBM Plex Sans Arabic"', '500 26px "IBM Plex Sans Arabic"', '700 80px Amiri'];
    var all = Promise.all(list.map(function (f) { return document.fonts.load(f, 'لافتة 0123').catch(function () { }); }));
    return Promise.race([all, new Promise(function (r) { setTimeout(r, 3500); })]);
  }

  root.LaftaPoster = { draw: draw, SIZES: SIZES, TEMPLATES: TEMPLATES, fontsReady: fontsReady };
})(window);
