/* Remembers whether the collapsible sidebar blocks (data-collapse-key) are open or
   closed, per block, across pages. Without a stored choice the block stays open.
   Only a click on the summary (mouse, or Enter/Space on the keyboard) is stored: the
   browser also fires `toggle` while it parses the page and when this script restores
   a block, and those must not overwrite the visitor's choice. */
(function () {
  var blocks = document.querySelectorAll('details[data-collapse-key]');
  if (!blocks.length) return;
  var prefix = 'collapse:';

  blocks.forEach(function (block) {
    var key = prefix + block.getAttribute('data-collapse-key');
    try {
      if (localStorage.getItem(key) === 'closed') block.removeAttribute('open');
    } catch (e) {
      return;
    }
    var summary = block.querySelector('summary');
    if (!summary) return;
    summary.addEventListener('click', function () {
      setTimeout(function () {
        try {
          localStorage.setItem(key, block.open ? 'open' : 'closed');
        } catch (e) {
          /* storage unavailable: the choice only lasts for this page */
        }
      }, 0);
    });
  });
})();
