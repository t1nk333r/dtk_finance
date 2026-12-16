# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

app_name = "dtk_finance"
app_title = "DTK Finance"
app_publisher = "Abdulrahman Aloqayli"
app_description = "Finance customizations for ERPNext / HRMS"
app_email = "35288751+t1nk333r@users.noreply.github.com"
app_license = "mit"

# org/app, as HRMS writes it: a bare name makes install-app look the org up on the GitHub API,
# which can fail on a rate limit.
required_apps = ["frappe/hrms"]

# Expense Claim: VAT per invoice row, and one GL line per invoice row and per VAT line, each with
# the row's description as its remark (dtk_finance.overrides.expense_claim).
override_doctype_class = {
	"Expense Claim": "dtk_finance.overrides.expense_claim.ExpenseClaim",
}

doctype_js = {
	"Expense Claim": "public/js/expense_claim.js",
	"Company": "public/js/company.js",
}

doc_events = {
	"Company": {"validate": "dtk_finance.company.validate"},
}

# Custom fields (Input VAT Account on Company; VAT Rate, VAT Amount, Amount + VAT, Invoice and
# Supplier VAT No on the expense row), the Expenses grid columns, and the Taxes & Charges section
# hidden (dtk_finance.setup).
after_install = "dtk_finance.setup.setup"
after_migrate = "dtk_finance.setup.setup"

# bench run-tests --app dtk_finance on a new site
before_tests = "dtk_finance.tests.before_tests"
