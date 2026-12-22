const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const today = new Date().toLocaleDateString('en-CA', {timeZone:'Asia/Kolkata'});
const [y,m,d] = today.split('-');
const board = `Today's Rate (${d}/${m}/${y}) 22K916 (1gm) - ₹ 13515 18K750 (1gm) - ₹ 11060 Silver (1gm) - ₹ 230 ` + 'verified board '.repeat(20);
let resolveFile;
const file = new Promise(resolve => {resolveFile=resolve});
const context = {
  window:{addEventListener(){}}, location:{search:''}, URLSearchParams,
  document:{readyState:'loading',getElementById(){return null}, addEventListener(){}},
  localStorage:{getItem(){return null},setItem(){}}, Date, Intl, AbortController,
  setTimeout(){return 1},clearTimeout(){},setInterval(){},
  DOMParser:class {parseFromString(h){return {body:{textContent:h}}}},
  fetch(url){
    if(url.startsWith('data/'))return file;
    if(url==='https://akgsma.com')return Promise.resolve({ok:true,text:async()=>board});
    return new Promise(()=>{});
  }
};
vm.runInNewContext(fs.readFileSync(__dirname+'/../assets/site.js','utf8'), context);
const S = context.window.Swarnam;
let renders=0;S.subs.push(()=>renders++);
S.refresh(true);
(async()=>{
  await new Promise(setImmediate);
  assert.equal(S.data.gold['22K · 916'].today,13515);
  assert.equal(S.data.gold['24K · 999'].today,Math.round(13515*24/22));
  assert.ok(renders>0,'gold renders before file and platinum finish');
  assert.equal(S.busy,true);
  resolveFile({ok:true,text:async()=>JSON.stringify({updated:today+'T00:00:00Z',gold:{'22K · 916':{today:13000,date:today}},silver:{},platinum:{},history:{}})});
  await new Promise(setImmediate);
  assert.equal(S.data.gold['22K · 916'].today,13515,'late file must preserve live quote');
  console.log('PASS: live gold renders before slow file/metal requests; late file preserves quote');
})().catch(e=>{console.error(e);process.exitCode=1});