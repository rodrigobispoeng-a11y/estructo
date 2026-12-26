"""AS.4c: a peça curva no 3D, nas vistas, na fabricação, na prancha e na janela «Curvar perfil». Corda de 6 m com flecha de 1 m: R = 5 m, meio ângulo
asen(0,6) e desenvolvimento de 10·asen(0,6) = 6,4350 m, contas fechadas do triângulo 3-4-5."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import perfis_metalicos as pf
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_vistas_de_trabalho_met20c import W, _galpao

DES = 10 * math.asin(0.6)
H, B = 0.310, 0.165
AREA = pf.perfil(W).massa / 7850


def _obra(**k):
    p, e = _galpao()
    return p, e, _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), **{"flecha": 1.0, "curva_para": bm.ACIMA, **k})


# --- o 3D ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("lado, meio, meia", [(bm.ACIMA, (3, 0, 3), H / 2), (bm.ABAIXO, (3, 0, 1), H / 2), (bm.DIREITA, (3, -1, 2), B / 2),
                                              (bm.ESQUERDA, (3, 1, 2), B / 2)])
def test_a_malha_passa_pelo_arco_e_fecha_o_volume(lado, meio, meia):
    """Pappus: volume = área × desenvolvimento do eixo. No meio, o ponto mais afastado do centro fica a flecha + meia seção da corda."""
    from estructo.geometria.solidos import solidos_do_elemento
    _p, e, b = _obra(curva_para=lado)
    s, = solidos_do_elemento(e, b.id)
    v = np.array(s.vertices)
    para = np.array(meio, float) - (3, 0, 2)
    assert ((v - (3, 0, 2)) @ para).max() == pytest.approx(1 + meia, abs=2e-3)
    assert s.volume == pytest.approx(secao_area() * DES, rel=1e-5)
    t = v[np.array(s.triangulos)]                                   # os trechos retos perdem 1 − sen(x)/x com 16 pedaços: menos de 0,1 %
    assert np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6 == pytest.approx(s.volume, rel=2e-3)
    assert np.ptp(v[:, 0]) == pytest.approx(6 + (0.6 * H if meia == H / 2 else 0.6 * B), abs=1e-6)   # a ponta no esquadro do eixo: h·sen


def secao_area() -> float:
    """Do contorno desenhado, com os raios de laminação."""
    from shapely.geometry import Polygon
    return Polygon(pf.contorno(pf.perfil(W))).area


def test_a_ligacao_recusa_o_perfil_curvo():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lgm
    _p, e = _galpao()
    apoio = _barra(e, (0.0, 0.0, 2.0), (0.0, 5.0, 2.0), perfil="W 610 × 101,0")
    chega = _barra(e, (0.0, 2.5, 2.0), (6.0, 2.5, 2.0))
    nova, = gl.candidatas(e, lgm.TOPO, [chega.id, apoio.id], {})
    chega.flecha = 0.5
    with pytest.raises(gl.LigacaoInvalida, match="curvo"):
        gl.gerar(e, nova)


def test_ifc_leva_o_corpo_curvo(tmp_path):
    import ifcopenshell
    import ifcopenshell.geom

    from estructo.bim.exportar_ifc import exportar_edificio
    p, e, b = _obra()
    exportar_edificio(e, tmp_path / "a.ifc", p)
    f = ifcopenshell.open(str(tmp_path / "a.ifc"))
    x, = (x for x in f.by_type("IfcElement") if x.Tag == b.id)
    ajuste = ifcopenshell.geom.settings()
    ajuste.set("use-world-coords", True)
    v = np.array(ifcopenshell.geom.create_shape(ajuste, x).geometry.verts).reshape(-1, 3)
    assert v[:, 2].max() == pytest.approx(3 + H / 2, abs=2e-3)


# --- as vistas -------------------------------------------------------------------------------------------------------------
def test_a_vista_mostra_o_arco_e_captura_nele():
    from estructo.aplicacoes import vista_de_trabalho as vt
    from estructo.modelo import vistas_trabalho as vm
    _p, e, b = _obra()
    vista = vm.por_tres_pontos((0.0, 0.0, 0.0), (6.0, 0.0, 0.0), (0.0, 0.0, 3.0))
    peca, = (q for q in vt.pecas(e) if q.id == b.id)
    assert peca.comprimento == pytest.approx(DES) and peca.em(0.5) == pytest.approx((3.0, 0.0, 3.0))
    assert peca.em(0.0) == pytest.approx(b.inicio) and peca.em(1.0) == pytest.approx(b.fim)
    q, = (q for q in vt.conteudo(e, vista).pecas if q.peca.id == b.id)
    assert q.situacao == "no plano" and len(q.linha) > 8


# --- a fabricação ------------------------------------------------------------------------------------------------------------
def test_fabricacao_pelo_desenvolvimento_e_marca_unica():
    """A mesma curva lançada do fim para o começo é a mesma peça; com outra flecha, não. Peso = massa por metro × desenvolvimento."""
    _p, e, b = _obra()
    _barra(e, (6.0, 5.0, 2.0), (0.0, 5.0, 2.0), flecha=1.0)
    _barra(e, (0.0, 2.5, 3.0), (6.0, 2.5, 3.0), flecha=0.8)
    f = fb.fabricacao(e)
    m = next(m for m in f.barras if b.id in m.elementos)
    assert m.quantidade == 2 and len(f.barras) == 2
    assert m.peca.comprimento == pytest.approx(1000 * DES)
    assert m.peca.peso == pytest.approx(DES * pf.perfil(W).massa, rel=1e-6)
    c = m.peca.curva
    assert (c.raio, c.flecha, c.corda, c.desenvolvimento) == pytest.approx((5000, 1000, 6000, 1000 * DES))


def test_perfil_encostado_na_linha_muda_o_raio():
    """Mesa de baixo na linha: o eixo do perfil fica a 155 mm para fora, com R = 5,155 m."""
    _p, e, _b = _obra(pos_altura=bm.ACIMA)
    m, = fb.fabricacao(e).barras
    assert m.peca.curva.raio == pytest.approx(5155) and m.peca.comprimento == pytest.approx(1000 * DES * 5.155 / 5)


@pytest.mark.parametrize("lado, r", [(bm.ACIMA, ("4845", "5155")), (bm.ESQUERDA, ("4917,5", "5082,5"))])
def test_prancha_da_peca_curva(lado, r):
    from estructo.aplicacoes import metalica_desenho as md
    p, e, _b = _obra(curva_para=lado)
    ds = md.documentos(e, p.criterios)[0]
    t = repr(next(d for d in ds if d.nome == "BR1").objetos)
    assert "R 5000 NO EIXO" in t and "CORDA DO EIXO" in t and "'6000'" in t and "'1000'" in t
    assert f"{r[0]} por dentro e {r[1]} por fora; desenvolvimento de" in t
    lista = repr([d.objetos for d in ds])
    assert "'6435**'" in lista and "comprimento desenvolvido" in lista


def test_tekla_e_cnc_dizem_por_que_ficou_de_fora():
    from estructo.aplicacoes import exportar_cnc as ec
    from estructo.tekla.enviar import edificio_para_tekla
    p, e, b = _obra()
    aviso, = (a for a in edificio_para_tekla(e)["avisos"] if "curv" in a)
    assert b.nome in aviso
    linha, = (x for x in ec.linhas(e, p.criterios) if "6.435" in x.descricao or "6435" in x.descricao)
    assert linha.avisos == [ec.CURVA] and linha.peca is None


def test_a_volta_do_tekla_nao_traz_a_reta_de_antes():
    from tests.test_tekla_atualizar import _aplicar, _ler, edificio_metalico
    for identificada in (True, False):
        e = edificio_metalico()
        b = next(b for b in e.barras_metalicas if b.nome == "B4")
        b.funcao, b.so_tracao = "Barra", False
        lido, quantas = _ler(e, identificada), len(e.barras_metalicas)
        b.flecha = 0.3
        linhas = repr(_aplicar(e, lido)[1].linhas)
        assert len(e.barras_metalicas) == quantas and b.flecha == 0.3 and "B4: aqui o perfil é curvo" in linhas


def test_acha_a_peca_perto_do_meio_do_arco():
    """Corda de 12 m e flecha de 3 m em planta: a chapa que encosta no meio do arco precisa achar o perfil ali, longe da corda."""
    from estructo.geometria import pecas_de_aco as pa
    _p, e = _galpao()
    b = _barra(e, (0.0, 0.0, 2.0), (12.0, 0.0, 2.0), flecha=3.0, curva_para=bm.DIREITA)
    meio = np.array((6.0, -3.0, 2.0))
    assert b.id in {x.id for x in pa.prismas(e, perto=(meio - 0.2, meio + 0.2))}


def test_soldada_na_curva_usa_o_desenvolvimento():
    """Uma barra curta soldada no meio do arco: o conjunto tem as duas peças e a principal com 6.435 mm."""
    from estructo.aplicacoes import metalica_desenho as md
    p, e, b = _obra()
    c = _barra(e, (3.0, 0.0, 3.0), (3.0, 0.0, 4.0), perfil="W 200 × 15,0", ponta_inicio=-H / 2)
    from estructo.modelo import pecas_soldadas as ps
    cm.Historico(p).executar(ps.soldar(e, b.id, [c.id]))
    md.documentos(e, p.criterios)


def test_macro_de_tercas_nao_poe_as_barras_na_corda():
    """A macro lança em linha reta: sobre o arco ela recusa, e a viga em que uma macro se apoia não se curva."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import curvar_perfis as cp
    from tests.test_macros_metalicas_met20d import _por
    _p, e = _galpao()
    vigas = [_barra(e, (0.0, y, 7.0), (12.0, y, 7.0), funcao="Viga de cobertura", flecha=1.0) for y in (0.0, 5.0)]
    with pytest.raises((cj.ConjuntoInvalido, cm.ComandoRecusado), match="é curva"):
        _por(e, cj.TERCAS, base=[vigas[0].id], posicao=cj.ESPACAMENTO, espacamento=2.0)
    for v in vigas:
        v.flecha = 0.0
    _por(e, cj.TERCAS, base=[vigas[0].id], posicao=cj.ESPACAMENTO, espacamento=2.0)
    with pytest.raises(cm.ComandoRecusado, match="se apoia nela"):
        cp.curvar(e, [vigas[0].id], flecha=1.0)


# --- a janela e as propriedades --------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo_ui.janelas.curvar_perfil import JanelaCurvar
    p, e = _galpao()
    a, b = (_barra(e, (0.0, y, 2.0), (6.0, y, 2.0)) for y in (0.0, 5.0))
    h = cm.Historico(p)
    j = JanelaCurvar(e, [a.id], lambda dif: h.executar(dif) or True)
    qtbot.addWidget(j)
    j.show()
    return j, e, a, b, h


def _digitar(campo, texto: str) -> None:
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)
    campo.editor.editingFinished.emit()


def test_janela_flecha_raio_lado_e_endireitar(janela):
    j, _e, a, _b, h = janela
    assert not j.botao_endireitar.isEnabled() and j.figura.rodape() == []
    _digitar(j.flecha, "1")
    assert a.flecha == pytest.approx(1.0) and j.raio.valor() == pytest.approx(5.0)
    assert "6,435 m" in j.figura.rodape()[0][0]
    j.figura.grab()
    _digitar(j.raio, "10")                                    # f = 10 − √(100 − 9)
    assert a.flecha == pytest.approx(10 - math.sqrt(91))
    j.lado.definir_valor(bm.ABAIXO)
    j.lado.escolhaAlterada.emit(bm.ABAIXO)
    assert a.curva_para == bm.ABAIXO and bm.ponto_em(a, bm.desenvolvimento(a) / 2)[2] < 2.0
    j.figura.grab()
    _digitar(j.raio, "2,5")                                     # menor que meia corda
    assert j.aviso.text() and a.flecha == pytest.approx(10 - math.sqrt(91))
    j.botao_endireitar.click()
    assert a.flecha == 0.0 and not j.botao_endireitar.isEnabled()
    h.desfazer()
    j.recarregar()
    assert a.flecha == pytest.approx(10 - math.sqrt(91))


def test_o_lado_escolhido_na_barra_reta_vale_para_a_proxima_flecha(janela):
    j, _e, a, _b, _h = janela
    j.lado.definir_valor(bm.DIREITA)
    j.lado.escolhaAlterada.emit(bm.DIREITA)
    assert a.flecha == 0.0
    _digitar(j.flecha, "0,5")
    assert (a.flecha, a.curva_para) == (pytest.approx(0.5), bm.DIREITA)


def test_janela_com_varias_barras(janela):
    j, e, a, b, _h = janela
    a.flecha = 1.0
    j.definir_selecao([a.id, b.id])
    assert j.titulo.text() == "2 barras" and j.flecha.editor.placeholderText() == "(vários)"
    _digitar(j.flecha, "0,3")
    assert a.flecha == b.flecha == pytest.approx(0.3)
    j.definir_selecao([e.pilares[0].id])
    assert not j.flecha.isEnabled() and j.figura.barra is None


def test_janelas_acompanham_a_selecao(qtbot):
    from estructo_ui.ferramentas_metalicas import SO_NO_METALICO
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e, b = _obra()
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(p)
    assert "metalica.curvar" in SO_NO_METALICO and "metalica.curvar" in jp.ribbon.botoes
    j = jp.curvar_perfis()
    jp._selecionar_do_3d(frozenset({b.id}))
    _digitar(j.flecha, "0")
    assert b.flecha == 0.0
    assert jp.desfazer_modelo()
    assert b.flecha == 1.0 and j.flecha.valor() == pytest.approx(1.0)
    j.close()
    assert jp.janela_curva is None
    w = jp.abrir_vista_de_trabalho()
    jv = w.abrir_curva()
    w._peca_clicada(b.id, False)
    assert jv.titulo.text().startswith(b.nome)
    w.close()


def test_propriedades_mudam_a_curva():
    from estructo_ui.janelas import elementos as je
    p, e, b = _obra()
    o = je.AtributosBarraMetalica(b, e)
    assert o.get("raio") == "5,000 m" and "6,435" in str(o.get("comprimento"))
    h = cm.Historico(p)
    h.executar(o.comando(e, [o], {"flecha": 0.5, "curva_para": bm.ESQUERDA}))
    assert (b.flecha, b.curva_para) == (0.5, bm.ESQUERDA)
    with pytest.raises(cm.ComandoRecusado, match=b.nome):
        o.comando(e, [o], {"flecha": 5.0})
    h.executar(o.comando(e, [o], {"flecha": 0.0}))
    assert o.get("raio") == "—"
