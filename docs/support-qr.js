/* Eunofield support QR modal: intercept support links, show Afdian QR in-page. */
(function () {
  var ITEM_URL = "https://afdian.com/item/bdbeae66fe7c11f1b70552540083324c";
  var SUPPORT_URL = "https://eunofield.com/support";
  var HOME_URL = "https://eunofield.com";
  var script = document.currentScript;
  var qrSrc = (script && script.getAttribute("data-qr")) || "afdian-item-qr.png";
  var overlay = null;
  function build() {
    overlay = document.createElement("div");
    overlay.className = "ef-qr-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "赞赏助力 Support");
    overlay.innerHTML =
      '<div class="ef-qr-card">' +
      '<button type="button" class="ef-qr-close" aria-label="关闭 Close">&times;</button>' +
      '<p class="ef-qr-brand"><a data-no-qr="1" target="_blank" rel="noopener noreferrer" href="' + HOME_URL + '">Eunofield · 晴旷之野</a>' +
      ' · <a data-no-qr="1" target="_blank" rel="noopener noreferrer" href="' + HOME_URL + '">eunofield.com</a></p>' +
      '<h2 class="ef-qr-title">赞赏助力</h2>' +
      '<p class="ef-qr-sub">微信 / 支付宝扫码，单次赞赏 1 / 5 / 10 元</p>' +
      '<p class="ef-qr-sub-en">Scan with WeChat Pay or Alipay — one-time support of ¥1 / ¥5 / ¥10</p>' +
      '<img class="ef-qr-img" alt="Eunofield 晴旷之野 赞赏助力二维码 Afdian QR code">' +
      '<a class="ef-qr-btn" data-no-qr="1" target="_blank" rel="noopener noreferrer">打开赞赏页 &rarr;</a>' +
      '<p class="ef-qr-note">自愿赞赏，非慈善捐赠，不授予商业许可。' +
      '<a data-no-qr="1" href="' + SUPPORT_URL + '">其他支持方式见支持页</a><br>' +
      'Voluntary support only; not a charitable donation and grants no commercial license.</p>' +
      "</div>";
    overlay.querySelector(".ef-qr-img").src = qrSrc;
    overlay.querySelector(".ef-qr-btn").href = ITEM_URL;
    overlay.addEventListener("click", function (e) { if (e.target === overlay || e.target.closest(".ef-qr-close")) close(); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    document.body.appendChild(overlay);
  }
  function open() { if (!overlay) build(); overlay.classList.add("is-open"); var c = overlay.querySelector(".ef-qr-close"); if (c) c.focus(); }
  function close() { if (overlay) overlay.classList.remove("is-open"); }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a");
    if (!a || a.hasAttribute("data-no-qr")) return;
    var href = a.href || a.getAttribute("href") || "";
    if (href.indexOf("eunofield.com/support") !== -1 || /(^|\/)support\.html$/.test(href) || href.indexOf("afdian.com/a/eunofield") !== -1) {
      e.preventDefault(); e.stopPropagation(); open();
    }
  }, true);
})();
