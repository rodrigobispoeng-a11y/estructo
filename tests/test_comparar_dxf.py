"""P.6a5: comparação do DXF do Estructo com o do SapataCalc (tolerâncias propostas na seção 10 de
REFERENCIA-SAPATACALC, D-149). Oráculos: folhas montadas à mão (casamento, translação das vistas, textos e cotas) e o
DXF do app enviado pelo Eng. Rodrigo em 12/11/2026 (`tests/dados/sapatacalc/armadura-S1.dxf`, dados sintéticos)."""
from pathlib import Path

import ezdxf
import pytest

from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import comparar_dxf as cmp
from estructo.desenho import dxf_documento as dx

REF_S1 = Path(__file__).parent / "dados" / "sapatacalc" / "armadura-S1.dxf"


def _folha(camada_forma, camada_barra, dx_=0.0, dy=0.0, extra=None, texto="31 N1 %%c 12,5 C/9,5 C=276"):
    d = ezdxf.new()
    m = d.modelspace()
    # vista 1: retângulo 200 × 300 e uma barra; vista 2 (a 400 cm): um U e três pontos de barra cortada
    m.add_lwpolyline([(-100, -150), (100, -150), (100, 150), (-100, 150)], close=True,
                     dxfattribs={"layer": camada_forma})
    m.add_line((-91, -141), (-91, 141), dxfattribs={"layer": camada_barra})
    m.add_lwpolyline([(400 + dx_, 50 + dy), (400 + dx_, 0 + dy), (500 + dx_, 0 + dy), (500 + dx_, 50 + dy)],
                     dxfattribs={"layer": camada_barra})
    for x in (410, 450, 490):
        m.add_circle((x + dx_, 5 + dy), 0.6, dxfattribs={"layer": camada_barra})
    if extra:
        m.add_line(*extra, dxfattribs={"layer": camada_barra})
    m.add_text(texto)
    m.add_linear_dim(base=(0, 170), p1=(-100, 150), p2=(100, 150)).render()
    return d


def test_folhas_iguais_com_vista_deslocada_e_polilinha_contra_linhas():
    app = _folha("SAP-FORMA", "SAP-ARMADURA")
    # Estructo: a 2ª vista 1,3 cm à esquerda e 3,5 cm acima (posição na folha não é comparada), φ em vez de %%c
    nosso = _folha("N253-Forma", "N239-Barras", dx_=-1.3, dy=3.5, texto="31 N1 φ 12,5  C/9,5 C=276")
    r = cmp.comparar(app, nosso)
    assert r.ok, r.texto()
    desloc = sorted(t for _, t in r.deslocamentos)
    assert desloc[0] == pytest.approx((-1.3, 3.5)) and desloc[1] == (0.0, 0.0)


def test_diferencas_fora_da_tolerancia_e_sobras():
    app = _folha("SAP-FORMA", "SAP-ARMADURA")
    # barra 0,2 cm fora (tolerância 0,1), uma linha a mais no Estructo, texto e cota diferentes
    nosso = _folha("N253-Forma", "N239-Barras", extra=((0, 0), (10, 0)), texto="31 N1 ø 12,5 C/9,5 C=277")
    m = nosso.modelspace()
    for e in m.query("LINE"):
        if e.dxf.start[0] == -91:
            e.dxf.start, e.dxf.end = (-90.8, -141), (-90.8, 141)
    r = cmp.comparar(app, nosso)
    d = {x.categoria: x for x in r.categorias}
    assert d["Geometria SAP-ARMADURA"].so_no_app == ["(-91.0, -141.0) (-91.0, 141.0)"]
    assert sorted(d["Geometria do Estructo"].so_no_estructo) == [
        "N239-Barras: (-90.8, -141.0) (-90.8, 141.0)", "N239-Barras: (0.0, 0.0) (10.0, 0.0)"]
    assert d["Textos"].so_no_app == ["31 N1 ø 12,5 C/9,5 C=276"]
    assert d["Textos"].so_no_estructo == ["31 N1 ø 12,5 C/9,5 C=277"]
    assert d["Geometria SAP-FORMA"].ok and d["Cotas (valor)"].ok and not r.ok


def test_caso_comparativo_s1_do_sapatacalc(tmp_path):
    """O S1 do app contra o do Estructo no formato da família, nas tolerâncias aceitas (D-149, 13/11/2026) e com as
    decisões da D-157: croqui de cantos vivos pela face externa (agora igual), fonte Romans e nota da envoltória só
    com o dimensionamento. Ficam só as consequências da fonte e da nota."""
    from tests.test_aplicacao_sapata_desenho import _ref_s1
    caminho = tmp_path / "s1.dxf"
    dx.exportar(sd.documento(sp.detalhar(_ref_s1())), caminho)
    r = cmp.comparar(ezdxf.readfile(REF_S1), ezdxf.readfile(caminho))
    d = {x.categoria: x for x in r.categorias}
    for c in ("Geometria SAP-ARMADURA", "Geometria SAP-ARMADURA-SUP", "Geometria SAP-FORMA", "Geometria SAP-PILAR",
              "Geometria SAP-MAGRO", "Cotas (valor)", "Não comparado (tipo de entidade não tratado)"):
        assert d[c].ok, r.texto()
    # sublinhado do «PREVER ARRANQUES»: vai do arranque (u = 16) até o fim do texto, que depende da fonte: 181,8 no
    # DXF do app (Arial) e 160,0 no Estructo (Romans, 16 letras × 0,8 × 2 mm × 50 = 128 a partir de xt = 32)
    assert d["Geometria SAP-TEXTOS"].so_no_app == ["(227.1, 16.0) (227.1, 181.8)", "(16.0, -280.5) (181.8, -280.5)"]
    assert d["Geometria do Estructo"].so_no_estructo == [
        "N221-Distribui_o_e_cotas: (225.8, 16.0) (225.8, 160.0)", "N221-Distribui_o_e_cotas: (16.0, -277.0) (160.0, -277.0)"]
    # tabela e resumo no modelo do escritório (pedido do Eng. Rodrigo de 14/11/2026 para todos os elementos): bitola
    # com ponto e «Peso Total <aço> =» num texto só, como no modelo; o app escreve 12,5 e separa «Peso Total» e «50A =»
    assert d["Textos"].so_no_app == ["12,5", "12,5", "12,5", "50A =", "Envoltória das combinações de cálculo: C2.",
                                     "Peso Total"]
    assert d["Textos"].so_no_estructo == ["12.5", "12.5", "12.5", "Peso Total 50A ="]
    # planta no mesmo lugar; corte A-A 3,5 cm acima e B-B 1,3 cm à esquerda; croquis deslocados (não comparado)
    desl = {t for _, t in r.deslocamentos}
    assert (0.0, 0.0) in desl and any(t == pytest.approx((0.0, 3.5)) for t in desl)
    assert any(t == pytest.approx((-1.3, 0.0)) for t in desl)


def test_raio_arco_mtext_e_tipo_nao_tratado_sao_acusados():
    # revisão do P.6a5a: raio do ponto de barra (a bitola no corte), arco e MTEXT a mais, e entidade não tratada
    app = _folha("SAP-FORMA", "SAP-ARMADURA")
    nosso = _folha("N253-Forma", "N239-Barras")
    m = nosso.modelspace()
    for e in m.query("CIRCLE"):
        e.dxf.radius = 5.0
    m.add_arc((0, 0), 10, 0, 90, dxfattribs={"layer": "N239-Barras"})
    m.add_mtext("TEXTO EXTRA")
    m.add_spline([(0, 0), (10, 5), (20, 0)], dxfattribs={"layer": "N239-Barras"})
    r = cmp.comparar(app, nosso)
    d = {x.categoria: x for x in r.categorias}
    assert len(d["Geometria SAP-ARMADURA"].so_no_app) == 3                     # os três pontos de raio 0,6
    sobras = d["Geometria do Estructo"].so_no_estructo
    assert sum("círculo" in x and "r 5.00" in x for x in sobras) == 3 and sum("arco" in x for x in sobras) == 1
    assert d["Textos"].so_no_estructo == ["TEXTO EXTRA"]
    assert d["Não comparado (tipo de entidade não tratado)"].so_no_estructo == ["N239-Barras: SPLINE"]
    assert not r.ok


def test_bulge_da_polilinha_e_o_sentido():
    app, nosso = ezdxf.new(), ezdxf.new()
    # meia-volta (bulge 1) de (0, 0) a (10, 0); do outro lado, a mesma meia-volta descrita ao contrário (bulge -1)
    app.modelspace().add_lwpolyline([(0, 0, 0, 0, 1), (10, 0)], format="xyseb", dxfattribs={"layer": "SAP-ARMADURA"})
    nosso.modelspace().add_lwpolyline([(10, 0, 0, 0, -1), (0, 0)], format="xyseb", dxfattribs={"layer": "N239-B"})
    assert cmp.comparar(app, nosso).ok
    reta = ezdxf.new()
    reta.modelspace().add_line((0, 0), (10, 0), dxfattribs={"layer": "N239-B"})
    assert not cmp.comparar(app, reta).ok                                      # corda reta não é a meia-volta
