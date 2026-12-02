"""Correcciones de calidad de datos sobre los CSV publicados.

Uso: python clean_csv.py CARPETA_DATOS
Cada corrección se imprime y queda documentada en docs/diccionario_de_datos.md.
"""
import csv, os, re, sys

D = sys.argv[1]
HHMM = re.compile(r"^\d{2}:\d{2}$")
log = []


def load(name):
    with open(os.path.join(D, name), newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        head = next(r)
        return head, [row for row in r]


def save(name, head, rows):
    with open(os.path.join(D, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(head)
        w.writerows(rows)


def fix_value(name, head, rows, key, keyval, col, new, why):
    k, c = head.index(key), head.index(col)
    for row in rows:
        if row[k] == keyval:
            log.append(f"{name}: {key}={keyval} {col} '{row[c]}' -> '{new}' ({why})")
            row[c] = new


# 0. Celdas que contienen el nombre de su propia columna (encabezado pegado como dato) -> vacías
for name in sorted(f for f in os.listdir(D) if f.endswith(".csv")):
    h, rows = load(name)
    n = 0
    for row in rows:
        for i, col in enumerate(h):
            if row[i] == col:
                log.append(f"{name}: {h[0]}={row[0]} {col} '{row[i]}' -> '' (encabezado cargado como dato)")
                row[i] = ""
                n += 1
    if n:
        save(name, h, rows)

# 1. Visitas
h, rows = load("visitas.csv")
fix_value("visitas.csv", h, rows, "ID_Visita", "7923", "ID_Asistencia", "",
          "fila con el texto del encabezado en lugar de un ID")
for row in rows:
    c = h.index("Hora inicio")
    if not HHMM.match(row[c]):
        new = "09:00" if row[c] == "1900-01-09" else ""
        log.append(f"visitas.csv: ID_Visita={row[0]} Hora inicio '{row[c]}' -> '{new}' "
                   "(se cargó el número 9 en lugar de 09:00)")
        row[c] = new
save("visitas.csv", h, rows)

# 2. Módulos: fecha cargada en la columna de hora -> hora desconocida
h, rows = load("modulos.csv")
fix_value("modulos.csv", h, rows, "ID_Módulo", "1842", "Fecha", "2021-03-26",
          "año mal tipeado; la capacitación terminó ese día")
for col in ("Hora inicio", "Hora fin"):
    c = h.index(col)
    for row in rows:
        if row[c] and not HHMM.match(row[c]):
            log.append(f"modulos.csv: ID_Módulo={row[0]} {col} '{row[c]}' -> '' (fecha cargada en la columna de hora)")
            row[c] = ""
save("modulos.csv", h, rows)

# 3. Asistencias: año imposible
for name in ("asistencias.csv", "asistencias_region.csv"):
    h, rows = load(name)
    fix_value(name, h, rows, "ID_Asistencia", "2372", "Fecha inicio", "2020-07-06",
              "año mal tipeado; sus visitas son de marzo de 2021")
    save(name, h, rows)

# 3b. asistencias_region.csv repite columnas de asistencias.csv con una versión vieja:
#     se copian los valores de asistencias.csv (la fuente corregida)
h, rows = load("asistencias.csv")
base = {row[0]: dict(zip(h, row)) for row in rows}
h2, rows2 = load("asistencias_region.csv")
n = 0
for row in rows2:
    src = base.get(row[0])
    if not src:
        continue
    for col in ("Tipo", "ID_Proyecto", "Cliente", "Fecha inicio", "Fecha fin"):
        c = h2.index(col)
        if row[c] != src[col]:
            row[c] = src[col]
            n += 1
h3, rows3 = load("clientes.csv")
cli = {row[0]: dict(zip(h3, row)) for row in rows3}
for row in rows2:
    c = cli.get(row[h2.index("Cliente")])
    for col, src in (("Nombre Cliente", "Nombre"), ("Localidad", "Localidad"), ("Rubro", "Rubro")):
        i = h2.index(col)
        new = c[src] if c else ""
        if row[i] != new:
            row[i] = new
            n += 1
if n:
    log.append(f"asistencias_region.csv: {n} valores alineados con asistencias.csv y clientes.csv")
save("asistencias_region.csv", h2, rows2)

# 3c. Capacitaciones con horas en lugar de fechas (sin módulos para deducirlas) -> fechas vacías
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
h, rows = load("capacitaciones.csv")
for row in rows:
    for col in ("Fecha inicio", "Fecha fin"):
        c = h.index(col)
        if row[c] and not DATE.match(row[c]):
            log.append(f"capacitaciones.csv: ID_Capacitación={row[0]} {col} '{row[c]}' -> '' (hora cargada en la columna de fecha)")
            row[c] = ""
save("capacitaciones.csv", h, rows)

# 4. Dedicación: un registro por asesor y mes (gana el último cargado)
h, rows = load("dedicacion.csv")
seen = {}
for i, row in enumerate(rows):
    seen[(row[0], row[1], row[2])] = i
keep = sorted(seen.values())
if len(keep) != len(rows):
    log.append(f"dedicacion.csv: {len(rows) - len(keep)} filas repetidas por asesor y mes eliminadas (gana la última)")
save("dedicacion.csv", h, [rows[i] for i in keep])

# 5. Tablas puente: filas repetidas
for name in ("visitas_asesores.csv", "modulos_asesores.csv", "id_asesores.csv"):
    h, rows = load(name)
    out, s = [], set()
    for row in rows:
        t = tuple(row)
        if t not in s:
            s.add(t)
            out.append(row)
    if len(out) != len(rows):
        log.append(f"{name}: {len(rows) - len(out)} filas repetidas eliminadas")
    save(name, h, out)

print("\n".join(log))
