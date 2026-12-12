{
    "name": "Equipment Operations - Inspection and Safety",
    "version": "19.0.1.3.0",
    "author": "Equipment Operations Project",
    "license": "LGPL-3",
    "depends": ["equipment_operations_management", "equipment_operations_dashboard"],
    "data": [
        "security/security.xml",
        "security/maintenance_security.xml",
        "security/ir.model.access.csv",
        "views/inspection_views.xml",
        "views/maintenance_views.xml",
        "data/maintenance_cron.xml",
    ],
    "installable": True,
}
