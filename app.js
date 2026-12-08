(function () {
  'use strict';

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
          a.href = p.source_url;
          a.rel = 'noopener nofollow';
          a.target = '_blank';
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
})();
