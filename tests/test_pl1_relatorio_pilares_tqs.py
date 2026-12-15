"""PL.1 (15/12/2026): relatório de pilares no layout do relatório do TQS, na pasta Pilares do pavimento.

Pedido do Eng. Rodrigo (15/12/2026 11h50 UTC): «relatórios idênticos ao TQS para pilares, além dos que já definimos;
mantenha o mesmo layout dos relatórios do TQS e disponibilize na pasta do pavimento».

Oráculos à mão, no caso da fatia de pilares (`test_fatia_pilar.caso`: P1 e P2 50 × 20 cm, ℓ = 3,00 m, C30,
Nd,base = 1,4·30·5/2 + 1,4·25·0,50·0,20·3,00 = 115,5 kN), nas unidades do TQS (1 tf = 9,80665 kN):
- σ = Nd/Ac = 115,5/0,10 = 1155 kPa = 1155/98,0665 = 11,78 kgf/cm² → «11.8»;
- ν = Nd/(Ac·fcd) = 115,5/(0,10·30 000/1,4) = 0,0539 → «0.05»;
- λ = ℓe·√12/h: 3,00·√12/0,20 = 51,96 → «52» e 3,00·√12/0,50 = 20,78 → «21»; 35 < 52 ≤ 90 → ícone com 2 barras;
- ρTras = 2·ρ (todas as barras emendadas no mesmo ponto, como a coluna do TQS); NSd em tf = N(kN)/9,80665.
"""
from __future__ import annotations

import math

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_pilares_tqs as rpt
from estructo import relatorios_resultados as rr

from test_fatia_pilar import caso

pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

ND = 1.4 * 30.0 * 5.0 / 2 + 1.4 * 25.0 * 0.50 * 0.20 * 3.0


@pytest.fixture(scope="module")
def ctx():
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    r = eg.ResultadoGlobal((eg.PORTICO, eg.PILARES))
    r.pilares = pp.processar(proj, ed)
    return rr.Contexto(ed, r, projeto=proj)


def test_lista_de_pilares_como_o_tqs(ctx):
    html = rr.pagina("tqs/pilares", ctx)
    for titulo in ("Pilar", "Lances", "Seção", "Parede", "σ", "kgf/cm²", "ν", "λ", "ρ"):
        assert titulo in html
    p1 = ctx.resultado.pilares.ordenados()[0]
    assert f'href="estructo:tqs/pilar/{p1.pilar_id}"' in html
    sigma = ND / 0.10 / 98.0665
    assert f"{sigma:.1f} a {sigma:.1f}" == "11.8 a 11.8" and "11.8 a 11.8" in html
    assert "0.05 a 0.05" in html
    assert "21 a 21" not in html and "52 a 52" in html          # λ da lista: o maior de cada lance
    assert "lambdatqs:2" in html and "rhotqs:" in html
    assert "50X20" in html and "#4472C4" in html                 # cabeçalho azul do TQS
    assert "Tensão de Cálculo" in html and "Taxa geométrica de armadura" in html


def test_pagina_do_pilar_como_o_tqs(ctx):
    p1 = ctx.resultado.pilares.ordenados()[0]
    (la,) = ctx.lances(p1.pilar_id)
    html = rr.pagina(f"tqs/pilar/{p1.pilar_id}", ctx)
    for titulo in ("Armadura longitudinal", "Formato", "ρ<sub>Tras</sub>", "Esbeltez", "f<sub>ck</sub>", "2ª Ordem",
                   "Cisalhamento", "Armadura transversal", "V<sub>Sd</sub>/V<sub>c</sub>"):
        assert titulo in html
    rho = la.n_barras * math.pi * (la.bitola / 1000) ** 2 / 4 / 0.10 * 100
    assert f"{rho:.2f}" in html and f"{2 * rho:.2f}" in html
    assert "1000.00" in html                                     # Ac = 50 × 20 = 1000 cm²
    assert "52 <img" in html and "21 <img" in html
    assert ">30<" in html                                        # fck C30
    assert "PP c/ 1/r aprox." in html                            # curvatura aproximada (critério do caso)
    assert f'href="estructo:tqs/lance/{p1.pilar_id}/1"' in html


def test_analise_local_em_tf(ctx):
    p1 = ctx.resultado.pilares.ordenados()[0]
    (la,) = ctx.lances(p1.pilar_id)
    html = rr.pagina(f"tqs/lance/{p1.pilar_id}/1", ctx)
    assert "Análise Local" in html and "Topo" in html and "Meio" in html and "Base" in html
    assert "1: ELU1/PP+PERM+ACID" in html              # número e parcelas da combinação, como o TQS
    base = max((s for s in la.secoes if s[0] == "ELU1" and s[1] == "base"), key=lambda s: s[5])
    assert f"{base[2] / 9.80665:.2f}" in html                    # NSd em tf
    pior = max(s[5] for s in la.secoes if s[1] in ("topo", "base", "intermediaria", "max_1a_ordem"))
    assert f"<b>{pior:.2f}</b>" in html


def test_filtro_do_pavimento(ctx):
    # o lance pertence à planta do topo dele (D-590, como o TQS: o lance Fundação → Térreo é o «Térreo»)
    fund, ter = ctx.edificio.pavimentos
    com = rr.pagina(f"tqs/pilares/{ter.id}", ctx)
    sem = rr.pagina(f"tqs/pilares/{fund.id}", ctx)
    p1 = ctx.resultado.pilares.ordenados()[0]
    assert f"estructo:tqs/pilar/{p1.pilar_id}/{ter.id}" in com
    assert "Nenhum pilar" in sem
    trilha = rr.trilha(f"tqs/lance/{p1.pilar_id}/1/{ter.id}", ctx)
    assert [t for t, _ in trilha] == ["Relatórios", "Pilares", f"Pilar {p1.nome}", "Lance 1"]
    assert trilha[1][1] == f"tqs/pilares/{ter.id}" and trilha[-1][1] is None


def test_cores_da_taxa_e_nivel_da_esbeltez():
    # cores medidas na captura do TQS: 0,47 % vazio/verde, 1,34 % verde, 2,46 % mostarda, 3,88 % laranja, 6,01 % vermelho
    assert rpt.cor_da_taxa(0.0134 / 0.04) == "9DD500"
    assert rpt.cor_da_taxa(0.0246 / 0.04) == "CEA700"
    assert rpt.cor_da_taxa(0.0388 / 0.04) == "FC3000"
    assert rpt.cor_da_taxa(0.0601 / 0.04) == "FF0000"
    assert [rpt.nivel_lambda(x) for x in (21, 35, 52, 90, 120)] == [1, 1, 2, 2, 3]
    assert [rpt.caso_curto(c) for c in ("PP", "Permanente", "Variável", "Vento 2", "Empuxo")] == \
        ["PP", "PERM", "ACID", "VENT2", "EMPUXO"]


def test_pasta_pilares_do_pavimento():
    from estructo_ui import navegador as nav
    dado = ("grupo", "E", "PAV", "pilares_pavimento")
    rotulos = {"E": "Torre", "PAV": "Tipo"}
    assert ("pilares_pavimento", "Pilares", "pilar") in nav.PASTAS_DO_PAVIMENTO
    secoes = nav.produtos_da_pasta(dado, rotulos, processado=True)
    rel = next(s for s in secoes if s.titulo == "Relatórios")
    (prod,) = rel.produtos
    assert prod.titulo == "Relatório de pilares" and prod.alvo.pagina == "tqs/pilares/PAV"
    assert prod.alvo.editor == nav.RELATORIOS and prod.estado == "em_dia"
    assert nav.alvo_do_item(dado, rotulos).pagina == "tqs/pilares/PAV"
    assert nav.etapa_da_pasta(dado) == (5, "Pilares")


# --------------------------------------------------------------------------------------------- PL.2: SELEC
def test_selec_no_layout_do_tqs(ctx):
    """Colunas e larguras da SELEC do TQS (listagem de referência privada); oráculos do caso: Ac = 1000 cm²,
    T = 11,8 kgf/cm², maior λ = 52, Ni = 0,0539."""
    import datetime as dt
    texto = rpt.listagem_selec(ctx, agora=dt.datetime(2026, 12, 15, 8, 26, 57))
    linhas = texto.split("\r\n")
    assert "SELEC - Seleção autom. de bitolas de pilares" in linhas[0] and "15/12/26" in linhas[3]
    assert "08:26:57" in linhas[4]
    cab = next(ln for ln in linhas if ln.startswith("Lance  Título"))
    assert cab.split() == ["Lance", "Título", "Seção", "Área", "NFer", "Bitola", "PDD", "As", "Taxa", "Estr", "C/",
                           "PP", "fck", "Cobr", "T", "Lbd", "Ni", "2OrdM"]
    p1 = ctx.resultado.pilares.ordenados()[0]
    assert any(ln.startswith("PILAR:" + p1.nome) and "Lances:  1 à   1" in ln for ln in linhas)
    (la,) = ctx.lances(p1.pilar_id)
    linha = next(ln for ln in linhas if ln.startswith("   1 "))
    v = linha.split()
    assert v[2:4] == ["50.x", "20."] and v[4] == "1000.0" and v[5] == str(la.n_barras)
    assert v[-5:] == ["11.8", "52.", f"{ND / (0.10 * 30000 / 1.4):.4f}", "ELOL", "CURV"]
    assert len(cab) <= rpt.LARGURA_LISTAGEM


def test_selec_na_pasta_e_gravada(ctx, tmp_path):
    from estructo_ui import navegador as nav
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    secoes = nav.produtos_da_pasta(("grupo", "E", "PAV", "pilares_pavimento"), {}, processado=True)
    (prod,) = next(s for s in secoes if s.titulo == "Listagens").produtos
    assert prod.alvo.pagina == "tqs/selec/PAV"
    _fund, ter = ctx.edificio.pavimentos
    j = JanelaRelatorioGlobal([], contexto=ctx, inicio=f"tqs/selec/{ter.id}")
    assert "acao:gravar_lst/SELEC.LST" in rr.pagina(f"tqs/selec/{ter.id}", ctx)
    caminho = j.gravar_listagem("SELEC.LST", str(tmp_path / "SELEC.LST"))
    gravado = open(caminho, encoding="latin-1").read()
    assert "PILAR:" in gravado and "Seleção autom." in gravado
    j.close()
