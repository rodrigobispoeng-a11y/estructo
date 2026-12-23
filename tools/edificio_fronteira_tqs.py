"""Edifício de casos de fronteira para as rodadas de validação contra o TQS V26 (pedido do Eng. Rodrigo, 29/11/2026
01h19: «prever outros testes, para verificar casos extremos e de fronteira»). Complementa o `edificio_teste_tqs`
com o que um edifício regular não exercita, só com o que a ponte (`estructo.tqs.ida` e `montar_no_tqs.py`) já leva:

- Térreo com pé-direito de 4,50 m e os outros de 3,00 m (rigidez de pilar muito diferente entre andares).
- P2 morre no Piso 1: acima dele a V1 vence 12 m sem apoio intermediário (viga longa 20/60).
- P7 nasce na V2 do Piso 1 (pilar de transição, `nasce_em` = Viga) e sobe até a Cobertura.
- P3 com mudança de seção 40 × 40 → 20 × 40 (inércia trocada de direção no Piso 2).
- P4 circular Ø 40 e P5 20 × 50; com `--girado`, P5 girado 30° (o Estructo ainda recusa a flexibilização viga–pilar
  em pilar girado, S2-MOLA-LIGACAO).
- Sacada em balanço de 2 m (x de 12 a 14): V1 e V2 em balanço, V6 de borda apoiada nas pontas (apoios escolhidos no
  Estructo; canto em L fora de pilar), laje L3 rebaixada 5 cm.
- Parede de 0,50 tf/m sobre a L1 (carga linear em laje) e 0,80 tf/m na V2 (carga linear em viga); carga concentrada
  de 5 tf no meio da L2.
- Vento com outra categoria e classe (I, C), S1 = 1,10, e excentricidade da 6.1.4 (8 casos, D-367).

Nada aqui é projeto: são dados de entrada de teste, com valores redondos em tf.

Uso: python -m tools.edificio_fronteira_tqs [destino.estr] [--p-delta] [--girado]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import (
    CargaAplicada, CargaLinearLaje, CargaPontual, Laje, Pilar, Viga, definir_forma, sincronizar_lances,
)
from estructo.modelo.vento import CasoVento

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Edificio-fronteira-TQS" + arquivo.EXTENSAO)
NOME = "Teste Fronteira"                       # no TQS: EST-TESTE-FRONTEIRA
TF = 9.80665
G_LAJE, Q_LAJE = 0.20, 0.30                    # tf/m²
PAREDE_LAJE, PAREDE_VIGA, CONCENTRADA = 0.50, 0.80, 5.0     # tf/m, tf/m, tf


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _laje(nome, contorno, esp=0.12, rebaixo=0.0) -> Laje:
    laje = Laje(nome, contorno=contorno, espessura=esp)
    laje.rebaixo = rebaixo
    laje.cargas += [CargaAplicada("Permanente", G_LAJE * TF), CargaAplicada("Variável", Q_LAJE * TF)]
    return laje


def edificio_fronteira(girado: bool = False) -> Edificio:
    """`girado`: P5 girado 30° (variante: o Estructo ainda recusa a flexibilização viga–pilar em pilar girado)."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    p1 = Pavimento("Piso 1", 4.5, 4.5, "Tipo")
    p2 = Pavimento("Piso 2", 7.5, 3.0, "Tipo")
    cob = Pavimento("Cobertura", 10.5, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, p1, p2, cob])

    def pilar(nome, x, y, b, h, nasce=fund, morre=cob, **kw):
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        e.pilares.append(p)
        return p

    pilar("P1", 0.0, 0.0, 0.30, 0.30)
    pilar("P2", 6.0, 0.0, 0.30, 0.30, morre=p1)                     # morre no Piso 1
    p3 = pilar("P3", 12.0, 0.0, 0.40, 0.40)
    for lc in p3.lances:
        if lc.pavimento_id in (p2.id, cob.id):
            lc.b, lc.h = 0.20, 0.40                                 # mudança de seção: inércia trocada em x
    p4 = pilar("P4", 0.0, 6.0, 0.40, 0.40)
    definir_forma(p4, "Circular")
    pilar("P5", 6.0, 6.0, 0.20, 0.50, angulo=math.radians(30.0 if girado else 0.0))
    pilar("P6", 12.0, 6.0, 0.30, 0.30)
    pilar("P7", 3.0, 6.0, 0.25, 0.25, nasce=p1, nasce_em="Viga")    # transição: nasce na V2 do Piso 1

    for pav in (p1, p2, cob):
        pav.vigas += [Viga("V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (14.0, 0.0)]),     # balanço de 2 m
                      Viga("V2", b=0.20, h=0.60, pontos=[(0.0, 6.0), (14.0, 6.0)]),
                      Viga("V3", b=0.15, h=0.50, pontos=[(0.0, 0.0), (0.0, 6.0)]),
                      Viga("V4", b=0.15, h=0.50, pontos=[(6.0, 0.0), (6.0, 6.0)]),
                      Viga("V5", b=0.15, h=0.50, pontos=[(12.0, 0.0), (12.0, 6.0)]),
                      Viga("V6", b=0.15, h=0.40, pontos=[(14.0, 0.0), (14.0, 6.0)])]   # borda da sacada
        v2 = pav.vigas[1]
        pav.vigas[5].apoios = [pav.vigas[0].id, v2.id]        # a borda da sacada apoia nas pontas dos balanços
        if pav is p1:
            v2.cargas.append(CargaAplicada("Permanente", PAREDE_VIGA * TF))
        l1 = _laje("L1", _ret(0.0, 0.0, 6.0, 6.0))
        l2 = _laje("L2", _ret(6.0, 0.0, 12.0, 6.0))
        l3 = _laje("L3", _ret(12.0, 0.0, 14.0, 6.0), esp=0.10, rebaixo=0.05)              # sacada rebaixada
        if pav is p2:
            l1.cargas_lineares.append(CargaLinearLaje(pontos=[(1.0, 3.0), (5.0, 3.0)], natureza="Permanente",
                                                      valor=PAREDE_LAJE * TF))
            c = CargaPontual("C1", pontos=[(9.0, 3.0)])
            c.permanente[2] = CONCENTRADA * TF
            pav.cargas_pontuais.append(c)
        pav.lajes += [l1, l2, l3]

    v = e.vento
    v.v0, v.origem_v0 = 30.0, "valor de teste (casos de fronteira)"
    v.s1, v.s3, v.categoria, v.classe = 1.10, 1.0, "I", "C"
    v.excentricidade = 7.5                                          # 6.1.4, 7,5 % (D-367: 8 casos)
    v.casos = [CasoVento(math.radians(a), ca=1.20) for a in (90.0, 270.0, 0.0, 180.0)]
    return e


def projeto_fronteira(p_delta: str = "nunca", girado: bool = False) -> Projeto:
    e = edificio_fronteira(girado)
    proj = Projeto(obra=Obra("Rodadas de validação TQS: fronteira"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    proj.criterios.append(Criterio("p_delta_aplicar", p_delta, "edifício", e.id))
    return proj


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    destino = Path(args[0]) if args else DESTINO
    proj = projeto_fronteira("sempre" if "--p-delta" in argv else "nunca", "--girado" in argv)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(proj, destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
