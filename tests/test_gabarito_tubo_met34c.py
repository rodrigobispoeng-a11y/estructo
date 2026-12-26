"""MET.34c: o gabarito 1:1 do corte da ponta do tubo. Oráculo à mão: tubo 88,9 × 2,65 (ro = 44,45; ri = 41,80) em tubo 141,3 (R = 70,65)."""
import math

import pytest
from test_boca_de_lobo_met34b import GRANDE, PEQUENO, RI, RO, R, barra, fazer, g  # noqa: F401

from estructo.aco import fabricacao as fb
from estructo.aco import gabarito_tubo as gt
from estructo.modelo import ligacoes_modelo as lgm


def pronta(g, x):  # noqa: F811
    return next(m for m in fb.fabricacao(g.e).barras if x.id in {p.elemento_id for p in m.pecas})


def y_em(f, x):
    return min(f.curva, key=lambda q: abs(q[0] - x))[1]


def test_tubo_em_esquadro_com_o_outro(g):  # noqa: F811
    grande, a = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (22.0, 0.0, 10.0), (22.0, 3.0, 10.0), PEQUENO)
    fazer(g, lgm.ENCONTRO, a, grande)
    [x] = gt.do_conjunto(pronta(g, a).peca)
    [f] = x.faixas
    volta = 2 * math.pi * RO
    assert x.ponta == 0 and f.x1 - f.x0 == pytest.approx(volta)
    # em cima e embaixo o tubo chega à parte mais afastada do cilindro: a aresta de dentro toca em sqrt(R² − ri²); dos lados, em R
    funda = R - math.sqrt(R ** 2 - RI ** 2)
    assert x.altura == pytest.approx(10 * math.ceil((funda + gt.CORPO) / 10))
    for k, y in ((0.0, x.altura), (0.25, x.altura - funda), (0.5, x.altura), (0.75, x.altura - funda), (1.0, x.altura)):
        assert y_em(f, k * volta) == pytest.approx(y, abs=0.01)
    # a 45° da sela, na geratriz a ri·sen 45° do eixo do outro tubo
    meio = math.sqrt(R ** 2 - (RI * math.sin(math.pi / 4)) ** 2)
    assert y_em(f, 0.125 * volta) == pytest.approx(x.altura - (meio - math.sqrt(R ** 2 - RI ** 2)), abs=0.01)
    assert [n for *_q, n in f.geratrizes][1] == gt.CIMA


@pytest.mark.parametrize("ao_contrario", [False, True])
def test_o_papel_enrolado_por_fora_cai_na_curva_da_peca(g, ao_contrario):  # noqa: F811
    """Tubo inclinado, sem simetria: enrola-se o papel no espaço, com o texto para fora, e a curva tem de cair no cilindro do outro tubo."""
    grande = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE)
    pontos = [(23.0, 0.0, 10.0), (24.1, 1.7, 11.3)]
    a = barra(g, "B2", *(pontos[::-1] if ao_contrario else pontos), PEQUENO)
    fazer(g, lgm.ENCONTRO, a, grande)
    c = pronta(g, a).peca
    [x] = gt.do_conjunto(c)
    assert x.ponta == int(ao_contrario)
    [f] = x.faixas
    import numpy as np
    es, _eu, ev = (np.array(v) for v in c.origem[1:])
    fora = es if ao_contrario else -es
    ponta = np.array(c.ponto((c.s0, c.s1)[x.ponta], 0.0, 0.0))
    direita = np.cross(fora, ev)                             # quem olha a geratriz de cima por fora, com a ponta para cima
    distancias = []
    for u, y in f.curva:
        ang = u / RO - math.pi
        n = math.cos(ang) * ev + math.sin(ang) * direita
        eixo_da_parede = [ponta + n * r + (y - x.altura) * fora for r in np.linspace(RI, RO, 5)]
        distancias.append(min(math.hypot(q[1], q[2] - 10000.0) for q in eixo_da_parede))
    assert distancias == pytest.approx([R] * len(distancias), abs=0.02)


def test_tubo_quadrado_sai_por_faces(g):  # noqa: F811
    grande, a = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (22.0, 0.0, 10.0), (22.0, 3.0, 10.0), "TQ 90 × 2,65")
    fazer(g, lgm.ENCONTRO, a, grande)
    [x] = gt.do_conjunto(pronta(g, a).peca)
    assert [q.x1 - q.x0 for q in x.faixas] == pytest.approx([90.0] * 4)
    assert [q.geratrizes[0][2] for q in x.faixas] == [gt.FRENTE, gt.CIMA, gt.TRAS, gt.BAIXO]
    # a face de cima é reta e a da frente traz o arco: a parede de dentro toca a 45 − 2,65 do eixo; no meio, em R
    cima, frente = x.faixas[1], x.faixas[0]
    assert max(y for _x, y in cima.curva) == pytest.approx(min(y for _x, y in cima.curva)) == pytest.approx(x.altura)
    assert y_em(frente, frente.x0 + 45.0) == pytest.approx(x.altura - (R - math.sqrt(R ** 2 - 42.35 ** 2)), abs=0.01)


def test_reto_ou_perfil_aberto_nao_tem_gabarito(g):  # noqa: F811
    a, b = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (30.0, 0.0, 10.0), (30.0, 3.0, 10.0), "W 200 × 26,6")
    assert gt.do_conjunto(pronta(g, a).peca) == gt.do_conjunto(pronta(g, b).peca) == []


def test_dxf_em_tamanho_real(g, tmp_path):  # noqa: F811
    import ezdxf

    from estructo.aplicacoes import exportar_cnc as ec
    grande, a = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (22.0, 0.0, 10.0), (22.0, 3.0, 10.0), PEQUENO)
    fazer(g, lgm.ENCONTRO, a, grande)
    linha = next(x for x in ec.linhas(g.e) if x.gabaritos)
    assert linha.peca is None and linha.sai
    r = ec.gravar([linha], tmp_path, (ec.NC, ec.DXF))
    [alvo] = r.arquivos
    assert alvo.parent.name == "DXF gabaritos"
    doc = ezdxf.readfile(alvo)
    assert doc.units == ezdxf.units.MM
    [papel] = [q for q in doc.modelspace() if q.dxftype() == "LWPOLYLINE"]
    xs, ys = zip(*[p[:2] for p in papel.get_points()])
    assert max(xs) - min(xs) == pytest.approx(2 * math.pi * RO, abs=1e-6)
    assert max(ys) - min(ys) == pytest.approx(linha.gabaritos[0].altura)
    assert ec.gravar([linha], tmp_path, (ec.NC,)).arquivos == []


def test_na_prancha_so_quando_se_pede(g):  # noqa: F811
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_escala as ms
    grande, a = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (22.0, 0.0, 10.0), (22.0, 3.0, 10.0), PEQUENO)
    fazer(g, lgm.ENCONTRO, a, grande)
    [item] = [x for x in md.inventario(md.montar(g.e)) if x.grupo == md.GRUPO_GABARITOS]
    todos, _a = md.documentos(g.e)
    assert item.nome not in {d.nome for d in todos}
    com, _a = md.documentos(g.e, (), md.Escolha(desenhos=frozenset({item.nome}), inteira=True))
    assert {d.nome for d in com} == {d.nome for d in todos} | {item.nome}
    doc = next(d for d in com if d.nome == item.nome)
    assert doc.escala == 1 and not ms.tem_escala(doc)
    linhas = [o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) > 50]
    assert max(x for x, _y in linhas[0]) - min(x for x, _y in linhas[0]) == pytest.approx(2 * math.pi * RO / 1000, abs=1e-6)      # 1:1
    # já na prancha, o gabarito acompanha o modelo na próxima geração
    g.e.documentos.append(doc)
    assert item.nome in {d.nome for d in md.documentos(g.e)[0]}


def test_nas_janelas(g):  # noqa: F811
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    _app = QApplication.instance() or QApplication([])
    grande, a = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", (22.0, 0.0, 10.0), (22.0, 3.0, 10.0), PEQUENO)
    fazer(g, lgm.ENCONTRO, a, grande)
    escolha = EscolhaMetalica(g.e, md.montar(g.e), ())
    [nome] = [x.nome for x in escolha.itens if x.grupo == md.GRUPO_GABARITOS]
    assert escolha.escolha() is None and nome not in escolha.nomes()
    escolha._marcar(lambda _g, _c: True)
    pedido = escolha.escolha()
    assert pedido.inteira and pedido.desenhos == {nome}
    janela = JanelaExportarCNC(g.projeto, g.e)
    janela.marcar(lambda x: bool(x.gabaritos))
    [x] = janela.escolhidas()
    assert x.peca is None and janela.contagem.text().startswith("1 peças, 1 arquivos")
    janela.faces.mostrar(None, "", x.gabaritos)
    assert not janela.faces.grab().isNull()
