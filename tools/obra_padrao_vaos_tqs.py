"""VI.11i: modelo-padrão de VÃOS GRANDES E USO COMERCIAL da validação Estructo × TQS (pedido do Eng. Rodrigo de 26/12/2026, mais
edifícios padrão). As obras-padrão de concreto armado anteriores têm vãos de 5 e 6 m e uso residencial; esta reúne, no MODELO VI:

- Malha 2 × 2 vãos de 10 × 7 m (x 0–20, y 0–14); Fundação (0,00), Piso 1 (4,00), Tipo com 2 repetições e Cobertura (13,00);
  pé-direito de 4,00 m no térreo e 3,00 m nos outros; C35 em tudo.
- VIGAS DE 10 m com altura limitada (V5 30 × 80 no Piso 1 e 30 × 70 no Tipo): ARMADURA DUPLA nos apoios e ARMADURA DE PELE (h > 60).
- Piso 1: lajes maciças de 14 cm com vigas secundárias (V8 e V9) no meio dos vãos, apoiadas nas vigas de 10 m.
- Tipo: NERVURADAS de 10 × 7 m na fôrma Atex 610 N125 H 25 (capa 5), com as nervuras no pórtico.
- Cobertura: TRELIÇADAS com vigotas em x, de 5 m, entre as vigas principais e as secundárias.
- USO COMERCIAL: 0,50 tf/m² no caso próprio «Uso comercial», com ψ0 = 0,7, ψ1 = 0,6 e ψ2 = 0,4 (NBR 8681).
- Blocos de estacas pela carga e o vento da obra-padrão.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_vaos_tqs [destino.estr]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo import CasoCarga, Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, NervuraLaje, Pilar, Viga, sincronizar_lances
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from tools.obra_padrao_comum import TF, blocos_pela_carga, laje_painel, vento_padrao
from tools.obra_padrao_tqs import (
    CAPA_ATEX, CAPA_TRELICADA, FORMA_ATEX, FORMA_TRELICADA, FormaNervura_trelicada, _blocos_como_ponte,
)

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-vaos-TQS" + arquivo.EXTENSAO)
NOME = "OP Vaos"                              # no TQS: EST-OP-VAOS
XS = (0.0, 10.0, 20.0)                        # m
YS = (0.0, 7.0, 14.0)
XS_SECUNDARIAS = (5.0, 15.0)
PE_TERREO, PE_DIREITO, TIPOS = 4.0, 3.0, 2
FCK = 35.0
H_PRINCIPAL = {"Piso 1": 0.80, "Tipo": 0.70, "Cobertura": 0.60}
B_INTERNA, B_BORDA = 0.30, 0.20
H_TRANSVERSAL, SECAO_SECUNDARIA, H_MACICA = 0.60, (0.15, 0.50), 0.14
CARGAS = {"Piso 1": (0.15, 0.50), "Tipo": (0.15, 0.50), "Cobertura": (0.10, 0.10)}       # tf/m²
ALVENARIA = 0.50                              # tf/m nas vigas de borda do Piso 1 e do Tipo
PSI_COMERCIAL = (0.7, 0.6, 0.4)               # NBR 8681, 5.1.5: elevada concentração de pessoas


def _pilares(e: Edificio, fund, cob) -> dict[str, float]:
    areas: dict[str, float] = {}
    for y in YS:
        for x in XS:
            p = Pilar(f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            sincronizar_lances(e, p)
            meio_x, meio_y = x == XS[1], y == YS[1]
            for lc in p.lances:
                lc.b, lc.h = (0.50, 0.50) if meio_x and meio_y else ((0.60, 0.30) if meio_x else (0.30, 0.60))
            e.pilares.append(p)
            areas[p.nome] = (10.0 if meio_x else 5.0) * (7.0 if meio_y else 3.5)
    return areas


def _vigas(pav, chave: str) -> None:
    h = H_PRINCIPAL[chave]

    def viga(nome, a, z, b, h):
        v = Viga(nome, b=b, h=h, pontos=[a, z])
        pav.vigas.append(v)
        return v
    borda = [viga("V1", (XS[0], YS[0]), (XS[-1], YS[0]), B_BORDA, h), viga("V2", (XS[0], YS[-1]), (XS[-1], YS[-1]), B_BORDA, h),
             viga("V3", (XS[0], YS[0]), (XS[0], YS[-1]), B_BORDA, H_TRANSVERSAL),
             viga("V4", (XS[-1], YS[0]), (XS[-1], YS[-1]), B_BORDA, H_TRANSVERSAL)]
    v5 = viga("V5", (XS[0], YS[1]), (XS[-1], YS[1]), B_INTERNA, h)
    viga("V6", (XS[1], YS[0]), (XS[1], YS[-1]), B_BORDA, H_TRANSVERSAL)
    if chave != "Tipo":
        for k, x in enumerate(XS_SECUNDARIAS, start=8):
            viga(f"V{k}", (x, YS[0]), (x, YS[-1]), *SECAO_SECUNDARIA).apoios = [borda[0].id, v5.id, borda[1].id]
    if chave != "Cobertura":
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _lajes(e: Edificio, pav, chave: str, uso: CasoCarga) -> None:
    g, q = CARGAS[chave]
    vigas = [faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas]
    pilares = [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id]
    xs = XS if chave == "Tipo" else sorted({*XS, *XS_SECUNDARIAS})
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            laje = laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_MACICA, g, q)
            if chave == "Tipo":
                # 10 cm até a viga: com a faixa de 8,7 cm que os 5 cm deixavam, a extração de formas do TQS (FXEXTME) para
                vazios = distribuir(laje.contorno, FORMA_ATEX, 0.0, CriteriosDistribuicao(afastamento_borda=0.10),
                                    vigas=vigas, pilares=pilares)
                laje.tipo, laje.espessura = "Nervurada", CAPA_ATEX + FORMA_ATEX.altura
                laje.nervura = NervuraLaje(FORMA_ATEX, CAPA_ATEX, 0.0, 0.0, vazios)
            elif chave == "Cobertura":
                forma = FormaNervura_trelicada()
                laje.tipo, laje.espessura = "Treliçada", CAPA_TRELICADA + FORMA_TRELICADA.altura
                laje.nervura = NervuraLaje(forma, CAPA_TRELICADA, 0.0, 0.0,
                                           _blocos_como_ponte(laje.contorno, forma, 0.0, vigas, pilares))
            if chave != "Cobertura":
                laje.cargas[1].caso = uso.id
            pav.lajes.append(laje)


def obra_vaos() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", PE_TERREO, PE_TERREO, "Tipo")
    tipo = Pavimento("Tipo", PE_TERREO + PE_DIREITO, PE_DIREITO, "Tipo", repeticoes=TIPOS)
    cob = Pavimento("Cobertura", PE_TERREO + PE_DIREITO * (TIPOS + 1), PE_DIREITO, "Cobertura")
    e = Edificio(NOME, "Escritórios", pavimentos=[fund, piso1, tipo, cob])
    e.modelo_estrutural = "VI"
    e.fck = e.fck_pilares = FCK
    uso = CasoCarga("Uso comercial", "Variável", psi=PSI_COMERCIAL)
    e.casos_carga.append(uso)
    areas = _pilares(e, fund, cob)
    for pav, chave in ((piso1, "Piso 1"), (tipo, "Tipo"), (cob, "Cobertura")):
        _vigas(pav, chave)
        _lajes(e, pav, chave, uso)
    blocos_pela_carga(e, fund, areas)
    vento_padrao(e)
    return e


def projeto_vaos() -> Projeto:
    e = obra_vaos()
    proj = Projeto(obra=Obra("Obra-padrão de vãos grandes e uso comercial (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_vaos(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
