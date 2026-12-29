"""Prüft die Summer-Breeze-Ticketseite und meldet, wenn es wieder Tickets gibt."""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL = ("https://www.sbtix.de/catalog/tickets/98430-tickets-summer-breeze-2027-"
       "summer-breeze-open-air-dinkelsbuehl-am-18-08-2027")
STATUS_FILE = Path(__file__).parent / "data" / "status.json"
HISTORY_MAX = 100
ERRORS_BEFORE_ALERT = 3  # so viele Fehlläufe in Folge, bis gewarnt wird

PRICE = re.compile(r"\d[\d.]*,\d{2}\s*€")
SOLD_OUT = re.compile(r"sold\s*out|ausverkauft|vergriffen", re.I)
NO_RESALE = re.compile(r"keine\s+tickets\s+zum\s+weiterverkauf", re.I)
CART = re.compile(r"in den warenkorb", re.I)


class PageError(Exception):
    """Seite nicht erreichbar oder nicht wie erwartet aufgebaut."""


def text(el):
    return " ".join(el.get_text(" ", strip=True).split())


def fetch():
    repo = os.getenv("GITHUB_REPOSITORY", "")
    agent = "summer-breeze-ticker/1.0" + (f" (+https://github.com/{repo})" if repo else "")
    headers = {"User-Agent": agent, "Accept-Language": "de-DE,de;q=0.9"}
    error = None
    for attempt in range(3):
        if attempt:
            time.sleep(10)
        try:
            r = requests.get(URL, headers=headers, timeout=30)
            r.raise_for_status()
            return r.content
        except requests.RequestException as e:
            error = e
    raise PageError(f"Seite nicht erreichbar: {error}")


def heading(soup, title):
    for h in soup.find_all(re.compile(r"^h[1-6]$")):
        if text(h).lower() == title.lower():
            return h
    return None


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    for el in soup(["script", "style", "template", "noscript"]):
        el.decompose()

    start = heading(soup, "Tickets auswählen")
    if not start:
        raise PageError("Ticketbereich nicht gefunden (Seite umgebaut oder Zugriff blockiert?)")

    # Ticketbörse: größter Block um die Überschrift, der nicht den übrigen Shop enthält.
    resale, resale_block = "unklar", None
    h = heading(soup, "Ticketbörse")
    if h:
        resale_block = h
        for parent in h.parents:
            if start in parent.descendants or "Angezeigte Preise" in text(parent):
                break
            resale_block = parent
        t = text(resale_block)
        if NO_RESALE.search(t):
            resale = "leer"
        elif PRICE.search(t):
            resale = "verfügbar"

    # Reguläre Tickets: jede Zeile mit Warenkorb-Knopf im Ticketbereich.
    area = next((p for p in start.parents if "Angezeigte Preise" in text(p)), None)
    tickets = []
    for button in area.find_all("button") if area else []:
        label = " ".join([text(button), button.get("aria-label") or "", button.get("title") or ""])
        if not CART.search(label) or (resale_block and resale_block in button.parents):
            continue
        row = next((p for p in button.parents if PRICE.search(text(p))), None)
        if row is None:
            continue
        t = text(row)
        sold_out = bool(SOLD_OUT.search(t)) or button.has_attr("disabled")
        tickets.append({
            "name": next(row.stripped_strings),
            "price": PRICE.search(t).group(),
            "status": "ausverkauft" if sold_out else "verfügbar",
        })
    if not tickets and resale == "unklar":
        raise PageError("Weder Tickets noch Ticketbörse lesbar")
    return {"resale": resale, "tickets": tickets}


def compare(old, new):
    """Liefert (Verlaufseinträge, Alarmtexte)."""
    events, alerts = [], []
    if old.get("resale") != new["resale"]:
        msg = {
            "verfügbar": "In der Ticketbörse sind Tickets verfügbar!",
            "leer": "Die Ticketbörse ist leer.",
            "unklar": "Die Ticketbörse sieht anders aus als sonst. Bitte selbst nachsehen.",
        }[new["resale"]]
        events.append(msg)
        if new["resale"] != "leer":
            alerts.append(msg)
    before = {t["name"]: t for t in old.get("tickets", [])}
    now = {t["name"]: t for t in new["tickets"]}
    for name, t in now.items():
        prev = before.get(name)
        if not prev or prev["status"] != t["status"]:
            msg = f"{name} ({t['price']}): {t['status']}"
            events.append(msg)
            if t["status"] == "verfügbar":
                alerts.append(msg)
        elif prev["price"] != t["price"]:
            events.append(f"{name}: Preis jetzt {t['price']} (vorher {prev['price']})")
    events += [f"{n}: nicht mehr gelistet" for n in before if n not in now]
    return events, alerts


def notify(title, lines):
    """Issue im Repository (GitHub schickt dazu eine Mail) und optional Push per ntfy."""
    sent = False
    topic = os.getenv("NTFY_TOPIC")
    if topic:
        try:
            requests.post("https://ntfy.sh", timeout=20, json={
                "topic": topic, "title": title, "message": "\n".join(lines),
                "priority": 5, "click": URL}).raise_for_status()
            sent = True
        except requests.RequestException as e:
            print(f"ntfy fehlgeschlagen: {type(e).__name__}", file=sys.stderr)
    token, repo = os.getenv("GITHUB_TOKEN"), os.getenv("GITHUB_REPOSITORY")
    if token and repo:
        owner = repo.split("/")[0]
        body = "\n".join(f"- {line}" for line in lines) + f"\n\n[Zur Ticketseite]({URL})\n\n@{owner}"
        try:
            requests.post(f"https://api.github.com/repos/{repo}/issues", timeout=20,
                          headers={"Authorization": f"Bearer {token}"},
                          json={"title": title, "body": body}).raise_for_status()
            sent = True
        except requests.RequestException as e:
            print(f"Issue fehlgeschlagen: {e}", file=sys.stderr)
    print(title, *lines, sep="\n  ")
    if (topic or token) and not sent:
        # Stand wird dann nicht gespeichert, der nächste Lauf versucht es erneut.
        raise SystemExit("Keine Benachrichtigung konnte zugestellt werden")


def run():
    old = json.loads(STATUS_FILE.read_text("utf-8")) if STATUS_FILE.exists() else {}
    now = datetime.now(timezone.utc)
    stamp = now.isoformat(timespec="seconds")
    state = dict(old)
    try:
        new = parse(fetch())
    except PageError as e:
        print(e, file=sys.stderr)
        count = old.get("errors", 0) + 1
        if count == ERRORS_BEFORE_ALERT:
            notify("⚠️ Ticker kann die Ticketseite nicht lesen", [str(e)])
        state["errors"] = min(count, ERRORS_BEFORE_ALERT)
    else:
        events, alerts = compare(old, new)
        if alerts:
            notify("🤘 Summer Breeze 2027: Tickets!", alerts)
        state.update(new, errors=0)
        state["history"] = ([{"time": stamp, "text": m} for m in events]
                            + old.get("history", []))[:HISTORY_MAX]
        print(json.dumps(new, ensure_ascii=False))

    # Nur bei Änderungen speichern, sonst einmal täglich als Lebenszeichen.
    last = old.get("saved")
    if state != old or not last or now - datetime.fromisoformat(last) > timedelta(hours=24):
        state["saved"] = stamp
        STATUS_FILE.parent.mkdir(exist_ok=True)
        STATUS_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    if "--test" in sys.argv:
        notify("🔔 Testalarm vom Summer-Breeze-Ticker", ["Wenn du das liest, klappt die Benachrichtigung."])
    else:
        run()
