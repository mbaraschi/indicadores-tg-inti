"""Uso: python rls_emula.py CARPETA_DATOS

Emula la RLS del modelo (usuario limitado a unas regiones, sin filtro de región en la página)
y compara con el cálculo de referencia usando el filtro de región."""
import sys
DATOS = sys.argv[1] if len(sys.argv) > 1 else "datos"
sys.argv = [sys.argv[0], DATOS]
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import metricas_ref as R

def rls_metricas(a, b, regiones):
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    ase_ok = R.asesores_de(regiones)
    at = R.at[R.at.Region.isin(regiones)]                       # Dim_Asistencia
    va = R.va[R.va.ID_Asesor.isin(ase_ok)]                       # Dim_Asesor -> puente
    vis = R.vis[(R.vis.ID_Asistencia.isin(at.ID_Asistencia)) |
                (R.vis.ID_Asistencia.isna() & R.vis.ID_Visita.isin(va.ID_Visita))]
    va = va[va.ID_Visita.isin(vis.ID_Visita)]                    # Fact_Visitas -> puente
    ma = R.ma[R.ma.ID_Asesor.isin(ase_ok)]
    mod = R.mod[R.mod.ID_Modulo.isin(ma.ID_Modulo)]
    cap = R.cap[R.cap.ID_Capacitacion.isin(mod.ID_Capacitacion)]
    mod = mod[mod.ID_Capacitacion.isin(cap.ID_Capacitacion)]
    ma = ma[ma.ID_Modulo.isin(mod.ID_Modulo)]
    ia = R.ida[R.ida.ID_Asesor.isin(ase_ok)]
    idact = R.idact[R.idact.ID_Actividad.isin(ia.ID_Actividad)]
    ia = ia[ia.ID_Actividad.isin(idact.ID_Actividad)]
    ded = R.ded[R.ded.ID_Asesor.isin(ase_ok)]
    # mismas fórmulas que metricas_ref, sin filtro de región, sobre las filas visibles
    saved = {k: getattr(R, k) for k in ["at", "vis", "va", "mod", "ma", "cap", "idact", "ida", "ded"]}
    R.at, R.vis, R.va, R.mod, R.ma, R.cap, R.idact, R.ida, R.ded = at, vis, va, mod, ma, cap, idact, ia, ded
    try:
        m = R.metricas(a, b, None)
        pr = R.proy[R.activo(R.proy, a, b) & R.proy.ID_Proyecto.isin(at.ID_Proyecto.dropna())]
        m["Proyectos activos"] = pr.ID_Proyecto.nunique()
    finally:
        for k, v in saved.items():
            setattr(R, k, v)
    return m

for name, a, b, regs in R.ESCENARIOS:
    if not regs:
        continue
    ref = R.metricas(a, b, regs); got = rls_metricas(a, b, regs)
    diffs = [(k, ref[k], got[k]) for k in ref
             if (ref[k] is None) != (got[k] is None) or (ref[k] is not None and abs(float(ref[k]) - float(got[k])) > 1e-6)]
    print(name, "->", "igual" if not diffs else diffs)
