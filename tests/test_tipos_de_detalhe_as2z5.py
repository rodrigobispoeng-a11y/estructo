"""AS.2z5: o detalhe da base em quatro quadrantes, as ondas das telhas nas vistas dos fechamentos e a escolha dos tipos de detalhe no «Gerar detalhamento»
(Eng. Rodrigo, 01/01/2027). Oráculos à mão."""
import numpy as np
import pytest

from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_telhamento as mt
from estructo.desenho import documento as dd
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import produtos_fechamento as pr
from tests.test_aberturas_met20h import JANELA
from tests.test_calha_as9m import _com_calha
from tests.test_fabricacao_metalica_met22 import galpao
from tests.test_fechamentos_as9a import _parede
from tests.test_prancha_telhamento_as9b import _docs, _textos


def _produto(nome):
    return next(p for p in pr.PRODUTOS.values() if p.nome == nome)


# --- ondas ----------------------------------------------------------------------------------------------------------
def test_dobras_da_trapezoidal():
    """40/980: cinco ondas de 196 mm, com 40 mm no alto e rampas de 40. A primeira: pé em 98 − 60 = 38, alto de 78 a 118 e pé em 158 mm."""
    p = _produto("Trapezoidal 40/980")
    x = mt.dobras_da_onda(p, 20)                             # a rampa dá 2 mm no papel
    assert len(x) == 20 and x[:4] == pytest.approx([0.038, 0.078, 0.118, 0.158]) and x[4] == pytest.approx(0.234)
    assert {round(q[0], 6) for q in p.secao(p.variantes[0])} >= set(x)           # os mesmos pontos do corte
    assert mt.dobras_da_onda(p, 50)[:3] == pytest.approx([0.078, 0.118, 0.274])  # a rampa dá 0,8 mm: só as bordas da onda alta
    assert mt.dobras_da_onda(p, 100)[:2] == pytest.approx([0.098, 0.294])        # o alto dá 0,4 mm: o meio dele


def test_dobras_da_ondulada_e_da_lisa():
    """17/980: 13 ondas de 75,385 mm; o baixo a cada onda e o alto no meio delas. A placa lisa não tem linha."""
    x = mt.dobras_da_onda(_produto("Ondulada 17/980"), 20)
    assert len(x) == 25 and x[:3] == pytest.approx([0.98 / 26, 0.98 / 13, 3 * 0.98 / 26])
    assert mt.dobras_da_onda(_produto("Placa cimentícia 1,20 × 2,40 m"), 20) == []


def test_ondas_param_no_vao_e_nos_textos():
    """Na vista da parede, as linhas correm de baixo para cima e não entram na janela nem nas marcas das chapas."""
    p, e, _f, _telha = _parede(aberturas=((JANELA, {}),))
    doc = _docs(p, e)["Fechamento da parede - TP1"]
    [nivel] = [n.numero for n in doc.niveis if n.nome.startswith("Ondas das telhas")]
    ondas = [o.primitiva.pontos for o in doc.objetos if o.nivel == nivel]
    assert len(ondas) > 100 and all(a[0] == pytest.approx(b[0]) for a, b in ondas)
    # a janela vai de y = 1,50 a 3,50 m e de z = 1,60 a 2,60 m; de fora, a parede em x = 0 tem o +y à esquerda
    na_faixa = [sorted((a[1], b[1])) for a, b in ondas if -3.5 < a[0] < -1.5]
    assert all(z1 <= 1.6 + 1e-6 or z0 >= 2.6 - 1e-6 for z0, z1 in na_faixa)
    assert sum(z1 == pytest.approx(1.6) for _z0, z1 in na_faixa) > 10 < sum(z0 == pytest.approx(2.6) for z0, _z1 in na_faixa)
    for o in doc.objetos:                                    # nenhuma linha passa pelo meio de uma marca em pé
        x = o.anotacao
        if x is not None and x.tipo == "Texto" and x.texto.startswith(("TP1-", "2× TP1-")) and abs(x.angulo) > 1.0:
            (px, py), *_ = x.pontos
            assert not [1 for a, b in ondas if abs(a[0] - px) < 0.01 and min(a[1], b[1]) < py - 0.01 and max(a[1], b[1]) > py + 0.01]


# --- base -----------------------------------------------------------------------------------------------------------
def test_a_elevacao_e_a_planta_mostram_a_mesma_direita():
    """Base com x para o sul e y para o leste; a elevação é a vista de lado da base girada, com o x da planta na horizontal. O ponto do mundo é o mesmo."""
    b = mb.Base.__new__(mb.Base)
    b.__dict__.update({c: [] for c in mb.Base.__dataclass_fields__} | dict(x=np.array([0.0, -1.0, 0.0]), y=np.array([1.0, 0.0, 0.0]), numero=1))
    b.chapas, b.bloco = [([(-100.0, -50.0), (100.0, -50.0), (100.0, 50.0), (-100.0, 50.0)], 0.0, 19.0)], [(30.0, 70.0)]
    b.porcas, b.chumbadores = [], [(np.array([[10.0, 20.0, 5.0]]), 25.0, "1")]
    g = mb.de_frente(b)
    for (a, c), (a1, c1) in [(b.bloco[0], g.bloco[0]), ((10.0, 20.0), g.chumbadores[0][0][0][:2])]:
        assert a * b.x + c * b.y == pytest.approx(a1 * g.x + c1 * g.y)
        assert c1 == a                                       # a horizontal da elevação é o x da planta
    assert g.chapas[0][1:] == (0.0, 19.0) and np.cross(g.x, g.y)[2] == pytest.approx(np.cross(b.x, b.y)[2])


def test_base_em_quatro_quadrantes():
    """A planta e a perspectiva em cima, a elevação e a lateral embaixo, o título no pé à esquerda."""
    p, e = galpao()
    doc = _docs(p, e)["Base 01"]
    textos = _textos(doc)
    assert any(t.startswith("DETALHE BASE 01") for t in textos) and not any(t.startswith("VISTA") for t in textos)
    pontos = np.array([((c[0] + c[2]) / 2, (c[1] + c[3]) / 2) for o in doc.objetos if (c := dd.caixa_objeto(o)) is not None])
    titulo = next(o.anotacao.pontos[0] for o in doc.objetos if o.anotacao is not None and (o.anotacao.texto or "").startswith("DETALHE BASE"))
    meio = (pontos.min(0) + pontos.max(0)) / 2
    assert titulo[0] - pontos[:, 0].min() < 0.05 * np.ptp(pontos[:, 0]) + 0.02 and titulo[1] < meio[1]
    for lado_x in (-1, 1):
        for lado_y in (-1, 1):
            assert ((pontos[:, 0] - meio[0]) * lado_x > 0)[(pontos[:, 1] - meio[1]) * lado_y > 0].sum() > 10


# --- tipos de detalhe -----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def obra_com_calha():
    p, e, telha, _pag = _com_calha(parede=True)
    return p, e, telha


def test_cada_desenho_tem_o_seu_tipo(obra_com_calha):
    p, e, telha = obra_com_calha
    tipos = {x.nome: md.tipo_de_detalhe(x) for x in md.inventario(md.montar(e, p.criterios))}
    assert set(tipos.values()) <= set(md.TIPOS)
    assert tipos[f"Planta de telhamento - {telha.nome}"] == tipos[f"Detalhes do telhamento - {telha.nome}"] == md.DE_TELHAS
    assert tipos[f"Detalhes das calhas - {telha.nome}"] == md.DE_CALHAS
    parede = next(c for c in e.conjuntos_metalicos if c.tipo == cj.REVESTIR)
    assert tipos[f"Fechamento da parede - {parede.nome}"] == tipos[f"Detalhes do telhamento - {parede.nome}"] == md.DE_PAREDES
    assert (tipos["Perspectiva da estrutura"], tipos["Plantas de montagem"], tipos["Elevações dos eixos"], tipos["Lista de material"]) == (
        md.DE_PERSPECTIVAS, md.DE_PLANTAS, md.DE_ELEVACOES, md.DE_LISTAS)


def test_sem_as_calhas_sai_so_o_desenho_delas(obra_com_calha):
    """Desmarcar as calhas tira o desenho dos cortes delas e deixa os outros como estavam."""
    p, e, telha = obra_com_calha
    itens = md.inventario(md.montar(e, p.criterios))
    todos = {d.nome for d in md.documentos(e, p.criterios)[0]}
    sem = {d.nome for d in md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset(x.nome for x in itens if md.tipo_de_detalhe(x) != md.DE_CALHAS)))[0]}
    assert todos - sem == {f"Detalhes das calhas - {telha.nome}"} and sem <= todos


def test_caixas_na_janela(qtbot, obra_com_calha):
    pytest.importorskip("PySide6")
    from PySide6.QtCore import Qt

    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    p, e, telha = obra_com_calha
    w = EscolhaMetalica(e, md.montar(e, p.criterios), p.criterios_pranchas)
    qtbot.addWidget(w)
    assert w.escolha() is None and all(c.isChecked() for c in w.tipos.values())
    assert {md.DE_CALHAS, md.DE_PAREDES, md.DE_TELHAS} <= set(w.tipos) and md.DE_STEEL_DECK not in w.tipos      # só os que a obra tem
    w.tipos[md.DE_CALHAS].click()
    assert w.nomes() == frozenset(x.nome for x in w.itens) - {f"Detalhes das calhas - {telha.nome}"}
    assert w.tipos[md.DE_CALHAS].checkState() == Qt.CheckState.Unchecked and w.tipos[md.DE_TELHAS].isChecked()
    # um desenho desmarcado na árvore deixa a caixa do tipo pela metade; o clique nela marca o tipo inteiro
    item = next(i for i in w.folhas_da_arvore if i.text(0).startswith("Planta de telhamento"))
    item.setCheckState(0, Qt.CheckState.Unchecked)
    assert w.tipos[md.DE_TELHAS].checkState() == Qt.CheckState.PartiallyChecked
    w.tipos[md.DE_TELHAS].click()
    w.tipos[md.DE_CALHAS].click()
    assert w.escolha() is None


def test_atualizar_folhas_nao_perde_os_cortes_das_calhas(monkeypatch):
    """A obra parcial detalhada antes do AS.2z5 tem os cortes das calhas no desenho do telhamento. Ao atualizar as folhas, eles vão para o desenho delas,
    com aviso."""
    from estructo.desenho import etapas_detalhamento as etapas
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cm
    p, e, telha, _pag = _com_calha()
    nome, das_calhas = f"Detalhes do telhamento - {telha.nome}", f"Detalhes das calhas - {telha.nome}"
    with monkeypatch.context() as antes:                     # como era: todos os cortes num desenho só
        antes.setattr(mt.Corte, "da_calha", False)
        cm.aplicar(e, etapas.estrutura_metalica(p, e, md.Escolha(desenhos=frozenset({nome}))).diferenca)
    assert [d.nome for d in e.documentos] == [nome] and any("CALHA" in t for t in _textos(e.documentos[0]) if t.startswith("CORTE "))
    e.documentos[0].verificacao = vf.VERIFICADA              # o verificado à mão não é refeito e continua com os cortes: nada a criar
    r = etapas.estrutura_metalica_nas_folhas(p, e)
    assert not any(a.startswith(das_calhas) for a in r.avisos) and not r.diferenca.criados
    e.documentos[0].verificacao = vf.GERADA
    r = etapas.estrutura_metalica_nas_folhas(p, e)
    cm.aplicar(e, r.diferenca)
    docs = {d.nome: d for d in e.documentos}
    assert set(docs) == {nome, das_calhas} and sum(a.startswith(das_calhas) for a in r.avisos) == 1
    assert not any("CALHA" in t for t in _textos(docs[nome]) if t.startswith("CORTE ")) and any("BEIRAL COM CALHA" in t for t in _textos(docs[das_calhas]))
    r = etapas.estrutura_metalica_nas_folhas(p, e)           # da segunda vez não há o que avisar
    assert not any(a.startswith(das_calhas) for a in r.avisos)
