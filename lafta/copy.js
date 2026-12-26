/* Lafta copy: builds ready-to-post text for each platform from the property fields. Templates only, no AI. */
(function (root) {
  'use strict';

  var T = {
    land: ['أرض', 'أراضي', 1, 'Land'], villa: ['فيلا', 'فلل', 1, 'Villa'], apartment: ['شقة', 'شقق', 1, 'Apartment'],
    floor: ['دور', 'أدوار', 0, 'Floor'], duplex: ['دبلكس', 'دبلكسات', 0, 'Duplex'], townhouse: ['تاون هاوس', 'تاون هاوس', 0, 'Townhouse'],
    building: ['عمارة', 'عمائر', 1, 'Building'], resthouse: ['استراحة', 'استراحات', 1, 'Rest house'], chalet: ['شاليه', 'شاليهات', 0, 'Chalet'],
    farm: ['مزرعة', 'مزارع', 1, 'Farm'], warehouse: ['مستودع', 'مستودعات', 0, 'Warehouse'], showroom: ['معرض', 'معارض', 0, 'Showroom'],
    shop: ['محل', 'محلات', 0, 'Shop'], office: ['مكتب', 'مكاتب', 0, 'Office'], palace: ['قصر', 'قصور', 0, 'Palace']
  };
  var TYPE_ORDER = ['land', 'villa', 'apartment', 'floor', 'duplex', 'townhouse', 'building', 'resthouse', 'chalet', 'farm', 'warehouse', 'showroom', 'shop', 'office', 'palace'];
  var USAGE = {
    residential: ['سكني', 'سكنية', 'Residential'], commercial: ['تجاري', 'تجارية', 'Commercial'],
    mixed: ['سكني تجاري', 'سكنية تجارية', 'Residential/commercial'], agricultural: ['زراعي', 'زراعية', 'Agricultural'],
    industrial: ['صناعي', 'صناعية', 'Industrial']
  };
  var PURPOSE = { sale: 'للبيع', rent: 'للإيجار', invest: 'للاستثمار', wanted: 'مطلوب' };
  var PURPOSE_EN = { sale: 'for Sale', rent: 'for Rent', invest: 'for Investment', wanted: 'Wanted' };
  var PERIOD = { yearly: 'سنوياً', monthly: 'شهرياً', daily: 'لليلة' };
  var PERIOD_EN = { yearly: '/year', monthly: '/month', daily: '/night' };
  var CITY_EN = { 'جدة': 'Jeddah', 'الرياض': 'Riyadh', 'مكة المكرمة': 'Makkah', 'المدينة المنورة': 'Madinah', 'الدمام': 'Dammam', 'الخبر': 'Khobar', 'الظهران': 'Dhahran', 'الطائف': 'Taif', 'أبها': 'Abha', 'خميس مشيط': 'Khamis Mushait', 'تبوك': 'Tabuk', 'بريدة': 'Buraydah', 'عنيزة': 'Unaizah', 'حائل': 'Hail', 'جازان': 'Jazan', 'نجران': 'Najran', 'الجبيل': 'Jubail', 'ينبع': 'Yanbu', 'رابغ': 'Rabigh', 'الأحساء': 'Al Ahsa', 'القطيف': 'Qatif', 'الباحة': 'Al Baha', 'سكاكا': 'Sakaka', 'عرعر': 'Arar', 'ثول': 'Thuwal', 'الخرج': 'Al Kharj' };
  var CITY_SHORT = { 'مكة المكرمة': 'مكة', 'المدينة المنورة': 'المدينة' };
  var DIST_EN = { 'أبحر الشمالية': 'North Obhur', 'ابحر الشمالية': 'North Obhur', 'أبحر الجنوبية': 'South Obhur', 'ابحر الجنوبية': 'South Obhur', 'مدائن الفهد': 'Madain Al Fahd', 'الحمراء': 'Al Hamra', 'الروضة': 'Al Rawdah', 'الزهراء': 'Al Zahra', 'النعيم': 'Al Naeem', 'المحمدية': 'Al Muhammadiyah', 'الياقوت': 'Al Yaqut', 'الصواري': 'Al Sawari', 'اللؤلؤ': 'Al Lulu', 'الفنار': 'Al Fanar', 'الزمرد': 'Al Zumorrud', 'الشراع': 'Al Shiraa', 'الأمواج': 'Al Amwaj', 'الفيصلية': 'Al Faisaliyah', 'الخالدية': 'Al Khalidiyah', 'الرحاب': 'Al Rehab', 'الصفا': 'Al Safa', 'المروة': 'Al Marwah', 'النهضة': 'Al Nahdah', 'الحمدانية': 'Al Hamdaniyah', 'البساتين': 'Al Basateen', 'الربوة': 'Al Rabwah', 'النسيم': 'Al Naseem', 'الثغر': 'Al Thaghr', 'العزيزية': 'Al Aziziyah', 'مشرفة': 'Mushrifah', 'الرويس': 'Al Ruwais', 'البغدادية': 'Al Baghdadiyah', 'الكندرة': 'Al Kandarah', 'الشرفية': 'Al Sharafiyah', 'الصالحية': 'Al Salhiyah', 'السنابل': 'Al Sanabel', 'الواحة': 'Al Waha', 'طيبة': 'Taibah', 'الفروسية': 'Al Furusiyah', 'النزهة': 'Al Nuzhah', 'الأندلس': 'Al Andalus', 'الأجواد': 'Al Ajwad', 'البوادي': 'Al Bawadi', 'الفيحاء': 'Al Faiha', 'المرجان': 'Al Murjan', 'الريان': 'Al Rayyan', 'الكوثر': 'Al Kawthar', 'الوزيرية': 'Al Waziriyah', 'الحرازات': 'Al Harazat', 'ذهبان': 'Dhahban', 'الهنداوية': 'Al Hindawiyah', 'الثعالبة': 'Al Thaalibah', 'الصحيفة': 'Al Sahifah', 'الشاطئ': 'Al Shati', 'السلامة': 'Al Salamah', 'الرياض': 'Al Riyadh' };
  var FEAT_EN = { 'مسبح': 'Swimming pool', 'مصعد': 'Elevator', 'مدخل خاص': 'Private entrance', 'مدخلين': 'Two entrances', 'سطح خاص': 'Private roof', 'ملحق': 'Annex', 'حوش': 'Courtyard', 'حديقة': 'Garden', 'موقف خاص': 'Private parking', 'غرفة سائق': "Driver's room", 'غرفة خادمة': "Maid's room", 'مجلس رجال': "Men's majlis", 'مجلس نساء': "Women's majlis", 'مطبخ راكب': 'Fitted kitchen', 'مكيفات': 'Air conditioning', 'مفروشة': 'Furnished', 'تشطيب فاخر': 'Premium finishing', 'منزل ذكي': 'Smart home', 'إطلالة بحرية': 'Sea view', 'قريب من البحر': 'Near the sea', 'زاوية': 'Corner plot', 'صك إلكتروني': 'Electronic title deed', 'مخطط معتمد': 'Approved plan', 'قريب من الخدمات': 'Close to services', 'قريب من المسجد': 'Near a mosque', 'قريب من المدارس': 'Near schools', 'عداد كهرباء مستقل': 'Separate electricity meter', 'خزان مستقل': 'Separate water tank', 'ضمانات': 'Warranties', 'يقبل التمويل البنكي': 'Bank financing accepted', 'فرصة استثمارية': 'Investment opportunity', 'مؤجرة بالكامل': 'Fully leased' };
  var FACE_EN = { 'شمالية': 'North', 'جنوبية': 'South', 'شرقية': 'East', 'غربية': 'West' };
  var FLOOR_EN = { 'الأرضي': 'Ground', 'الأول': '1st', 'الثاني': '2nd', 'الثالث': '3rd', 'الرابع': '4th', 'الخامس': '5th', 'السادس': '6th', 'العلوي': 'Upper', 'الأخير': 'Top' };
  var NOTE_EN = { 'قابل للتفاوض': 'Negotiable', 'نهائي': 'Final price', 'على السوم': 'Open to offers' };
  var ALL_FEATURES = Object.keys(FEAT_EN);

  var EMO = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{1F1E6}-\u{1F1FF}]\uFE0F?\s?/gu;

  function fmt(v) { return Math.round(+v).toLocaleString('en-US'); }
  function trimNum(x) { return String(+(+x).toFixed(2)); }
  function money(v) { return fmt(v) + ' ريال'; }
  function moneyShort(v) {
    if (v >= 1e6) return trimNum(v / 1e6) + ' مليون ريال';
    if (v >= 1e4 && v % 1000 === 0) return fmt(v / 1000) + ' ألف ريال';
    return money(v);
  }
  function clean(s) { return String(s || '').replace(/^\s*حي\s+/, '').trim(); }
  function has(v) { return v !== undefined && v !== null && v !== '' && !(typeof v === 'number' && isNaN(v)); }
  function localPhone(d) { d = String(d || '').replace(/\D/g, ''); return d.indexOf('966') === 0 ? '0' + d.slice(3) : d; }
  function intlPhone(d) { d = String(d || '').replace(/\D/g, ''); if (d.indexOf('966') !== 0) return d; return '+966 ' + d.slice(3, 5) + ' ' + d.slice(5, 8) + ' ' + d.slice(8); }
  function yearsAr(n) { n = +n; if (n === 1) return 'سنة واحدة'; if (n === 2) return 'سنتان'; if (n >= 3 && n <= 10) return n + ' سنوات'; return n + ' سنة'; }
  function translit(s) {
    var map = { 'ا': 'a', 'أ': 'a', 'إ': 'i', 'آ': 'aa', 'ب': 'b', 'ت': 't', 'ث': 'th', 'ج': 'j', 'ح': 'h', 'خ': 'kh', 'د': 'd', 'ذ': 'dh', 'ر': 'r', 'ز': 'z', 'س': 's', 'ش': 'sh', 'ص': 's', 'ض': 'd', 'ط': 't', 'ظ': 'z', 'ع': 'a', 'غ': 'gh', 'ف': 'f', 'ق': 'q', 'ك': 'k', 'ل': 'l', 'م': 'm', 'ن': 'n', 'ه': 'h', 'و': 'w', 'ي': 'y', 'ة': 'ah', 'ى': 'a', 'ء': '', 'ئ': 'e', 'ؤ': 'o' };
    return s.split(/\s+/).map(function (w) {
      var pre = '';
      if (w.indexOf('ال') === 0 && w.length > 3) { pre = 'Al '; w = w.slice(2); }
      var out = w.split('').map(function (c) { return map[c] !== undefined ? map[c] : c; }).join('')
        .replace(/([^aeiou])w([^aeiou]|$)/g, '$1u$2').replace(/([^aeiou])y([^aeiou]|$)/g, '$1i$2');
      return pre + out.charAt(0).toUpperCase() + out.slice(1);
    }).join(' ');
  }

  function streets(f) {
    var w = (f.streets || []).filter(function (x) { return +x > 0; }), c = +f.streetCount || 0;
    if (w.length >= 2) return ['الشوارع', w.map(function (x) { return x + ' م'; }).join(' و')];
    if (w.length === 1 && c < 2) return ['الشارع', w[0] + ' م' + (f.corner ? '، زاوية' : '')];
    if (w.length === 1) return ['الشوارع', (c === 2 ? 'شارعان' : c + ' شوارع') + '، أعرضها ' + w[0] + ' م'];
    if (c >= 2) return ['الشوارع', c === 2 ? 'شارعان' : c + ' شوارع'];
    return null;
  }

  function view(f, o) {
    f = f || {}; o = o || {};
    var t = T[f.type] || ['عقار', 'عقارات', 0, 'Property'], fem = !!t[2];
    var u = f.usage && USAGE[f.usage] ? USAGE[f.usage][fem ? 1 : 0] : '';
    var dist = clean(f.district), city = clean(f.city);
    var purposeKey = PURPOSE[f.purpose] ? f.purpose : 'sale';
    var v = {
      f: f, fem: fem, typeS: t[0], typeP: t[1], typeEn: t[3], typeFull: t[0] + (u ? ' ' + u : ''),
      usageEn: f.usage && USAGE[f.usage] ? USAGE[f.usage][2] : '', purposeKey: purposeKey, purpose: PURPOSE[purposeKey],
      district: dist, city: city, cityShort: CITY_SHORT[city] || city,
      whereShort: dist ? 'حي ' + dist : city, where: dist ? 'حي ' + dist + (city ? '، ' + city : '') : city,
      areaTxt: has(f.area) && +f.area ? fmt(f.area) + ' م²' : '', phone: localPhone(f.phone), features: (f.features || []).slice()
    };
    v.inWhere = v.where ? ' في ' + v.where : '';
    v.inShort = v.whereShort ? ' في ' + v.whereShort : '';
    v.title = purposeKey === 'wanted' ? 'مطلوب ' + v.typeFull + v.inWhere : v.typeFull + ' ' + v.purpose + v.inWhere;

    var rent = purposeKey === 'rent', per = rent ? ' ' + (PERIOD[f.rentPeriod] || PERIOD.yearly) : '';
    var pr = { label: purposeKey === 'wanted' ? 'الميزانية' : rent ? 'الإيجار' : 'السعر', main: '', sub: '', short: '', note: '' };
    if (+f.total) { pr.main = money(f.total) + per; pr.short = moneyShort(f.total) + per; }
    if (+f.ppm) {
      var pp = money(f.ppm) + ' للمتر';
      if (pr.main) pr.sub = pp;
      else { pr.main = pp; pr.short = fmt(f.ppm) + ' ريال للمتر'; if (+f.area && !rent) pr.sub = 'الإجمالي ' + money(f.ppm * f.area); }
    }
    if (!pr.main && f.priceNote === 'على السوم') pr.main = pr.short = 'على السوم';
    if (f.priceNote && f.priceNote !== 'على السوم') pr.note = f.priceNote;
    if (+f.sawm && !f.sawmOnly) pr.sawm = money(f.sawm) + (+f.sawm < 30000 && +f.area ? ' للمتر' : '');
    v.price = pr;

    var s = [];
    if (v.areaTxt) s.push(['المساحة', v.areaTxt, '📐']);
    if (+f.buildArea) s.push(['مسطحات البناء', fmt(f.buildArea) + ' م²', '🏗️']);
    if (f.facing) s.push(['الواجهة', f.facing, '🧭']);
    var st = streets(f); if (st) s.push([st[0], st[1], '🛣️']);
    if (+f.bedrooms) s.push(['غرف النوم', f.bedrooms + (+f.masters ? ' (منها ' + f.masters + ' ماستر)' : ''), '🛏️']);
    if (+f.bathrooms) s.push(['دورات المياه', String(f.bathrooms), '🚿']);
    if (+f.halls) s.push(['الصالات', String(f.halls), '🛋️']);
    if (f.floor) s.push(['الدور', f.floor, '🏢']);
    if (has(f.age) && f.type !== 'land') s.push(['عمر العقار', f.age === 'under' ? 'تحت الإنشاء' : +f.age === 0 ? 'جديد' : yearsAr(f.age), '📅']);
    if (+f.income) s.push(['الدخل السنوي', money(f.income), '💵']);
    v.specs = s;

    var legal = [];
    if (f.name) legal.push('المعلن: ' + f.name);
    if (f.fal) legal.push('رخصة فال: ' + f.fal);
    if (f.adLicense) legal.push('رقم ترخيص الإعلان: ' + f.adLicense);
    v.legal = legal;
    v.licShort = f.adLicense ? 'ترخيص الإعلان ' + f.adLicense : '';
    return v;
  }

  var HOOKS = {
    sale: [
      function (v) { return v.title; },
      function (v) { return '📍 ' + v.typeFull + ' ' + v.purpose + v.inShort; },
      function (v) { return 'عرض جديد' + v.inShort + ': ' + v.typeFull + (v.areaTxt ? ' بمساحة ' + v.areaTxt : ''); },
      function (v) { return 'لمن يبحث عن ' + v.typeS + v.inShort + ' 👇'; },
      function (v) { return [v.typeFull + ' ' + v.purpose, v.areaTxt, v.whereShort].filter(Boolean).join(' | '); }
    ],
    rent: [
      function (v) { return v.title; },
      function (v) { return 'متاح للإيجار: ' + v.typeFull + v.inShort + ' 🔑'; },
      function (v) { return 'لمن يبحث عن ' + v.typeS + ' للإيجار' + v.inShort + ' 👇'; },
      function (v) { return [v.typeFull + ' للإيجار', v.areaTxt, v.whereShort].filter(Boolean).join(' | '); }
    ],
    wanted: [
      function (v) { return v.title; },
      function (v) { return 'نبحث عن ' + v.typeFull + v.inShort + ' 🔎'; },
      function (v) { return 'هل لديك ' + v.typeS + v.inShort + '؟ تواصل معنا'; }
    ],
    invest: [
      function (v) { return v.title; },
      function (v) { return 'فرصة استثمارية: ' + v.typeFull + v.inShort + ' 📈'; },
      function (v) { return [v.typeFull + ' للاستثمار', v.areaTxt, v.whereShort].filter(Boolean).join(' | '); }
    ]
  };
  var CTA = ['📲 للاستفسار والمعاينة تواصل معنا واتساب', '📩 راسلنا واتساب للتفاصيل الكاملة', '🔑 المعاينة متاحة، تواصل معنا', '📞 تواصل الآن للتفاصيل'];
  var CTA_WANTED = ['📲 عندك المطلوب؟ تواصل معنا واتساب', '📩 راسلنا واتساب إن كان لديك عرض مناسب'];

  function pick(arr, i) { return arr[((i % arr.length) + arr.length) % arr.length]; }
  function hook(v, o) { return o.tone === 'formal' ? v.title : pick(HOOKS[v.purposeKey] || HOOKS.sale, o.variant || 0)(v); }
  function cta(v, o) {
    if (o.tone === 'formal') return 'للاستفسار والتواصل:';
    return pick(v.purposeKey === 'wanted' ? CTA_WANTED : CTA, o.variant || 0) + ':';
  }
  function specLines(v, o, bold) {
    return v.specs.map(function (s) {
      var k = bold ? '*' + s[0] + ':*' : s[0] + ':';
      return (o.emoji ? s[2] + ' ' : '• ') + k + ' ' + s[1];
    });
  }
  function priceLines(v, o, bold) {
    var p = v.price, out = [];
    if (!p.main) return out;
    var k = bold ? '*' + p.label + ':*' : p.label + ':';
    out.push((o.emoji ? '💰 ' : '• ') + k + ' ' + p.main + (p.sub ? ' (' + p.sub + ')' : ''));
    if (p.sawm) out.push((o.emoji ? '🔨 ' : '• ') + (bold ? '*السوم الحالي:*' : 'السوم الحالي:') + ' ' + p.sawm);
    if (p.note) out.push((o.emoji ? '🤝 ' : '• ') + p.note);
    return out;
  }
  function featLine(v, o, sep) { return v.features.length ? (o.emoji ? '✨ ' : '') + 'المميزات: ' + v.features.join(sep || '، ') : ''; }
  function block(parts) { return parts.filter(function (p) { return p && (!Array.isArray(p) || p.length); }).map(function (p) { return Array.isArray(p) ? p.join('\n') : p; }).join('\n\n'); }
  function contact(v, o) { return v.phone ? cta(v, o) + ' ' + v.phone : ''; }

  function clean0(s) { return s.replace(/[^\p{L}\p{N}_]/gu, ''); }
  function hashtags(v, n) {
    var c = v.cityShort, cT = c ? c.replace(/\s+/g, '_') : '', bC = c ? 'ب' + cT : '';
    var pT = { sale: 'للبيع', rent: 'للايجار', invest: 'للاستثمار', wanted: 'مطلوب' }[v.purposeKey];
    var tp = v.typeP.replace(/\s+/g, '_'), ts = v.typeS.replace(/\s+/g, '_'), d = v.district ? v.district.replace(/\s+/g, '_') : '';
    var list = [];
    if (v.purposeKey === 'wanted') { list.push('مطلوب_' + ts + (bC ? '_' + bC : '')); list.push('مطلوب_' + ts); }
    else { if (bC) list.push(tp + '_' + pT + '_' + bC); list.push(tp + '_' + pT); }
    if (cT) list.push('عقارات_' + cT);
    if (d) { list.push('حي_' + d); list.push(d); }
    if (cT) list.push(cT);
    if (v.purposeKey === 'rent') list.push('ايجار', 'عقارات_للايجار'); else list.push('استثمار_عقاري');
    list.push('عقارات', 'عقار', 'عقارات_السعودية', 'وسيط_عقاري', 'تسويق_عقاري');
    var seen = {}, out = [];
    list.forEach(function (t) { t = clean0(t); if (t && !seen[t]) { seen[t] = 1; out.push('#' + t); } });
    return out.slice(0, n || 12);
  }

  function xLen(s) {
    var n = 0;
    for (var ch of s) {
      var c = ch.codePointAt(0);
      n += (c <= 0x10FF || (c >= 0x2000 && c <= 0x200D) || (c >= 0x2010 && c <= 0x201F) || (c >= 0x2032 && c <= 0x2037)) ? 1 : 2;
    }
    return n;
  }

  function compactSpecs(v, max) {
    return v.specs.slice(0, max || 3).map(function (s) {
      if (s[0] === 'المساحة') return s[1];
      if (s[0] === 'الواجهة') return 'واجهة ' + s[1];
      if (s[0] === 'الشارع') return 'شارع ' + s[1];
      if (s[0] === 'غرف النوم') return s[1].replace(/ \(.*\)/, '') + ' غرف';
      return s[0] + ' ' + s[1];
    }).join(' • ');
  }

  var GEN = {
    instagram: function (v, o) {
      return block([hook(v, o), specLines(v, o).concat(priceLines(v, o)), featLine(v, o, ' • '), contact(v, o), v.legal.join(' | '), '.\n' + hashtags(v, 14).join(' ')]);
    },
    whatsapp: function (v, o) {
      var feats = v.features.length ? ['✨ *المميزات:*'].concat(v.features.map(function (x) { return (o.emoji ? '▫️ ' : '- ') + x; })) : [];
      if (!o.emoji && feats.length) feats[0] = '*المميزات:*';
      return block(['*' + v.title + '*', specLines(v, o, true).concat(priceLines(v, o, true)), feats, contact(v, o), v.legal]);
    },
    tiktok: function (v, o) {
      var line2 = [v.areaTxt, v.price.short].filter(Boolean).join(' • ');
      return block([[hook(v, o), line2, v.phone ? (o.emoji ? '📲 ' : '') + 'واتساب ' + v.phone : '', v.licShort].filter(Boolean), hashtags(v, 6).join(' ')]);
    },
    snapchat: function (v, o) {
      return [(o.emoji ? '📍 ' : '') + v.typeFull + ' ' + (v.purposeKey === 'wanted' ? 'مطلوب' : v.purpose) + (v.whereShort ? ' | ' + v.whereShort : ''),
        [v.areaTxt, v.price.short].filter(Boolean).join(' • '), v.phone ? (o.emoji ? '📲 ' : '') + v.phone : '', v.licShort].filter(Boolean).join('\n');
    },
    x: function (v, o) {
      var tags = hashtags(v, 3), sp = compactSpecs(v, 3), h = hook(v, o);
      function build(level) {
        var lines = [level < 3 ? h : v.title];
        if (level < 2 && sp) lines.push(sp);
        if (v.price.short) lines.push((o.emoji ? '💰 ' : '') + v.price.short);
        if (v.phone) lines.push((o.emoji ? '📲 ' : '') + 'واتساب ' + v.phone);
        if (v.licShort) lines.push(v.licShort);
        if (level < 1) lines.push(tags.join(' '));
        return lines.join('\n');
      }
      for (var l = 0; l < 4; l++) { var t = build(l); if (xLen(t) <= 280) return t; }
      return build(3);
    },
    formal: function (v, o) {
      var oo = { emoji: false, tone: 'formal', variant: 0 };
      var feats = v.features.length ? ['المميزات:'].concat(v.features.map(function (x) { return '• ' + x; })) : [];
      return block([v.title, specLines(v, oo).concat(priceLines(v, oo)), feats, v.phone ? 'للتواصل: ' + v.phone : '', v.legal]);
    },
    portal: function (v, o) {
      var s = v.specs.map(function (x) { return x[0] + ' ' + x[1]; });
      var desc = [v.typeFull + (v.purposeKey === 'wanted' ? ' مطلوب' : ' ' + v.purpose) + v.inWhere + '.'];
      if (s.length) desc.push(s.join('، ') + '.');
      if (v.features.length) desc.push('المميزات: ' + v.features.join('، ') + '.');
      if (v.price.main) desc.push(v.price.label + ': ' + v.price.main + (v.price.sub ? ' (' + v.price.sub + ')' : '') + (v.price.note ? '، ' + v.price.note : '') + '.');
      if (v.phone) desc.push('للتواصل: ' + v.phone);
      var title = v.title.length > 70 ? v.title.slice(0, 69) + '…' : v.title;
      return block(['العنوان:\n' + title, 'الوصف:\n' + desc.join('\n'), v.legal]);
    },
    english: function (v) {
      var f = v.f, cityEn = CITY_EN[v.city] || (v.city ? translit(v.city) : ''), distEn = v.district ? (DIST_EN[v.district] || translit(v.district)) : '';
      var whereEn = [distEn, cityEn].filter(Boolean).join(', ');
      var title = v.purposeKey === 'wanted' ? 'Wanted: ' + (v.usageEn ? v.usageEn + ' ' : '') + v.typeEn + (whereEn ? ' in ' + whereEn : '')
        : (v.usageEn ? v.usageEn + ' ' : '') + v.typeEn + ' ' + PURPOSE_EN[v.purposeKey] + (whereEn ? ' in ' + whereEn : '');
      var L = [];
      if (+f.area) L.push('Area: ' + fmt(f.area) + ' sqm');
      if (+f.buildArea) L.push('Built-up area: ' + fmt(f.buildArea) + ' sqm');
      if (f.facing) L.push('Facing: ' + f.facing.replace(/شمالية|جنوبية|شرقية|غربية/g, function (m) { return FACE_EN[m]; }).replace(/ و/g, ' & ').replace(/ /g, '-').replace(/-&-/g, ' & '));
      var w = (f.streets || []).filter(function (x) { return +x > 0; });
      if (w.length) L.push((w.length > 1 ? 'Streets: ' : 'Street: ') + w.map(function (x) { return x + ' m'; }).join(' & ') + (f.corner ? ' (corner)' : ''));
      else if (+f.streetCount > 1) L.push('Streets: ' + f.streetCount);
      var rooms = [];
      if (+f.bedrooms) rooms.push('Bedrooms: ' + f.bedrooms + (+f.masters ? ' (' + f.masters + ' master)' : ''));
      if (+f.bathrooms) rooms.push('Bathrooms: ' + f.bathrooms);
      if (+f.halls) rooms.push('Living rooms: ' + f.halls);
      if (rooms.length) L.push(rooms.join(' | '));
      if (f.floor) L.push('Floor: ' + (FLOOR_EN[f.floor] || f.floor));
      if (has(f.age) && f.type !== 'land') L.push('Age: ' + (f.age === 'under' ? 'Under construction' : +f.age === 0 ? 'New' : f.age + (+f.age === 1 ? ' year' : ' years')));
      if (+f.income) L.push('Annual income: SAR ' + fmt(f.income));
      var per = v.purposeKey === 'rent' ? (PERIOD_EN[f.rentPeriod] || '/year') : '';
      var pr = '';
      if (+f.total) pr = 'SAR ' + fmt(f.total) + per + (+f.ppm ? ' (SAR ' + fmt(f.ppm) + '/sqm)' : '');
      else if (+f.ppm) pr = 'SAR ' + fmt(f.ppm) + '/sqm' + (+f.area && v.purposeKey !== 'rent' ? ' (total SAR ' + fmt(f.ppm * f.area) + ')' : '');
      else if (f.priceNote === 'على السوم') pr = 'Open to offers';
      if (pr) L.push((v.purposeKey === 'wanted' ? 'Budget: ' : 'Price: ') + pr + (f.priceNote && NOTE_EN[f.priceNote] && f.priceNote !== 'على السوم' ? ', ' + NOTE_EN[f.priceNote] : ''));
      var feats = v.features.map(function (x) { return FEAT_EN[x] || x; });
      var legal = [];
      if (f.name) legal.push('Advertiser: ' + f.name);
      if (f.fal) legal.push('FAL license: ' + f.fal);
      if (f.adLicense) legal.push('Ad license: ' + f.adLicense);
      return block([title, L.map(function (x) { return '• ' + x; }), feats.length ? 'Features: ' + feats.join(', ') : '', v.phone ? 'Contact (WhatsApp): ' + intlPhone(f.phone) : '', legal.join(' | ')]);
    },
    reels: function (v, o) {
      var f = v.f, st = streets(f), facts = [v.areaTxt, f.facing ? 'واجهة ' + f.facing : '', st ? st[1].replace(/^(\d)/, 'شارع $1') : ''].filter(Boolean).join(' • ');
      var three = v.features.slice(0, 3);
      if (!three.length) three = v.specs.filter(function (s) { return /غرف|دورات|الصالات|الدور|عمر/.test(s[0]); }).slice(0, 3).map(function (s) { return s[0] + ' ' + s[1]; });
      var opener = v.purposeKey === 'wanted' ? 'مطلوب ' + v.typeFull + v.inShort : v.typeFull + v.inShort + (v.price.short ? ' بـ ' + v.price.short : '');
      var vo = [];
      if (v.purposeKey === 'wanted') vo.push('هل لديك ' + v.typeS + v.inShort + '؟ نبحث عن ' + v.typeFull + (v.areaTxt ? ' بمساحة ' + fmt(f.area) + ' متر مربع تقريباً' : '') + '.');
      else {
        vo.push('تبحث عن ' + v.typeS + (v.purposeKey === 'rent' ? ' للإيجار' : '') + v.inShort + '؟');
        var d = [];
        if (+f.area) d.push('بمساحة ' + fmt(f.area) + ' متر مربع');
        if (f.facing) d.push('واجهة ' + f.facing);
        var w = (f.streets || []).filter(function (x) { return +x > 0; });
        if (w.length) d.push('على شارع ' + w[0] + ' متر');
        vo.push(v.typeFull + (d.length ? ' ' + d.join('، ') : '') + '.');
        if (three.length) vo.push(three.join('، ') + '.');
        if (v.price.main) vo.push(v.price.label + ' ' + v.price.main + '.');
      }
      vo.push('تواصل معنا واتساب الآن.');
      var L = [
        (o.emoji ? '🎬 ' : '') + 'سكربت ريلز / تيك توك (15 ثانية)',
        '0 إلى 3 ثوانٍ\nالنص على الشاشة: ' + opener + '\nاللقطة: الواجهة أو الشارع من الخارج',
        facts ? '3 إلى 7 ثوانٍ\nالنص على الشاشة: ' + facts + '\nاللقطة: مشي بطيء حول العقار أو داخله' : '',
        three.length ? '7 إلى 11 ثانية\nالنص على الشاشة: ' + three.join(' • ') + '\nاللقطة: لقطات سريعة لأهم المميزات' : '',
        '11 إلى 15 ثانية\nالنص على الشاشة: ' + (v.phone ? 'للتواصل واتساب ' + v.phone : 'للتواصل راسلنا') + (v.licShort ? '\nأسفل الشاشة: ' + v.licShort : '') + '\nاللقطة: أجمل زاوية في العقار',
        (o.emoji ? '🎙️ ' : '') + 'التعليق الصوتي:\n' + vo.join(' ')
      ];
      return block(L);
    },
    hashtags: function (v) { return hashtags(v, 20).join(' '); }
  };

  var PLATFORMS = [
    ['instagram', 'إنستقرام'], ['whatsapp', 'واتساب'], ['tiktok', 'تيك توك'], ['snapchat', 'سناب'], ['x', 'إكس'],
    ['formal', 'رسمي'], ['portal', 'مواقع الإعلانات'], ['english', 'English'], ['reels', 'سكربت ريلز'], ['hashtags', 'هاشتاقات']
  ];

  function digits(s, mode) {
    if (mode !== 'arabic') return s;
    return s.replace(/\d+/g, function (m) { return m.length >= 9 ? m : m.replace(/\d/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'[d]; }); });
  }

  function generate(platform, f, o) {
    o = o || {};
    var v = view(f, o), out = (GEN[platform] || GEN.instagram)(v, o);
    if (!o.emoji) out = out.replace(EMO, '');
    return digits(out.replace(/\n{3,}/g, '\n\n').trim(), platform === 'english' ? 'latin' : o.digits);
  }

  root.LaftaCopy = {
    generate: generate, view: view, xLen: xLen, digits: digits, hashtags: hashtags, money: money, moneyShort: moneyShort, fmt: fmt,
    localPhone: localPhone, TYPES: T, TYPE_ORDER: TYPE_ORDER, USAGE: USAGE, PURPOSE: PURPOSE, PERIOD: PERIOD, PLATFORMS: PLATFORMS, FEATURES: ALL_FEATURES
  };
})(typeof window !== 'undefined' ? window : globalThis);
