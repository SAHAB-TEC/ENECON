{
    'name': 'ENECON Construction Project Extensions',
    'version': '18.0.1.0.0',
    'summary': 'Draft workflow, role-controlled start/close, and analytic account on construction projects',
    'category': 'Construction',
    'author': 'RGB / ENECON',
    'license': 'LGPL-3',
    'depends': [
        'sdlc_construction_management',
        'analytic',
    ],
    'data': [
        'security/project_workflow_security.xml',
        'data/construction_project_stage.xml',
        'views/construction_project_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
