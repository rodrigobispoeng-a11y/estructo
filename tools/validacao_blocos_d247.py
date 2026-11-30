"""Q.5k3: casos do estudo da D-247 para comparar com o TQS V26 (roteiro CT-D de blocos).

Dois blocos do estudo (`docs/blocos/ESTUDO-D-247.md`, seção 2), cada um com h = 0,60 e 0,80 m:
- CT-B1: 4 estacas Ø 40 nos cantos (±0,60 m), bloco 1,90 × 1,90, pilar 20 × 80 (x × y), N = 1000 kN e Mx = 50 kN·m
  (o momento na direção da dimensão longa do pilar: o caso que não fechava em blocos baixos);
- CT-B2: as mesmas 4 estacas mais uma no centro, pilar 30 × 30, N = 1000 kN e My = 50 kN·m (estaca sob o pilar).
Mais um bloco de 2 estacas para os métodos do TQS que só valem nele (Q.5j2, D-703), só com h = 0,80 m:
- CT-B3: 2 estacas Ø 40 a ±0,60 m em x, bloco 2,00 × 0,80, pilar 50 × 30 (x × y), N = 2100 kN (o exemplo de
  `tests/test_blocos_fusco.py`).
fck 25 MPa, d' = 0,062 m (como no estudo), esforços já de cálculo (ELU), sem peso próprio.

Saída em `docs/validacao/blocos-d247/`: `casos.json` (entrada em kN e m) e `resultados.json` (o que o Estructo dá
hoje: reações R1 e R2, a treliça B3 resolvida ou o motivo da recusa, as armaduras do B3, do B2, do B1 (Blévot) e do
Fusco A e B por direção, com as opções padrão dos critérios: seção do pilar «quadrado equivalente», ρ do pilar 3 %).
Uso: `python tools/validacao_blocos_d247.py`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from estructo.fundacoes.blocos import bielas as bi  # noqa: E402
from estructo.fundacoes.blocos import comparacao as cmp  # noqa: E402
from estructo.fundacoes.blocos import reacoes as rc  # noqa: E402
from estructo.fundacoes.blocos.contrato import (Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco,  # noqa: E402
                                                retangulo)

SAIDA = RAIZ / "docs" / "validacao" / "blocos-d247"
D_LINHA = 0.062                      # m, o d' do estudo da D-247
CANTOS = ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6))


CONTORNO_4 = ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95))
CONTORNO_2 = ((-1.0, -0.4), (1.0, -0.4), (1.0, 0.4), (-1.0, 0.4))


def _bloco(cid, h, pilar, centro=False, pos=None, contorno=CONTORNO_4):
    pos = pos if pos is not None else CANTOS + (((0.0, 0.0),) if centro else ())
    est = tuple(Estaca(f"E{k}", x, y, 0.40) for k, (x, y) in enumerate(pos, 1))
    return Bloco(cid, contorno, h, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(*pilar)),), fck=25.0)


def casos():
    """(id, descrição, bloco, esforços do pilar)."""
    saida = []
    for h in (0.60, 0.80):
        cm = round(h * 100)
        saida.append((f"CT-B1-h{cm}", f"4 estacas, pilar 20 × 80, Mx = 50 kN·m, h = {h:.2f} m",
                      _bloco(f"CT-B1-h{cm}", h, (0.20, 0.80)), dict(N=1000.0, Mx=50.0)))
        saida.append((f"CT-B2-h{cm}", f"5 estacas (uma sob o pilar), pilar 30 × 30, My = 50 kN·m, h = {h:.2f} m",
                      _bloco(f"CT-B2-h{cm}", h, (0.30, 0.30), centro=True), dict(N=1000.0, My=50.0)))
    saida.append(("CT-B3-h80", "2 estacas em x, pilar 50 × 30, N = 2100 kN, h = 0,80 m",
                  _bloco("CT-B3-h80", 0.80, (0.50, 0.30), pos=((-0.6, 0.0), (0.6, 0.0)), contorno=CONTORNO_2),
                  dict(N=2100.0)))
    return saida


def _entrada(cid, desc, b, esf):
    return {"id": cid, "descricao": desc,
            "bloco": {"contorno_m": [list(p) for p in b.contorno], "altura_m": b.altura, "fck_MPa": b.fck,
                      "d_linha_m": D_LINHA,
                      "estacas": [{"id": e.id, "x": e.x, "y": e.y, "diametro_m": e.diametro} for e in b.estacas],
                      "pilares": [{"id": p.id, "x": p.x, "y": p.y, "contorno_m": [list(q) for q in p.poligono]}
                                  for p in b.pilares]},
            "esforcos_P1_ELU": esf}


def _resultado(cid, b, esf):
    carga = Carregamento("ELU", {"P1": Esforcos(**esf)}, com_peso_proprio=False)
    r1 = rc.nokkentved(b, carga)
    r2 = rc.rigido_6gl(b, carga)
    saida = {"id": cid, "reacoes_kN": {"R1": {r.id: round(r.normal, 2) for r in r1.estacas},
                                       "R2": {r.id: round(r.normal, 2) for r in r2.estacas}}}
    try:
        tre = bi.resolver(bi.montar(b, carga, r2, d_linha=D_LINHA), b)
        saida["B3"] = {"resolveu": True, "solucao": tre.solucao}
    except (rc.ForaDoDominio, ValueError, RuntimeError) as erro:
        tre = None
        saida["B3"] = {"resolveu": False, "motivo_trelica": str(erro)}
    b3, b2 = cmp.armadura_inferior(b, carga, tre, r2, d_linha=D_LINHA)
    b1 = cmp.armadura_blevot(b, carga, r2, d_linha=D_LINHA)
    fa, fb = cmp.armadura_fusco(b, carga, r2, d_linha=D_LINHA)
    for nome, a in (("B3", b3), ("B2", b2), ("B1", b1), ("Fusco A", fa), ("Fusco B", fb)):
        saida.setdefault(nome, {}).update({"As_x_cm2": None if a.as_x is None else round(float(a.as_x), 2),
                                           "As_y_cm2": None if a.as_y is None else round(float(a.as_y), 2),
                                           "motivo": a.motivo})
    return saida


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    cs = casos()
    (SAIDA / "casos.json").write_text(json.dumps({"unidades": "kN, m, MPa (fck)",
                                                  "casos": [_entrada(*c) for c in cs]}, ensure_ascii=False,
                                                 indent=1), encoding="utf-8")
    res = [_resultado(cid, b, esf) for cid, _d, b, esf in cs]
    (SAIDA / "resultados.json").write_text(json.dumps({"resultados": res}, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    for r in res:
        print(r["id"], "B3:", "ok" if r["B3"].get("resolveu") else r["B3"].get("motivo_trelica", "")[:90],
              "| B3 As", r["B3"]["As_x_cm2"], r["B3"]["As_y_cm2"], "| B2 As", r["B2"]["As_x_cm2"], r["B2"]["As_y_cm2"],
              "| B1", r["B1"]["As_x_cm2"], r["B1"]["As_y_cm2"], "| Fusco A", r["Fusco A"]["As_x_cm2"],
              "| Fusco B", r["Fusco B"]["As_x_cm2"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
