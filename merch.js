(() => {
  const design = document.querySelector('#merch-design'), kind = document.querySelector('#merch-kind');
  if (!design || !kind) return;
  const cards = [...document.querySelectorAll('.merch-card')];
  function filter() {
    let count = 0;
    for (const card of cards) {
      card.hidden = Boolean((design.value && card.dataset.design !== design.value) || (kind.value && card.dataset.kind !== kind.value));
      if (!card.hidden) count++;
    }
    for (const section of document.querySelectorAll('section[aria-label]')) {
      const products = [...section.querySelectorAll('.merch-card')];
      if (products.length) section.hidden = products.every(card => card.hidden);
    }
    document.querySelector('#merch-result').textContent = count ? count + ' available product' + (count === 1 ? '' : 's') : 'This combination is not yet available. Try another artwork or product.';
  }
  design.addEventListener('change', filter);
  kind.addEventListener('change', filter);
  filter();
})();
