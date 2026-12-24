/* Eunofield support QR modal: pick an amount in-page, scan straight to Afdian payment. */
(function () {
  var SUPPORT_URL = "https://eunofield.com/support";
  var HOME_URL = "https://eunofield.com";
  var PLAN_ID = "bdbeae66fe7c11f1b70552540083324c";
  var TIERS = [
    { amount: 1, name: "微光", sku: "bdc12c7cfe7c11f1835552540083324c" },
    { amount: 5, name: "晴空", sku: "bdc36c3afe7c11f19ad052540083324c" },
    { amount: 10, name: "原野", sku: "bdc54af0fe7c11f196cc52540083324c" }
  ];
  var script = document.currentScript;
  var qrAttr = (script && script.getAttribute("data-qr")) || "afdian-qr-5.png";
  var qrBase = qrAttr.replace(/[^/]*$/, "");
  var overlay = null;
  var selected = TIERS[1];

  function orderUrl(tier) {
    return (
      "https://afdian.com/order/create?product_type=1&plan_id=" + PLAN_ID +
      "&sku=%5B%7B%22sku_id%22%3A%22" + tier.sku +
      "%22%2C%22count%22%3A1%7D%5D&viokrz_ex=0"
    );
  }
  function select(tier) {
    selected = tier;
    if (!overlay) return;
    overlay.querySelector(".ef-qr-img").src =
      qrBase + "afdian-qr-" + tier.amount + ".png?v=20261224b";
    overlay.querySelector(".ef-qr-img").alt =
      "Eunofield 晴旷之野 赞赏 ¥" + tier.amount + " 二维码 Afdian QR code";
    overlay.querySelector(".ef-qr-btn").href = orderUrl(tier);
    var btns = overlay.querySelectorAll(".ef-qr-amount");
    for (var i = 0; i < btns.length; i++) {
      var active = Number(btns[i].getAttribute("data-amount")) === tier.amount;
      btns[i].classList.toggle("is-active", active);
      btns[i].setAttribute("aria-pressed", active ? "true" : "false");
    }
  }
  function build() {
    overlay = document.createElement("div");
    overlay.className = "ef-qr-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", "赞赏助力 Support");
    var amounts = TIERS.map(function (t) {
      return '<button type="button" class="ef-qr-amount" data-amount="' + t.amount +
        '" aria-pressed="false">¥' + t.amount + " " + t.name + "</button>";
    }).join("");
    overlay.innerHTML =
      '<div class="ef-qr-card">' +
      '<button type="button" class="ef-qr-close" aria-label="关闭 Close">&times;</button>' +
      '<p class="ef-qr-brand"><a data-no-qr="1" target="_blank" rel="noopener noreferrer" href="' + HOME_URL + '">Eunofield · 晴旷之野</a>' +
      ' · <a data-no-qr="1" target="_blank" rel="noopener noreferrer" href="' + HOME_URL + '">eunofield.com</a></p>' +
      '<h2 class="ef-qr-title">赞赏助力</h2>' +
      '<p class="ef-qr-sub">选一个金额，微信 / 支付宝扫码即可</p>' +
      '<p class="ef-qr-sub-en">Pick an amount, then scan with WeChat Pay or Alipay</p>' +
      '<div class="ef-qr-amounts" role="group" aria-label="赞赏金额 Amount">' + amounts + "</div>" +
      '<img class="ef-qr-img" alt="Eunofield 晴旷之野 赞赏二维码 Afdian QR code">' +
      '<a class="ef-qr-btn" data-no-qr="1" target="_blank" rel="noopener noreferrer">打开赞赏页 &rarr;</a>' +
      '<p class="ef-qr-note">自愿赞赏，非慈善捐赠，不授予商业许可。' +
      '<a data-no-qr="1" href="' + SUPPORT_URL + '">其他支持方式见支持页</a><br>' +
      'Voluntary support only; not a charitable donation and grants no commercial license.</p>' +
      "</div>";
    overlay.addEventListener("click", function (e) {
      var amt = e.target.closest && e.target.closest(".ef-qr-amount");
      if (amt) {
        var n = Number(amt.getAttribute("data-amount"));
        for (var i = 0; i < TIERS.length; i++) {
          if (TIERS[i].amount === n) select(TIERS[i]);
        }
        return;
      }
      if (e.target === overlay || e.target.closest(".ef-qr-close")) close();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
    document.body.appendChild(overlay);
    select(selected);
  }
  function open() {
    if (!overlay) build();
    overlay.classList.add("is-open");
    var c = overlay.querySelector(".ef-qr-close");
    if (c) c.focus();
  }
  function close() {
    if (overlay) overlay.classList.remove("is-open");
  }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a");
    if (!a || a.hasAttribute("data-no-qr")) return;
    var href = a.href || a.getAttribute("href") || "";
    if (
      href.indexOf("eunofield.com/support") !== -1 ||
      /(^|\/)support\.html$/.test(href) ||
      href.indexOf("afdian.com/a/eunofield") !== -1 ||
      href.indexOf("afdian.com/item/") !== -1
    ) {
      e.preventDefault();
      e.stopPropagation();
      open();
    }
  }, true);
})();
