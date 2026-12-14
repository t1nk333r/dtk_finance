# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""Expense Claim that posts one GL line per invoice, each with its own remark.

HRMS builds one GL line per expense row and one per row of the Taxes and Charges table, then
ERPNext merges lines that share an account and cost center, and every line gets the claim's
single remark. Here each of those lines is tagged with its row (voucher_detail_no, part of
ERPNext's merge key), so they stay apart, and takes the row's description as its remark. The
payable line, the advance lines and the amounts are as HRMS makes them.

Cancelling reverses whatever lines the claim posted, so claims submitted before this app was
installed cancel as before.
"""

import re

from hrms.hr.doctype.expense_claim.expense_claim import ExpenseClaim as HRMSExpenseClaim

ROW_DOCTYPES = ("Expense Claim Detail", "Expense Taxes and Charges")

BLOCK_ENDS = ("</p>", "</div>", "</li>", "<br>", "<br/>", "<br />")
ENTITIES = (("&nbsp;", " "), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'"), ("&amp;", "&"))
TAG = re.compile(r"(<!--.*?-->|<[^>]*>)")  # as frappe.utils.strip_html


def plain_text(html: str | None) -> str:
	"""The text of a Text Editor value on one line.

	Same steps as the Expense Claim VAT server script, which copies each row's description to its
	VAT line, so an expense line and its VAT line carry the same remark.
	"""
	text = html or ""
	for tag in BLOCK_ENDS:
		text = text.replace(tag, " ")
	text = TAG.sub("", text)
	for entity, char in ENTITIES:
		text = text.replace(entity, char)
	return " ".join(text.split())


class ExpenseClaim(HRMSExpenseClaim):
	def get_gl_dict(self, args, account_currency=None, item=None):
		gl = super().get_gl_dict(args, account_currency, item)
		if getattr(item, "doctype", None) in ROW_DOCTYPES:
			gl.voucher_detail_no = item.name
			gl.remarks = plain_text(item.get("description")) or item.get("expense_type") or gl.remarks
		return gl
