const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const C=require('../assets/poster-core.js');
const flush=()=>new Promise(setImmediate);
for(const file of ['poster.js','instagram-poster.js']){
  test(file+': rates start before configuration; preview does not wait for fonts',async()=>{
    const h=setup(file);h.dom();
    assert.equal(h.started(),true);
    h.configure();await flush();
    assert.equal(h.canvas.hidden,false);
    assert.equal(h.canvas.dataset.quality,'preview');
    assert.ok(h.requests.every(src=>src.endsWith('.preview.webp')));
  });
  test(file+': export loads original artwork before PNG generation',async()=>{
    const h=setup(file);h.dom();h.configure();await flush();
    h.elements.bDown.onclick();await flush();
    assert.ok(h.requests.some(src=>src.endsWith('.png')));
    assert.equal(h.exported(),false);
    h.fonts();h.original();await flush();await flush();
    assert.equal(h.canvas.dataset.quality,'full');
    assert.equal(h.exported(),true);
    assert.ok(h.lastImage().endsWith('.png'));
  });
}
function setup(file){
  let dom,started=false,configResolve,templatesResolve,fontResolve,originalLoad,exported=false,lastImage='';
  const fontPromise=new Promise(r=>fontResolve=r),requests=[];
  const elements={pStatus:{dataset:{}},bGen:{},bDown:{},bShare:{},bCopy:{},bRef:{}};
  const gradient={addColorStop(){}};
  const ctx=new Proxy({measureText(t){return {width:t.length*10}},createLinearGradient(){return gradient},drawImage(img){lastImage=img.src}}, {get(o,k){return k in o?o[k]:()=>{}}});
  const canvas=elements.poster={hidden:true,width:1028,height:1530,dataset:{},getContext(){return ctx},toBlob(cb){exported=true;cb(new Blob(['png']))}};
  const data=JSON.parse(fs.readFileSync(__dirname+'/../data/rates.json','utf8'));
  const S={data,$:id=>elements[id],start(cb){started=true;cb()},refresh(){return Promise.resolve()}};
  const image=class {constructor(){this.naturalWidth=1028;this.naturalHeight=1530} set src(v){this._src=v;requests.push(v);if(v.endsWith('.png'))originalLoad=()=>this.onload();else queueMicrotask(()=>this.onload())}get src(){return this._src}};
  const context={PosterCore:C,Swarnam:S,location:{search:''},Image:image,Date,Intl,Blob,AbortController,
    navigator:{},URL:{createObjectURL(){return 'blob:poster'},revokeObjectURL(){}},
    document:{fonts:{load(){return fontPromise}},getElementById:id=>elements[id],querySelectorAll:()=>[elements.bGen,elements.bDown,elements.bShare,elements.bCopy],addEventListener(event,cb){if(event==='DOMContentLoaded')dom=cb},createElement(){return {click(){},remove(){}}},body:{appendChild(){}}},
    setTimeout(){return 1},clearTimeout(){},
    fetch(url){return new Promise(resolve=>{if(url.includes('templates'))templatesResolve=resolve;else configResolve=resolve})}
  };
  vm.runInNewContext(fs.readFileSync(__dirname+'/../assets/'+file,'utf8'),context);
  return {canvas,elements,requests,dom:()=>dom(),started:()=>started,fonts:()=>fontResolve(),original:()=>originalLoad(),exported:()=>exported,lastImage:()=>lastImage,
    configure(){const name=file==='poster.js'?'poster-templates.json':'instagram-poster-templates.json';const t=JSON.parse(fs.readFileSync(__dirname+'/../data/'+name,'utf8'));templatesResolve({ok:true,json:async()=>t});configResolve({ok:true,json:async()=>({})})}};
}
