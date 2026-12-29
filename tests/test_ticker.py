"""Start: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import ticker

EMPTY = "<div>Es gibt aktuell keine Tickets zum Weiterverkauf.</div>"
OFFER = "<div><span>Festivalticket</span><span>269,97 €</span><button>In den Warenkorb</button></div>"


def page(resale=EMPTY, sold_out=True):
    badge, dis = ("<div>Sold Out</div>", "disabled") if sold_out else ("", "")
    return f"""<main><div><div><h2>Tickets auswählen</h2><div><div><h2>Ticketbörse</h2></div>
    <p>Hier findest du offizielle Tickets</p>{resale}</div></div>
    <div><div><div><del>Festivalticket - E-TICKET</del>{badge}<del>269,97 €</del></div>
    <div><button {dis}>+</button><button {dis} aria-label="In den Warenkorb"><i></i></button></div></div>
    <p>Angezeigte Preise inkl. MwSt.</p></div>
    <div><h2>Information</h2><p>Steinkrug 6,66 €</p></div></div>
    <a>Ticketbörse</a></main>"""


class Test(unittest.TestCase):
    def test_sold_out(self):
        self.assertEqual(ticker.parse(page()), {"resale": "leer", "tickets": [
            {"name": "Festivalticket - E-TICKET", "price": "269,97 €", "status": "ausverkauft"}]})

    def test_resale(self):
        new = ticker.parse(page(OFFER))
        self.assertEqual(new["resale"], "verfügbar")
        self.assertEqual([t["status"] for t in new["tickets"]], ["ausverkauft"])
        self.assertEqual(len(ticker.compare(ticker.parse(page()), new)[1]), 1)
        self.assertEqual(ticker.compare(new, new), ([], []))

    def test_unclear_alerts_and_empty_does_not(self):
        old, new = ticker.parse(page()), ticker.parse(page("<div>Neu</div>"))
        self.assertEqual(new["resale"], "unklar")
        self.assertTrue(ticker.compare(old, new)[1])
        self.assertFalse(ticker.compare(new, old)[1])

    def test_regular_back(self):
        new = ticker.parse(page(sold_out=False))
        self.assertEqual(new["tickets"][0]["status"], "verfügbar")
        self.assertTrue(ticker.compare(ticker.parse(page()), new)[1])

    def test_blocked_page(self):
        with self.assertRaises(ticker.PageError):
            ticker.parse("<h1>Access denied</h1>")


if __name__ == "__main__":
    unittest.main()
