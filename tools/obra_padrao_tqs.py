"""Obra-padrão da validação Estructo × TQS (pedido do Eng. Rodrigo, 13/12/2026: «montar uma obra padrão pela ponte e
fazer essa validação por ela»; as obras reais passaram por ajustes manuais, critérios fora do padrão e armaduras
editadas). A obra é lançada aqui, vai ao TQS V26 pela ponte, é processada do zero no TQS com os critérios PADRÃO da
pasta suporte (decisão do Eng. Rodrigo, 13/12/2026: critérios limpos primeiro, os do escritório numa 2ª passada) e
comparada pelo placar (`tools/validar_obra.py`). Toda diferença que sobrar é do Estructo.

Um edifício médio, residencial, com os casos típicos de projeto (malha 4 × 2 vãos de 5 m, a mesma do edifício de teste
da ponte, `tools/edificio_teste_tqs.py`, cujos encaixes de pilar em L e em U já foram conferidos no TQS):

- Plantas: Fundação (0,00), Transição (3,00), Piso 2 (6,00), Tipo com 5 repetições (9,00 a 21,00) e Cobertura (24,00),
  pé-direito de 3,00 m.
- Pilares: P1 em L e P5 em U nos cantos (abas de 15 cm), P6 pilar-parede 20 × 200, P11 e P15 30 × 30, os de borda
  25 × 50 (25 × 40 a partir do Tipo, mudança de seção no mesmo pilar) e os internos 30 × 60 (30 × 50 no Tipo). P16
  25 × 25 nasce na V5 da Transição (pilar de transição) em (7,5; 5,0) e vai até a Cobertura.
- Vigas: contínuas na malha; Transição 20 × 60; demais 15 × 50; V9 15 × 40 em x = 7,5 (apoiada no P16 a partir do
  Piso 2); no Tipo, V10 15 × 40 em x = 12,5 apoiada na V5 e na V2 (viga apoiada em viga nas duas pontas). Alvenaria de
  0,50 tf/m nas vigas de borda do Piso 2 e do Tipo.
- Lajes: maciças de 15 cm na Transição, 12 cm no Piso 2 e no Tipo e 10 cm na Cobertura; no Piso 2, dois painéis em
  treliçada (vigotas em x e em y, TR12 com blocos de EPS de 1,20 m, capa de 4 cm, a mesma da rodada S.5d da ponte) e
  um em nervurada bidirecional (fôrma Atex 610 N125 H 25 do catálogo de fábrica do TQS, capa de 5 cm). Cargas 0,10 tf/m² de revestimento e 0,15 tf/m² de
  uso (residencial, NBR 6120 tabela 10, dormitórios e salas) nas plantas; 0,20 / 0,30 tf/m² na Transição (garagem);
  0,10 / 0,10 tf/m² na Cobertura.
- Escada E1 entre a Transição e o Piso 2 (painel x 15–20, y 5–10), apoiada na V8 (Transição) e na V4 (Piso 2).
- Fundações: blocos de 4 estacas ø30 sob os pilares internos (P7, P8, P9), bloco de 6 estacas sob o pilar-parede P6,
  sapatas isoladas sob os demais.
- Vento NBR 6123: V0 30 m/s (Cuiabá, isopleta), S1 = S3 = 1, categoria IV, classe B (maior dimensão entre 20 e 50 m),
  4 ângulos, Ca 1,30 em y e 1,00 em x (VALORES DE ENTRADA iguais nos dois programas; não tirados dos gráficos),
  sem excentricidade nesta 1ª passada.

Valores redondos em tf para o LDF do TQS (duas casas) não esconder diferença. Nada aqui é projeto: são dados de
entrada de validação.

Uso: python -m tools.obra_padrao_tqs [destino.estr]
"""
from __future__ import annotations

import dataclasses
import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import (
    CargaAplicada, Laje, NervuraLaje, Pilar, Viga, definir_abas, definir_forma, sincronizar_lances,
)
from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from estructo.modelo.formas_nervura import FormaNervura
from estructo.modelo.vento import CasoVento
from tools.edificio_teste_tqs import (
    CAPA_TRELICADA, FORMA_TRELICADA, _blocos_como_ponte, _retangulo,
)

# Nervurada: fôrma do catálogo de fábrica do TQS V26 (FABNER.DAT da pasta suporte, linha «Atex 610 N125 Capa 5.0
# H 25.0»: capa 5, HN 25, DN 44,90, LN 12,50, LS 19,60 cm nas duas direções). Intereixo = DN + (LN + LS)/2 = 60,95 cm;
# vazio embaixo = intereixo − LN, em cima = intereixo − LS (`estructo.tqs.ida._nervura`).
FORMA_ATEX = FormaNervura("Atex 610 N125 Capa 5.0 H 25.0", "Atex", "bidirecional", 0.25,
                          0.6095, 0.4845, 0.4135, 0.6095, 0.4845, 0.4135)
CAPA_ATEX = 0.05

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-TQS" + arquivo.EXTENSAO)
NOME = "Obra Padrao"                          # no TQS: EST-OBRA-PADRAO
XS = (0.0, 5.0, 10.0, 15.0, 20.0)             # m
YS = (0.0, 5.0, 10.0)
TF = 9.80665                                  # kN por tf
CA_Y, CA_X = 1.30, 1.00
ALVENARIA = 0.50                              # tf/m nas vigas de borda
CARGAS = {"Transição": (0.20, 0.30), "Piso 2": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}
ESPESSURA = {"Transição": 0.15, "Piso 2": 0.12, "Tipo": 0.12, "Cobertura": 0.10}
TRELICADAS = {(0.0, 0.0): 0.0, (0.0, 5.0): 90.0}     # canto inferior do painel → direção das vigotas (Piso 2)
NERVURADA = (15.0, 0.0)                               # painel x 15–20, y 0–5 do Piso 2
X_V9, X_V10 = 7.5, 12.5


def _pilares(e: Edificio, fund: Pavimento, trans: Pavimento, cob: Pavimento, altos: set[str]) -> None:
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            for lc in p.lances:
                alto = lc.pavimento_id in altos
                if interno:
                    lc.b, lc.h = 0.30, (0.50 if alto else 0.60)
                elif canto:
                    lc.b, lc.h = 0.30, 0.30
                elif y in (YS[0], YS[-1]):                  # borda ao longo de x: lado maior na direção da viga
                    lc.b, lc.h = (0.40 if alto else 0.50), 0.25
                else:
                    lc.b, lc.h = 0.25, (0.40 if alto else 0.50)
            if p.nome == "P6":                              # pilar-parede 20 (x) × 200 (y)
                for lc in p.lances:
                    lc.b, lc.h = 0.20, 2.00
            elif p.nome == "P1":                            # L 40 × 40, abas de 15 (encaixe do edificio_teste_tqs)
                p.x, p.y = 0.125, 0.125
                for lc in p.lances:
                    lc.b, lc.h = 0.40, 0.40
                definir_forma(p, "Em L")
                for lc in p.lances:
                    definir_abas(p, lc, [(0.40, 0.15), (0.40, 0.15)])
            elif p.nome == "P5":                            # U 60 × 40, abas de 15, girado 180°
                p.angulo, p.y = math.pi, -0.125
                for lc in p.lances:
                    lc.b, lc.h = 0.60, 0.40
                definir_forma(p, "Em U")
                for lc in p.lances:
                    definir_abas(p, lc, [(0.60, 0.15), (0.40, 0.15), (0.40, 0.15)])
            e.pilares.append(p)
    # pilar de transição: nasce na V5 da Transição
    p16 = Pilar("P16", x=X_V9, y=YS[1], nasce_pavimento_id=trans.id, morre_pavimento_id=cob.id)
    p16.nasce_em = "Viga"
    sincronizar_lances(e, p16)
    for lc in p16.lances:
        lc.b, lc.h = 0.25, 0.25
    e.pilares.append(p16)


def _vigas(pav: Pavimento, b: float, h: float, v9: bool, v10: bool, alvenaria: bool) -> None:
    def viga(nome, a, z, bb=b, hh=h):
        v = Viga(nome, b=bb, h=hh, pontos=[a, z])
        pav.vigas.append(v)
        return v
    borda = [viga("V1", (XS[0], YS[0]), (XS[-1], YS[0])), viga("V2", (XS[0], YS[-1]), (XS[-1], YS[-1])),
             viga("V3", (XS[0], YS[0]), (XS[0], YS[-1])), viga("V4", (XS[-1], YS[0]), (XS[-1], YS[-1]))]
    v5 = viga("V5", (XS[0], YS[1]), (XS[-1], YS[1]))
    for k, x in enumerate(XS[1:-1], start=6):
        viga(f"V{k}", (x, YS[0]), (x, YS[-1]))
    if v9:
        viga("V9", (X_V9, YS[0]), (X_V9, YS[-1]), 0.15, 0.40)
    if v10:
        v = viga("V10", (X_V10, YS[1]), (X_V10, YS[-1]), 0.15, 0.40)
        v2 = next(w for w in pav.vigas if w.nome == "V2")
        v.apoios = [v5.id, v2.id]
    if alvenaria:
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _paineis(divisoes_x: list[float]) -> list[tuple[float, float, float, float]]:
    return [(x0, y0, x1, y1) for x0, x1 in zip(divisoes_x, divisoes_x[1:]) for y0, y1 in zip(YS, YS[1:])]


def _lajes(e: Edificio, pav: Pavimento, chave: str, divisoes_x: list[float], piso2: bool = False) -> None:
    g, q = CARGAS[chave]
    vigas = [faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas]
    pilares = [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id]
    for k, (x0, y0, x1, y1) in enumerate(_paineis(divisoes_x), start=1):
        contorno = _retangulo(x0, y0, x1, y1)
        laje = Laje(f"L{k}", contorno=contorno, espessura=ESPESSURA[chave])
        if piso2 and (x0, y0) in TRELICADAS:
            forma = FormaNervura_trelicada()
            ang = TRELICADAS[(x0, y0)]
            vazios = _blocos_como_ponte(contorno, forma, ang, vigas, pilares)
            laje.tipo, laje.espessura = "Treliçada", CAPA_TRELICADA + FORMA_TRELICADA.altura
            laje.nervura = NervuraLaje(forma, CAPA_TRELICADA, ang, 0.0, vazios)
        elif piso2 and (x0, y0) == NERVURADA:
            vazios = distribuir(contorno, FORMA_ATEX, 0.0, CriteriosDistribuicao(afastamento_borda=0.05),
                                vigas=vigas, pilares=pilares)
            laje.tipo, laje.espessura = "Nervurada", CAPA_ATEX + FORMA_ATEX.altura
            laje.nervura = NervuraLaje(FORMA_ATEX, CAPA_ATEX, 0.0, 0.0, vazios)
        laje.cargas.append(CargaAplicada("Permanente", g * TF))
        laje.cargas.append(CargaAplicada("Variável", q * TF))
        pav.lajes.append(laje)


def FormaNervura_trelicada():
    return dataclasses.replace(FORMA_TRELICADA, comprimento=1.20)    # EPS de 120 cm, como o bloco do TQS (S.5d3)


def _escada(e: Edificio, trans: Pavimento, piso2: Pavimento) -> None:
    from estructo.modelo import escadas as esc
    from estructo.modelo.elementos import ApoioEscada, Escada
    pe, topo = (XS[3], 7.5), (XS[4], 7.5)
    v_pe = next(v for v in trans.vigas if v.nome == "V8")       # x = 15
    v_topo = next(v for v in piso2.vigas if v.nome == "V4")     # x = 20
    escada = Escada("E1", **esc.parametros_por_dois_pontos(e, piso2.id, pe, topo))
    escada.largura = 1.20
    escada.espessura = 0.15
    escada.cargas = [CargaAplicada("Permanente", 0.10 * TF), CargaAplicada("Variável", 0.25 * TF)]
    escada.apoios = [ApoioEscada(v_pe.id, "Viga", "Início", "Articulada"),
                     ApoioEscada(v_topo.id, "Viga", "Fim", "Articulada")]
    piso2.escadas.append(escada)


def _fundacoes(e: Edificio, fund: Pavimento) -> None:
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import sapatas as sp
    from estructo.modelo.blocos import bloco_sob_pilares
    pil = {p.nome: p for p in e.pilares}
    k = 0
    for nome, n in (("P7", 4), ("P8", 4), ("P9", 4), ("P6", 6)):
        k += 1
        bloco = bloco_sob_pilares(e, fund.id, [pil[nome].id], ar.CATALOGO[n][0], 0.30, nome=f"B{k}")
        # m, dado de entrada (o TQS precisa dele)
        bloco.estacas = [dataclasses.replace(est, comprimento=12.0) for est in bloco.estacas]
        fund.blocos.append(bloco)
    k = 0
    for p in e.pilares:
        if p.nome in ("P6", "P7", "P8", "P9", "P16"):
            continue
        k += 1
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))


def obra_padrao() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    trans = Pavimento("Transição", 3.0, 3.0, "Tipo")
    piso2 = Pavimento("Piso 2", 6.0, 3.0, "Tipo")
    tipo = Pavimento("Tipo", 9.0, 3.0, "Tipo", repeticoes=5)
    cob = Pavimento("Cobertura", 24.0, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, trans, piso2, tipo, cob])
    _pilares(e, fund, trans, cob, {tipo.id, cob.id})

    _vigas(trans, 0.20, 0.60, v9=False, v10=False, alvenaria=False)
    _lajes(e, trans, "Transição", list(XS))
    _vigas(piso2, 0.15, 0.50, v9=True, v10=False, alvenaria=True)
    _lajes(e, piso2, "Piso 2", [0.0, 5.0, X_V9, 10.0, 15.0, 20.0], piso2=True)
    _vigas(tipo, 0.15, 0.50, v9=True, v10=True, alvenaria=True)
    _lajes(e, tipo, "Tipo", [0.0, 5.0, X_V9, 10.0, 15.0, 20.0])
    # o painel x 10–15, y 5–10 do Tipo é cortado pela V10: duas lajes no lugar de uma
    lj = next(lj for lj in tipo.lajes if lj.contorno == _retangulo(10.0, 5.0, 15.0, 10.0))
    tipo.lajes.remove(lj)
    for x0, x1 in ((10.0, X_V10), (X_V10, 15.0)):
        nova = Laje("", contorno=_retangulo(x0, 5.0, x1, 10.0), espessura=lj.espessura, cargas=list(lj.cargas))
        tipo.lajes.append(nova)
    for k, laje in enumerate(tipo.lajes, start=1):
        laje.nome = f"L{k}"
    _vigas(cob, 0.15, 0.50, v9=True, v10=False, alvenaria=False)
    _lajes(e, cob, "Cobertura", [0.0, 5.0, X_V9, 10.0, 15.0, 20.0])

    _escada(e, trans, piso2)
    _fundacoes(e, fund)

    e.vento.v0, e.vento.origem_v0 = 30.0, "obra-padrão (isopleta de Cuiabá)"
    e.vento.s1, e.vento.s3, e.vento.categoria, e.vento.classe = 1.0, 1.0, "IV", "B"
    e.vento.excentricidade = 0.0
    e.vento.casos = [CasoVento(math.radians(a), ca=CA_Y if a in (90.0, 270.0) else CA_X)
                     for a in (90.0, 270.0, 0.0, 180.0)]
    return e


def projeto_padrao() -> Projeto:
    e = obra_padrao()
    proj = Projeto(obra=Obra("Obra-padrão de validação TQS"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    destino = Path(args[0]) if args else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto_padrao(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
