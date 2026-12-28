"""VI.11i2: modelo-padrão de FUNDAÇÕES EM C50 da validação Estructo × TQS (pedido do Eng. Rodrigo de 26/12/2026, mais edifícios
padrão). Em todas as anteriores as sapatas e os blocos vão até C40, e a VI.11g8 mudou neles os coeficientes do concreto acima disso
(ηc e αv2 pela classe, NBR 6118:2023, 8.2.10.1 e 22.3.2) só com a conferência pela norma. Aqui, para o concreto pesar no resultado:

- A malha e os pisos da obra-padrão de fundações (4 × 2 vãos de 5 m, vigas 15 × 50, lajes de 12 cm), com o Tipo repetido 8 vezes:
  dez pisos, 30 m de altura, Modelo IV e vento da obra-padrão.
- Pilares 40 × 40 e fundações em C50; vigas e lajes em C30.
- SAPATAS (x ≤ 11,5): de DIVISA com viga alavanca (P1, P6, P11 até P2, P7, P12), isoladas trapezoidais, de ALTURA CONSTANTE (P13),
  BAIXA e larga (P3, a flexão manda) e ASSOCIADA (P8 e P16).
- BLOCOS (x ≥ 15), estacas ø40 de 12 m: 2 (P4), 5 em pentágono (P5), 4 (P10), 3 em linha (P14), 4 com uma no centro (P15) e 6
  sob dois pilares (P9 e P17), e as cintas entre eles.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_fundacoes_c50_tqs [destino.estr]
"""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Viga
from tools import obra_padrao_fundacoes_tqs as base
from tools.obra_padrao_comum import TF, empilhar, vento_padrao

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-fundacoes-C50-TQS" + arquivo.EXTENSAO)
NOME = "OP Fund C50"                          # no TQS: EST-OP-FUND-C50
REPETICOES, LADO = 8, 0.40
FCK_VIGAS, FCK_PILARES, FCK_FUNDACOES = 30.0, 50.0, 50.0
ABA, H_SAPATA, H_BAIXA, H_BORDA = 1.00, 0.80, 0.60, 0.40          # m
DIVISA_B, DIVISA_L = 1.60, 2.60               # m
ALAVANCA_B, ALAVANCA_H = 0.40, 0.80           # m
ESTACA_D, ESTACA_L = 0.40, 12.0               # m
BLOCOS = {("P4",): (2, "2 em linha"), ("P5",): (5, "Pentágono"), ("P10",): (4, "Quadrado 2 × 2"),
          ("P14",): (3, "3 em linha"), ("P15",): (5, "Quadrado com estaca central"), ("P9", "P17"): (6, "2 × 3")}


def _sapatas(e: Edificio, fund, ids: dict[str, str]) -> None:
    from estructo.modelo import sapatas as sp

    def sapata(nomes, tipo="Isolada", altura=H_SAPATA, **k):
        s = sp.sapata_sob_pilares(e, fund.id, [ids[n] for n in nomes], tipo, altura=altura,
                                  nome=f"S{len(fund.sapatas) + 1}", **k)
        fund.sapatas.append(s)
        return s
    for divisa, interno in base.DIVISAS.items():
        a = sapata([divisa], "Divisa", dimensoes=(DIVISA_B, DIVISA_L), lado_divisa="Esquerda")
        b = sapata([interno], aba=ABA)
        fund.vigas_alavanca.append(sp.viga_alavanca_entre(e, fund, a.id, b.id, b=ALAVANCA_B, h=ALAVANCA_H,
                                                          nome=f"VA{len(fund.vigas_alavanca) + 1}"))
    sapata(["P3"], altura=H_BAIXA, aba=ABA, altura_borda=H_BORDA)
    sapata(["P13"], aba=ABA, altura_borda=H_SAPATA)
    sapata(["P8", "P16"], "Associada", aba=ABA)


def _blocos(e: Edificio, fund, ids: dict[str, str]) -> None:
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo.blocos import bloco_sob_pilares
    for pilares, (n, nome) in BLOCOS.items():
        arranjo = next(a for a in ar.CATALOGO[n] if a.nome == nome)
        b = bloco_sob_pilares(e, fund.id, [ids[p] for p in pilares], arranjo, ESTACA_D, nome=f"B{len(fund.blocos) + 1}")
        b.estacas = [dataclasses.replace(est, comprimento=ESTACA_L) for est in b.estacas]
        fund.blocos.append(b)
    for k, (a, z) in enumerate((((15.0, 0.0), (20.0, 0.0)), ((15.0, 10.0), (20.0, 10.0)), ((15.0, 0.0), (15.0, 10.0)),
                                ((20.0, 0.0), (20.0, 10.0))), start=1):
        v = Viga(f"V{k}", b=base.B, h=base.H, pontos=[a, z])
        v.cargas.append(CargaAplicada("Permanente", base.ALVENARIA * TF))
        fund.vigas.append(v)


def obra_fundacoes_c50() -> Edificio:
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Piso 1", 1, "Tipo"), ("Tipo", REPETICOES, "Tipo"),
                     ("Cobertura", 1, "Cobertura")])
    fund, cob = pavs[0], pavs[-1]
    e = Edificio(NOME, "Residencial", pavimentos=pavs)
    e.fck, e.fck_pilares, e.fck_fundacoes = FCK_VIGAS, FCK_PILARES, FCK_FUNDACOES
    ids = base._pilares(e, fund, cob)
    for p in e.pilares:
        for lc in p.lances:
            lc.b = lc.h = LADO
    for pav in pavs[1:]:
        base._piso(pav, pav.nome)
    _sapatas(e, fund, ids)
    _blocos(e, fund, ids)
    vento_padrao(e)
    return e


def projeto_fundacoes_c50() -> Projeto:
    e = obra_fundacoes_c50()
    proj = Projeto(obra=Obra("Obra-padrão de fundações em C50 (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_fundacoes_c50(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
