"""AS.4f: as ligações nas pontas do perfil curvo (D-3506). O arco dos testes tem corda de 5 m e flecha de 0,50 m, de pilar a pilar: R = (6,25 + 0,25)/1 =
6,5 m e o centro a 6 m da corda (o triângulo 5-12-13). O ponto em que ele chega a cada plano é conta de círculo, feita aqui, sem passar pelo
programa. A face dos pilares HP 250 × 62,0 (d 246) fica a 123 mm do eixo."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import curvar_perfis as cp
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from tests.test_macros_de_ligacao_met28 import chapa, fazer, furos, galpao
from tests.test_vistas_de_trabalho_met20c import W

R, ALTO, FACE, AREA = 6.5, 5.0 - 6.0, 0.123, 49.7e-4          # a área é a do catálogo do W 310 × 38,7, com os raios


@pytest.fixture
def g():
    g = galpao()
    g.arco = bm.BarraMetalica("VC2", inicio=(0.0, 0.0, 5.0), fim=(0.0, 5.0, 5.0), perfil=W, funcao="Barra", flecha=0.5)
    g.e.barras_metalicas.append(g.arco)
    return g


def _no_circulo(x: float, r: float = R) -> tuple[float, float]:
    """(z, inclinação) do arco de raio r a x do eixo do primeiro pilar."""
    alto = math.sqrt(r * r - (2.5 - x) ** 2)
    return ALTO + alto, (2.5 - x) / alto


def _vertices(g, peca=None):
    s, = solidos_do_elemento(g.e, (peca or g.arco).id)
    return s, np.array(s.vertices)


def _volume(s, v):
    t = v[np.array(s.triangulos)]
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum()) / 6


def test_viga_curva_soldada_termina_no_plano_da_face(g):
    x, _y = fazer(g, lgm.VIGA_SOLDADA, g.arco, g.p1), fazer(g, lgm.VIGA_SOLDADA, g.arco, g.e.pilares[3])
    s, v = _vertices(g)
    pontas = v[np.abs(v[:, 1] - FACE) < 1e-6]
    n = len(pf.contorno(pf.perfil(W)))
    assert v[:, 1].min() == pytest.approx(FACE, abs=1e-6) and v[:, 1].max() == pytest.approx(5.0 - FACE, abs=1e-6) and len(pontas) == n
    # cada fibra segue no círculo dela: a mesa de cima, a h/2 do eixo, chega à face em R + h/2; a de baixo, em R − h/2
    assert pontas[:, 2].max() == pytest.approx(_no_circulo(FACE, R + 0.155)[0], abs=1e-6)
    assert pontas[:, 2].min() == pytest.approx(_no_circulo(FACE, R - 0.155)[0], abs=1e-6)
    raios = np.hypot(v[:, 1] - 2.5, v[:, 2] - ALTO)
    assert raios.max() == pytest.approx(R + 0.155, abs=1e-6) and raios.min() == pytest.approx(R - 0.155, abs=1e-6)
    # Pappus: a área vezes o arco do eixo entre as faces; a malha, de cordas, fica um pouco abaixo
    angulo = 2 * math.asin((2.5 - FACE) / R)
    assert s.volume_exato == pytest.approx(AREA * R * angulo, rel=5e-3)
    assert _volume(s, v) == pytest.approx(s.volume_exato, rel=2e-3)
    assert x[0].cortes and not x[0].problema


def test_chapa_de_topo_no_arco(g):
    x, = fazer(g, lgm.TOPO, g.arco, g.p1, espessura=16.0)
    c = chapa(g, x, "CH")
    z, tan = _no_circulo(FACE)
    # o meio da chapa fica onde a tangente chega à face dela que o perfil encosta, a 16 mm do pilar
    assert c.origem == pytest.approx((0.0, FACE + 0.008, z + 0.016 * tan), abs=1e-6) and abs(c.normal[1]) == pytest.approx(1.0)
    _s, v = _vertices(g)
    assert v[:, 1].min() == pytest.approx(FACE + 0.016, abs=1e-6)                  # o perfil para na outra face da chapa
    # a outra ponta, sem ligação, segue no esquadro do eixo: a mesa de cima passa dele
    assert v[:, 1].max() == pytest.approx(2.5 + (R + 0.155) * 2.5 / R, abs=1e-6)


def test_chapa_simples_fura_a_alma_do_arco(g):
    x, = fazer(g, lgm.SIMPLES, g.arco, g.p1)
    f = fb.fabricacao(g.e)
    m, = [m for m in f.barras if m.peca.elemento_id == g.arco.id]
    furos_do_perfil = [q for q in m.peca.furos]
    lugares = furos(g, x, "PF")
    assert len(furos_do_perfil) == len(lugares) >= 2
    p = np.array([m.peca.ponto(q.s, q.u, q.v) for q in furos_do_perfil]) / 1000
    assert sorted(np.round(p[:, 2], 3).tolist()) == pytest.approx(sorted(q[2] for q in lugares), abs=2e-3)
    # todos na alma: entre as mesas, no raio do arco
    assert np.all(np.abs(np.hypot(p[:, 1] - 2.5, p[:, 2] - ALTO) - R) < 0.155 - 0.0097 - 0.016)


def test_emenda_de_topo_entre_arco_e_reta(g):
    """A reta na tangente da ponta do arco: a chapa fica no esquadro das duas."""
    tan = 2.5 / 6.0
    g.e.barras_metalicas.append(r := bm.BarraMetalica("VR", inicio=(0.0, 5.0, 5.0), fim=(0.0, 7.4, 5.0 - 2.4 * tan), perfil=W, funcao="Barra"))
    x, = fazer(g, lgm.EMENDA_TOPO, g.arco, r, espessura=19.0)
    n = np.array(chapa(g, x, "CH").normal)
    assert abs(float(n @ (0.0, 6.0 / R, -2.5 / R))) == pytest.approx(1.0, abs=1e-9)
    s, v = _vertices(g)
    d = (v - np.array([0.0, 5.0, 5.0])) @ (0.0, 6.0 / R, -2.5 / R)
    assert d.max() == pytest.approx(-0.019, abs=1e-6)
    r.fim = (0.0, 7.4, 5.0)                                                       # fora da tangente recusa
    with pytest.raises(lgm.LigacaoInvalida, match="mesma linha"):
        gl.gerar(g.e, x)


def test_os_dois_pes_do_arco_pleno(g):
    g.arco.inicio, g.arco.fim, g.arco.flecha = (1.0, 2.0, 0.0), (5.0, 2.0, 0.0), 2.0
    x, = fazer(g, lgm.BASE, g.arco, espessura=25.0, graute=30.0)
    a, b = chapa(g, x, "CH"), chapa(g, x, "CH-2")
    assert sorted((round(a.origem[0], 6), round(b.origem[0], 6))) == [1.0, 5.0]
    assert a.origem[2] == b.origem[2] == pytest.approx(0.0425)
    _s, v = _vertices(g)
    assert v[:, 2].min() == pytest.approx(0.055, abs=1e-6)


def test_na_fabricacao_o_comprimento_e_o_da_reta_que_se_calandra(g):
    fazer(g, lgm.VIGA_SOLDADA, g.arco, g.p1, onde=ps.OBRA)
    fazer(g, lgm.VIGA_SOLDADA, g.arco, g.e.pilares[3], onde=ps.OBRA)
    m, = [m for m in fb.fabricacao(g.e).barras if m.peca.elemento_id == g.arco.id]
    # a fibra de baixo chega à face no maior ângulo: asen((2,5 − 0,123)/(R − h/2)); na barra reta, R vezes ele, dos dois lados
    assert m.peca.comprimento == pytest.approx(1000 * 2 * R * math.asin((2.5 - FACE) / (R - 0.155)), abs=0.05)
    assert not m.peca.eixo_a_eixo


def test_cantoneiras_no_arco_deitado_na_alma(g):
    """Os furos da viga ficam na tangente que chega à face do pilar, como na chapa simples."""
    x, = fazer(g, lgm.CANTONEIRAS, g.arco, g.p1)
    furos = np.array(next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PF"]).lugares)
    _z, tan = _no_circulo(FACE)
    assert len(furos) >= 2 and np.ptp(furos[:, 1]) < 1e-6 and furos[0, 1] > FACE + 0.01
    assert float(furos[:, 2].mean()) == pytest.approx(_z + (furos[0, 1] - FACE) * tan, abs=0.02)


def test_o_que_ainda_nao_ha(g):
    with pytest.raises(lgm.LigacaoInvalida, match="D-3506"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.TOPO, pecas=[g.vc.id, g.arco.id]))
    with pytest.raises(lgm.LigacaoInvalida, match="chapa de topo"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.TALAS, pecas=[g.arco.id]))
    g.arco.curva_para, g.arco.flecha = bm.DIREITA, 0.02                                            # em planta a alma acompanha a curva
    with pytest.raises(lgm.LigacaoInvalida, match="alma plana"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.SIMPLES, pecas=[g.arco.id, g.p1.id]))
    with pytest.raises(lgm.LigacaoInvalida, match="cantoneiras pedem alma plana"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.CANTONEIRAS, pecas=[g.arco.id, g.p1.id]))


def test_curvar_a_barra_ligada_refaz_a_ligacao(g):
    g.arco.flecha = 0.0
    x, = fazer(g, lgm.TOPO, g.arco, g.p1)
    antes = chapa(g, x, "CH").origem
    g.h.executar(lgm.ajustar_ligacoes(g.e, cp.curvar(g.e, [g.arco.id], flecha=0.5, curva_para=bm.ACIMA)))        # como a janela executa
    depois = chapa(g, x, "CH").origem
    assert antes[2] == pytest.approx(5.0) and depois[2] > 5.0 + 0.9 * (_no_circulo(FACE)[0] - 5.0)
    g.h.desfazer()
    assert chapa(g, x, "CH").origem == pytest.approx(antes)


# --- a barra reta de antes da calandra (CNC) --------------------------------------------------------------------------------------
def _nc(g):
    from estructo.aplicacoes import exportar_cnc as xc
    f = fb.fabricacao(g.e)
    marcas = {m.marca for m in f.marcas if g.arco.id in m.elementos}
    todas = [x for x in xc.linhas(g.e, (), f) if not x.chapa and x.descricao.startswith(W)]
    x, = [x for x in todas if any("calandrar" in a for a in x.avisos)] or [x for x in todas if marcas.intersection(x.conjuntos)]
    return x


@pytest.mark.parametrize("onde", [ps.OBRA, ps.FABRICA])
def test_nc_da_barra_curva_e_o_da_reta(g, onde):
    """Uma ponta com a chapa simples, parafusada na alma; a outra soldada no pilar. Na barra reta cada ponto fica em R vezes o ângulo dele no arco."""
    x, = fazer(g, lgm.SIMPLES, g.arco, g.p1, folga=10.0)
    fazer(g, lgm.VIGA_SOLDADA, g.arco, g.e.pilares[3], onde=onde)
    linha = _nc(g)
    p = linha.peca
    assert p is not None and "6.500 mm" in " ".join(linha.avisos)
    recuo = FACE + 0.010
    a0, a1 = (math.asin((2.5 - s) / (R - 0.155)) for s in (recuo, FACE))
    assert p.comprimento == pytest.approx(1000 * R * (a0 + a1), abs=0.05)
    alma = next(c for c in p.contornos if c.face == "v")
    xs, ys = zip(*((q.x, q.y) for q in alma.pontos))
    # os quatro cantos da alma, na mesa de cima e na de baixo, cada um no ângulo em que a fibra dele chega ao corte; a máquina pode ler a peça virada
    fora = [1000 * R * (a0 - math.asin((2.5 - recuo) / (R + 0.155))), 1000 * R * (a1 - math.asin((2.5 - FACE) / (R + 0.155)))]
    em_cima = [[x for x, y in zip(xs, ys) if abs(y - v) < 0.2] for v in (0.0, 310.0)]
    curta = min(em_cima, key=lambda v: max(v) - min(v))
    assert sorted((min(curta), p.comprimento - max(curta))) == pytest.approx(sorted(fora), abs=0.1)
    # os furos
    lugares = furos(g, x, "PF")
    assert len(p.furos) == len(lugares)
    esperados = []
    for _x, y, z in lugares:
        a, w = math.atan2(2.5 - y, z - ALTO), math.hypot(y - 2.5, z - ALTO) - R
        esperados.append((1000 * R * (a0 - a), 1000 * w + 155.0))
    lidos = [(f.x, f.y) for f in p.furos]
    formas = [sorted((s, t) for s, t in ((q if not vx else p.comprimento - q, r if not vy else 310.0 - r) for q, r in lidos)) for vx in (0, 1) for vy in (0, 1)]
    assert any(np.allclose(q, sorted(esperados), atol=0.1) for q in formas)


def test_nc_so_sai_com_as_duas_pontas_ligadas(g):
    fazer(g, lgm.VIGA_SOLDADA, g.arco, g.p1)
    x = _nc(g)
    assert x.peca is None and "eixo a eixo" in x.avisos[0]


@pytest.mark.parametrize("nivel, sai", [(3.0, True), (0.0, False)])
@pytest.mark.parametrize("para", [bm.ACIMA, bm.ABAIXO])
def test_a_ponta_livre_da_marquise_nao_segura_o_nc(g, nivel, sai, para):
    """Ligada só no pilar: a outra ponta não chega a nada, e a peça acaba nela; no nível mais baixo ela é base, e falta a placa."""
    m = bm.BarraMetalica("MQ1", inicio=(0.0, 0.0, 3.2), fim=(0.0, -4.0, nivel), perfil=W, funcao="Barra", flecha=0.1, curva_para=para)
    g.e.barras_metalicas.append(m)
    fazer(g, lgm.TOPO, m, g.p1)
    f = fb.fabricacao(g.e)
    peca, = [x.peca for x in f.marcas if m.id in x.elementos]
    assert peca.eixo_a_eixo is not sai
    assert max(peca.curva.n, key=abs) > 0                                          # na folha, a curva fica para cima


@pytest.mark.parametrize("fim, sai", [(4.877, False), (4.70, False), (4.0, True)])
def test_a_ponta_perto_de_outra_peca_pede_a_ligacao(g, fim, sai):
    """Encostada na face do segundo pilar, ou a 30 cm do eixo dele, falta a ligação; a 1 m, a ponta é livre."""
    g.arco.fim = (0.0, fim, 5.0)
    fazer(g, lgm.TOPO, g.arco, g.p1)
    assert (_nc(g).peca is not None) is sai


def test_a_barra_reta_volta_ao_arco(g):
    """Ida e volta: o ponto a `s` do meio e `w` do eixo na reta, posto no arco pela fórmula do círculo."""
    from estructo.aco.peca_curva import da_barra
    c, _o = da_barra(g.arco)
    n = np.array([0.0, *c.n])
    for s, w, lado in ((0.0, 0.0, 0.0), (1800.0, 155.0, 82.5), (-2300.0, -120.0, -40.0)):
        a, l_ = s / c.raio, np.cross([1.0, 0.0, 0.0], n)
        p = c.centro + (c.raio + w) * (math.sin(a) * np.array([1.0, 0.0, 0.0]) + math.cos(a) * n) + lado * l_
        q, d = c.na_reta(p, math.cos(a) * n + math.sin(a) * np.array([1.0, 0.0, 0.0]))
        assert q[0] == pytest.approx(s * np.array([1.0, 0.0, 0.0]) + w * n + lado * l_, abs=1e-6) and d[0] == pytest.approx(n)


def test_ligar_por_cliques_na_barra_curva(g):
    """MET.36: o número da ordem dos cliques fica no arco, e não na corda, e o arco oferece só as ligações que aceita."""
    from types import SimpleNamespace

    from PySide6.QtCore import QPointF

    from estructo.aplicacoes import ligar_pecas as lp
    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo_ui.vista_trabalho.ligar import onde_clicou
    b = bm.BarraMetalica("VC9", inicio=(20.0, 0.0, 3.0), fim=(26.0, 0.0, 3.0), perfil=W, flecha=1.0)
    r = bm.BarraMetalica("B9", inicio=(26.0, 0.0, 3.0), fim=(26.0, 4.0, 3.0), perfil=W)
    g.e.barras_metalicas += [b, r]
    peca = next(p for p in av.pecas(g.e) if p.id == b.id)
    quadro = SimpleNamespace(conteudo=SimpleNamespace(pecas=[SimpleNamespace(peca=peca)]),
                             editor=SimpleNamespace(na_tela=lambda p: QPointF(100 * p[0], -100 * p[2])))
    assert onde_clicou(quadro, b.id, None) == pytest.approx((23.0, 0.0, 4.0))
    # triângulo 3-4-5: o centro está em (23; −1) e o clique, a 6 m dele, cai no raio de 5 m
    x, _y, z = onde_clicou(quadro, b.id, QPointF(100 * (23 + 6 * 0.28), -100 * (-1 + 6 * 0.96)))
    assert (x, z) == pytest.approx((23 + 5 * 0.28, -1 + 5 * 0.96), abs=0.02)
    assert not {lgm.NO, lgm.TALAS} & set(lp.servem(g.e, [b.id, r.id]))
