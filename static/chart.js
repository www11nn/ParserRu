(() => {
const selector=document.getElementById('chart-product'), container=document.getElementById('price-chart');
if(!selector||!container)return;
const rub=n=>n===null?'—':(n/100).toLocaleString('ru-RU',{style:'currency',currency:'RUB'});
const show=(id,v)=>{document.getElementById(id).textContent=v};
function draw(){
 const points=[...document.querySelectorAll('#chart-data span')].filter(p=>p.dataset.product===selector.value).map(p=>({price:Number(p.dataset.price),date:p.dataset.date})).filter(p=>Number.isSafeInteger(p.price)&&p.price>0);
 const target=Number(selector.selectedOptions[0]?.dataset.target)||null;
 const change=document.getElementById('chart-change');
 container.replaceChildren();show('chart-target',rub(target));show('chart-detail','Изменение за весь период');
 if(!points.length){container.textContent='Запустите проверку, чтобы увидеть историю цен.';['chart-current','chart-min','chart-max'].forEach(id=>show(id,'—'));change.textContent='';return;}
 const prices=points.map(p=>p.price),first=prices[0],last=prices.at(-1),lo=Math.min(...prices),hi=Math.max(...prices),pct=(last-first)/first*100;
 show('chart-current',rub(last));show('chart-min',rub(lo));show('chart-max',rub(hi));change.textContent=(pct>0?'+':'')+pct.toFixed(2).replace('.',',')+'%';change.className=pct<0?'negative':pct>0?'positive':'neutral';
 const low=target===null?lo:Math.min(lo,target),high=target===null?hi:Math.max(hi,target),pad=Math.max((high-low)*.15,high*.02,100),min=Math.max(0,low-pad),max=high+pad;
 const left=104,right=688,top=18,bottom=236,x=i=>points.length===1?(left+right)/2:left+i*(right-left)/(points.length-1),y=p=>bottom-(p-min)/(max-min)*(bottom-top);
 function el(tag,attrs,t){const n=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,v));if(t!==undefined)n.textContent=t;return n;}
 const svg=el('svg',{viewBox:'0 0 710 272',role:'img','aria-label':'История стоимости'});
 for(let i=0;i<5;i++){const val=min+(max-min)*i/4;svg.append(el('line',{x1:left,x2:right,y1:y(val),y2:y(val),stroke:'#e5ebe8'}),el('text',{x:left-9,y:y(val)+4,fill:'#829089','font-size':11,'text-anchor':'end'},rub(val)));}
 const coords=points.map((p,i)=>`${x(i)},${y(p.price)}`).join(' ');
 svg.append(el('polygon',{points:`${x(0)},${bottom} ${coords} ${x(points.length-1)},${bottom}`,fill:'#e5f2eb'}));
 if(target!==null)svg.append(el('line',{x1:left,x2:right,y1:y(target),y2:y(target),stroke:'#b58b45','stroke-width':1.5,'stroke-dasharray':'6 5'}));
 svg.append(el('polyline',{points:coords,fill:'none',stroke:'#176b49','stroke-width':2.8,'stroke-linejoin':'round'}));
 points.forEach((p,i)=>{const dot=el('circle',{cx:x(i),cy:y(p.price),r:4.5,fill:'white',stroke:'#176b49','stroke-width':2,tabindex:0});dot.append(el('title',{},p.date+' — '+rub(p.price)));const on=()=>{dot.setAttribute('r',7);show('chart-detail',p.date+' МСК · '+rub(p.price))},off=()=>{dot.setAttribute('r',4.5);show('chart-detail','Изменение за весь период')};dot.addEventListener('mouseenter',on);dot.addEventListener('focus',on);dot.addEventListener('mouseleave',off);dot.addEventListener('blur',off);svg.append(dot);});
 [...new Set([0,Math.floor((points.length-1)/2),points.length-1])].forEach(i=>svg.append(el('text',{x:x(i),y:260,fill:'#829089','font-size':11,'text-anchor':points.length===1?'middle':i===0?'start':i===points.length-1?'end':'middle'},'Проверка '+(i+1))));
 container.append(svg);
}
selector.addEventListener('change',draw);draw();
})();
