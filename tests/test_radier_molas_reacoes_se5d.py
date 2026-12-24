"""SE.5d (D-2850): as molas das estacas do radier, pela sondagem, refeitas com a carga que cada estaca recebe nele.

Oráculos: radier rígido com uma estaca no centro, resolvido à mão com a curva bilinear carga × recalque da estaca (atrito primeiro, D-2796);
as molas do grupo pedidas direto ao motor da SE.1 (comparado com o TQS na SE.9), com as cargas lidas do próprio radier."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha as gr
from estructo.analitico import mola_laje
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_estacas as re
from estructo.fundacoes import radier_resultados as rr
from estructo.fundacoes.interacao import padrao, perfis, profundas
from estructo.modelo import Criterio
from tests.test_radier_estaqueado_se5 import KV, _com_sondagem, _lido, _tipo

SEIS = [(x, y) for x in (-2.4, 0.0, 2.4) for y in (-1.9, 1.9)]


def _criterio(proj, ed, chave, valor):
    proj.criterios.append(Criterio(chave, float(valor), "edifício", ed.id))


def _direta(proj, ed, estaca, cargas: dict) -> float:
    """kN/m: a mola da `estaca` pelo motor da SE.1, com as vizinhas nas distâncias e com as cargas {id: kN}."""
    pav = ed.pavimentos[0]
    [furo] = perfis.do_edificio(ed)
    laje = pav.lajes[0]
    topo = furo.cota_boca - (pav.cota - laje.espessura + estaca.embutimento)
    vizinhas = [(o.x - estaca.x, o.y - estaca.y, cargas[o.id]) for o in laje.estacas if o is not estaca]
    lados = [max(c) - min(c) for c in ([e.x for e in laje.estacas], [e.y for e in laje.estacas])]
    par = padrao.parametros(estaca.diametro)
    abaixo = par.indeslocavel_grupo * (min(lados) + estaca.diametro) if vizinhas else 0.0
    [g] = profundas.estacas_do_grupo(furo, _tipo(proj, ed), estaca.diametro, topo, estaca.comprimento, [(0.0, 0.0)], cargas[estaca.id],
                                     vizinhas=vizinhas, par=par, abaixo=abaixo)
    return profundas.rigidez_axial(g.fuste)


def test_radier_rigido_com_a_ponta_em_carga():
    """Radier 6 × 5 × 3 m e uma estaca de 4 m no centro. À mão: N = kv·A·w + q e w = f1·q até a resistência lateral Rl, f2 a mais depois dela,
    com f1 e f2 da curva da estaca (dois pontos do motor). O radier passa de Rl e a ponta entra."""
    proj, ed = _com_sondagem([(0.0, 0.0)], comprimento=4.0)
    laje, pav = ed.pavimentos[0].lajes[0], ed.pavimentos[0]
    laje.espessura = 3.0
    _criterio(proj, ed, "portico_molas_iteracoes", 10)
    solo, [final], _snap = _lido(proj, ed)
    [sem] = re.do_radier(proj, ed, pav, laje, pav.cota)
    rl = sem.capacidade.atrito                    # um furo só: a lateral que o motor usa
    estaca = laje.estacas[0]

    def w(q):
        return q / _direta(proj, ed, estaca, {estaca.id: q})
    f1, f2 = w(0.5 * rl) / (0.5 * rl), (w(3.0 * rl) - w(2.0 * rl)) / rl
    n = solo.media["CAR1"] * solo.area + final.carga_vertical
    k = KV * solo.area
    # N = k·(f1·Rl + f2·(q − Rl)) + q
    q = (n - k * (f1 - f2) * rl) / (1.0 + k * f2)
    assert q > 1.5 * rl
    assert final.carga_vertical == pytest.approx(q, rel=0.02)
    assert final.mola.kv == pytest.approx(q / (f1 * rl + f2 * (q - rl)), rel=0.02)
    assert final.mola.kv < 0.5 * sem.kv


@pytest.mark.parametrize("modelo", ["IV", "VI"])
def test_molas_com_as_cargas_do_radier(modelo):
    """Dez voltas: a carga que deu cada mola é a do próprio radier, dentro da tolerância, e a mola é a do motor com essas cargas em todas."""
    proj, ed = _com_sondagem(SEIS)
    ed.modelo_estrutural = modelo
    _criterio(proj, ed, "portico_molas_iteracoes", 10)
    [r] = ra.do_edificio(proj, ed)
    cargas = {e.mola.id: e.mola.carga_da_mola for e in r.estacas}
    assert max(abs(e.fora_da_mola) for e in r.estacas) <= re.TOLERANCIA + 1e-6
    assert max(cargas.values()) < 0.5 * r.estacas[0].mola.capacidade.solo          # longe da admissível de onde partiu
    for estaca, e in zip(ed.pavimentos[0].lajes[0].estacas, r.estacas):
        assert e.mola.kv == pytest.approx(_direta(proj, ed, estaca, cargas), rel=1e-4)
    # o equilíbrio: a mola lida é a do modelo, e o solo não ganha nem perde a diferença
    assert 0.97 * 30.0 <= r.solo.area <= 30.0 + 1e-6


def test_zero_voltas_uma_volta_e_o_parametro():
    proj, ed = _com_sondagem(SEIS)
    _criterio(proj, ed, "portico_molas_iteracoes", 0)
    _solo, sem, snap = _lido(proj, ed)
    assert re.cargas_usadas(snap) == {} and all(e.mola.carga_da_mola == pytest.approx(e.mola.capacidade.solo) for e in sem)
    [r] = ra.do_edificio(proj, ed)
    assert any("aumente as voltas" in a for a in r.avisos)
    # a primeira volta parte das molas com a admissível: a carga usada é a que o modelo sem voltas dá
    proj.criterios[-1].valor = 1.0
    snap = _lido(proj, ed)[2]
    usadas = re.cargas_usadas(snap)
    assert usadas == pytest.approx({e.mola.id: e.carga_vertical for e in sem}, rel=1e-6)
    [r] = ra.do_edificio(proj, ed)
    assert [e.mola.carga_da_mola for e in r.estacas] == pytest.approx([usadas[e.mola.id] for e in r.estacas])
    [secao] = [s for s in rr.memoria(r).secoes if s.titulo.startswith("Estacas")]
    assert any("Molas pela sondagem (SP1)" in getattr(b, "texto", "") for b in secao.blocos)


def test_molas_digitadas_nao_mudam():
    proj, ed = _com_sondagem([(-2.4, 0.0), (2.4, 0.0)], mola_vertical=50000.0)
    _solo, estacas, snap = _lido(proj, ed)
    assert re.cargas_usadas(snap) == {} and re.com_reacoes(proj, ed, snap) is snap
    assert [e.mola.kv for e in estacas] == [50000.0, 50000.0] and estacas[0].fora_da_mola == 0.0


def test_estaca_tracionada_fica_com_a_admissivel():
    """Momento de 20 MN·m em volta de y no topo dos pilares: a fila de um lado levanta. A mola dela é a da carga admissível; a da outra, a da carga."""
    proj, ed = _com_sondagem(SEIS)
    _criterio(proj, ed, "portico_molas_iteracoes", 0)
    snap = _lido(proj, ed)[2]
    topos = sorted((n for n in snap.nos if n.z > 2.9), key=lambda n: (n.x, n.y))
    caso = next(c.id for c in snap.casos if c.id == "PP")
    binario = tuple(ct.CargaNodal(f"M{i}", caso, n.id, (0.0, 0.0, f), (0.0, 0.0, 0.0), ()) for i, (n, f) in
                    enumerate(((topos[0], 5000.0), (topos[-1], -5000.0))))
    virado = ct.com_hash(replace(snap, cargas_nodais=snap.cargas_nodais + binario))
    proj.criterios[-1].valor = 1.0
    novo = re.com_reacoes(proj, ed, virado)
    usadas = re.cargas_usadas(novo)
    estacas = ed.pavimentos[0].lajes[0].estacas
    tracionadas = [e for e in estacas if e.id not in usadas]
    assert tracionadas and usadas and max(e.x for e in tracionadas) < max(e.x for e in estacas if e.id in usadas)
    molas = {e.id: e for e in re.do_radier(proj, ed, ed.pavimentos[0], ed.pavimentos[0].lajes[0], 0.0, usadas)}
    assert all(molas[e.id].carga_da_mola == pytest.approx(molas[e.id].capacidade.solo) for e in tracionadas)


def test_fator_do_portico_nas_molas_pela_sondagem():
    proj, ed = _com_sondagem([(0.0, 0.0)])
    pav = ed.pavimentos[0]
    [antes] = re.do_radier(proj, ed, pav, pav.lajes[0], 0.0)
    _criterio(proj, ed, "portico_molas_vertical_portico", 2.0)
    [e] = re.do_radier(proj, ed, pav, pav.lajes[0], 0.0)
    assert [n.kz for n in e.fuste.nos] == pytest.approx([2.0 * n.kz for n in antes.fuste.nos])
    assert antes.kv < e.kv < 2.0 * antes.kv                       # o encurtamento do fuste não muda


MODELOS = {"fora do nó": ([(-2.17, -1.57), (2.17, 1.57), (0.3, 0.2)], {}), "no cruzamento, sob pilar e mista": ([(0.0, 0.0), (-1.0, -1.0), (2.3, -1.7)], {}),
           "com kx e ky": ([(0.0, 0.0), (-1.0, -1.0), (2.3, -1.7)], {"base_elastica_horizontal": (3000.0, 2000.0)})}


@pytest.mark.parametrize("modelo", ["IV", "VI"])
@pytest.mark.parametrize("caso", list(MODELOS))
def test_so_a_parcela_das_estacas_muda_no_vinculo(caso, modelo, monkeypatch):
    """O modelo refeito é, vínculo a vínculo, o que sairia montado do começo com as molas novas. Estacas curtas em solo fraco: a mola cai muito."""
    posicoes, campos = MODELOS[caso]
    proj, ed = _com_sondagem(posicoes, comprimento=4.0)
    ed.modelo_estrutural = modelo
    laje = ed.pavimentos[0].lajes[0]
    laje.espessura, laje.base_elastica_kv = 3.0, 300.0
    for k, v in campos.items():
        setattr(laje, k, v)
    if "mista" in caso:
        laje.estacas[0].mola_vertical, laje.estacas[0].mola_horizontal = 50000.0, 2000.0

    def modelos():
        return pm.portico_resolvido(proj, ed, "x")[0], gr.gerar(proj, ed, ed.pavimentos[0].id)
    a = modelos()[modelo == "IV"]
    usadas = re.cargas_usadas(a)
    assert len(usadas) == sum(not e.mola_vertical for e in laje.estacas)
    original = re.do_radier
    antes, depois = original(proj, ed, ed.pavimentos[0], laje, 0.0), original(proj, ed, ed.pavimentos[0], laje, 0.0, usadas)
    assert min(d.kv / s.kv for s, d in zip(antes, depois)) < 0.5
    monkeypatch.setattr(re, "com_reacoes", lambda _p, _e, s: s)
    monkeypatch.setattr(re, "cargas_na_grelha", lambda *_a: ({}, ""))
    monkeypatch.setattr(re, "do_radier", lambda p, e, pav, la, z, cargas=None: original(p, e, pav, la, z, usadas))
    b = modelos()[modelo == "IV"]
    va, vb = ({v.no: v for v in s.vinculos} for s in (a, b))
    assert va.keys() == vb.keys()
    for no, v in va.items():
        ka, kb = (gr.matriz_das_molas(z.molas, z.acopladas) for z in (v, vb[no]))
        assert v.restricoes == vb[no].restricoes and abs(ka - kb).max() <= 1e-9 * max(1.0, abs(kb).max())


def test_modelo_iv_base_do_pilar_e_radier_com_as_mesmas_molas():
    """Achado da revisão: a mola da laje na base dos pilares do pórtico saía da grelha com a carga admissível. Radier rígido à mão, vertical: a mola no
    centro é ΣK das estacas mais kv·A."""
    proj, ed = _com_sondagem([(-2.0, -1.5), (2.0, -1.5), (-2.0, 1.5), (2.0, 1.5)], comprimento=4.0)
    ed.modelo_estrutural = "IV"
    laje = ed.pavimentos[0].lajes[0]
    laje.espessura, laje.base_elastica_kv = 3.0, 300.0
    [r] = ra.do_edificio(proj, ed)
    kz = mola_laje.molas_no_ponto(proj, ed, ed.pavimentos[0].id, 1, (0.0, 0.0))[0]
    assert kz == pytest.approx(sum(e.mola.kv for e in r.estacas) + 300.0 * r.solo.area, rel=0.03)
    assert sum(e.mola.kv for e in r.estacas) < 0.5 * sum(e.kv for e in re.do_radier(proj, ed, ed.pavimentos[0], laje, 0.0))


def test_radier_repetido_fica_com_a_admissivel():
    proj, ed = _com_sondagem(SEIS)
    snap = _lido(proj, ed)[2]
    v = next(v for v in snap.vinculos if re.tem_estaca(v))
    outra = replace(v, origem=tuple(replace(o, ocorrencia=2) for o in v.origem))
    with pytest.raises(ValueError, match="pavimento repetido"):
        re.com_reacoes(proj, ed, replace(snap, vinculos=(*snap.vinculos, outra)))
