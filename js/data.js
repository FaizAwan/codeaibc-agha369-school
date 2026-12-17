/* ============================================================
   data.js — the ONLY file that touches localStorage.
   Screens never touch localStorage directly, so this layer can
   later be replaced by an API (Python + PostgreSQL) without
   rewriting any screen.
   API per module: list(mod), get(mod,id), create(mod,obj),
   update(mod,id,obj), remove(mod,id), close(mod,id,verb,reason)
   ============================================================ */
const STORAGE_KEY = "qist-ledger-demo-v1";

const NO_DELETE = ["contracts","downPayments","instalments","commissions","expenses",
  "cashClosings","auditLog","subscriptions","subscriptionPayments"]; // cancel/reverse only

let DB = {};
try { DB = JSON.parse(localStorage.getItem(STORAGE_KEY)) || {}; } catch { DB = {}; }

function persist(){ try{ localStorage.setItem(STORAGE_KEY, JSON.stringify(DB)); }catch(e){ console.error("Save failed",e); } }

/* ---------- generic CRUD ---------- */
function list(mod){ return DB[mod] || []; }
function get(mod,id){ return list(mod).find(r => r.id === Number(id)); }
function nextId(mod){ return list(mod).reduce((m,r)=>Math.max(m,r.id),0)+1; }

function create(mod,obj){
  obj.id = nextId(mod);
  obj.createdAt = new Date().toISOString();
  list(mod).push(obj);
  audit(mod,"create",obj.id,"Record created");
  persist();
  return obj;
}
function update(mod,id,changes){
  const rec = get(mod,id);
  if(!rec) return null;
  Object.assign(rec,changes);
  audit(mod,"update",id,"Record updated");
  persist();
  return rec;
}
function remove(mod,id){
  if(NO_DELETE.includes(mod)) throw new Error("This record cannot be deleted. Use Cancel or Reverse with a reason.");
  const arr = list(mod);
  const i = arr.findIndex(r=>r.id===Number(id));
  if(i>-1){ const [rec]=arr.splice(i,1); audit(mod,"delete",rec.id,"Record deleted"); persist(); }
}
/* financial records: never erased — closed with who/when/why */
function close(mod,id,verb,reason){
  const rec = get(mod,id);
  if(!rec) return null;
  rec.status = verb==="cancel" ? "cancelled" : "reversed";
  rec.closeReason = reason;
  rec.closedAt = new Date().toISOString();
  rec.closedBy = App.role || "owner";
  audit(mod,verb,id,reason);
  persist();
  return rec;
}
function audit(mod,action,id,detail){
  DB.auditLog = DB.auditLog || [];
  DB.auditLog.push({ id: nextId("auditLog"), module:mod, action, entityId:id,
    by: App.role || "owner", detail, at:new Date().toISOString() });
}

/* ---------- instalment integrity rule ----------
   down payment + paid instalments + balance === agreed price  */
function contractPaid(cid){
  const c = get("contracts",cid); if(!c) return 0;
  // Down payments are stored as amountPkr (the field name used everywhere).
  const down = list("downPayments").filter(d=>d.contractId===cid && d.status!=="reversed")
    .reduce((s,d)=>s+num(d.amountPkr),0);
  const paid = list("instalments").filter(i=>i.contractId===cid && i.status==="paid")
    .reduce((s,i)=>s+num(i.paidAmount),0);
  return down+paid;
}
function contractBalance(cid){
  const c = get("contracts",cid); if(!c) return 0;
  return Math.max(0, num(c.agreedPrice) - contractPaid(cid));
}
function num(v){ return Number(v)||0; }
function money(v){ return "PKR " + num(v).toLocaleString("en-PK"); }

/* generate instalments so that down + sum(instalments) === price */
function generateInstalments(contractId, price, down, months, startDate){
  const remain = price - down;
  const base = Math.floor(remain/months);
  const rows = [];
  const start = new Date(startDate);
  for(let m=0;m<months;m++){
    const due = new Date(start); due.setMonth(due.getMonth()+m+1);
    const amount = (m===months-1) ? remain - base*(months-1) : base;
    rows.push({ contractId, no:m+1, dueDate:due.toISOString().slice(0,10),
      amount, paidAmount:0, status:"pending" });
  }
  rows.forEach(r=>create("instalments",r));
  return rows;
}

/* ---------- export / import ---------- */
function exportData(){ return JSON.stringify(DB,null,2); }
function importData(json){
  const obj = JSON.parse(json); // throws on bad JSON — caller catches
  if(typeof obj!=="object"||obj===null||Array.isArray(obj)) throw new Error("Not a valid backup file");
  DB = obj; persist();
}

/* ---------- seed: DEMO data only (clearly sample values) ---------- */
function seed(){
  if(localStorage.getItem(STORAGE_KEY)) return;
  const today = new Date();
  const iso = d => d.toISOString().slice(0,10);
  const daysAgo = n => { const d=new Date(today); d.setDate(d.getDate()-n); return iso(d); };

  DB.tenants=[{id:1,name:"Qist Traders (Demo)",slug:"qist-demo",ownerEmail:"owner@demo.pk",is_active:true,createdAt:daysAgo(90)}];
  DB.plans=[{id:1,name:"Standard",pricePkr:6000,billingCycle:"monthly",isActive:true,createdAt:daysAgo(90)}];
  DB.subscriptions=[{id:1,tenantId:1,planId:1,startsOn:daysAgo(30),endsOn:iso(new Date(today.getTime()+335*864e5)),status:"active",createdAt:daysAgo(30)}];
  DB.subscriptionPayments=[{id:1,subscriptionId:1,tenantId:1,amountPkr:6000,method:"bank_transfer",reference:"DEMO-REF-001",status:"approved",createdAt:daysAgo(30)}];
  DB.branches=[{id:1,name:"Main Branch (Demo)",address:"Sample address, Lahore",phone:"0300-0000000",createdAt:daysAgo(80)}];
  DB.users=[
    {id:1,name:"Owner (Demo)",role:"owner",branchId:1,phone:"0300-0000001",createdAt:daysAgo(80)},
    {id:2,name:"Salesman (Demo)",role:"salesman",branchId:1,phone:"0300-0000002",createdAt:daysAgo(80)},
    {id:3,name:"Recovery Officer (Demo)",role:"recovery",branchId:1,phone:"0300-0000003",createdAt:daysAgo(80)},
    {id:4,name:"Customer Portal (Demo)",role:"customer",branchId:1,phone:"0300-0000004",createdAt:daysAgo(80)}
  ];
  DB.customers=[
    {id:1,name:"Ahmed Raza (Demo)",phone:"0301-1111111",cnic:"35202-0000000-1",address:"Sample Town, Lahore",branchId:1,createdAt:daysAgo(60)},
    {id:2,name:"Fatima Noor (Demo)",phone:"0302-2222222",cnic:"35202-0000000-2",address:"Sample Town, Lahore",branchId:1,createdAt:daysAgo(50)},
    {id:3,name:"Bilal Hussain (Demo)",phone:"0303-3333333",cnic:"35202-0000000-3",address:"Sample Town, Lahore",branchId:1,createdAt:daysAgo(40)}
  ];
  DB.guarantors=[
    {id:1,name:"Usman Ali (Demo)",phone:"0304-4444444",cnic:"35202-0000000-4",customerId:1,createdAt:daysAgo(60)},
    {id:2,name:"Hina Tariq (Demo)",phone:"0305-5555555",cnic:"35202-0000000-5",customerId:2,createdAt:daysAgo(50)}
  ];
  DB.idDocuments=[
    {id:1,customerId:1,docType:"CNIC front",docNo:"35202-0000000-1",verified:true,createdAt:daysAgo(60)},
    {id:2,customerId:2,docType:"CNIC copy",docNo:"35202-0000000-2",verified:true,createdAt:daysAgo(50)}
  ];
  DB.products=[
    {id:1,name:"Refrigerator (Demo)",category:"Appliance",salePricePkr:58000,createdAt:daysAgo(70)},
    {id:2,name:"LED TV 43in (Demo)",category:"Electronics",salePricePkr:42000,createdAt:daysAgo(70)},
    {id:3,name:"Washing Machine (Demo)",category:"Appliance",salePricePkr:36000,createdAt:daysAgo(70)}
  ];
  DB.stock=[
    {id:1,productId:1,branchId:1,quantity:6,updatedAt:daysAgo(10)},
    {id:2,productId:2,branchId:1,quantity:9,updatedAt:daysAgo(10)},
    {id:3,productId:3,branchId:1,quantity:4,updatedAt:daysAgo(10)}
  ];
  DB.instalmentPlans=[
    {id:1,name:"6 months (Demo)",months:6,markupPercent:3,isActive:true,createdAt:daysAgo(70)},
    {id:2,name:"12 months (Demo)",months:12,markupPercent:5,isActive:true,createdAt:daysAgo(70)}
  ];
  DB.applications=[
    {id:1,customerId:1,productId:1,planId:2,requestedOn:daysAgo(20),status:"approved",notes:"Demo application",createdAt:daysAgo(20)},
    {id:2,customerId:3,productId:3,planId:1,requestedOn:daysAgo(5),status:"pending",notes:"Demo application",createdAt:daysAgo(5)}
  ];
  DB.approvals=[
    {id:1,applicationId:1,decidedBy:"Owner (Demo)",decidedOn:daysAgo(18),decision:"approved",remarks:"Demo approval",createdAt:daysAgo(18)}
  ];
  DB.contracts=[
    {id:1,contractNo:"CT-0001",customerId:1,productId:1,planId:2,agreedPrice:58000,downPayment:10000,months:12,startDate:daysAgo(18),status:"active",createdAt:daysAgo(18)}
  ];
  DB.downPayments=[{id:1,contractId:1,amountPkr:10000,paidOn:daysAgo(18),method:"cash",status:"posted",createdAt:daysAgo(18)}];
  // 12 instalments of 4000 each: 10000 down + 12x4000 = 58000 (the rule holds)
  const inst=[]; for(let m=0;m<12;m++){ const due=new Date(daysAgo(18)); due.setMonth(due.getMonth()+m+1);
    inst.push({id:m+1,contractId:1,no:m+1,dueDate:iso(due),amount:4000,paidAmount:0,
      status:m<2?"paid":(m===2?"overdue":"pending"),paidDate:m<2?iso(due):"",createdAt:daysAgo(18)}); }
  DB.instalments=inst;
  DB.recoveryVisits=[{id:1,contractId:1,officerId:3,visitedOn:daysAgo(3),outcome:"Promised to pay next week",notes:"Demo visit",createdAt:daysAgo(3)}];
  DB.lateReminders=[{id:1,contractId:1,sentOn:daysAgo(4),channel:"phone",message:"Demo reminder for overdue instalment",status:"sent",createdAt:daysAgo(4)}];
  DB.defaulters=[{id:1,contractId:1,reason:"Instalment overdue",flaggedOn:daysAgo(4),status:"open",createdAt:daysAgo(4)}];
  DB.recoveryOfficers=[{id:3,userId:3,name:"Recovery Officer (Demo)",area:"Sample Town",phone:"0300-0000003",createdAt:daysAgo(70)}];
  DB.commissions=[{id:1,officerId:3,contractId:1,month:daysAgo(35).slice(0,7),amountPkr:800,status:"posted",createdAt:daysAgo(35)}];
  DB.expenses=[
    {id:1,category:"Rent",description:"Shop rent (demo)",amountPkr:25000,spentOn:daysAgo(15),status:"posted",createdAt:daysAgo(15)},
    {id:2,category:"Transport",description:"Recovery visit fuel (demo)",amountPkr:1200,spentOn:daysAgo(3),status:"posted",createdAt:daysAgo(3)}
  ];
  DB.cashClosings=[{id:1,branchId:1,closingOn:daysAgo(1),openingCash:5000,collected:8000,expensesPaid:1200,closingCash:11800,status:"posted",createdAt:daysAgo(1)}];
  DB.settings=[{id:1,key:"businessName",value:"Qist Traders (Demo)"},{id:2,key:"currency",value:"PKR"},{id:3,key:"lateFeePkr",value:"200"}];
  DB.notifications=[{id:1,title:"Demo instalment overdue",body:"Contract CT-0001 has an overdue instalment.",isRead:false,createdAt:daysAgo(4)}];
  DB.contactMessages=[{id:1,name:"Website visitor (Demo)",email:"visitor@demo.pk",message:"Please share instalment plan details.",handled:false,createdAt:daysAgo(2)}];
  DB.auditLog=[{id:1,module:"system",action:"create",entityId:0,by:"system",detail:"Demo data loaded",at:daysAgo(1)}];
  persist();
}
seed();