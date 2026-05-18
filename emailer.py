import smtplib
import yaml
import calendar
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import List, Dict
from models import MonthlySummary, Transaction

CONFIG_PATH = Path(__file__).parent / "config.yaml"

CATEGORY_ICONS = {
    "Alimentación": "🍔", "Transporte": "🚗", "Servicios": "💡",
    "Salud": "🏥", "Educación": "📚", "Tecnología": "💻",
    "Ropa y Calzado": "👕", "Entretenimiento": "🎮", "Hogar": "🏠",
    "Finanzas": "🏦", "Transferencias": "🔁", "Ingresos": "💰", "Otros": "📦",
}

CATEGORY_COLORS = {
    "Alimentación": "#27ae60", "Transporte": "#2980b9", "Servicios": "#f39c12",
    "Salud": "#e74c3c", "Educación": "#16a085", "Tecnología": "#2471a3",
    "Ropa y Calzado": "#8e44ad", "Entretenimiento": "#d35400", "Hogar": "#e67e22",
    "Finanzas": "#1abc9c", "Transferencias": "#17a589", "Ingresos": "#27ae60",
    "Otros": "#95a5a6",
}


def _load_config() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _fmt(amount: float) -> str:
    return f"${amount:,.0f}".replace(",", ".")


def _bar(pct: float, max_width: int = 160) -> str:
    w = max(2, int(pct / 100 * max_width))
    return f'<div style="background:#e74c3c; height:8px; width:{w}px; border-radius:4px; max-width:100%;"></div>'


def _alerts_html(summary: MonthlySummary, alerts: dict) -> str:
    triggered = []
    for cat, limit in alerts.items():
        spent = summary.by_category.get(cat, 0)
        if spent > limit:
            pct_over = int((spent / limit - 1) * 100)
            icon = CATEGORY_ICONS.get(cat, "📦")
            triggered.append((icon, cat, spent, limit, pct_over))

    if not triggered:
        return ""

    rows = ""
    for icon, cat, spent, limit, pct_over in triggered:
        rows += f"""
        <tr>
          <td style="padding:8px 12px;">{icon} <strong>{cat}</strong></td>
          <td style="padding:8px 12px; text-align:right; color:#e74c3c; font-weight:bold;">{_fmt(spent)}</td>
          <td style="padding:8px 12px; text-align:right; color:#888;">límite {_fmt(limit)}</td>
          <td style="padding:8px 12px; text-align:right;">
            <span style="background:#fdecea; color:#e74c3c; padding:2px 8px;
                         border-radius:12px; font-size:11px; font-weight:bold;">
              +{pct_over}%
            </span>
          </td>
        </tr>"""

    return f"""
    <div style="padding:0 24px 24px;">
      <div style="background:#fef9e7; border-left:4px solid #f39c12; border-radius:6px; padding:4px 0;">
        <h2 style="font-size:14px; color:#e67e22; padding:10px 16px 4px; margin:0;">
          ⚠️ Alertas de gasto
        </h2>
        <table style="width:100%; border-collapse:collapse; font-size:13px;">
          {rows}
        </table>
      </div>
    </div>"""


def _top5_html(txns: List[Transaction]) -> str:
    expenses = sorted([t for t in txns if t.is_expense], key=lambda t: t.amount)[:5]
    if not expenses:
        return ""

    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    rows = ""
    for i, t in enumerate(expenses):
        icon = CATEGORY_ICONS.get(t.category, "📦")
        rows += f"""
        <tr style="background:{'#fff' if i%2==0 else '#fafafa'};">
          <td style="padding:7px 10px; text-align:center;">{medals[i]}</td>
          <td style="padding:7px 10px; color:#888; font-size:12px;">{t.date}</td>
          <td style="padding:7px 10px; font-size:12px;">{t.description[:42]}</td>
          <td style="padding:7px 10px; font-size:12px;">{icon} {t.category}</td>
          <td style="padding:7px 10px; text-align:right; color:#e74c3c;
                     font-weight:bold; font-size:13px;">{_fmt(t.abs_amount)}</td>
        </tr>"""

    return f"""
    <div style="padding:0 24px 24px;">
      <h2 style="font-size:15px; color:#333; border-bottom:2px solid #f0f0f0; padding-bottom:8px; margin-bottom:0;">
        🔝 Top 5 gastos del mes
      </h2>
      <table style="width:100%; border-collapse:collapse;">
        <tr style="background:#f5f5f5; font-size:11px; color:#888;">
          <th style="padding:6px 10px; width:36px;"></th>
          <th style="padding:6px 10px; text-align:left;">Fecha</th>
          <th style="padding:6px 10px; text-align:left;">Descripción</th>
          <th style="padding:6px 10px; text-align:left;">Categoría</th>
          <th style="padding:6px 10px; text-align:right;">Monto</th>
        </tr>
        {rows}
      </table>
    </div>"""


def _prediction_html(txns: List[Transaction], summary: MonthlySummary) -> str:
    today = date.today()
    expenses = [t for t in txns if t.is_expense and t.date.month == today.month and t.date.year == today.year]

    if not expenses:
        return ""

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_elapsed  = today.day
    days_left     = days_in_month - days_elapsed
    spent         = abs(sum(t.amount for t in expenses))
    daily_avg     = spent / days_elapsed
    projected     = daily_avg * days_in_month
    income        = sum(t.amount for t in txns if t.is_income)
    proj_balance  = income - projected
    bal_color     = "#27ae60" if proj_balance >= 0 else "#e74c3c"
    pct_done      = int(days_elapsed / days_in_month * 100)

    return f"""
    <div style="padding:0 24px 24px;">
      <h2 style="font-size:15px; color:#333; border-bottom:2px solid #f0f0f0; padding-bottom:8px; margin-bottom:12px;">
        🔮 Proyección del mes
      </h2>
      <div style="background:#f8f9fa; border-radius:8px; padding:16px;">
        <!-- Progress bar -->
        <div style="margin-bottom:12px;">
          <div style="display:flex; justify-content:space-between; font-size:11px; color:#888; margin-bottom:4px;">
            <span>Día {days_elapsed} de {days_in_month}</span>
            <span>{days_left} días restantes</span>
          </div>
          <div style="background:#dee2e6; border-radius:4px; height:8px;">
            <div style="background:#2980b9; width:{pct_done}%; height:8px; border-radius:4px;"></div>
          </div>
        </div>
        <!-- Stats -->
        <table style="width:100%; font-size:13px; border-collapse:collapse;">
          <tr>
            <td style="padding:4px 0; color:#555;">💸 Gastado hasta hoy</td>
            <td style="padding:4px 0; text-align:right; font-weight:bold; color:#e74c3c;">{_fmt(spent)}</td>
          </tr>
          <tr>
            <td style="padding:4px 0; color:#555;">📊 Promedio diario</td>
            <td style="padding:4px 0; text-align:right; color:#888;">{_fmt(daily_avg)}/día</td>
          </tr>
          <tr>
            <td style="padding:4px 0; color:#555;">🔮 Proyección total mes</td>
            <td style="padding:4px 0; text-align:right; font-weight:bold; color:#e74c3c;">{_fmt(projected)}</td>
          </tr>
          <tr style="border-top:1px solid #dee2e6;">
            <td style="padding:8px 0 4px; color:#555;">⚖️ Balance proyectado</td>
            <td style="padding:8px 0 4px; text-align:right; font-weight:bold; color:{bal_color};">{_fmt(proj_balance)}</td>
          </tr>
        </table>
      </div>
    </div>"""


def build_html(summary: MonthlySummary, txns: List[Transaction]) -> str:
    cfg     = _load_config()
    alerts  = cfg.get("alerts", {})

    bal_color = "#27ae60" if summary.balance >= 0 else "#e74c3c"
    bal_icon  = "📈" if summary.balance >= 0 else "📉"

    # ── Categorías con barra visual
    cat_rows = ""
    max_val = max(summary.by_category.values()) if summary.by_category else 1
    for cat, amount in summary.by_category.items():
        pct       = (amount / summary.total_expenses * 100) if summary.total_expenses else 0
        bar_w     = max(2, int(amount / max_val * 160))
        icon      = CATEGORY_ICONS.get(cat, "📦")
        bar_color = CATEGORY_COLORS.get(cat, "#e74c3c")
        cat_rows += f"""
        <tr>
          <td style="padding:7px 12px; white-space:nowrap;">{icon} {cat}</td>
          <td style="padding:7px 12px; text-align:right; font-weight:bold; white-space:nowrap;">{_fmt(amount)}</td>
          <td style="padding:7px 12px; text-align:right; color:#888; white-space:nowrap;">{pct:.1f}%</td>
          <td style="padding:7px 16px 7px 4px;">
            <div style="background:{bar_color}; height:8px; width:{bar_w}px;
                        border-radius:4px; max-width:160px;"></div>
          </td>
        </tr>"""

    # ── Últimos movimientos (20)
    txn_rows = ""
    for i, t in enumerate(txns[:20]):
        color = "#27ae60" if t.is_income else "#e74c3c"
        sign  = "+" if t.is_income else "−"
        icon  = CATEGORY_ICONS.get(t.category, "📦")
        bg    = "#fff" if i % 2 == 0 else "#fafafa"
        txn_rows += f"""
        <tr style="background:{bg};">
          <td style="padding:6px 10px; color:#888; font-size:12px; white-space:nowrap;">{t.date}</td>
          <td style="padding:6px 10px; font-size:12px;">{t.description[:44]}</td>
          <td style="padding:6px 10px; font-size:12px; white-space:nowrap;">{icon} {t.category}</td>
          <td style="padding:6px 10px; text-align:right; color:{color};
                     font-weight:bold; font-size:13px; white-space:nowrap;">
            {sign}{_fmt(t.abs_amount)}
          </td>
        </tr>"""

    alerts_block     = _alerts_html(summary, alerts)
    top5_block       = _top5_html(txns)
    prediction_block = _prediction_html(txns, summary)

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
</head>
<body style="font-family:'Segoe UI',Arial,sans-serif; background:#f0f2f5; margin:0; padding:24px 8px;">
<div style="max-width:660px; margin:0 auto; background:#fff; border-radius:14px;
            box-shadow:0 4px 20px rgba(0,0,0,0.10); overflow:hidden;">

  <!-- ── Header ── -->
  <div style="background:linear-gradient(135deg,#1a1a2e 0%,#16213e 60%,#0f3460 100%);
              padding:36px 32px; text-align:center;">
    <div style="font-size:36px; margin-bottom:8px;">💰</div>
    <h1 style="color:#fff; margin:0; font-size:22px; font-weight:700; letter-spacing:0.5px;">
      Reporte Financiero
    </h1>
    <p style="color:#a0aec0; margin:6px 0 0; font-size:14px;">{summary.month_label}</p>
  </div>

  <!-- ── KPIs ── -->
  <div style="padding:24px; background:#f8f9fa; border-bottom:1px solid #eee;">
    <table style="width:100%; border-collapse:separate; border-spacing:10px;">
      <tr>
        <td style="background:#fff; border-radius:10px; padding:16px; text-align:center;
                   border-top:3px solid #27ae60; box-shadow:0 1px 6px rgba(0,0,0,0.06);">
          <div style="font-size:11px; color:#888; font-weight:600; letter-spacing:1px; margin-bottom:6px;">INGRESOS</div>
          <div style="font-size:20px; font-weight:700; color:#27ae60;">{_fmt(summary.total_income)}</div>
        </td>
        <td style="background:#fff; border-radius:10px; padding:16px; text-align:center;
                   border-top:3px solid #e74c3c; box-shadow:0 1px 6px rgba(0,0,0,0.06);">
          <div style="font-size:11px; color:#888; font-weight:600; letter-spacing:1px; margin-bottom:6px;">GASTOS</div>
          <div style="font-size:20px; font-weight:700; color:#e74c3c;">{_fmt(summary.total_expenses)}</div>
        </td>
        <td style="background:#fff; border-radius:10px; padding:16px; text-align:center;
                   border-top:3px solid {bal_color}; box-shadow:0 1px 6px rgba(0,0,0,0.06);">
          <div style="font-size:11px; color:#888; font-weight:600; letter-spacing:1px; margin-bottom:6px;">BALANCE</div>
          <div style="font-size:20px; font-weight:700; color:{bal_color};">{bal_icon} {_fmt(summary.balance)}</div>
        </td>
        <td style="background:#fff; border-radius:10px; padding:16px; text-align:center;
                   border-top:3px solid #2980b9; box-shadow:0 1px 6px rgba(0,0,0,0.06);">
          <div style="font-size:11px; color:#888; font-weight:600; letter-spacing:1px; margin-bottom:6px;">MOVIMIENTOS</div>
          <div style="font-size:20px; font-weight:700; color:#2980b9;">{summary.transaction_count}</div>
        </td>
      </tr>
    </table>
  </div>

  <!-- ── Alertas ── -->
  {alerts_block}

  <!-- ── Categorías ── -->
  <div style="padding:24px 24px 8px;">
    <h2 style="font-size:15px; color:#1a1a2e; border-bottom:2px solid #f0f0f0;
               padding-bottom:10px; margin-top:0; font-weight:700;">
      📊 Gastos por Categoría
    </h2>
    <table style="width:100%; border-collapse:collapse; font-size:13px;">
      <tr style="background:#f5f5f5; font-size:11px; color:#888;">
        <th style="padding:7px 12px; text-align:left; font-weight:600;">Categoría</th>
        <th style="padding:7px 12px; text-align:right; font-weight:600;">Monto</th>
        <th style="padding:7px 12px; text-align:right; font-weight:600;">%</th>
        <th style="padding:7px 16px 7px 4px;"></th>
      </tr>
      {cat_rows}
    </table>
  </div>

  <!-- ── Top 5 ── -->
  {top5_block}

  <!-- ── Proyección ── -->
  {prediction_block}

  <!-- ── Últimos movimientos ── -->
  <div style="padding:0 24px 24px;">
    <h2 style="font-size:15px; color:#1a1a2e; border-bottom:2px solid #f0f0f0;
               padding-bottom:10px; font-weight:700;">
      📋 Últimos movimientos
    </h2>
    <table style="width:100%; border-collapse:collapse;">
      <tr style="background:#f5f5f5; font-size:11px; color:#888;">
        <th style="padding:6px 10px; text-align:left; font-weight:600;">Fecha</th>
        <th style="padding:6px 10px; text-align:left; font-weight:600;">Descripción</th>
        <th style="padding:6px 10px; text-align:left; font-weight:600;">Categoría</th>
        <th style="padding:6px 10px; text-align:right; font-weight:600;">Monto</th>
      </tr>
      {txn_rows}
    </table>
  </div>

  <!-- ── Footer ── -->
  <div style="background:#1a1a2e; padding:20px; text-align:center;">
    <p style="color:#a0aec0; margin:0; font-size:11px;">
      Generado por <strong style="color:#fff;">Finanzas CLI</strong> ·
      {summary.transaction_count} transacciones · {summary.month_label}
    </p>
  </div>

</div>
</body>
</html>"""


def send_weekly_report(summary: MonthlySummary, txns: List[Transaction]) -> bool:
    cfg = _load_config().get("email", {})

    if not cfg.get("enabled"):
        return False

    sender     = cfg["sender"]
    password   = cfg["password"]
    recipients = cfg.get("recipients", [sender])

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"💰 Reporte Financiero — {summary.month_label}"
    msg["From"]    = sender
    msg["To"]      = ", ".join(recipients)

    text = (
        f"Reporte Financiero — {summary.month_label}\n"
        f"Ingresos: {_fmt(summary.total_income)}\n"
        f"Gastos:   {_fmt(summary.total_expenses)}\n"
        f"Balance:  {_fmt(summary.balance)}\n"
    )

    msg.attach(MIMEText(text, "plain"))
    msg.attach(MIMEText(build_html(summary, txns), "html"))

    try:
        with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"]) as server:
            server.starttls()
            server.login(sender, password)
            server.sendmail(sender, recipients, msg.as_string())
        return True
    except Exception as e:
        raise RuntimeError(f"Error enviando email: {e}")
