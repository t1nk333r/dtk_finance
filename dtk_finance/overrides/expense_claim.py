# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""Expense Claim with VAT per invoice row, posted to the GL one line per invoice.

Account: a row with a project (its own, or the claim's) posts to the company's Capital Work in
Progress Account instead of its Expense Claim Type's account; a row without one posts to the
type's account, as in HRMS. The VAT stays on the Input VAT Account either way.

One expense row is one invoice. Its VAT is VAT Rate (custom field, default 15) % of the
sanctioned amount, 0 when the claim is Rejected; Amount + VAT is the two together. Amounts are
before VAT: the VAT is paid on top.

On every save and submit, from the desk, the Frappe HR app, the REST API or a Data Import, the
Taxes and Charges table is rebuilt from the rows: one line per row with VAT, on the company's
Input VAT Account (custom field on Company), with the row's description. Tax lines added by
hand are replaced.

Posting: HRMS builds one GL line per expense row and per tax line, then ERPNext merges lines
that share an account and cost center, and every line gets the claim's single remark. Here each
of those lines is tagged with its row (voucher_detail_no, part of ERPNext's merge key), so they
stay apart, and takes the row's description as its remark. The payable line, the advance lines
and the amounts are as HRMS makes them. Cancelling reverses whatever lines the claim posted, so
claims submitted before this app cancel as before.

After submit, HRMS lets the project be changed and reposts the GL without running validate. A
change that would move a row between CWIP and its type's account is refused, because the row's
account cannot be changed after submit.
"""

import frappe
from frappe import _
from frappe.utils import flt
from hrms.hr.doctype.expense_claim.expense_claim import ExpenseClaim as HRMSExpenseClaim
from hrms.hr.doctype.expense_claim.expense_claim import get_expense_claim_account

from dtk_finance.text import plain_text

ROW_DOCTYPES = ("Expense Claim Detail", "Expense Taxes and Charges")


def get_input_vat_account(company: str) -> str:
	account = frappe.get_cached_value("Company", company, "custom_input_vat_account")
	if not account:
		frappe.throw(
			_("Set the Input VAT Account on Company {0}: expense claims post their VAT there.").format(
				frappe.bold(company)
			),
			title=_("No Input VAT Account"),
		)
	return account


def get_cwip_account(company: str) -> str:
	account = frappe.get_cached_value("Company", company, "capital_work_in_progress_account")
	if not account:
		frappe.throw(
			_(
				"Set the Capital Work in Progress Account on Company {0}: expense rows with a project post there."
			).format(frappe.bold(company)),
			title=_("No Capital Work in Progress Account"),
		)
	return account


class ExpenseClaim(HRMSExpenseClaim):
	def validate(self):
		# HRMS fills the project from the task at the end of its validate; the CWIP switch needs
		# it now.
		if self.task and not self.project:
			self.project = frappe.db.get_value("Task", self.task, "project")
		# Before HRMS's validate, which keeps a row's account once set, checks advances against
		# the VAT total and totals the taxes table.
		self.set_row_accounts()
		self.set_row_vat()
		super().validate()

	def before_update_after_submit(self):
		before = self.get_doc_before_save()
		if not before:
			return
		had_project = {row.name: bool(row.project or before.project) for row in before.expenses}
		for row in self.expenses:
			if row.name in had_project and bool(row.project or self.project) != had_project[row.name]:
				frappe.throw(
					_(
						"Row {0}: adding or removing a project after submit would move the expense between"
						" the CWIP account and {1}'s account. Cancel and amend the claim instead."
					).format(row.idx, frappe.bold(row.expense_type)),
					title=_("Project changed after submit"),
				)

	def set_row_accounts(self):
		"""A row with a project posts to CWIP, any other row to its Expense Claim Type's account.

		Set on every save, so taking the project off a row puts it back on the type's account.
		HRMS posts a row with the claim's project when the row has none, so that counts too.
		"""
		cwip = None
		for row in self.expenses:
			if row.project or self.project:
				cwip = cwip or get_cwip_account(self.company)
				row.default_account = cwip
			elif row.expense_type:
				row.default_account = get_expense_claim_account(row.expense_type, self.company)["account"]

	def set_row_vat(self):
		rejected = self.approval_status == "Rejected"
		vat_account = None

		self.set("taxes", [])
		for row in self.expenses:
			# VAT follows what is reimbursed: the sanctioned amount. The desk form and the
			# Frappe HR app copy amount to it; an API call or Data Import must send it itself.
			base = 0 if rejected else flt(row.sanctioned_amount, row.precision("sanctioned_amount"))
			# Rounded to the currency precision (System Settings), as the GL will be.
			row.custom_vat_amount = flt(
				base * flt(row.custom_vat_rate) / 100, row.precision("custom_vat_amount")
			)
			row.custom_amount_with_vat = flt(
				base + row.custom_vat_amount, row.precision("custom_amount_with_vat")
			)
			if not row.custom_vat_amount:
				continue

			vat_account = vat_account or get_input_vat_account(self.company)
			self.append(
				"taxes",
				{
					"account_head": vat_account,
					"rate": 0,  # ERPNext applies a rate to the whole claim total, not to one row
					"tax_amount": row.custom_vat_amount,
					"description": plain_text(row.description) or row.expense_type,
					"cost_center": row.cost_center or self.cost_center,
					"project": row.project,
				},
			)

		# HRMS checks advances against this before it recalculates it (validate_advances runs
		# before calculate_taxes), so set it now.
		self.total_taxes_and_charges = flt(
			sum(flt(tax.tax_amount) for tax in self.taxes), self.precision("total_taxes_and_charges")
		)

	def get_gl_dict(self, args, account_currency=None, item=None):
		gl = super().get_gl_dict(args, account_currency, item)
		if getattr(item, "doctype", None) in ROW_DOCTYPES:
			gl.voucher_detail_no = item.name
			gl.remarks = plain_text(item.get("description")) or item.get("expense_type") or gl.remarks
		return gl
