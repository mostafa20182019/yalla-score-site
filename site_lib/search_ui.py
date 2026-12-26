# -*- coding: utf-8 -*-
"""The header's search button, on every page (2026-12-26, the designer's
review of 12-25, item 29): the search lived only in the home page's filter
box, so a reader on an article or a club page had no way to look a club, a
competition, a pair's meetings or a player up.

One button beside the header's other round buttons (.head-bell), [hidden]
until the script runs. A tap opens a box under the header; the names come
from the same /search.json the home page's box reads (site_pages/search.py),
fetched once on the first opening - a page that is never searched pays
nothing but the button. The box itself is made by the script, so it adds no
markup to the 16,000 pages.

Matching is the home page's (matches_js.html sPaint): the letters are
normalised the same way, and a name that starts with the words typed - or
has a word that does - comes first.
"""

BUTTON = ('<button type="button" class="srch-btn head-bell" hidden aria-haspopup="dialog" aria-expanded="false" '
          'aria-label="بحث" title="بحث"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
          'stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg></button>')

JS = """<script>
(function(){
  var b=document.querySelector('.srch-btn'); if(!b||!window.fetch) return;
  var KIND=['نادٍ','بطولة','مواجهات','لاعب'], MAX=8, idx=null, asked=false, pop=null, inp=null, list=null, note=null;
  function norm(t){ return (t||'').replace(/[أإآ]/g,'ا').replace(/ة/g,'ه').replace(/ى/g,'ي').toLowerCase().replace(/ +/g,' ').trim(); }
  function load(){
    if(asked) return; asked=true;
    fetch('/search.json').then(function(r){ return r.ok?r.json():null; }).then(function(j){
      if(!j||!j.length){ asked=false; return; }
      idx=j.map(function(x){ return [norm(x[1]),x]; });
      paint();
    }).catch(function(){ asked=false; });
  }
  function paint(){
    var q=norm(inp.value); list.textContent='';
    if(q.length<2){ note.hidden=false; note.textContent='اكتب حرفين على الأقل: نادٍ أو بطولة أو لاعب.'; return; }
    if(!idx){ note.hidden=false; note.textContent='جارٍ التحميل…'; return; }
    var first=[], rest=[];
    for(var i=0;i<idx.length&&first.length<MAX;i++){
      var p=idx[i][0].indexOf(q);
      if(p===0||(' '+idx[i][0]).indexOf(' '+q)>=0) first.push(idx[i][1]); else if(p>0&&rest.length<MAX) rest.push(idx[i][1]);
    }
    var hits=first.concat(rest).slice(0,MAX);
    hits.forEach(function(x){
      var a=document.createElement('a'), n=document.createElement('b'), s=document.createElement('span');
      a.href=x[2]; a.className='mf-hit'; n.textContent=x[1];
      s.textContent=KIND[x[0]]+(x[3]?' · '+x[3]:'');
      a.appendChild(n); a.appendChild(s); list.appendChild(a);
    });
    note.hidden=!!hits.length; if(!hits.length) note.textContent='لا نتائج بهذا الاسم.';
  }
  function make(){
    pop=document.createElement('div'); pop.className='srch-pop'; pop.hidden=true;
    pop.setAttribute('role','dialog'); pop.setAttribute('aria-label','بحث في الموقع');
    var box=document.createElement('div'); box.className='srch-box';
    inp=document.createElement('input'); inp.type='search'; inp.className='srch-q'; inp.autocomplete='off';
    inp.placeholder='ابحث عن نادٍ أو بطولة أو لاعب'; inp.setAttribute('aria-label','بحث في الموقع'); inp.enterKeyHint='search';
    note=document.createElement('p'); note.className='srch-note';
    list=document.createElement('div'); list.className='srch-hits';
    box.appendChild(inp); box.appendChild(note); box.appendChild(list); pop.appendChild(box);
    var h=document.querySelector('.site-head'); h.parentNode.insertBefore(pop,h.nextSibling);
    inp.addEventListener('input',paint);
    inp.addEventListener('keydown',function(e){
      if(e.key==='Enter'){ var a=list.querySelector('a'); if(a){ e.preventDefault(); location.href=a.href; } }
    });
    pop.addEventListener('click',function(e){ if(e.target===pop) shut(); });
  }
  function open(){
    if(!pop) make();
    pop.hidden=false; b.setAttribute('aria-expanded','true'); b.classList.add('is-on');
    load(); paint(); inp.focus();
  }
  function shut(){ if(!pop||pop.hidden) return; pop.hidden=true; b.setAttribute('aria-expanded','false'); b.classList.remove('is-on'); }
  b.hidden=false;
  b.addEventListener('click',function(){ if(pop&&!pop.hidden){ shut(); b.focus(); } else open(); });
  document.addEventListener('keydown',function(e){ if(e.key==='Escape'&&pop&&!pop.hidden){ shut(); b.focus(); } });
})();
</script>"""

CSS = """/* ---- the header's search, on every page (2026-12-26, site_lib/search_ui.py):
   the button is a .head-bell; the box drops under the header over a dimmed
   page, and its rows are the home page's hits (.mf-hit) */
.srch-pop{position:fixed;inset:0;z-index:60;background:rgba(15,23,42,.45);padding:66px 12px 0}
.srch-pop[hidden]{display:none}
.srch-box{max-width:560px;margin:0 auto;background:var(--card,#fff);border-radius:14px;box-shadow:0 12px 34px rgba(15,23,42,.28);padding:12px;max-height:calc(100dvh - 90px);overflow:auto}
.srch-q{width:100%;box-sizing:border-box;font:inherit;font-size:1rem;font-weight:700;padding:12px 14px;border:2px solid var(--green-d);border-radius:10px;background:var(--card,#fff);color:var(--ink);outline:0}
.srch-note{margin:10px 4px 2px;color:var(--muted);font-size:.86rem}
.srch-hits{margin-top:8px}
.srch-hits .mf-hit{border-radius:8px;padding:12px 10px}
@media(max-width:760px){.srch-pop{padding-top:58px}}
/* six round buttons beside the logo on a narrow phone: a little smaller, so the row never wraps */
@media(max-width:380px){
  .head-bell,.head-social .nf-fb,.head-social .nf-tg{width:30px;height:30px}
  .head-bell svg,.head-social svg{width:16px;height:16px}
  .head-social{gap:5px}
  .head-social~.head-bell{margin-inline-start:-21px}
  .brand .logo{height:36px;width:auto}
}
"""
