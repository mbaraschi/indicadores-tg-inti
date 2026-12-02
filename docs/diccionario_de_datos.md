# Diccionario de datos

Todos los archivos están en `datos/`. Celdas vacías = sin dato. Fechas `AAAA-MM-DD`, horas `HH:MM`.
Los identificadores de empresas, nombres de empresas y de personas, y los títulos son ficticios.

## asistencias.csv — una fila por asistencia técnica (AT)

| Columna | Descripción |
| --- | --- |
| ID_Asistencia | Identificador de la AT |
| Tipo | Diagnóstico, Relevamiento o Implementación |
| ID_Proyecto | Proyecto al que pertenece (vacío si no pertenece a ninguno) → `proyectos.csv` |
| Cliente | Empresa asistida → `clientes.csv` (`ID_Cliente (CUIT)`) |
| Fecha inicio | Inicio de la AT |
| Fecha fin | Fin de la AT (vacío = sigue abierta) |

## asistencias_region.csv — una fila por AT, con su ubicación

Mismas columnas que `asistencias.csv` y además:

| Columna | Descripción |
| --- | --- |
| ID_Nodo, Nodo | Nodo de INTI responsable de la AT → `nodos.csv` |
| Region | Región del nodo (región de la AT) |
| Tipo Proyecto | Tipo del proyecto asociado, si tiene |
| Nombre Cliente | Nombre (ficticio) de la empresa |
| Localidad, Rubro | Localidad y rubro de la empresa |

## visitas.csv — una fila por visita

| Columna | Descripción |
| --- | --- |
| ID_Visita | Identificador de la visita |
| ID_Asistencia | AT a la que corresponde (vacío si no corresponde a ninguna) |
| ID_Proyecto | Proyecto al que corresponde (vacío si no corresponde a ninguno) |
| Cliente | Empresa visitada → `clientes.csv` |
| Fecha | Día de la visita |
| Hora inicio, Hora fin | Horario; horas de la visita = Hora fin − Hora inicio |

Tipo de visita según los vínculos: **A1P0** solo AT · **A0P1** solo proyecto · **A1P1** AT y proyecto · **A0P0** ninguno.

## visitas_asesores.csv — asesores que participaron de cada visita

| Columna | Descripción |
| --- | --- |
| ID_Visita | → `visitas.csv` |
| ID_Asesor (Legajo) | → `asesores.csv` |

## clientes.csv — una fila por empresa

| Columna | Descripción |
| --- | --- |
| ID_Cliente (CUIT) | Identificador ficticio con formato de CUIT (`99-NNNNNNNN-N`) |
| Nombre | Nombre de fantasía |
| Localidad | Localidad de la empresa |
| Rubro | Rubro de actividad |
| Actividad principal | Igual al rubro (el texto original se eliminó) |

## proyectos.csv — una fila por proyecto

| Columna | Descripción |
| --- | --- |
| ID_Proyecto | Identificador |
| Tipo | Tipo de proyecto |
| Título | Título generado |
| Fecha inicio, Fecha fin | Período del proyecto (fin vacío = abierto) |

## capacitaciones.csv — una fila por capacitación

| Columna | Descripción |
| --- | --- |
| ID_Capacitación | Identificador |
| Tipo | Tipo de capacitación |
| ID_Proyecto | Proyecto asociado, si tiene |
| Título | Título generado a partir del tema principal |
| Asistentes | Cantidad de participantes |
| Empresas | Cantidad de empresas participantes |
| Fecha inicio, Fecha fin | Período de la capacitación |

## modulos.csv — una fila por módulo (clase)

| Columna | Descripción |
| --- | --- |
| ID_Módulo | Identificador |
| ID_Capacitación | → `capacitaciones.csv` |
| Tema | Tema del módulo (por ejemplo 5S, Kaizen, Costos) |
| Título Módulo | Título generado a partir del tema |
| Localidad | Lugar de dictado |
| Fecha, Hora inicio, Hora fin | Día y horario; horas del módulo = Hora fin − Hora inicio |

## modulos_asesores.csv — asesores que dictaron cada módulo

| Columna | Descripción |
| --- | --- |
| ID_Módulo | → `modulos.csv` |
| ID_Asesor (Legajo) | → `asesores.csv` |

## id_actividades.csv — una fila por actividad de I+D

| Columna | Descripción |
| --- | --- |
| ID_I+D | Identificador |
| Tipo | Tipo de actividad |
| Fecha | Fecha de la actividad |
| Título | Título generado a partir de tipo y tema |
| Tema | Tema |

## id_asesores.csv — asesores asignados a cada actividad de I+D

| Columna | Descripción |
| --- | --- |
| ID_I+D | → `id_actividades.csv` |
| ID_Asesor (Legajo) | → `asesores.csv` |

## asesores.csv — una fila por asesor

| Columna | Descripción |
| --- | --- |
| ID_Asesor (Legajo) | Legajo ficticio |
| Nombre | Nombre ficticio |
| Nodo | Nodo al que pertenece → `nodos.csv` (`ID_Nodo`) |

## dedicacion.csv — una fila por asesor y mes

| Columna | Descripción |
| --- | --- |
| ID_Asesor (Legajo) | → `asesores.csv` |
| Año, Mes | Período |
| Dedicación | Proporción del tiempo completo dedicada a asistencias (0 a 1). Sumada entre asesores = equivalentes a tiempo completo |

## nodos.csv — una fila por nodo

| Columna | Descripción |
| --- | --- |
| ID_Nodo | Identificador |
| Nodo | Nombre del nodo (centro regional de INTI) |
| Region | Región: Buenos Aires, Centro, Cuyo, NEA, NOA, Pampa o Patagonia |
