"""Relatório resumido em texto, no formato dos memoriais de referência (mesmos títulos, rótulos e
arredondamentos).

Serve para conferir o CalcPunc contra esses memoriais (tests/test_gabarito_memoriais.py) e como
exportação rápida em texto. Os rótulos K1/Wp1 e K2/Wp2 seguem a convenção desses memoriais
(1 = direção x, momento My; 2 = direção y, momento Mx), e não a numeração da NBR para pilares de
borda.
"""

from __future__ import annotations

from . import calculo as calc
from . import parametros as pm

TRACO = "-" * 86


def num(v: float) -> str:
    """Duas casas, sem zeros à direita (como nos memoriais de referência)."""
    r = round(v, 2)
    if r == 0:
        r = 0.0
    return f"{r:.2f}".rstrip("0").rstrip(".")


def _tfm(m_kncm: float, kn: float) -> float:
    return m_kncm / (kn * 100.0)


def _bloco_contorno(res: calc.ResultadoContorno, tipo: str, kn: float) -> list[str]:
    linhas = [f"u (cm): {num(res.u)}", f"d (cm): {num(res.d)}"]
    verif = res.verificacoes
    if not verif:                              # contorno eliminado pelas aberturas (u = 0)
        return linhas
    if tipo == pm.INTERNO:
        par = {p.eixo: p for p in verif[0]}
        if any(abs(p.e_estrela) > 1e-9 for p in verif[0]):    # pilar em L: e* (D31)
            linhas += [f"Excentricidade e1 (cm): {num(par['x'].e_estrela)}",
                       f"Myd ef. (tf.m): {num(_tfm(par['x'].m_calc, kn))}",
                       f"Excentricidade e2 (cm): {num(par['y'].e_estrela)}",
                       f"Mxd ef. (tf.m): {num(_tfm(par['y'].m_calc, kn))}"]
        linhas += [f"K1: {num(par['x'].k)}", f"Wp1 (cm²): {num(par['x'].wp)}",
                   f"K2: {num(par['y'].k)}", f"Wp2 (cm²): {num(par['y'].wp)}"]
    elif tipo == pm.BORDA:
        par = {p.eixo: p for p in verif[0]}
        perp = next(p for p in verif[0] if p.papel == "perpendicular")
        linhas += [f"Excentricidade (cm): {num(perp.e_estrela)}",
                   f"Msd* (tf.m): {num(_tfm(perp.m_estrela, kn))}",
                   f"Msd (tf.m): {num(_tfm(perp.m_calc, kn))}",
                   f"K1: {num(par['x'].k)}", f"Wp1 (cm²): {num(par['x'].wp)}",
                   f"K2: {num(par['y'].k)}", f"Wp2 (cm²): {num(par['y'].wp)}"]
    else:
        px = next(v[0] for v in verif if v[0].eixo == "x")
        py = next(v[0] for v in verif if v[0].eixo == "y")
        linhas += [f"Excentricidade e1 (cm): {num(px.e_estrela)}",
                   f"Msd1 (tf.m): {num(_tfm(px.m_estrela, kn))}",
                   f"Myd (tf.m): {num(_tfm(px.m_calc, kn))}",
                   f"K1: {num(px.k)}", f"Wp1 (cm²): {num(px.wp)}",
                   f"Excentricidade e2 (cm): {num(py.e_estrela)}",
                   f"Msd2 (tf.m): {num(_tfm(py.m_estrela, kn))}",
                   f"Mxd (tf.m): {num(_tfm(py.m_calc, kn))}",
                   f"K2: {num(py.k)}", f"Wp2 (cm²): {num(py.wp)}"]
    return linhas


def relatorio(res: calc.Resultado) -> str:
    e = res.entrada
    p, laje, arm, crit = e.pilar, e.laje, e.armadura, e.criterios
    kn = crit.kn_por_tf
    tipo = p.tipo
    # dados iniciais do caso que governa C′ (os mesmos de Msd* e Msd no bloco de C′)
    esf = next((x for x in res.esforcos if x.nome == res.c1.esforco),
               max(res.esforcos, key=lambda x: x.f))
    nome_tipo = {pm.INTERNO: "Interno", pm.BORDA: "de Borda", pm.CANTO: "de Canto"}[tipo]
    out = ["Dados Iniciais", "",
           f"Pilar b (cm): {num(p.b)}", f"Pilar h (cm): {num(p.h)}",
           *([f"Pilar em L: tx (cm): {num(p.tx)}", f"Pilar em L: ty (cm): {num(p.ty)}",
              f"Pilar em L: reentrância {p.orientacao}, origem no CG da seção"]
             if p.em_l else []),
           f"Laje h (cm): {num(laje.h)}", f"Altura Útil d (cm): {num(res.d)}",
           f"Fd (tf): {num(esf.f / kn)}", f"Mxd (tf.m): {num(abs(esf.m['y']) / (kn * 100))}",
           f"Myd (tf.m): {num(abs(esf.m['x']) / (kn * 100))}", f"Fck (MPa): {num(laje.fck)}"]
    if laje.pos_x and laje.pos_y:
        out += [f"Arm. Pos. Hor. Ø{laje.pos_x.phi:g} C/{laje.pos_x.s:g}",
                f"Arm. Pos. Ver. Ø{laje.pos_y.phi:g} C/{laje.pos_y.s:g}"]
    out += [f"Punção Ø{arm.phi:g}", ""]
    if tipo != pm.INTERNO:
        eixo = "do perímetro crítico" if crit.wp_no_centroide else "do pilar"
        out += [f"Módulo plástico (Wp) calculado pelo centróide {eixo}.", ""]
    out += ["Taxas Geométricas de Armadura Passiva", "",
            f"ρ x (%): {num(res.rho_x * 100)}", f"ρ y (%): {num(res.rho_y * 100)}",
            f"ρ (%): {num(res.rho * 100)}", "", "Tensões Resistentes", ""]
    if res.ke_bruto > 2.0:
        out += ["Adotado coeficiente de escala (ke) máximo igual a 2.", ""]
    out += [f"TRd1 (MPa): {num(res.tau_rd1)}", "", f"TRd2 (MPa): {num(res.tau_rd2)}", "",
            TRACO, f"Pilar {nome_tipo}", TRACO, "",
            "Superfície C", "", f"u (cm): {num(res.c.u)}", f"d (cm): {num(res.d)}", "",
            f"TSd (MPa): {num(res.c.tau_sd)}", f"TRd2 (MPa): {num(res.tau_rd2)}",
            "Ok!" if res.c.ok else "Ruptura!", "",
            "Superfície C'", "", *_bloco_contorno(res.c1, tipo, kn), "",
            f"TSd (MPa): {num(res.c1.tau_sd)}", f"TRd1 (MPa): {num(res.tau_rd1)}",
            "Ok!" if res.c1.ok else "Ruptura!", ""]
    a = res.armadura
    if a is None:
        return "\n".join(out)
    out += [f"Armadura de Punção (Pilar {nome_tipo})", "", "Dados",
            f"Distância so (cm): {num(a.so)}", f"Distância sr (cm): {num(a.sr)}",
            f"Distância se (cm): {num(a.se)}", f"fywd (MPa): {num(a.fywd)}", ""]
    if tipo == pm.INTERNO:
        out += ["Superfície C'", ""]
    for it in a.iteracoes:
        out += [f"Punção - {it.n} Ø{a.phi:g}", "", f"Asw (cm²): {num(it.asw)}",
                f"TSd (MPa): {num(it.tau_sd)}", f"TRd3 (MPa): {num(it.tau_rd3)}", ""]
    out += ["Ok!" if a.iteracoes[-1].tau_rd3 >= a.iteracoes[-1].tau_sd else "Ruptura!", ""]
    if tipo == pm.INTERNO:
        out += ["Superfície C''", ""]
    for k, c in enumerate(a.contornos, start=1):
        out += [f"Punção - Linha {k} - {num(c.r)} cm", "", *_bloco_contorno(c, tipo, kn), "",
                f"TSd (MPa): {num(c.tau_sd)}", f"TRd1 (MPa): {num(res.tau_rd1)}", ""]
    out += ["Ok!" if a.contornos and a.contornos[-1].ok else "Ruptura!", ""]
    return "\n".join(out)
