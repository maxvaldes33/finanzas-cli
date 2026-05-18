"""
Parser para cartola Excel de Santander Chile.
Formato: encabezado institucional en filas 0-19, datos desde fila 20.
Columnas: FECHA | SUCURSAL | DESCRIPCIÓN | N° DOCUMENTO | CHEQUES Y OTROS CARGOS | DEPOSITOS Y OTROS ABONOS | SALDO
"""
import pandas as pd
from datetime import datetime, date
from typing import List, Optional
from parsers.base import BaseParser, ParseResult
from models import Transaction
from categorizer import categorize
from db import get_overrides


class SantanderParser(BaseParser):
    bank_name = "Santander"

    def can_parse(self, df: pd.DataFrame) -> bool:
        # Detecta por contenido de celda, no por columnas (tiene encabezado institucional)
        raw = df.iloc[:, 0].astype(str)
        return raw.str.contains("Banco Santander", case=False, na=False).any()

    def parse(self, df: pd.DataFrame, source_file: str) -> ParseResult:
        txns: List[Transaction] = []
        errors: List[str] = []
        overrides = get_overrides()

        # Encontrar fila de encabezados de movimientos
        header_row = None
        for i, row in df.iterrows():
            vals = [str(v).strip() for v in row.values]
            if "FECHA" in vals and "DESCRIPCIÓN" in vals:
                header_row = i
                break

        if header_row is None:
            return ParseResult([], self.bank_name, 0, 0,
                               ["No se encontró la fila de encabezados FECHA/DESCRIPCIÓN"])

        # Extraer año del encabezado institucional (ej: "Cartola de cuenta Corriente - Abril 2026")
        year = date.today().year
        for i in range(min(5, len(df))):
            for val in df.iloc[i].astype(str).values:
                val_str = str(val)
                for y in range(2020, 2031):
                    if str(y) in val_str:
                        year = y
                        break

        # Reasignar columnas desde la fila de encabezado
        data = df.iloc[header_row + 1:].copy()
        data.columns = [str(v).strip() for v in df.iloc[header_row].values]
        data = data.dropna(how="all")

        # Mapear columnas
        fecha_col = next((c for c in data.columns if "FECHA" in c.upper()), None)
        desc_col  = next((c for c in data.columns if "DESCRIPCIÓN" in c.upper() or "DESCRIPCION" in c.upper()), None)
        cargo_col = next((c for c in data.columns if "CARGO" in c.upper() or "CHEQUE" in c.upper()), None)
        abono_col = next((c for c in data.columns if "ABONO" in c.upper() or "DEPÓSITO" in c.upper() or "DEPOSITO" in c.upper()), None)

        if not fecha_col or not desc_col:
            return ParseResult([], self.bank_name, 0, 0,
                               [f"Columnas no encontradas. Disponibles: {list(data.columns)}"])

        for i, row in data.iterrows():
            try:
                raw_date = str(row.get(fecha_col, "")).strip()
                raw_desc = self.clean_description(row.get(desc_col, ""))

                if not raw_date or raw_date in ("nan", "NaN", "") or not raw_desc:
                    continue

                parsed_date = _parse_date(raw_date, year)
                if parsed_date is None:
                    errors.append(f"Fila {i}: fecha inválida '{raw_date}'")
                    continue

                cargo = self.clean_amount(row.get(cargo_col)) if cargo_col else None
                abono = self.clean_amount(row.get(abono_col)) if abono_col else None

                if cargo and cargo != 0:
                    amount = -abs(cargo)
                elif abono and abono != 0:
                    amount = abs(abono)
                else:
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
            rows_read=len(data),
            rows_failed=len(errors),
            errors=errors,
        )


def _parse_date(s: str, year: int) -> Optional[date]:
    # Formato Santander: "02/04" (sin año) o "02/04/2026"
    s = s.strip()
    if not s or s == "nan":
        return None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # Formato corto DD/MM — agrega el año detectado
    try:
        d, m = map(int, s.split("/"))
        return date(year, m, d)
    except Exception:
        pass
    return None
