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

pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238", "pilares_materiais_classe_antes_d2431",
                                     "pilares_le_piso_a_piso_antes_d2449",
                                     "pilares_n_topo_antes_d2433")                      # D-2433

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
    assert "a 0.054 <img" in html                                # ν = 0,0539 (3 casas e barra, como o TQS V26)
    assert "21 a 52" in html                                     # λ da lista: do menor ao maior das duas direções (V26)
    assert "lambdatqs:2" in html and "rhotqs:" in html
    assert "50X20" in html and rr.COR["cabecalho"] in html and "#4472C4" not in html   # quadros nas cores do Estructo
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
    assert [t for t, _ in trilha] == ["Relatórios", "Pilares", f"Pilar {p1.nome}", "Lance 1 (Flexão)"]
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
    prod = next(s for s in secoes if s.titulo == "Listagens").produtos[0]
    assert prod.alvo.pagina == "tqs/selec/PAV"
    _fund, ter = ctx.edificio.pavimentos
    j = JanelaRelatorioGlobal([], contexto=ctx, inicio=f"tqs/selec/{ter.id}")
    assert "acao:gravar_lst/SELEC.LST" in rr.pagina(f"tqs/selec/{ter.id}", ctx)
    caminho = j.gravar_listagem("SELEC.LST", str(tmp_path / "SELEC.LST"))
    gravado = open(caminho, encoding="latin-1").read()
    assert "PILAR:" in gravado and "Seleção autom." in gravado
    j.close()


# --------------------------------------------------------------------------------------------- PL.2b: CARPIL
def test_carpil_linhas_iguais_as_da_referencia():
    """Linhas montadas com os números de uma listagem CARPIL de referência (privada) saem iguais, caractere a
    caractere: larguras e formatos das colunas."""
    ln = rpt.LinhaCarpil("P1", 180, 8, 641, (0.27, 0.52, 3.26, 0.05), (-0.25, -0.46, 3.73, 0.04))
    assert rpt.linha_carpil(ln, True) == ("180ø  8  641  1    0.27    0.52    3.26        0.05   -0.25   -0.46    "
                                          "3.73        0.04")
    ln2 = rpt.LinhaCarpil("P1", 180, 7, 539, (0.23, 0.43, 7.16, 0.04), (-0.24, -0.44, 7.62, 0.04))
    assert rpt.linha_carpil(ln2, False) == ("      7  539  1    0.23    0.43    7.16        0.04   -0.24   -0.44    "
                                            "7.62        0.04")
    r = rpt.ReacaoCarpil("P10", 10, (0.54, 0.05, 92.30, -0.03, 0.58, 0.0))
    assert rpt.linha_reacao(r) == "P10                10     1    0.54    0.05   92.30   -0.03    0.58    0.00"


def test_carpil_eixos_locais():
    """Ângulo do eixo y local: 180° + rotação do pilar (referências: 180ø sem rotação, 225ø a 45°, 270ø a 90°).
    Projeção do momento: com α = 180°, y = −X e z = x × y = (0, 0, −1) × (−1, 0, 0) = +Y → Mom Y = −Mx, Mom Z = My;
    com α = 270°, y = −Y e z = (0, 0, −1) × (0, −1, 0) = −X → Mom Y = −My, Mom Z = −Mx."""
    from types import SimpleNamespace as NS
    assert [rpt.angulo_local(NS(angulo=math.radians(a))) for a in (0, 45, 90)] == [180, 225, 270]
    # meio grau para cima, como o TQS (OBRA-4, P969: «ANG 16.5» no LDF, 197ø no PORFOR.LST)
    assert rpt.angulo_local(NS(angulo=math.radians(16.5))) == 197
    assert rpt.momentos_locais(2.0, 3.0, 180) == pytest.approx((-2.0, 3.0))
    assert rpt.momentos_locais(2.0, 3.0, 270) == pytest.approx((-3.0, -2.0))


def _secao_do_portico(poligono, angulo_graus=0.0):
    """A seção poligonal como o gerador do pórtico a monta (eixos locais no ângulo do pilar, Iyz e eixo principal)."""
    from types import SimpleNamespace as NS
    from estructo.analitico import portico
    g = NS(secoes={}, p=lambda _k: 1e-5)
    ident = portico._Gerador.secao_poligonal(g, poligono, math.radians(angulo_graus))
    return g.secoes[ident]


# P1 (L de abas iguais 40 × 15, quina em (0, 0)) e P5 (U 60 × 40 aberto para baixo, paredes de 15) da obra-padrão, m
L_OBRA_PADRAO = [(-0.075, -0.075), (0.325, -0.075), (0.325, 0.075), (0.075, 0.075), (0.075, 0.325), (-0.075, 0.325)]
U_OBRA_PADRAO = [(0.30, 0.075), (-0.30, 0.075), (-0.30, -0.325), (-0.15, -0.325), (-0.15, -0.075), (0.15, -0.075),
                 (0.15, -0.325), (0.30, -0.325)]


def _girar(poligono, graus):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    return [(x * c - y * s, x * s + y * c) for x, y in poligono]


def test_carpil_l_e_u_pelo_eixo_principal_de_maior_inercia():
    """PL.5 (D-2380): no pilar poligonal o y local da CARPIL é o eixo principal de maior inércia, 180° + a direção dele
    em planta. Referência: «Ang.L» do PORFOR.LST e a CARPIL.LST da obra-padrão no TQS V25 (P1 225ø, P5 270ø; os
    retangulares 180ø). Oráculo à mão (cm, fórmulas de Green no contorno; I(φ) = Ixx·cos²φ + Iyy·sen²φ − 2·Ixy·senφ·cosφ):
    - L: A = 975, Ixx = Iyy = 123 089, Ixy = −57 692 → I(0°) = I(90°) = 123 089, I(45°) = 123 089 + 57 692 = 180 781 (a
      maior), I(135°) = 65 397 → 180 + 45 = 225ø;
    - U: A = 1650, Ixx = 219 574, Iyy = 663 750, Ixy = 0 → a maior em torno do eixo vertical (90°) → 270ø.
    Girar a seção soma o giro à direção (L a +90° → 315ø; U a +90° → 0ø, D-2380 em 22/12/2026: era 180ø por
    hipótese, sem referência; o U de eixo horizontal do TQS dá 0ø, ver o teste seguinte) e o ângulo do pilar (eixos locais) não muda
    o resultado: a direção é a da seção em planta."""
    from types import SimpleNamespace as NS
    sem = NS(angulo=0.0)
    assert rpt.angulo_local_secao(sem, _secao_do_portico(L_OBRA_PADRAO)) == 225
    assert rpt.angulo_local_secao(sem, _secao_do_portico(U_OBRA_PADRAO)) == 270
    assert rpt.angulo_local_secao(sem, _secao_do_portico(_girar(L_OBRA_PADRAO, 90))) == 315
    assert rpt.angulo_local_secao(sem, _secao_do_portico(_girar(U_OBRA_PADRAO, 90))) == 0
    for graus in (30.0, 90.0, 137.0):
        com = NS(angulo=math.radians(graus))
        assert rpt.angulo_local_secao(com, _secao_do_portico(L_OBRA_PADRAO, graus)) == 225
        assert rpt.angulo_local_secao(com, _secao_do_portico(U_OBRA_PADRAO, graus)) == 270
    # retangular e sem seção: a regra de antes (180° + rotação do pilar)
    assert rpt.angulo_local_secao(NS(angulo=math.radians(45)), NS(forma="Retangular")) == 225
    assert rpt.angulo_local_secao(NS(angulo=0.0), None) == 180


def test_carpil_poligonal_de_abas_desiguais_como_o_tqs():
    """D-2380: «Ang.L» do PORFOR.LST do TQS em pilares poligonais sem simetria e de eixo horizontal (cotas do LDF, cm).
    Oráculo: o valor da listagem do TQS. Conferência à mão do L 80 × 233 (abas de 23 e 19), por retângulos (alma 23 ×
    233, aba 57 × 19) com Steiner: tan 2θ = −2·Ixy/(Ixx − Iyy) → θ = ∓6,65°, 180 + 173,35 = 353ø e, no espelhado, 187ø."""
    from types import SimpleNamespace as NS
    casos = [
        ([(0, 0), (0, -233), (23, -233), (23, -19), (80, -19), (80, 0)], 353),
        ([(0, 0), (-80, 0), (-80, -19), (-23, -19), (-23, -233), (0, -233)], 187),
        ([(0, 0), (-30, 0), (-30, -14), (-14, -14), (-14, -40), (0, -40)], 204),
        ([(0, 0), (0, -100), (19, -100), (19, -19), (100, -19), (100, 0)], 315),
        # U aberto para a esquerda, eixo de maior inércia horizontal
        ([(0, 0), (0, -25), (195, -25), (195, -411), (0, -411), (0, -436), (220, -436), (220, 0)], 0),
    ]
    for cotas, ang_l in casos:
        pol = [(x / 100, y / 100) for x, y in cotas]
        for graus in (0.0, 37.0):                       # o ângulo do pilar (eixos locais) não muda o resultado
            assert rpt.angulo_local_secao(NS(angulo=math.radians(graus)), _secao_do_portico(pol, graus)) == ang_l


def test_carpil_retangulo_girado_por_planta_como_o_tqs():
    """D-2580: retângulo girado só em algumas plantas (D-2401) entra como polígono; no TQS é «R b/h ANG» e o Ang.L é
    180° + ANG, sem olhar a maior inércia. Oráculo: LDF e PORFOR.LST do EST-OP-TRANS-5 (P3 50 × 25 a 0° e 30°: 180ø e
    210ø; P8 30 × 70 a 0° e 30 × 60 a 90° e 45°: 180ø, 270ø e 225ø)."""
    from types import SimpleNamespace as NS
    for b, h, ang, ang_l in [(0.50, 0.25, 0, 180), (0.50, 0.25, 30, 210), (0.30, 0.70, 0, 180), (0.30, 0.60, 90, 270),
                             (0.30, 0.60, 45, 225)]:
        ret = _girar([(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)], ang)
        for graus in (0.0, 37.0):
            assert rpt.angulo_local_secao(NS(angulo=math.radians(graus)), _secao_do_portico(ret, graus)) == ang_l


def test_carpil_do_caso(ctx):
    """Caso 1 = PP + Permanente + Variável característicos. Oráculos à mão (pórtico plano simétrico): N no topo =
    qL/2 = 30·5/2 = 75 kN = 7,65 tf; N na base = 75 + 25·0,50·0,20·3,00 = 82,5 kN = 8,41 tf; ΣN por piso: piso 1 =
    2·7,65, piso 0 (apoios) = 2·82,5/9,80665; simetria: Mom Z e For X opostos nos dois pilares, Mom Y nulo; equilíbrio
    do apoio: For Z = N na base e Mom Y da reação = Mom Z da base (α = 180°)."""
    import datetime as dt
    linhas, reacoes, somas = rpt.dados_carpil(ctx)
    p1, p2 = linhas
    assert (p1.pilar, p2.pilar, p1.piso, p1.angulo) == ("P1", "P2", 1, 180)
    for ln in linhas:
        assert ln.ini[2] == pytest.approx(75.0 / 9.80665, abs=0.01)
        assert ln.fim[2] == pytest.approx(82.5 / 9.80665, abs=0.01)
        assert abs(ln.ini[0]) < 0.01 and abs(ln.fim[0]) < 0.01
    assert p1.ini[1] == pytest.approx(-p2.ini[1], abs=0.01) and abs(p1.ini[1]) > 0.1
    assert somas[1] == pytest.approx(2 * 75.0 / 9.80665, abs=0.02)
    assert somas[0] == pytest.approx(2 * 82.5 / 9.80665, abs=0.02)
    r1, r2 = reacoes
    assert r1.forcas[2] == pytest.approx(82.5 / 9.80665, abs=0.01)
    assert r1.forcas[0] == pytest.approx(-r2.forcas[0], abs=0.01)
    assert r1.forcas[4] == pytest.approx(p1.fim[1], abs=0.01)
    texto = rpt.listagem_carpil(ctx, agora=dt.datetime(2026, 12, 15, 8, 26, 43))
    linhas_txt = texto.split("\r\n")
    assert "Relatorio de esforcos de portico em vigas e pilares" in texto and "15/12/26 08:26:43" in texto
    assert rpt.CABECALHO_CARPIL[0] in linhas_txt and "Reações nos apoios - sistema GLOBAL" in linhas_txt
    assert "TQS" not in texto
    _fund, ter = ctx.edificio.pavimentos
    assert len(rpt.dados_carpil(ctx, ter.id)[0]) == 2 and rpt.dados_carpil(ctx, "outro")[0] == []


def test_carpil_na_pasta_e_gravada(ctx, tmp_path):
    from estructo_ui import navegador as nav
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    secoes = nav.produtos_da_pasta(("grupo", "E", "PAV", "pilares_pavimento"), {}, processado=True)
    paginas = [p.alvo.pagina for p in next(s for s in secoes if s.titulo == "Listagens").produtos]
    assert paginas == ["tqs/selec/PAV", "tqs/carpil/PAV", "tqs/lispil/PAV"]
    _fund, ter = ctx.edificio.pavimentos
    assert "acao:gravar_lst/CARPIL.LST" in rr.pagina(f"tqs/carpil/{ter.id}", ctx)
    j = JanelaRelatorioGlobal([], contexto=ctx, inicio=f"tqs/carpil/{ter.id}")
    gravado = open(j.gravar_listagem("CARPIL.LST", str(tmp_path / "CARPIL.LST")), "rb").read()
    assert b"\r\n" in gravado and "180ø".encode("latin-1") in gravado
    j.close()


# --------------------------------------------------------------------------------------------- PL.4: exportar
def test_tabela_html_em_texto():
    """Cabeçalho de duas linhas com rowspan e colspan (como o da página do pilar) e corpo à direita, à mão:
    larguras = maior texto de cada coluna; «Seção» abrange as colunas «Formato» (7) e «A» (5) → 7 + 2 + 5 = 14."""
    html = ("<table><tr><th rowspan='2'>Lance</th><th colspan='2'>Seção</th></tr>"
            "<tr><th>Formato</th><th>A</th></tr><tr><td>1</td><td>50X20</td><td>1000</td></tr></table>"
            "<p class='nota'>A: Área</p>")
    assert rpt.html_para_texto(html, "Pilar P1").split("\n") == [
        "Pilar P1", "========", "",
        "Lance      Seção",
        "       Formato   A",
        "-----  -------  ----",
        "    1    50X20  1000",
        "", "A: Área", ""]


def test_exportar_relatorio_inteiro_e_listagens(ctx):
    _fund, ter = ctx.edificio.pavimentos
    paginas = rpt.paginas_para_exportar(f"tqs/pilares/{ter.id}", ctx)
    assert [t for t, _h in paginas] == ["Pilares", "Pilar P1", "Pilar P2"]
    assert "Análise Local - Lance 1" in paginas[1][1] and "Cisalhamento" in paginas[1][1]
    txt = rpt.texto_para_exportar(f"tqs/pilares/{ter.id}", ctx)
    assert "\r\n" in txt and "\n" not in txt.replace("\r\n", "")
    assert "Pilar P2\r\n========" in txt and "ELU1/PP+PERM+ACID" in txt and "<" not in txt
    (lst,) = rpt.paginas_para_exportar(f"tqs/carpil/{ter.id}", ctx)
    assert "acao:gravar_lst" not in lst[1] and "sistema LOCAL" in lst[1]
    assert rpt.texto_para_exportar(f"tqs/selec/{ter.id}", ctx).startswith("Estructo Pilares")
    assert rpt.nome_do_arquivo(f"tqs/carpil/{ter.id}", ctx) == "CARPIL-Térreo"


def test_exportar_pelo_botao_direito(ctx, tmp_path):
    from types import SimpleNamespace as NS

    from estructo_ui import navegador as nav
    from estructo_ui.principal.processamento import ProcessamentoMixin
    from PySide6.QtWidgets import QTreeWidgetItem
    from PySide6.QtCore import Qt
    painel = nav.PainelItens()
    secoes = nav.produtos_da_pasta(("grupo", "E", "PAV", "pilares_pavimento"), {}, processado=True)
    prod = secoes[0].produtos[0]
    item = QTreeWidgetItem(["x"])
    item.setData(0, Qt.ItemDataRole.UserRole, prod)
    pedidos = []
    painel.exportarPedido.connect(lambda alvo, f: pedidos.append((alvo.pagina, f)))
    acoes = dict(painel.acoes_do_item(item))
    acoes["Exportar PDF…"]()
    acoes["Exportar TXT…"]()
    assert pedidos == [("tqs/pilares/PAV", "pdf"), ("tqs/pilares/PAV", "txt")]
    assert [p for _t, p in nav.paginas_exportaveis(("grupo", "E", "PAV", "pilares_pavimento"))] == \
        ["tqs/pilares/PAV", "tqs/selec/PAV", "tqs/carpil/PAV", "tqs/lispil/PAV"]
    assert nav.paginas_exportaveis(("grupo", "E", "PAV", "vigas")) == []
    _fund, ter = ctx.edificio.pavimentos
    mensagens = []
    falso = NS(statusBar=lambda: NS(showMessage=lambda m, t: mensagens.append(m)),
               contexto_dos_relatorios=lambda: ctx, exportar_relatorio_pilares=None)
    falso.exportar_relatorio_pilares = lambda *a, **k: ProcessamentoMixin.exportar_relatorio_pilares(falso, *a, **k)
    gravados = ProcessamentoMixin.exportar_pasta_pilares(falso, ("grupo", "E", ter.id, "pilares_pavimento"), "txt",
                                                         str(tmp_path))
    assert [g.rsplit("/", 1)[-1] for g in gravados] == ["Relatorio-pilares-Térreo.txt", "SELEC-Térreo.txt",
                                                       "CARPIL-Térreo.txt", "LISPIL-Térreo.txt"]
    assert "σ (kgf/cm²)" in open(gravados[0], encoding="utf-8-sig").read()
    pdf = ProcessamentoMixin.exportar_relatorio_pilares(falso, f"tqs/pilares/{ter.id}", "pdf",
                                                        str(tmp_path / "r.pdf"))
    assert open(pdf, "rb").read(5) == b"%PDF-"
    painel.deleteLater()


# --------------------------------------------------------------------------------------------- PL.3: LISPIL
def test_lispil_linhas_iguais_as_da_referencia():
    """Linhas montadas com os números de uma LISPIL de referência (privada) saem iguais, caractere a caractere."""
    O = rpt.OpcaoBitola
    ops = (O(10, 5, 4, 2, 0, 3.14, 0.5), O(12.5, 6.3, 4, 2, 0, 4.91, 0.8), O(16, 6.3, 4, 2, 0, 8.04, 1.3),
           O(20, 6.3, 4, 2, 0, 12.57, 2.0))
    la = rpt.LanceLispil(8, "Cobertura", 25, 25, ops, 0, 2.5, 70.8, 41.6, 5.3, 16.5, 0.0, 1, caso=9)
    assert rpt.linhas_lance_lispil(la) == [
        "|L.  8  25.0  25.0 0.5   4 10.0  5.0   4   2   0   3.14 0.5   2.50|   70.8    41.6  |     5.3          16.5"
        "            0.0     |",
        "|                          12.5  6.3   4   2   0   4.91 0.8   2.50|                 |   CASO PÓRTICO =   9 "
        "(COMBINAÇÃO=   1)   |",
        "|                          16.0  6.3   4   2   0   8.04 1.3   2.50|                 |  **VER NOTA (A)**     "
        "                   |",
        "|                          20.0  6.3   4   2   0  12.57 2.0   2.50|                 |                       "
        "                   |"]


def test_lispil_do_caso(ctx):
    """Oráculos à mão no caso da fatia: As de cada linha = n·π·φ²/4 (10 φ10 → 7,85 cm²); ρ = As/Ac com Ac = 1000 cm²;
    As,nec entre As,mín = 0,4 %·Ac = 4,0 cm² (17.3.5.3.1) e o As adotado; λ = 52 e λ1 = 35 (15.8.2, αb = 1: λ1 =
    25 + 12,5·e1/h ≥ 35); FNd = 1,4·qL/2 = 105 kN = 10,7 tf no topo, que governa; a linha «L.» é o arranjo do
    processamento."""
    p1 = ctx.resultado.pilares.ordenados()[0]
    (la_proc,) = ctx.lances(p1.pilar_id)
    lances, _op = rpt.dados_lispil(ctx, p1.pilar_id)
    (la,) = lances
    for o in la.opcoes:
        assert o.as_cm2 == pytest.approx(o.nb * math.pi * (o.bitola / 10) ** 2 / 4, abs=0.01)
        assert o.rho == pytest.approx(o.as_cm2 / 1000 * 100, abs=0.01)
    # arranjo equivalente à mão: n = nº par ≥ As,nec/Aφ e ≥ 4; na face de 50 cm, eixo a eixo dos cantos = 50 − 2·(c +
    # φt + φ/2) > 40 cm pede uma barra no meio (18.4.2.2: espaçamento ≤ 40 cm) → n ≥ 6, salvo φ25 com φt 8:
    # 50 − 2·(3 + 0,8 + 1,25) = 39,9 cm ≤ 40
    for o in la.opcoes:
        a_phi = math.pi * (o.bitola / 10) ** 2 / 4
        n = max(4, 2 * math.ceil(la.as_nec / a_phi / 2 - 1e-9))
        vao = 50 - 2 * (3 + o.estribo / 10 + o.bitola / 20)
        assert o.nb == (max(n, 6) if vao > 40 else n), o
    sel = la.opcoes[la.adotada]
    assert sel.bitola == la_proc.bitola and la.sel[0] == la_proc.n_barras
    assert 4.0 - 1e-6 <= la.as_nec <= sel.as_cm2 + 1e-6
    assert round(la.lam) == 52 and la.lambda_1 == pytest.approx(35.0)
    assert la.fnd == pytest.approx(1.4 * 75.0 / 9.80665, abs=0.05)
    texto = rpt.listagem_lispil(ctx)
    assert texto.count(f"|L.  1  50.0  20.0") == 2 and rpt.CAB_LISPIL in texto and "TQS" not in texto


def test_lispil_sai_pronta_do_global(monkeypatch):
    """PL.3b (Eng. Rodrigo, 15/12/2026: «pode incluir a criação do relatório no processamento global»): o global
    deixa a LISPIL de todos os lances no resultado; abrir a listagem depois não refaz o As,nec e mostra o mesmo."""
    proj, ed = caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["pilares"])
    assert r.pilares is not None and r.lispil, r.erros
    from estructo.pilares import as_necessario as an
    monkeypatch.setattr(an, "as_necessario", lambda *a, **k: pytest.fail("refez o As,nec"))
    c = rr.Contexto(ed, r, projeto=proj)
    texto = rpt.listagem_lispil(c)
    assert texto.count("|L.  1  50.0  20.0") == 2
