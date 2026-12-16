# DTK Finance

DTK Finance is a Frappe app for ERPNext / Frappe HR expense claims. Each row of an Expense Claim is
one invoice with its own VAT. Each invoice gets its own lines in the General Ledger, and its
description becomes their remark.

```
Expense row (invoice) --> expense line  (type's account, or CWIP for a project)  remark: description
                      --> VAT line      (company's Input VAT Account)              remark: description
```

Runs on Frappe, ERPNext and HRMS v15 and v16. See [Supported versions](#supported-versions).

## Contents

- [What it does](#what-it-does)
- [Supported versions](#supported-versions)
- [Install](#install)
- [Staging](#staging)
- [Set up](#set-up)
- [Expense claims](#expense-claims)
- [GL Preview](#gl-preview)
- [Update](#update)
- [Migrate](#migrate)
- [Uninstall](#uninstall)
- [Limits](#limits)
- [Troubleshooting](#troubleshooting)
- [Security](#security)
- [Development](#development)

## What it does

- Every expense row carries a **VAT Rate** (15 by default), a **VAT Amount** and an **Amount + VAT**,
  plus an **Invoice** attachment and the **Supplier VAT No**.
- On every save the claim's Taxes and Charges table is rebuilt from the rows: one VAT line per
  invoice, on the company's **Input VAT Account**, with the invoice's description. This applies
  however the claim arrives: the desk, the Frappe HR mobile app, the REST API or a Data Import.
- Standard HRMS posts one GL line per expense account and one per tax account, and every line
  carries the claim's single remark. With this app each invoice gets its own expense line and VAT
  line, each with the invoice's description as remark.
- A row with a **project** posts to the company's **Capital Work in Progress** account, not to its
  expense type's account. Its VAT still goes to Input VAT.
- **GL Preview** on a draft claim shows the lines that Submit would post, before you submit.

## Supported versions

| Frappe line | Supported from | What CI runs the full test suite on, for every change |
|---|---|---|
| v15 | Frappe and ERPNext 15.93, HRMS 15.54.1 | 15.93.0 / HRMS 15.54.1 (pinned, as on NSS), and the latest `version-15` |
| v16 | the v16 releases | the latest `version-16` |

Each line runs on the Python and Node its Frappe asks for: 3.11 and 20 on v15, 3.14 and 24 on v16.
Older v15 releases are not tested. `pyproject.toml` states the supported range for Frappe, ERPNext
and HRMS: `bench get-app` warns on a bench outside it.

The tests check the server side: VAT, accounts, GL lines and GL Preview. On v16 two things are not
checked yet:

- **The form in the browser:** the VAT columns, the live figures and the GL Preview button. They
  were checked on v15.
- **Multi-currency expense claims**, new in HRMS v16 and off by default (HR Settings → Enable
  Multi-Currency Expense Claims). The VAT lines go through the same HRMS step that converts standard
  tax lines to the company currency, but a claim in another currency has not been tried.

On v16 the desk lives under `/desk/…`, and `/app/…` redirects there.

## Install

On a bench:

```bash
cd ~/frappe-bench
bench get-app https://github.com/t1nk333r/dtk_finance
bench --site <your-site> install-app dtk_finance
bench restart
```

After a first install, a graceful `HUP` reload is not enough: Gunicorn runs with `--preload` and
picks up a new app only on a full restart. The app is active only on sites where you ran
`install-app`.

On frappe_docker, add `{"url": "https://github.com/t1nk333r/dtk_finance", "branch": "main"}` to
`apps.json` and rebuild your image. Or layer the app onto the image you use now:

```bash
git clone https://github.com/t1nk333r/dtk_finance && cd dtk_finance
docker build -f deploy/Containerfile --build-arg BASE_IMAGE=my-erpnext:v15 -t my-erpnext:v15-dtk .
```

Set the new image on every service, then add the app to the bench's app list (it lives on the
`sites` volume, which keeps its old copy) and install it:

```bash
docker compose up -d
docker compose exec backend sh -c "sed -i -e '\$a\\' sites/apps.txt; grep -qx dtk_finance sites/apps.txt || echo dtk_finance >> sites/apps.txt"
docker compose exec backend bench --site <your-site> install-app dtk_finance
docker compose restart backend queue-short queue-long scheduler
```

The `sed` gives `apps.txt` a final newline first. Without one, the app's name would be appended
to the last line, so the bench would not find it.

Try it on [staging](#staging) before production.

Install creates the custom fields and the Expense Claim layout. On a site that already has expense
claims, the rows that exist at install get VAT Rate 0, so old claims do not gain VAT on their next
save.

## Staging

Try the app on a staging copy before production. Run it on frappe_docker as a separate compose
project, with its own volumes and port, so it shares nothing with production.

1. **Build the image** with the app (see [Install](#install)), from the image production uses.
2. **Start a staging stack.** Copy production's `compose.yaml`. Set the new image on every service
   and pick a free port for `frontend`, e.g. `127.0.0.1:8097:8080`. Then:

   ```bash
   docker compose -p staging -f compose.yaml up -d
   ```

   The `create-site` service makes a fresh site with ERPNext and HRMS.
3. **Use production data (recommended).** It shows how the app treats the claims you already have.
   Take a backup on production, copy it in, restore it, and keep staging from sending mail or
   running jobs:

   ```bash
   bench --site <your-site> backup --with-files                         # on production
   docker cp <backup-folder> staging-backend-1:/tmp/backup
   docker compose -p staging exec backend bench --site <staging-site> restore /tmp/backup/<db>.sql.gz \
       --with-public-files /tmp/backup/<files>.tar --with-private-files /tmp/backup/<private-files>.tar \
       --db-root-password <db-root-password>
   docker compose -p staging exec backend bench --site <staging-site> set-config mute_emails 1
   docker compose -p staging exec backend bench --site <staging-site> scheduler disable
   ```

   On a fresh site with no data, run the setup wizard and create a company, an employee, and an
   Expense Claim Type with an account. Save one claim before you install the app.
4. **Install** with `install-app`, then restart (see [Install](#install)), and do the [Set up](#set-up) for each
   company.
5. **Check:**

   | Check | Expect |
   |---|---|
   | A claim from before the install, saved again | VAT Rate 0 on its rows; no VAT added |
   | A new claim with VAT, no Input VAT Account set | Refused: "Set the Input VAT Account…" |
   | A group account as Input VAT Account | Refused when the Company is saved |
   | A claim with a project row, an HTML description and a 0% row, submitted | One expense line and one VAT line per invoice, description as remark, project row on CWIP, balanced |
   | GL Preview on a draft (user who can submit) | The lines Submit would post; afterwards no new GL entries and the claim still a draft |
   | GL Preview for an employee who can only read | Refused (403) |
   | Cancel the submitted claim | Every account nets to 0 |
   | In the browser (Ctrl + Shift + R) | VAT columns update while typing; Taxes & Charges hidden; GL Preview button at the top right |
   | Optional: `uninstall-app dtk_finance` | Fields and layout gone, claims and GL kept, new claims post the HRMS way |

6. **Remove staging** when done. This deletes its volumes and the staging data:

   ```bash
   docker compose -p staging -f compose.yaml down -v
   ```

## Set up

For each company that has expense claims:

1. **Company → HR & Payroll → Input VAT Account.** Pick the company's input VAT ledger account
   (for example *VAT Input 15%*, Account Type *Tax*). The list shows only that company's ledger
   accounts. Until it is set, a claim with VAT cannot be saved for that company.
2. **Company → Accounts → Capital Work in Progress Account** (a standard ERPNext field). Until it
   is set, a claim with a project on a row cannot be saved for that company.

Then check:

- **Expense Claim Types:** each type needs its expense account for the company, as in standard
  HRMS.
- **Expense approver:** with **HR Settings → Expense Approver Mandatory In Expense Claim** ticked,
  newer HRMS releases (the latest v15, and v16) refuse to save a claim without an approver. HRMS
  15.54 applies that setting only in the Frappe HR mobile app. The box is ticked by default on v15
  and unticked on v16. If it is ticked, set *Expense Approver* on each Employee, or on the claim,
  before updating HRMS.
- **VAT Rate options:** 15, 5 and 0. A migrate resets them, so to offer other rates change
  `CUSTOM_FIELDS` in `dtk_finance/setup.py`.
- **Currency precision:** optional. The app rounds VAT to the site's currency precision. With the
  default of 2 decimals and Banker's Rounding, 95.50 at 15% gives 14.32. With **System Settings →
  Currency Precision** set to 4, it gives 14.325, in the claim and in the GL. That setting changes
  every amount on the site, and an employee cannot be paid fractions of a halala or cent.

## Expense claims

The Expenses grid shows:

| Date | Type | Description | Amount | VAT Amount | Amount + VAT |
|---|---|---|---|---|---|

- **Amount** is before VAT. The VAT is paid on top. **VAT Amount** is VAT Rate % of the sanctioned
  amount, and 0 if the claim is Rejected. **Amount + VAT** is what the row pays.
- **Sanctioned Amount** is off the grid but still in the row's edit form. HRMS copies Amount into it.
  If an approver lowers it, VAT follows the lower figure.
- To set **VAT Rate** to 0 for an invoice without VAT, open the row's edit form.
- The **Taxes & Charges** section is hidden. The app fills it on save, and any line typed in by hand
  is replaced. *Total Taxes and Charges* still shows under Totals, and GL Preview shows each VAT line.

**Project rows post to CWIP.** A row with a project, on the row itself or on the claim (also when
the claim has only a Task), posts to the company's Capital Work in Progress Account in place of
its type's account. Take the project off and the row goes back to the type's account on save. The
row's *Default Account* updates when the claim is saved.

**One GL line per invoice.** A submitted claim with two invoices posts:

| Account | Debit | Credit | Remarks |
|---|---|---|---|
| Travel Expenses | 180.00 | | Train Riyadh - Qassim |
| Entertainment Expenses | 45.00 | | Breakfast |
| VAT Input 15% | 27.00 | | Train Riyadh - Qassim |
| VAT Input 15% | 6.75 | | Breakfast |
| Creditors (employee) | | 258.75 | the claim's remark |

The employee line, advance lines and payment lines are as HRMS makes them. Claims submitted before
the app was installed keep their merged lines, and cancelling works for claims from before and after.

## GL Preview

A saved draft claim has a **GL Preview** button at the top right of the form. It is shown to users
who can submit expense claims. It lists the GL lines that Submit would post: account, debit,
credit, party, project, cost center and remarks, with totals and a *Balanced* / *Not balanced*
mark. If the claim is not approved yet, a note says that Submit needs Approval Status *Approved*.

Save changes first: the preview shows the saved claim. A submitted claim has its own *View →
Accounting Ledger*.

## Update

Back up first:

```bash
bench --site <your-site> backup --with-files
```

Then pull, migrate and restart:

```bash
cd ~/frappe-bench/apps/dtk_finance && git pull && cd ../..
bench --site <your-site> migrate          # repeat for each site with dtk_finance
bench restart
```

On frappe_docker, rebuild the image, set it on every service, `docker compose up -d`, then the
migrate with `docker compose exec backend` and a restart of backend, queue-short, queue-long and
scheduler.

## Migrate

Run `bench --site <your-site> migrate` after every update, then `bench restart`. A migrate brings
the custom fields up to date. It adds a missing layout setting (grid columns, the hidden Taxes &
Charges section), but leaves one you have changed in Customize Form.

If a column or button is missing after an update, run the migrate and restart, then press
Ctrl + Shift + R once in the browser to drop cached forms.

## Uninstall

```bash
bench --site <your-site> backup --with-files
bench --site <your-site> uninstall-app dtk_finance
bench remove-app dtk_finance        # once no site uses it
bench restart
```

`uninstall-app` deletes the app's custom fields and layout settings: Input VAT Account on Company,
the VAT fields on expense rows, the grid columns and the hidden Taxes & Charges section. Frappe
does not drop their database columns, so the values stay in the database but are no longer shown.
Submitted claims and their GL entries stay as posted. New claims post the standard HRMS way.

Uninstalling leaves **System Settings → Currency Precision** as it is. It is a site setting, not
part of the app. If you set it to 4 for VAT rounding (see [Set up](#set-up)), set it back to blank
to return to the currency's own precision, usually 2 decimals. That changes every amount on the
site, not just expense claims.

## Limits

- **After submit:** HRMS lets the project of a submitted claim be changed and reposts its GL
  without re-running the app's checks. The app refuses a change that would move a row between CWIP
  and its type's account. Cancel and amend the claim instead.
- **Budgets:** ERPNext checks budgets only for Expense accounts, so rows posted to CWIP (an Asset
  account) skip budget checks.
- **Clearing CWIP:** if CWIP accounting is enabled on any Asset Category, ERPNext blocks Journal
  Entries that touch CWIP accounts. Move CWIP balances to the asset with Asset Capitalization.
- **Live figures:** the form recalculates VAT and totals while you type. The figures saved on the
  server are the ones that count.

## Troubleshooting

| Symptom | Check |
|---|---|
| "Set the Input VAT Account on Company X" | [Set up](#set-up), step 1 |
| "Set the Capital Work in Progress Account on Company X" | [Set up](#set-up), step 2 |
| "Set the default account for the Expense Claim Type" | The type has no account for this company: Expense Claim Type → Accounts |
| VAT columns or GL Preview missing | Run the migrate and `bench restart`, then Ctrl + Shift + R |
| GL lines still merged per account | The claim was submitted before the app was installed, or the app is not installed on this site (`bench --site <your-site> list-apps`) |
| Row still on the type's account after adding a project | Save the claim: the account is set on save |
| "adding or removing a project after submit…" | Cancel and amend the claim, then change the project |

## Security

- GL Preview runs the same posting as Submit, inside the request, then rolls everything back, as
  ERPNext's own Accounting Ledger preview on invoices does. Nothing is kept: no GL or payment
  ledger entries, and no outstanding amounts or other side effects.
- GL Preview needs submit permission on Expense Claim, not just read. Posting runs ERPNext's checks
  as the user, and a budget warning shows the cost center's spending, which employees who can only
  read their own claims should not see.
- The Input VAT Account must be a ledger account of the same company. The app checks this when
  the Company is saved.

## Development

```bash
python -m unittest dtk_finance.tests.test_text      # text helpers, no Frappe needed
```

The Expense Claim tests need a bench with ERPNext and HRMS. Run them on a test site, never on
production: they create *_Test DTK Company* with its accounts, expense claim types and an employee.

```bash
bench --site <test-site> set-config allow_tests true
bench --site <test-site> run-tests --app dtk_finance
```

They cover VAT per row and its rounding, Rejected claims, the Input VAT Account and CWIP checks,
CWIP for project rows, one GL line per invoice with its description, cancel, a project change
after submit, GL Preview against the real submit, and setup keeping Customize Form changes.

GitHub Actions runs them on every push and pull request (`bench-tests`), on a new bench for each
line in [Supported versions](#supported-versions). It also runs them weekly, to catch a change on
the `version-15` or `version-16` branches before a client updates. Before a release, also try an
advance against a claim, and the form in a browser, on a test site.

## License

MIT. Copyright (c) 2026 Abdulrahman Aloqayli. See [license.txt](license.txt).
