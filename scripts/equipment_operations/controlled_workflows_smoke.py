import json
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
parser=argparse.ArgumentParser(description='Arabic controlled-workflow smoke check on isolated DEMO records only.')
parser.add_argument('--settings',type=Path,required=True)
parser.add_argument('--url',default='http://127.0.0.1:8071')
parser.add_argument('--output-dir',type=Path,required=True)
args=parser.parse_args()
settings=json.loads(args.settings.read_text())
assert settings.get('demo_only') is True
assert settings['database'].startswith(('eq_','equipment_accept','equipment_review','equipment_final'))
out=args.output_dir;out.mkdir(parents=True,exist_ok=True)
c={'admin_password':settings['password']};ids=settings;base=args.url.rstrip('/')
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 ctx=b.new_context(viewport={'width':1440,'height':1080})
 a=ctx.request.post(base+'/web/session/authenticate',data={'jsonrpc':'2.0','method':'call','params':{'db':settings['database'],'login':settings['login'],'password':c['admin_password']}}).json();assert a.get('result',{}).get('uid')
 check=ctx.request.post(base+'/web/dataset/call_kw/maintenance.equipment/read',data={'jsonrpc':'2.0','method':'call','params':{'model':'maintenance.equipment','method':'read','args':[[ids['asset_id']],['operation_code']],'kwargs':{}}}).json()
 assert check.get('result') and check['result'][0]['operation_code'].startswith('DEMO-'), 'Refusing to mutate a non-DEMO asset'
 page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def goto(action,record):
  page.goto(f'{base}/odoo/action-{action}/{record}',wait_until='domcontentloaded');page.locator('.o_form_view').wait_for(timeout=90000)
 def capture(name):
  page.screenshot(path=str(out/name),full_page=True)
 goto(ids['actions']['equipment'],ids['asset_id'])
 hold=page.locator('.o_field_widget[name="operation_dispatch_blocked"] input').first
 assert hold.is_checked()
 assert page.locator('body').evaluate('el=>getComputedStyle(el).direction')=='rtl'
 capture('equipment-hold-desktop.png')
 page.locator('button[name="action_open_status_change"]').click()
 dialog=page.locator('.modal').last;dialog.wait_for()
 dialog.locator('.o_field_widget[name="status_id"] input').fill('مصرّح لها بالتشغيل')
 page.locator('.o-autocomplete--dropdown-item').filter(has_text='مصرّح لها بالتشغيل').first.click()
 dialog.locator('.o_field_widget[name="reason"] textarea').fill('تم التحقق من التصريح في اختبار واجهة معزول')
 dialog.locator('button[name="action_apply"]').click();dialog.wait_for(state='hidden',timeout=30000)
 page.reload(wait_until='domcontentloaded');page.locator('.o_form_view').wait_for()
 assert not page.locator('.o_field_widget[name="operation_dispatch_blocked"] input').first.is_checked()
 capture('equipment-released-desktop.png')
 goto(ids['actions']['agreement'],ids['agreement_id'])
 assert 'الضمان' in page.locator('body').inner_text() or 'التغطية' in page.locator('body').inner_text()
 capture('agreement-ar-desktop.png')
 page.set_viewport_size({'width':390,'height':844});capture('agreement-ar-mobile.png')
 overflow=page.evaluate('document.documentElement.scrollWidth>innerWidth+2');assert not overflow
 page.set_viewport_size({'width':1440,'height':1080})
 goto(ids['actions']['transfer'],ids['transfer_id'])
 assert page.locator('button[name="action_receive"]').is_visible()
 capture('receiving-gate-ar-desktop.png')
 assert not errors,errors
 result={'arabic_rtl':'passed','status_wizard_transition':'passed','dispatch_hold_before_after':'passed','service_agreement_desktop_mobile':'passed','receipt_gate_form':'passed','mobile_horizontal_overflow':overflow,'javascript_errors':errors,'database':settings['database'],'fixtures':'isolated DEMO only'}
 (out/'ui-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False));b.close()
