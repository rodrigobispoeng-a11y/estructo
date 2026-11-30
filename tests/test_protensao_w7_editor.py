"""W.7 (23/11/2026): ferramentas da aba «Protensão» do editor de armaduras (`estructo/protensao/editor.py`).

Oráculos à mão: a conversão de coordenadas é a translação inversa da do documento (x_cm = (X − dx)·100,
y_cm = (Y − dy)·100) e o x do cálculo é medido do eixo do primeiro apoio (x_cm − largura/2)/100; as ações esperadas
são as do editor de cabos do VigaCalc (`protensao_editor.aplicar`, testado no app)."""
from __future__ import annotations

import pytest

from estructo.modelo import comandos as cm
from estructo.protensao import desenho as pdes
from estructo.protensao import editor as ed
from estructo.protensao import processamento as pp
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso


@pytest.fixture(scope="module")
def caso():
    proj, edif, ter, v = _caso()
    v.b = 0.35
    proc = pr.resolver_grelha(proj, edif, ter.id)
    pp.processar_protendidas(proj, edif, proc)
    vp = proc.vigas[v.id]
    doc = pdes.documento(vp, v)
    return proj, edif, ter, v, vp, doc, ed.info_do_documento(doc)


def _m(info, x, y):
    return ed.para_m(info, x, y)


def test_coordenadas_ida_e_volta(caso):
    *_, info = caso
    dx, dy = info["origem_cabos"]
    assert ed.para_cm(info, (dx + 1.234, dy + 0.5)) == (pytest.approx(123.4), pytest.approx(50.0))
    assert info["ponta"] == pytest.approx(15.0)                       # pilar de 30 cm: eixo a 15 cm da face
    assert ed.x_do_modelo(info, 515.0) == pytest.approx(5.0)


def test_eixo_secao_encontro_e_cota(caso):
    *_, info = caso
    assert ed.acao("Eixo", [_m(info, 250.04, 30)], info) == {"tipo": "eixo", "x": 250.0}
    assert ed.acao("Seção", [_m(info, 300, 30)], info)["tipo"] == "secao"
    assert ed.acao("Encontro", [_m(info, 180, 30)], info) == {"tipo": "encontro", "x": 180.0}
    c = ed.acao("Cota", [_m(info, 0, 0), _m(info, 100, 0)], info)
    assert (c["x1"], c["x2"]) == (pytest.approx(0.0), pytest.approx(100.0))
    with pytest.raises(ed.ForaDoAlvo):
        ed.acao("Eixo", [_m(info, -200, 30)], info)


def test_ancoragem_pega_a_camada_mais_proxima(caso):
    *_, info = caso
    anc = info["objetos"]["ancoragens"][0]
    a = ed.acao("Ancoragem", [_m(info, anc["x"] + 3, anc["y"] - 2)], info)
    assert a == {"tipo": "ancoragem", "ponta": anc["ponta"], "camada": anc["camada"]}
    with pytest.raises(ed.ForaDoAlvo):
        ed.acao("Ancoragem", [_m(info, 500, 35)], info)


def test_elevacao_do_cabo_vai_para_o_calculo(caso):
    *_, info = caso
    a = ed.acao("Elevação do cabo", [_m(info, 515, 8), _m(info, 515, 12.3)], info)
    assert a == {"tipo": "cabo", "edicao": ["ponto", pytest.approx(5.0), 12.3]}
    t = ed.acao("Trecho reto do cabo", [_m(info, 615, 8), _m(info, 415, 8), _m(info, 0, 10)], info)
    assert t["edicao"] == ["trecho", pytest.approx(4.0), pytest.approx(6.0), 10.0]


def test_campos_da_acao_e_comando_com_desfazer(caso):
    proj, edif, ter, v, vp, doc, info = caso
    campos = ed.campos_da_acao(v, vp, {"tipo": "eixo", "x": 250.0})
    assert campos == {"protensao_ajustes": {"eixos_extras": [250.0]}}
    dif = cm.alterar(edif, v.id, **campos)
    assert dif.alterados[0].depois.protensao_ajustes == {"eixos_extras": [250.0]}
    cabo = ed.campos_da_acao(v, vp, {"tipo": "cabo", "edicao": ["ponto", 5.0, 12.0]})
    assert cabo == {"cabo_edicoes": [["ponto", 5.0, 12.0]]}
    assert ed.campos_da_acao(v, vp, {"tipo": "restaurar_detalhe"}) == {"protensao_ajustes": {}}


def test_cabo_editado_muda_o_calculo_e_o_detalhe():
    """Com o cabo médio levado a 12 cm do fundo no meio do vão, o traçado do cálculo passa por (5 m, 12 cm) e o eixo
    de 500 cm do detalhe (4,85 m do eixo do pilar de 30 cm) mostra a ordenada do traçado ali."""
    proj, edif, ter, v = _caso()
    v.b = 0.35
    v.cabo_edicoes = [["ponto", 5.0, 12.0]]
    proc = pr.resolver_grelha(proj, edif, ter.id)
    pp.processar_protendidas(proj, edif, proc)
    vp = proc.vigas[v.id]
    assert vp.protensao.dimensionamento.tracado.y(5.0) == pytest.approx(12.0, abs=0.05)
    info = ed.info_do_documento(pdes.documento(vp, v))
    (eixo,) = [e for e in info["objetos"]["eixos"] if abs(e["x"] - 500.0) < 1.0]
    assert eixo["o"] == pytest.approx(vp.protensao.dimensionamento.tracado.y(4.85), abs=0.1)
    assert info["cabo_edicoes"] == [["ponto", 5.0, 12.0]]


def test_ajustes_gravados_saem_no_documento():
    proj, edif, ter, v = _caso()
    v.b = 0.35
    v.protensao_ajustes = {"eixos_extras": [250.0]}
    proc = pr.resolver_grelha(proj, edif, ter.id)
    pp.processar_protendidas(proj, edif, proc)
    info = ed.info_do_documento(pdes.documento(proc.vigas[v.id], v))
    assert any(abs(e["x"] - 250.0) < 0.5 and e["extra"] for e in info["objetos"]["eixos"])


def test_validacao_das_edicoes_do_cabo():
    from estructo.modelo import elementos as el
    v = el.Viga("V9", b=0.3, h=0.6, cabo_edicoes=[["ponto", 1.0]])
    assert any(p.caminho.endswith("cabo_edicoes[0]") for p in el.validar_viga(v, "v"))
