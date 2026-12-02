"""Genera el informe PBIR (4 páginas) sobre el modelo estrella.

Uso: python build_report.py CARPETA_SALIDA RUTA_TEMA_BASE.json
"""
import hashlib, json, os, shutil, sys

OUT, THEME = sys.argv[1], sys.argv[2]
NAME = "Indicadores TG"
RPT = os.path.join(OUT, f"{NAME}.Report")
DEF = os.path.join(RPT, "definition")
M = "_Medidas"
VC = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"


def hid(*parts):
    return hashlib.sha1("/".join(parts).encode()).hexdigest()[:20]


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def measure(name):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": M}}, "Property": name}},
            "queryRef": f"{M}.{name}"}


def column(table, col, active=True):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}},
         "queryRef": f"{table}.{col}"}
    if active:
        p["active"] = True
    return p


def title(text):
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{text}'")}}]}


def visual(page, key, vtype, x, y, w, h, query=None, objects=None, container=None, extra=None):
    v = {"visualType": vtype}
    if query:
        v["query"] = {"queryState": query}
    if objects:
        v["objects"] = objects
    if container:
        v["visualContainerObjects"] = container
    v["drillFilterOtherVisuals"] = True
    if extra:
        v.update(extra)
    name = hid(page, key)
    return name, {"$schema": VC, "name": name,
                  "position": {"x": x, "y": y, "z": 1000, "height": h, "width": w}, "visual": v}


def card(page, m, x, y, w=235, h=95):
    return visual(page, "card " + m, "card", x, y, w, h, {"Values": {"projections": [measure(m)]}},
                  objects={"labels": [{"properties": {"fontSize": lit("22D")}}],
                           "categoryLabels": [{"properties": {"show": lit("true")}}]})


def text_card(page, m, x, y, w, h):
    return visual(page, "text " + m, "card", x, y, w, h, {"Values": {"projections": [measure(m)]}},
                  objects={"labels": [{"properties": {"fontSize": lit("12D")}}],
                           "categoryLabels": [{"properties": {"show": lit("false")}}]})


def textbox(page, key, text, x, y, w, h, size="20pt", bold=True):
    style = {"fontSize": size}
    if bold:
        style["fontWeight"] = "bold"
    return visual(page, key, "textbox", x, y, w, h, objects={"general": [{"properties": {
        "paragraphs": [{"textRuns": [{"value": text, "textStyle": style}]}]}}]})


def date_slicer(page):
    f = {"Version": 2, "From": [{"Name": "d", "Entity": "Dim_Fecha", "Type": 0}], "Where": [{"Condition": {"And": {
        "Left": {"Comparison": {"ComparisonKind": 2, "Left": {"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "Fecha"}},
                                "Right": {"Literal": {"Value": "datetime'2024-01-01T00:00:00'"}}}},
        "Right": {"Comparison": {"ComparisonKind": 3, "Left": {"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "Fecha"}},
                                 "Right": {"Literal": {"Value": "datetime'2025-01-01T00:00:00'"}}}}}}}]}
    return visual(page, "slicer fecha", "slicer", 1040, 75, 225, 105,
                  {"Values": {"projections": [column("Dim_Fecha", "Fecha")]}},
                  objects={"data": [{"properties": {"mode": lit("'Between'"),
                                                    "startDate": lit("datetime'2024-01-01T00:00:00'"),
                                                    "endDate": lit("datetime'2024-12-31T00:00:00'")}}],
                           "general": [{"properties": {"filter": {"filter": f}}}],
                           "header": [{"properties": {"text": lit("'Período'")}}]},
                  extra={"syncGroup": {"groupName": "Fecha", "fieldChanges": True, "filterChanges": True}})


def region_slicer(page):
    return visual(page, "slicer region", "slicer", 1040, 190, 225, 250,
                  {"Values": {"projections": [column("Dim_Nodo", "Región")]}},
                  objects={"data": [{"properties": {"mode": lit("'Basic'")}}],
                           "header": [{"properties": {"text": lit("'Región'")}}]},
                  extra={"syncGroup": {"groupName": "Región", "fieldChanges": True, "filterChanges": True}})


def chart(page, key, vtype, x, y, w, h, roles, ttl, sort_measure=None, extra_objects=None):
    q = {}
    for role, projs in roles.items():
        q[role] = {"projections": projs}
    objects = {"labels": [{"properties": {"show": lit("true")}}]}
    if extra_objects:
        objects.update(extra_objects)
    extra = None
    if sort_measure:
        extra = {"query": {"queryState": q, "sortDefinition": {"sort": [
            {"field": measure(sort_measure)["field"], "direction": "Descending"}], "isDefaultSort": True}}}
    n, v = visual(page, key, vtype, x, y, w, h, q, objects=objects, container=title(ttl))
    if extra:
        v["visual"]["query"] = extra["query"]
    return n, v


PAGES = []


def page(key, display, visuals):
    PAGES.append((hid("page", key), display, visuals))


def header(p, subtitle):
    return [textbox(p, "titulo", "Indicadores de asistencia técnica · INTI", 20, 10, 700, 40),
            textbox(p, "subtitulo", subtitle, 20, 45, 700, 28, size="12pt", bold=False),
            text_card(p, "Período seleccionado", 1040, 8, 225, 30),
            text_card(p, "Región seleccionada", 1040, 38, 225, 30),
            date_slicer(p), region_slicer(p)]


def card_row(p, measures, y, x0=20, w=235, gap=10):
    return [card(p, m, x0 + i * (w + gap), y, w) for i, m in enumerate(measures)]


# 1. Resumen
p = "resumen"
page(p, "Resumen", header(p, "Resumen del período y la región seleccionados") +
     card_row(p, ["Horas totales", "Horas de visita", "Horas de capacitación", "Visitas"], 80) +
     card_row(p, ["AT activas", "Clientes en AT", "Proyectos activos", "Asesores activos"], 185) +
     [chart(p, "horas vinculo", "barChart", 20, 295, 500, 410,
            {"Category": [column("Fact_Visitas", "Vínculo")], "Y": [measure("Horas de visita")]},
            "Horas de visita por vínculo", sort_measure="Horas de visita"),
      chart(p, "at tipo", "clusteredColumnChart", 530, 295, 490, 410,
            {"Category": [column("Dim_Asistencia", "Tipo")], "Y": [measure("AT activas")]},
            "AT activas por tipo", sort_measure="AT activas")])

# 2. Asistencias técnicas
p = "asistencias"
page(p, "Asistencias técnicas", header(p, "AT activas, cobertura de visitas y última visita por cliente") +
     card_row(p, ["AT visitadas últimos 30 días", "Visitas a AT últimos 30 días", "Cobertura de visitas 30 días",
                  "Horas por AT activa"], 80) +
     [chart(p, "evolucion at", "lineChart", 20, 185, 600, 520,
            {"Category": [column("Dim_Fecha", "Fecha")], "Y": [measure("AT activas")],
             "Series": [column("Dim_Asistencia", "Tipo")]},
            "AT activas por día y tipo",
            extra_objects={"labels": [{"properties": {"show": lit("false")}}]}),
      visual(p, "tabla clientes", "tableEx", 630, 185, 390, 520,
             {"Values": {"projections": [column("Dim_Cliente", "Nombre", False), measure("AT activas"),
                                         measure("Última visita")]}},
             container=title("Última visita por cliente con AT activa"))])

# 3. Capacitaciones e I+D
p = "capacitaciones"
page(p, "Capacitaciones e I+D", header(p, "Capacitaciones activas, módulos dictados y actividades de I+D") +
     card_row(p, ["Capacitaciones activas", "Asistentes a capacitaciones", "Empresas en capacitaciones",
                  "Actividades I+D"], 80) +
     card_row(p, ["Módulos dictados", "Horas de capacitación"], 185) +
     [chart(p, "horas tema", "barChart", 20, 295, 500, 410,
            {"Category": [column("Fact_Modulos", "Tema")], "Y": [measure("Horas de capacitación")]},
            "Horas de capacitación por tema", sort_measure="Horas de capacitación"),
      chart(p, "id tipo", "barChart", 530, 295, 490, 410,
            {"Category": [column("Fact_ActividadesID", "Tipo")], "Y": [measure("Actividades I+D")]},
            "Actividades de I+D por tipo", sort_measure="Actividades I+D")])

# 4. Asesores
p = "asesores"
page(p, "Asesores", header(p, "Asesores activos, carga por asesor y dedicación") +
     card_row(p, ["Asesores activos", "AT activas por asesor", "Clientes por asesor", "Dedicación (FTE)"], 80) +
     [chart(p, "horas dedicacion", "lineChart", 20, 185, 600, 520,
            {"Category": [column("Dim_Fecha", "Año-Mes")], "Y": [measure("Horas de visita")],
             "Y2": [measure("Dedicación (FTE)")]},
            "Horas de visita y dedicación por mes",
            extra_objects={"labels": [{"properties": {"show": lit("false")}}],
                           "categoryAxis": [{"properties": {"axisType": lit("'Categorical'")}}]}),
      visual(p, "matriz region anio", "pivotTable", 630, 185, 390, 520,
             {"Rows": {"projections": [column("Dim_Nodo", "Región")]},
              "Columns": {"projections": [column("Dim_Fecha", "Año")]},
              "Values": {"projections": [measure("AT activas")]}},
             container=title("AT activas por región y año"))])

# ---------------------------------------------------------------- Escritura
if os.path.exists(RPT):
    shutil.rmtree(RPT)
os.makedirs(os.path.join(RPT, "StaticResources", "SharedResources", "BaseThemes"))
shutil.copy(THEME, os.path.join(RPT, "StaticResources", "SharedResources", "BaseThemes", "CY21SU04.json"))


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:  # sin BOM
        json.dump(obj, f, ensure_ascii=False, indent=2)


dump(os.path.join(RPT, "definition.pbir"),
     {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
dump(os.path.join(RPT, ".platform"), {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
    "metadata": {"type": "Report", "displayName": NAME},
    "config": {"version": "2.0", "logicalId": "8d3f6b1e-2c4a-4f7e-9b1d-5a6c7e8f9a0b"}})
dump(os.path.join(DEF, "version.json"), {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
    "version": "2.0.0"})
dump(os.path.join(DEF, "report.json"), {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.4.0/schema.json",
    "themeCollection": {"baseTheme": {"name": "CY21SU04", "reportVersionAtImport": {
        "visual": "1.8.58", "report": "2.0.58", "page": "1.3.58"}, "type": "SharedResources"}},
    "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [
        {"name": "CY21SU04", "path": "BaseThemes/CY21SU04.json", "type": "BaseTheme"}]}],
    "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                 "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                 "useEnhancedTooltips": True}})
dump(os.path.join(DEF, "pages", "pages.json"), {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
    "pageOrder": [pid for pid, _, _ in PAGES], "activePageName": PAGES[0][0]})
nvis = 0
for pid, display, visuals in PAGES:
    base = os.path.join(DEF, "pages", pid)
    dump(os.path.join(base, "page.json"), {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
        "name": pid, "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280})
    for z, (vid, v) in enumerate(visuals):
        v["position"]["z"] = (z + 1) * 1000
        dump(os.path.join(base, "visuals", vid, "visual.json"), v)
        nvis += 1

dump(os.path.join(OUT, f"{NAME}.pbip"), {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
    "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
    "settings": {"enableAutoRecovery": True}})
with open(os.path.join(OUT, ".gitignore"), "w") as f:
    f.write("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
print(f"{len(PAGES)} páginas, {nvis} visuales -> {RPT}")
