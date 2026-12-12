from datetime import datetime, time, timedelta
from dateutil.relativedelta import relativedelta
import pytz

from odoo import models, _
from odoo.exceptions import ValidationError


def calendar_quantity(start, end, timezone, period):
    """Prorate actual elapsed hire time against local calendar boundaries, including DST."""
    if not start or not end or end <= start:
        raise ValidationError(
            _("Calendar pricing requires a positive completed execution interval.")
        )
    zone = pytz.timezone(timezone)
    cursor = pytz.UTC.localize(start)
    finish = pytz.UTC.localize(end)
    quantity = 0.0
    while cursor < finish:
        date = cursor.astimezone(zone).date()
        if period == "month":
            first = date.replace(day=1)
            following = first + relativedelta(months=1)
        elif period == "week":
            first = date - timedelta(days=date.weekday())
            following = first + timedelta(days=7)
        else:
            first = date
            following = date + timedelta(days=1)
        begin = zone.localize(datetime.combine(first, time.min))
        boundary = zone.localize(datetime.combine(following, time.min))
        stop = min(finish, boundary)
        quantity += (stop - cursor).total_seconds() / (boundary - begin).total_seconds()
        cursor = stop
    return quantity


class OperationLog(models.Model):
    _inherit = "equipment.operation.log"

    def _billable_quantity(self, product, basis):
        if basis.startswith("calendar_"):
            # Reuse approval/product/unit validation without changing contract-hour bases.
            super()._billable_quantity(product, "fixed")
            return calendar_quantity(
                self.actual_start,
                self.actual_end,
                self.location_id.timezone,
                basis.removeprefix("calendar_"),
            )
        return super()._billable_quantity(product, basis)
