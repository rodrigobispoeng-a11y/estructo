"""MET.20b2: barras em perfil de aço no pórtico, na grelha, no peso próprio e no processamento global.

Oráculos à mão. Pórtico de um vão engastado na base, carga uniforme na viga (Kleinlogel, *Rigid Frame Formulas*, pórtico engastado):
k = (Iv/L)/(Ip/h), momento na base q·L²/[12·(k + 2)] e no canto o dobro. Medidas do catálogo do fabricante: W 310 × 38,7
(Ix 8581 cm⁴, 49,7 cm²), HP 250 × 62,0 (Ix 8728 e Iy 2995 cm⁴, 79,6 cm²). Aço: E = 200 000 MPa, 77 kN/m³.
A deformação axial, que a fórmula despreza, muda o momento em menos de 2 %.
"""
import math

import pytest

from estructo.analitico import aco, cargas, grelha, portico
from estructo.analitico.solver import snapshot as ss
from estructo.cargas import somatorios as som
from estructo.geometria import secoes as sec
from estructo.modelo import elementos as el
from estructo.modelo.perfis_metalicos import contorno, perfil
from tests.test_edificio_metalico_met20b import _obra

IV, AV, AP, IPX, IPY = 8581e-8, 49.7e-4, 79.6e-4, 8728e-8, 2995e-8
Q = 77.0 * AV


@pytest.mark.parametrize("giro, inercia, flexao", [(0.0, IPY, 5), (math.pi / 2, IPX, 4)])
def test_portico_engastado_com_a_inercia_do_eixo_certo(giro, inercia, flexao):
    """Sem giro, a viga em x flete o pilar em torno do eixo fraco; com 90°, do forte."""
    p, e = _obra(giro)
    e.pavimentos[1].vigas.pop()
    s = cargas.carregar_portico(p, e, portico.gerar(p, e))
    r = ss.resolver_snapshot(s, "PP")
    k = (IV / 6.0) / (inercia / 4.0)
    base = Q * 36.0 / (12.0 * (k + 2.0))
    pilar = next(b for b in s.barras if b.origem[0].motivo == "lance_pilar")
    f = r.esforcos[pilar.id]
    assert abs(f[flexao]) == pytest.approx(base, rel=0.02) and abs(f[6 + flexao]) == pytest.approx(2 * base, rel=0.02)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(2 * Q * 6 + 4 * 77 * AP * 4, rel=2e-3)


def test_barra_de_aco_sem_as_reducoes_do_concreto():
    p, e = _obra()
    s = portico.gerar(p, e)
    barras = [b for b in s.barras if b.tipo == "portico"]
    assert {b.material_id for b in barras} == {aco.MATERIAL}
    assert all(b.mola_i is None and b.mola_j is None for b in barras)
    assert {m for b in barras for _c, m in b.modificadores} == {(1.0, 1.0, 1.0, 1.0)}
    assert ss.modulos_do_material(aco.material()) == (200e6, 77e6)
    # de eixo a eixo do pilar, sem o trecho rígido da ligação de concreto (o deslocamento é só a cota do centroide, se houver)
    assert all(abs(o.vetor[0]) < 1e-9 and abs(o.vetor[1]) < 1e-9 for o in s.offsets)


@pytest.mark.parametrize("nome", ["W 310 × 38,7", "L 100 × 100 × 10", "U 200 × 75 × 4,75"])
@pytest.mark.parametrize("angulo", [0.0, 0.5, math.pi / 2])
def test_mola_do_pilar_igual_a_do_contorno_girado(nome, angulo):
    """4·E·I·Σ(1/L)/4 com o I do contorno desenhado, girado; as concordâncias, que o contorno não tem, dão até 3 %."""
    from estructo.modelo.perfis_metalicos import catalogo
    if nome not in catalogo():
        nome = next(n for n, q in catalogo().items() if n.startswith(nome[:2]) and q.massa > 10)
    c, s = math.cos(angulo), math.sin(angulo)
    pr = sec.propriedades_poligono(_no_centroide([(u * c - v * s, u * s + v * c) for u, v in contorno(perfil(nome))]))
    k = {(a, b): x for a, b, x in aco.mola_do_pilar(nome, angulo, 0.5, 3.0, 4.0, "").coeficientes}
    grande = max(pr.iy, pr.iz) * 0.5
    assert k[("RX", "RX")] == pytest.approx(pr.iy * 0.5, abs=0.04 * grande)
    assert k[("RY", "RY")] == pytest.approx(pr.iz * 0.5, abs=0.04 * grande)
    assert k.get(("RX", "RY"), 0.0) == pytest.approx(-pr.iyz * 0.5, abs=0.04 * grande)


def _no_centroide(pontos):
    from estructo.geometria import poligonos as pg
    cx, cy = pg.centroide(pontos)
    return [(x - cx, y - cy) for x, y in pontos]


def _com_lajes():
    p, e = _obra()
    pav = e.pavimentos[1]
    for k, (x0, x1) in enumerate(((0.0, 3.0), (3.0, 6.0))):
        pav.lajes.append(el.Laje(nome=f"L{k + 1}", contorno=[(x0, 0.0), (x1, 0.0), (x1, 5.0), (x0, 5.0)], espessura=0.10,
                                 cargas=[el.CargaAplicada("Permanente", 1.0), el.CargaAplicada("Variável", 2.0)]))
    return p, e


def test_a_viga_de_aco_nao_tira_carga_nem_concreto_da_laje():
    p, e = _com_lajes()
    t = som.somar(p, e, e.pavimentos[1].id).por_caso()
    # menos o perfil dos quatro pilares que atravessa a laje (4 × 1/4 de seção: a laje vai até o eixo)
    aco_kn = 77.0 * (2 * 6 * AV + 5 * 28.9e-4 + 4 * 4 * AP)
    assert t["PP"] == pytest.approx(25.0 * 0.10 * 30.0 + aco_kn, rel=2e-3)
    assert sum(v for c, v in t.items() if c != "PP") == pytest.approx(3.0 * 30.0, rel=2e-3)


def test_global_da_os_esforcos_e_nao_arma_o_aco():
    from estructo import execucao_global as eg
    from estructo import processamento as prc
    p, e = _com_lajes()
    r = eg.executar(p, e, prc.CHAVES, processos=1, detalhar=True)
    assert not r.erros and not r.erros_vigas and not r.tipos_com_falha
    grelha_, lajes = r.vigas[e.pavimentos[1].id], r.lajes
    assert grelha_.vigas == {} and r.pilares.resultados == {} and lajes
    assert {b.material_id for b in grelha_.snapshot.barras if b.tipo == "grelha_viga"} == {aco.MATERIAL}
    pp = som.somar(p, e, e.pavimentos[1].id).por_caso()["PP"]
    _snap, casos, *_ = r.pilares.portico
    assert sum(v[2] for v in casos["PP"].reacoes.values()) == pytest.approx(pp, rel=2e-3)
    assert not any("ilar" in d.nome or d.nome.startswith("P") for d in r.detalhes)


def test_snapshot_de_concreto_continua_com_o_mesmo_texto():
    from estructo.analitico import contrato as ct
    assert "e_proprio" not in ct._canonico_direto(ct.MaterialAnalitico("C30", 30.0))  # noqa: SLF001
    assert ct._canonico_direto(aco.material())["e_proprio"] == 200_000.0              # noqa: SLF001


def test_grelha_so_com_vigas_fecha_com_o_portico():
    p, e = _obra()
    g = grelha.carregada(p, e, e.pavimentos[1].id, 1)
    assert not g.erros
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(77.0 * (12 * AV + 5 * 28.9e-4), rel=5e-3)
