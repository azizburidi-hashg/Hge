/* Lafta parser: reads a messy Arabic property ad (as forwarded on WhatsApp) and returns structured fields.
   Rules only: no network, no AI. Everything runs in the visitor's browser. */
(function (root) {
  'use strict';

  var AR = '٠١٢٣٤٥٦٧٨٩', FA = '۰۱۲۳۴۵۶۷۸۹';
  var LT = '\\p{L}';
  var NUM = '(\\d{1,3}(?:[,.]\\d{3})+|\\d+(?:[.,]\\d+)?)';
  var PRE = '(?:[وف]?(?:[بلك]?ال|لل|[بلك])?)?'; // Arabic prefixes: و ف ب ل ك ال لل

  // Two copies of the text with identical length: `base` keeps the spelling (for names), `n` is folded for matching.
  function prep(text) {
    var base = String(text || '')
      .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
      .replace(/[٠-٩]/g, function (d) { return AR.indexOf(d); })
      .replace(/[۰-۹]/g, function (d) { return FA.indexOf(d); })
      .replace(/٫/g, '.')
      .replace(/(\d)[٬،](?=\d{3}(?:\D|$))/g, '$1,')
      .replace(/\r/g, '');
    var n = base.replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه');
    return { base: base, n: n };
  }

  // Patterns are folded the same way as the text, so they can be written with normal spelling.
  function fold(s) { return s.replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه'); }
  function rx(src, flags) { return new RegExp(fold(src), (flags || '') + 'u'); }
  // A whole word (with optional Arabic prefixes). Group 1 is the word.
  function word(alts, flags) { return rx('(?:^|[^' + LT + '])' + PRE + '(' + alts + ')(?=[^' + LT + ']|$)', flags); }

  function toNum(s) {
    s = String(s);
    if (/^\d{1,3}([,.]\d{3})+$/.test(s)) return +s.replace(/[,.]/g, '');
    if (s.indexOf(',') > -1 && s.indexOf('.') > -1) return +s.replace(/,/g, '');
    return +s.replace(',', '.');
  }

  var UNITS = { 'واحد': 1, 'اثنين': 2, 'اثنان': 2, 'ثلاث': 3, 'ثلاثه': 3, 'اربع': 4, 'اربعه': 4, 'خمس': 5, 'خمسه': 5, 'ست': 6, 'سته': 6, 'سبع': 7, 'سبعه': 7, 'ثمان': 8, 'ثماني': 8, 'ثمانيه': 8, 'تسع': 9, 'تسعه': 9, 'عشر': 10, 'عشره': 10 };
  var HUND = { 'ميه': 100, 'مائه': 100, 'مايه': 100, 'ميتين': 200, 'مئتين': 200, 'متين': 200, 'ثلاثميه': 300, 'ثلثميه': 300, 'ثلاثمائه': 300, 'اربعميه': 400, 'اربعمائه': 400, 'خمسميه': 500, 'خمسمائه': 500, 'ستميه': 600, 'ستمائه': 600, 'سبعميه': 700, 'سبعمائه': 700, 'ثمانميه': 800, 'ثمنميه': 800, 'ثمانمائه': 800, 'تسعميه': 900, 'تسعمائه': 900 };
  var UNIT_ALTS = Object.keys(UNITS).sort(function (a, b) { return b.length - a.length; }).join('|');
  var HUND_ALTS = Object.keys(HUND).sort(function (a, b) { return b.length - a.length; }).join('|');
  var END = '(?![' + LT + '])';

  // Reads an amount at the start of s: "2,500,000" "2.5 مليون" "مليونين ونص" "750 الف" "خمسميه الف".
  function readAmount(s) {
    var pos = 0, total = 0, any = false, lastMult = 1, m;
    var lead = /^[\s:：\-–=]*(?:(?:السنوي|سنوي|الشهري|شهري|الاجمالي|الكلي|النهائي|المطلوب|المبدئي)\s*[:：\-–=]?\s*)?(?:(?:حتي|الي|بحدود|حدود|في حدود|تقريبا|يبدا من|من)\s*)?(?:(?:ب|بـ|بمبلغ|مبلغ)\s*)?/.exec(s);
    pos = lead ? lead[0].length : 0;
    function take(re) { var r = re.exec(s.slice(pos)); if (r) pos += r[0].length; return r; }
    for (var k = 0; k < 3; k++) {
      var save = pos, v = NaN, mult = 1;
      if (k > 0 && !take(/^\s*و\s*/)) break;
      if ((m = take(rx('^\\s*' + NUM)))) v = toNum(m[1]);
      else if ((m = take(rx('^\\s*(نص|نصف|ربع)\\s*(?=مليون)')))) v = m[1] === 'ربع' ? 0.25 : 0.5;
      else if ((m = take(rx('^\\s*(مليونين|مليونان)' + END)))) { v = 2; mult = 1e6; }
      else if ((m = take(rx('^\\s*(' + UNIT_ALTS + ')\\s+(?=ملايين|الاف|الف)')))) v = UNITS[m[1]];
      else if ((m = take(rx('^\\s*(' + HUND_ALTS + ')' + END)))) v = HUND[m[1]];
      else if (k > 0 && (m = take(rx('^\\s*(نص|نصف|ربع)' + END)))) { total += (m[1] === 'ربع' ? 0.25 : 0.5) * lastMult; any = true; break; }
      else if ((m = take(rx('^\\s*مليون' + END)))) { v = 1; mult = 1e6; }
      if (isNaN(v)) { pos = save; break; }
      if (mult === 1) {
        if (take(rx('^\\s*(مليون|ملايين)' + END))) mult = 1e6;
        else if (take(rx('^\\s*(الف|الاف)' + END))) mult = 1e3;
        else if (take(/^\s*k(?![a-z])/i)) mult = 1e3;
      }
      total += v * mult; lastMult = mult; any = true;
    }
    return any && total > 0 ? { value: total, len: pos } : null;
  }

  var TYPES = [
    ['townhouse', 'تاون ?هاوس'], ['duplex', 'دوبلكس|دبلكس|دوبليكس|دبلوكس'], ['villa', 'فيلا|فيلل|فيله|فله|فلل'],
    ['palace', 'قصر|قصور'], ['apartment', 'شقه|شقق'], ['building', 'عماره|عمائر|عمارات'],
    ['resthouse', 'استراحه|استراحات'], ['chalet', 'شاليه|شاليهات'], ['farm', 'مزرعه|مزارع'],
    ['warehouse', 'مستودع|مستودعات|مخزن|مخازن'], ['land', 'ارض|اراضي|ارضين|قطعه\\s*ارض'],
    ['floor', 'دور|ادوار'], ['showroom', 'معرض|معارض'], ['shop', 'محل|محلات'], ['office', 'مكتب|مكاتب']
  ];

  var CITIES = [
    ['مكه المكرمه', 'مكة المكرمة'], ['المدينه المنوره', 'المدينة المنورة'], ['خميس مشيط', 'خميس مشيط'],
    ['جده', 'جدة'], ['الرياض', 'الرياض'], ['مكه', 'مكة المكرمة'], ['الدمام', 'الدمام'], ['الخبر', 'الخبر'],
    ['الظهران', 'الظهران'], ['الطائف', 'الطائف'], ['الطايف', 'الطائف'], ['ابها', 'أبها'], ['تبوك', 'تبوك'],
    ['بريده', 'بريدة'], ['عنيزه', 'عنيزة'], ['حائل', 'حائل'], ['حايل', 'حائل'], ['جازان', 'جازان'], ['جيزان', 'جازان'],
    ['نجران', 'نجران'], ['الجبيل', 'الجبيل'], ['ينبع', 'ينبع'], ['رابغ', 'رابغ'], ['الاحساء', 'الأحساء'],
    ['القطيف', 'القطيف'], ['الباحه', 'الباحة'], ['سكاكا', 'سكاكا'], ['عرعر', 'عرعر'], ['ثول', 'ثول'], ['الخرج', 'الخرج']
  ];

  // Jeddah districts, used only when the ad names a district without the word "حي".
  // Words that are also common phrases (الشاطئ، السلامة، الجامعة، البلد، الرياض) are left out on purpose.
  var DISTRICTS = ['أبحر الشمالية', 'أبحر الجنوبية', 'مدائن الفهد', 'الأمير فواز', 'الحمراء', 'الروضة', 'الزهراء',
    'النعيم', 'المحمدية', 'الياقوت', 'الصواري', 'اللؤلؤ', 'الفنار', 'الزمرد', 'الشراع', 'الأمواج', 'الفيصلية',
    'الخالدية', 'الرحاب', 'الصفا', 'المروة', 'النهضة', 'الحمدانية', 'البساتين', 'الربوة', 'النسيم', 'الثغر',
    'العزيزية', 'مشرفة', 'الرويس', 'البغدادية', 'الكندرة', 'الشرفية', 'الصالحية', 'السنابل', 'الواحة', 'طيبة',
    'الفروسية', 'النزهة', 'الأندلس', 'الأجواد', 'البوادي', 'الفيحاء', 'المرجان', 'الريان', 'الكوثر', 'الوزيرية',
    'الحرازات', 'ذهبان', 'الهنداوية', 'الثعالبة', 'الصحيفة'];

  var STOP = ['بجده', 'جده', 'في', 'على', 'علي', 'شمال', 'جنوب', 'شرق', 'غرب', 'وسط', 'بمكه', 'مكه', 'بالرياض', 'الرياض',
    'بالمدينه', 'للبيع', 'للايجار', 'للاستثمار', 'مساحه', 'المساحه', 'بمساحه', 'السعر', 'بسعر', 'سعر', 'واجهه', 'شارع',
    'قريب', 'بالقرب', 'بجوار', 'قرب', 'مخطط', 'رقم', 'بلك', 'قطعه', 'ارض', 'فيلا', 'شقه', 'عماره', 'دور', 'مطلوب',
    'الدمام', 'بالدمام', 'الخبر', 'بالخبر', 'و', 'مع', 'من', 'الى', 'الي', 'عن', 'خلف', 'امام', 'مقابل', 'المطلوب',
    'سكني', 'سكنيه', 'تجاري', 'تجاريه', 'جديد', 'جديده', 'فرصه', 'ممتاز', 'ممتازه', 'مميز', 'مميزه', 'بحي', 'حي',
    'الطائف', 'بالطائف', 'مكه المكرمه', 'المدينه'];

  var FEATURES = [
    ['مسبح', 'مسبح|حمام سباحه'], ['مصعد', 'مصعد|اسانسير'], ['مدخل خاص', 'مدخل خاص|مدخل مستقل'], ['مدخلين', 'مدخلين'],
    ['سطح خاص', 'سطح خاص|سطح مستقل'], ['ملحق', 'ملحق'], ['حوش', 'حوش'], ['حديقة', 'حديقه'],
    ['موقف خاص', 'موقف خاص|مواقف خاصه|موقف سياره|موقف مستقل|مظله'], ['غرفة سائق', 'غرفه سائق|غرفه للسائق'],
    ['غرفة خادمة', 'غرفه خادمه|غرفه شغاله|غرفه عامله'], ['مجلس رجال', 'مجلس رجال'], ['مجلس نساء', 'مجلس نساء|مجلس حريم'],
    ['مطبخ راكب', 'مطبخ راكب|مطبخ مجهز'], ['مكيفات', 'مكيفات|مكيف|تكييف'], ['مفروشة', 'مفروشه|مفروش'],
    ['تشطيب فاخر', 'تشطيب فاخر|تشطيب سوبر|سوبر ديلوكس|ديلوكس'], ['منزل ذكي', 'سمارت هوم|منزل ذكي|smart home'],
    ['إطلالة بحرية', 'اطلاله بحريه|اطلاله على البحر|مطل على البحر|يطل على البحر|مطله على البحر'],
    ['قريب من البحر', 'قريب من البحر|بالقرب من البحر|قريبه من البحر'], ['زاوية', 'زاويه|ركنيه|على ركن'],
    ['صك إلكتروني', 'صك الكتروني'], ['مخطط معتمد', 'مخطط معتمد'],
    ['قريب من الخدمات', 'قريب من الخدمات|قريب من جميع الخدمات|قريبه من الخدمات|جميع الخدمات'],
    ['قريب من المسجد', 'قريب من المسجد|بجوار المسجد|بجوار مسجد|قريب من مسجد'], ['قريب من المدارس', 'قريب من المدارس|قريب من مدرسه'],
    ['عداد كهرباء مستقل', 'عداد مستقل|عدادات مستقله|عداد كهرباء مستقل'], ['خزان مستقل', 'خزان مستقل'],
    ['ضمانات', 'ضمانات|ضمان'], ['يقبل التمويل البنكي', 'يقبل التمويل|تمويل بنكي|يصلح للتمويل|قابل للتمويل'],
    ['فرصة استثمارية', 'فرصه استثماريه|فرصه للاستثمار'], ['مؤجرة بالكامل', 'مؤجره بالكامل|مؤجر بالكامل|مؤجره كامل']
  ].map(function (f) { return [f[0], word(f[1], 'i')]; });

  var FLOORS = { 'ارضي': 'الأرضي', 'اول': 'الأول', 'ثاني': 'الثاني', 'ثالث': 'الثالث', 'رابع': 'الرابع', 'خامس': 'الخامس', 'سادس': 'السادس', 'علوي': 'العلوي', 'اخير': 'الأخير' };
  var FACING = { 'شماليه': 'شمالية', 'شمالي': 'شمالية', 'جنوبيه': 'جنوبية', 'جنوبي': 'جنوبية', 'شرقيه': 'شرقية', 'شرقي': 'شرقية', 'غربيه': 'غربية', 'غربي': 'غربية' };

  function countWord(s) {
    if (/^\d+$/.test(s)) return +s;
    return UNITS[s] || null;
  }

  function firstIndex(n, re) { var m = re.exec(n); return m ? m.index : -1; }

  function parse(text) {
    var p = prep(text), n = p.n, base = p.base, r = { features: [], streets: [] }, m, i, a;
    if (!n.trim()) return r;

    // Purpose: the earliest marker wins.
    var marks = [['rent', /للايجار|للاجار|للتاجير|ايجار/], ['wanted', /(?:^|\s)مطلوب(?:\s|$)/], ['invest', /للاستثمار/], ['sale', word('بيع')]];
    var best = -1;
    marks.forEach(function (k) { var at = firstIndex(n, k[1]); if (at > -1 && (best < 0 || at < best)) { best = at; r.purpose = k[0]; } });

    // Type: the earliest mention wins ("عمارة ... 12 شقة" is a building, "شقة في عمارة" an apartment).
    var tBest = -1;
    for (i = 0; i < TYPES.length; i++) {
      var tre = word(TYPES[i][1], 'g'), tm;
      while ((tm = tre.exec(n))) {
        if (TYPES[i][0] === 'office' && /^\s*(?:ال)?(?:عقار|للعقار|للخدمات)/.test(n.slice(tm.index + tm[0].length))) continue;
        if (tBest < 0 || tm.index < tBest) { tBest = tm.index; r.type = TYPES[i][0]; }
        break;
      }
    }

    if (/سكني\s*تجاري|تجاري\s*سكني/.test(n)) r.usage = 'mixed';
    else if (word('تجاريه|تجاري').test(n)) r.usage = 'commercial';
    else if (word('سكنيه|سكني').test(n)) r.usage = 'residential';
    else if (word('زراعيه|زراعي').test(n)) r.usage = 'agricultural';
    else if (word('صناعيه|صناعي').test(n)) r.usage = 'industrial';

    // District after "حي".
    var dm = rx('(?:^|[^' + LT + '])[بف]?حي\\s+((?:ال)?[' + LT + ']+(?:[ \\t]+(?:ال)?[' + LT + ']+){0,2})').exec(n);
    var masked = n;
    if (dm) {
      // Keep one word, or two/three when they read as one name (أبحر الشمالية، الأمير فواز الجنوبي، مدائن الفهد).
      var cap = dm[1], start = dm.index + dm[0].length - cap.length, parts = cap.split(/([ \t]+)/), ws = [], len = 0, words = 0;
      for (i = 0; i < parts.length; i += 2) ws.push(parts[i]);
      var LEAD = ['ابحر', 'الامير', 'مدائن', 'الملك', 'ام', 'ابو', 'بني', 'الشيخ', 'جوهره'];
      var DIRS = ['الشماليه', 'الجنوبيه', 'الشرقيه', 'الغربيه', 'الشمالي', 'الجنوبي', 'الشرقي', 'الغربي', 'الجديد', 'الجديده', 'القديم', 'القديمه'];
      var known = DISTRICTS.map(function (d) { return prep(d).n; });
      words = 1;
      if (ws[1] && STOP.indexOf(ws[1]) < 0 && (LEAD.indexOf(ws[0]) > -1 || DIRS.indexOf(ws[1]) > -1 || known.indexOf(ws[0] + ' ' + ws[1]) > -1)) {
        words = 2;
        if (ws[2] && LEAD.indexOf(ws[0]) > -1 && DIRS.indexOf(ws[2]) > -1) words = 3;
      }
      for (i = 0; i < words * 2 - 1; i++) len += parts[i].length;
      if (words) {
        r.district = base.substr(start, len).trim();
        masked = n.slice(0, start) + ' '.repeat(len) + n.slice(start + len);
      }
    }
    if (!r.district) {
      var dl = DISTRICTS.slice().sort(function (x, y) { return y.length - x.length; });
      for (i = 0; i < dl.length; i++) {
        var dn = prep(dl[i]).n;
        var dre = rx('(?:^|[^' + LT + '])[بف]?(' + dn + ')(?=[^' + LT + ']|$)');
        if ((m = dre.exec(n))) { r.district = dl[i]; break; }
      }
    }

    for (i = 0; i < CITIES.length; i++) {
      if (word(CITIES[i][0]).test(masked)) { r.city = CITIES[i][1]; break; }
    }

    // Build area first, then land area (skipping widths, frontage and build area).
    if ((m = rx('(?:مسطح(?:ات)?\\s*(?:ال)?بناء|مساحه\\s*(?:ال)?بناء|المسطحات)\\s*[:\\-–=]?\\s*' + NUM).exec(n))) r.buildArea = toNum(m[1]);
    if ((m = rx('(?:المساحه|مساحه|مساحتها|مساحته|بمساحه)(?:\\s*(?:الارض|الاجماليه|الكليه|الارضيه))?\\s*[:\\-–=]?\\s*(?:تقريبا\\s*)?' + NUM).exec(n))) {
      var before = n.slice(Math.max(0, m.index - 12), m.index);
      if (!/(بناء|مسطح)\s*$/.test(before)) r.area = toNum(m[1]);
    }
    if (!r.area) {
      var unitRe = rx(NUM + '\\s*(?:م2|م²|م٢|متر\\s*مربع|مترمربع|م\\s*مربع|مترا|متر|م)(?![' + LT + '\\d])', 'g');
      while ((m = unitRe.exec(n))) {
        var back = n.slice(Math.max(0, m.index - 16), m.index);
        if (/(شارع|شوارع|عرض|بعرض|عرضه|طول|بطول|عمق|ارتفاع|واجهه|واجهتها|مسطح|بناء|البناء|بعد|يبعد|مسافه)[^\d]{0,6}$/.test(back)) continue;
        r.area = toNum(m[1]); break;
      }
    }
    if (!r.area && (m = rx(NUM + '\\s*[x×\\*]\\s*' + NUM).exec(n))) { r.dims = toNum(m[1]) + '×' + toNum(m[2]); r.area = toNum(m[1]) * toNum(m[2]); }

    // Streets.
    if ((m = rx('شارعين\\s*(?:عرض\\s*)?' + NUM + '\\s*(?:م|متر)?\\s*(?:و|،|,|/|-)\\s*' + NUM).exec(n))) { r.streets.push(toNum(m[1]), toNum(m[2])); }
    var stRe = rx('(?:شارع|الشارع|شوارع)\\s*(?:عرض|بعرض|عرضه)?\\s*[:\\-–=]?\\s*' + NUM + '(?!\\d)', 'g');
    while ((m = stRe.exec(n))) { a = toNum(m[1]); if (a >= 4 && a <= 120 && r.streets.indexOf(a) < 0) r.streets.push(a); }
    if ((m = rx('عرض\\s*(?:ال)?شارع\\s*[:\\-–=]?\\s*' + NUM).exec(n))) { a = toNum(m[1]); if (r.streets.indexOf(a) < 0) r.streets.push(a); }
    if (word('اربع شوارع|اربعه شوارع|4 شوارع').test(n)) r.streetCount = 4;
    else if (word('ثلاث شوارع|ثلاثه شوارع|3 شوارع').test(n)) r.streetCount = 3;
    else if (word('شارعين').test(n)) r.streetCount = 2;
    if (r.streets.length > 1 && !r.streetCount) r.streetCount = r.streets.length;

    // Facing (adjectives with "ال" belong to district names such as أبحر الشمالية).
    var fRe = rx('(?:^|[^' + LT + '])(ال)?(شماليه|شمالي|جنوبيه|جنوبي|شرقيه|شرقي|غربيه|غربي)(?![' + LT + '])', 'g'), faces = [], lastEnd = -10, joined = false;
    while ((m = fRe.exec(n))) {
      if (m[1]) continue;
      var fv = FACING[m[2]];
      if (faces.indexOf(fv) < 0) { if (faces.length && m.index - lastEnd <= 1) joined = true; faces.push(fv); }
      lastEnd = m.index + m[0].length;
    }
    if (faces.length) r.facing = faces.slice(0, 3).join(joined ? ' ' : ' و');

    // Rooms.
    var cw = '\\d+|' + UNIT_ALTS;
    if ((m = rx('(' + cw + ')\\s*(?:غرف|غرفه)(?:\\s*(?:نوم|للنوم))?(?!\\s*(?:سائق|خادمه|شغاله|غسيل|ملابس|كهرباء|عامله|حارس|للسائق))').exec(n))) r.bedrooms = countWord(m[1]);
    else if ((m = /غرف(?:ه)?\s*(?:ال)?نوم\s*[:\-]?\s*(\d+)/.exec(n))) r.bedrooms = +m[1];
    else if (word('غرفتين|غرفتان').test(n)) r.bedrooms = 2;
    else if (/غرفه\s+و\s*صاله/.test(n)) r.bedrooms = 1;
    if ((m = rx('(' + cw + ')\\s*(?:دورات|دوره|حمامات|حمام)(?:\\s*(?:مياه|ميه))?').exec(n))) r.bathrooms = countWord(m[1]);
    else if (word('دورتين|حمامين').test(n)) r.bathrooms = 2;
    if ((m = rx('(' + cw + ')\\s*(?:صالات|صاله)').exec(n))) r.halls = countWord(m[1]);
    else if (word('صالتين').test(n)) r.halls = 2;
    else if (word('صاله').test(n)) r.halls = 1;
    if ((m = rx('(' + cw + ')\\s*(?:غرف\\s*)?ماستر').exec(n))) r.masters = countWord(m[1]);

    // Age and floor.
    if ((m = /عمر\s*(?:العقار|المبني|المبنى|البناء|الفيلا|العماره)?\s*[:\-]?\s*(\d+)\s*(?:سنه|سنوات|سنين|عام|اعوام)?/.exec(n))) r.age = +m[1];
    else if (word('تحت الانشاء|تحت التشطيب|على الخارطه|علي الخارطه').test(n)) r.age = 'under';
    else if (word('جديد|جديده|لم تسكن|لم يسكن|ما سكنت|اول ساكن|حديثه البناء|حديث البناء|حديث').test(n)) r.age = 0;
    if ((m = /(?:^|[^\p{L}])(?:ال|بال|في ال)?دور\s*(?:ال)?(ارضي|اول|ثاني|ثالث|رابع|خامس|سادس|علوي|اخير|\d+)(?![\p{L}])/u.exec(n))) r.floor = FLOORS[m[1]] || m[1];

    // Prices.
    var cands = [];
    function addAmount(at, hint) {
      var am = readAmount(n.slice(at));
      if (!am) return;
      var after = n.slice(at + am.len, at + am.len + 26);
      var ppm = hint === 'ppm' || /^\s*(?:ريال|ر\.?\s?س|sar|﷼)?\s*(?:لل|ل|\/|في\s*ال)\s*(?:متر|م(?![\p{L}]))/u.test(after);
      var period = /^\s*(?:ريال|ر\.?\s?س)?\s*(?:سنوي|سنويا|بالسنه|في السنه|\/\s*سنه|للسنه)/.test(after) ? 'yearly'
        : /^\s*(?:ريال|ر\.?\s?س)?\s*(?:شهري|شهريا|بالشهر|في الشهر|\/\s*شهر|للشهر)/.test(after) ? 'monthly'
          : /^\s*(?:ريال|ر\.?\s?س)?\s*(?:يومي|يوميا|لليله|بالليله|الليله|لليوم)/.test(after) ? 'daily' : '';
      cands.push({ v: am.value, ppm: ppm, hint: hint, period: period, at: at });
    }
    var kw = /(سعر\s*المتر|سوم\s*المتر|المتر\s*(?:ب|بـ|:|=|-)?(?=\s*\d)|السوم|سوم|الحد|حده|السعر|سعر|بسعر|المطلوب|القيمه|المبلغ|بمبلغ|الاجمالي|اجمالي|الايجار|ايجار|الميزانيه|ميزانيه|بميزانيه)/g;
    while ((m = kw.exec(n))) {
      var k = m[1].replace(/\s+/g, ' ');
      var hint = /متر/.test(k) ? 'ppm' : /سوم/.test(k) ? 'sawm' : /حد/.test(k) ? 'hadd' : 'price';
      if (/^(?:السعر|سعر|بسعر)$/.test(k) && /^\s*المتر/.test(n.slice(m.index + m[0].length))) continue;
      addAmount(m.index + m[0].length, hint);
    }
    var curRe = rx(NUM + '\\s*(?:(?:مليون|ملايين|الف|الاف)\\s*)?(?:ريال|ر\\.?\\s?س|sar|﷼)', 'gi');
    while ((m = curRe.exec(n))) {
      var dup = cands.some(function (c) { return Math.abs(c.at - m.index) < 14; });
      if (!dup) addAmount(m.index, 'price');
    }
    if (!cands.length && (m = rx('(?:(?:نص|نصف|ربع|' + UNIT_ALTS + ')\\s+)?(?:' + NUM + '\\s*)?(?:مليونين|مليون|ملايين)' + END).exec(n))) addAmount(m.index, 'price');

    var isRent = r.purpose === 'rent';
    cands.forEach(function (c) {
      if (c.period) r.rentPeriod = c.period;
      var asPpm = c.ppm || (!isRent && c.v < 30000 && (r.area || r.type === 'land') && c.hint !== 'sawm');
      if (c.hint === 'sawm') { if (!r.sawm) r.sawm = c.v; return; }
      if (asPpm) { if (!r.ppm || c.hint === 'hadd') r.ppm = c.v; }
      else if (!r.total || c.hint === 'hadd') r.total = c.v;
    });
    if (r.sawm && !r.total && !r.ppm) {
      if (!isRent && r.sawm < 30000 && r.area) r.ppm = r.sawm; else r.total = r.sawm;
      r.sawmOnly = true;
    }
    if (word('على السوم|علي السوم|السوم وصل').test(n) && !r.total && !r.ppm) r.priceNote = 'على السوم';
    else if (word('قابل للتفاوض|قابل للتفاهم|للتفاوض').test(n)) r.priceNote = 'قابل للتفاوض';
    else if (word('السعر نهائي|نهائي').test(n)) r.priceNote = 'نهائي';
    if (isRent && !r.rentPeriod) r.rentPeriod = /شهري|شهريا|بالشهر/.test(n) ? 'monthly' : /يومي|لليله|بالليله|الليله/.test(n) ? 'daily' : 'yearly';
    if ((m = /(?:الدخل|دخل|دخلها|دخله)\s*(?:السنوي|سنوي|الشهري)?\s*/.exec(n))) { var inc = readAmount(n.slice(m.index + m[0].length)); if (inc && inc.value >= 1000) r.income = inc.value; }

    FEATURES.forEach(function (f) { if (f[1].test(n) && r.features.indexOf(f[0]) < 0) r.features.push(f[0]); });
    if (r.features.indexOf('زاوية') > -1) r.corner = true;
    if (r.features.indexOf('مدخلين') > -1 && r.features.indexOf('مدخل خاص') > -1) r.features.splice(r.features.indexOf('مدخل خاص'), 1);

    // Contact and licences.
    if ((m = /(?:^|[^\d+])((?:\+?966|00966|0)?\s*5\d(?:[\s\-]?\d){7})(?!\d)/.exec(n))) {
      var d = m[1].replace(/\D/g, '');
      if (d.indexOf('00966') === 0) d = d.slice(2);
      if (d[0] === '0') d = '966' + d.slice(1);
      if (d[0] === '5') d = '966' + d;
      r.phone = d;
    }
    if ((m = /(?:فال|رخصه\s*فال|رخصه\s*الوساطه|ترخيص\s*فال|رقم\s*الرخصه|رخصه\s*رقم)\s*(?:العقاريه)?\s*(?:رقم)?\s*[:\-#]?\s*(\d{7,12})/.exec(n))) r.fal = m[1];
    if ((m = /(?:ترخيص\s*(?:ال)?اعلان(?:\s*(?:ال)?عقاري)?|رخصه\s*(?:ال)?اعلان|رقم\s*(?:ال)?اعلان|رقم\s*الترخيص)\s*(?:رقم)?\s*[:\-#]?\s*(\d{6,14})/.exec(n))) r.adLicense = m[1];
    if (r.fal && r.adLicense === r.fal) delete r.adLicense;

    r.found = Object.keys(r).filter(function (k) {
      var v = r[k];
      return k !== 'found' && v !== undefined && v !== null && v !== '' && !(Array.isArray(v) && !v.length);
    });
    return r;
  }

  root.LaftaParser = { parse: parse, prep: prep, readAmount: readAmount, DISTRICTS: DISTRICTS };
})(typeof window !== 'undefined' ? window : globalThis);
