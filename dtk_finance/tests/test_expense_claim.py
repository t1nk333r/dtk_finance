# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""Expense Claim with dtk_finance: VAT per row, CWIP for project rows, one GL line per invoice,
GL Preview and the Company check. Run on a bench with ERPNext + HRMS:
bench --site <site> run-tests --app dtk_finance --module dtk_finance.tests.test_expense_claim

The tests make their own company (_Test DTK Company) with its accounts, expense claim types and
employee, and commit them, so GL Preview's rollback does not take them away. Each test starts with
a rollback; the one test that commits a claim deletes it again.
"""

import frappe
from erpnext.setup.doctype.employee.test_employee import make_employee
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt, nowdate

from dtk_finance.gl_preview import get_expense_claim_gl_preview
from dtk_finance.setup import setup

COMPANY = "_Test DTK Company"
ABBR = "_TDK"
EMPLOYEE_USER = "dtk.claimant@example.com"
APPROVER_USER = "dtk.approver@example.com"
TRAVEL = "_Test DTK Travel"
FOOD = "_Test DTK Food"
VAT_ACCOUNT_NAME = "DTK VAT Input 15%"


def account(name):
	return f"{name} - {ABBR}"


def make_fixtures():
	if not frappe.db.exists("Company", COMPANY):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": COMPANY,
				"abbr": ABBR,
				"default_currency": "SAR",
				"country": "Saudi Arabia",
				"chart_of_accounts": "Standard",
			}
		).insert()

	vat = account(VAT_ACCOUNT_NAME)
	if not frappe.db.exists("Account", vat):
		parent = frappe.db.get_value("Account", {"company": COMPANY, "account_name": "Duties and Taxes", "is_group": 1})
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": VAT_ACCOUNT_NAME,
				"parent_account": parent,
				"company": COMPANY,
				"account_type": "Tax",
			}
		).insert()

	cwip = frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Capital Work in Progress", "is_group": 0})
	frappe.db.set_value("Company", COMPANY, {"custom_input_vat_account": vat, "capital_work_in_progress_account": cwip})

	for expense_type, expense_account in ((TRAVEL, "Travel Expenses"), (FOOD, "Entertainment Expenses")):
		if not frappe.db.exists("Expense Claim Type", expense_type):
			frappe.get_doc(
				{
					"doctype": "Expense Claim Type",
					"expense_type": expense_type,
					"accounts": [{"company": COMPANY, "default_account": account(expense_account)}],
				}
			).insert()

	# Newer HRMS 15 can require an approver on every claim (HR Settings: Expense Approver Mandatory).
	if not frappe.db.exists("User", APPROVER_USER):
		approver = frappe.get_doc(
			{"doctype": "User", "email": APPROVER_USER, "first_name": "DTK Approver", "send_welcome_email": 0}
		).insert()
		approver.add_roles("Expense Approver")

	employee = make_employee(EMPLOYEE_USER, company=COMPANY)
	# make_employee picks any department; one of another company would fail the claim.
	frappe.db.set_value("Employee", employee, "department", None)

	frappe.db.commit()  # nosemgrep: GL Preview rolls back the transaction it runs in
	return employee, cwip


class TestExpenseClaim(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.employee, cls.cwip = make_fixtures()
		frappe.clear_cache(doctype="Company")

	def setUp(self):
		# Each test starts clean: a test that commits must not keep another test's claims.
		frappe.db.rollback()

	def tearDown(self):
		frappe.set_user("Administrator")

	def claim(self, rows, save=True, **values):
		doc = frappe.get_doc(
			{
				"doctype": "Expense Claim",
				"employee": self.employee,
				"company": COMPANY,
				"posting_date": nowdate(),
				"payable_account": account("Creditors"),
				"cost_center": account("Main"),
				"approval_status": "Approved",
				"expense_approver": APPROVER_USER,
				**values,
				"expenses": [
					{
						"expense_date": nowdate(),
						"expense_type": TRAVEL,
						"cost_center": account("Main"),
						"sanctioned_amount": row["amount"],
						**row,
					}
					for row in rows
				],
			}
		)
		return doc.insert() if save else doc

	def gl(self, name):
		return frappe.get_all(
			"GL Entry",
			filters={"voucher_type": "Expense Claim", "voucher_no": name, "is_cancelled": 0},
			fields=["account", "debit", "credit", "remarks", "voucher_detail_no"],
			order_by="creation asc",
		)

	def test_vat_per_row(self):
		doc = self.claim(
			[
				{"description": "Flight", "amount": 200, "custom_vat_rate": "15"},
				{"description": "Lunch", "amount": 40, "custom_vat_rate": "0", "expense_type": FOOD},
				{"description": "Hotel", "amount": 100, "custom_vat_rate": "5"},
			]
		)
		self.assertEqual([r.custom_vat_amount for r in doc.expenses], [30, 0, 5])
		self.assertEqual([r.custom_amount_with_vat for r in doc.expenses], [230, 40, 105])
		# One tax line per row with VAT, on the company's Input VAT Account, with the row's description.
		self.assertEqual(
			[(t.account_head, t.tax_amount, t.description) for t in doc.taxes],
			[(account(VAT_ACCOUNT_NAME), 30, "Flight"), (account(VAT_ACCOUNT_NAME), 5, "Hotel")],
		)
		self.assertEqual(doc.total_taxes_and_charges, 35)
		self.assertEqual(doc.grand_total, 375)

	def test_vat_follows_currency_precision(self):
		doc = self.claim([{"description": "Taxi", "amount": 95.5, "custom_vat_rate": "15"}])
		row = doc.expenses[0]
		self.assertEqual(row.custom_vat_amount, flt(95.5 * 0.15, row.precision("custom_vat_amount")))
		self.assertEqual(doc.total_taxes_and_charges, row.custom_vat_amount)

	def test_rejected_claim_has_no_vat(self):
		doc = self.claim([{"description": "Flight", "amount": 200, "custom_vat_rate": "15"}], approval_status="Rejected")
		self.assertEqual(doc.expenses[0].custom_vat_amount, 0)
		self.assertEqual(doc.taxes, [])
		self.assertEqual(doc.total_taxes_and_charges, 0)

	def test_vat_needs_input_vat_account(self):
		frappe.db.set_value("Company", COMPANY, "custom_input_vat_account", None)
		frappe.clear_cache(doctype="Company")
		try:
			with self.assertRaisesRegex(frappe.ValidationError, "Input VAT Account"):
				self.claim([{"description": "Flight", "amount": 200, "custom_vat_rate": "15"}])
			# Rows at 0% need no VAT account.
			doc = self.claim([{"description": "Lunch", "amount": 40, "custom_vat_rate": "0"}])
			self.assertEqual(doc.taxes, [])
		finally:
			frappe.db.set_value("Company", COMPANY, "custom_input_vat_account", account(VAT_ACCOUNT_NAME))
			frappe.clear_cache(doctype="Company")

	def test_company_refuses_group_or_other_company_vat_account(self):
		other = frappe.db.get_value("Account", {"company": ["!=", COMPANY], "is_group": 0})
		for vat in filter(None, (account("Duties and Taxes"), other)):
			company = frappe.get_doc("Company", COMPANY)
			company.custom_input_vat_account = vat
			with self.assertRaisesRegex(frappe.ValidationError, "ledger account"):
				company.save()

	def test_project_rows_post_to_cwip(self):
		project = frappe.get_doc({"doctype": "Project", "project_name": "_Test DTK Site", "company": COMPANY}).insert()
		doc = self.claim(
			[
				{"description": "Site visit", "amount": 200, "custom_vat_rate": "15", "project": project.name},
				{"description": "Office taxi", "amount": 50, "custom_vat_rate": "15"},
			]
		)
		self.assertEqual([r.default_account for r in doc.expenses], [self.cwip, account("Travel Expenses")])
		# VAT stays on the Input VAT Account.
		self.assertEqual({t.account_head for t in doc.taxes}, {account(VAT_ACCOUNT_NAME)})

		# The claim's project counts for every row.
		doc.project = project.name
		doc.save()
		self.assertEqual([r.default_account for r in doc.expenses], [self.cwip, self.cwip])

		# Without a project the rows go back to their type's account.
		doc.project = None
		for row in doc.expenses:
			row.project = None
		doc.save()
		self.assertEqual([r.default_account for r in doc.expenses], [account("Travel Expenses")] * 2)

	def test_project_rows_need_cwip_account(self):
		frappe.db.set_value("Company", COMPANY, "capital_work_in_progress_account", None)
		frappe.clear_cache(doctype="Company")
		try:
			project = frappe.get_doc({"doctype": "Project", "project_name": "_Test DTK No CWIP", "company": COMPANY}).insert()
			with self.assertRaisesRegex(frappe.ValidationError, "Capital Work in Progress Account"):
				self.claim([{"description": "Site visit", "amount": 200, "custom_vat_rate": "15", "project": project.name}])
		finally:
			frappe.db.set_value("Company", COMPANY, "capital_work_in_progress_account", self.cwip)
			frappe.clear_cache(doctype="Company")

	def test_one_gl_line_per_invoice_with_its_description(self):
		doc = self.claim(
			[
				{"description": "<p>Taxi &amp; parking</p><ul><li>Airport</li></ul>", "amount": 80, "custom_vat_rate": "15"},
				{"description": "Train", "amount": 120, "custom_vat_rate": "15"},
				{"description": "Lunch", "amount": 40, "custom_vat_rate": "0", "expense_type": FOOD},
			],
			remark="_Test DTK trip",
		)
		doc.submit()
		lines = self.gl(doc.name)

		travel = [(g.debit, g.remarks) for g in lines if g.account == account("Travel Expenses")]
		self.assertCountEqual(travel, [(80, "Taxi & parking Airport"), (120, "Train")])
		vat = [(g.debit, g.remarks) for g in lines if g.account == account(VAT_ACCOUNT_NAME)]
		self.assertCountEqual(vat, [(12, "Taxi & parking Airport"), (18, "Train")])
		food = [(g.debit, g.remarks) for g in lines if g.account == account("Entertainment Expenses")]
		self.assertEqual(food, [(40, "Lunch")])
		payable = [(g.credit, g.remarks) for g in lines if g.account == account("Creditors")]
		self.assertEqual(payable, [(270, "_Test DTK trip")])
		self.assertEqual(sum(g.debit for g in lines), sum(g.credit for g in lines))

		doc.cancel()
		net = frappe.db.sql(
			"select sum(debit - credit) from `tabGL Entry` where voucher_type='Expense Claim' and voucher_no=%s",
			doc.name,
		)[0][0]
		self.assertEqual(flt(net), 0)

	def test_project_change_after_submit_is_refused(self):
		project = frappe.get_doc({"doctype": "Project", "project_name": "_Test DTK Late", "company": COMPANY}).insert()
		doc = self.claim([{"description": "Flight", "amount": 200, "custom_vat_rate": "15"}])
		doc.submit()
		doc.project = project.name
		with self.assertRaisesRegex(frappe.ValidationError, "Cancel and amend"):
			doc.save()

	def test_gl_preview_matches_submit_and_keeps_nothing(self):
		doc = self.claim(
			[
				{"description": "Flight", "amount": 200, "custom_vat_rate": "15"},
				{"description": "Lunch", "amount": 40, "custom_vat_rate": "0", "expense_type": FOOD},
			],
			approval_status="Draft",
		)
		frappe.db.commit()  # nosemgrep: the preview rolls back to here
		self.addCleanup(self.delete_committed, doc.name)

		preview = get_expense_claim_gl_preview(doc.name)
		self.assertEqual(len(preview["warnings"]), 1)  # not approved yet
		self.assertEqual(self.gl(doc.name), [])
		self.assertEqual(frappe.db.get_value("Expense Claim", doc.name, "docstatus"), 0)

		doc.reload()
		doc.approval_status = "Approved"
		doc.submit()
		key = lambda g: (g["account"], flt(g["debit"]), flt(g["credit"]), g["remarks"])  # noqa: E731
		self.assertEqual(sorted(map(key, preview["lines"])), sorted(map(key, self.gl(doc.name))))

	def test_gl_preview_needs_submit_permission(self):
		doc = self.claim([{"description": "Flight", "amount": 200, "custom_vat_rate": "15"}])
		frappe.set_user(EMPLOYEE_USER)
		with self.assertRaises(frappe.PermissionError):
			get_expense_claim_gl_preview(doc.name)

	def delete_committed(self, name):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		doc = frappe.get_doc("Expense Claim", name)
		if doc.docstatus == 1:
			doc.cancel()
		frappe.db.delete("GL Entry", {"voucher_type": "Expense Claim", "voucher_no": name})
		frappe.db.delete("Payment Ledger Entry", {"voucher_type": "Expense Claim", "voucher_no": name})
		frappe.delete_doc("Expense Claim", name, force=True)
		frappe.db.commit()  # nosemgrep


class TestSetup(FrappeTestCase):
	def test_setup_keeps_layout_changed_in_customize_form(self):
		filters = {
			"doc_type": "Expense Claim Detail",
			"field_name": "description",
			"property": "columns",
		}
		frappe.db.set_value("Property Setter", filters, "value", "3")
		setup()
		self.assertEqual(frappe.db.get_value("Property Setter", filters, "value"), "3")

	def test_setup_makes_fields(self):
		setup()
		for doctype, fieldname in (
			("Company", "custom_input_vat_account"),
			("Expense Claim Detail", "custom_vat_rate"),
			("Expense Claim Detail", "custom_vat_amount"),
			("Expense Claim Detail", "custom_amount_with_vat"),
		):
			self.assertTrue(frappe.get_meta(doctype).has_field(fieldname), f"{doctype}.{fieldname}")
