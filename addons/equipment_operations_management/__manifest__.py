{
    "name": "Equipment Operations Management",
    "summary": "Equipment register, dispatch, operating logs and control",
    "version": "19.0.1.3.0",
    "category": "Services/Equipment Operations",
    "license": "LGPL-3",
    "depends": ["maintenance", "uom"],
    "data": [
        "security/groups.xml",
        "security/job_roles.xml",
        "security/ir.model.access.csv",
        "security/rules.xml",
        "security/planning_security.xml",
        "data/sequences.xml",
        "views/equipment_views.xml",
        "views/configuration_views.xml",
        "views/meter_views.xml",
        "views/operation_views.xml",
        "views/operation_log_views.xml",
        "views/transfer_views.xml",
        "views/menus.xml",
        "views/planning_views.xml",
        "report/equipment_reports.xml",
    ],
    "application": True,
    "installable": True,
    "author": "Equipment Operations Project",
    "demo": ["demo/equipment_demo.xml"],
    "assets": {
        "web.assets_backend": [
            "equipment_operations_management/static/src/equipment_ui.scss"
        ]
    },
}
