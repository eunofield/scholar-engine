/* ScholarEngine unified share & support modal (v2: 2-section, zero-cost first, 4-tier SVG QR, strict EN/ZH split). */
(function () {
  "use strict";

  var SUPPORT_URL = "https://eunofield.com/support";
  var HOME_URL = "https://eunofield.com";
  var GITHUB_URL = "https://github.com/eunofield/scholar-engine";
  var PLAN_ID = "bdbeae66fe7c11f1b70552540083324c";
  var ITEM_URL = "https://afdian.com/item/" + PLAN_ID;
  var VERSION = "20261226a";
  var PULSE_URL = "https://pulse.eunofield.com/e";
  var PULSE_SITE = "scholar";
  var TIERS = [
    { amount: 1, label: "一点心意", sku: "bdc12c7cfe7c11f1835552540083324c" },
    { amount: 5, label: "随手支持", sku: "bdc36c3afe7c11f19ad052540083324c" },
    { amount: 15, label: "请吃顿便饭", sku: "bdc54af0fe7c11f196cc52540083324c" },
    { amount: 30, label: "多托一把 · 帮更多人免费用上", sku: "74b05d5e00e411f2af99525400c8052f" }
  ];

  var COPY = {
    zh: {
      dialogLabel: "支持学术引擎",
      title: "支持学术引擎",
      closeLabel: "关闭",
      shareTitle: "推荐 ScholarEngine",
      shareDesc: "纯本地运行、源码公开，个人及非商业使用免费。欢迎分享给需要做原典对照与引文核验的朋友。",
      blurbLabel: "推荐语（含主页链接）",
      blurb: "推荐一个面向人文与哲学研究的本地 AI 协作工作台「ScholarEngine · 学术引擎」：无需懂代码，按原典标准页码对照原文与译本、逐字核对引文并生成离线阅读网页，个人及非商业使用免费：https://scholar.eunofield.com",
      copyBtn: "一键复制推荐语",
      copiedBtn: "已复制 ✓",
      extraTitle: "去 GitHub 点星，或分享给同好",
      extraDesc: "如果 ScholarEngine 帮到了你的阅读或研究，欢迎去 GitHub 点个 Star，或推荐给身边的同学和同行，免费就能让更多人发现它。",
      extraBtn: "☆ 去 GitHub 点个 Star ↗",
      extraHint: "不熟悉 GitHub 也没关系：打开页面后登录账号（可用邮箱免费注册），点击页面右上角的 ☆ Star 按钮即可。",
      supportTitle: "自愿支持（国内 · 微信 / 支付宝）",
      supportDescPrefix: "本项目面向个人及非商业使用免费提供，不设付费门槛，不希望费用成为思考、学习与创作的阻碍。如果你手头宽裕且觉得有帮助，欢迎随心支持一点——既是助力作者持续开发与维护更多免费作品，也是替暂时不便付费的朋友多托一把，让更多人安心受益。更多作品见 ",
      supportDescSuffix: "。",
      brandText: "Eunofield · 晴旷之野 ↗",
      supportPickHint: "选一个金额，点击后展开支付方式（各档位无功能区别）：",
      amountGroup: "赞赏金额",
      otherLink: "其他金额或了解更多支持方式 →",
      payHint: function (tier) {
        return "已选 ¥" + tier.amount + "（" + tier.label + " · 单次赞赏），微信 / 支付宝扫码支付：";
      },
      payMeta: "由爱发电合规代收（单次赞赏、不自动续费），扫码后需手机号或邮箱简单验证。",
      openBtn: "前往爱发电支付 ↗",
      kofiLink: "没有微信 / 支付宝？通过 PayPal / 国际卡支持（Ko-fi）→"
    },
    en: {
      dialogLabel: "Support ScholarEngine",
      title: "Support ScholarEngine",
      closeLabel: "Close",
      shareTitle: "Share ScholarEngine",
      shareDesc: "Local-first and source-available, free for personal & noncommercial use. Sharing it with colleagues and students is a great help.",
      blurbLabel: "Shareable blurb (with link)",
      blurb: "Check out ScholarEngine — a local-first AI research workbench for humanities and philosophy. Compare originals and translations by standard pagination, verify every quote, and render offline reading pages: https://scholar.eunofield.com",
      copyBtn: "Copy blurb & link",
      copiedBtn: "Copied ✓",
      extraTitle: "Star on GitHub or share with colleagues",
      extraDesc: "Starring ScholarEngine on GitHub is a free way to help more researchers and students discover it.",
      extraBtn: "☆ Star on GitHub ↗",
      extraHint: "New to GitHub? Open the page, sign in (or register free with an email), and click ☆ Star in the top right.",
      supportTitle: "Voluntary support",
      supportDescPrefix: "This project is free for personal and noncommercial use with no paywalls, so that cost does not stand in the way of thinking, learning, or creative work. When people who can comfortably spare a little choose to support—or simply share the work—they help sustain ongoing maintenance and keep these tools and readings open for everyone else. More works at ",
      supportDescSuffix: ".",
      brandText: "Eunofield ↗",
      enStatus: "One-time or monthly support via PayPal or card on Ko-fi. Small gestures are warmly welcomed — the price of a bottle of water or a simple meal where you live is plenty. If money is tight, simply sharing this with someone who needs it means just as much.",
      enKofiBtn: "Support on Ko-fi ↗",
      enAltPrefix: "Using WeChat Pay or Alipay? ",
      enAltLink: "Support via Afdian →"
    }
  };

  var script = document.currentScript;
  var qrAttr = (script && script.getAttribute("data-qr")) || "./";
  var qrBase = qrAttr.replace(/[^/]*$/, "");
  var overlay = null;
  var selected = null;
  var currentMode = "support";
  var copyTimer = null;

  function currentLang() {
    var lang = (document.documentElement.lang || "zh").toLowerCase();
    return lang.indexOf("en") === 0 ? "en" : "zh";
  }

  var IGNORE_KEY = "ef_pulse_ignore";
  var toastTimer = null;

  function showIgnoreToast(msg) {
    function mount() {
      var old = document.querySelector(".ef-pulse-toast");
      if (old && old.parentNode) old.parentNode.removeChild(old);
      var node = document.createElement("div");
      node.className = "ef-pulse-toast";
      node.setAttribute("role", "status");
      node.setAttribute("aria-live", "polite");
      node.textContent = msg;
      document.body.appendChild(node);
      if (toastTimer) window.clearTimeout(toastTimer);
      toastTimer = window.setTimeout(function () {
        if (node.parentNode) node.parentNode.removeChild(node);
      }, 6000);
    }
    if (document.body) mount();
    else document.addEventListener("DOMContentLoaded", mount, { once: true });
  }

  function setIgnoreCookie(enable) {
    var host = window.location.hostname || "";
    var isEf = /(^|\.)eunofield\.com$/.test(host);
    var sec = window.location.protocol === "https:" ? "; Secure" : "";
    var dom = isEf ? "; domain=.eunofield.com" : "";
    if (enable) {
      document.cookie = IGNORE_KEY + "=1" + dom + "; path=/; max-age=34560000; SameSite=Lax" + sec;
    } else {
      document.cookie = IGNORE_KEY + "=" + dom + "; path=/; max-age=0; SameSite=Lax" + sec;
      document.cookie = IGNORE_KEY + "=; path=/; max-age=0; SameSite=Lax" + sec;
    }
  }

  function syncIgnoreParam() {
    try {
      if (!window.URLSearchParams) return;
      var params = new URLSearchParams(window.location.search || "");
      var flag = params.get("ef_ignore");
      if (flag !== "1" && flag !== "0") return;
      if (flag === "1") {
        setIgnoreCookie(true);
        try { window.localStorage.setItem(IGNORE_KEY, "1"); } catch (_) {}
        showIgnoreToast("已开启本机免统计：当前浏览器访问晴旷之野全部 5 个站点都不会再计入数据。");
      } else {
        setIgnoreCookie(false);
        try { window.localStorage.removeItem(IGNORE_KEY); } catch (_) {}
        showIgnoreToast("已恢复本机统计：当前浏览器将正常计入访问数据。");
      }
      params.delete("ef_ignore");
      if (window.history && window.history.replaceState) {
        var qs = params.toString();
        var nextUrl = (window.location.pathname || "/") + (qs ? "?" + qs : "") + (window.location.hash || "");
        window.history.replaceState(null, "", nextUrl);
      }
    } catch (_) {}
  }

  function isOwnerIgnored() {
    try {
      var hasCookie = /(?:^|;\s*)ef_pulse_ignore=1(?:;|$)/.test(document.cookie || "");
      var hasStore = false;
      try { hasStore = window.localStorage.getItem(IGNORE_KEY) === "1"; } catch (_) {}
      if (hasCookie && !hasStore) {
        try { window.localStorage.setItem(IGNORE_KEY, "1"); } catch (_) {}
      }
      return hasCookie || hasStore;
    } catch (_) {
      return false;
    }
  }

  function sendPulse(ev, includeRef) {
    try {
      if (isOwnerIgnored()) return;
      if (window.location.protocol !== "https:") return;
      if (!/(^|\.)eunofield\.com$/.test(window.location.hostname)) return;
      if (!navigator.sendBeacon) return;
      var payload = {
        s: PULSE_SITE,
        p: window.location.pathname || "/",
        l: currentLang(),
        e: ev
      };
      if (includeRef && document.referrer) {
        try { payload.r = new URL(document.referrer).hostname; } catch (_) {}
      }
      navigator.sendBeacon(PULSE_URL, JSON.stringify(payload));
    } catch (_) {}
  }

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
    var panel = overlay.querySelector(".ef-qr-pay-panel");
    var btns = overlay.querySelectorAll(".ef-qr-amount");
    for (var i = 0; i < btns.length; i++) {
      var active = !!tier && Number(btns[i].getAttribute("data-amount")) === tier.amount;
      btns[i].classList.toggle("is-active", active);
      btns[i].setAttribute("aria-pressed", active ? "true" : "false");
    }
    if (!tier || currentLang() !== "zh") {
      if (panel) panel.classList.remove("is-open");
      return;
    }
    var t = COPY.zh;
    var img = overlay.querySelector(".ef-qr-img");
    if (img) {
      img.src = qrBase + "afdian-qr-" + tier.amount + ".svg?v=" + VERSION;
      img.alt = "Eunofield 晴旷之野 ¥" + tier.amount + " 爱发电二维码";
    }
    overlay.querySelector(".ef-qr-pay-hint").textContent = t.payHint(tier);
    overlay.querySelector(".ef-qr-pay-meta").textContent = t.payMeta;
    overlay.querySelector(".ef-qr-btn").href = orderUrl(tier);
    if (panel) panel.classList.add("is-open");
  }

  function setSupportDesc(el, t) {
    el.textContent = "";
    el.appendChild(document.createTextNode(t.supportDescPrefix));
    var a = document.createElement("a");
    a.href = HOME_URL;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.setAttribute("data-no-qr", "1");
    a.textContent = t.brandText;
    el.appendChild(a);
    el.appendChild(document.createTextNode(t.supportDescSuffix));
  }

  function syncCopy() {
    if (!overlay) return;
    var lang = currentLang();
    var t = COPY[lang];
    var isShare = currentMode === "share";

    overlay.setAttribute("aria-label", isShare ? t.shareTitle : t.dialogLabel);
    overlay.querySelector(".ef-qr-title").textContent = isShare ? t.shareTitle : t.title;
    overlay.querySelector(".ef-qr-close").setAttribute("aria-label", t.closeLabel);

    overlay.querySelector('[data-pane="share"]').hidden = !isShare;
    overlay.querySelector('[data-pane="support"]').hidden = isShare;

    overlay.querySelector('[data-ss="shareDesc"]').textContent = t.shareDesc;
    overlay.querySelector('[data-ss="blurbLabel"]').textContent = t.blurbLabel;
    overlay.querySelector('[data-ss="blurb"]').textContent = t.blurb;
    var copyBtn = overlay.querySelector(".ef-qr-copy-btn");
    if (copyBtn && !copyBtn.classList.contains("is-copied")) copyBtn.textContent = t.copyBtn;

    overlay.querySelector('[data-ss="extraTitle"]').textContent = t.extraTitle;
    overlay.querySelector('[data-ss="extraDesc"]').textContent = t.extraDesc;
    overlay.querySelector(".ef-qr-action-btn").textContent = t.extraBtn;
    overlay.querySelector(".ef-qr-action-hint").textContent = t.extraHint;

    overlay.querySelector('[data-ss="supportTitle"]').textContent = t.supportTitle;
    setSupportDesc(overlay.querySelector('[data-ss="supportDesc"]'), t);

    var zhBox = overlay.querySelector('[data-ef-lang-box="zh"]');
    var enBox = overlay.querySelector('[data-ef-lang-box="en"]');
    zhBox.hidden = lang !== "zh";
    enBox.hidden = lang === "zh";

    if (lang === "zh") {
      overlay.querySelector('[data-ss="supportPickHint"]').textContent = t.supportPickHint;
      overlay.querySelector(".ef-qr-amounts").setAttribute("aria-label", t.amountGroup);
      var otherLink = overlay.querySelector(".ef-qr-other-link");
      otherLink.textContent = t.otherLink;
      otherLink.href = SUPPORT_URL + "?lang=zh";
      overlay.querySelector(".ef-qr-kofi-link").textContent = t.kofiLink;
      overlay.querySelector(".ef-qr-btn").textContent = t.openBtn;
      overlay.querySelector(".ef-qr-pay-meta").textContent = t.payMeta;
      if (selected) overlay.querySelector(".ef-qr-pay-hint").textContent = t.payHint(selected);
    } else {
      overlay.querySelector('[data-ss="enStatus"]').textContent = t.enStatus;
      overlay.querySelector('[data-ss="enKofiBtn"]').textContent = t.enKofiBtn;
      overlay.querySelector('[data-ss="enAltPrefix"]').textContent = t.enAltPrefix;
      var enAltLink = overlay.querySelector('[data-ss="enAltLink"]');
      enAltLink.textContent = t.enAltLink;
      enAltLink.href = ITEM_URL;
      select(null);
    }
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.className = "ef-qr-sr-copy";
    ta.setAttribute("readonly", "");
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      done();
    } catch (_) {}
    document.body.removeChild(ta);
  }

  function copyBlurb() {
    if (!overlay) return;
    sendPulse("share_copy");
    var t = COPY[currentLang()];
    var btn = overlay.querySelector(".ef-qr-copy-btn");
    var done = function () {
      if (!btn) return;
      btn.textContent = t.copiedBtn;
      btn.classList.add("is-copied");
      if (copyTimer) clearTimeout(copyTimer);
      copyTimer = setTimeout(function () {
        btn.textContent = COPY[currentLang()].copyBtn;
        btn.classList.remove("is-copied");
      }, 2400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(t.blurb).then(done).catch(function () {
        fallbackCopy(t.blurb, done);
      });
    } else {
      fallbackCopy(t.blurb, done);
    }
  }

  function build() {
    overlay = document.createElement("div");
    overlay.className = "ef-qr-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");

    var amountsHtml = TIERS.map(function (t) {
      return '<button type="button" class="ef-qr-amount" data-amount="' + t.amount +
        '" aria-pressed="false">¥' + t.amount + "</button>";
    }).join("");

    overlay.innerHTML =
      '<div class="ef-qr-card">' +
      '<button type="button" class="ef-qr-close" aria-label="Close">&times;</button>' +
      '<h2 class="ef-qr-title"></h2>' +
      '<div data-pane="share">' +
      '<p class="ef-qr-sub" data-ss="shareDesc"></p>' +
      '<div class="ef-qr-sec-head">' +
      '<span class="ef-qr-blurb-label" data-ss="blurbLabel"></span>' +
      '<button type="button" class="ef-qr-copy-btn"></button>' +
      "</div>" +
      '<div class="ef-qr-blurb" data-ss="blurb"></div>' +
      "</div>" +
      '<div data-pane="support">' +
      '<h3 class="ef-qr-sec-title" data-ss="extraTitle"></h3>' +
      '<p class="ef-qr-sub" data-ss="extraDesc"></p>' +
      '<div class="ef-qr-action-row">' +
      '<a class="ef-qr-action-btn" data-no-qr="1" target="_blank" rel="noopener noreferrer" href="' + GITHUB_URL + '"></a>' +
      "</div>" +
      '<p class="ef-qr-action-hint"></p>' +
      '<div class="ef-qr-divider" aria-hidden="true"></div>' +
      '<h3 class="ef-qr-sec-title" data-ss="supportTitle"></h3>' +
      '<p class="ef-qr-sub" data-ss="supportDesc"></p>' +
      '<div data-ef-lang-box="zh">' +
      '<p class="ef-qr-sub ef-qr-pick-hint" data-ss="supportPickHint"></p>' +
      '<div class="ef-qr-amounts" role="group">' + amountsHtml + "</div>" +
      '<p class="ef-qr-other-row"><a class="ef-qr-other-link" data-no-qr="1" target="_blank" rel="noopener noreferrer"></a></p>' +
      '<p class="ef-qr-other-row"><a class="ef-qr-other-link ef-qr-kofi-link" data-no-qr="1" target="_blank" rel="noopener noreferrer" href="https://ko-fi.com/eunofield"></a></p>' +
      '<div class="ef-qr-pay-panel">' +
      '<img class="ef-qr-img" width="136" height="136" alt="">' +
      '<div class="ef-qr-pay-body">' +
      '<p class="ef-qr-pay-hint"></p>' +
      '<a class="ef-qr-btn" data-no-qr="1" target="_blank" rel="noopener noreferrer"></a>' +
      '<p class="ef-qr-pay-meta"></p>' +
      "</div>" +
      "</div>" +
      "</div>" +
      '<div data-ef-lang-box="en" hidden>' +
      '<p class="ef-qr-sub" data-ss="enStatus"></p>' +
      '<p class="ef-qr-en-kofi"><a class="ef-qr-btn" data-no-qr="1" data-ss="enKofiBtn" target="_blank" rel="noopener noreferrer" href="https://ko-fi.com/eunofield"></a></p>' +
      '<p class="ef-qr-en-alt"><span data-ss="enAltPrefix"></span><a data-no-qr="1" data-ss="enAltLink" target="_blank" rel="noopener noreferrer"></a></p>' +
      "</div>" +
      "</div>" +
      "</div>";

    overlay.addEventListener("click", function (e) {
      if (e.target.closest && e.target.closest(".ef-qr-copy-btn")) {
        copyBlurb();
        return;
      }
      var amt = e.target.closest && e.target.closest(".ef-qr-amount");
      if (amt) {
        var n = Number(amt.getAttribute("data-amount"));
        if (selected && selected.amount === n) {
          select(null);
          return;
        }
        for (var i = 0; i < TIERS.length; i++) {
          if (TIERS[i].amount === n) {
            select(TIERS[i]);
            sendPulse("tier_click");
          }
        }
        return;
      }
      if (e.target.closest && e.target.closest(".ef-qr-action-btn")) {
        sendPulse("github_click");
        return;
      }
      if (e.target.closest && (e.target.closest(".ef-qr-kofi-link") || e.target.closest('[data-ss="enKofiBtn"]'))) {
        sendPulse("kofi_out");
        return;
      }
      if (e.target.closest && (e.target.closest(".ef-qr-btn") || e.target.closest('[data-ss="enAltLink"]'))) {
        sendPulse("afdian_out");
        return;
      }
      if (e.target === overlay || e.target.closest(".ef-qr-close")) close();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
    document.body.appendChild(overlay);
    syncCopy();
    select(null);
  }

  function open(mode) {
    currentMode = mode === "share" ? "share" : "support";
    if (!overlay) build();
    else syncCopy();
    select(null);
    overlay.classList.add("is-open");
    if (currentMode === "support") sendPulse("support_open");
    var c = overlay.querySelector(".ef-qr-close");
    if (c) c.focus();
  }

  function close() {
    if (overlay) overlay.classList.remove("is-open");
  }

  syncIgnoreParam();
  window.setTimeout(function () { sendPulse("pv", true); }, 0);

  document.addEventListener("click", function (e) {
    var shareEl = e.target.closest && e.target.closest("[data-open-share]");
    if (shareEl) {
      e.preventDefault();
      e.stopPropagation();
      open("share");
      return;
    }
    var a = e.target.closest && e.target.closest("a, [data-open-support]");
    if (!a || a.hasAttribute("data-no-qr")) return;
    var href = a.href || a.getAttribute("href") || "";
    if (
      a.hasAttribute("data-open-support") ||
      href.indexOf("eunofield.com/support") !== -1 ||
      href.indexOf("afdian.com/a/eunofield") !== -1 ||
      href.indexOf("afdian.com/item/") !== -1
    ) {
      e.preventDefault();
      e.stopPropagation();
      open("support");
    }
  }, true);
})();
