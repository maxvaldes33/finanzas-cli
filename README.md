# 💰 Finanzas CLI

Herramienta de terminal para gestionar finanzas personales desde exportaciones bancarias CSV.

## Instalación

```bash
pip install -r requirements.txt
```

## Comandos

| Comando | Descripción |
|---------|-------------|
| `python main.py demo` | Generar datos de prueba y ver dashboard |
| `python main.py import archivo.csv` | Importar CSV del banco |
| `python main.py report` | Dashboard del mes actual |
| `python main.py report --month 2026-04` | Dashboard de un mes específico |
| `python main.py compare` | Comparar últimos 6 meses |
| `python main.py list` | Listar transacciones con filtros |
| `python main.py category` | Ver categorías configuradas |
| `python main.py override` | Agregar regla de categorización |
| `python main.py stats` | Estado de la base de datos |
| `python main.py config-email` | Configurar email (Gmail) |
| `python main.py email` | Enviar resumen por email ahora |
| `python main.py schedule` | Iniciar scheduler semanal |

## Bancos soportados

- Banco de Chile
- BancoEstado
- Santander, Scotiabank, BCI (parser genérico)

Si tu banco no está en la lista, usa `--preview` para ver las columnas y ajusta `config.yaml`.

## Importar CSV

```bash
# Import básico
python main.py import cartola_mayo.csv

# Ver columnas antes de importar
python main.py import cartola.csv --preview

# CSV con punto y coma como separador
python main.py import cartola.csv --separator ";"

# CSV con encoding latin-1
python main.py import cartola.csv --encoding latin-1
```

## Filtros en list y report

```bash
python main.py list --month 2026-05 --category Alimentación
python main.py list --expenses          # solo gastos
python main.py list --income            # solo ingresos
python main.py report --month 2026-04
```

## Email semanal

1. Activar App Passwords en tu cuenta Google
2. `python main.py config-email`
3. `python main.py schedule &` (corre en background)

## Estructura

```
finanzas-cli/
├── main.py          # CLI (Typer)
├── models.py        # Dataclasses: Transaction, MonthlySummary
├── db.py            # SQLite — queries y escritura
├── categorizer.py   # Clasificación por keywords
├── reporter.py      # Visualización Rich + plotext
├── emailer.py       # Resumen HTML por SMTP
├── scheduler.py     # Envío automático semanal
├── config.yaml      # Categorías, bancos, email
├── parsers/
│   ├── banco_chile.py
│   ├── banco_estado.py
│   └── generic.py   # Fallback para otros bancos
└── data/
    └── finanzas.db  # SQLite (auto-creado)
```
