# Part of Odoo. See LICENSE file for full copyright and licensing details.

import json
import re

from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.l10n_lk_invoice.models.account_move import (
    LK_TAX_INVOICE_MAX_LENGTH,
    _lk_sql_seq_regex,
)


@tagged("post_install", "-at_install", "post_install_l10n")
class TestLkTaxInvoiceSequence(AccountTestInvoicingCommon):
    @classmethod
    @AccountTestInvoicingCommon.setup_country("lk")
    def setUpClass(cls):
        super().setUpClass()
        cls.change_company_country(cls.env.company, cls.env.ref("base.lk"))
        cls.env.company.partner_id.write(
            {
                "vat": "12345678901237000",
                "country_id": cls.env.ref("base.lk").id,
            },
        )
        cls.sales_journal = cls.company_data["default_journal_sale"]
        cls.sales_journal.code = "BRN01"

        cls.lk_exempt_group = cls.env["account.tax.group"].search(
            [("country_id.code", "=", "LK"), ("name", "=", "Exempt")],
            limit=1,
        )
        cls.lk_exempt_tax = cls.env["account.tax"].create(
            {
                "name": "0% Exempt (test)",
                "amount": 0,
                "amount_type": "percent",
                "tax_group_id": cls.lk_exempt_group.id,
                "country_id": cls.env.ref("base.lk").id,
                "type_tax_use": "sale",
            },
        )
        cls.lk_group_18 = cls.env["account.tax.group"].search(
            [("country_id.code", "=", "LK"), ("name", "=", "18%")],
            limit=1,
        )
        cls.lk_taxable_tax = cls.env["account.tax"].create(
            {
                "name": "18% (test)",
                "amount": 18,
                "amount_type": "percent",
                "tax_group_id": cls.lk_group_18.id,
                "country_id": cls.env.ref("base.lk").id,
                "type_tax_use": "sale",
            },
        )
        cls.lk_group_zero_rated = cls.env["account.tax.group"].search(
            [("country_id.code", "=", "LK"), ("name", "=", "Zero-rated")],
            limit=1,
        )
        cls.lk_zero_rated_tax = cls.env["account.tax"].create(
            {
                "name": "0% Zero-rated (test)",
                "amount": 0,
                "amount_type": "percent",
                "tax_group_id": cls.lk_group_zero_rated.id,
                "country_id": cls.env.ref("base.lk").id,
                "type_tax_use": "sale",
            },
        )

    def _create_lk_invoice(self, invoice_date, post=True, journal=None):
        return self._create_invoice(
            move_type="out_invoice",
            invoice_date=invoice_date,
            post=post,
            journal_id=journal or self.sales_journal,
        )

    def _open_resequence_wizard(self, invoices, first_name="26MAY_X1_00010"):
        wizard = Form(
            self.env["account.resequence.wizard"].with_context(
                active_ids=invoices.ids,
                active_model="account.move",
            ),
        )
        wizard.first_name = first_name
        return wizard

    # ----------------------------------------
    # Sequence Format Generation
    # ----------------------------------------

    def test_initial_lk_tax_invoice_sequence_format(self):
        """First invoice gets 00001."""
        invoice = self._create_lk_invoice("2026-05-15")
        self.assertEqual(invoice.name, "26MAY_BRN01_00001")

    def test_consecutive_invoices_same_month(self):
        """Two invoices in the same month produce contiguous sequence numbers."""
        inv1 = self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-05-20")
        self.assertEqual(inv1.name, "26MAY_BRN01_00001")
        self.assertEqual(inv2.name, "26MAY_BRN01_00002")

    def test_sequence_continues_on_month_boundary(self):
        """Sequence counter continues across months; only month abbreviation changes."""
        inv1 = self._create_lk_invoice("2026-05-31")
        inv2 = self._create_lk_invoice("2026-06-01")
        self.assertEqual(
            inv1.name,
            "26MAY_BRN01_00001",
            "First invoice should have May sequence",
        )
        self.assertEqual(
            inv2.name,
            "26JUN_BRN01_00002",
            "Second invoice should continue sequence with June",
        )

    def test_year_rollover(self):
        """Year abbreviation advances on the next calendar year."""
        inv1 = self._create_lk_invoice("2025-12-31")
        inv2 = self._create_lk_invoice("2026-01-01")
        self.assertEqual(inv1.name, "25DEC_BRN01_00001")
        self.assertEqual(inv2.name, "26JAN_BRN01_00002")

    def test_all_month_abbreviations(self):
        """Verify all 12 months produce correct three-letter abbreviations."""
        expected = [
            "26JAN",
            "26FEB",
            "26MAR",
            "26APR",
            "26MAY",
            "26JUN",
            "26JUL",
            "26AUG",
            "26SEP",
            "26OCT",
            "26NOV",
            "26DEC",
        ]
        for month_num in range(1, 13):
            invoice = self._create_lk_invoice(f"2026-{month_num:02d}-15")
            self.assertTrue(
                invoice.name.startswith(expected[month_num - 1]),
                f"Month {month_num:02d}: {invoice.name} should start with {expected[month_num - 1]}",
            )

    # ----------------------------------------
    # Journal Code Handling
    # ----------------------------------------

    def test_journal_code_preserves_case(self):
        """Lowercase journal codes stay lowercased."""
        journal = self.sales_journal.copy({"code": "lowcode"})
        invoice = self._create_lk_invoice("2026-05-15", journal=journal)
        self.assertEqual(invoice.name, "26MAY_lowco_00001")

    def test_journal_code_alphanumeric(self):
        """Digits in journal codes do not break anti-regex or parsing."""
        journal = self.sales_journal.copy({"code": "BR24X"})
        invoice = self._create_lk_invoice("2026-05-15", journal=journal)
        self.assertEqual(invoice.name, "26MAY_BR24X_00001")

    def test_journal_code_max_length(self):
        """Verify handling of journal code at 5 char limit."""
        max_code = "A" * 5
        journal = self.sales_journal.copy({"code": max_code})
        invoice = self._create_lk_invoice("2026-05-15", journal=journal)
        self.assertIn(max_code, invoice.name)

    def test_journal_code_special_chars(self):
        """Verify the handling of journal code with hyphens and underscores."""
        journal = self.sales_journal.copy({"code": "BR-NC"})
        invoice = self._create_lk_invoice("2026-05-15", journal=journal)
        self.assertEqual(invoice.name, "26MAY_BR-NC_00001")

    # ----------------------------------------
    # Starting Sequence and Format Params
    # ----------------------------------------

    def test_get_starting_sequence_format(self):
        """Initial LK sequence is YYMMM_JOURNAL_00000."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)
        self.assertEqual(
            invoice._get_starting_sequence(),
            "26MAY_BRN01_00000",
        )

    def test_sequence_format_param_has_month_abbr(self):
        """LK sequence format includes month_abbr parameter."""
        invoice = self._create_lk_invoice("2026-05-15")
        _fmt, vals = invoice._get_sequence_format_param(invoice.name)
        self.assertIn("month_abbr", vals)

    def test_get_sequence_format_param_all_values(self):
        """Verify _get_sequence_format_param returns all expected values."""
        invoice = self._create_lk_invoice("2026-05-15")
        _fmt, vals = invoice._get_sequence_format_param(invoice.name)
        expected_keys = {
            "year",
            "year_length",
            "year_end",
            "year_end_length",
            "month",
            "month_abbr",
            "journal_code",
            "seq",
            "seq_length",
            "suffix",
        }
        self.assertEqual(
            set(vals.keys()),
            expected_keys,
            "Should return all format parameters",
        )
        self.assertEqual(vals["year"], 26)
        self.assertEqual(vals["month"], 5)
        self.assertEqual(vals["month_abbr"], "MAY")
        self.assertEqual(vals["journal_code"], "BRN01")
        self.assertEqual(vals["seq"], 1)

    def test_get_next_sequence_format_updates_date(self):
        """Verify _get_next_sequence_format updates year/month from invoice date."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)
        _fmt, vals = invoice._get_next_sequence_format()
        self.assertEqual(vals["year"], 26, "Year should be 2-digit from invoice date")
        self.assertEqual(vals["month"], 5, "Month should match invoice date")
        self.assertEqual(vals["month_abbr"], "MAY", "Month abbr should match invoice date")

    def test_sequence_format_param_non_lk_falls_back(self):
        """Verify _get_sequence_format_param falls back to super for non-LK."""
        us_invoice = self._create_invoice(move_type="out_invoice", invoice_date="2026-05-15")
        us_invoice.company_id.country_id = self.env.ref("base.us")
        us_invoice.company_id.account_fiscal_country_id = self.env.ref("base.us")
        us_invoice.invalidate_model(["country_code"])
        if us_invoice.name:
            _fmt, vals = us_invoice._get_sequence_format_param(us_invoice.name)
            self.assertNotIn("month_abbr", vals)
        else:
            self.skipTest("Non-LK invoice has no name in draft state")

    def test_next_sequence_format_within_max_length(self):
        """Generated sequence never exceeds max length."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)
        fmt, vals = invoice._get_next_sequence_format()
        formatted = fmt.format(**vals)
        self.assertLessEqual(len(formatted), LK_TAX_INVOICE_MAX_LENGTH)

    def test_manual_sequence_change_updates_next_numbers(self):
        """After manually renaming an invoice, the next number picks up from there."""
        invoice = self._create_lk_invoice("2026-05-15")
        invoice.name = "26MAY_R2_00500"
        next_invoice = self._create_lk_invoice("2026-05-16")
        self.assertEqual(next_invoice.name, "26MAY_R2_00501")

    # ----------------------------------------
    # Sequence Date Validation
    # ----------------------------------------

    def test_sequence_matches_date(self):
        """LK sequence matches its invoice date."""
        invoice = self._create_lk_invoice("2026-05-15")
        self.assertTrue(invoice._sequence_matches_date())

    def test_sequence_matches_date_none_name(self):
        """Verify _sequence_matches_date handles None name gracefully."""
        invoice = self.env["account.move"].new(
            {
                "name": None,
                "date": "2026-05-15",
                "move_type": "out_invoice",
            },
        )
        result = invoice._sequence_matches_date()
        self.assertIsInstance(result, bool)

    def test_sequence_matches_date_empty_name(self):
        """Verify _sequence_matches_date handles empty name gracefully."""
        invoice = self.env["account.move"].new(
            {
                "name": "",
                "date": "2026-05-15",
                "move_type": "out_invoice",
            },
        )
        result = invoice._sequence_matches_date()
        self.assertIsInstance(result, bool)

    def test_sequence_wrong_month_does_not_match(self):
        """Sequence with the wrong month abbreviation fails to match."""
        invoice = self.env["account.move"].new(
            {
                "name": "26JUN_BRN01_00001",
                "date": "2026-05-15",
                "move_type": "out_invoice",
            },
        )
        self.assertFalse(invoice._sequence_matches_date())

    def test_sequence_wrong_year_does_not_match(self):
        """Sequence with the wrong year fails to match."""
        invoice = self.env["account.move"].new(
            {
                "name": "27MAY_BRN01_00001",
                "date": "2026-05-15",
                "move_type": "out_invoice",
            },
        )
        self.assertFalse(invoice._sequence_matches_date())

    # ----------------------------------------
    # Sequence Never Resets
    # ----------------------------------------

    def test_sequence_number_reset_is_never(self):
        """LK sequences never reset."""
        invoice = self._create_lk_invoice("2026-05-15")
        self.assertEqual(
            invoice._deduce_sequence_number_reset(invoice.name),
            "never",
        )

    # ----------------------------------------
    # Max Length Enforcement
    # ----------------------------------------

    def test_constrains_l10n_lk_sequence_length_boundary(self):
        """Verify the max length constraint at the exact boundary (40 chars)."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)
        valid_name = "26MAY_BRN01_0000000000000000000000000000"
        self.assertEqual(len(valid_name), 40)
        invoice.write({"name": valid_name})

    def test_constrains_l10n_lk_sequence_length_exceeded(self):
        """Verify max length constraint when exceeded (41+ chars)."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)
        invalid_name = "26MAY_BRN01_000000000000000000000000000000000"
        self.assertGreater(
            len(invalid_name),
            LK_TAX_INVOICE_MAX_LENGTH,
            "Test name should exceed max length",
        )
        with self.assertRaises(UserError):
            invoice.write({"name": invalid_name})

    # ----------------------------------------
    # _get_last_sequence
    # ----------------------------------------

    def test_get_last_sequence_lk(self):
        """Verify _get_last_sequence returns the correct LK sequence."""
        self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-05-20")
        last = inv2._get_last_sequence()
        self.assertEqual(
            last,
            "26MAY_BRN01_00001",
            "Should return the previous LK sequence",
        )

    def test_get_last_sequence_non_lk(self):
        """Verify _get_last_sequence delegates to super for non-LK."""
        us_invoice = self._create_invoice(move_type="out_invoice", invoice_date="2026-05-15")
        us_invoice.company_id.country_id = self.env.ref("base.us")
        us_invoice.company_id.account_fiscal_country_id = self.env.ref("base.us")
        us_invoice.invalidate_model(["country_code"])
        result = us_invoice._get_last_sequence()
        self.assertNotIn(
            "_",
            result or "",
            "Non-LK invoices should not use LK sequence format",
        )

    def test_get_last_sequence_with_origin(self):
        """Verify _get_last_sequence excludes the origin invoice."""
        self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-05-20")
        result = inv2.with_context(origin_id=inv2.id)._get_last_sequence()
        self.assertEqual(
            result,
            "26MAY_BRN01_00001",
            "Should exclude origin invoice from results",
        )

    def test_get_last_sequence_unsaved_record(self):
        """_get_last_sequence must handle records with a NewId (e.g. clicking
        'New' in the UI), whose id cannot be bound to an SQL query."""
        self._create_lk_invoice("2026-05-15")
        invoice = self.env["account.move"].new(
            {
                "move_type": "out_invoice",
                "journal_id": self.sales_journal.id,
                "company_id": self.env.company.id,
                "partner_id": self.partner.id,
                "invoice_date": "2026-05-21",
            },
        )
        result = invoice._get_last_sequence()
        self.assertEqual(
            result,
            "26MAY_BRN01_00001",
            "Should return the last posted LK sequence without raising",
        )

    # ----------------------------------------
    # _lk_sql_seq_regex
    # ----------------------------------------

    def test_lk_sql_seq_regex_removes_named_groups(self):
        """Verify regex transformation removes named groups for PSQL."""
        psql_regex = _lk_sql_seq_regex()
        self.assertNotIn(
            "?P<",
            psql_regex,
            "PSQL-safe regex should not have named groups",
        )

    def test_lk_sql_seq_regex_removes_lazy_quantifiers(self):
        """Verify regex transformation removes lazy quantifiers for PSQL."""
        psql_regex = _lk_sql_seq_regex()
        self.assertNotIn(
            "*?",
            psql_regex,
            "PSQL-safe regex should not have lazy quantifiers",
        )

    def test_lk_sql_seq_regex_matches_valid_sequence(self):
        """Verify transformed regex still matches valid LK sequences."""
        psql_regex = _lk_sql_seq_regex()
        self.assertTrue(
            re.match(psql_regex, "26MAY_BRN01_00001"),
            "Should match valid LK sequence",
        )
        self.assertTrue(
            re.match(psql_regex, "26JUN_BR24X1_00001"),
            "Should match sequence with digits in journal code",
        )

    # ----------------------------------------
    # Non-LK Documents
    # ----------------------------------------

    def test_refund_does_not_use_lk_sequence(self):
        """Refunds should not use LK tax invoice sequence."""
        self.assertFalse(
            self.env["account.move"]
            .with_context(default_move_type="out_refund")
            ._l10n_lk_use_tax_invoice_sequence(),
        )

    def test_in_invoice_does_not_use_lk_sequence(self):
        """Vendor bills should not use LK tax invoice sequence."""
        self.assertFalse(
            self.env["account.move"]
            .with_context(default_move_type="in_invoice")
            ._l10n_lk_use_tax_invoice_sequence(),
        )

    def test_receipt_does_not_use_lk_sequence(self):
        """Receipts should not use LK tax invoice sequence."""
        product = self.env["product.product"].create({"name": "Test Product"})
        receipt = self.env["account.move"].create(
            {
                "move_type": "out_receipt",
                "partner_id": self.partner_a.id,
                "journal_id": self.sales_journal.id,
                "invoice_date": "2026-05-15",
                "line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "name": "Test Line",
                            "quantity": 1,
                            "price_unit": 100,
                        },
                    ),
                ],
            },
        )
        self.assertFalse(
            receipt._l10n_lk_use_tax_invoice_sequence(),
            "Receipts should not use LK sequence",
        )
        receipt.action_post()
        self.assertNotRegex(
            r"^\d{2}[A-Z]{3}_[A-Z0-9]+_\d+",
            receipt.name or "",
            "Receipt name should not match LK sequence pattern",
        )

    # ----------------------------------------
    # Report Name Routing
    # ----------------------------------------

    def test_get_name_invoice_report_lk(self):
        """LK invoices use a custom report template."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)
        self.assertEqual(
            invoice._get_name_invoice_report(),
            "l10n_lk_invoice.report_invoice_document",
        )

    def test_get_name_invoice_report_non_lk(self):
        """Non-LK invoices use a standard report template."""
        us_invoice = self._create_invoice(
            move_type="out_invoice",
            invoice_date="2026-05-15",
        )
        us_invoice.company_id.country_id = self.env.ref("base.us")
        us_invoice.company_id.account_fiscal_country_id = self.env.ref("base.us")
        us_invoice.invalidate_model(["country_code"])
        self.assertEqual(
            us_invoice._get_name_invoice_report(),
            "account.report_invoice_document",
        )

    # ----------------------------------------
    # VAT Registration Fields
    # ----------------------------------------

    def test_vat_suffix_auto_detection(self):
        """l10n_lk_vat_registered is computed from VAT number suffix."""
        company_partner = self.env.company.partner_id
        company_partner.vat = "1234567897000"
        self.assertTrue(self.env.company.l10n_lk_vat_registered)

        company_partner.vat = "1234567890000"
        self.assertFalse(self.env.company.l10n_lk_vat_registered)

        company_partner.vat = "123456789"
        self.assertFalse(self.env.company.l10n_lk_vat_registered)

    # ----------------------------------------
    # Tax Invoice Qualification (_l10n_lk_is_tax_invoice_company)
    # Controls whether the PDF shows "Tax Invoice" / "Supply Date" etc.
    # ----------------------------------------

    def test_tax_invoice_requires_both_vat_registered(self):
        """Both company and partner must be VAT-registered."""
        invoice = self._create_lk_invoice("2026-05-15", post=False)

        self.env.company.l10n_lk_vat_registered = False
        invoice.partner_id.l10n_lk_vat_registered = False
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

        self.env.company.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertTrue(invoice._l10n_lk_is_tax_invoice_company())

    def test_non_lk_country_not_tax_invoice(self):
        """Non-LK country invoices are not tax invoices."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_taxable_tax.id],
        )
        invoice.company_id.country_id = self.env.ref("base.us")
        invoice.company_id.account_fiscal_country_id = self.env.ref("base.us")
        invoice.invalidate_model(["country_code"])
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_no_tax_on_product_line_not_tax_invoice(self):
        """Invoice with no tax on product lines is not a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_exempt_tax_only_not_tax_invoice(self):
        """Invoice with only exempt tax is not a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_exempt_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_taxable_18_tax_is_tax_invoice(self):
        """Invoice with 18% tax is a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_taxable_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertTrue(invoice._l10n_lk_is_tax_invoice_company())

    def test_zero_rated_tax_only_is_tax_invoice(self):
        """Invoice with only zero-rated tax is a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_zero_rated_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertTrue(invoice._l10n_lk_is_tax_invoice_company())

    def test_combined_18_and_zero_rated_is_tax_invoice(self):
        """Invoice with both 18% and zero-rated taxes is a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_taxable_tax.id, self.lk_zero_rated_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertTrue(invoice._l10n_lk_is_tax_invoice_company())

    def test_mixed_exempt_and_taxable_not_tax_invoice(self):
        """Invoice with mixed exempt and taxable taxes is not a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_exempt_tax.id, self.lk_taxable_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_mixed_zero_rated_and_exempt_not_tax_invoice(self):
        """Invoice with mixed zero-rated and exempt taxes is not a tax invoice."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_zero_rated_tax.id, self.lk_exempt_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_multi_line_taxable_and_exempt_not_tax_invoice(self):
        """Invoice with mixed product lines (taxable and exempt) is not a tax invoice."""
        invoice = self._create_invoice(
            invoice_date="2026-05-15",
            invoice_line_ids=[
                self._prepare_invoice_line(
                    product_id=self.product_a.id,
                    tax_ids=[self.lk_taxable_tax.id],
                ),
                self._prepare_invoice_line(
                    product_id=self.product_b.id,
                    tax_ids=[self.lk_exempt_tax.id],
                ),
            ],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_multi_line_taxable_and_untaxed_not_tax_invoice(self):
        """Invoice with mixed product lines (taxable and untaxed) is not a tax invoice."""
        invoice = self._create_invoice(
            invoice_date="2026-05-15",
            invoice_line_ids=[
                self._prepare_invoice_line(
                    product_id=self.product_a.id,
                    tax_ids=[self.lk_taxable_tax.id],
                ),
                self._prepare_invoice_line(
                    product_id=self.product_b.id,
                    tax_ids=[],
                ),
            ],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    def test_section_lines_ignored_by_has_taxable_taxes(self):
        """Sections and notes are filtered out; only product lines matter."""
        invoice = self._create_invoice_one_line(
            invoice_date="2026-05-15",
            product_id=self.product_a.id,
            tax_ids=[self.lk_taxable_tax.id],
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.assertTrue(invoice._l10n_lk_is_tax_invoice_company())

        self.env["account.move.line"].create(
            [
                {
                    "move_id": invoice.id,
                    "display_type": "line_section",
                    "name": "Section Header",
                },
                {
                    "move_id": invoice.id,
                    "display_type": "line_note",
                    "name": "Note",
                },
            ],
        )
        self.env.flush_all()
        self.assertTrue(invoice._l10n_lk_is_tax_invoice_company())

    def test_all_sections_no_product_lines_not_tax_invoice(self):
        """Invoice with only section/note lines (no product lines) fails."""
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.partner_a.id,
                "invoice_date": "2026-05-15",
                "country_code": "LK",
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "display_type": "line_section",
                            "name": "Section",
                        },
                    ),
                    (
                        0,
                        0,
                        {
                            "display_type": "line_note",
                            "name": "Note",
                        },
                    ),
                ],
            },
        )
        self.env.company.l10n_lk_vat_registered = True
        invoice.partner_id.l10n_lk_vat_registered = True
        self.env.flush_all()
        self.assertFalse(invoice._l10n_lk_is_tax_invoice_company())

    # ----------------------------------------
    # Resequence
    # ----------------------------------------

    def test_resequence_updates_month_abbr_on_boundary(self):
        """A resequencing spanning two months must use each record's actual month."""
        invoices = self._create_lk_invoice("2026-05-31") + self._create_lk_invoice(
            "2026-06-01",
        )

        resequence_wizard = self._open_resequence_wizard(invoices, "26MAY_X1_00010")
        new_values = json.loads(resequence_wizard.new_values)

        self.assertEqual(
            new_values[str(invoices[0].id)]["new_by_name"],
            "26MAY_X1_00010",
            "May invoice should keep May abbreviation",
        )
        self.assertEqual(
            new_values[str(invoices[1].id)]["new_by_name"],
            "26JUN_X1_00011",
            "June invoice should have June abbreviation",
        )

        resequence_wizard.save().resequence()
        self.assertEqual(
            invoices[0].name,
            "26MAY_X1_00010",
            "First invoice should have May in name",
        )
        self.assertEqual(
            invoices[1].name,
            "26JUN_X1_00011",
            "Second invoice should have June in name",
        )

    def test_resequence_preserves_journal_code(self):
        """Resequence preserves the journal code in the sequence."""
        journal = self.sales_journal.copy({"code": "BRANCH1"})
        invoices = self._create_lk_invoice(
            "2026-05-15",
            journal=journal,
        ) + self._create_lk_invoice("2026-05-20", journal=journal)

        resequence_wizard = self._open_resequence_wizard(
            invoices,
            "26MAY_BRANCH1_00100",
        )
        new_values = json.loads(resequence_wizard.new_values)

        self.assertEqual(
            new_values[str(invoices[0].id)]["new_by_name"],
            "26MAY_BRANCH1_00100",
        )
        self.assertEqual(
            new_values[str(invoices[1].id)]["new_by_name"],
            "26MAY_BRANCH1_00101",
        )

    def test_resequence_by_date_sorting(self):
        """By-date view orders by date; earlier date gets lower seq."""
        invoices = self._create_lk_invoice("2026-05-20") + self._create_lk_invoice(
            "2026-05-15",
        )

        resequence_wizard = self._open_resequence_wizard(invoices, "26MAY_X1_00010")
        new_values = json.loads(resequence_wizard.new_values)

        self.assertEqual(
            new_values[str(invoices[1].id)]["new_by_date"],
            "26MAY_X1_00010",
        )
        self.assertEqual(
            new_values[str(invoices[0].id)]["new_by_date"],
            "26MAY_X1_00011",
        )

    def test_resequence_by_date_cross_month_uses_per_record_abbr(self):
        """By-date resequence spanning months assigns the correct month abbreviation per record."""
        inv1 = self._create_lk_invoice("2026-05-20")
        inv2 = self._create_lk_invoice("2026-05-15")
        inv3 = self._create_lk_invoice("2026-06-15")
        invoices = inv1 + inv2 + inv3

        resequence_wizard = self._open_resequence_wizard(invoices, "26MAY_X1_00010")
        new_values = json.loads(resequence_wizard.new_values)

        self.assertEqual(
            new_values[str(inv2.id)]["new_by_date"],
            "26MAY_X1_00010",
        )
        self.assertEqual(
            new_values[str(inv1.id)]["new_by_date"],
            "26MAY_X1_00011",
        )
        self.assertEqual(
            new_values[str(inv3.id)]["new_by_date"],
            "26JUN_X1_00012",
        )

    def test_resequence_draft_without_name_no_crash(self):
        """Resequencing with draft invoices without names does not crash."""
        lk_invoice = self._create_lk_invoice("2026-05-15")
        draft = self._create_lk_invoice("2026-05-20", post=False)
        draft.name = False

        resequence_wizard = self._open_resequence_wizard(
            lk_invoice + draft,
            "26MAY_X1_00010",
        )
        new_values = json.loads(resequence_wizard.new_values)

        self.assertEqual(
            new_values[str(draft.id)]["new_by_name"],
            "26MAY_X1_00010",
        )
        self.assertEqual(
            new_values[str(lk_invoice.id)]["new_by_name"],
            "26MAY_X1_00011",
        )

    # ----------------------------------------
    # Sequence Chain Integrity
    # ----------------------------------------

    def test_is_last_from_seq_chain_lk_single_invoice(self):
        """A single invoice is trivially the last in its chain."""
        invoice = self._create_lk_invoice("2026-05-15")
        self.assertTrue(invoice._is_last_from_seq_chain())

    def test_is_last_from_seq_chain_newer_exists(self):
        """An invoice is not last if a later one exists with the same journal code."""
        inv1 = self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-06-15")
        self.assertFalse(inv1._is_last_from_seq_chain())
        self.assertTrue(inv2._is_last_from_seq_chain())

    def test_is_last_from_seq_chain_with_origin(self):
        """Verify _is_last_from_seq_chain handles _origin context."""
        inv1 = self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-05-20")
        self.assertTrue(inv1.with_context(origin_id=inv2.id)._is_last_from_seq_chain())

    def test_is_end_of_seq_chain_contiguous_same_chain(self):
        """A contiguous block at the tail of the same journal chain."""
        self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-06-15")
        inv3 = self._create_lk_invoice("2026-06-20")
        self.assertTrue((inv2 + inv3)._is_end_of_seq_chain())

    def test_is_end_of_seq_chain_gap_in_middle(self):
        """A gap in sequence numbers fails the contiguity check."""
        inv1 = self._create_lk_invoice("2026-05-15")
        self._create_lk_invoice("2026-06-15")
        inv3 = self._create_lk_invoice("2026-06-20")
        self.assertFalse((inv1 + inv3)._is_end_of_seq_chain())

    def test_is_end_of_seq_chain_not_at_tail(self):
        """The block must be at the tail of the chain."""
        inv1 = self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-06-15")
        self._create_lk_invoice("2026-06-20")
        self.assertFalse((inv1 + inv2)._is_end_of_seq_chain())

    def test_is_end_of_seq_chain_cross_month_still_one_chain(self):
        """Invoices from different months but the same journal are one chain."""
        self._create_lk_invoice("2026-05-31")
        inv2 = self._create_lk_invoice("2026-06-01")
        inv3 = self._create_lk_invoice("2026-06-15")
        self.assertTrue((inv2 + inv3)._is_end_of_seq_chain())

    def test_is_end_of_seq_chain_different_journals(self):
        """Invoices from different journals belong to separate chains."""
        journal2 = self.sales_journal.copy({"code": "BANK2"})
        inv1 = self._create_lk_invoice("2026-05-15")
        inv2 = self._create_lk_invoice("2026-05-15", journal=journal2)
        self.assertTrue((inv1 + inv2)._is_end_of_seq_chain())
