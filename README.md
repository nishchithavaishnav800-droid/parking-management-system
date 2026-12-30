# Parking Management System

A small Flask project that records vehicle number, vehicle type and entry time,
calculates the parking charge from the duration, and shows available / occupied slots.

## Tech
- Backend: Python + Flask (functions, loops, lists/dicts, conditionals, CSV file handling)
- Frontend: HTML + CSS (Jinja templates, forms, tables, navigation)
- Dataset: `data/parking.csv` (120 sample records)

## Run
```
pip install -r requirements.txt
python seed_data.py     # creates data/parking.csv (skip if the file already exists)
python app.py
```
Open http://127.0.0.1:5000

## Features
- Dashboard: 30-slot map (available / occupied), counts, revenue, vehicles parked now
- Park a vehicle: vehicle number + type, entry time recorded automatically, auto or manual slot
- Exit & billing: shows duration and amount due, then marks the slot free
- Records: search by vehicle number, filter by type/status, sort, edit, delete

## Charges
| Type  | Rate / hour |
|-------|-------------|
| Bike  | Rs 10 |
| Car   | Rs 30 |
| Truck | Rs 60 |

First 15 minutes free; time is rounded up to the next full hour; a 24-hour block never
costs more than 8 hours of rent. Change `RATES`, `FREE_MINUTES`, `DAILY_CAP_HOURS` and
`TOTAL_SLOTS` at the top of `app.py`.

## Structure
```
parking_system/
  app.py            Flask routes + charge calculation
  seed_data.py      builds the sample CSV
  data/parking.csv
  templates/        base, dashboard, entry, exit, records, edit
  static/style.css
```
