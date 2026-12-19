(function(){
  'use strict';
  var PAGE_SIZE=25;
  function el(id){return document.getElementById(id);}
  function clear(node){while(node.firstChild)node.removeChild(node.firstChild);}
  function renderPagination(nav,page,totalPages,onPage){
    clear(nav);
    if(totalPages<=1)return;
    function btn(label,p,disabled,current){
      var b=document.createElement('button'); b.type='button'; b.textContent=label;
      if(disabled)b.disabled=true; if(current)b.setAttribute('aria-current','page');
      b.addEventListener('click',function(){if(!disabled)onPage(p);}); return b;
    }
    nav.appendChild(btn('Previous',page-1,page<=1,false));
    var start=Math.max(1,page-2), end=Math.min(totalPages,page+2);
    if(start>1){nav.appendChild(btn('1',1,false,page===1)); if(start>2){var s=document.createElement('span');s.textContent='…';nav.appendChild(s);}}
    for(var p=start;p<=end;p++)nav.appendChild(btn(String(p),p,false,p===page));
    if(end<totalPages){if(end<totalPages-1){var e=document.createElement('span');e.textContent='…';nav.appendChild(e);}nav.appendChild(btn(String(totalPages),totalPages,false,page===totalPages));}
    nav.appendChild(btn('Next',page+1,page>=totalPages,false));
    var span=document.createElement('span');span.className='muted';span.textContent='Page '+page+' of '+totalPages;nav.appendChild(span);
  }
  function resultItem(item){
    var li=document.createElement('li');
    var a=document.createElement('a');a.href=item.url||('#');a.textContent=item.title||item.id||'Untitled';
    li.appendChild(a);
    var meta=document.createElement('span');meta.className='result-meta';
    var bits=[];if(item.accession)bits.push('Accession '+item.accession);if(item.department)bits.push(item.department);if(!item.accession&&!item.department&&item.id)bits.push('ID '+item.id);
    meta.textContent=bits.join(' · ');li.appendChild(meta);return li;
  }
  function initSearch(){
    var form=el('search-form'), input=el('q'), status=el('search-status'), results=el('results'), nav=el('pagination');
    if(!form)return; var data=null, filtered=[], page=1, timer=null;
    function updateUrl(q){try{var u=new URL(location.href);if(q)u.searchParams.set('q',q);else u.searchParams.delete('q');history.replaceState(null,'',u);}catch(e){}}
    function apply(){
      var q=(input.value||'').trim().toLowerCase();
      filtered=!q?data:data.filter(function(x){return ((x.title||'')+' '+(x.accession||'')+' '+(x.department||'')).toLowerCase().indexOf(q)!==-1;});
      page=1; render();
    }
    function render(){
      var totalPages=Math.max(1,Math.ceil(filtered.length/PAGE_SIZE));if(page>totalPages)page=totalPages;
      clear(results);
      var start=(page-1)*PAGE_SIZE, slice=filtered.slice(start,start+PAGE_SIZE);
      for(var i=0;i<slice.length;i++)results.appendChild(resultItem(slice[i]));
      status.textContent=filtered.length.toLocaleString()+' result'+(filtered.length===1?'':'s')+(input.value.trim()?' for “'+input.value.trim()+'”':'')+(filtered.length?' · showing '+(start+1)+'–'+Math.min(start+PAGE_SIZE,filtered.length):'');
      if(!slice.length){var p=document.createElement('p');p.className='muted';p.textContent='No matching objects in the static index. Try a broader term.';results.appendChild(p);}
      renderPagination(nav,page,totalPages,function(p){page=p;render();results.scrollIntoView({behavior:'smooth',block:'start'});});
    }
    form.addEventListener('submit',function(e){e.preventDefault();updateUrl(input.value.trim());apply();});
    input.addEventListener('input',function(){clearTimeout(timer);timer=setTimeout(function(){updateUrl(input.value.trim());apply();},140);});
    var initial=new URLSearchParams(location.search).get('q')||'';if(initial)input.value=initial;
    status.textContent='Loading static search index…';
    fetch('/search-data/objects.json').then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json();}).then(function(json){data=json;apply();}).catch(function(err){status.textContent='Search index unavailable: '+err.message;});
  }
  function initListing(){
    var root=el('listing');if(!root)return;var status=el('listing-status'),list=el('listing-items'),nav=el('listing-pagination');var data=[],page=1,kind=root.getAttribute('data-kind')||'records';
    function render(){
      var totalPages=Math.max(1,Math.ceil(data.length/PAGE_SIZE));if(page>totalPages)page=totalPages;clear(list);
      var start=(page-1)*PAGE_SIZE,slice=data.slice(start,start+PAGE_SIZE);
      for(var i=0;i<slice.length;i++)list.appendChild(resultItem(slice[i]));
      status.textContent=data.length.toLocaleString()+' '+kind.toLowerCase()+' · showing '+(data.length?start+1:0)+'–'+Math.min(start+PAGE_SIZE,data.length);
      renderPagination(nav,page,totalPages,function(p){page=p;render();window.scrollTo({top:0,behavior:'smooth'});});
    }
    fetch(root.getAttribute('data-endpoint')).then(function(r){if(!r.ok)throw new Error('HTTP '+r.status);return r.json();}).then(function(json){data=json;render();}).catch(function(err){status.textContent='Index unavailable: '+err.message;});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){initSearch();initListing();});else{initSearch();initListing();}
})();
