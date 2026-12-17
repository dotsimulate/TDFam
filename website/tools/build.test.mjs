import test from 'node:test';
import assert from 'node:assert/strict';
import { renameProduct, rewriteDocLinks, slugify, createMarkdown } from './markdown.mjs';
import handler, { validateProposal, webhookPayload } from '../api/propose.js';

test('rename covers component names and leaves URLs alone', () => {
  assert.equal(renameProduct('TDFam uses TDFam_create and TDFamRegistry'), 'TDXFam uses TDXFam_create and TDXFamRegistry');
  assert.equal(renameProduct('see https://github.com/dotsimulate/TDFam'), 'see https://github.com/dotsimulate/TDFam');
  assert.equal(renameProduct('TDXFam'), 'TDXFam');
});

test('doc links become site links', () => {
  assert.equal(rewriteDocLinks('[a](concepts.md) [b](docs/manifest-reference.md#opinfo)'), '[a](/docs/concepts/) [b](/docs/manifest-reference/#opinfo)');
});

test('heading ids match GitHub, repeats are numbered', () => {
  assert.equal(slugify('Callbacks & API'), 'callbacks--api');
  assert.deepEqual(createMarkdown().render('## A\n\n## A').headings.map((h) => h.id), ['a', 'a-1']);
});

const good = { family: 'X', tagline: 'Y', creator: 'Z', email: 'a@b.co', website: 'https://x.dev', built_with: true };

test('a complete proposal passes', () => assert.equal(validateProposal(good).ok, true));

test('bad proposals are refused with a reason per field', () => {
  assert.deepEqual(Object.keys(validateProposal({}).errors).sort(), ['built_with', 'creator', 'email', 'family', 'tagline', 'website']);
  assert.ok(validateProposal({ ...good, website: 'javascript:alert(1)' }).errors.website);
  assert.ok(validateProposal({ ...good, family: 'x'.repeat(61) }).errors.family);
  assert.ok(validateProposal({ ...good, email: ['a@b.co'] }).errors.email);
  assert.equal(validateProposal(null).ok, false);
});

test('the webhook cannot ping anyone', () => {
  assert.deepEqual(webhookPayload(validateProposal({ ...good, about: '@everyone' }).data).allowed_mentions, { parse: [] });
});

const call = async (body, method = 'POST') => {
  const out = {};
  const res = { setHeader() {}, status(code) { out.code = code; return res; }, json(data) { out.data = data; return res; } };
  await handler({ method, body }, res);
  return out;
};

test('the endpoint says so when nothing is configured to receive proposals', async () => {
  delete process.env.PROPOSAL_WEBHOOK_URL;
  assert.equal((await call(good)).code, 503);
  assert.equal((await call({})).code, 400);
  assert.equal((await call(good, 'GET')).code, 405);
});
