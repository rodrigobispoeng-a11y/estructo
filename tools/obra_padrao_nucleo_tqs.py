"""VI.11g3: modelo-padrão de NÚCLEO E PILARES ESBELTOS da validação Estructo × TQS (pedido do Eng. Rodrigo de 25/12/2026,
continuar a validação das obras-padrão). Reúne, no MODELO VI (lajes no pórtico), o que nenhuma das quatorze anteriores tem:

- Malha 3 × 2 vãos de 6 m (x 0–18, y 0–12); Fundação (0,00), Piso 1 (5,80), Tipo com 5 repetições e Cobertura; pé-direito
  de 5,80 m no térreo e de 3,00 m nos outros. Vigas 20 × 50, lajes maciças de 14 cm, fck 40 nos pilares.
- NÚCLEO em U (P13) de 2,40 × 2,00 m, paredes de 20 cm, aberto para a V5, que passa em frente à porta e faz a VERGA; a laje
  tem o vazio do elevador dentro do núcleo.
- PILARES-PAREDE 20 × 200 nas pontas da V5 (P5 e P8), contra o vento em y.
- PILARES ESBELTOS: P2 e P3 80 × 20 e P10 e P11 60 × 20, com λ de cerca de 95 no térreo (5,50 m de comprimento
  equivalente e 20 cm de lado); no resto do prédio são curtos.
- Blocos de estacas pela carga e o vento da obra-padrão.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_nucleo_tqs [destino.estr]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, definir_abas, definir_forma, sincronizar_lances
from tools.obra_padrao_comum import TF, blocos_pela_carga, laje_painel, vento_padrao

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-nucleo-TQS" + arquivo.EXTENSAO)
NOME = "OP Nucleo"                            # no TQS: EST-OP-NUCLEO
XS = (0.0, 6.0, 12.0, 18.0)                   # m
YS = (0.0, 6.0, 12.0)
PE_TERREO, PE_DIREITO, TIPOS = 5.80, 3.0, 5
B, H, H_LAJE = 0.20, 0.50, 0.14
ALVENARIA = 0.50                              # tf/m nas vigas de borda do Piso 1 e do Tipo
CARGAS = {"Piso 1": (0.20, 0.30), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}
NUCLEO_B, NUCLEO_H, PAREDE = 2.40, 2.00, 0.20
NUCLEO_X, NUCLEO_Y0 = 9.0, YS[1] - B / 2      # eixo em x; as paredes começam na face de baixo da V5
SECOES = {"P2": (0.80, 0.20), "P3": (0.80, 0.20), "P10": (0.60, 0.20), "P11": (0.60, 0.20),      # b (x) × h (y)
          "P5": (0.20, 2.00), "P8": (0.20, 2.00), "P6": (0.30, 0.60), "P7": (0.30, 0.60)}
CANTO = (0.30, 0.30)


def _pilares(e: Edificio, fund, cob) -> dict[str, float]:
    """Os doze pilares da malha e o núcleo; devolve as áreas de influência (m²) para os blocos."""
    areas: dict[str, float] = {}

    def pilar(nome: str, x: float, y: float, area: float) -> Pilar:
        p = Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        sincronizar_lances(e, p)
        e.pilares.append(p)
        areas[nome] = area
        return p
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            p = pilar(f"P{n}", x, y, 27.0 if interno else (9.0 if canto else 18.0))
            for lc in p.lances:
                lc.b, lc.h = SECOES.get(p.nome, CANTO)
    u = pilar("P13", NUCLEO_X, NUCLEO_Y0 + NUCLEO_H / 2, 36.0)
    u.angulo = math.pi                        # aberto para baixo (−y), para a V5
    for lc in u.lances:
        lc.b, lc.h = NUCLEO_B, NUCLEO_H
    definir_forma(u, "Em U")
    for lc in u.lances:
        definir_abas(u, lc, [(NUCLEO_B, PAREDE), (NUCLEO_H, PAREDE), (NUCLEO_H, PAREDE)])
    return areas


def _vigas(pav, alvenaria: bool) -> None:
    eixos = [((XS[0], YS[0]), (XS[-1], YS[0])), ((XS[0], YS[-1]), (XS[-1], YS[-1])),
             ((XS[0], YS[0]), (XS[0], YS[-1])), ((XS[-1], YS[0]), (XS[-1], YS[-1])),
             ((XS[0], YS[1]), (XS[-1], YS[1])), ((XS[1], YS[0]), (XS[1], YS[-1])), ((XS[2], YS[0]), (XS[2], YS[-1]))]
    for k, (a, z) in enumerate(eixos, start=1):
        v = Viga(f"V{k}", b=B, h=H, pontos=[a, z])
        if alvenaria and k <= 4:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
        pav.vigas.append(v)


def _vazio() -> list[tuple[float, float]]:
    """O poço do elevador: entre as paredes do núcleo e a face de cima da V5."""
    x0, x1 = NUCLEO_X - NUCLEO_B / 2 + PAREDE, NUCLEO_X + NUCLEO_B / 2 - PAREDE
    y0, y1 = YS[1] + B / 2, NUCLEO_Y0 + NUCLEO_H - PAREDE
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _lajes(pav, chave: str) -> None:
    g, q = CARGAS[chave]
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            laje = laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_LAJE, g, q)
            if x0 < NUCLEO_X < x1 and y0 == YS[1]:
                laje.furos.append(_vazio())
            pav.lajes.append(laje)


def obra_nucleo() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", PE_TERREO, PE_TERREO, "Tipo")
    tipo = Pavimento("Tipo", PE_TERREO + PE_DIREITO, PE_DIREITO, "Tipo", repeticoes=TIPOS)
    cob = Pavimento("Cobertura", PE_TERREO + PE_DIREITO * (TIPOS + 1), PE_DIREITO, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, piso1, tipo, cob])
    e.modelo_estrutural = "VI"
    e.fck_pilares = 40.0
    areas = _pilares(e, fund, cob)
    for pav, chave in ((piso1, "Piso 1"), (tipo, "Tipo"), (cob, "Cobertura")):
        _vigas(pav, alvenaria=chave != "Cobertura")
        _lajes(pav, chave)
    blocos_pela_carga(e, fund, areas, minimo={"P5": 6, "P8": 6})      # estacas dos dois lados da parede de 2 m
    vento_padrao(e)
    return e


def projeto_nucleo() -> Projeto:
    e = obra_nucleo()
    proj = Projeto(obra=Obra("Obra-padrão de núcleo e pilares esbeltos (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_nucleo(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
