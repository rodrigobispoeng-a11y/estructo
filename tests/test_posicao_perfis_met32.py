"""MET.32: posição dos perfis de aço em relação à linha lançada. Oráculo: geometria e estática feitas à mão em cada teste.

W 310 × 38,7: h = 310 mm, b = 165 mm. HP 250 × 62,0: h = 246 mm, b = 256 mm (Gerdau, tabela de perfis).
"""
from __future__ import annotations

import copy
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
from estructo.modelo import elementos as el
from estructo.modelo import posicao_perfis as pp
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.revisoes import calcular_hash
from tests.test_barras_no_portico_met20c2 import _barra, _da, _snap
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao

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


@pytest.mark.parametrize("perfil", ["W 200 × 15,0", "U 200 × 75 × 4,75", "Ue 200 × 75 × 25 × 2,65", 'L 2" × 1/4"', '2L 2" × 1/4" (6,3 mm)', "TR 100 × 50 × 3,00"])
@pytest.mark.parametrize("de_prumo", [False, True])
def test_girar_e_espelhar_levam_o_perfil_junto(de_prumo, perfil):
    """O contorno do perfil depois da transformação é o de antes transformado."""
    _p, e = _galpao()
    fim = (20.0, 3.0, 4.0) if de_prumo else (24.0, 5.0, 1.0)
    for espelho, f in ((False, lambda q: (10.0 - q[1], q[0] - 3.0)), (True, lambda q: (-q[0], q[1]))):
        b = _barra(e, (20.0, 3.0, 0.0), fim, pos_plano="Direita", pos_altura="Acima", desloc_lateral=0.04, angulo=0.3, perfil=perfil)
        antes = np.vstack([np.vstack(x.faces[:2]) for x in pa.prismas(e, {b.id}, inteiras=True)])
        bm.transformar_em_planta(b, f, espelho)
        depois = np.vstack([np.vstack(x.faces[:2]) for x in pa.prismas(e, {b.id}, inteiras=True)])
        alvo = np.array([(*f(q[:2]), q[2]) for q in antes])
        assert all(np.min(np.linalg.norm(depois - q, axis=1)) < 1e-6 for q in alvo)


def test_quarto_de_volta_leva_o_vinculo_personalizado():
    """Solto só em X, o apoio passa a correr em Y; em 180° fica como está."""
    from estructo.modelo import nos_metalicos as nm
    n = nm.NoMetalico(vinculo=nm.OUTRO, restricoes=(False, True, True, True, False, False))
    nm.transformar_em_planta(n, lambda q: (-q[1], q[0]))
    assert n.restricoes == (True, False, True, False, True, False)
    nm.transformar_em_planta(n, lambda q: (-q[0], -q[1]))
    assert n.restricoes == (True, False, True, False, True, False)


@pytest.mark.parametrize("copiar", [False, True])
@pytest.mark.parametrize("perfil, fim", [("U 200 × 75 × 4,75", (4.0, 0.0, 0.0)), ("W 200 × 15,0", (0.0, 0.0, 4.0)), ("W 200 × 15,0", (4.0, 0.0, 0.0))])
def test_espelhar_leva_o_recorte_da_ligacao(perfil, fim, copiar):
    """O recorte tira de 60 a 100 mm do eixo, na altura da seção: no espelho, o meio dele é o reflexo do de antes."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.ligacoes_modelo import LigacaoMetalica
    _p, e = _galpao()
    b, outra = _barra(e, (0.0, 0.0, 0.0), fim, perfil=perfil), _barra(e, (0.0, 0.0, 0.0), (0.0, 4.0, 1.0))
    e.ligacoes_metalicas.append(LigacaoMetalica(nome="LG1", pecas=[b.id, outra.id], recortes=[(b.id, (0.0, 0.0, 0.0), tuple(c / 40 for c in fim), 0.06, 0.10)],
                                                desvios=[(b.id, 0, (0.0, 0.03, 0.0))]))

    def meio(e, x):
        i, p, q, v0, v1 = x.recortes[0]
        b = next(b for b in e.barras_metalicas if b.id == i)
        v = bm.eixos_locais(b.inicio, b.fim, b.angulo)[2]
        return np.add(np.add(p, q) / 2, np.multiply(v, (v0 + v1) / 2))
    antes = meio(e, e.ligacoes_metalicas[0])
    cm.aplicar(e, cm.espelhar(e, [b.id, outra.id, e.ligacoes_metalicas[0].id], (1.0, 1.0), (2.0, 1.0), apagar_originais=not copiar))
    x = e.ligacoes_metalicas[-1]
    assert meio(e, x) == pytest.approx([antes[0], 2.0 - antes[1], antes[2]])
    i, k, d = x.desvios[0]
    b = next(b for b in e.barras_metalicas if b.id == i)
    assert (b.inicio, b.fim)[k] == pytest.approx((0.0, 2.0, 0.0)) and d == pytest.approx((0.0, -0.03, 0.0))        # a ponta que se desvia é a mesma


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
    with pytest.raises(cm.ComandoRecusado, match="pilar do pavimento não encosta"):
        pp.encostar(e, [e.pilares[1].id], q.id)


def _viga(e, pontos, pav: int = 1, **campos):
    v = el.Viga(nome=f"V{len(e.pavimentos[pav].vigas) + 1}", pontos=pontos, perfil=HP, **campos)
    e.pavimentos[pav].vigas.append(v)
    return v


def test_encostar_a_viga_do_pavimento_em_cima_e_embaixo_de_outra():
    """V1 é W 310 × 38,7 com o topo a 4,00 m: o fundo fica a 3,69 m. A viga HP 250 (246 mm) atravessa em cima, de 4,00 a 4,246, ou embaixo, até 3,69."""
    p, e = _galpao()
    apoio, outra = e.pavimentos[1].vigas[:2]
    v = _viga(e, [(3.0, -1.0), (3.0, 6.0)])
    linha = list(v.pontos)
    h = _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EM_CIMA))
    assert v.dfs == pytest.approx(-0.246) and v.excentricidade == 0.0 and v.alinhamento == "Eixo" and v.pontos == linha
    lo, hi = _caixa(e, v.id)
    assert (lo[2], hi[2]) == pytest.approx((4.0, 4.246)) and (lo[1], hi[1]) == pytest.approx((-1.0, 6.0))
    assert len(pa.prismas(e, {v.id}, inteiras=True)) == 1                                          # passa inteira por cima das duas
    assert not pp.encostar(e, [v.id], outra.id, pp.EM_CIMA).alterados                              # já está encostada
    h.desfazer()
    assert v.dfs == 0.0
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EMBAIXO, 0.01))
    assert _caixa(e, v.id)[1][2] == pytest.approx(3.69 - 0.01)


def test_encostar_a_viga_ao_lado_do_pilar():
    """V1 passa pelo eixo dos pilares e vai para fora deles: a face dela fica na face do pilar, sem mudar o nível."""
    p, e = _galpao()
    v, q = e.pavimentos[1].vigas[0], e.pilares[1]
    face = _caixa(e, q.id)
    _aplicar(p, pp.encostar(e, [v.id], q.id, pp.A_DIREITA))                                        # a viga vai para +X: a direita é −Y
    lo, hi = _caixa(e, v.id)
    assert (lo[1], hi[1]) == pytest.approx((face[0][1] - B, face[0][1])) and (lo[2], hi[2]) == pytest.approx((4 - H, 4.0))
    assert v.alinhamento == "Face superior" and v.dfs == 0.0 and v.pontos == [(0.0, 0.0), (6.0, 0.0), (12.0, 0.0)]
    _aplicar(p, pp.encostar(e, [v.id], q.id, pp.A_ESQUERDA, 0.02))
    assert _caixa(e, v.id)[0][1] == pytest.approx(face[1][1] + 0.02)
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [v.id], q.id, pp.EM_CIMA)
    longe = _viga(e, [(30.0, 0.0), (36.0, 0.0)])
    with pytest.raises(cm.ComandoRecusado, match="não passa perto"):
        pp.encostar(e, [longe.id], q.id, pp.A_DIREITA)


@pytest.mark.parametrize("lado", [pp.EM_CIMA, pp.EMBAIXO])
def test_encostar_a_viga_inclinada_do_pavimento(lado):
    """Rampa 3-4-5 (sobe 3 em 4) sobre uma barra: a face da viga, na normal dela, toca a face da barra, e as duas pontas andam o mesmo a prumo."""
    p, e = _galpao()
    barra = _barra(e, (2.0, -1.0, 4.2), (2.0, 1.0, 4.2))
    v = _viga(e, [(0.0, 0.0), (4.0, 0.0)], dfs=1.0, dfs_fim=-2.0)
    _aplicar(p, pp.encostar(e, [v.id], barra.id, lado))
    assert v.dfs_fim - v.dfs == pytest.approx(-3.0)
    normal = np.array((-0.6, 0.0, 0.8))
    da_viga, da_barra = (np.concatenate([f @ normal for x in pa.prismas(e, {i}, inteiras=True) for f in x.faces[:2]]) for i in (v.id, barra.id))
    assert da_viga.max() - da_viga.min() == pytest.approx(0.246, abs=1e-6)
    if lado == pp.EM_CIMA:
        assert da_viga.min() == pytest.approx(da_barra.max(), abs=2e-6)
    else:
        assert da_viga.max() == pytest.approx(da_barra.min(), abs=2e-6)


@pytest.mark.parametrize("volta", [False, True])
@pytest.mark.parametrize(("lado", "folga"), [(pp.EM_CIMA, 0.0), (pp.EMBAIXO, 0.01)])
def test_encostar_a_viga_inclinada_em_apoio_obliquo(lado, folga, volta):
    """Rampa 3-4-5 sobre uma barra a 45° em planta, com o topo a 4,355 e o fundo a 4,045 m. O meio da mesa da viga corta a borda da mesa da barra a
    (B/2)·√2 do cruzamento, na horizontal, e ali tem a cota dela: a mais alta em cima, a mais baixa embaixo. O sentido da viga não importa."""
    p, e = _galpao()
    barra = _barra(e, (1.0, -1.0, 4.2), (3.0, 1.0, 4.2))
    pontos, niveis = [(0.0, 0.0), (4.0, 0.0)], (1.0, -2.0)
    v = _viga(e, pontos[::-1] if volta else pontos, dfs=niveis[volta], dfs_fim=niveis[not volta])
    _aplicar(p, pp.encostar(e, [v.id], barra.id, lado, folga))
    sinal = 1 if lado == pp.EM_CIMA else -1
    borda = 4.2 + sinal * H / 2                                    # em cima, a borda que a rampa toca é a de trás, onde ela está mais baixa
    na_borda = 2.0 - sinal * B / 2 * math.sqrt(2)
    topo = 4.0 - (v.dfs_fim if volta else v.dfs) + 0.75 * na_borda
    face = topo - (0.246 * 1.25 if lado == pp.EM_CIMA else 0.0)
    assert face == pytest.approx(borda + sinal * folga * 1.25, abs=2e-6)
    assert not pp.encostar(e, [v.id], barra.id, lado, folga).alterados


def test_encostar_no_lance_certo_do_pilar_e_na_face_da_chapa():
    from estructo.modelo import pecas_soldadas as ps
    p, e = _galpao()
    q = e.pilares[1]
    q.lances[1].perfil = W                                         # 310 mm acima do mezanino, 246 ou 256 abaixo
    v = e.pavimentos[1].vigas[0]
    v.dfs = -0.4                                                   # de 4,09 a 4,40 m: ao lado do lance de cima
    _aplicar(p, pp.encostar(e, [v.id], q.id, pp.A_DIREITA))
    lance = next(x for x in pa.prismas(e, {q.id}, inteiras=True) if x.s0 >= 4.0 - 1e-6)
    assert _caixa(e, v.id)[1][1] == pytest.approx(lance.caixa[0][1], abs=1e-6)
    chapa = ps.ChapaMetalica(origem=(3.0, 5.0, 4.5), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0),
                             contorno=[(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)])
    e.chapas_metalicas.append(chapa)
    outra, barra = e.pavimentos[1].vigas[1], _barra(e, (0.0, 5.0, 4.5), (6.0, 5.0, 4.5))
    _aplicar(p, pp.encostar(e, [outra.id, barra.id], chapa.id, pp.EM_CIMA))
    topo = _caixa(e, chapa.id)[1][2]
    assert _caixa(e, outra.id)[0][2] == pytest.approx(topo) and _caixa(e, barra.id)[0][2] == pytest.approx(topo)


@pytest.mark.parametrize("graus", [0.0, 6.0, 12.0])
def test_encostar_a_viga_inclinada_em_apoio_quase_paralelo(graus):
    """Rampa 3-4-5 com o apoio de 1 m, de topo a 4,355 m, quase no eixo dela em planta: em cima, quem toca é o começo do apoio, onde a rampa está
    mais baixa. O começo é a ponta dele ou, com giro maior, a borda da mesa, o que vier depois."""
    p, e = _galpao()
    a = math.radians(graus)
    c, s = 0.5 * math.cos(a), 0.5 * math.sin(a)
    barra = _barra(e, (1.5 - c, -s, 4.2), (1.5 + c, s, 4.2))
    v = _viga(e, [(0.0, 0.0), (4.0, 0.0)], dfs=1.0, dfs_fim=-2.0)
    _aplicar(p, pp.encostar(e, [v.id], barra.id, pp.EM_CIMA))
    x = 1.5 - (min(0.5 / math.cos(a), B / 2 / math.sin(a)) if graus else 0.5)
    assert 4.0 - v.dfs + 0.75 * x - 0.246 * 1.25 == pytest.approx(4.2 + H / 2, abs=2e-6)
    assert not pp.encostar(e, [v.id], barra.id, pp.EM_CIMA).alterados


@pytest.mark.parametrize("repeticoes", [1, 2])
@pytest.mark.parametrize("volta", [False, True])
def test_encostar_a_viga_inclinada_em_apoio_de_varias_partes(repeticoes, volta):
    """V1 é partida pelo P2 e o topo dela está a 4,00 m. A viga ao longo dela cai 0,40 m em 12 m: a ponta mais baixa é a que toca, na borda da
    parte de lá, a uma distância `x` da ponta."""
    p, e = _galpao()
    e.pavimentos[1].repeticoes, e.pavimentos[2].cota = repeticoes, 7.0 + 4.0 * (repeticoes - 1)
    v1 = e.pavimentos[1].vigas[0]
    partes = pa.prismas(e, {v1.id}, inteiras=True)
    assert len(partes) == 2 * repeticoes
    x = min(q.caixa[0][0] for q in partes)
    v = _viga(e, [(0.0, 0.0), (12.0, 0.0)], dfs=0.2 if volta else -0.2, dfs_fim=-0.2 if volta else 0.2)
    _aplicar(p, pp.encostar(e, [v.id], v1.id, pp.EM_CIMA))
    cai = 0.4 / 12.0
    assert -max(v.dfs, v.dfs_fim) + cai * x - 0.246 * math.hypot(1.0, cai) == pytest.approx(0.0, abs=2e-6)
    assert not pp.encostar(e, [v.id], v1.id, pp.EM_CIMA).alterados


def test_encostar_a_viga_inclinada_na_dupla_cantoneira():
    """Os dois perfis da dupla cantoneira contam: a face da viga fica acima dos dois e toca um deles, nos dois sentidos do caimento."""
    from estructo.modelo.perfis_metalicos import catalogo, contornos
    nome = next(n for n, q in catalogo().items() if len(contornos(q)) == 2)
    for quedas in ((-0.2, 0.2), (0.2, -0.2)):
        p, e = _galpao()
        barra = _barra(e, (2.0, -1.0, 4.0), (2.0, 1.0, 4.0), perfil=nome)
        v = _viga(e, [(0.0, 0.0), (4.0, 0.0)], dfs=quedas[0], dfs_fim=quedas[1])
        _aplicar(p, pp.encostar(e, [v.id], barra.id, pp.EM_CIMA))
        cai = (v.dfs_fim - v.dfs) / 4.0
        cantos = np.concatenate([np.concatenate(q.faces[:2]) for q in pa.prismas(e, {barra.id}, inteiras=True)])
        fundo = 4.0 - v.dfs - cai * cantos[:, 0] - 0.246 * math.hypot(1.0, cai)
        assert np.min(fundo - cantos[:, 2]) == pytest.approx(0.0, abs=2e-6)
        assert not pp.encostar(e, [v.id], barra.id, pp.EM_CIMA).alterados


def test_encostar_a_viga_em_apoio_paralelo_curto():
    """A viga de 12 m sobre um apoio de 1,5 m na ponta; a inclinada que não passa por ele é recusada."""
    p, e = _galpao()
    barra = _barra(e, (0.0, 2.0, 3.5), (1.5, 2.0, 3.5))
    v = _viga(e, [(0.0, 2.0), (12.0, 2.0)])
    _aplicar(p, pp.encostar(e, [v.id], barra.id, pp.EM_CIMA))
    assert _caixa(e, v.id)[0][2] == pytest.approx(3.5 + H / 2)
    longe = _viga(e, [(2.0, 2.0), (12.0, 2.0)], dfs=0.0, dfs_fim=1.0)
    with pytest.raises(cm.ComandoRecusado, match="não passa por cima"):
        pp.encostar(e, [longe.id], barra.id, pp.EM_CIMA)


def _na_direcao(e, b, lado):
    """(u, d): ao longo da barra e na direção em que ela encosta."""
    direita, cima, _q = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
    u = np.subtract(b.fim, b.inicio) / b.comprimento
    return u, np.array({pp.EM_CIMA: cima, pp.EMBAIXO: np.negative(cima), pp.A_DIREITA: direita, pp.A_ESQUERDA: np.negative(direita)}[lado])


def _folga_da_barra(e, b, apoio, lado):
    """m, da face da barra ao ponto mais saliente do apoio, entre as pontas dela; os cantos do apoio bastam quando ele cruza a barra no esquadro."""
    u, d = _na_direcao(e, b, lado)
    cantos = np.concatenate([np.concatenate(q.faces[:2]) for q in pa.prismas(e, {apoio}, inteiras=True)]) - b.inicio
    s = cantos @ u
    face = min((f - b.inicio) @ d for q in pa.prismas(e, {b.id}, inteiras=True) for f in np.concatenate(q.faces[:2]))
    return face - np.max((cantos @ d)[(s >= -1e-9) & (s <= b.comprimento + 1e-9)])


def _duplas():
    from estructo.modelo.perfis_metalicos import catalogo, contornos
    return [n for n, q in catalogo().items() if len(contornos(q)) == 2]


@pytest.mark.parametrize("perfil", [_duplas()[0], _duplas()[-1]])
@pytest.mark.parametrize("lado", [pp.EM_CIMA, pp.EMBAIXO])
@pytest.mark.parametrize("sobe", [0.75, -0.75, 0.1, -0.1])
def test_encostar_a_barra_inclinada_na_dupla_cantoneira(perfil, lado, sobe):
    """A barra cruza os dois perfis no esquadro: a face dela toca um canto de um deles, e nenhum canto do outro passa dela."""
    p, e = _galpao()
    apoio = _barra(e, (2.0, -1.0, 4.0), (2.0, 1.0, 4.0), perfil=perfil)
    b = _barra(e, (0.0, 0.0, 4.0 - 2 * sobe), (4.0, 0.0, 4.0 + 2 * sobe), perfil=HP)
    _aplicar(p, pp.encostar(e, [b.id], apoio.id, lado))
    assert _folga_da_barra(e, b, apoio.id, lado) == pytest.approx(0.0, abs=2e-6)
    assert not pp.encostar(e, [b.id], apoio.id, lado).alterados


@pytest.mark.parametrize("volta", [False, True])
@pytest.mark.parametrize("lado", [pp.EM_CIMA, pp.EMBAIXO])
def test_encostar_a_barra_inclinada_na_viga_partida_pelo_pilar(lado, volta):
    """V1, de 3,69 a 4,00 m, é partida pelo P2. A barra ao longo dela cai 0,40 m em 12 m: em cima toca a ponta da parte onde está mais baixa e
    embaixo, a da outra."""
    p, e = _galpao()
    v1 = e.pavimentos[1].vigas[0]
    assert len(pa.prismas(e, {v1.id}, inteiras=True)) == 2
    b = _barra(e, (0.0, 0.0, 3.8 if volta else 4.2), (12.0, 0.0, 4.2 if volta else 3.8), perfil=HP)
    _aplicar(p, pp.encostar(e, [b.id], v1.id, lado, 0.01))
    assert _folga_da_barra(e, b, v1.id, lado) == pytest.approx(0.01, abs=2e-6)


@pytest.mark.parametrize("lado", [pp.A_DIREITA, pp.A_ESQUERDA])
def test_encostar_a_barra_enviesada_ao_lado_da_viga_partida(lado):
    """Em planta a barra se afasta 0,40 m do eixo de V1 em 12 m, na altura do meio da alma: quem conta é a borda da mesa, a B/2 do eixo."""
    p, e = _galpao()
    v1 = e.pavimentos[1].vigas[0]
    b = _barra(e, (0.0, -0.2, 4 - H / 2), (12.0, 0.2, 4 - H / 2), perfil=HP)
    _aplicar(p, pp.encostar(e, [b.id], v1.id, lado))
    assert _folga_da_barra(e, b, v1.id, lado) == pytest.approx(0.0, abs=2e-6)


@pytest.mark.parametrize("cai", [0.0, 0.2])
def test_encostar_a_barra_ao_longo_da_dupla_cantoneira(cai):
    """A linha corre no vão entre as duas cantoneiras: a face fica no topo delas, e na inclinada quem toca é a ponta do apoio."""
    p, e = _galpao()
    apoio = _barra(e, (1.0, 0.0, 4.0), (3.0, 0.0, 4.0), perfil=_duplas()[-1])
    b = _barra(e, (0.0, 0.0, 4.0 + cai), (4.0, 0.0, 4.0 - cai), perfil=HP)
    _aplicar(p, pp.encostar(e, [b.id], apoio.id, pp.EM_CIMA))
    assert _folga_da_barra(e, b, apoio.id, pp.EM_CIMA) == pytest.approx(0.0, abs=2e-6)


def test_encostar_a_barra_nao_vai_ate_a_outra_repeticao():
    """V1 repete a 4 e a 8 m: a barra que cruza a de baixo para em cima dela, e a que cruza a de cima, embaixo dela."""
    p, e = _galpao()
    e.pavimentos[1].repeticoes, e.pavimentos[2].cota = 2, 11.0
    v1 = e.pavimentos[1].vigas[0]
    de_baixo, de_cima = (_barra(e, (3.0, -1.0, z), (3.0, 1.0, z)) for z in (3.9, 7.9))
    _aplicar(p, pp.encostar(e, [de_baixo.id], v1.id, pp.EM_CIMA))
    _aplicar(p, pp.encostar(e, [de_cima.id], v1.id, pp.EMBAIXO))
    assert _caixa(e, de_baixo.id)[0][2] == pytest.approx(4.0) and _caixa(e, de_cima.id)[1][2] == pytest.approx(8.0 - H)


@pytest.mark.parametrize("cai", [0.05, 0.1, 0.3])
@pytest.mark.parametrize(("lado", "ponta"), [(pp.EM_CIMA, 6.0), (pp.EMBAIXO, 0.0), (pp.EM_CIMA, 5.99)])
def test_encostar_a_terca_na_ponta_do_apoio_inclinado(cai, lado, ponta):
    """No nó de cima, a face do caibro acaba antes do eixo dele, mas a mesa da terça ainda pega nela: a distância a prumo é (H/2)·√(1 + cai²)."""
    p, e = _galpao()
    caibro = _barra(e, (0.0, 20.0, 4.0), (6.0, 20.0, 4.0 + 6 * cai))
    z = 4.0 + ponta * cai
    terca = _barra(e, (ponta, 17.0, z), (ponta, 23.0, z))
    _aplicar(p, pp.encostar(e, [terca.id], caibro.id, lado))
    assert abs(terca.desloc_altura) == pytest.approx(H / 2 * math.hypot(1.0, cai), abs=2e-6)


@pytest.mark.parametrize("graus", [30, 40, 50, 60])
def test_encostar_a_diagonal_no_plano_do_apoio_e_recusada(graus):
    """Graus com a vertical, saindo do pé do montante: só andando metros ela sairia dele."""
    _p, e = _galpao()
    montante = _barra(e, (2.0, 20.0, 0.0), (2.0, 20.0, 4.0))
    a = math.radians(graus)
    b = _barra(e, (2.0, 20.0, 0.0), (2.0 + 3 * math.sin(a), 20.0, 3 * math.cos(a)))
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [b.id], montante.id, pp.EM_CIMA)


def test_encostar_a_barra_que_corre_com_o_apoio_e_recusada():
    """A diagonal a 60° no plano do pilar não passa por cima dele: só ao lado."""
    p, e = _galpao()
    q = e.pilares[1]
    b = _barra(e, (q.x - 1.0, q.y, 2.0 - math.sqrt(3)), (q.x + 1.0, q.y, 2.0 + math.sqrt(3)))
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [_barra(e, (q.x - 2.0, q.y, 1.5), (q.x + 2.0, q.y, 2.5)).id], q.id, pp.EM_CIMA)
    _aplicar(p, pp.encostar(e, [b.id], q.id, pp.A_DIREITA))
    assert _caixa(e, b.id)[1][1] == pytest.approx(_caixa(e, q.id)[0][1])


def _em_planta(e, v, apoio):
    """(m² em que a viga entra no apoio, m que faltam para tocar nele), pelos contornos desenhados na altura dela."""
    from shapely.geometry import MultiPoint, Polygon
    from shapely.ops import unary_union

    from estructo.geometria.solidos_metalicos import das_vigas
    pedacos = das_vigas(e, {v.id}, True)[v.id]
    z0, z1 = min(x.z0 for x in pedacos), max(x.z1 for x in pedacos)
    da_viga = unary_union([Polygon(x.contorno) for x in pedacos])
    do_apoio = unary_union([MultiPoint(np.concatenate(q.faces)[:, :2]).convex_hull for q in pa.prismas(e, {apoio}, inteiras=True)
                            if q.caixa[0][2] < z1 - 1e-6 and q.caixa[1][2] > z0 + 1e-6])
    return da_viga.intersection(do_apoio).area, da_viga.distance(do_apoio)


def _entra_de_lado(e, v, apoio):
    """(menor, maior) y dos cantos do apoio na altura da viga, que vai para X."""
    lo, hi = _caixa(e, v.id)
    na_altura = [q.caixa for q in pa.prismas(e, {apoio}, inteiras=True) if q.caixa[0][2] < hi[2] - 1e-6 and q.caixa[1][2] > lo[2] + 1e-6]
    return min(c[0][1] for c in na_altura), max(c[1][1] for c in na_altura)


@pytest.mark.parametrize("de_prumo", [False, True])
@pytest.mark.parametrize("perfil", [_duplas()[0], _duplas()[-1]])
def test_encostar_a_viga_ao_lado_da_dupla_cantoneira(perfil, de_prumo):
    """A linha da viga passa no vão entre os dois perfis: a face dela fica por fora do conjunto, dos dois lados."""
    p, e = _galpao()
    apoio = _barra(e, (3.0, 20.0, 2.0), (3.0, 20.0, 6.0), perfil=perfil) if de_prumo else _barra(e, (1.0, 20.0, 3.9), (5.0, 20.0, 3.9), perfil=perfil)
    v = _viga(e, [(0.0, 20.0), (6.0, 20.0)])
    menor, maior = _caixa(e, apoio.id)[0][1], _caixa(e, apoio.id)[1][1]
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.A_DIREITA))
    assert _caixa(e, v.id)[1][1] == pytest.approx(menor, abs=2e-6)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.A_ESQUERDA, 0.01))
    assert _caixa(e, v.id)[0][1] == pytest.approx(maior + 0.01, abs=2e-6)
    assert not pp.encostar(e, [v.id], apoio.id, pp.A_ESQUERDA, 0.01).alterados


@pytest.mark.parametrize("lado", [pp.A_DIREITA, pp.A_ESQUERDA])
@pytest.mark.parametrize("dfs", [-0.05, -0.12, -0.2])
def test_encostar_a_viga_ao_lado_de_dois_lances_do_pilar(lado, dfs):
    """O lance de cima tem outro perfil (W 310 no lugar do HP 250) e a viga pega nos dois: vale o que sai mais, mesmo sem chegar ao meio da altura dela."""
    p, e = _galpao()
    q = e.pilares[1]
    q.lances[1].perfil, q.angulo = W, 0.0
    v = _viga(e, [(0.0, 0.0), (12.0, 0.0)], dfs=dfs)
    menor, maior = _entra_de_lado(e, v, q.id)
    lances = [c.caixa[1][1] for c in pa.prismas(e, {q.id}, inteiras=True)]
    assert max(lances) - min(lances) > 0.02 and maior == max(lances)
    _aplicar(p, pp.encostar(e, [v.id], q.id, lado))
    lo, hi = _caixa(e, v.id)
    assert (hi[1] if lado == pp.A_DIREITA else lo[1]) == pytest.approx(menor if lado == pp.A_DIREITA else maior, abs=2e-6)


@pytest.mark.parametrize("lado", [pp.A_DIREITA, pp.A_ESQUERDA])
@pytest.mark.parametrize("volta", [False, True])
def test_encostar_a_viga_enviesada_ao_lado_da_viga_partida(lado, volta):
    """Em planta a viga se afasta 0,40 m do eixo de V1 em 12 m; P2 parte V1 em duas, e nenhuma ponta delas entra na viga."""
    p, e = _galpao()
    v1 = e.pavimentos[1].vigas[0]
    v = _viga(e, [(0.0, 0.2), (12.0, -0.2)] if volta else [(0.0, -0.2), (12.0, 0.2)])
    _aplicar(p, pp.encostar(e, [v.id], v1.id, lado))
    a, b = ((*c, 0.0) for c in v.pontos)
    u = np.subtract(b, a) / math.dist(a, b)
    d = np.array((u[1], -u[0], 0.0)) * (1 if lado == pp.A_DIREITA else -1)
    cantos = np.concatenate([np.concatenate(q.faces[:2]) for q in pa.prismas(e, {v1.id}, inteiras=True)]) - a
    da_viga = np.concatenate([np.concatenate(q.faces[:2]) for q in pa.prismas(e, {v.id}, inteiras=True)]) - a
    s = cantos @ u
    # a linha da viga tem 12,007 m: o canto que passa da ponta dela por milímetros conta com a inclinação da mesa, 1:30
    assert np.min(da_viga @ d) == pytest.approx(np.max((cantos @ d)[(s >= -0.02) & (s <= math.dist(a, b) + 0.02)]), abs=1e-3)
    assert not pp.encostar(e, [v.id], v1.id, lado).alterados


def test_encostar_a_viga_que_repete_ao_lado_do_pilar_que_muda_de_perfil():
    """A viga repete a 4 e a 8 m e o pilar é mais largo em cima: a excentricidade é uma só, e a viga não entra em nenhum dos lances."""
    p, e = _galpao()
    e.pavimentos[1].repeticoes, e.pavimentos[2].cota = 2, 11.0
    q = e.pilares[1]
    q.lances[1].perfil = W
    v = _viga(e, [(0.0, 0.0), (12.0, 0.0)], dfs=-0.3)
    _aplicar(p, pp.encostar(e, [v.id], q.id, pp.A_ESQUERDA))
    niveis = pa.prismas(e, {v.id}, inteiras=True)
    lances = pa.prismas(e, {q.id}, inteiras=True)
    perto = [c.caixa[1][1] for c in lances for n in niveis if c.caixa[0][2] < n.caixa[1][2] - 1e-6 and c.caixa[1][2] > n.caixa[0][2] + 1e-6]
    assert _caixa(e, v.id)[0][1] == pytest.approx(max(perto), abs=2e-6)


@pytest.mark.parametrize("de_barra", [False, True])
@pytest.mark.parametrize("lado", [pp.A_DIREITA, pp.A_ESQUERDA])
def test_encostar_de_lado_a_viga_inclinada_que_pega_no_apoio_so_com_a_borda(lado, de_barra):
    """O fundo da viga cruza o topo de V1 (4,00 m) onde 4,12 + 0,30·s/L − 0,246·√(1 + (0,30/L)²) = 4: ela só pega em V1 até ali. V1 fica a B/2
    do eixo, e a linha da viga desce de y = +0,25 a −0,25 em 7 m."""
    p, e = _galpao()
    comprimento = math.hypot(7.0, 0.5)
    v1 = e.pavimentos[1].vigas[0]
    if de_barra:                                                   # o eixo fica meia altura abaixo do topo, a prumo
        meia = 0.123 * math.hypot(1.0, 0.30 / comprimento)
        v = _barra(e, (2.0, 0.25, 4.12 - meia), (9.0, -0.25, 4.42 - meia), perfil=HP)
    else:
        v = _viga(e, [(2.0, 0.25), (9.0, -0.25)], dfs=-0.12, dfs_fim=-0.42)
    _aplicar(p, pp.encostar(e, [v.id], v1.id, lado))
    ate = comprimento * (0.246 * math.hypot(1.0, 0.30 / comprimento) - 0.12) / 0.30
    cos, sen = 7.0 / comprimento, 0.5 / comprimento
    # a distância da borda de V1 à linha, na normal dela, cresce para a esquerda ao longo da viga; à direita, o pior ponto é o começo
    s = ate if lado == pp.A_ESQUERDA else 0.0
    sinal = 1 if lado == pp.A_ESQUERDA else -1
    y = 0.25 - s * sen
    assert sinal * (-v.desloc_lateral if de_barra else v.excentricidade) == pytest.approx((B / 2 - sinal * y) / cos, abs=2e-5)          # + é para a esquerda


@pytest.mark.parametrize(("lado", "vira"), [(pp.A_DIREITA, -2.0), (pp.A_ESQUERDA, 2.0)])
def test_encostar_a_viga_de_eixo_quebrado_que_se_afasta_do_apoio(lado, vira):
    """O primeiro trecho corre ao lado de V1 e o segundo sai a 45° para o lado em que a viga anda: quem manda é o primeiro."""
    p, e = _galpao()
    v1 = e.pavimentos[1].vigas[0]
    v = _viga(e, [(1.0, 0.0), (3.0, 0.0), (5.0, vira)])
    _aplicar(p, pp.encostar(e, [v.id], v1.id, lado))
    assert abs(v.excentricidade) == pytest.approx(B / 2, abs=2e-6)


@pytest.mark.parametrize(("lado", "vira"), [(pp.A_DIREITA, 2.0), (pp.A_ESQUERDA, -2.0)])
def test_encostar_a_viga_de_eixo_quebrado_que_cruza_o_apoio_e_recusada(lado, vira):
    """O segundo trecho atravessa V1 para o outro lado: não há como a viga toda ficar ao lado dela."""
    _p, e = _galpao()
    v = _viga(e, [(1.0, 0.0), (3.0, 0.0), (5.0, vira)])
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [v.id], e.pavimentos[1].vigas[0].id, lado)


@pytest.mark.parametrize("lado", [pp.A_DIREITA, pp.A_ESQUERDA])
def test_encostar_a_viga_de_eixo_quebrado_nas_duas_partes(lado):
    """V1 é partida pelo P2, em x = 6 m. A viga dobra 1:30 ali, e as duas partes ficam de fora dela."""
    p, e = _galpao()
    v1 = e.pavimentos[1].vigas[0]
    v = _viga(e, [(0.0, 0.0), (6.0, 0.0), (12.0, -0.2)])
    _aplicar(p, pp.encostar(e, [v.id], v1.id, lado))
    entra, falta = _em_planta(e, v, v1.id)
    assert entra == pytest.approx(0.0, abs=1e-6) and falta == pytest.approx(0.0, abs=1e-3)


@pytest.mark.parametrize(("pontos", "apoio", "lado"), [
    ([(3.004, 0.284), (5.832, -0.118), (8.805, 2.676)], "V1", pp.A_ESQUERDA), ([(2.617, -0.189), (5.751, 0.191), (11.541, -0.263)], "V1", pp.A_DIREITA),
    ([(0.801, -0.293), (6.106, -0.063), (9.582, 1.449)], "P2", pp.A_ESQUERDA)])
def test_encostar_a_viga_que_dobra_junto_do_apoio(pontos, apoio, lado):
    """O trecho encurta na dobra quando a viga anda para dentro dela: ela toca o apoio, sem sobra nem entrada."""
    p, e = _galpao()
    alvo = e.pilares[1] if apoio == "P2" else e.pavimentos[1].vigas[0]
    v = _viga(e, pontos)
    _aplicar(p, pp.encostar(e, [v.id], alvo.id, lado))
    entra, falta = _em_planta(e, v, alvo.id)
    assert entra == pytest.approx(0.0, abs=1e-6) and falta == pytest.approx(0.0, abs=1e-3)


def _de_eixo_quebrado(e, pontos=((0.0, 20.0), (4.0, 20.0), (8.0, 23.0)), **campos):
    """W 310 com o topo a 4,00 m; o segundo trecho sai a 3-4-5."""
    v = el.Viga(nome="V9", pontos=list(pontos), **{"perfil": W, **campos})
    e.pavimentos[1].vigas.append(v)
    return v


def test_trechos_da_viga_de_eixo_quebrado():
    """Os trechos têm o contorno desenhado em planta, o volume da seção vezes o comprimento do eixo e a cota da viga."""
    from shapely.geometry import MultiPoint, Polygon
    from shapely.ops import unary_union

    from estructo.geometria.solidos_metalicos import das_vigas
    _p, e = _galpao()
    v = _de_eixo_quebrado(e, dfs=0.1, excentricidade=0.05)
    assert not pa.prismas(e, {v.id}, inteiras=True)                                              # as ligações continuam só com as retas
    trechos = pa.prismas(e, {v.id}, inteiras=True, quebradas=True)
    assert len(trechos) == 2
    planta = unary_union([MultiPoint(np.concatenate(q.faces[:2])[:, :2]).convex_hull for q in trechos])
    desenho = unary_union([Polygon(x.contorno) for x in das_vigas(e, {v.id}, True)[v.id]])
    assert planta.symmetric_difference(desenho).area == pytest.approx(0.0, abs=1e-6)
    assert trechos[0].faces[1][:, :2].min(0) == pytest.approx(trechos[1].faces[0][:, :2].min(0), abs=1e-6)          # a dobra não tem fresta
    zs = np.concatenate([np.concatenate(q.faces[:2]) for q in trechos])[:, 2]
    assert (zs.min(), zs.max()) == pytest.approx((3.9 - H, 3.9), abs=1e-6)


@pytest.mark.parametrize("de_barra", [False, True])
@pytest.mark.parametrize("x", [2.0, 4.0, 6.0])
def test_encostar_em_cima_e_embaixo_da_viga_de_eixo_quebrado(x, de_barra):
    """Atravessando o primeiro trecho, a dobra ou o segundo: em cima a 4,00 m e embaixo a 3,69 m."""
    p, e = _galpao()
    apoio = _de_eixo_quebrado(e)
    v = _barra(e, (x, 18.0, 4.0), (x, 24.0, 4.0), perfil=HP) if de_barra else _viga(e, [(x, 18.0), (x, 24.0)])
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EM_CIMA))
    assert _caixa(e, v.id)[0][2] == pytest.approx(4.0, abs=2e-6)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EMBAIXO, 0.01))
    assert _caixa(e, v.id)[1][2] == pytest.approx(4.0 - H - 0.01, abs=2e-6)


@pytest.mark.parametrize("de_barra", [False, True])
@pytest.mark.parametrize("trecho", [0, 1])
def test_encostar_ao_lado_de_um_trecho_da_viga_de_eixo_quebrado(trecho, de_barra):
    """Do lado de fora da dobra a peça toca a face do trecho, a B/2 do eixo; do lado de dentro ela teria de atravessar o outro."""
    p, e = _galpao()
    apoio = _de_eixo_quebrado(e)
    a, b = [((1.0, 20.0), (4.5, 20.0)), ((3.6, 19.7), (7.2, 22.4))][trecho]
    z = 4.0 - H / 2
    v = _barra(e, (*a, z), (*b, z), perfil=HP) if de_barra else _viga(e, [a, b])
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.A_DIREITA))
    u = np.subtract(b, a) / math.dist(a, b)
    face = max(float(np.max((f[:, :2] - a) @ np.array((-u[1], u[0])))) for q in pa.prismas(e, {v.id}, inteiras=True)
               for f in q.faces[:2])
    assert face == pytest.approx(-B / 2, abs=2e-6)
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [v.id], apoio.id, pp.A_ESQUERDA)


@pytest.mark.parametrize("de_barra", [False, True])
@pytest.mark.parametrize("vira", [20, -20])
def test_encostar_a_peca_inclinada_por_fora_da_dobra(vira, de_barra):
    """O apoio dobra 20° em x = 4 m e se afasta: a peça que sobe 0,40 m ao longo dele toca só a face do primeiro trecho, a B/2 do eixo."""
    p, e = _galpao()
    g = math.radians(vira)
    apoio = _de_eixo_quebrado(e, [(0.0, 20.0), (4.0, 20.0), (4.0 + 4 * math.cos(g), 20.0 + 4 * math.sin(g))])
    if de_barra:
        v = _barra(e, (3.0, 20.0, 3.75), (4.6, 20.0, 4.15), perfil=HP)
    else:
        v = _viga(e, [(3.0, 20.0), (4.6, 20.0)], dfs=0.127, dfs_fim=-0.273)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.A_DIREITA if vira > 0 else pp.A_ESQUERDA))
    assert abs(v.desloc_lateral if de_barra else v.excentricidade) == pytest.approx(B / 2, abs=2e-6)


def test_encostar_uma_viga_de_eixo_quebrado_na_outra():
    """As duas fazem a mesma dobra: por fora e por dentro, a face corre na face, inclusive na bissetriz."""
    p, e = _galpao()
    apoio, v = _de_eixo_quebrado(e), _viga(e, [(0.0, 20.0), (4.0, 20.0), (8.0, 23.0)])
    for lado in (pp.A_DIREITA, pp.A_ESQUERDA):
        _aplicar(p, pp.encostar(e, [v.id], apoio.id, lado))
        assert abs(v.excentricidade) == pytest.approx(B / 2, abs=2e-6)


def _que_sobe(e, **campos):
    """A mesma viga subindo 0,10 m por metro: o topo vai de 3,90 m a 4,30 m na dobra e a 4,80 m no fim, com 4 + 5 = 9 m em planta."""
    return _de_eixo_quebrado(e, dfs=0.1, dfs_fim=-0.8, **campos)


def _topo_que_sobe(x, lado):
    """Cota do topo na borda da mesa de `_que_sobe` (+1: de dentro da dobra, que encurta (B/2)·tan(φ/2) = B/6 em cada trecho), onde ela passa por x."""
    d = -lado * B / 6
    if x <= 4 + d:
        return 3.9 + 0.4 * x / (4 + d)
    return 4.3 + 0.5 * ((x - 4 - d) / 0.8) / (5 + d)


K = math.hypot(1.0, 0.1)


@pytest.mark.parametrize("perfil", [W, "L "])
def test_trechos_da_viga_inclinada_de_eixo_quebrado(perfil):
    """Os cantos dos trechos são os do sólido desenhado no 3D, e as cotas, as da conta à mão."""
    from estructo.geometria.solidos_metalicos import das_vigas
    from estructo.modelo.perfis_metalicos import catalogo
    _p, e = _galpao()
    v = _que_sobe(e, excentricidade=0.05, perfil=next(n for n in catalogo() if n.startswith(perfil)))
    assert not pa.prismas(e, {v.id}, inteiras=True)
    trechos = pa.prismas(e, {v.id}, inteiras=True, quebradas=True)
    assert len(trechos) == 2
    desenho, = das_vigas(e, {v.id}, True)[v.id]
    cantos, desenho = np.concatenate([np.concatenate(q.faces[:2]) for q in trechos]), np.array(desenho.vertices)
    longe = np.linalg.norm(cantos[:, None] - desenho[None], axis=2)
    assert max(longe.min(0).max(), longe.min(1).max()) < 3e-6
    for q, (z0, z1) in zip(trechos, ((3.9, 4.3), (4.3, 4.8))):
        for face, z in zip(q.faces, (z0, z1)):
            assert (face[:, 2].min(), face[:, 2].max()) == pytest.approx((z - v.h * K, z), abs=3e-6)


@pytest.mark.parametrize("de_barra", [False, True])
@pytest.mark.parametrize("x", [2.0, 4.0, 6.0])
def test_encostar_em_cima_e_embaixo_da_viga_inclinada_de_eixo_quebrado(x, de_barra):
    """A peça de nível atravessa o apoio: em cima toca a borda da mesa que está mais alta ali e, embaixo, a mais baixa."""
    p, e = _galpao()
    apoio = _que_sobe(e)
    v = _barra(e, (x, 18.0, 4.0), (x, 24.0, 4.0), perfil=HP) if de_barra else _viga(e, [(x, 18.0), (x, 24.0)])
    topos = _topo_que_sobe(x, 1), _topo_que_sobe(x, -1)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EM_CIMA))
    assert _caixa(e, v.id)[0][2] == pytest.approx(max(topos), abs=2e-6)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EMBAIXO, 0.01))
    assert _caixa(e, v.id)[1][2] == pytest.approx(min(topos) - H * K - 0.01, abs=2e-6)


@pytest.mark.parametrize("de_barra", [False, True])
@pytest.mark.parametrize("sobe", [0.0, 0.1])
@pytest.mark.parametrize("trecho", [0, 1])
def test_encostar_ao_lado_de_um_trecho_da_viga_inclinada_de_eixo_quebrado(trecho, sobe, de_barra):
    """De nível ou subindo junto com o apoio, a peça toca a face do trecho, a B/2 do eixo; do lado de dentro da dobra ela atravessaria o outro."""
    p, e = _galpao()
    apoio = _que_sobe(e)
    a, b = [((1.0, 20.0), (4.5, 20.0)), ((3.6, 19.7), (7.2, 22.4))][trecho]
    comprimento, meio = math.dist(a, b), [4.3 - 0.125, 4.3 + 0.175][trecho]                      # a cota do topo do apoio no meio da peça
    z0, z1 = (meio + s * sobe * comprimento / 2 for s in (-1, 1))
    if de_barra:
        v = _barra(e, (*a, z0 - H / 2), (*b, z1 - H / 2), perfil=HP)
    else:
        v = _viga(e, [a, b], dfs=4.0 - z0, dfs_fim=4.0 - z1 if sobe else None)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.A_DIREITA))
    u = np.subtract(b, a) / comprimento
    face = max(float(np.max((f[:, :2] - a) @ np.array((-u[1], u[0])))) for q in pa.prismas(e, {v.id}, inteiras=True) for f in q.faces[:2])
    assert face == pytest.approx(-B / 2, abs=2e-6)
    with pytest.raises(cm.ComandoRecusado, match="corre na direção"):
        pp.encostar(e, [v.id], apoio.id, pp.A_ESQUERDA)


def test_encostar_uma_viga_inclinada_de_eixo_quebrado_na_outra():
    """As duas fazem a mesma dobra e sobem juntas: dos lados a face corre na face; em cima, a de cima fica 0,246·K acima, a prumo."""
    p, e = _galpao()
    apoio, v = _que_sobe(e), _viga(e, [(0.0, 20.0), (4.0, 20.0), (8.0, 23.0)], dfs=0.1, dfs_fim=-0.8)
    for lado in (pp.A_DIREITA, pp.A_ESQUERDA):
        _aplicar(p, pp.encostar(e, [v.id], apoio.id, lado))
        assert abs(v.excentricidade) == pytest.approx(B / 2, abs=2e-6)
    _aplicar(p, pp.posicionar(e, [v.id], pos_plano="Meio", desloc_lateral=0.0))
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EM_CIMA))
    assert (v.dfs, v.dfs_fim) == pytest.approx((0.1 - 0.246 * K, -0.8 - 0.246 * K), abs=2e-6)


def test_encostar_na_segunda_dobra_da_viga_inclinada_que_repete():
    """O apoio repete a 4 e a 8 m e sobe 6,4 m nos 13 m dele: o último trecho fica mais perto do nível de 8 m, mas é da mesma repetição do segundo.
    Em x = 8 m a peça toca a borda do último, que ali já correu B/6 dos 4 m + B/6 dele."""
    p, e = _galpao()
    e.pavimentos[1].repeticoes, e.pavimentos[2].cota = 2, 13.0
    assert [i.cota for i in e.instancias_de(e.pavimentos[1].id)] == [4.0, 8.0]
    apoio = _de_eixo_quebrado(e, [(0.0, 20.0), (4.0, 20.0), (8.0, 23.0), (12.0, 23.0)], dfs=3.2, dfs_fim=-3.2)
    dobra = 0.8 + 6.4 * 9 / 13
    borda = dobra + (7.2 - dobra) * (B / 6) / (4 + B / 6)
    v = _viga(e, [(8.0, 18.0), (8.0, 26.0)], dfs=4.0 - dobra)
    _aplicar(p, pp.encostar(e, [v.id], apoio.id, pp.EM_CIMA))
    assert 4.0 - v.dfs - 0.246 == pytest.approx(borda, abs=2e-6)


@pytest.mark.parametrize(("da_viga", "da_repeticao"), [({"dfs": 0.5, "dfs_fim": -0.5}, {"dfs": 0.3}), ({}, {"dfs_fim": -0.5})])
def test_encostar_a_viga_nao_entorta_a_repeticao(da_viga, da_repeticao):
    _p, e = _galpao()
    e.pavimentos[1].repeticoes, e.pavimentos[2].cota = 2, 11.0
    barra = _barra(e, (2.0, -1.0, 4.2), (2.0, 1.0, 4.2))
    v = _viga(e, [(0.0, 0.0), (4.0, 0.0)], excecoes={f"{e.pavimentos[1].id}#2": da_repeticao}, **da_viga)
    with pytest.raises(cm.ComandoRecusado, match="inclinação"):
        pp.encostar(e, [v.id], barra.id, pp.EM_CIMA)
    v.excecoes = {f"{e.pavimentos[1].id}#3": da_repeticao}                                         # não há terceira repetição
    assert pp.encostar(e, [v.id], barra.id, pp.EM_CIMA).alterados


def test_encostar_a_viga_rebaixada_que_repete():
    """Mezanino em duas repetições, a 4 e a 8 m: a viga, 1,80 m abaixo do piso, encosta na barra que passa junto da segunda."""
    p, e = _galpao()
    e.pavimentos[1].repeticoes, e.pavimentos[2].cota = 2, 11.0
    assert [i.cota for i in e.instancias_de(e.pavimentos[1].id)] == [4.0, 8.0]
    barra = _barra(e, (2.0, 1.0, 6.0), (4.0, 1.0, 6.0))
    v = _viga(e, [(3.0, 0.0), (3.0, 5.0)], dfs=1.8)
    _aplicar(p, pp.encostar(e, [v.id], barra.id, pp.EM_CIMA))
    assert 8.0 - v.dfs - v.h == pytest.approx(6.0 + H / 2)
    v.excecoes = {f"{e.pavimentos[1].id}#{k}": {"dfs": 0.5} for k in (1, 2)}
    with pytest.raises(cm.ComandoRecusado, match="posição própria"):
        pp.encostar(e, [v.id], barra.id, pp.EM_CIMA)


def test_encostar_a_viga_de_eixo_quebrado_no_trecho_que_passa_pelo_apoio():
    """O segundo trecho vai para +Y: a direita dele é +X."""
    p, e = _galpao()
    barra = _barra(e, (4.0, 3.0, 3.5), (4.0, 3.0, 4.5), perfil=HP)
    v = _viga(e, [(1.0, 1.0), (4.0, 1.0), (4.0, 4.0)])
    _aplicar(p, pp.encostar(e, [v.id], barra.id, pp.A_DIREITA))
    face = _caixa(e, barra.id)[1][0]
    assert v.alinhamento == "Face superior" and v.excentricidade == pytest.approx(-(face - 4.0), abs=1e-6)


def test_viga_encostada_continua_apoiada_no_portico():
    """Em cima de V1 e V2, cada pilar recebe o mesmo do peso próprio. Ao lado dos pilares, V1 chega a eles com o braço de meia mesa mais a face."""
    p, e = _galpao()
    v, v1 = _viga(e, [(3.0, 0.0), (3.0, 5.0)]), e.pavimentos[1].vigas[0]

    def cargas_nos_pilares():
        return sorted(r[2] for r in ss.resolver_snapshot(_snap(p, e), "PP").reacoes.values())
    antes = cargas_nos_pilares()
    _aplicar(p, pp.encostar(e, [v.id], v1.id, pp.EM_CIMA))
    assert v.dfs < 0.0 and cargas_nos_pilares() == pytest.approx(antes, rel=1e-6)
    p, e = _galpao()
    v1, q = e.pavimentos[1].vigas[0], e.pilares[1]
    meia = _caixa(e, q.id)[1][1]
    _aplicar(p, pp.encostar(e, [v1.id], q.id, pp.A_DIREITA))
    s = _snap(p, e)
    barras = _da(s, v1.id, "trecho_viga")
    assert len(barras) == 2 and all(o.vetor == pytest.approx((0.0, -meia - B / 2, 0.0)) for b in barras for o in map(s.offset, (b.offset_i, b.offset_j)))


def test_encostar_barra_e_viga_juntas():
    p, e = _galpao()
    apoio = e.pavimentos[1].vigas[0]
    v, b = _viga(e, [(3.0, -1.0), (3.0, 2.0)]), _barra(e, (4.0, -1.0, 4.0), (4.0, 2.0, 4.0))
    h = _aplicar(p, pp.encostar(e, [v.id, b.id], apoio.id, pp.EM_CIMA))
    assert _caixa(e, v.id)[0][2] == pytest.approx(4.0) and _caixa(e, b.id)[0][2] == pytest.approx(4.0)
    h.desfazer()
    assert v.dfs == b.desloc_altura == 0.0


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


def _espelhada_e_refeita(tipo, eixo, apagar, quantidade=4, depois=None):
    """(o reflexo das pontas do perfil de cada barra da macro, as pontas depois do espelho, as de depois de refazer), com o perfil preso de lado e
    uma ponta mais comprida. `depois`: muda o edifício antes de comparar a última."""
    from tests.test_macros_metalicas_met20d import _galpao as galpao_met20d
    from tests.test_macros_metalicas_met20d import _por, _superiores, _tesoura
    _p, e = galpao_met20d()
    t = _tesoura(e, quantidade=quantidade)
    if tipo == cj.COBERTURA:
        c = _por(e, tipo, base=_superiores(t))
    else:
        c = _por(e, cj.TERCAS, base=_superiores(t), perfil="U 200 × 75 × 4,75")
        if tipo == cj.CORRENTES:
            c = _por(e, tipo, base=c.barras.values())
    cm.aplicar(e, pp.posicionar(e, list(c.barras.values()), pos_plano=bm.DIREITA, lateral=0.02, ponta_inicio=0.3))

    def reflexo(q):
        return (40.0 - q[0], q[1], q[2]) if eixo[0][0] else (q[0], 40.0 - q[1], q[2])

    def pontas(b, como=lambda q: q) -> list:
        """As duas pontas do perfil montado, no eixo dele."""
        d, x = bm.deslocamento(b), [(q - p) / b.comprimento for p, q in zip(b.inicio, b.fim)]
        return sorted(como([p + s * k + a for p, k, a in zip(o, x, d)]) for o, s in ((b.inicio, -b.ponta_inicio), (b.fim, b.ponta_fim)))

    def todas(como=lambda q: q) -> np.ndarray:
        return np.array(sorted((np.round(pontas(b, como), 5) + 0.0).tolist() for b in e.barras_metalicas if b.id in c.barras.values()))
    antes, ja = todas(reflexo), {x.id for x in e.conjuntos_metalicos}
    cm.aplicar(e, cm.espelhar(e, [b.id for b in e.barras_metalicas], *eixo, apagar_originais=apagar))
    c = next(x for x in e.conjuntos_metalicos if x.tipo == tipo and (apagar or x.id not in ja))
    espelhada = todas()
    if depois is not None:
        t = copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.tipo == cj.TESOURA))
        t.parametros.update(depois)
        cm.aplicar(e, cj.lancar(e, t))
    else:
        cm.aplicar(e, cj.lancar(e, copy.deepcopy(c)))
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    return antes, espelhada, todas()


_POR_X, _POR_Y = ((20.0, 0.0), (20.0, 1.0)), ((0.0, 20.0), (1.0, 20.0))


# copiada no sentido das terças, a macro refeita emenda com as tesouras de antes, que ficam alinhadas com as novas: por isso só movendo
@pytest.mark.parametrize("tipo, eixo, apagar", [(cj.TERCAS, _POR_X, True), (cj.TERCAS, _POR_X, False), (cj.TERCAS, _POR_Y, True), (cj.COBERTURA, _POR_X, True),
                                                (cj.COBERTURA, _POR_Y, True), (cj.CORRENTES, _POR_X, True), (cj.CORRENTES, _POR_Y, True)])
def test_espelhar_a_macro_e_refaze_la_deixa_o_perfil_no_lugar(tipo, eixo, apagar):
    """O eixo e as pontas do perfil de cada barra são o reflexo dos de antes, também depois de refazer a macro."""
    antes, espelhada, refeita = _espelhada_e_refeita(tipo, eixo, apagar)
    assert espelhada == pytest.approx(antes, abs=3e-5)
    assert refeita == pytest.approx(antes, abs=3e-5)


def test_mais_tesouras_depois_do_espelho_mantem_as_tercas_do_mesmo_lado():
    """De duas para três tesouras a terça ganha um vão: o lado do perfil, em X, é o mesmo nas de antes e nas novas."""
    antes, _espelhada, refeita = _espelhada_e_refeita(cj.TERCAS, _POR_X, True, quantidade=2, depois={"quantidade": 3})
    assert len(refeita) == 2 * len(antes)
    assert sorted(set(np.round(refeita[..., 0], 4).ravel())) == pytest.approx(sorted(set(np.round(antes[..., 0], 4).ravel())), abs=2e-4)


def test_contraventamento_com_mais_vaos_poe_as_barras_novas_na_posicao_das_outras():
    from tests.test_macros_metalicas_met20d import _galpao as galpao_met20d
    from tests.test_macros_metalicas_met20d import _por, _superiores, _tesoura
    _p, e = galpao_met20d()
    c = _por(e, cj.COBERTURA, base=_superiores(_tesoura(e)))
    n = len(c.barras)
    cm.aplicar(e, pp.posicionar(e, list(c.barras.values()), pos_plano=bm.DIREITA))
    y = copy.deepcopy(c)
    y.parametros["vaos"] = cj.TODOS
    cm.aplicar(e, cj.lancar(e, y))
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert len(c.barras) > n and {b.pos_plano for b in e.barras_metalicas if b.id in c.barras.values()} == {bm.DIREITA}
