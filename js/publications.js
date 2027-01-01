// Paper lists on publications.html and publications/journal.html, ten at a time.
// #pub-results says what to show: data-source (the file to load), data-label,
// and data-covers on lists with front-page pictures (the Highlighted page).
// publications.html?list=top10 shows the papers in "top10_journals" instead.
// The page, year and search are kept in the URL.
(function () {
    var PER_PAGE = 10;
    var SCHOLAR = 'https://scholar.google.com/citations?view_op=view_citation&hl=en&user=NFs0EPsAAAAJ&citation_for_view=NFs0EPsAAAAJ:';
    var list = document.getElementById('pub-results');
    var pager = document.getElementById('pub-pager');
    var count = document.getElementById('pub-count');
    var year = document.getElementById('pub-year');
    var search = document.getElementById('pub-search');
    var covers = 'covers' in list.dataset;
    var top10 = covers && !!document.querySelector('a[data-list="top10"]') &&
        new URLSearchParams(location.search).get('list') === 'top10';
    var source = top10 ? 'data/publications.json' : list.dataset.source;
    var label = top10 ? 'papers' : list.dataset.label;
    var papers = [];

    document.querySelectorAll('[data-list]').forEach(function (node) {
        var on = (node.dataset.list === 'top10') === top10;
        if (node.tagName === 'A') node.classList.toggle('active', on);
        else node.hidden = !on;
    });

    function journal(p) {
        return p.venue.replace(/\s*[\d(].*$/, '');
    }

    function key(name) {
        return name.toLowerCase().replace(/&/g, 'and').normalize('NFKD').replace(/[^a-z0-9]/g, '');
    }

    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) node.className = className;
        if (text) node.textContent = text;
        return node;
    }

    // The paper's front page, or a title card when the page may not be reproduced
    function cover(p) {
        var box = el('div', 'pub-cover');
        if (p.image) {
            var img = box.appendChild(el('img'));
            img.src = p.image;
            img.alt = 'Front page';
            img.loading = 'lazy';
        } else {
            box.className += ' pub-cover-card';
            box.setAttribute('aria-hidden', 'true');
            box.appendChild(el('span', 'cover-journal', journal(p)));
            box.appendChild(el('span', 'cover-title', p.title));
            box.appendChild(el('span', 'cover-year', String(p.year)));
        }
        return box;
    }

    function card(p) {
        var box = el('div', 'pub-card');
        if (p.anchor) box.id = p.anchor;
        if (covers) box.appendChild(cover(p));
        var details = box.appendChild(el('div', 'pub-details'));
        var link = details.appendChild(el('h3', 'pub-title')).appendChild(el('a', '', p.title));
        link.href = p.doi || SCHOLAR + p.id;
        link.target = '_blank';
        link.rel = 'noopener';
        var meta = details.appendChild(el('div', 'pub-meta'));
        meta.appendChild(el('span', 'pub-authors', p.authors));
        var venue = meta.appendChild(el('span', 'pub-journal', p.venue + ', ' + p.year));
        venue.appendChild(el('span', 'pub-q1', top10 ? 'Top 10%' : covers ? 'Cited ' + p.cited + ' times' : 'Q1'));
        return box;
    }

    function state() {
        var q = new URLSearchParams(location.search);
        return { page: parseInt(q.get('page'), 10) || 1, year: q.get('year') || '', q: q.get('q') || '' };
    }

    function url(s) {
        var q = new URLSearchParams();
        if (top10) q.set('list', 'top10');
        if (s.q) q.set('q', s.q);
        if (s.year) q.set('year', s.year);
        if (s.page > 1) q.set('page', s.page);
        return location.pathname + (q.toString() ? '?' + q : '');
    }

    function pageLink(s, page, text, label) {
        var a = el('a', '', text);
        a.href = url({ page: page, year: s.year, q: s.q });
        a.setAttribute('aria-label', label || 'Page ' + page);
        if (!label && page === s.page) a.setAttribute('aria-current', 'page');
        a.addEventListener('click', function (e) {
            if (e.ctrlKey || e.metaKey || e.shiftKey) return;
            e.preventDefault();
            history.pushState(null, '', a.href);
            render();
            var top = document.querySelector('.pub-heading').getBoundingClientRect().top;
            window.scrollTo(0, top + window.pageYOffset - 110);
        });
        pager.appendChild(a);
    }

    function render() {
        var s = state();
        var words = s.q.toLowerCase().split(/\s+/).filter(Boolean);
        var found = papers.filter(function (p) {
            var text = (p.title + ' ' + p.authors + ' ' + p.venue).toLowerCase();
            return (!s.year || String(p.year) === s.year) &&
                words.every(function (w) { return text.indexOf(w) >= 0; });
        });
        var pages = Math.max(1, Math.ceil(found.length / PER_PAGE));
        s.page = Math.min(Math.max(1, s.page), pages);
        year.value = s.year;
        if (document.activeElement !== search) search.value = s.q;

        var start = (s.page - 1) * PER_PAGE;
        list.textContent = '';
        found.slice(start, start + PER_PAGE).forEach(function (p) { list.appendChild(card(p)); });
        count.textContent = found.length
            ? 'Showing ' + (start + 1) + '–' + Math.min(start + PER_PAGE, found.length) + ' of ' + found.length + ' ' + label
            : 'No papers match your search.';

        pager.textContent = '';
        if (pages < 2) return;
        if (s.page > 1) pageLink(s, s.page - 1, 'Prev', 'Previous page');
        var last = 0;
        for (var i = 1; i <= pages; i++) {
            if (i !== 1 && i !== pages && Math.abs(i - s.page) > 1) continue;
            if (i - last > 1) pager.appendChild(el('span', '', '…'));
            pageLink(s, i, String(i));
            last = i;
        }
        if (s.page < pages) pageLink(s, s.page + 1, 'Next', 'Next page');
    }

    function filter() {
        history.replaceState(null, '', url({ page: 1, year: year.value, q: search.value.trim() }));
        render();
    }

    fetch(source, { cache: 'no-cache' }).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
    }).then(function (data) {
        papers = data.papers || data;
        if (top10) {
            var names = data.top10_journals.map(key);
            papers = papers.filter(function (p) { return names.indexOf(key(journal(p))) >= 0; });
        }
        var years = {};
        papers.forEach(function (p) { years[p.year] = true; });
        Object.keys(years).sort().reverse().forEach(function (y) { year.appendChild(new Option(y, y)); });
        year.addEventListener('change', filter);
        search.addEventListener('input', filter);
        window.addEventListener('popstate', render);
        render();
        var target = location.hash && document.getElementById(location.hash.slice(1));
        if (target) window.scrollTo(0, target.getBoundingClientRect().top + window.pageYOffset - 110);
    }).catch(function () {
        count.textContent = 'The paper list could not be loaded. Please use the Google Scholar link below.';
    });
})();
