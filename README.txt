╔══════════════════════════════════════════════════════════════════╗
║                    💰  FINANZAS CLI  v1.0                        ║
║          Gestión de gastos personales desde el terminal          ║
╚══════════════════════════════════════════════════════════════════╝

Herramienta de terminal (CLI) para importar cartolas bancarias,
categorizar gastos automáticamente y visualizar tus finanzas
personales sin salir del terminal.

──────────────────────────────────────────────────────────────────
  INSTALACIÓN
──────────────────────────────────────────────────────────────────

1. Asegúrate de tener Python 3.10 o superior:
   python3 --version

2. Instala las dependencias:
   pip3 install -r requirements.txt

3. Listo. No requiere configuración adicional.

──────────────────────────────────────────────────────────────────
  INICIO RÁPIDO
──────────────────────────────────────────────────────────────────
T
# Ver la app con datos de ejemplo (sin necesitar un archivo CSV)
python3 main.py demo

# Importar tu cartola bancaria (Excel o CSV)
python3 main.py import cartola_abril.xlsx

# Ver el dashboard del mes
python3 main.py report

──────────────────────────────────────────────────────────────────
  TODOS LOS COMANDOS
──────────────────────────────────────────────────────────────────

IMPORTAR
  python3 main.py import <archivo>
    Importa un archivo CSV o Excel del banco.
    Detecta automáticamente el formato (Santander, Banco de Chile,
    BancoEstado y otros bancos chilenos).

    Opciones:
      --preview          Ver columnas sin importar (útil para diagnosticar)
      --separator ";"    Si el CSV usa punto y coma como separador
      --encoding latin-1 Si el archivo tiene problemas de caracteres
      --skip-rows 2      Saltar filas de encabezado extra

    Ejemplos:
      python3 main.py import cartola.xlsx
      python3 main.py import cartola.csv --preview
      python3 main.py import cartola.csv --separator ";"

DASHBOARD
  python3 main.py report
    Muestra el dashboard del mes actual. Si no hay datos del mes
    actual, muestra automáticamente el último mes disponible con
    un recordatorio de actualizar.

    Opciones:
      --month 2026-04    Ver un mes específico
      --category Salud   Filtrar por categoría
      --top 30           Mostrar más transacciones recientes

  python3 main.py list
    Listar transacciones con filtros.

    Opciones:
      --month 2026-04    Filtrar por mes
      --category Salud   Filtrar por categoría
      --bank Santander   Filtrar por banco
      --expenses         Solo gastos
      --income           Solo ingresos
      --limit 100        Cantidad de resultados

ANÁLISIS
  python3 main.py annual
    Resumen anual: totales, promedios y gastos por categoría.
    Opción: --year 2025

  python3 main.py compare
    Tabla comparativa de los últimos 6 meses.
    Opción: --months 12  (para ver más meses)

  python3 main.py predict
    Proyección del mes actual basada en el gasto diario promedio.
    Muestra cuánto gastarás si mantienes el ritmo actual.

EXPORTAR
  python3 main.py export
    Genera un PDF con el reporte del mes (categorías + transacciones).
    Opciones:
      --month 2026-04    Exportar un mes específico
      --output reporte.pdf  Nombre del archivo de salida

  python3 main.py email
    Envía el resumen del mes por email en formato HTML.
    Requiere configuración previa con: python3 main.py config-email

CATEGORÍAS
  python3 main.py category
    Ver todas las categorías disponibles y sus keywords.

  python3 main.py override
    Agregar una regla personalizada de categorización.
    Ejemplo: "PC Factory" → Tecnología

    También puedes ejecutarlo con argumentos directos:
      python3 main.py override "pc factory" Tecnología

  python3 main.py recategorize
    Re-categoriza todas las transacciones con las reglas actuales.
    Útil después de editar config.yaml o agregar nuevas reglas.

BASE DE DATOS
  python3 main.py stats
    Ver estado de la base de datos: total de transacciones,
    meses cubiertos, bancos importados.

  python3 main.py reset
    Limpiar la base de datos. Opciones:
      --month 2026-04    Borrar solo un mes
      --bank Santander   Borrar solo un banco
      --all              Borrar todo incluyendo reglas personalizadas
      --yes              Confirmar sin preguntar

CONFIGURACIÓN
  python3 main.py config-email
    Configurar el envío de emails (Gmail App Password).

  python3 main.py schedule
    Iniciar el scheduler para envíos automáticos semanales.
    Se puede correr en background: python3 main.py schedule &

DEMO
  python3 main.py demo
    Inserta transacciones ficticias y muestra el dashboard.
    Ideal para probar la app sin un archivo real.

──────────────────────────────────────────────────────────────────
  BANCOS SOPORTADOS
──────────────────────────────────────────────────────────────────

  ✅ Santander Chile       (Excel con encabezado institucional)
  ✅ Banco de Chile        (CSV con columna Tipo Movimiento)
  ✅ BancoEstado           (CSV con columnas Débito/Crédito)
  ✅ Scotiabank            (CSV con columnas Cargo/Abono)
  ✅ BCI                   (CSV con columna Importe)
  ✅ Formato genérico      (cualquier CSV con fecha/descripción/monto)

  Si tu banco no es detectado automáticamente:
    python3 main.py import cartola.csv --preview
  Verás las columnas detectadas. Puedes editar config.yaml para
  ajustar el mapeo o usar --separator y --encoding.

──────────────────────────────────────────────────────────────────
  CATEGORÍAS DISPONIBLES
──────────────────────────────────────────────────────────────────

  🍔 Alimentación      Supermercados, delivery, restaurantes
  🚗 Transporte        Bencina, Uber, Metro, autopistas
  💡 Servicios         Luz, agua, gas, telefonía, streaming
  🏥 Salud             Farmacias, clínicas, seguros médicos
  📚 Educación         Universidades, cursos, libros
  💻 Tecnología        PC Factory, MercadoLibre, Amazon
  👕 Ropa y Calzado    Falabella, Ripley, Zara, H&M
  🎮 Entretenimiento   Cine, videojuegos, conciertos
  🏠 Hogar             Arriendo, gastos comunes, Sodimac
  🏦 Finanzas          Cuotas, seguros, Fintual, AFP
  🔁 Transferencias    Transferencias a terceros, cashback
  💰 Ingresos          Sueldos, honorarios, bonos
  📦 Otros             Todo lo no clasificado

  Para personalizar, edita config.yaml → sección "categories".
  Para agregar una regla puntual:
    python3 main.py override "nombre comercio" Categoría

──────────────────────────────────────────────────────────────────
  ALERTAS DE GASTO
──────────────────────────────────────────────────────────────────

  Configura límites en config.yaml → sección "alerts":

    alerts:
      Alimentación: 200000
      Transporte: 100000
      Tecnología: 300000

  Si superas el límite, aparece una advertencia en el dashboard.

──────────────────────────────────────────────────────────────────
  ESTRUCTURA DE ARCHIVOS
──────────────────────────────────────────────────────────────────

  finanzas-cli/
  ├── main.py          → Punto de entrada. Todos los comandos CLI
  ├── models.py        → Clases Transaction y MonthlySummary
  ├── db.py            → Base de datos SQLite (queries y escritura)
  ├── categorizer.py   → Clasificación automática por keywords
  ├── reporter.py      → Visualización con Rich (tablas y gráficos)
  ├── emailer.py       → Resumen HTML enviado por SMTP
  ├── scheduler.py     → Envío automático semanal
  ├── config.yaml      → Categorías, alertas, bancos, email
  ├── requirements.txt → Dependencias Python
  ├── parsers/
  │   ├── santander.py → Parser para cartolas Santander Chile
  │   ├── banco_chile.py
  │   ├── banco_estado.py
  │   └── generic.py   → Fallback para otros bancos
  └── data/
      └── finanzas.db  → Base de datos SQLite (auto-creada)

──────────────────────────────────────────────────────────────────
  FLUJO TÍPICO DE USO MENSUAL
──────────────────────────────────────────────────────────────────

  1. Descarga la cartola de tu banco (Excel o CSV)
  2. Importa:   python3 main.py import cartola_mayo.xlsx
  3. Dashboard: python3 main.py report
  4. Corrige categorías si es necesario:
                python3 main.py override "descripcion" Categoría
                python3 main.py recategorize --yes
  5. Proyección del mes:  python3 main.py predict
  6. Exporta el PDF:      python3 main.py export
  7. Compara con meses anteriores: python3 main.py compare

──────────────────────────────────────────────────────────────────
  REQUISITOS
──────────────────────────────────────────────────────────────────

  Python 3.10+
  typer, rich, pandas, plotext, pyyaml, schedule, reportlab, openpyxl

  Instalación: pip3 install -r requirements.txt
