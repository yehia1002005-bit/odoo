"""Responsive Arabic acceptance against seed_acceptance.py's isolated fixtures.

Requires Playwright and Chromium in the QA environment, not Odoo dependencies.
Private settings and session credentials are never copied into the output.
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--settings', type=Path, required=True)
parser.add_argument('--url', required=True)
parser.add_argument('--output-dir', type=Path, required=True)
parser.add_argument('--chromium', default='/usr/bin/chromium')
parser.add_argument('--language', choices=['ar_001', 'en_US'], default='ar_001')
args = parser.parse_args()
settings = json.loads(args.settings.read_text())
assert settings.get('demo_only') is True
assert settings['database'].startswith(('eq_accept', 'equipment_acceptance'))
args.output_dir.mkdir(parents=True, exist_ok=True)
base = args.url.rstrip('/')
checks = {'language': args.language}
rtl = args.language == 'ar_001'
expected_direction = 'rtl' if rtl else 'ltr'
errors = []
original_languages = {}

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
        args=['--no-sandbox', '--disable-dev-shm-usage'])

    def session(role):
        context = browser.new_context(viewport={'width': 1440, 'height': 1080})
        actor = settings['actors'][role]
        result = context.request.post(base + '/web/session/authenticate', data={
            'jsonrpc': '2.0', 'method': 'call', 'params': {'db': settings['database'],
            'login': actor['login'], 'password': actor['password']}}).json()
        assert result.get('result', {}).get('uid') == actor['id'], role
        original_language = result['result']['user_context']['lang']
        if original_language != args.language:
            rpc(context, 'res.users', 'write', [[actor['id']], {'lang': args.language}])
            result = context.request.post(base + '/web/session/authenticate', data={
                'jsonrpc': '2.0', 'method': 'call', 'params': {'db': settings['database'],
                'login': actor['login'], 'password': actor['password']}}).json()
        assert result['result']['user_context']['lang'] == args.language
        original_languages[role] = original_language
        context.add_cookies([{'name': 'cids', 'value': str(settings['ids']['company']), 'url': base}])
        return context

    def rpc(context, model, method, values, kwargs=None):
        options = dict(kwargs or {}, context={'lang': args.language,
            'allowed_company_ids': [settings['ids']['company']]})
        result = context.request.post(base + '/web/dataset/call_kw/' + model + '/' + method,
            data={'jsonrpc': '2.0', 'method': 'call', 'params': {'model': model,
            'method': method, 'args': values, 'kwargs': options}}).json()
        assert 'error' not in result, (model, method, result.get('error'))
        return result['result']

    def page_for(context):
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        return page

    def snapshot_sizes(page, name):
        results = []
        for label, width, height in [('desktop', 1440, 1080), ('phone', 390, 844), ('tablet', 768, 1024)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.wait_for_timeout(300)
            assert page.locator('body').evaluate('e => getComputedStyle(e).direction') == expected_direction
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 2'), (name, label)
            page.screenshot(path=str(args.output_dir / f'{name}-{"ar" if rtl else "en"}-{label}.png'), full_page=True)
            results.append({'size': label, 'width': width, 'direction': expected_direction, 'horizontal_overflow': False})
        page.set_viewport_size({'width': 1440, 'height': 1080})
        return results

    context = session('reporter')
    actions = settings['actions']
    for name, action_name, heading in [('finance', 'finance', 'المالية'),
            ('fuel', 'fuel', 'الوقود'), ('billing', 'billing', 'فوترة')]:
        page = page_for(context)
        page.goto(f'{base}/odoo/action-{actions[action_name]}', wait_until='domcontentloaded')
        page.locator('.o_equipment_overview').wait_for(timeout=90000)
        page.locator('.o_loading_indicator').wait_for(state='hidden', timeout=60000)
        title = page.locator('.o_equipment_hero h1').inner_text()
        expected_heading = heading if rtl else {'finance': 'Financial', 'fuel': 'Fuel', 'billing': 'Billing'}[name]
        assert expected_heading in title, (name, title)
        cards = page.locator('.o_equipment_workspace_kpi')
        assert cards.count() == 4
        values = cards.locator('strong').all_text_contents()
        if name == 'finance':
            numeric = [float(value.replace(',', '')) for value in values]
            assert numeric == [200, 100, 100, 50], numeric
        if name == 'fuel':
            rows = page.locator('.table-responsive tbody tr').all_text_contents()
            assert any('8.00' in row for row in rows) and any('4.00' in row for row in rows), rows
        sizes = snapshot_sizes(page, name)
        # Finance opens posted journal lines; fuel opens its single completed issue;
        # billing opens posted invoices rather than its intentionally empty ready queue.
        source = cards.nth(0 if name == 'finance' else 2)
        source.click()
        page.locator('.o_list_view').wait_for(timeout=30000)
        expect(page.locator('.o_data_row')).to_have_count(1 if name == 'fuel' else 2, timeout=30000)
        count = page.locator('.o_data_row').count()
        assert page.locator('.modal').count() == 0
        page.screenshot(path=str(args.output_dir / f'{name}-source-records.png'), full_page=True)
        checks[name] = {'heading': title, 'cards': values, 'sizes': sizes, 'source_rows': count}
        page.close()
    perspectives = rpc(context, 'equipment.operation.dashboard', 'fields_get', [['perspective'], ['selection']])['perspective']['selection']
    expected = {'executive', 'dispatch', 'operations', 'equipment', 'maintenance', 'yard', 'fuel', 'finance', 'operators', 'commercial', 'cost'}
    assert {row[0] for row in perspectives} == expected
    rendered = []
    from datetime import date
    for key, label in perspectives:
        identifier = rpc(context, 'equipment.operation.dashboard', 'create', [{'company_id': settings['ids']['company'],
            'perspective': key, 'date_from': date.today().replace(day=1).isoformat(), 'date_to': date.today().isoformat()}])
        if isinstance(identifier, list):
            identifier = identifier[0]
        page = page_for(context)
        page.goto(f'{base}/odoo/action-{actions["finance"]}/{identifier}', wait_until='domcontentloaded')
        page.locator('.o_equipment_overview').wait_for(timeout=90000)
        page.locator('.o_loading_indicator').wait_for(state='hidden', timeout=60000)
        assert page.locator('.o_equipment_hero h1').inner_text().strip()
        assert page.locator('body').evaluate('e => getComputedStyle(e).direction') == expected_direction
        assert page.locator('.modal').count() == 0
        page.screenshot(path=str(args.output_dir / f'perspective-{key}.png'), full_page=True)
        rendered.append({'perspective': key, 'label': label, 'result': 'PASS'})
        page.close()
    checks['all_perspectives'] = rendered
    if original_languages['reporter'] != args.language:
        rpc(context, 'res.users', 'write', [[settings['actors']['reporter']['id']], {'lang': original_languages['reporter']}])
    context.close()

    context = session('dispatcher')
    page = page_for(context)
    request_id = settings['ids']['assigned_request']
    page.goto(f"{base}/odoo/action-{actions['request']}/{request_id}", wait_until='domcontentloaded')
    page.locator('.o_form_view').wait_for(timeout=90000)
    page.locator('.o_loading_indicator').wait_for(state='hidden', timeout=60000)
    stage = page.locator('.o_field_widget[name="state"] .o_arrow_button_current')
    expected_stage = 'مخصص' if rtl else 'Assigned'
    assert stage.inner_text().strip() == expected_stage, stage.inner_text()
    checks['assigned_request'] = {'stage': expected_stage, 'role': 'dispatcher', 'sizes': snapshot_sizes(page, 'assigned-request')}
    assert rpc(context, 'equipment.operation.request', 'read', [[request_id], ['state']])[0]['state'] == 'assigned'
    if original_languages['dispatcher'] != args.language:
        rpc(context, 'res.users', 'write', [[settings['actors']['dispatcher']['id']], {'lang': original_languages['dispatcher']}])
    context.close()
    browser.close()

assert not errors, errors
checks['javascript_errors'] = errors
checks['scope'] = 'Isolated synthetic positive financial fixtures; automated browser/visual review, not customer or physical-device acceptance.'
(args.output_dir / 'ui-check.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(checks, ensure_ascii=False))
