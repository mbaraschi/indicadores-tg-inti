# Métricas

Las 16 métricas que muestran los tableros. Cada una se define una sola vez y se implementa
igual en Power BI (DAX), Tableau (campos calculados) y Evidence (SQL).

## Reglas comunes

- **Período:** el rango de fechas elegido en el filtro "Seleccionar período". Un mes o un año es simplemente un rango.
- **Activo en el período:** comenzó antes o durante el fin del período **y** (terminó durante o después del inicio del período **o** sigue abierto). Fecha de fin vacía = abierto; sin fecha de inicio = nunca activo.
- **Activo en un día** (gráficos de evolución): comenzó ese día o antes **y** (termina ese día o después **o** sigue abierto).
- **Últimos 30 días:** los 30 días que terminan en el fin del período, aunque el período sea más corto.
- **Región de la AT:** la de `asistencias_region.csv`. Se usa para AT, clientes, proyectos y visitas vinculadas a una AT.
- **Región del asesor:** la del nodo del asesor. Se usa para visitas sin AT, capacitaciones, I+D y cantidad de asesores.
- **Horas:** Hora fin − Hora inicio, por visita o módulo. Una visita con dos asesores cuenta sus horas una sola vez.

## Definiciones

| # | Métrica | Definición | Región |
| --- | --- | --- | --- |
| 1 | Horas de visita | Horas de las visitas del período, total y por tipo (A0P0, A0P1, A1P0, A1P1) | AT; asesor para visitas sin AT |
| 2 | Visitas | Visitas distintas del período | AT; asesor para visitas sin AT |
| 3 | Visitas, últimos 30 días | Visitas distintas en los últimos 30 días | Igual que visitas |
| 4 | Horas y módulos de capacitación | Horas y cantidad de módulos dictados en el período | Asesor |
| 5 | Horas totales | Horas de visita + horas de capacitación | Según cada parte |
| 6 | AT activas | AT distintas activas en el período; por día y por tipo para el gráfico de evolución | AT |
| 7 | Clientes en AT | Empresas distintas con al menos una AT activa | AT |
| 8 | AT visitadas, últimos 30 días | AT distintas con al menos una visita en los últimos 30 días, y cantidad de esas visitas | AT |
| 9 | Cobertura de visitas a 30 días | Clientes en AT activas con una visita a alguna de sus AT en los últimos 30 días ÷ clientes en AT activas | AT |
| 10 | Última visita por cliente | Última visita a las AT del cliente hasta el fin del período (vacío si no tiene AT activas) | AT |
| 11 | Proyectos activos | Proyectos distintos activos en el período | AT |
| 12 | Capacitaciones activas, asistentes y empresas | Capacitaciones activas en el período y suma de sus asistentes y empresas | Asesor |
| 13 | Actividades de I+D | Actividades de I+D distintas del período | Asesor |
| 14 | Asesores activos y ratios | Asesores de la región con al menos una visita, módulo o actividad de I+D en el período; AT activas y clientes por asesor activo | Asesor |
| 15 | Horas por AT activa | Horas de visitas con AT y/o proyecto (A1P0 + A1P1 + A0P1) ÷ AT activas | Según cada parte |
| 16 | Dedicación (FTE) | Suma de la dedicación de los asesores en cada mes (equivalentes a tiempo completo), promediada entre los meses del período. En un mes es la suma de ese mes | Asesor |

Nota sobre la métrica 12: asistentes y empresas son totales por capacitación, por lo que una
misma empresa cuenta una vez por cada capacitación en la que participó ("participaciones").

Nota sobre fechas invertidas: 24 registros terminan antes de empezar (ver
[calidad de datos](diccionario_de_datos.md#calidad-de-datos)). Con la regla de "activo en el período" solo
cuentan en períodos que abarcan las dos fechas.

## Valores de referencia

[`valores_referencia.md`](valores_referencia.md) tiene el resultado de cada métrica en seis escenarios
(períodos y regiones), calculado con [`scripts/metricas_ref.py`](../scripts/metricas_ref.py) en Python,
sin pasar por ninguna herramienta de BI. Power BI, Tableau y Evidence tienen que dar los mismos números.

