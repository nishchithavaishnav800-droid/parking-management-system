"""Generate a small sample dataset (data/parking.csv) with ~120 records.

Run once:  python seed_data.py
Most records are completed visits from the last 14 days; a few vehicles
are shown as currently parked so the dashboard has live data.
"""
import random
from datetime import datetime, timedelta

from app import FIELDS, RATES, SLOTS, TIME_FMT, calculate_charge, save_records

random.seed(42)
STATES = ["KA", "KA", "KA", "TN", "MH", "AP", "KL"]
LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"


def vehicle_no():
    return (f"{random.choice(STATES)}{random.randint(1, 60):02d}"
            f"{random.choice(LETTERS)}{random.choice(LETTERS)}{random.randint(1000, 9999)}")


def main(total=120, currently_parked=12):
    now = datetime.now().replace(second=0, microsecond=0)
    records, used = [], set()

    def unique_no():
        while True:
            v = vehicle_no()
            if v not in used:
                used.add(v)
                return v

    # completed visits
    for _ in range(total - currently_parked):
        vtype = random.choices(list(RATES), weights=[4, 5, 1])[0]
        entry = now - timedelta(days=random.randint(0, 14), hours=random.randint(1, 20),
                                minutes=random.randint(0, 59))
        exit_ = entry + timedelta(minutes=random.randint(10, 600))
        if exit_ > now:
            exit_ = now - timedelta(minutes=random.randint(1, 30))
        records.append({"vehicle_no": unique_no(), "vehicle_type": vtype,
                        "slot": random.choice(SLOTS), "entry_time": entry.strftime(TIME_FMT),
                        "exit_time": exit_.strftime(TIME_FMT),
                        "charge": calculate_charge(entry, exit_, vtype)})

    # vehicles currently parked (each in a different slot)
    for slot in random.sample(SLOTS, currently_parked):
        vtype = random.choices(list(RATES), weights=[4, 5, 1])[0]
        entry = now - timedelta(minutes=random.randint(5, 360))
        records.append({"vehicle_no": unique_no(), "vehicle_type": vtype, "slot": slot,
                        "entry_time": entry.strftime(TIME_FMT), "exit_time": "", "charge": ""})

    records.sort(key=lambda r: r["entry_time"])
    for i, r in enumerate(records, start=1):
        r["id"] = i
    save_records([{k: r[k] for k in FIELDS} for r in records])
    print(f"Wrote {len(records)} records to data/parking.csv")


if __name__ == "__main__":
    main()
