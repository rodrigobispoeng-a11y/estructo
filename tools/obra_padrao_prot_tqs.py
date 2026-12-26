"""VI.11b1: modelo-padrão de PROTENDIDAS da validação Estructo × TQS (pedidos do Eng. Rodrigo: 13/12/2026, «laje e vigas
protendidas, vigas pelo V-PRO» na fila dos modelos-padrão especiais; 20/12/2026, «validações com lajes protendidas,
vigas protendidas» e «uma versão de múltiplos pavimentos (25 pavimentos tipo)»). Edifício comercial de lajes lisas
protendidas com um salão sem pilares internos na cobertura, vencido por vigas protendidas:

- Malha 3 × 2 vãos de 8 m (x 0–24, y 0–16). Plantas: Fundação (0,00), Tipo com N repetições a partir de 3,00 (5 na
  versão curta; 25 na alta, em três plantas Tipo 1/2/3) e Cobertura, pé-direito de 3,00 m.
- Tipo: planta marcada «Protendido»; LAJE LISA PROTENDIDA maciça de 20 cm (L/40), uma laje só, apoiada direto nos
  pilares internos P6 e P7 e nas vigas de borda 20 × 60. RPUs nas duas direções, como no projeto usual de laje lisa:
  uma faixa concentrada de 1,40 m sobre cada linha de pilares internos e faixas distribuídas de 6,60 m entre elas
  (principal em x: y = 4, 8 e 12; secundária em y: x = 4, 8, 12, 16 e 20), cabos de 2 cordoalhas engraxadas ø12,7,
  número de cabos pelo pré-dimensionamento do Estructo (`numero_cabos` = 0).
- Cobertura: salão sem pilares internos (P6 e P7 morrem no último Tipo); VIGAS PROTENDIDAS V6 (x = 8) e V7 (x = 16),
  25 × 100, vão único de 16 m; lajes maciças de 18 cm entre elas.
- Cargas de escritório (NBR 6120): 0,20 tf/m² de revestimento e divisórias e 0,25 tf/m² de uso nos Tipos; 0,15 / 0,10
  na Cobertura; fachada de 0,30 tf/m nas vigas de borda dos Tipos.
- Pilares pré-dimensionados pela carga de cada lance; concreto C35 nas vigas e lajes; fck 30 nos pilares da curta e
  40 na alta. Fundações: um bloco de estacas ø40 sob cada pilar, pelo menor arranjo retangular que leva a carga.
- Vento como a obra-padrão (classe pela altura).

No TQS, as RPUs entram depois da ponte, pelo editor de lajes protendidas, com os dados do `ida.json`
(`tools/tqs_ponte/editor_protendidas.py`), e os cabos das vigas, pelo V-PRO (`tools/tqs_ponte/vpro_no_tqs.py`), que só
aceita o edifício em modelo VI (`--modelo-vi`).
Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_prot_tqs [--tipos N] [--modelo-vi] [destino.estr]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, sincronizar_lances
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
from tools.obra_padrao_comum import (
    TF, argumentos, blocos_pela_carga, carga_lance, empilhar, grupos_tipo, lado_pela_carga, laje_painel, vento_padrao,
)

PASTA = Path(__file__).resolve().parents[1] / "exemplos"
XS = (0.0, 8.0, 16.0, 24.0)                   # m
YS = (0.0, 8.0, 16.0)
FACHADA = 0.30                                # tf/m nas vigas de borda dos Tipos
CARGAS = {"Tipo": (0.20, 0.25), "Cobertura": (0.15, 0.10)}
H_LISA, H_COBERTURA = 0.20, 0.18
FAIXA_CONCENTRADA, FAIXA_DISTRIBUIDA = 1.40, 6.60       # m
RPUS_X = ((4.0, FAIXA_DISTRIBUIDA), (8.0, FAIXA_CONCENTRADA), (12.0, FAIXA_DISTRIBUIDA))
RPUS_Y = ((4.0, FAIXA_DISTRIBUIDA), (8.0, FAIXA_CONCENTRADA), (12.0, FAIXA_DISTRIBUIDA),
          (16.0, FAIXA_CONCENTRADA), (20.0, FAIXA_DISTRIBUIDA))
INTERNOS = ("P6", "P7")
VIGAS_PROTENDIDAS = ("V6", "V7")


def nome(tipos: int) -> str:
    return "OP Protendidas" if tipos <= 10 else f"OP Protendidas {tipos}"   # no TQS: EST-OP-PROTENDIDAS[-25]


def _pilares(e: Edificio, fund, ultimo_tipo, cob, fck: float, alto: bool) -> dict[str, float]:
    bi, bb, bc = (0.50, 0.40, 0.40) if alto else (0.40, 0.25, 0.30)
    areas: dict[str, float] = {}
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            interno = p.nome in INTERNOS
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            if interno:
                p.morre_pavimento_id = ultimo_tipo.id                # salão sem pilares internos na Cobertura
            sincronizar_lances(e, p)
            # a Cobertura sem os internos joga nas bordas a carga do salão: a área cresce na borda do vão de 16 m
            area = 64.0 if interno else (16.0 if canto else (48.0 if x in (XS[1], XS[2]) else 32.0))
            for lc in p.lances:
                nk = carga_lance(e, p, lc.pavimento_id, area)
                if interno:
                    lc.b, lc.h = bi, lado_pela_carga(nk, bi, 0.60, fck)
                elif canto:
                    lc.b, lc.h = bc, lado_pela_carga(nk, bc, bc, fck)
                elif y in (YS[0], YS[-1]):
                    lc.b, lc.h = lado_pela_carga(nk, bb, 0.50, fck), bb
                else:
                    lc.b, lc.h = bb, lado_pela_carga(nk, bb, 0.50, fck)
            areas[p.nome] = area
            e.pilares.append(p)
    return areas


def _bordas(pav, b: float, h: float, carga: float = 0.0) -> None:
    for nome_v, a, z in (("V1", (XS[0], YS[0]), (XS[-1], YS[0])), ("V2", (XS[0], YS[-1]), (XS[-1], YS[-1])),
                         ("V3", (XS[0], YS[0]), (XS[0], YS[-1])), ("V4", (XS[-1], YS[0]), (XS[-1], YS[-1]))):
        v = Viga(nome_v, b=b, h=h, pontos=[a, z])
        if carga:
            v.cargas.append(CargaAplicada("Permanente", carga * TF))
        pav.vigas.append(v)


def _rpus(pav) -> None:
    """RPUs da laje lisa, de borda a borda (linha de referência no eixo da faixa, ativa no início)."""
    k = 0
    for direcao, faixas in (("Principal", RPUS_X), ("Secundária", RPUS_Y)):
        for c, largura in faixas:
            k += 1
            pontos = [(XS[0], c), (XS[-1], c)] if direcao == "Principal" else [(c, YS[0]), (c, YS[-1])]
            pav.rpus.append(RegiaoProtensaoUniforme(nome=f"RPU {k}", pontos=pontos, largura=largura,
                                                    direcao=direcao, cordoalhas_por_cabo=2))


def _tipo(pav) -> None:
    pav.protendido = True
    _bordas(pav, 0.20, 0.60, FACHADA)
    g, q = CARGAS["Tipo"]
    pav.lajes.append(laje_painel("L1", XS[0], YS[0], XS[-1], YS[-1], H_LISA, g, q))
    _rpus(pav)


def _cobertura(pav) -> None:
    _bordas(pav, 0.20, 0.60)
    for nome_v, x in zip(VIGAS_PROTENDIDAS, XS[1:-1]):
        v = Viga(nome_v, b=0.25, h=1.00, pontos=[(x, YS[0]), (x, YS[-1])])
        v.protensao = "Viga protendida"
        pav.vigas.append(v)
    g, q = CARGAS["Cobertura"]
    for k, (x0, x1) in enumerate(zip(XS, XS[1:]), start=1):
        pav.lajes.append(laje_painel(f"L{k}", x0, YS[0], x1, YS[-1], H_COBERTURA, g, q))


def obra_protendidas(tipos: int = 5, modelo_vi: bool = False) -> Edificio:
    """`modelo_vi` (VI.11b2): lajes no pórtico; o V-PRO do TQS só aceita as vigas protendidas nesse modelo estrutural."""
    pavs = empilhar([("Fundação", 1, "Fundação"), *[(g, r, "Tipo") for g, r in grupos_tipo(tipos)],
                     ("Cobertura", 1, "Cobertura")])
    fund, *tipos_pavs, cob = pavs
    e = Edificio(nome(tipos), "Escritórios", pavimentos=pavs)
    if modelo_vi:
        e.modelo_estrutural = "VI"
    e.fck = e.fck_protendidos = e.fck_vigas_protendidas = 35.0
    e.fck_pilares = 30.0 if tipos <= 10 else 40.0
    areas = _pilares(e, fund, tipos_pavs[-1], cob, e.fck_pilares, tipos > 10)
    for pav in tipos_pavs:
        _tipo(pav)
    _cobertura(cob)
    blocos_pela_carga(e, fund, areas)
    vento_padrao(e)
    return e


def projeto_protendidas(tipos: int = 5, modelo_vi: bool = False) -> Projeto:
    e = obra_protendidas(tipos, modelo_vi)
    proj = Projeto(obra=Obra("Obra-padrão de protendidas (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def destino_padrao(tipos: int) -> Path:
    sufixo = "" if tipos <= 10 else f"-{tipos}"
    return PASTA / (f"Obra-padrao-protendidas{sufixo}-TQS" + arquivo.EXTENSAO)


def main(argv: list[str]) -> int:
    modelo_vi = "--modelo-vi" in argv
    tipos, args = argumentos([a for a in argv if a != "--modelo-vi"])
    destino = Path(args[0]) if args else destino_padrao(tipos)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto_protendidas(tipos, modelo_vi), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
