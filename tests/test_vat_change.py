import logging

from odoo.tests.common import TransactionCase

log = logging.getLogger(__name__)

class VatChangeTest(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super(VatChangeTest, cls).setUpClass()

        cls.company = cls.env.company
        cls.all_companies = cls.env['res.company'].search([])
        cls.fi_companies = cls.all_companies.filtered(
            lambda r: r.country_id == cls.env.ref('base.fi')
        )

    def test_should_create_all_new_taxes_for_finnish_companies(self):
        wizard = self.env['account.tax.change.wizard'].create({
            'company_ids': self.fi_companies.ids,
        })
        records_by_company = wizard.create_all_new_taxes()
        for company, data in records_by_company.items():
            self.assertEqual(
                data['tax_group'].mapped('name'),
                ['VAT 25.5%'],
            )
            self.assertSetEqual(
                set(data['tax_ids'].mapped('name')),
                {
                    'VAT 25.5%',
                    'VAT 25.5% Service',
                    'Purchase 25.5%',
                    'Purchase 25.5% Service',
                    'Purchase 25.5% (brutto)',
                    'Purchase 25.5% EU Goods',
                    'Purchase 25.5% EU Service',
                    'Purchase 25.5% Construct',
                    'Purchase 25.5% FI Construct',
                    'Purchase 25.5% Non EU Goods',
                    'Purchase Non EU Service',
                    'Import Pay25.5',
                    'Import Deduct25.5'
                },
            )
            self.assertSetEqual(
                set(data['afpts'].mapped('tax_src_id.name')),
                {'VAT 25.5%', 'VAT 25.5% Service', 'Purchase 25.5%', 'Purchase 25.5% Service', 'Purchase 25.5% (brutto)', 'Purchase 25.5% Construct'},
                msg="Wrong account.fiscal.position.tax records created based on name."
            )

            data['tax_ids'] = data['tax_ids'].filtered(lambda t: any([char.isdigit() for char in t.name]))
            for lang in wizard.replace_langs:
                lang_code = lang.code
                translated_records: list = (
                    data['tax_group'].with_context(lang=lang_code).mapped('name')
                    + data['tax_ids'].with_context(lang=lang_code).mapped('name')
                    + data['afpts'].with_context(lang=lang_code).mapped('tax_src_id.name')
                )
                # Check that every translated value contains the new tax and not the old one.
                self.assertTrue(
                    all([wizard.tax_new in name for name in translated_records])
                )
