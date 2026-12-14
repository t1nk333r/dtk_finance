# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

app_name = "dtk_finance"
app_title = "DTK Finance"
app_publisher = "Abdulrahman Aloqayli"
app_description = "Finance customizations for ERPNext / HRMS"
app_email = "35288751+t1nk333r@users.noreply.github.com"
app_license = "mit"

required_apps = ["hrms"]

# Expense Claim: one GL line per invoice row and per VAT line, each with the row's description
# as its remark (dtk_finance.overrides.expense_claim).
override_doctype_class = {
	"Expense Claim": "dtk_finance.overrides.expense_claim.ExpenseClaim",
}
