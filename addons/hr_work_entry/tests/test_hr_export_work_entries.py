from odoo.fields import Date
from odoo.tests import Form
from odoo.tests.common import TransactionCase, tagged


@tagged('at_install', '-post_install')
class TestHrExportWorkEntries(TransactionCase):

    def test_export_work_entries_with_multiple_contract_versions(self):
        employee = self.env['hr.employee'].create({
            'name': 'Jimmy',
            'wage': 5000.0,
            'employee_type_id': self.env.ref('hr.contract_type_employee').id,
            'date_version': Date.to_date('2026-01-01'),
            'contract_date_start': Date.to_date('2026-01-01'),
        })
        employee.create_version({
            'date_version': Date.to_date('2026-02-01'),
        })
        export = Form(self.env['hr.export.work.entries']).save().download_export()

        self.assertTrue(export['url'])
        self.assertEqual(export['name'], 'Download Export')
