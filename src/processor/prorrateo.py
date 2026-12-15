"""
Prorrateo mensual del consumo: un recibo de varios meses se reparte en partes iguales entre
los meses que cubre; un recibo normal cae entero en su mes. Misma regla que la pestaña
"Consumo prorrateado" del dashboard (app.js, `mesesCubiertos`).

Los meses se toman de las fechas reales del periodo: de los meses que toca el recibo se eligen
los n con mas dias dentro del periodo (1/1 a 2/3 -> enero y febrero, no febrero y marzo).
Sin fechas validas se cuenta hacia atras desde el mes de fin (`ymes`).

Excepcion: las facturas de EPM no se dividen; el valor completo va al mes de cierre (ymes).

Uso: from src.processor.prorrateo import repartir
"""
import math

import pandas as pd


def _mes_atras(ym: str, k: int) -> str:
    anio, mes = map(int, ym.split("-"))
    total = anio * 12 + (mes - 1) - k
    return f"{total // 12}-{total % 12 + 1:02d}"


def meses_cubiertos(r) -> list[str]:
    """Meses (YYYY-MM, ascendente) que cubre una factura. EPM no se divide: solo el mes de cierre."""
    if str(r.get("prestador", "")).strip().upper() == "EPM":
        return [r["ymes"]]
    dias = r.get("dias")
    n = 2 if bool(r.get("bimestral")) else max(1, math.floor((float(dias) if pd.notna(dias) else 30) / 30 + 0.5))
    if n > 1:
        ini, fin = pd.to_datetime(r.get("periodo_inicio"), errors="coerce"), pd.to_datetime(r.get("periodo_fin"), errors="coerce")
        if pd.notna(ini) and pd.notna(fin) and fin >= ini:
            cuenta = pd.Series(1, index=pd.date_range(ini, fin)).groupby(lambda d: d.strftime("%Y-%m")).sum()
            elegidos = sorted(cuenta.index, key=lambda m: (-cuenta[m], m))[:n]
            if len(elegidos) == n:
                return sorted(elegidos)
    return [_mes_atras(r["ymes"], n - 1 - i) for i in range(n)]


def repartir(base: pd.DataFrame) -> pd.DataFrame:
    """Una fila por (factura, mes cubierto) con su aporte en partes iguales."""
    filas = []
    for _, r in base[base["ymes"].notna() & base["unidad"].isin(["kWh", "m³"])].iterrows():
        meses = meses_cubiertos(r)
        for mes in meses:
            filas.append({
                "Mes": mes, "Unidad": r["unidad"], "Sede": r["sede_final"], "Prestador": r["prestador"],
                "Servicio": r["servicio"], "Factura": r["factura"], "Cuenta / medidor": r["cuenta"],
                "Periodo inicio": r["periodo_inicio"], "Periodo fin": r["periodo_fin"],
                "Meses que cubre": len(meses), "Consumo factura": r["consumo"],
                "Consumo del mes": round((r["consumo"] if pd.notna(r["consumo"]) else 0) / len(meses), 1),
                "Archivo origen": r["archivo"],
            })
    return pd.DataFrame(filas)


def resumen_mensual(reparto: pd.DataFrame) -> pd.DataFrame:
    """Por mes y unidad: consumo propio (factura de 1 mes), repartido (de varios) y total."""
    if reparto.empty:
        return reparto
    r = reparto.assign(
        Propio=reparto["Consumo del mes"].where(reparto["Meses que cubre"] == 1, 0.0),
        Repartido=reparto["Consumo del mes"].where(reparto["Meses que cubre"] > 1, 0.0))
    g = r.groupby(["Mes", "Unidad"]).agg(
        Facturas=("Factura", "size"), Propio=("Propio", "sum"), Repartido=("Repartido", "sum")).reset_index()
    g["Total"] = g["Propio"] + g["Repartido"]
    g = g.rename(columns={"Propio": "Propio (facturas de 1 mes)", "Repartido": "Repartido (facturas de varios meses)"})
    return g.sort_values(["Unidad", "Mes"], ascending=[False, True]).round(1)
