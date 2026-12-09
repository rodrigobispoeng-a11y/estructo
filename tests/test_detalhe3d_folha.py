"""Detalhe 3D na prancha ao lado do 2D (estilo «Detalhe BIM», Eng. Rodrigo, 01/12/2026). Oráculos à mão:

- vista de 4,48 m de largura: 4480/25 = 179,2 mm ≤ 180 → 1:25; 2,0 m → 2000/15 = 133 mm, 2000/10 = 200 → 1:15;
- a imagem tem a largura da vista (4,48 m) e a altura pela proporção (1500 × 600 px → 4,48 × 0,4 = 1,792 m);
- barra da escala gráfica: maior passo ≤ 40 % de 4,48 = 1,792 → 1,0 m; título «DETALHE 3D - V1» com 4 mm;
- na folha A1 dos testes P.7a com o detalhe 2D (2 × 1 m a 1:50 em (35, 554)), o 3D entra na mesma folha, sem cruzar
  nada e dentro do papel; desfazer tira o documento e a vista; a imagem sai no DXF com os mesmos bytes.
"""
from __future__ import annotations

import base64
import io

import pytest

from estructo.desenho import detalhe3d_folha as d3
from estructo.desenho import folha as fl
from estructo.desenho import perspectivas_folha as pf
from estructo.desenho import saida_folha as sf
from estructo.modelo import comandos as cm
from tests.test_folha_p7a import _doc, _projeto
from tests.test_perspectivas_folha import renderizador_falso  # noqa: F401


def _jpeg(w=1500, h=600):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (250, 250, 252)).save(buf, "JPEG")
    return buf.getvalue()


def test_escala_e_barra():
    assert d3.escala_que_cabe(4.48) == 25 and d3.escala_que_cabe(2.0) == 15
    assert d3.comprimento_da_barra(4.48) == 1.0 and d3.comprimento_da_barra(0.6) == 0.2


def test_documento_do_detalhe():
    jpeg = _jpeg()
    doc = d3.documento_do_detalhe(jpeg, 1500, 600, 4.48, "V1")
    assert doc.escala == 25 and pf.e_perspectiva(doc)
    f = pf.figuras(doc)[0]
    assert f.caixa == pytest.approx((0.0, 0.0, 4.48, 1.792))
    assert base64.b64decode(f.imagem) == jpeg
    textos = [(o.anotacao.texto, o.anotacao.altura_texto) for o in doc.objetos if o.anotacao is not None]
    assert ("DETALHE 3D - V1", 4.0) in textos
    assert ("1 m", 2.0) in [(t, a) for t, a in textos] and d3.NOTA_ESCALA in [t for t, _a in textos]
    c = fl.caixa_ocupada(doc)
    assert c[1] < 0.0 and c[3] == pytest.approx(1.792)            # título e escala abaixo da imagem
    with pytest.raises(ValueError):
        d3.documento_do_detalhe(b"", 1, 1, 1.0, "V1")


def test_enviar_ao_lado_do_2d_e_desfazer(tmp_path):
    projeto, ed, folha, hist = _projeto()
    s1 = _doc("V1")
    with pytest.raises(cm.ComandoRecusado):
        d3.enviar_detalhe_3d(ed, s1.id, _jpeg(), 1500, 600, 4.48, "V1")      # o 2D ainda não está na folha
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    antes = (len(ed.documentos), len(ed.vistas_folha))
    hist.executar(d3.enviar_detalhe_3d(ed, s1.id, _jpeg(), 1500, 600, 4.48, "V1"))
    assert (len(ed.documentos), len(ed.vistas_folha)) == (antes[0] + 1, antes[1] + 1)
    nova = ed.vistas_folha[-1]
    assert nova.folha_id == folha.id and nova.escala == 25
    assert fl.conflitos_da_folha(ed, folha) == [] and fl.fora_do_papel(ed, folha) == []
    dxf = sf.exportar_dxf(projeto, ed, folha, tmp_path / "F.dxf")
    defs = [d.dxf.filename for d in dxf.objects.query("IMAGEDEF")]
    assert any((tmp_path / n).read_bytes() == _jpeg() for n in defs if (tmp_path / n).exists())
    hist.desfazer()
    assert (len(ed.documentos), len(ed.vistas_folha)) == antes


def test_vista_do_modelo_na_folha_de_perspectivas(renderizador_falso):  # noqa: F811
    from tests.test_perspectivas_folha import CRIT_REF, _gerar
    from tests.test_perspectivas_folha import _projeto as _projeto_persp
    projeto, ed = _projeto_persp()
    with pytest.raises(cm.ComandoRecusado):                                # sem a folha de perspectivas
        d3.enviar_vista_3d(ed, _jpeg(), 1500, 600, 12.0, "Edifício")
    folha = _gerar(projeto, ed, CRIT_REF).novas[0]    # a folha G.10 (a do escritório fica sem lugar livre)
    dif = d3.enviar_vista_3d(ed, _jpeg(), 1500, 600, 12.0, "Edifício")
    cm.aplicar(ed, dif)
    nova = ed.vistas_folha[-1]
    # 12 000/75 = 160 mm ≤ 180 → tenta 1:75; a folha de perspectivas já cheia de figuras empurra para a escala
    # seguinte que tem lugar (sem passar de 60 mm de largura: 12 000/200 = 60)
    assert nova.folha_id == folha.id and nova.escala in [e for e in d3.ESCALAS if 75 <= e <= 200]
    assert fl.conflitos_da_folha(ed, folha) == []
    cm.reverter(ed, dif)


def test_anotacoes_vetoriais_e_textos_do_detalhe():
    """Tag e cota entram como linhas e textos do documento (vetoriais no PDF), com a altura impressa fixa; subtítulo
    2,5 mm e descrição 2 mm abaixo do título."""
    anot = [{"linhas": [[(0.5, 0.5), (1.0, 1.0), (1.6, 1.0)]], "texto": "5 N3 ø6,3 c/15", "origem": (1.0, 1.04),
             "angulo": 0.0},
            {"linhas": [[(0.1, 0.2), (0.1, 1.2)]], "texto": "100", "origem": (0.05, 0.6), "angulo": 1.5708}]
    doc = d3.documento_do_detalhe(_jpeg(), 1500, 600, 4.48, "V1", 25, anot, "Corte A", "Linha 1\nLinha 2", 2.5,
                                  titulo="Detalhe da viga V1")
    no_nivel = [o for o in doc.objetos if o.nivel == d3.NIVEL_ANOTACOES]
    assert len([o for o in no_nivel if o.primitiva is not None]) == 2
    textos = {o.anotacao.texto: o.anotacao for o in no_nivel if o.anotacao is not None}
    assert textos["5 N3 ø6,3 c/15"].altura_texto == 2.5 and textos["100"].angulo == pytest.approx(1.5708)
    titulo = [(o.anotacao.texto, o.anotacao.altura_texto) for o in doc.objetos
              if o.anotacao is not None and o.nivel in (d3.NIVEL_TITULO, d3.NIVEL_ESCALA)]
    assert titulo[:4] == [("DETALHE DA VIGA V1", 4.0), ("Corte A", 2.5), ("Linha 1", 2.0), ("Linha 2", 2.0)]
    assert doc.nome == "Detalhe da viga V1" and not d3.e_detalhe_bim_salvo(doc)


def test_fator_de_captura_300_dpi():
    # 4,48 m a 1:25 = 179,2 mm = 7,055 pol → 300 dpi pedem 2117 px; tela de 600 px → 3,53 → 4×
    assert d3.fator_de_captura(600, 4.48, 25) == 4
    assert d3.fator_de_captura(1500, 4.48, 25) == 3                 # nunca menos de 3×
    assert d3.fator_de_captura(100, 4.48, 10) == 8                  # nem mais de 8×
    assert d3.px_por_mm(1200, 4.8, 25) == pytest.approx(1200 / 192.0)


def test_salvo_no_modelo_vira_detalhe_tipico_e_entra_por_copia(tmp_path):
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import montagem as mt
    projeto, ed, folha, hist = _projeto()
    doc = d3.documento_do_detalhe(_jpeg(), 1500, 600, 4.48, "V1", 25, estado={"escala": 25, "descricao": "Nó"})
    hist.executar(d3.salvar_no_modelo(ed, doc))
    assert d3.detalhes_bim(ed) == [doc]
    itens = d3.como_detalhes_tipicos(ed)
    assert [(i.categoria, i.parametros, i.descricao) for i in itens] == [(d3.CATEGORIA_BIM, {"detalhe_bim": doc.id},
                                                                          "Nó")]
    r = mt.montar(ed, [folha.id])                                   # a matriz não entra sozinha na folha
    assert doc.id not in [getattr(e.objeto, "documento_id", None) for e in r.diferenca.criados]
    dif, fora = fl.adicionar_detalhes_tipicos(ed, folha.id, itens)
    hist.executar(dif)
    copia = ed.documentos[-1]
    assert copia.id != doc.id and copia.aplicacao["origem_bim"] == doc.id and not d3.e_detalhe_bim_salvo(copia)
    assert ed.vistas_folha[-1].documento_id == copia.id and d3.detalhes_bim(ed) == [doc] and fora == []
    # refazer o salvo troca o conteúdo e mantém o id
    novo = d3.documento_do_detalhe(_jpeg(), 1500, 600, 4.48, "V1b", 25, estado={"escala": 25})
    hist.executar(d3.salvar_no_modelo(ed, novo, substituir=doc.id))
    assert [d.nome for d in d3.detalhes_bim(ed)] == ["Detalhe 3D V1b"] and d3.detalhes_bim(ed)[0].id == doc.id
    # a biblioteca do escritório não grava os itens do modelo
    bib = dt.BibliotecaDetalhes()
    bib.categorias.insert(0, dt.CATEGORIA_BIM)
    bib.detalhes.extend(itens)
    dt.gravar(bib, tmp_path / "b.json")
    lida = dt.abrir(tmp_path / "b.json")
    assert lida.detalhes == [] and dt.CATEGORIA_BIM not in lida.categorias


# --- reabrir o detalhe 3D e reenviar no mesmo lugar (pedido de 05/12/2026) ------------------------------------------
def _com_2d_na_folha():
    projeto, ed, folha, hist = _projeto()
    s1 = _doc("V1")
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    return projeto, ed, folha, hist, s1


def test_enviado_guarda_o_estado_reabre_e_atualiza_no_lugar():
    """O enviado à prancha guarda o estado da janela (não vira detalhe salvo da lista); reenviado, o documento troca de
    conteúdo com o mesmo id e a vista fica no mesmo ponto de inserção; a escala nova (1:25 → 1:50) vai para a vista e
    para o nome dela; um desfazer volta tudo."""
    _p, ed, folha, hist, s1 = _com_2d_na_folha()
    estado = {"escala": 25, "titulo": "Nó P1", "contexto": "armaduras", "origem": s1.id}
    hist.executar(d3.enviar_detalhe_3d(ed, s1.id, _jpeg(), 1500, 600, 4.48, "V1", escala=25, titulo="Nó P1",
                                          estado_janela=estado))
    enviado, vista = ed.documentos[-1], ed.vistas_folha[-1]
    assert d3.detalhes_bim(ed) == [] and d3.e_reabrivel(ed, enviado.id) and not d3.e_reabrivel(ed, s1.id)
    assert d3.estado_para_reabrir(ed, enviado.id) == (estado, None, enviado.id)
    posicao, escala = vista.posicao, vista.escala
    novo_estado = dict(estado, escala=50, titulo="Nó P1 revisto")
    novo = d3.documento_do_detalhe(_jpeg(), 1500, 600, 4.48, "V1", 50, titulo="Nó P1 revisto",
                                   estado_janela=novo_estado)
    hist.executar(d3.atualizar_na_prancha(ed, enviado.id, novo))
    atual = next(d for d in ed.documentos if d.id == enviado.id)
    assert atual.nome == "Nó P1 revisto" and atual.escala == 50 and len(ed.documentos) == 2
    assert vista.posicao == posicao and vista.escala == 50 and len(ed.vistas_folha) == 2
    assert vista.nome == "Nó P1 revisto 1:50"                           # era «Nó P1 1:25»
    assert d3.estado_para_reabrir(ed, enviado.id)[0]["titulo"] == "Nó P1 revisto"
    hist.desfazer()
    atual = next(d for d in ed.documentos if d.id == enviado.id)
    assert atual.nome == "Nó P1" and atual.escala == escala and vista.escala == escala
    with pytest.raises(cm.ComandoRecusado):
        d3.atualizar_na_prancha(ed, "nao-existe", novo)


def test_copia_do_salvo_reabre_o_salvo_e_acompanha_a_edicao():
    """A cópia de um Detalhe BIM salvo, na folha, reabre o salvo; refazer o salvo refaz as cópias no mesmo passo
    (id, origem e lugar ficam); desfazer volta os dois."""
    _p, ed, folha, hist, _s1 = _com_2d_na_folha()
    doc = d3.documento_do_detalhe(_jpeg(), 1500, 600, 4.48, "V1", 25, titulo="A", estado={"escala": 25, "titulo": "A"})
    hist.executar(d3.salvar_no_modelo(ed, doc))
    dif, _fora = fl.adicionar_detalhes_tipicos(ed, folha.id, d3.como_detalhes_tipicos(ed))
    hist.executar(dif)
    copia, vista = ed.documentos[-1], ed.vistas_folha[-1]
    assert d3.estado_para_reabrir(ed, copia.id) == ({"escala": 25, "titulo": "A"}, doc.id, copia.id)
    assert d3.estado_para_reabrir(ed, doc.id) == ({"escala": 25, "titulo": "A"}, doc.id, None)
    posicao = vista.posicao
    novo = d3.documento_do_detalhe(_jpeg(), 1500, 600, 4.48, "V1", 25, titulo="B", estado={"escala": 25,
                                                                                           "titulo": "B"})
    dif = d3.salvar_no_modelo(ed, novo, substituir=doc.id)
    assert len(dif.alterados) == 3                     # o salvo, a cópia e o nome da vista da cópia («A 1:25»)
    hist.executar(dif)
    copia = next(d for d in ed.documentos if d.id == copia.id)
    assert copia.nome == "B" and copia.aplicacao["origem_bim"] == doc.id and not d3.e_detalhe_bim_salvo(copia)
    assert vista.posicao == posicao and d3.estado_para_reabrir(ed, copia.id)[0]["titulo"] == "B"
    assert vista.nome == "B 1:25"
    hist.desfazer()
    assert next(d for d in ed.documentos if d.id == copia.id).nome == "A"
    assert d3.detalhes_bim(ed)[0].nome == "A"


def test_detalhe_3d_antigo_sem_estado_nao_reabre():
    _p, ed, _folha, hist, s1 = _com_2d_na_folha()
    hist.executar(d3.enviar_detalhe_3d(ed, s1.id, _jpeg(), 1500, 600, 4.48, "V1"))
    assert d3.estado_para_reabrir(ed, ed.documentos[-1].id) is None and d3.estado_para_reabrir(ed, "x") is None
