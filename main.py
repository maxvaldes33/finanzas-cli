#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════╗
║         💰  FINANZAS CLI  v1.0               ║
║   Gestión de gastos personales en terminal   ║
╚══════════════════════════════════════════════╝

Comandos principales:
  import   — Importar CSV bancario
  report   — Dashboard del mes
  compare  — Comparar meses
  category — Gestionar categorías
  override — Agregar regla de categorización
  stats    — Estado de la base de datos
  email    — Enviar resumen por email ahora
  schedule — Iniciar scheduler semanal
"""
import sys
from pathlib import Path

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).parent))

import typer
import pandas as pd
from datetime import date
from typing import Optional, List
from rich.console import Console
from rich.prompt import Prompt, Confirm

app = typer.Typer(
    name="finanzas",
    help="💰 Finanzas CLI — Gestión de gastos personales en terminal",
    add_completion=False,
    rich_markup_mode="rich",
)
console = Console()


# ── Bootstrap ───────────────────────────────────────────────────────────────

def _bootstrap():
    from db import init_db
    init_db()

_bootstrap()


# ── import ───────────────────────────────────────────────────────────────────

@app.command("import", help="📥 Importar transacciones desde un CSV bancario")
def cmd_import(
    filepath: Path = typer.Argument(..., help="Ruta al archivo CSV del banco"),
    encoding: str = typer.Option("utf-8", help="Encoding del archivo (utf-8, latin-1, cp1252)"),
    separator: str = typer.Option(",", help="Separador de columnas (coma, punto y coma, tab)"),
    skip_rows: int = typer.Option(0, help="Filas a saltar al inicio (encabezados extra)"),
    preview: bool = typer.Option(False, "--preview", help="Solo mostrar columnas sin importar"),
):
    from parsers import detect_and_parse
    from db import insert_transactions, log_import
    from reporter import print_import_result

    if not filepath.exists():
        console.print(f"[red]❌ Archivo no encontrado: {filepath}[/red]")
        raise typer.Exit(1)

    is_excel = filepath.suffix.lower() in (".xlsx", ".xls")
    is_pdf   = filepath.suffix.lower() == ".pdf"
    df = None
    used_encoding = "excel" if is_excel else ("pdf" if is_pdf else encoding)

    # ── PDF ──────────────────────────────────────────────────────────────────
    if is_pdf:
        from parsers.pdf_parser import pdf_parser
        with console.status("[cyan]Leyendo PDF...[/cyan]"):
            result = pdf_parser.parse_pdf(str(filepath), filepath.name)

        if preview:
            console.print(f"\n[cyan]Banco detectado:[/cyan] {result.bank_detected}")
            console.print(f"[cyan]Filas encontradas:[/cyan] {result.rows_read}")
            if result.transactions:
                console.print("\n[dim]Primeras 5 transacciones:[/dim]")
                for t in result.transactions[:5]:
                    console.print(f"  {t.date}  {'+'if t.amount>0 else '-'}${abs(t.amount):,.0f}  {t.description[:50]}")
            return

        if not result.transactions:
            console.print("[yellow]⚠️  No se extrajeron transacciones del PDF.[/yellow]")
            for e in result.errors[:5]:
                console.print(f"  [dim red]{e}[/dim red]")
            raise typer.Exit(1)

        from db import insert_transactions, log_import
        from reporter import print_import_result
        inserted, dupes = insert_transactions(result.transactions)
        log_import(filepath.name, result.bank_detected, inserted, dupes)
        print_import_result(inserted, dupes, result.bank_detected, result.errors)
        return

    # ── Excel ─────────────────────────────────────────────────────────────────
    if is_excel:
        try:
            # Read without header so institutional-format files (Santander) parse correctly
            df = pd.read_excel(filepath, header=None, skiprows=skip_rows)
            df.columns = range(len(df.columns))
        except Exception as e:
            console.print(f"[red]❌ No se pudo leer el Excel: {e}[/red]")
            raise typer.Exit(1)
    else:
        encodings_to_try = [encoding, "utf-8", "latin-1", "cp1252", "utf-8-sig"]
        for enc in encodings_to_try:
            try:
                sep = "\t" if separator.lower() in ("tab", "\\t") else separator
                df = pd.read_csv(
                    filepath,
                    encoding=enc,
                    sep=sep,
                    skiprows=skip_rows,
                    thousands=".",
                    on_bad_lines="skip",
                )
                df = df.dropna(how="all").dropna(axis=1, how="all")
                df.columns = [str(c).strip() for c in df.columns]
                used_encoding = enc
                break
            except Exception:
                continue

    if df is None or df.empty:
        console.print("[red]❌ No se pudo leer el archivo. Verifica encoding y separador.[/red]")
        raise typer.Exit(1)

    if preview:
        console.print(f"\n[cyan]Columnas detectadas ({used_encoding}):[/cyan]")
        for c in df.columns:
            console.print(f"  • [bold]{c}[/bold]  [dim](muestra: {str(df[c].iloc[0])[:40]})[/dim]")
        console.print(f"\n[dim]Total filas: {len(df)}[/dim]")
        return

    result = detect_and_parse(df, str(filepath.name))

    if not result.transactions:
        console.print(f"[yellow]⚠️  No se extrajeron transacciones.[/yellow]")
        for e in result.errors[:5]:
            console.print(f"  [dim red]{e}[/dim red]")
        raise typer.Exit(1)

    inserted, dupes = insert_transactions(result.transactions)
    log_import(filepath.name, result.bank_detected, inserted, dupes)
    print_import_result(inserted, dupes, result.bank_detected, result.errors)


# ── report ───────────────────────────────────────────────────────────────────

@app.command("report", help="📊 Mostrar dashboard del mes")
def cmd_report(
    month: Optional[str] = typer.Option(
        None, "--month", "-m",
        help="Mes a mostrar (formato: YYYY-MM). Default: mes actual"
    ),
    top: int = typer.Option(20, "--top", help="Cantidad de transacciones recientes a mostrar"),
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Filtrar por categoría"),
):
    from db import get_monthly_summary, get_transactions, get_available_months
    from reporter import print_dashboard

    if month:
        try:
            y, m = map(int, month.split("-"))
        except ValueError:
            console.print("[red]Formato inválido. Usa YYYY-MM (ej: 2026-05)[/red]")
            raise typer.Exit(1)
        summary = get_monthly_summary(y, m)
        if summary.transaction_count == 0:
            console.print(f"[yellow]Sin datos para {y}-{m:02d}.[/yellow]")
            raise typer.Exit(0)
    else:
        today = date.today()
        y, m = today.year, today.month
        summary = get_monthly_summary(y, m)

        if summary.transaction_count == 0:
            available = get_available_months()
            if not available:
                console.print("[yellow]Sin datos. Importa una cartola con:[/yellow]")
                console.print("  [dim]python3 main.py import archivo.xlsx[/dim]")
                raise typer.Exit(0)

            # Fallback al último mes con datos
            y, m = available[0]
            summary = get_monthly_summary(y, m)
            today = date.today()
            MONTHS_ES = ["","Enero","Febrero","Marzo","Abril","Mayo","Junio",
                         "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
            console.print(
                f"\n[dim]💡 No hay datos para {MONTHS_ES[today.month]} {today.year} — "
                f"mostrando último mes disponible: [bold]{MONTHS_ES[m]} {y}[/bold][/dim]"
            )
            console.print(
                f"[dim]   Cuando tengas la cartola de {MONTHS_ES[today.month]}, "
                f"impórtala con: python3 main.py import archivo.xlsx[/dim]\n"
            )

    txns = get_transactions(year=y, month=m, category=category)
    print_dashboard(summary, txns[:top])


# ── compare ──────────────────────────────────────────────────────────────────

@app.command("compare", help="📅 Comparar varios meses")
def cmd_compare(
    months: int = typer.Option(6, "--months", "-n", help="Cantidad de meses a comparar"),
):
    from db import get_available_months, get_monthly_summary
    from reporter import print_monthly_comparison

    available = get_available_months()
    if not available:
        console.print("[yellow]Sin datos. Importa un CSV primero.[/yellow]")
        raise typer.Exit(0)

    to_show = available[:months]
    summaries = [get_monthly_summary(y, m) for y, m in to_show]
    summaries.reverse()
    print_monthly_comparison(summaries)


# ── category ─────────────────────────────────────────────────────────────────

@app.command("category", help="🏷️  Ver categorías disponibles")
def cmd_category():
    from categorizer import get_categories
    from reporter import print_categories_table
    print_categories_table(get_categories())


# ── override ─────────────────────────────────────────────────────────────────

@app.command("override", help="✏️  Agregar regla de categorización personalizada")
def cmd_override(
    pattern: Optional[str] = typer.Argument(None, help="Texto a buscar en descripción"),
    category: Optional[str] = typer.Argument(None, help="Categoría a asignar"),
):
    from db import add_override, get_overrides
    from categorizer import get_categories

    if not pattern:
        pattern = Prompt.ask("[cyan]Texto a buscar en descripción[/cyan]")
    if not category:
        cats = list(get_categories().keys())
        console.print("\n[bold]Categorías disponibles:[/bold]")
        for i, c in enumerate(cats, 1):
            console.print(f"  {i:2}. {c}")
        idx = Prompt.ask("[cyan]Número de categoría[/cyan]")
        try:
            category = cats[int(idx) - 1]
        except (ValueError, IndexError):
            console.print("[red]Número inválido.[/red]")
            raise typer.Exit(1)

    add_override(pattern.lower(), category)
    console.print(f"[green]✅ Regla guardada: '{pattern}' → {category}[/green]")

    # Offer to re-categorize existing transactions
    if Confirm.ask("¿Re-categorizar transacciones existentes con esta regla?"):
        from db import get_conn
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT id FROM transactions WHERE LOWER(description) LIKE ?",
                (f"%{pattern.lower()}%",)
            ).fetchall()
            for row in rows:
                conn.execute(
                    "UPDATE transactions SET category = ? WHERE id = ?",
                    (category, row["id"])
                )
        console.print(f"[green]✅ {len(rows)} transacciones actualizadas.[/green]")


# ── reset ────────────────────────────────────────────────────────────────────

@app.command("reset", help="🗑️  Limpiar la base de datos")
def cmd_reset(
    all_data: bool = typer.Option(False, "--all", help="Borrar TODO (transacciones + reglas)"),
    month: Optional[str] = typer.Option(None, "--month", "-m", help="Borrar solo un mes (YYYY-MM)"),
    bank: Optional[str] = typer.Option(None, "--bank", "-b", help="Borrar solo un banco"),
    confirm: bool = typer.Option(False, "--yes", "-y", help="Confirmar sin preguntar"),
):
    from db import get_conn, get_stats

    stats = get_stats()
    if stats["total_transactions"] == 0:
        console.print("[yellow]La base de datos ya está vacía.[/yellow]")
        raise typer.Exit(0)

    # Construir descripción de lo que se va a borrar
    if month:
        try:
            y, m = map(int, month.split("-"))
        except ValueError:
            console.print("[red]Formato inválido. Usa YYYY-MM[/red]")
            raise typer.Exit(1)
        scope = f"transacciones de [bold]{month}[/bold]"
    elif bank:
        scope = f"transacciones del banco [bold]{bank}[/bold]"
    elif all_data:
        scope = "[bold red]TODOS los datos[/bold red] (transacciones + reglas personalizadas)"
    else:
        scope = "[bold]todas las transacciones[/bold] (se conservan las reglas personalizadas)"

    console.print(f"\n[yellow]⚠️  Se borrarán {scope}.[/yellow]")
    console.print(f"[dim]Transacciones actuales en DB: {stats['total_transactions']}[/dim]\n")

    if not confirm:
        ok = Confirm.ask("[red]¿Confirmas?[/red]")
        if not ok:
            console.print("[dim]Cancelado.[/dim]")
            raise typer.Exit(0)

    with get_conn() as conn:
        if month:
            start = f"{y}-{m:02d}-01"
            end_m = m + 1 if m < 12 else 1
            end_y = y if m < 12 else y + 1
            end = f"{end_y}-{end_m:02d}-01"
            n = conn.execute(
                "DELETE FROM transactions WHERE date >= ? AND date < ?", (start, end)
            ).rowcount
        elif bank:
            n = conn.execute(
                "DELETE FROM transactions WHERE bank = ?", (bank,)
            ).rowcount
        elif all_data:
            n = conn.execute("DELETE FROM transactions").rowcount
            conn.execute("DELETE FROM category_overrides")
            conn.execute("DELETE FROM import_log")
        else:
            n = conn.execute("DELETE FROM transactions").rowcount

    console.print(f"[green]✅ {n} transacciones eliminadas.[/green]")
    if all_data:
        console.print("[green]✅ Reglas y log de imports también eliminados.[/green]")


# ── recategorize ──────────────────────────────────────────────────────────────

@app.command("recategorize", help="🔄 Re-categorizar todas las transacciones con las reglas actuales")
def cmd_recategorize(
    confirm: bool = typer.Option(False, "--yes", "-y", help="Confirmar sin preguntar"),
):
    from db import get_conn, get_overrides, get_stats
    from categorizer import categorize, reload_config

    stats = get_stats()
    if stats["total_transactions"] == 0:
        console.print("[yellow]No hay transacciones.[/yellow]")
        raise typer.Exit(0)

    console.print(f"\n[cyan]Re-categorizará {stats['total_transactions']} transacciones con las reglas actuales del config.yaml.[/cyan]\n")

    if not confirm:
        ok = Confirm.ask("¿Continuar?")
        if not ok:
            console.print("[dim]Cancelado.[/dim]")
            raise typer.Exit(0)

    reload_config()
    overrides = get_overrides()

    with get_conn() as conn:
        rows = conn.execute("SELECT id, description FROM transactions").fetchall()
        updated = 0
        for row in rows:
            new_cat = categorize(row["description"], overrides)
            conn.execute(
                "UPDATE transactions SET category = ? WHERE id = ?",
                (new_cat, row["id"])
            )
            updated += 1

    console.print(f"[green]✅ {updated} transacciones re-categorizadas.[/green]")


# ── list ─────────────────────────────────────────────────────────────────────

@app.command("list", help="📋 Listar transacciones con filtros")
def cmd_list(
    month: Optional[str] = typer.Option(None, "--month", "-m", help="YYYY-MM"),
    category: Optional[str] = typer.Option(None, "--category", "-c"),
    bank: Optional[str] = typer.Option(None, "--bank", "-b"),
    limit: int = typer.Option(50, "--limit", "-n"),
    expenses_only: bool = typer.Option(False, "--expenses", help="Solo gastos"),
    income_only: bool = typer.Option(False, "--income", help="Solo ingresos"),
):
    from db import get_transactions
    from reporter import _print_recent_transactions, console

    y, m = None, None
    if month:
        try:
            y, m = map(int, month.split("-"))
        except ValueError:
            console.print("[red]Formato inválido. Usa YYYY-MM[/red]")
            raise typer.Exit(1)

    txns = get_transactions(year=y, month=m, category=category, bank=bank, limit=limit * 2)

    if expenses_only:
        txns = [t for t in txns if t.is_expense]
    if income_only:
        txns = [t for t in txns if t.is_income]

    txns = txns[:limit]
    if not txns:
        console.print("[yellow]Sin transacciones con esos filtros.[/yellow]")
        raise typer.Exit(0)

    _print_recent_transactions(txns)
    console.print(f"\n[dim]Mostrando {len(txns)} transacciones[/dim]")


# ── stats ─────────────────────────────────────────────────────────────────────

@app.command("stats", help="📈 Estado general de la base de datos")
def cmd_stats():
    from db import get_stats
    from reporter import print_stats
    print_stats(get_stats())


# ── email ─────────────────────────────────────────────────────────────────────

@app.command("email", help="📧 Enviar resumen por email ahora")
def cmd_email(
    month: Optional[str] = typer.Option(None, "--month", "-m", help="YYYY-MM"),
):
    from db import get_monthly_summary, get_transactions, get_available_months
    from emailer import send_weekly_report

    if month:
        try:
            y, m = map(int, month.split("-"))
        except ValueError:
            console.print("[red]Formato inválido. Usa YYYY-MM[/red]")
            raise typer.Exit(1)
    else:
        today = date.today()
        y, m = today.year, today.month
        # Si no hay datos del mes actual, usar el último mes disponible
        summary_check = get_monthly_summary(y, m)
        if summary_check.transaction_count == 0:
            available = get_available_months()
            if not available:
                console.print("[yellow]Sin datos. Importa una cartola primero.[/yellow]")
                raise typer.Exit(0)
            y, m = available[0]
            MONTHS_ES = ["","Enero","Febrero","Marzo","Abril","Mayo","Junio",
                         "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
            console.print(
                f"[dim]💡 Sin datos para {MONTHS_ES[today.month]} {today.year} — "
                f"enviando último mes disponible: [bold]{MONTHS_ES[m]} {y}[/bold][/dim]"
            )

    summary = get_monthly_summary(y, m)
    txns = get_transactions(year=y, month=m)

    with console.status("[cyan]Enviando email...[/cyan]"):
        try:
            sent = send_weekly_report(summary, txns)
            if sent:
                console.print("[green]✅ Email enviado correctamente.[/green]")
            else:
                console.print("[yellow]Email deshabilitado. Actívalo en config.yaml[/yellow]")
        except Exception as e:
            console.print(f"[red]❌ Error: {e}[/red]")


# ── schedule ──────────────────────────────────────────────────────────────────

@app.command("schedule", help="⏰ Iniciar scheduler de envío semanal")
def cmd_schedule():
    from scheduler import start
    start()


# ── demo ─────────────────────────────────────────────────────────────────────

@app.command("demo", help="🎭 Generar datos de demo y mostrar dashboard")
def cmd_demo():
    """Genera transacciones ficticias para probar la app sin un CSV real."""
    import random
    from datetime import timedelta
    from db import insert_transactions
    from models import Transaction
    from reporter import print_dashboard
    from db import get_monthly_summary, get_transactions

    today = date.today()
    y, m = today.year, today.month

    sample_transactions = [
        ("Jumbo Las Condes", -45000, "Alimentación"),
        ("Uber viaje", -8500, "Transporte"),
        ("ENEL electricidad", -32000, "Servicios"),
        ("Sueldo empresa", 1850000, "Ingresos"),
        ("Farmacia Salcobrand", -15000, "Salud"),
        ("Netflix", -9900, "Servicios"),
        ("Copec bencina", -55000, "Transporte"),
        ("Movistar internet", -29990, "Servicios"),
        ("Lider supermercado", -67000, "Alimentación"),
        ("Starbucks", -4800, "Alimentación"),
        ("Falabella ropa", -89000, "Ropa y Calzado"),
        ("Clínica Las Condes", -45000, "Salud"),
        ("Honorarios freelance", 250000, "Ingresos"),
        ("Pizza Hut", -12500, "Alimentación"),
        ("Metro BIP recarga", -10000, "Transporte"),
        ("Arriendo depto", -450000, "Hogar"),
        ("Spotify premium", -5900, "Servicios"),
        ("Udemy curso Python", -22000, "Educación"),
        ("Gastos comunes", -85000, "Hogar"),
        ("Rappi comida", -18000, "Alimentación"),
        ("Seguro automotriz", -38000, "Finanzas"),
        ("McDonald's", -9500, "Alimentación"),
        ("Cine Hoyts", -8900, "Entretenimiento"),
        ("H&M vestuario", -42000, "Ropa y Calzado"),
        ("Farmacia Cruz Verde", -8500, "Salud"),
    ]

    txns = []
    for desc, amount, cat in sample_transactions:
        day_offset = random.randint(0, 27)
        txn_date = date(y, m, 1) + timedelta(days=day_offset)
        if txn_date > today:
            txn_date = today
        txns.append(Transaction(
            date=txn_date,
            description=desc,
            raw_description=desc,
            amount=amount,
            category=cat,
            bank="Demo Bank",
            source_file="demo",
        ))

    inserted, dupes = insert_transactions(txns)
    console.print(f"[green]✅ {inserted} transacciones demo insertadas[/green]")

    summary = get_monthly_summary(y, m)
    all_txns = get_transactions(year=y, month=m)
    print_dashboard(summary, all_txns)


# ── annual ───────────────────────────────────────────────────────────────────

@app.command("annual", help="📅 Resumen anual con totales y promedio mensual")
def cmd_annual(
    year: int = typer.Option(date.today().year, "--year", "-y", help="Año a mostrar"),
):
    from db import get_available_months, get_monthly_summary
    from reporter import print_monthly_comparison, console
    from rich.rule import Rule
    from rich.panel import Panel
    from rich.align import Align
    from rich import box
    from rich.table import Table

    months_with_data = [(y, m) for y, m in get_available_months() if y == year]
    if not months_with_data:
        console.print(f"[yellow]Sin datos para {year}.[/yellow]")
        raise typer.Exit(0)

    summaries = [get_monthly_summary(y, m) for y, m in reversed(months_with_data)]

    total_income   = sum(s.total_income   for s in summaries)
    total_expenses = sum(s.total_expenses for s in summaries)
    total_balance  = sum(s.balance        for s in summaries)
    n = len(summaries)

    console.print()
    console.print(Rule(f"[bold cyan]📅 Resumen Anual {year}[/bold cyan]", style="cyan"))
    console.print()

    bal_color = "green" if total_balance >= 0 else "red"
    from reporter import _fmt
    console.print(Panel(
        f"  💰 Ingresos totales:  [bold green]{_fmt(total_income)}[/bold green]\n"
        f"  💸 Gastos totales:    [bold red]{_fmt(total_expenses)}[/bold red]\n"
        f"  ⚖️  Balance anual:     [bold {bal_color}]{_fmt(total_balance)}[/bold {bal_color}]\n"
        f"  📊 Promedio ingresos: [dim]{_fmt(total_income/n)}/mes[/dim]\n"
        f"  📊 Promedio gastos:   [dim]{_fmt(total_expenses/n)}/mes[/dim]\n"
        f"  📋 Meses registrados: [dim]{n}[/dim]",
        title=f"[bold]Año {year}[/bold]",
        border_style="cyan",
    ))
    console.print()

    # Categorías acumuladas del año
    all_cats: dict = {}
    for s in summaries:
        for cat, amt in s.by_category.items():
            all_cats[cat] = all_cats.get(cat, 0) + amt
    all_cats = dict(sorted(all_cats.items(), key=lambda x: x[1], reverse=True))

    from categorizer import get_category_meta
    from rich.rule import Rule as R
    console.print(R("[bold]📊 Gastos acumulados por categoría[/bold]", style="dim"))
    console.print()
    max_val = max(all_cats.values()) if all_cats else 1
    max_label = max(len(c) + 3 for c in all_cats) if all_cats else 20
    for cat, amt in all_cats.items():
        meta = get_category_meta(cat)
        icon  = meta.get("icon", "📦")
        color = meta.get("color", "white")
        bar_len = max(1, int((amt / max_val) * 40))
        label = f"{icon} {cat}".ljust(max_label + 1)
        console.print(f"  [dim]{label}[/dim] [{color}]{'█'*bar_len}[/{color}]  [dim]{_fmt(amt)}[/dim]")

    console.print()
    print_monthly_comparison(summaries)


# ── predict ───────────────────────────────────────────────────────────────────

@app.command("predict", help="🔮 Proyección de gasto para el mes actual")
def cmd_predict():
    from db import get_transactions, get_available_months
    from reporter import _fmt
    from rich.panel import Panel
    from rich.rule import Rule
    import calendar

    today = date.today()
    y, m = today.year, today.month

    txns = get_transactions(year=y, month=m)
    expenses = [t for t in txns if t.is_expense]

    if not expenses:
        # Proyectar desde el último mes disponible
        available = get_available_months()
        if not available:
            console.print("[yellow]Sin datos para proyectar.[/yellow]")
            raise typer.Exit(0)
        y2, m2 = available[0]
        txns2 = get_transactions(year=y2, month=m2)
        avg = abs(sum(t.amount for t in txns2 if t.is_expense))
        MONTHS_ES = ["","Enero","Febrero","Marzo","Abril","Mayo","Junio",
                     "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
        console.print(Panel(
            f"Sin datos para {MONTHS_ES[today.month]} {today.year}.\n"
            f"Basado en {MONTHS_ES[m2]} {y2}: gastaste [red]{_fmt(avg)}[/red]\n"
            f"Si el patrón se repite, este mes gastarías aprox. [bold red]{_fmt(avg)}[/bold red]",
            title="[bold]🔮 Proyección[/bold]", border_style="cyan"
        ))
        raise typer.Exit(0)

    days_in_month = calendar.monthrange(y, m)[1]
    days_elapsed  = today.day
    days_left     = days_in_month - days_elapsed

    spent_so_far  = abs(sum(t.amount for t in expenses))
    daily_avg     = spent_so_far / days_elapsed
    projected     = daily_avg * days_in_month
    remaining_est = daily_avg * days_left

    income_so_far = sum(t.amount for t in txns if t.is_income)
    proj_balance  = income_so_far - projected

    bal_color = "green" if proj_balance >= 0 else "red"
    console.print()
    console.print(Panel(
        f"  📆 Día {days_elapsed} de {days_in_month} ({days_left} días restantes)\n\n"
        f"  💸 Gastado hasta hoy:      [bold red]{_fmt(spent_so_far)}[/bold red]\n"
        f"  📊 Promedio diario:        [dim]{_fmt(daily_avg)}/día[/dim]\n"
        f"  🔮 Proyección total mes:   [bold red]{_fmt(projected)}[/bold red]\n"
        f"  ➡️  Estimado restante:      [dim]{_fmt(remaining_est)}[/dim]\n\n"
        f"  💰 Ingresos registrados:   [bold green]{_fmt(income_so_far)}[/bold green]\n"
        f"  ⚖️  Balance proyectado:     [bold {bal_color}]{_fmt(proj_balance)}[/bold {bal_color}]",
        title="[bold]🔮 Proyección del mes[/bold]",
        border_style="cyan",
    ))

    # Por categoría
    from categorizer import get_category_meta
    cat_spend: dict = {}
    for t in expenses:
        cat_spend[t.category] = cat_spend.get(t.category, 0) + t.abs_amount
    cat_spend = dict(sorted(cat_spend.items(), key=lambda x: x[1], reverse=True))

    from rich.rule import Rule
    console.print()
    console.print(Rule("[bold]Proyección por categoría[/bold]", style="dim"))
    console.print()
    for cat, amt in cat_spend.items():
        proj_cat = (amt / days_elapsed) * days_in_month
        meta  = get_category_meta(cat)
        icon  = meta.get("icon", "📦")
        color = meta.get("color", "white")
        console.print(
            f"  {icon} [{color}]{cat:<18}[/{color}]  "
            f"[dim]hasta hoy: {_fmt(amt)}[/dim]  →  "
            f"[bold]proyectado: {_fmt(proj_cat)}[/bold]"
        )
    console.print()


# ── export ────────────────────────────────────────────────────────────────────

@app.command("export", help="📄 Exportar reporte del mes a PDF")
def cmd_export(
    month: Optional[str] = typer.Option(None, "--month", "-m", help="YYYY-MM"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Ruta del PDF"),
):
    from db import get_monthly_summary, get_transactions, get_available_months
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT

    if month:
        try:
            y, m = map(int, month.split("-"))
        except ValueError:
            console.print("[red]Formato inválido. Usa YYYY-MM[/red]")
            raise typer.Exit(1)
    else:
        today = date.today()
        y, m = today.year, today.month
        summary_check = get_monthly_summary(y, m)
        if summary_check.transaction_count == 0:
            available = get_available_months()
            if not available:
                console.print("[yellow]Sin datos.[/yellow]")
                raise typer.Exit(0)
            y, m = available[0]

    summary = get_monthly_summary(y, m)
    txns    = get_transactions(year=y, month=m)

    MONTHS_ES = ["","Enero","Febrero","Marzo","Abril","Mayo","Junio",
                 "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
    month_label = f"{MONTHS_ES[m]} {y}"

    out_path = output or Path(f"reporte_{y}_{m:02d}.pdf")

    def fmt(n): return f"${n:,.0f}".replace(",", ".")

    doc = SimpleDocTemplate(str(out_path), pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    story  = []

    # ── Header
    title_style = ParagraphStyle("title", fontSize=22, alignment=TA_CENTER,
                                 textColor=colors.HexColor("#1a1a2e"), spaceAfter=4)
    sub_style   = ParagraphStyle("sub",   fontSize=11, alignment=TA_CENTER,
                                 textColor=colors.grey, spaceAfter=16)
    story.append(Paragraph("💰 Reporte Financiero", title_style))
    story.append(Paragraph(month_label, sub_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#dddddd")))
    story.append(Spacer(1, 0.4*cm))

    # ── KPIs
    bal_color = colors.HexColor("#27ae60") if summary.balance >= 0 else colors.HexColor("#e74c3c")
    kpi_data = [
        ["💰 Ingresos", "💸 Gastos", "⚖️ Balance", "📋 Txns"],
        [fmt(summary.total_income), fmt(summary.total_expenses),
         fmt(summary.balance), str(summary.transaction_count)],
    ]
    kpi_table = Table(kpi_data, colWidths=[4*cm]*4)
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0), 10),
        ("FONTNAME",    (0,1), (-1,1), "Helvetica-Bold"),
        ("FONTSIZE",    (0,1), (-1,1), 13),
        ("TEXTCOLOR",   (0,1), (0,1),  colors.HexColor("#27ae60")),
        ("TEXTCOLOR",   (1,1), (1,1),  colors.HexColor("#e74c3c")),
        ("TEXTCOLOR",   (2,1), (2,1),  bal_color),
        ("ALIGN",       (0,0), (-1,-1), "CENTER"),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0,1), (-1,1), [colors.HexColor("#f9f9f9")]),
        ("BOX",         (0,0), (-1,-1), 0.5, colors.HexColor("#dddddd")),
        ("INNERGRID",   (0,0), (-1,-1), 0.5, colors.HexColor("#dddddd")),
        ("TOPPADDING",  (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 0.5*cm))

    # ── Categorías
    story.append(Paragraph("Gastos por Categoría", ParagraphStyle(
        "h2", fontSize=13, textColor=colors.HexColor("#1a1a2e"), spaceBefore=8, spaceAfter=6,
        fontName="Helvetica-Bold")))

    cat_rows = [["Categoría", "Monto", "% del total"]]
    total_exp = summary.total_expenses or 1
    for cat, amt in summary.by_category.items():
        pct = f"{(amt/total_exp)*100:.1f}%"
        cat_rows.append([cat, fmt(amt), pct])

    cat_table = Table(cat_rows, colWidths=[8*cm, 5*cm, 3.6*cm])
    cat_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,-1), 9),
        ("ALIGN",       (1,0), (-1,-1), "RIGHT"),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f5f5f5")]),
        ("BOX",         (0,0), (-1,-1), 0.5, colors.HexColor("#dddddd")),
        ("INNERGRID",   (0,0), (-1,-1), 0.3, colors.HexColor("#eeeeee")),
        ("TOPPADDING",  (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
    ]))
    story.append(cat_table)
    story.append(Spacer(1, 0.5*cm))

    # ── Transacciones
    story.append(Paragraph("Detalle de Movimientos", ParagraphStyle(
        "h2", fontSize=13, textColor=colors.HexColor("#1a1a2e"), spaceBefore=8, spaceAfter=6,
        fontName="Helvetica-Bold")))

    txn_rows = [["Fecha", "Descripción", "Categoría", "Monto"]]
    for t in txns[:40]:
        sign = "+" if t.is_income else "-"
        txn_rows.append([
            str(t.date),
            (t.description[:38] + "…") if len(t.description) > 38 else t.description,
            t.category,
            f"{sign}{fmt(t.abs_amount)}",
        ])

    txn_table = Table(txn_rows, colWidths=[2.5*cm, 7.5*cm, 4*cm, 2.6*cm])
    txn_table.setStyle(TableStyle([
        ("BACKGROUND",   (0,0), (-1,0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR",    (0,0), (-1,0), colors.white),
        ("FONTNAME",     (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",     (0,0), (-1,-1), 8),
        ("ALIGN",        (3,0), (3,-1),  "RIGHT"),
        ("ROWBACKGROUNDS",(0,1),(-1,-1), [colors.white, colors.HexColor("#f9f9f9")]),
        ("BOX",          (0,0), (-1,-1), 0.5, colors.HexColor("#dddddd")),
        ("INNERGRID",    (0,0), (-1,-1), 0.3, colors.HexColor("#eeeeee")),
        ("TOPPADDING",   (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0), (-1,-1), 4),
        ("LEFTPADDING",  (0,0), (-1,-1), 6),
    ]))
    story.append(txn_table)

    doc.build(story)
    console.print(f"[green]✅ PDF exportado: [bold]{out_path}[/bold][/green]")


# ── config-email ─────────────────────────────────────────────────────────────

@app.command("config-email", help="⚙️  Configurar email interactivamente")
def cmd_config_email():
    import yaml

    config_path = Path(__file__).parent / "config.yaml"
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    console.print("\n[bold cyan]⚙️  Configuración de Email[/bold cyan]\n")
    console.print("[dim]Para Gmail: activa 'App Passwords' en tu cuenta Google.[/dim]\n")

    cfg["email"]["sender"] = Prompt.ask("Email remitente", default=cfg["email"].get("sender", ""))
    cfg["email"]["password"] = Prompt.ask("App Password (Gmail)", password=True)
    recipient = Prompt.ask("Email destinatario", default=cfg["email"].get("sender", ""))
    cfg["email"]["recipients"] = [recipient]
    cfg["email"]["enabled"] = True

    with open(config_path, "w") as f:
        yaml.dump(cfg, f, allow_unicode=True, default_flow_style=False)

    console.print("\n[green]✅ Configuración guardada. Usa 'finanzas email' para probar.[/green]")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app()
