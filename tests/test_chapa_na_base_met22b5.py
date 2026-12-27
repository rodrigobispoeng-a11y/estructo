"""MET.22b5: a chapa de nó do contraventamento em tubo no pé do pilar, soldada também na chapa de base e livre dos chumbadores (D-3405)."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from estructo.aco import base_do_no as bn
from estructo.aco import fabricacao as fb
from estructo.aco import verificacao_chapas_de_no as vc
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.pecas_de_aco import prismas
from estructo.modelo import ligacoes_modelo as lm

sys.path.insert(0, str(Path(__file__).parents[1] / "tools" / "bench"))
from capturar_met21b import galpao  # noqa: E402

RAIO = 88.9 / 2


def _do_pe(t):
    return [(f, n, f.chapas[n.chave]) for f in t.contraventamentos for n in f.nos if n.apoios[-1][0] == gl.NA_BASE]


def _base(p, e, k=0):
    return bn.do_pilar(e, fb.regras(e, p.criterios), [q for q in prismas(e) if q.id == e.pilares[k].id])


def _lancar(e, pilar=0, **k) -> str:
    """A macro «Placa de base» num pilar, o P1 se não se diz; devolve o id da chapa."""
    x = lm.LigacaoMetalica("BASE1", lm.BASE, [e.pilares[pilar].id], lm.conferir(lm.BASE, k))
    f = gl.gerar(e, x)
    x.criadas = {}
    for lista, novas in ((e.chapas_metalicas, f.chapas), (e.parafusos_metalicos, f.parafusos)):
        for chave, c in novas.items():
            lista.append(c)
            x.criadas[chave] = c.id
    e.ligacoes_metalicas.append(x)
    return x.criadas["CH"]


def test_base_dos_criterios():
    """W 310 × 52,0 (317 × 167) no grout de 50 e chapa de 25: topo a 75 mm. A folha dá chapa de 390 × 430 e chumbadores a 280 × 160."""
    p, e = galpao()
    b = _base(p, e)
    assert b.topo == pytest.approx(0.075) and b.d == pytest.approx(25.4)
    c = np.array(b.contorno)
    assert np.ptp(c, 0) * 1000 == pytest.approx([390, 430], abs=1)
    assert sorted(tuple(np.round(1000 * np.array(q)).astype(int)) for q in b.chumbadores) == [(-140, -80), (-140, 80), (140, -80), (140, 80)]


def test_tubo_para_acima_da_chapa_de_base():
    """A diagonal vai do topo da chapa de base, (0; 0,075), a (6,00; 3,69) m: sen 0,5161 e cos 0,8565. A quina da arruela, de 9,5 mm, vai a 56,6 mm do chumbador, em
    (140; 80): a ponta do tubo tem de ficar a mais de 61,6 mm do centro dela. O pé da perpendicular desse centro ao eixo está a 140·cos + 9,5·sen = 124,8 mm do ponto de
    trabalho, e a distância é √((140·sen − 9,5·cos)² + 80²) = 102,5. Com a ponta a 145 mm, √(20,2² + (102,5 − 44,45)²) = 61,5, não chega; a folga seguinte sob o tubo, de
    45 mm, dá (45 + 44,45·cos)/sen = 161,0 → 165 mm, e 70,6."""
    p, e = galpao()
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not t.sem_no
    nos = _do_pe(t)
    assert len(nos) == 4
    for _f, n, c in nos:
        b = n.barras[0]
        assert math.dist(b.eixo, b.inicio) == pytest.approx(165, abs=0.1)
        contorno = tuple((1000 * x, 1000 * y) for x, y in c.contorno)
        assert min(c.ponto(x, y)[2] for x, y in c.contorno) == pytest.approx(0.075, abs=1e-5)
        assert {i for i, _s in vc.apoios_da_chapa(n, contorno)} == {n.apoios[0][0], gl.NA_BASE}
        pe = [s for i, s in vc.apoios_da_chapa(n, contorno) if i == gl.NA_BASE][0]                            # da alma, a 3,8, sem passar de 185, a 10 mm da borda
        assert math.dist(*pe) == pytest.approx(170, abs=0.1)


def test_chumbador_perto_da_chapa():
    """Chapa de 9,5 e arruela de 80 de lado (raio do canto 56,6 mm): a 80 mm do plano sobram 80 − 4,75 − 56,6 = 18,7 mm; a 60 mm, nada; a 66,2, 4,85;
    e a 67, 5,6 mm."""
    p, e = galpao()
    t = fb.nos_da_fabricacao(e, p.criterios)
    f, _n, _c = next(x for x in _do_pe(t) if x[1].apoios[0][0] == e.pilares[0].id)
    b = _base(p, e)
    assert not bn.bate(b, e, f)
    f = replace(f, cortes=[])                                # só a chapa: o tubo também bateria
    assert bn.bate(replace(b, chumbadores=((0.14, 0.060),)), e, f)
    assert bn.bate(replace(b, chumbadores=((0.14, 0.0662),)), e, f)
    assert not bn.bate(replace(b, chumbadores=((0.14, 0.067),)), e, f)


def test_tubo_grosso_sobe_ate_passar_das_porcas():
    """Um tubo de 127 (raio 63,5) bateria nas porcas, a 80 mm do plano dele: sobe na diagonal até ficar livre, medido ponto a ponto."""
    p, e = galpao()
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.perfil = "TC 127,00 × 4,75"
    t = fb.nos_da_fabricacao(e, p.criterios)
    nos = [x for x in _do_pe(t) if x[1].apoios[0][0] == e.pilares[0].id]
    assert nos
    b = _base(p, e)
    for f, _n, _c in nos:
        for _i, a, _b, n in f.cortes:
            a, dentro = np.array(a), -np.array(n)
            for x, y in b.chumbadores:
                for z in np.linspace(0, b.alto, 100):
                    q = 1000 * (np.array((x, y, b.topo + z / 1000)) - a)
                    s = float(q @ dentro)                    # ao longo do tubo, que começa em s = 0
                    livre = math.hypot(max(0.0, -s), max(0.0, float(np.linalg.norm(q - s * dentro)) - 127 / 2))
                    assert livre > 1.625 * 25.4 / math.sqrt(3) + 4.9


def test_chumbador_no_plano_da_chapa():
    """Com seis chumbadores, os do meio ficam no plano da chapa de nó: ela passa por cima deles e desce até a chapa de base entre eles e o pilar (D-3559). A arruela de
    80 × 80 tem o canto a 56,6 mm do eixo, a 140; com 5 de folga, o pé vai no máximo a 78,4 e, de 5 em 5 a partir da alma (3,8), fica com 70 mm: 73,8. O recorte passa a
    75 + 9,5 + 3·25,4 + 20 + 5 = 185,7 ou mais do chão."""
    from estructo.modelo import Criterio
    p, e = galpao()
    chave = "metalicas_detalhe_chumbadores"
    p.criterios[:] = [c for c in p.criterios if c.chave != chave] + [Criterio(chave, "6", "edifício", e.id)]
    assert fb.regras(e, p.criterios).chumbadores == 6
    t = fb.nos_da_fabricacao(e, p.criterios)
    do_pe = _do_pe(t)
    assert not t.sem_no and len(do_pe) == 4
    for f, no, c in do_pe:
        x0 = next(q for q in e.pilares if q.id == no.apoios[0][0]).x
        pontos = [(1000 * abs(q[0] - x0), 1000 * q[2]) for q in (c.ponto(*v) for v in c.contorno)]
        assert max(x for x, z in pontos if z < 75.1) == pytest.approx(73.8, abs=0.1) and min(z for _x, z in pontos) == pytest.approx(75.0, abs=0.01)
        assert min(z for x, z in pontos if x > 78.4) >= 185.7
        assert not {k for k in f.soldas if k.startswith("SP")}                  # a solda na placa é a do conjunto do pilar


def test_a_chapa_recortada_sai_de_esquadro_na_folha():
    """A do galpão com seis chumbadores: de 3,8 a 383,8 e de 75 a 339,2, 380 × 264,2 mm. O retângulo de menor área, 395 × 235, deixaria o pé inclinado."""
    from estructo.aco.conjuntos_soldados import chapa_exata
    from estructo.modelo import Criterio
    p, e = galpao()
    p.criterios.append(Criterio("metalicas_detalhe_chumbadores", "6", "edifício", e.id))
    t = fb.nos_da_fabricacao(e, p.criterios)
    feitas = {chapa_exata(t.edificio, c) for _f, _n, c in _do_pe(t)}
    assert [(q.largura, q.altura) for q in feitas] == [(380.0, 264.2)]


def test_a_chapa_que_contorna_o_chumbador_se_solda_na_base_lancada():
    """Com a placa de base do modelo de três filas de chumbadores, a do meio no plano da chapa de nó, a solda do pé na placa é uma peça do nó, como na de quatro."""
    p, e = galpao()
    b = _lancar(e, no_comprimento=3)
    t = fb.nos_da_fabricacao(e, p.criterios)
    (f, no, c), = [q for q in _do_pe(t) if q[1].apoios[0][0] == e.pilares[0].id]
    assert len(c.contorno) == 8 and [s.principal for k, s in f.soldas.items() if k.startswith("SP")] == [b]


@pytest.mark.parametrize("lancada", (False, True))
def test_com_diagonais_dos_dois_lados_do_pilar_as_duas_chapas_descem(lancada):
    """Outro X entre x = 6 e 12, espelho do primeiro no pilar de x = 6: duas chapas iguais, uma de cada lado da alma, com o mesmo pé de 3,8 a 73,8."""
    from estructo.modelo import Criterio
    from estructo.modelo import barras_metalicas as bm
    p, e = galpao()
    p.criterios.append(Criterio("metalicas_detalhe_chumbadores", "6", "edifício", e.id))
    for a, b in (((6.0, 0.0, 0.0), (12.0, 0.0, 4.0)), ((12.0, 0.0, 0.0), (6.0, 0.0, 4.0))):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil="TC 88,90 × 3,00", funcao="Contraventamento", articulada_inicio=True,
                                                   articulada_fim=True))
    k = next(i for i, q in enumerate(e.pilares) if abs(q.x - 6.0) < 0.01 and abs(q.y) < 0.2)
    if lancada:
        _lancar(e, k, no_comprimento=3)
    do_pe = [q for q in _do_pe(fb.nos_da_fabricacao(e, p.criterios)) if q[1].apoios[0][0] == e.pilares[k].id]
    assert len(do_pe) == 2
    medidas = [sorted((round(1000 * abs(q[0] - 6.0), 1), round(1000 * q[2], 1)) for q in (c.ponto(*v) for v in c.contorno)) for _f, _n, c in do_pe]
    assert medidas[0] == medidas[1] and len(medidas[0]) == 8
    if not lancada:
        assert [q for q in medidas[0] if q[1] == 75.0] == [(3.8, 75.0), (73.8, 75.0)]
    assert len([k for k in do_pe[0][0].soldas if k.startswith("SP")]) == (2 if lancada else 0)


def test_base_lancada_vale_no_lugar_da_dos_criterios():
    """Com a macro «Placa de base» de 38 mm e grout de 30 no P1, a chapa de nó se apoia nela, a 68 mm, com solda própria."""
    p, e = galpao()
    x = lm.LigacaoMetalica("BASE1", lm.BASE, [e.pilares[0].id], lm.conferir(lm.BASE, {"espessura": 38.0, "graute": 30.0}))
    f = gl.gerar(e, x)
    x.criadas = {}
    for chave, c in f.chapas.items():
        e.chapas_metalicas.append(c)
        x.criadas[chave] = c.id
    for chave, c in f.parafusos.items():
        e.parafusos_metalicos.append(c)
        x.criadas[chave] = c.id
    e.ligacoes_metalicas.append(x)
    b = _base(p, e)
    assert b.chapa == x.criadas["CH"] and b.topo == pytest.approx(0.068, abs=1e-4)
    t = fb.nos_da_fabricacao(e, p.criterios)
    (f, _n, c), = [q for q in _do_pe(t) if q[1].apoios[0][0] == e.pilares[0].id]
    assert min(c.ponto(*q)[2] for q in c.contorno) == pytest.approx(0.068, abs=1e-4)
    assert any(s.principal == b.chapa for s in f.soldas.values())


@pytest.mark.parametrize("sobe", [1.2, 1.8])
def test_diagonal_rasa_so_conta_a_solda_em_cima_da_chapa_de_base(sobe):
    """O pé vai da alma, a 3,8, até 10 mm da borda, a 195: 181,2 mm, mesmo com a chapa de nó rente ao plano da base além dela."""
    p, e = galpao()
    ident = _refazer(e, "TC 88,90 × 3,00", (0.0, 0.0, 0.0), (6.0, 0.0, sobe))
    nos = [x for x in _do_pe(fb.nos_da_fabricacao(e, p.criterios)) if x[1].barras[0].ident == ident]
    (_f, n, c), = nos
    onde = vc.apoios_da_chapa(n, tuple((1000 * x, 1000 * y) for x, y in c.contorno))
    assert sum(math.dist(*s) for i, s in onde if i == gl.NA_BASE) == pytest.approx(181.2, abs=0.2)


def _refazer(e, perfil, a, b) -> str:
    from estructo.modelo import barras_metalicas as bm
    e.barras_metalicas[:] = [x for x in e.barras_metalicas if x.funcao != "Contraventamento"]
    x = bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=perfil, funcao="Contraventamento", articulada_inicio=True, articulada_fim=True)
    e.barras_metalicas.append(x)
    return x.id


@pytest.mark.parametrize("sobe", [4.0, 5.0, 6.0, 6.5, 7.0])
def test_cantoneira_no_pe_nao_encosta_no_chumbador(sobe):
    """A cantoneira fica do lado da chapa: medida nas peças prontas, a haste (raio 12,7) e as porcas (23,8) ficam livres dela."""
    from shapely.geometry import Point
    p, e = galpao()
    ident = _refazer(e, 'L 2.1/2" × 3/8"', (0.0, 0.0, 0.0), (6.0, 0.0, sobe))
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not t.sem_no
    b = _base(p, e)
    for q in (q for q in prismas(t.edificio) if q.id == ident):
        for x, y in b.chumbadores:
            for z in np.linspace(0, b.alto, 60):
                s, u, v = q.local(np.array((x, y, b.topo + z / 1000)))
                fora = max(0.0, q.s0 - s, s - q.s1)
                assert 1000 * math.hypot(fora, q.poligono.distance(Point(u, v))) > 23.8 + 4.5
