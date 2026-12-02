"""Cálculo de referencia de las 16 métricas, independiente de Power BI.

Uso: python metricas_ref.py CARPETA_DATOS [SALIDA.md]
Implementa docs/metricas.md con pandas; sirve para verificar Power BI, Tableau y Evidence.
"""
import sys
import pandas as pd

D = sys.argv[1].rstrip("/") + "/"
r = lambda f: pd.read_csv(D + f + ".csv", dtype=str)


def dt(s):
    return pd.to_datetime(s, format="%Y-%m-%d")


def horas(df):
    ini = pd.to_datetime(df["Hora inicio"], format="%H:%M", errors="coerce")
    fin = pd.to_datetime(df["Hora fin"], format="%H:%M", errors="coerce")
    return (fin - ini).dt.total_seconds() / 3600


nodos = r("nodos")
ase = r("asesores").rename(columns={"ID_Asesor (Legajo)": "ID_Asesor", "Nodo": "ID_Nodo"})
at = r("asistencias").rename(columns={"Cliente": "ID_Cliente"})
at = at.merge(r("asistencias_region")[["ID_Asistencia", "ID_Nodo"]], on="ID_Asistencia", how="left")
at["ini"], at["fin"] = dt(at["Fecha inicio"]), dt(at["Fecha fin"])
at["Region"] = at["ID_Nodo"].map(nodos.set_index("ID_Nodo")["Region"])
vis = r("visitas").rename(columns={"Cliente": "ID_Cliente"})
vis["Fecha"] = dt(vis["Fecha"])
vis["Horas"] = horas(vis)
vis["tipo"] = "A" + vis.ID_Asistencia.notna().astype(int).astype(str) + "P" + vis.ID_Proyecto.notna().astype(int).astype(str)
vis["RegionAT"] = vis["ID_Asistencia"].map(at.set_index("ID_Asistencia")["Region"])
va = r("visitas_asesores").rename(columns={"ID_Asesor (Legajo)": "ID_Asesor"}).dropna().drop_duplicates()
mod = r("modulos").rename(columns={"ID_Módulo": "ID_Modulo", "ID_Capacitación": "ID_Capacitacion"})
mod["Fecha"] = dt(mod["Fecha"])
mod["Horas"] = horas(mod)
ma = r("modulos_asesores").rename(columns={"ID_Módulo": "ID_Modulo", "ID_Asesor (Legajo)": "ID_Asesor"}).drop_duplicates()
cap = r("capacitaciones").rename(columns={"ID_Capacitación": "ID_Capacitacion"})
cap["ini"], cap["fin"] = dt(cap["Fecha inicio"]), dt(cap["Fecha fin"])
cap[["Asistentes", "Empresas"]] = cap[["Asistentes", "Empresas"]].apply(pd.to_numeric)
idact = r("id_actividades").rename(columns={"ID_I+D": "ID_Actividad"})
idact["Fecha"] = dt(idact["Fecha"])
ida = r("id_asesores").rename(columns={"ID_I+D": "ID_Actividad", "ID_Asesor (Legajo)": "ID_Asesor"}).drop_duplicates()
proy = r("proyectos")
proy["ini"], proy["fin"] = dt(proy["Fecha inicio"]), dt(proy["Fecha fin"])
ded = r("dedicacion").rename(columns={"ID_Asesor (Legajo)": "ID_Asesor"})
ded["Dedicación"] = ded["Dedicación"].astype(float)
ded["Fecha"] = pd.to_datetime(ded["Año"] + "-" + ded["Mes"].str.zfill(2) + "-01")

region_asesor = ase.set_index("ID_Asesor")["ID_Nodo"].map(nodos.set_index("ID_Nodo")["Region"])


def asesores_de(regiones):
    return set(region_asesor[region_asesor.isin(regiones)].index)


def activo(df, a, b):
    return (df["ini"] <= b) & (df["fin"].isna() | (df["fin"] >= a))


def metricas(a, b, regiones=None):
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    filtro = regiones is not None
    reg_as = asesores_de(regiones) if filtro else None
    w30 = (b - pd.Timedelta(days=29), b)

    def visitas_en(x, y):
        v = vis[(vis.Fecha >= x) & (vis.Fecha <= y)]
        con = v[v.ID_Asistencia.notna()]
        sin = v[v.ID_Asistencia.isna()]
        if filtro:
            con = con[con.RegionAT.isin(regiones)]
            sin = sin[sin.ID_Visita.isin(va[va.ID_Asesor.isin(reg_as)].ID_Visita)]
        return pd.concat([con, sin])

    def por_asesor(df, puente, key):
        if not filtro:
            return df
        return df[df[key].isin(puente[puente.ID_Asesor.isin(reg_as)][key])]

    m = {}
    v = visitas_en(a, b)
    m["Horas de visita"] = v.Horas.sum()
    for t in ["A1P0", "A1P1", "A0P1", "A0P0"]:
        m[f"Horas {t}"] = v[v.tipo == t].Horas.sum()
    m["Visitas"] = v.ID_Visita.nunique()
    v30 = visitas_en(*w30)
    m["Visitas últimos 30 días"] = v30.ID_Visita.nunique()
    mo = por_asesor(mod[(mod.Fecha >= a) & (mod.Fecha <= b)], ma, "ID_Modulo")
    m["Horas de capacitación"] = mo.Horas.sum()
    m["Módulos dictados"] = mo.ID_Modulo.nunique()
    m["Horas totales"] = m["Horas de visita"] + m["Horas de capacitación"]
    ats = at[activo(at, a, b)]
    if filtro:
        ats = ats[ats.Region.isin(regiones)]
    m["AT activas"] = ats.ID_Asistencia.nunique()
    m["Clientes en AT"] = ats.ID_Cliente.dropna().nunique()
    v30at = v30[v30.ID_Asistencia.notna()]
    m["AT visitadas últimos 30 días"] = v30at.ID_Asistencia.nunique()
    m["Visitas a AT últimos 30 días"] = len(v30at)
    at_reg = at if not filtro else at[at.Region.isin(regiones)]
    visitados = set(at_reg[at_reg.ID_Asistencia.isin(v30at.ID_Asistencia)].ID_Cliente.dropna())
    m["Clientes visitados últimos 30 días"] = len(set(ats.ID_Cliente.dropna()) & visitados)
    m["Cobertura de visitas 30 días"] = m["Clientes visitados últimos 30 días"] / m["Clientes en AT"] if m["Clientes en AT"] else None
    pr = proy[activo(proy, a, b)]
    if filtro:
        pr = pr[pr.ID_Proyecto.isin(at_reg.ID_Proyecto.dropna())]
    m["Proyectos activos"] = pr.ID_Proyecto.nunique()
    ca = cap[activo(cap, a, b)]
    if filtro:
        ca = ca[ca.ID_Capacitacion.isin(mod[mod.ID_Modulo.isin(ma[ma.ID_Asesor.isin(reg_as)].ID_Modulo)].ID_Capacitacion)]
    m["Capacitaciones activas"] = len(ca)
    m["Asistentes a capacitaciones"] = ca.Asistentes.sum()
    m["Empresas en capacitaciones"] = ca.Empresas.sum()
    ia = por_asesor(idact[(idact.Fecha >= a) & (idact.Fecha <= b)], ida, "ID_Actividad")
    m["Actividades I+D"] = ia.ID_Actividad.nunique()
    vp = vis[(vis.Fecha >= a) & (vis.Fecha <= b)]
    activos = (set(va[va.ID_Visita.isin(vp.ID_Visita)].ID_Asesor)
               | set(ma[ma.ID_Modulo.isin(mod[(mod.Fecha >= a) & (mod.Fecha <= b)].ID_Modulo)].ID_Asesor)
               | set(ida[ida.ID_Actividad.isin(idact[(idact.Fecha >= a) & (idact.Fecha <= b)].ID_Actividad)].ID_Asesor))
    if filtro:
        activos &= reg_as
    m["Asesores activos"] = len(activos)
    m["AT activas por asesor"] = m["AT activas"] / len(activos) if activos else None
    m["Clientes por asesor"] = m["Clientes en AT"] / len(activos) if activos else None
    m["Horas por AT activa"] = ((m["Horas A1P0"] + m["Horas A1P1"] + m["Horas A0P1"]) / m["AT activas"]
                                if m["AT activas"] else None)
    d = ded[(ded.Fecha >= a) & (ded.Fecha <= b)]
    if filtro:
        d = d[d.ID_Asesor.isin(reg_as)]
    por_mes = d.groupby("Fecha")["Dedicación"].sum()
    m["Dedicación (FTE)"] = por_mes.mean() if len(por_mes) else None
    return m


ESCENARIOS = [
    ("Todo el período", "2012-01-01", "2025-09-30", None),
    ("Año 2023", "2023-01-01", "2023-12-31", None),
    ("Marzo 2024", "2024-03-01", "2024-03-31", None),
    ("Año 2023, región Pampa", "2023-01-01", "2023-12-31", ["Pampa"]),
    ("Año 2023, regiones Centro y NOA", "2023-01-01", "2023-12-31", ["Centro", "NOA"]),
    ("Marzo 2024, región Buenos Aires", "2024-03-01", "2024-03-31", ["Buenos Aires"]),
]


def fmt(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "(vacío)"
    if isinstance(x, float) and not float(x).is_integer():
        return f"{x:,.2f}"
    return f"{int(x):,}"


if __name__ == "__main__":
    res = {n: metricas(a, b, rg) for n, a, b, rg in ESCENARIOS}
    df = pd.DataFrame(res)
    lines = ["| Medida | " + " | ".join(df.columns) + " |", "| --- |" + " --- |" * len(df.columns)]
    for idx, row in df.iterrows():
        lines.append(f"| {idx} | " + " | ".join(fmt(v) for v in row) + " |")
    table = "\n".join(lines)
    print(table)
    if len(sys.argv) > 2:
        open(sys.argv[2], "w").write(table + "\n")
