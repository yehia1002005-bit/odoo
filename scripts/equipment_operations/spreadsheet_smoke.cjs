// Native Odoo Spreadsheet UI, using isolated review credentials outside source control.
const fs=require('fs'), path=require('path'), assert=require('node:assert/strict'), {chromium}=require('playwright');
(async()=>{
 const s=JSON.parse(fs.readFileSync(process.env.EQ_REVIEW_SETTINGS||'/workspace/eq-visual-review-settings.json','utf8'));
 const base=process.env.EQ_REVIEW_URL||'http://127.0.0.1:8069';
 const b=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 try {
  const c=await b.newContext({viewport:{width:1440,height:1080}});
  const auth=await c.request.post(base+'/web/session/authenticate',{data:{jsonrpc:'2.0',method:'call',params:{db:s.database,login:s.login,password:s.password}}});assert((await auth.json()).result.uid);
  async function rpc(model,method,args,kwargs={}){const r=await c.request.post(base+'/web/dataset/call_kw/'+model+'/'+method,{data:{jsonrpc:'2.0',method:'call',params:{model,method,args,kwargs}}});const p=await r.json();assert(!p.error,JSON.stringify(p.error));return p.result;}
  const [a]=await rpc('ir.actions.client','search_read',[[['tag','=','action_spreadsheet_dashboard']],['id']],{limit:1});
  const p=await c.newPage(),errors=[],sources=[];p.on('pageerror',e=>errors.push(e.message));
  p.on('request',r=>{if(r.method()==='POST'&&r.url().includes('/web/dataset/')){let d=r.postDataJSON();if(d?.params?.model==='equipment.operation.log')sources.push({method:d.params.method,arguments:d.params.args});}});
  await p.goto(base+'/odoo/action-'+a.id);
  const dataReady=p.waitForResponse(r=>r.url().includes('equipment.operation.log/formatted_read_grouping_sets'));
  await p.getByText(/Approved Equipment Operations|تشغيل المعدات المعتمد/,{exact:true}).first().click({timeout:60000});
  await p.locator('.o-spreadsheet').waitFor({timeout:60000});const dataResponse=await (await dataReady).json();assert(!dataResponse.error);
  await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  assert.equal(errors.length,0,JSON.stringify(errors));assert(sources.length,'Native approved-log data query missing');
  const dir=path.resolve(__dirname,'../../docs/equipment_operations/evidence/gap-1.3');
  await p.screenshot({path:path.join(dir,'spreadsheet-rendered.png')});
  fs.writeFileSync(path.join(dir,'spreadsheet-browser.json'),JSON.stringify({rendered:'PASS',javascript_errors:errors,live_source_requests:sources},null,2));
  console.log(JSON.stringify({native_spreadsheet:'PASS',live_queries:sources.length,browser_errors:errors.length}));
 } finally {await b.close();}
})().catch(e=>{console.error(e);process.exit(1)});
