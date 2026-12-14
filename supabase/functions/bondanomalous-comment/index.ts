// bondanomalous-comment: takes comments from bondanomalous.com story cards and lets Bob approve or delete them.
// POST {action:"submit", post_id, name, body, website, t}  -> stores the comment (pending) and emails Bob
// GET  ?token=...                                          -> the comment a moderation link points to
// POST {action:"moderate", token, decision:"approve"|"delete"} -> Bob's choice from the email link
import { createClient } from 'npm:@supabase/supabase-js@2';

// MODE: "hold_all" = every comment waits for Bob's approval.
//       "rules"    = comments with no spam signals post right away; flagged ones wait for approval (current setting, chosen by Bob Dec 13, 2026).
const MODE = 'rules' as 'hold_all' | 'rules';
const SITE = 'https://bondanomalous.com';
const TO = 'bobperyea@gmail.com';
const FROM = 'Bondanomalous comments <hello@oasis19.com>';
const ORIGINS = ['https://bondanomalous.com', 'https://www.bondanomalous.com', 'http://localhost:8765'];

const sb = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!);
const esc = (s: unknown) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));

function cors(req: Request) {
  const o = req.headers.get('origin') ?? '';
  return {
    'Access-Control-Allow-Origin': ORIGINS.includes(o) ? o : ORIGINS[0],
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'content-type, authorization, apikey, x-client-info',
    'Vary': 'Origin',
  };
}
function json(req: Request, data: unknown, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { ...cors(req), 'Content-Type': 'application/json' } });
}
function clean(s: unknown, max: number) {
  return String(s ?? '').replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '').replace(/\r\n?/g, '\n').replace(/\n{3,}/g, '\n\n').trim().slice(0, max + 1);
}
async function sha(s: string) {
  const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return Array.from(new Uint8Array(d), (x) => x.toString(16).padStart(2, '0')).join('');
}
function token() {
  return Array.from(crypto.getRandomValues(new Uint8Array(24)), (x) => x.toString(16).padStart(2, '0')).join('');
}

let stories: Map<number, string> | null = null;
let storiesAt = 0;
async function storyTitle(id: number): Promise<string | null | undefined> {
  if (!stories || Date.now() - storiesAt > 10 * 60 * 1000) {
    try {
      const r = await fetch(SITE + '/search-index.json');
      if (r.ok) {
        const list = await r.json();
        stories = new Map(list.map((s: { id: number; title: string }) => [s.id, s.title]));
        storiesAt = Date.now();
      }
    } catch (_) { /* site unreachable: accept any id below */ }
  }
  if (!stories) return undefined; // unknown, allow
  return stories.get(id) ?? null; // null = no such story
}

async function emailBob(c: { name: string; body: string; post_id: number; mod_token: string; reason: string | null; posted?: boolean }, title: string) {
  const key = Deno.env.get('RESEND_API_KEY');
  if (!key) throw new Error('RESEND_API_KEY missing');
  const link = (a: string) => `${SITE}/admin/comment/?t=${c.mod_token}&a=${a}`;
  const btn = (href: string, label: string, bg: string) => `<a href="${esc(href)}" style="display:inline-block;background:${bg};color:#fff;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:bold;margin-right:8px">${label}</a>`;
  const html = `<div style="font-family:Arial,Helvetica,sans-serif;max-width:560px;margin:0 auto;color:#2b1d4a;line-height:1.55">
<h2 style="color:#5b2bd1">${c.posted ? 'New comment posted' : 'New comment waiting for you'}</h2>
<p>On the story <strong>${esc(title)}</strong> (<a href="${SITE}/latest/#post-${c.post_id}">see it on the site</a>)</p>
<p><strong>${esc(c.name)}</strong> wrote:</p>
<blockquote style="border-left:4px solid #ffd23f;margin:0;padding:8px 14px;background:#fff6e3;white-space:pre-wrap">${esc(c.body)}</blockquote>
${c.reason ? `<p style="color:#a3123a"><strong>Possible spam:</strong> ${esc(c.reason)}</p>` : ''}
<p style="margin-top:20px">${c.posted ? '' : btn(link('approve'), 'Approve', '#1f8a5b')}${btn(link('delete'), 'Delete', '#a3123a')}</p>
<p style="font-size:13px;color:#5a4a7a">Each button opens a page on bondanomalous.com where you confirm. The links keep working, so you can delete an approved comment later from this same email.</p></div>`;
  const text = `New comment on "${title}" from ${c.name}:\n\n${c.body}\n\n${c.reason ? 'Possible spam: ' + c.reason + '\n\n' : ''}Approve: ${link('approve')}\nDelete: ${link('delete')}`;
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: FROM, to: [TO], subject: `${c.posted ? 'Comment posted' : 'Comment waiting'} on Bondanomalous: ${title.slice(0, 80)}`, html, text }),
  });
  if (!r.ok) throw new Error(`Resend ${r.status}: ${(await r.text()).slice(0, 200)}`);
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors(req) });
  try {
    if (req.method === 'GET') {
      const t = new URL(req.url).searchParams.get('token') ?? '';
      if (!/^[0-9a-f]{48}$/.test(t)) return json(req, { error: 'bad link' }, 400);
      const { data } = await sb.from('bondanomalous_comments').select('post_id, name, body, status, created_at').eq('mod_token', t).maybeSingle();
      if (!data) return json(req, { error: 'not found' }, 404);
      return json(req, { ...data, title: (await storyTitle(data.post_id)) ?? '' });
    }
    if (req.method !== 'POST') return json(req, { error: 'method' }, 405);
    const p = await req.json().catch(() => ({}));

    if (p.action === 'moderate') {
      const t = String(p.token ?? '');
      const status = p.decision === 'approve' ? 'approved' : p.decision === 'delete' ? 'deleted' : null;
      if (!/^[0-9a-f]{48}$/.test(t) || !status) return json(req, { error: 'bad request' }, 400);
      const { data } = await sb.from('bondanomalous_comments').update({ status, decided_at: new Date().toISOString() }).eq('mod_token', t).select('id, status').maybeSingle();
      if (!data) return json(req, { error: 'not found' }, 404);
      return json(req, { ok: true, status: data.status });
    }

    if (p.action !== 'submit') return json(req, { error: 'bad request' }, 400);
    const post_id = Number(p.post_id);
    const name = clean(p.name, 40);
    const body = clean(p.body, 1500);
    if (!Number.isInteger(post_id) || post_id < 1) return json(req, { error: 'Unknown story.' }, 400);
    if (name.length < 1 || name.length > 40) return json(req, { error: 'Please give a name of up to 40 characters.' }, 400);
    if (body.length < 2 || body.length > 1500) return json(req, { error: 'Comments can be 2 to 1,500 characters.' }, 400);
    const title = await storyTitle(post_id);
    if (title === null) return json(req, { error: 'Unknown story.' }, 400);

    const ip = (req.headers.get('x-forwarded-for') ?? '').split(',')[0].trim() || 'unknown';
    const ip_hash = (await sha(ip + '|' + Deno.env.get('SUPABASE_SERVICE_ROLE_KEY'))).slice(0, 32);

    // Spam signals
    const bot = String(p.website ?? '') !== '' || !(Number(p.t) >= 3000);
    const links = (body.match(/https?:\/\/|www\.|\.(com|net|ru|xyz|top|info|biz)\b/gi) ?? []).length + (/https?:\/\/|www\./i.test(name) ? 1 : 0);
    const reasons: string[] = [];
    if (links > 0) reasons.push(links === 1 ? 'it contains a link' : `it contains ${links} links`);
    if (/(.)\1{9,}/.test(body)) reasons.push('long runs of repeated characters');
    if (/\b(viagra|casino|crypto ?(signal|invest)|forex|loan offer|seo service|backlinks?|escort|porn)\b/i.test(body + ' ' + name)) reasons.push('spam keywords');

    // Rate limit: 3 per 10 minutes, 15 per day, per visitor
    const since10 = new Date(Date.now() - 10 * 60 * 1000).toISOString();
    const sinceDay = new Date(Date.now() - 24 * 3600 * 1000).toISOString();
    const { count: c10 } = await sb.from('bondanomalous_comments').select('id', { count: 'exact', head: true }).eq('ip_hash', ip_hash).gte('created_at', since10);
    const { count: cDay } = await sb.from('bondanomalous_comments').select('id', { count: 'exact', head: true }).eq('ip_hash', ip_hash).gte('created_at', sinceDay);
    if ((c10 ?? 0) >= 3 || (cDay ?? 0) >= 15) return json(req, { error: 'You have posted a lot of comments just now. Please try again later.' }, 429);

    if (bot) {
      // Quietly store as spam, no email, and tell the sender it went through.
      await sb.from('bondanomalous_comments').insert({ post_id, name, body, status: 'spam', reason: 'bot check failed', ip_hash });
      return json(req, { ok: true, status: 'pending' });
    }

    const status = MODE === 'rules' && reasons.length === 0 ? 'approved' : 'pending';
    const mod_token = token();
    const reason = reasons.length ? reasons.join('; ') : null;
    const { error } = await sb.from('bondanomalous_comments').insert({ post_id, name, body, status, reason, ip_hash, mod_token, decided_at: status === 'approved' ? new Date().toISOString() : null });
    if (error) throw new Error(error.message);
    try { await emailBob({ name, body, post_id, mod_token, reason, posted: status === 'approved' }, title ?? `story ${post_id}`); } catch (e) { console.error(String(e)); }
    return json(req, { ok: true, status });
  } catch (e) {
    console.error(String(e));
    return json(req, { error: 'Something went wrong. Please try again.' }, 500);
  }
});
