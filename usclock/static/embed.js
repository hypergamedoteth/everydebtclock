(function () {
  var C = JSON.parse(document.getElementById("c").textContent);
  var v = document.getElementById("v");
  var r = document.getElementById("r");
  var perPerson = document.getElementById("per-person");
  var perPersonLabel = document.getElementById("per-person-label");
  var headroom = document.getElementById("headroom");
  var headroomLabel = document.getElementById("headroom-label");
  var addedToday = document.getElementById("added-today");
  var addedTodayLabel = document.getElementById("added-today-label");
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var nf = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  var nf2 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });
  var nf4 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 4, maximumFractionDigits: 4 });
  var population = Number(C.population);
  function value(now) {
    if (C.held || now <= C.t0) return Number(C.base);
    return Number(C.base) + Number(C.rate) * (now - C.t0);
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
    if (v) v.textContent = nf.format(total);
    var rate = C.held ? 0 : Number(C.rate);
    if (r) r.textContent = (rate >= 0 ? "+" : "−") + nf2.format(Math.abs(rate)) + "/sec";
    if (perPerson && population > 0) {
      perPerson.textContent = nf4.format(total / population);
      if (perPersonLabel) perPersonLabel.textContent = "Per person · live estimate";
    }
    if (headroom) {
      var left = Number(C.headroom);
      if (!C.held && now > C.t0) left -= Number(C.rate) * (now - C.t0);
      if (left < 0) left = 0;
      headroom.textContent = left <= 0 ? "At the limit (estimate)" : nf.format(left);
      if (headroomLabel) headroomLabel.textContent = "Debt-limit room left · Estimate";
    }
    if (addedToday) {
      addedToday.textContent = nf.format(Number(C.rate) * secondsSinceMidnightCT(nowMs));
      if (addedTodayLabel) addedTodayLabel.textContent = "Added since midnight CT · Estimate";
    }
  }
  paint();
  if (!reduce) {
    (function loop() { paint(); requestAnimationFrame(loop); })();
    setInterval(paint, 250);
  } else {
    setInterval(paint, 1000);
  }
  document.addEventListener("visibilitychange", paint);
  window.addEventListener("pageshow", paint);
})();
