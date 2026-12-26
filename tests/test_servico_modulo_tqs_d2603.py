"""D-2603 (VI.11d3c13, 23/12/2026): deslocamentos de serviço do vento e flechas da grelha com o módulo do concreto como o TQS
(tf/m² com 1 tf = 10 kN e cargas em tf de 9,80665 kN): × 10/9,80665 = 1,019716, e o pórtico de serviço com 1,1·Ecs.

Oráculos:
- Leituras do TQS (EST-OP-CARGAS-16B, 21/12/2026): GRELHANL.DAT com ECON 2 683 840,532, FCTK 289,647 e EACO 21 000 000 tf/m²
  (C30); PORTELS.POR com E 2,952E6 (C30) e 3,506E6 (C40); PORALF.LST, «Verificações em ELS» (0,3·vento): DeslH 5,54 cm
  (H/1030) e 1,95 cm (H/2925), DeslHp 0,41 cm (Hi/731) e 0,15 cm (Hi/2006), H = 57 m, limites H/1700 e Hi/850.
  O Estructo com Ecs no mesmo pórtico (tools/bench/deslocamentos_servico_cargas): 5,979, 2,105, 0,443 e 0,162 cm.
- Conta à mão, balanço de `test_estabilidade_els` (u6 = 162/EI).
- Conta à mão da laje fissurada, a faixa de `test_flechas_grelha_nl._oraculo` (trabalhos virtuais, Branson barra a barra). Dividir
  E, fct e Es por k dá (EI)eq(M; E/k, fct/k, Es/k) = (EI)eq(k·M; E, fct, Es)/k, e a flecha da carga p é a da carga k·p com os
  módulos da norma. Tolerância de 5 % na flecha (a daquele módulo) e de 2 % na razão ligado/desligado, declaradas antes.
"""
import math

import pytest
from test_estabilidade_els import EI, _modelo
from test_fatia_laje import caso
from test_flechas_grelha_nl import _flecha_meio, _oraculo, _pos, pav  # noqa: F401 (fixture)

from estructo import criterios as cr
from estructo.analitico import els_grelha as eg
from estructo.analitico import estabilidade as es
from estructo.lajes import armadura_grelha as ag
from estructo.lajes import dimensionamento as dm
from estructo.lajes import flecha_diferida as fd
from estructo.lajes import hiperestatico as hp
from estructo.modelo import Criterio
from estructo.normas import materiais_6118 as m6118
from estructo.vigas import els
from estructo.vigas import processamento as vp

pytestmark = pytest.mark.usefixtures("faixas_d444", "lajes_materiais_classe_antes_d2430")
K = 10.0 / 9.80665


def test_materiais_da_grelha_nao_linear_do_tqs():
    # tudo em MPa × 100: o tf do módulo, do fct e do aço vale 10 kN
    assert 100.0 * m6118.modulo_secante(30.0) == pytest.approx(2683840.532, rel=1e-6)
    assert 100.0 * 0.3 * 30.0 ** (2 / 3) == pytest.approx(289.647, rel=2e-6)
    assert 100.0 * m6118.ES_ACO_PASSIVO == pytest.approx(21000000.0)


@pytest.mark.parametrize("com_ecs, tqs", [(5.979, 5.54), (2.105, 1.95), (0.443, 0.41), (0.162, 0.15)])
def test_leituras_do_poralf(com_ecs, tqs):
    """Registro da medida (saída do roteiro com o Ecs × PORALF): a razão entre as duas é o 1,1 e o 10/9,80665."""
    assert round(com_ecs * K / 1.1, 2) == tqs
    assert abs(com_ecs - tqs) > 0.011 and abs(com_ecs / 1.1 - tqs) > 0.0025


def test_padroes_e_opcao_desligada():
    from estructo.modelo import Edificio, Obra, Projeto
    e = Edificio("E")
    p = Projeto(obra=Obra("X"), edificios=[e])
    assert cr.POR_CHAVE["els_fator_modulo"].padrao == 1.0          # o Ecs da 14.5.2 (decisão de 23/12/2026)
    assert hp.fator_modulo_servico(p, e) == pytest.approx(K, abs=1e-12)
    p.criterios.append(Criterio("servico_modulo_tf_tqs", 0.0, "edifício", e.id))
    assert hp.fator_modulo_servico(p, e) == 1.0


@pytest.mark.norma("NBR 6118", "13.3")
def test_balanco_a_mao_e_memoria():
    u6, u0 = 162.0 / EI, 0.3 * 13.0 / 500000.0
    d = es.deslocamentos_els(_modelo(), "Vento 0°", (1.0, 0.0), z0=0.0, fator_modulo=1.1, fator_u=K)
    assert d.verificacao.topo == pytest.approx(K * (u6 / 1.1 + u0), rel=1e-6)
    assert d.verificacao.limite_topo == pytest.approx(6 / 1700)
    textos = [n.texto for n in es.explicar_deslocamentos(d).percorrer()]
    assert any("E = 1,1·Ecs" in t for t in textos)
    assert any("× 1,0197" in t and "servico_modulo_tf_tqs" in t for t in textos)


@pytest.mark.norma("NBR 6118", "13.3")
def test_relatorio_do_edificio_usa_os_dois_criterios():
    from test_estabilidade_alfa import _balanco
    proj, ed = _balanco()
    [ecs] = es.do_edificio(proj, ed).deslocamentos
    assert (ecs.fator_modulo, ecs.fator_u) == (pytest.approx(1.0), pytest.approx(K))      # padrão: o Ecs (14.5.2)
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", ed.id))
    [d] = es.do_edificio(proj, ed).deslocamentos
    assert (d.fator_modulo, d.fator_u) == (pytest.approx(1.1), pytest.approx(K))
    assert abs(d.verificacao.topo) < abs(ecs.verificacao.topo)
    proj.criterios.append(Criterio("servico_modulo_tf_tqs", 0.0, "edifício", ed.id))
    [n] = es.do_edificio(proj, ed).deslocamentos
    assert n.fator_u == 1.0 and d.verificacao.topo == pytest.approx(K * n.verificacao.topo, rel=1e-9)


def _fator_els(proj, ed):
    return cr.valor_efetivo("els_fator_modulo", proj.criterios, ed.norma, edificio=ed.id).valor


def test_importado_do_tqs_e_modelo_de_validacao_ficam_com_1_1(tmp_path):
    from types import SimpleNamespace

    from estructo.tqs.edificio_pasta import criterios_do_tqs
    from tools.obra_padrao_cargas_tqs import projeto_cargas
    lidos = criterios_do_tqs(SimpleNamespace(pasta=tmp_path, criterios_modelo=None), SimpleNamespace(id="e"))
    assert [(c.valor, c.escopo, c.alvo) for c in lidos if c.chave == "els_fator_modulo"] == [(1.1, "edifício", "e")]
    proj = projeto_cargas(1)
    assert _fator_els(proj, proj.edificios[0]) == 1.1


@pytest.mark.parametrize("metodo", [fd.ALFA_TQS, fd.FLUENCIA_NA_GRELHA])
def test_grelha_integra_cresce_exatamente_k(metodo):
    """Laje e vigas sem fissura: a grelha é linear, e toda flecha (vigas do processamento, visual, vibração e alvenaria)
    é K × a do módulo da norma."""
    from estructo.analitico import flechas_grelha as fg
    from estructo.vigas import memoria_viga as mv
    r = []
    for ligado in (1.0, 0.0):
        proj, ed, ter, _laje = caso(lx=3.0, ly=3.0, hv=0.50, h=0.15, carga=1.0)
        proj.criterios += [Criterio("servico_modulo_tf_tqs", ligado, "edifício", ed.id),
                           Criterio("flecha_diferida_metodo", metodo, "edifício", ed.id)]
        proc = vp.processar_pavimento(proj, ed, ter.id)
        r.append((proc, fg.calcular(proj, ed, ter.id, proc=proc)))
    (pa, a), (pb, b) = r
    fa, fb = ([f for v in sorted(p.vigas.values(), key=lambda v: v.nome) for f in v.flechas] for p in (pa, pb))
    assert fa and [f.ai for f in fa] == pytest.approx([K * f.ai for f in fb], rel=1e-6)
    assert [f.at for f in fa] == pytest.approx([K * f.at for f in fb], rel=1e-6)
    assert set(a.verificacoes) == {"visual", "vibracao", "alvenaria"}
    for chave, v in a.verificacoes.items():
        wa, wb = max(v.w.values()), max(b.verificacoes[chave].w.values())
        assert wa == pytest.approx(K * wb, rel=1e-6, abs=1e-12)
    assert max(a.verificacoes["alvenaria"].w.values()) > 0.0
    assert "servico_modulo_tf_tqs" in repr(mv._flecha(fa[0])) and "servico_modulo_tf_tqs" not in repr(mv._flecha(fb[0]))


@pytest.mark.norma("NBR 6118", "17.3.2.1.1")
def test_dividir_os_modulos_e_o_mesmo_que_multiplicar_a_carga():
    ecs, ic, i2, mr, ma = 2683.84, 8333.0, 1900.0, 480.0, 700.0
    assert els.rigidez_equivalente(ecs / K, ic, i2, mr / K, ma) == pytest.approx(
        els.rigidez_equivalente(ecs, ic, i2, mr, K * ma) / K, rel=1e-12)


@pytest.mark.norma("NBR 6118", "17.3.2.1.1")
def test_laje_fissurada_a_mao(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    k = hp.fator_modulo_servico(proj, ed)
    assert k == pytest.approx(K)
    qk = hp.qp_de_flecha(proc.combinacoes, proj, ed)
    assert dict(qk.parcelas) == pytest.approx({c: K * f for c, f in qp.parcelas})
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    pr = _pos(lpr, dm.PRINCIPAL)
    as_m = math.pi * (pr.bitola / 1000) ** 2 / 4 / pr.espacamento
    d = 0.10 - lpr.dimensionamento.parametros.cobrimento - pr.bitola / 2000
    com, sem = (eg.resolver_incremental(proc.snapshot, c, proj, ed, arm, etapas=1) for c in (qk, qp))
    a, b = _flecha_meio(com.snapshot, com.resultado), _flecha_meio(sem.snapshot, sem.resultado)
    mao, mao_norma = _oraculo(K * 6.5, 4.0, 0.10, as_m, d), _oraculo(6.5, 4.0, 0.10, as_m, d)
    assert a == pytest.approx(mao, rel=0.05)
    assert a / b == pytest.approx(mao / mao_norma, rel=0.02)
    assert a / b > K                                       # fissurada: cresce mais que na elástica


@pytest.mark.norma("NBR 6118", "13.3")
def test_verificacoes_da_tabela_13_3():
    """QP = PP + 0,3·Q, FREQ = PP + 0,4·Q, αf = 2: visual 3k·QP; vibração 0,4k·Q; alvenaria 3k·QP − k·PP."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import flechas_grelha as fg
    from estructo.modelo import Edificio, Obra, Projeto
    e = Edificio("E")
    p = Projeto(obra=Obra("X"), edificios=[e])
    qp = cm.CombinacaoAnalise("QP1", "quase permanente", (("PP", 1.0), ("Variável", 0.3)))
    fr = cm.CombinacaoAnalise("FREQ1", "frequente", (("PP", 1.0), ("Variável", 0.4)))
    c = fg.combinacoes_das_verificacoes([fr, qp], {"PP": "permanente", "Variável": "variável"}, projeto=p, edificio=e)
    assert dict(c["visual"].parcelas) == pytest.approx({"PP": 3 * K, "Variável": 0.9 * K})
    assert dict(c["vibracao"].parcelas) == pytest.approx({"Variável": 0.4 * K})
    assert dict(c["alvenaria"].parcelas) == pytest.approx({"PP": 2 * K, "Variável": 0.9 * K})
