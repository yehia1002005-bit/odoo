import logging
from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    requests = env['equipment.operation.request'].search([('state', 'in', ['approved', 'scheduled'])])
    before = {request.id: request.state for request in requests}
    requests._sync_planning_stage()
    changed = [(request.id, before[request.id], request.state) for request in requests
               if before[request.id] != request.state]
    _logger.info('Equipment request planning migration (id, old, new): %s', changed)
