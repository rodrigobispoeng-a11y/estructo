"""D-2530/D-2531 (VI.11b2): viga protendida com o ELU pelos esforços do pórtico espacial, como o V-PRO do TQS.

Oráculo: equilíbrio da viga de um vão com carga uniforme. Seja qual for o engastamento nos pilares, o momento no meio
mais a média dos momentos (negativos) dos nós é p·ℓ²/8: com g = 25 e q = 10 kN/m em ℓ = 10 m, 1,4·(312,5 + 125) = 612,5
kN·m. No modelo de apoios simples os nós têm momento zero e o meio os 612,5 inteiros.
"""
import copy
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.protensao import diagramas, vpro
from estructo.protensao import processamento as pp
from estructo.tqs import comparar_vigas as cv
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso

pytestmark = pytest.mark.usefixtures("vigas_materiais_classe_antes_d2429")   # D-2429
TOTAL = 1.4 * (25.0 + 10.0) * 10.0 ** 2 / 8.0


@pytest.fixture(scope="module")
def processada():
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    pela_grelha = proc.vigas[v.id]
    portico = pm.portico_resolvido(proj, ed, "teste")
    pp.processar_protendidas(proj, ed, proc, portico=portico)
    return SimpleNamespace(proj=proj, ed=ed, ter=ter, v=v, proc=proc, grelha=pela_grelha, vp=proc.vigas[v.id])


def _md(vp):
    r = vp.protensao.dimensionamento
    em = lambda x, k: float(np.interp(x, r.x, r.md[k]))      # noqa: E731
    return em(5.0, 0), em(0.0, 1), em(10.0, 1)


def test_momento_no_apoio_vem_do_portico_e_fecha_o_equilibrio(processada):
    meio, esq, dir_ = _md(processada.vp)
    assert esq < -5.0 and dir_ == pytest.approx(esq, rel=1e-3)         # pilares iguais: simétrico
    assert meio + (abs(esq) + abs(dir_)) / 2.0 == pytest.approx(TOTAL, rel=5e-3)
    meio_g, esq_g, _ = _md(processada.grelha)
    assert meio_g == pytest.approx(TOTAL, rel=5e-3) and esq_g == pytest.approx(0.0, abs=0.5)


def test_servico_e_cordoalhas_continuam_pela_grelha(processada):
    a, b = processada.grelha.protensao.dimensionamento, processada.vp.protensao.dimensionamento
    assert a.n == b.n and np.allclose(a.tensoes["freq"][0], b.tensoes["freq"][0])


def test_passiva_do_apoio_cobre_o_momento_negativo(processada):
    r = processada.vp.protensao.dimensionamento
    assert float(np.interp(0.0, r.x, r.as_sup)) >= r.as_min > 0.0
    assert processada.vp.erro is None and processada.vp.armacao is not None


def test_cabo_editado_e_detalhe_refeito_mantem_o_elu_do_portico(processada):
    s = processada
    novo = diagramas.recalcular(s.vp, s.ed, s.ter, s.v, ())
    assert np.allclose(novo.dimensionamento.md[1], s.vp.protensao.dimensionamento.md[1])
    proc = copy.copy(s.proc)
    proc.vigas = dict(s.proc.vigas)
    pp.processar_protendidas(s.proj, s.ed, proc)                       # sem o pórtico à mão (editor de cabos)
    assert _md(proc.vigas[s.v.id]) == pytest.approx(_md(s.vp))


def test_criterio_na_grelha_mantem_os_apoios_simples(processada, monkeypatch):
    s = processada
    monkeypatch.setattr(pr, "modo_dos_esforcos", lambda *_: pr.ESFORCOS_GRELHA)
    proc = copy.copy(s.proc)
    proc.vigas = {}
    pp.processar_protendidas(s.proj, s.ed, proc, portico=object())
    assert _md(proc.vigas[s.v.id]) == pytest.approx(_md(s.grelha), abs=1e-6)


def test_calculadora_recebe_elu_do_portico_e_els_da_grelha(processada):
    v = vpro.viga_do_modelo(processada.vp.entrada, processada.vp.protensao)
    meio = v.comprimento / 2.0
    em = lambda y: float(np.interp(meio, v.x, y))            # noqa: E731
    grelha = {d.nome: d for d in processada.vp.protensao.esforco_natureza.diagramas}
    assert em(v.mg_els) == pytest.approx(grelha["G"].valor("m", 5.0), rel=5e-3)
    assert em(v.mq_els) == pytest.approx(grelha["Q"].valor("m", 5.0), rel=5e-3)
    assert 1.4 * (em(v.mg) + em(v.mq)) == pytest.approx(_md(processada.vp)[0], rel=5e-3)
    eixo = v.eixos[0]                                                   # o negativo inteiro no eixo do apoio
    assert 1.4 * float(np.interp(eixo, v.x, v.mg + v.mq)) == pytest.approx(_md(processada.vp)[1], rel=0.05)


def test_comparador_le_o_momento_da_viga_e_nao_o_da_passiva():
    """D-2531: com a viga protendida, Mk e Vsd são os do esforço da viga (como sem protensão) e o aço do RELGER, que o
    TQS calcula sem o cabo, fica informativo."""
    from estructo.tqs import resultados_vigas as rv
    from tests.test_tqs_resultados_vigas import RELGER, _vgesfs, _viga_estructo
    esf, _av = rv.ler_vgesfs(_vgesfs())
    comum = _viga_estructo()
    prot = _viga_estructo()
    prot.protensao = object()
    env = prot.dimensionamento.envoltoria                              # a do dimensionamento: o M_eq da passiva
    prot.dimensionamento.envoltoria = type(env)(env.x, tuple(0.1 * m for m in env.m_max),
                                                tuple(0.1 * m for m in env.m_min), env.v_max, env.v_min, env.t_abs)
    a, b = ({(x.vao, x.grandeza): x for x in cv.comparar_viga(esf["V1"], vp, rv.ler_relger(RELGER)).linhas}
            for vp in (comum, prot))
    for g in ("Mk+ máx", "Mk− esq.", "Vk esq."):
        assert b[1, g].estructo == pytest.approx(a[1, g].estructo, rel=1e-6, abs=1e-3)
    assert a[1, "As vão (+)"].situacao != cv.INFO
    assert b[1, "As vão (+)"].situacao == cv.INFO and "V-PRO" in b[1, "As vão (+)"].criterio
