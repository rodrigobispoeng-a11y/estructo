"""VI.11d3c11 (D-2600, D-2601): γz, FAVt e deslocamentos por piso do modelo-padrão de cargas especiais, para comparar com o
PORALF.LST e o FOR0001.RSX do TQS sem o notebook: o modelo gerado com os critérios da pasta do TQS (`CRITERIOS`, os do
`edificio_pasta.criterios_do_tqs` no EST-OP-CARGAS-16B) dá o mesmo pórtico da importação (M2 791,10 tf·m a 90°).

Uso (na pasta do repositório, ~2 min): python -m tools.bench.gama_z_cargas [--tipos 16] [--pasta-tqs PASTA]
[--vento-dinamico]: com a resposta dinâmica do vento nas forças (DIN.6; × EST-OP-DIN-16F)
Unidades: tf, tf·m, mm.
"""
from __future__ import annotations

import argparse
import math

TF = 9.80665
CRITERIOS = {
    "portico_flexibilizar_ligacoes": 1.0, "portico_redmol": 1.0, "portico_lepmol": 3.0, "grelha_redmol": 4.0, "grelha_lepmol": 1.0,
    "grelha_engaste_parcial_vigas": 1.0, "grelha_espacamento_macica": 0.35, "grelha_distancia_contorno": 0.05,
    "grelha_ponta_plastificada_pilar_g11": 1.0, "grelha_capitel_macica_divisor_flexao": 2.0, "grelha_capitel_macica_divisoes": 1.0,
    "grelha_divisor_plastificacao_trelicada": 200.0, "grelha_divisor_plastificacao_borda_trelicada": 200.0,
    "grelha_nervurada_plastifica_extremos": 0.0, "peso_especifico_concreto_armado": 24.516625, "vigas_d_estribo_s_minimo": 0.1,
    "vigas_estribo_s_minimo": 0.1, "psi0_variavel": 0.8, "psi1_variavel": 0.7, "psi2_variavel": 0.6, "gama_g_favoravel": 1.4,
    "els_fator_modulo": 1.1}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tipos", type=int, default=16)
    ap.add_argument("--pasta-tqs", default="")
    ap.add_argument("--vento-dinamico", action="store_true")
    a = ap.parse_args(argv)
    from estructo import execucao_global as eg
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import estabilidade as es
    from estructo.analitico import sobrecarga_reduzida as sr
    from estructo.modelo import Criterio
    from tools.bench.pilares_lance_cargas import _modelo
    proj, e = _modelo(a.tipos, a.pasta_tqs)
    if not a.pasta_tqs:
        proj.criterios = [Criterio(k, v, "edifício", e.id) for k, v in CRITERIOS.items()]
    if a.vento_dinamico:
        from estructo.analitico.dinamica_vento import FORCAS
        proj.criterios.append(Criterio("vento_analise_dinamica", FORCAS, "edifício", e.id))
    snap, res, combs, _av = eg.portico_completo(proj, e)
    print(f"fator dos deslocamentos na 2ª ordem: {dp.fator_modulo_tf_tqs(snap):.4f}")
    for ln in es.relatorio(proj, e, snap, res):
        alfa = "-" if ln.alfa is None else f"{ln.alfa.valor:.3f}"
        print(f"{ln.caso}: CTot {ln.ctot / TF:.1f} M2 {ln.m2 / TF:.1f} CHor {ln.chor / TF:.1f} M1 {ln.m1 / TF:.1f} "
              f"γz {ln.gama_z:.4f} α {alfa}")
        d = (math.cos(math.radians(ln.angulo)), math.sin(math.radians(ln.angulo)))
        pisos: dict[float, list[float]] = {}
        for n in snap.nos:
            u = res[ln.caso].deslocamentos.get(n.id)
            if u is not None:
                pisos.setdefault(round(n.z, 2), []).append(1000.0 * (u[0] * d[0] + u[1] * d[1]))
        print("   ", "; ".join(f"{z:g}: {sum(v) / len(v):.3f}" for z, v in sorted(pisos.items())))
    favt = es.favt_do_projeto(proj, e, snap, res)
    for c in sr.combinacoes_de_pilares(snap, combs):
        f = favt(c) if favt is not None else None
        if f is not None and f[0] is not None:
            print(f"{c.nome} {c.parcelas}: FAVt {f[0]:.4f} MultH {max(1.0, 0.95 * f[0]):.4f}")


if __name__ == "__main__":
    main()
