/* app.js — hash router, dashboard, public pages, SaaS screens,
   export/import, and the "make this DYNAMIC?" page. */
const App = { role: localStorage.getItem("qist-role") || "owner" };

const ROUTES = ["home","about","features","services","contact","pricing","signup","login","dynamic","dashboard","superadmin"];
const PUBLIC_NAV = [["#home","Home"],["#about","About"],["#features","Features"],["#services","Services"],["#contact","Contact"],["#pricing","Pricing"]];

function nav(){
  const hash = (location.hash || "#home").slice(1);
  const isApp = !ROUTES.includes(hash) || ["dashboard","superadmin"].includes(hash);
  document.body.classList.toggle("app-on", isApp);
  const tn = document.getElementById("top-nav");
  if(isApp){
    tn.innerHTML = '<a href="#dashboard">Dashboard</a><a href="#home">Public site</a>'+
      '<span class="demo-note" style="color:var(--brand-tint);align-self:center">Role: '+esc(App.role)+' (demo)</span>';
  } else {
    tn.innerHTML = PUBLIC_NAV.map(([h,l])=>'<a href="'+h+'"'+(hash===h.slice(1)?' aria-current="page"':"")+'>'+l+'</a>').join("")+
      '<a href="#login">Login</a>';
  }
  renderSidebar(hash,isApp);
}
function renderSidebar(hash,isApp){
  const sb = document.getElementById("sidebar");
  if(!isApp){ sb.innerHTML=""; return; }
  let html = '<div class="side-group"><a class="side-link" href="#dashboard"'+(hash==="dashboard"?' aria-current="true"':"")+'>Dashboard</a>'+
    '<a class="side-link" href="#superadmin"'+(hash==="superadmin"?' aria-current="true"':"")+'>Super admin panel</a></div>';
  GROUPS.forEach(g=>{
    const mods = Object.entries(MOD).filter(([,c])=>c.group===g);
    if(!mods.length) return;
    html += '<div class="side-group"><h3>'+esc(GROUP_TITLES[g])+'</h3>'+
      mods.map(([k,c])=>'<a class="side-link" href="#'+k+'"'+(hash===k?' aria-current="true"':"")+'>'+esc(c.label)+'</a>').join("")+'</div>';
  });
  html += '<div class="side-group"><h3>Data</h3>'+
    '<button class="side-link" id="export-btn">Export JSON</button>'+
    '<button class="side-link" id="import-btn">Import JSON</button>'+
    '<button class="side-link" id="reset-btn">Reset demo data</button></div>';
  sb.innerHTML = html;
  document.getElementById("export-btn").onclick = exportJson;
  document.getElementById("import-btn").onclick = importJson;
  document.getElementById("reset-btn").onclick = ()=>{
    openModal('<h3>Reset demo data?</h3><p>All records in this browser are replaced with the original demo data.</p>'+
      '<div class="modal-actions"><button class="btn btn-ghost" id="m-cancel">Keep my data</button><button class="btn btn-danger" id="m-yes">Reset</button></div>');
    document.getElementById("m-cancel").onclick = closeModal;
    document.getElementById("m-yes").onclick = ()=>{ localStorage.removeItem(STORAGE_KEY); location.reload(); };
  };
}
function exportJson(){
  const blob = new Blob([exportData()],{type:"application/json"});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "qist-ledger-backup.json"; a.click();
  URL.revokeObjectURL(a.href);
  toast("Backup downloaded.","ok");
}
function importJson(){
  const inp = document.createElement("input");
  inp.type = "file"; inp.accept = "application/json";
  inp.onchange = ()=>{
    const f = inp.files[0]; if(!f) return;
    const rd = new FileReader();
    rd.onload = ()=>{ try{ importData(rd.result); toast("Data imported.","ok"); route(); }
      catch(err){ toast("Import failed: "+err.message,"bad"); } };
    rd.readAsText(f);
  };
  inp.click();
}

/* ---------- router ---------- */
function route(){
  closeModal();
  const hash = (location.hash || "#home").slice(1);
  nav();
  const main = document.getElementById("main-content");
  if(hash==="dashboard"){ renderDashboard(); }
  else if(hash==="superadmin"){ renderSuperAdmin(); }
  else if(hash==="dynamic"){ renderDynamic(); }
  else if(MOD[hash]){ renderList(hash); }
  else if(PAGES[hash]){ main.innerHTML = PAGES[hash](); }
  else { location.hash = "#home"; }
  window.scrollTo(0,0);
  main.focus({preventScroll:true});
}

/* ---------- dashboard (all totals computed from the data) ---------- */
function renderDashboard(){
  const contracts = list("contracts").filter(c=>c.status==="active");
  const agreed = contracts.reduce((s,c)=>s+num(c.agreedPrice),0);
  const collected = contracts.reduce((s,c)=>s+contractPaid(c.id),0);
  const outstanding = contracts.reduce((s,c)=>s+contractBalance(c.id),0);
  const overdue = list("instalments").filter(i=>i.status==="overdue");
  const expenses = list("expenses").filter(e=>e.status==="posted").reduce((s,e)=>s+num(e.amountPkr),0);
  const stockUnits = list("stock").reduce((s,r)=>s+num(r.quantity),0);
  const main = document.getElementById("main-content");
  main.innerHTML =
    '<div class="banner"><p><strong>Do you want to make this DYNAMIC?</strong> '+
    'This demo stores data only in this browser. See the upgrade path to Python + PostgreSQL.</p>'+
    '<a class="btn btn-accent" href="#dynamic">See how</a></div>'+
    '<h2>Dashboard</h2><p class="demo-note">All figures below are calculated from the demo data in this browser — nothing is invented.</p>'+
    '<div class="grid g3" style="margin-bottom:var(--s5)">'+
      kpi("Active contracts",contracts.length)+kpi("Agreed price total",money(agreed))+
      kpi("Collected (down + instalments)",money(collected))+kpi("Outstanding balance",money(outstanding))+
      kpi("Overdue instalments",overdue.length)+kpi("Expenses (posted)",money(expenses))+
      kpi("Customers",list("customers").length)+kpi("Units in stock",stockUnits)+
      kpi("Open defaulters",list("defaulters").filter(d=>d.status==="open").length)+
    '</div>'+
    '<div class="grid g2">'+
      '<div class="card"><h3>Recovery snapshot</h3><dl class="dl">'+
        '<dt>Recovery rate</dt><dd>'+(agreed?Math.round(collected*100/agreed)+"% of agreed price":"—")+'</dd>'+
        '<dt>Overdue amount</dt><dd>'+money(overdue.reduce((s,i)=>s+(num(i.amount)-num(i.paidAmount)),0))+'</dd>'+
        '<dt>Open defaulters</dt><dd>'+list("defaulters").filter(d=>d.status==="open").length+'</dd></dl></div>'+
      '<div class="card"><h3>Reports</h3><p>Printable, computed from this data:</p>'+
        '<button class="btn btn-primary" id="rep-inst">Instalment report</button> '+
        '<button class="btn btn-ghost" id="rep-exp">Expense report</button> '+
        '<button class="btn btn-ghost" id="rep-def">Defaulter report</button></div>'+
    '</div>';
  // Each caller passes its real module so money/ref/status cells format correctly.
  document.getElementById("rep-inst").onclick = ()=>printReport("Instalment report","instalments",list("instalments"),["contractId","no","dueDate","amount","paidAmount","status"]);
  document.getElementById("rep-exp").onclick = ()=>printReport("Expense report","expenses",list("expenses"),["category","description","amountPkr","spentOn","status"]);
  document.getElementById("rep-def").onclick = ()=>printReport("Defaulter report","defaulters",list("defaulters"),["contractId","reason","flaggedOn","status"]);
}
function kpi(label,value){ return '<div class="kpi"><b>'+esc(value)+'</b><span>'+esc(label)+'</span></div>'; }
function printReport(title,mod,rows,cols){
  const body = rows.map(r=>'<tr>'+cols.map(c=>'<td>'+esc(fmtCell(mod,c,r))+'</td>').join("")+'</tr>').join("");
  const w = window.open("","_blank");
  if(!w){ toast("Allow pop-ups to print reports.","bad"); return; }
  w.document.write('<html><head><title>'+title+'</title></head><body><h1>'+title+'</h1>'+
    '<table border="1" cellpadding="6"><thead><tr>'+cols.map(c=>'<th>'+c+'</th>').join("")+'</tr></thead><tbody>'+body+'</tbody></table></body></html>');
  w.document.close(); w.print();
}

/* ---------- super admin panel ---------- */
function renderSuperAdmin(){
  const tenants = list("tenants");
  const subs = list("subscriptions");
  const pays = list("subscriptionPayments").filter(p=>p.status==="approved");
  const mrr = subs.filter(s=>s.status==="active").length*6000;
  document.getElementById("main-content").innerHTML =
    '<div class="banner"><p><strong>Do you want to make this DYNAMIC?</strong> This panel is a demo on browser data only.</p><a class="btn btn-accent" href="#dynamic">See how</a></div>'+
    '<h2>Super admin panel</h2><p class="demo-note">Platform-level view. Manage the detail in the SaaS modules in the sidebar.</p>'+
    '<div class="grid g3" style="margin-bottom:var(--s5)">'+
      kpi("Tenants",tenants.length)+kpi("Active subscriptions",subs.filter(s=>s.status==="active").length)+
      kpi("Monthly recurring revenue",money(mrr))+'</div>'+
    '<div class="card"><h3>Tenants</h3><div class="table-wrap"><table><thead><tr><th>Name</th><th>Owner email</th><th>Active</th></tr></thead><tbody>'+
      tenants.map(t=>'<tr><td>'+esc(t.name)+'</td><td>'+esc(t.ownerEmail)+'</td><td>'+(t.is_active?'<span class="tag ok">yes</span>':'<span class="tag bad">no</span>')+'</td></tr>').join("")+
    '</tbody></table></div><p><a class="btn btn-ghost" href="#tenants">Manage tenants</a> <a class="btn btn-ghost" href="#subscriptionPayments">Subscription payments ('+pays.length+' approved)</a></p></div>';
}

/* ---------- "make this DYNAMIC?" page ---------- */
function renderDynamic(){
  document.getElementById("main-content").innerHTML =
    '<h1>Do you want to make this DYNAMIC?</h1>'+
    '<div class="card"><h2>Where the data lives today</h2>'+
    '<p>Right now every record you create is saved with <strong>localStorage</strong>, inside <em>this browser only</em>. '+
    'If you open the app on another computer — or clear your browser data — the records are not there. '+
    'There are no real logins, no server and no shared database. That is why every screen is labelled a demo.</p>'+
    '<h2>The next step: Python and PostgreSQL</h2>'+
    '<p>To make this dynamic — real logins, many users (owner, salesman, recovery officer, customer), '+
    'several branches and tenants, and data that every user sees live — the same screens are connected to a '+
    '<strong>Python (Django) backend with a PostgreSQL database</strong> on a live server. '+
    'The screens do not need to be rewritten, because all data already flows through one file, <code>js/data.js</code>.</p>'+
    '<h3>Upgrade steps</h3><ul class="checks">'+
    '<li>1. Build the PostgreSQL schema (customers, contracts, instalments, audit log …) in <code>schema.sql</code>.</li>'+
    '<li>2. Create the Django project and models that mirror the 28 modules.</li>'+
    '<li>3. Expose a JSON API with list / get / create / update / delete, plus cancel and reverse with a reason.</li>'+
    '<li>4. Add real authentication with roles and permissions (no demo role switcher).</li>'+
    '<li>5. Replace the functions inside <code>js/data.js</code> with <code>fetch()</code> calls to the API — no screen changes.</li>'+
    '<li>6. Deploy to a live server with HTTPS and take regular database backups.</li></ul>'+
    '<p><a class="btn btn-primary" href="#dashboard">Back to dashboard</a></p></div>';
}

/* ---------- public + SaaS pages ---------- */
const PAGES = {
  home: ()=>'<div class="hero"><h1>Sell on instalments. Recover every qist.</h1>'+
    '<p>Qist Ledger is a demo console for instalment (Qist) sales: customers, contracts, monthly instalments, recovery visits and cash closing — all in one place.</p>'+
    '<a class="btn btn-accent" href="#dashboard">Open the demo dashboard</a> <a class="btn btn-ghost" href="#pricing" style="color:#fff;border-color:rgba(255,255,255,.4)">See pricing</a></div>'+
    '<div class="grid g3">'+["Customers and guarantors","Contracts with instalment plans","Recovery visits and defaulters","Down payments and cash closing","Commissions and expenses","Audit log on every change"]
      .map(t=>'<div class="card"><h3>'+t+'</h3></div>').join("")+'</div>'+
    '<p class="demo-note">Demo only — sample data, no real sales.</p>',
  about: ()=>'<h1>About</h1><div class="card"><p>Qist Ledger is a teaching project: a complete instalment-sales console built with plain HTML, CSS and JavaScript. It shows how a small goods business that sells on monthly instalments can track applications, approvals, contracts, recovery and cash — and how the same screens can later be connected to a Python + PostgreSQL backend.</p></div>',
  features: ()=>'<h1>Features</h1><div class="grid g2">'+[
    ["28 modules","Every module has create, read, update and delete with search, filter, sort, pagination and a detail view."],
    ["Instalment integrity","Down payment + paid instalments + remaining balance always equals the agreed price."],
    ["Financial safety","Contracts, payments, commissions, expenses and cash closings are never erased — they are cancelled or reversed with a reason."],
    ["Audit log","Every create, update, delete, cancel and reverse is written automatically. Read-only for everyone."],
    ["Reports and backup","Printable reports, JSON export and import, all computed from your data."],
    ["SaaS layer","Tenants, plans at PKR 6,000 per month, subscriptions and subscription payments (demo)."]]
    .map(([h,p])=>'<div class="card"><h3>'+h+'</h3><p>'+p+'</p></div>').join("")+'</div>',
  services: ()=>'<h1>Services</h1><div class="grid g2">'+[
    ["Instalment sales","Register customers and guarantors, verify identity documents, and sell products on 6 or 12 month plans."],
    ["Recovery tracking","Recovery visits, late reminders, defaulter flags and officer commissions."],
    ["Cash management","Down payments, daily cash closing, expenses and printable reports."]]
    .map(([h,p])=>'<div class="card"><h3>'+h+'</h3><p>'+p+'</p></div>').join("")+'</div>',
  contact: ()=>'<h1>Contact us</h1><div class="card"><form id="contact-form" novalidate>'+
    '<div class="field"><label for="cf-name">Name *</label><input id="cf-name" required></div>'+
    '<div class="field"><label for="cf-email">Email *</label><input id="cf-email" type="email" required></div>'+
    '<div class="field"><label for="cf-msg">Message *</label><textarea id="cf-msg" required></textarea><p class="err" id="cf-err"></p></div>'+
    '<button class="btn btn-primary" type="submit">Send message</button>'+
    '<p class="demo-note">Demo form — the message is saved in this browser only.</p></form></div>',
  pricing: ()=>'<h1>Pricing</h1><div class="card" style="max-width:420px"><h3>Standard plan</h3>'+
    '<p class="price">PKR 6,000 <span style="font-size:1rem;color:var(--ink-faint)">/ month</span></p>'+
    '<ul class="checks"><li>All 28 modules</li><li>Unlimited customers and contracts</li><li>Recovery and cash closing</li><li>Audit log and reports</li><li>JSON backup</li></ul>'+
    '<a class="btn btn-primary" href="#signup">Sign up (demo)</a><p class="demo-note">Demo pricing page — no payment is taken.</p></div>',
  signup: ()=>'<h1>Sign up</h1><div class="card" style="max-width:480px"><form id="su-form" novalidate>'+
    '<div class="field"><label for="su-name">Business name *</label><input id="su-name" required></div>'+
    '<div class="field"><label for="su-email">Owner email *</label><input id="su-email" type="email" required></div>'+
    '<p class="demo-note">This is a demo. No real account is created and no password is collected. The next step is the Python + PostgreSQL upgrade with real logins.</p>'+
    '<button class="btn btn-primary" type="submit">Create demo account</button></form></div>',
  login: ()=>'<h1>Login</h1><div class="card" style="max-width:480px">'+
    '<p class="demo-note">Demo login with a role switcher. No password is collected and nothing is verified — this only changes which demo role label is shown.</p>'+
    '<div class="field"><label for="role-sel">Choose demo role</label><select id="role-sel">'+
    ["owner","salesman","recovery","customer"].map(r=>'<option '+(App.role===r?"selected":"")+'>'+r+'</option>').join("")+'</select></div>'+
    '<button class="btn btn-primary" id="login-btn">Enter demo as this role</button></div>'
};

/* ---------- boot ---------- */
function init(){
  document.getElementById("dynamic-btn").onclick = ()=>{ location.hash = "#dynamic"; };
  document.getElementById("menu-btn").onclick = ()=>{
    document.body.classList.toggle("nav-open");
    document.getElementById("menu-btn").setAttribute("aria-expanded", document.body.classList.contains("nav-open"));
  };
  document.addEventListener("click",e=>{
    const a = e.target.closest('a[href^="#"]');
    if(a && document.body.classList.contains("nav-open")) document.body.classList.remove("nav-open");
  });
  document.addEventListener("submit",e=>{
    if(e.target.id==="contact-form"){
      e.preventDefault();
      const name=document.getElementById("cf-name").value.trim(),
            email=document.getElementById("cf-email").value.trim(),
            msg=document.getElementById("cf-msg").value.trim();
      const err=document.getElementById("cf-err");
      if(!name||!msg){ err.textContent="Name and message are required."; return; }
      if(!/^\S+@\S+\.\S+$/.test(email)){ err.textContent="Please enter a valid email address."; return; }
      create("contactMessages",{name,email,message:msg,handled:false});
      e.target.reset();
      toast("Message saved (demo). Thank you!","ok");
    }
    if(e.target.id==="su-form"){
      e.preventDefault();
      const name=document.getElementById("su-name").value.trim(),
            email=document.getElementById("su-email").value.trim();
      if(!name){ toast("Business name is required.","bad"); return; }
      if(!/^\S+@\S+\.\S+$/.test(email)){ toast("Please enter a valid email address.","bad"); return; }
      create("tenants",{name,slug:name.toLowerCase().replace(/[^a-z0-9]+/g,"-").slice(0,40),ownerEmail:email,is_active:true});
      toast("Demo tenant created in this browser. No real account or password was collected.","ok");
      location.hash = "#dashboard";
    }
  });
  window.addEventListener("hashchange",route);
  route();
}
window.addEventListener("DOMContentLoaded",init);