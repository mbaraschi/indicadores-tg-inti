"""Genera el modelo semántico estrella (PBIP/TMDL) que lee los CSV publicados.

Uso: python build_star_model.py CARPETA_SALIDA
"""
import json, os, sys, uuid, textwrap

OUT = sys.argv[1]
NAME = "Indicadores TG"
URL = "https://raw.githubusercontent.com/mbaraschi/indicadores-tg-inti/main/datos/"
NS = uuid.UUID("6f1c2a52-6a5e-4c55-9a52-4f8b6c1d2e10")


def tag(*parts):
    """lineageTag estable (mismo valor en cada regeneración)."""
    return str(uuid.uuid5(NS, "/".join(parts)))


def q(name):
    """Nombre de objeto TMDL, entre comillas si hace falta."""
    return name if (name.isascii() and name.replace("_", "").isalnum()) else "'" + name.replace("'", "''") + "'"


def ind(text, n):
    return "\n".join(("\t" * n + line) if line.strip() else "" for line in textwrap.dedent(text).strip("\n").split("\n"))


# ---------------------------------------------------------------- Power Query
M_TYPE = {"int": "Int64.Type", "text": "type text", "date": "type date", "time": "type time",
          "num": "type number"}
TMDL_TYPE = {"int": "int64", "text": "string", "date": "dateTime", "time": "dateTime",
             "num": "double", "bool": "boolean"}


def m_types(cols):
    return "{" + ", ".join('{"%s", %s}' % (c, M_TYPE[t]) for c, t in cols) + "}"


def m_rename(pairs):
    return "{" + ", ".join('{"%s", "%s"}' % p for p in pairs) + "}"


HORAS = ('each if [Hora inicio] = null or [Hora fin] = null then null '
         'else Duration.TotalHours([Hora fin] - [Hora inicio]), type number')

TABLES = []  # (name, kind, source, columns, extra)


def table(name, source, columns, kind="m", hidden=False, extra=""):
    TABLES.append(dict(name=name, kind=kind, source=source, columns=columns, hidden=hidden, extra=extra))


# Dimensión nodos / regiones
table("Dim_Nodo", f"""
let
    Origen = LeerCSV("nodos.csv"),
    Tipos = Table.TransformColumnTypes(Origen, {m_types([("ID_Nodo", "int"), ("Nodo", "text"), ("Region", "text")])}, "en-US"),
    Renombrado = Table.RenameColumns(Tipos, {{{{"Region", "Región"}}}})
in
    Renombrado
""", [("ID_Nodo", "int", dict(hidden=True)), ("Nodo", "text", {}), ("Región", "text", {})])

# Dimensión asesores (+ legajos que aparecen en otras tablas sin estar registrados)
table("Dim_Asesor", f"""
let
    Origen = LeerCSV("asesores.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("ID_Asesor (Legajo)", "ID_Asesor"), ("Nodo", "ID_Nodo")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Asesor", "int"), ("Nombre", "text"), ("ID_Nodo", "int")])}, "en-US"),
    Registrados = Table.AddColumn(Tipos, "Registrado", each "Sí", type text),
    // Legajos usados en visitas, módulos, I+D o dedicación que no están en asesores.csv
    Usados = List.RemoveNulls(List.Distinct(List.Transform(List.Combine({{
        LeerCSV("visitas_asesores.csv")[#"ID_Asesor (Legajo)"],
        LeerCSV("modulos_asesores.csv")[#"ID_Asesor (Legajo)"],
        LeerCSV("id_asesores.csv")[#"ID_Asesor (Legajo)"],
        LeerCSV("dedicacion.csv")[#"ID_Asesor (Legajo)"]}}), Int64.From))),
    Faltantes = List.Difference(Usados, Tipos[ID_Asesor]),
    SinRegistrar = Table.FromRecords(
        List.Transform(Faltantes, each [ID_Asesor = _, Nombre = "Asesor " & Text.From(_) & " (sin registrar)", ID_Nodo = null, Registrado = "No"]),
        type table [ID_Asesor = Int64.Type, Nombre = text, ID_Nodo = Int64.Type, Registrado = text]),
    Todos = Table.Combine({{Registrados, SinRegistrar}}),
    // Nodo y región del asesor como atributos (para mostrar; el filtro de región se aplica en las medidas)
    Nodos = Table.TransformColumnTypes(LeerCSV("nodos.csv"), {m_types([("ID_Nodo", "int"), ("Nodo", "text"), ("Region", "text")])}, "en-US"),
    Unido = Table.NestedJoin(Todos, {{"ID_Nodo"}}, Nodos, {{"ID_Nodo"}}, "N", JoinKind.LeftOuter),
    ConNodo = Table.ExpandTableColumn(Unido, "N", {{"Nodo", "Region"}}, {{"Nodo", "Región"}})
in
    ConNodo
""", [("ID_Asesor", "int", dict(summarize="none")), ("Nombre", "text", {}), ("ID_Nodo", "int", dict(hidden=True)),
      ("Registrado", "text", {}), ("Nodo", "text", {}), ("Región", "text", {})])

table("Dim_Cliente", f"""
let
    Origen = LeerCSV("clientes.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("ID_Cliente (CUIT)", "ID_Cliente")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Cliente", "text"), ("Nombre", "text"), ("Localidad", "text"), ("Rubro", "text"), ("Actividad principal", "text")])}, "en-US")
in
    Tipos
""", [("ID_Cliente", "text", {}), ("Nombre", "text", {}), ("Localidad", "text", {}), ("Rubro", "text", {}),
      ("Actividad principal", "text", {})])

table("Dim_Proyecto", f"""
let
    Origen = LeerCSV("proyectos.csv"),
    Tipos = Table.TransformColumnTypes(Origen, {m_types([("ID_Proyecto", "int"), ("Tipo", "text"), ("Título", "text"), ("Fecha inicio", "date"), ("Fecha fin", "date")])}, "en-US")
in
    Tipos
""", [("ID_Proyecto", "int", dict(summarize="none")), ("Tipo", "text", {}), ("Título", "text", {}),
      ("Fecha inicio", "date", {}), ("Fecha fin", "date", {})])

# Asistencias técnicas: atributos de asistencias.csv + nodo de asistencias_region.csv
table("Dim_Asistencia", f"""
let
    Origen = LeerCSV("asistencias.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("Cliente", "ID_Cliente")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Asistencia", "int"), ("Tipo", "text"), ("ID_Proyecto", "int"), ("ID_Cliente", "text"), ("Fecha inicio", "date"), ("Fecha fin", "date")])}, "en-US"),
    Region = Table.TransformColumnTypes(
        Table.SelectColumns(LeerCSV("asistencias_region.csv"), {{"ID_Asistencia", "ID_Nodo"}}),
        {m_types([("ID_Asistencia", "int"), ("ID_Nodo", "int")])}, "en-US"),
    Unido = Table.NestedJoin(Tipos, {{"ID_Asistencia"}}, Region, {{"ID_Asistencia"}}, "R", JoinKind.LeftOuter),
    ConNodo = Table.ExpandTableColumn(Unido, "R", {{"ID_Nodo"}}),
    Estado = Table.AddColumn(ConNodo, "Abierta", each if [Fecha fin] = null then "Sí" else "No", type text),
    // Miembro -1 "Sin AT": las visitas sin AT apuntan acá en lugar de tener la clave vacía.
    // Así la seguridad por filas (RLS) no las descarta al filtrar esta dimensión.
    SinAT = Table.InsertRows(Estado, 0, {{[ID_Asistencia = -1, Tipo = "Sin AT", ID_Proyecto = null, ID_Cliente = null,
        #"Fecha inicio" = null, #"Fecha fin" = null, ID_Nodo = null, Abierta = null]}})
in
    SinAT
""", [("ID_Asistencia", "int", dict(summarize="none")), ("Tipo", "text", {}), ("ID_Proyecto", "int", dict(hidden=True)),
      ("ID_Cliente", "text", dict(hidden=True)), ("Fecha inicio", "date", {}), ("Fecha fin", "date", {}),
      ("ID_Nodo", "int", dict(hidden=True)), ("Abierta", "text", {})])

table("Fact_Visitas", f"""
let
    Origen = LeerCSV("visitas.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("Cliente", "ID_Cliente")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Visita", "int"), ("ID_Asistencia", "int"), ("ID_Proyecto", "int"), ("ID_Cliente", "text"), ("Fecha", "date"), ("Hora inicio", "time"), ("Hora fin", "time")])}, "en-US"),
    Horas = Table.AddColumn(Tipos, "Horas", {HORAS}),
    // Tipo según los vínculos: A = tiene AT, P = tiene proyecto (1 sí, 0 no)
    TipoVisita = Table.AddColumn(Horas, "Tipo de visita", each
        "A" & (if [ID_Asistencia] = null then "0" else "1") & "P" & (if [ID_Proyecto] = null then "0" else "1"), type text),
    Detalle = Table.AddColumn(TipoVisita, "Vínculo", each
        if [ID_Asistencia] <> null and [ID_Proyecto] <> null then "AT y proyecto"
        else if [ID_Asistencia] <> null then "Solo AT"
        else if [ID_Proyecto] <> null then "Solo proyecto"
        else "Sin AT ni proyecto", type text),
    // Clave para la relación con Dim_Asistencia: -1 = visita sin AT
    Clave = Table.AddColumn(Detalle, "AT_Clave", each if [ID_Asistencia] = null then -1 else [ID_Asistencia], Int64.Type)
in
    Clave
""", [("ID_Visita", "int", dict(summarize="none")), ("ID_Asistencia", "int", dict(hidden=True)),
      ("ID_Proyecto", "int", dict(hidden=True)), ("ID_Cliente", "text", dict(hidden=True)), ("Fecha", "date", {}),
      ("Hora inicio", "time", {}), ("Hora fin", "time", {}), ("Horas", "num", dict(hidden=True)),
      ("Tipo de visita", "text", {}), ("Vínculo", "text", {}),
      ("AT_Clave", "int", dict(hidden=True))])


def bridge(name, file, idcol, newid):
    table(name, f"""
let
    Origen = LeerCSV("{file}"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([(idcol, newid), ("ID_Asesor (Legajo)", "ID_Asesor")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([(newid, "int"), ("ID_Asesor", "int")])}, "en-US"),
    // Filas sin asesor o sin registro asociado no aportan nada a la tabla puente
    Completas = Table.SelectRows(Tipos, each [{newid}] <> null and [ID_Asesor] <> null),
    SinRepetidos = Table.Distinct(Completas)
in
    SinRepetidos
""", [(newid, "int", dict(hidden=True)), ("ID_Asesor", "int", dict(hidden=True))], hidden=True)


bridge("Bridge_VisitaAsesor", "visitas_asesores.csv", "ID_Visita", "ID_Visita")

table("Dim_Capacitacion", f"""
let
    Origen = LeerCSV("capacitaciones.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("ID_Capacitación", "ID_Capacitacion")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Capacitacion", "int"), ("Tipo", "text"), ("ID_Proyecto", "int"), ("Título", "text"), ("Asistentes", "int"), ("Empresas", "int"), ("Fecha inicio", "date"), ("Fecha fin", "date")])}, "en-US")
in
    Tipos
""", [("ID_Capacitacion", "int", dict(summarize="none")), ("Tipo", "text", {}), ("ID_Proyecto", "int", dict(hidden=True)),
      ("Título", "text", {}), ("Asistentes", "int", dict(hidden=True)), ("Empresas", "int", dict(hidden=True)),
      ("Fecha inicio", "date", {}), ("Fecha fin", "date", {})])

table("Fact_Modulos", f"""
let
    Origen = LeerCSV("modulos.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("ID_Módulo", "ID_Modulo"), ("ID_Capacitación", "ID_Capacitacion"), ("Título Módulo", "Título")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Modulo", "int"), ("ID_Capacitacion", "int"), ("Tema", "text"), ("Título", "text"), ("Localidad", "text"), ("Fecha", "date"), ("Hora inicio", "time"), ("Hora fin", "time")])}, "en-US"),
    Horas = Table.AddColumn(Tipos, "Horas", {HORAS})
in
    Horas
""", [("ID_Modulo", "int", dict(summarize="none")), ("ID_Capacitacion", "int", dict(hidden=True)), ("Tema", "text", {}),
      ("Título", "text", {}), ("Localidad", "text", {}), ("Fecha", "date", {}), ("Hora inicio", "time", {}),
      ("Hora fin", "time", {}), ("Horas", "num", dict(hidden=True))])

bridge("Bridge_ModuloAsesor", "modulos_asesores.csv", "ID_Módulo", "ID_Modulo")

table("Fact_ActividadesID", f"""
let
    Origen = LeerCSV("id_actividades.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("ID_I+D", "ID_Actividad")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Actividad", "int"), ("Tipo", "text"), ("Fecha", "date"), ("Título", "text"), ("Tema", "text")])}, "en-US")
in
    Tipos
""", [("ID_Actividad", "int", dict(summarize="none")), ("Tipo", "text", {}), ("Fecha", "date", {}),
      ("Título", "text", {}), ("Tema", "text", {})])

bridge("Bridge_IDAsesor", "id_asesores.csv", "ID_I+D", "ID_Actividad")

table("Fact_Dedicacion", f"""
let
    Origen = LeerCSV("dedicacion.csv"),
    Renombrado = Table.RenameColumns(Origen, {m_rename([("ID_Asesor (Legajo)", "ID_Asesor")])}),
    Tipos = Table.TransformColumnTypes(Renombrado, {m_types([("ID_Asesor", "int"), ("Año", "int"), ("Mes", "int"), ("Dedicación", "num")])}, "en-US"),
    // Primer día del mes, para relacionar con el calendario
    Fecha = Table.AddColumn(Tipos, "Fecha", each #date([Año], [Mes], 1), type date)
in
    Fecha
""", [("ID_Asesor", "int", dict(hidden=True)), ("Año", "int", dict(hidden=True)), ("Mes", "int", dict(hidden=True)),
      ("Dedicación", "num", dict(hidden=True)), ("Fecha", "date", dict(hidden=True))], hidden=False)

# Permisos para la seguridad por filas: un usuario puede tener varias regiones; "Todas" = sin restricción.
# Usuarios de ejemplo (ficticios) para probar con "Ver como" en Power BI Desktop.
table("Seguridad", """
let
    Usuarios = #table(type table [Email = text, Región = text], {
        {"admin@ejemplo.org", "Todas"},
        {"pampa@ejemplo.org", "Pampa"},
        {"centro.noa@ejemplo.org", "Centro"},
        {"centro.noa@ejemplo.org", "NOA"},
        {"buenosaires@ejemplo.org", "Buenos Aires"}})
in
    Usuarios
""", [("Email", "text", {}), ("Región", "text", {})], hidden=True)

# Calendario compartido (tabla calculada DAX)
DIM_FECHA_DAX = """
VAR Calendario = SELECTCOLUMNS ( CALENDAR ( DATE ( 2012, 1, 1 ), DATE ( 2025, 9, 30 ) ), "Fecha", [Date] )
RETURN
    ADDCOLUMNS (
        Calendario,
        "Año", YEAR ( [Fecha] ),
        "Mes", MONTH ( [Fecha] ),
        "Mes nombre", SWITCH ( MONTH ( [Fecha] ), 1, "Ene", 2, "Feb", 3, "Mar", 4, "Abr", 5, "May", 6, "Jun", 7, "Jul", 8, "Ago", 9, "Sep", 10, "Oct", 11, "Nov", 12, "Dic" ),
        "Año-Mes", FORMAT ( [Fecha], "yyyy-mm" ),
        "Trimestre", "T" & QUARTER ( [Fecha] )
    )
"""
table("Dim_Fecha", DIM_FECHA_DAX, [
    ("Fecha", "date", dict(key=True, summarize="none")), ("Año", "int", dict(summarize="none")),
    ("Mes", "int", dict(summarize="none")), ("Mes nombre", "text", dict(sortBy="Mes")),
    ("Año-Mes", "text", {}), ("Trimestre", "text", {})], kind="calculated", extra="dataCategory: Time")

# ---------------------------------------------------------------- Medidas
REGION = """VAR porRegion = ISCROSSFILTERED ( Dim_Nodo )
VAR nodos = VALUES ( Dim_Nodo[ID_Nodo] )"""
PERIODO = """VAR inicio = MIN ( Dim_Fecha[Fecha] )
VAR fin = MAX ( Dim_Fecha[Fecha] )"""
ULT30 = "DATESBETWEEN ( Dim_Fecha[Fecha], fin - 29, fin )"


def activo(t):
    return (f"NOT ISBLANK ( {t}[Fecha inicio] ) && {t}[Fecha inicio] <= fin"
            f" && ( ISBLANK ( {t}[Fecha fin] ) || {t}[Fecha fin] >= inicio )")


def sin_at(expr):
    return f"""-- Visitas sin AT: no tienen región propia, se filtran por la región del nodo del asesor.
-- El cliente se toma de la visita (relación inactiva) porque no hay AT de por medio.
{REGION}
VAR todas =
    CALCULATE (
        {expr},
        KEEPFILTERS ( ISBLANK ( Fact_Visitas[ID_Asistencia] ) ),
        CROSSFILTER ( Fact_Visitas[AT_Clave], Dim_Asistencia[ID_Asistencia], NONE ),
        USERELATIONSHIP ( Fact_Visitas[ID_Cliente], Dim_Cliente[ID_Cliente] )
    )
VAR porAsesor =
    CALCULATE (
        {expr},
        KEEPFILTERS ( ISBLANK ( Fact_Visitas[ID_Asistencia] ) ),
        CROSSFILTER ( Fact_Visitas[AT_Clave], Dim_Asistencia[ID_Asistencia], NONE ),
        USERELATIONSHIP ( Fact_Visitas[ID_Cliente], Dim_Cliente[ID_Cliente] ),
        CROSSFILTER ( Bridge_VisitaAsesor[ID_Visita], Fact_Visitas[ID_Visita], BOTH ),
        TREATAS ( nodos, Dim_Asesor[ID_Nodo] )
    )
RETURN
    IF ( porRegion, porAsesor, todas )"""


def por_asesor(expr, bridge, key, fact):
    return f"""{REGION}
RETURN
    IF (
        porRegion,
        CALCULATE (
            {expr},
            CROSSFILTER ( {bridge}[{key}], {fact}[{key}], BOTH ),
            TREATAS ( nodos, Dim_Asesor[ID_Nodo] )
        ),
        {expr}
    )"""


CAPS = f"""{PERIODO}
{REGION}
VAR capsDeLaRegion =
    CALCULATETABLE (
        VALUES ( Fact_Modulos[ID_Capacitacion] ),
        REMOVEFILTERS ( Dim_Fecha ),
        CROSSFILTER ( Bridge_ModuloAsesor[ID_Modulo], Fact_Modulos[ID_Modulo], BOTH ),
        TREATAS ( nodos, Dim_Asesor[ID_Nodo] )
    )
VAR activas =
    FILTER (
        Dim_Capacitacion,
        {activo("Dim_Capacitacion")}
            && ( NOT ( porRegion ) || Dim_Capacitacion[ID_Capacitacion] IN capsDeLaRegion )
    )"""

F_INT, F_HRS, F_DEC, F_PCT = "#,0", "#,0.0", "0.00", "0.0%"
MEASURES = []  # (name, folder, format, dax, hidden, description)


def measure(name, folder, fmt, dax, hidden=False, desc=""):
    MEASURES.append((name, folder, fmt, dax.strip("\n"), hidden, desc))


# 1-3 Visitas y horas de visita
measure("_Horas visita con AT", "Visitas", F_HRS, """
-- Visitas con AT: la región sale de la AT (Dim_Nodo -> Dim_Asistencia -> Fact_Visitas).
CALCULATE ( SUM ( Fact_Visitas[Horas] ), KEEPFILTERS ( NOT ISBLANK ( Fact_Visitas[ID_Asistencia] ) ) )
""", hidden=True)
measure("_Horas visita sin AT", "Visitas", F_HRS, sin_at("SUM ( Fact_Visitas[Horas] )"), hidden=True)
measure("Horas de visita", "Visitas", F_HRS, "[_Horas visita con AT] + [_Horas visita sin AT]",
        desc="Métrica 1. Horas de las visitas del período.")
for code, label in [("A1P0", "solo AT"), ("A1P1", "AT y proyecto"), ("A0P1", "solo proyecto"),
                    ("A0P0", "sin AT ni proyecto")]:
    measure(f"Horas {code}", "Visitas", F_HRS,
            f'CALCULATE ( [Horas de visita], KEEPFILTERS ( Fact_Visitas[Tipo de visita] = "{code}" ) )',
            desc=f"Métrica 1. Horas de visitas con {label}.")
measure("_Visitas con AT", "Visitas", F_INT, """
CALCULATE ( DISTINCTCOUNT ( Fact_Visitas[ID_Visita] ), KEEPFILTERS ( NOT ISBLANK ( Fact_Visitas[ID_Asistencia] ) ) )
""", hidden=True)
measure("_Visitas sin AT", "Visitas", F_INT, sin_at("DISTINCTCOUNT ( Fact_Visitas[ID_Visita] )"), hidden=True)
measure("Visitas", "Visitas", F_INT, "[_Visitas con AT] + [_Visitas sin AT]",
        desc="Métrica 2. Visitas distintas del período.")
measure("Visitas últimos 30 días", "Visitas", F_INT, f"""
VAR fin = MAX ( Dim_Fecha[Fecha] )
RETURN
    CALCULATE ( [Visitas], {ULT30} )
""", desc="Métrica 3. Visitas en los 30 días que terminan en el fin del período.")

# 4-5 Capacitación y horas totales
measure("Horas de capacitación", "Capacitaciones", F_HRS,
        "-- Región del asesor que dictó el módulo.\n" + por_asesor("SUM ( Fact_Modulos[Horas] )", "Bridge_ModuloAsesor", "ID_Modulo", "Fact_Modulos"),
        desc="Métrica 4. Horas de los módulos dictados en el período.")
measure("Módulos dictados", "Capacitaciones", F_INT,
        "-- Región del asesor que dictó el módulo.\n" + por_asesor("DISTINCTCOUNT ( Fact_Modulos[ID_Modulo] )", "Bridge_ModuloAsesor", "ID_Modulo", "Fact_Modulos"),
        desc="Métrica 4. Módulos dictados en el período.")
measure("Horas totales", "Horas", F_HRS, "[Horas de visita] + [Horas de capacitación]",
        desc="Métrica 5. Horas de visita + horas de capacitación.")

# 6-11 Asistencias técnicas
measure("AT activas", "Asistencias", F_INT, f"""
-- Activa en el período: empezó antes del fin del período y terminó después del inicio (o sigue abierta).
-- Con un día en el eje (gráfico de evolución) inicio = fin, y la regla queda "activa ese día".
{PERIODO}
RETURN
    COUNTROWS ( FILTER ( Dim_Asistencia, {activo("Dim_Asistencia")} ) )
""", desc="Métrica 6. AT activas en el período.")
measure("Clientes en AT", "Asistencias", F_INT, f"""
{PERIODO}
RETURN
    CALCULATE (
        DISTINCTCOUNTNOBLANK ( Dim_Asistencia[ID_Cliente] ),
        FILTER ( Dim_Asistencia, {activo("Dim_Asistencia")} )
    )
""", desc="Métrica 7. Empresas con al menos una AT activa.")
measure("AT visitadas últimos 30 días", "Asistencias", F_INT, f"""
VAR fin = MAX ( Dim_Fecha[Fecha] )
RETURN
    CALCULATE ( DISTINCTCOUNTNOBLANK ( Fact_Visitas[ID_Asistencia] ), {ULT30} )
""", desc="Métrica 8. AT con al menos una visita en los últimos 30 días.")
measure("Visitas a AT últimos 30 días", "Asistencias", F_INT, f"""
VAR fin = MAX ( Dim_Fecha[Fecha] )
RETURN
    CALCULATE (
        COUNTROWS ( Fact_Visitas ),
        {ULT30},
        KEEPFILTERS ( NOT ISBLANK ( Fact_Visitas[ID_Asistencia] ) )
    )
""", desc="Métrica 8. Visitas a AT en los últimos 30 días.")
measure("Clientes visitados últimos 30 días", "Asistencias", F_INT, f"""
-- Clientes con AT activa en el período que recibieron una visita a alguna de sus AT en los últimos 30 días.
{PERIODO}
VAR clientesActivos =
    CALCULATETABLE ( VALUES ( Dim_Asistencia[ID_Cliente] ), FILTER ( Dim_Asistencia, {activo("Dim_Asistencia")} ) )
VAR atVisitadas =
    CALCULATETABLE ( VALUES ( Fact_Visitas[ID_Asistencia] ), {ULT30} )
VAR clientesVisitados =
    CALCULATETABLE ( VALUES ( Dim_Asistencia[ID_Cliente] ), TREATAS ( atVisitadas, Dim_Asistencia[ID_Asistencia] ) )
RETURN
    COUNTROWS (
        FILTER ( INTERSECT ( clientesActivos, clientesVisitados ), NOT ISBLANK ( Dim_Asistencia[ID_Cliente] ) )
    )
""", desc="Métrica 9 (numerador).")
measure("Cobertura de visitas 30 días", "Asistencias", F_PCT,
        "DIVIDE ( [Clientes visitados últimos 30 días], [Clientes en AT] )",
        desc="Métrica 9. Clientes en AT visitados en los últimos 30 días ÷ clientes en AT.")
measure("Última visita", "Asistencias", "dd/mm/yyyy", """
-- Última visita a las AT de la fila hasta el fin del período; vacío si no tiene AT activas.
VAR fin = MAX ( Dim_Fecha[Fecha] )
RETURN
    IF (
        [AT activas] > 0,
        CALCULATE (
            MAX ( Fact_Visitas[Fecha] ),
            Dim_Fecha[Fecha] <= fin,
            KEEPFILTERS ( NOT ISBLANK ( Fact_Visitas[ID_Asistencia] ) )
        )
    )
""", desc="Métrica 10.")
measure("Proyectos activos", "Asistencias", F_INT, f"""
-- Con región elegida o con seguridad por filas: solo proyectos que tienen AT visibles
-- (VALUES de Dim_Asistencia respeta tanto el filtro de región como la RLS).
{PERIODO}
VAR restringido = ISCROSSFILTERED ( Dim_Nodo ) || [_Acceso restringido]
VAR proyectosConAT = VALUES ( Dim_Asistencia[ID_Proyecto] )
RETURN
    COUNTROWS (
        FILTER (
            Dim_Proyecto,
            {activo("Dim_Proyecto")}
                && ( NOT ( restringido ) || Dim_Proyecto[ID_Proyecto] IN proyectosConAT )
        )
    )
""", desc="Métrica 11. Proyectos activos en el período.")

# 12-13 Capacitaciones e I+D
measure("Capacitaciones activas", "Capacitaciones", F_INT, CAPS + "\nRETURN\n    COUNTROWS ( activas )",
        desc="Métrica 12. Región: la de los asesores que dictaron sus módulos.")
measure("Asistentes a capacitaciones", "Capacitaciones", F_INT,
        CAPS + "\nRETURN\n    SUMX ( activas, Dim_Capacitacion[Asistentes] )", desc="Métrica 12.")
measure("Empresas en capacitaciones", "Capacitaciones", F_INT,
        CAPS + "\nRETURN\n    SUMX ( activas, Dim_Capacitacion[Empresas] )",
        desc="Métrica 12. Participaciones: una empresa cuenta una vez por capacitación.")
measure("Actividades I+D", "I+D", F_INT,
        "-- Región de los asesores asignados a la actividad.\n" + por_asesor("DISTINCTCOUNT ( Fact_ActividadesID[ID_Actividad] )", "Bridge_IDAsesor", "ID_Actividad", "Fact_ActividadesID"),
        desc="Métrica 13.")

# 14 Asesores
measure("Asesores activos", "Asesores", F_INT, f"""
-- Asesores de la región (nodo del asesor) con al menos una visita, módulo o actividad de I+D en el período.
{REGION}
VAR enVisitas =
    CALCULATETABLE (
        VALUES ( Bridge_VisitaAsesor[ID_Asesor] ),
        CROSSFILTER ( Fact_Visitas[AT_Clave], Dim_Asistencia[ID_Asistencia], NONE )
    )
VAR enModulos = VALUES ( Bridge_ModuloAsesor[ID_Asesor] )
VAR enID = VALUES ( Bridge_IDAsesor[ID_Asesor] )
VAR activos = DISTINCT ( UNION ( enVisitas, enModulos, enID ) )
VAR deLaRegion = CALCULATETABLE ( VALUES ( Dim_Asesor[ID_Asesor] ), TREATAS ( nodos, Dim_Asesor[ID_Nodo] ) )
RETURN
    IF ( porRegion, COUNTROWS ( INTERSECT ( activos, deLaRegion ) ), COUNTROWS ( activos ) )
""", desc="Métrica 14.")
measure("AT activas por asesor", "Asesores", F_DEC, "DIVIDE ( [AT activas], [Asesores activos] )", desc="Métrica 14.")
measure("Clientes por asesor", "Asesores", F_DEC, "DIVIDE ( [Clientes en AT], [Asesores activos] )", desc="Métrica 14.")

# 15-16
measure("Horas por AT activa", "Horas", F_DEC,
        "-- Horas de visitas con AT y/o proyecto (excluye A0P0) por AT activa.\n"
        "DIVIDE ( [Horas A1P0] + [Horas A1P1] + [Horas A0P1], [AT activas] )", desc="Métrica 15.")
measure("Dedicación (FTE)", "Asesores", F_DEC, f"""
-- Equivalentes a tiempo completo: suma de la dedicación de los asesores en cada mes,
-- promediada entre los meses del período (en un mes es la suma de ese mes).
{REGION}
RETURN
    AVERAGEX (
        VALUES ( Dim_Fecha[Año-Mes] ),
        IF (
            porRegion,
            CALCULATE ( SUM ( Fact_Dedicacion[Dedicación] ), TREATAS ( nodos, Dim_Asesor[ID_Nodo] ) ),
            CALCULATE ( SUM ( Fact_Dedicacion[Dedicación] ) )
        )
    )
""", desc="Métrica 16.")

measure("_Acceso restringido", "Seguridad", "", """
-- Verdadero si la seguridad por filas limita al usuario a algunas regiones.
-- Sin RLS (o para un usuario con "Todas") la tabla Seguridad incluye "Todas".
NOT ( "Todas" IN VALUES ( Seguridad[Región] ) )
""", hidden=True)

# Textos
measure("Región seleccionada", "Textos", "", """
VAR regiones = VALUES ( Dim_Nodo[Región] )
RETURN
    IF (
        ISFILTERED ( Dim_Nodo[Región] ),
        IF ( COUNTROWS ( regiones ) = 1, "Región ", "Regiones " )
            & CONCATENATEX ( regiones, Dim_Nodo[Región], ", ", Dim_Nodo[Región], ASC ),
        "Todas las regiones"
    )
""")
measure("Período seleccionado", "Textos", "", """
"Del " & FORMAT ( MIN ( Dim_Fecha[Fecha] ), "dd/mm/yyyy" ) & " al " & FORMAT ( MAX ( Dim_Fecha[Fecha] ), "dd/mm/yyyy" )
""")

# ---------------------------------------------------------------- Relaciones
RELS = [
    ("Fact_Visitas", "Fecha", "Dim_Fecha", "Fecha", {}),
    ("Fact_Visitas", "AT_Clave", "Dim_Asistencia", "ID_Asistencia", {}),
    ("Fact_Visitas", "ID_Cliente", "Dim_Cliente", "ID_Cliente", {"isActive": "false"}),
    ("Fact_Visitas", "ID_Proyecto", "Dim_Proyecto", "ID_Proyecto", {"isActive": "false"}),
    ("Dim_Asistencia", "ID_Cliente", "Dim_Cliente", "ID_Cliente", {}),
    ("Dim_Asistencia", "ID_Proyecto", "Dim_Proyecto", "ID_Proyecto", {}),
    ("Dim_Asistencia", "ID_Nodo", "Dim_Nodo", "ID_Nodo", {}),
    ("Bridge_VisitaAsesor", "ID_Visita", "Fact_Visitas", "ID_Visita", {}),
    ("Bridge_VisitaAsesor", "ID_Asesor", "Dim_Asesor", "ID_Asesor", {}),
    ("Fact_Modulos", "Fecha", "Dim_Fecha", "Fecha", {}),
    ("Fact_Modulos", "ID_Capacitacion", "Dim_Capacitacion", "ID_Capacitacion", {}),
    ("Bridge_ModuloAsesor", "ID_Modulo", "Fact_Modulos", "ID_Modulo", {}),
    ("Bridge_ModuloAsesor", "ID_Asesor", "Dim_Asesor", "ID_Asesor", {}),
    ("Fact_ActividadesID", "Fecha", "Dim_Fecha", "Fecha", {}),
    ("Bridge_IDAsesor", "ID_Actividad", "Fact_ActividadesID", "ID_Actividad", {}),
    ("Bridge_IDAsesor", "ID_Asesor", "Dim_Asesor", "ID_Asesor", {}),
    ("Fact_Dedicacion", "Fecha", "Dim_Fecha", "Fecha", {}),
    ("Fact_Dedicacion", "ID_Asesor", "Dim_Asesor", "ID_Asesor", {}),
]

# ---------------------------------------------------------------- Escritura
SM = os.path.join(OUT, f"{NAME}.SemanticModel")
DEF = os.path.join(SM, "definition")
os.makedirs(os.path.join(DEF, "tables"), exist_ok=True)


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


FMT = {"date": "dd/mm/yyyy", "time": "HH:mm", "num": "#,0.00", "int": "0"}


def column_tmdl(tname, cname, ctype, opts, calculated):
    lines = [f"\tcolumn {q(cname)}", f"\t\tdataType: {TMDL_TYPE[ctype]}"]
    if opts.get("key"):
        lines.append("\t\tisKey")
    if ctype in FMT:
        lines.append(f"\t\tformatString: {FMT[ctype]}")
    if opts.get("hidden"):
        lines.append("\t\tisHidden")
    lines.append(f"\t\tlineageTag: {tag(tname, cname)}")
    summ = opts.get("summarize", "sum" if ctype in ("int", "num") and not opts.get("key") else "none")
    if ctype in ("int",) and cname.startswith("ID_"):
        summ = "none"
    lines.append(f"\t\tsummarizeBy: {summ}")
    if calculated:
        lines.append("\t\tisNameInferred")
        lines.append(f"\t\tsourceColumn: [{cname}]")
    else:
        lines.append(f"\t\tsourceColumn: {cname}")
    if opts.get("sortBy"):
        lines.append(f"\t\tsortByColumn: {q(opts['sortBy'])}")
    lines.append("")
    lines.append("\t\tannotation SummarizationSetBy = Automatic")
    return "\n".join(lines)


for t in TABLES:
    n = t["name"]
    out = [f"table {q(n)}"]
    if t["hidden"]:
        out.append("\tisHidden")
    if t["extra"]:
        out.append("\t" + t["extra"])
    out.append(f"\tlineageTag: {tag(n)}")
    out.append("")
    for cname, ctype, opts in t["columns"]:
        out.append(column_tmdl(n, cname, ctype, opts, t["kind"] == "calculated"))
        out.append("")
    if t["kind"] == "m":
        out.append(f"\tpartition {q(n)} = m")
        out.append("\t\tmode: import")
        out.append("\t\tsource =")
        out.append(ind(t["source"], 4))
        out.append("")
        out.append("\tannotation PBI_ResultType = Table")
    else:
        out.append(f"\tpartition {q(n)} = calculated")
        out.append("\t\tmode: import")
        out.append("\t\tsource =")
        out.append(ind(t["source"], 4))
    write(os.path.join(DEF, "tables", f"{n}.tmdl"), "\n".join(out) + "\n")

# Tabla de medidas
mt = ["table _Medidas", f"\tlineageTag: {tag('_Medidas')}", ""]
for name, folder, fmt, dax, hidden, desc in MEASURES:
    if desc:
        mt.append(f"\t/// {desc}")
    mt.append(f"\tmeasure {q(name)} =")
    mt.append(ind(dax, 3))
    if fmt:
        mt.append(f"\t\tformatString: {fmt}")
    if hidden:
        mt.append("\t\tisHidden")
    mt.append(f"\t\tdisplayFolder: {folder}")
    mt.append(f"\t\tlineageTag: {tag('_Medidas', name)}")
    mt.append("")
mt += ["\tcolumn Value", "\t\tdataType: int64", "\t\tisHidden", f"\t\tlineageTag: {tag('_Medidas', 'Value')}",
       "\t\tsummarizeBy: none", "\t\tisNameInferred", "\t\tsourceColumn: [Value]", "",
       "\t\tannotation SummarizationSetBy = Automatic", "",
       "\tpartition _Medidas = calculated", "\t\tmode: import", "\t\tsource = {0}", ""]
write(os.path.join(DEF, "tables", "_Medidas.tmdl"), "\n".join(mt))

# Relaciones
rl = []
for ft, fc, tt, tc, props in RELS:
    rl.append(f"relationship {tag('rel', ft, fc, tt, tc)}")
    for k, v in props.items():
        rl.append(f"\t{k}: {v}")
    rl.append(f"\tfromColumn: {q(ft)}.{q(fc)}")
    rl.append(f"\ttoColumn: {q(tt)}.{q(tc)}")
    rl.append("")
write(os.path.join(DEF, "relationships.tmdl"), "\n".join(rl))

# Seguridad por filas (RLS dinámica por región)
PERMITIDAS = ('VAR permitidas = CALCULATETABLE ( VALUES ( Seguridad[Región] ), '
              'Seguridad[Email] = USERPRINCIPALNAME () ) ')
TODAS = '"Todas" IN permitidas'
ASESORES_OK = 'CALCULATETABLE ( VALUES ( Dim_Asesor[ID_Asesor] ), Dim_Asesor[Región] IN permitidas )'
RLS = {
    "Seguridad": 'Seguridad[Email] = USERPRINCIPALNAME ()',
    # AT (y sus visitas, por la relación): región de la AT. El miembro -1 queda visible.
    "Dim_Asistencia": PERMITIDAS + 'RETURN ' + TODAS + ' || Dim_Asistencia[ID_Asistencia] = -1 || '
        'LOOKUPVALUE ( Dim_Nodo[Región], Dim_Nodo[ID_Nodo], Dim_Asistencia[ID_Nodo] ) IN permitidas',
    # Asesores (y por relación: dedicación y tablas puente): región del asesor
    "Dim_Asesor": PERMITIDAS + 'RETURN ' + TODAS + ' || Dim_Asesor[Región] IN permitidas',
    # Visitas sin AT: solo si algún asesor de la visita es de una región permitida
    "Fact_Visitas": PERMITIDAS + 'RETURN ' + TODAS + ' || NOT ISBLANK ( Fact_Visitas[ID_Asistencia] ) || '
        'Fact_Visitas[ID_Visita] IN CALCULATETABLE ( VALUES ( Bridge_VisitaAsesor[ID_Visita] ), '
        'TREATAS ( ' + ASESORES_OK + ', Bridge_VisitaAsesor[ID_Asesor] ) )',
    # Módulos y capacitaciones: región de los asesores que dictaron los módulos
    "Fact_Modulos": PERMITIDAS + 'RETURN ' + TODAS + ' || Fact_Modulos[ID_Modulo] IN CALCULATETABLE ( '
        'VALUES ( Bridge_ModuloAsesor[ID_Modulo] ), TREATAS ( ' + ASESORES_OK + ', Bridge_ModuloAsesor[ID_Asesor] ) )',
    "Dim_Capacitacion": PERMITIDAS + 'VAR modulos = CALCULATETABLE ( VALUES ( Bridge_ModuloAsesor[ID_Modulo] ), '
        'TREATAS ( ' + ASESORES_OK + ', Bridge_ModuloAsesor[ID_Asesor] ) ) '
        'RETURN ' + TODAS + ' || Dim_Capacitacion[ID_Capacitacion] IN CALCULATETABLE ( '
        'VALUES ( Fact_Modulos[ID_Capacitacion] ), TREATAS ( modulos, Fact_Modulos[ID_Modulo] ) )',
    # I+D: región de los asesores asignados
    "Fact_ActividadesID": PERMITIDAS + 'RETURN ' + TODAS + ' || Fact_ActividadesID[ID_Actividad] IN CALCULATETABLE ( '
        'VALUES ( Bridge_IDAsesor[ID_Actividad] ), TREATAS ( ' + ASESORES_OK + ', Bridge_IDAsesor[ID_Asesor] ) )',
}
os.makedirs(os.path.join(DEF, "roles"), exist_ok=True)
rl_lines = ["role 'Acceso por región'", "\tmodelPermission: read", ""]
for tname, expr in RLS.items():
    rl_lines.append(f"\ttablePermission {q(tname)} = {expr}")
    rl_lines.append("")
rl_lines.append(f"\tannotation PBI_Id = {tag('role')}")
write(os.path.join(DEF, "roles", "Acceso por región.tmdl"), "\n".join(rl_lines) + "\n")

# Parámetro + función de lectura
write(os.path.join(DEF, "expressions.tmdl"), f"""/// Carpeta de los CSV: URL de GitHub (por defecto) o carpeta local terminada en \\
expression 'Carpeta datos' = "{URL}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
	lineageTag: {tag('param')}

	annotation PBI_ResultType = Text

/// Lee un CSV de la carpeta de datos (UTF-8, separado por coma, con encabezados)
expression LeerCSV =
		(archivo as text) as table =>
		let
		    Ruta = #"Carpeta datos",
		    Contenido =
		        if Text.StartsWith(Ruta, "http")
		        then Web.Contents(Ruta, [RelativePath = archivo])
		        else File.Contents(Ruta & archivo),
		    Csv = Csv.Document(Contenido, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
		    Encabezados = Table.PromoteHeaders(Csv, [PromoteAllScalars = true]),
		    // Celdas vacías -> null, para que la conversión de tipos no falle
		    Nulos = Table.ReplaceValue(Encabezados, "", null, Replacer.ReplaceValue, Table.ColumnNames(Encabezados))
		in
		    Nulos
	lineageTag: {tag('LeerCSV')}

	annotation PBI_ResultType = Function
""")

order = [t["name"] for t in TABLES if t["kind"] == "m"]
refs = "\n".join(f"ref table {q(t['name'])}" for t in TABLES) + "\nref table _Medidas\n\nref role 'Acceso por región'\n"
write(os.path.join(DEF, "model.tmdl"), f"""model Model
	culture: es-AR
	defaultPowerBIDataSourceVersion: powerBI_V3
	sourceQueryCulture: es-AR
	dataAccessOptions
		legacyRedirects
		returnErrorValuesAsNull

annotation PBI_QueryOrder = {json.dumps(order + ['Carpeta datos', 'LeerCSV'], ensure_ascii=False)}

annotation __PBI_TimeIntelligenceEnabled = 0

annotation PBI_ProTooling = ["DevMode"]

{refs}""")
write(os.path.join(DEF, "database.tmdl"), "database\n\tcompatibilityLevel: 1606\n")
write(os.path.join(SM, "definition.pbism"), json.dumps({"version": "4.2", "settings": {}}, indent=2))
write(os.path.join(SM, ".platform"), json.dumps({
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
    "metadata": {"type": "SemanticModel", "displayName": NAME},
    "config": {"version": "2.0", "logicalId": tag("logical", "sm")}}, indent=2))
print(f"{len(TABLES) + 1} tablas, {len(MEASURES)} medidas, {len(RELS)} relaciones -> {SM}")
