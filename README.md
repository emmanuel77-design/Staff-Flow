# Staff-Flow
StaffFlow is an employee workspace for shift handovers, tasks and feedback. It also includes a payroll checker for staff with payroll access.
# StaffFlow



StaffFlow is an employee workspace for shift handovers, tasks and feedback. It also includes a payroll checker for staff with payroll access.

## How it works

Alex, the demo manager, posts a handover and assigns Maya a task. When Maya signs in, she sees the team update and the task on her dashboard. She marks the task complete and sends Alex a note. When Alex reopens his dashboard, he can see the completed task and read her feedback.

Sam, the payroll coordinator, can compare two CSV files before payday. One contains the expected deductions and the other contains the amounts recorded in payroll. StaffFlow matches each employee ID and pay month, then shows which deductions need a closer look. Payroll access is granted separately from the manager role.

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

## How this version was built

This version brings the payroll checker into Emmanuel’s employee workspace. Its matching rules run on the same Python server as the team dashboard. The [build log](AI_NOTES.md) records how the rebuild was implemented and tested.

The dashboard uses React and TypeScript. When Maya marks a task complete, the dashboard sends its ID to a Python server built with FastAPI. The server checks her sign-in and whether she can change that task, then saves its status in SQLite. The manager sees that saved status the next time the dashboard loads.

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
**Created by Emmanuel Nwaeke**
