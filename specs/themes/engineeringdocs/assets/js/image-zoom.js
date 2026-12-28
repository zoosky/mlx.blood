/* Click-to-enlarge for the images and diagrams of a page.
   Targets: <img> in the page content, and diagram blocks (.diagram-wrapper holding an inline
   <svg>: Mermaid, svgbob). Mermaid diagrams are drawn in the browser after the page loaded,
   so diagram blocks are picked up when their <svg> appears.

   Click (or Enter/Space on the focused element) opens it in a modal dialog, fitted to the
   window. A click on the enlarged picture toggles between "fit" and actual size, where the
   dialog scrolls. Esc, the close button or a click on the backdrop closes it. The native
   <dialog> keeps the focus inside and gives focus back to the opener on close. */
(function () {
  var root = document.querySelector('article .content');
  if (!root || typeof HTMLDialogElement === 'undefined') return;

  var dialog = null;
  var stage = null;
  var media = null;
  var caption = null;
  var hint = null;
  var naturalWidth = 0;
  var naturalHeight = 0;
  var isVector = false;

  function build() {
    dialog = document.createElement('dialog');
    dialog.className = 'image-zoom';
    dialog.setAttribute('aria-label', 'Enlarged image');

    var bar = document.createElement('div');
    bar.className = 'image-zoom__bar';

    caption = document.createElement('span');
    caption.className = 'image-zoom__caption';

    hint = document.createElement('span');
    hint.className = 'image-zoom__hint';

    var close = document.createElement('button');
    close.type = 'button';
    close.className = 'image-zoom__close';
    close.setAttribute('aria-label', 'Close enlarged image');
    close.textContent = '\u00d7';
    close.addEventListener('click', function () {
      dialog.close();
    });

    bar.appendChild(caption);
    bar.appendChild(hint);
    bar.appendChild(close);

    stage = document.createElement('div');
    stage.className = 'image-zoom__stage';
    stage.addEventListener('click', function (event) {
      if (media && media.contains(event.target)) toggleSize();
      else dialog.close();
    });

    dialog.appendChild(bar);
    dialog.appendChild(stage);
    dialog.addEventListener('close', function () {
      document.documentElement.classList.remove('image-zoom-open');
      stage.textContent = '';
      media = null;
    });
    window.addEventListener('resize', fit);
    document.body.appendChild(dialog);
  }

  function isActual() {
    return dialog.classList.contains('is-actual');
  }

  function setHint() {
    hint.textContent = isActual() ? 'Click the picture to fit the window' : 'Click the picture for actual size';
  }

  function clearSize() {
    media.style.width = '';
    media.style.height = '';
  }

  /* Fit mode: scale to the free space. Vector pictures are scaled up as well, so the text of a
     diagram becomes readable; raster images are never scaled beyond their own size. */
  function fit() {
    if (!dialog || !dialog.open || !media || isActual() || !naturalWidth || !naturalHeight) return;
    var style = window.getComputedStyle(stage);
    var freeWidth = stage.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    var freeHeight = stage.clientHeight - parseFloat(style.paddingBottom);
    var scale = Math.min(freeWidth / naturalWidth, freeHeight / naturalHeight);
    if (!isVector) scale = Math.min(scale, 1);
    media.style.width = Math.floor(naturalWidth * scale) + 'px';
    media.style.height = 'auto';
  }

  function actual() {
    media.style.width = naturalWidth + 'px';
    media.style.height = 'auto';
  }

  function toggleSize() {
    dialog.classList.toggle('is-actual');
    if (isActual()) actual();
    else fit();
    setHint();
  }

  /* Size of an inline <svg> without a width/height in pixels: its viewBox, else what is on screen. */
  function svgSize(svg) {
    var box = svg.viewBox && svg.viewBox.baseVal;
    if (box && box.width && box.height) return { width: box.width, height: box.height };
    var rect = svg.getBoundingClientRect();
    return { width: rect.width, height: rect.height };
  }

  function show(label) {
    caption.textContent = label;
    media.classList.add('image-zoom__media');
    stage.textContent = '';
    stage.appendChild(media);
    dialog.classList.remove('is-actual');
    setHint();
    document.documentElement.classList.add('image-zoom-open');
    dialog.showModal();
    fit();
  }

  function openImage(source) {
    if (!dialog) build();
    media = document.createElement('img');
    media.alt = source.alt || '';
    isVector = /\.svg(\?|#|$)/i.test(source.currentSrc || source.src);
    naturalWidth = source.naturalWidth;
    naturalHeight = source.naturalHeight;
    media.addEventListener('load', function () {
      naturalWidth = media.naturalWidth;
      naturalHeight = media.naturalHeight;
      fit();
    });
    media.src = source.currentSrc || source.src;
    show(source.alt || '');
  }

  /* Caption of a diagram: the nearest heading above it. */
  function headingAbove(block) {
    var node = block;
    while (node && node !== root) {
      var previous = node.previousElementSibling;
      while (previous) {
        if (/^H[1-6]$/.test(previous.tagName)) return previous.textContent.trim();
        var inner = previous.querySelectorAll ? previous.querySelectorAll('h1,h2,h3,h4,h5,h6') : [];
        if (inner.length) return inner[inner.length - 1].textContent.trim();
        previous = previous.previousElementSibling;
      }
      node = node.parentElement;
    }
    return '';
  }

  function openDiagram(block) {
    var svg = block.querySelector('svg');
    if (!svg) return;
    if (!dialog) build();
    var size = svgSize(svg);
    var copy = svg.cloneNode(true);
    copy.removeAttribute('style');
    copy.removeAttribute('width');
    copy.removeAttribute('height');
    copy.setAttribute('role', 'img');
    media = copy;
    isVector = true;
    naturalWidth = size.width;
    naturalHeight = size.height;
    show(block.getAttribute('data-diagram-label') || headingAbove(block) || 'Diagram');
  }

  function enhanceImage(image) {
    if (image.classList.contains('is-zoomable')) return;
    image.classList.add('is-zoomable');
    image.tabIndex = 0;
    image.setAttribute('role', 'button');
    image.setAttribute('aria-label', 'Enlarge image' + (image.alt ? ': ' + image.alt : ''));
  }

  function enhanceDiagram(block) {
    if (block.classList.contains('is-zoomable') || !block.querySelector('svg')) return;
    block.classList.add('is-zoomable');
    block.tabIndex = 0;
    block.setAttribute('role', 'button');
    block.setAttribute('aria-label', 'Enlarge diagram');
  }

  function enhance() {
    root.querySelectorAll('img').forEach(enhanceImage);
    root.querySelectorAll('.diagram-wrapper, .mermaid-diagram:not(.diagram-wrapper .mermaid-diagram)').forEach(enhanceDiagram);
  }

  function opener(target) {
    var image = target.closest('img.is-zoomable');
    if (image && root.contains(image)) return function () { openImage(image); };
    var block = target.closest('.diagram-wrapper.is-zoomable, .mermaid-diagram.is-zoomable');
    if (block && root.contains(block) && !target.closest('a')) return function () { openDiagram(block); };
    return null;
  }

  /* Capture phase: the dev server (accent serve) binds its own click on diagram blocks to open
     the Markdown source (file://); the enlarged view takes the click instead. */
  root.addEventListener(
    'click',
    function (event) {
      var open = opener(event.target);
      if (open) {
        event.stopPropagation();
        open();
      }
    },
    true
  );

  root.addEventListener('keydown', function (event) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    if (event.target.matches('img.is-zoomable, .diagram-wrapper.is-zoomable, .mermaid-diagram.is-zoomable')) {
      var open = opener(event.target);
      if (open) {
        event.preventDefault();
        open();
      }
    }
  });

  enhance();
  new MutationObserver(enhance).observe(root, { childList: true, subtree: true });
})();
