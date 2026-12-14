# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""GL Preview on a draft Expense Claim: the GL lines its submit would post.

As ERPNext's Accounting Ledger preview on invoices: post the claim's GL entries, read them back,
then roll the whole request back, so nothing is kept. That way the preview is exactly what
submit posts (merging, rounding, dimensions), with the remark and project of each line.

Only someone who may submit the claim can run it. Posting runs ERPNext's checks as the caller
(budgets, frozen accounts), and a budget message shows the cost center's spending, which an
employee who can only read their own claim should not see.
"""

import frappe
from frappe import _

FIELDS = ["account", "debit", "credit", "party_type", "party", "project", "cost_center", "remarks"]


@frappe.whitelist()
def get_expense_claim_gl_preview(name: str) -> dict:
	doc = frappe.get_doc("Expense Claim", name)
	doc.check_permission("submit")
	if doc.docstatus != 0:
		frappe.throw(_("GL Preview is for draft claims: open the General Ledger of a submitted one."))
	# The same check as HRMS's before_submit, with its message, before posting.
	if not doc.payable_account and not doc.is_paid:
		frappe.throw(_("Set the Payable Account on the claim (Accounting tab)."))

	warnings = []
	if doc.approval_status != "Approved":
		warnings.append(_("Submit needs Approval Status Approved. These lines assume it will be."))

	try:
		doc.docstatus = 1
		doc.make_gl_entries()
		lines = frappe.get_all(
			"GL Entry",
			filters={"voucher_type": doc.doctype, "voucher_no": doc.name, "is_cancelled": 0},
			fields=FIELDS,
			order_by="creation asc",
		)
	finally:
		frappe.db.rollback()

	return {"lines": lines, "warnings": warnings}
