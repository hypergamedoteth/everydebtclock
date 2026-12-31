(function(){
  var nodes=document.querySelectorAll('[data-everydebtclock="us"]');
  if(!nodes.length)return;
  nodes.forEach(function(el){
    var f=document.createElement('iframe');
    f.src='https://everydebtclock.com/embed/us/';
    f.title='US National Debt Ticker';
    f.width='100%'; f.height='560'; f.style.border='0'; f.style.maxWidth='100%'; f.loading='lazy';
    el.appendChild(f);
  });
})();
