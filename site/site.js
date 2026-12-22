(function () {
  // theme toggle (initial theme is set inline in <head> before paint)
  var tb = document.getElementById('theme');
  function syncLabel() { tb.textContent = document.documentElement.dataset.theme === 'dark' ? 'Light theme' : 'Dark theme'; }
  tb.addEventListener('click', function () {
    var t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = t; localStorage.setItem('theme', t); syncLabel();
  });
  syncLabel();

  // click-to-load video: nothing is requested from YouTube until the visitor presses play
  [].forEach.call(document.querySelectorAll('.play[data-yt]'), function (b) {
    b.addEventListener('click', function () {
      var f = document.createElement('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + b.dataset.yt + '?autoplay=1&rel=0';
      f.title = b.getAttribute('aria-label');
      f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      f.referrerPolicy = 'strict-origin-when-cross-origin'; // YouTube refuses embeds with no referrer (error 153)
      f.allowFullscreen = true;
      b.replaceWith(f);
    });
  });

  // round explorer: data/rounds.json is copied from results/local_run.json by scripts/site_data.py
  var rnd = document.getElementById('rnd');
  if (rnd) {
    var rows = document.getElementById('rnd-rows');
    fetch('data/rounds.json').then(function (r) { return r.json(); }).then(function (d) {
      var honest = {}; d.honest.forEach(function (n) { honest[n] = 1; });
      rnd.max = d.rounds.length - 1; rnd.value = d.rounds.length - 1;
      document.getElementById('rnd-n').textContent = d.rounds.length;
      function esc(t) { return String(t).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }
      function show() {
        var r = d.rounds[+rnd.value], grouped = {};
        r.copy_groups.forEach(function (g) { g.forEach(function (n) { grouped[n] = g; }); });
        document.getElementById('rnd-v').textContent = r.round + 1;
        document.getElementById('rnd-meta').textContent = r.wallets + ' wallets, ' + r.bots + ' bots, ' + r.txs.toLocaleString('en') + ' transactions';
        document.getElementById('rnd-groups').textContent = r.copy_groups.length
          ? 'Copy groups this round: ' + r.copy_groups.map(function (g) { return g.join(' + '); }).join('; ') + '. Each group is paid once, to its member with the best own history.'
          : 'No copy groups this round.';
        var idx = d.miners.map(function (_, i) { return i; }).sort(function (a, b) { return r.weights[b] - r.weights[a]; });
        rows.innerHTML = idx.map(function (i, k) {
          var n = d.miners[i], note = [];
          if (!r.valid[i]) note.push('<span class="pill neg">no answer</span>');
          if (grouped[n]) note.push('<span class="pill warn">copy group</span>');
          if (!honest[n]) note.push('<span class="pill neg">adversarial</span>');
          return '<tr' + (k === 0 ? ' class="hi"' : '') + '><td class="num rk">' + (k + 1) + '</td><td>' + esc(n) + '</td><td class="num">' + r.skill[i].toFixed(3) +
            '</td><td class="num">' + r.reward[i].toFixed(3) + '</td><td class="num">' + r.weights[i].toFixed(4) + '</td><td>' + note.join(' ') + '</td></tr>';
        }).join('');
      }
      rnd.addEventListener('input', show); show();
    }).catch(function () { rows.innerHTML = '<tr><td colspan="6">Could not load data/rounds.json.</td></tr>'; });
  }
})();
