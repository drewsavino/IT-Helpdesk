# IT Helpdesk Automation Suite

A local, offline-first collection of IT helpdesk tools for Windows. No external APIs or cloud services required.

---

## Features

| Module | Description |
|---|---|
| **system-info** | OS, CPU, RAM, disk, and network snapshot |
| **logs** | Parse and filter log files by date, severity, or regex |
| **users** | Simulated user account management (SQLite) |
| **ticket** | Rule-based ticket classification with troubleshooting hints |

---

## Requirements

- Windows 10 / 11
- Python 3.11 or newer

---

## Installation

```bash
# Clone or download the project, then:
cd it-helpdesk-automation
python -m pip install -e .
```

This installs the `it-helpdesk` command and all dependencies (`click`, `psutil`, `rich`).

All data (SQLite database, exports, logs) is stored in `%USERPROFILE%\.it_helpdesk\`.

---

## Running the CLI

```
it-helpdesk [--verbose] [--output-dir PATH] <command>
```

Use `--verbose` to enable debug logging. Use `--output-dir` to control where exported files are written.

Every command also accepts `--help`:

```
it-helpdesk --help
it-helpdesk system-info --help
it-helpdesk logs parse --help
```

---

## Commands & Examples

### system-info

Print a full system snapshot to the terminal.

```bash
it-helpdesk system-info
```

Export the snapshot to a timestamped JSON file:

```bash
it-helpdesk system-info --export
```

---

### logs parse

Parse a single log file or every `.log` / `.txt` file in a directory.

```bash
# Parse a single file
it-helpdesk logs parse C:\Logs\app.log

# Show only ERROR lines
it-helpdesk logs parse C:\Logs\app.log --severity ERROR

# Date range filter
it-helpdesk logs parse C:\Logs\ --since 2025-01-01 --until 2025-03-31

# Custom regex
it-helpdesk logs parse C:\Logs\app.log --pattern "timeout|connection refused"

# Export matched lines to a file
it-helpdesk logs parse C:\Logs\app.log --severity ERROR --export
```

---

### users

All user data is stored locally in SQLite (`~/.it_helpdesk/helpdesk.db`).

```bash
# Create a user
it-helpdesk users create jdoe --name "Jane Doe" --email jdoe@company.com --dept IT

# List all users
it-helpdesk users list

# Filter by department
it-helpdesk users list --department HR

# Show a single user
it-helpdesk users show jdoe

# Search across all fields
it-helpdesk users search jane

# Disable an account
it-helpdesk users disable jdoe

# Generate a new password (not stored — share securely)
it-helpdesk users reset-password jdoe
```

---

### ticket classify

Classify a free-text support ticket description.

```bash
it-helpdesk ticket classify "My Wi-Fi keeps disconnecting"
it-helpdesk ticket classify "I can't log into my account — password not working"
it-helpdesk ticket classify "Outlook crashes every time I open an attachment"
it-helpdesk ticket classify "Access denied when opening the shared drive"
```

Output includes:
- **Category** — Network, Hardware, Software, Access/Permissions, Account, or Other
- **Priority** — High, Medium, or Low
- **Matched keywords** — which words triggered the classification
- **Suggested action** — a short troubleshooting recommendation

---

### web

Launch the web UI (Flask dev server):

```bash
it-helpdesk web
# opens on http://127.0.0.1:5000 by default

it-helpdesk web --port 8080
it-helpdesk web --host 0.0.0.0 --port 5000   # accessible on your LAN
```

Pages available in the browser:

| Path | Description |
|---|---|
| `/` | Dashboard — stats, quick links |
| `/system-info` | Live OS / CPU / RAM / disk / network snapshot |
| `/ticket` | Ticket classifier with KB article suggestions |
| `/users` | User list, search, create, disable, reset password |
| `/kb` | Knowledge base — list, search, add, edit, delete |
| `/diag` | Ping · DNS resolution · TCP port check |

---

## Running Tests

```bash
python -m pip install pytest
python -m pytest tests/ -v
```

---

## Data & Privacy

Everything stays on your machine:

| Path | Contents |
|---|---|
| `~/.it_helpdesk/helpdesk.db` | Users and KB articles |
| `~/.it_helpdesk/exports/` | Exported JSON and text reports |
| `~/.it_helpdesk/helpdesk.log` | Application log |

---

## Project Structure

```
it-helpdesk-automation/
├── it_helpdesk/
│   ├── __init__.py
│   ├── cli.py               # CLI entry point (Click)
│   ├── config.py            # Paths, logging setup
│   ├── db.py                # SQLite connection + schema
│   ├── system_info.py       # OS/CPU/RAM/disk/network collector
│   ├── log_parser.py        # Log file parser and filter
│   ├── users.py             # User account CRUD
│   ├── ticket_classifier.py # Rule-based ticket classifier
│   ├── kb.py                # Knowledge base (stretch)
│   └── diagnostics.py       # Ping / DNS / port check (stretch)
├── tests/
│   ├── test_system_info.py
│   ├── test_log_parser.py
│   ├── test_users.py
│   └── test_ticket_classifier.py
├── pyproject.toml
├── requirements.txt
└── README.md
```
