{
    "name": "Equipment Operations - Commercial Services",
    "version": "19.0.1.2.0",
    "author": "Equipment Operations Project",
    "license": "LGPL-3",
    "depends": ["equipment_operations_account", "sale_management", "purchase"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "security/rental_security.xml",
        "views/commercial_views.xml",
        "views/rental_views.xml",
    ],
    "installable": True,
}
