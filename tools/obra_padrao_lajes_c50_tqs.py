"""VI.11l: modelo-padrão de LAJES ESPECIAIS EM C50 da validação Estructo × TQS (pedido do Eng. Rodrigo de 26/12/2026, mais
edifícios padrão). As nervuradas, as treliçadas e a lisa com capitel das obras-padrão anteriores vão até C35, com vãos iguais de
5 m e carga residencial, em que a armadura mínima governa boa parte das faixas. Aqui, no MODELO VI e com tudo em C50:

- Malha 3 × 2 vãos desiguais (x 0, 8, 13, 21; y 0, 6, 13); Fundação (0,00), Piso 1 (3,50), Piso 2 (6,50), Tipo com 2 repetições e
  Cobertura (15,50).
- Piso 1: NERVURADAS bidirecionais entre as vigas da malha, na fôrma Atex 610 N125 H 25 (capa 5).
- Piso 2: TRELIÇADAS (h 16) com as vigotas em x, em vãos de 4 e 5 m, entre as vigas da malha e as secundárias (x = 4 e x = 17).
- Tipo: MACIÇA LISA de 20 cm só com as vigas de borda e CAPITÉIS de 2,40 × 2,40 e 35 cm no P6 e no P7.
- Cobertura: NERVURADA LISA, a mesma fôrma, com as vigas de borda e capitéis maciços de 2,40 × 2,40 na altura da laje.
- Revestimento de 0,15 tf/m² e uso de 0,40 tf/m² nos pisos; 0,10 e 0,15 na Cobertura. Alvenaria de 0,50 tf/m nas vigas de borda.
- Pilares e fundações também em C50; sapatas isoladas e o vento da obra-padrão.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_lajes_c50_tqs [destino.estr]
"""
from __future__ import annotations

import sys
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo import sapatas as sp
from estructo.modelo.elementos import (
    CargaAplicada,
    NervuraLaje,
    Pilar,
    Viga,
    sincronizar_lances,
)
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from tools.edificio_teste_tqs import _retangulo
from tools.obra_padrao_comum import TF, laje_painel, vento_padrao
from tools.obra_padrao_tqs import (
    CAPA_ATEX,
    CAPA_TRELICADA,
    FORMA_ATEX,
    FORMA_TRELICADA,
    FormaNervura_trelicada,
    _blocos_como_ponte,
)

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-lajes-C50-TQS" + arquivo.EXTENSAO)
NOME = "OP Lajes C50"                         # no TQS: EST-OP-LAJES-C50
XS = (0.0, 8.0, 13.0, 21.0)                   # m
YS = (0.0, 6.0, 13.0)
XS_SECUNDARIAS = (4.0, 17.0)
PE_TERREO, PE_DIREITO, TIPOS = 3.50, 3.0, 2
FCK = 50.0
B, H, SECAO_SECUNDARIA = 0.20, 0.60, (0.15, 0.50)
H_LISA, H_CAPITEL, CAPITEL = 0.20, 0.35, 2.40
COM_CAPITEL = ("P6", "P7")
CARGAS = {"Piso 1": (0.15, 0.40), "Piso 2": (0.15, 0.40), "Tipo": (0.15, 0.40), "Cobertura": (0.10, 0.15)}       # tf/m²
ALVENARIA = 0.50                              # tf/m nas vigas de borda, menos na Cobertura
ABA, H_SAPATA = 0.90, 0.70


def _pilares(e: Edificio, fund, cob) -> None:
    for y in YS:
        for x in XS:
            p = Pilar(f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            interno_x, interno_y = x in XS[1:-1], y == YS[1]
            for lc in p.lances:
                if interno_x and interno_y:
                    lc.b, lc.h = 0.40, 0.40
                elif interno_x:
                    lc.b, lc.h = 0.50, 0.25
                elif interno_y:
                    lc.b, lc.h = 0.25, 0.50
                else:
                    lc.b, lc.h = 0.30, 0.30
            e.pilares.append(p)


def _vigas(pav, internas: bool, secundarias: bool, alvenaria: bool) -> None:
    def viga(nome, a, z, b=B, h=H):
        v = Viga(nome, b=b, h=h, pontos=[a, z])
        pav.vigas.append(v)
        return v
    borda = [viga("V1", (XS[0], YS[0]), (XS[-1], YS[0])), viga("V2", (XS[0], YS[-1]), (XS[-1], YS[-1])),
             viga("V3", (XS[0], YS[0]), (XS[0], YS[-1])), viga("V4", (XS[-1], YS[0]), (XS[-1], YS[-1]))]
    if internas:
        v5 = viga("V5", (XS[0], YS[1]), (XS[-1], YS[1]))
        for k, x in enumerate(XS[1:-1], start=6):
            viga(f"V{k}", (x, YS[0]), (x, YS[-1]))
        if secundarias:
            for k, x in enumerate(XS_SECUNDARIAS, start=8):
                viga(f"V{k}", (x, YS[0]), (x, YS[-1]), *SECAO_SECUNDARIA).apoios = [borda[0].id, v5.id, borda[1].id]
    if alvenaria:
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _obstaculos(e: Edificio, pav):
    return ([faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas],
            [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id])


def _capiteis(e: Edificio) -> list:
    m, pil = CAPITEL / 2, {p.nome: p for p in e.pilares}
    return [_retangulo(pil[n].x - m, pil[n].y - m, pil[n].x + m, pil[n].y + m) for n in COM_CAPITEL]


def _nervurar(laje, vigas, pilares, capiteis=()) -> None:
    # 10 cm até a viga e 5 até o pilar: encostada, a extração de fôrmas do TQS (FXEXTME) para
    vazios = distribuir(laje.contorno, FORMA_ATEX, 0.0, CriteriosDistribuicao(afastamento_borda=0.10, afastamento_pilar=0.05),
                        vigas=vigas, pilares=pilares + list(capiteis))
    laje.tipo, laje.espessura = "Nervurada", CAPA_ATEX + FORMA_ATEX.altura
    laje.nervura = NervuraLaje(replace(FORMA_ATEX), CAPA_ATEX, 0.0, 0.0, vazios, list(capiteis))


def _lajes(e: Edificio, pav) -> None:
    g, q = CARGAS[pav.nome]
    vigas, pilares = _obstaculos(e, pav)
    if pav.nome in ("Tipo", "Cobertura"):
        laje = laje_painel("L1", XS[0], YS[0], XS[-1], YS[-1], H_LISA, g, q)
        if pav.nome == "Tipo":
            laje.capiteis_macica, laje.espessura_capitel = _capiteis(e), H_CAPITEL
        else:
            _nervurar(laje, vigas, pilares, _capiteis(e))
        pav.lajes.append(laje)
        return
    xs = XS if pav.nome == "Piso 1" else sorted({*XS, *XS_SECUNDARIAS})
    for y0, y1 in pairwise(YS):
        for x0, x1 in pairwise(xs):
            laje = laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_LISA, g, q)
            if pav.nome == "Piso 1":
                _nervurar(laje, vigas, pilares)
            else:
                forma = FormaNervura_trelicada()
                laje.tipo, laje.espessura = "Treliçada", CAPA_TRELICADA + FORMA_TRELICADA.altura
                laje.nervura = NervuraLaje(forma, CAPA_TRELICADA, 0.0, 0.0,
                                           _blocos_como_ponte(laje.contorno, forma, 0.0, vigas, pilares))
            pav.lajes.append(laje)


def obra_lajes_c50() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", PE_TERREO, PE_TERREO, "Tipo")
    piso2 = Pavimento("Piso 2", PE_TERREO + PE_DIREITO, PE_DIREITO, "Tipo")
    tipo = Pavimento("Tipo", piso2.cota + PE_DIREITO, PE_DIREITO, "Tipo", repeticoes=TIPOS)
    cob = Pavimento("Cobertura", tipo.cota + TIPOS * PE_DIREITO, PE_DIREITO, "Cobertura")
    e = Edificio(NOME, "Escritórios", pavimentos=[fund, piso1, piso2, tipo, cob])
    e.modelo_estrutural = "VI"
    e.fck = e.fck_pilares = e.fck_fundacoes = FCK
    _pilares(e, fund, cob)
    for pav in (piso1, piso2, tipo, cob):
        _vigas(pav, internas=pav in (piso1, piso2), secundarias=pav is piso2, alvenaria=pav is not cob)
        _lajes(e, pav)
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=ABA, altura=H_SAPATA, nome=f"S{k}"))
    vento_padrao(e)
    return e


def projeto_lajes_c50() -> Projeto:
    e = obra_lajes_c50()
    proj = Projeto(obra=Obra("Obra-padrão de lajes especiais em C50 (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_lajes_c50(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
