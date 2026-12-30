# FindIt: Campus Lost & Found

FindIt is a web app for reporting lost and found items on campus.

## Problem
Reports are scattered across chat groups, notice boards and reception desks, so items are hard to return.

## Users
Students, staff and visitors.

## Features
- Register with an email verification code, then log in
- Report lost or found items, with an optional photo
- Search by item name, category and location
- Message the person who posted an item without sharing phone numbers
- Mark your own report as returned

## Not built yet
Hidden identifying detail, new-message email notification and report moderation.

## Technology
Python, Flask, SQLite, HTML and CSS.

## How to run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```
Open http://127.0.0.1:5001

Without email settings, the verification code is shown in the terminal.
To send it by email, set SMTP_HOST, SMTP_USER and SMTP_PASSWORD before starting. Never save the password in the code.

## Project documents
- [Product vision](product-vision.md)
- [Part 1: Personas](personas.md)
- [Part 2: Scenario](scenarios.md)
- [Part 3: User stories](user-stories.md)
- [Part 4: Features](features.md)

## Group members
- Karteek
- Dhruv
- Hassan
- Kolli
