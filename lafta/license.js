/* Lafta Pro codes: "LFT1.<payload>.<signature>", signed with ECDSA P-256 by the owner panel.
   The app holds only the public key, so a code cannot be made without the owner's private key. */
(function (root) {
  'use strict';

  var b64u = {
    enc: function (bytes) {
      var s = ''; bytes = new Uint8Array(bytes);
      for (var i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
      return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    },
    dec: function (str) {
      str = str.replace(/-/g, '+').replace(/_/g, '/');
      while (str.length % 4) str += '=';
      var s = atob(str), out = new Uint8Array(s.length);
      for (var i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
      return out;
    }
  };
  var ALG = { name: 'ECDSA', namedCurve: 'P-256' }, SIG = { name: 'ECDSA', hash: 'SHA-256' };

  function today() { var d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); }

  async function verify(code, publicJwk) {
    var m = /^LFT1\.([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)$/.exec(String(code || '').replace(/\s+/g, ''));
    if (!m) return { ok: false, why: 'format' };
    if (!root.crypto || !crypto.subtle) return { ok: false, why: 'nocrypto' };
    try {
      var key = await crypto.subtle.importKey('jwk', publicJwk, ALG, false, ['verify']);
      var good = await crypto.subtle.verify(SIG, key, b64u.dec(m[2]), new TextEncoder().encode(m[1]));
      if (!good) return { ok: false, why: 'signature' };
      var p = JSON.parse(new TextDecoder().decode(b64u.dec(m[1])));
      if (p.x && p.x < today()) return { ok: false, why: 'expired', payload: p };
      return { ok: true, payload: p, code: m[0] };
    } catch (e) { return { ok: false, why: 'error' }; }
  }

  async function sign(payload, privateJwk) {
    var body = b64u.enc(new TextEncoder().encode(JSON.stringify(payload)));
    var key = await crypto.subtle.importKey('jwk', privateJwk, ALG, false, ['sign']);
    var sig = await crypto.subtle.sign(SIG, key, new TextEncoder().encode(body));
    return 'LFT1.' + body + '.' + b64u.enc(sig);
  }

  root.LaftaLicense = { verify: verify, sign: sign, today: today };
})(window);
