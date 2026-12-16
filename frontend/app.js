const screen=document.querySelector("#screen"),notice=document.querySelector("#notice");
const state={page:"discover",access:null,user:null,session:false,guest:sessionStorage.getItem("yantra.guest"),orderTokens:JSON.parse(sessionStorage.getItem("yantra.orders")||"{}"),truck:null,cart:null,order:null};
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const money=v=>"$"+esc(v)+" AUD", list=r=>r.results||r;
const show=(msg)=>notice.textContent=msg||"";
let busy=false, timer=null,refreshing=null, generation=0;
let live=null;
function stopLive(){if(live){live.stop();live=null}}
function subscribe(kind,id,onChange){
 stopLive();const g=generation;let closed=false,socket=null,timeout=null,attempt=0,working=false;
 const active=()=>!closed&&g===generation;
 async function update(){if(!active()||working)return;working=true;try{await onChange()}catch(e){if(active())show(e.message)}finally{working=false}}
 function later(){if(!active())return;document.querySelector('#connection').textContent='Reconnecting · REST backup';timeout=setTimeout(connect,Math.min(30000,1000*2**Math.min(attempt++,5))*(0.8+Math.random()*0.4))}
 async function connect(){if(!active())return;try{const ticket=await api('realtime/ticket/',{method:'POST',body:{kind,resource_id:String(id)},order:kind==='order'?id:null});if(!active())return;const url=new URL(kind==='order'?'/ws/v1/orders/'+id+'/':'/ws/v1/trucks/'+id+'/orders/',location.origin);url.protocol=location.protocol==='https:'?'wss:':'ws:';socket=new WebSocket(url,['yantra.v1','ticket.'+ticket.ticket]);socket.onmessage=e=>{if(!active())return;try{const data=JSON.parse(e.data);if(data.type==='subscribed'){attempt=0;document.querySelector('#connection').textContent='Live connected';update()}else if(data.type==='order.event')update()}catch{}};socket.onclose=()=>{if(active())later()};socket.onerror=()=>socket.close()}catch{later()}}
 const fallback=setInterval(update,15000);live={stop(){closed=true;clearTimeout(timeout);clearInterval(fallback);if(socket){socket.onclose=null;socket.close()}}};connect();
}

let csrfToken=null;
async function browserAuth(action,body={}){
 if(!csrfToken){const r=await fetch("/browser-auth/csrf/",{credentials:"same-origin",cache:"no-store"});if(!r.ok)throw Error("Session service unavailable.");csrfToken=(await r.json()).csrfToken}
 const r=await fetch("/browser-auth/"+action+"/",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-CSRFToken":csrfToken},body:JSON.stringify(body)});
 const data=await r.json().catch(()=>({detail:"Session request failed."}));
 if(!r.ok){const e=Error(data.detail||"Session request failed.");e.status=r.status;throw e}
 return data;
}
async function restoreSession(){
 if(!refreshing)refreshing=(async()=>{try{const t=await browserAuth("refresh");state.access=t.access;state.session=true;return true}catch(e){if(e.status===401){state.access=null;state.session=false;state.user=null;return false}throw e}})().finally(()=>refreshing=null);
 return refreshing;
}
async function api(path,{method="GET",body,auth=true,guest=false,order=null,retry=true}={}){
 const headers={Accept:"application/json"};
 if(body!==undefined)headers["Content-Type"]="application/json";
 if(auth&&state.access)headers.Authorization="Bearer "+state.access;
 else if(order&&state.orderTokens[order])headers["X-Order-Token"]=state.orderTokens[order];
 else if(guest&&state.guest)headers["X-Guest-Token"]=state.guest;
 const r=await fetch("/api/v1/"+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",credentials:"same-origin"});
 if(r.status===401&&auth&&state.session&&retry){
  if(await restoreSession())return api(path,{method,body,auth,guest,order,retry:false});
  stopLive();throw Error("Session expired. Sign in again.");
 }
 if(r.status===204)return null;
 const data=await r.json().catch(()=>({detail:"Server response unavailable"}));
 if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:JSON.stringify(data));
 return data;
}
async function guest(){if(!state.access&&!state.guest){state.guest=(await api("cart/guest/",{method:"POST",auth:false})).guest_token;sessionStorage.setItem("yantra.guest",state.guest)}}
function html(s){screen.innerHTML=s}
function bind(id,fn){document.getElementById(id)?.addEventListener("click",()=>run(fn))}
function form(id,fn){document.getElementById(id)?.addEventListener("submit",e=>{e.preventDefault();const data=new FormData(e.currentTarget);run(()=>fn(data,e.currentTarget))})}
async function run(fn){if(busy)return;busy=true;show("");try{await fn()}catch(e){show(e.message||"Request failed")}finally{busy=false}}
async function go(page){stopLive();clearInterval(timer);generation++;state.page=page;show("");html("<p>Loading…</p>");try{await ({discover,menu,cart,orders,track,business,account}[page]||discover)()}catch(e){html("<h2>Unable to load</h2><p>"+esc(e.message)+"</p>")}}
document.querySelectorAll("[data-page]").forEach(b=>b.onclick=()=>run(()=>go(b.dataset.page)));
function cards(items,render){return '<div class="grid">'+items.map(render).join("")+"</div>"}
async function discover(){const trucks=list(await api("foodtrucks/",{auth:false}));html('<div class="hero"><small>THE STREET FOOD COLLECTIVE</small><h1>Find your next<br>favourite bite.</h1><p>Discover local food trucks. Order ahead. Collect fresh.</p></div><h2>Explore food trucks</h2>'+cards(trucks,t=>'<article class="card"><p class="'+(t.is_open?"open":"closed")+'">'+(t.is_open?"● Open":"● Closed")+'</p><h2>'+esc(t.name)+'</h2><p>'+esc(t.description)+'</p><p class="muted">'+esc(t.location)+'</p><button data-truck="'+t.id+'">View menu</button></article>')+(!trucks.length?"<p>No active trucks yet.</p>":""));screen.querySelectorAll("[data-truck]").forEach(b=>b.onclick=()=>run(async()=>{state.truck=Number(b.dataset.truck);await go("menu")}))}
async function menu(){const t=await api("foodtrucks/"+state.truck+"/",{auth:false}), menus=list(await api("menu/trucks/"+state.truck+"/",{auth:false}));html('<h1>'+esc(t.name)+'</h1><p>'+esc(t.location)+'</p>'+menus.map(m=>'<h2>'+esc(m.name)+'</h2>'+m.categories.map(c=>'<h3>'+esc(c.name)+'</h3>'+cards(c.items,i=>'<article class="card"><h3>'+esc(i.name)+'</h3><p>'+esc(i.description)+'</p><p>'+money(i.price)+'</p><form data-item="'+i.id+'">'+i.modifier_groups.map(g=>'<fieldset><legend>'+esc(g.name)+' ('+g.min_selections+'–'+g.max_selections+')</legend>'+g.options.map(o=>'<label><input type="checkbox" name="option" value="'+o.id+'">'+esc(o.name)+' + '+money(o.price_delta)+'</label>').join("")+'</fieldset>').join("")+'<label>Quantity<input name="quantity" type="number" min="1" max="99" value="1" required></label><label>Instructions<input name="special_instructions" maxlength="500"></label><button '+(!t.is_open?"disabled":"")+'>Add to bag</button></form></article>')).join("")).join("")+'</div>');
screen.querySelectorAll("[data-item]").forEach(f=>f.onsubmit=e=>{e.preventDefault();const d=new FormData(f);run(async()=>{await guest();const c=await api("cart/",{method:"POST",body:{food_truck_id:state.truck},guest:true});await api("cart/"+c.id+"/items/",{method:"POST",guest:true,body:{menu_item_id:Number(f.dataset.item),quantity:Number(d.get("quantity")),option_ids:d.getAll("option").map(Number),special_instructions:d.get("special_instructions")}});show("Added to your bag.")})})}
async function cart(){await guest();const carts=list(await api("cart/",{guest:true}));html("<h1>Your bag</h1>"+carts.map(c=>'<article class="card"><h3>Food truck #'+c.food_truck_id+'</h3>'+c.quote.items.map(i=>'<p>'+esc(i.name)+' × '+i.quantity+' · '+money(i.line_total)+' <button class="secondary" data-remove="'+c.id+":"+i.id+'">Remove</button></p>').join("")+'<h3>Total '+money(c.quote.subtotal)+'</h3><button data-checkout="'+c.id+'" '+(!c.quote.checkout_eligible?"disabled":"")+'>Checkout</button></article>').join("")+(!carts.length?"<p>Your bag is empty.</p>":""));
screen.querySelectorAll("[data-remove]").forEach(b=>b.onclick=()=>run(async()=>{const [c,i]=b.dataset.remove.split(":");await api("cart/"+c+"/items/"+i+"/",{method:"DELETE",guest:true});await go("cart")}));
screen.querySelectorAll("[data-checkout]").forEach(b=>b.onclick=()=>run(async()=>{const c=carts.find(x=>x.id===Number(b.dataset.checkout));const o=await api("orders/checkout/",{method:"POST",guest:true,body:{cart_id:c.id,expected_total:c.quote.subtotal}});if(o.guest_order_token){state.orderTokens[o.id]=o.guest_order_token;sessionStorage.setItem("yantra.orders",JSON.stringify(state.orderTokens))}state.order=o.id;await go("track")}))}
async function orders(){const rows=state.access?list(await api("orders/")):await Promise.all(Object.keys(state.orderTokens).map(id=>api("orders/"+id+"/",{order:id}).catch(()=>null)));html("<h1>Your orders</h1>"+rows.filter(Boolean).map(o=>'<article class="card"><h3>'+esc(o.truck_name)+'</h3><p>'+esc(o.status)+' · '+money(o.total)+'</p><button data-order="'+esc(o.id)+'">Track order</button></article>').join("")+(!rows.length?"<p>No orders yet.</p>":""));screen.querySelectorAll("[data-order]").forEach(b=>b.onclick=()=>run(async()=>{state.order=b.dataset.order;await go("track")}))}
async function track(){const id=state.order, o=await api("orders/"+id+"/",{order:id});html('<h1>'+esc(o.truck_name)+'</h1><div class="card"><h2 id="status">'+esc(o.status.replaceAll("_"," "))+'</h2><p>Collection reference: '+esc(o.collection_number)+'</p><p>'+money(o.total)+'</p><p>'+esc(o.pickup_location)+'</p><button id="pay" '+(o.status!=="pending_payment"?"disabled":"")+'>Pay securely</button> <button class="secondary" id="cancel" '+(!["pending_payment","confirmed","accepted","preparing"].includes(o.status)?"disabled":"")+'>Request cancellation</button><div id="payment"></div></div>');
bind("pay",()=>pay("orders/"+id+"/",id));bind("cancel",async()=>{await api("orders/"+id+"/cancel/",{method:"POST",body:{},order:id});await go("track")});
const g=generation;subscribe("order",id,async()=>{const current=await api("orders/"+id+"/",{order:id});if(g!==generation)return;document.querySelector("#status").textContent=current.status.replaceAll("_"," ");document.querySelector("#pay").disabled=current.status!=="pending_payment";document.querySelector("#cancel").disabled=!["pending_payment","confirmed","accepted","preparing"].includes(current.status)})}
async function pay(path,order=null){const cfg=await fetch("/web-config/",{cache:"no-store"}).then(r=>r.json());if(!cfg.stripe_publishable_key||!window.Stripe)throw Error("Stripe test payments are not configured.");const p=await api("payments/"+path,{method:"POST",order});const stripe=window.Stripe(cfg.stripe_publishable_key,p.connected_account?{stripeAccount:p.connected_account}:{});const elements=stripe.elements({clientSecret:p.client_secret});const target=document.querySelector("#payment");target.innerHTML='<form id="stripe-form"><div id="payment-element"></div><button>Confirm test payment</button></form>';elements.create("payment").mount("#payment-element");form("stripe-form",async()=>{const result=await stripe.confirmPayment({elements,redirect:"if_required",confirmParams:{return_url:location.origin+"/"}});if(result.error)throw Error(result.error.message);show("Payment submitted. Awaiting verified server confirmation.")})}
async function account(){if(state.access){state.user=await api("accounts/me/");html("<h1>Account</h1><p>"+esc(state.user.username)+"</p><p>"+esc(state.user.roles.join(", "))+"</p><button id='logout'>Sign out</button>");bind("logout",async()=>{stopLive();if(refreshing)await refreshing;await browserAuth("logout");state.access=state.user=null;state.session=false;await go("discover")});return}
html('<h1>Welcome to Yantra</h1><div class="grid"><form id="login" class="card"><h2>Sign in</h2><label>Username<input name="username" required autocomplete="username"></label><label>Password<input type="password" name="password" required autocomplete="current-password"></label><button>Sign in</button></form><form id="register" class="card"><h2>Create account</h2><label>Username<input name="username" required></label><label>Email<input type="email" name="email" required></label><label>Password<input type="password" name="password" required autocomplete="new-password"></label><button>Register</button></form></div>');
async function login(d){const tokens=await browserAuth("login",{username:d.get("username"),password:d.get("password")});state.access=tokens.access;state.session=true;state.user=await api("accounts/me/");if(state.guest){try{await api("cart/merge/",{method:"POST",body:{guest_token:state.guest}});state.guest=null;sessionStorage.removeItem("yantra.guest")}catch(e){show("Guest cart could not be merged: "+e.message)}}await go("account")}
form("login",login);form("register",async d=>{await api("accounts/register/",{method:"POST",auth:false,body:Object.fromEntries(d)});await login(d)})}
async function business(){if(!state.access){html("<h1>Business dashboard</h1><p>Sign in as an authorised food truck owner.</p><button id='signin'>Sign in</button>");bind("signin",()=>go("account"));return}
state.user=await api("accounts/me/");
if(!state.user.roles.some(r=>r==="Admin"||r==="Food Truck Owner")){html("<h1>Business dashboard</h1><p>Your account needs the Food Truck Owner role. Ask a platform administrator to grant it.</p>");return}
const trucks=await allPages("foodtrucks/manage/");html('<h1>Business dashboard</h1><form id="new-truck" class="card"><h2>Create food truck</h2><label>Name<input name="name" required></label><label>Location<input name="location"></label><label>Description<textarea name="description"></textarea></label><button>Create truck</button></form>'+trucks.map(t=>'<article class="card"><h2>'+esc(t.name)+'</h2><p>'+esc(t.is_open?"Open":"Closed")+'</p><button data-toggle="'+t.id+'" data-open="'+t.is_open+'">'+(t.is_open?"Close truck":"Open truck")+'</button> <button data-manage="'+t.id+'">Manage orders & menu</button><div id="manage-'+t.id+'"></div></article>').join("")+'<div id="billing"></div>');
form("new-truck",async d=>{await api("foodtrucks/manage/",{method:"POST",body:{...Object.fromEntries(d),is_active:true}});await go("business")});
screen.querySelectorAll("[data-toggle]").forEach(b=>b.onclick=()=>run(async()=>{await api("foodtrucks/manage/"+b.dataset.toggle+"/",{method:"PATCH",body:{is_open:b.dataset.open!=="true"}});await go("business")}));
screen.querySelectorAll("[data-manage]").forEach(b=>b.onclick=()=>run(async()=>{const id=Number(b.dataset.manage);await manage(id);subscribe("truck",id,()=>refreshKitchen(id))}));
for(const t of trucks){
 const host=document.querySelector("#manage-"+t.id);
 const panel=document.createElement("div");panel.className="card catalogue-editor";
 panel.innerHTML='<h3>Truck settings</h3><form><label>Name<input name="name" required></label><label>Location<input name="location"></label><label>Description<textarea name="description"></textarea></label><label><input type="checkbox" name="is_active">Active</label><label><input type="checkbox" name="auto_accept_orders">Automatically accept paid orders</label><button>Save settings</button></form><p><a href="/?truck='+t.id+'" target="_blank" rel="noopener">Open public ordering page</a></p><button data-copy>Copy ordering link</button> <button data-edit>Open catalogue editor</button><div data-editor></div>';
 host.before(panel);
 const editorForm=panel.querySelector("form");for(const key of ["name","location","description"])editorForm.elements[key].value=t[key]||"";for(const key of ["is_active","auto_accept_orders"])editorForm.elements[key].checked=!!t[key];
 editorForm.onsubmit=e=>{e.preventDefault();run(async()=>{const data=Object.fromEntries(new FormData(editorForm));data.is_active=editorForm.elements.is_active.checked;data.auto_accept_orders=editorForm.elements.auto_accept_orders.checked;await api("foodtrucks/manage/"+t.id+"/",{method:"PATCH",body:data});await go("business")})};
 panel.querySelector("[data-copy]").onclick=()=>run(async()=>{await navigator.clipboard.writeText(location.origin+"/?truck="+t.id);show("Ordering link copied.")});
 panel.querySelector("[data-edit]").onclick=()=>run(()=>editCatalogue(panel.querySelector("[data-editor]"),0,t.id));
}
if(state.user.roles.includes("Admin")){const section=document.createElement("section");section.className="card";section.innerHTML="<h2>Platform administration</h2><p>Grant owner roles and assign users to specific food trucks.</p><button type=\"button\">Manage users and ownership</button><div></div>";screen.prepend(section);section.querySelector("button").onclick=()=>run(()=>adminOwners(section.lastElementChild,trucks));}
if(!trucks.length){const hint=document.createElement("p");hint.textContent="No food trucks assigned. Create your own truck above, or ask a platform administrator to assign an existing truck.";screen.append(hint)}
const plans=list(await api("subscriptions/plans/")),subs=list(await api("subscriptions/")),invoices=list(await api("payments/invoices/"));
document.querySelector("#billing").innerHTML='<h2>Subscriptions & billing</h2><form id="subscribe"><label>Truck<select name="food_truck_id">'+trucks.map(t=>'<option value="'+t.id+'">'+esc(t.name)+'</option>').join("")+'</select></label><label>Plan<select name="plan_id">'+plans.filter(p=>p.audience==="truck").map(p=>'<option value="'+p.id+'">'+esc(p.name)+" · "+money(p.rate)+'</option>').join("")+'</select></label><button>Subscribe</button></form>'+subs.map(s=>'<p>Subscription #'+s.id+' · '+esc(s.status)+' <button data-sub="'+s.id+'">Cancel</button></p>').join("")+invoices.map(i=>'<p>Invoice '+esc(i.id)+' · '+money(i.total)+' · '+(i.paid_at?"Paid":"Unpaid")+' <button data-invoice="'+esc(i.id)+'" '+(i.paid_at?"disabled":"")+'>Pay</button></p>').join("")+'<div id="payment"></div>';
form("subscribe",async d=>{await api("subscriptions/",{method:"POST",body:{food_truck_id:Number(d.get("food_truck_id")),plan_id:Number(d.get("plan_id"))}});await go("business")});
screen.querySelectorAll("[data-sub]").forEach(b=>b.onclick=()=>run(async()=>{await api("subscriptions/"+b.dataset.sub+"/cancel/",{method:"POST",body:{}});await go("business")}));
screen.querySelectorAll("[data-invoice]").forEach(b=>b.onclick=()=>run(()=>pay("invoices/"+b.dataset.invoice+"/")));
}
async function manage(id){const target=document.querySelector("#manage-"+id),rows=list(await api("orders/manage/trucks/"+id+"/")),menus=list(await api("menu/manage/trucks/"+id+"/menus/"));const actions={confirmed:["accept","reject"],accepted:["prepare","reject"],preparing:["ready","reject"],ready:["complete"]};target.innerHTML='<h3>Incoming orders</h3><div id="kitchen-'+id+'">'+rows.map(o=>'<div class="card"><p>'+esc(o.status)+' · '+money(o.total)+'</p>'+o.items.map(i=>'<p>'+esc(i.name)+' × '+i.quantity+'</p>').join("")+(actions[o.status]||[]).map(a=>'<button data-action="'+o.id+":"+a+'">'+a+'</button>').join(" ")+'</div>').join("")+'</div><h3>Menus</h3><form id="menu-create"><input name="name" placeholder="Menu name" required><button>Create menu</button></form>'+menus.map(m=>'<details><summary>'+esc(m.name)+'</summary><form data-category="'+m.id+'"><input name="name" placeholder="Category name" required><button>Add category</button></form><button data-categories="'+m.id+'">View categories</button><div id="categories-'+m.id+'"></div></details>').join("");
target.querySelectorAll("[data-action]").forEach(b=>b.onclick=()=>run(async()=>{const [o,a]=b.dataset.action.split(":");await api("orders/manage/"+o+"/"+a+"/",{method:"POST",body:a==="reject"?{reason:"Rejected by owner"}:{}});await refreshKitchen(id)}));
form("menu-create",async d=>{await api("menu/manage/trucks/"+id+"/menus/",{method:"POST",body:{name:d.get("name"),is_active:true}});await manage(id)});
target.querySelectorAll("[data-category]").forEach(f=>f.onsubmit=e=>{e.preventDefault();run(async()=>{await api("menu/manage/menus/"+f.dataset.category+"/categories/",{method:"POST",body:Object.fromEntries(new FormData(f))});await manage(id)})});
target.querySelectorAll("[data-categories]").forEach(b=>b.onclick=()=>run(async()=>{const mid=b.dataset.categories,cats=list(await api("menu/manage/menus/"+mid+"/categories/"));document.querySelector("#categories-"+mid).innerHTML=cats.map(c=>'<form data-food="'+c.id+'"><h3>'+esc(c.name)+'</h3><input name="name" placeholder="Food name" required><input name="price" type="number" min="0" step=".01" required><button>Add food</button></form>').join("");target.querySelectorAll("[data-food]").forEach(f=>f.onsubmit=e=>{e.preventDefault();run(async()=>{await api("menu/manage/categories/"+f.dataset.food+"/items/",{method:"POST",body:Object.fromEntries(new FormData(f))});show("Food added")})})}));
}
window.addEventListener("online",()=>document.querySelector("#connection").textContent="Online");window.addEventListener("offline",()=>{document.querySelector("#connection").textContent="Offline";show("Internet connection required for ordering and payments.")});
if("serviceWorker" in navigator)navigator.serviceWorker.register("/sw.js").catch(()=>{});
async function bootstrap(){
 try{await restoreSession()}catch(e){show("Session restoration unavailable. Sign in again if needed.")}
 const initial=new URLSearchParams(location.search).get("truck");
 if(initial&&/^\d+$/.test(initial)){state.truck=Number(initial);await go("menu")}else await go("discover");
}


async function refreshKitchen(id){
 const g=generation,rows=list(await api("orders/manage/trucks/"+id+"/"));
 if(g!==generation)return;
 const target=document.querySelector("#kitchen-"+id);if(!target)return;
 const actions={confirmed:["accept","reject"],accepted:["prepare","reject"],preparing:["ready","reject"],ready:["complete"]};
 target.innerHTML=rows.map(o=>'<div class="card"><p>'+esc(o.status)+' · '+money(o.total)+'</p>'+o.items.map(i=>'<p>'+esc(i.name)+' × '+i.quantity+'</p>').join("")+(actions[o.status]||[]).map(a=>'<button data-action="'+o.id+":"+a+'">'+a+'</button>').join(" ")+'</div>').join("")||"<p>No paid orders yet.</p>";
 target.querySelectorAll("[data-action]").forEach(b=>b.onclick=()=>run(async()=>{const [o,a]=b.dataset.action.split(":");await api("orders/manage/"+o+"/"+a+"/",{method:"POST",body:a==="reject"?{reason:"Rejected by owner"}:{}});await refreshKitchen(id)}));
}

const catalogueLevels=[
 {name:"menu",collection:id=>"menu/manage/trucks/"+id+"/menus/",detail:id=>"menu/manage/menus/"+id+"/",fields:[["name","text"],["description","textarea"],["is_active","bool"]]},
 {name:"category",collection:id=>"menu/manage/menus/"+id+"/categories/",detail:id=>"menu/manage/categories/"+id+"/",fields:[["name","text"],["sort_order","int"],["is_active","bool"]]},
 {name:"food item",collection:id=>"menu/manage/categories/"+id+"/items/",detail:id=>"menu/manage/items/"+id+"/",fields:[["name","text"],["description","textarea"],["price","decimal"],["sort_order","int"],["is_available","bool"]]},
 {name:"modifier group",collection:id=>"menu/manage/items/"+id+"/modifier-groups/",detail:id=>"menu/manage/modifier-groups/"+id+"/",fields:[["name","text"],["min_selections","int"],["max_selections","int"],["is_active","bool"]]},
 {name:"modifier option",collection:id=>"menu/manage/modifier-groups/"+id+"/options/",detail:id=>"menu/manage/options/"+id+"/",fields:[["name","text"],["price_delta","decimal"],["is_available","bool"]]}
];
async function allPages(path){
 const result=[];let page=1;
 while(true){const r=await api(path+(path.includes("?")?"&":"?")+"page="+page);if(Array.isArray(r))return r;result.push(...r.results);if(!r.next)return result;page++}
}
function catalogueForm(level,record,onSave){
 const form=document.createElement("form");
 for(const [name,type] of level.fields){const label=document.createElement("label");label.textContent=name.replaceAll("_"," ");const input=document.createElement(type==="textarea"?"textarea":"input");input.name=name;
 if(type==="bool"){input.type="checkbox";input.checked=record?!!record[name]:true}
 else{if(type==="int"||type==="decimal"){input.type="number";input.min=name==="max_selections"?"1":"0";input.step=type==="decimal"?".01":"1";input.required=true}else if(type!=="textarea"){input.type="text";input.required=name==="name"}input.value=record?.[name]??(type==="int"?(name==="max_selections"?1:0):type==="decimal"?"0.00":"")}
 label.append(input);form.append(label)}
 const button=document.createElement("button");button.textContent=record?"Save changes":"Create "+level.name;form.append(button);const status=document.createElement("p");status.setAttribute("role","status");form.append(status);
 form.onsubmit=e=>{e.preventDefault();run(async()=>{const body={};for(const [name,type] of level.fields){const input=form.elements[name];body[name]=type==="bool"?input.checked:type==="int"?Number(input.value):input.value}try{await onSave(body);status.textContent="Saved.";status.className="saved"}catch(e){status.textContent=e.message;status.className="editor-error"}})};return form
}
async function editCatalogue(host,index,parent){
 const level=catalogueLevels[index],rows=await allPages(level.collection(parent));if(!host.isConnected)return;
 host.replaceChildren();const title=document.createElement("h3");title.textContent=level.name+" management";host.append(title);
 const create=document.createElement("details");const summary=document.createElement("summary");summary.textContent="Add "+level.name;create.append(summary,catalogueForm(level,null,async body=>{await api(level.collection(parent),{method:"POST",body});await editCatalogue(host,index,parent)}));host.append(create);
 for(const row of rows){const detail=document.createElement("details");const heading=document.createElement("summary");heading.textContent=row.name;detail.append(heading,catalogueForm(level,row,async body=>{const updated=await api(level.detail(row.id),{method:"PATCH",body});heading.textContent=updated.name}));
 if(index+1<catalogueLevels.length){const button=document.createElement("button");button.type="button";button.textContent="Manage "+catalogueLevels[index+1].name+"s";const child=document.createElement("div");child.className="nested";button.onclick=()=>run(()=>editCatalogue(child,index+1,row.id));detail.append(button,child)}host.append(detail)}
}
run(bootstrap);

async function adminOwners(host,trucks){
 const users=await allPages("accounts/users/");if(!host.isConnected)return;
 host.replaceChildren();
 const makeSelect=(items,label)=>{const s=document.createElement("select");for(const item of items){const o=document.createElement("option");o.value=item.id;o.textContent=label(item);s.append(o)}return s};
 const user=makeSelect(users,u=>u.username+" · "+u.roles.join(", "));
 const grant=document.createElement("button");grant.textContent="Grant Food Truck Owner role";grant.disabled=!users.length;
 grant.onclick=()=>run(async()=>{await api("accounts/users/"+user.value+"/roles/",{method:"POST",body:{role:"Food Truck Owner"}});await adminOwners(host,trucks);show("Owner role granted.")});
 host.append(user,grant);
 if(!trucks.length){host.append(document.createTextNode(" Create a food truck before assigning owners."));return}
 const truck=makeSelect(trucks,t=>t.name);
 const owners=document.createElement("div");
 const eligible=makeSelect(users.filter(u=>u.roles.includes("Food Truck Owner")),u=>u.username);
 const add=document.createElement("button");add.textContent="Assign selected owner to truck";add.disabled=!eligible.options.length;
 async function refresh(){const data=await api("foodtrucks/manage/"+truck.value+"/owners/");owners.replaceChildren();const h=document.createElement("h3");h.textContent="Current owners";owners.append(h);
 for(const id of data.owner_ids){const row=document.createElement("p");row.textContent=(users.find(u=>u.id===id)?.username||"User #"+id)+" ";const remove=document.createElement("button");remove.textContent="Remove";remove.disabled=data.owner_ids.length<=1;remove.onclick=()=>run(async()=>{await api("foodtrucks/manage/"+truck.value+"/owners/",{method:"DELETE",body:{user_id:id}});await refresh();show("Owner removed.")});row.append(remove);owners.append(row)}}
 truck.onchange=()=>run(refresh);
 add.onclick=()=>run(async()=>{await api("foodtrucks/manage/"+truck.value+"/owners/",{method:"POST",body:{user_id:Number(eligible.value)}});await refresh();show("Owner assigned.")});
 host.append(truck,eligible,add,owners);await refresh();
}
