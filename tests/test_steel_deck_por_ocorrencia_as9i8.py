"""AS.9i8: a flecha e a fissuração das vigas de concreto no piso repetido com steel deck diferente em cada ocorrência (D-4228). Contas à mão na viga biapoiada
com três forças iguais nos quartos do vão, e a mesma obra com a laje na primeira ocorrência, que a grelha lê direto."""
import copy

import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cm
from estructo.analitico import curva_carga_flecha as cf
from estructo.analitico import flechas_grelha as fg
from estructo.analitico import steel_deck_por_ocorrencia as sdo
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import Criterio
from estructo.modelo import conjuntos_metalicos as cj
from estructo.protensao import diagramas as pdg
from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import diagramas as dg
from estructo.vigas import processamento as pv
from estructo.vigas.esforcos import ELS_FREQ, ELU
from tests.test_carga_concentrada_concreto_as9i4 import P, _obra

L, G, Q = 12.0, 25 * 0.1125 + 11.12 * 9.80665e-3 + 1.0, 3.0            # m; kN/m²: concreto, chapa e revestimento; sobrecarga
DE_CADA = 3.0 * 2.5                                                    # m² de laje em cada secundária, por ponta


def _piso(ocorrencias, carga=0.0, sobrecargas=None, **k):
    """O piso de 12 × 5 m com duas ocorrências e a laje nas `ocorrencias`; `sobrecargas`: a de cada uma, kN/m²."""
    p, e = _obra(carga, soltas=True, **k)
    pav = e.pavimentos[-1]
    pav.repeticoes = 2
    cotas = {i.indice: i.cota for i in e.instancias_de(pav.id)}
    area = next(c for c in e.conjuntos_metalicos if c.tipo == cj.AREA)
    e.conjuntos_metalicos.remove(area)
    for i in ocorrencias:
        c = copy.deepcopy(area)
        c.id, c.nome = f"{area.id}-{i}", f"{area.nome} {i}"
        c.parametros.update(revestimento=1.0, sobrecarga=(sobrecargas or {}).get(i, Q))
        c.pontos = [(q[0], q[1], q[2] + cotas[i] - cotas[1]) for q in c.pontos]
        e.conjuntos_metalicos.append(c)
    return p, e


def _v3(p, e, servico=True, portico=True):
    proc = pv.processar_pavimento(p, e, e.pavimentos[-1].id, portico=pdm.portico_resolvido(p, e) if portico else None, servico=servico)
    v = next(v for v in proc.vigas.values() if v.nome == "V3")
    assert v.erro is None
    return proc, v


def _maior(p, e, proc, v, tipo=ELS_FREQ):
    return max((d for d in pv.esforco_de_servico(proc, v.viga_id, v, 1, p, e).do_tipo(tipo)), key=lambda d: max(d.m))


@pytest.fixture(scope="module")
def obras():
    return {k: (*pe, *_v3(*pe)) for k, pe in {"sem": _piso(()), "em_1": _piso((1,)), "em_2": _piso((2,)), "nas_duas": _piso((1, 2))}.items()}


def test_fissuracao_a_mao(obras):
    """Três forças F nos quartos do vão: M = F · L/2 no meio, com F = (g + ψ1 · q) · 7,5 m²."""
    psi1 = cm.coeficientes_do_projeto(*obras["sem"][:2])[1][1]
    sem = max(_maior(*obras["sem"]).m)
    for k in ("em_1", "em_2", "nas_duas"):
        d = _maior(*obras[k])
        assert max(d.m) - sem == pytest.approx((G + psi1 * Q) * DE_CADA * L / 2, rel=0.03)
        assert ("ocorrência 2" in d.nome) == (k == "em_2")
    assert any("ocorrência 2" in s.combinacao for s in obras["em_2"][3].fissuracao.secoes)


def test_flecha_igual_a_da_laje_na_primeira_ocorrencia(obras):
    a, b, sem = ([f.at for f in obras[k][3].flechas] for k in ("em_1", "em_2", "sem"))
    assert b == pytest.approx(a, rel=1e-3) and b[0] > 1.2 * sem[0]


def test_o_piso_igual_nao_muda_nada(obras):
    for k in ("sem", "nas_duas"):
        p, e, proc, _v = obras[k]
        assert sdo.outras(p, e, proc) is None and ccp.na_flecha(p, e, proc, pv._dados_das_vigas(proc), 1) is proc                       # noqa: SLF001


def test_flecha_igual_nos_outros_caminhos(obras):
    """Os processos do global, uma grelha por viga, a janela «Flechas» e a curva carga × flecha."""
    from concurrent.futures import ProcessPoolExecutor
    p, e, proc, v = obras["em_2"]
    outro = copy.copy(proc)
    outro.vigas = {k: copy.copy(x) for k, x in proc.vigas.items()}
    with ProcessPoolExecutor(2, initializer=pv.iniciar_processo, initargs=(p,)) as ex:
        pv.flechas_em_paralelo({"a": outro}, e, ex, projeto=p)
    assert outro.vigas[v.viga_id].flechas == v.flechas
    por_viga = [pv._flechas(q, *obra, x, 1)[0].at for *obra, q, x in (obras["em_1"], obras["em_2"])]                                    # noqa: SLF001
    assert por_viga[1] == pytest.approx(por_viga[0], rel=1e-3)
    janelas = [fg.calcular(*obra, e_.id, proc=q) for *obra, q, _x in (obras["em_1"], obras["em_2"]) for e_ in [obra[1].pavimentos[-1]]]
    for chave in janelas[0].verificacoes:
        maiores = [max(f.flecha.at for f in j.verificacoes[chave].vigas if f.nome == "V3") for j in janelas]
        assert maiores[1] == pytest.approx(maiores[0], rel=1e-3) and maiores[0] > 0
    curvas = [cf.curva_carga_flecha(q, *obra, etapas=4).pontos[-1].flecha for *obra, q, _x in (obras["em_1"], obras["em_2"])]
    assert curvas[1] == pytest.approx(curvas[0], rel=1e-3)


def test_duas_ocorrencias_com_a_mais_carregada_em_cima():
    """Sobrecarga de 2 kN/m² embaixo e 5 em cima: a frequente é a de 5."""
    p, e = _piso((1, 2), sobrecargas={1: 2.0, 2: 5.0})
    proc, v = _v3(p, e, servico=False)
    base = max(max(d.m) for d in pv.esforco_de_servico(proc, v.viga_id, v, 1, p, e).do_tipo(ELS_FREQ) if "ocorrência" not in d.nome)
    d = _maior(p, e, proc, v)
    assert "ocorrência 2" in d.nome and max(d.m) - base == pytest.approx(cm.coeficientes_do_projeto(p, e)[1][1] * 3.0 * DE_CADA * L / 2, rel=0.03)


def test_carga_concentrada_com_o_peso_da_mesma_ocorrencia():
    """Com a força, a frequente soma o peso da laje da segunda ocorrência e ψ1 · P · L/4; a flecha é a da laje na primeira."""
    psi1, v, m = None, {}, {}
    for k in ((), (1,), (2,)):
        p, e = _piso(k, P)
        proc, v[k] = _v3(p, e)
        psi1 = cm.coeficientes_do_projeto(p, e)[1][1]
        d = _maior(p, e, proc, v[k])
        m[k] = max(d.m)
        assert ("concentrada" in d.nome) == bool(k)
    for k in ((1,), (2,)):
        assert m[k] - m[()] == pytest.approx(((G + psi1 * Q) * DE_CADA * 2 + psi1 * P) * L / 4, rel=0.03)
    assert v[(2,)].flechas[0].at == pytest.approx(v[(1,)].flechas[0].at, rel=2e-3)


def test_vigas_so_pela_grelha():
    """Com o critério de dimensionar pela grelha, o ELU também toma a ocorrência mais carregada."""
    m = {}
    for k in ((), (2,)):
        p, e = _piso(k)
        p.criterios = [Criterio("vigas_esforcos", pv.ESFORCOS_GRELHA)]
        _proc, v = _v3(p, e, servico=False)
        m[k] = max(max(d.m) for d in v.esforco.diagramas if d.tipo == ELU)
        assert len({d.nome for d in v.esforco.diagramas}) == len(v.esforco.diagramas)
        combs = dg.montar(sdo.com_as_outras(p, e, _proc), v.viga_id).combinacoes                          # a janela «Diagramas» lista todas
        assert {n for n, _t in combs} == {d.nome for d in v.esforco.diagramas}
    assert m[(2,)] - m[()] == pytest.approx(1.4 * (G + Q) * DE_CADA * L / 2, rel=0.03)


def test_protendida():
    """O serviço da V3 protendida leva G e Q da ocorrência com a laje."""
    m = {}
    for k in ((), (1,), (2,)):
        p, e = _piso(k)
        pav, v = e.pavimentos[-1], e.pavimentos[-1].vigas[2]
        v.protensao = "Viga protendida"
        portico = pdm.portico_resolvido(p, e)
        proc = pv.resolver_grelha(p, e, pav.id, portico=portico)
        pp.processar_protendidas(p, e, proc, portico=portico)
        assert proc.vigas[v.id].erro is None
        m[k] = {d.nome: max(d.m) for d in proc.vigas[v.id].protensao.esforco_natureza.diagramas}
    for k in ((1,), (2,)):
        assert set(m[k]) == {"G", "Q"}
        assert m[k]["G"] - m[()]["G"] == pytest.approx(G * DE_CADA * L / 2, rel=0.03)
        assert m[k]["Q"] - m[()].get("Q", 0.0) == pytest.approx(Q * DE_CADA * L / 2, rel=0.03)


def _com_balancos(k):
    """A V3 protendida de 12 m com os pilares a 4,5 m das pontas: o vão de 3 m não tem momento positivo."""
    p, e = _piso(k)
    pav = e.pavimentos[-1]
    for q in e.pilares:
        q.x = 4.5 if q.x < 6 else 7.5
    for v, x in zip(pav.vigas[:2], (4.5, 7.5)):
        v.pontos = [(x, 0.0), (x, 5.0)]
    for v in pav.vigas[2:4]:
        v.articulacoes = []
    v = pav.vigas[2]
    v.protensao = "Viga protendida"
    proc = pv.resolver_grelha(p, e, pav.id)
    pp.processar_protendidas(p, e, proc)
    assert proc.vigas[v.id].erro is None
    return proc.vigas[v.id]


def test_protendida_com_balancos():
    """O momento negativo da ocorrência com a laje, e a mesma obra com a laje na primeira. A chapa passa 3 m além da secundária que está a 1,5 m do pilar:
    a secundária recebe a faixa do balanço, 3 · (1,5 + 1,5)/1,5 = 6 m, mais meio vão de 1,5 m, e ΔM = −(6 + 0,75) · 2,5 · 1,5 · g."""
    braco = (3.0 * (1.5 + 1.5) / 1.5 + 0.75) * 2.5 * 1.5
    sem, em_1, em_2 = (_com_balancos(k) for k in ((), (1,), (2,)))
    m = [{d.nome: min(d.m) for d in x.protensao.esforco_natureza.diagramas} for x in (sem, em_1, em_2)]
    for x in m[1:]:
        assert x["G"] - m[0]["G"] == pytest.approx(-G * braco, rel=0.03)
        assert x["Q"] - m[0].get("Q", 0.0) == pytest.approx(-Q * braco, rel=0.03)
    a, b = em_1.protensao.dimensionamento, em_2.protensao.dimensionamento
    assert b.n == a.n >= sem.protensao.dimensionamento.n
    assert (b.as_sup >= a.as_sup - 1e-2).all() and max(b.as_sup) == pytest.approx(max(a.as_sup), rel=1e-2)


def test_mais_exigente():
    """Vale o cabo da ocorrência de mais cordoalhas, conferido com as cargas da outra, e a maior passiva de cada seção."""
    sem, com = (_com_balancos(k) for k in ((), (1,)))
    for ordem in (1, -1):
        par = [(1, copy.deepcopy(sem.protensao)), (2, copy.deepcopy(com.protensao))][::ordem]
        r = pp.mais_exigente(par, com.entrada).dimensionamento
        assert r.n == com.protensao.dimensionamento.n
        so = pc.com_outras_cargas(com.protensao.dimensionamento, sem.protensao.modelo, sem.protensao.fck)
        dela = com.protensao.dimensionamento
        mesma = pc.com_outras_cargas(dela, com.protensao.modelo, com.protensao.fck)                    # as próprias cargas devolvem o próprio resultado
        assert mesma.as_elu_sup == pytest.approx(dela.as_elu_sup, abs=1e-6) and mesma.md[1] == pytest.approx(dela.md[1], abs=1e-6)
        for campo in ("as_inf", "as_sup"):
            assert getattr(r, campo) == pytest.approx([max(x, y) for x, y in zip(getattr(so, campo), getattr(dela, campo))])


def test_cabo_que_nao_passa_na_ocorrencia_sem_a_laje():
    """O cabo que a laje da ocorrência 2 pede é demais para a viga da ocorrência 1, sem ela: a tela não diz que atende, nem ao refazer com o cabo editado."""
    p, e = _piso((2,))
    pav, v = e.pavimentos[-1], e.pavimentos[-1].vigas[2]
    v.protensao, v.h = "Viga protendida", 0.5
    proc = pv.resolver_grelha(p, e, pav.id)
    pp.processar_protendidas(p, e, proc)
    vp = proc.vigas[v.id]
    r = vp.protensao.dimensionamento
    do_1 = next(esf for k, esf in vp.protensao.ocorrencias if k == 1)
    o = pc.com_outras_cargas(r, pp.modelo_da_viga(vp.entrada, do_1)[0], vp.protensao.fck)
    assert not o.ok_servico and not r.ok_servico and any("ocorrência 1" in a for a in vp.avisos)
    novo = pdg.recalcular(vp, e, pav, v, ()).dimensionamento
    assert novo.n == r.n and not novo.ok_servico and novo.as_sup == pytest.approx(r.as_sup)
