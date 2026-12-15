"""GR.1: desenho da grelha do pavimento como o GRE####.DWG do TQS.

Oráculo: o GRE0004.DWG, o FOR0004.GRE e o FOR0004M.GRE do EST-EDIFÍCIO-EXEMPLO-3D (Tipo, TQS V26, 15/12/2026), lidos
com `tqs.dwg_r10` (os arquivos do TQS não entram no repositório; os valores medidos estão escritos aqui):
- texto da barra de laje «.35/.12c.096a2c.052a3c.017a4c.026T6» (b 0,35, h 0,12, cargas dos casos 1 a 4 em tf/m,
  divisor da torção 6); o trecho de ligação com «I40»;
- nível da viga pela seção: seção 3 → nível 5, 4 → 6, 5 → 4, 13 → 6 (barras 1, 4, 8 e 34 do FOR0004.GRE);
- carga da viga «.19» (0,188 tf/m no .GRE) centrada no vão a 0,25·h da linha e «.19(2)» a 1,5·h, altura 0,05:
  na viga (0; 0)–(4,4; 0) os textos começam em x = 2,125 e 2,05 (letra de largura igual à altura);
- apoio elástico da laje «ELA.18/.35/2.88/2/4».
"""
import math
from types import SimpleNamespace as NS

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import desenho_grelha as dg


def test_numero_como_o_tqs():
    assert dg.numero(0.35, 2) == ".35"
    assert dg.numero(0.096) == ".096"
    assert dg.numero(0.188, 2) == ".19"
    assert dg.numero(2.88, 2) == "2.88"
    assert dg.numero(6.0, 2) == "6"
    assert dg.numero(-0.05) == "-.05"
    assert dg.numero(0.0) == "0"


def test_texto_da_barra_de_laje_igual_ao_gre0004():
    assert dg.texto_da_barra(0.35, 0.12, [0.096, 0.052, 0.017, 0.026], 1.0, 6.0) == \
        ".35/.12c.096a2c.052a3c.017a4c.026T6"
    assert dg.texto_da_barra(0.35, 0.12, [0.096, 0.052, 0.017, 0.026], 40.0, 6.0) == \
        ".35/.12I40c.096a2c.052a3c.017a4c.026T6"
    assert dg.texto_da_barra(0.2, 0.5, [0.85, 0.0, 0.30], 1.0, 100.0) == ".2/.5c.85a3c.3"   # exemplo do manual
    assert dg.texto_da_barra(0.35, 0.1, [0.0, 0.0], 1.0, 100.0) == ".35/.1"


def test_nivel_da_viga_pela_secao_como_o_tqs():
    assert [dg.nivel_da_secao(s) for s in (3, 4, 5, 6, 13)] == [5, 6, 4, 5, 6]


def test_cores_dos_niveis_da_tabela_do_gre0004():
    # GR.3 (oráculo corrigido, aguarda validação do Eng. Rodrigo): a tabela de níveis do GRE0004/GRE0003 dá, pelo NOME
    # do nível, pilares 207 cor 1, lajes 233 cor 4, ELA 236 cor 9, rígida da laje 237 cor 2 (o GR.1 lia o índice da
    # entidade, 74/81/84/85, e a cor do nível de mesmo número: 190, 224, 3, 82)
    assert {n: dg.cor_do_nivel(n) for n in (1, 2, 4, 5, 6, 11, 207, 233, 236, 237)} == \
        {1: 1, 2: 2, 4: 5, 5: 3, 6: 41, 11: 11, 207: 1, 233: 4, 236: 9, 237: 2}


def test_texto_ela():
    assert dg.texto_ela(0.18, 0.35, 2.88, 2, 4) == "ELA.18/.35/2.88/2/4"


def _coef_g11(b, d, H, m, grot, gz, c=1.0, s=0.0):
    """As fórmulas do G11 (`grelha._Gerador._coef_g11`) escritas à mão, com E = 1."""
    soma = m / H
    kt = 4.0 * (d * b ** 3 / 12.0) * soma / grot
    kn = 4.0 * (b * d ** 3 / 12.0) * soma / grot
    kz = b * d / H / gz
    rx, ry = d / 2 * c, d / 2 * s
    return (("UZ", "UZ", kz), ("RX", "RX", kt * c * c + kn * s * s + kz * ry * ry),
            ("RY", "RY", kt * s * s + kn * c * c + kz * rx * rx), ("UZ", "RX", kz * ry), ("UZ", "RY", -kz * rx))


@pytest.mark.parametrize("m,c,s", [(2.0, 1.0, 0.0), (1.0, 1.0, 0.0), (2.0, 0.0, 1.0)])
def test_medidas_g11_dos_coeficientes(m, c, s):
    regra = ct.MolaLigacao("G11", 1.0, 4.0, redmol_z=4.0, coeficientes=_coef_g11(0.35, 0.18, 2.88, m, 4.0, 4.0, c, s))
    b, d, h = dg.medidas_g11(regra, 0.35)
    assert (b, d, h) == pytest.approx((0.35, 0.18, 2.88), rel=1e-6)


def _barra(i, a, b, tipo, secao="L", larg=None, mod=(1.0, 1.0, 1.0, 1.0)):
    return ct.BarraAnalitica(i, tipo, a, b, (0, 0, 1), secao, "C30", "eb", (False,) * 6, (False,) * 6, None, None,
                             None, None, (("grelha", mod),), "", (), largura_tributaria=larg)


def _snap():
    nos = [NS(id=k, x=x, y=y) for k, (x, y) in {"A": (0.0, 0.0), "B": (2.2, 0.0), "C": (4.4, 0.0),
                                                "D": (0.0, 0.35), "E": (2.2, 0.35), "F": (4.4, 0.35),
                                                "G": (4.5, 0.0)}.items()]
    secoes = [ct.SecaoAnalitica("L", "Retangular", 0.04, 1e-4, 1e-4, 0, 0, 1e-4, False, (("b", 0.35), ("h", 0.12))),
              ct.SecaoAnalitica("V", "Retangular", 0.075, 1e-3, 1e-4, 0, 0, 1e-4, False, (("b", 0.15), ("h", 0.5)))]
    barras = [_barra("v1", "A", "B", "grelha_viga", "V"), _barra("v2", "B", "C", "grelha_viga", "V"),
              _barra("l1", "D", "E", "grelha_laje", "L", 0.35, (1, 1, 1, 1 / 6)),
              _barra("l2", "E", "F", "grelha_laje", "L", 0.35, (1, 1, 1, 1 / 6)),
              _barra("r1", "C", "G", "elo_rigido", "")]
    casos = [NS(id="PP"), NS(id="Permanente"), NS(id="Variável")]
    tf = dg.TF
    cargas = [NS(caso="PP", barra_id=v, q=(0, 0, -0.188 * tf), trecho=None) for v in ("v1", "v2")]
    for lb in ("l1", "l2"):
        cargas += [NS(caso="PP", barra_id=lb, q=(0, 0, -0.052 * tf), trecho=None),
                   NS(caso="Permanente", barra_id=lb, q=(0, 0, -0.017 * tf), trecho=None),
                   NS(caso="Variável", barra_id=lb, q=(0, 0, -0.026 * tf), trecho=None)]
    origem = (ct.OrigemAnalitica("P1", 0, "apoio", None, 1, 1, "apoio_viga_grelha"),)
    vinc = [ct.Vinculo("V1", "G", (False,) * 6, (), "", True, origem, ct.MolaLigacao("G7", 1.0, 4.0))]
    return NS(nos=nos, secoes=secoes, barras=barras, casos=casos, cargas=cargas, vinculos=vinc)


def test_montar_junta_as_barras_e_escreve_como_o_tqs():
    d = dg.montar(_snap(), [[(4.3, -0.1), (4.7, -0.1), (4.7, 0.1), (4.3, 0.1)]])
    lajes = [ln for ln in d.linhas if ln.nivel == dg.N_LAJE]
    assert [(ln.a, ln.b) for ln in lajes] == [((0.0, 0.35), (4.4, 0.35))]          # duas barras, uma linha
    t = [x for x in d.textos if x.nivel == dg.N_LAJE]
    # GR.2: o texto começa 0,1·h adiante e acima da ponta (GRE0004: linha (.01; .35)→, texto em (.0125; .3525))
    assert [(x.texto, round(x.p[0], 6), round(x.p[1], 6), x.altura) for x in t] == \
        [(".35/.12c.095a2c.052a3c.017a4c.026T6", 0.0025, 0.3525, 0.025)]
    vigas = [ln for ln in d.linhas if ln.nivel in (4, 5, 6)]
    assert [(ln.nivel, ln.a, ln.b) for ln in vigas] == [(5, (0.0, 0.0), (4.4, 0.0))]   # seção 3 → nível 5
    cargas = sorted((x.texto, round(x.p[0], 4), round(x.p[1], 4)) for x in d.textos if x.nivel == dg.N_CARGA_VIGA)
    assert cargas == [(".19", 2.125, 0.0125), (".19(2)", 2.05, 0.075)]                  # medidas do GRE0004
    assert any(ln.nivel == dg.N_RIGIDA and {ln.a, ln.b} == {(4.4, 0.0), (4.5, 0.0)} for ln in d.linhas)
    assert sum(1 for ln in d.linhas if ln.nivel == dg.N_PILAR) == 4
    apoio = [ln for ln in d.linhas if ln.nivel == dg.N_APOIO]
    assert len(apoio) == 8 + 4 + 6 + 8                     # $APOELA no G (raios, quadrado, setas) e o X no nó C
    assert all(math.dist(ln.a, (4.5, 0.0)) < 0.06 or math.dist(ln.a, (4.4, 0.0)) < 0.06 for ln in apoio)


def test_documento_e_dxf(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    d = dg.montar(_snap())
    doc = dg.para_documento(d)
    assert doc.tipo == dg.TIPO and doc.aplicacao == {"tipo": dg.TIPO}
    assert {n.numero for n in doc.niveis} == set(d.niveis_usados())
    texto = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel == dg.N_LAJE)
    assert texto.altura_texto == pytest.approx(0.025 * 1000 / dg.ESCALA)
    dg.gravar_dxf(d, tmp_path / "g.dxf")
    lido = ezdxf.readfile(tmp_path / "g.dxf")
    assert lido.layers.get("233").color == 4 and lido.layers.get("5").color == 3
    assert any(e.dxf.text == ".19(2)" and e.dxf.layer == "11" for e in lido.modelspace().query("TEXT"))


def test_janela_do_desenho_da_grelha_no_edificio_exemplo(qtbot, tmp_path):
    """Duplo clique em «Desenho da grelha» na pasta Grelha do Tipo abre a janela com o desenho nos níveis do TQS."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.desenho_grelha import JanelaDesenhoGrelha
    from estructo_ui.navegador import DESENHO_GRELHA, produtos_da_pasta
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    ed = projeto.edificios[0]
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)
    produto = produtos_da_pasta(("grupo", ed.id, tipo.id, "grelha"), j._rotulos)[0].produtos[0]
    assert produto.titulo == DESENHO_GRELHA
    janela = j.abrir_desenho_grelha(produto.alvo)
    qtbot.addWidget(janela)
    assert isinstance(janela, JanelaDesenhoGrelha)
    usados = set(janela.desenho.niveis_usados())
    assert {1, 207, 233, 236} <= usados and usados & {4, 5, 6}
    assert any(t.texto.startswith(".35/.12c") for t in janela.desenho.textos)
    assert any(t.texto.startswith("ELA") for t in janela.desenho.textos)
    janela.niveis[233].setChecked(False)
    assert not janela.documento.nivel(233).visivel
