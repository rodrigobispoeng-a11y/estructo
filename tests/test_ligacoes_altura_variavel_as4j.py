"""AS.4j: emenda, chapa de topo e chapa simples com o I soldado de altura variável na calculadora (D-3694 e D-3695).

Oráculos à mão nas docstrings: as retas das mesas, saindo da ligação, e o equilíbrio. A viga de quase todos é o IV 400/800 de 8 m, que na ponta alta tem 800 mm e
perde 400/8000 = 0,05 m por metro.
"""
from __future__ import annotations

import json
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, TF = "IV 400/800 × 200 × 8 × 12,5", 0.0125
PILAR = "W 610 × 174,0"                                     # mesa de 325 mm


def barra(perfil: str = VIGA, ponta: int = 1, vao: float = 8.0, nome: str = "Viga", reta: str = lt.CIMA) -> lt.Barra:
    return lt.barra_do_perfil(nome, perfil, ACO, ponta, vao, reta=reta)


def pronta(tipo: str, viga: lt.Barra | None = None, apoio: str = lt.MESA, pilar: str = PILAR, caso=(0.0,) * 6, **k) -> lt.Parametros:
    p = lt.sugerir(tipo, viga or barra(), None if tipo in lt.EMENDAS else lt.barra_do_perfil("Pilar", pilar, ACO, 1, 6.0), apoio=apoio)
    return replace(p, casos={"A": caso}, **k)


def reta(g: lm.Ligacao, nome: str) -> tuple[float, float]:
    """(m por metro, z em x = 0) da linha média de uma mesa vista de lado."""
    q = np.concatenate(g.peca(nome).poligonos)
    return tuple(np.polyfit(q[:, 0], q[:, 2], 1))


def caixa(g: lm.Ligacao, nome: str) -> np.ndarray:
    q = np.concatenate(g.peca(nome).poligonos)
    return np.array([q.min(0), q.max(0)])


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mesa, cima, baixo", [(lt.CIMA, 0.0, 0.05), (lt.BAIXO, -0.05, 0.0), (lt.NENHUMA, -0.025, 0.025)])
def test_as_mesas_na_chapa_de_topo(mesa, cima, baixo):
    """800 mm na face da mesa do pilar e 50 mm a menos por metro: a perda fica toda na mesa que não é reta, ou metade em cada uma. A altura da linha média das mesas na
    face é 400 − 6,25 = 393,75 mm. A chapa de 16 mm vai da mesa de baixo, 16 mm depois da face, menos a sobra, à de cima mais a dela."""
    g = lt.montar(p := pronta(lt.TOPO, barra(reta=mesa)))
    face = p.pilar.secao.h / 2
    for nome, sobe, z in (("Viga mesa superior", cima, 0.39375), ("Viga mesa inferior", baixo, -0.39375)):
        tan, em_zero = reta(g, nome)
        assert tan == pytest.approx(sobe, abs=1e-9) and em_zero + tan * face == pytest.approx(z, abs=1e-9)
    t = p.t_chapa / 1000
    assert caixa(g, "Chapa de topo")[:, 2] == pytest.approx([-0.400 + baixo * t - p.sobra_inf / 1000, 0.400 + cima * t + p.sobra_sup / 1000], abs=1e-9)
    # os cordões ficam nas mesas e na alma da ponta, a 16 mm da face
    por_fora = {s.nome: s for s in g.soldas}["mesa inferior, por fora"]
    assert por_fora.a[[0, 2]] == pytest.approx([face + t, -0.39375 + baixo * t], abs=1e-9)


def test_o_corte_da_viga_fica_no_meio_da_altura():
    """A `d` metros da face a viga tem 0,8 − 0,05·d, com a mesa de cima reta: o meio da altura sobe 0,025·d. Os esforços entram no meio da altura da face."""
    g = lt.montar(p := pronta(lt.TOPO, caso=(0.0, 0.0, -80.0, 0.0, 60.0, 0.0)))
    e = next(x for x in g.extremos if x.barra == "Viga")
    d = e.origem[0] - p.pilar.secao.h / 2
    assert d > 0.8 and e.origem[2] == pytest.approx(0.025 * d, abs=1e-9)
    assert e.aplicacao == pytest.approx([p.pilar.secao.h / 2, 0.0, 0.0], abs=1e-9)


def test_emenda_da_mesma_peca_nao_quebra_as_mesas():
    """Quem emenda uma peça só vê as mesas seguirem retas: a de cima na horizontal e a de baixo a 0,05 nos dois lados, com 800 mm no meio. Do outro lado a viga cresce."""
    g = lt.montar(p := pronta(lt.EMENDA_TOPO))
    for nome, sobe, z in (("mesa superior", 0.0, 0.39375), ("mesa inferior", 0.05, -0.39375)):
        for v in ("Viga", "Viga (outro lado)"):
            assert reta(g, f"{v} {nome}") == pytest.approx((sobe, z), abs=1e-9)
    t = p.t_chapa / 1000                                    # a maior das duas alturas nas faces é a do outro lado: 400 + 0,05·t embaixo
    assert caixa(g, "Chapa de topo") [:, 2] == pytest.approx([-0.400 - 0.05 * t - p.sobra_inf / 1000, 0.400 + p.sobra_sup / 1000], abs=1e-9)
    assert caixa(g, "Chapa de topo")[:, 2] == pytest.approx(caixa(g, "Chapa de topo (outro lado)")[:, 2])


def test_emenda_no_ponto_mais_alto_de_duas_pecas():
    """Duas peças que se encontram na ponta alta: dos dois lados a altura cai 0,05 e a mesa de baixo sobe ao se afastar da emenda."""
    g = lt.montar(pronta(lt.EMENDA_TOPO, cone_outro=-0.05))
    assert reta(g, "Viga mesa inferior")[0] == pytest.approx(0.05) and reta(g, "Viga (outro lado) mesa inferior")[0] == pytest.approx(-0.05)


def test_as_talas_acompanham_as_mesas():
    """A tala de baixo inclina-se 0,05 com a mesa e encosta na face dela: a linha média fica a (6,25 + tala/2) mm·√(1 + 0,05²) abaixo da linha média da mesa, medida a
    prumo, pois a face da mesa passa a 400 mm do meio. Os parafusos dela são normais à mesa. A de cima fica na horizontal."""
    g = lt.montar(p := pronta(lt.EMENDA_TALAS))
    assert reta(g, "Tala superior") == pytest.approx((0.0, 0.400 + p.t_tala / 2000), abs=1e-9)
    assert reta(g, "Tala inferior") == pytest.approx((0.05, -0.400 - p.t_tala / 2000 * math.hypot(1, 0.05)), abs=1e-9)
    na_de_baixo = [b for b in g.parafusos if "Tala inferior" in b.pecas]
    normal = np.array([-0.05, 0.0, 1.0]) / math.hypot(1, 0.05)
    assert na_de_baixo and all(abs(float(b.eixo @ normal)) == pytest.approx(1.0) for b in na_de_baixo)
    for b in g.parafusos:
        lm.pontas_do_parafuso(g, b)


def test_tala_dobrada_se_recusa():
    with pytest.raises(lm.LigacaoInvalida, match="tala teria de ser dobrada"):
        lt.montar(pronta(lt.EMENDA_TALAS, cone_outro=-0.05))
    # 0,047 e 0,05: a diferença, de 0,003 m por metro, some na folga da tala
    assert reta(lt.montar(pronta(lt.EMENDA_TALAS, cone_outro=0.047)), "Viga (outro lado) mesa inferior")[0] == pytest.approx(0.05)


def test_chapa_simples_na_alma_que_encolhe():
    """Na ponta baixa do IV 200/800 de 4 m a altura cresce 0,15 por metro; na alta, cai 0,15. O filete da alma de 8 mm tem 5 mm (NBR 8800:2024, Tabela 10).
    A chapa de largura L cabe até 100 − 12,5 − 5 = 82,5 mm do meio na ponta baixa, e na alta até 400 − 12,5 − 5 − 150·L embaixo."""
    p = pronta(lt.CHAPA_SIMPLES, barra("IV 200/800 × 200 × 8 × 12,5", 1, 4.0))
    livre = 0.3825 - 0.15 * p.largura_chapa / 1000
    p.chapa_z, p.furos.posicoes = -(1000 * livre - p.altura_chapa / 2) + 0.5, [(x, z) for x, z in p.furos.posicoes]
    p.furos.posicoes = [(x, z + p.chapa_z) for x, z in p.furos.posicoes]
    lt.montar(p)
    with pytest.raises(lm.LigacaoInvalida, match="parte reta das almas"):
        lt.montar(replace(p, chapa_z=p.chapa_z - 1.0))
    baixa = pronta(lt.CHAPA_SIMPLES, barra("IV 200/800 × 200 × 8 × 12,5", 0, 4.0))
    assert baixa.altura_chapa <= 165.0
    lt.montar(baixa)


def test_viga_em_viga_com_recorte():
    """Topos no mesmo nível: o recorte de cima tira a mesa e a borda dele corre paralela a ela; o de baixo não existe, porque a viga de apoio é mais alta."""
    p = pronta(lt.CHAPA_SIMPLES, barra("IV 300/500 × 150 × 6,3 × 9,5", 0, 4.0), lt.VIGA)
    assert p.recorte_cima > 0 and not p.recorte_baixo
    g = lt.montar(p)
    alma = np.concatenate(g.peca("Viga alma").poligonos)
    assert alma[:, 2].min() < -0.14 and caixa(g, "Viga mesa superior")[0, 0] == pytest.approx(p.pilar.secao.tw / 2 + p.recorte_comprimento / 1000, abs=1e-9)
    b = replace(p, viga=replace(p.viga, reta=lt.BAIXO))
    topo = sorted(q for q in np.concatenate(lt.montar(b).peca("Viga alma").poligonos).tolist() if q[2] > 0.05)
    # a mesa de cima abre 0,05: a borda do recorte também, a partir de 150 − recorte na face
    assert topo[0][2] == pytest.approx(0.150 - p.recorte_cima / 1000 + 0.05 * (topo[0][0] - p.pilar.secao.tw / 2), abs=1e-9)


def test_chapa_de_topo_em_viga_com_recorte():
    """MET.28f com a viga de 300 mm na ligação que abre 0,05 embaixo, no W 610 × 174,0 (tf 21,6) de mesmo topo: 21,6 + 10 → recorte de 35 mm. A chapa encosta na viga a t
    da alma do apoio: em cima acaba na parte reta da alma dele, 21,6 + 16 (raio) = 37,6 → 40 mm abaixo do topo, a 110 mm do meio, e embaixo passa 15 mm da mesa, que ali está a 150 + 0,05·t. O cordão da alma vai do
    mesa de baixo (9,5 mm) à borda da chapa. Numa viga que cai de 500 para 300 a chapa segue a mesa do mesmo jeito."""
    for p, h, sobe in ((_topo_na_viga(0), 300.0, -0.05), (_topo_na_viga(1), 500.0, 0.05)):
        g, t = lt.montar(p), p.t_chapa
        assert (p.recorte_cima, p.recorte_baixo, p.sobra_sup, p.sobra_inf) == (35.0, 0.0, -40.0, 15.0)
        baixo = -h / 2 + sobe * t
        assert 1000 * caixa(g, "Chapa de topo")[:, 2] == pytest.approx([baixo - 15.0, h / 2 - 40.0], abs=1e-6)
        alma = next(s for s in g.soldas if s.nome == "alma, direita")
        assert 1000 * np.array([alma.a[2], alma.b[2]]) == pytest.approx([baixo + 9.5 + 1000 * p.viga.secao.raio, h / 2 - 40.0], abs=1e-6)
        assert not any("superior" in s.nome for s in g.soldas)
        lm.malhar(g)


def _topo_na_viga(ponta: int) -> lt.Parametros:
    return pronta(lt.TOPO, barra("IV 300/500 × 150 × 6,3 × 9,5", ponta, 4.0), lt.VIGA)


def test_chapa_de_topo_na_alma_da_viga_de_apoio_que_abre():
    """O apoio IV 600/800 de 4 m abre 0,05 por metro: na largura da chapa, de 150 mm, a parte reta da alma, de
    300 − 12,5 − 5 (filete da alma de 8 mm) = 282,5 mm para cada lado do meio, perde 0,05 · 75 = 3,75 mm."""
    p = _topo_na_viga(0)
    p.pilar = barra("IV 600/800 × 200 × 8 × 12,5", 0, 4.0, "Viga de apoio")
    reta = 282.5
    assert 1000 * np.array(lt._alma_do_apoio(p, 0.075)) == pytest.approx([150.0 - 300.0 - reta + 3.75, 150.0 - 300.0 + reta - 3.75], abs=1e-6)


def test_apoio_na_alma_do_pilar_de_altura_variavel():
    """O pilar IV 300/800 de 6 m abre 0,08333 por metro: na alma dele, com viga de 310 mm, a parte reta, de
    400 − 12,5 − 5 (filete da alma de 8 mm) = 382,5 mm para cada lado do meio, perde 155 · 0,0833 = 12,9 mm."""
    p = pronta(lt.CHAPA_SIMPLES, lt.barra_do_perfil("Viga", "W 310 × 38,7", ACO), lt.ALMA, "IV 300/800 × 200 × 8 × 12,5")
    lt.montar(p)
    assert p.pilar.secao.h == pytest.approx(0.8)
    lt._caber_entre_as_mesas(p, 2 * (0.3825 - 0.0130), "a viga")
    with pytest.raises(lm.LigacaoInvalida, match="não cabe entre as mesas"):
        lt._caber_entre_as_mesas(p, 2 * (0.3825 - 0.0128), "a viga")
    with pytest.raises(lm.LigacaoInvalida, match="joelho"):
        lt.montar(replace(p, apoio=lt.MESA))


# --- os esforços ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo", [lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.EMENDA_TOPO, lt.EMENDA_TALAS])
def test_as_reacoes_fecham_com_os_esforcos(tipo):
    """N = 10, V = −25 kN e M = 15 kN·m (2 na chapa simples e nas cantoneiras) no meio da altura, na ligação: os apoios devolvem (−10, 0, 25) e, em relação ao mesmo
    ponto, −M em Y."""
    m = 2.0 if tipo in (lt.CHAPA_SIMPLES, lt.CANTONEIRAS) else 15.0
    g = lt.montar(pronta(tipo, barra("IV 200/400 × 150 × 6,3 × 9,5", 1, 3.0), pilar="W 250 × 73,0", caso=(10.0, 0.0, -25.0, 0.0, m, 0.0), elemento=60.0))
    r = lm.calcular(g)
    assert r.casos[0].fator == 1.0
    f = r.casos[0].reacoes.reshape(-1, 6)
    e = next(x for x in g.extremos if x.barra == "Viga")
    assert f[:, :3].sum(axis=0) == pytest.approx([-10.0, 0.0, 25.0], abs=0.05)
    momento = (np.cross(r.nos - e.aplicacao, f[:, :3]) + f[:, 3:]).sum(axis=0)
    assert momento == pytest.approx([0.0, -m, 0.0], abs=0.1)


# --- guardar e recusar ----------------------------------------------------------------------------------------------------
def test_guarda_e_le():
    p = pronta(lt.EMENDA_TOPO, barra(reta=lt.NENHUMA), cone_outro=0.02)
    q = gu.ler(json.loads(json.dumps(gu.guardar(p))))
    assert (q.viga.reta, q.viga.cone, q.cone_outro) == (lt.NENHUMA, p.viga.cone, 0.02)
    assert all(np.allclose(u, v) for x, y in zip(lt.montar(p).pecas, lt.montar(q).pecas) for u, v in zip(x.poligonos, y.poligonos))


def test_recusas():
    with pytest.raises(lm.LigacaoInvalida, match="varia mais de"):
        lt.montar(pronta(lt.TOPO, barra(vao=1.0)))
    with pytest.raises(lm.LigacaoInvalida, match="outro lado da emenda varia"):
        lt.montar(pronta(lt.EMENDA_TOPO, cone_outro=0.4))


def test_a_altura_constante_monta_como_antes():
    """Com W, `reta` e a abertura não mudam peça nenhuma."""
    for tipo in (lt.TOPO, lt.EMENDA_TOPO, lt.EMENDA_TALAS, lt.CHAPA_SIMPLES):
        p = pronta(tipo, lt.Barra("Viga", se.secao("W 410 × 60,0"), ACO))
        for a, b in zip(lt.montar(p).pecas, lt.montar(replace(p, viga=replace(p.viga, reta=lt.BAIXO))).pecas):
            assert all(np.array_equal(u, v) for u, v in zip(a.poligonos, b.poligonos))


def test_a_tala_da_alma_livra_o_filete():
    """No VS 400 × 44 (d 400, mesas de 9,5 mm, alma de 4,8 mm, filete mínimo de 3 mm) a parte reta tem 400 − 2 × (9,5 + 3) = 375 mm."""
    p = pronta(lt.EMENDA_TALAS, barra("VS 400 × 44"))
    lt.montar(replace(p, altura_chapa=375.0))
    with pytest.raises(lm.LigacaoInvalida, match="parte reta da alma"):
        lt.montar(replace(p, altura_chapa=377.0))
