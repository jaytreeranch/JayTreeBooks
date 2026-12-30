(() => {
  const {anchor, zone, books} = JSON.parse(document.getElementById('weekly-novels').textContent);
  const calendar = new Intl.DateTimeFormat('en-US', {
    timeZone: zone, year: 'numeric', month: 'numeric', day: 'numeric'
  });
  function monday(ms) {
    return ms - ((new Date(ms).getUTCDay() + 6) % 7) * 86400000;
  }
  const hero = document.querySelector('.jt-hero');
  const find = selector => hero.querySelector(selector);
  function refresh() {
    const parts = Object.fromEntries(calendar.formatToParts(new Date()).map(x => [x.type, x.value]));
    const today = Date.UTC(+parts.year, parts.month - 1, +parts.day);
    const week = (monday(today) - monday(Date.parse(anchor))) / 604800000;
    const b = books[((week % books.length) + books.length) % books.length];
    if (hero.dataset.novel === b.slug) return;
    find('.jt-overline').textContent = 'Featured novel \u00b7 ' + b.title;
    const words = b.tagline.split(' ');
    const end = document.createElement('em');
    end.textContent = words.splice(Math.ceil(words.length / 2)).join(' ');
    find('h1').replaceChildren(words.join(' ') + ' ', document.createElement('br'), end);
    find('.jt-opening p').textContent = b.description;
    const cover = find('.jt-hero-art a');
    cover.href = b.book_page;
    cover.setAttribute('aria-label', 'Discover ' + b.title);
    const image = cover.querySelector('img');
    image.alt = b.title + ' official cover';
    image.src = b.cover;
    const chapter = find('.jt-text-link');
    chapter.href = b.chapter_page;
    chapter.textContent = 'Read Chapter One of ' + b.title + ' \u2192';
    const buy = find('[data-track="featured_amazon"]');
    buy.href = b.amazon_url;
    buy.dataset.book = b.slug;
    hero.dataset.novel = b.slug;
  }
  refresh();
  window.addEventListener('pageshow', refresh);
  document.addEventListener('visibilitychange', refresh);
  setInterval(refresh, 60000);
})();