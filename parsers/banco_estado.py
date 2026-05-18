import pandas as pd
from datetime import datetime
from typing import List
from parsers.base import BaseParser, ParseResult
from models import Transaction
from categorizer import categorize
from db import get_overrides


class BancoEstadoParser(BaseParser):
    bank_name = "BancoEstado"

    def can_parse(self, df: pd.DataFrame) -> bool:
        cols = set(c.strip() for c in df.columns)
        return ("Glosa" in cols or "Descripción" in cols) and (
            "Débito" in cols or "Crédito" in cols or "Monto" in cols
        )

    def parse(self, df: pd.DataFrame, source_file: str) -> ParseResult:
        df.columns = [c.strip() for c in df.columns]
        txns: List[Transaction] = []
        errors: List[str] = []
        overrides = get_overrides()

        date_col = next((c for c in df.columns if "fecha" in c.lower()), None)
        desc_col = next((c for c in df.columns if c in ("Glosa", "Descripción", "Detalle")), None)
        debit_col = next((c for c in df.columns if "débit" in c.lower() or "debito" in c.lower() or "cargo" in c.lower()), None)
        credit_col = next((c for c in df.columns if "crédit" in c.lower() or "credito" in c.lower() or "abono" in c.lower()), None)
        amount_col = next((c for c in df.columns if "monto" in c.lower() or "importe" in c.lower()), None)

        if not date_col or not desc_col:
            return ParseResult([], self.bank_name, 0, 0, ["Columnas requeridas no encontradas"])

        for i, row in df.iterrows():
            try:
                raw_date = str(row[date_col]).strip()
                raw_desc = self.clean_description(row[desc_col])

                parsed_date = _parse_date(raw_date)
                if parsed_date is None:
                    errors.append(f"Fila {i}: fecha inválida '{raw_date}'")
                    continue

                amount = None
                if debit_col and credit_col:
                    debit = self.clean_amount(row.get(debit_col))
                    credit = self.clean_amount(row.get(credit_col))
                    if debit and debit != 0:
                        amount = -abs(debit)
                    elif credit and credit != 0:
                        amount = abs(credit)
                elif amount_col:
                    amount = self.clean_amount(row.get(amount_col))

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
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None
