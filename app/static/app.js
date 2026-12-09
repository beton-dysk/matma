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

// Photo upload: shrink the picture in the browser (max 2000 px, JPEG) before it is sent.
(function () {
  "use strict";

  var MAX_SIDE = 2000;
  var QUALITY = 0.85;

  function load(file) {
    if (window.createImageBitmap) {
      return createImageBitmap(file, { imageOrientation: "from-image" });
    }
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file);
      var image = new Image();
      image.onload = function () { URL.revokeObjectURL(url); resolve(image); };
      image.onerror = function () { URL.revokeObjectURL(url); reject(new Error("unreadable")); };
      image.src = url;
    });
  }

  function shrink(file) {
    return load(file).then(function (image) {
      var scale = Math.min(1, MAX_SIDE / Math.max(image.width, image.height));
      var canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      var context = canvas.getContext("2d");
      context.fillStyle = "#fff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      return new Promise(function (resolve, reject) {
        canvas.toBlob(function (blob) {
          return blob ? resolve(blob) : reject(new Error("no blob"));
        }, "image/jpeg", QUALITY);
      });
    });
  }

  document.addEventListener("change", function (event) {
    var input = event.target;
    var form = input.form;
    if (!form || !form.hasAttribute("data-photo-form") || input.type !== "file") { return; }
    var file = input.files && input.files[0];
    if (!file) { return; }
    var status = form.querySelector("[data-photo-status]");
    form.dataset.busy = "1";
    if (status) { status.textContent = "Przygotowuję zdjęcie…"; }
    shrink(file).then(function (blob) {
      var transfer = new DataTransfer();
      transfer.items.add(new File([blob], "zdjecie.jpg", { type: "image/jpeg" }));
      input.files = transfer.files;
    }).catch(function () {
      // Keep the original file: the server validates and shrinks it as well.
    }).then(function () {
      if (status) { status.textContent = ""; }
      delete form.dataset.busy;
    });
  });

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form.hasAttribute || !form.hasAttribute("data-photo-form")) { return; }
    if (form.dataset.busy) { event.preventDefault(); return; }
    var button = form.querySelector("button[type=submit]");
    var status = form.querySelector("[data-photo-status]");
    if (button) { button.disabled = true; }
    if (status) { status.textContent = "Oceniam zdjęcie, to może potrwać do minuty…"; }
  });
})();
