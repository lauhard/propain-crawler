# Propain Bike Configurator – Availability Crawler

## Ziel
Einen einfachen Web-Crawler in **Python** bauen, der die Propain-Bike-Konfigurations-Seite überwacht und per E-Mail benachrichtigt, sobald sich der Verfügbarkeitsstatus eines oder mehrerer Teile ändert.

---

## Tech Stack

- **Language:** Python 3.10+
- **HTTP/Rendering:** `playwright` (Chromium, headless) – Seite rendert Optionen via JavaScript
- **HTML Parsing:** `beautifulsoup4` + `lxml`
- **E-Mail:** `resend` Python SDK (REST API, kein SMTP)
- **State Persistence:** JSON-Datei (`last_state.json`)
- **Scheduling (optional):** Windows Task Scheduler **oder** integrierter `--interval`-Loop
- **Config:** `.env`-Datei via `python-dotenv`

---

## Projektstruktur

```
propain-crawler/
├── crawler.py          # Main entry point + check logic
├── config.py           # Loads .env config
├── notifier.py         # E-Mail via Resend API
├── state.py            # State persistence (JSON)
├── requirements.txt
├── .env                # Secrets (not in git!)
├── .env.example        # Template
├── last_state.json     # Auto-generated, tracks last known availability
└── task_scheduler.xml  # Windows Task Scheduler export (optional)
```

---

## Anforderungen

### 1. Input

CLI-Argument oder `.env`-Variable:
```bash
python crawler.py --url "https://www.propain-bikes.com/bike-configurator/configure/556053/"
# oder mit automatischem Loop:
python crawler.py --url "..." --interval 60
```

### 2. Crawler-Logik

1. Seite mit **Playwright (headless Chromium)** laden.
2. Warten bis alle `.vpc-single-option`-Elemente gerendert sind (expliziter Selector-Wait).
3. Alle Optionen aller Kategorien (Battery, Frame, Motor, etc.) extrahieren.
4. Pro Option folgende Felder auslesen:

| Feld | HTML-Quelle |
|------|-------------|
| `name` | `data-option-name` auf `<input>` |
| `sku` | `data-sku` auf `<input>` |
| `category` | `name`-Attribut auf `<input>` (z.B. "Battery") |
| `available` | `outofstock` **nicht** in Parent-Div-Classes UND `disabled` **nicht** auf Input |
| `status_text` | Text im `.text-gray-500`-Div (z.B. "Innerhalb von zwei Wochen wieder bestellbar.") |

**Availability-Check:**
```python
# An option is unavailable if ANY of these is true:
is_out_of_stock = "outofstock" in parent_div.get("class", [])
is_disabled = input_tag.has_attr("disabled")
is_unavailable = is_out_of_stock or is_disabled
```

5. Ergebnis: Liste aller Optionen mit ihrem aktuellen Status.

> **Wichtig:** Es werden alle Optionen geprüft – nicht nur der Akku.
> Der Akku (`data-sku="A003307"`) ist nur ein Beispiel für eine outofstock-Option.

### 3. State-Change-Logik

Der Crawler vergleicht den aktuellen Zustand mit dem zuletzt gespeicherten (`last_state.json`).

**Zustandsdatei-Format:**
```json
{
  "last_check": "2024-01-15T09:30:00",
  "all_available": false,
  "options": {
    "A003307": { "name": "Avinox 800 Wh Akku", "available": false, "status_text": "Innerhalb von zwei Wochen wieder bestellbar." },
    "A001234": { "name": "Avinox Motor", "available": true, "status_text": "" }
  }
}
```

**Mail-Trigger-Logik:**
```
VORHER all_available=false, JETZT all_available=true  → Mail: "Alle Teile lieferbar 🟢"
VORHER all_available=true,  JETZT all_available=false → Mail: "Achtung: Teil(e) nicht mehr verfügbar 🔴"
VORHER all_available=false, JETZT all_available=false
  aber andere Teile betroffen als vorher              → Mail: "Verfügbarkeitsstatus geändert ⚠️"
Kein Wechsel                                          → Kein Versand, nur Log
```

Kurzformel: **Mail nur wenn `current_state != last_state`** (struktureller Vergleich der `options`-Map).

### 4. E-Mail via Resend

**SDK:** `resend` Python Package  
**Domain:** `alau.at`  
**Absender:** `crawler@alau.at` (oder `noreply@alau.at`)  
**Empfänger:** `torobcn@pm.me`

**Mail-Templates:**

*Alle verfügbar:*
```
Betreff: ✅ Propain Konfigurator – Alle Teile lieferbar

Alle Teile deiner Propain-Konfiguration sind jetzt bestellbar.

URL: https://www.propain-bikes.com/bike-configurator/configure/556053/
Geprüft: 2024-01-15 09:30:00

→ Jetzt bestellen: <URL>
```

*Teile nicht verfügbar / Status geändert:*
```
Betreff: ⚠️ Propain Konfigurator – Statusänderung

Folgende Teile sind nicht mehr verfügbar:

  • Avinox 800 Wh Akku (SKU: A003307)
    Status: "Innerhalb von zwei Wochen wieder bestellbar."

URL: https://www.propain-bikes.com/bike-configurator/configure/556053/
Geprüft: 2024-01-15 09:30:00
```

**Resend API Call (Beispiel):**
```python
import resend

resend.api_key = os.environ["RESEND_API_KEY"]

resend.Emails.send({
    "from": "crawler@alau.at",
    "to": ["torobcn@pm.me"],
    "subject": subject,
    "text": body,
})
```

### 5. Logging

Konsolenausgabe mit Timestamp:
```
[2024-01-15 09:30:00] Starting check: https://...
[2024-01-15 09:30:03] Avinox 800 Wh Akku (A003307)   → UNAVAILABLE | "Innerhalb von zwei Wochen wieder bestellbar."
[2024-01-15 09:30:03] Avinox Motor (A001122)          → available
[2024-01-15 09:30:03] ---
[2024-01-15 09:30:03] Status: 1/8 parts unavailable
[2024-01-15 09:30:03] State unchanged – no email sent.
```

Optional: `crawler.log` (rotating, max 1 MB, 3 Backups).

### 6. Scheduling

**Option A – Manueller Einzelcheck:**
```bash
python crawler.py
```

**Option B – Integrierter Loop:**
```bash
python crawler.py --interval 60   # alle 60 Minuten
```

**Option C – Windows Task Scheduler:**
`task_scheduler.xml` im Projekt – Trigger: täglich alle 2 Stunden von 08:00–22:00 Uhr.

---

## `.env.example`

```env
# Target URL
CRAWLER_URL=https://www.propain-bikes.com/bike-configurator/configure/556053/

# Resend API
RESEND_API_KEY=re_xxxxxxxxxxxxxxxxxxxx

# Mail
MAIL_FROM=crawler@alau.at
MAIL_TO=torobcn@pm.me

# Interval in minutes (for --interval mode, default: 60)
CHECK_INTERVAL_MINUTES=60
```

---

## `requirements.txt`

```
playwright>=1.40.0
beautifulsoup4>=4.12.0
lxml>=4.9.0
python-dotenv>=1.0.0
resend>=0.7.0
```

---

## Implementierungshinweise

### Playwright Setup (einmalig nach `pip install`)
```bash
pip install -r requirements.txt
playwright install chromium
```

### Warum Playwright statt `requests`?
Die Konfigurations-Optionen werden durch JavaScript gerendert. Ein simpler HTTP-Request liefert nur das HTML-Gerüst. Playwright startet headless Chromium und wartet auf das vollständige DOM-Rendering.

### Robuster Wait-Selector
```python
# Wait until at least one option is rendered
await page.wait_for_selector(".vpc-single-option", timeout=15000)
```

### Erster Start (kein last_state.json vorhanden)
- State wird geschrieben, aber **keine Mail gesendet** (kein Vergleichswert vorhanden).
- Log: `"First run – state saved, no email sent."`

---

## Out of Scope (v1)

- ❌ Automatisches Navigieren via Button-Click der Vorseite
- ❌ Mehrere Konfigurations-URLs gleichzeitig
- ❌ Web-UI oder Dashboard
- ❌ Datenbank/History der Checks (nur letzter Zustand)
