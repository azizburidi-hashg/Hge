// Lafta settings: the only file you need to edit before launch.
// Every value here is public (anyone can read it in the browser), so never put a secret in this file.
window.LAFTA_CONFIG = {
  brand: 'لافتة',
  brandLatin: 'Lafta',

  // Your site address once it is live, e.g. 'lafta.app'. Shown in the small "made with Lafta" line on free posters.
  siteDomain: '',

  // Sales WhatsApp: digits only, international format, no + or 00.
  // Where subscription requests go. Leave both empty to hide them (the subscribe window then says it opens soon).
  // To stay anonymous, use a WhatsApp number or an email that is NOT linked to you or your office.
  whatsapp: '',
  email: '',

  defaultCity: 'جدة',

  // Prices in Saudi riyals. payLink: paste a Moyasar / Tap / Salla payment link to show a "Pay now" button.
  // With no payLink the customer orders through WhatsApp and you send a payment link or IBAN by hand.
  plans: [
    { id: 'm', name: 'شهري', price: 49, per: 'شهرياً', days: 31, payLink: '' },
    { id: 'y', name: 'سنوي', price: 399, per: 'سنوياً', days: 366, note: 'يعادل 33 ريالاً في الشهر', payLink: '' },
    { id: 'l', name: 'عضوية المؤسسين', price: 299, per: 'مرة واحدة', days: 0, note: 'مدى الحياة، لأول 100 مشترك فقط', payLink: '' },
  ],

  // Checks Pro activation codes. The matching private key lives only in your owner panel (never in this repo).
  licensePublicKey: {"kty":"EC","x":"ptINASF9oi42Ic_y9pjH6Wi2gC-cOplmbDo5yXkrv3A","y":"eXu1z9ouuVX_nCq4r8kWYRJ9qFSl5NqjB8gFbXvJc2g","crv":"P-256"},

  // Optional: also save each order request in Supabase (run supabase/lafta.sql first). Leave url empty to turn off.
  supabase: { url: '', anonKey: '', table: 'lafta_leads' },
};
