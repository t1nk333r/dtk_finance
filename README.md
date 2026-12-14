# DTK Finance

Finance customizations for ERPNext / Frappe HR (v15).

## Expense Claim: one GL line per invoice

Standard HRMS posts an Expense Claim with one GL line per expense account and one per tax
account, all carrying the claim's single remark. With this app each expense row and each row of
the Taxes and Charges table gets its own GL line, with that row's description as the remark:

| Account | Debit | Credit | Remarks |
|---|---|---|---|
| Travel Expenses | 180.00 | | Train Riyadh - Qassim |
| VAT Input 15% | 27.00 | | Train Riyadh - Qassim |
| Entertainment Expenses | 45.00 | | Breakfast |
| VAT Input 15% | 6.75 | | Breakfast |
| Creditors (employee) | | 258.75 | the claim's remark |

Amounts, the payable line and advance lines are unchanged. Only claims submitted after install
post this way; cancelling works for claims from before and after.

The per-row VAT lines themselves come from a Server Script and custom fields, kept in
`erp-console-scripts` (`expense_claim_vat_server_script.py`).

## Install

```sh
bench get-app <path or git URL of this repo>
bench --site <site> install-app dtk_finance
bench restart
```

On frappe_docker the app has to be in the image (or mounted and `pip install -e`'d into every
Python container), then `bench --site <site> install-app dtk_finance` and a restart of
backend, queue-short, queue-long and scheduler.

## License

MIT
