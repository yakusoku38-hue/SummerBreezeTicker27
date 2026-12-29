# Ticket-Ticker Summer Breeze 2027

Prüft etwa alle 10 Minuten die [offizielle Ticketseite](https://www.sbtix.de/catalog/tickets/98430-tickets-summer-breeze-2027-summer-breeze-open-air-dinkelsbuehl-am-18-08-2027) und meldet sich, wenn

- in der **Ticketbörse** (offizieller Weiterverkauf) Tickets auftauchen oder
- das **Festivalticket** wieder regulär verfügbar ist.

Der Ticker kauft und reserviert nichts. Inoffiziell, nicht mit dem Festival verbunden.

## Einrichten

1. Auf GitHub ein neues, leeres **öffentliches** Repository anlegen. (Öffentlich, weil Actions und Pages dort kostenlos sind.)
2. Alle Dateien hochladen, auch den versteckten Ordner `.github`. Am sichersten im entpackten Ordner:

   ```sh
   git init -b main
   git add .
   git commit -m "Ticket-Ticker"
   git remote add origin https://github.com/DEIN-NAME/DEIN-REPO.git
   git push -u origin main
   ```

3. **Actions → Ticket-Ticker → Run workflow**, Haken bei „Nur einen Testalarm senden“. Es entsteht ein Issue, und GitHub schickt dir dazu eine Mail.
   Keine Mail? Unter **Watch** im Repository „All Activity“ wählen und in den GitHub-Einstellungen unter **Notifications** E-Mail aktivieren.
4. Noch einmal **Run workflow**, diesmal ohne Haken. Im Protokoll von „Tickets prüfen“ muss der aktuelle Stand erscheinen.
5. Webseite: **Settings → Pages → Deploy from a branch → `main` / `(root)`**. Danach läuft sie unter `https://DEIN-NAME.github.io/DEIN-REPO/`.

## Push aufs Handy (empfohlen)

1. App [ntfy](https://ntfy.sh) installieren und ein Thema mit schwer erratbarem Namen abonnieren, z. B. `sboa-x7k2m9q4`. Wer den Namen kennt, kann mitlesen.
2. Im Repository unter **Settings → Secrets and variables → Actions** ein Secret `NTFY_TOPIC` mit diesem Namen anlegen.

## Gut zu wissen

- GitHub startet geplante Läufe oft einige Minuten verspätet und lässt manche aus. Tickets können in der Zwischenzeit weg sein.
- Kann der Ticker die Seite dreimal nacheinander nicht lesen, bekommst du eine Warnung.
- Den Takt änderst du in `.github/workflows/ticker.yml` (`cron`). Bitte den Shop nicht unnötig belasten.
- Nach dem Festival: **Actions → Ticket-Ticker → ⋯ → Disable workflow**.
