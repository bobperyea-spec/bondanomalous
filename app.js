(function () {
  'use strict';

  // Same path rule as story_path() in tools/build.py.
  var storyPath = function (p) {
    var slug = String(p.title || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60).replace(/-+$/, '');
    return '/s/' + p.id + '-' + (slug || 'story') + '/';
  };

  // Header search over /search-index.json. Works without JS too: the form submits to /latest/.
  var form = document.querySelector('form.site-search');
  var input = document.getElementById('q');
  var panel = document.getElementById('search-panel');
  var status = document.getElementById('search-status');
  var list = document.getElementById('search-results');
  if (form && input && panel && status && list) {
    var index = null;
    var loading = null;
    var timer = null;
    var seq = 0;

    var load = function () {
      if (!loading) {
        loading = fetch('/search-index.json')
          .then(function (r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
          })
          .then(function (data) { index = data; return data; });
      }
      return loading;
    };

    var show = function (msg) {
      status.textContent = msg;
      panel.hidden = false;
    };

    var search = function (raw) {
      var terms = String(raw || '').toLowerCase().split(/\s+/).filter(Boolean);
      var mine = ++seq;
      list.textContent = '';
      if (!terms.length) { panel.hidden = true; return; }
      show('Searching...');
      load().then(function (posts) {
        if (mine !== seq) return;
        var hits = posts.filter(function (p) {
          var hay = [p.title, p.summary, p.category_name, (p.tags || []).join(' ')].join(' ').toLowerCase();
          return terms.every(function (t) { return hay.indexOf(t) !== -1; });
        }).slice(0, 20);
        show(hits.length
          ? hits.length + (hits.length === 1 ? ' story found' : ' stories found')
          : 'No stories match that yet.');
        hits.forEach(function (p) {
          var li = document.createElement('li');
          var a = document.createElement('a');
          a.href = storyPath(p);
          a.textContent = p.title;
          var meta = document.createElement('span');
          meta.className = 'meta';
          meta.textContent = p.category_name + ' · ' + p.date;
          a.appendChild(meta);
          li.appendChild(a);
          list.appendChild(li);
        });
      }).catch(function () {
        if (mine === seq) show('Search is unavailable right now.');
      });
    };

    input.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(function () { search(input.value); }, 150);
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      search(input.value);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') panel.hidden = true;
    });
    document.addEventListener('click', function (e) {
      if (!form.contains(e.target)) panel.hidden = true;
    });
  }

  // Categories mega menu: close it when clicking outside or pressing Escape.
  var mega = document.querySelector('details.mega');
  if (mega) {
    document.addEventListener('click', function (e) {
      if (mega.open && !mega.contains(e.target)) mega.open = false;
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && mega.open) mega.open = false;
    });
  }
  // Comments under each story card. Reads approved comments from Supabase; new comments go to the
  // bondanomalous-comment edge function, which holds them for Bob's approval. See COMMENTS.md.
  var SB_URL = 'https://qcsnxchphbtgumdazbpq.supabase.co';
  var SB_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFjc254Y2hwaGJ0Z3VtZGF6YnBxIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTMzNzc0NDQsImV4cCI6MjEwODk1MzQ0NH0.9iTTsSe09SQR_I3RGaYWrPUv8wR3H0pGyYJIFc-abgQ'; // public anon key, read-only by design
  var FN_URL = SB_URL + '/functions/v1/bondanomalous-comment';
  var boxes = document.querySelectorAll('.comments[data-post]');
  var links = document.querySelectorAll('.comment-link[data-post]');
  if ((boxes.length || links.length) && window.fetch) {
    var sbHeaders = { apikey: SB_KEY, Authorization: 'Bearer ' + SB_KEY };
    var counts = {};
    var label = function (a, n) {
      a.textContent = n ? (n === 1 ? '1 comment' : n + ' comments') : 'Add a comment';
    };
    var el = function (tag, cls, text) {
      var e = document.createElement(tag);
      if (cls) e.className = cls;
      if (text != null) e.textContent = text;
      return e;
    };
    var niceDate = function (iso) {
      var d = new Date(iso);
      return isNaN(d) ? '' : d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
    };
    var renderComment = function (c) {
      var li = el('li', 'comment');
      var head = el('p', 'comment-meta');
      head.appendChild(el('strong', null, c.name));
      var t = el('time', null, niceDate(c.created_at));
      t.setAttribute('datetime', c.created_at);
      head.appendChild(document.createTextNode(' '));
      head.appendChild(t);
      li.appendChild(head);
      li.appendChild(el('p', 'comment-body', c.body));
      return li;
    };
    var buildPanel = function (box, panel) {
      var post = box.getAttribute('data-post');
      var list = el('ol', 'comment-list');
      var msg = el('p', 'comment-status', 'Loading comments...');
      msg.setAttribute('role', 'status');
      panel.appendChild(msg);
      panel.appendChild(list);
      fetch(SB_URL + '/rest/v1/bondanomalous_comments?select=name,body,created_at&post_id=eq.' + encodeURIComponent(post) + '&order=created_at.asc', { headers: sbHeaders })
        .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(function (rows) {
          rows.forEach(function (c) { list.appendChild(renderComment(c)); });
          msg.textContent = rows.length ? '' : 'No comments yet. Be the first.';
        })
        .catch(function () { msg.textContent = 'Comments could not load right now.'; });

      var opened = Date.now();
      var form = el('form', 'comment-form');
      form.noValidate = false;
      var id = 'c' + post;
      form.innerHTML =
        '<label for="' + id + '-name">Your name</label>' +
        '<input id="' + id + '-name" name="name" maxlength="40" required autocomplete="nickname">' +
        '<label for="' + id + '-body">Your comment</label>' +
        '<textarea id="' + id + '-body" name="body" rows="4" minlength="2" maxlength="1500" required></textarea>' +
        '<div class="hp" aria-hidden="true"><label for="' + id + '-web">Leave this empty</label>' +
        '<input id="' + id + '-web" name="website" tabindex="-1" autocomplete="off"></div>' +
        '<p class="comment-note">Please keep it friendly. Comments with links wait for a quick review.</p>' +
        '<button type="submit">Post comment</button>' +
        '<p class="comment-result" role="status"></p>';
      panel.appendChild(form);
      var result = form.querySelector('.comment-result');
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var submit = form.querySelector('button[type="submit"]');
        submit.disabled = true;
        result.textContent = 'Sending...';
        fetch(FN_URL, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action: 'submit', post_id: Number(post),
            name: form.elements.name.value, body: form.elements.body.value,
            website: form.elements.website.value, t: Date.now() - opened
          })
        })
          .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
          .then(function (x) {
            if (!x.ok) throw new Error(x.d && x.d.error ? x.d.error : 'Something went wrong. Please try again.');
            if (x.d.status === 'approved') {
              list.appendChild(renderComment({ name: form.elements.name.value, body: form.elements.body.value, created_at: new Date().toISOString() }));
              msg.textContent = '';
            }
            form.elements.body.value = '';
            result.textContent = x.d.status === 'approved'
              ? 'Thanks! Your comment is posted.'
              : 'Thanks! Your comment will show up once it has been reviewed.';
          })
          .catch(function (err) { result.textContent = err.message || 'Something went wrong. Please try again.'; })
          .then(function () { submit.disabled = false; });
      });
    };
    // Story page: the comment section is open from the start.
    Array.prototype.forEach.call(boxes, function (box) {
      var panel = box.querySelector('.comment-panel');
      if (panel && box.hasAttribute('data-open')) buildPanel(box, panel);
    });
    if (links.length) fetch(SB_URL + '/rest/v1/rpc/bondanomalous_comment_counts', {
      method: 'POST', headers: Object.assign({ 'Content-Type': 'application/json' }, sbHeaders), body: '{}'
    })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(function (rows) {
        rows.forEach(function (r) { counts[r.post_id] = r.n; });
        Array.prototype.forEach.call(links, function (a) {
          label(a, counts[a.getAttribute('data-post')] || 0);
        });
      })
      .catch(function () {});
  }
})();
