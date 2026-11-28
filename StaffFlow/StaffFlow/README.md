# StaffFlow

StaffFlow is an employee workspace built with React, TypeScript, FastAPI and SQLite. A manager can publish handovers, assign tasks and read team feedback. Employees see their assigned work and their own feedback. A separate payroll permission gives access to the deduction checker.

## Start the app

Install Python 3.12. Extract the ZIP and open a terminal in the StaffFlow folder containing run.py. These commands run the included React build, so Node is optional.

```sh
python -m pip install -r requirements.txt
python run.py
```

On Windows, use `py -3.12` in place of `python` if needed. Open **http://127.0.0.1:8000** on the same computer. The launcher binds to the local computer and creates fictional demo accounts. The demo buttons sign in through the same API as the email and password form.

| Account | What to try |
| --- | --- |
| Alex Morgan, manager | Post a team update and assign a task to Maya. |
| Maya Lewis, employee | Complete the task and send Alex a handover note. |
| Sam Cole, payroll | Compare the sample files, then rerun the corrected payroll. |

For manual sign-in, the demo addresses are `alex@staffflow.example`, `maya@staffflow.example` and `sam@staffflow.example`. All three use the local demo password `StaffFlow-Demo-2026`. Changes persist between restarts in `.data/demo.sqlite3`. For a second, fresh demo, run `python run.py --database .data/second-demo.sqlite3`.

## Payroll example

Alice should have a £40 deduction and Ben should have £20. The sample payroll export swaps their amounts. Both files total £60. Comparing by employee ID and pay month flags both deductions. Choosing **Try corrected payroll** shows zero rows to review. The files in `examples/` work with the upload form too.

Accept one monthly total per employee per file, for one employer at a time. CSV columns are `employee_id`, `pay_period` (YYYY-MM) and `deduction_pence`. The server uses integer pence and preserves leading zeroes in employee IDs. Missing entries, duplicate rows and invalid input each produce a distinct result. This feature reconciles exports and makes no payments.

## Tests

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

To run the desktop and mobile browser scenario locally, install its dependencies and run the script.

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python scripts/browser_smoke.py
```

The browser test starts a temporary database. It signs in as all three users, submits forms, uploads files and verifies what each role sees. GitHub Actions is configured to rebuild the frontend and run the tests on pushes and pull requests.

## Edit the project

| Path | Purpose |
| --- | --- |
| frontend/src/ | React and TypeScript views, forms and styles |
| staffflow/app.py | Login, sessions, team permissions and API routes |
| staffflow/db.py | SQLite tables and fictional demo data |
| staffflow/payroll.py | Payroll matching and validation |
| tests/ | Payroll and API regression tests |
| scripts/browser_smoke.py | Automated browser walkthrough |
| AI_NOTES.md | Build history and AI contribution |

To rebuild the frontend after editing, use Node 22 or newer.

```sh
cd frontend
npm ci
npm run build
```

Restart the app for Python changes. The SQLite file, virtual environment, dependencies and test data are excluded from version control. The demo launcher is intended for a personal computer and fictional data. A shared deployment needs a separately configured identity and account provisioning flow.
