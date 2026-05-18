"""
Scheduler semanal: envía el resumen por email el día/hora configurado.
Corre como proceso en background (python scheduler.py &).
"""
import schedule
import time
import yaml
from pathlib import Path
from datetime import date
from rich.console import Console

console = Console()
CONFIG_PATH = Path(__file__).parent / "config.yaml"


def _run_report():
    from db import get_monthly_summary, get_transactions
    from emailer import send_weekly_report

    today = date.today()
    summary = get_monthly_summary(today.year, today.month)
    txns = get_transactions(year=today.year, month=today.month)

    try:
        sent = send_weekly_report(summary, txns)
        if sent:
            console.print(f"[green]✅ Resumen semanal enviado — {today}[/green]")
        else:
            console.print("[yellow]Email deshabilitado en config.yaml[/yellow]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


def start():
    with open(CONFIG_PATH) as f:
        cfg = yaml.safe_load(f).get("email", {})

    day = cfg.get("send_day", "monday").lower()
    hour = int(cfg.get("send_hour", 8))
    time_str = f"{hour:02d}:00"

    day_map = {
        "monday": schedule.every().monday,
        "tuesday": schedule.every().tuesday,
        "wednesday": schedule.every().wednesday,
        "thursday": schedule.every().thursday,
        "friday": schedule.every().friday,
        "saturday": schedule.every().saturday,
        "sunday": schedule.every().sunday,
    }

    job = day_map.get(day, schedule.every().monday)
    job.at(time_str).do(_run_report)

    console.print(f"[cyan]🕐 Scheduler activo — envío cada {day} a las {time_str}[/cyan]")
    console.print("[dim]Ctrl+C para detener[/dim]")

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    start()
