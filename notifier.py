from datetime import datetime
import resend


def send_notification(config: dict, current_options: dict, url: str):
    resend.api_key = config["resend_api_key"]

    unavailable = {
        sku: opt for sku, opt in current_options.items() if not opt["available"]
    }
    all_available = len(unavailable) == 0
    checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if all_available:
        subject = "✅ Propain Konfigurator – Alle Teile lieferbar"
        body = (
            "Alle Teile deiner Propain-Konfiguration sind jetzt bestellbar.\n\n"
            f"URL: {url}\n"
            f"Geprüft: {checked_at}\n\n"
            f"→ Jetzt bestellen: {url}"
        )
    else:
        lines = []
        for sku, opt in unavailable.items():
            status = f'    Status: "{opt["status_text"]}"' if opt.get("status_text") else ""
            lines.append(f"  • {opt['name']} (SKU: {sku})\n{status}".rstrip())

        subject = "⚠️ Propain Konfigurator – Statusänderung"
        body = (
            "Folgende Teile sind nicht mehr verfügbar:\n\n"
            + "\n\n".join(lines)
            + f"\n\nURL: {url}\nGeprüft: {checked_at}"
        )

    resend.Emails.send({
        "from": config["mail_from"],
        "to": config["mail_to"],
        "subject": subject,
        "text": body,
    })

    return subject
