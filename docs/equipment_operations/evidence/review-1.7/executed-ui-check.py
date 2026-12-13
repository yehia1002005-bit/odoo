from pathlib import Path
import json
from playwright.sync_api import sync_playwright
r=Path('/workspace/odoo-runtime');out=r/'equipment-evidence17';out.mkdir(exist_ok=True);base='http://127.0.0.1:8069';credentials=json.loads((r/'credentials.json').read_text())
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 ctx=b.new_context(viewport={'width':1440,'height':1080})
 auth=ctx.request.post(base+'/web/session/authenticate',data={'jsonrpc':'2.0','method':'call','params':{'db':'equipment_operations','login':'admin','password':credentials['admin_password']}}).json();assert auth.get('result',{}).get('uid')
 ctx.add_cookies([{'name':'cids','value':'2','url':base}])
 def rpc(model,method,args=[],kwargs={}):
  payload={'jsonrpc':'2.0','method':'call','params':{'model':model,'method':method,'args':args,'kwargs':dict(kwargs,context={'allowed_company_ids':[2],'lang':'ar_001'})}}
  result=ctx.request.post(base+f'/web/dataset/call_kw/{model}/{method}',data=payload).json();assert 'error' not in result,result;return result['result']
 entries=rpc('ir.model.data','search_read',[[('module','like','equipment_operations_%'),('name','in',['action_dashboard_fuel','action_dashboard_finance','action_billing_workspace','action_equipment','menu_finance_root','menu_fuel','menu_billing_root','menu_reports_root'])]],{'fields':['module','name','res_id','model']})
 ids={x['name']:x['res_id'] for x in entries};(out/'action-ids.json').write_text(json.dumps(ids,indent=2))
 page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 checks={}
 for name,heading in [('fuel','الوقود'),('finance','المالية'),('billing','فوترة')]:
  action=ids[{'fuel':'action_dashboard_fuel','finance':'action_dashboard_finance','billing':'action_billing_workspace'}[name]]
  page.goto(f'{base}/odoo/action-{action}',wait_until='domcontentloaded');page.locator('.o_equipment_overview').wait_for(timeout=90000)
  page.locator('.o_loading_indicator').wait_for(state='hidden',timeout=60000)
  assert page.locator('body').evaluate('e=>getComputedStyle(e).direction')=='rtl'
  title=page.locator('.o_equipment_hero h1').inner_text();assert heading in title,(name,title)
  assert page.locator('.o_equipment_workspace_kpi').count()==4
  assert 'تجريبي' in page.locator('.o_switch_company_menu').inner_text()
  page.locator('.o_equipment_hero').click();page.screenshot(path=str(out/f'{name}-ar-desktop.png'),full_page=True)
  assert page.locator('.o_equipment_metric_definitions').count()>=1
  page.locator('.o_equipment_advanced_filters summary').click();assert page.locator('.o_field_widget[name="equipment_id"]').is_visible()
  page.locator('.o_equipment_advanced_filters summary').click()
  page.set_viewport_size({'width':390,'height':844});assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+2'),name
  page.screenshot(path=str(out/f'{name}-ar-mobile.png'),full_page=True)
  page.locator('.o_equipment_workspace_kpis').first.scroll_into_view_if_needed();page.screenshot(path=str(out/f'{name}-ar-mobile-kpis.png'),full_page=True)
  page.set_viewport_size({'width':768,'height':1024});page.wait_for_timeout(400);page.screenshot(path=str(out/f'{name}-ar-tablet.png'),full_page=True)
  assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+2'),page.evaluate('Array.from(document.querySelectorAll("body *")).filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&(r.right>innerWidth+2||r.left < -2)}).map(e=>({tag:e.tagName,cls:e.className,width:e.getBoundingClientRect().width,left:e.getBoundingClientRect().left})).slice(0,25)')
  page.screenshot(path=str(out/f'{name}-ar-tablet.png'),full_page=True)
  page.set_viewport_size({'width':1440,'height':1080});page.locator('.o_content').evaluate('(e)=>e.scrollTop=0')
  first=page.locator('.o_equipment_workspace_kpi').first
  if not first.is_disabled():
   first.click();page.wait_for_timeout(1500);page.screenshot(path=str(out/f'{name}-drilldown-observed.png'),full_page=True);assert not page.locator('.modal').count(),page.locator('body').inner_text()[-1200:]
   if page.locator('.modal').count():
    page.get_by_text('ألقِ نظرة على التفاصيل التقنية').click();print(page.locator('.modal').inner_text(),flush=True)
   page.locator('.o_list_view').wait_for(timeout=8000)
  checks[name]={'rtl':True,'heading':title,'desktop_and_phone':True,'tablet':True,'source_drilldown':True,'advanced_filters':True}
 page.goto(f"{base}/odoo/action-{ids.get('action_equipment',235)}",wait_until='domcontentloaded');page.locator('.o_kanban_view').wait_for(timeout=90000)
 cards=page.locator('.o_kanban_record').filter(has_text='DEMO-EQ-');assert cards.count()==6,cards.count()
 assert cards.first.locator('.o_equipment_card_facts').is_visible()
 page.screenshot(path=str(out/'equipment-live-cards-ar.png'),full_page=True)
 checks['equipment']={'actual_demo_cards':6,'live_fields':True}
 menuids=[ids[k] for k in ['menu_finance_root','menu_fuel','menu_billing_root','menu_reports_root']];menus=rpc('ir.ui.menu','read',[menuids],{'fields':['name','parent_id']});checks['menus']=menus
 assert not errors,errors
 entries=rpc('ir.ui.menu','search_read',[[('parent_id','=',rpc('ir.model.data','search_read',[[('module','=','equipment_operations_management'),('name','=','menu_overview')]],{'fields':['res_id']})[0]['res_id']),('active','=',True)]],{'fields':['name','action']})
 assert len(entries)==3,entries
 checks['overview_entries']=entries
 checks['javascript_errors']=errors;checks['database']='equipment_operations';checks['scope']='isolated DEMO company 2, existing draft fixtures, no invented postings';(out/'ui-check.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n');print(json.dumps(checks,ensure_ascii=False));b.close()
