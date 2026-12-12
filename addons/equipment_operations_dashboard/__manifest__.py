{
    "name": "Equipment Operations - Live Dashboard",
    "version": "19.0.1.3.0",
    "author": "Equipment Operations Project",
    "license": "LGPL-3",
    "depends": ["equipment_operations_management", "spreadsheet_dashboard"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/dashboard_views.xml",
        "data/spreadsheet.xml",
    ],
    "installable": True,
    "assets": {
        "web.assets_backend": [
            "equipment_operations_dashboard/static/src/overview/overview.js",
            "equipment_operations_dashboard/static/src/overview/overview.xml",
            "equipment_operations_dashboard/static/src/dashboard.scss",
        ]
    },
}
