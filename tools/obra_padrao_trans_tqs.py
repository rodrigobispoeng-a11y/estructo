"""VI.11d1: modelo-padrão de TRANSIÇÃO da validação Estructo × TQS (pedidos do Eng. Rodrigo: 13/12/2026, «vigas de
transição» na fila dos modelos-padrão especiais; 20/12/2026, «validações com [...] vigas de transição, pilares com
seção rotacionada em determinados pavimentos, pilar nascendo em laje no modelo VI» e «uma versão de múltiplos
pavimentos (25 pavimentos tipo)»). Complementa a obra-padrão (`tools/obra_padrao_tqs.py`) e a de geometria especial
(`tools/obra_padrao_geo_tqs.py`, pilar girado no edifício inteiro), só com o que a ponte já leva ao TQS:

- Malha 4 × 2 vãos de 6 m (x 0–24, y 0–12). Plantas: Fundação (0,00), Transição (3,00), Piso 2 (6,00), Tipo com N
  repetições (5 na versão curta; 25 na versão alta, em três plantas Tipo 1/2/3 para os pilares afinarem), Cobertura e
  Ático (casa de máquinas e reservatório), pé-direito de 3,00 m. MODELO VI (lajes no pórtico), o único em que o TQS
  aceita pilar nascendo em laje.
- VIGAS DE TRANSIÇÃO: na fachada y = 0 os pilares P2 (x = 6) e P4 (x = 18) nascem na V1 da Transição, no meio dos
  vãos de 12 m entre P1, P3 e P5; a seção da V1 sai da carga (30 × 160 na curta, 60 × 260 na alta). O P20 nasce
  no meio do vão x 18–24 da V5 (viga interna, num nó só dela) e leva a V9 (x = 21) das plantas de cima: sem um pilar
  assim, nascendo em meio de vão, a extração gráfica do TQS V25 para na Transição (D-2400, variantes TRV/TRC).
- PILARES COM A SEÇÃO GIRADA SÓ EM ALGUMAS PLANTAS («Poligonal» por planta, que a ponte leva como «R b/h ANG»): P3
  a 0° até o Piso 2 e a 30° do Tipo para cima; P8 (interno) a 0° até o Piso 2, a 90° nos Tipos (a inércia maior troca
  de direção) e a 45° na Cobertura.
- PILAR NASCENDO EM LAJE: os 4 pilares 20 × 20 do Ático (P16 a P19) nascem na laje maciça de 15 cm da Cobertura
  (x 6–12, y 6–12), fora das vigas, e levam a laje do reservatório (4 × 4 m, 0,50 tf/m² de água e equipamentos).
- Pilares pré-dimensionados pela carga de cada lance (`tools/obra_padrao_comum.lado_pela_carga`); fck 30 nos pilares
  da curta e 40 na alta. Vigas 20 × 60 na Transição e 15 × 50 nas demais; lajes maciças por painel (15 cm na
  Transição e na Cobertura, 12 nas outras). Alvenaria de 0,50 tf/m nas vigas de borda do Piso 2 e dos Tipos.
- Fundações: um bloco de estacas ø40 sob cada pilar, com o menor arranjo do catálogo que leva a carga.
- Vento como a obra-padrão (classe pela altura).

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_trans_tqs [--tipos N] [destino.estr]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, sincronizar_lances
from tools.obra_padrao_comum import (
    TF, argumentos, blocos_pela_carga, carga_lance, empilhar, grupos_tipo, lado_pela_carga, laje_painel, poligono_girado,
    vento_padrao,
)

PASTA = Path(__file__).resolve().parents[1] / "exemplos"
XS = (0.0, 6.0, 12.0, 18.0, 24.0)             # m
YS = (0.0, 6.0, 12.0)
ALVENARIA = 0.50                              # tf/m nas vigas de borda
CARGAS = {"Transição": (0.20, 0.30), "Piso 2": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10),
          "Ático": (0.50, 0.10)}
ESPESSURA = {"Transição": 0.15, "Piso 2": 0.12, "Tipo": 0.12, "Cobertura": 0.15, "Ático": 0.10}
NASCEM_NA_TRANSICAO = ("P2", "P4")            # na V1 (y = 0) da Transição
# graus por planta (chave = nome da planta ou «Tipo» para todas as plantas tipo); planta ausente = 0°
GIROS = {"P3": {"Tipo": 30.0, "Cobertura": 30.0}, "P8": {"Tipo": 90.0, "Cobertura": 45.0}}
ATICO = ((7.0, 7.0), (11.0, 7.0), (11.0, 11.0), (7.0, 11.0))     # pilares nascendo na laje da Cobertura
LAJE_SOB_ATICO = (6.0, 6.0, 12.0, 12.0)
X_MEIO = 21.0                                 # P20 nascendo no meio do vão x 18–24 da V5 e a V9 de cima (D-2400)


def nome(tipos: int) -> str:
    return "OP Transicao" if tipos <= 10 else f"OP Transicao {tipos}"      # no TQS: EST-OP-TRANSICAO[-25]


def _chave(pav_nome: str) -> str:
    return "Tipo" if pav_nome.startswith("Tipo") else pav_nome


def _area(nome_p: str, x: float, y: float, baixo: bool) -> float:
    """Área de influência (m²) do pilar; abaixo da transição P1, P3 e P5 levam também metade de P2 e P4."""
    interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
    canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
    a = 36.0 if interno else (9.0 if canto else 18.0)
    if baixo and nome_p in ("P1", "P5"):
        a += 9.0
    elif baixo and nome_p == "P3":
        a += 18.0
    return a


def _pilares(e: Edificio, fund, trans, cob, fck: float, alto: bool) -> dict[str, float]:
    """Os 15 pilares da malha (P2 e P4 nascendo na V1 da Transição) e as áreas de influência do 1º lance. Lado fixo
    (interno, borda, canto) de 30/25/30 cm na versão curta e 50/40/40 na alta; o outro sai da carga."""
    bi, bb, bc = (0.50, 0.40, 0.40) if alto else (0.30, 0.25, 0.30)
    areas: dict[str, float] = {}
    n = 0
    baixo = {fund.id, trans.id}
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            if p.nome in NASCEM_NA_TRANSICAO:
                p.nasce_pavimento_id, p.nasce_em = trans.id, "Viga"
            if p.nome in GIROS:
                p.forma = "Poligonal"
            sincronizar_lances(e, p)
            interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            for lc in p.lances:
                pav = next(q for q in e.pavimentos if q.id == lc.pavimento_id)
                nk = carga_lance(e, p, lc.pavimento_id, _area(p.nome, x, y, lc.pavimento_id in baixo))
                if interno:                                   # bi (x) × variável (y)
                    lc.b, lc.h = bi, lado_pela_carga(nk, bi, 0.60, fck)
                elif canto:
                    lc.b, lc.h = bc, lado_pela_carga(nk, bc, bc, fck)
                elif y in (YS[0], YS[-1]):                    # borda ao longo de x: lado maior na direção da viga
                    lc.b, lc.h = lado_pela_carga(nk, bb, 0.50, fck), bb
                else:
                    lc.b, lc.h = bb, lado_pela_carga(nk, bb, 0.50, fck)
                if p.nome in GIROS:
                    graus = GIROS[p.nome].get(_chave(pav.nome), 0.0)
                    lc.poligono = poligono_girado(lc.b, lc.h, graus)
            areas[p.nome] = _area(p.nome, x, y, True)
            e.pilares.append(p)
    return areas


def _atico(e: Edificio, cob, atico) -> None:
    for k, (x, y) in enumerate(ATICO, start=16):
        p = Pilar(f"P{k}", x=x, y=y, nasce_pavimento_id=cob.id, morre_pavimento_id=atico.id)
        p.nasce_em = "Laje"
        sincronizar_lances(e, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        e.pilares.append(p)
    for k, (a, z) in enumerate(zip(ATICO, ATICO[1:] + ATICO[:1]), start=1):
        atico.vigas.append(Viga(f"V{k}", b=0.15, h=0.40, pontos=[a, z]))
    g, q = CARGAS["Ático"]
    atico.lajes.append(laje_painel("L1", *ATICO[0], *ATICO[2], ESPESSURA["Ático"], g, q))


def _pilar_meio(e: Edificio, trans, cob, fck: float, alto: bool) -> None:
    """D-2400: P20 nascendo no meio do vão x 18–24 da V5 da Transição, sob a V9 das plantas de cima (área de influência
    6 × 3 m: metade do vão de 12 m da V9 e metade dos dois painéis de 3 m)."""
    b = 0.40 if alto else 0.25
    p = Pilar("P20", x=X_MEIO, y=YS[1], nasce_pavimento_id=trans.id, morre_pavimento_id=cob.id)
    p.nasce_em = "Viga"
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b = b
        lc.h = lado_pela_carga(carga_lance(e, p, lc.pavimento_id, 18.0), b, b, fck)
    e.pilares.append(p)


def _secao_v5(e: Edificio) -> tuple[float, float]:
    """b × h (m) da V5 da Transição pela carga do P20 no meio do vão de 6 m, como a V1 (`_secao_transicao`), com o
    mínimo de 20 × 60 das outras vigas da Transição."""
    p20 = next(p for p in e.pilares if p.nome == "P20")
    nk = carga_lance(e, p20, p20.lances[0].pavimento_id, 18.0)
    md = 1.4 * 0.75 * nk * TF * 6.0 / 4 / 1000.0                   # MN·m
    b = 0.20 if nk < 100.0 else (0.30 if nk < 300.0 else 0.60)
    d = math.sqrt(md / (b * 0.25 * e.fck / 1.4))
    return b, max(0.60, math.ceil((d + 0.10) / 0.10 - 1e-9) * 0.10)


def _secao_transicao(e: Edificio, trans) -> tuple[float, float]:
    """b × h (m) da V1 da Transição pela carga dos pilares que nascem nela: P no meio do vão de 12 m, M ≈ 0,75·P·L/4
    (continuidade no P3) e K = Md/(b·d²·fcd) ≤ 0,25; pré-dimensionamento de entrada."""
    p2 = next(p for p in e.pilares if p.nome == "P2")
    nk = carga_lance(e, p2, p2.lances[0].pavimento_id, 18.0)
    md = 1.4 * 0.75 * nk * TF * 12.0 / 4 / 1000.0                  # MN·m
    b = 0.30 if nk < 300.0 else 0.60
    d = math.sqrt(md / (b * 0.25 * e.fck / 1.4))
    return b, math.ceil((d + 0.10) / 0.10 - 1e-9) * 0.10


def _vigas(pav, b: float, h: float, alvenaria: bool, v1: tuple[float, float] | None = None,
           v5: tuple[float, float] | None = None, v9: bool = False) -> None:
    def viga(nome_v, a, z, bb=b, hh=h):
        v = Viga(nome_v, b=bb, h=hh, pontos=[a, z])
        pav.vigas.append(v)
        return v
    bb1, hh1 = v1 or (b, h)
    borda = [viga("V1", (XS[0], YS[0]), (XS[-1], YS[0]), bb1, hh1), viga("V2", (XS[0], YS[-1]), (XS[-1], YS[-1])),
             viga("V3", (XS[0], YS[0]), (XS[0], YS[-1])), viga("V4", (XS[-1], YS[0]), (XS[-1], YS[-1]))]
    viga("V5", (XS[0], YS[1]), (XS[-1], YS[1]), *(v5 or (b, h)))
    for k, x in enumerate(XS[1:-1], start=6):
        viga(f"V{k}", (x, YS[0]), (x, YS[-1]))
    if v9:                                            # apoiada no P20 (D-2400)
        viga("V9", (X_MEIO, YS[0]), (X_MEIO, YS[-1]), 0.15, 0.40)
    if alvenaria:
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _lajes(pav, chave: str, v9: bool = False) -> None:
    g, q = CARGAS[chave]
    k = 0
    xs = sorted({*XS, X_MEIO}) if v9 else XS
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            k += 1
            h = ESPESSURA[chave]
            pav.lajes.append(laje_painel(f"L{k}", x0, y0, x1, y1, h, g, q))


def obra_transicao(tipos: int = 5) -> Edificio:
    grupos = grupos_tipo(tipos)
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Transição", 1, "Tipo"), ("Piso 2", 1, "Tipo"),
                     *[(g, r, "Tipo") for g, r in grupos], ("Cobertura", 1, "Cobertura"), ("Ático", 1, "Cobertura")])
    fund, trans, piso2, *tipos_pavs, cob, atico = pavs
    e = Edificio(nome(tipos), "Residencial", pavimentos=pavs)
    e.modelo_estrutural = "VI"
    e.fck_pilares = 30.0 if tipos <= 10 else 40.0
    areas = _pilares(e, fund, trans, cob, e.fck_pilares, tipos > 10)
    _pilar_meio(e, trans, cob, e.fck_pilares, tipos > 10)
    _atico(e, cob, atico)

    _vigas(trans, 0.20, 0.60, alvenaria=False, v1=_secao_transicao(e, trans), v5=_secao_v5(e))
    _lajes(trans, "Transição")
    _vigas(piso2, 0.15, 0.50, alvenaria=True, v9=True)
    _lajes(piso2, "Piso 2", v9=True)
    for pav in tipos_pavs:
        _vigas(pav, 0.15, 0.50, alvenaria=True, v9=True)
        _lajes(pav, "Tipo", v9=True)
    _vigas(cob, 0.15, 0.50, alvenaria=False, v9=True)
    _lajes(cob, "Cobertura", v9=True)
    blocos_pela_carga(e, fund, areas)
    vento_padrao(e)
    return e


def projeto_transicao(tipos: int = 5) -> Projeto:
    e = obra_transicao(tipos)
    proj = Projeto(obra=Obra("Obra-padrão de transição (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def destino_padrao(tipos: int) -> Path:
    sufixo = "" if tipos <= 10 else f"-{tipos}"
    return PASTA / (f"Obra-padrao-transicao{sufixo}-TQS" + arquivo.EXTENSAO)


def main(argv: list[str]) -> int:
    tipos, args = argumentos(argv)
    destino = Path(args[0]) if args else destino_padrao(tipos)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto_transicao(tipos), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
