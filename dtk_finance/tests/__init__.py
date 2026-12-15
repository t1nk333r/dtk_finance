# Copyright (c) 2026 Abdulrahman Aloqayli
# SPDX-License-Identifier: MIT

# No Frappe import up here: the plain-Python unit tests (app-tests.yml) load this package too.


def before_tests():
	"""bench run-tests --app dtk_finance on a new site: ERPNext set up as HRMS's own tests have it.
	Frappe 15 runs only the tested app's before_tests hooks, so HRMS's would not run."""
	from hrms.tests.test_utils import before_tests as hrms_before_tests

	hrms_before_tests()
