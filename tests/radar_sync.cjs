const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
// Run from the repository with: node tests/radar_sync.cjs
// Executes the actual inline sandbox/radar scripts with a minimal DOM test double.
// This is not a browser layout or assistive-technology test.
const path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'..','demo','index.html'),'utf8');
const fixture=html.match(/<script type="application\/json" id="data">(.*?)<\/script>/s)[1];
const scripts=[...html.matchAll(/<script>(.*?)<\/script>/gs)].map(m=>m[1]);
assert.equal(scripts.length,3);
const accounts=JSON.parse(fixture).accounts;
const ids={};
class E{
 constructor(tag){this.tag=tag;this.textContent='';this.children=[];this.value='';this.disabled=false;this.attrs={};this.handlers={};}
 set id(v){ids[v]=this;}
 append(...nodes){if(this.tag==='select'&&this.children.length===0&&nodes.length)this.value=String(nodes[0].value);this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 setAttribute(k,v){this.attrs[k]=String(v)}
 getAttribute(k){return this.attrs[k]??null}
 querySelector(t){return this.children.find(n=>n.tag===t)||null}
 addEventListener(name,fn){(this.handlers[name]??=[]).push(fn)}
 dispatchEvent(e){this['on'+e.type]?.(e);for(const f of this.handlers[e.type]||[])f(e)}
 click(){if(!this.disabled)this.dispatchEvent({type:'click'})}
}
for(const id of ['s-account','s-signals','s-score','s-create','s-approve','s-reject','s-status','s-sim','s-draft','s-log','s-apply','s-reset','s-reply','s-export','radar','p-name','p-info'])ids[id]=new E(id==='s-account'?'select':'div');
ids.data=new E('script');ids.data.textContent=fixture;
const document={getElementById:i=>ids[i],createElement:t=>new E(t),createElementNS:(_,t)=>new E(t)};
const ctx=vm.createContext({document,Event:class{constructor(type){this.type=type}},setTimeout:f=>f()});
for(const script of scripts.slice(1))vm.runInContext(script,ctx);
const dots=ids.radar.children.filter(n=>n.getAttribute('class')==='dot');
assert.equal(dots.length,100);
const color={A:'#ff7a85',B:'#ffd166',C:'#6f6aa8'};
function assertTier(i,t){assert.equal(dots[i].getAttribute('fill'),color[t]);assert.equal(dots[i].getAttribute('aria-label'),accounts[i].company+', '+accounts[i].segment+', tier '+t);assert.equal(dots[i].querySelector('title').textContent,accounts[i].company+', tier '+t);}
accounts.forEach((a,i)=>assertTier(i,a.tier));
const i=accounts.findIndex(a=>a.company==='Demo account 001');dots[i].click();assert.equal(ids['p-name'].textContent,accounts[i].company);assertTier(i,'A');
ids['s-sig-0'].value='null';ids['s-sig-0'].dispatchEvent({type:'change'});assertTier(i,'A');assert.equal(ids['s-create'].disabled,false);
ids['s-apply'].click();assertTier(i,'B');assert.match(ids['p-info'].textContent,/Tier B/);assert.equal(ids['s-create'].disabled,true);
ids['s-sig-0'].value='false';ids['s-sig-0'].dispatchEvent({type:'change'});ids['s-apply'].click();assertTier(i,'C');assert.match(ids['p-info'].textContent,/Tier C/);
let prevented=false;dots[(i+1)%100].onkeydown({key:'Enter',preventDefault:()=>{prevented=true}});assert.ok(prevented);assert.equal(ids['p-name'].textContent,accounts[(i+1)%100].company);
dots[i].click();assert.match(ids['p-info'].textContent,/Tier C/);assertTier(i,'C');
ids['s-reset'].click();accounts.forEach((a,i)=>assertTier(i,a.tier));assert.equal(ids['s-create'].disabled,false);assert.match(ids['p-info'].textContent,/Tier A/);
ids['s-create'].click();assert.match(ids['s-status'].textContent,/pending review/);ids['s-approve'].click();ids['s-reply'].value='unsubscribe';ids['s-sim'].click();assert.match(ids['s-status'].textContent,/suppressed/);assert.equal(ids['s-create'].disabled,true);
console.log('PASS 100 initial/reset attributes; preview leaves dot unchanged; A→B→C updates color, accessible name, tooltip, hero and gate; keyboard selection; suppression.');
