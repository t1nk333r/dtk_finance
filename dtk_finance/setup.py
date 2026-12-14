# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

"""Custom fields and grid layout for the Expense Claim VAT. Run on install and every migrate;
safe to run again.

Fields are created, or brought up to date, every time. A layout setting (Property Setter) is made
only when there is none yet for that field and property, so a change made later in Customize
Form stays.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

MODULE = "DTK Finance"
CURRENCY = "Company:company:default_currency"

CUSTOM_FIELDS = {
	"Company": [
		{
			"fieldname": "custom_input_vat_account",
			"label": "Input VAT Account",
			"fieldtype": "Link",
			"options": "Account",
			"insert_after": "default_expense_claim_payable_account",
			"description": "Expense Claims post the VAT of their invoices to this account.",
		},
	],
	"Expense Claim Detail": [
		{"fieldname": "custom_invoice", "label": "Invoice", "fieldtype": "Attach", "insert_after": "description"},
		{
			"fieldname": "custom_supplier_vat_no",
			"label": "Supplier VAT No",
			"fieldtype": "Data",
			"insert_after": "custom_invoice",
		},
		{
			"fieldname": "custom_vat_rate",
			"label": "VAT Rate",
			"fieldtype": "Select",
			"options": "15\n5\n0",
			"default": "15",
			"insert_after": "sanctioned_amount",
		},
		{
			"fieldname": "custom_vat_amount",
			"label": "VAT Amount",
			"fieldtype": "Currency",
			"options": CURRENCY,
			"read_only": 1,
			"in_list_view": 1,
			"columns": 2,
			"insert_after": "custom_vat_rate",
		},
		{
			"fieldname": "custom_amount_with_vat",
			"label": "Amount + VAT",
			"fieldtype": "Currency",
			"options": CURRENCY,
			"read_only": 1,
			"in_list_view": 1,
			"columns": 2,
			"insert_after": "custom_vat_amount",
		},
	],
}

# (doctype, fieldname, property, value, property type)
PROPERTIES = [
	# Expenses grid, 10 units: Date 1 | Type 1 | Description 2 | Amount 2 | VAT 2 | Amount + VAT 2
	("Expense Claim Detail", "expense_date", "columns", 1, "Int"),
	("Expense Claim Detail", "expense_type", "columns", 1, "Int"),
	("Expense Claim Detail", "description", "columns", 2, "Int"),
	("Expense Claim Detail", "amount", "columns", 2, "Int"),
	("Expense Claim Detail", "sanctioned_amount", "in_list_view", 0, "Check"),
	# Taxes & Charges section: filled by the app on save, so hidden (not removed). Its total
	# still shows under Totals, and the GL Preview shows the VAT lines.
	("Expense Claim", "taxes_and_charges_sb", "hidden", 1, "Check"),
	# Taxes grid, 10 units, for anyone who shows the section again: Account 2 | Rate 1 | Amount 2 | Total 2 | Description 3
	("Expense Taxes and Charges", "account_head", "columns", 2, "Int"),
	("Expense Taxes and Charges", "rate", "columns", 1, "Int"),
	("Expense Taxes and Charges", "tax_amount", "columns", 2, "Int"),
	("Expense Taxes and Charges", "total", "columns", 2, "Int"),
	("Expense Taxes and Charges", "description", "in_list_view", 1, "Check"),
	("Expense Taxes and Charges", "description", "columns", 3, "Int"),
]


def setup():
	# VAT Rate defaults to 15. Rows of claims made before the app would get that default too, and
	# so gain VAT on their next save: give them 0 instead, once, when the column is first made.
	new_vat_rate_column = not frappe.db.has_column("Expense Claim Detail", "custom_vat_rate")

	for fields in CUSTOM_FIELDS.values():
		for field in fields:
			field["module"] = MODULE
			field["is_system_generated"] = 1
	create_custom_fields(CUSTOM_FIELDS, update=True)

	if new_vat_rate_column:
		frappe.db.sql("update `tabExpense Claim Detail` set custom_vat_rate = '0'")

	for doctype, fieldname, prop, value, prop_type in PROPERTIES:
		if frappe.db.exists(
			"Property Setter", {"doc_type": doctype, "field_name": fieldname, "property": prop}
		):
			continue
		ps = make_property_setter(doctype, fieldname, prop, value, prop_type, validate_fields_for_doctype=False)
		ps.db_set("module", MODULE)

	for doctype in ("Company", "Expense Claim", "Expense Claim Detail", "Expense Taxes and Charges"):
		frappe.clear_cache(doctype=doctype)
