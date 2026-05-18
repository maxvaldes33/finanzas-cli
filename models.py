from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import hashlib


@dataclass
class Transaction:
    date: date
    description: str
    amount: float           # negative = gasto, positive = ingreso
    category: str
    bank: str
    source_file: str
    raw_description: str = ""
    id: Optional[int] = None

    @property
    def is_income(self) -> bool:
        return self.amount > 0

    @property
    def is_expense(self) -> bool:
        return self.amount < 0

    @property
    def abs_amount(self) -> float:
        return abs(self.amount)

    @property
    def hash(self) -> str:
        key = f"{self.date}|{self.raw_description}|{self.amount}|{self.bank}"
        return hashlib.md5(key.encode()).hexdigest()


@dataclass
class MonthlySummary:
    year: int
    month: int
    total_income: float
    total_expenses: float
    balance: float
    by_category: dict = field(default_factory=dict)
    transaction_count: int = 0

    @property
    def month_label(self) -> str:
        from calendar import month_name
        months_es = [
            "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ]
        return f"{months_es[self.month]} {self.year}"
