"""SE.3c: o bloco flexível no pórtico, na janela da interação e no visualizador."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import portico_com_fundacao as pf
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_portico_molas_dos_blocos_p12e6 import QUATRO, _avisos, _edificio
from tests.test_portico_molas_reacoes_se3e import PESO, carregado

FLEXIVEL = "portico_bloco_das_estacas"
CINCO = [(-1.0, -0.6), (1.0, -0.6), (1.0, 0.6), (-1.0, 0.6), (0.0, 0.0)]
FORCAS = {"PP": [(0.0, 1000.0)], "Variável": [(35.0, 200.0)]}


def modelo(escolha="flexível", pos=CINCO, altura=0.30, forcas=FORCAS, **k):
    ed, _p, projeto = _edificio(pos, modelo=3, **k)
    ed.pavimentos[0].blocos[0].altura = altura
    if escolha:
        projeto.criterios.append(replace(projeto.criterios[0], chave=FLEXIVEL, valor=escolha, id=""))
    return ed, projeto, mc.calcular(projeto, ed, resolver(forcas))


def test_estaca_sob_o_pilar_leva_mais():
    """Bloco baixo de cinco estacas: no rígido todas levam perto do mesmo; no flexível a do meio leva mais, e a soma é a mesma."""
    normais = {}
    for escolha in ("rígido", "flexível"):
        _ed, _projeto, m = modelo(escolha, forcas={"PP": [(0.0, 1000.0)], "Variável": [(0.0, 200.0)]})
        [e] = m.elementos
        normais[escolha] = np.array([x.nk_max for x in e.estacas])
        assert normais[escolha].sum() == pytest.approx(1200.0 + PESO * 0.30 / 0.60, rel=1e-5)
    r, f = normais["rígido"], normais["flexível"]
    assert f[4] > 1.1 * r[4] and f[:4] == pytest.approx([f[0]] * 4, rel=1e-6) and f[0] < r[0]


def test_escolhas_e_avisos():
    [e] = modelo()[2].elementos
    assert any("bloco flexível, em malha de 12 × 11" in a for a in e.avisos)
    pela_altura = "flexível se a altura for menor que a do bloco rígido (D-211)"
    for escolha, altura, malha in ((pela_altura, 0.30, True), (pela_altura, 1.20, False), (None, 0.30, False), ("rígido", 0.30, False)):
        _ed, _p, m = modelo(escolha, altura=altura)
        [(f, _casos)] = m._fundacoes[mbl.MINIMO].values()
        assert (f.subestrutura.malha is not None) == malha, (escolha, altura)


def test_contorno_nao_retangular_fica_rigido_com_aviso():
    ed, _p, projeto = _edificio(QUATRO, modelo=3)
    ed.pavimentos[0].blocos[0].contorno = [(-1.4, -1.0), (1.4, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    criterio_flexivel(projeto, ed)
    s = carregado(projeto, ed, {"PP": [(0.0, 500.0)]})
    assert "calculado como bloco rígido" in _avisos(s)[0] and s.vinculos[0].acopladas


def criterio_flexivel(projeto, ed):
    from estructo.modelo import Criterio
    projeto.criterios.append(Criterio(FLEXIVEL, "flexível", "edifício", ed.id))


def test_criterio_por_bloco():
    from estructo.modelo import Criterio
    ed, _p, projeto = _edificio(CINCO, modelo=3)
    b = ed.pavimentos[0].blocos[0]
    antes = dict(carregado(projeto, ed, {"PP": [(0.0, 500.0)]}).vinculos[0].molas)["UZ"]
    projeto.criterios.append(Criterio(FLEXIVEL, "flexível", "elemento", b.id))
    assert dict(carregado(projeto, ed, {"PP": [(0.0, 500.0)]}).vinculos[0].molas)["UZ"] < antes


@pytest.mark.parametrize("casos", [{}, {"excentricidade": 0.25, "angulo": 0.5}, {"dois": True}])
def test_igual_ao_portico_com_todas_as_barras(casos):
    """O solver resolve de uma vez pilar, malha, estacas e molas, com barras de módulo mil vezes maior no lugar dos braços:
    deslocamentos e esforços das estacas e da malha iguais aos da condensação."""
    n = 2 if "dois" in casos else 1
    forcas = {"PP": [(0.0, 500.0)] * n, "Variável": [(35.0, 200.0), (-10.0, 90.0)][:n]}
    ed, projeto, _m = modelo(altura=0.45, forcas=forcas, **casos)
    snap, res, _c, _a = pf.montar(projeto, ed, resolver(forcas)(projeto, ed))
    r = res["Variável"]
    e30 = ss.modulos(30.0)[0]
    materiais = [ct.MaterialAnalitico(m, 30.0, "", e / e30) for m, (e, _g) in r.modulos.items() if m.startswith(("ES-", "BF-"))]
    materiais.append(ct.MaterialAnalitico("RIG", 30.0, "", 1e3))
    rigida = replace(next(s for s in snap.secoes if s.id.startswith("BF-")), id="RIG-S", area=4.0, iy=4 / 3, iz=4 / 3, j=2.25)
    modelo_da_barra = next(b for b in snap.barras if b.tipo == pf.MALHA)
    nos = {x.id: x for x in snap.nos}
    barras = []
    for b in snap.barras:
        if b.tipo == "elo_rigido" and b.id.startswith("BF-"):
            i, j = nos[b.no_i], nos[b.no_j]
            em_pe = np.hypot(i.x - j.x, i.y - j.y) < 1e-9
            b = replace(modelo_da_barra, id=b.id, no_i=b.no_i, no_j=b.no_j, secao_id="RIG-S", material_id="RIG",
                        **({"v_ref": (1.0, 0.0, 0.0)} if em_pe else {}))
        barras.append(replace(b, tipo="portico") if b.tipo in (pf.ESTACA, pf.MALHA) else b)
    direto = ss.resolver_snapshot(ct.com_hash(replace(snap, barras=tuple(barras), secoes=(*snap.secoes, rigida),
                                                      materiais=(*snap.materiais, *materiais))), "Variável")
    for grupo in (slice(0, 3), slice(3, 6)):
        a, d = (np.array([x.deslocamentos[k][grupo] for k in sorted(r.deslocamentos)]) for x in (r, direto))
        assert np.abs(a - d).max() <= 2e-3 * np.abs(d).max()
    nossas = [b.id for b in snap.barras if b.tipo in (pf.ESTACA, pf.MALHA)]
    for grupo in (slice(0, 3), slice(3, 6), slice(6, 9), slice(9, 12)):
        a, d = (np.array([x.esforcos[b][grupo] for b in nossas]) for x in (r, direto))
        assert np.abs(a - d).max() <= 5e-3 * np.abs(d).max()


def test_reacoes_em_equilibrio_e_mesmos_esforcos_da_janela():
    ed, projeto, m = modelo()
    snap, res, _c, _a = pf.montar(projeto, ed, resolver(FORCAS)(projeto, ed))
    total = np.array(list(res["PP"].reacoes.values()))[:, :3].sum(axis=0)
    assert total == pytest.approx((0.0, 0.0, 1000.0 + PESO * 0.30 / 0.60), abs=1e-3)
    b = ed.pavimentos[0].blocos[0]
    da_janela = m.esforcos(b.id, "ELU2")[4].n
    do_portico = [res["PP"].esforcos[f"ES-{b.id}-4-B{k}"][0] for k in range(len(da_janela))]
    assert np.abs(do_portico) == pytest.approx(da_janela, rel=1e-6)


def test_no_visualizador(qtbot):
    pytest.importorskip("vtkmodules")
    from estructo_ui.janelas import esforcos_fundacao as ef
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    ed, projeto, _m = modelo()
    j = VisualizadorEsforcos(projeto, ed, ef.PREFIXO + mbl.MINIMO, "My", em_segundo_plano=False,
                             resolver=lambda p, e, c: pf.montar(p, e, resolver(FORCAS)(p, e)) if c else resolver(FORCAS)(p, e))
    qtbot.addWidget(j)
    malha = {b.id for b in j.dados[0].barras if b.tipo == pf.MALHA}
    assert malha and malha <= set(j.cena.diagramas) and "bloco" in j.vista._atores_analiticos
    j.acao_so_fundacao.setChecked(True)
    assert malha <= set(j.cena.diagramas) and "pilar" not in j.vista._atores_analiticos
