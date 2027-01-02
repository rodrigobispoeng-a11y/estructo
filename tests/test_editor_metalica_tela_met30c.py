"""MET.30c na tela: arrastar as tags pelo texto, os botões de tag e de solda e a janela da tag que lê da peça.

Oráculo: a ch1 é 220 × 400 × 12,5 (`capturar_met25.montar`)."""
from __future__ import annotations

import copy

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF  # noqa: E402

from estructo.aplicacoes import metalica_desenho as md  # noqa: E402
from estructo.aplicacoes import metalica_editor as me  # noqa: E402
from estructo.desenho import cotas_metalica as cm  # noqa: E402
from estructo.desenho import ferramentas_documento as fd  # noqa: E402
from estructo.desenho import ferramentas_metalica as fm  # noqa: E402
from estructo.desenho import simbolos_metalica as sm  # noqa: E402

M = fm.PREFIXO


@pytest.fixture(scope="module")
def pilar():
    from tools.bench.capturar_met25 import montar
    p, e, _h, _v = montar()
    return next(d for d in md.documentos(e, p.criterios)[0] if d.nome == "PM.3")


@pytest.fixture
def w(qtbot, pilar):
    from estructo_ui.folha.editor_documento import janela_do_documento
    w = janela_do_documento(copy.deepcopy(pilar))
    qtbot.addWidget(w)
    w.resize(1500, 900)
    w.show()
    w.vista.enquadrar()
    w.vista.snaps_ligados = set()
    return w


def _peca(doc, marca="ch1"):
    return max((x["caixa"] for x in doc.aplicacao["pecas_no_desenho"] if x["marca"] == marca), key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))


def _no_pixel(v, q) -> QPointF:
    return QPointF(v.canvas.mapFromScene(QPointF(*q)))


def _arrastar(v, de, para) -> None:
    v.clique_esquerdo(_no_pixel(v, de))
    v.mover_cursor(_no_pixel(v, para))
    v.soltar_esquerdo(_no_pixel(v, para))


def _meio_do_texto(doc, d):
    x0, y0, x1, y1 = me.caixa_da_marca(d, doc.escala / 1000.0)
    return (x0 + x1) / 2, (y0 + y1) / 2


def _fazer(w, botao, *pontos):
    antes = {o.id for o in w.vista.doc.objetos}
    from estructo_ui.folha.editor_metalica import FERRAMENTAS
    assert w.usar(FERRAMENTAS[botao])
    for q in pontos:
        w.vista.clicar_ponto(q)
    w.vista.ativar_selecionar()
    return [o for o in w.vista.doc.objetos if o.id not in antes]


def _folga(v) -> float:
    return 3.0 * abs(v._modelo_no_pixel(1.0, 0.0)[0] - v._modelo_no_pixel(0.0, 0.0)[0])


def test_tag_da_folha_se_arrasta_pelo_texto(w):
    v, doc = w.vista, w.vista.doc
    texto = next(o for o in doc.objetos if o.conjunto.startswith(cm.MARCA) and o.anotacao is not None and o.anotacao.texto == "ch1" and fm.marca_editavel(doc, o.id))
    alvo, lugar = fm.pontos_da_chamada(doc, texto.id)[:2]
    centro = _meio_do_texto(doc, fm.chamada_de(doc, texto.id)[0].anotacao)
    _arrastar(v, centro, (centro[0] + 0.4, centro[1] + 0.3))
    assert len(v.selecionados) == 1
    d = next(o for o in v.doc.objetos if o.id == v.selecionados[0]).anotacao
    assert d.tipo == "Marca" and d.texto == "ch1" and d.pontos[0] == pytest.approx(alvo)
    assert d.pontos[1] == pytest.approx((lugar[0] + 0.4, lugar[1] + 0.3), abs=_folga(v))             # anda o que o cursor andou, sem pulo
    centro = _meio_do_texto(v.doc, d)
    _arrastar(v, centro, (centro[0] - 0.1, centro[1]))                                              # e de novo, em seguida
    assert next(o for o in v.doc.objetos if o.id == v.selecionados[0]).anotacao.pontos[1] == pytest.approx((lugar[0] + 0.3, lugar[1] + 0.3), abs=2 * _folga(v))
    v.desfazer()
    v.desfazer()
    assert any(o.id == texto.id for o in v.doc.objetos)


def test_clique_no_texto_so_escolhe_e_os_grips_continuam(w):
    v, c = w.vista, _peca(w.vista.doc)
    o = _fazer(w, "tag_espessura", ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (c[2] + 0.4, c[3] + 0.3))[0]
    centro = _meio_do_texto(v.doc, o.anotacao)
    v.clique_esquerdo(_no_pixel(v, centro))
    v.soltar_esquerdo(_no_pixel(v, centro))
    assert v.selecionados == [o.id] and v._arrasto_vertice is None and not v._grip_preso and len(v.grips_vertice) == 3
    a = o.anotacao.pontos
    meio = ((a[0][0] + a[1][0]) / 2, (a[0][1] + a[1][1]) / 2)
    _arrastar(v, meio, (meio[0], meio[1] + 0.3))                                                    # o grip do meio dobra a linha
    assert len(sm.dobras(next(x for x in v.doc.objetos if x.id == o.id).anotacao)) == 1
    assert {"Endireitar linha", "Adicionar seta"} <= {t for t, _f in v.acoes_de_contexto(o.id)}
    w.acao_pedida("endireitar", o.id)
    assert not sm.dobras(next(x for x in v.doc.objetos if x.id == o.id).anotacao)


def test_botoes_de_tag_e_de_solda_sem_janela(w):
    c = _peca(w.vista.doc)
    dentro, fora = ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (c[2] + 0.4, c[3] + 0.3)
    assert _fazer(w, "tag_dimensao", dentro, fora)[0].anotacao.texto == "220 × 400 × 12,5"
    w.ultima_solda = sm.solda(sm.lado("Filete", tamanho="9"))
    s = _fazer(w, "solda_dois_lados", (30.0, 30.0), (30.2, 30.1))[0]
    assert s.anotacao.conteudo["acima"]["tamanho"] == s.anotacao.conteudo["abaixo"]["tamanho"] == "9"
    w.acao_pedida("Adicionar seta", s.id)
    w.vista.clicar_ponto((30.1, 29.9))
    assert sm.setas(next(o for o in w.vista.doc.objetos if o.id == s.id).anotacao) == 2
    w.perguntar_solda = lambda espec, altura, inserir: (sm.solda(sm.lado("Chanfro em V")), 2.5)
    assert w.abrir_propriedades(s.id)                                                               # trocar a solda não perde a seta
    d = next(o for o in w.vista.doc.objetos if o.id == s.id).anotacao
    assert sm.setas(d) == 2 and d.conteudo["abaixo"]["tipo"] == "Chanfro em V"


def test_janela_da_tag_mostra_os_campos_e_aceita_texto_livre(w):
    c = _peca(w.vista.doc)
    o = _fazer(w, "tag_espessura", ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2), (c[2] + 0.4, c[3] + 0.3))[0]
    visto = {}

    def janela(titulo, texto, moldura, altura, campos=(), *_resto):
        visto.update(texto=texto, campos=dict(campos))
        return {"texto": "<marca> #<espessura>", "moldura": "Retangular", "altura": 3.0}
    w.perguntar_marca = janela
    assert w.abrir_propriedades(o.id) and visto["texto"] == "e = <espessura>" and {"Espessura", "Dimensão", "Aço"} <= set(visto["campos"])
    d = next(x for x in w.vista.doc.objetos if x.id == o.id).anotacao
    assert d.texto == "ch1 #12,5" and d.conteudo["modelo"] == "<marca> #<espessura>" and d.conteudo["moldura"] == "Retangular"
    w.perguntar_marca = lambda *_a: {"texto": "SÓ TEXTO", "moldura": "Linha", "altura": 2.0}
    assert w.abrir_propriedades(o.id)
    d = next(x for x in w.vista.doc.objetos if x.id == o.id).anotacao
    assert d.texto == "SÓ TEXTO" and "modelo" not in d.conteudo


def test_todo_botao_tem_ferramenta_e_a_aba_de_tags_vem_logo_depois_das_cotas(w):
    from estructo_ui.folha.editor_metalica import FERRAMENTAS
    from estructo_ui.ribbon import Ribbon
    abas = w.findChild(Ribbon)
    assert [abas.tabText(k) for k in range(2)] == ["Cotas e vistas", "Tags e solda"]
    assert all(n in fd.FERRAMENTAS for n in FERRAMENTAS.values())
