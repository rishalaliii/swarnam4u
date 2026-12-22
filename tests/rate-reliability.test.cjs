const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const today = new Date().toLocaleDateString('en-CA', {timeZone:'Asia/Kolkata'});
const now = new Date(today+'T00:00:00Z');
const flush = () => new Promise(setImmediate);
const response = text => ({ok:true,text:async()=>text});
const pad = ' verified price board '.repeat(15);
function liveGold(price) {
  const date = now.toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
  return `Tuesday, ${date} AKGSMA 22 Karat Gold ₹ ${price} 18 Karat 750 ₹ ${Math.round(price*750/916)}`+pad;
}
function harness(fetch) {
  const timers = new Map(); let id=0;
  const context = {
    window:{addEventListener(){}},location:{search:''},URLSearchParams,Date,Intl,AbortController,
    document:{readyState:'loading',getElementById(){return null},addEventListener(){}},
    localStorage:{getItem(){return null},setItem(){}},fetch,
    DOMParser:class {parseFromString(t){return {body:{textContent:t}}}},
    setTimeout(fn,ms){timers.set(++id,{fn,ms});return id},clearTimeout(i){timers.delete(i)},setInterval(){}
  };
  vm.runInNewContext(fs.readFileSync(__dirname+'/../assets/site.js','utf8'),context);
  return {S:context.window.Swarnam,fire(ms){for(const [i,t] of [...timers])if(t.ms===ms){timers.delete(i);t.fn()}}};
}
test('first visit succeeds using a backup when the saved file and primary fail',async()=>{
  const {S}=harness(url=>url.includes('livegoldkerala.com')?Promise.resolve(response(liveGold(13515))):Promise.reject(Error('offline')));
  await S.refresh(true);
  assert.equal(S.data.gold['22K · 916'].today,13515);
  assert.match(S.data.gold['22K · 916'].source,/LiveGold.*live/);
  assert.equal(S.liveFail,false);
  assert.equal(S.busy,false);
});
test('a second refresh rechecks backup prices instead of reusing an earlier live quote',async()=>{
  let price=13515,requests=0;
  const {S}=harness(url=>{
    if(url.includes('livegoldkerala.com')){requests++;return Promise.resolve(response(liveGold(price)))}
    return Promise.reject(Error('offline'));
  });
  await S.refresh(true);const before=requests;price=13565;
  await S.refresh(true);
  assert.ok(requests>before);
  assert.equal(S.data.gold['22K · 916'].today,13565);
});
test('generic gold pages are skipped when a board mirror succeeds',async()=>{
  const requests=[];
  const {S}=harness(url=>{
    requests.push(url);
    return url.includes('livegoldkerala.com')?Promise.resolve(response(liveGold(13515))):Promise.reject(Error('offline'));
  });
  await S.refresh(true);
  assert.equal(S.data.gold['22K · 916'].today,13515);
  assert.ok(!requests.some(url=>url.includes('gold-rates')||url.includes('gold-rate-kerala')));
});
test('generic gold backups remain available if both board mirrors fail',async()=>{
  const date=now.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const {S}=harness(url=>url.includes('goodreturns')&&url.includes('gold-rates')
    ?Promise.resolve(response(`Updated On - ${date}. 22 Karat Gold ₹ 13515 `+pad))
    :Promise.reject(Error('offline')));
  await S.refresh(true);
  assert.equal(S.data.gold['22K · 916'].today,13515);
  assert.match(S.data.gold['22K · 916'].source,/Goodreturns/);
});
test('failed refresh does not promote old calculated prices into a new live check',async()=>{
  let online=true;
  const {S}=harness(url=>online&&url.includes('livegoldkerala.com')?Promise.resolve(response(liveGold(13515))):Promise.reject(Error('offline')));
  await S.refresh(true);const stamp=S.liveAt;
  online=false;await S.refresh(true);
  assert.equal(S.liveFail,true);
  assert.equal(S.liveAt,stamp);
});
test('stalled response bodies cannot leave refresh permanently busy',async()=>{
  const {S,fire}=harness(()=>Promise.resolve({ok:true,text:()=>new Promise(()=>{})}));
  const done=S.refresh(true);
  await flush();fire(800);await flush();fire(5000);fire(6000);
  await flush();fire(5000);await done;
  assert.equal(S.busy,false);
  assert.equal(S.liveFail,true);
});
test('fallback headers accept abbreviated months',async()=>{
  const date=now.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const {S}=harness(url=>url.includes('goodreturns')?Promise.resolve(response(`Updated On - ${date}. Platinum ₹ 4932 `+pad)):Promise.reject(Error('offline')));
  await S.refresh(true);
  assert.equal(S.data.platinum['Platinum · 950'].today,4932);
});
