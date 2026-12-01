// Render math with KaTeX on page load and in every fragment swapped in by htmx.
(function () {
  "use strict";

  var options = {
    // "$$" must come before "$", otherwise display math is read as two inline pairs.
    delimiters: [
      { left: "$$", right: "$$", display: true },
      { left: "$", right: "$", display: false }
    ],
    throwOnError: false
  };

  function renderMath(element) {
    if (element && window.renderMathInElement) {
      window.renderMathInElement(element, options);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    renderMath(document.body);
  });

  // detail.elt is the swapped content: the target for inner swaps, each new element otherwise.
  document.addEventListener("htmx:afterSwap", function (event) {
    renderMath(event.detail.elt);
  });
})();
