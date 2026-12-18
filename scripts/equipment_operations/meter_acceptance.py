"""Arabic meter/equipment links and automatic request numbers on isolated fixtures."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--settings', type=Path, required=True)
parser.add_argument('--url', required=True)
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
s = json.loads(args.settings.read_text())
assert s.get('demo_only') is True and s['database'].startswith(('eq_accept', 'equipment_acceptance'))
args.output_dir.mkdir(parents=True, exist_ok=True)
base = args.url.rstrip('/')
errors = []
checks = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium', headless=True,
                                args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(viewport={'width': 1440, 'height': 1080})
    actor = s['actors']['setup_admin']
    response = context.request.post(base + '/web/session/authenticate', data={'jsonrpc': '2.0',
        'method': 'call', 'params': {'db': s['database'], 'login': actor['login'], 'password': actor['password']}}).json()
    assert response.get('result', {}).get('uid') == actor['id']
    context.add_cookies([{'name': 'cids', 'value': str(s['ids']['company']), 'url': base}])

    def rpc(model, method, values, denied=False):
        result = context.request.post(base + '/web/dataset/call_kw/' + model + '/' + method,
            data={'jsonrpc': '2.0', 'method': 'call', 'params': {'model': model, 'method': method,
            'args': values, 'kwargs': {'context': {'lang': 'ar_001', 'allowed_company_ids': [s['ids']['company']]}}}}).json()
        assert ('error' in result) == denied, (model, method)
        return result.get('result')

    equipment = rpc('maintenance.equipment', 'read', [[s['ids']['equipment']], ['name']])[0]['name']
    page = context.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    for key, model in [('reading', 'equipment.operation.meter.reading'),
                       ('correction', 'equipment.operation.meter.correction'),
                       ('replacement', 'equipment.operation.meter.replacement'),
                       ('fuel_request', 'equipment.operation.fuel.request')]:
        record_id = s['ids'][key]
        row = rpc(model, 'read', [[record_id], ['equipment_id']])[0]
        assert row['equipment_id'][0] == s['ids']['equipment']
        page.goto(f'{base}/odoo/{model}/{record_id}', wait_until='domcontentloaded')
        expect(page.locator('.o_form_view')).to_be_visible(timeout=90000)
        field = page.locator('.o_field_widget[name="equipment_id"]')
        if field.locator('input').count():
            expect(field.locator('input')).to_have_value(equipment, timeout=20000)
        else:
            expect(field).to_contain_text(equipment, timeout=20000)
        if key == 'fuel_request':
            expect(page.locator('label').filter(has_text='رقم الطلب')).to_have_count(1)
            number = rpc(model, 'read', [[record_id], ['name']])[0]['name']
            assert number and number != 'New'
            expect(page.locator('.o_field_widget[name="name"]')).to_contain_text(number)
            assert page.locator('.o_field_widget[name="name"] input').count() == 0
        for size, width, height in [('desktop', 1440, 1080), ('phone', 390, 844)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.wait_for_timeout(200)
            assert page.locator('body').evaluate('el => getComputedStyle(el).direction') == 'rtl'
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 2')
            page.screenshot(path=str(args.output_dir / (key + '-' + size + '.png')), full_page=True)
        page.set_viewport_size({'width': 1440, 'height': 1080})
        checks.append({'form': key, 'equipment_link_verified': True, 'arabic_desktop_and_phone': True})
    rpc('equipment.operation.meter.reading', 'create', [{'meter_id': s['ids']['meter'],
        'equipment_id': s['ids']['hidden_equipment'], 'value': 100}], denied=True)
    rpc('equipment.operation.meter', 'write', [[s['ids']['meter']], {'equipment_id': s['ids']['hidden_equipment']}], denied=True)
    assert not errors, errors
    browser.close()
(args.output_dir / 'meter-ui.json').write_text(json.dumps({'checks':checks,'forged_equipment_rejected':True,
    'meter_reassignment_rejected':True,'javascript_errors':errors,'production_data_changed':False},ensure_ascii=False,indent=2)+'\n')
print('Arabic meter-source forms, request-number display and RPC denials passed.')
