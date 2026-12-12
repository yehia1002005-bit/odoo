/** @odoo-module **/
import { registry } from '@web/core/registry';
import { user } from '@web/core/user';
import { browser } from '@web/core/browser/browser';

// Odoo 19 gives the active-company service precedence over an action context.
// Use its native API so lists, drill-downs and the company selector stay aligned.
registry.category('actions').add('equipment_demo_open', async (env, action) => {
    const { company_id, workspace_url } = action.params;
    if (!user.allowedCompanies.some((company) => company.id === company_id)) {
        browser.location.assign(workspace_url);
        return;
    }
    await user.activateCompanies([company_id], { includeChildCompanies: false, reload: false });
    // The native switcher reloads after selection. Open the registered app view
    // in that company so the header, session and subsequent actions agree.
    return env.services.action.doAction({
        type: 'ir.actions.client',
        tag: 'reload',
        params: { action_id: action.params.action.id },
    });
});
