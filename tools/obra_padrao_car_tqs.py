"""VI.11g7: modelo-padrão de CONCRETO DE ALTA RESISTÊNCIA da validação Estructo × TQS (pedido do Eng. Rodrigo de 25/12/2026,
continuar a validação das obras-padrão). Nas dezesseis anteriores nenhum concreto passa de C40, e por isso nunca entraram na
comparação o fator ηc (NBR 6118:2023, 8.2.10.1, fck > 40 MPa), o αc, o λ e o εcu do grupo II (fck > 50 MPa), o módulo e a
fct,m do grupo II, a armadura mínima deles, os cobrimentos da CAA III nem o γn do pilar estreito (13.2.3). Aqui, no Modelo IV:

- Malha 3 × 2 vãos (x 0–21 de 7 em 7 m, y 0–14); Fundação, Piso 1, Tipo 1 e Tipo 2 com 3 repetições cada e Cobertura.
- Vigas 20 × 60 e lajes maciças de 16 cm em C50 (o TQS não grava o edifício com elas acima disso, D-3685);
  pilares em C70 até o Tipo 1 e em C50 acima; fundações em C40; CAA III.
- Pilares: P1 e P4 15 × 80 (γn = 1,20), P6 ø60 circular, P7 40 × 50, P2 e P3 70 × 20 (esbeltos no térreo de 4,50 m), os
  outros 20 × 60 e 30 × 30.
- Sapatas isoladas e o vento da obra-padrão.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_car_tqs [destino.estr]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, sincronizar_lances
from tools.obra_padrao_comum import TF, laje_painel, vento_padrao

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-CAR-TQS" + arquivo.EXTENSAO)
NOME = "OP CAR"                               # no TQS: EST-OP-CAR
XS = (0.0, 7.0, 14.0, 21.0)                   # m
YS = (0.0, 7.0, 14.0)
PE_TERREO, PE_DIREITO, REPETICOES = 4.50, 3.0, 3
B, H, H_LAJE = 0.20, 0.60, 0.16
ALVENARIA = 0.60                              # tf/m nas vigas de borda
CARGAS = {"Piso 1": (0.20, 0.30), "Tipo 1": (0.15, 0.20), "Tipo 2": (0.15, 0.20), "Cobertura": (0.10, 0.10)}
FCK_VIGAS, FCK_PILARES, FCK_PILARES_ALTO, FCK_FUNDACOES = 50.0, 70.0, 50.0, 40.0
SECOES = {"P1": (0.15, 0.80), "P4": (0.15, 0.80), "P2": (0.70, 0.20), "P3": (0.70, 0.20), "P6": (0.60, 0.60),
          "P7": (0.40, 0.50), "P5": (0.20, 0.60), "P8": (0.20, 0.60), "P10": (0.60, 0.20), "P11": (0.60, 0.20)}
CANTO = (0.30, 0.30)
ABA, H_SAPATA = 1.00, 0.90


def _pilares(e: Edificio, fund, cob) -> None:
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            if p.nome == "P6":
                p.forma = "Circular"
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = SECOES.get(p.nome, CANTO)
            e.pilares.append(p)


def _planta(pav) -> None:
    eixos = [((XS[0], YS[0]), (XS[-1], YS[0])), ((XS[0], YS[-1]), (XS[-1], YS[-1])),
             ((XS[0], YS[0]), (XS[0], YS[-1])), ((XS[-1], YS[0]), (XS[-1], YS[-1])),
             ((XS[0], YS[1]), (XS[-1], YS[1])), ((XS[1], YS[0]), (XS[1], YS[-1])), ((XS[2], YS[0]), (XS[2], YS[-1]))]
    for k, (a, z) in enumerate(eixos, start=1):
        v = Viga(f"V{k}", b=B, h=H, pontos=[a, z])
        if k <= 4 and pav.nome != "Cobertura":
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
        pav.vigas.append(v)
    g, q = CARGAS[pav.nome]
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            pav.lajes.append(laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_LAJE, g, q))


def obra_car() -> Edificio:
    from estructo.modelo import sapatas as sp
    cota_1, cota_2 = PE_TERREO + PE_DIREITO, PE_TERREO + PE_DIREITO * (REPETICOES + 1)
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    pavs = [fund, Pavimento("Piso 1", PE_TERREO, PE_TERREO, "Tipo"),
            Pavimento("Tipo 1", cota_1, PE_DIREITO, "Tipo", repeticoes=REPETICOES),
            Pavimento("Tipo 2", cota_2, PE_DIREITO, "Tipo", repeticoes=REPETICOES),
            Pavimento("Cobertura", cota_2 + PE_DIREITO * REPETICOES, PE_DIREITO, "Cobertura")]
    e = Edificio(NOME, "Residencial", pavimentos=pavs)
    e.fck, e.fck_pilares, e.fck_fundacoes, e.caa = FCK_VIGAS, FCK_PILARES, FCK_FUNDACOES, "III"
    for pav in pavs[3:]:
        pav.fck_pilares = FCK_PILARES_ALTO
    _pilares(e, fund, pavs[-1])
    for pav in pavs[1:]:
        _planta(pav)
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=ABA, altura=H_SAPATA, nome=f"S{k}"))
    vento_padrao(e)
    return e


def projeto_car() -> Projeto:
    e = obra_car()
    proj = Projeto(obra=Obra("Obra-padrão de concreto de alta resistência (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_car(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
