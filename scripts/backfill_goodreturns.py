"""Resume dated Kerala gold history through GoodReturns' public date picker.

Access denial stops the run immediately; partial progress is saved atomically.
--check verifies dated prices without writing anything.
"""
import argparse
import json
import math
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests

BASE = "https://www.goodreturns.in/gold-rates/kerala.html"
HEAD = {"User-Agent": "Swarnam4U-history (+mailto:swarnam4u2@gmail.com)",
        "X-Requested-With": "XMLHttpRequest", "X-OIGT-Header": "GITPL",
        "Referer": BASE, "Accept": "application/json, text/html;q=0.9"}
DATA = Path(__file__).resolve().parents[1] / "data/rates.json"
IST = timezone(timedelta(hours=5, minutes=30))


class SourceUnavailable(RuntimeError):
    pass


def num(value):
    if value is None:
        return None
    match = re.fullmatch(r"\s*(?:₹|Rs\.?|INR)?\s*(\d[\d,]*(?:\.\d+)?)\s*", str(value))
    if not match:
        return None
    value = float(match[1].replace(",", ""))
    return value if math.isfinite(value) and 500 < value < 100000 else None


def parse_payload(text, requested_date):
    """Never label a current quote with a requested historical date."""
    try:
        payload = json.loads(text)
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    try:
        actual = datetime.strptime(payload.get("current_date", ""), "%d %B %Y").date().isoformat()
    except (ValueError, TypeError):
        return None
    if actual != requested_date:
        raise SourceUnavailable(f"Source returned {actual} for {requested_date}; refusing to misdate prices")
    k22 = num(payload.get("gold_price_22K") or payload.get("current_price_22K"))
    k24 = num(payload.get("gold_price_24K") or payload.get("current_price_24K"))
    if k22 and k24 and abs(k24 / k22 - 24 / 22) > .06:
        raise SourceUnavailable("Historical 24K/22K ratio is implausible")
    return (k22, k24) if k22 else None


def put(data, iso, k22, k24, force=False):
    count = 0
    for sid, rate in (("gold22", k22), ("gold24", k24)):
        if rate is None:
            continue
        history = {r["date"]: r["rate"] for r in data["series"][sid]["history"]}
        if iso in history and not force:
            continue
        if history.get(iso) == rate:
            continue
        history[iso] = rate
        data["series"][sid]["history"] = [{"date": k, "rate": history[k]} for k in sorted(history)]
        count += 1
    return count


def checked_response(response):
    if response.status_code in (401, 403, 429):
        raise SourceUnavailable(f"HTTP {response.status_code}: source access denied or rate limited. Saved history is preserved; retry later or import an authorized CSV.")
    response.raise_for_status()
    return response


def open_session(session):
    """Visit the page before making its same-origin date-picker request."""
    checked_response(session.get(BASE, headers={"User-Agent": HEAD["User-Agent"]}, timeout=(5, 15)))


def fetch_day(session, iso, sleep=time.sleep):
    for attempt in range(3):
        try:
            response = checked_response(session.get(BASE,
                params={"gr_db_dynamic_content": "metal_past_price", "date": iso},
                headers=HEAD, timeout=(5, 15)))
            result = parse_payload(response.text, iso)
            if result is None:
                raise SourceUnavailable(f"No dated historical price found for {iso}; endpoint layout may have changed")
            return result
        except SourceUnavailable:
            raise
        except requests.RequestException as exc:
            if attempt == 2 or (getattr(exc, "response", None) is not None and exc.response.status_code < 500):
                raise SourceUnavailable(f"Historical request failed for {iso}: {exc}") from exc
            sleep(2 ** attempt)


def save(data, path):
    data.setdefault("history", {})["gold"] = data["series"]["gold22"]["history"]
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start", type=date.fromisoformat)
    parser.add_argument("end", type=date.fromisoformat)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--max-days", type=int, default=0, help="Bound this batch; rerun the same range to resume")
    args = parser.parse_args(argv)
    today = datetime.now(IST).date()
    end = min(args.end, today)
    if args.start > end or args.max_days < 0:
        parser.error("start must not exceed end/today, and max-days must be non-negative")
    if end != args.end:
        print(f"Clamped future end date to {end}")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    have = {sid: {r["date"] for r in data["series"][sid]["history"]} for sid in ("gold22", "gold24")}
    days = []
    current = args.start
    while current <= end:
        iso = current.isoformat()
        if args.check or args.force or any(iso not in have[sid] for sid in have):
            days.append(iso)
        current += timedelta(days=1)
    if not days:
        print("Requested dates already recorded; nothing to fetch.")
        return 0
    if args.max_days:
        days = days[:args.max_days]
    changed = 0
    try:
        with requests.Session() as session:
            open_session(session)
            for index, iso in enumerate(days):
                k22, k24 = fetch_day(session, iso)
                if not args.check:
                    changed += put(data, iso, k22, k24, args.force)
                    if changed and (index + 1) % 20 == 0:
                        save(data, DATA)
                print(f"{iso}: 22K={k22}, 24K={k24} (verified date)", flush=True)
                if index < len(days) - 1:
                    time.sleep(.6)
    except (SourceUnavailable, requests.RequestException) as exc:
        print(f"Historical backfill stopped: {exc}", flush=True)
        return 1
    finally:
        if changed and not args.check:
            save(data, DATA)
    print(f"Verified {len(days)} days; changed {changed} entries" + ("; check only, nothing written" if args.check else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
