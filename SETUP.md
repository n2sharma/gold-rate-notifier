# Setup guide

About 30 minutes. You only do this once. No coding needed.

You will set up:

1. A Gmail account that sends the alerts
2. A Google Sheet with your family's emails, and a "robot" Google account that can read it
3. Secrets in GitHub (passwords stored safely)
4. The dashboard web page
5. A test run

You don't need a key for the price source: it is free and needs no sign-up.

---

## Step 1. Gmail for sending alerts

We recommend a **new Gmail account just for alerts** (for example
`ourfamily.goldalerts@gmail.com`), so your personal password is never used.

1. Create the Gmail account (or use an existing one) and sign in.
2. Turn on 2-Step Verification: go to <https://myaccount.google.com/security>,
   click **2-Step Verification** and follow the steps. (App passwords only work
   with this turned on.)
3. Go to <https://myaccount.google.com/apppasswords>.
4. Type a name such as `Gold alerts` and click **Create**.
5. Google shows a 16-letter password like `abcd efgh ijkl mnop`.
   **Copy it into a note now**, you can't see it again. This is the *app password*.

Keep: the Gmail address and the app password.

---

## Step 2. Google Sheet and a reader account

### 2a. Make the sheet

1. Go to <https://sheets.google.com> and create a blank sheet. Name it `Gold alert family list`.
2. In row 1 type these headings, one per column:

   | A | B | C | D |
   |---|---|---|---|
   | Name | Email | Gold alert price (per gram) | Silver alert price (per gram) |

3. From row 2 down, add one person per row. Only Email is required. The two
   price columns are optional personal targets in rupees per gram (like `10500` for gold or `120` for silver).
4. Copy the sheet's address from the browser. It looks like
   `https://docs.google.com/spreadsheets/d/1AbC...xyz/edit`. Keep it.

### 2b. Make a reader ("service account") that can open the sheet

This is a robot Google account the script uses to read the sheet.

1. Go to <https://console.cloud.google.com/> and sign in (any Google account).
   Accept the terms if asked.
2. At the top, click the project picker, then **New project**. Name it
   `gold-alerts` and click **Create**. Make sure it is selected at the top.
3. Turn on the Sheets API: open
   <https://console.cloud.google.com/apis/library/sheets.googleapis.com> and click **Enable**.
4. Open <https://console.cloud.google.com/iam-admin/serviceaccounts> and click
   **+ Create service account**. Name it `sheet-reader`, click **Create and continue**,
   then **Done** (skip the optional steps).
5. Click the new service account in the list. Copy its **email** (looks like
   `sheet-reader@gold-alerts-12345.iam.gserviceaccount.com`).
6. Open the **Keys** tab, click **Add key**, then **Create new key**, pick **JSON**,
   click **Create**. A `.json` file downloads. Keep it private: it is a password.
7. Back in your Google Sheet, click **Share**, paste the service account email
   from step 5, set it to **Viewer**, untick "Notify people", and click **Share**.

Keep: the downloaded `.json` file and the sheet address.

---

## Step 3. Add the secrets to GitHub

1. Open your repository on GitHub, then **Settings** (top bar) →
   **Secrets and variables** (left side) → **Actions**.
2. For each row below, click **New repository secret**, type the name exactly,
   paste the value, and click **Add secret**.

| Name | Value |
|---|---|
| `GMAIL_ADDRESS` | the alerts Gmail address from step 1 |
| `GMAIL_APP_PASSWORD` | the 16-letter app password from step 1 (spaces are fine) |
| `GOOGLE_SHEET_ID` | the full sheet address from step 2a |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | open the `.json` file from step 2b in Notepad / TextEdit, select all, copy, paste the whole thing |

Optional:

| Name | Value |
|---|---|
| `EXTRA_RECIPIENTS` | extra emails that always get alerts, separated by commas (handy for testing before the sheet is ready) |
| `METALS_API_KEY` | only if you switch the price source to `metals-dev` |

After this you can delete the downloaded `.json` file from your computer.

---

## Step 4. Turn on the dashboard

1. In the repository, go to **Settings** → **Pages** (left side).
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Set **Branch** to `main` and the folder to `/docs`, then click **Save**.
4. After a minute or two, the page shows your dashboard address, which will be
   <https://n2sharma.github.io/gold-rate-notifier/>.
5. Optional: put that address in `config.yaml` as `dashboard_url` so every
   alert email links to it.

The dashboard is empty until the first check has run.

---

## Step 5. Test it

1. Open the **Actions** tab. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
2. Click **Check gold & silver prices** on the left, then **Run workflow** (right side).
3. Choose **Check now (test, no emails)** and click the green **Run workflow** button.
4. After about a minute, click the run. The summary shows today's prices and how
   many people are on the list. If it shows a red ✗, click the failed step to see
   the error (usually a mistyped secret).
5. Now run it again with **Send a test email to everyone**. Everyone in the sheet
   should get a "setup works" email within a minute. Check the spam folder the
   first time, and mark it "Not spam".

That's it. From now on prices are checked automatically 4 times a day, and
emails go out only when a price drops.

---

## Common fixes

| Problem | Fix |
|---|---|
| "Could not log in to Gmail" | 2-Step Verification must be on, and `GMAIL_APP_PASSWORD` must be the app password, not the normal Gmail password. |
| "People on the alert list: 0" | Check the sheet is shared with the service account email, the `Email` heading is in row 1, and `GOOGLE_SHEET_ID` is set. |
| "PERMISSION_DENIED" / "API has not been used" | Enable the Google Sheets API (step 2b.3) in the same project as the service account. |
| Price check fails to save ("Permission denied" on push) | Settings → Actions → General → Workflow permissions → choose **Read and write permissions** → Save. |
| No checks are running | Actions tab → Check gold & silver prices → make sure the workflow is enabled. |
