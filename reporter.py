from datetime import date
from typing import List, Optional, Dict
import yaml
from pathlib import Path
import plotext as plt
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from rich.text import Text
from rich.rule import Rule
from rich import box
from rich.align import Align
from rich.padding import Padding

from models import Transaction, MonthlySummary
from categorizer import get_category_meta

console = Console()

MONTHS_ES = ["", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
             "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def _fmt(amount: float, currency: str = "CLP") -> str:
    if currency == "CLP":
        return f"${amount:,.0f}".replace(",", ".")
    return f"${amount:,.2f}"


def print_dashboard(summary: MonthlySummary, txns: List[Transaction]) -> None:
    console.print()
    console.print(Rule(f"[bold cyan]💰 Finanzas Personales — {summary.month_label}[/bold cyan]", style="cyan"))
    console.print()

    _print_kpi_cards(summary)
    console.print()

    _print_alerts(summary)

    if summary.by_category:
        _print_category_table(summary)
        console.print()
        _print_bar_chart(summary)
        console.print()

    _print_top5(txns)
    console.print()

    _print_recent_transactions(txns[:20])
    console.print()


def _print_kpi_cards(s: MonthlySummary) -> None:
    balance_color = "green" if s.balance >= 0 else "red"
    balance_icon = "📈" if s.balance >= 0 else "📉"

    cards = [
        Panel(
            Align.center(
                f"[bold green]{_fmt(s.total_income)}[/bold green]\n[dim]ingresos totales[/dim]"
            ),
            title="[bold]💰 Ingresos[/bold]",
            border_style="green",
            expand=True,
        ),
        Panel(
            Align.center(
                f"[bold red]{_fmt(s.total_expenses)}[/bold red]\n[dim]gastos totales[/dim]"
            ),
            title="[bold]💸 Gastos[/bold]",
            border_style="red",
            expand=True,
        ),
        Panel(
            Align.center(
                f"[bold {balance_color}]{balance_icon} {_fmt(s.balance)}[/bold {balance_color}]\n[dim]balance neto[/dim]"
            ),
            title="[bold]⚖️ Balance[/bold]",
            border_style=balance_color,
            expand=True,
        ),
        Panel(
            Align.center(
                f"[bold cyan]{s.transaction_count}[/bold cyan]\n[dim]movimientos[/dim]"
            ),
            title="[bold]📋 Transacciones[/bold]",
            border_style="cyan",
            expand=True,
        ),
    ]
    console.print(Columns(cards, equal=True))


def _print_category_table(s: MonthlySummary) -> None:
    console.print(Rule("[bold]📊 Gastos por Categoría[/bold]", style="dim"))
    console.print()

    table = Table(
        show_header=True,
        header_style="bold white on dark_blue",
        box=box.ROUNDED,
        border_style="dim",
        expand=False,
        min_width=60,
    )
    table.add_column("Categoría", min_width=22)
    table.add_column("Monto", justify="right", min_width=16)
    table.add_column("% del total", justify="right", min_width=12)
    table.add_column("Barra", min_width=20)

    total_exp = s.total_expenses or 1
    max_val = max(s.by_category.values()) if s.by_category else 1

    for cat, amount in s.by_category.items():
        meta = get_category_meta(cat)
        icon = meta.get("icon", "📦")
        color = meta.get("color", "white")
        pct = (amount / total_exp) * 100
        bar_len = int((amount / max_val) * 18)
        bar = f"[{color}]{'█' * bar_len}{'░' * (18 - bar_len)}[/{color}]"

        table.add_row(
            f"{icon} [{color}]{cat}[/{color}]",
            f"[bold]{_fmt(amount)}[/bold]",
            f"[dim]{pct:.1f}%[/dim]",
            bar,
        )

    console.print(Align.center(table))


def _print_bar_chart(s: MonthlySummary) -> None:
    if not s.by_category:
        return

    console.print(Rule("[bold]📈 Distribución visual[/bold]", style="dim"))
    console.print()

    max_val = max(s.by_category.values())
    max_label = max(
        len(f"{get_category_meta(c).get('icon','📦')} {c}") for c in s.by_category
    )
    BAR_WIDTH = 44

    for cat, amount in s.by_category.items():
        meta = get_category_meta(cat)
        icon = meta.get("icon", "📦")
        color = meta.get("color", "white")
        label = f"{icon} {cat}"
        bar_len = max(1, int((amount / max_val) * BAR_WIDTH))
        bar = "█" * bar_len

        label_pad = label.ljust(max_label + 1)
        console.print(
            f"  [dim]{label_pad}[/dim] [{color}]{bar}[/{color}]  [dim]{_fmt(amount)}[/dim]"
        )

    console.print()


def _print_recent_transactions(txns: List[Transaction]) -> None:
    console.print(Rule("[bold]📋 Últimos movimientos[/bold]", style="dim"))
    console.print()

    table = Table(
        show_header=True,
        header_style="bold white on dark_blue",
        box=box.SIMPLE_HEAVY,
        border_style="dim",
        expand=True,
    )
    table.add_column("Fecha", min_width=12)
    table.add_column("Descripción", min_width=30)
    table.add_column("Categoría", min_width=18)
    table.add_column("Monto", justify="right", min_width=16)
    table.add_column("Banco", min_width=14)

    for t in txns:
        meta = get_category_meta(t.category)
        color = meta.get("color", "white")
        icon = meta.get("icon", "📦")
        amount_str = (
            f"[green]+{_fmt(t.abs_amount)}[/green]"
            if t.is_income
            else f"[red]-{_fmt(t.abs_amount)}[/red]"
        )
        table.add_row(
            f"[dim]{t.date}[/dim]",
            t.description[:45] + ("…" if len(t.description) > 45 else ""),
            f"{icon} [{color}]{t.category}[/{color}]",
            amount_str,
            f"[dim]{t.bank}[/dim]",
        )

    console.print(table)


def _print_alerts(s: MonthlySummary) -> None:
    try:
        cfg_path = Path(__file__).parent / "config.yaml"
        with open(cfg_path) as f:
            alerts = yaml.safe_load(f).get("alerts", {})
    except Exception:
        return

    triggered = []
    for cat, limit in alerts.items():
        spent = s.by_category.get(cat, 0)
        if spent > limit:
            pct = int((spent / limit - 1) * 100)
            triggered.append((cat, spent, limit, pct))

    if not triggered:
        return

    lines = []
    for cat, spent, limit, pct in triggered:
        meta = get_category_meta(cat)
        icon = meta.get("icon", "📦")
        lines.append(
            f"  {icon} [bold]{cat}[/bold]: gastaste [red]{_fmt(spent)}[/red] "
            f"(límite {_fmt(limit)}, +{pct}% sobre el límite)"
        )

    console.print(Panel(
        "\n".join(lines),
        title="[bold yellow]⚠️  Alertas de gasto[/bold yellow]",
        border_style="yellow",
    ))
    console.print()


def _print_top5(txns: List[Transaction]) -> None:
    expenses = sorted([t for t in txns if t.is_expense], key=lambda t: t.amount)[:5]
    if not expenses:
        return

    console.print(Rule("[bold]🔝 Top 5 gastos del mes[/bold]", style="dim"))
    console.print()

    table = Table(box=box.SIMPLE_HEAVY, border_style="dim", expand=False, show_header=True,
                  header_style="bold white on dark_blue")
    table.add_column("#",  justify="center", min_width=3)
    table.add_column("Fecha",         min_width=12)
    table.add_column("Descripción",   min_width=35)
    table.add_column("Categoría",     min_width=18)
    table.add_column("Monto",         justify="right", min_width=14)

    medals = ["🥇", "🥈", "🥉", "4️⃣ ", "5️⃣ "]
    for i, t in enumerate(expenses):
        meta = get_category_meta(t.category)
        color = meta.get("color", "white")
        icon  = meta.get("icon", "📦")
        table.add_row(
            medals[i],
            str(t.date),
            t.description[:40] + ("…" if len(t.description) > 40 else ""),
            f"{icon} [{color}]{t.category}[/{color}]",
            f"[bold red]{_fmt(t.abs_amount)}[/bold red]",
        )

    console.print(table)
    console.print()


def print_import_result(inserted: int, duplicates: int, bank: str, errors: List[str]) -> None:
    console.print()
    if inserted > 0:
        console.print(Panel(
            f"[green]✅ {inserted} transacciones importadas[/green]\n"
            f"[dim]Banco detectado: {bank}[/dim]\n"
            f"[dim]Duplicados ignorados: {duplicates}[/dim]",
            border_style="green",
            title="[bold]Importación exitosa[/bold]",
        ))
    else:
        console.print(Panel(
            f"[yellow]⚠️  0 transacciones nuevas (todos duplicados)[/yellow]\n"
            f"[dim]Banco detectado: {bank}[/dim]",
            border_style="yellow",
            title="[bold]Sin cambios[/bold]",
        ))

    if errors:
        console.print(f"[dim red]Advertencias ({len(errors)}):[/dim red]")
        for e in errors[:5]:
            console.print(f"  [dim red]• {e}[/dim red]")
        if len(errors) > 5:
            console.print(f"  [dim]... y {len(errors)-5} más[/dim]")


def print_categories_table(categories: dict) -> None:
    console.print()
    console.print(Rule("[bold]🏷️  Categorías configuradas[/bold]", style="cyan"))
    console.print()

    table = Table(box=box.ROUNDED, border_style="dim")
    table.add_column("Categoría", min_width=20)
    table.add_column("Ícono", justify="center", min_width=6)
    table.add_column("Color", min_width=12)
    table.add_column("Keywords (primeros 5)", min_width=40)

    for name, meta in categories.items():
        color = meta.get("color", "white")
        icon = meta.get("icon", "📦")
        kws = meta.get("keywords", [])
        kw_str = ", ".join(kws[:5]) + ("…" if len(kws) > 5 else "")
        table.add_row(
            f"[{color}]{name}[/{color}]",
            icon,
            f"[{color}]{color}[/{color}]",
            f"[dim]{kw_str}[/dim]",
        )

    console.print(table)


def print_stats(stats: dict) -> None:
    console.print()
    console.print(Panel(
        f"[bold]📊 Estado de la base de datos[/bold]\n\n"
        f"  Transacciones totales: [cyan]{stats['total_transactions']}[/cyan]\n"
        f"  Meses cubiertos:       [cyan]{stats['months_covered']}[/cyan]\n"
        f"  Primera fecha:         [dim]{stats['first_date'] or 'N/A'}[/dim]\n"
        f"  Última fecha:          [dim]{stats['last_date'] or 'N/A'}[/dim]\n\n"
        + "\n".join(f"  🏦 {bank}: [dim]{n} txns[/dim]" for bank, n in stats["banks"]),
        border_style="cyan",
        title="[bold]Base de datos[/bold]",
    ))


def print_monthly_comparison(summaries: List[MonthlySummary]) -> None:
    if not summaries:
        console.print("[yellow]Sin datos para comparar.[/yellow]")
        return

    console.print()
    console.print(Rule("[bold]📅 Comparación mensual[/bold]", style="cyan"))
    console.print()

    table = Table(box=box.ROUNDED, border_style="dim", expand=False)
    table.add_column("Mes", min_width=16)
    table.add_column("Ingresos", justify="right", min_width=14)
    table.add_column("Gastos", justify="right", min_width=14)
    table.add_column("Balance", justify="right", min_width=14)
    table.add_column("Txns", justify="right", min_width=6)

    for s in summaries:
        bal_color = "green" if s.balance >= 0 else "red"
        table.add_row(
            s.month_label,
            f"[green]{_fmt(s.total_income)}[/green]",
            f"[red]{_fmt(s.total_expenses)}[/red]",
            f"[{bal_color}]{_fmt(s.balance)}[/{bal_color}]",
            str(s.transaction_count),
        )

    console.print(Align.center(table))
