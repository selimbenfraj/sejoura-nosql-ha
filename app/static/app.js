'use strict';
const app=document.querySelector('#app'), authDialog=document.querySelector('#auth-dialog');
const cities={'Tunisie':['Sidi Bou Saïd','Hammamet'],'France':['Paris','Strasbourg'],'Allemagne':['Marburg','Berlin']};
const state={token:localStorage.getItem('sejoura_token')||'',user:null,favs:new Set(),cart:0,filters:{country:'',city:'',checkin:'',checkout:'',rooms:'',guests:'',min_price:'',max_price:''},mode:'',health:null,drafts:{},pendingBooking:null,viewVersion:0};
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=v=>new Intl.NumberFormat('fr-FR',{style:'currency',currency:'EUR'}).format((v||0)/100);
const dateLabel=s=>new Date(s+'T12:00:00').toLocaleDateString('fr-FR',{day:'numeric',month:'short',year:'numeric'});
const fmtDate=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
const plusDays=(n,d=new Date())=>{const x=new Date(d);x.setDate(x.getDate()+n);return fmtDate(x)};
const statusText={CONFIRMEE:'Confirmée',EN_ATTENTE:'En attente',ANNULEE:'Annulée',TERMINEE:'Terminée'};
let toastTimer;
function toast(message){let e=document.querySelector('#toast');e.textContent=message;e.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>e.hidden=true,4200)}
function showErr(el,message){if(!el)return;el.innerHTML='<div class="error">'+esc(message)+'</div>'}
async function api(path,method='GET',data){
 const opts={method,headers:{'Accept':'application/json'}};
 if(state.token)opts.headers.Authorization='Bearer '+state.token;
 if(data!==undefined){opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(data)}
 const r=await fetch('/api'+path,opts); let j;try{j=await r.json()}catch{j={error:'Réponse du serveur invalide.'}}
 if(!r.ok){const e=new Error(j.error||'Erreur du service.');e.status=r.status;e.data=j;throw e}return j
}
function go(path){const h='#'+path;if(location.hash===h)render();else location.hash=h}
function nav(){document.querySelector('#account-nav').textContent=state.user?state.user.name.split(' ')[0]+' · Mon compte':'Se connecter';document.querySelector('#cart-count').textContent=state.cart;const page=location.hash.slice(1).split('/')[0]||'accueil';document.querySelectorAll('[data-nav]').forEach(x=>x.classList.toggle('active',x.dataset.nav===page))}
async function refreshUser(){
 if(!state.token){state.user=null;state.favs=new Set();state.cart=0;nav();return}
 try{
 state.user=await api('/profile');
 const [cart,favs]=await Promise.all([api('/cart'),api('/favorites')]);state.cart=cart.count;state.favs=new Set(favs.map(p=>p.property_id));
 }catch(e){if(e.status===401){state.token='';state.user=null;state.cart=0;state.favs=new Set();localStorage.removeItem('sejoura_token')}else toast(e.message)}
 nav()
}
async function health(){
 const e=document.querySelector('#environment');
 try{const h=await api('/health');state.health=h;state.mode=h.mode;e.classList.toggle('offline',h.mode==='demo');e.textContent=h.mode==='demo'?'Mode démonstration locale · SQLite + mémoire · aucune connexion NoSQL réelle':'Services actifs · Cassandra RF='+h.replication_factor+' · Redis '+h.cache_topology}
 catch(error){state.health=error.data?.mode?error.data:null;e.classList.add('offline');e.textContent='Service dégradé · vérifiez Cassandra / Redis'}
 return state.health
}
function option(v,label,selected){return '<option value="'+esc(v)+'" '+(v===selected?'selected':'')+'>'+esc(label)+'</option>'}
function countryOptions(v){return option('','Tous les pays',v)+Object.keys(cities).map(c=>option(c,c,v)).join('')}
function cityOptions(c,v){return option('','Toutes les villes',v)+(c?cities[c]||[]:Object.values(cities).flat()).map(c=>option(c,c,v)).join('')}
function field(label,name,type,value,extra=''){return '<div class="field"><label for="'+name+'">'+label+'</label><input id="'+name+'" name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+extra+'></div>'}
function filterFields(f){return '<div class="field"><label for="country">Pays</label><select id="country" name="country">'+countryOptions(f.country)+'</select></div><div class="field"><label for="city">Ville</label><select id="city" name="city">'+cityOptions(f.country,f.city)+'</select></div>'+field('Arrivée','checkin','date',f.checkin,'min="'+plusDays(0)+'"')+field('Départ','checkout','date',f.checkout,'min="'+plusDays(1)+'"')}
function searchForm(home){let f=state.filters;return '<form id="search-form" class="'+(home?'search-panel':'')+'">'+filterFields(f)+(home?'':field('Chambres minimum','rooms','number',f.rooms,'min="0" max="20" placeholder="Toutes"')+field('Voyageurs minimum','guests','number',f.guests,'min="0" max="30" placeholder="Tous"')+field('Prix minimum / nuit (€)','min_price','number',f.min_price,'min="0" placeholder="0"')+field('Prix maximum / nuit (€)','max_price','number',f.max_price,'min="0" placeholder="Sans limite"'))+'<button class="btn" type="submit">Rechercher</button>'+(home?'':'<button type="button" class="btn secondary" data-action="reset">Réinitialiser</button>')+'</form>'}
function propertyCard(p){let selected=state.favs.has(p.property_id);return '<article class="property"><a class="property-image" href="#logement/'+esc(p.property_id)+'"><img class="property-photo" src="'+esc(p.images[0])+'" alt="'+esc(p.title)+' : illustration"></a><button type="button" class="heart '+(selected?'selected':'')+'" aria-label="'+(selected?'Retirer des favoris':'Ajouter aux favoris')+'" data-action="favorite" data-id="'+esc(p.property_id)+'">'+(selected?'♥':'♡')+'</button><div class="property-body"><div class="location">'+esc(p.city)+' · '+esc(p.country)+'</div><a href="#logement/'+esc(p.property_id)+'"><h3>'+esc(p.title)+'</h3></a><div class="meta"><span>'+p.rooms+' chambre(s)</span><span>'+p.guests+' voyageurs</span></div><div class="property-bottom"><span class="price">'+money(p.price_cents)+' <small>/ nuit</small></span><a class="btn secondary small" href="#logement/'+esc(p.property_id)+'">Voir le séjour</a></div></div></article>'}
function empty(title,body,action='Explorer les logements',route='accueil'){return '<div class="empty"><h2>'+esc(title)+'</h2><p>'+esc(body)+'</p><a class="btn" href="#'+route+'">'+esc(action)+'</a></div>'}
function access(title,body){return '<div class="page-title"><h1>'+title+'</h1></div><div class="empty"><h2>Connectez-vous</h2><p>'+body+'</p><button class="btn" data-action="login">Se connecter / créer un compte</button></div>'}
function params(f){return new URLSearchParams(Object.entries(f).filter(([k,v])=>v!==''&&v!=null)).toString()}
function homePage(props){return '<section class="hero"><div class="hero-copy"><p class="eyebrow">Des séjours à votre rythme</p><h1>Un ailleurs<br>qui vous ressemble.</h1><p>Maisons, appartements et refuges pour quelques nuits. Réservez simplement, voyagez librement.</p></div><div class="hero-photo"><span class="photo-credit">Sidi Bou Saïd · Illustration</span></div></section>'+searchForm(true)+'<div class="section-head"><div><h2>À découvrir</h2><p>Une sélection de logements pour votre prochain voyage.</p></div><a href="#resultats">Tous les logements →</a></div><div class="grid">'+props.map(propertyCard).join('')+'</div>'}
function resultsPage(props){return '<div class="page-title"><p class="eyebrow">Trouvez votre séjour</p><h1>Logements disponibles</h1><p>Affinez votre recherche selon vos préférences.</p></div><div class="results-layout"><aside class="filters"><h2>Filtres</h2>'+searchForm(false)+'</aside><section><p class="result-count">'+props.length+' logement(s) · Prix par nuit croissant</p>'+(props.length?'<div class="grid results-grid">'+props.map(propertyCard).join('')+'</div>':empty('Aucun logement','Essayez d’autres dates ou élargissez vos filtres.','Retour à l’accueil'))+'</section></div>'}
function quoteView(q){return '<div class="quote"><div class="quote-line"><span>'+money(q.nightly_cents)+' × '+q.nights+' nuit(s)</span><b>'+money(q.nightly_cents*q.nights)+'</b></div><div class="quote-line"><span>Frais de service (5 %)</span><b>'+money(q.service_cents)+'</b></div><div class="total-line"><span>Total estimé</span><span>'+money(q.total_cents)+'</span></div></div><div class="'+(q.available?'success':'error')+'">'+(q.available?'Disponible aux dates sélectionnées':'Indisponible aux dates sélectionnées')+'</div>'}
function detailPage(p){
 const saved=state.drafts[p.property_id]||{};const start=saved.checkin||state.filters.checkin||plusDays(1),end=saved.checkout||state.filters.checkout||plusDays(4);
 return '<div class="breadcrumb"><a href="#resultats">Logements</a> / '+esc(p.title)+'</div><div class="detail-title"><h1>'+esc(p.title)+'</h1><p class="muted">'+esc(p.city)+' · '+esc(p.country)+'</p></div><div class="detail-layout"><section><img class="detail-photo" src="'+esc(p.images[0])+'" alt="'+esc(p.title)+' illustration"><div class="section-head"><div><h2>Votre logement</h2><p>'+p.rooms+' chambre(s) · '+p.guests+' voyageurs maximum</p></div><button class="btn secondary" data-action="favorite" data-id="'+p.property_id+'">'+(state.favs.has(p.property_id)?'♥ Retirer':'♡ Favori')+'</button></div><p class="detail-description">'+esc(p.description)+'</p><h3>Équipements</h3><div class="amenities">'+p.amenities.map(x=>'<span class="chip">'+esc(x)+'</span>').join('')+'</div><p class="message">Annonce et image fictives, à des fins pédagogiques.</p></section><aside class="panel booking"><p class="eyebrow">Votre réservation</p><h2><span class="price">'+money(p.price_cents)+'</span> <small class="muted">/ nuit</small></h2><form id="booking-form" data-id="'+p.property_id+'">'+field('Date d’arrivée','checkin','date',start,'required min="'+plusDays(0)+'"')+field('Date de départ','checkout','date',end,'required min="'+plusDays(1)+'"')+'<div id="quote-box" class="message">Calcul du tarif…</div><button id="add-cart" class="btn full" type="submit" disabled>Ajouter au panier</button><p class="message">Aucun débit ni paiement en ligne. Disponibilité vérifiée à la confirmation.</p></form></aside></div>'
}
let quoteVersion=0;
async function updateQuote(){
 let form=document.querySelector('#booking-form');if(!form)return;let v=++quoteVersion;state.drafts[form.dataset.id]=Object.fromEntries(new FormData(form));
 let box=form.querySelector('#quote-box'),btn=form.querySelector('#add-cart');btn.disabled=true;box.textContent='Calcul en cours…';
 try{let q=await api('/properties/'+form.dataset.id+'/quote?'+params(Object.fromEntries(new FormData(form))));if(v!==quoteVersion||!form.isConnected)return;box.innerHTML=quoteView(q);btn.disabled=!q.available}
 catch(e){if(v===quoteVersion&&form.isConnected)showErr(box,e.message)}
}
function pendingCheckout(){return state.user&&localStorage.getItem('sejoura_checkout_'+state.user.user_id)}
function cartPage(c){
 const pending=pendingCheckout();
 const resume=pending?'<div class="success">Une tentative précédente est enregistrée. Reprenez-la pour connaître son résultat sans créer de doublon.</div>':'';
 if(!c.items.length)return '<div class="page-title"><h1>Mon panier</h1><p>Votre sélection de séjours.</p></div>'+resume+(pending?'<div class="panel"><div id="checkout-error"></div><button class="btn" data-action="checkout">Reprendre la tentative</button></div>':empty('Votre panier est vide','Sélectionnez un logement et vos dates pour commencer.'));
 return '<div class="page-title"><h1>Mon panier</h1><p>'+c.count+' séjour(s) · Le panier expire après 2 heures sans modification.</p></div>'+resume+'<div class="cart-layout"><section class="panel">'+c.items.map(x=>'<article class="cart-item"><img src="/img/'+esc(x.property_id)+'.jpg" alt=""><div class="cart-info"><h3>'+esc(x.title)+'</h3><p>'+dateLabel(x.checkin)+' → '+dateLabel(x.checkout)+'</p><p>'+esc(x.nights||'—')+' nuit(s) · '+(x.available?'Disponible':'À modifier / indisponible')+'</p></div><div class="cart-price"><b>'+money(x.total_cents)+'</b><br><button class="btn danger small" data-action="remove-cart" data-id="'+esc(x.item_id)+'">Retirer</button></div></article>').join('')+'</section><aside class="panel"><h2>Récapitulatif</h2><div class="quote-line"><span>Séjours</span><b>'+c.count+'</b></div><div class="quote-line"><span>Frais de service inclus</span><span>'+money(c.items.reduce((s,x)=>s+(x.service_cents||0),0))+'</span></div><div class="total-line"><span>Total estimé</span><span>'+money(c.total_cents)+'</span></div><div id="checkout-error"></div><button class="btn full" data-action="checkout" '+(pending||c.items.every(x=>x.available)?'':'disabled')+'>'+(pending?'Reprendre la tentative':'Confirmer la réservation')+'</button><p class="message">Les dates et tarifs sont revérifiés dans Cassandra en mode NoSQL. Aucun paiement réel.</p></aside></div>'
}
function orderCard(o){
 let today=plusDays(0),cancel=o.status==='EN_ATTENTE'||(o.status==='CONFIRMEE'&&o.checkin>today),retry=o.status==='ANNULEE';
 return '<article class="order"><div class="order-top"><div><h3>Commande '+esc(o.reservation_id.slice(0,8).toUpperCase())+'</h3><span class="small-text muted">'+dateLabel(o.created_at.slice(0,10))+'</span></div><span class="badge '+esc(o.status)+'">'+esc(statusText[o.status]||o.status)+'</span></div>'+o.lines.map(l=>'<div class="order-detail"><b>'+esc(l.title)+'</b><br>'+dateLabel(l.checkin)+' → '+dateLabel(l.checkout)+' · '+l.nights+' nuit(s) · '+money(l.total_cents)+'</div>').join('')+'<div class="total-line"><span>Total</span><span>'+money(o.total_cents)+'</span></div>'+((cancel||retry)?'<button class="btn danger small" data-action="cancel" data-id="'+esc(o.reservation_id)+'">'+(retry?'Vérifier la libération':'Annuler')+'</button>':'')+'</article>'
}
function profilePage(u,history){return '<div class="page-title"><h1>Mon espace personnel</h1><p>Bonjour, '+esc(u.name)+'. Consultez vos informations et vos séjours.</p></div><div class="profile-layout"><section class="panel"><h2>Mes coordonnées</h2><form id="profile-form">'+field('Nom complet','name','text',u.name,'required maxlength="100"')+field('E-mail','email','email',u.email,'required')+field('Téléphone','phone','tel',u.phone,'maxlength="40"')+'<div id="profile-msg"></div><button class="btn full" type="submit">Enregistrer</button></form><hr class="divider"><button class="btn secondary full" data-action="logout">Se déconnecter</button></section><section class="panel"><h2>Historique des réservations</h2>'+(history.length?history.map(orderCard).join(''):empty('Aucune réservation','Vos futurs et anciens séjours apparaîtront ici.'))+'</section></div>'}
function techPage(){const h=state.health;const tile=(name,ok,details)=>'<section class="panel system-tile"><div class="system-line"><h2>'+esc(name)+'</h2><span class="system-status '+(ok?'up':'down')+'">'+(ok?'Actif':'Indisponible')+'</span></div><p>'+esc(details)+'</p></section>';
return '<div class="page-title"><h1>Architecture technique</h1><p>État réel du serveur et explication de la séparation des données.</p><button class="btn secondary small" data-action="refresh-health">Actualiser l’état</button></div><div class="technical-grid live-health">'+tile(h?.database||'Base de données',h?.database_ok,h?.mode==='nosql'?'RF='+h.replication_factor+' · Consistance '+h.consistency:'Persistance SQLite uniquement en mode démonstration')+tile(h?.cache||'Cache',h?.cache_ok,h?.mode==='nosql'?'Topologie Redis : '+h.cache_topology:'Mémoire locale avec expiration')+'</div><div class="technical-grid"><section class="panel"><h2>Cassandra · Persistance</h2><p>Utilisateurs, catalogue, commandes, lignes, disponibilités et favoris. Tables conçues selon les requêtes. En profil HA : trois nœuds, RF=3, QUORUM, claims LWT.</p><code>availability_by_property</code><p>Une ligne représente une nuit occupée. La date de départ n’est jamais réservée.</p></section><section class="panel"><h2>Redis · Faible latence</h2><p>Sessions 30 min, panier 2 h, cache annonce 5 min, cache disponibilité 60 s. Une file reçoit les notifications simulées.</p><code>session:&lt;token&gt; · cart:&lt;user_id&gt;</code><p>En profil HA : primaire, réplica et trois Sentinels.</p></section><section class="panel"><h2>Reprise des interruptions</h2><p>Le registre durable reservation_work permet au serveur de retrouver les commandes interrompues, de libérer leurs nuits et de reprendre la publication des notifications. Les réservations confirmées sont conservées.</p></section><section class="panel"><h2>Ordre de validation</h2><p>Le serveur recalcule le prix, vérifie les dates, enregistre une commande en attente, revendique les nuits conditionnellement, puis confirme ou compense. Aucune valeur de prix envoyée par le navigateur n’est acceptée.</p></section></div>'}

async function render(){
 let version=++state.viewVersion;nav();let hash=location.hash.slice(1)||'accueil';let [page,id]=hash.split('/');app.innerHTML='<div class="loading">Chargement…</div>';let out;
 try{
  if(page==='accueil')out=homePage(await api('/properties'));
  else if(page==='resultats')out=resultsPage(await api('/properties?'+params(state.filters)));
  else if(page==='logement')out=detailPage(await api('/properties/'+encodeURIComponent(id)));
  else if(page==='panier')out=state.user?cartPage(await api('/cart')):access('Mon panier','Votre panier est lié à votre compte.');
  else if(page==='favoris')out=state.user?'<div class="page-title"><h1>Mes favoris</h1><p>Retrouvez les logements que vous avez enregistrés.</p></div>'+await (async()=>{const p=await api('/favorites');return p.length?'<div class="grid">'+p.map(propertyCard).join('')+'</div>':empty('Aucun favori','Ajoutez les logements qui vous plaisent.')})():access('Mes favoris','Enregistrez vos logements préférés.');
  else if(page==='compte')out=state.user?profilePage(await api('/profile'),await api('/reservations')):access('Mon compte','Gérez vos coordonnées et réservations.');
  else if(page==='technique'){await health();out=techPage();}
  else out=empty('Page introuvable','Retournez vers le catalogue.');
  if(version!==state.viewVersion)return;app.innerHTML=out;if(page==='logement')updateQuote();
 }catch(e){if(version!==state.viewVersion)return;if(e.status===401){state.token='';localStorage.removeItem('sejoura_token');await refreshUser();app.innerHTML=access('Session expirée',e.message)}else app.innerHTML='<div class="page-title"><h1>Impossible de charger</h1><div class="error">'+esc(e.message)+'</div><a class="btn" href="#accueil">Retour</a></div>'}
}
function openAuth(register=false){
 document.querySelector('#auth-content').innerHTML='<div class="modal-wrap"><div class="modal-top"><h2>'+(register?'Créer un compte':'Bienvenue')+'</h2><button class="close" data-action="close-auth" aria-label="Fermer">×</button></div><p class="muted">'+(register?'Créez votre espace Séjoura.':'Connectez-vous pour gérer vos séjours.')+'</p><form id="auth-form" data-register="'+register+'">'+(register?field('Nom complet','name','text','','required minlength="2"'):'' )+field('E-mail','email','email','','required autocomplete="email"')+(register?field('Téléphone (facultatif)','phone','tel','',''):'')+field('Mot de passe','password','password','','required '+(register?'minlength="8" autocomplete="new-password"':'autocomplete="current-password"'))+'<div id="auth-error"></div><button class="btn full" type="submit">'+(register?'Créer mon compte':'Se connecter')+'</button></form><p class="message">'+(register?'Déjà inscrit ? <button data-action="login">Se connecter</button>':'Pas encore de compte ? <button data-action="register">Créer un compte</button>')+'</p></div>';
 if(!authDialog.open)authDialog.showModal()
}
const formData=f=>Object.fromEntries(new FormData(f));
document.addEventListener('change',e=>{
 if(e.target.matches('#search-form [name=country]')){const f=e.target.form;f.querySelector('[name=city]').innerHTML=cityOptions(e.target.value,'')}
 if(e.target.closest('#booking-form'))updateQuote()
});
document.addEventListener('submit',async e=>{
 const form=e.target;if(!['search-form','auth-form','booking-form','profile-form'].includes(form.id))return;e.preventDefault();
 let b=form.querySelector('button[type=submit]');if(b)b.disabled=true;
 try{
  if(form.id==='search-form'){let data=formData(form);state.drafts={};state.filters={...Object.fromEntries(Object.keys(state.filters).map(k=>[k,''])),...data};if((data.checkin&&!data.checkout)||(!data.checkin&&data.checkout))throw new Error('Choisissez les deux dates ou laissez-les vides.');go('resultats')}
  if(form.id==='auth-form'){let auth=await api('/auth/'+(form.dataset.register==='true'?'register':'login'),'POST',formData(form));state.token=auth.token;localStorage.setItem('sejoura_token',auth.token);await refreshUser();authDialog.close();toast('Connexion réussie');if(state.pendingBooking){const pending=state.pendingBooking;state.pendingBooking=null;try{const cart=await api('/cart','POST',pending);state.cart=cart.count;nav();toast('Séjour ajouté au panier');go('panier')}catch(err){toast(err.message);render()}}else render()}
  if(form.id==='booking-form'){if(!state.user){state.pendingBooking={property_id:form.dataset.id,...formData(form)};openAuth();return}let d=formData(form);let cart=await api('/cart','POST',{property_id:form.dataset.id,...d});state.cart=cart.count;nav();toast('Séjour ajouté au panier');go('panier')}
  if(form.id==='profile-form'){state.user=await api('/profile','PUT',formData(form));nav();document.querySelector('#profile-msg').innerHTML='<div class="success">Coordonnées enregistrées.</div>'}
 }catch(err){let out=form.querySelector('#auth-error,#profile-msg,#quote-box');if(out)showErr(out,err.message);else toast(err.message)}
 finally{if(b)b.disabled=false;if(form.id==='booking-form'&&form.isConnected)updateQuote()}
});
document.addEventListener('click',async e=>{
 let target=e.target.closest('[data-action],#account-nav');if(!target)return;const act=target.id==='account-nav'?'account':target.dataset.action,id=target.dataset.id;
 if(act==='account'){state.user?go('compte'):openAuth();return}
 if(act==='login'){openAuth();return}if(act==='register'){openAuth(true);return}if(act==='close-auth'){state.pendingBooking=null;authDialog.close();return}
 if(act==='refresh-health'){await health();render();return}
 if(act==='reset'){state.drafts={};state.filters=Object.fromEntries(Object.keys(state.filters).map(k=>[k,'']));render();return}
 if(['favorite','remove-cart','checkout','cancel','logout'].includes(act)&&!state.user){openAuth();return}
 target.disabled=true;
 try{
  if(act==='favorite'){let selected=state.favs.has(id);let list=await api('/favorites/'+id,selected?'DELETE':'PUT');state.favs=new Set(list.map(p=>p.property_id));toast(selected?'Favori retiré':'Logement enregistré');render()}
  if(act==='remove-cart'){let c=await api('/cart/'+id,'DELETE');state.cart=c.count;nav();render()}
  if(act==='checkout'){
   let key='sejoura_checkout_'+state.user.user_id;let request_id=localStorage.getItem(key)||crypto.randomUUID();localStorage.setItem(key,request_id);
   try{let order=await api('/reservations','POST',{request_id});localStorage.removeItem(key);await refreshUser();toast('Réservation confirmée : '+order.reservation_id.slice(0,8).toUpperCase());go('compte')}
   catch(err){if(err.status===409||err.status===400){localStorage.removeItem(key);toast(err.message);render()}else showErr(document.querySelector('#checkout-error'),err.message+' Réessayez avec la même tentative.');}
  }
  if(act==='cancel'){if(!confirm('Voulez-vous annuler ou libérer cette réservation ?'))return;await api('/reservations/'+id+'/cancel','POST',{});toast('Réservation annulée / libérée');render()}
  if(act==='logout'){await api('/auth/logout','POST',{});localStorage.removeItem('sejoura_token');state.token='';await refreshUser();go('accueil');toast('Déconnexion réussie')}
 }catch(err){toast(err.message)}finally{target.disabled=false}
});
authDialog.addEventListener('cancel',()=>{state.pendingBooking=null});
window.addEventListener('hashchange',()=>{window.scrollTo(0,0);render()});
(async()=>{await Promise.all([health(),refreshUser()]);render();setInterval(health,30000)})();
