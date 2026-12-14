# DTK Finance

Finance customizations for ERPNext / Frappe HR (v15).

## Expense Claim: VAT per invoice

One expense row is one invoice. The Expenses grid shows:

| Date | Type | Description | Amount | VAT Amount | Amount + VAT |
|---|---|---|---|---|---|

- **Amount** is before VAT. **VAT Amount** is VAT Rate % of it (VAT Rate defaults to 15; set 0
  for an invoice without VAT, in the row's edit form). **Amount + VAT** is what the row pays.
- Each row also has **Invoice** (attachment) and **Supplier VAT No** in its edit form.
- Sanctioned Amount is off the grid but still in the row's edit form; HRMS fills it from Amount.
  VAT is worked out on the sanctioned amount (0 if the claim is Rejected).
- On every save the Taxes and Charges table is rebuilt: one line per row with VAT, on the
  company's **Input VAT Account**, with the row's description. Lines added by hand are replaced.

### GL: one line per invoice

Standard HRMS posts one GL line per expense account and per tax account, all with the claim's
single remark. With this app each expense row and each VAT line gets its own GL line, with the
row's description as its remark:

| Account | Debit | Credit | Remarks |
|---|---|---|---|
| Travel Expenses | 180.00 | | Train Riyadh - Qassim |
| Entertainment Expenses | 45.00 | | Breakfast |
| VAT Input 15% | 27.00 | | Train Riyadh - Qassim |
| VAT Input 15% | 6.75 | | Breakfast |
| Creditors (employee) | | 258.75 | the claim's remark |

The payable line and advance lines are as HRMS makes them. Claims submitted before install keep
their merged lines; cancelling works for claims from before and after.

## Install

```sh
bench get-app <path or git URL of this repo>
bench --site <site> install-app dtk_finance
bench restart
```

On frappe_docker the app has to be in the image (or copied into every Python container and
`pip install -e`'d), then `bench --site <site> install-app dtk_finance` and a restart of
backend, queue-short, queue-long and scheduler.

Install creates the custom fields and the grid layout (`dtk_finance.setup`, run again on every
migrate). Then, for each company: **Company → Input VAT Account**, pick its input VAT ledger
account. Until that is set, a claim with VAT on it cannot be saved for that company.

If the site had the earlier Server Script "Expense Claim - Per-row VAT" and Client Script
"Expense Claim - Row VAT preview", delete them: this app does their job.

## License

MIT
