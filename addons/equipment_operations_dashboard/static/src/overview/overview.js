import { Component, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { formatDateTime, formatDate } from "@web/core/l10n/dates";
import { useService } from "@web/core/utils/hooks";
import { formatFloat } from "@web/views/fields/formatters";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

export class EquipmentOverview extends Component {
  static template = "equipment_operations_dashboard.Overview";
  static props = { ...standardFieldProps };

  setup() {
    this.orm = useService("orm");
    this.action = useService("action");
    this.state = useState({ busy: false });
  }

  scopePeriod() {
    const { date_from, date_to } = this.props.record.data;
    return date_from && date_to ? `${formatDate(date_from)} – ${formatDate(date_to)}` : _t("Select a reporting period");
  }

  value(name) {
    const value = Number(this.props.record.data[name]);
    return Number.isFinite(value) ? value : 0;
  }

  format(value, digits = 0) {
    return formatFloat(value, { digits: [16, digits] });
  }

  updatedAt() {
    const date = this.props.record.data.updated_at;
    return date ? formatDateTime(date) : _t("Awaiting data");
  }

  metrics() {
    return [
      {
        key: "equipment_count",
        label: _t("Equipment Count"),
        hint: _t("Within the selected scope"),
        icon: "fa-cubes",
        tone: "navy",
        states: [],
      },
      {
        key: "operating_count",
        label: _t("Operating Count"),
        hint: _t("Currently in operation"),
        icon: "fa-cogs",
        tone: "orange",
        states: ["operating"],
      },
      {
        key: "available_count",
        label: _t("Available Count"),
        hint: _t("Registered as available"),
        icon: "fa-check-circle",
        tone: "green",
        states: ["available"],
      },
      {
        key: "maintenance_count",
        label: _t("Maintenance Count"),
        hint: _t("Maintenance and inspection"),
        icon: "fa-wrench",
        tone: "blue",
        states: ["maintenance", "inspection"],
      },
    ];
  }

  statuses() {
    const other = Math.max(
      0,
      this.value("equipment_count") -
        this.value("available_count") -
        this.value("operating_count") -
        this.value("maintenance_count") -
        this.value("broken_count"),
    );
    return [
      {
        key: "available",
        label: _t("Available"),
        value: this.value("available_count"),
        color: "#188978",
        tone: "green",
        states: ["available"],
      },
      {
        key: "operating",
        label: _t("Operating"),
        value: this.value("operating_count"),
        color: "#eb8b32",
        tone: "orange",
        states: ["operating"],
      },
      {
        key: "maintenance",
        label: _t("Maintenance and inspection"),
        value: this.value("maintenance_count"),
        color: "#507ca8",
        tone: "blue",
        states: ["maintenance", "inspection"],
      },
      {
        key: "broken",
        label: _t("Broken Down"),
        value: this.value("broken_count"),
        color: "#c45d58",
        tone: "red",
        states: ["broken"],
      },
      {
        key: "other",
        label: _t("Other states"),
        value: other,
        color: "#aebbc7",
        tone: "slate",
        states: [
          "reserved",
          "preparing",
          "standby",
          "paused",
          "out_of_service",
          "disposed",
        ],
      },
    ];
  }

  donutStyle() {
    const total = this.value("equipment_count");
    if (!total) {
      return "background: #e7edf2";
    }
    let start = 0;
    const stops = this.statuses().map((status) => {
      const end = start + (status.value / total) * 100;
      const stop = `${status.color} ${start}% ${end}%`;
      start = end;
      return stop;
    });
    return `background: conic-gradient(${stops.join(",")})`;
  }

  hours() {
    const rows = [
      {
        key: "productive",
        label: _t("Productive Hours"),
        value: this.value("productive_hours"),
        tone: "green",
      },
      {
        key: "nonproductive",
        label: _t("Nonproductive Hours"),
        value: Math.max(
          0,
          this.value("operating_hours") - this.value("productive_hours"),
        ),
        tone: "slate",
      },
      {
        key: "waiting",
        label: _t("Waiting Hours"),
        value: this.value("waiting_hours"),
        tone: "orange",
      },
      {
        key: "downtime",
        label: _t("Downtime Hours"),
        value: this.value("downtime_hours"),
        tone: "red",
      },
    ];
    const total = rows.reduce((sum, row) => sum + row.value, 0);
    return rows.map((row) => ({
      ...row,
      width: total ? Math.min(100, (row.value / total) * 100) : 0,
    }));
  }

  totalHours() {
    return this.hours().reduce((sum, row) => sum + row.value, 0);
  }

  ratio(name) {
    return this.props.record.data[`${name}_defined`]
      ? `${this.format(this.value(name), 1)}%`
      : "—";
  }

  async openRecords(kind, states = []) {
    if (this.state.busy) {
      return;
    }
    this.state.busy = true;
    try {
      if (!(await this.props.record.save())) {
        return;
      }
      const method =
        kind === "logs" ? "action_open_logs" :
          (states.length === 1 && states[0] === "available" ?
            "action_open_available_equipment" :
            (states.includes("disposed") ? "action_open_other_equipment" : "action_open_equipment"));
      const action = await this.orm.call(
        "equipment.operation.dashboard",
        method,
        [[this.props.record.resId]],
      );
      if (states.length && method !== "action_open_other_equipment") {
        action.domain.push(["operation_state", "in", states]);
      }
      await this.openWindowAction(action);
    } finally {
      this.state.busy = false;
    }
  }

  openWindowAction(action) {
    // Model RPCs return an action dictionary without the controller's clean_action.
    // Odoo's action service expects explicit views for in-memory window actions.
    if (action.type === "ir.actions.act_window" && !action.views) {
      action = { ...action, views: (action.view_mode || "list,form").split(",")
        .map((type, index) => [index === 0 ? (action.view_id || false) : false, type]) };
    }
    return this.action.doAction(action);
  }

  openAction(xmlid) {
    return this.action.doAction(xmlid);
  }

  queues() {
    return [
      {
        key: "pending",
        field: "pending_request_count",
        label: _t("Awaiting Approval"),
        icon: "fa-inbox",
      },
      {
        key: "unallocated",
        field: "unallocated_request_count",
        label: _t("Awaiting Allocation"),
        icon: "fa-calendar-plus-o",
      },
      {
        key: "active",
        field: "active_order_count",
        label: _t("Active Work Orders"),
        icon: "fa-cogs",
      },
      {
        key: "overdue",
        field: "overdue_order_count",
        label: _t("Overdue Work Orders"),
        icon: "fa-clock-o",
      },
    ];
  }

  async openInsight(method, args) {
    if (this.state.busy) {
      return;
    }
    this.state.busy = true;
    try {
      if (await this.props.record.save()) {
        const action = await this.orm.call(
          "equipment.operation.dashboard",
          method,
          [[this.props.record.resId], ...args],
        );
        await this.openWindowAction(action);
      }
    } finally {
      this.state.busy = false;
    }
  }

  optionalNumber(value, digits = 1) {
    return value === null || value === undefined
      ? "—"
      : this.format(value, digits);
  }
}

registry.category("fields").add("equipment_operations_overview", {
  component: EquipmentOverview,
  supportedTypes: ["integer"],
  isEmpty: () => false,
});
