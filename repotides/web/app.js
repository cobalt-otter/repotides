(() => {
  'use strict';
  const $ = (s) => document.querySelector(s);
  const H = JSON.parse($('#history').textContent);
  const paths = {
    repo: 'M5 19V5a2 2 0 0 1 2-2h12v14H7a2 2 0 1 0 0 4h12v-4M9 3v14',
    branch:
      'M6 3v12m3 3a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm12-12a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm-3 3q0 9-9 9',
    info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v5m0-9v.3',
    download: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
    calendar: 'M4 5h16v16H4zM4 10h16M8 3v4m8-4v4M8 14h1m3 0h1m3 0h1m-9 3h1m3 0h1',
    commit: 'M2 12h5m10 0h5m-5 0a5 5 0 1 1-10 0 5 5 0 1 1 10 0Z',
    file: 'M5 2h9l5 5v15H5zM14 2v6h5',
    files: 'M9 2h8l4 4v12H9zM5 6H3v16h12v-1M16 2v5h5',
    people: 'M14 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM2 20a8 6 0 0 1 16 0M18 4a4 4 0 0 1 0 8m1 3q3 1 3 5',
    lines: 'M4 6h11M4 12h6M4 18h10m4-9v6m-3-3h6',
    focus: 'M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M12 8v8M8 12h8',
    folder: 'M2 5h8l2 3h10v12H2z',
    search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
    sort: 'M4 6h16M4 12h11M4 18h6',
    left: 'M15 6l-6 6 6 6',
    right: 'M9 6l6 6-6 6',
    x: 'M6 6l12 12M6 18 18 6',
    shield: 'M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6',
    code: 'M4 2h10l6 6v14H4zM14 2v6h6M10 12l-2 2 2 2m4-4 2 2-2 2',
    copy: 'M9 9h11v12H9zM5 15H3V3h12v2',
    network: 'M3 9h6v6H3zM15 3h6v6h-6zM15 15h6v6h-6zM9 12h3m3-6h-3v12h3',
  };
  const svg = (tag, attrs) => {
    const x = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k, v] of Object.entries(attrs)) x.setAttribute(k, v);
    return x;
  };
  function el(tag, cls, text) {
    const x = document.createElement(tag);
    if (cls) x.className = cls;
    if (text !== undefined) x.textContent = text;
    return x;
  }
  function icon(key) {
    const i = el('i', 'ico');
    const s = svg('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    s.append(svg('path', { d: paths[key] }));
    i.append(s);
    return i;
  }
  for (const i of document.querySelectorAll('i[data-icon]')) i.replaceWith(icon(i.dataset.icon));
  function button(cls, fn, label) {
    const b = el('button', cls, label);
    b.onclick = fn;
    return b;
  }
  // Keep controls, bidi overrides and undecodable Git bytes visible in labels.
  function show(value) {
    return String(value).replaceAll('\\', '\\\\').replace(
      /[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2066-\u2069\ud800-\udfff]/gu,
      (x) =>
        ({ '\n': '\\n', '\r': '\\r', '\t': '\\t' })[x] ||
        '\\u' + x.charCodeAt(0).toString(16).padStart(4, '0'),
    );
  }
  function label(node, value) {
    node.textContent = show(value);
    node.title = node.textContent;
  }
  const number = new Intl.NumberFormat('en-US');
  const fmt = (n) => number.format(n);
  const short = (n) =>
    n < 10000
      ? fmt(n)
      : new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(n);
  const DAY = 86400000;
  const date = (day) => new Date(day * DAY);
  const dayNum = (text) => Date.parse(text + 'T00:00:00Z') / DAY;
  const iso = (day) => date(day).toISOString().slice(0, 10);
  const pretty = (day, year = true) =>
    date(day).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: year ? 'numeric' : undefined,
      timeZone: 'UTC',
    });
  const interval = (a, b) =>
    a === b ? pretty(a) : pretty(a, iso(a).slice(0, 4) !== iso(b).slice(0, 4)) + ' – ' + pretty(b);
  const base = (path) => path.slice(path.lastIndexOf('/') + 1);
  const dir = (path) => path.slice(0, path.lastIndexOf('/') + 1);
  // Sort by Unicode code point, matching Python even for non-BMP names.
  function compare(a, b) {
    if (a === b) return 0;
    const right = b[Symbol.iterator]();
    for (const ch of a) {
      const next = right.next();
      if (next.done) return 1;
      if (ch !== next.value) return ch.codePointAt(0) - next.value.codePointAt(0);
    }
    return -1;
  }
  const all = H.commits
    .map((c) => ({ ...c, t: dayNum(c.day), bulk: c.changes.length > H.bulkLimit }))
    .sort((a, b) => b.t - a.t);
  const first = all.at(-1)?.t ?? 0,
    last = all[0]?.t ?? 0;
  const palette = ['#53ddc8', '#459fee', '#9185f6', '#f59283', '#ffc16f', '#95c7dc'];
  let start = first,
    end = last,
    folder = '',
    metric = 'Touches',
    view = 'Files',
    selected = null,
    page = 0;
  let current, files, folders, people, streams, rows, graph, scoped, series;
  const size = 8;

  label($('#name'), H.name);
  label($('#ref'), H.ref);
  document.title = show(H.name) + ' · RepoTides';
  $('.demo').hidden = !H.synthetic;
  if (H.synthetic) {
    const source = el('a', 'project-link', 'GitHub ↗');
    source.href = 'https://github.com/cobalt-otter/repotides';
    source.title = 'Get RepoTides and learn how to analyze your own repository';
    source.target = '_blank';
    source.rel = 'noopener noreferrer';
    $('.actions').append(source);
  }
  if (H.shallow) $('#notices').append(el('p', '', 'Shallow clone. Boundary commits are omitted.'));
  if (H.truncated)
    $('#notices').append(
      el('p', '', 'Partial history. A scan limit was reached. Only complete commits are shown.'),
    );
  if (H.anonymized)
    $('#notices').append(
      el(
        'p',
        '',
        'Author names replaced and subjects omitted. Paths and commit IDs are still included.',
      ),
    );
  $('#coverage').textContent =
    fmt(all.length) +
    ' non-merge commits · ' +
    fmt(H.bulk) +
    ' bulk edits excluded from pairing · ' +
    (H.head?.slice(0, 10) || 'No HEAD');
  $('#local').append(' ' + H.version);
  function group(path) {
    const slash = path.indexOf('/', folder.length);
    return slash < 0 ? '' : path.slice(0, slash + 1);
  }
  function update(map, key, c, change) {
    let row = map.get(key);
    if (!row) {
      row = { key, n: 0, added: 0, deleted: 0, binary: 0, last: c.t, eligible: 0, churn: 0 };
      map.set(key, row);
    }
    if (row.id !== c.id) {
      row.n++;
      row.id = c.id;
      if (!c.bulk) row.eligible++;
    }
    row.added += change.added ?? 0;
    row.deleted += change.deleted ?? 0;
    row.churn = row.added + row.deleted;
    if (change.added === null) row.binary++;
    return row;
  }
  function bucket(t, n) {
    return Math.min(n - 1, Math.floor(((t - start) * n) / (end - start + 1)));
  }
  function compute() {
    current = all.filter((c) => c.t >= start && c.t <= end);
    files = new Map();
    folders = new Map();
    people = new Map();
    streams = new Map();
    scoped = [];
    let commits = 0,
      added = 0,
      deleted = 0;
    for (const c of current) {
      let hit = !folder;
      for (const x of c.changes) {
        const f = update(files, x.path, c, x);
        if (!x.path.startsWith(folder)) continue;
        scoped.push(f);
        hit = true;
        const k = group(x.path);
        if (k) update(folders, k, c, x);
        update(people, c.author, c, x);
        const stream = update(streams, k, c, x);
        stream.touches = (stream.touches || 0) + 1;
        added += x.added ?? 0;
        deleted += x.deleted ?? 0;
      }
      if (hit) commits++;
    }
    scoped = Array.from(new Set(scoped));
    $('#count').textContent = fmt(commits);
    $('#files').textContent = fmt(scoped.length);
    $('#authors').textContent = fmt(people.size);
    $('#lines').replaceChildren(el('b', '', '+' + fmt(added)), el('em', '', '−' + fmt(deleted)));
    $('#range').textContent = all.length ? interval(start, end) : 'No dated history';
    const scope = $('#scope');
    scope.hidden = !folder;
    scope.replaceChildren();
    if (folder) {
      scope.append(button('link', () => setFolder(''), 'All paths'));
      const crumbs = folder.split('/').slice(0, -1);
      // A Git pathname can be very deep. Bound the number of breadcrumb nodes.
      const from = Math.max(0, crumbs.length - 4);
      if (from) scope.append(el('span', '', '…'));
      for (let i = from; i < crumbs.length; i++) {
        const prefix = crumbs.slice(0, i + 1).join('/') + '/';
        scope.append(
          '/',
          button('link', () => setFolder(prefix), show(crumbs[i])),
        );
      }
      scope.append('/');
    }
    drawGraph();
    renderList();
  }
  function setFolder(value) {
    folder = value;
    selected = null;
    $('#query').value = '';
    page = 0;
    setView('Files');
    compute();
  }
  function setPeriod(a, b, days) {
    start = a;
    end = b;
    page = 0;
    for (const b of $('#period').children)
      b.setAttribute('aria-pressed', Number(b.dataset.days) === days);
    $('#dates').setAttribute('aria-pressed', days === undefined);
    compute();
  }
  for (const b of $('#period').children)
    b.onclick = () => {
      const days = Number(b.dataset.days);
      setPeriod(days ? Math.max(first, last - days + 1) : first, last, days);
    };
  $('#dates').onclick = () => {
    for (const id of ['#from', '#to']) {
      const field = $(id);
      field.min = iso(first);
      field.max = iso(last);
      field.value = iso(id === '#from' ? start : end);
      field.setCustomValidity('');
    }
    $('#calendar').showModal();
  };
  $('#dateForm').oninput = () => $('#to').setCustomValidity('');
  $('#dateForm').onsubmit = (e) => {
    e.preventDefault();
    const a = dayNum($('#from').value),
      b = dayNum($('#to').value);
    if (b < a) {
      $('#to').setCustomValidity('Choose an end date on or after the start.');
      $('#to').reportValidity();
      return;
    }
    $('#calendar').close();
    setPeriod(a, b);
  };
  $('#closeDate').onclick = () => $('#calendar').close();
  function segments(id, key) {
    for (const b of $(id).children) b.setAttribute('aria-pressed', b.textContent === key);
  }
  for (const b of $('#metric').children)
    b.onclick = () => {
      metric = b.textContent;
      segments('#metric', metric);
      drawGraph();
      renderRows();
    };
  if (!all.length) for (const b of document.querySelectorAll('.tools button')) b.disabled = true;

  function swatch(color) {
    const x = el('i', 'swatch');
    x.style.background = color;
    return x;
  }
  // A centered stacked area chart. All bands share the same cubic interpolation
  // parameter per interval, so adjacent boundaries never cross or overshoot.
  function edge(ys, reverse = false) {
    const n = ys.length;
    const step = 1000 / n;
    const order = Array.from(ys.keys());
    if (reverse) order.reverse();
    let path = '';
    let x = reverse ? 1000 : 0;
    for (const i of order) {
      const next = (i + 0.5) * step;
      const mid = (x + next) / 2;
      const y = ys[i];
      path += path
        ? `C${mid} ${ys[i + (reverse ? 1 : -1)]} ${mid} ${y} ${next} ${y}`
        : `L${x} ${y}H${next}`;
      x = next;
    }
    return path + 'H' + (reverse ? 0 : 1000);
  }
  function drawGraph() {
    const plot = $('#plot'),
      axis = $('#axis'),
      legend = $('#legend');
    plot.replaceChildren();
    axis.replaceChildren();
    legend.replaceChildren();
    const n = Math.min(end - start + 1, 52),
      key = metric.toLowerCase();
    const top = Array.from(streams.values()).sort(
      (a, b) => b[key] - a[key] || compare(a.key, b.key),
    );
    series = top
      .slice(0, top.length > 6 ? 5 : 6)
      .map((r) => ({ key: r.key, name: r.key ? show(r.key.slice(folder.length)) : 'Root files' }));
    if (top.length > 6) series.push({ key: null, name: 'Other' });
    const map = new Map();
    series.forEach((s, i) => {
      s.values = Array(n).fill(0);
      s.color = palette[i];
      map.set(s.key, s);
    });
    for (const c of current)
      for (const x of c.changes)
        if (x.path.startsWith(folder)) {
          const s = map.get(group(x.path)) || map.get(null);
          s.values[bucket(c.t, n)] += metric === 'Touches' ? 1 : (x.added ?? 0) + (x.deleted ?? 0);
        }
    const totals = Array.from({ length: n }, (_, i) =>
      series.reduce((sum, s) => sum + s.values[i], 0),
    );
    const max = Math.max(...totals);
    if (!max) {
      plot.append(
        el(
          'div',
          'empty',
          current.length
            ? 'No ' + metric.toLowerCase() + ' in this selection'
            : 'No commits in this selection',
        ),
      );
      plot.setAttribute('aria-disabled', 'true');
      plot.tabIndex = -1;
      graph = null;
      return;
    }
    plot.removeAttribute('aria-disabled');
    plot.tabIndex = 0;
    plot.setAttribute('aria-valuemax', n);
    const chart = svg('svg', {
      viewBox: '0 0 1000 160',
      preserveAspectRatio: 'none',
      'aria-hidden': 'true',
    });
    for (let i = 0; i <= 12; i++) {
      chart.append(
        svg('line', {
          x1: (i * 1000) / 12,
          x2: (i * 1000) / 12,
          y1: 4,
          y2: 150,
          stroke: '#bfd9eb',
          'stroke-opacity': 0.17,
          'stroke-dasharray': '2 5',
        }),
      );
    }
    let bottom = totals.map((v) => 80 + (v * 72) / max);
    const defs = svg('defs', {});
    chart.append(defs);
    for (const [j, s] of series.entries()) {
      const upper = bottom.map((v, i) => v - (s.values[i] * 144) / max);
      const path = edge(upper).replace('L', 'M') + edge(bottom, true) + 'Z';
      const gradient = svg('linearGradient', { id: 't' + j, x1: 0, x2: 0, y1: 0, y2: 1 });
      gradient.append(
        svg('stop', { offset: 0, 'stop-color': s.color }),
        svg('stop', { offset: 1, 'stop-color': s.color, 'stop-opacity': 0.78 }),
      );
      defs.append(gradient);
      chart.append(
        svg('path', {
          d: path,
          fill: 'url(#t' + j + ')',
          stroke: '#102b42',
          'stroke-width': 1.25,
          'vector-effect': 'non-scaling-stroke',
        }),
      );
      const lines = j < 2 ? 6 : 3;
      for (let k = 1; k <= lines; k++) {
        const y = upper.map((v, i) => v + ((bottom[i] - v) * k) / (lines + 1));
        chart.append(
          svg('path', {
            d: edge(y).replace('L', 'M'),
            fill: 'none',
            stroke: '#fff',
            'stroke-opacity': 0.16,
            'stroke-width': 0.5,
            'vector-effect': 'non-scaling-stroke',
          }),
        );
      }
      bottom = upper;
      const l = s.key ? button('', () => setFolder(s.key)) : el('span');
      l.append(swatch(s.color), el('b', 'trim', s.name));
      l.title = (s.key ? 'Explore ' : '') + s.name;
      legend.append(l);
    }
    const rule = el('div'),
      tip = el('div', 'tip');
    rule.id = 'rule';
    tip.hidden = rule.hidden = true;
    plot.append(chart, rule, tip);
    graph = { n, series, rule, tip, index: 0, totals };
    ticks();
    inspect(0, false);
  }
  function ticks() {
    const axis = $('#axis');
    axis.replaceChildren();
    if (!graph) return;
    const n = Math.min(graph.n, Math.max(2, Math.min(13, Math.floor(axis.clientWidth / 65))));
    if (n >= 10 && end - start >= 320 && end - start <= 366) {
      const d = date(start);
      d.setUTCDate(1);
      if (d < date(start)) d.setUTCMonth(d.getUTCMonth() + 1);
      while (d <= date(end)) {
        const x = el(
          'span',
          '',
          d.toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' }),
        );
        x.style.left = (100 * (d / DAY - start)) / (end - start + 1) + '%';
        axis.append(x);
        d.setUTCMonth(d.getUTCMonth() + 1);
      }
      return;
    }
    for (let i = 0; i < n; i++) {
      const t = start + Math.round((i * (end - start)) / Math.max(n - 1, 1));
      const year = end - start > 620;
      const x = el(
        'span',
        '',
        year
          ? date(t).toLocaleDateString('en-US', {
              month: 'short',
              year: '2-digit',
              timeZone: 'UTC',
            })
          : pretty(t, false),
      );
      x.style.left = (100 * i) / Math.max(1, n - 1) + '%';
      axis.append(x);
    }
  }
  new ResizeObserver(ticks).observe($('#axis'));
  function binRange(i) {
    const days = end - start + 1;
    return [
      start + Math.ceil((i * days) / graph.n),
      start + Math.ceil(((i + 1) * days) / graph.n) - 1,
    ];
  }
  function inspect(index, visible = true) {
    if (!graph) return;
    const plot = $('#plot');
    const { tip, rule, totals, n } = graph;
    const i = (graph.index = Math.max(0, Math.min(n - 1, index)));
    const title = interval(...binRange(i));
    const pos = (i + 0.5) / n;
    rule.style.left = 100 * pos + '%';
    tip.style.left =
      Math.max(
        0,
        Math.min(plot.clientWidth - 200, plot.clientWidth * pos + (pos > 0.5 ? -211 : 11)),
      ) + 'px';
    tip.replaceChildren(el('strong', '', title));
    for (const s of series) {
      const line = el('div', 'inline');
      line.append(swatch(s.color), el('div', 'trim', s.name), el('b', '', fmt(s.values[i])));
      tip.append(line);
    }
    tip.hidden = rule.hidden = !visible;
    plot.setAttribute('aria-valuenow', i + 1);
    plot.setAttribute(
      'aria-valuetext',
      title + ', ' + fmt(totals[i]) + ' ' + metric.toLowerCase() + '. ' + tip.innerText,
    );
  }
  const plot = $('#plot');
  const at = (e) =>
    Math.floor(((e.clientX - plot.getBoundingClientRect().left) / plot.clientWidth) * graph.n);
  plot.onpointermove = (e) => {
    if (graph) inspect(at(e));
  };
  plot.onpointerleave = plot.onblur = () => {
    if (graph) inspect(graph.index, false);
  };
  plot.onfocus = () => {
    if (graph) inspect(graph.index);
  };
  plot.onclick = (e) => {
    if (graph) {
      inspect(at(e));
      setPeriod(...binRange(graph.index));
    }
  };
  plot.onkeydown = (e) => {
    if (!graph) return;
    if (e.key === 'Enter') setPeriod(...binRange(graph.index));
    else if (e.key === 'Escape') inspect(graph.index, false);
    else {
      const target = {
        ArrowRight: graph.index + 1,
        ArrowLeft: graph.index - 1,
        Home: 0,
        End: graph.n - 1,
      }[e.key];
      if (target === undefined) return;
      inspect(target);
    }
    e.preventDefault();
  };

  function setView(name) {
    view = name;
    page = 0;
    segments('#view', view);
    $('#kind').textContent = { Files: 'Path', Folders: 'Directory', People: 'Contributor' }[view];
    const search = view === 'People' ? 'Search people' : 'Search paths';
    $('#query').placeholder = search + '…';
    $('#query').setAttribute('aria-label', search);
  }
  for (const b of $('#view').children)
    b.onclick = () => {
      $('#query').value = '';
      setView(b.textContent);
      renderList();
    };
  $('#prev').onclick = () => {
    page--;
    renderRows();
  };
  $('#next').onclick = () => {
    page++;
    renderRows();
  };
  $('#sort').onchange = $('#query').oninput = () => {
    page = 0;
    renderList();
  };
  document.addEventListener('keydown', (e) => {
    if (
      e.key === '/' &&
      !e.altKey &&
      !e.ctrlKey &&
      !e.metaKey &&
      e.target !== $('#query') &&
      !$('dialog[open]')
    ) {
      e.preventDefault();
      $('#query').focus();
    }
  });
  function renderList() {
    const q = $('#query').value.toLowerCase();
    const k = $('#sort').value;
    const source =
      view === 'Files' ? scoped : [...(view === 'Folders' ? folders : people).values()];
    rows = source.filter((r) => !q || show(r.key).toLowerCase().includes(q));
    rows.sort((a, b) => (k === 'name' ? 0 : b[k] - a[k]) || compare(a.key, b.key));
    if (view === 'Files') {
      if (!rows.some((r) => r.key === selected)) selected = rows[0]?.key ?? null;
    } else if (!files.has(selected)) selected = scoped[0]?.key ?? null;
    renderRows();
    renderDetail();
  }
  function avatar(name) {
    const initials = name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => Array.from(w)[0])
      .join('')
      .toUpperCase();
    return el('span', 'avatar a' + ((name.codePointAt(0) || 0) % 4), show(initials) || '?');
  }
  function colorFor(key) {
    const stream = series.find((s) => s.key === group(key)) || series.at(-1);
    return stream?.color || palette[0];
  }
  function spark(values, color) {
    const graph = svg('svg', {
      class: 'plotlet',
      viewBox: '0 0 100 26',
      preserveAspectRatio: 'none',
      'aria-hidden': 'true',
    });
    const step = 100 / values.length;
    const max = Math.max(...values, 1);
    for (const [i, v] of values.entries()) {
      const h = 2 + (v * 23) / max;
      graph.append(
        svg('rect', {
          x: step * i,
          y: 26 - h,
          width: Math.min(6, step * 0.72),
          height: h,
          rx: 1.2,
          fill: v ? color : '#dfe8ed',
          opacity: v ? 0.64 + (0.36 * v) / max : 1,
        }),
      );
    }
    return graph;
  }
  function renderRows() {
    const box = $('#rows');
    const slice = rows.slice(page * size, (page + 1) * size);
    const n = Math.min(22, end - start + 1);
    const values = new Map(slice.map((r) => [r.key, Array(n).fill(0)]));
    // Only build time series for the visible rows.
    for (const c of current) {
      const seen = new Set();
      for (const x of c.changes) {
        if (!x.path.startsWith(folder)) continue;
        const key = view === 'Files' ? x.path : view === 'Folders' ? group(x.path) : c.author;
        const v = values.get(key);
        if (v && !seen.has(key)) v[bucket(c.t, n)]++;
        seen.add(key);
      }
    }
    box.replaceChildren();
    $('#results').textContent = rows.length
      ? `${page * size + 1}–${page * size + slice.length} of ${fmt(rows.length)} ${view.toLowerCase()}`
      : '0 results';
    $('#prev').disabled = !page;
    $('#next').disabled = (page + 1) * size >= rows.length;
    if (!rows.length) {
      box.append(
        el(
          'div',
          'empty',
          $('#query').value
            ? 'No matches. Try a different search.'
            : view === 'Folders'
              ? 'No subfolders here. Switch to Files to see direct paths.'
              : 'No changes in this selection.',
        ),
      );
      return;
    }
    for (const row of slice) {
      const key = row.key;
      const b = button('columns row', () => {
        if (view === 'Folders') return setFolder(key);
        if (view === 'People') return personHistory(key);
        selected = key;
        for (const r of box.children) r.setAttribute('aria-current', r === b);
        renderDetail();
        if (matchMedia('(max-width:860px)').matches) focusDetail();
      });
      const path = el('div', 'path');
      const names = el('div', 'trim');
      let title = base(key),
        subtitle = dir(key) || 'Root',
        glyph = icon('code');
      let color = colorFor(key);
      if (view === 'People') {
        title = key || 'Unknown';
        subtitle = 'Last active ' + pretty(row.last, false);
        glyph = avatar(key);
        color = '#5ac5bd';
      } else if (view === 'Folders') {
        title = key.slice(folder.length);
        subtitle = fmt(streams.get(key).touches) + ' file touches';
        glyph = icon('folder');
      } else {
        b.setAttribute('aria-current', key === selected);
      }
      names.append(el('strong', '', show(title)), el('small', '', show(subtitle)));
      path.append(glyph, names);
      path.title = show(key);
      const churn = el('span', 'churn', short(row.churn));
      churn.title =
        '+' +
        fmt(row.added) +
        ' −' +
        fmt(row.deleted) +
        (row.binary ? ' · ' + fmt(row.binary) + ' binary' : '');
      b.append(
        path,
        spark(values.get(key), color),
        el('span', '', fmt(row.n)),
        churn,
        icon('right'),
      );
      box.append(b);
    }
  }
  function focusDetail() {
    $('#detail').focus({ preventScroll: true });
    $('#detail').scrollIntoView({ block: 'start' });
  }
  function openFile(key) {
    if (!key || !files.has(key)) return;
    if (dialog.open) dialog.close();
    if (!key.startsWith(folder)) folder = '';
    $('#query').value = '';
    selected = key;
    setView('Files');
    compute();
    page = Math.max(0, Math.floor(rows.findIndex((r) => r.key === key) / size));
    renderRows();
    focusDetail();
  }
  function personHistory(name) {
    const commits = current.filter(
      (c) => c.author === name && c.changes.some((x) => x.path.startsWith(folder)),
    );
    commitDialog(
      show(name) || 'Unknown',
      commits,
      'Contributor activity in ' + show(folder || 'all paths') + ' · ' + interval(start, end),
    );
  }
  function section(box, title, ico, desc) {
    const part = el('div', 'section');
    const h = el('h3');
    h.append(icon(ico), title);
    part.append(h);
    if (desc) part.append(el('p', '', desc));
    box.append(part);
    return part;
  }
  function pairsFor(row, history) {
    const pairs = new Map();
    for (const c of history)
      if (!c.bulk)
        for (const x of c.changes) {
          if (x.path === row.key) continue;
          if (!pairs.has(x.path)) pairs.set(x.path, []);
          pairs.get(x.path).push(c);
        }
    const links = [];
    for (const [path, commits] of pairs) {
      const count = commits.length;
      if (count < 2) continue;
      const union = row.eligible + files.get(path).eligible - count;
      links.push({
        path,
        commits,
        count,
        score: (count * count) / (union * (count + 2)),
        share: count / row.eligible,
      });
    }
    return links.sort((a, b) => b.score - a.score || b.count - a.count || compare(a.path, b.path));
  }
  function renderDetail() {
    const box = $('#detail'),
      key = selected;
    box.replaceChildren();
    const row = files.get(key);
    if (!row) {
      delete box.dataset.path;
      box.append(el('div', 'empty', 'Select a file to explore related changes.'));
      return;
    }
    box.dataset.path = key;
    const header = el('div', 'inline intro'),
      names = el('div'),
      tile = el('span', 'tile');
    tile.append(icon('code'));
    names.append(el('h2', '', show(base(key))), el('small', '', show(dir(key) || 'Root')));
    const copy = button('plain', () => copyPath(key));
    copy.title = 'Copy path';
    copy.setAttribute('aria-label', 'Copy path');
    copy.append(icon('copy'));
    header.append(tile, names, copy);
    const stats = el('div', 'fileStats inline');
    stats.append(
      el('b', '', fmt(row.n) + ' commits'),
      el('span', 'plus', '+' + fmt(row.added)),
      el('span', 'minus', '−' + fmt(row.deleted)),
      el('span', '', 'Last ' + pretty(row.last, false)),
    );
    if (row.binary) stats.append(el('span', '', fmt(row.binary) + ' binary'));
    box.append(header, stats);
    const history = [],
      authors = new Map(),
      previous = new Set();
    for (const c of current) {
      const x = c.changes.find((x) => x.path === key);
      if (!x) continue;
      history.push(c);
      if (x.previous) previous.add(x.previous);
      const a = authors.get(c.author) || { name: c.author, n: 0, last: c.t };
      a.n++;
      authors.set(c.author, a);
    }
    for (const name of [...previous].slice(0, 3)) {
      const p = el('p', 'fileStats', 'Renamed from ');
      p.append(
        files.has(name)
          ? button('link', () => openFile(name), show(name))
          : el('span', 'pre', show(name)),
      );
      box.append(p);
    }
    const related = section(
      box,
      'Also review',
      'network',
      'Often changed together · select a pair for evidence',
    );
    related.id = 'related';
    const pairs = pairsFor(row, history);
    if (!pairs.length)
      related.append(el('p', '', 'No path shares two non-bulk commits in this period.'));
    let expanded = false;
    const appendPair = ({ path, commits, count, share }) => {
      const percent = Math.floor((200 * count + row.eligible) / (2 * row.eligible)) + '%';
      const divisor = (row.eligible + files.get(path).eligible - count) * (count + 2);
      const millis = Math.floor((2000 * count * count + divisor) / (2 * divisor));
      const b = button('pair', () => {
        commitDialog(
          'Shared commits',
          commits,
          show(key) +
            ' + ' +
            show(path) +
            ' · ' +
            fmt(count) +
            ' of ' +
            fmt(row.eligible) +
            ' eligible source commits (' +
            percent +
            '), ' +
            fmt(files.get(path).eligible) +
            ' eligible companion commits. Pair score ' +
            (millis / 1000).toFixed(3) +
            '.',
          path,
        );
      });
      b.dataset.pair = path;
      const head = el('div', 'pairTop');
      head.append(el('strong', '', show(path)), el('span', '', percent));
      const foot = el('div', 'pairFoot'),
        track = el('div', 'track'),
        bar = el('i');
      bar.style.width = 100 * share + '%';
      track.append(bar);
      foot.append(track, fmt(count) + ' of ' + fmt(row.eligible) + ' commits', icon('right'));
      b.append(head, foot);
      related.append(b);
    };
    for (const pair of pairs.slice(0, 3)) appendPair(pair);
    if (pairs.length > 3) {
      const more = button(
        'link',
        () => {
          if (!expanded) {
            more.remove();
            for (const pair of pairs.slice(3, 20)) appendPair(pair);
            related.append(more);
            more.textContent = 'Show fewer';
            expanded = true;
          } else renderDetail();
        },
        'Show ' + Math.min(17, pairs.length - 3) + ' more',
      );
      related.append(more);
    }
    const team = section(
      box,
      'Recent contributors',
      'people',
      'Most commits to this path in the selected period',
    );
    const ranked = [...authors.values()].sort((a, b) => b.n - a.n || b.last - a.last);
    for (const a of ranked.slice(0, 3)) {
      const person = el('div', 'person');
      const link = button(
        'link',
        () =>
          commitDialog(
            show(a.name),
            history.filter((c) => c.author === a.name),
            show(key),
          ),
        show(a.name) || 'Unknown',
      );
      person.append(
        avatar(a.name),
        link,
        el('small', '', fmt(a.n) + ' commits · ' + pretty(a.last, false)),
      );
      team.append(person);
    }
    box.append(
      button('full', () => commitDialog(show(base(key)), history, show(key)), 'View commits'),
    );
  }
  const dialog = $('dialog');
  $('#close').onclick = () => dialog.close();
  function modal(title) {
    $('#dialogTitle').textContent = title;
    $('#content').replaceChildren();
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    return $('#content');
  }
  function commitDialog(title, commits, intro, destination) {
    const content = modal(title);
    content.append(el('p', 'pre', intro + ' · ' + fmt(commits.length) + ' commits'));
    if (destination)
      content.append(
        button('link', () => openFile(destination), 'Inspect ' + show(destination) + ' →'),
      );
    let startAt = 0;
    const next = button('full', add, 'Load more commits');
    function add() {
      next.remove();
      for (const c of commits.slice(startAt, startAt + 25)) {
        const card = el('details'),
          summary = el('summary'),
          info = el('div');
        info.append(el('strong', 'pre', show(c.subject) || 'Commit details'));
        const meta = el('small');
        meta.append(
          el('code', '', c.id.slice(0, 10)),
          show(c.author) +
            ' · ' +
            pretty(c.t) +
            ' · ' +
            fmt(c.changes.length) +
            ' paths' +
            (c.bulk ? ' · Bulk' : ''),
        );
        info.append(meta);
        summary.append(icon('right'), info);
        card.append(summary);
        card.ontoggle = () => {
          if (!card.open || card.childElementCount > 1) return;
          const body = el('div', 'evidence');
          body.append(el('code', '', c.id));
          let pos = 0;
          const more = button('link', morePaths, 'More changed paths');
          function morePaths() {
            more.remove();
            for (const x of c.changes.slice(pos, pos + 50)) {
              const delta =
                x.added === null ? 'binary' : '+' + fmt(x.added) + ' −' + fmt(x.deleted);
              const name =
                (x.previous ? show(x.previous) + ' → ' : '') + show(x.path) + '  ' + delta;
              body.append(button('link', () => openFile(x.path), name));
            }
            pos += 50;
            if (pos < c.changes.length) body.append(more);
          }
          morePaths();
          card.append(body);
        };
        content.append(card);
      }
      startAt += 25;
      if (startAt < commits.length) content.append(next);
    }
    add();
  }
  async function copyPath(key) {
    try {
      await navigator.clipboard.writeText(key);
      $('#status').textContent = 'Path copied';
      setTimeout(() => ($('#status').textContent = ''), 2000);
    } catch {
      const content = modal('Copy path');
      const code = el('code', 'pre', show(key));
      content.append(code);
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
    }
  }
  $('#about').onclick = () => {
    const content = modal('How it works');
    const help = (title, body) => content.append(el('h3', '', title), el('p', '', body));
    if (H.synthetic)
      help(
        'Fictional sample',
        'The repository, contributors, changes and commit IDs in this demo are generated locally. They do not refer to a real project.',
      );
    help(
      'Reading the tide',
      'Band thickness shows file touches or line churn per time bucket, grouped by the first directory below the current path. Large groups are shown individually. Others are pooled. Curves interpolate buckets. Hover or use arrow keys for exact values. Click a period or press Enter to zoom. Select a directory in the legend to narrow the view.',
    );
    help(
      'Dates and paths',
      'Inclusive UTC commit dates, up to 52 buckets. Presets end on the newest commit. Folder filters affect the chart and list. Search filters the list only. The inspector uses the full repository in the same dates. Historical paths can be deleted or reused. A rename counts under its destination and links to its prior name when available.',
    );
    help(
      'Hotspots',
      'A touch is one file entry in a commit. Churn adds insertions and deletions. Binary entries count as touches with no line totals. Mini charts show commit counts per row on independent scales. People are grouped by author name, including aliases and bots. Contributor counts here require a changed path. Frequency indicates past involvement, not ownership or performance.',
    );
    help(
      'Why also review?',
      'The percentage is shared commits divided by eligible commits touching the selected path. At least two shared commits are required. Commits with more than ' +
        H.bulkLimit +
        ' entries are excluded from both counts. The top 20 pairs are ranked by Jaccard similarity (shared / union) × shared / (shared + 2). This discounts small samples. Co-change alone does not imply a dependency.',
    );
    help(
      'Coverage and privacy',
      'This file includes all scanned non-merge changes, even those outside active filters. Merge-only conflict resolutions are omitted. JSON export includes the entire embedded history. Names, subjects, hashes and paths can identify people or reveal private work. Inspect the data before sharing.',
    );
    content.append(el('code', 'pre', 'Revision ' + show(H.ref) + ' · ' + (H.head || 'unborn')));
  };
  $('#export').onclick = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(H)], { type: 'application/json' }));
    const link = el('a');
    link.href = url;
    link.download = 'repotides-history.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  };
  compute();
})();
