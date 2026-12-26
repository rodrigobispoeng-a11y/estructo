"""Tag viva também na vista 3D (fila CD do HANDOFF «Chamada de detalhe ampliado», 05/12/2026; pedido do Eng. Rodrigo
de 04/12: «a descrição acompanha o elemento quando o modelo muda»). A tag do Detalhe BIM que ficou com a descrição
sugerida do sólido guarda o vínculo do elemento; a janela 3D troca o texto quando o modelo muda; o detalhe salvo no
modelo troca na mesma diferença do comando (textos vetoriais e o estado que reabre), numa linha (D-1101).

Oráculos à mão (o modelo de `test_tag_inteligente_05_12`): V1 com a seção padrão 14 × 40 cm → «V1 14/40»; com
h = 0,50 m a planta escreve «14/50», então a tag vira «V1 14/50»; desfazer volta a «V1 14/40». Texto livre («VIGA DE
BORDA») não tem vínculo e não muda. Na cópia do detalhe numa folha vale o mesmo, numa linha.
"""
from __future__ import annotations

import pytest

from estructo.colisao import anotacoes3d as an
from estructo.desenho import detalhe3d_folha as d3
from estructo.desenho import tag_inteligente as ti
from estructo.modelo import comandos as cm
from tests.test_tag_inteligente_05_12 import _modelo


def _projeto(e):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, e)
    return ed, cm.Historico(projeto)


def _v1(tipo):
    return next(x for x in tipo.vigas if x.nome == "V1")


def test_vinculo_do_solido_e_tags_vivas():
    e, tipo = _modelo()
    v1 = _v1(tipo)
    ident = f"{v1.id}:{tipo.id}:0:0"
    vinc = ti.vinculo_do_solido(e, ident)
    assert vinc == ti.vinculo_elemento(v1.id, tipo.id)
    assert ti.vinculo_do_solido(e, "barra-solta") == ""
    viva = an.Chamada3D("V1 14/40", (0.0, 0.0, 0.0), ident, vinculo=vinc)
    fixa = an.Chamada3D("VIGA DE BORDA", (0.0, 0.0, 0.0), ident)
    tags, mudou = ti.tags_3d_vivas(e, [viva, fixa])
    assert not mudou and tags == [viva, fixa]
    v1.h = 0.50
    tags, mudou = ti.tags_3d_vivas(e, [viva, fixa])
    assert mudou and [t.texto for t in tags] == ["V1 14/50", "VIGA DE BORDA"]


def _detalhe(e, tipo):
    v1 = _v1(tipo)
    vinc = ti.vinculo_elemento(v1.id, tipo.id)
    anot = [{"linhas": [[(0.0, 0.0), (1.0, 1.0)]], "texto": "V1 14/40", "origem": (1.0, 1.0), "angulo": 0.0,
             "vinculo": vinc},
            {"linhas": [[(0.0, 0.0), (1.0, 2.0)]], "texto": "VIGA DE BORDA", "origem": (1.0, 2.0), "angulo": 0.0}]
    estado = {"escala": 25, "tags": [{"texto": "V1 14/40", "ancora": (0, 0, 0), "elemento": v1.id, "marca": None,
                                      "posicao": (1, 1, 1), "vinculo": vinc}],
              "cotas": []}
    return d3.documento_do_detalhe(b"\xff\xd8jpeg", 100, 80, 4.0, "V1", 25, anot, estado=estado)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.nivel == d3.NIVEL_ANOTACOES]


def test_detalhe_bim_salvo_acompanha_a_viga_e_desfaz_junto():
    e, tipo = _modelo()
    ed, hist = _projeto(e)
    hist.executar(d3.salvar_no_modelo(ed, _detalhe(ed, tipo)))
    doc = d3.detalhes_bim(ed)[0]
    v1 = _v1(next(p for p in ed.pavimentos if p.id == tipo.id))
    dif = hist.executar(cm.alterar(ed, v1.id, h=0.50))
    assert any(x.id == doc.id for x in dif.alterados)
    assert _textos(doc) == ["V1 14/50", "VIGA DE BORDA"]                 # numa linha; o texto livre fica
    assert doc.aplicacao["detalhe_bim"]["tags"][0]["texto"] == "V1 14/50"   # reabre com o texto novo
    hist.desfazer()
    assert _textos(doc) == ["V1 14/40", "VIGA DE BORDA"]
    assert doc.aplicacao["detalhe_bim"]["tags"][0]["texto"] == "V1 14/40"
    # a cópia numa folha também acompanha, numa linha
    copia = d3.copia_para_folha(ed, doc.id)
    from estructo.desenho import folha as fl
    hist.executar(fl.documento_no_projeto(ed, copia))
    hist.executar(cm.alterar(ed, v1.id, h=0.60))
    assert _textos(copia)[0] == "V1 14/60"


def test_janela_3d_tag_viva(qtbot):
    """Na janela 3D: a tag inserida com a descrição sugerida acompanha o modelo; a de texto livre não."""
    from estructo_ui.vista3d.janela import JanelaVista3D
    e, tipo = _modelo()
    ed, hist = _projeto(e)
    j = JanelaVista3D(ed, tipo.id)
    qtbot.addWidget(j)
    j.resize(900, 600)
    j.show()
    j.vista.desenhar_agora()
    editor = j.editor_bim
    editor.botao_travar.setChecked(True)
    v1 = _v1(tipo)
    ident = f"{v1.id}:{tipo.id}:0:0"
    sug = j.texto_da_tag(ident)
    assert sug == "V1 14/40"
    viva = editor.inserir_tag((ident, (0.0, 0.0, 3.0), sug), 200, 200, texto=sug)
    fixa = editor.inserir_tag((ident, (0.0, 0.0, 3.0), sug), 260, 220, texto="VIGA DE BORDA")
    assert viva.vinculo and not fixa.vinculo
    dif = hist.executar(cm.alterar(ed, v1.id, h=0.50))
    j.vista.aplicar(dif)
    assert [t.texto for t in editor.tags] == ["V1 14/50", "VIGA DE BORDA"]
    assert [c.texto for c in editor.camada.chamadas] == ["V1 14/50", "VIGA DE BORDA"]
    # o documento salvo leva o vínculo nos textos vetoriais
    doc = editor.documento()
    vivas = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.vinculo]
    assert [a.texto for a in vivas] == ["V1 14/50"]
    # reabrir com o modelo mudado fora da janela: o texto atual
    estado = doc.aplicacao["detalhe_bim"]
    v1.h = 0.60
    editor.restaurar(estado, doc.id)
    assert [t.texto for t in editor.tags] == ["V1 14/60", "VIGA DE BORDA"]
