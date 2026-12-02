# Indicadores de Asistencia Técnica – INTI (datos anonimizados)

Conjunto de datos y tableros de un programa de asistencia técnica a empresas del
**Instituto Nacional de Tecnología Industrial (INTI)**, preparado como proyecto de portfolio.
Los mismos datos y las mismas 16 métricas se implementan en tres herramientas:

| Herramienta | Estado | Dónde |
| --- | --- | --- |
| Power BI | En preparación | `powerbi/` |
| Tableau Public | En preparación | enlace próximamente |
| Evidence (código abierto) | En preparación | `evidence/` |

> **English summary.** Anonymized operational data from a technical-assistance program run by
> INTI (Argentina's National Institute of Industrial Technology): advisors in regional offices
> run technical assistances for client companies, visit them, take part in projects and
> deliver trainings. The same dataset and the same 16 metrics are rebuilt in Power BI,
> Tableau and Evidence. All company and people data is fictional; dates and figures were
> altered (see *Anonimización*). Labels are in Spanish.

## El programa

Asesores de INTI, organizados en **nodos** (centros regionales) agrupados en **7 regiones**,
realizan **asistencias técnicas (AT)** a empresas clientes. Cada AT es de tipo
*Diagnóstico*, *Relevamiento* o *Implementación* y se trabaja mediante **visitas**.
Las AT y visitas pueden formar parte de **proyectos**. Además, los asesores dictan
**capacitaciones** (organizadas en módulos) y registran **actividades de I+D**.

## Datos (`datos/`)

Archivos CSV en UTF-8, separados por coma, fechas en formato `AAAA-MM-DD` y horas `HH:MM`.

| Archivo | Una fila por | Filas | Clave |
| --- | --- | --- | --- |
| `asistencias.csv` | Asistencia técnica | 1.840 | `ID_Asistencia` |
| `asistencias_region.csv` | Asistencia técnica, con nodo y región | 1.840 | `ID_Asistencia` |
| `visitas.csv` | Visita a una empresa | 9.029 | `ID_Visita` |
| `visitas_asesores.csv` | Asesor en una visita | 13.608 | `ID_Visita` + `ID_Asesor (Legajo)` |
| `clientes.csv` | Empresa cliente | 1.523 | `ID_Cliente (CUIT)` |
| `proyectos.csv` | Proyecto | 139 | `ID_Proyecto` |
| `capacitaciones.csv` | Capacitación | 523 | `ID_Capacitación` |
| `modulos.csv` | Módulo (clase) de una capacitación | 943 | `ID_Módulo` |
| `modulos_asesores.csv` | Asesor en un módulo | 1.270 | `ID_Módulo` + `ID_Asesor (Legajo)` |
| `id_actividades.csv` | Actividad de I+D | 93 | `ID_I+D` |
| `id_asesores.csv` | Asesor en una actividad de I+D | 151 | `ID_I+D` + `ID_Asesor (Legajo)` |
| `asesores.csv` | Asesor | 118 | `ID_Asesor (Legajo)` |
| `dedicacion.csv` | Asesor × mes | 885 | `ID_Asesor (Legajo)` + `Año` + `Mes` |
| `nodos.csv` | Nodo (centro regional) | 27 | `ID_Nodo` |

El detalle de cada columna está en [`docs/diccionario_de_datos.md`](docs/diccionario_de_datos.md)
y la definición de cada métrica en [`docs/metricas.md`](docs/metricas.md).

## Modelo de datos

```mermaid
erDiagram
    CLIENTES ||--o{ ASISTENCIAS : "recibe"
    PROYECTOS ||--o{ ASISTENCIAS : "agrupa"
    PROYECTOS ||--o{ CAPACITACIONES : "agrupa"
    ASISTENCIAS ||--o{ VISITAS : "se trabaja en"
    VISITAS ||--o{ VISITAS_ASESORES : ""
    ASESORES ||--o{ VISITAS_ASESORES : ""
    CAPACITACIONES ||--o{ MODULOS : "se dicta en"
    MODULOS ||--o{ MODULOS_ASESORES : ""
    ASESORES ||--o{ MODULOS_ASESORES : ""
    ID_ACTIVIDADES ||--o{ ID_ASESORES : ""
    ASESORES ||--o{ ID_ASESORES : ""
    NODOS ||--o{ ASESORES : "pertenece a"
    ASESORES ||--o{ DEDICACION : "registra"
```

Las visitas sin asistencia (solo proyecto, o sin AT ni proyecto) se vinculan a la empresa
por `visitas.Cliente`. La región de una AT es la del asesor que la tomó
(`asistencias_region.csv`); la de una visita sin AT, capacitación o actividad de I+D es la
región del nodo de sus asesores.

## Anonimización

Los datos provienen de registros reales del programa y fueron transformados antes de
publicarse. **Ninguna cifra de este repositorio representa valores reales de INTI.**

- **Empresas:** CUIT reemplazado por un identificador ficticio `99-NNNNNNNN-N` (el prefijo 99
  no corresponde a ningún CUIT válido) y nombre reemplazado por un nombre de fantasía acorde al rubro.
- **Personas:** nombres y legajos de los asesores reemplazados por valores ficticios.
- **Textos:** títulos de proyectos, capacitaciones, módulos y actividades de I+D generados a
  partir de su tipo y tema. Se eliminaron observaciones, correos electrónicos y metadatos de carga.
- **Fechas:** todas desplazadas por un mismo intervalo (se conservan el día de la semana,
  el orden de los eventos y las duraciones).
- **Cifras:** duraciones, asistentes, empresas por capacitación y dedicación variadas
  levemente al azar, y alrededor de un 3 % de los registros eliminados al azar.
- **Se conservan:** nombre de la institución, nodos, regiones, tipos de AT, proyecto,
  capacitación e I+D, temas de capacitación, localidades y rubros.
- **Limpieza:** una fila por identificador (si un registro fue cargado dos veces con valores
  distintos se conserva la versión más reciente) y se descartaron visitas con fechas imposibles.
  Los errores de carga que quedaban (fechas en columnas de hora, años mal tipeados, filas repetidas)
  se corrigieron con [`scripts/clean_csv.py`](scripts/clean_csv.py) y están listados en
  [calidad de datos](docs/diccionario_de_datos.md#calidad-de-datos).

## Power BI (`powerbi/`)

Abrir `powerbi/Indicadores TG.pbip` con Power BI Desktop y actualizar. El modelo lee los CSV directamente
desde este repositorio (parámetro `Carpeta datos`, que también acepta una carpeta local terminada en `\`).

- **Modelo estrella:** dimensiones de fecha, nodo/región, cliente, proyecto, AT, capacitación y asesor;
  hechos de visitas, módulos, I+D y dedicación; tablas puente para los asesores de cada visita, módulo y
  actividad. Relaciones en una sola dirección, un único calendario y sin tablas de fecha automáticas.
- **Región:** un solo filtro (`Dim_Nodo[Región]`). Las AT y sus visitas siguen la región de la AT por las
  relaciones; visitas sin AT, capacitaciones, I+D, asesores y dedicación siguen la región del asesor,
  aplicada en cada medida con `TREATAS` y `CROSSFILTER`.
- **Verificación:** las medidas coinciden con [`docs/valores_referencia.md`](docs/valores_referencia.md).
- **Seguridad por filas (RLS):** rol dinámico *Acceso por región*. La tabla oculta `Seguridad` asigna a cada
  usuario (`USERPRINCIPALNAME()`) una o más regiones, o "Todas". La regla se aplica a AT, asesores, visitas,
  módulos, capacitaciones e I+D con la misma lógica de región que las medidas (región de la AT o del asesor).
  Las visitas sin AT apuntan a un miembro "Sin AT" (clave -1) para que la RLS no las descarte por tener la clave vacía.
  Un usuario limitado a una región ve exactamente lo mismo que el informe filtrado por esa región
  (verificado con [`scripts/rls_emula.py`](scripts/rls_emula.py)).
  Para probarlo: *Modelado → Ver como → Otro usuario* (por ejemplo `pampa@ejemplo.org` o `centro.noa@ejemplo.org`)
  y marcar el rol *Acceso por región*.

## Estructura del repositorio

```
datos/        datos anonimizados (CSV)
docs/         diccionario de datos, definición de métricas y valores de referencia
scripts/      limpieza de datos, cálculo de referencia de las métricas y generadores del proyecto Power BI (Python)
powerbi/      proyecto Power BI (PBIP): modelo estrella, 33 medidas DAX y 4 páginas
evidence/     tablero en Evidence – próximamente
```
