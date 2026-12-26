"""Vento e desaprumo como casos do pórtico (fatia 1 de vento e estabilidade; D-366, D-367, D-368).

Modelo: o de `test_cargas_k4a` (planta 4,0 × 2,5 com vigas 20 × 50 e pilares 20 × 20 nos cantos), Tipo repetido 2
vezes: pisos 0, 3 e 6 m. Extensão da planta (vigas com a largura e pilares): x de −0,1 a 4,1 (4,2 m), y de −0,1 a 2,6
(2,7 m). Vento: V0 = 40 m/s, S1 = S3 = 1, categoria II, classe A; Ca digitado 1,2 (0°) e 1,3 (90°); excentricidade 15 %.

Oráculo à mão (NBR 6123:2023, 4.2, 4.3.3 e 5.3.3; modo «meio da faixa», D-366): as duas faixas têm o meio abaixo de
5 m (1,5 e 4,5 m), então S2 = 1,00·1,00·(5/10)^0,085 nas duas; q = 0,613·(40·S2)²/1000 kN/m²; vento 0° (na direção
X): ℓ1 = 2,7 m; F da faixa = q·1,2·2,7·3; piso de 3 m recebe metade de cada faixa (= F), o de 6 m a metade da de cima.
Resultante de cada piso no centro da fachada (y = 1,25) ± e, e = 0,15·2,7.
"""
import math

import pytest
from test_cargas_k4a import _caso, _pilares

from estructo.analitico import combinacoes as cm
from estructo.analitico import desaprumo as dp
from estructo.analitico import portico
from estructo.analitico import vento as vt
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio
from estructo.modelo.vento import CasoVento

# AT.3 (D-2242): oráculos com o desaprumo no pórtico (padrão de antes da troca ao TQS)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240")


def _modelo(ligado=True):
    proj, ed, _tipo, _laje = _caso(repeticoes=2)
    _pilares(ed)
    ed.vento.v0, ed.vento.categoria, ed.vento.classe = 40.0, "II", "A"
    ed.vento.casos = [CasoVento(0.0, ca=1.2), CasoVento(math.pi / 2, ca=1.3)]
    # D-368: ligado no padrão desde 29/11/2026; o caso grava o valor explícito nos dois sentidos
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed


def _q():
    s2 = (5 / 10) ** 0.085
    return 0.613 * (40.0 * s2) ** 2 / 1000


def test_forcas_por_piso_a_mao():
    proj, ed = _modelo()
    casos, avisos = vt.casos_do_edificio(proj, ed)
    assert [c.nome for c in casos] == ["Vento 0° +e", "Vento 0° -e", "Vento 90° +e", "Vento 90° -e"]
    assert not [a for a in avisos if a.startswith("VENTO-CA")]
    assert vt.larguras_das_faixas(ed, 0.0) == pytest.approx([2.7, 2.7])
    assert vt.larguras_das_faixas(ed, math.pi / 2) == pytest.approx([4.2, 4.2])
    f_faixa = _q() * 1.2 * 2.7 * 3.0
    pisos = {p.cota: p.forca for p in casos[0].forcas.pisos}
    assert pisos == pytest.approx({3.0: f_faixa, 6.0: f_faixa / 2})
    f90 = {p.cota: p.forca for p in casos[2].forcas.pisos}
    assert f90 == pytest.approx({3.0: _q() * 1.3 * 4.2 * 3.0, 6.0: _q() * 1.3 * 4.2 * 1.5})


def test_cargas_nodais_somam_a_forca_e_passam_no_centro_mais_e():
    proj, ed = _modelo()
    snap = portico.gerar(proj, ed)
    casos, _ = vt.casos_do_edificio(proj, ed)
    s, avisos = vt.com_vento(snap, ed, casos)
    assert avisos == []
    tipos = {k.id: (k.conjunto_id, k.tipo) for k in s.casos}
    assert tipos["Vento 90° -e"] == ("ELU_horizontal", cb.VENTO)
    nos = {n.id: n for n in s.nos}
    f_faixa = _q() * 1.2 * 2.7 * 3.0
    e = 0.15 * 2.7
    for nome, sinal in (("Vento 0° +e", 1), ("Vento 0° -e", -1)):
        for cota, esperado in ((3.0, f_faixa), (6.0, f_faixa / 2)):
            cs = [c for c in s.cargas_nodais if c.caso == nome and abs(nos[c.no].z - cota) < 1e-6]
            assert len(cs) == 4
            fx = sum(c.forca[0] for c in cs)
            assert fx == pytest.approx(esperado, rel=1e-6)
            assert all(abs(c.forca[1]) < 1e-9 and c.forca[2] == 0.0 for c in cs)
            # vento 0°: transversal = +Y; resultante em y = 1,25 ± e
            y = sum(c.forca[0] * nos[c.no].y for c in cs) / fx
            assert y == pytest.approx(1.25 + sinal * e, abs=1e-6)
            # nó a nó (à mão): células de 1,35 m por linha (y = 0 e y = 2,5), 0,675 por pilar; W = 2,7,
            # s̄ = 1,25, I = 4·0,675·1,25² = 4,21875 → Fi = F·(0,25 ± 0,675·1,25·e/4,21875) = F·(0,25 ± 0,2·e)
            for c in cs:
                lado = 1 if nos[c.no].y > 1.25 else -1
                assert c.forca[0] == pytest.approx(esperado * (0.25 + lado * sinal * 0.2 * e), rel=1e-5)
                assert c.momento == (0.0, 0.0, 0.0)
    assert dp.horizontais(s, [k.id for k in s.casos]) >= {"Vento 0° +e", "Vento 90° -e"}


def test_meia_faixa_de_baixo_no_pe_dos_lances_e_na_reacao():
    """S.11e3c (29/11/2026, ponte R2): a meia faixa entre a base (cota 0) e o 1º piso vai ao pé dos lances, como o
    TQS (D-366: cada faixa às duas pontas do lance), e entra no cortante da base. Oráculo à mão: faixas de 3 m com
    F = q·Ca·ℓ1·3; pé dos lances = F/2; Σ das reações em X = −(F/2 + F/2 + F/2 + F/2) = −2·F (as duas faixas inteiras)."""
    from estructo.analitico import combinacoes as cm
    proj, ed = _modelo()
    snap = portico.gerar(proj, ed)
    casos, _ = vt.casos_do_edificio(proj, ed)
    s, avisos = vt.com_vento(snap, ed, casos)
    assert avisos == []
    nos = {n.id: n for n in s.nos}
    f_faixa = _q() * 1.2 * 2.7 * 3.0
    pe = [c for c in s.cargas_nodais if c.caso == "Vento 0° +e" and abs(nos[c.no].z) < 1e-6]
    assert len(pe) == 4
    assert sum(c.forca[0] for c in pe) == pytest.approx(f_faixa / 2, rel=1e-6)
    r = cm.resolver_casos(s)["Vento 0° +e"]
    assert sum(v[0] for v in r.reacoes.values()) == pytest.approx(-2 * f_faixa, rel=1e-6)


def test_sem_excentricidade_um_caso_por_direcao_e_sem_v0_nenhum():
    proj, ed = _modelo()
    ed.vento.excentricidade = 0.0
    casos, _ = vt.casos_do_edificio(proj, ed)
    assert [c.nome for c in casos] == ["Vento 0°", "Vento 90°"]
    ed.vento.v0 = 0.0
    casos, avisos = vt.casos_do_edificio(proj, ed)
    assert casos == [] and avisos[0].startswith("VENTO-SEM-V0")


def test_distribuir_resultante_e_mesma_linha():
    f, m = vt.distribuir([0.0, 1.0, 4.0], 10.0, (-0.5, 4.5), 2.5)
    assert sum(f) == pytest.approx(10.0)
    assert sum(fi * si for fi, si in zip(f, [0.0, 1.0, 4.0])) / 10.0 == pytest.approx(2.5)
    assert m == 0.0
    # pilares gêmeos na mesma linha recebem o mesmo, em qualquer ordem
    f, m = vt.distribuir([0.0, 0.0, 2.5, 2.5], 10.0, (-0.1, 2.6), 1.25)
    assert f == pytest.approx([2.5, 2.5, 2.5, 2.5]) and m == 0.0
    f, m = vt.distribuir([1.0, 1.0], 6.0, (0.0, 2.0), 1.3)
    assert f == pytest.approx([3.0, 3.0])
    assert m == pytest.approx(6.0 * 0.3)


def test_criterio_desligado_nao_muda_o_snapshot():
    proj, ed = _modelo(ligado=False)
    snap = portico.gerar(proj, ed)
    s, avisos = vt.acoes_horizontais(proj, ed, snap)
    assert s is snap and avisos == []


def test_combinacoes_e_gama_z_com_vento_e_desaprumo():
    from estructo.analitico import cargas
    proj, ed = _modelo()
    # as quatro direções de desaprumo com o vento (D-215); a regra de 30 % (D-376) está em test_desaprumo_regra_30
    proj.criterios.append(Criterio("desaprumo_regra_30", 0.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, avisos = vt.acoes_horizontais(proj, ed, snap)
    assert avisos[0].startswith("DESAPRUMO")
    ids = {k.id for k in s.casos}
    assert {"Desaprumo 0°", "Desaprumo 270°", "Vento 0° +e", "Vento 90° -e"} <= ids
    r = cm.resolver_casos(s)
    coef, psi = cm.coeficientes_do_projeto(proj, ed)
    combs, _ = cm.combinacoes(s.casos, coef, psi)
    com_vento = [c for c in combs if c.finalidade == cb.ELU and any(n.startswith("Vento") for n, _f in c.parcelas)]
    assert com_vento
    # vento secundário entra com γq·ψ0 = 1,4·0,6 (NBR 6118:2023, tabela 11.2)
    assert any(f == pytest.approx(1.4 * 0.6) for c in com_vento for n, f in c.parcelas if n.startswith("Vento"))
    gamas, mapa = dp.segunda_ordem_global(s, r, combs, 1.1, pavimentos=3)
    g_vento = [g for g in gamas if any(n.startswith("Vento") for n, _f in
                                       next(c for c in combs if c.nome == g.combinacao).parcelas)]
    assert g_vento and all(g.valor is not None and 1.0 <= g.valor < 1.3 for g in g_vento)
    assert set(mapa) >= {g.combinacao for g in g_vento}


def test_caracteristica_soma_os_dois_conjuntos_do_modelo_iv():
    """D-374/D-368 (29/11/2026): com o vento ligado, a combinação característica das fundações soma o caso vertical
    (conjunto com o MULAXI) e o de vento (sem ele), como a de ELU (D-191), com o aviso de serviço na rigidez de ELU.
    Oráculo: a reação combinada é 1,0·R(PP) + 1,0·R(vento), componente a componente."""
    from estructo.analitico import cargas
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    proj, ed = _modelo()
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, _avisos = vt.acoes_horizontais(proj, ed, snap)
    res = cm.resolver_casos(s)
    vento = next(k.id for k in s.casos if k.id.startswith("Vento "))
    c = cm.CombinacaoAnalise("CARx", cb.CARACTERISTICA, (("PP", 1.0), (vento, 1.0)))
    r = cm.combinar(res, c)
    assert any(a.startswith("G06-MODELO-IV") for a in r.avisos)
    assert any(a.startswith("G06-ELS-CONJUNTO") for a in r.avisos)
    for no, v in r.reacoes.items():
        esperado = [a + b for a, b in zip(res["PP"].reacoes[no], res[vento].reacoes[no])]
        assert v == pytest.approx(esperado, abs=1e-9)
