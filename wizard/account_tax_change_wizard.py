import logging
import csv
import ast

from odoo import models, api, fields, Command, _
from odoo.tools import file_open, float_compare
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class AccountTaxChangeWizard(models.TransientModel):
    _name = 'account.tax.change.wizard'
    _description = 'Account Tax Change Wizard'

    company_ids = fields.Many2many(
        comodel_name='res.company',
        string='Companies to apply to',
        default=lambda self: self.get_default_companies(),
        required=True,
    )
    tax_new = fields.Selection(
        string="New Tax to Add",
        selection=[('25.5', "25.5 %"),],
        default='25.5',
        required=True,
        help=(_(
            "Select which new tax to add if it does not exist. Also modifies existing fiscal positions."
        )),
    )
    tax_old = fields.Selection(
        string="Old Tax to base New additions on",
        selection=[('24.0', "24.0 %"),],
        default='24.0',
        required=True,
        help=(_(
            "This tax is used as a base to find existing taxes that need updating to the New Tax."
        )),
    )
    default_lang = fields.Many2one(
        comodel_name='res.lang',
        default=lambda self: self.get_default_lang(),
    )
    replace_langs = fields.Many2many(
        comodel_name='res.lang',
        default=lambda self: self.get_replace_langs()
    )

    @api.model
    def get_default_lang(self):
        return self.env['res.lang'].search([('code', 'in', ['en_GB', 'en_US'])], limit=1)

    @api.model
    def get_replace_langs(self):
        return self.env['res.lang'].search([
            ('code', 'in', ['en_GB', 'en_US', 'fi_FI', 'sv_SE']),
            ('active', '=', True),
        ])

    @api.model
    def get_default_companies(self):
        all_companies = self.env['res.company'].search([])
        fi_companies = all_companies.filtered(lambda r: r.country_id.id == self.env.ref('base.fi').id)
        return fi_companies

    @api.constrains('company_ids')
    def _constrains_company_ids(self):
        if not self.company_ids.mapped('country_id.id') == self.env.ref('base.fi').ids:
            raise UserError(
                "Tax change wizard only supported for Finnish companies."
            )

    def fmt_tax(self, tax: str):
        '''
        Re-formats floating point strings to integer form.
        Needed for comparisons between tax names.
        '''
        return tax.replace('.0', '')

    def action_create_all_new_taxes(self):
        '''
        Done this way since returned dict for validation check
        breaks Odoo UI.
        '''
        self.create_all_new_taxes()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Success!",
                "message": "Taxes created, please make a quick check for the selected companies by typing 'tax' in the main menu and see that the new taxes where created.",
                "type": "success",  # types: success, warning, danger, info
                "sticky": True,  # True/False will display for few seconds if false
            }
        }

    def create_all_new_taxes(self):
        records_by_company = {c: {'tax_group': None, 'tax_ids': None, 'afpts': None} for c in self.company_ids.sudo()}
        for company in self.company_ids.sudo():
            self = self.sudo().with_company(company).with_context(lang=self.default_lang.code)

            _logger.info(f"Trying to create new {self.tax_new} taxes for company: {company.name}")
            existing_new_fiscal_position_tax_ids, existing_new_tax_ids = self.get_existing_taxation_data(company, float(self.tax_new))
            if existing_new_fiscal_position_tax_ids:
                raise UserError(
                    "Fiscal positions with new tax rate already exist, did nothing.\n"
                    f"Fiscal position ids: {existing_new_fiscal_position_tax_ids.ids}"
                )
            if existing_new_tax_ids:
                raise UserError(
                    "Taxes with new tax rate already exist, did nothing.\n"
                    f"Tax ids: {existing_new_tax_ids}"
                )
            templates = [
                ('account.fiscal.position-fi_business_clerk.csv', 'account.fiscal.position'),
                ('account.tax-fi_business_clerk.csv', 'account.tax'),
                ('account.tax.group-fi_business_clerk.csv', 'account.tax.group'),
            ]

            # This dictionary gets populated with reference tax data for validation potential validation of records
            reference_data = dict()
            for template_name, model in templates:
                reference_data[model] = self.get_sprintit_tax_data(template_name, model, tax_substring=self.tax_new.replace('.', '_'))

            existing_old_fiscal_position_tax_ids, existing_old_tax_ids = self.get_existing_taxation_data(company, float(self.tax_old))

            taxes_with_copy_in_name = existing_old_tax_ids.filtered(lambda t: '(copy)' in str(t.name).lower())
            if taxes_with_copy_in_name:
                raise UserError(
                    "Detected taxes with (copy) in their names:\n"
                    f"{', '.join(taxes_with_copy_in_name.mapped('name'))} for company {company.name}\n"
                    "These need to be renamed to something that documents them better to avoid "
                    "unclear naming for both old and new taxes.\n"
                    "Rename the taxes and try again."
                )

            with self.env.cr.savepoint():

                # Create new VAT tax group
                old_tax_group = self.env['account.tax.group'].with_context(lang=self.default_lang.code).search([
                    ('name', '=', f"VAT {self.fmt_tax(self.tax_old)}%"),
                ])
                old_tax_group.ensure_one()
                new_tax_group = old_tax_group.copy()
                for lang in self.replace_langs:
                    new_tax_group = new_tax_group.with_context(lang=lang.code)
                    new_tax_group.name = new_tax_group.name.replace(self.fmt_tax(self.tax_old), self.fmt_tax(self.tax_new)).replace(' (Copy)', '')
                new_tax_group = new_tax_group.with_context(lang=self.default_lang.code)

                # Create new taxes
                new_tax_ids = self.env['account.tax']
                for old_tax in existing_old_tax_ids:
                    new_tax_ids = new_tax_ids | old_tax.with_context(lang=self.default_lang.code).copy()
                for nt in new_tax_ids:
                    for lang in self.replace_langs:
                        nt = nt.with_context(lang=lang.code)
                        nt.name = nt.name.replace(self.fmt_tax(self.tax_old), self.fmt_tax(self.tax_new)).replace(' (Copy)', '')
                        if nt.description:  # May not have description in all environments
                            nt.description = nt.description.replace(self.fmt_tax(self.tax_old), self.fmt_tax(self.tax_new))
                    nt = nt.with_context(lang=self.default_lang.code)
                    nt.amount = float(self.tax_new)
                    nt.tax_group_id = new_tax_group.id

                # Create new account.fiscal.position.tax records
                afpts_to_duplicate = existing_old_fiscal_position_tax_ids.filtered(
                    lambda r: r.tax_src_id.amount == float(self.tax_old)
                    and r.tax_src_id.active
                    and r.tax_dest_id.active
                )
                new_afpts = self.env['account.fiscal.position.tax']
                for old_afpt in afpts_to_duplicate:
                    source_candidate_name = old_afpt.tax_src_id.name.replace(self.fmt_tax(self.tax_old), self.fmt_tax(self.tax_new))
                    source_candidate = self.env['account.tax'].with_context(lang=self.default_lang.code).search([
                        ("company_id", '=', company.id),
                        ("name", "=", source_candidate_name),
                        ('amount_type', '!=', 'group'),  # These need to be handled manually
                        ('active', '=', True),
                    ])
                    if len(source_candidate) != 1:
                        raise UserError(
                            f"Could not match source account.tax in fiscal position based on name: {source_candidate_name}\n"
                            f"There should be exactly one tax record but found: {source_candidate.mapped('name')}\n"
                            "Consider renaming to make the mapping work."
                        )
                    if not old_afpt.tax_dest_id.amount == 0.0:
                        dest_candidate_name = old_afpt.tax_dest_id.name.replace(self.fmt_tax(self.tax_old), self.fmt_tax(self.tax_new))
                        dest_candidate = self.env['account.tax'].with_context(lang=self.default_lang.code).search([
                            ("company_id", '=', company.id),
                            ("name", "=", dest_candidate_name),
                            ('amount_type', '!=', 'group'),  # These need to be handled manually
                            ('active', '=', True),
                        ])
                        if len(dest_candidate) != 1:
                            raise UserError(
                                f"Could not match destination account.tax in fiscal position based on name: {dest_candidate_name}\n"
                                f"There should be exactly one tax record but found: {dest_candidate.mapped('name')}\n"
                                "Consider renaming to make the mapping work."
                            )
                    else:
                        dest_candidate = old_afpt.tax_dest_id
                    new_afpt = self.env['account.fiscal.position.tax'].with_context(lang=self.default_lang.code).create({
                        'position_id': old_afpt.position_id.id,
                        'company_id': old_afpt.company_id.id,
                        'tax_src_id': source_candidate.id,
                        'tax_dest_id': dest_candidate.id,
                    })

                    new_afpts = new_afpts | new_afpt

                # Adjust special account fiscal position taxes
                special_fiscal_position_taxes = self.env['account.fiscal.position.tax'].with_context(lang=self.default_lang.code).search([
                    ('company_id', '=', company.id),
                    ('tax_dest_id.tax_treatment_code', '=', 'G'),
                    ('tax_src_id.amount', '!=', float(self.tax_old)),
                ])
                special_fiscal_position_taxes = special_fiscal_position_taxes.filtered(
                    lambda r: float_compare(r.tax_src_id.amount, r.tax_dest_id.amount, precision_digits=2) != 0
                )
                special_fiscal_position_taxes.tax_dest_id = self.env['account.tax'].with_context(lang=self.default_lang.code).search([
                    ('company_id', '=', company.id),
                    ('tax_treatment_code', '=', 'G'),
                    ('amount', '=', float(self.tax_new)),
                ])
            records_by_company[company] = {'tax_group': new_tax_group, 'tax_ids': new_tax_ids, 'afpts': new_afpts}

        [c.message_post(body=f"All {self.fmt_tax(self.tax_new)}% taxes created by user {self.env.user.name}") for c in self.company_ids.sudo()]
        return records_by_company

    def get_existing_taxation_data(self, company, tax_percentage: float) -> tuple:
        existing_fiscal_position_ids = self.get_existing_fiscal_position_data(company, tax_percentage)
        existing_tax_ids = self.get_existing_tax_data(company, tax_percentage)
        return existing_fiscal_position_ids, existing_tax_ids

    def get_existing_fiscal_position_data(self, company, tax_amount: float = 24.0):
        fiscal_position_tax_ids = self.env['account.fiscal.position.tax'].with_context(lang=self.default_lang.code).search([
            ('company_id', '=', company.id),
            ('|'),
            ('tax_src_id.amount', '=', tax_amount),
            ('tax_dest_id.amount', '=', tax_amount),
        ])
        fiscal_position_tax_ids = fiscal_position_tax_ids.filtered(
            lambda r: r.tax_src_id.amount_type != 'group' and r.tax_dest_id.amount_type != 'group'
        )
        return fiscal_position_tax_ids

    def get_existing_tax_data(self, company, tax_amount: float = 25.5):
        tax_ids = self.env['account.tax'].with_context(lang=self.default_lang.code).search([
            ('company_id', '=', company.id),
            ('amount', '=', tax_amount),
            ('amount_type', '!=', 'group'),  # These need to be handled manually
            ('active', '=', True),
            ('invoice_repartition_line_ids.tag_ids.name', '!=', 'OSS'),
        ])
        return tax_ids

    def get_sprintit_tax_data(self, template_name: str, model: str, tax_substring: str):
        tax_data: dict = self.parse_csv(template_name, model)
        if model != 'account.fiscal.position':
            tax_data = {k: v for k, v in tax_data.items() if tax_substring in k}
        return tax_data

    def parse_csv(self, template_name, model):
        '''
        Adapted from standard odoo account.chart.template

        Can be used to validate created tax data based on our standard templates.

        Not actually used yet, kept in case needed. Reference implementation in 17.0
        '''
        return dict()

    def get_old_new_tax_map(self, company):
        '''
        Tries to match old and new taxes in database.
        Returns result dict with those that could be mapped and
        list with those old taxes that could not be mapped.
        '''
        unmatched = self.env['account.tax']
        res = dict()
        old_tax_ids = self.get_existing_tax_data(company, float(self.tax_old))
        new_tax_ids = self.get_existing_tax_data(company, float(self.tax_new))
        new_tax_name_no_percent_ids = {t.name.replace(self.fmt_tax(self.tax_new), ''): t for t in new_tax_ids}
        for old_tax_id in old_tax_ids:
            corresponding_new_tax = new_tax_name_no_percent_ids.get(old_tax_id.name.replace(self.fmt_tax(self.tax_old), ''))
            if corresponding_new_tax:
                res[old_tax_id] = corresponding_new_tax
            else:
                unmatched | old_tax_id
        return res, unmatched

    def update_default_taxes(self):
        for company in self.company_ids.sudo():
            self = self.sudo().with_company(company)
            tax_map, unmatched = self.get_old_new_tax_map(company)
            for old_tax in [company.account_sale_tax_id, company.account_purchase_tax_id]:
                if old_tax not in tax_map:
                    raise UserError(
                        f"Current default tax {old_tax.name} could not be mapped to a new tax. Did you create the new taxes?"
                    )
            company.account_sale_tax_id = tax_map[company.account_sale_tax_id]
            company.account_purchase_tax_id = tax_map[company.account_purchase_tax_id]
        [c.message_post(body=f"Updated {self.fmt_tax(self.tax_new)}% taxes to default by user {self.env.user.name}") for c in self.company_ids.sudo()]

    def action_update_default_taxes(self):
        self.update_default_taxes()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Success!",
                "message": "Default taxes updated.",
                "type": "success",  # types: success, warning, danger, info
                "sticky": True,  # True/False will display for few seconds if false
            }
        }

