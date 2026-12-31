(function () {
  var root = document.documentElement;
  var stored = null;
  try { stored = localStorage.getItem("edc.theme"); } catch (e) {}
  var forced = new URLSearchParams(location.search).get("theme");
  if (forced === "light" || (!forced && (stored === "light" || (!stored && window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches)))) {
    root.classList.add("light");
  }
  if (forced === "dark") root.classList.remove("light");
  var btn = document.getElementById("theme");
  var themeColor = document.querySelector('meta[name="theme-color"]');
  function syncThemeButton() {
    var light = root.classList.contains("light");
    if (btn) {
      btn.textContent = light ? "Dark mode" : "Light mode";
      btn.setAttribute("aria-pressed", light ? "true" : "false");
      btn.setAttribute("aria-label", light ? "Switch to dark mode" : "Switch to light mode");
    }
    if (themeColor) themeColor.setAttribute("content", light ? "#f6f1e7" : "#0c0b0a");
  }
  syncThemeButton();
  if (btn) {
    btn.addEventListener("click", function () {
      root.classList.toggle("light");
      try { localStorage.setItem("edc.theme", root.classList.contains("light") ? "light" : "dark"); } catch (e) {}
      syncThemeButton();
    });
  }

  var preview = document.getElementById("embed-preview");
  var box = document.getElementById("embed-code");
  var copy = document.getElementById("copy-embed");
  var choicesEl = document.getElementById("embed-choices");
  var choices = choicesEl ? JSON.parse(choicesEl.textContent) : null;
  var themeBtns = document.querySelectorAll("[data-embed-theme]");
  var choiceBtns = document.querySelectorAll("[data-embed-choice]");
  var currentChoice = "all";
  var currentTheme = "dark";
  function applyEmbed() {
    if (!choices || !choices[currentChoice]) return;
    var item = choices[currentChoice];
    var light = currentTheme === "light";
    if (preview) {
      preview.src = light ? item.lightSrc : item.darkSrc;
      preview.height = item.height;
    }
    if (box) box.value = light ? item.lightCode : item.darkCode;
    themeBtns.forEach(function (el) {
      var on = el.getAttribute("data-embed-theme") === currentTheme;
      el.setAttribute("aria-pressed", on ? "true" : "false");
    });
    choiceBtns.forEach(function (el) {
      var on = el.getAttribute("data-embed-choice") === currentChoice;
      el.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  themeBtns.forEach(function (el) {
    el.addEventListener("click", function () {
      currentTheme = el.getAttribute("data-embed-theme") === "light" ? "light" : "dark";
      applyEmbed();
    });
  });
  choiceBtns.forEach(function (el) {
    el.addEventListener("click", function () {
      currentChoice = el.getAttribute("data-embed-choice") || "all";
      applyEmbed();
    });
  });
  if (copy && box) {
    var copyTimer = null;
    copy.addEventListener("click", function () {
      var done = function () {
        copy.textContent = "Copied!";
        if (copyTimer) clearTimeout(copyTimer);
        copyTimer = setTimeout(function () { copy.textContent = "Copy embed code"; }, 1400);
      };
      var fail = function () {
        box.focus();
        box.select();
        try { document.execCommand("copy"); } catch (e) {}
        done();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(box.value).then(done, fail);
      else fail();
    });
  }

  var dataEl = document.getElementById("clock-data");
  if (!dataEl) return;
  var C = JSON.parse(dataEl.textContent);
  var live = document.getElementById("live");
  var perPerson = document.getElementById("per-person");
  var perPersonLabel = document.getElementById("per-person-label");
  var headroom = document.getElementById("headroom");
  var headroomLabel = document.getElementById("headroom-label");
  var addedToday = document.getElementById("added-today");
  var addedTodayLabel = document.getElementById("added-today-label");
  var notice = document.getElementById("stale-notice");
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var nf = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  var nf4 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 4, maximumFractionDigits: 4 });
  var population = Number(C.census_population_official);

  function value(now) {
    if (C.held_at_debt_limit || now <= C.t0) return Number(C.total_debt_official);
    return Number(C.total_debt_official) + Number(C.rate_per_second) * (now - C.t0);
  }
  function secondsSinceMidnightCT(nowMs) {
    var parts = new Intl.DateTimeFormat("en-US", {
      timeZone: "America/Chicago",
      hourCycle: "h23",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit"
    }).formatToParts(new Date(nowMs));
    var map = {};
    parts.forEach(function (part) { map[part.type] = part.value; });
    return Number(map.hour) * 3600 + Number(map.minute) * 60 + Number(map.second) + (nowMs % 1000) / 1000;
  }
  function paint() {
    var nowMs = Date.now();
    var now = nowMs / 1000;
    var total = value(now);
    if (live) live.textContent = nf.format(total);
    if (perPerson && population > 0) {
      perPerson.textContent = nf4.format(total / population);
      if (perPersonLabel) perPersonLabel.textContent = "Per person · live estimate";
    }
    if (headroom) {
      var left = Number(C.debt_limit_headroom);
      if (!C.held_at_debt_limit && now > C.t0) left -= Number(C.rate_per_second) * (now - C.t0);
      if (left < 0) left = 0;
      headroom.textContent = left <= 0 ? "At the limit (estimate)" : nf.format(left);
      if (headroomLabel) headroomLabel.textContent = "Debt-limit room left · Estimate";
    }
    if (addedToday) {
      addedToday.textContent = nf.format(Number(C.rate_per_second) * secondsSinceMidnightCT(nowMs));
      if (addedTodayLabel) addedTodayLabel.textContent = "Added since midnight CT · Estimate";
    }
  }
  function startClock() {
    paint();
    if (reduce) {
      setInterval(paint, 1000);
      return;
    }
    (function loop() {
      paint();
      requestAnimationFrame(loop);
    })();
    // Mobile Safari can pause animation frames; keep the three cards moving anyway.
    setInterval(paint, 250);
  }
  startClock();
  document.addEventListener("visibilitychange", paint);
  window.addEventListener("pageshow", paint);

  function holidays(y) {
    function nth(m, n) { var d = new Date(Date.UTC(y, m, 1)); d.setUTCDate(1 + ((1 - d.getUTCDay() + 7) % 7) + 7 * (n - 1)); return d.toISOString().slice(0, 10); }
    function lastMon(m) { var d = new Date(Date.UTC(y, m + 1, 0)); d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7)); return d.toISOString().slice(0, 10); }
    function obs(iso) { var d = new Date(iso + "T00:00:00Z"); var w = d.getUTCDay(); if (w === 6) d.setUTCDate(d.getUTCDate() - 1); if (w === 0) d.setUTCDate(d.getUTCDate() + 1); return d.toISOString().slice(0, 10); }
    function nthThuNov() { var d = new Date(Date.UTC(y, 10, 1)); d.setUTCDate(1 + ((4 - d.getUTCDay() + 7) % 7) + 21); return d.toISOString().slice(0, 10); }
    return [nth(0, 3), nth(1, 3), lastMon(4), nth(8, 1), nth(9, 2), nthThuNov(), obs(y + "-01-01"), obs(y + "-06-19"), obs(y + "-07-04"), obs(y + "-11-11"), obs(y + "-12-25")];
  }
  function isBday(iso) {
    var d = new Date(iso + "T00:00:00Z");
    var w = d.getUTCDay();
    if (w === 0 || w === 6) return false;
    var y = d.getUTCFullYear();
    return holidays(y).indexOf(iso) < 0 && holidays(y + 1).indexOf(iso) < 0;
  }
  function day(iso) {
    return iso ? String(iso).slice(0, 10) : "";
  }
  function bdayBehind(site, newest) {
    site = day(site);
    newest = day(newest);
    if (!site || !newest || newest <= site) return false;
    var d = new Date(site + "T00:00:00Z");
    var n = 0;
    while (d.toISOString().slice(0, 10) < newest) {
      d.setUTCDate(d.getUTCDate() + 1);
      var iso = d.toISOString().slice(0, 10);
      if (isBday(iso) && iso <= newest) n += 1;
      if (n >= 1) return true;
    }
    return false;
  }
  function showStale(treasuryDate) {
    if (!notice) return;
    var behind = bdayBehind(C.treasury_record_date, treasuryDate);
    if (behind) {
      notice.hidden = false;
      notice.textContent = "Update pending: Treasury has published a newer figure than this page. The official amount below is still the last figure this clock stored, with its real date.";
    } else if (!C.stale) {
      notice.hidden = true;
    }
  }
  if (C.stale) showStale(C.treasury_latest_seen || C.treasury_record_date);

  fetch("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=1&fields=record_date", { headers: { Accept: "application/json" } })
    .then(function (r) { return r.json(); })
    .then(function (j) {
      var latest = j && j.data && j.data[0] && j.data[0].record_date;
      if (latest) showStale(latest);
    })
    .catch(function () {});
})();
