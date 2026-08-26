# AutoCare — Setup

Needs Python 3.9+ and a browser. Uses SQLite, so no database server required.
Commands work in cmd and PowerShell.

---

### 1. Download

GitHub → **Code** → **Download ZIP** → extract, then open a terminal inside the
folder (Shift + right-click → *Open PowerShell window here*).

### 2. Check Python

```
python --version
```

Need 3.9 or higher. If not recognised, try `py --version`.

### 3. Create the environment

```
python -m venv .venv
```

### 4. Install dependencies

```
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5. Create the config file

```
copy .env.example .env
notepad .env
```

Add this one line at the bottom, save, close:

```
DATABASE_URL=sqlite:///autocare.db
```

Leave the `MYSQL_*` lines alone — this overrides them. The database file is
created automatically in step 6.

### 6. Build the tables

```
.\.venv\Scripts\python.exe -m flask --app app db upgrade
```

### 7. Load the data

```
.\.venv\Scripts\python.exe -m flask --app app seed-lookups
.\.venv\Scripts\python.exe -m flask --app app seed-demo
```

### 8. Run

```
.\.venv\Scripts\python.exe -m flask --app app run --debug
```

Open **http://127.0.0.1:5000**. That terminal is now the server — leave it open.

---

## Logins

All passwords: `password`

```
superadmin@autocare.local     Super Admin
admin@autocare.local          Admin
customer@autocare.local       Customer
customer2@autocare.local      Customer
mechanic@autocare.local       Mechanic
detailer@autocare.local       Detailer
```

API docs: **http://127.0.0.1:5000/apidocs/**

---

## If something breaks

| Problem | Fix |
|---|---|
| `'python' is not recognized` | Use `py`, or reinstall with *Add to PATH* ticked |
| `Activate.ps1 cannot be loaded` | Don't activate — use `.\.venv\Scripts\python.exe` |
| `ModuleNotFoundError` | Step 4 didn't finish, or you used system `python` |
| `Port 5000 is in use` | Add `-p 5001`, browse to `:5001` |
| Login returns 500 | Blank `SECRET_KEY=` in `.env` — comment it out |
| Every login rejected | `seed-demo` didn't run — redo step 7 |
| Styling looks wrong | Ctrl + F5 |

Starting over: delete `.venv` and `instance`, repeat from step 3.

---

## Using MySQL instead

Create the database first:

```sql
CREATE DATABASE car_management_system CHARACTER SET utf8mb4;
```

Then in `.env`, omit the `DATABASE_URL` line and set `MYSQL_USER`,
`MYSQL_PASSWORD`, `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DB`. Steps 6–8 unchanged.
