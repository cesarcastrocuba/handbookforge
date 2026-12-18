
const grid=document.querySelector('.grid');
if(grid){
 const cards=Array.from(grid.querySelectorAll('.book'));
 // Series order keeps each series in its row (DesignForge DF-DEC-009); a title or date order
 // lays every card out in the one grid.
 const layout=Array.from(grid.children);
 const rows=Array.from(grid.querySelectorAll('.series-row'));
 const home=new Map(cards.map(card=>[card,card.parentElement]));
 const search=document.querySelector('#search');
 const author=document.querySelector('#author');
 const normalize=(value)=>value.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
 const authorsOf=(card)=>(card.dataset.authors||'').split('|').map(name=>name.trim()).filter(Boolean);
 let category='all';
 let authorName='all';
 function update(){
  const sort=document.querySelector('#sort');
  const mode=sort?sort.value:'series';
  const words=search?normalize(search.value).split(/\s+/).filter(Boolean):[];
  const ordered=mode==='series'?cards.slice():cards.slice().sort((a,b)=>mode==='latest'?b.dataset.date.localeCompare(a.dataset.date)||a.dataset.title.localeCompare(b.dataset.title,'en'):mode==='za'?b.dataset.title.localeCompare(a.dataset.title,'en'):a.dataset.title.localeCompare(b.dataset.title,'en'));
  if(mode==='series'){for(const item of layout)grid.append(item);}
  let shown=0;
  for(const card of ordered){
   const text=normalize(card.querySelector('.details').textContent+' '+(card.dataset.authors||''));
   card.hidden=(category!=='all'&&!card.dataset.categories.split(' ').includes(category))||(authorName!=='all'&&!authorsOf(card).includes(authorName))||!words.every(word=>text.includes(word));
   if(!card.hidden)shown++;
   (mode==='series'?home.get(card):grid).append(card);
  }
  for(const row of rows)row.hidden=mode!=='series'||!row.querySelector('.book:not([hidden])');
  document.querySelector('#results').textContent=`Showing ${shown} of ${cards.length} ${cards.length===1?'handbook':'handbooks'}`;
 }
 for(const button of document.querySelectorAll('[data-filter]')){
  button.addEventListener('click',()=>{category=button.dataset.filter;for(const item of document.querySelectorAll('[data-filter]'))item.setAttribute('aria-pressed',String(item===button));update();});
 }
 const sort=document.querySelector('#sort');
 if(sort)sort.addEventListener('change',update);
 if(author)author.addEventListener('change',()=>{authorName=author.value;update();});
 if(search)search.addEventListener('input',update);
 // ?topic=<category> opens the library on that topic (the Examples page's series cards).
 const wanted=new URLSearchParams(location.search).get('topic');
 const preset=wanted&&Array.from(document.querySelectorAll('[data-filter]')).find(item=>item.dataset.filter===wanted);
 if(preset)preset.click();
}
