"""Parking Management System - Flask backend.

Records vehicle number, vehicle type and entry time, calculates the parking
charge from the duration, and shows available / occupied slots.
Data is stored in a small CSV file (data/parking.csv).
"""
import csv
import math
import os
import re
from datetime import datetime

from flask import Flask, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data", "parking.csv")
FIELDS = ["id", "vehicle_no", "vehicle_type", "slot", "entry_time", "exit_time", "charge"]
TIME_FMT = "%Y-%m-%d %H:%M"

TOTAL_SLOTS = 30
SLOTS = [f"S{n:02d}" for n in range(1, TOTAL_SLOTS + 1)]

# Parking tariff (Rs per hour), free grace period and daily cap
RATES = {"Bike": 10, "Car": 30, "Truck": 60}
FREE_MINUTES = 15
DAILY_CAP_HOURS = 8  # a single 24h block never costs more than 8 hours of rent


# ---------------------------------------------------------------- file handling
def load_records():
    """Read all records from the CSV file into a list of dictionaries."""
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_records(records):
    """Write the list of dictionaries back to the CSV file."""
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)


def next_id(records):
    return max((int(r["id"]) for r in records), default=0) + 1


# --------------------------------------------------------------- business logic
def parse_time(text):
    return datetime.strptime(text, TIME_FMT)


def duration_minutes(entry, exit_):
    return max(0, int((exit_ - entry).total_seconds() // 60))


def calculate_charge(entry, exit_, vehicle_type):
    """Charge = rate x hours (rounded up). First 15 min free, daily cap applies."""
    minutes = duration_minutes(entry, exit_)
    if minutes <= FREE_MINUTES:
        return 0
    rate = RATES[vehicle_type]
    cap = rate * DAILY_CAP_HOURS
    days, rest = divmod(minutes, 1440)
    charge = days * cap
    if rest:
        charge += min(cap, math.ceil(rest / 60) * rate)
    return charge


def format_duration(minutes):
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m"


def parked_records(records):
    return [r for r in records if not r["exit_time"]]


def slot_status(records):
    """Return (list of slot dicts, occupied count, available count)."""
    by_slot = {r["slot"]: r for r in parked_records(records)}
    slots = []
    for s in SLOTS:
        rec = by_slot.get(s)
        slots.append({"slot": s, "occupied": rec is not None, "vehicle": rec["vehicle_no"] if rec else "",
                      "type": rec["vehicle_type"] if rec else ""})
    occupied = len(by_slot)
    return slots, occupied, TOTAL_SLOTS - occupied


def clean_vehicle_no(text):
    """Upper-case and strip spaces/dashes, e.g. 'ka 09-ab 1234' -> 'KA09AB1234'."""
    return re.sub(r"[\s\-]", "", text).upper()


def valid_vehicle_no(text):
    return bool(re.fullmatch(r"[A-Z0-9]{4,12}", text))


# ----------------------------------------------------------------------- routes
@app.route("/")
def dashboard():
    records = load_records()
    slots, occupied, available = slot_status(records)
    now = datetime.now()
    parked = []
    for r in parked_records(records):
        mins = duration_minutes(parse_time(r["entry_time"]), now)
        parked.append({**r, "duration": format_duration(mins),
                       "est": calculate_charge(parse_time(r["entry_time"]), now, r["vehicle_type"])})
    parked.sort(key=lambda r: r["slot"])

    today = now.strftime("%Y-%m-%d")
    done = [r for r in records if r["exit_time"]]
    revenue_today = sum(int(r["charge"]) for r in done if r["exit_time"].startswith(today))
    revenue_total = sum(int(r["charge"]) for r in done)
    by_type = {t: sum(1 for r in parked if r["vehicle_type"] == t) for t in RATES}
    return render_template("dashboard.html", slots=slots, occupied=occupied, available=available,
                           total=TOTAL_SLOTS, parked=parked, revenue_today=revenue_today,
                           revenue_total=revenue_total, by_type=by_type, rates=RATES)


@app.route("/entry", methods=["GET", "POST"])
def entry():
    records = load_records()
    taken = {r["slot"] for r in parked_records(records)}
    free = [s for s in SLOTS if s not in taken]

    if request.method == "POST":
        vno = clean_vehicle_no(request.form.get("vehicle_no", ""))
        vtype = request.form.get("vehicle_type", "")
        slot = request.form.get("slot") or (free[0] if free else "")

        if not valid_vehicle_no(vno):
            flash("Enter a valid vehicle number (4-12 letters/digits).", "error")
        elif vtype not in RATES:
            flash("Choose a vehicle type.", "error")
        elif not free:
            flash("Parking is full. No slots available.", "error")
        elif slot not in free:
            flash(f"Slot {slot} is not available.", "error")
        elif any(r["vehicle_no"] == vno for r in parked_records(records)):
            flash(f"{vno} is already parked.", "error")
        else:
            records.append({"id": next_id(records), "vehicle_no": vno, "vehicle_type": vtype,
                            "slot": slot, "entry_time": datetime.now().strftime(TIME_FMT),
                            "exit_time": "", "charge": ""})
            save_records(records)
            flash(f"{vno} parked in slot {slot}.", "success")
            return redirect(url_for("dashboard"))
    return render_template("entry.html", free=free, rates=RATES)


@app.route("/exit/<int:rec_id>", methods=["GET", "POST"])
def exit_vehicle(rec_id):
    records = load_records()
    rec = next((r for r in records if int(r["id"]) == rec_id and not r["exit_time"]), None)
    if rec is None:
        flash("That vehicle is not currently parked.", "error")
        return redirect(url_for("dashboard"))

    now = datetime.now()
    entry_time = parse_time(rec["entry_time"])
    mins = duration_minutes(entry_time, now)
    charge = calculate_charge(entry_time, now, rec["vehicle_type"])

    if request.method == "POST":
        rec["exit_time"] = now.strftime(TIME_FMT)
        rec["charge"] = charge
        save_records(records)
        flash(f"{rec['vehicle_no']} exited. Collected Rs {charge}.", "success")
        return redirect(url_for("dashboard"))
    return render_template("exit.html", rec=rec, now=now.strftime(TIME_FMT),
                           duration=format_duration(mins), charge=charge,
                           rate=RATES[rec["vehicle_type"]])


@app.route("/records")
def records_page():
    records = load_records()
    q = clean_vehicle_no(request.args.get("q", ""))
    vtype = request.args.get("type", "")
    status = request.args.get("status", "")
    sort = request.args.get("sort", "newest")

    result = records
    if q:
        result = [r for r in result if q in r["vehicle_no"]]
    if vtype in RATES:
        result = [r for r in result if r["vehicle_type"] == vtype]
    if status == "parked":
        result = [r for r in result if not r["exit_time"]]
    elif status == "exited":
        result = [r for r in result if r["exit_time"]]

    if sort == "oldest":
        result = sorted(result, key=lambda r: r["entry_time"])
    elif sort == "charge":
        result = sorted(result, key=lambda r: int(r["charge"] or 0), reverse=True)
    elif sort == "vehicle":
        result = sorted(result, key=lambda r: r["vehicle_no"])
    else:
        result = sorted(result, key=lambda r: r["entry_time"], reverse=True)

    total_charge = sum(int(r["charge"] or 0) for r in result)
    return render_template("records.html", records=result, rates=RATES, total_charge=total_charge,
                           q=request.args.get("q", ""), vtype=vtype, status=status, sort=sort)


@app.route("/edit/<int:rec_id>", methods=["GET", "POST"])
def edit(rec_id):
    records = load_records()
    rec = next((r for r in records if int(r["id"]) == rec_id), None)
    if rec is None:
        flash("Record not found.", "error")
        return redirect(url_for("records_page"))

    if request.method == "POST":
        vno = clean_vehicle_no(request.form.get("vehicle_no", ""))
        vtype = request.form.get("vehicle_type", "")
        if not valid_vehicle_no(vno) or vtype not in RATES:
            flash("Enter a valid vehicle number and type.", "error")
        else:
            rec["vehicle_no"], rec["vehicle_type"] = vno, vtype
            if rec["exit_time"]:  # recompute the bill if the type changed
                rec["charge"] = calculate_charge(parse_time(rec["entry_time"]),
                                                 parse_time(rec["exit_time"]), vtype)
            save_records(records)
            flash("Record updated.", "success")
            return redirect(url_for("records_page"))
    return render_template("edit.html", rec=rec, rates=RATES)


@app.route("/delete/<int:rec_id>", methods=["POST"])
def delete(rec_id):
    records = load_records()
    kept = [r for r in records if int(r["id"]) != rec_id]
    if len(kept) != len(records):
        save_records(kept)
        flash("Record deleted.", "success")
    return redirect(url_for("records_page"))


if __name__ == "__main__":
    app.run(debug=True)
