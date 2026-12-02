import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const html=readFileSync('site/index.html','utf8');
const script=html.match(/<script>([\s\S]*)<\/script>/)[1].replace(/load\(\);$/,'');
const vals={market:'',query:'',type:'',rs:'50',slope:'-.5',dist:'10',base:'25',vol:'2',approach:'5',hold:'10',cost:'.3'};
const nodes=new Map();
const document={getElementById(id){if(!nodes.has(id))nodes.set(id,{value:vals[id]??'',clientWidth:0,clientHeight:0});return nodes.get(id)},querySelector(){return {}}};
const result=new Function('document','window','localStorage','devicePixelRatio',script+`
 $('demo').onclick(); const count=metrics.length; const first=metrics[0];
 const dates=series.KOSPI.map(z=>z.date);const bench=new Map(dates.map((d,i)=>[d,100+i*.001]));
 const a=dates.map(date=>({date,code:'TEST01',name:'TEST',market:'KOSPI',open:100,high:101,low:99,close:100,volume:1000}));
 for(let j=220;j<239;j++){a[j].close=100+(j-220)*.05;a[j].high=a[j].close+.1;}
 a[239]={...a[239],open:101,close:103,high:103.3,low:101,volume:3000};
 a[240]={...a[240],open:102,close:101.5,high:102.3,low:101,volume:500};
 return {count,score:first.score,ma:calc(a,bench,238).m,breakout:calc(a,bench,239).state,pullback:calc(a,bench,240).state,near:calc(a,bench,238).state};
`)(document,{addEventListener(){}},{getItem(){return '[]'}},1);
assert.equal(result.count,12);assert.equal(result.score,100);
assert.ok(Math.abs(result.ma-100.057)<.0001);
assert.equal(result.near,'돌파 직전');assert.equal(result.breakout,'돌파 확인');assert.equal(result.pullback,'풀백 감시');
console.log('Stage Finder synthetic checks passed', result);
