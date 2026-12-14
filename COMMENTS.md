# Bondanomalous comments: how it works

Every story has its own page at /s/<id>-<slug>/ (summary, link to the source, comments). Story cards on the
home page, /latest/ and /c/<category>/ link their title to that page and show a "N comments" link.
Written so any Claude (or a person) can maintain it.

## Pieces
- **Pages**: `tools/build.py` writes the cards, the story pages (`s/`), feed.xml (links now point to story pages) and the sitemap (story URLs included). It deletes story pages whose story is gone. Always rebuild with `python3 tools/build.py` after editing search-index.json, and commit everything it changed (`git add -A`), including new folders under `s/`. Never hand-edit cards or story pages.
- **Story URL rule**: `/s/<id>-<slug>/`, slug = title lowercased, runs of non a-z0-9 turned into "-", cut to 60 characters. `story_path()` in build.py and `storyPath()` in app.js must stay the same.
- **Browser code**: the comments block at the end of `app.js` (the story page section opens straight away; card links get their comment counts). It reads approved comments straight from Supabase (public anon key, read-only) and sends new comments to the edge function. Styles are at the end of `style.css`.
- **Database**: table `public.bondanomalous_comments` in the Oasis19 Supabase project `qcsnxchphbtgumdazbpq` (SQL in `supabase/sql/`). The public can read only `approved` rows and only the columns id, post_id, name, body, created_at, status. Nobody but the edge function can write.
- **Edge function** `bondanomalous-comment` (code in `supabase/functions/`, deploy with the Supabase connector, verify_jwt false):
  - checks length, a hidden honeypot field, a 3-second minimum before posting, links and spam words, and a rate limit (3 per 10 minutes, 15 per day per visitor, IPs stored only as a salted hash);
  - bot hits are stored as `spam` silently, with no email;
  - everything else is stored and emailed to Bob (bobperyea@gmail.com) from hello@oasis19.com through Resend (the `RESEND_API_KEY` secret Oasis19 already uses), with Approve and Delete buttons.
- **Approval page**: `admin/comment/index.html` (noindex, blocked in robots.txt). The email buttons open it; Bob presses Approve or Delete. Links keep working, so an approved comment can be deleted later from the same email.

## Modes (constant `MODE` at the top of the function)
- `hold_all`: every comment waits for Bob's approval.
- `rules` (current, Bob chose it Dec 13, 2026): comments with no spam signals post at once (Bob still gets an email with a Delete button); flagged ones wait.
- An AI check (for example Claude Haiku through the Anthropic API) can be added where `reasons` is built; it needs an API key stored as a Supabase secret.

## Handy SQL (Supabase connector, execute_sql)
- Waiting comments: `select id, post_id, name, body, reason, created_at from bondanomalous_comments where status='pending' order by created_at;`
- Approve or delete by id: `update bondanomalous_comments set status='approved', decided_at=now() where id=...;` (or `'deleted'`).

## Deploy
The live site updates from GitHub main once a day (cPanel cron, about 2:15 pm server time), or at once from cPanel > Git Version Control > Update from Remote > Deploy HEAD Commit. `.cpanel.yml` lists the folders to copy (now including `admin/` and `s/`). The `?v=` query on style.css and app.js in every page forces browsers to fetch the new files; bump it when those files change.
