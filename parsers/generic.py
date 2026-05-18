"""
Fallback parser: tries to detect date/desc/amount columns heuristically.
Works for Santander, Scotiabank, BCI and most standard CSV exports.
"""
import pandas as pd
from datetime import datetime
from typing import List, Optional
from parsers.base import BaseParser, ParseResult
from models import Transaction
from categorizer import categorize
from db import get_overrides


DATE_HINTS    = ["fecha", "date", "día", "dia"]
DESC_HINTS    = ["descripción", "descripcion", "detalle", "glosa", "concepto",
                 "detail", "description", "comercio", "establecimiento"]
AMOUNT_HINTS  = ["monto", "importe", "amount", "valor"]
DEBIT_HINTS   = ["cargo", "débito", "debito", "retiro", "debit"]
CREDIT_HINTS  = ["abono", "crédito", "credito", "depósito", "deposito", "credit"]


def _match(col: str, hints: list) -> bool:
    col_l = col.lower().strip()
    return any(h in col_l for h in hints)


class GenericParser(BaseParser):
    bank_name = "Genérico"

    def can_parse(self, df: pd.DataFrame) -> bool:
        cols = df.columns
        has_date = any(_match(c, DATE_HINTS) for c in cols)
        has_desc = any(_match(c, DESC_HINTS) for c in cols)
        has_amount = (
            any(_match(c, AMOUNT_HINTS) for c in cols)
            or (any(_match(c, DEBIT_HINTS) for c in cols) and any(_match(c, CREDIT_HINTS) for c in cols))
        )
        return has_date and has_desc and has_amount

    def parse(self, df: pd.DataFrame, source_file: str) -> ParseResult:
        df.columns = [c.strip() for c in df.columns]
        txns: List[Transaction] = []
        errors: List[str] = []
        overrides = get_overrides()

        date_col = next((c for c in df.columns if _match(c, DATE_HINTS)), None)
        desc_col = next((c for c in df.columns if _match(c, DESC_HINTS)), None)
        amount_col = next((c for c in df.columns if _match(c, AMOUNT_HINTS)), None)
        debit_col = next((c for c in df.columns if _match(c, DEBIT_HINTS)), None)
        credit_col = next((c for c in df.columns if _match(c, CREDIT_HINTS)), None)

        for i, row in df.iterrows():
            try:
                raw_date = str(row[date_col]).strip()
                raw_desc = self.clean_description(row[desc_col])
                parsed_date = _parse_date(raw_date)

                if parsed_date is None:
                    errors.append(f"Fila {i}: fecha inválida '{raw_date}'")
                    continue

                amount: Optional[float] = None
                if amount_col:
                    amount = self.clean_amount(row[amount_col])
                elif debit_col and credit_col:
                    debit = self.clean_amount(row.get(debit_col))
                    credit = self.clean_amount(row.get(credit_col))
                    if debit and debit != 0:
                        amount = -abs(debit)
                    elif credit and credit != 0:
                        amount = abs(credit)

                if amount is None or raw_desc == "":
                    continue

                cat = categorize(raw_desc, overrides)
                txns.append(Transaction(
                    date=parsed_date,
                    description=raw_desc,
                    raw_description=raw_desc,
                    amount=amount,
                    category=cat,
                    bank=self.bank_name,
                    source_file=source_file,
                ))
            except Exception as e:
                errors.append(f"Fila {i}: {e}")

        return ParseResult(
            transactions=txns,
            bank_detected=self.bank_name,
            rows_read=len(df),
            rows_failed=len(errors),
            errors=errors,
        )


def _parse_date(s: str):
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y",
                "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None
