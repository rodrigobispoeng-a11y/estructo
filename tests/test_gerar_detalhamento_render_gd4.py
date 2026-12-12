"""GD.4 (Eng. Rodrigo, 11/12/2026: no «Gerar detalhamento» «os render são feitos»): a etapa Perspectivas renderiza
cada figura posta em folha no tamanho de papel e na resolução da emissão, e a emissão reaproveita a imagem.

Oráculo por contagem: a folha de perspectivas da referência G.10 com o pavimento isolado tem 5 figuras (as quatro
quinas e o Térreo, `test_perspectivas_folha.test_imagens_no_dxf_e_no_pdf`): 5 renders na etapa e 0 na emissão
seguinte. Tamanho: pixels = (largura da caixa · 1000 / N) mm / 25,4 · dpi do estilo, a mesma conta da emissão.
"""
from dataclasses import replace

from estructo import perspectiva as pv
from estructo.desenho import etapas_detalhamento as ed_
from estructo.desenho import folha as fl
from estructo.desenho import perspectivas_folha as pf
from estructo.desenho import saida_folha as sf
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_perspectivas_folha import _gerar, _projeto, renderizador_falso  # noqa: F401


def _criterios():
    realista = replace(pv.estilo_pre_definido("Realista"), pavimento_isolado="Automático", bloco_viewer=False)
    return CriteriosPranchas(estilo_perspectiva=realista.para_dict())


def test_render_na_etapa_e_emissao_reaproveita(tmp_path, renderizador_falso, monkeypatch):  # noqa: F811
    monkeypatch.setattr(pf, "_IMAGENS", {})
    projeto, ed = _projeto()
    c = _criterios()
    folha = _gerar(projeto, ed, c).novas[0]
    avisos = []
    n = ed_.renderizar_perspectivas(ed, c, aviso=lambda t, i, k: avisos.append((i, k)))
    assert n == 5 and len(renderizador_falso) == 5
    assert avisos == [(i, 5) for i in range(1, 6)]
    # o tamanho pedido = o da emissão (caixa · 1000 / N da vista na folha, 300 dpi do estilo)
    docs = {d.id: d for d in ed.documentos}
    v = next(v for v in fl.vistas_impressas(ed, folha, c) if pf.e_perspectiva(docs[v.documento_id]))
    f0 = pf.figuras(docs[v.documento_id])[0]
    esperado = pv.pixels((f0.caixa[2] - f0.caixa[0]) * 1000.0 / v.escala, 300)
    assert esperado in {p[2] for p in renderizador_falso}
    # a emissão usa as imagens prontas: nenhum render novo
    dxf = sf.exportar_dxf(projeto, ed, folha, tmp_path / "PER.dxf", c)
    assert len([e for e in dxf.modelspace() if e.dxftype() == "IMAGE"]) == 5
    assert len(renderizador_falso) == 5
    # rodar a etapa de novo também não refaz nada
    assert ed_.renderizar_perspectivas(ed, c) == 5 and len(renderizador_falso) == 5


def test_so_as_folhas_pedidas_e_render_pronto_nao_refaz(renderizador_falso, monkeypatch):  # noqa: F811
    monkeypatch.setattr(pf, "_IMAGENS", {})
    projeto, ed = _projeto()
    c = _criterios()
    _gerar(projeto, ed, c)
    assert ed_.renderizar_perspectivas(ed, c, folha_ids=set()) == 0 and renderizador_falso == []
    # a figura com o render de ray tracing guardado no projeto (figura.imagem) não passa pelo renderizador
    monkeypatch.setattr(pf, "arquivo_da_imagem", lambda b64: "/tmp/pronta.jpg")
    for d in ed.documentos:
        if pf.e_perspectiva(d):
            for f in d.aplicacao["dados"]["figuras"]:
                f["imagem"] = "QUJD"
    assert ed_.renderizar_perspectivas(ed, c) == 5 and renderizador_falso == []
