from odoo import api, models


class RequestDispatchStage(models.Model):
    _inherit = 'equipment.operation.request'

    def _sync_planning_stage(self):
        """Use one source for dated planning and released resource assignments.

        Assigned means at least one resource-validated order was released; a
        request can still be partially fulfilled. Execution/terminal stages never
        regress when later orders are added or cancelled.
        """
        self._lock()
        for request in self.filtered(lambda r: r.state in ('approved', 'scheduled', 'assigned')):
            active = request.order_ids.filtered(lambda order: order.state != 'cancelled')
            target = ('assigned' if any(order.state == 'scheduled' for order in active)
                      else 'scheduled' if active else 'approved')
            if request.state != target:
                request._workflow_write({'state': target})
        return True


class OrderDispatchStage(models.Model):
    _inherit = 'equipment.operation.order'

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.request_id._sync_planning_stage()
        return orders

    def action_schedule(self):
        result = super().action_schedule()
        self.request_id._sync_planning_stage()
        return result

    def action_cancel(self):
        result = super().action_cancel()
        self.request_id._sync_planning_stage()
        return result
