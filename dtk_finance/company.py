# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

import frappe
from frappe import _


def validate(doc, method=None):
	"""Company: the Input VAT Account must be a ledger (not group) account of this company."""
	if not doc.get("custom_input_vat_account"):
		return
	account = frappe.db.get_value(
		"Account", doc.custom_input_vat_account, ["company", "is_group"], as_dict=True
	)
	if not account or account.company != doc.name or account.is_group:
		frappe.throw(
			_("Input VAT Account {0} must be a ledger account of company {1}.").format(
				frappe.bold(doc.custom_input_vat_account), frappe.bold(doc.name)
			)
		)
