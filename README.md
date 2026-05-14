# Zimyo Auto Attendance 🕐

Automatically clocks you in and out on Zimyo HRMS every weekday using GitHub Actions — completely free, runs in the cloud, no PC needed.

---

## Features

- ✅ Clocks in Mon–Fri automatically (skips Sat & Sun)
- 🎲 **Random punch time** within a window so it never looks robotic
- 📅 **Skip any day** easily — leave, WFH, holidays
- 📧 **Email notification** after every punch (success or failure) via Gmail
- 🔐 Credentials stored safely as GitHub Secrets
- 📍 Punches with your Noida office location
- 🖐️ Manual trigger from GitHub Actions tab anytime

| Action     | Random window         |
|------------|-----------------------|
| Clock-in   | 11:00 AM – 11:59 AM IST |
| Clock-out  | 04:00 PM – 05:59 PM IST |

---

## Setup (one-time, ~5 minutes)

### Step 1 — Create a private GitHub repo

1. Go to [github.com/new](https://github.com/new)
2. Name it `zimyo-attendance` (or anything you like)
3. Set it to **Private** ← important
4. Click **Create repository**

### Step 2 — Push the files

```bash
cd zimyo_attendance          # this folder
git init
git add .
git commit -m "Initial setup"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/zimyo-attendance.git
git push -u origin main
```

### Step 3 — Add GitHub Secrets

In your repo go to:  
**Settings → Secrets and variables → Actions → Secrets tab → New repository secret**

Add all six secrets:

| Secret name      | Value                                      |
|------------------|--------------------------------------------|
| `ZIMYO_USERNAME` | your Zimyo login email                     |
| `ZIMYO_PASSWORD` | your Zimyo password                        |
| `ZIMYO_EMP_ID`   | your employee ID e.g. `723697`             |
| `MAIL_USERNAME`  | Gmail address used to send alerts          |
| `MAIL_PASSWORD`  | Gmail App Password (16-char, see below)    |
| `MAIL_TO`        | email address to receive notifications     |

> **How to get a Gmail App Password**
> 1. Enable 2-Step Verification → [myaccount.google.com/security](https://myaccount.google.com/security)
> 2. Generate an App Password → [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
> 3. Copy the 16-character code and use it as `MAIL_PASSWORD`
> 
> ⚠️ Do **not** use your real Gmail password — it won't work.

### Step 4 — Add SKIP_DATES variable (for leaves/WFH)

In your repo go to:  
**Settings → Secrets and variables → Actions → Variables tab → New repository variable**

| Variable name | Value (example)          |
|---------------|--------------------------|
| `SKIP_DATES`  | `2026-05-20,2026-06-01`  |

> Leave the value **empty** for now. Edit it whenever you have a leave or WFH day.

### Step 5 — Enable Actions

Go to the **Actions** tab of your repo and click **"I understand my workflows, go ahead and enable them"** if prompted.

---

## How to skip a day (leave / WFH / holiday)

1. Go to your repo → **Settings → Secrets and variables → Actions → Variables tab**
2. Edit the `SKIP_DATES` variable
3. Add the date in `YYYY-MM-DD` format, comma-separated for multiple dates

```
2026-05-20,2026-06-01,2026-08-15
```

The script will detect today's date in the list, log a skip message, and exit without punching or sending an email.

To **resume**, just remove the date from the list.

---

## Test your email setup

Before relying on notifications, verify your Gmail credentials work:

1. Go to **Actions → Test Email Notification**
2. Click **Run workflow**
3. Check your inbox — you should receive a test email within a minute

If it fails, double-check that `MAIL_PASSWORD` is a Gmail App Password (not your real password) and that 2-Step Verification is enabled on your Google account.

---

## Manual trigger (clock in/out right now)

1. Go to repo → **Actions tab**
2. Click **"Zimyo Auto Attendance"** in the left sidebar
3. Click **"Run workflow"** button (top right)
4. Choose action: `clock-in`, `clock-out`, or `status`
5. Click **Run workflow**

---

## Running locally (optional)

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your real credentials

python main.py status       # check current status
python main.py clock-in     # punch in immediately
python main.py clock-out    # punch out immediately
python main.py clock-in --wait   # wait until random time then punch

python test_send_email.py          # verify email credentials work
```

---

## File structure

```
zimyo_attendance/
├── .github/
│   └── workflows/
│       ├── zimyo_attendance.yml   ← main attendance workflow
│       └── test_email.yml         ← one-time email test workflow
├── main.py                 ← main script (clocks in/out + sends email)
├── test_send_email.py             ← standalone email test script
├── requirements.txt
├── .env.example                   ← copy to .env for local use
├── .gitignore                     ← keeps .env out of git
└── README.md
```

---

## Cron schedule (UTC times)

| Job        | Cron              | UTC time   | IST time             |
|------------|-------------------|------------|----------------------|
| Clock-in   | `30 5 * * 1-5`   | 05:30 UTC  | 11:00 AM IST (start of window) |
| Clock-out  | `30 10 * * 1-5`  | 10:30 UTC  | 04:00 PM IST (start of window) |

The workflow starts at the beginning of the window. The Python script then sleeps until a random minute within the window before actually punching — so the real punch lands anywhere in the range shown above.

---

## Email notifications

Every successful punch sends an HTML email to `MAIL_TO` with:

- Action (Clock-in / Clock-out)
- Exact punch time and date
- Employee ID
- Status message from Zimyo
- Office location

If the punch **fails** for any reason (wrong password, network error, API issue), a red failure alert is sent immediately so you can take action manually.