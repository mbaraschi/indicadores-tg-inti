"""Arma la tabla única para Tableau Public (una fila por hecho, columna Entidad).

Uso: python tableau_prep.py CARPETA_DATOS SALIDA.xlsx
Solo une y da forma a los CSV; las reglas de las métricas (período, últimos 30 días,
qué región corresponde) se calculan en Tableau.
"""
import sys
import pandas as pd

D = sys.argv[1].rstrip("/") + "/"
r = lambda f: pd.read_csv(D + f + ".csv", dtype=str)


def horas(df):
    ini = pd.to_datetime(df["Hora inicio"], format="%H:%M", errors="coerce")
    fin = pd.to_datetime(df["Hora fin"], format="%H:%M", errors="coerce")
    return (fin - ini).dt.total_seconds() / 3600


def pipes(values):
    vals = sorted({v for v in values if isinstance(v, str) and v})
    return "|" + "|".join(vals) + "|" if vals else ""


nodos = r("nodos").set_index("ID_Nodo")["Region"]
ase = r("asesores").rename(columns={"ID_Asesor (Legajo)": "ID_Asesor"})
reg_ase = ase.set_index("ID_Asesor")["Nodo"].map(nodos)
cli = r("clientes").set_index("ID_Cliente (CUIT)")["Nombre"]

at = r("asistencias").rename(columns={"Cliente": "ID_Cliente"})
at = at.merge(r("asistencias_region")[["ID_Asistencia", "ID_Nodo"]], on="ID_Asistencia", how="left")
at["RegionAT"] = at["ID_Nodo"].map(nodos)
reg_at = at.set_index("ID_Asistencia")["RegionAT"]

va = r("visitas_asesores").rename(columns={"ID_Asesor (Legajo)": "ID_Asesor"}).dropna().drop_duplicates()
ma = r("modulos_asesores").rename(columns={"ID_Módulo": "ID_Modulo", "ID_Asesor (Legajo)": "ID_Asesor"}).drop_duplicates()
ia = r("id_asesores").rename(columns={"ID_I+D": "ID", "ID_Asesor (Legajo)": "ID_Asesor"}).drop_duplicates()


def regiones_por(bridge, key):
    b = bridge.assign(R=bridge["ID_Asesor"].map(reg_ase))
    return b.groupby(key)["R"].agg(pipes)


rows = []

# AT
rows.append(pd.DataFrame({
    "Entidad": "AT", "ID": at.ID_Asistencia, "Tipo": at.Tipo,
    "Fecha inicio": at["Fecha inicio"], "Fecha fin": at["Fecha fin"],
    "ID_Asistencia": at.ID_Asistencia, "ID_Proyecto": at.ID_Proyecto, "ID_Cliente": at.ID_Cliente,
    "Cliente": at.ID_Cliente.map(cli), "Regiones AT": at.RegionAT.map(lambda x: pipes([x]))}))

# AT por mes (para el gráfico de evolución): una fila por AT y mes en que estuvo activa
fin_datos = pd.Timestamp("2025-09-30")
am = []
for _, a in at.iterrows():
    if pd.isna(a["Fecha inicio"]):
        continue
    ini = pd.Timestamp(a["Fecha inicio"])
    fin = pd.Timestamp(a["Fecha fin"]) if isinstance(a["Fecha fin"], str) else fin_datos
    for m in pd.date_range(ini.to_period("M").to_timestamp(), fin, freq="MS"):
        am.append((a.ID_Asistencia, a.Tipo, m.strftime("%Y-%m-%d"), pipes([a.RegionAT])))
am = pd.DataFrame(am, columns=["ID", "Tipo", "Fecha", "Regiones AT"])
am.insert(0, "Entidad", "AT por mes")
rows.append(am)

# Visitas
v = r("visitas").rename(columns={"Cliente": "ID_Cliente"})
v["Horas"] = horas(v)
vinc = {"A1P1": "AT y proyecto", "A1P0": "Solo AT", "A0P1": "Solo proyecto", "A0P0": "Sin AT ni proyecto"}
tipo = "A" + v.ID_Asistencia.notna().astype(int).astype(str) + "P" + v.ID_Proyecto.notna().astype(int).astype(str)
rows.append(pd.DataFrame({
    "Entidad": "Visita", "ID": v.ID_Visita, "Tipo": tipo, "Vínculo": tipo.map(vinc), "Fecha": v.Fecha,
    "Horas": v.Horas, "ID_Asistencia": v.ID_Asistencia, "ID_Proyecto": v.ID_Proyecto, "ID_Cliente": v.ID_Cliente,
    "Cliente": v.ID_Cliente.map(cli),
    "ID_Cliente AT": v.ID_Asistencia.map(at.set_index("ID_Asistencia")["ID_Cliente"]),
    "Regiones AT": v.ID_Asistencia.map(reg_at).map(lambda x: pipes([x])),
    "Regiones asesores": v.ID_Visita.map(regiones_por(va, "ID_Visita")).fillna("")}))

# Módulos
m = r("modulos").rename(columns={"ID_Módulo": "ID_Modulo", "ID_Capacitación": "ID_Capacitacion"})
m["Horas"] = horas(m)
reg_mod = regiones_por(ma, "ID_Modulo")
rows.append(pd.DataFrame({
    "Entidad": "Módulo", "ID": m.ID_Modulo, "Tipo": m.Tema, "Fecha": m.Fecha, "Horas": m.Horas,
    "ID_Capacitacion": m.ID_Capacitacion, "Regiones asesores": m.ID_Modulo.map(reg_mod).fillna("")}))

# Capacitaciones (región: la de los asesores de sus módulos)
c = r("capacitaciones").rename(columns={"ID_Capacitación": "ID_Capacitacion"})
mm = m.assign(R=m.ID_Modulo.map(reg_mod).fillna(""))
reg_cap = mm.groupby("ID_Capacitacion")["R"].agg(lambda s: pipes("|".join(s).split("|")))
rows.append(pd.DataFrame({
    "Entidad": "Capacitación", "ID": c.ID_Capacitacion, "Tipo": c.Tipo,
    "Fecha inicio": c["Fecha inicio"], "Fecha fin": c["Fecha fin"],
    "Asistentes": pd.to_numeric(c.Asistentes), "Empresas": pd.to_numeric(c.Empresas),
    "ID_Capacitacion": c.ID_Capacitacion, "Regiones asesores": c.ID_Capacitacion.map(reg_cap).fillna("")}))

# Actividades de I+D
i = r("id_actividades").rename(columns={"ID_I+D": "ID"})
rows.append(pd.DataFrame({
    "Entidad": "I+D", "ID": i.ID, "Tipo": i.Tipo, "Fecha": i.Fecha,
    "Regiones asesores": i.ID.map(regiones_por(ia, "ID")).fillna("")}))

# Proyectos (región: la de sus AT)
p = r("proyectos")
reg_proy = at.groupby("ID_Proyecto")["RegionAT"].agg(pipes)
rows.append(pd.DataFrame({
    "Entidad": "Proyecto", "ID": p.ID_Proyecto, "Tipo": p.Tipo,
    "Fecha inicio": p["Fecha inicio"], "Fecha fin": p["Fecha fin"], "ID_Proyecto": p.ID_Proyecto,
    "Regiones AT": p.ID_Proyecto.map(reg_proy).fillna("")}))

# Actividad de cada asesor (para "asesores activos"): visitas, módulos e I+D
act = pd.concat([
    va.merge(v[["ID_Visita", "Fecha"]], on="ID_Visita")[["ID_Asesor", "Fecha"]].assign(Tipo="Visita"),
    ma.merge(m[["ID_Modulo", "Fecha"]], on="ID_Modulo")[["ID_Asesor", "Fecha"]].assign(Tipo="Módulo"),
    ia.merge(i[["ID", "Fecha"]], on="ID")[["ID_Asesor", "Fecha"]].assign(Tipo="I+D")]).drop_duplicates()
rows.append(pd.DataFrame({
    "Entidad": "Actividad asesor", "ID": act.ID_Asesor, "Tipo": act.Tipo, "Fecha": act.Fecha,
    "ID_Asesor": act.ID_Asesor, "Regiones asesores": act.ID_Asesor.map(reg_ase).map(lambda x: pipes([x]))}))

# Dedicación mensual
d = r("dedicacion").rename(columns={"ID_Asesor (Legajo)": "ID_Asesor"})
rows.append(pd.DataFrame({
    "Entidad": "Dedicación", "ID": d.ID_Asesor, "Fecha": d["Año"] + "-" + d["Mes"].str.zfill(2) + "-01",
    "Dedicación": d["Dedicación"].astype(float), "ID_Asesor": d.ID_Asesor,
    "Regiones asesores": d.ID_Asesor.map(reg_ase).map(lambda x: pipes([x]))}))

cols = ["Entidad", "ID", "Tipo", "Vínculo", "Fecha", "Fecha inicio", "Fecha fin", "Horas", "ID_Asistencia",
        "ID_Proyecto", "ID_Capacitacion", "ID_Cliente", "ID_Cliente AT", "Cliente", "ID_Asesor", "Asistentes", "Empresas",
        "Dedicación", "Regiones AT", "Regiones asesores"]
out = pd.concat(rows, ignore_index=True).reindex(columns=cols)
for col in ("Fecha", "Fecha inicio", "Fecha fin"):
    out[col] = pd.to_datetime(out[col], format="%Y-%m-%d")
for col in ("Regiones AT", "Regiones asesores"):
    out[col] = out[col].fillna("").replace("", None)
with pd.ExcelWriter(sys.argv[2], engine="openpyxl") as w:
    out.to_excel(w, sheet_name="Hechos", index=False)
print(out.Entidad.value_counts().to_string(), "\nfilas:", len(out))
