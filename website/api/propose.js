// Receives a family proposal and forwards it to a private webhook (a Discord
// channel webhook works as is). Set PROPOSAL_WEBHOOK_URL in the Vercel project.
// Without it the endpoint answers 503 and the form offers its fallbacks.

const LIMITS = {
  family: 60, tagline: 160, about: 1500, creator: 80, email: 160,
  website: 300, docs: 300, support: 300, media: 600, access: 40, requires: 120,
};
const REQUIRED = ['family', 'tagline', 'creator', 'email', 'website'];
const URLS = ['website', 'docs', 'support'];

export function validateProposal(body) {
  const data = {}, errors = {};
  for (const [key, max] of Object.entries(LIMITS)) {
    const value = typeof body?.[key] === 'string' ? body[key].trim() : '';
    if (value.length > max) errors[key] = `Keep this under ${max} characters.`;
    data[key] = value;
  }
  for (const key of REQUIRED) if (!data[key]) errors[key] = 'This is required.';
  if (data.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) errors.email = 'Enter a valid email address.';
  for (const key of URLS) {
    if (data[key] && !/^https?:\/\/[^\s]+\.[^\s]+$/i.test(data[key])) errors[key] = 'Enter a full link, starting with https://';
  }
  if (body?.built_with !== true) errors.built_with = 'The index only lists families built with TDXFam.';
  return { data, errors, ok: Object.keys(errors).length === 0 };
}

export function webhookPayload(data) {
  const fields = Object.entries(data)
    .filter(([key, value]) => value && !['family', 'about'].includes(key))
    .map(([name, value]) => ({ name, value: value.slice(0, 1024) }));
  return {
    content: 'New family proposal',
    allowed_mentions: { parse: [] },
    embeds: [{ title: data.family, description: data.about || undefined, fields }],
  };
}

export default async function handler(req, res) {
  if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); return res.status(405).json({ error: 'POST only' }); }
  const body = req.body;
  if (body?.company) return res.status(200).json({ ok: true }); // honeypot: pretend it worked
  const { data, errors, ok } = validateProposal(body);
  if (!ok) return res.status(400).json({ errors });
  const url = process.env.PROPOSAL_WEBHOOK_URL;
  if (!url) return res.status(503).json({ error: 'not_configured' });
  try {
    const sent = await fetch(url, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(webhookPayload(data)), signal: AbortSignal.timeout(8000),
    });
    if (!sent.ok) throw new Error(`webhook answered ${sent.status}`);
    return res.status(200).json({ ok: true });
  } catch (error) {
    console.error('proposal not delivered:', error.message);
    return res.status(502).json({ error: 'not_delivered' });
  }
}
