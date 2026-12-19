"""Real Arabic approval buttons and setup review on isolated acceptance fixtures.

Credentials stay in the private settings; never run on a production database.
"""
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
request_id = s['ids']['approval_request']
errors = []
checks = {}

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium', headless=True,
                                args=['--no-sandbox', '--disable-dev-shm-usage'])

    def login(role):
        context = browser.new_context(viewport={'width': 1440, 'height': 1080})
        actor = s['actors'][role]
        response = context.request.post(base + '/web/session/authenticate', data={'jsonrpc': '2.0',
            'method': 'call', 'params': {'db': s['database'], 'login': actor['login'], 'password': actor['password']}}).json()
        assert response.get('result', {}).get('uid') == actor['id']
        assert response['result']['user_context']['lang'] == 'ar_001'
        context.add_cookies([{'name': 'cids', 'value': str(s['ids']['company']), 'url': base}])
        return context

    def rpc(context, model, method, values, expect_error=False):
        response = context.request.post(base + '/web/dataset/call_kw/' + model + '/' + method,
            data={'jsonrpc': '2.0', 'method': 'call', 'params': {'model': model, 'method': method,
                'args': values, 'kwargs': {'context': {'lang': 'ar_001', 'allowed_company_ids': [s['ids']['company']]}}}}).json()
        if expect_error:
            assert 'error' in response
        else:
            assert 'error' not in response, (model, method)
        return response.get('result')

    def page_for(context):
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        return page

    def capture(page, name):
        sizes = []
        for label, width, height in [('desktop', 1440, 1080), ('phone', 390, 844), ('tablet', 768, 1024)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.wait_for_timeout(250)
            assert page.locator('body').evaluate('el => getComputedStyle(el).direction') == 'rtl'
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 2'), (name, label)
            page.screenshot(path=str(args.output_dir / f'{name}-{label}.png'), full_page=True)
            sizes.append({'width': width, 'direction': 'rtl', 'horizontal_overflow': False})
        page.set_viewport_size({'width': 1440, 'height': 1080})
        return sizes

    supervisor = login('supervisor')
    record = rpc(supervisor, 'equipment.operation.request', 'read', [[request_id], ['name', 'purpose', 'state']])[0]
    assert record['purpose'] == 'ACCEPT182-APPROVAL-UI' and record['state'] == 'submitted'
    own = login('requester')
    assert not rpc(own, 'equipment.operation.request', 'search', [[('id', '=', request_id), ('can_approve', '=', True)]])
    rpc(own, 'equipment.operation.request', 'action_approve', [[request_id]], expect_error=True)
    checks['requester_self_approval_rejected'] = True
    page = page_for(supervisor)
    page.goto(f"{base}/odoo/action-{s['actions']['my_approvals']}", wait_until='domcontentloaded')
    expect(page.locator('.o_data_row').filter(has_text=record['name'])).to_have_count(1, timeout=90000)
    page.locator('.o_data_row').filter(has_text=record['name']).click()
    button = page.locator('.o_form_statusbar button[name="action_approve"]')
    expect(button).to_be_visible(timeout=60000)
    checks['first_tier_form'] = capture(page, 'first-tier')
    button.click()
    expect(button).not_to_be_visible(timeout=60000)
    first = rpc(supervisor, 'equipment.operation.request', 'read', [[request_id], ['state', 'can_approve']])[0]
    assert first['state'] == 'submitted' and first['can_approve'] is False
    rpc(supervisor, 'equipment.operation.request', 'action_approve', [[request_id]], expect_error=True)
    checks['supervisor_cannot_repeat_or_skip_manager'] = True
    manager = login('manager')
    page = page_for(manager)
    page.goto(f"{base}/odoo/action-{s['actions']['my_approvals']}", wait_until='domcontentloaded')
    expect(page.locator('.o_data_row').filter(has_text=record['name'])).to_have_count(1, timeout=90000)
    page.locator('.o_data_row').filter(has_text=record['name']).click()
    button = page.locator('.o_form_statusbar button[name="action_approve"]')
    expect(button).to_be_visible(timeout=60000)
    button.click()
    expect(button).not_to_be_visible(timeout=60000)
    final = rpc(manager, 'equipment.operation.request', 'read', [[request_id], ['state', 'approval_ids']])[0]
    assert final['state'] == 'approved'
    trail = rpc(manager, 'equipment.operation.request.approval', 'read', [final['approval_ids'], ['state', 'approver_id', 'approved_at']])
    assert len(trail) == 2 and all(row['state'] == 'approved' and row['approved_at'] for row in trail)
    assert {row['approver_id'][0] for row in trail} == {s['actors']['supervisor']['id'], s['actors']['manager']['id']}
    assert not rpc(manager, 'equipment.operation.request', 'search', [[('id', '=', request_id), ('can_approve', '=', True)]])
    checks['two_independent_ui_approvals_and_trail'] = True
    admin = login('setup_admin')
    page = page_for(admin)
    page.goto(f"{base}/odoo/equipment.operation.setup.review/{s['ids']['setup_review']}", wait_until='domcontentloaded')
    expect(page.get_by_text('مراجعة تهيئة التشغيل', exact=True).last).to_be_visible(timeout=90000)
    expect(page.get_by_text('توافر المعتمدين المستقلين', exact=True)).to_be_visible(timeout=60000)
    checks['setup_review'] = capture(page, 'setup-review')
    page.locator('button[name="action_refresh"]').click()
    expect(page.get_by_text('توافر أدوار الاعتماد', exact=True)).to_be_visible(timeout=60000)
    rpc(own, 'equipment.operation.setup.review', 'read', [[s['ids']['setup_review']], ['check_results']], expect_error=True)
    checks['setup_read_access_restricted'] = True
    assert not errors, errors
    browser.close()
checks['javascript_errors'] = errors
checks['production_data_changed'] = False
(args.output_dir / 'approval-ui.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
print('Arabic two-tier browser approvals, role denials, setup review and responsive checks passed.')
