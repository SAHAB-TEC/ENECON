{
    "name": "ENECON Commercial Invoice PDF",
    "version": "18.0.1.0.4",
    "category": "Accounting",
    "summary": "Bilingual commercial invoice layout based on the approved Excel sample",
    "author": "RGB / ENECON",
    "license": "LGPL-3",
    "depends": ["account", "rgb_contract_management", "sdlc_construction_management"],
    "data": [
        "views/account_move_views.xml",
        "views/contract_views.xml",
        "report/commercial_invoice_report.xml",
    ],
    "application": False,
    "installable": True,
    "auto_install": False,
}