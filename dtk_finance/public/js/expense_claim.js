// Copyright (c) 2026 Abdulrahman Aloqayli
// SPDX-License-Identifier: MIT

// Shows each row's VAT and Amount + VAT while typing. The server works them out again on
// save (dtk_finance.overrides.expense_claim), and that is what counts.

function dtk_row_vat(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const base = frm.doc.approval_status === "Rejected" ? 0 : flt(row.sanctioned_amount);
	const vat = flt((base * flt(row.custom_vat_rate)) / 100, 2);
	frappe.model.set_value(cdt, cdn, "custom_vat_amount", vat);
	frappe.model.set_value(cdt, cdn, "custom_amount_with_vat", flt(base + vat, 2));
}

frappe.ui.form.on("Expense Claim Detail", {
	// HRMS copies amount to sanctioned_amount, which fires this.
	sanctioned_amount: dtk_row_vat,
	custom_vat_rate: dtk_row_vat,
});
