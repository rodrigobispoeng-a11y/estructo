"""Gera os casos de validação dos blocos em grade com tirantes ortogonais e escoras nos painéis (D-480), para a fase
final de validação (Eng. Rodrigo, 22/11/2026: «sobre as escoras, vamos montar testes para validação»).

Saída em `docs/validacao/blocos-grade/`: `casos.json` (entrada em kN e m), `resultados.json` e `resultados.csv` (treliça
do Estructo: reações R2, força de cada tirante, escora e biela; e, para comparar, a tração e a compressão do modelo
sólido elástico R5 nos mesmos cortes). Uso: `python tools/validacao_blocos_grade.py` (cerca de 1 minuto).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from estructo.fundacoes.blocos import bielas as bi  # noqa: E402
from estructo.fundacoes.blocos import solido as so  # noqa: E402
from estructo.fundacoes.blocos.contrato import (Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco,  # noqa: E402
                                                retangulo)

SAIDA = RAIZ / "docs" / "validacao" / "blocos-grade"


def _bloco(cid, nx, ny, s=1.5, d=0.6, h=1.8, pilar=(0.6, 0.6)):
    xs = [(i - (nx - 1) / 2) * s for i in range(nx)]
    ys = [(j - (ny - 1) / 2) * s for j in range(ny)]
    est = tuple(Estaca(f"E{k}", x, y, d) for k, (x, y) in enumerate([(x, y) for y in ys for x in xs], 1))
    a, b = max(xs) + d / 2 + 0.15, max(ys) + d / 2 + 0.15
    return Bloco(cid, ((-a, -b), (a, -b), (a, b), (-a, b)), h, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(*pilar)),), fck=30.0, embutimento=0.05, cobrimento=0.03)


def casos():
    """(id, descrição, bloco, esforços do pilar, cortes [(eixo, posição)])."""
    return [
        ("VG-01", "2 × 3, só N: escoras sem força (tração nas diagonais seria a resposta sem a restrição)",
         _bloco("VG-01", 3, 2), dict(N=6000.0), [("x", 0.75), ("y", 0.0)]),
        ("VG-02", "2 × 3 com Mx: sem as escoras a grade era mecanismo («treliça sem equilíbrio»)",
         _bloco("VG-02", 3, 2), dict(N=6000.0, Mx=300.0), [("x", 0.75), ("y", 0.0)]),
        ("VG-03", "2 × 3 com Vy: cortante horizontal transversal às linhas de 3 estacas",
         _bloco("VG-03", 3, 2), dict(N=6000.0, Vy=300.0), [("x", 0.75), ("y", 0.0)]),
        ("VG-04", "3 × 3, só N, simetria (estaca do centro sob o pilar)",
         _bloco("VG-04", 3, 3), dict(N=9000.0), [("x", 0.75), ("y", 0.75)]),
        ("VG-05", "3 × 3 com Vx, Vy e T", _bloco("VG-05", 3, 3), dict(N=9000.0, Vx=250.0, Vy=150.0, T=60.0),
         [("x", 0.75), ("y", 0.75)]),
        ("VG-06", "3 × 4 com My e pilar retangular", _bloco("VG-06", 4, 3, pilar=(0.8, 0.4)),
         dict(N=12000.0, My=900.0), [("x", 0.0), ("x", 1.5), ("y", 0.75)]),
    ]


def _cortadas(r, eixo, pos):
    """Tirantes (paralelos ao eixo do corte) e escoras que atravessam o plano eixo = pos: soma das componentes."""
    m = r.modelo
    k = "xy".index(eixo)
    tir = esc = 0.0
    for b in r.barras:
        i, j = m.nos[b.barra.i], m.nos[b.barra.j]
        if not (i.tipo == j.tipo == "estaca"):
            continue
        a, c = i.xyz[k], j.xyz[k]
        if (a - pos) * (c - pos) >= 0:
            continue
        comp = abs(c - a) / max(1e-12, ((i.xyz[0] - j.xyz[0]) ** 2 + (i.xyz[1] - j.xyz[1]) ** 2) ** 0.5)
        if b.barra.tipo == "tirante":
            tir += b.forca * comp
        elif b.barra.tipo == "biela":
            esc += b.forca * comp
    return tir, esc


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    entradas, resultados, linhas = [], [], []
    for cid, desc, b, esf, cortes in casos():
        print(cid, "...", flush=True)
        c = Carregamento("ELU", {"P1": Esforcos(**esf)}, com_peso_proprio=False)
        r = bi.calcular(b, c)
        m = r.modelo
        entradas.append({"id": cid, "descricao": desc, "bloco": {
            "contorno_m": [list(p) for p in b.contorno], "altura_m": b.altura, "fck_MPa": b.fck,
            "cobrimento_m": b.cobrimento, "embutimento_m": b.embutimento,
            "estacas": [{"id": e.id, "x": e.x, "y": e.y, "diametro_m": e.diametro} for e in b.estacas],
            "pilares": [{"id": p.id, "x": p.x, "y": p.y, "contorno_m": [list(q) for q in p.contorno()]}
                        for p in b.pilares]}, "esforcos_P1": esf, "cortes": cortes})
        barras = []
        for x in r.barras:
            i, j = m.nos[x.barra.i], m.nos[x.barra.j]
            tipo = "escora" if x.barra.tipo == "biela" and i.tipo == j.tipo == "estaca" else x.barra.tipo
            barras.append({"tipo": tipo, "i": i.id, "j": j.id, "forca_kN": round(x.forca, 2),
                           "comprimento_m": round(x.comprimento, 3)})
            if tipo in ("tirante", "escora") and i.tipo == j.tipo == "estaca":
                linhas.append([cid, tipo, f"{i.id}-{j.id}", "F_kN", round(x.forca, 2)])
        res = {"id": cid, "nos": [{"id": n.id, "tipo": n.tipo, "xyz_m": [round(float(v), 4) for v in n.xyz]}
                                  for n in m.nos],
               "barras": barras, "residuo_kN": r.residuo,
               "escora_max_compressao_kN": round(-min([x["forca_kN"] for x in barras if x["tipo"] == "escora"]
                                                       + [0.0]), 2),
               "avisos": list(r.avisos), "cortes": []}
        sol = so.calcular(b, c, extras=([p for e, p in cortes if e == "x"], [p for e, p in cortes if e == "y"]))
        for e, p in cortes:
            t, esc = _cortadas(r, e, p)
            s = so.secao(sol, e, p)
            res["cortes"].append({"eixo": e, "posicao_m": p, "tirantes_kN": round(t, 2), "escoras_kN": round(esc, 2),
                                  "solido_T_kN": round(s.tracao, 2), "solido_M_kNm": round(s.momento, 2),
                                  "solido_z_T_m": round(s.z_tracao, 3)})
            linhas.append([cid, "corte", f"{e}={p}", "tirantes_kN", round(t, 2)])
            linhas.append([cid, "corte", f"{e}={p}", "solido_T_kN", round(s.tracao, 2)])
        resultados.append(res)
    (SAIDA / "casos.json").write_text(json.dumps({"unidades": "kN, m, MPa (fck)", "casos": entradas},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    (SAIDA / "resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(SAIDA / "resultados.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["caso", "tipo", "onde", "grandeza", "valor"])
        w.writerows(linhas)
    print("ok", SAIDA)


if __name__ == "__main__":
    main()
