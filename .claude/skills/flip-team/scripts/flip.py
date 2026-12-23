#!/usr/bin/env python3
"""Flip Team money tools: maximum price calculator and profit ledger."""
import argparse, csv, json, math, statistics, sys
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "flip-data"
FIELDS = ["id", "item", "bought", "cost", "sold", "received"]


def load(data):
    try:
        budget = json.loads((data / "config.json").read_text())["budget"]
    except FileNotFoundError:
        sys.exit("No ledger yet. Run: flip.py init --budget 300")
    path = data / "ledger.csv"
    rows = list(csv.DictReader(path.open(newline=""))) if path.exists() else []
    return budget, rows


def save(data, rows):
    with (data / "ledger.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)


def totals(budget, rows):
    done = [r for r in rows if r["sold"]]
    cash = budget - sum(float(r["cost"]) for r in rows) + sum(float(r["received"]) for r in done)
    profit = sum(float(r["received"]) - float(r["cost"]) for r in done)
    return cash, profit, done


def evaluate(sold, cash, cap, ship=0, fee=13.6, fixed=0.4, premium=12.5, tax=8,
             travel=0, repair=0, roi=50, min_profit=20,
             buyer_tax=8):
    """Highest bid that still meets every profit and budget rule."""
    # Plan on 10% below the median sale, so a slightly weak sale still works.
    resale = statistics.median(sold) * 0.9
    # eBay charges its fee on the total the buyer pays, including sales tax.
    net = resale - resale * (1 + buyer_tax / 100) * fee / 100 - fixed - ship
    landed = min(net / (1 + roi / 100), net - min_profit, cap, cash)
    rate = (1 + premium / 100) * (1 + tax / 100)
    bid = max(0, math.floor((landed - travel - repair) / rate))
    total = bid * rate + travel + repair if bid else 0
    return {"resale": resale, "net": net, "bid": bid, "total": total,
            "profit": net - total if bid else 0}


def number(low, strict=False, high=math.inf):
    def parse(s):
        v = float(s)
        if not math.isfinite(v) or v < low or v >= high or (strict and v == low):
            raise argparse.ArgumentTypeError(f"invalid amount: {s}")
        return v
    return parse


def main(argv=None):
    pos, nonneg, pct = number(0, True), number(0), number(0, high=100)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init"); a.add_argument("--budget", type=pos, required=True)
    a = sub.add_parser("check")
    a.add_argument("--sold", required=True, help="sold prices, comma separated")
    a.add_argument("--price", type=nonneg, help="current asking price or bid")
    for name, default in [("ship", 0), ("fixed", 0.4), ("travel", 0), ("repair", 0),
                          ("min-profit", 20), ("premium", 12.5), ("tax", 8), ("roi", 50), ("buyer-tax", 8)]:
        a.add_argument("--" + name, type=nonneg, default=default)
    a.add_argument("--fee", type=pct, default=13.6)
    a = sub.add_parser("buy")
    a.add_argument("--item", required=True); a.add_argument("--cost", type=pos, required=True)
    a = sub.add_parser("sell")
    a.add_argument("--id", required=True); a.add_argument("--received", type=nonneg, required=True)
    sub.add_parser("status")
    o = p.parse_args(argv)

    if o.cmd == "init":
        if (o.data / "config.json").exists():
            sys.exit("Ledger already exists; not overwriting it.")
        o.data.mkdir(parents=True, exist_ok=True)
        (o.data / "config.json").write_text(json.dumps({"budget": o.budget}) + "\n")
        save(o.data, [])
        print(f"Started with ${o.budget:.2f}")
        return
    budget, rows = load(o.data)
    cash, profit, done = totals(budget, rows)
    stop = profit <= -0.25 * budget

    if o.cmd == "check":
        try:
            sold = [pos(x) for x in o.sold.split(",")]
        except (ValueError, argparse.ArgumentTypeError):
            sys.exit("--sold must be positive numbers, such as 95,110,120")
        if len(sold) < 3:
            sys.exit("PASS: need at least 3 real sold prices.")
        if stop:
            sys.exit("STOP: losses reached 25% of the budget. Review before buying.")
        cap = budget * (0.3 if len(done) < 3 else 0.5)
        r = evaluate(sold, cash, cap, o.ship, o.fee, o.fixed, o.premium, o.tax,
                     o.travel, o.repair, o.roi, o.min_profit, o.buyer_tax)
        if not r["bid"] or (o.price is not None and o.price > r["bid"]):
            print(f"PASS: maximum bid is ${r['bid']}")
        else:
            print(f"BUY only up to ${r['bid']} bid (${r['total']:.2f} total)")
        print(f"Planned sale ${r['resale']:.2f} | left after fees and shipping ${r['net']:.2f}"
              f" | profit at maximum ${r['profit']:.2f}")
    elif o.cmd == "buy":
        if o.cost > cash:
            sys.exit(f"Cost is more than the ${cash:.2f} available.")
        rid = str(len(rows) + 1)
        rows.append(dict(zip(FIELDS, [rid, o.item, date.today().isoformat(), f"{o.cost:.2f}", "", ""])))
        save(o.data, rows)
        print(f"Recorded #{rid}. Cash left ${cash - o.cost:.2f}")
    elif o.cmd == "sell":
        row = next((r for r in rows if r["id"] == o.id), None)
        if not row or row["sold"]:
            sys.exit("No unsold item with that id.")
        row["sold"], row["received"] = date.today().isoformat(), f"{o.received:.2f}"
        save(o.data, rows)
        print(f"Sold #{o.id}. Profit ${o.received - float(row['cost']):.2f}")
    else:
        print(f"Cash ${cash:.2f} | Profit ${profit:.2f} | Sold {len(done)} | Holding {len(rows) - len(done)}")
        for r in rows:
            if not r["sold"]:
                days = (date.today() - date.fromisoformat(r["bought"])).days
                print(f"  #{r['id']} {r['item']} cost ${r['cost']}, {days} days")
        if stop:
            print("STOP: losses reached 25% of the budget. Review before buying.")


if __name__ == "__main__":
    main()
