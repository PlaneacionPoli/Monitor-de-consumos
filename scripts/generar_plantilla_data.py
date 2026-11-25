"""
Plantilla de datos versionable: plantillas/Plantilla_Data.xlsx

Plantilla EN BLANCO (solo encabezados y formato, sin filas): la estructura que consume el dashboard (hoja Base: una fila por
factura, esquema de validacion_*.xlsx) y la que produce el prorrateo (hojas Prorrateo y
Prorrateo detalle). data/ sigue fuera de git: los datos reales no viajan con el push y se incluyen a mano en data/.

Uso: python scripts/generar_plantilla_data.py
"""
import os
import sys

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from src.processor.prorrateo import repartir, resumen_mensual  # noqa: E402

AZUL = "263A58"
EJEMPLO = [  # factura bimestral ficticia (1/1 a 2/3) y una mensual
    dict(prestador="Enel", servicio="Energía", sede="Sede de ejemplo", sede_final="Sede de ejemplo", cuenta="0000001",
         factura="EJ-0001", periodo_inicio="2026-01-01", periodo_fin="2026-03-02", dias=61, bimestral=False,
         consumo=1200.0, unidad="kWh", valor=950000, ymes="2026-03", estado="OK", archivo="ejemplo_1.pdf",
         direccion="Calle Falsa 123"),
    dict(prestador="EAAB", servicio="Acueducto", sede="Sede de ejemplo", sede_final="Sede de ejemplo", cuenta="0000002",
         factura="EJ-0002", periodo_inicio="2026-01-05", periodo_fin="2026-02-04", dias=30, bimestral=False,
         consumo=85.0, unidad="m³", valor=410000, ymes="2026-02", estado="OK", archivo="ejemplo_2.pdf",
         direccion="Calle Falsa 123"),
]
CAMPOS = ["prestador", "servicio", "sede", "cuenta", "factura", "periodo_inicio", "periodo_fin", "dias", "bimestral",
          "consumo", "unidad", "valor", "direccion", "ymes", "estado", "archivo"]
NOTAS = [
    ("Plantilla de datos · Monitor de Consumos Ambientales", ""),
    ("Hoja Base", "Una fila por factura. periodo_inicio/periodo_fin salen del cuerpo de la factura (nunca de la fecha de recepción)."),
    ("Hojas Prorrateo", "Un recibo de varios meses se reparte en partes iguales entre los meses que más días cubre (1/1 a 2/3 → enero y febrero)."),
    ("Datos reales", "No viajan con el push: data/ está fuera de git y se incluye a mano. Esta plantilla está en blanco (solo encabezados)."),
]


def dar_formato(ws, anchos, formatos, filas):
    for c in ws[1]:
        c.fill, c.font = PatternFill("solid", fgColor=AZUL), Font(bold=True, color="FFFFFF")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for i, (ancho, fmt) in enumerate(zip(anchos, formatos), start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
        if fmt:
            for f in range(2, filas + 2):
                ws.cell(row=f, column=i).number_format = fmt
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def main():
    base = pd.DataFrame(EJEMPLO)
    for c in ("periodo_inicio", "periodo_fin"):
        base[c] = pd.to_datetime(base[c])
    reparto = repartir(base)
    mensual = resumen_mensual(reparto).iloc[0:0]      # solo encabezados
    base, reparto = base.iloc[0:0], reparto.iloc[0:0]
    salida = os.path.join(BASE, "plantillas", "Plantilla_Data.xlsx")
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with pd.ExcelWriter(salida, engine="openpyxl") as w:
        pd.DataFrame(NOTAS, columns=["Tema", "Descripción"]).to_excel(w, sheet_name="Leeme", index=False)
        dar_formato(w.sheets["Leeme"], [48, 110], [None, None], len(NOTAS))
        base[CAMPOS].to_excel(w, sheet_name="Base", index=False)
        dar_formato(w.sheets["Base"], [11, 12, 18, 12, 11, 13, 13, 7, 10, 11, 8, 13, 20, 9, 9, 18],
                    [None] * 5 + ["yyyy-mm-dd"] * 2 + [None, None, "#,##0.0", None, '"$" #,##0', None, None, None, None], len(base))
        mensual.to_excel(w, sheet_name="Prorrateo", index=False)
        dar_formato(w.sheets["Prorrateo"], [10, 8, 10, 16, 20, 12], [None, None, "#,##0", "#,##0.0", "#,##0.0", "#,##0.0"],
                    len(mensual))
        reparto.to_excel(w, sheet_name="Prorrateo detalle", index=False)
        dar_formato(w.sheets["Prorrateo detalle"], [10, 8, 18, 10, 12, 12, 16, 13, 13, 10, 14, 14, 18],
                    [None] * 7 + ["yyyy-mm-dd"] * 2 + [None, "#,##0.0", "#,##0.0", None], len(reparto))
    print(f"Plantilla: {salida}")


if __name__ == "__main__":
    main()
