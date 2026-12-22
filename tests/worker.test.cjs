const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const source=fs.readFileSync(__dirname+'/../worker/rates-worker.js','utf8');
const modulePromise=import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
test('worker parses real board labels and keeps a quoted 925 price',async()=>{
  const {parseAkgsma,validate,build}=await modulePromise;
  const result=validate(parseAkgsma("Today's Rate (22/12/2026) 22K916 (1gm) - ₹ 13515 18K750 (1gm) - ₹ 11065 Silver (1gm) - ₹ 230 925 Hall Marked Silver (1gm) - ₹ 215"));
  result.name='AKGSMA Kerala';const out=build([result]);
  assert.equal(out.gold['22K · 916'],13515);
  assert.equal(out.silver['Silver · 925'],215);
  assert.ok(!out.calc.includes('Silver · 925'));
});
test('worker rejects invalid secondary quotes',async()=>{
  const {validate}=await modulePromise;
  assert.throws(()=>validate({g916:13515,s925:99999}),/plausible/);
  assert.throws(()=>validate({g916:13515,g750:NaN}),/plausible/);
});
test('worker can use a backup when the primary fails and bounds source requests',async()=>{
  const {getRates}=await modulePromise;
  const out=await getRates(async(url,opts)=>{
    assert.ok(opts.signal instanceof AbortSignal);
    if(url.includes('akgsma.com'))throw Error('primary down');
    return {ok:true,text:async()=>'<p>Tuesday, 22 December 2026 AKGSMA 22 Karat Gold ₹ 13515 Ag 999 ₹ 230 / g</p>'};
  });
  assert.equal(out.gold['22K · 916'],13515);
  assert.match(out.source,/LiveGold/);
});
