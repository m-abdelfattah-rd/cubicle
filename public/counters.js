/* Shared home/map/health counter. Feed evidence, not role activity. */
(function(g){
function fmtCounters(c){return c ? c.ran+' دورة · '+c.produced+' مخرَج · '+c.accepted+' مقبول' : 'تعذّر تحميل العدادات';}
g.fmtCounters=fmtCounters;
if(typeof module!=='undefined')module.exports={fmtCounters:fmtCounters};
if(typeof document!=='undefined')fetch('counters.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).then(c=>{document.querySelectorAll('[data-counters]').forEach(e=>{e.textContent=fmtCounters(c)});document.querySelectorAll('[data-counter-defs]').forEach(e=>{e.textContent=Object.values(c.definitions).join(' · ')})}).catch(()=>{document.querySelectorAll('[data-counters]').forEach(e=>e.textContent='تعذّر تحميل العدادات')});
})(typeof window!=='undefined'?window:globalThis);
