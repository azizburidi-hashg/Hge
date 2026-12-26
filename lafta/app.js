/* Lafta app: wires the form, the copy generator, the poster designer, Pro activation and checkout. */
{
  const CFG = window.LAFTA_CONFIG || {}, P = window.LaftaParser, C = window.LaftaCopy, PO = window.LaftaPoster, LIC = window.LaftaLicense;
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const LS = {
    get(k) { try { return JSON.parse(localStorage.getItem('lafta.' + k)); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem('lafta.' + k, JSON.stringify(v)); } catch (e) { /* storage off */ } }
  };
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  const toDigits = s => String(s || '').replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d));
  const num = s => { const t = toDigits(s).replace(/[,،٬\s]/g, '').replace('٫', '.'); const n = parseFloat(t); return isNaN(n) ? '' : n; };
  const inFrame = (() => { try { return window.self !== window.top; } catch (e) { return true; } })();

  const SAMPLES = [
    ['مثال: أرض', 'للبيع أرض سكنية في حي الياقوت شمال جدة\nالمساحة ٦٢٥م\nواجهة شمالية على شارع ٢٠م\nالسعر ٢٨٠٠ للمتر\nصك الكتروني، مخطط معتمد\nللتواصل ٠٥٥٠٠٠٠٠٠٠'],
    ['مثال: فيلا', 'فيلا للبيع بحي الصفا جدة مساحة 400 متر مسطحات البناء 650 م\n5 غرف نوم منها 2 ماستر و 6 دورات مياه وصالتين\nمجلس رجال ومجلس نساء وغرفة خادمة ومسبح ومصعد\nعمر العقار 3 سنوات\nالسعر مليونين ونص قابل للتفاوض\nللتواصل 0500000000'],
    ['مثال: شقة إيجار', 'شقة للإيجار في حي النعيم الدور الثالث\n3 غرف وصالة 2 حمام مطبخ راكب مكيفات\nالإيجار السنوي 45 ألف ريال\nواتساب 0500000000']
  ];
  const FIELDS = ['purpose', 'type', 'usage', 'city', 'district', 'area', 'buildArea', 'total', 'ppm', 'rentPeriod', 'priceNote', 'facing', 'streets', 'bedrooms', 'bathrooms', 'halls', 'floor', 'age', 'income', 'name', 'phone', 'fal', 'adLicense'];
  const NUMS = ['area', 'buildArea', 'total', 'ppm', 'bedrooms', 'bathrooms', 'halls', 'income'];
  const PLATFORMS = C.PLATFORMS;

  const S = {
    f: { features: [] },
    ui: { platform: 'instagram', tone: 'market', emoji: true, digits: 'latin', variant: 0, tpl: 'bold', size: 'story', color: '#1C3FD1', showPrice: true, showPhone: true, showQR: true, tab: 'text' },
    img: { photo: null, logo: null, qr: null },
    pro: null
  };
  const isPro = () => !!(S.pro && S.pro.ok);
  const plans = CFG.plans || [];

  // ---------- form <-> state ----------
  function writeForm() {
    FIELDS.forEach(k => {
      const el = $('#f-' + k); if (!el) return;
      let v = S.f[k];
      if (k === 'streets') v = (v || []).join('، ');
      else if (k === 'age') v = v === 0 ? 'جديد' : v === 'under' ? 'تحت الإنشاء' : (v ?? '');
      else if (k === 'phone') v = v ? C.localPhone(v) : '';
      else if (k === 'purpose') v = v || 'sale';
      else if (k === 'rentPeriod') v = v || 'yearly';
      else if (NUMS.includes(k) && v !== '' && v != null) v = String(v);
      el.value = v ?? '';
    });
    $('#f-corner').checked = !!S.f.corner;
    renderFeatures();
    document.body.classList.toggle('is-rent', S.f.purpose === 'rent');
  }

  function readForm() {
    const f = S.f;
    FIELDS.forEach(k => {
      const el = $('#f-' + k); if (!el) return;
      const raw = el.value.trim();
      if (NUMS.includes(k)) f[k] = num(raw);
      else if (k === 'streets') f[k] = toDigits(raw).split(/[^\d.]+/).map(Number).filter(n => n > 0 && n < 200);
      else if (k === 'age') { const t = toDigits(raw); f[k] = !t ? '' : /جديد/.test(t) ? 0 : /تحت/.test(t) ? 'under' : (parseInt(t, 10) >= 0 ? parseInt(t, 10) : ''); }
      else if (k === 'phone') { let d = toDigits(raw).replace(/\D/g, ''); if (d.startsWith('00')) d = d.slice(2); if (d.startsWith('05')) d = '966' + d.slice(1); else if (/^5\d{8}$/.test(d)) d = '966' + d; f[k] = d; }
      else if (k === 'fal' || k === 'adLicense') f[k] = toDigits(raw).replace(/\s/g, '');
      else f[k] = raw;
    });
    f.corner = $('#f-corner').checked;
    f.streetCount = f.streets && f.streets.length > 1 ? f.streets.length : (f.streetCount || '');
    if (f.district) f.district = f.district.replace(/^\s*حي\s+/, '');
    document.body.classList.toggle('is-rent', f.purpose === 'rent');
  }

  function renderFeatures() {
    const sel = S.f.features || [];
    const all = C.FEATURES.concat(sel.filter(x => !C.FEATURES.includes(x)));
    $('#feats').innerHTML = all.map(x => `<button type="button" class="chip${sel.includes(x) ? ' on' : ''}" data-f="${esc(x)}" aria-pressed="${sel.includes(x)}">${esc(x)}</button>`).join('');
  }

  // ---------- outputs ----------
  function copyOpts() { return { tone: S.ui.tone, emoji: S.ui.emoji, digits: S.ui.digits, variant: S.ui.variant }; }
  function renderText() {
    const t = C.generate(S.ui.platform, S.f, copyOpts());
    $('#out').value = t;
    const cnt = $('#count');
    if (S.ui.platform === 'x') { const n = C.xLen(t); cnt.textContent = n + ' / 280'; cnt.classList.toggle('over', n > 280); }
    else { cnt.textContent = [...t].length + ' حرفاً'; cnt.classList.remove('over'); }
  }
  function posterOpts(extra) {
    return Object.assign({
      tpl: S.ui.tpl, size: S.ui.size, color: S.ui.color, showPrice: S.ui.showPrice, showPhone: S.ui.showPhone, showQR: S.ui.showQR,
      pro: isPro(), photo: S.img.photo, logo: S.img.logo, qr: S.img.qr, digits: S.ui.digits, domain: CFG.siteDomain || ''
    }, extra || {});
  }
  function renderPoster() {
    PO.draw($('#poster'), S.f, posterOpts());
    const tpl = PO.TEMPLATES.find(t => t.id === S.ui.tpl) || PO.TEMPLATES[0];
    $('#lockTag').hidden = isPro() || tpl.free;
    $('#dl').textContent = !isPro() && !tpl.free ? 'اشترك لتنزيل هذا القالب' : 'تنزيل التصميم';
  }
  const posterSoon = debounce(renderPoster, 120);

  function renderChecklist() {
    const f = S.f, items = [
      [!!f.name, 'اسم المعلن'], [!!f.fal, 'رقم رخصة فال'], [!!f.adLicense, 'رقم ترخيص الإعلان'],
      [!!f.type && !!f.purpose, 'نوع العقار والغرض'], [!!(f.city || f.district), 'الموقع: المدينة والحي'],
      [!!(f.total || f.ppm || f.priceNote), 'السعر'], [!!S.img.qr, 'رمز QR للإعلان', 'اختياري']
    ];
    $('#checklist').innerHTML = items.map(i => `<li class="${i[0] ? 'ok' : i[2] ? '' : 'miss'}">${esc(i[1])}${i[2] && !i[0] ? ` <small>(${esc(i[2])})</small>` : ''}</li>`).join('');
  }

  const saveSoon = debounce(() => {
    LS.set('draft', { raw: $('#raw').value, f: S.f, ui: S.ui });
    const b = LS.get('brand') || {};
    Object.assign(b, { name: S.f.name || b.name || '', phone: S.f.phone || b.phone || '', fal: S.f.fal || b.fal || '', city: S.f.city || b.city || '' });
    if (isPro()) b.color = S.ui.color;
    LS.set('brand', b);
  }, 400);

  function update() { readForm(); renderText(); renderChecklist(); posterSoon(); saveSoon(); }

  // ---------- parse ----------
  function doParse() {
    const raw = $('#raw').value;
    if (!raw.trim()) { toast('الصق نص الإعلان أولاً'); $('#raw').focus(); return; }
    const r = P.parse(raw), brand = LS.get('brand') || {};
    const f = { features: [] };
    FIELDS.forEach(k => { f[k] = ''; });
    f.purpose = 'sale'; f.city = brand.city || CFG.defaultCity || '';
    Object.assign(f, r);
    ['name', 'phone', 'fal'].forEach(k => { if (!r[k]) f[k] = S.f[k] || brand[k] || ''; });
    delete f.found;
    S.f = f; S.ui.variant = 0;
    writeForm(); readForm(); renderText(); renderChecklist(); renderPoster(); saveSoon();
    const got = (r.found || []).filter(k => !['streets', 'features'].includes(k) || (r[k] && r[k].length));
    got.forEach(k => { const el = $('#f-' + k); if (el) { const box = el.closest('.field'); box.classList.add('got'); setTimeout(() => box.classList.remove('got'), 1600); } });
    toast(got.length ? `تم استخراج ${got.length} من المعلومات. راجعها ثم انسخ النص.` : 'لم أجد معلومات كافية. أكمل الحقول يدوياً.');
    $('#sampleNote').hidden = !SAMPLES.some(s => s[1] === raw);
    if (window.matchMedia('(max-width: 960px)').matches) $('#form').scrollIntoView({ block: 'start' });
  }

  // ---------- images ----------
  function loadImage(file, maxSide) {
    return new Promise((res, rej) => {
      const url = URL.createObjectURL(file), img = new Image();
      img.onload = () => {
        const s = Math.min(1, maxSide / Math.max(img.width, img.height));
        if (s >= 1) { res(img); return; }
        const cv = document.createElement('canvas'); cv.width = Math.round(img.width * s); cv.height = Math.round(img.height * s);
        cv.getContext('2d').drawImage(img, 0, 0, cv.width, cv.height);
        const out = new Image(); out.onload = () => { URL.revokeObjectURL(url); res(out); }; out.src = cv.toDataURL('image/png');
      };
      img.onerror = rej; img.src = url;
    });
  }
  async function onFile(kind, input) {
    const file = input.files && input.files[0];
    if (!file) return;
    if (kind === 'logo' && !isPro()) { input.value = ''; openBuy('الشعار على التصميم ضمن الباقة الاحترافية.'); return; }
    try {
      const img = await loadImage(file, kind === 'photo' ? 2000 : 600);
      S.img[kind] = img;
      $('#' + kind + 'Name').textContent = file.name;
      input.closest('.file').classList.add('has');
      if (kind === 'logo') { const b = LS.get('brand') || {}; b.logo = img.src.startsWith('data:') ? img.src : toDataURL(img); LS.set('brand', b); }
      renderChecklist(); renderPoster();
      if (S.ui.tab !== 'design') toast('أضيفت الصورة. افتح تبويب «التصميم» لترى النتيجة.');
    } catch (e) { toast('تعذر فتح الصورة. جرّب صورة أخرى.'); }
  }
  function toDataURL(img) { const cv = document.createElement('canvas'); cv.width = img.width; cv.height = img.height; cv.getContext('2d').drawImage(img, 0, 0); return cv.toDataURL('image/png'); }

  // ---------- export ----------
  // claude.ai artifact viewer: ask for the downloads capability early; it resolves later (or to null outside claude.ai)
  let downloadsCap = null;
  try { if (window.claude && window.claude.use) window.claude.use('downloads').then(d => { downloadsCap = d || null; }, () => { }); } catch (e) { /* not in claude.ai */ }
  function getDownloads() { return Promise.resolve(downloadsCap); }
  function posterBlob() {
    const cv = document.createElement('canvas');
    PO.draw(cv, S.f, posterOpts());
    return new Promise(r => cv.toBlob(r, 'image/png'));
  }
  async function exportPoster() {
    const tpl = PO.TEMPLATES.find(t => t.id === S.ui.tpl) || PO.TEMPLATES[0];
    if (!isPro() && !tpl.free) { openBuy('قالب «' + tpl.name + '» ضمن الباقة الاحترافية.'); return; }
    const blob = await posterBlob(), name = 'lafta-' + S.ui.size + '-' + Date.now() + '.png';
    const dl = await getDownloads();
    if (dl) { try { await dl.save({ filename: name, data: blob }); toast('تم حفظ التصميم'); return; } catch (e) { if (e && (e.code === 'declined' || e.code === 'rate_limited')) { toast('لم يُحفظ التصميم'); return; } /* otherwise fall back */ } }
    const url = URL.createObjectURL(blob);
    const touch = window.matchMedia('(pointer: coarse)').matches;
    if (inFrame || touch) { showImage(url, name); return; }
    const a = document.createElement('a'); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
    toast('تم تنزيل التصميم');
  }
  function showImage(url, name) {
    $('#imgOut').src = url; $('#imgDl').href = url; $('#imgDl').download = name;
    $('#imgDl').hidden = inFrame; // the claude.ai viewer ignores download links, so visitors save the image itself
    openModal('#imgModal');
  }
  async function sharePoster() {
    try {
      const blob = await posterBlob(), file = new File([blob], 'lafta.png', { type: 'image/png' });
      const tpl = PO.TEMPLATES.find(t => t.id === S.ui.tpl);
      if (!isPro() && !tpl.free) { openBuy('قالب «' + tpl.name + '» ضمن الباقة الاحترافية.'); return; }
      await navigator.share({ files: [file], text: C.generate('instagram', S.f, copyOpts()) });
    } catch (e) { if (e && e.name !== 'AbortError') toast('المشاركة غير متاحة هنا. استخدم زر التنزيل.'); }
  }

  // ---------- copy ----------
  async function copyText() {
    const t = $('#out').value;
    try { await navigator.clipboard.writeText(t); toast('تم نسخ النص'); }
    catch (e) { const ta = $('#out'); ta.focus(); ta.select(); let ok = false; try { ok = document.execCommand('copy'); } catch (x) { ok = false; } toast(ok ? 'تم نسخ النص' : 'حدد النص وانسخه يدوياً'); }
  }

  // ---------- Pro ----------
  function applyPro() {
    const on = isPro();
    $('#proBadge').hidden = !on;
    $('#topBuy').hidden = on;
    $('#logoLabel').classList.toggle('pro-lock', !on);
    if (!S.img.logo) $('#logoName').textContent = on ? 'اختياري' : 'في الباقة الاحترافية';
    $('#wmNote').hidden = on;
    renderPlans();
    renderPoster();
  }
  async function activate() {
    const msg = $('#codeMsg'), code = $('#code').value.trim();
    if (!code) { msg.textContent = 'الصق كود التفعيل أولاً.'; return; }
    msg.textContent = 'جارٍ التحقق...';
    const r = await LIC.verify(code, CFG.licensePublicKey);
    if (r.ok) {
      S.pro = r; LS.set('license', r.code);
      msg.textContent = 'تم التفعيل. أهلاً ' + (r.payload.n || '') + (r.payload.x ? '، اشتراكك سارٍ حتى ' + r.payload.x : '، عضويتك مدى الحياة') + '.';
      $('#code').value = ''; applyPro(); toast('تم تفعيل الباقة الاحترافية');
    } else {
      msg.textContent = { format: 'الكود غير مكتمل. انسخه كاملاً كما وصلك.', signature: 'الكود غير صحيح.', expired: 'انتهت صلاحية هذا الكود. جدّد اشتراكك من الأسفل.', nocrypto: 'متصفحك لا يدعم التحقق. جرّب متصفحاً آخر.', error: 'تعذر التحقق من الكود.' }[r.why] || 'تعذر التحقق من الكود.';
    }
  }
  async function loadLicense() {
    const code = LS.get('license');
    if (!code) return;
    const r = await LIC.verify(code, CFG.licensePublicKey);
    if (r.ok) { S.pro = r; applyPro(); const b = LS.get('brand') || {}; if (b.logo) { const img = new Image(); img.onload = () => { S.img.logo = img; $('#logoName').textContent = 'شعارك المحفوظ'; $('#logoLabel').classList.add('has'); renderPoster(); }; img.src = b.logo; } if (b.color) { S.ui.color = b.color; $('#color').value = b.color; } }
    else if (r.why === 'expired') { $('#codeMsg').textContent = 'انتهى اشتراكك في ' + r.payload.x + '. جدّده لاستعادة المزايا الاحترافية.'; }
  }

  // ---------- pricing + checkout ----------
  const PRO_FEATS = ['كل القوالب الخمسة', 'بدون علامة لافتة', 'شعارك على التصميم', 'حفظ هويتك: الشعار واللون', 'دعم مباشر عبر واتساب'];
  function renderPlans() {
    const free = `<div class="plan"><h3>مجاني</h3><div class="price">0 <small>ريال</small></div><div class="note"></div>
      <ul><li>كل النصوص لكل المنصات</li><li>سكربت الريلز والهاشتاقات</li><li>قالبان للتصميم</li><li>سطر صغير «صُمّم بـ لافتة»</li></ul>
      <a class="btn ghost" href="#tool">ابدأ الآن</a></div>`;
    $('#plans').innerHTML = free + plans.map(p => `<div class="plan${p.id === 'l' ? ' hot' : ''}"><h3>${esc(p.name)}</h3>
      <div class="price">${esc(p.price)} <small>ريال ${esc(p.per)}</small></div><div class="note">${esc(p.note || '')}</div>
      <ul>${PRO_FEATS.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
      ${isPro() ? '<span class="hint">باقتك مفعّلة</span>' : `<button class="btn ${p.id === 'l' ? 'accent' : 'primary'}" type="button" data-buy="${esc(p.id)}">اشترك</button>`}</div>`).join('');
  }
  function selectedPlan() { const r = $('input[name=plan]:checked'); return plans.find(p => p.id === (r && r.value)) || plans[0]; }
  // no number or email is built in: the owner chooses a channel that is not linked to them in config.js
  function contact() { return { wa: String(CFG.whatsapp || '').replace(/\D/g, ''), mail: String(CFG.email || '').trim() }; }
  function buyLink() {
    const p = selectedPlan(), name = $('#b-name').value.trim(), phone = $('#b-phone').value.trim(), fal = $('#b-fal').value.trim();
    const lines = ['السلام عليكم، أرغب في الاشتراك في لافتة', 'الباقة: ' + p.name + ' (' + p.price + ' ريال ' + p.per + ')'];
    if (name) lines.push('الاسم: ' + name);
    if (phone) lines.push('الجوال: ' + phone);
    if (fal) lines.push('رخصة فال: ' + fal);
    const { wa, mail } = contact(), send = $('#b-wa'), text = lines.join('\n');
    send.hidden = !wa && !mail;
    if (wa) { send.textContent = 'إرسال الطلب عبر واتساب'; send.href = 'https://wa.me/' + wa + '?text=' + encodeURIComponent(text); }
    else if (mail) { send.textContent = 'إرسال الطلب بالبريد'; send.href = 'mailto:' + mail + '?subject=' + encodeURIComponent('اشتراك لافتة: ' + p.name) + '&body=' + encodeURIComponent(text); }
    const pay = $('#b-pay'); pay.hidden = !p.payLink; if (p.payLink) pay.href = p.payLink;
    $('#buyClosed').hidden = !!(wa || mail || p.payLink);
  }
  function openBuy(why, planId) {
    $('#buyWhy').textContent = why || 'كل القوالب، بدون علامة لافتة، وشعارك على كل تصميم.';
    $('#planPick').innerHTML = plans.map((p, i) => `<label><input type="radio" name="plan" value="${esc(p.id)}"${(planId ? p.id === planId : i === plans.length - 1) ? ' checked' : ''}>${esc(p.name)}<small>${esc(p.price)} ريال ${esc(p.per)}</small></label>`).join('');
    const b = LS.get('brand') || {};
    if (!$('#b-name').value) $('#b-name').value = S.f.name || b.name || '';
    if (!$('#b-phone').value) $('#b-phone').value = S.f.phone ? C.localPhone(S.f.phone) : (b.phone ? C.localPhone(b.phone) : '');
    if (!$('#b-fal').value) $('#b-fal').value = S.f.fal || b.fal || '';
    buyLink(); openModal('#buy');
  }
  function sendLead() {
    const sb = CFG.supabase || {};
    if (!sb.url || !sb.anonKey) return;
    const p = selectedPlan(), headers = { apikey: sb.anonKey, 'Content-Type': 'application/json', Prefer: 'return=minimal' };
    if (!String(sb.anonKey).startsWith('sb_')) headers.Authorization = 'Bearer ' + sb.anonKey;
    const row = { plan: p.id, name: $('#b-name').value.trim().slice(0, 80), phone: toDigits($('#b-phone').value).replace(/[^\d+]/g, '').slice(0, 20), fal: toDigits($('#b-fal').value).replace(/\D/g, '').slice(0, 20), source: (location.hostname || 'app').slice(0, 60) };
    try { fetch(sb.url.replace(/\/$/, '') + '/rest/v1/' + (sb.table || 'lafta_leads'), { method: 'POST', headers, body: JSON.stringify(row), keepalive: true }).catch(() => { }); } catch (e) { /* offline or blocked */ }
  }

  // ---------- modal + toast ----------
  let lastFocus = null;
  function openModal(sel) { lastFocus = document.activeElement; const m = $(sel); m.hidden = false; const f = m.querySelector('input, a.btn, button.x'); if (f) f.focus(); }
  function closeModal(sel) { $(sel).hidden = true; if (lastFocus && lastFocus.focus) lastFocus.focus(); }
  let toastT;
  function toast(t) { const el = $('#toast'); el.textContent = t; el.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('show'), 2600); }

  // ---------- static bits ----------
  function buildStatic() {
    $('#f-type').innerHTML = '<option value="">غير محدد</option>' + C.TYPE_ORDER.map(k => `<option value="${k}">${esc(C.TYPES[k][0])}</option>`).join('');
    $('#cities').innerHTML = ['جدة', 'الرياض', 'مكة المكرمة', 'المدينة المنورة', 'الدمام', 'الخبر', 'الظهران', 'الطائف', 'أبها', 'خميس مشيط', 'تبوك', 'بريدة', 'حائل', 'جازان', 'نجران', 'الجبيل', 'ينبع', 'رابغ', 'الأحساء', 'القطيف', 'الباحة', 'الخرج'].map(c => `<option value="${c}">`).join('');
    $('#districts').innerHTML = P.DISTRICTS.map(d => `<option value="${esc(d)}">`).join('');
    $('#samples').innerHTML = SAMPLES.map((s, i) => `<button type="button" data-sample="${i}">${esc(s[0])}</button>`).join('');
    $('#plats').innerHTML = PLATFORMS.map(p => `<button type="button" data-p="${p[0]}"${p[0] === S.ui.platform ? ' class="on"' : ''}>${esc(p[1])}</button>`).join('');
    $('#sizes').innerHTML = Object.keys(PO.SIZES).map(k => `<button type="button" data-size="${k}"${k === S.ui.size ? ' class="on"' : ''}>${esc(PO.SIZES[k][2])}</button>`).join('');
    renderTemplates();
    $('#gets').innerHTML = ['نص إنستقرام', 'رسالة واتساب منسقة', 'وصف تيك توك', 'سطور سناب', 'تغريدة ضمن 280 حرفاً', 'نص رسمي', 'عنوان ووصف لمواقع الإعلانات', 'نسخة إنجليزية', 'سكربت ريلز 15 ثانية', 'هاشتاقات المدينة والحي', 'تصميم ستوري ومنشور ومربع'].map(x => `<li>${esc(x)}</li>`).join('');
    const { wa, mail } = contact();
    $('#contactWa').hidden = $('#contactNum').hidden = $('#salesHint').hidden = !wa && !mail;
    if (wa) { $('#contactWa').href = 'https://wa.me/' + wa; $('#contactNum').textContent = $('#salesNum').textContent = '+' + wa; $('#salesVia').textContent = 'واتساب المبيعات:'; }
    else if (mail) { $('#contactWa').href = 'mailto:' + mail; $('#contactWa').textContent = 'راسلنا بالبريد'; $('#contactNum').textContent = $('#salesNum').textContent = mail; $('#salesVia').textContent = 'بريدنا:'; }
    const here = location.protocol.startsWith('http') ? location.href.split('#')[0] : '';
    $('#shareApp').href = 'https://wa.me/?text=' + encodeURIComponent('جرّب لافتة: الصق إعلانك العقاري واحصل على نص لكل منصة وتصميم جاهز للنشر، مجاناً' + (CFG.siteDomain ? ' https://' + CFG.siteDomain : here ? ' ' + here : ''));
    $('#share').hidden = !(navigator.canShare && navigator.share && !inFrame);
    renderPlans();
  }
  function renderTemplates() {
    $('#tpls').innerHTML = PO.TEMPLATES.map(t => `<button type="button" data-tpl="${t.id}"${t.id === S.ui.tpl ? ' class="on"' : ''}>${esc(t.name)}${t.free || isPro() ? '' : '<small>احترافي</small>'}</button>`).join('');
  }
  function heroDemo() {
    const raw = SAMPLES[0][1];
    $('#heroRaw').textContent = raw;
    const f = P.parse(raw);
    f.name = 'مكتب عقاري'; f.fal = '1100000000'; f.adLicense = '7200000000';
    PO.draw($('#heroCanvas'), f, { tpl: 'bold', size: 'story', color: '#1C3FD1', pro: false, digits: 'latin', domain: CFG.siteDomain || '' });
  }

  function setTab(t) {
    S.ui.tab = t;
    $('#tab-text').classList.toggle('on', t === 'text'); $('#tab-text').setAttribute('aria-selected', t === 'text');
    $('#tab-design').classList.toggle('on', t === 'design'); $('#tab-design').setAttribute('aria-selected', t === 'design');
    $('#pane-text').hidden = t !== 'text'; $('#pane-design').hidden = t !== 'design';
    if (t === 'design') renderPoster();
  }

  // ---------- events ----------
  function bind() {
    $('#parse').addEventListener('click', doParse);
    $('#clear').addEventListener('click', () => {
      $('#raw').value = ''; const b = LS.get('brand') || {};
      S.f = { features: [], purpose: 'sale', type: 'land', city: b.city || CFG.defaultCity || '', name: S.f.name || b.name || '', phone: S.f.phone || b.phone || '', fal: S.f.fal || b.fal || '' };
      S.img.photo = null; S.img.qr = null;
      ['photo', 'qr'].forEach(k => { $('#' + k).value = ''; $('#' + k).closest('.file').classList.remove('has'); });
      $('#photoName').textContent = 'اختياري'; $('#qrName').textContent = 'من منصة الترخيص';
      writeForm(); update(); $('#raw').focus();
    });
    $('#samples').addEventListener('click', e => { const b = e.target.closest('[data-sample]'); if (!b) return; $('#raw').value = SAMPLES[+b.dataset.sample][1]; doParse(); });
    $('#form').addEventListener('input', update);
    $('#form').addEventListener('change', update);
    $$('#f-name, #f-phone, #f-fal, #f-adLicense').forEach(el => el.addEventListener('input', update));
    $('#raw').addEventListener('input', saveSoon);
    $('#raw').addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) doParse(); });
    $('#feats').addEventListener('click', e => {
      const b = e.target.closest('[data-f]'); if (!b) return;
      const x = b.dataset.f, list = S.f.features || (S.f.features = []), i = list.indexOf(x);
      if (i > -1) list.splice(i, 1); else list.push(x);
      b.classList.toggle('on', i < 0); b.setAttribute('aria-pressed', i < 0);
      update();
    });
    const addFeat = () => { const v = $('#featAdd').value.trim(); if (!v) return; (S.f.features || (S.f.features = [])).includes(v) || S.f.features.push(v); $('#featAdd').value = ''; renderFeatures(); update(); };
    $('#featBtn').addEventListener('click', addFeat);
    $('#featAdd').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); addFeat(); } });
    ['photo', 'qr', 'logo'].forEach(k => $('#' + k).addEventListener('change', e => onFile(k, e.target)));
    $('#logoLabel').addEventListener('click', e => { if (!isPro()) { e.preventDefault(); openBuy('الشعار على التصميم ضمن الباقة الاحترافية.'); } });

    $('#tab-text').addEventListener('click', () => setTab('text'));
    $('#tab-design').addEventListener('click', () => setTab('design'));
    $('#plats').addEventListener('click', e => { const b = e.target.closest('[data-p]'); if (!b) return; S.ui.platform = b.dataset.p; $$('#plats button').forEach(x => x.classList.toggle('on', x === b)); renderText(); saveSoon(); });
    $('#tone').addEventListener('change', e => { S.ui.tone = e.target.value; renderText(); saveSoon(); });
    $('#emoji').addEventListener('change', e => { S.ui.emoji = e.target.checked; renderText(); saveSoon(); });
    $('#digits').addEventListener('change', e => { S.ui.digits = e.target.checked ? 'arabic' : 'latin'; renderText(); renderPoster(); saveSoon(); });
    $('#variant').addEventListener('click', () => { S.ui.variant++; renderText(); saveSoon(); });
    $('#copy').addEventListener('click', copyText);

    $('#sizes').addEventListener('click', e => { const b = e.target.closest('[data-size]'); if (!b) return; S.ui.size = b.dataset.size; $$('#sizes button').forEach(x => x.classList.toggle('on', x === b)); renderPoster(); saveSoon(); });
    $('#tpls').addEventListener('click', e => { const b = e.target.closest('[data-tpl]'); if (!b) return; S.ui.tpl = b.dataset.tpl; $$('#tpls button').forEach(x => x.classList.toggle('on', x === b)); renderPoster(); saveSoon(); });
    $('#color').addEventListener('input', e => { S.ui.color = e.target.value; posterSoon(); saveSoon(); });
    ['showPrice', 'showPhone', 'showQR'].forEach(k => $('#' + k).addEventListener('change', e => { S.ui[k] = e.target.checked; renderPoster(); saveSoon(); }));
    $('#dl').addEventListener('click', exportPoster);
    $('#share').addEventListener('click', sharePoster);

    $('#activate').addEventListener('click', activate);
    $('#code').addEventListener('keydown', e => { if (e.key === 'Enter') activate(); });
    document.addEventListener('click', e => { const b = e.target.closest('[data-buy]'); if (b) openBuy('', b.dataset.buy); });
    $('#topBuy').addEventListener('click', e => { e.preventDefault(); openBuy(); });
    $('#planPick').addEventListener('change', buyLink);
    $$('#b-name, #b-phone, #b-fal').forEach(el => el.addEventListener('input', buyLink));
    $('#b-wa').addEventListener('click', sendLead);
    $('#buyClose').addEventListener('click', () => closeModal('#buy'));
    $('#imgClose').addEventListener('click', () => closeModal('#imgModal'));
    $$('.modal').forEach(m => m.addEventListener('click', e => { if (e.target === m) closeModal('#' + m.id); }));
    document.addEventListener('keydown', e => { if (e.key === 'Escape') $$('.modal').forEach(m => { if (!m.hidden) closeModal('#' + m.id); }); });
  }

  // ---------- boot ----------
  function restoreUI(ui) {
    Object.assign(S.ui, ui || {});
    $('#tone').value = S.ui.tone; $('#emoji').checked = S.ui.emoji; $('#digits').checked = S.ui.digits === 'arabic';
    $('#color').value = S.ui.color; ['showPrice', 'showPhone', 'showQR'].forEach(k => { $('#' + k).checked = S.ui[k] !== false; });
    $$('#plats button').forEach(x => x.classList.toggle('on', x.dataset.p === S.ui.platform));
    $$('#sizes button').forEach(x => x.classList.toggle('on', x.dataset.size === S.ui.size));
    $$('#tpls button').forEach(x => x.classList.toggle('on', x.dataset.tpl === S.ui.tpl));
  }
  function start(saved) {
    buildStatic(); bind();
    const d = (saved && saved.f) ? saved : LS.get('draft');
    if (d && d.f) {
      $('#raw').value = d.raw || ''; S.f = Object.assign({ features: [] }, d.f); restoreUI(d.ui);
      $('#sampleNote').hidden = !SAMPLES.some(s => s[1] === d.raw);
      writeForm(); readForm(); renderText(); renderChecklist();
      if (d.ui && d.ui.tab === 'design') setTab('design');
    } else {
      $('#raw').value = SAMPLES[0][1];
      const r = P.parse(SAMPLES[0][1]); delete r.found;
      S.f = Object.assign({ features: [], purpose: 'sale', city: CFG.defaultCity || '' }, r);
      const b = LS.get('brand'); if (b) ['name', 'phone', 'fal'].forEach(k => { if (b[k] && k !== 'phone') S.f[k] = b[k]; });
      writeForm(); readForm(); renderText(); renderChecklist();
    }
    PO.fontsReady().then(() => { heroDemo(); renderPoster(); });
    heroDemo(); renderPoster();
    const linkCode = /[#&?]code=(LFT1\.[A-Za-z0-9_.-]+)/.exec(location.hash + location.search);
    if (linkCode) {
      // one-tap activation from the link in the customer's WhatsApp message
      $('#code').value = linkCode[1];
      try { history.replaceState(null, '', location.pathname); } catch (e) {}
      activate().then(() => $('#activateBox').scrollIntoView({ behavior: 'smooth', block: 'center' }));
    } else loadLicense();
    const hot = window.claude && window.claude.hot;
    if (hot && hot.snapshot) hot.snapshot(() => ({ raw: $('#raw').value, f: S.f, ui: S.ui }));
  }
  const hot0 = window.claude && window.claude.hot;
  if (hot0 && hot0.ready) hot0.ready(start); else start(hot0 && hot0.data);
}
