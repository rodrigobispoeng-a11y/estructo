"""Tag viva (CD.4, fila do HANDOFF «Chamada de detalhe ampliado»; pedido do Eng. Rodrigo de 04/12/2026: «a descrição
acompanha o elemento ou o ferro quando o modelo muda»).

Oráculos à mão (o modelo e os ferros de `test_tag_inteligente_05_12`):
- V1 com a seção padrão 14 × 40 cm → «V1» / «14/40»; com h = 0,50 m a planta escreve «14/50», então a tag vira
  «V1» / «14/50»; desfazer volta a «V1» / «14/40».
- P1 com o lance 20 × 40 cm → «P1» / «20/40»; lance do Tipo com b = 0,25 m → «P1» / «25/40».
- N1 reto de (0,5; 0,5) a (3,5; 0,5), ø 10: 2 barras → «2 N1 ø 10 C=300»; 3 barras → «3 N1 ø 10 C=300»; 4 barras →
  «4 N1 ø 10 C=300». Com a quebra do engenheiro «2 N1 ø 10» / «C=300» (5 palavras, quebra depois da 4ª), o texto
  novo tem 5 palavras e quebra no mesmo lugar: «3 N1 ø 10» / «C=300».
- `com_quebras`: «A B» / «C» com «X Y Z» → «X Y» / «Z»; com «X Y» (2 palavras ≠ 3) → «X Y» como veio.
"""
from __future__ import annotations

import copy

import pytest

from estructo.desenho import chamada_detalhe as ch
from estructo.desenho import comandos_documento as cdoc
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import folha as fl
from estructo.desenho import tag_inteligente as ti
from estructo.modelo import comandos as cm
from tests.test_tag_inteligente_05_12 import _doc_ferro, _modelo, _planta, _projeto


def test_com_quebras_e_vinculo_depois_de_editar():
    assert ti.com_quebras("A B\nC", "X Y Z") == "X Y\nZ"
    assert ti.com_quebras("A B\nC", "X Y") == "X Y"
    assert ti.com_quebras("A B C", "X\nY Z") == "X Y Z"          # o engenheiro juntou as linhas: fica junto
    from estructo.modelo.elementos import DesenhoPlanta
    an = DesenhoPlanta("Chamada", texto="V1\n14/40", vinculo=ti.vinculo_elemento("v", "p"))
    assert ti.vinculo_depois_de_editar(an, "V1 14/40") == an.vinculo           # só juntou as linhas
    assert ti.vinculo_depois_de_editar(an, "V1 (VER NOTA)") == ""              # palavras novas: texto fixo


def _tag(doc, ponto, onde, edificio=None):
    f = fd.nova(ti.NOME, edificio=edificio)
    f.clicar(doc, [], ponto)
    dif = f.clicar(doc, [], onde)
    cdoc.aplicar(doc, dif)
    return dif.criados[0].objeto.id


def _texto(doc, ident):
    return next(o for o in doc.objetos if o.id == ident).anotacao.texto


def test_tag_da_planta_acompanha_a_viga_e_volta_no_desfazer():
    e, tipo = _modelo()
    planta = _planta(tipo.id)
    tag = _tag(planta, (1.5, 0.0), (2.5, -1.0), e)
    assert next(o for o in planta.objetos if o.id == tag).anotacao.vinculo.startswith("elemento|")
    ed, hist, _v = _projeto(planta, e)
    doc = next(d for d in ed.documentos if d.id == planta.id)
    v1 = next(x for x in tipo.vigas if x.nome == "V1")
    revisao = doc.revisao
    dif = hist.executar(cm.alterar(ed, v1.id, h=0.50))
    assert _texto(doc, tag) == "V1\n14/50"
    assert any(x.id == doc.id for x in dif.alterados) and doc.revisao != revisao      # a folha refaz o desenho
    hist.desfazer()
    assert _texto(doc, tag) == "V1\n14/40" and v1.h == pytest.approx(0.40)
    hist.refazer()
    assert _texto(doc, tag) == "V1\n14/50"


def test_tag_do_ampliado_acompanha_o_pilar():
    e, tipo = _modelo()
    planta = _planta(tipo.id)
    ed, hist, v = _projeto(planta, e)
    hist.executar(ch.criar_chamada(ed, v.id, (-0.5, -0.5, 2.0, 1.0)))
    amp = copy.deepcopy(ed.documentos[-1])
    tag = _tag(amp, (0.0, 0.0), (1.0, 0.6), ed)
    hist.executar(cm.alterar(ed, amp.id, objetos=amp.objetos))
    assert _texto(ed.documentos[-1], tag) == "P1\n20/40"
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    lances = copy.deepcopy(p1.lances)
    for lance in lances:
        lance.b = 0.25
    hist.executar(cm.alterar(ed, p1.id, lances=lances))
    assert _texto(ed.documentos[-1], tag) == "P1\n25/40"


def test_tag_do_ampliado_acompanha_o_ferro_do_original_com_a_quebra():
    doc = _doc_ferro()
    ed, hist, v = _projeto(doc)
    hist.executar(ch.criar_chamada(ed, v.id, (1.0, 0.0, 3.0, 1.0)))
    amp = copy.deepcopy(ed.documentos[-1])
    tag = _tag(amp, (2.0, 0.52), (2.5, 1.5), ed)
    o = next(x for x in amp.objetos if x.id == tag)
    assert o.anotacao.vinculo.startswith(f"ferro|{doc.id}|")
    o.anotacao.texto = "2 N1 ø 10\nC=300"                     # a quebra do duplo clique
    hist.executar(cm.alterar(ed, amp.id, objetos=amp.objetos))
    original = next(d for d in ed.documentos if d.id == doc.id)
    objetos = copy.deepcopy(original.objetos)
    next(x for x in objetos if x.ferro is not None).ferro.quantidade = 3
    hist.executar(cm.alterar(ed, original.id, objetos=objetos))
    assert _texto(ed.documentos[-1], tag) == "3 N1 ø 10\nC=300"


def test_tag_do_ferro_no_editor_acompanha_e_desfaz_junto():
    doc = _doc_ferro()
    tag = _tag(doc, (2.0, 0.52), (2.5, 1.5))
    hist = cdoc.HistoricoDocumento(doc)
    n1 = next(o for o in doc.objetos if o.ferro is not None)
    depois = copy.deepcopy(n1)
    depois.ferro.quantidade = 4
    dif = cdoc.DiferencaDocumento("Editar ferro", doc.id, alterados=(
        cdoc.EntradaDocumento(n1.id, antes=copy.deepcopy(n1), depois=depois),))
    assert hist.executar(dif)
    assert _texto(doc, tag) == "4 N1 ø 10 C=300"
    hist.desfazer()
    assert _texto(doc, tag) == "2 N1 ø 10 C=300"
    # a «Tag do ferro» antiga também é viva
    f = fd.nova("Tag do ferro")
    f.clicar(doc, [], (2.0, 0.52))
    criada = f.clicar(doc, [], (1.0, 1.5))
    assert criada.criados[0].objeto.anotacao.vinculo == ti.vinculo_ferro(doc.id, n1.id, 1)


def test_editar_as_palavras_solta_a_tag_e_quebrar_nao():
    doc = _doc_ferro()
    tag = _tag(doc, (2.0, 0.52), (2.5, 1.5))
    hist = cdoc.HistoricoDocumento(doc)
    hist.executar(cdoc.editar_anotacao(doc, tag, texto="2 N1 ø 10\nC=300"))
    assert next(o for o in doc.objetos if o.id == tag).anotacao.vinculo
    hist.executar(cdoc.editar_anotacao(doc, tag, texto="N1 (VER NOTA)"))
    assert next(o for o in doc.objetos if o.id == tag).anotacao.vinculo == ""
    n1 = next(o for o in doc.objetos if o.ferro is not None)
    depois = copy.deepcopy(n1)
    depois.ferro.quantidade = 4
    hist.executar(cdoc.DiferencaDocumento("Editar ferro", doc.id, alterados=(
        cdoc.EntradaDocumento(n1.id, antes=copy.deepcopy(n1), depois=depois),)))
    assert _texto(doc, tag) == "N1 (VER NOTA)"                 # texto do engenheiro não muda mais


def test_tag_do_modelador_acompanha_o_pilar():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.elementos import DesenhoPlanta
    e, tipo = _modelo()
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, e)
    hist = cm.Historico(projeto)
    r = ti.elemento_na_planta(ed, tipo.id, (0.0, 0.0))
    d = DesenhoPlanta("Chamada", "CH1", pontos=[r.ponta, (1.0, 1.0)], texto=r.texto, estilo="tag", vinculo=r.vinculo)
    hist.executar(cm.criar(ed, d, tipo.id))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    lances = copy.deepcopy(p1.lances)
    for lance in lances:
        lance.b = 0.25
    hist.executar(cm.alterar(ed, p1.id, lances=lances))
    assert tipo.desenhos[-1].texto == "P1\n25/40"
    hist.desfazer()
    assert tipo.desenhos[-1].texto == "P1\n20/40"
    # o texto trocado à mão solta (cm.alterar)
    hist.executar(cm.alterar(ed, d.id, texto="PILAR DE CANTO"))
    assert tipo.desenhos[-1].vinculo == ""


def test_editor_abre_com_a_descricao_atual(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    e, tipo = _modelo()
    planta = _planta(tipo.id)
    tag = _tag(planta, (1.5, 0.0), (2.5, -1.0), e)
    ed, _hist, _v = _projeto(planta, e)
    next(x for x in tipo.vigas if x.nome == "V1").h = 0.60      # mudança fora do histórico (ex.: arquivo antigo)
    doc = next(d for d in ed.documentos if d.id == planta.id)
    j = JanelaDocumentoProjeto(doc, None, None, ed)
    qtbot.addWidget(j)
    assert _texto(j.vista.doc, tag) == "V1\n14/60"


def test_tag_viva_de_documento_guardado_sem_montar(tmp_path):
    """Item 7 do 3º ranking de desempenho (13/12/2026): depois de abrir o arquivo, os documentos ficam guardados sem
    montar (M10). O comando que muda a V1 monta só o documento com a tag dela e a tag fica como no caminho de sempre
    (oráculo à mão do topo: «V1» / «14/50»); o documento sem tag dela continua sem montar."""
    from estructo.modelo import arquivo
    from estructo.modelo.documentos_sob_demanda import Pendente, itens_crus
    e, tipo = _modelo()
    planta = _planta(tipo.id)
    tag = _tag(planta, (1.5, 0.0), (2.5, -1.0), e)
    ed, hist, _v = _projeto(planta, e)
    outro = copy.deepcopy(planta)
    outro.id, outro.objetos = "sem-tag", [o for o in outro.objetos if o.id != tag]
    hist.executar(fl.documento_no_projeto(ed, outro))
    caminho = arquivo.salvar(hist.projeto, tmp_path / "tag.estr")
    projeto = arquivo.abrir(caminho)
    ed2 = projeto.edificios[0]
    assert all(type(x) is Pendente for x in itens_crus(ed2.documentos))
    hist2 = cm.Historico(projeto)
    v1 = next(x for p in ed2.pavimentos for x in p.vigas if x.nome == "V1")
    hist2.executar(cm.alterar(ed2, v1.id, h=0.50))
    crus = {x.id: x for x in itens_crus(ed2.documentos)}
    assert type(crus["sem-tag"]) is Pendente
    assert type(crus[planta.id]) is not Pendente and _texto(crus[planta.id], tag) == "V1\n14/50"
    hist2.desfazer()
    assert _texto(next(d for d in itens_crus(ed2.documentos) if d.id == planta.id), tag) == "V1\n14/40"
