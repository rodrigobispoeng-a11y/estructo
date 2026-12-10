"""«Gerar seções nos eixos» da aba Protensão (pedido do Eng. Rodrigo, 23/11/2026, 15h53 Cuiabá): uma seção em cada
eixo interno da elevação dos cabos, as vistas do início e do fim da viga, e todos os cortes organizados ABAIXO da
elevação. Oráculos à mão: os eixos da elevação são os do detalhe (`eixos_finais`, a cada 100 cm e nas faces); as
seções vão nos internos (os das faces ficam com as vistas); a posição das cordoalhas em cada seção é a do app
(`protensao_detalhe.secao_em`), redesenhada com o mesmo `_corte`."""
from __future__ import annotations

from ezdxf import bbox

from estructo.protensao import cabos
from estructo.protensao import desenho as pdes
from estructo.protensao import editor as ed
from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import protensao_detalhe as pdet
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso


def _processa(v_ajustes=None):
    proj, edif, ter, v = _caso()
    v.b = 0.35
    if v_ajustes is not None:
        v.protensao_ajustes = v_ajustes
    proc = pr.resolver_grelha(proj, edif, ter.id)
    pp.processar_protendidas(proj, edif, proc)
    return v, proc.vigas[v.id]


def test_gerar_secoes_nos_eixos_internos_e_vistas_separadas():
    v, vp = _processa()
    campos = ed.campos_da_acao(v, vp, {"tipo": "secoes_eixos"})
    aj = campos["protensao_ajustes"]
    a = cabos.ajustes(v)
    cabo, viga = cabos.cabo_e_viga(vp.protensao, vp.entrada, vp.nome)
    det = cabos.detalhe(cabo, viga, a)
    internos = [x for x, _ in pdet.eixos_finais(det, cabos.ped.para_ajustes(a)) if 0.5 < x < det.comprimento - 0.5]
    assert len(internos) >= 5
    assert [x for _n, x in aj["secoes"]] == [round(x, 1) for x in internos]
    assert [n for n, _x in aj["secoes"]][:3] == ["B", "C", "D"]          # A fica para o corte do TQS (app)
    assert aj["vistas_pontas"] is True
    # gerar de novo não repete seções
    v.protensao_ajustes = aj
    assert ed.campos_da_acao(v, vp, {"tipo": "secoes_eixos"})["protensao_ajustes"]["secoes"] == aj["secoes"]


def test_cortes_abaixo_da_elevacao_na_ordem():
    v, vp = _processa()
    v.protensao_ajustes = ed.campos_da_acao(v, vp, {"tipo": "secoes_eixos"})["protensao_ajustes"]
    dxf, det, a = cabos.documento_dxf(vp.protensao, vp.entrada, vp.nome, v)
    k = a["escala"] / 50
    cortes = dxf.cortes_estructo
    assert cortes[0]["titulo"].startswith("VISTA DO INÍCIO") and cortes[-1]["titulo"].startswith("VISTA DO FIM")
    assert [c["tipo"] for c in cortes[1:-1]] == ["secao"] * len(a["secoes"])
    # nada à direita da elevação: tudo cabe na largura da viga (mais as cotas do último corte da linha)
    caixa = bbox.extents(dxf.modelspace(), fast=True)
    assert caixa.extmax.x < det.comprimento + 160 * k
    # todos os cortes abaixo do fundo da viga e das cotas da elevação (y < −35·k das marcas de seção)
    for c in cortes:
        assert c["origem"][1] + det.h * cabos.pdxf.CORTE < -35 * k
    titulos = {t.dxf.text for t in dxf.modelspace().query("TEXT")}
    assert "SEÇÃO B-B" in titulos and "VISTA DO FIM" in titulos
    # linhas de cima para baixo, da esquerda para a direita
    ordem = [(-round(c["origem"][1], 3), c["origem"][0]) for c in cortes]
    assert ordem == sorted(ordem)


def test_placas_do_editor_acompanham_as_vistas():
    v, vp = _processa()
    v.protensao_ajustes = ed.campos_da_acao(v, vp, {"tipo": "secoes_eixos"})["protensao_ajustes"]
    doc = pdes.documento(vp, v)
    info = ed.info_do_documento(doc)
    vista = next(c for c in cabos.documento_dxf(vp.protensao, vp.entrada, vp.nome, v)[0].cortes_estructo
                 if c["tipo"] == "vista")
    placas = [p for p in info["objetos"]["placas"] if p["pontas"] == ["ini"]]
    assert placas
    x0, y0 = vista["origem"]
    for p in placas:
        CORTE = 2.0          # a ampliação do corte (1:25 com a elevação 1:50, Eng. Rodrigo 09/12/2026; era 2,5)
        assert p["x"] == round(x0 + p["z"] * CORTE, 2) and p["y"] == round(y0 + p["o"] * CORTE, 2)


def test_sem_secoes_o_corte_fica_a_direita_como_no_app():
    v, vp = _processa()
    dxf, det, _a = cabos.documento_dxf(vp.protensao, vp.entrada, vp.nome, v)
    assert dxf.cortes_estructo is None
    assert bbox.extents(dxf.modelspace(), fast=True).extmax.x > det.comprimento + 230
