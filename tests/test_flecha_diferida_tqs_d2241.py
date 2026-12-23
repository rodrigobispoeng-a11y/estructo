"""AT.2 (D-2241, regra da D-2240: análise e dimensionamento com o padrão do TQS): a flecha diferida como a grelha não
linear do TQS (GRELHANL, ILENTA = 1, «majoração direta das flechas imediatas pelos coeficientes α»; docs.tqs.com.br,
«Grelha Não-linear»; padrões de fábrica ALFAF1 = 1,5 e ALFAF2 = 1,3, lidos em C:\\TQSW\\SUPORTE\\FORMAS\\GRELHANL.DAT).

As parcelas entram em ordem (peso próprio, demais permanentes, variáveis), e a flecha imediata que cada uma acrescenta
leva (1 + α) dela: w∞ = w + 1,5·w(PP) + 1,3·(w(PP + perm.) − w(PP)).

Caso: a laje 4 × 16 m de `test_flechas_grelha_nl` (h = 10 cm, C30, PP 2,5 kN/m² + revestimento 4,0 kN/m², sem
variável). Oráculos à mão com a faixa de 1 m daquele módulo (`_oraculo`, trabalhos virtuais, Branson barra a barra),
tolerância de 5 % declarada antes, e a superposição linear quando não há fissura (tolerância 1e-6).
"""
from __future__ import annotations

import pytest

from estructo.analitico import els_grelha as eg
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos.processamento import tipos_dos_casos
from estructo.lajes import armadura_grelha as ag
from estructo.lajes import dimensionamento as dm
from estructo.lajes import flecha_diferida as fd
from estructo.lajes import processamento as lp
from estructo.vigas import processamento as vp

from test_fatia_laje import caso
from test_flechas_grelha_nl import _flecha_relativa, _oraculo, _pos

pytestmark = pytest.mark.usefixtures("faixas_d444", "servico_modulo_norma_antes_d2603", "grelha_nl_incremental_antes_d2605")


@pytest.fixture(scope="module")
def pav():
    proj, ed, ter, laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    lajes = lp.processar_pavimento(proj, ed, ter.id, proc=proc)
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    return proj, ed, proc, lajes, lajes.lajes[laje.id], qp


def _longo(pav, qp, arm):
    proj, ed, proc, *_ = pav
    grupos = eg.grupos_da_flecha(qp, tipos_dos_casos(proc.snapshot))
    est = eg.resolver_por_parcelas(proc.snapshot, qp, proj, ed, arm, grupos, etapas=1)
    return vp.LongoPorParcelas(est, (1.5, 1.3, 0.0), "αf por parcela")


def test_padrao_e_o_do_tqs():
    from estructo.modelo import Edificio, Obra, Projeto
    ed = Edificio("E")
    d = fd.diferida_pelos_criterios(Projeto(obra=Obra("X"), edificios=[ed]), ed)
    assert (d.metodo, d.alfa_peso_proprio, d.alfa_permanentes) == (fd.ALFA_TQS, 1.5, 1.3)


def test_grupos_peso_proprio_permanentes_variaveis(pav):
    *_, proc, _lajes, _lpr, qp = pav
    imediata, perm, var = eg.grupos_da_flecha(qp, tipos_dos_casos(proc.snapshot))
    assert imediata == ("PP",)
    assert perm == ("Permanente",) and var == ("Variável",)     # a variável existe na QP, sem carga na laje


def test_sem_fissura_superposicao_linear_e_faixa_a_mao(pav):
    """Carga a 20 % (abaixo do Mr): tudo linear. À mão: (1 + 1,5)·w(0,2·PP) + (1 + 1,3)·w(0,2·rev.), cada w pela
    superposição de resoluções lineares de cada caso (1e-6) e pela faixa com Ic (5 %): p equivalente
    0,2·(2,5·2,5 + 2,3·4,0) = 3,09 kN/m²."""
    proj, ed, proc, lajes, lpr, qp = pav
    leve = type(qp)(qp.nome, qp.finalidade, tuple((c, f * 0.2) for c, f in qp.parcelas), qp.regra)
    longo = _longo(pav, leve, {})
    assert all(f == 1.0 for f in longo.final.fatores.values())
    w = _flecha_relativa(longo.snapshot, longo.resultado)
    lin = 0.0
    for caso_id, f in leve.parcelas:
        if caso_id == "Variável":
            continue                                                  # sem carga
        so = type(qp)(f"só {caso_id}", qp.finalidade, ((caso_id, f),), qp.regra)
        r = ss.resolver_snapshot(eg._caso_da_combinacao(proc.snapshot, so), so.nome)
        lin += (2.5 if caso_id == "PP" else 2.3) * _flecha_relativa(longo.snapshot, r)
    assert w == pytest.approx(lin, rel=1e-6)
    assert w == pytest.approx(_oraculo(0.2 * (2.5 * 2.5 + 2.3 * 4.0), 4.0, 0.10, 1e-4, 0.08), rel=0.05)


def test_com_fissura_bate_com_faixa_a_mao(pav):
    """QP inteira (6,5 kN/m², fissura no meio do vão a partir de 3,62 kN/m²) com o aço real. O peso próprio sozinho
    (2,5 kN/m²) não fissura: w1 = faixa com Ic; sem variável, a última parcela é a combinação inteira (faixa de
    Branson, 25,7 mm em `test_flechas_grelha_nl`). w∞ = w + 1,5·w1 + 1,3·(w − w1) = 2,3·w + 0,2·w1."""
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    longo = _longo(pav, qp, arm)
    pr = _pos(lpr, dm.PRINCIPAL)
    import math
    as_m = math.pi * (pr.bitola / 1000) ** 2 / 4 / pr.espacamento
    d = 0.10 - lpr.dimensionamento.parametros.cobrimento - pr.bitola / 2000
    oraculo = 2.3 * _oraculo(6.5, 4.0, 0.10, as_m, d) + 0.2 * _oraculo(2.5, 4.0, 0.10, as_m, d)
    assert _flecha_relativa(longo.snapshot, longo.resultado) == pytest.approx(oraculo, rel=0.05)
    # a imediata é a última etapa: a mesma do incremental proporcional (a carga só cresce, a fissura é a mesma)
    prop = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1)
    assert _flecha_relativa(longo.final.snapshot, longo.final.resultado) == pytest.approx(
        _flecha_relativa(prop.snapshot, prop.resultado), rel=0.02)


def test_vigas_com_o_padrao_do_tqs():
    """No processamento com os padrões, a flecha total de cada vão é a deformada combinada das parcelas."""
    from estructo.vigas import servico as sv
    proj, ed, ter, laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    proc = vp.processar_pavimento(proj, ed, ter.id)
    v1 = next(v for v in proc.vigas.values() if v.nome == "V1")
    arm = vp.armaduras_das_lajes(proc, proj, ed, 1)
    for v in proc.vigas.values():
        if v.ok:
            arm.update(sv.armaduras_da_grelha(proc.snapshot, v.viga_id, v.armacao, v.dimensionamento, ocorrencia=1))
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    grupos = eg.grupos_da_flecha(qp, tipos_dos_casos(proc.snapshot))
    s1, s2, s3 = eg.resolver_por_parcelas(proc.snapshot, qp, proj, ed, arm, grupos, etapas=1)
    d = [sv.deformada_da_viga(s, v1.viga_id) for s in (s1, s2, s3)]
    if s3 is None:
        d[2] = d[1]
    w = [c + 1.5 * a + 1.3 * (b - a) for a, b, c in zip(d[0].w, d[1].w, d[2].w)]
    import dataclasses
    esperado = sv.flechas(dataclasses.replace(d[2], w=tuple(w)), v1.entrada)
    for f, e in zip(v1.flechas, esperado):
        assert f.at == pytest.approx(e.ai, rel=1e-9)
        assert f.at > f.ai and any("como o TQS" in a for a in f.avisos)
