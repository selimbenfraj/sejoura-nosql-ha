// Lightweight JavaScript runtime/API contract check. This is not a browser DOM test.
// Run with a local demo server: SEJOURA_URL=http://127.0.0.1:8080 node tests/frontend_contract.mjs
import vm from 'node:vm';
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {webcrypto,randomUUID} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const base=process.env.SEJOURA_URL||'http://127.0.0.1:8080';
const els=new Map(),storage=new Map();
class Element {
 constructor(){this.innerHTML='';this.textContent='';this.hidden=false;this.open=false;this.classList={toggle(){},add(){}}}
 addEventListener(){} showModal(){this.open=true} close(){this.open=false}
}
const document={
 querySelector(sel){if(sel==='#booking-form')return null;if(!els.has(sel))els.set(sel,new Element());return els.get(sel)},
 querySelectorAll(){return []},addEventListener(){}
};
const context=vm.createContext({document,window:{addEventListener(){},scrollTo(){}},location:{hash:'#accueil'},
 localStorage:{getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,String(v)),removeItem:k=>storage.delete(k)},
 fetch:(url,opts)=>fetch(base+url,opts),URLSearchParams,FormData,crypto:webcrypto,Date,Intl,Math,console,
 setInterval(){},setTimeout(){},clearTimeout(){},confirm:()=>true});
const source=fs.readFileSync(path.join(root,'app/static/app.js'),'utf8').replace(/\(async\(\)=>\{await Promise\.all\(\[health\(\),refreshUser\(\)\]\);render\(\);setInterval\(health,30000\)\}\)\(\);\s*$/,'');
vm.runInContext(source,context);
const evaluate=s=>vm.runInContext(s,context);
await evaluate('health()');
await evaluate('render()');
let html=els.get('#app').innerHTML;
assert.match(html,/Un ailleurs/);
assert.equal((html.match(/<article class="property">/g)||[]).length,6);
assert.match(els.get('#environment').textContent,/Mode démonstration/);
await evaluate("state.filters.country='Tunisie';location.hash='#resultats';render()");
html=els.get('#app').innerHTML;
assert.match(html,/Logements disponibles/);
assert.equal((html.match(/<article class="property">/g)||[]).length,2);
await evaluate("location.hash='#logement/p01';render()");
assert.match(els.get('#app').innerHTML,/Villa Azur/);
assert.match(els.get('#app').innerHTML,/Ajouter au panier/);
const email='frontend-'+randomUUID()+'@example.test';
context.testEmail=email;context.rid=randomUUID();
await evaluate("(async()=>{const auth=await api('/auth/register','POST',{name:'Frontend Check',email:testEmail,password:'Frontend123!'});state.token=auth.token;localStorage.setItem('sejoura_token',auth.token);await refreshUser()})()");
const days=await evaluate("({checkin:plusDays(40),checkout:plusDays(42)})");
context.days=days;
await evaluate("(async()=>{await api('/favorites/p01','PUT',{});await refreshUser();location.hash='#favoris';await render()})()");
assert.match(els.get('#app').innerHTML,/Villa Azur/);
await evaluate("(async()=>{await api('/cart','POST',{property_id:'p01',...days});await refreshUser();location.hash='#panier';await render()})()");
assert.match(els.get('#app').innerHTML,/Confirmer la réservation/);
await evaluate("(async()=>{await api('/reservations','POST',{request_id:rid});await refreshUser();location.hash='#compte';await render()})()");
assert.match(els.get('#app').innerHTML,/Confirmée/);
await evaluate("localStorage.setItem('sejoura_checkout_'+state.user.user_id,rid);location.hash='#panier';render()");
assert.match(els.get('#app').innerHTML,/Reprendre la tentative/);
await evaluate("(async()=>{await api('/reservations','POST',{request_id:rid});await api('/reservations/'+rid+'/cancel','POST',{});localStorage.removeItem('sejoura_checkout_'+state.user.user_id);location.hash='#compte';await render()})()");
assert.match(els.get('#app').innerHTML,/Annulée/);
await evaluate("location.hash='#technique';render()");
assert.match(els.get('#app').innerHTML,/Architecture technique/);
assert.match(els.get('#app').innerHTML,/reservation_work/);
assert.equal(evaluate("esc('<script>')"),'&lt;script&gt;');
console.log('PASS: actual JavaScript API calls and templates — home, search, details, account, favorites, cart, checkout, retry, cancellation, live health and escaping.');
