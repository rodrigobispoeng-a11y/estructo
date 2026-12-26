"""MET.32: posição dos perfis de aço em relação à linha lançada. Oráculo: geometria e estática feitas à mão em cada teste.

W 310 × 38,7: h = 310 mm, b = 165 mm. HP 250 × 62,0: h = 246 mm, b = 256 mm (Gerdau, tabela de perfis).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacao import catalogo as cat
from estructo.criterios.catalogo.metalicas import EXCENTRICIDADE
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import posicao_perfis as pp
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.revisoes import calcular_hash
from tests.test_barras_no_portico_met20c2 import _barra, _da, _snap
from tests.test_vistas_de_trabalho_met20c import HP, _galpao

H, B = 0.310, 0.165


def _caixa(e, ident):
    ps = pa.prismas(e, {ident}, inteiras=True)
    return np.min([x.caixa[0] for x in ps], axis=0), np.max([x.caixa[1] for x in ps], axis=0)


def _aplicar(p, dif):
    h = cm.Historico(p)
    h.executar(dif)
    return h


# --- a geometria --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("plano", "altura", "y", "z"), [
    ("Meio", "Meio", (-B / 2, B / 2), (2 - H / 2, 2 + H / 2)), ("Direita", "Abaixo", (-B, 0.0), (2 - H, 2.0)),
    ("Esquerda", "Acima", (0.0, B), (2.0, 2 + H)), ("Meio", "Acima", (-B / 2, B / 2), (2.0, 2 + H))])
def test_nove_posicoes_da_barra_que_vai_para_x(plano, altura, y, z):
    """Quem olha para +X tem −Y à direita."""
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0))
    _aplicar(p, pp.posicionar(e, [b.id], pos_plano=plano, pos_altura=altura))
    lo, hi = _caixa(e, b.id)
    assert (lo[1], hi[1]) == pytest.approx(y) and (lo[2], hi[2]) == pytest.approx(z) and (lo[0], hi[0]) == pytest.approx((1.0, 5.0))
    assert (b.inicio, b.fim) == ((1.0, 0.0, 2.0), (5.0, 0.0, 2.0))                               # a linha não muda


def test_giro_de_90_troca_as_medidas_e_fica_do_mesmo_lado():
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0))
    h = _aplicar(p, pp.posicionar(e, [b.id], pos_plano="Direita", pos_altura="Acima"))
    h.executar(pp.posicionar(e, [b.id], girar=math.pi / 2))
    lo, hi = _caixa(e, b.id)
    assert (lo[1], hi[1]) == pytest.approx((-H, 0.0)) and (lo[2], hi[2]) == pytest.approx((2.0, 2 + B))
    h.executar(pp.posicionar(e, [b.id], girar=math.pi / 2))
    h.executar(pp.posicionar(e, [b.id], girar=math.pi / 2))
    h.executar(pp.posicionar(e, [b.id], girar=math.pi / 2))
    assert b.angulo == pytest.approx(0.0, abs=1e-9)


def test_barra_de_prumo_usa_os_lados_da_planta():
    p, e = _galpao()
    b = _barra(e, (20.0, 3.0, 0.0), (20.0, 3.0, 4.0))
    _aplicar(p, pp.posicionar(e, [b.id], pos_plano="Direita", pos_altura="Acima"))
    lo, hi = _caixa(e, b.id)
    assert lo[:2] == pytest.approx((20.0, 3.0)) and sorted(hi[:2] - lo[:2]) == pytest.approx(sorted((B, H)))
    c = _barra(e, (20.0, 3.0, 4.0), (20.0, 3.0, 0.0), pos_plano="Direita", pos_altura="Acima")    # lançada de cima para baixo: os mesmos lados
    assert _caixa(e, c.id)[0][:2] == pytest.approx((20.0, 3.0))


def test_deslocamentos_e_pontas_no_perfil_na_massa_e_na_fabricacao():
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0))
    m = bm.massa(b)
    _aplicar(p, pp.posicionar(e, [b.id], desloc_lateral=0.05, desloc_altura=-0.02, ponta_inicio=0.10, ponta_fim=-0.25))
    lo, hi = _caixa(e, b.id)
    assert lo == pytest.approx((0.9, -0.05 - B / 2, 1.98 - H / 2)) and hi == pytest.approx((4.75, -0.05 + B / 2, 1.98 + H / 2))
    assert bm.massa(b) == pytest.approx(m * 3.85 / 4.0)
    assert b.comprimento == pytest.approx(4.0) and bm.comprimento_montado(b) == pytest.approx(3.85)
    a, z = bm.eixo_montado(b)
    assert [*bm.linha_de(b, a, z)[0], *bm.linha_de(b, a, z)[1]] == pytest.approx([1.0, 0.0, 2.0, 5.0, 0.0, 2.0])
    assert next(m for m in fb.fabricacao(e).barras if b.id in m.elementos).peca.comprimento == pytest.approx(3850.0, abs=0.5)


def test_valores_invalidos_sao_recusados():
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0))
    for campos in ({"ponta_inicio": -2.0, "ponta_fim": -2.0}, {"desloc_lateral": 6.0}, {"desloc_altura": math.nan}):
        with pytest.raises(cm.ComandoRecusado):
            cm.Historico(p).executar(pp.posicionar(e, [b.id], **campos))
    with pytest.raises(cm.ComandoRecusado):
        pp.posicionar(e, [b.id], pos_plano="Acima")


def test_posicao_padrao_nao_muda_o_modelo_gravado():
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0))
    antes = calcular_hash(p, e)
    h = _aplicar(p, pp.posicionar(e, [b.id], pos_plano="Direita", desloc_altura=0.03))
    assert calcular_hash(p, e) != antes
    lido = de_dicionario(para_dicionario(p)).edificios[0].barras_metalicas[0]
    assert (lido.pos_plano, lido.desloc_altura) == ("Direita", 0.03)
    h.desfazer()
    assert bm.posicao_de(b) == ()


@pytest.mark.parametrize("de_prumo", [False, True])
def test_girar_e_espelhar_levam_o_perfil_junto(de_prumo):
    """O contorno do perfil depois da transformação é o de antes transformado."""
    _p, e = _galpao()
    fim = (20.0, 3.0, 4.0) if de_prumo else (24.0, 5.0, 1.0)
    for espelho, f in ((False, lambda q: (10.0 - q[1], q[0] - 3.0)), (True, lambda q: (-q[0], q[1]))):
        b = _barra(e, (20.0, 3.0, 0.0), fim, pos_plano="Direita", pos_altura="Acima", desloc_lateral=0.04)
        antes = np.vstack([x.faces[0] for x in pa.prismas(e, {b.id}, inteiras=True)])
        bm.transformar_em_planta(b, f, espelho)
        depois = np.vstack([x.faces[0] for x in pa.prismas(e, {b.id}, inteiras=True)])
        alvo = np.array([(*f(q[:2]), q[2]) for q in antes])
        assert all(np.min(np.linalg.norm(depois - q, axis=1)) < 1e-6 for q in alvo)


# --- a viga e o pilar do pavimento ----------------------------------------------------------------------------------------
def test_viga_usa_alinhamento_excentricidade_e_rebaixo():
    """A planta está a 4 m: a viga de sempre tem a face de cima na linha."""
    p, e = _galpao()
    v = e.pavimentos[1].vigas[0]
    assert pp.ler(e, [v.id]) == {"pos_plano": "Meio", "pos_altura": "Abaixo", "desloc_lateral": 0.0, "desloc_altura": 0.0}
    h = _aplicar(p, pp.posicionar(e, [v.id], pos_altura="Acima", pos_plano="Direita"))
    lo, hi = _caixa(e, v.id)
    assert (lo[2], hi[2]) == pytest.approx((4.0, 4.0 + H), abs=1e-3) and (lo[1], hi[1]) == pytest.approx((-B, 0.0), abs=1e-3)
    h.executar(pp.posicionar(e, [v.id], lateral=0.03, altura=0.01))
    lo, hi = _caixa(e, v.id)
    assert (lo[2], hi[1]) == pytest.approx((4.01, -0.03), abs=1e-3)
    assert pp.ler(e, [v.id])["desloc_lateral"] == pytest.approx(0.03) and pp.ler(e, [v.id])["pos_altura"] == "Acima"
    with pytest.raises(cm.ComandoRecusado, match="não gira"):
        pp.posicionar(e, [v.id], girar=1.0)


def test_pilar_no_canto_gira_sem_sair_do_lado():
    p, e = _galpao()
    q = e.pilares[0]
    h = _aplicar(p, pp.posicionar(e, [q.id], pos_plano="Direita", pos_altura="Acima"))
    assert q.insercao == "Canto 1"
    for _k in range(4):
        lo, _hi = _caixa(e, q.id)
        assert lo[:2] == pytest.approx((q.x, q.y), abs=1e-6)
        assert (pp.ler(e, [q.id])["pos_plano"], pp.ler(e, [q.id])["pos_altura"]) == ("Direita", "Acima")
        h.executar(pp.posicionar(e, [q.id], girar=math.pi / 2))
    with pytest.raises(cm.ComandoRecusado, match="quatro cantos"):
        pp.posicionar(e, [q.id], pos_plano="Meio", pos_altura="Acima")


def test_varias_pecas_num_desfazer_so_e_leitura_misturada():
    p, e = _galpao()
    a, b = (_barra(e, (0.0, y, 2.0), (6.0, y, 2.0)) for y in (0.0, 5.0))
    q = e.pilares[0]
    h = _aplicar(p, pp.posicionar(e, [a.id], pos_altura="Acima"))
    assert pp.ler(e, [a.id, b.id])["pos_altura"] is None and pp.ler(e, [a.id, b.id])["pos_plano"] == "Meio"
    h.executar(pp.posicionar(e, [a.id, b.id, q.id], altura=0.05))                                 # o pilar não se desloca por aqui: fica
    assert (a.desloc_altura, b.desloc_altura, q.insercao) == (0.05, 0.05, "Centro")
    h.desfazer()
    assert a.desloc_altura == b.desloc_altura == 0.0 and a.pos_altura == "Acima"
    with pytest.raises(cm.ComandoRecusado, match="aço"):
        pp.posicionar(e, [], altura=0.1)


# --- encostar -------------------------------------------------------------------------------------------------------------
def test_encostar_a_terca_em_cima_da_viga_inclinada():
    """Banzo a 20 %: a face de cima dele fica a H/2 da linha, na normal; a terça lançada no mesmo eixo sobe H/2 e fica do lado de cima."""
    p, e = _galpao()
    caibro = _barra(e, (3.0, 0.0, 7.0), (3.0, 5.0, 8.0))
    normal = np.array((0.0, -1.0, 5.0)) / math.sqrt(26.0)
    terca = _barra(e, (0.0, 2.5, 7.5), (6.0, 2.5, 7.5), perfil=HP, angulo=bm.giro_para((0.0, 2.5, 7.5), (6.0, 2.5, 7.5), tuple(normal)))
    _aplicar(p, pp.encostar(e, [terca.id], caibro.id, pp.EM_CIMA))
    assert terca.pos_altura == "Acima" and terca.desloc_altura == pytest.approx(H / 2, abs=1e-6)
    alturas = [(f - (3.0, 2.5, 7.5)) @ normal for f in pa.prismas(e, {terca.id}, inteiras=True)[0].faces[:2]]
    assert np.min(alturas) == pytest.approx(H / 2, abs=1e-6)
    _aplicar(p, pp.encostar(e, [terca.id], caibro.id, pp.EMBAIXO, 0.01))
    alturas = [(f - (3.0, 2.5, 7.5)) @ normal for f in pa.prismas(e, {terca.id}, inteiras=True)[0].faces[:2]]
    assert np.max(alturas) == pytest.approx(-H / 2 - 0.01, abs=1e-6)


def test_encostar_ao_lado_do_pilar_e_recusas():
    """A longarina na linha dos pilares (HP 250, de 256 × 246 mm) passa para fora deles."""
    p, e = _galpao()
    longarina = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0))
    q = e.pilares[0]
    meia = _caixa(e, q.id)[1][1]
    assert meia in (pytest.approx(0.123), pytest.approx(0.128))
    _aplicar(p, pp.encostar(e, [longarina.id], q.id, pp.A_DIREITA))                                # à direita de +X: −Y
    assert _caixa(e, longarina.id)[1][1] == pytest.approx(-meia)
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [longarina.id], q.id, pp.EM_CIMA)
    longe = _barra(e, (30.0, 0.0, 2.0), (36.0, 0.0, 2.0))
    with pytest.raises(cm.ComandoRecusado, match="não passa perto"):
        pp.encostar(e, [longe.id], q.id, pp.A_DIREITA)
    with pytest.raises(cm.ComandoRecusado, match="não encostam"):
        pp.encostar(e, [e.pavimentos[1].vigas[0].id], q.id)


# --- o pórtico (D-3390) ----------------------------------------------------------------------------------------------------
def test_barra_em_balanco_com_o_perfil_ao_lado_da_linha():
    """De prumo, 4 m, 3 kN/m, engastada no pé: P = 12 kN no eixo do perfil, a 0,20 m da linha: M = 12 × 0,20 = 2,4 kN·m no apoio."""
    p, e = _galpao()
    b = _barra(e, (20.0, 3.0, 0.0), (20.0, 3.0, 4.0), carga_permanente=3.0, desloc_lateral=0.20)

    def apoio():
        s = _snap(p, e)
        barra, = _da(s, b.id)
        no = next(n for n in (barra.no_i, barra.no_j) if any(v.no == n for v in s.vinculos))
        return ss.resolver_snapshot(s, "Permanente").reacoes[no]
    r = apoio()
    assert abs(r[2]) == pytest.approx(12.0) and abs(r[4]) == pytest.approx(2.4) and abs(r[3]) < 1e-9
    p.criterios = [c for c in p.criterios if c.chave != EXCENTRICIDADE] + [Criterio(EXCENTRICIDADE, "Não", "edifício", e.id)]
    r = apoio()
    assert abs(r[2]) == pytest.approx(12.0) and max(map(abs, r[3:])) < 1e-9


def test_travessa_biarticulada_deslocada_mantem_o_cortante():
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_permanente=2.0,
               pos_altura="Acima", ponta_inicio=-0.1, ponta_fim=-0.1)
    s = _snap(p, e)
    b, = _da(s, t.id)
    f = ss.resolver_snapshot(s, "Permanente").esforcos[b.id]
    assert abs(f[2]) == pytest.approx(6.0) and abs(f[8]) == pytest.approx(6.0)                     # 2 × 6 / 2: as pontas não mudam o vão


# --- a macro, a ponte e a IA -------------------------------------------------------------------------------------------------
def test_macro_refeita_guarda_a_posicao_e_nao_deixa_girar():
    from tests.test_macros_metalicas_met20d import H as PE
    from tests.test_macros_metalicas_met20d import _galpao as galpao
    from tests.test_macros_metalicas_met20d import _tesoura
    p, e = galpao()
    h = cm.Historico(p)
    _tesoura(e)
    x = cj.ConjuntoMetalico("X1", cj.VERTICAL, [(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 5.0, PE), (0.0, 0.0, PE)], (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    h.executar(cj.lancar(e, x))
    macro = next(c for c in e.conjuntos_metalicos if c.tipo == cj.VERTICAL)
    ids = list(macro.barras.values())
    h.executar(pp.posicionar(e, ids, pos_plano="Direita", desloc_lateral=0.02))
    with pytest.raises(cm.ComandoRecusado, match="macro"):
        pp.posicionar(e, ids, girar=math.pi / 2)
    h.executar(cj.lancar(e, replace(macro, parametros={**macro.parametros, "topo": True, "arranjo": cj.V_INVERTIDO})))
    macro = next(c for c in e.conjuntos_metalicos if c.tipo == cj.VERTICAL)
    barras = [b for b in e.barras_metalicas if b.id in macro.barras.values()]
    assert set(macro.barras.values()) != set(ids) and {(b.pos_plano, b.desloc_lateral) for b in barras} == {("Direita", 0.02)}
    tesoura = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TESOURA)
    with pytest.raises(cm.ComandoRecusado, match="macro"):
        pp.posicionar(e, list(tesoura.barras.values()), altura=0.1)


def test_ponte_com_o_tekla_manda_o_perfil_e_volta_na_linha():
    from estructo.tekla.atualizar import planejar
    from estructo.tekla.enviar import edificio_para_tekla
    from tests.tekla_de_mentira import leitura
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0), pos_altura="Acima", ponta_fim=0.1)
    a, z = bm.eixo_montado(b)
    assert (*a, *z) == pytest.approx((1.0, 0.0, 2 + H / 2, 5.1, 0.0, 2 + H / 2))
    lido = leitura(edificio_para_tekla(e), True)
    assert planejar(e, lido).diferenca.vazia
    peca = next(q for q in lido["pecas"] if q["nome"] == b.nome)
    for q in (*peca["linha"], *(peca[k] for k in ("inicio", "fim", "minimo", "maximo") if k in peca)):
        q[1] += 500.0                                                                             # mm: no Tekla andou meio metro em Y
    _aplicar(p, planejar(e, lido).diferenca)
    assert (*b.inicio, *b.fim) == pytest.approx((1.0, 0.5, 2.0, 5.0, 0.5, 2.0), abs=1e-6)
    assert (b.pos_altura, b.ponta_fim) == ("Acima", 0.1)


def test_ferramentas_da_ia():
    p, e = _galpao()
    b = _barra(e, (1.0, 0.0, 2.0), (5.0, 0.0, 2.0))
    _aplicar(p, cat.CATALOGO["posicionar_perfis"].funcao(e, [b.id], {"pos_plano": "Esquerda"}))
    assert b.pos_plano == "Esquerda"
    _aplicar(p, cat.CATALOGO["encostar_perfis"].funcao(e, [b.id], e.pilares[0].id, "À esquerda"))
    assert b.desloc_lateral < 0.0
    with pytest.raises(cm.ComandoRecusado):
        cat.CATALOGO["posicionar_perfis"].funcao(e, [b.id], {"lado": 1})
