"""AS.9i6: a carga concentrada do steel deck nas vigas protendidas e nos consolos (D-4224, D-4225). Contas à mão: força que anda numa viga biapoiada e
numa contínua de dois vãos, e equilíbrio da peça no consolo."""
import copy

import numpy as np
import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.aplicacoes import consolos_do_modelo as cdm
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.protensao import diagramas, vpro
from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import processamento as pv
from tests.test_carga_concentrada_concreto_as9i4 import _obra

P, L = 40.0, 12.0


def _na_biapoiada(x, a):
    """M em x com P em a, kN·m."""
    return P * min(x, a) * (L - max(x, a)) / L


def test_forca_que_anda_na_continua():
    """Dois vãos de 10 m, 4 tf no meio de um ou do outro: 13PL/64 = 8,125 tf·m sob a carga e −3PL/32 = −3,75 tf·m no apoio, uma de cada vez."""
    m = ef.Modelo([ef.Tramo(10.0, 1.0, 0.5), ef.Tramo(10.0, 1.0, 0.5)], (ef.SIMPLES, ef.SIMPLES), [], [])
    moveis = tuple(((ef.Pontual(x, 4.0, ef.Q),), ()) for x in (5.0, 15.0))
    sem, com = pc.cargas(m, 0.5), pc.cargas(m, 0.5, 0.0, moveis)
    em = lambda y, x: float(np.interp(x, com.x, y))                                                        # noqa: E731
    for x in (5.0, 15.0):
        assert em(com.mq_max - sem.mq_max, x) == pytest.approx(pc.KN_TF * 13 * 4.0 * 10.0 / 64, rel=2e-3)
    assert em(com.mq_min - sem.mq_min, 10.0) == pytest.approx(-pc.KN_TF * 3 * 4.0 * 10.0 / 32, rel=2e-3)
    assert np.allclose(com.mg, sem.mg) and em(com.vq_max - sem.vq_max, 0.0) == pytest.approx(pc.KN_TF * 4.0 * 13 / 32, rel=2e-3)


def _protendida(carga):
    p, e = _obra(carga)
    pav, v = e.pavimentos[-1], e.pavimentos[-1].vigas[2]
    v.protensao = "Viga protendida"
    portico = pdm.portico_resolvido(p, e)
    proc = pv.resolver_grelha(p, e, pav.id, portico=portico)
    pp.processar_protendidas(p, e, proc, portico=portico)
    assert proc.vigas[v.id].erro is None
    return p, e, pav, v, proc, portico


@pytest.fixture(scope="module")
def casos():
    return _protendida(P), _protendida(0.0)


def test_servico_com_a_forca_em_cada_posicao(casos):
    """Entre os centros dos pilares a V3 é biapoiada no serviço: a força anda por ela, e em cada seção vale a pior posição."""
    (_p, e, _pav, v, proc, _po), (*_x, sem, _po0) = casos
    com = proc.vigas[v.id].protensao
    antes = next(x for x in sem.vigas.values() if x.nome == v.nome).protensao
    a, b = com.dimensionamento.cg, antes.dimensionamento.cg
    onde = [q.x for q in ccp.posicoes(e) if q.peca_id == v.id]
    assert len(onde) > 10 and com.modelo.tramos[0].vao == pytest.approx(L) and com.s_origem == pytest.approx(0.0, abs=1e-9)
    for x in (1.0, 3.0, 4.5, 6.0, 9.0, 11.0):
        deve = max(_na_biapoiada(x, q) for q in onde)
        assert float(np.interp(x, a.x, a.movel[0])) == pytest.approx(deve, rel=0.01)
        assert float(np.interp(x, a.x, a.mq_max)) - float(np.interp(x, b.x, b.mq_max)) == pytest.approx(deve, rel=0.02)
    assert max(_na_biapoiada(6.0, q) for q in onde) == pytest.approx(P * L / 4)
    assert np.allclose(a.movel[1], 0.0, atol=0.1) and b.movel is None and not antes.moveis


def test_tensoes_e_passiva(casos):
    """Na frequente o fundo ganha ψ1·ΔM/W de tração, com as mesmas cordoalhas; o ELU traz γ·P do pórtico."""
    (p, e, pav, v, proc, _po), (*_x, sem, _po0) = casos
    vp, antes = proc.vigas[v.id], next(x for x in sem.vigas.values() if x.nome == v.nome)
    a = vp.protensao.dimensionamento
    com_as_mesmas = pc.dimensionar(antes.protensao.modelo, antes.protensao.secao, antes.protensao.fck, copy.replace(antes.protensao.parametros, n_fixo=a.n),
                                   elu=antes.protensao.elu)
    b = pc.dimensionar(vp.protensao.modelo, vp.protensao.secao, vp.protensao.fck, copy.replace(vp.protensao.parametros, n_fixo=a.n), elu=vp.protensao.elu,
                       moveis=pp.cargas_moveis(vp.entrada, vp.protensao.modelo, vp.protensao.s_origem, vp.protensao.moveis))
    meio = lambda r: float(np.interp(6.0, r.x, r.tensoes["freq"][0]))                                      # noqa: E731
    w = b.sp.w_inf / 1000.0                                                                                # kN·m por MPa
    assert meio(b) - meio(com_as_mesmas) == pytest.approx(vp.protensao.parametros.psi1 * P * L / 4 / w, rel=0.05)
    assert a.md[0].max() > antes.protensao.dimensionamento.md[0].max() + 0.5 * 1.4 * P * L / 4


def test_cabo_editado_mantem_a_forca(casos):
    (p, e, pav, v, proc, _po), _sem = casos
    vp = proc.vigas[v.id]
    novo = diagramas.recalcular(vp, e, pav, v, ())
    assert np.allclose(novo.dimensionamento.cg.mq_max, vp.protensao.dimensionamento.cg.mq_max) and novo.moveis
    outro = copy.copy(proc)
    outro.vigas = dict(proc.vigas)
    pp.processar_protendidas(p, e, outro)
    assert np.allclose(outro.vigas[v.id].protensao.dimensionamento.cg.mq_max, vp.protensao.dimensionamento.cg.mq_max)


def test_calculadora_recebe_a_forca(casos):
    (_p, _e, _pav, v, proc, _po), (*_x, sem, _po0) = casos
    vp, antes = proc.vigas[v.id], next(x for x in sem.vigas.values() if x.nome == v.nome)
    a, b = vpro.viga_do_modelo(vp.entrada, vp.protensao), vpro.viga_do_modelo(antes.entrada, antes.protensao)
    assert (a.mq_els - b.mq_els).max() == pytest.approx(P * L / 4, rel=0.02)
    assert 0.5 * P * L / 4 < (a.mq - b.mq).max() < P * L / 4                       # no pórtico os pilares engastam parte
    assert (a.vq - b.vq).max() == pytest.approx(P, rel=0.05)


def test_flecha_do_balanco_com_a_forca_na_ponta():
    """Vão de 10 m e balanço de 3 m: com P na ponta, à mão, ela desce ψ2 · P · a² · (L + a) / (3 EI) a mais, com a peça sem protensão a favor."""
    from estructo.vigas import els
    from estructo.vigas import flexao as fx
    m = ef.Modelo([ef.Tramo(10.0, 0.2, 0.0), ef.Tramo(3.0, 2.0, 0.0)], (ef.SIMPLES, ef.LIVRE), [], [])
    par, sec = pc.Parametros(n_fixo=1), fx.secao(30.0, 90.0)
    ponta = lambda tf: pc.dimensionar(m, sec, 35.0, par, moveis=(((ef.Pontual(13.0, tf, ef.Q),), ()),)).flechas[1][1]     # noqa: E731
    ei = els.modulo(35.0, par.agregado).ecs * 1000.0 * 0.30 * 0.90 ** 3 / 12
    assert ponta(1e-6) > 0.0
    assert ponta(20.0) - ponta(1e-6) == pytest.approx(100.0 * par.psi2 * 200.0 * 3.0 ** 2 * 13.0 / (3 * ei), rel=0.03)


# --- consolos ------------------------------------------------------------------------------------------------------
def _pre_moldado(carga, xs, insercao=None):
    """Duas vigas pré-moldadas a 3 m uma da outra, sobre consolos nos pilares em `xs`, e o steel deck de uma à outra."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo
    from tests.test_macros_metalicas_met20d import _por
    from estructo.geometria.solidos import caixa_do_pilar
    lados = [(i, g) for i in range(len(xs)) for g in (180, 0) if (i, g) not in ((0, 180), (len(xs) - 1, 0))]
    p, e = pre_moldado_continuo(xs, xs[-1], lados)
    pav = e.pavimentos[1]
    if insercao:                                                                # o mesmo pilar de 40 × 40, lançado pelo canto
        for q in e.pilares:
            q.insercao = insercao
            c = np.mean([p_[:2] for p_ in caixa_do_pilar(q, q.lances[0])], axis=0)
            q.x, q.y = 2 * q.x - c[0], 2 * q.y - c[1]
    for q in list(e.pilares):
        e.pilares.append(copy.deepcopy(q))
        e.pilares[-1].id, e.pilares[-1].nome, e.pilares[-1].y = q.id + "b", q.nome + "B", 3.0
    outra = copy.deepcopy(pav.vigas[0])
    outra.id, outra.nome, outra.pontos = outra.id + "b", "V2", [(x, 3.0) for x, _y in outra.pontos]
    pav.vigas.append(outra)
    for c in list(pav.consolos):
        pav.consolos.append(copy.deepcopy(c))
        pav.consolos[-1].id, pav.consolos[-1].nome, pav.consolos[-1].hospedeiro_id = c.id + "b", c.nome + "B", c.hospedeiro_id + "b"
    h = pav.cota
    _por(e, cj.AREA, [(0.0, 0.0, h), (xs[-1], 0.0, h), (xs[-1], 3.0, h), (0.0, 3.0, h)], normal=(0.0, 0.0, 1.0), sentido=cj.VERTICAL_DA_VISTA,
         espessura="0,95 mm", carga_concentrada=carga)
    return p, e


@pytest.mark.parametrize("xs, insercao", [((0.0, 8.0), None), ((0.0, 8.0, 16.0), None), ((0.0, 8.0, 16.0), "Canto 1")])
def test_consolo_com_a_forca_junto_do_apoio(xs, insercao):
    """A peça assenta a e = 0,20 + 0,6667 · 0,40 = 0,4667 m do eixo do pilar. Com a força a 0,05 m dele, por momentos no outro apoio, o consolo recebe
    1,4 · P · (8 − e − 0,05)/(8 − 2e), dos dois lados do pilar do meio também."""
    e_ = 0.20 + 0.6667 * 0.40
    deve = 1.4 * P * (8.0 - e_ - 0.05) / (8.0 - 2 * e_)
    com, sem = (cdm.calcular(*_pre_moldado(c, xs, insercao), {}) for c in (P, 0.0))
    assert len(com) == 4 * (len(xs) - 1) and not any(x.aviso for x in (*com, *sem))
    for a, b in zip(com, sem):
        assert deve - 0.01 <= a.reacao - b.reacao <= 1.05 * deve


def test_o_aviso_nao_cita_protendidas_nem_consolos():
    from estructo.modelo import Criterio
    p, e = _pre_moldado(P, (0.0, 8.0))
    e.pavimentos[1].vigas[0].protensao = "Viga protendida"
    assert ccp.quem_nao_recebe(p, e) == []
    p.criterios = [Criterio("vigas_esforcos", pv.ESFORCOS_GRELHA)]                 # o exemplo já traz o critério do pórtico
    (_i, texto), = ccp.quem_nao_recebe(p, e)
    assert "nas vigas protendidas (V1)" in texto and "nos consolos" in texto


def test_consolo_com_a_maior_parcela_da_laje(monkeypatch):
    """A reação do pórtico leva a maior parcela da laje, seja qual for a combinação da grelha de que ela vem (D-4225): 50 kN a mais, 50 kN na reação."""
    obra = _pre_moldado(P, (0.0, 8.0))
    reacoes = []
    for parcelas in ({}, {"combinação que o pórtico não tem": 50.0, "outra": 20.0}):
        monkeypatch.setattr(cdm, "laje_direto_no_pilar", lambda *_a, parcelas=parcelas: parcelas)
        reacoes.append([x.reacao for x in cdm.calcular(*obra, {})])
    assert np.subtract(reacoes[1], reacoes[0]) == pytest.approx(50.0, abs=1e-6)
