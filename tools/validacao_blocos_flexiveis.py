"""Gera os casos de validação do bloco flexível para rodar em outros programas (Q.7).

Saída em `docs/validacao/blocos-flexiveis/`: `casos.json` (dados de entrada de cada caso, em kN e m, com as instruções
de modelagem), `resultados.json` e `resultados.csv` (reações, seções e dimensionamento do Estructo) e as referências
publicadas quando houver. Uso: `python tools/validacao_blocos_flexiveis.py` (alguns minutos).
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from estructo.fundacoes.blocos import comparacao as cp  # noqa: E402
from estructo.fundacoes.blocos import flexivel as fl  # noqa: E402
from estructo.fundacoes.blocos import solido as so  # noqa: E402
from estructo.fundacoes.blocos.contrato import (Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco,  # noqa: E402
                                                estaca_poligonal, retangulo)

SAIDA = RAIZ / "docs" / "validacao" / "blocos-flexiveis"


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _quad(a):
    return ((-a / 2, -a / 2), (a / 2, -a / 2), (a / 2, a / 2), (-a / 2, a / 2))


def casos():
    """(id, descrição, bloco, carga, opções, secoes [(eixo, posição, faixa)], referência publicada ou None)."""
    out = []
    # VF-01: simetria
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    b = Bloco("VF-01", _ret(-0.95, -0.95, 0.95, 0.95), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), fck=25.0)
    out.append(("VF-01", "4 estacas, pilar centrado, estacas quase rígidas: cada reação = (N + W)/4 por simetria",
                b, Carregamento("ELU", {"P1": Esforcos(N=2000.0)}), {"passo": 0.10},
                [("x", 0.20, None), ("x", 0.35, None)],
                {"fonte": "estática (simetria)", "reacoes": {f"E{i}": (2000 + 25 * 1.9 * 1.9 * 0.8) / 4
                                                              for i in range(1, 5)}}))
    # VF-02: Nokkentved
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=2e4) for i, (x, y) in
                enumerate([(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)], 1))
    b = Bloco("VF-02", _ret(-0.95, -0.95, 0.95, 0.95), 0.80, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), fck=25.0)
    out.append(("VF-02", "4 estacas sobre molas muito flexíveis (2·10⁴ kN/m), N, Mx, My: tende a Nokkentved",
                b, Carregamento("ELU", {"P1": Esforcos(N=2000.0, Mx=150.0, My=300.0)}, com_peso_proprio=False),
                {"passo": 0.10}, [("x", 0.20, None), ("y", 0.20, None)],
                {"fonte": "Nokkentved, Ri = N/4 + My·xi/Σx² − Mx·yi/Σy²",
                 "reacoes": {e.id: 500 + 300 * e.x / 1.44 - 150 * e.y / 1.44 for e in est}}))
    # VF-03: 6 estacas, 1 pilar, 3 rigidezes
    for k, suf in ((None, "a"), (3e5, "b"), (1e5, "c")):
        est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=k)
                    for i, (x, y) in enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.2, 0.0, 1.2)], 1))
        b = Bloco(f"VF-03{suf}", _ret(-1.7, -1.1, 1.7, 1.1), 1.00, est,
                  (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.50, 0.50)),), fck=30.0)
        out.append((f"VF-03{suf}", "6 estacas 3 × 2, um pilar 50 × 50, estacas "
                    + ("quase rígidas" if k is None else f"k = {k:.0e} kN/m") + ": efeito da rigidez das estacas",
                    b, Carregamento("ELU", {"P1": Esforcos(N=3000.0)}, com_peso_proprio=False), {"passo": 0.10},
                    [("x", 0.175, None), ("x", 0.25, None), ("x", 0.25, (-0.7, 0.7)), ("x", 0.70, None)], None))
    # VF-04: 2 pilares, 6 estacas, momento negativo
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=2e5)
                for i, (x, y) in enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.8, 0.0, 1.8)], 1))
    b = Bloco("VF-04", _ret(-2.3, -1.1, 2.3, 1.1), 0.90, est,
              (PilarNoBloco("P1", -1.8, 0.0, retangulo(0.40, 0.40)),
               PilarNoBloco("P2", 1.8, 0.0, retangulo(0.40, 0.40))), fck=30.0)
    out.append(("VF-04", "2 pilares sobre as estacas das pontas, estaca do meio: momento negativo entre pilares",
                b, Carregamento("ELU", {"P1": Esforcos(N=1500.0), "P2": Esforcos(N=1500.0)}), {"passo": None},
                [("x", 0.0, None), ("x", 0.20, None), ("x", -1.18, (-0.815, 0.815))], None))
    # VF-05 e VF-06: Bavaresco 2016
    Ec, I = 28e6, 0.6 ** 4 / 12
    for cid, pts, pub in (
            ("VF-05", [(-1.6, 1.6), (1.6, 1.6), (0.0, 0.0), (-1.6, -1.6), (1.6, -1.6)],
             {"E1": 2043.8, "E2": 2043.8, "E3": 3122.4, "E4": 2043.8, "E5": 2043.8}),
            ("VF-06", [(x, y) for y in (1.6, 0.0, -1.6) for x in (-1.6, 0.0, 1.6)],
             {"E1": 1031.2, "E2": 1341.8, "E3": 1031.2, "E4": 1341.8, "E5": 1856.0, "E6": 1341.8, "E7": 1031.2,
              "E8": 1341.8, "E9": 1031.2})):
        est = tuple(estaca_poligonal(f"E{i}", x, y, _quad(0.6), rigidez_axial=Ec * 0.36, rigidez_rotacao=4 * Ec * I,
                                     rigidez_transversal=12 * Ec * I) for i, (x, y) in enumerate(pts, 1))
        b = Bloco(cid, _ret(-2.1, -2.1, 2.1, 2.1), 2.0, est,
                  (PilarNoBloco("P01", 0.0, 0.0, retangulo(1.0, 1.0)),), fck=25.0)
        pe = 25.0 * 0.36 * 1.4
        out.append((cid, f"Bavaresco 2016, {('B05P01', 'B09P01')[cid == 'VF-06']}: MEF sólido do SAP2000 "
                    "(estacas 60 × 60 de 1 m engastadas na base); reações publicadas no pé da estaca (somar "
                    f"{pe:.1f} kN de peso da estaca às do topo)", b,
                    Carregamento("ELU", {"P01": Esforcos(N=10000.0)}, fator_peso_proprio=1.4),
                    {"passo": 0.20, "modulo": Ec}, [("x", 0.50, None), ("x", 0.80, None)],
                    {"fonte": "Bavaresco (2016), tab. 4.1-4.3, reações no pé da estaca",
                     "reacoes": {i: R - pe for i, R in pub.items()}}))
    # VF-07: 9 estacas, 2 pilares excêntricos com momentos
    est = tuple(Estaca(f"E{i}", x, y, 0.50, rigidez_axial=4e5)
                for i, (x, y) in enumerate([(x, y) for y in (-1.5, 0.0, 1.5) for x in (-1.5, 0.0, 1.5)], 1))
    b = Bloco("VF-07", _ret(-2.1, -2.1, 2.1, 2.1), 1.20, est,
              (PilarNoBloco("P1", -0.75, 0.3, retangulo(0.30, 0.80)),
               PilarNoBloco("P2", 0.9, -0.4, retangulo(0.60, 0.40))), fck=35.0)
    out.append(("VF-07", "9 estacas 3 × 3, dois pilares fora do centro com momentos (caso geral)", b,
                Carregamento("ELU", {"P1": Esforcos(N=2800.0, Mx=200.0, My=-150.0),
                                     "P2": Esforcos(N=2200.0, Mx=-100.0, My=350.0, Vx=80.0)}),
                {"passo": None}, [("x", 0.0, None), ("y", 0.0, None), ("x", 0.6, None)], None))
    # VF-08: 2-1-2 (B1 do escritório, medidas de D-437) com momento
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=2.5e5) for i, (x, y) in
                enumerate([(-0.60, 0.85), (0.60, 0.85), (0.0, 0.0), (-0.60, -0.85), (0.60, -0.85)], 1))
    b = Bloco("VF-08", _ret(-0.95, -1.20, 0.95, 1.20), 1.00, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.30, 0.30)),), fck=30.0, cobrimento=0.03, embutimento=0.05)
    out.append(("VF-08", "5 estacas 2-1-2 fora de grade, pilar 30 × 30 com momento", b,
                Carregamento("ELU", {"P1": Esforcos(N=2500.0, Mx=250.0)}), {"passo": 0.10},
                [("y", 0.15, None), ("y", 0.40, None), ("x", 0.15, None)], None))
    # VF-09 (Q.7c): 3 pilares em linha sobre 8 estacas 4 × 2, bloco baixo (flexível), cargas desiguais
    est = tuple(Estaca(f"E{i}", x, y, 0.40, rigidez_axial=3e5)
                for i, (x, y) in enumerate([(x, y) for y in (-0.6, 0.6) for x in (-2.4, -0.8, 0.8, 2.4)], 1))
    b = Bloco("VF-09", _ret(-2.75, -0.95, 2.75, 0.95), 0.70, est,
              (PilarNoBloco("P1", -1.6, 0.0, retangulo(0.40, 0.25)), PilarNoBloco("P2", 0.0, 0.0, retangulo(0.40, 0.25)),
               PilarNoBloco("P3", 1.6, 0.0, retangulo(0.40, 0.25))), fck=30.0)
    out.append(("VF-09", "3 pilares em linha, 8 estacas 4 × 2, bloco de 0,70 m (flexível), cargas desiguais e momento",
                b, Carregamento("ELU", {"P1": Esforcos(N=900.0), "P2": Esforcos(N=1600.0, My=120.0),
                                        "P3": Esforcos(N=600.0, Mx=40.0)}),
                {"passo": 0.10}, [("x", -0.8, None), ("x", 0.0, None), ("x", 0.8, None), ("x", 1.25, None)], None))
    # VF-10 (Q.7c): 4 pilares em retângulo sobre 12 estacas 4 × 3, vento (V e M) num sentido
    est = tuple(Estaca(f"E{i}", x, y, 0.50, rigidez_axial=4e5)
                for i, (x, y) in enumerate([(x, y) for y in (-1.5, 0.0, 1.5) for x in (-2.25, -0.75, 0.75, 2.25)], 1))
    b = Bloco("VF-10", _ret(-2.7, -1.95, 2.7, 1.95), 1.00, est,
              tuple(PilarNoBloco(f"P{i}", x, y, retangulo(0.30, 0.60)) for i, (x, y) in
                    enumerate([(-1.5, -0.75), (1.5, -0.75), (1.5, 0.75), (-1.5, 0.75)], 1)), fck=35.0)
    out.append(("VF-10", "4 pilares 30 × 60 em retângulo, 12 estacas 4 × 3, vento em x (Vx e My em todos)", b,
                Carregamento("ELU", {f"P{i}": Esforcos(N=n, Vx=40.0, My=90.0) for i, n in
                                     enumerate((1400.0, 1800.0, 1700.0, 1300.0), 1)}),
                {"passo": None}, [("x", 0.0, None), ("y", 0.0, None), ("x", -0.75, None), ("y", -0.75, None)], None))
    return out


def _bloco_json(b: Bloco) -> dict:
    return {"id": b.id, "contorno_m": [list(p) for p in b.contorno], "altura_m": b.altura, "fck_MPa": b.fck,
            "fyk_MPa": b.fyk, "cobrimento_m": b.cobrimento, "embutimento_m": b.embutimento,
            "gama_kN_m3": b.gama,
            "estacas": [{"id": e.id, "x": e.x, "y": e.y, "diametro_m": round(e.diametro, 4),
                         "secao_m": None if e.secao is None else [list(q) for q in e.secao],
                         "k_axial_kN_m": e.rigidez_axial, "k_rotacao_kNm_rad": e.rigidez_rotacao or None,
                         "k_transversal_kN_m": e.rigidez_transversal or None} for e in b.estacas],
            "pilares": [{"id": p.id, "x": p.x, "y": p.y, "contorno_m": [list(q) for q in p.contorno()]}
                        for p in b.pilares]}


MODELAGEM = (
    "Sólido elástico linear (concreto não fissurado), E = Ecs do fck (NBR 6118 8.2.8) salvo indicação, ν = 0,2. "
    "Pilar: placa rígida no topo do bloco sobre a seção do pilar (todos os nós ligados a um nó mestre no centro da "
    "seção, no topo), esforços aplicados no mestre: N para baixo, Mx e My pela regra da mão direita, V no plano. "
    "Estaca: disco rígido no fundo do bloco com a seção da estaca, rotulado, com mola axial k (ou apoio fixo quando "
    "k não é dado) e, quando dados, molas de rotação e transversal; sem k transversal, mola fraca 10⁻⁴·E·D só para "
    "tirar os modos de corpo rígido. Peso próprio γ·h como força de volume, multiplicado pelo fator do caso. "
    "Reações: positivas comprimindo a estaca. Seções: plano vertical x (ou y) = posição; N = ∫σn dA (tração +), "
    "V = ∫τnz dA = (Σ reações − Σ cargas e peso) da parte do lado + do corte, "
    "M = −∫σn·(z − z̄) dA, positivo tracionando o fundo; faixa = trecho [t0, t1] da outra coordenada.")


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    entradas, resultados, linhas = [], [], []
    for cid, desc, b, c, op, secoes, ref in casos():
        print(cid, "...", flush=True)
        modulo = op.get("modulo")
        r = so.calcular(b, c, passo=op.get("passo"), modulo=modulo,
                        extras=([p for e, p, _f in secoes if e == "x"], [p for e, p, _f in secoes if e == "y"]))
        entradas.append({"id": cid, "descricao": desc, "bloco": _bloco_json(b),
                         "carga": {"nome": c.nome, "peso_proprio": c.com_peso_proprio,
                                   "fator_peso_proprio": c.fator_peso_proprio,
                                   "pilares": {k: vars(v) for k, v in c.esforcos.items()}},
                         "modulo_kPa": r.modulo, "nu": r.nu, "malha_passo_m": op.get("passo") or so.passo_padrao(b),
                         "secoes": [{"eixo": e, "posicao_m": p, "faixa_m": f} for e, p, f in secoes],
                         "referencia": ref})
        res = {"id": cid, "reacoes_kN": {k: round(v[2], 2) for k, v in r.reacoes.items()},
               "soma_reacoes_kN": round(sum(v[2] for v in r.reacoes.values()), 2), "residuo": r.residuo,
               "secoes": []}
        for e, p, f in secoes:
            s = so.secao(r, e, p, f)
            res["secoes"].append({"eixo": e, "posicao_m": p, "faixa_m": f, "N_kN": round(s.normal, 2),
                                  "V_kN": round(s.cortante, 2), "M_kNm": round(s.momento, 2),
                                  "T_kN": round(s.tracao, 2), "z_T_m": round(s.z_tracao, 3),
                                  "z_C_m": round(s.z_compressao, 3)})
            linhas.append([cid, "secao", f"{e}={p}" + ("" if f is None else f" faixa {f}"), "M_kNm", round(s.momento, 2)])
            linhas.append([cid, "secao", f"{e}={p}" + ("" if f is None else f" faixa {f}"), "V_kN", round(s.cortante, 2)])
        pr = r.principais
        fundo = [n for n in range(len(r.malha.nos)) if abs(r.malha.nos[n, 2]) < 1e-9]
        res["sigma1_max_fundo_MPa"] = round(float(pr[fundo, 0].max()) / 1000, 3)
        res["sigma3_min_MPa"] = round(float(pr[:, 2].min()) / 1000, 3)
        if ref:
            res["referencia_reacoes_kN"] = {k: round(v, 2) for k, v in ref["reacoes"].items()}
            res["diferenca_max_pct"] = round(max(abs(r.reacoes[k][2] / v - 1) * 100 for k, v in ref["reacoes"].items()), 2)
        for k, v in r.reacoes.items():
            linhas.append([cid, "reacao", k, "R_kN", round(v[2], 2)])
        # Q.7c: grelha (R3) e placa (R4) sobre molas, com a convergência de malha do Q.3f, contra o sólido
        if all(e.rigidez_axial for e in b.estacas):
            q = cp.quadro_flexivel(b, c, solido=r)
            res["outros_modelos"] = {
                nome: (None if q.colunas.get(nome) is None else
                       {"reacoes_kN": {i: round(v, 2) for i, v in zip(q.estacas, q.colunas[nome])},
                        "diferenca_max_pct_do_maior_R5": round(100 * q.diferencas[nome][0], 2),
                        "estaca": q.diferencas[nome][1], "convergiu": q.convergencia[nome].convergiu})
                for nome in ("R3", "R4")}
            res["outros_modelos_motivos"] = q.motivos
            for nome in ("R3", "R4"):
                if q.colunas.get(nome) is not None:
                    for i, v in zip(q.estacas, q.colunas[nome]):
                        linhas.append([cid, f"reacao {nome}", i, "R_kN", round(v, 2)])
        if cid in ("VF-04", "VF-07", "VF-08", "VF-09", "VF-10"):
            d = fl.calcular(b, c, passo=op.get("passo"), modulo=modulo)
            res["dimensionamento"] = {
                "d_m": d.d,
                "As_inf_cm2": {k: round(v.as_inf * 1e4, 2) for k, v in d.direcoes.items()},
                "As_sup_cm2": {k: round(v.as_sup * 1e4, 2) for k, v in d.direcoes.items()},
                "M_inf_kNm": {k: round(v.inferior.M, 1) for k, v in d.direcoes.items()},
                "M_sup_kNm": {k: (None if v.superior is None else round(v.superior.M, 1)) for k, v in d.direcoes.items()},
                "cortante": [{"pilar": x.pilar, "lado": x.lado, "posicao_m": round(x.posicao, 3), "V_faixa_kN": round(x.V, 1),
                              "b2_m": round(x.b2, 3), "Tm_kN": round(x.Tm, 1), "VRd1_kN": round(x.VRd1, 1)}
                             for x in d.cortantes],
                "puncao": [{"elemento": p.elemento, "contorno": p.contorno, "u_m": round(p.u, 3), "FSd_kN": round(p.FSd, 1),
                            "tau_MPa": round(p.tau / 1000, 3), "limite_MPa": round(p.limite / 1000, 3)} for p in d.puncao],
                "avisos": d.avisos}
        resultados.append(res)
    (SAIDA / "casos.json").write_text(json.dumps({"unidades": "kN, m, kPa (E), MPa (fck)", "modelagem": MODELAGEM,
                                                  "casos": entradas}, ensure_ascii=False, indent=1), encoding="utf-8")
    (SAIDA / "resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(SAIDA / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["caso", "tipo", "onde", "grandeza", "valor"])
        w.writerows(linhas)
    print("ok", SAIDA)


if __name__ == "__main__":
    main()
