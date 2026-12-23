# Using Student Expense Manager

Follow the [root setup instructions](../README.md) first. The paths below start in this directory.

## Daily workflow

1. Choose **Add expense** or press **N**. Enter a title, amount, category, date and payment method. A note is optional. **Split a bill** fills in your share for review before saving.
2. Compare spending recorded for the current calendar month with the entire previous month. The summary uses the server date and includes future entries within the month. It always covers the full ledger.
3. Open **Expenses** to search titles and notes or filter by category, payment method and dates. **Last month** selects the previous calendar month. Quick filters use the browser calendar. The displayed subtotal and downloads follow visible rows.
4. See category totals on the dashboard and payment breakdowns and trends in **Analytics**. **Goals & bills** stores plans in this browser. Recurring items require manual logging. Budget settings, templates and goals do not travel with expense exports.

**Load sample data** inserts five real rows each time you confirm. Use a disposable database for demonstrations.

## Import and export

Import a UTF-8 CSV with a header. For example

```csv
Date,Title,Category,Amount,Note,Payment_method
2026-01-15,Lunch,Food,120.50,Canteen,Cash
2026-01-16,Bus pass,Transport,300,,UPI
```

Use UPI, Cash, Card or NetBanking. Missing payment methods default to UPI. Blank dates default to today. Invalid rows are skipped. Reimporting creates duplicates. Pin status is excluded. Treat downloaded values as text when opening untrusted data in spreadsheets.

## Configuration

Run `python src/run.py` for local development. The server listens on loopback. Set `PORT` to change port 5000, `FLASK_DEBUG=1` for local debugging only, and `SECRET_KEY` to replace the demo session key. Set `DATABASE_URL` to a SQLite URL such as `sqlite:////tmp/demo.db` or a PostgreSQL connection URL. Startup initializes the schema and adds missing payment and pin columns.

## HTTP API

| Method | Path | Result |
| --- | --- | --- |
| GET | /health | Database connectivity, 200 or 503 |
| GET | /api/categories | Accepted category names |
| GET | /api/summary | Global totals, previous_month, this_month and trends |
| GET | /api/expenses | Pinned first, then newest date and ID |
| POST | /api/expenses | Created expense with ID, 201 |
| GET, PUT, DELETE | /api/expenses/{id} | Read, replace or remove one record, 404 if missing |

List parameters are `search`, `category`, `payment_method`, `date_from`, `date_to` and `pinned=1`. Both date limits are inclusive. POST and PUT return 400 for invalid fields. Titles allow 100 characters and notes allow 200.

```sh
curl -X POST http://127.0.0.1:5000/api/expenses \
  -H 'Content-Type: application/json' \
  -d '{"title":"Lunch","category":"Food","amount":120.50,"payment_method":"Cash"}'
curl 'http://127.0.0.1:5000/api/expenses?category=Food'
```

## Docker behind a managed TLS proxy

If pip reports a certificate verification failure during the build, use a trusted CA bundle supplied by your administrator. From this directory, a Linux example is

```sh
docker build --secret id=pip_cert,src=/etc/ssl/certs/ca-certificates.crt \
  -f docker/Dockerfile -t student-expense-manager:latest .
docker compose up --no-build
```

The optional BuildKit secret is available only during dependency installation. The normal build uses the image's default trust configuration.

## CampusCoin budget coach

Open **Build my budget** and enter your full monthly funds, full housing cost and desired savings in rupees. The optional 10% suggestion uses funds after housing. You can change the target or set it to zero.

The coach subtracts savings and all recorded spending this month, then reserves any unpaid housing costs. Record housing under **Rent & Utilities** to release that reserve as you pay bills. The coach divides the balance across remaining calendar days including today, rounding down to the nearest paisa. A negative balance shows a shortfall and a zero allowance. Savings are a target, with no automatic transfers. Other upcoming bills still need to fit within the allowance.

Enter a current-month purchase to preview its effect before saving. Dashboard totals include every expense in the month, even if the ledger is filtered. Dates follow the server calendar. Refresh after midnight for the new day.

**Monthly quests** award 40 XP for keeping a budget, 20 XP for the first daily review and 40 XP for reviewing three distinct days. You can check in without spending. These rewards are virtual. The budget and check-ins are local to this browser and reset for each new month. An existing spending limit becomes the first month's funds with zero savings and housing reserved. Clearing browser data removes plans and progress.

Find sample data, print, shortcuts, accent colors and summary copying under **Tools**.

## Mira and student quests

Use the navigation to open the dashboard at `/`, the searchable ledger at `/expenses`, trends at `/analytics`, savings and recurring bills at `/goals`, or progress at `/quests`. Each page supports direct links and browser history. On phones, **Ask Mira** jumps to the coach.

Mira is a rule-based guide. Try “Can I afford ₹250?”, “Split a bill” or “Next quest”. Affordability uses the current plan and recorded spending. Replies are calculated in the browser and the conversation clears on navigation. **Listen** uses the browser’s speech service, which may process text remotely depending on your device. Voice availability varies. The 3D avatar uses WebGL 2 with locally bundled Three.js 0.180.0 (MIT license in `src/app/static/vendor`). Reduced motion keeps her still. An illustration appears without WebGL.

Alongside the original 100 XP, earn 20 XP once monthly for each of these actions.

- Create or contribute to a savings goal.
- Set up a recurring bill.
- Save a reusable expense template.
- Apply a split calculation to the expense form.
- Confirm a weekly review in Analytics.

No purchase is required. XP levels change at 40, 100 and 200 points. Checking in uses the server date. XP stays in the current browser.
