"""PL.8 (22/12/2026): as páginas do relatório de pilares no layout do TQS V26 (capturas privadas da obra-padrão): ν em
faixa com 3 casas e barra, «Sec. Qualquer» e «Com variação», o desenho da seção na página do lance, o negrito por
seção e a página de cada combinação.

Oráculos à mão no caso da fatia (`test_pl1_relatorio_pilares_tqs`: 50 × 20, ℓ = 3,00 m, C30, sem γn):
- Nd,máx = 115,5 kN = 11,78 tf; ν = 0,0539 → «0.054»;
- M1d,mín = Nd·(0,015 + 0,03·h) (11.3.3.4.3): h = 0,20 → 0,021·N; h = 0,50 → 0,030·N;
- ℓe = 300 cm; λ = 52 (h = 0,20) e 21 (h = 0,50)."""
from __future__ import annotations

import re
from types import SimpleNamespace as NS

import pytest

from estructo import relatorios_pilares_tqs as rpt
from estructo import relatorios_resultados as rr

from test_pl1_relatorio_pilares_tqs import ctx  # noqa: F401  (a mesma fatia processada)

pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238", "pilares_materiais_classe_antes_d2431",
                                     "pilares_le_piso_a_piso_antes_d2449", "pilares_n_topo_antes_d2433")
G = 9.80665


def _texto(html):
    return re.sub(r"<[^>]+>", "", html)


def test_numeros_sem_zeros_a_direita():
    # como na captura: 0.43 (não 0.430), 0.5, 74, 101.3
    assert [rpt._num(v, c) for v, c in ((0.43, 3), (0.0211, 3), (0.5, 2), (74.0, 1), (101.3, 1), (0.0, 2))] == \
        ["0.43", "0.021", "0.5", "74", "101.3", "0"]


def test_formato_da_secao_como_o_tqs():
    ret, var = NS(secao="25X40"), NS(secao="25X50")
    assert rpt.formato_do_pilar([ret, ret], "Retangular") == "25X40"
    assert rpt.formato_do_pilar([ret, var], "Retangular") == "Com variação"
    assert rpt.formato_do_pilar([ret, ret], "Em L") == "Sec. Qualquer"


def test_faixa_de_nu_das_combinacoes():
    """N de 100 e 60 kN em 0,10 m² com fcd = 20 MPa: ν = 0,05 e 0,03 (o maior N de cada combinação)."""
    la = NS(nu=0.05, sigma=1000.0, area=0.10, secoes=(("A", "topo", 90.0, 0, 0, 0.1), ("A", "base", 100.0, 0, 0, 0.1),
                                                      ("B", "topo", 60.0, 0, 0, 0.1)))
    assert rpt.nu_das_combinacoes(la) == pytest.approx({"A": 0.05, "B": 0.03})


def test_lista_e_pilar_com_barra_de_nu(ctx):  # noqa: F811
    p1 = ctx.resultado.pilares.ordenados()[0]
    pilar = rr.pagina(f"tqs/pilar/{p1.pilar_id}", ctx)
    assert "<h2>Flexão</h2>" in pilar and re.search(r"0\.0\d+ a 0\.054 <img src=\"rhotqs:0\.05", pilar)
    lista = rr.pagina("tqs/pilares", ctx)
    assert "FATIA PILAR" in _texto(lista)                          # cabeçalho com a obra, como o TQS


def test_pagina_do_lance_com_secao_negrito_e_ligacao(ctx):  # noqa: F811
    p1 = ctx.resultado.pilares.ordenados()[0]
    (la,) = ctx.lances(p1.pilar_id)
    html = rr.pagina(f"tqs/lance/{p1.pilar_id}/1", ctx)
    assert html.index("Seção transversal") < html.index(f'src="secaotqs:{p1.pilar_id}/1"') < html.index("Análise Local")
    assert f'href="estructo:tqs/comb/{p1.pilar_id}/1/1"' in html
    for est in (("topo",), ("base",), ("intermediaria", "max_1a_ordem")):          # o maior de cada seção em negrito
        maior = max(s[5] for s in la.secoes if s[1] in est)
        assert f"<b>{rpt._num(maior, 2)}</b>" in html
    for nota in ("Força normal solicitante de cálculo", "Momento fletor solicitante de cálculo em torno do eixo x",
                 "Relação solicitação por resistência"):
        assert nota in html


def test_pagina_da_combinacao(ctx):  # noqa: F811
    p1 = ctx.resultado.pilares.ordenados()[0]
    html = rr.pagina(f"tqs/comb/{p1.pilar_id}/1/1", ctx)
    t = _texto(html)
    for titulo in ("Ponderador adicional", "Seção do topo", "Seção da base", "Seção do meio", "Direção X", "Direção Y",
                   "Esforços iniciais", "Imperfeição geométrica local", "Efeitos de 2ª ordem", "Esforços finais",
                   "Esforços finais na seção do meio"):
        assert titulo in t, titulo
    assert "γn = 1" in t                                            # b = 20 cm ≥ 19 cm (Tabela 13.1)
    # Nd no topo = 1,4·30·5/2 = 105 kN; na base, mais 1,4·25·0,10·3,00 = 10,5 → 115,5 kN; o mínimo é o de cada seção
    topo, base = t[t.index("Seção do topo"):t.index("Seção da base")], t[t.index("Seção da base"):t.index("Direção X")]
    for parte, n in ((topo, 105.0), (base, 115.5)):
        assert f"NSd,ini = {n / G:.2f} tf" in parte
        assert f"M1d,min,x = {0.021 * n / G:.2f} tfm" in parte      # Mx no lado de 20 cm (h = 0,20)
        assert f"M1d,min,y = {0.030 * n / G:.2f} tfm" in parte      # My no lado de 50 cm (h = 0,50)
    assert t.count("le = 300 cm") == 2 and "λ = 52" in t and "λ = 21" in t
    assert t.count("Não é necessário calcular os efeitos locais de 2ª ordem.") == 1     # só λ = 21 < 35
    meio = next(s for s in ctx.lances(p1.pilar_id)[0].secoes if s[0] == "ELU1" and s[1] == "intermediaria")
    fim = t[t.index("Esforços finais na seção do meio"):]
    assert f"MSdx = {meio[3] / G:.2f} tfm" in fim and f"MSdy = {meio[4] / G:.2f} tfm" in fim


def test_trilha_da_combinacao(ctx):  # noqa: F811
    p1 = ctx.resultado.pilares.ordenados()[0]
    trilha = rr.trilha(f"tqs/comb/{p1.pilar_id}/1/1", ctx)
    assert [r for r, _ in trilha][-2:] == ["Lance 1", "Combinação 1"]
    assert trilha[-2][1] == f"tqs/lance/{p1.pilar_id}/1" and trilha[-1][1] is None
    assert "fora do último processamento" in rr.pagina(f"tqs/comb/{p1.pilar_id}/1/999", ctx)


def test_desenho_da_secao_nas_cores_do_tqs(ctx):  # noqa: F811
    """Fundo branco com a moldura do tema; o concreto rosa no centro da seção; barras vermelhas em cima dele."""
    from estructo_ui.janelas.relatorio_global import imagem_do_recurso
    p1 = ctx.resultado.pilares.ordenados()[0]
    img = imagem_do_recurso(f"secaotqs:{p1.pilar_id}/1", ctx)
    assert (img.width(), img.height()) == (521, 531)
    assert img.pixelColor(0, 0).name() == rr.COR["borda"].lower() and img.pixelColor(5, 5).name() == "#ffffff"
    assert img.pixelColor(260, 227).name() == "#ffc8c8"
    assert imagem_do_recurso("secaotqs:nada/1", ctx) is None


def test_rotulo_das_variantes_da_combinacao(monkeypatch):
    """A combinação do pórtico com a transição enrijecida (ou a VTN) tem o número e as parcelas da combinação de origem;
    «(permanentes favoráveis)» faz parte do nome dela."""
    monkeypatch.setattr(rpt, "_combinacoes", lambda _c: {"ELU1": (1, "ELU1/PP+PERM"),
                                                         "ELU2 (permanentes favoráveis)": (2, "ELU2 (x)/PP")})
    assert rpt._rotulo_da_combinacao(None, "ELU1") == ("1", "1: ELU1/PP+PERM")
    assert rpt._rotulo_da_combinacao(None, "ELU1 (transição enrijecida)") == \
        ("1", "1: ELU1/PP+PERM (transição enrijecida)")
    assert rpt._rotulo_da_combinacao(None, "ELU1 (VTN)") == ("1", "1: ELU1/PP+PERM (VTN)")
    assert rpt._rotulo_da_combinacao(None, "ELU2 (permanentes favoráveis)")[0] == "2"


def test_icone_da_esbeltez_como_na_v26():
    from estructo_ui.janelas.relatorio_global import desenhar_lambda_tqs
    img = desenhar_lambda_tqs("2")                       # três barras com contorno preto: duas verdes e uma branca
    assert (img.width(), img.height()) == (19, 12)
    assert [img.pixelColor(x, 9).name() for x in (2, 9, 16)] == ["#aac81e", "#aac81e", "#ffffff"]
    assert img.pixelColor(7, 9).name() == "#000000"


def test_quadros_nas_cores_do_estructo(ctx):  # noqa: F811
    """Eng. Rodrigo (22/12/2026): os quadros nas cores do tema do Estructo, no layout do TQS: nenhum azul do TQS."""
    p1 = ctx.resultado.pilares.ordenados()[0].pilar_id
    for pagina in ("tqs/pilares", f"tqs/pilar/{p1}", f"tqs/lance/{p1}/1", f"tqs/comb/{p1}/1/1"):
        html = rr.pagina(pagina, ctx).upper()
        assert rr.COR["cabecalho"] in html and rr.COR["texto"] in html, pagina
        for azul in ("#4472C4", "#B4C6E7", "#D9E2F3", "#0563C1", "#1F4E99"):
            assert azul not in html, (pagina, azul)
