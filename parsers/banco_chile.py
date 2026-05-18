import pandas as pd
from datetime import date
from typing import List
from parsers.base import BaseParser, ParseResult
from models import Transaction
from categorizer import categorize
from db import get_overrides


class BancoChileParser(BaseParser):
    bank_name = "Banco de Chile"

    REQUIRED_COLS = {"Fecha", "Descripción", "Monto"}

    def can_parse(self, df: pd.DataFrame) -> bool:
        cols = set(df.columns)
        return self.REQUIRED_COLS.issubset(cols)

    def parse(self, df: pd.DataFrame, source_file: str) -> ParseResult:
        txns: List[Transaction] = []
        errors: List[str] = []
        overrides = get_overrides()

        for i, row in df.iterrows():
            try:
                raw_date = str(row.get("Fecha", "")).strip()
                raw_desc = self.clean_description(row.get("Descripción", ""))
                amount = self.clean_amount(row.get("Monto"))

                if not raw_date or not raw_desc or amount is None:
                    errors.append(f"Fila {i}: datos incompletos")
                    continue

                parsed_date = _parse_date(raw_date)
                if parsed_date is None:
                    errors.append(f"Fila {i}: fecha inválida '{raw_date}'")
                    continue

                tipo = str(row.get("Tipo Movimiento", "")).lower()
                if "cargo" in tipo or "débito" in tipo or "debito" in tipo:
                    amount = -abs(amount)
                elif "abono" in tipo or "crédito" in tipo or "credito" in tipo:
                    amount = abs(amount)
                elif amount > 0 and "cargo" not in raw_desc.lower():
                    pass  # mantener signo original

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
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            from datetime import datetime
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None
