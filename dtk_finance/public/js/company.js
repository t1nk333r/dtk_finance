// Copyright (c) 2026 Abdulrahman Aloqayli
// SPDX-License-Identifier: MIT

frappe.ui.form.on("Company", {
	setup(frm) {
		frm.set_query("custom_input_vat_account", () => ({
			filters: { company: frm.doc.name, is_group: 0 },
		}));
	},
});
