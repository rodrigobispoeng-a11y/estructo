"""VI.11g3: modelo-padrão de VIGAS E LAJES EM NÍVEIS DIFERENTES da validação Estructo × TQS (pedido do Eng. Rodrigo de
25/12/2026, continuar a validação das obras-padrão). Reúne o que nenhuma das quatorze anteriores tem, só com o que a ponte
leva ao TQS:

- Malha 3 × 2 vãos de 5 m (x 0–15, y 0–10); Fundação (0,00), Piso 1 (3,00), Tipo com 2 repetições (6,00 e 9,00) e
  Cobertura (12,00), pé-direito de 3,00 m. Vigas 15 × 50, lajes maciças de 12 cm, Modelo IV.
- Piso 1, REBAIXOS E BALANÇOS: os painéis x 0–5 e a V3 a 10 cm abaixo do piso (área molhada); V6 e V7 passam da V1 e
  seguem 1,60 m em balanço, com a V9 15 × 40 na ponta e a laje da varanda entre elas, 5 cm abaixo; laje em balanço
  livre de 1,20 m além da V4 (y 5–10), contínua com a L6.
- Tipo, VIGAS INVERTIDAS: V5 e V7 com a laje no fundo (topo 38 cm acima) e V6 com a laje no meio da altura (topo 20 cm
  acima). FUROS EM VIGA: retangular de 30 × 15 na V1 e circular ø15 na V2.
- Cobertura, TORÇÃO DE EQUILÍBRIO: marquise de 1,20 m no vão central da V1 com o painel de dentro aberto; a V1 tem 25 × 70
  nesse vão (MUDANÇA DE SEÇÃO no eixo) e a rigidez à torção sem a redução usual.
- Sapatas isoladas e o vento da obra-padrão.

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_niveis_tqs [destino.estr]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, FuroViga, Pilar, Viga, sincronizar_lances
from tools.obra_padrao_comum import TF, empilhar, laje_painel, vento_padrao

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-niveis-TQS" + arquivo.EXTENSAO)
NOME = "OP Niveis"                            # no TQS: EST-OP-NIVEIS
XS = (0.0, 5.0, 10.0, 15.0)                   # m
YS = (0.0, 5.0, 10.0)
B, H, H_LAJE = 0.15, 0.50, 0.12
ALVENARIA = 0.50                              # tf/m nas vigas de borda do Piso 1 e do Tipo
CARGAS = {"Piso 1": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}
REBAIXO, REBAIXO_VARANDA = 0.10, 0.05         # m
VARANDA, MARQUISE = 1.60, 1.20                # m, balanços
DFS_INVERTIDA = -(H - H_LAJE)                 # topo 38 cm acima: o fundo da viga é o fundo da laje
DFS_MEIA = -0.20
SECAO_TORCAO = (0.25, 0.70)
DIVISOR_TORCAO = 1.0                          # a torção equilibra a marquise: sem a redução da viga comum


def _pilares(e: Edificio, fund, cob) -> None:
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
                if interno:
                    lc.b, lc.h = 0.25, 0.50
                elif canto:
                    lc.b, lc.h = 0.30, 0.30
                elif y in (YS[0], YS[-1]):
                    lc.b, lc.h = 0.50, 0.25
                else:
                    lc.b, lc.h = 0.25, 0.50
            e.pilares.append(p)


def _vigas(pav, alvenaria: bool, y_ini: float = 0.0, v1_com_nos: bool = False) -> dict[str, Viga]:
    """As sete vigas da malha; `y_ini` < 0 leva a V6 e a V7 em balanço além da V1."""
    eixos = {"V1": [(x, YS[0]) for x in XS] if v1_com_nos else [(XS[0], YS[0]), (XS[-1], YS[0])],
             "V2": [(XS[0], YS[-1]), (XS[-1], YS[-1])], "V3": [(XS[0], YS[0]), (XS[0], YS[-1])],
             "V4": [(XS[-1], YS[0]), (XS[-1], YS[-1])], "V5": [(XS[0], YS[1]), (XS[-1], YS[1])],
             "V6": [(XS[1], y_ini), (XS[1], YS[-1])], "V7": [(XS[2], y_ini), (XS[2], YS[-1])]}
    vigas = {nome: Viga(nome, b=B, h=H, pontos=pts) for nome, pts in eixos.items()}
    if alvenaria:
        for nome in ("V1", "V2", "V3", "V4"):
            vigas[nome].cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))
    pav.vigas.extend(vigas.values())
    return vigas


def _lajes(pav, chave: str, menos=()) -> list:
    g, q = CARGAS[chave]
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            if (x0, y0) not in menos:
                pav.lajes.append(laje_painel(f"L{len(pav.lajes) + 1}", x0, y0, x1, y1, H_LAJE, g, q))
    return pav.lajes


def _piso_1(pav) -> None:
    vigas = _vigas(pav, alvenaria=True, y_ini=-VARANDA)
    vigas["V3"].dfs = REBAIXO
    pav.vigas.append(Viga("V9", b=B, h=0.40, pontos=[(XS[1], -VARANDA), (XS[2], -VARANDA)]))
    for laje in _lajes(pav, "Piso 1"):
        if laje.contorno[0][0] == XS[0]:
            laje.rebaixo = REBAIXO
    g, q = CARGAS["Piso 1"]
    varanda = laje_painel("L7", XS[1], -VARANDA, XS[2], YS[0], H_LAJE, g, q)
    varanda.rebaixo = REBAIXO_VARANDA
    pav.lajes += [varanda, laje_painel("L8", XS[-1], YS[1], XS[-1] + MARQUISE, YS[2], H_LAJE, g, q)]


def _tipo(pav) -> None:
    vigas = _vigas(pav, alvenaria=True)
    vigas["V5"].dfs = vigas["V7"].dfs = DFS_INVERTIDA
    vigas["V6"].dfs = DFS_MEIA
    _lajes(pav, "Tipo")
    pav.furos_viga += [FuroViga("F1", viga_id=vigas["V1"].id, posicao=1.50, largura=0.30, altura=0.15, distancia=0.20),
                       FuroViga("F2", viga_id=vigas["V2"].id, posicao=7.50, formato="Circular", largura=0.15, altura=0.15,
                                distancia=0.20)]


def _cobertura(pav) -> None:
    v1 = _vigas(pav, alvenaria=False, v1_com_nos=True)["V1"]
    v1.secoes_trecho = [{"trecho": 1, "b": SECAO_TORCAO[0], "h": SECAO_TORCAO[1]}]
    v1.divisor_torcao = DIVISOR_TORCAO
    g, q = CARGAS["Cobertura"]
    _lajes(pav, "Cobertura", menos={(XS[1], YS[0])})
    pav.lajes.append(laje_painel("L6", XS[1], -MARQUISE, XS[2], YS[0], H_LAJE, g, q))


def obra_niveis() -> Edificio:
    from estructo.modelo import sapatas as sp
    pavs = empilhar([("Fundação", 1, "Fundação"), ("Piso 1", 1, "Tipo"), ("Tipo", 2, "Tipo"),
                     ("Cobertura", 1, "Cobertura")])
    fund, piso1, tipo, cob = pavs
    e = Edificio(NOME, "Residencial", pavimentos=pavs)
    _pilares(e, fund, cob)
    _piso_1(piso1)
    _tipo(tipo)
    _cobertura(cob)
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))
    vento_padrao(e)
    return e


def projeto_niveis() -> Projeto:
    e = obra_niveis()
    proj = Projeto(obra=Obra("Obra-padrão de níveis diferentes (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_niveis(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
