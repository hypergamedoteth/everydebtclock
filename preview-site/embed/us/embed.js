(function () {
  var C = JSON.parse(document.getElementById("c").textContent);
  var v = document.getElementById("v");
  var r = document.getElementById("r");
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var nf = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
  var nf2 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });
  function value(now) {
    if (C.held || now <= C.t0) return Number(C.base);
    return Number(C.base) + Number(C.rate) * (now - C.t0);
  }
  function paint() {
    var now = Date.now() / 1000;
    v.textContent = nf.format(value(now));
    var rate = C.held ? 0 : Number(C.rate);
    r.textContent = (rate >= 0 ? "+" : "−") + nf2.format(Math.abs(rate)) + "/sec";
  }
  paint();
  if (!reduce) (function loop() { paint(); requestAnimationFrame(loop); })();
  else setInterval(paint, 1000);
})();
