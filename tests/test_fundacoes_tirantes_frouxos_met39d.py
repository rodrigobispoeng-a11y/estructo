"""MET.39d (D-4301): as fundações leem as reações com os tirantes frouxos.

Oráculos: o mesmo galpão sem o tirante, que é o que resta quando ele afrouxa; e, no X, o galpão com uma diagonal só, a que puxa, com a área inteira. No tubulão e no
radier, o equilíbrio do topo do fuste e o edifício sem o tirante.
"""
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import tirantes_na_fundacao as tn
from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes import radier
from estructo.fundacoes.interacao import fundacoes_rasas
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo import Criterio, Vento
from estructo.modelo.elementos import BlocoEstacas, Tubulao
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_diagonal_so_tracao_met21c import TUBO, _com_vento, _x
from tests.test_portico_blocos_vizinhos_se3d import furo
from tests.test_portico_molas_dos_blocos_p12e6 import Estaca
from tests.test_tirantes_flexiveis_met39 import REDONDA
from tools.obra_padrao_radier_tqs import projeto_radier


def _acoes(quais, perfil=REDONDA, elastico=False):
    """{combinação de ELU: pilar × (Vx, Vy, N, Mx, My, T)}, de 1ª ordem, com os pilares na ordem do modelo."""
    p, e = _com_vento()
    if quais:
        _x(e, quais=quais, perfil=perfil)
    r = pm.portico_resolvido(p, e, "teste")
    combs = [c for c in r[2] if c.finalidade == "ELU"]
    por = cm.acoes_na_fundacao(r[0], r[1], combs) if elastico else tn.acoes(e, r[0], r[1], combs)
    return {n: np.array([[getattr(d[q.id], k) for k in ("Vx", "Vy", "N", "Mx", "My", "T")] for q in e.pilares]) for n, d in por.items()}


@pytest.mark.parametrize("perfil", [TUBO, REDONDA])
def test_tirante_frouxo_da_as_reacoes_do_galpao_sem_ele(perfil):
    com, elastico, sem = _acoes((0,), perfil), _acoes((0,), perfil, True), _acoes(())
    mudam = [n for n in com if np.abs(com[n] - elastico[n]).max() > 1.0]
    assert len(mudam) > 10
    for n in mudam:
        assert np.abs(com[n] - sem[n])[:, :3].max() < 0.6                     # kN: o peso do tirante, que o galpão sem ele não tem
        assert np.abs(elastico[n] - sem[n])[:, :3].max() > 1.0
    for n in set(com) - set(mudam):                                           # esticado, ou sem força: o pórtico elástico
        assert np.allclose(com[n], elastico[n], atol=1.0)


def test_no_x_a_diagonal_que_puxa_leva_a_forca_a_um_apoio_so():
    x, elastico, uma, outra = _acoes((0, 1)), _acoes((0, 1), elastico=True), _acoes((0,), elastico=True), _acoes((1,), elastico=True)
    mudam = [n for n in x if np.abs(x[n] - elastico[n]).max() > 5.0]
    assert len(mudam) > 5
    for n in mudam:
        # das duas diagonais, a que puxa é a que o galpão com ela só estica: o tirante dela reproduz o X
        erro = min(np.abs(x[n] - q[n])[:, :3].max() for q in (uma, outra))
        maior = np.abs(x[n][:, :2]).max()
        assert erro < max(0.8, 0.04 * maior)


@pytest.mark.parametrize("quais", [(0,), (0, 1)])
def test_a_soma_das_reacoes_nao_muda(quais):
    com, elastico = _acoes(quais), _acoes(quais, elastico=True)
    for n in com:
        assert np.allclose(com[n][:, :3].sum(axis=0), elastico[n][:, :3].sum(axis=0), atol=1e-3)


def test_sem_tirante_sai_o_portico_elastico():
    com, elastico = _acoes(()), _acoes((), elastico=True)
    assert com.keys() == elastico.keys() and all(np.array_equal(com[n], elastico[n]) for n in com)


def test_sapatas_e_planta_de_cargas_leem_os_tirantes_frouxos():
    p, e = _com_vento()
    _x(e, perfil=REDONDA)
    portico = pm.portico_resolvido(p, e, "teste")
    lidas = pm.acoes_nas_fundacoes(p, e, portico, (("ELU", "característica"),))
    elastico = cm.acoes_na_fundacao(portico[0], portico[1], [c for c in portico[2] if c.finalidade == "característica"])
    assert max(abs(lidas.acoes[n][q].Vx - v.Vx) for n, por in elastico.items() for q, v in por.items()) > 2.0
    casos = pc.casos_da_planta(portico[0], portico[2], 1.4, 0.3)
    com, sem = pc.reacoes_por_caso(portico[0], portico[1], casos, edificio=e), pc.reacoes_por_caso(portico[0], portico[1], casos)
    mudam = {c.tipo for c in casos if any(np.abs(np.subtract(com[c.curto][q], sem[c.curto][q])).max() > 0.1 for q in sem[c.curto])}
    assert mudam == {"combinação", "envoltória"}                              # os casos simples são os do pórtico elástico


def _segunda(valor):
    def mapa(combs):
        return {c.nome: (None if valor is None else replace(c, parcelas=tuple((n, valor * f) for n, f in c.parcelas)), 1.1) for c in combs}
    return mapa


@pytest.mark.parametrize("quais", [(0,), (0, 1)])
def test_a_segunda_ordem_global_afrouxa_os_mesmos_tirantes(quais):
    """Tudo majorado por 1,1: o problema é homogêneo, e as ações são 1,1 vez as de 1ª ordem."""
    p, e = _com_vento()
    _x(e, quais=quais, perfil=REDONDA)
    snap, resultados, combs = pm.portico_resolvido(p, e, "teste")[:3]
    combs = [c for c in combs if c.finalidade == "ELU"]
    um, dois = tn.acoes(e, snap, resultados, combs), tn.acoes(e, snap, resultados, combs, _segunda(1.1)(combs))
    for n, por in um.items():
        for q, v in por.items():
            assert (dois[n][q].Vx, dois[n][q].N) == pytest.approx((1.1 * v.Vx, 1.1 * v.N), abs=1e-3)
    with pytest.raises(ValueError, match="S6-SEGUNDA-ORDEM-RECUSADA"):
        tn.acoes(e, snap, resultados, combs, _segunda(None)(combs))


def test_no_x_nenhuma_das_diagonais_comprime_com_outro_tirante_junto():
    p, e = _com_vento()
    ids = {b.id for b in (*_x(e, perfil=REDONDA), *_x(e, y=5.0, perfil=REDONDA, quais=(0,)))}
    snap, resultados, combs = pm.portico_resolvido(p, e, "teste")[:3]
    barras = [b.id for b in snap.barras if b.tipo != "elo_rigido" and b.origem[0].elemento_id in ids]
    assert len(barras) == 3
    novos, novas, _mapa = tn.no_portico(e, snap, resultados, combs)

    def menor(res, cs):
        return min(sum(f * (res[k].esforcos[b][6] - res[k].esforcos[b][0]) / 2 for k, f in c.parcelas) for c in cs for b in barras)
    assert menor(resultados, combs) < -5.0 and menor(novos, novas) > -1e-3


@pytest.mark.parametrize("quais", [(0,), (0, 1)])
def test_o_fuste_do_tubulao_leva_a_mesma_forca_do_topo(quais):
    """A cortante no topo do fuste, do modelo com as molas do solo, é a ação da base do pilar em todas as combinações."""
    p, e = _com_vento()
    _x(e, quais=quais, perfil=REDONDA)
    fundacao = e.pavimentos[0]
    fundacao.tubuloes += [Tubulao(f"T{k}", origem=(q.x, q.y), pilares=[q.id], escavacao="Mecânica", fuste=0.8, base=1.6, comprimento=6.0, altura_base=0.9)
                          for k, q in enumerate(e.pilares, 1)]
    fundacao.sondagens.append(furo("SP-01", 3.0, 20))
    p.criterios.append(Criterio("portico_molas_dos_blocos", 3.0, "edifício", e.id))
    modelo = mc.calcular(p, e, lambda pp, ee: pm.portico_resolvido(pp, ee, "teste"))
    assert len(modelo.tubuloes) == len(e.pilares) and any(modelo._com_tirantes.values())
    for nome, por in modelo.acoes_elu.items():
        for q, t in zip(e.pilares, modelo.tubuloes):
            [fuste] = modelo.esforcos(t.id, nome)
            assert abs(fuste.vx[0]) == pytest.approx(abs(por[q.id].Vx), abs=0.05)


def test_as_estacas_do_bloco_levam_a_forca_da_base():
    """A soma das cortantes no topo das quatro estacas é a ação da base do pilar em todas as combinações."""
    p, e = _com_vento()
    _x(e, perfil=REDONDA)
    fundacao = e.pavimentos[0]
    for k, q in enumerate(e.pilares, 1):
        estacas = [Estaca(f"E{i}", x, y, 0.3, comprimento=8.5) for i, (x, y) in enumerate(((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)))]
        fundacao.blocos.append(BlocoEstacas(f"B{k}", origem=(q.x, q.y), altura=0.6, contorno=[(-1, -1), (1, -1), (1, 1), (-1, 1)], estacas=estacas, pilares=[q.id]))
    fundacao.sondagens.append(furo("SP-01", 3.0, 20))
    p.criterios.append(Criterio("portico_molas_dos_blocos", 3.0, "edifício", e.id))
    portico = pm.portico_resolvido(mc.com_fundacao_discretizada(p, e), e, "teste")
    modelo = mc.calcular(p, e, lambda _p, _e: portico)
    assert any(modelo._com_tirantes.values())
    for nome, por in tn.acoes(e, portico[0], portico[1], modelo.combinacoes).items():
        for q, b in zip(e.pilares, fundacao.blocos):
            assert abs(sum(f.vx[0] for f in modelo.esforcos(b.id, nome))) == pytest.approx(abs(por[q.id].Vx), abs=0.05)


def test_o_radier_le_o_portico_sem_o_tirante_frouxo():
    def leitura(com):
        p = projeto_radier()
        e = p.edificios[0]
        e.vento = Vento(v0=45.0)
        if com:
            a, b = e.pilares[0], e.pilares[2]
            _barra(e, (a.x, a.y, 0.0), (b.x, b.y, 3.0), perfil=REDONDA, funcao="Tirante", articulada_inicio=True, articulada_fim=True, so_tracao=True)
        r = pm.portico_resolvido(p, e, "teste")
        [alvo] = radier.lajes_radier(e)
        return radier.ler_do_portico(p, e, r, [alvo])[0][alvo[1].id], fundacoes_rasas.do_edificio(p, e, r, r[2]).radiers[0], e, r
    com, campo, e, r = leitura(True)
    sem, campo_sem, _e, _r = leitura(False)
    t = tn.do_portico(e, r[0], r[1])
    frouxas = {c.nome for c in t.somar(r[2]) if c.parcelas[-1][0].startswith("Tirante frouxo")}
    assert 10 < len(frouxas) < len(r[2])
    ids = [v.no for v in r[0].vinculos if dict(v.molas).get("UZ")]
    elastico = {c.nome: np.array([-sum(f * r[1][k].deslocamentos[i][2] for k, f in c.parcelas) for i in ids]) for c in r[2]}
    erro = {n: np.abs(campo.recalques[n] - campo_sem.recalques[n]).max() for n in elastico}                      # m
    antes = {n: np.abs(elastico[n] - campo_sem.recalques[n]).max() for n in elastico}
    assert max(erro[n] for n in frouxas) < 1.5e-6 and max(antes[n] for n in frouxas) > 5e-6                      # sobra o peso do tirante
    assert max(abs(x.recalque[n] - y.recalque[n]) for x, y in zip(com.solo.nos, sem.solo.nos) for n in frouxas & x.recalque.keys()) < 1.5e-6
