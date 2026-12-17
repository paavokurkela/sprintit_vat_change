# -*- coding: utf-8 -*-
##############################################################################
#
#    ODOO Open Source Management Solution
#
#    ODOO Addon module by Sprintit Ltd
#    Copyright (C) 2024 Sprintit Ltd (<http://sprintit.fi>).
#
##############################################################################
{
    'name': 'Sprintit VAT Change',
    'version': '1.3.0',
    'images': ['static/description/cover.jpg',],
    'license': 'Other proprietary',
    'category': 'Sales, Purchase, Accounting',
    'description': 'This module contains features to adapt Odoo to Finnish VAT changes',
    'author': 'SprintIT Oy, Johan Tötterman',
    'maintainer': 'SprintIT Oy',
    'website': 'http://www.sprintit.fi',
    'depends': [
        'account',
        'l10n_fi',
    ],
    'data': [
        'views/tax_change_wizard_view.xml',
        'views/res_config_settings_view.xml',

        'security/ir.model.access.csv',
        # Do not import the data/templates/* data here!
    ],
    'installable': True,
    'auto_install': False,
}
