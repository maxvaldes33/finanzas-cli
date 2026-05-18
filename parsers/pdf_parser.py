"""
Parser genérico para cartolas PDF chilenas.
Soportado: Banco Falabella, y cualquier PDF con columnas Fecha/Descripción/Cargo/Abono.

Estrategia:
  - Extrae texto página por página con pdfplumber
  - Detecta líneas que comienzan con fecha DD/MM/YYYY
  - Parsea montos al final de cada línea ($ X.XXX)
  - Determina si es cargo o abono comparando variación de saldo
"""
import re
import pdfplumber
from datetime import datetime, date
from pathlib import Path
from typing import List, Optional, Tuple
from parsers.base import BaseParser, ParseResult
from models import Transaction
from categorizer import categorize
from db import get_overrides

# Línea de movimiento: comienza con DD/MM/YYYY
DATE_RE    = re.compile(r'^(\d{2}/\d{2}/\d{4})\s+')
# Montos: $ 1.234 o $1.234 o $ 1.234.567
AMOUNT_RE  = re.compile(r'\$\s*([\d\.]+)')
# Header de tabla — líneas a ignorar
SKIP_LINES = {
    "fecha", "oficina", "nro doc", "descripción", "descripcion",
    "cargo", "abono", "saldo", "detalle de movimientos",
}


def _parse_amount(s: str) -> Optional[float]:
    s = s.strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _extract_lines(pdf_path: str) -> List[str]:
    lines = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            lines.extend(text.splitlines())
    return lines


def _detect_bank(lines: List[str]) -> str:
    text = " ".join(lines[:15]).lower()
    if "falabella" in text:
        return "Banco Falabella"
    # Cuenta 01-XXX es formato Banco Falabella
    if re.search(r'cuenta\s+01-\d', text):
        return "Banco Falabella"
    if "santander" in text:
        return "Santander"
    if "bancoestado" in text or "banco estado" in text:
        return "BancoEstado"
    if "banco de chile" in text:
        return "Banco de Chile"
    if "bci" in text:
        return "BCI"
    if "scotiabank" in text:
        return "Scotiabank"
    if "itaú" in text or "itau" in text:
        return "Itaú"
    return "PDF Genérico"


def _parse_transaction_line(line: str) -> Optional[Tuple[date, str, List[float]]]:
    """
    Retorna (fecha, descripcion, [montos]) o None si la línea no es un movimiento.
    Los montos vienen en orden de aparición en la línea (último suele ser saldo).
    """
    m = DATE_RE.match(line)
    if not m:
        return None

    raw_date = m.group(1)
    try:
        txn_date = datetime.strptime(raw_date, "%d/%m/%Y").date()
    except ValueError:
        return None

    rest = line[m.end():]

    # Extraer todos los montos del resto de la línea
    amounts_raw = AMOUNT_RE.findall(rest)
    amounts = [_parse_amount(a) for a in amounts_raw]
    amounts = [a for a in amounts if a is not None and a > 0]

    # Remover los montos de la descripción para limpiarla
    desc = AMOUNT_RE.sub("", rest)
    # Limpiar: quitar oficina + nro doc (primeras "palabras" antes de la desc real)
    # Patrón: "Sucursal Virtual 0 " o "CASA MATRIZ " al inicio
    desc = re.sub(r'^[\w\s]+?\d+\s+', '', desc, count=1)
    desc = re.sub(r'\$', '', desc).strip()
    desc = " ".join(desc.split())  # colapsar espacios

    if not desc or len(desc) < 3:
        return None

    return txn_date, desc, amounts


class PDFParser(BaseParser):
    bank_name = "PDF Genérico"

    def can_parse(self, df) -> bool:
        # No se usa con DataFrame — el import lo llama directamente
        return False

    def parse_pdf(self, pdf_path: str, source_file: str) -> ParseResult:
        overrides = get_overrides()
        lines     = _extract_lines(pdf_path)
        bank      = _detect_bank(lines)
        self.bank_name = bank

        txns: List[Transaction] = []
        errors: List[str] = []

        # Recolectar todas las filas parseadas con sus montos crudos
        rows = []
        for line in lines:
            stripped = line.strip().lower()
            if stripped in SKIP_LINES or not stripped:
                continue
            result = _parse_transaction_line(line.strip())
            if result:
                rows.append(result)

        if not rows:
            return ParseResult([], bank, len(lines), 0,
                               ["No se encontraron transacciones con formato de fecha DD/MM/YYYY"])

        # Determinar cargo/abono usando la variación de saldo
        # El saldo es el último monto de la línea.
        # Si hay 2 montos → [monto_movimiento, saldo]
        # Si hay 3 montos → [cargo_o_abono_extra, monto_movimiento, saldo] (raro)
        # Comparamos saldo[i] vs saldo[i+1] para inferir dirección.
        # Las transacciones en el PDF van de más reciente a más antigua.

        saldos = []
        for _, _, amounts in rows:
            saldos.append(amounts[-1] if amounts else None)

        for i, (txn_date, desc, amounts) in enumerate(rows):
            try:
                if len(amounts) == 0:
                    errors.append(f"{txn_date} '{desc}': sin montos detectados")
                    continue

                saldo_actual  = amounts[-1]  # último = saldo
                monto_mov     = amounts[-2] if len(amounts) >= 2 else None

                if monto_mov is None:
                    errors.append(f"{txn_date} '{desc}': solo un monto (saldo), no se puede determinar movimiento")
                    continue

                # Comparar con saldo siguiente (fila más antigua) para determinar dirección
                saldo_anterior = saldos[i + 1] if i + 1 < len(saldos) and saldos[i + 1] else None

                if saldo_anterior is not None:
                    # Si saldo aumentó respecto al anterior → abono
                    if saldo_actual > saldo_anterior:
                        amount = abs(monto_mov)   # ingreso
                    else:
                        amount = -abs(monto_mov)  # gasto
                else:
                    # Última fila: inferir por keywords
                    desc_lower = desc.lower()
                    income_kw  = ("remunerac", "transf. de", "transf de", "abono", "depósito",
                                  "deposito", "devoluc", "dev.", "fintual agf", "sueldo")
                    if any(k in desc_lower for k in income_kw):
                        amount = abs(monto_mov)
                    else:
                        amount = -abs(monto_mov)

                cat = categorize(desc, overrides)
                txns.append(Transaction(
                    date=txn_date,
                    description=desc,
                    raw_description=desc,
                    amount=amount,
                    category=cat,
                    bank=bank,
                    source_file=source_file,
                ))
            except Exception as e:
                errors.append(f"{txn_date} '{desc}': {e}")

        return ParseResult(
            transactions=txns,
            bank_detected=bank,
            rows_read=len(rows),
            rows_failed=len(errors),
            errors=errors,
        )


# Instancia global para uso desde el import command
pdf_parser = PDFParser()
