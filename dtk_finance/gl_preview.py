# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""GL Preview on a draft Expense Claim: the GL lines its submit would post.

As ERPNext's Accounting Ledger preview on invoices: post the claim's GL entries, read them back,
then roll the whole request back, so nothing is kept. That way the preview is exactly what
submit posts (merging, rounding, dimensions), with the remark and project of each line.
"""

import frappe
from frappe import _

FIELDS = ["account", "debit", "credit", "party_type", "party", "project", "cost_center", "remarks"]


@frappe.whitelist()
def get_expense_claim_gl_preview(name: str) -> list[dict]:
	doc = frappe.get_doc("Expense Claim", name)
	doc.check_permission("read")
	if doc.docstatus != 0:
		frappe.throw(_("GL Preview is for draft claims: open the General Ledger of a submitted one."))

	try:
		doc.docstatus = 1
		doc.make_gl_entries()
		return frappe.get_all(
			"GL Entry",
			filters={"voucher_type": doc.doctype, "voucher_no": doc.name, "is_cancelled": 0},
			fields=FIELDS,
			order_by="creation asc",
		)
	finally:
		frappe.db.rollback()
