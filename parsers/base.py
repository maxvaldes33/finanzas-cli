from dataclasses import dataclass
from typing import List, Optional
from models import Transaction
import pandas as pd
from pathlib import Path


@dataclass
class ParseResult:
    transactions: List[Transaction]
    bank_detected: str
    rows_read: int
    rows_failed: int
    errors: List[str]


class BaseParser:
    bank_name: str = "Desconocido"

    def can_parse(self, df: pd.DataFrame) -> bool:
        raise NotImplementedError

    def parse(self, df: pd.DataFrame, source_file: str) -> ParseResult:
        raise NotImplementedError

    @staticmethod
    def clean_amount(value) -> Optional[float]:
        if pd.isna(value):
            return None
        s = str(value).strip().replace("$", "").replace(".", "").replace(",", ".").replace(" ", "")
        s = s.replace("\xa0", "")
        try:
            return float(s)
        except ValueError:
            return None

    @staticmethod
    def clean_description(value) -> str:
        if pd.isna(value):
            return ""
        return " ".join(str(value).split()).strip()
