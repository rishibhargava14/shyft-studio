/* Dukaan site runtime (~3 KB): analytics beacon, lead + booking forms, lazy map, editor bridge.
   No cookies, no third-party scripts, no fingerprinting. */
(function () {
  // Web fonts load after the page has painted (system fonts first, brand fonts swap in).
  var fontHref = document.documentElement.getAttribute("data-dk-fonts");
  if (fontHref) {
    var addFonts = function () { var l = document.createElement("link"); l.rel = "stylesheet"; l.href = fontHref; document.head.appendChild(l); };
    if (document.readyState === "complete") addFonts(); else window.addEventListener("load", addFonts);
  }
  var cfgEl = document.getElementById("dk-config");
  if (!cfgEl) return;
  var cfg = {};
  try { cfg = JSON.parse(cfgEl.textContent || "{}"); } catch (e) { return; }
  var api = (cfg.api || "").replace(/\/$/, "");
  var base = api + "/public/sites/" + encodeURIComponent(cfg.slug || "");
  var live = cfg.mode === "published" && cfg.slug && api;

  function beacon(type, target) {
    if (!live) return;
    var body = JSON.stringify({ type: type, target: target || null, path: location.pathname });
    try {
      if (navigator.sendBeacon) navigator.sendBeacon(base + "/events", new Blob([body], { type: "text/plain" }));
      else fetch(base + "/events", { method: "POST", body: body, keepalive: true });
    } catch (e) {}
  }

  // ---- editor bridge: taps select sections instead of navigating ----
  if (cfg.mode === "editor") {
    document.addEventListener("click", function (e) {
      var s = e.target.closest && e.target.closest("[data-section-id]");
      if (e.target.closest && e.target.closest("a,button,summary,input,textarea")) e.preventDefault();
      if (s && window.parent !== window) {
        var ph = e.target.closest && e.target.closest("[data-field]");
        mark("is-selected", s);
        window.parent.postMessage({ type: "dk:section", id: s.getAttribute("data-section-id"), field: ph ? ph.getAttribute("data-field") : null }, "*");
      }
    }, true);
    var mark = function (cls, el) {
      document.querySelectorAll("." + cls).forEach(function (n) { n.classList.remove(cls); });
      if (el) el.classList.add(cls);
    };
    window.addEventListener("message", function (e) {
      var d = e.data || {};
      if (d.type !== "dk:highlight" && d.type !== "dk:select") return;
      var el = d.id ? document.querySelector('[data-section-id="' + d.id + '"]') : null;
      mark(d.type === "dk:highlight" ? "is-tour" : "is-selected", el);
      if (el && d.scroll !== false) el.scrollIntoView({ behavior: d.instant ? "auto" : "smooth", block: "center" });
    });
    if (window.parent !== window) window.parent.postMessage({ type: "dk:ready" }, "*");
    return;
  }

  beacon("page_view");

  // ---- gentle scroll-in reveals (skipped when the visitor prefers less motion) ----
  if ("IntersectionObserver" in window && !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches)) {
    var site = document.querySelector(".dk-site");
    if (site) {
      site.classList.add("dk-anim");
      var rio = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) { en.target.classList.add("is-in"); rio.unobserve(en.target); }
        });
      }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
      site.querySelectorAll(".dk-section").forEach(function (s) {
        if (s.classList.contains("dk-s-hero")) return;
        rio.observe(s);
      });
      // anything already on screen at load shows straight away
      window.requestAnimationFrame(function () {
        site.querySelectorAll(".dk-section").forEach(function (s) {
          var r = s.getBoundingClientRect();
          if (r.top < window.innerHeight && r.bottom > 0) { s.classList.add("is-in"); rio.unobserve(s); }
        });
      });
    }
  }

  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("[data-dk-cta]");
    if (a) beacon("cta", a.getAttribute("data-dk-cta"));
  });
  // which sections people actually read: once per section per visit, when half of it is on screen
  if (live && "IntersectionObserver" in window) {
    var seen = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        var id = en.target.getAttribute("data-section-id");
        if (en.isIntersecting && id && !seen[id]) { seen[id] = 1; io.unobserve(en.target); beacon("section_view", id); }
      });
    }, { threshold: 0.5 });
    document.querySelectorAll("[data-section-id]").forEach(function (s) { io.observe(s); });
  }

  // ---- order basket: tap + on menu items, send the whole order on WhatsApp ----
  (function () {
    var rows = document.querySelectorAll(".dk-menu .dk-row");
    if (!rows.length) return;
    var wa = document.querySelector("a.dk-wa-float, a[href^='https://wa.me/']");
    var tel = document.querySelector("a[href^='tel:']");
    var num = "";
    if (wa) { var m = (wa.getAttribute("href") || "").match(/wa\.me\/(\d+)/); if (m) num = m[1]; }
    if (!num && tel) num = (tel.getAttribute("href") || "").replace(/\D/g, "");
    if (num.length === 10) num = "91" + num;
    if (!num) return;
    var hi = (document.documentElement.getAttribute("lang") || "").indexOf("hi") === 0;
    var T = hi ? { add: "जोड़ें", view: "ऑर्डर देखें", title: "आपका ऑर्डर", send: "WhatsApp पर भेजें", name: "आपका नाम", phone: "आपका फ़ोन नंबर", total: "कुल", hello: "नमस्ते! मैं ये ऑर्डर करना चाहता/चाहती हूँ:", empty: "कुछ जोड़ें" }
                 : { add: "Add", view: "View order", title: "Your order", send: "Send order on WhatsApp", name: "Your name", phone: "Your phone number", total: "Total", hello: "Hi! I'd like to order:", empty: "Add something first" };
    var cart = {}; // name -> {price, qty}
    function price(el) { var m = (el.textContent || "").replace(/,/g, "").match(/\d+(?:\.\d+)?/); return m ? parseFloat(m[0]) : null; }
    function money(n) { return "₹" + (Math.round(n * 100) / 100).toLocaleString("en-IN"); }
    var bar = document.createElement("div"); bar.className = "dk-basket"; bar.hidden = true;
    bar.innerHTML = '<button type="button" class="dk-basket-open"><span class="dk-basket-count"></span><span class="dk-basket-label">' + T.view + '</span><span class="dk-basket-total"></span></button>';
    var sheet = document.createElement("div"); sheet.className = "dk-sheet"; sheet.hidden = true; sheet.setAttribute("role", "dialog"); sheet.setAttribute("aria-modal", "true");
    sheet.innerHTML = '<div class="dk-sheet-card"><div class="dk-sheet-head"><h3 class="dk-h3">' + T.title + '</h3><button type="button" class="dk-sheet-close" aria-label="Close">×</button></div><ul class="dk-sheet-list"></ul><div class="dk-sheet-total"><span>' + T.total + '</span><strong></strong></div><input class="dk-sheet-name" placeholder="' + T.name + '" maxlength="60" autocomplete="name"><input class="dk-sheet-phone" placeholder="' + T.phone + '" maxlength="20" inputmode="tel" autocomplete="tel"><a class="dk-btn dk-btn-primary dk-sheet-send" target="_blank" rel="noopener">' + T.send + '</a></div>';
    var host = document.querySelector(".dk-site") || document.body; host.appendChild(bar); host.appendChild(sheet);
    var list = sheet.querySelector(".dk-sheet-list"), nameIn = sheet.querySelector(".dk-sheet-name"), phoneIn = sheet.querySelector(".dk-sheet-phone"), send = sheet.querySelector(".dk-sheet-send");
    function lines() { return Object.keys(cart).map(function (k) { return { name: k, qty: cart[k].qty, price: cart[k].price }; }); }
    function total() { return lines().reduce(function (a, l) { return a + (l.price || 0) * l.qty; }, 0); }
    function count() { return lines().reduce(function (a, l) { return a + l.qty; }, 0); }
    function link() {
      var t = T.hello + "\n" + lines().map(function (l) { return "• " + l.qty + " × " + l.name + (l.price ? " — " + money(l.price * l.qty) : ""); }).join("\n") + "\n" + T.total + ": " + money(total());
      if (nameIn.value.trim()) t += "\n— " + nameIn.value.trim();
      send.href = "https://wa.me/" + num + "?text=" + encodeURIComponent(t);
    }
    function paint() {
      var n = count(); bar.hidden = n === 0 || !sheet.hidden;
      bar.querySelector(".dk-basket-count").textContent = n; bar.querySelector(".dk-basket-total").textContent = money(total());
      rows.forEach(function (r) { var k = r.getAttribute("data-dk-name"), q = cart[k] ? cart[k].qty : 0; r.querySelector(".dk-qty-n").textContent = q; r.classList.toggle("has-qty", q > 0); });
      list.innerHTML = "";
      lines().forEach(function (l) {
        var li = document.createElement("li");
        li.innerHTML = '<span class="dk-sheet-item"></span><span class="dk-stepper"><button type="button" aria-label="-">−</button><b>' + l.qty + '</b><button type="button" aria-label="+">+</button></span>';
        li.querySelector(".dk-sheet-item").textContent = l.name + (l.price ? " · " + money(l.price * l.qty) : "");
        var bs = li.querySelectorAll("button"); bs[0].onclick = function () { change(l.name, -1); }; bs[1].onclick = function () { change(l.name, 1); };
        list.appendChild(li);
      });
      sheet.querySelector(".dk-sheet-total strong").textContent = money(total());
      link();
    }
    function change(name, d, p) {
      var c = cart[name] || (cart[name] = { price: p == null ? null : p, qty: 0 });
      c.qty += d; if (c.qty <= 0) delete cart[name];
      if (d > 0) beacon("cta", "order_add");
      if (!count()) sheet.hidden = true;
      paint();
    }
    rows.forEach(function (r) {
      var nm = r.querySelector(".dk-row-name"); var pr = r.querySelector(".dk-row-price");
      var name = nm ? (nm.firstChild && nm.firstChild.textContent || nm.textContent).trim() : ""; if (!name) return;
      var p = pr ? price(pr) : null; r.setAttribute("data-dk-name", name);
      var w = document.createElement("span"); w.className = "dk-qty";
      w.innerHTML = '<button type="button" class="dk-qty-add">+ ' + T.add + '</button><span class="dk-stepper"><button type="button" class="dk-qty-minus" aria-label="-">−</button><b class="dk-qty-n">0</b><button type="button" class="dk-qty-plus" aria-label="+">+</button></span>';
      r.appendChild(w);
      w.querySelector(".dk-qty-add").onclick = function () { change(name, 1, p); };
      w.querySelector(".dk-qty-plus").onclick = function () { change(name, 1, p); };
      w.querySelector(".dk-qty-minus").onclick = function () { change(name, -1); };
    });
    bar.querySelector("button").onclick = function () { sheet.hidden = false; bar.hidden = true; paint(); };
    sheet.querySelector(".dk-sheet-close").onclick = function () { sheet.hidden = true; paint(); };
    sheet.addEventListener("click", function (e) { if (e.target === sheet) { sheet.hidden = true; paint(); } });
    nameIn.addEventListener("input", link);
    send.addEventListener("click", function (e) {
      var digits = (phoneIn.value || "").replace(/\D/g, "");
      if (live && digits.length < 10) { e.preventDefault(); phoneIn.focus(); phoneIn.classList.add("is-error"); return; }
      beacon("cta", "order_send");
      if (!live) return;
      // also keep the order in the owner's inbox, so nothing depends on the customer pressing send in WhatsApp
      var msg = lines().map(function (l) { return l.qty + " × " + l.name; }).join(", ") + " · " + T.total + " " + money(total());
      try { fetch(base + "/leads", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: "order", name: nameIn.value.trim() || "Customer", phone: phoneIn.value, message: msg.slice(0, 990), website: "" }) }); } catch (err) {}
    });
  })();

  // ---- map: load OpenStreetMap only when asked (keeps the page fast) ----
  document.querySelectorAll("[data-dk-map-show]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var box = btn.closest("[data-dk-map]");
      var lat = parseFloat(box.getAttribute("data-lat")), lng = parseFloat(box.getAttribute("data-lng"));
      var d = 0.006;
      var f = document.createElement("iframe");
      f.title = box.getAttribute("data-label") || "Map";
      f.loading = "lazy";
      f.src = "https://www.openstreetmap.org/export/embed.html?bbox=" + (lng - d) + "," + (lat - d) + "," + (lng + d) + "," + (lat + d) + "&layer=mapnik&marker=" + lat + "," + lng;
      box.appendChild(f);
      btn.remove();
    });
  });

  function labelsOf(el) { try { return JSON.parse(el.getAttribute("data-labels") || "{}"); } catch (e) { return {}; } }

  function submitLead(form, kind, extra) {
    var holder = form.closest("[data-labels]") || form;
    var L = labelsOf(holder);
    var status = form.querySelector(".dk-form-status");
    var fd = new FormData(form);
    var payload = { kind: kind, name: fd.get("name"), phone: fd.get("phone"), message: fd.get("message") || null, website: fd.get("website") || "" };
    for (var k in extra || {}) payload[k] = extra[k];
    var btn = form.querySelector("button[type=submit]");
    if (!live) { status.textContent = L.sent || "OK"; return; }
    btn.disabled = true;
    fetch(base + "/leads", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then(function () { status.textContent = L.sent || "Sent"; form.reset(); beacon("form_submit", kind); })
      .catch(function () { status.textContent = L.error || "Please try again"; btn.disabled = false; });
  }

  document.querySelectorAll("form[data-dk-form='contact'], form[data-dk-form='callback']").forEach(function (form) {
    form.addEventListener("submit", function (e) { e.preventDefault(); submitLead(form, form.getAttribute("data-dk-form")); });
  });

  // ---- booking: owner-defined slots ----
  document.querySelectorAll("[data-dk-booking]").forEach(function (box) {
    var L = labelsOf(box);
    var form = box.querySelector("form");
    var slotsEl = box.querySelector("[data-dk-slots]");
    var chosen = null;
    var open = box.querySelector("[data-dk-cta='booking']");
    if (!open || !form) return;
    open.addEventListener("click", function (e) {
      e.preventDefault();
      form.hidden = false;
      open.hidden = true;
      if (!live) { slotsEl.textContent = L.none || ""; return; }
      fetch(base + "/slots").then(function (r) { return r.json(); }).then(function (slots) {
        slotsEl.innerHTML = "";
        if (!slots.length) { slotsEl.textContent = L.none || ""; return; }
        // pick a service first, then a time: never a wall of buttons
        var services = [];
        slots.forEach(function (s) { if (services.indexOf(s.service) < 0) services.push(s.service); });
        var chips = document.createElement("div"); chips.className = "dk-chips"; chips.setAttribute("role", "tablist");
        var list = document.createElement("div"); list.className = "dk-slotlist";
        slotsEl.appendChild(chips); slotsEl.appendChild(list);
        function show(svc) {
          chosen = null;
          chips.querySelectorAll(".dk-chip").forEach(function (c) { c.setAttribute("aria-selected", String(c.textContent === svc)); });
          list.innerHTML = "";
          slots.filter(function (s) { return s.service === svc; }).slice(0, 12).forEach(function (s) {
            var b = document.createElement("button");
            b.type = "button"; b.className = "dk-slot"; b.setAttribute("role", "radio"); b.setAttribute("aria-checked", "false");
            b.textContent = s.label.replace(svc + " · ", "");
            b.addEventListener("click", function () {
              list.querySelectorAll(".dk-slot").forEach(function (x) { x.setAttribute("aria-checked", "false"); });
              b.setAttribute("aria-checked", "true"); chosen = s;
            });
            list.appendChild(b);
          });
        }
        services.forEach(function (svc, i) {
          var c = document.createElement("button");
          c.type = "button"; c.className = "dk-chip"; c.setAttribute("role", "tab"); c.textContent = svc;
          c.addEventListener("click", function () { show(svc); });
          chips.appendChild(c);
        });
        show(services[0]);
      }).catch(function () { slotsEl.textContent = L.error || ""; });
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!chosen) { form.querySelector(".dk-form-status").textContent = L.pick_slot || ""; return; }
      submitLead(form, "booking", { slot_id: chosen.id, service: chosen.service });
    });
  });
})();
