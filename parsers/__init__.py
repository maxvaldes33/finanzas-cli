from parsers.banco_chile import BancoChileParser
from parsers.banco_estado import BancoEstadoParser
from parsers.santander import SantanderParser
from parsers.generic import GenericParser
from parsers.base import ParseResult

PARSERS = [
    SantanderParser(),
    BancoChileParser(),
    BancoEstadoParser(),
    GenericParser(),
]


def detect_and_parse(df, source_file: str) -> ParseResult:
    for parser in PARSERS:
        if parser.can_parse(df):
            result = parser.parse(df, source_file)
            return result

    return ParseResult(
        transactions=[],
        bank_detected="Desconocido",
        rows_read=len(df),
        rows_failed=len(df),
        errors=["No se pudo detectar el formato del banco. Columnas encontradas: " + ", ".join(df.columns.tolist())],
    )
