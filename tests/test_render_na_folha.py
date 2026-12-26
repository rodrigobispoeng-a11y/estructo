"""Render (ray tracing) enviado à folha de perspectivas (pedido do Eng. Rodrigo de 01/12/2026: «adicione o botão para
enviar para a folha de perspectiva na emissão (folha 001)»). Oráculos à mão: a moldura do documento tem a largura de
papel pedida (180 mm a 1:50 = 9 m) e a altura pela proporção dos pixels (1600 × 900 → 9 × 900/1600 = 5,0625 m); a
imagem que sai no DXF é a mesma guardada (bytes iguais)."""
from __future__ import annotations

import base64
import io

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import perspectivas_folha as pf
from estructo.desenho import saida_folha as sf
from estructo.modelo import comandos as cm
from tests.test_perspectivas_folha import _gerar, _projeto, renderizador_falso  # noqa: F401


def _jpeg(w=1600, h=900):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (230, 230, 240)).save(buf, "JPEG")
    return buf.getvalue()


def test_documento_do_render_no_tamanho_da_imagem():
    jpeg = _jpeg()
    doc = pf.documento_do_render(jpeg, 1600, 900)
    f = pf.figuras(doc)[0]
    assert f.caixa == pytest.approx((0.0, 0.0, 9.0, 5.0625))
    assert base64.b64decode(f.imagem) == jpeg and pf.e_perspectiva(doc)
    with open(pf.arquivo_da_figura(None, f, None, 0, 0), "rb") as a:       # a imagem pronta, sem renderizador
        assert a.read() == jpeg
    with pytest.raises(ValueError):
        pf.documento_do_render(b"", 10, 10)


def test_enviar_render_para_a_folha_e_desfazer(tmp_path, renderizador_falso):  # noqa: F811
    projeto, ed = _projeto()
    with pytest.raises(cm.ComandoRecusado):                                # sem a folha de perspectivas
        pf.enviar_render(ed, _jpeg(), 1600, 900)
    folha = _gerar(projeto, ed).novas[0]
    antes_docs, antes_vistas = len(ed.documentos), len(ed.vistas_folha)
    dif = pf.enviar_render(ed, _jpeg(), 1600, 900)
    assert len(ed.documentos) == antes_docs and len(ed.vistas_folha) == antes_vistas   # ainda não aplicada
    cm.aplicar(ed, dif)
    assert len(ed.documentos) == antes_docs + 1 and len(ed.vistas_folha) == antes_vistas + 1
    nova = ed.vistas_folha[-1]
    assert nova.folha_id == folha.id
    assert fl.conflitos_da_folha(ed, folha) == [] and fl.fora_do_papel(ed, folha) == []
    # a imagem sai no DXF da folha
    dxf = sf.exportar_dxf(projeto, ed, folha, tmp_path / "PER.dxf")
    defs = [d.dxf.filename for d in dxf.objects.query("IMAGEDEF")]
    assert any((tmp_path / n).read_bytes() == _jpeg() for n in defs if (tmp_path / n).exists())
    cm.reverter(ed, dif)                                                   # um passo do desfazer
    assert len(ed.documentos) == antes_docs and len(ed.vistas_folha) == antes_vistas


def test_render_sem_folha_cria_uma_folha_de_perspectivas_vazia(tmp_path, renderizador_falso):  # noqa: F811
    # Eng. Rodrigo, 05/12/2026: sem a folha de perspectivas, «sugira que uma seja criada nesse processo». A recusa diz
    # SEM_FOLHA (a janela oferece criar) e a folha nova, vazia, recebe o render sem conflito
    projeto, ed = _projeto()
    with pytest.raises(cm.ComandoRecusado) as recusa:
        pf.enviar_render(ed, _jpeg(), 1600, 900)
    assert str(recusa.value).startswith(pf.SEM_FOLHA)
    folha = pf.folha_de_perspectivas_nova(ed, projeto.criterios_pranchas)
    assert folha.conteudo == "Perspectivas"
    ed.folhas.append(folha)
    dif = pf.enviar_render(ed, _jpeg(), 1600, 900, projeto.criterios_pranchas)
    cm.aplicar(ed, dif)
    assert ed.vistas_folha[-1].folha_id == folha.id
    assert fl.conflitos_da_folha(ed, folha) == [] and fl.fora_do_papel(ed, folha) == []
