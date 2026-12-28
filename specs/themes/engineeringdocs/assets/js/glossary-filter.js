(function () {
  var input = document.getElementById('glossary-filter');
  if (!input) return;
  var cards = Array.prototype.slice.call(document.querySelectorAll('.glossary-card'));
  var letters = Array.prototype.slice.call(document.querySelectorAll('.glossary-letters a'));
  var empty = document.getElementById('glossary-empty');

  function apply() {
    var q = input.value.trim().toLowerCase();
    var shown = 0;
    var active = {};
    cards.forEach(function (card) {
      var match = q === '' || card.textContent.toLowerCase().indexOf(q) >= 0;
      card.hidden = !match;
      if (match) {
        shown += 1;
        active[card.getAttribute('data-letter')] = true;
      }
    });
    letters.forEach(function (link) {
      var letter = link.getAttribute('href').replace('#letter-', '');
      link.classList.toggle('is-off', !active[letter]);
    });
    empty.hidden = shown !== 0;
  }

  input.addEventListener('input', apply);
})();
