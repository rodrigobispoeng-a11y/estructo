"""MET.14i2: chapa de topo com chapas de compensação (111 e 112), chapa frontal com nervura (65) e duas vigas com chapas de topo em cima do pilar (50) (D-4034, D-4035).
Oráculos à mão nas docstrings: equilíbrio do nó, braço entre os parafusos tracionados e a mesa comprimida, e a posição das peças pelas medidas dos perfis."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_topo_viga as tv
from estructo.aco import secoes as se
from estructo.aplicacoes import importar_ligacoes as imp
from estructo.modelo import perfis_metalicos as pf

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = "W 310 × 38,7", "HP 250 × 62,0"             # 310 × 165 × 5,8 × 9,7


def _b(perfil: str, nome: str = "Viga") -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _na_viga(como: str, m: float = 0.0, v: float = 0.0, viga: str = VIGA, apoio: str = VIGA, desnivel: float = 0.0) -> lt.Parametros:
    p = lt.sugerir(lt.TOPO, _b(viga), _b(apoio, "Apoio"), apoio=lt.VIGA, desnivel=desnivel, na_viga=tv.NaViga(como))
    p.casos = {"A": (0.0, 0.0, v, 0.0, m, 0.0)}
    return p


def _dos_dois_lados(p: lt.Parametros) -> lt.Parametros:
    p = lt.sugerir_outra(p)
    p.outra.casos = dict(p.casos)
    return p


def _duas(casos: tuple, **k) -> lt.Parametros:
    p = lt.sugerir(lt.SOBRE, _b(VIGA), _b(PILAR, "Pilar"), apoio=lt.NO_TOPO, assento=ass.Assento(duas=True, chapas=True, **k))
    p.casos = {"A": casos}
    return p


def _calcular(p: lt.Parametros) -> lm.Resultado:
    """Com a malha mais aberta e a força da solda tirada no cordão inteiro."""
    g = lt.montar(p)
    g.flambagem, g.elemento = 0, 0.05
    for s in g.soldas:
        s.media = 0.5
    return lm.calcular(g, rigidez=False)


def _reacao(r: lm.Resultado) -> tuple[np.ndarray, np.ndarray]:
    q = r.casos[0].reacoes.reshape(-1, 6)
    return q[:, :3].sum(axis=0), (np.cross(r.nos, q[:, :3]) + q[:, 3:]).sum(axis=0)


def _mm(peca: lm.Peca, eixo: int) -> list[float]:
    x = np.vstack(peca.poligonos)[:, eixo]
    return [round(1000 * float(x.min()), 2), round(1000 * float(x.max()), 2)]


# --------------------------------------------------------------------------------------------------- 111 e 112
def test_onde_ficam_as_chapas_de_compensacao():
    """Vigas iguais de topo alinhado: recorte de 9,7 + 10 = 20 mm em cima e embaixo. Mesa de 9,7 mm: chapa de 12,5, na largura (165 − 5,8)/2 = 79,6, ou 75. O meio
    dela fica a 155 − 20 − 15 − 6,25 = 113,75 do meio da viga, e ela vai da chapa de topo, em 2,9 + 16 = 18,9 mm do eixo do apoio, até 195 mm depois: 121 mm além do
    recorte, que acaba em 2,9 + 90. São 12,5 · 75 · 345/1,1 = 294 kN em dois filetes de 0,6 · 485 · 5,66/1,35 = 1,22 kN/mm: 120,6 mm."""
    p = _na_viga(tv.COMPENSADA, 10.0)
    assert (p.recorte_cima, p.recorte_baixo, p.na_viga.t, p.na_viga.largura, p.na_viga.recuo, p.na_viga.comprimento) == (20.0, 20.0, 12.5, 75.0, 15.0, 195.0)
    g = lt.montar(p)
    chapas = {q.nome: q for q in g.pecas if q.nome.startswith("Chapa de compensação")}
    assert len(chapas) == 4
    for k, onde in ((1, "cima"), (-1, "baixo")):
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            q = chapas[f"Chapa de compensação de {onde}, {txt}"]
            assert _mm(q, 2) == [k * 113.75] * 2 and _mm(q, 0) == [18.9, 213.9]
            assert _mm(q, 1) == sorted([lado * 2.9, lado * 77.9])
    d = p.furos.d                                           # a porca livra a chapa e o cordão dela
    assert max(abs(z) for _, z in p.furos.posicoes) + 0.866 * d <= 113.75 - 6.25 - p.na_viga.solda * math.sqrt(2)


def test_so_o_lado_recortado_tem_chapa():
    """Apoio de 525 mm com os topos alinhados: a mesa de baixo da viga de 310 não bate em nada e segue inteira até a chapa de topo."""
    g = lt.montar(_na_viga(tv.COMPENSADA, 10.0, apoio="W 530 × 66,0"))
    assert {q.nome for q in g.pecas if "compensação" in q.nome} == {f"Chapa de compensação de cima, {x}" for x in ("esquerda", "direita")}
    assert any(s.nome.startswith("mesa inferior") for s in g.soldas) and not any(s.nome.startswith("mesa superior") for s in g.soldas)


def test_as_chapas_levam_o_momento_ate_a_chapa_de_topo():
    """112: momentos iguais de 10 kN·m dos dois lados. A viga de apoio não recebe nada. Na chapa de topo, o binário das chapas de compensação, a 113,75 mm do meio,
    fica abaixo dos 10 kN·m e leva a maior parte deles; o resto é da alma. Na horizontal, o que as de baixo comprimem a mais do que as de cima puxam sai nos dois
    cordões da alma."""
    r = _calcular(_dos_dois_lados(_na_viga(tv.COMPENSADA, 10.0)))
    f, m = _reacao(r)
    assert r.casos[0].fator == 1.0 and np.abs(f).max() < 0.05 and np.abs(m).max() < 0.05
    solda = r.casos[0].soldas
    de = lambda onde: sum(s.forca for n, s in solda.items() if n.startswith(f"Chapa de compensação de {onde}") and "na chapa de topo" in n)  # noqa: E731
    assert 0.65 * 10.0 < (de("cima") + de("baixo")) * 0.11375 < 10.0
    assert solda["alma, esquerda"].forca + solda["alma, direita"].forca == pytest.approx(de("baixo") - de("cima"), abs=1.5)


@pytest.mark.parametrize("muda, texto", [
    (lambda p: setattr(p.na_viga, "comprimento", 120.0), "passar ao menos 50 mm do recorte"),
    (lambda p: setattr(p.na_viga, "recuo", 4.0), "menor que a perna"),
    (lambda p: setattr(p.na_viga, "largura", 90.0), "mais larga que a chapa de topo"),
    (lambda p: setattr(p.na_viga, "como", "outra"), "escolha o arranjo"),
    (lambda p: setattr(p, "sobra_sup", -40.0), "acaba antes da"),
    (lambda p: (setattr(p, "recorte_cima", 0.0), setattr(p, "recorte_baixo", 0.0), setattr(p, "sobra_sup", 0.0)), "aumente a sobra|bate na mesa"),
    (lambda p: setattr(p, "furos", replace(p.furos, posicoes=[(y, z * 113.75 / 80) for y, z in p.furos.posicoes])), "em cima das chapas de compensação"),
    (lambda p: setattr(p, "apoio", lt.ALMA), "ligada à alma de outra viga"),
])
def test_compensada_que_nao_monta_diz_o_motivo(muda, texto):
    p = _na_viga(tv.COMPENSADA, 10.0)
    muda(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


# --------------------------------------------------------------------------------------------------- 65
def test_onde_fica_a_chapa_frontal():
    """Mesas do apoio de 165 mm: a ponta fica a 82,5 do eixo e, com parafuso de 19,05, a chapa frontal 35 mm depois: a porca, de 0,8 · 19,05 = 15,2, e a
    meia largura da chave, de 0,866 · 19,05 = 16,5, somam 31,7. De 16 mm, a chapa vai de 117,5 a 133,5, e a viga começa em 149,5. A nervura vai de mesa a mesa, ±(155 − 9,7) = 145,3, e a chapa passa 15 mm da viga."""
    p = _na_viga(tv.FRONTAL, v=-40.0)
    assert not p.recorte_cima and not p.recorte_baixo and p.na_viga.fora == 35.0
    g = lt.montar(p)
    assert _mm(g.peca("Chapa frontal"), 0) == [125.5] * 2 and _mm(g.peca("Chapa frontal"), 2) == [-170.0, 170.0]
    assert _mm(g.peca("Nervura da chapa frontal"), 0) == [2.9, 117.5] and _mm(g.peca("Nervura da chapa frontal"), 2) == [-145.3, 145.3]
    assert _mm(g.peca("Viga alma"), 0)[0] == 149.5
    assert all(b.pecas == ("Chapa de topo", "Chapa frontal") for b in g.parafusos)


def test_a_nervura_leva_o_cortante_e_os_parafusos_a_excentricidade():
    """65: 40 kN com momento nulo na alma do apoio, a 2,9 mm do eixo dele. A nervura entrega os 40 kN em dois cordões na chapa frontal, 20 em cada. Entre as duas
    chapas, em x = 133,5, há 40 · 0,1306 = 5,22 kN·m, que tracionam embaixo: com o braço da fila de baixo (−110) à de cima (+110), 5,22/0,220 = 23,7 kN, e até a borda da
    chapa (+170), 18,7. Os quatro parafusos dividem o cortante por igual."""
    p = _na_viga(tv.FRONTAL, v=-40.0)
    r = _calcular(p)
    c, g = r.casos[0], r.ligacao
    f, m = _reacao(r)
    assert c.fator == 1.0 and f == pytest.approx([0, 0, 40.0], abs=0.05) and abs(m[1]) == pytest.approx(40 * 0.0029, abs=0.02)
    for txt in ("esquerda", "direita"):
        assert c.soldas[f"Nervura da chapa frontal, na chapa frontal, {txt}"].forca == pytest.approx(20.0, rel=0.03)
    de_baixo = sum(c.parafusos[b.nome].tracao for b in g.parafusos if b.centro[2] < 0)
    assert 18.7 < de_baixo < 1.1 * 23.7
    assert [c.parafusos[b.nome].corte for b in g.parafusos] == pytest.approx([10.0] * 4, rel=0.03)


def test_frontal_dos_dois_lados_e_nervura_de_tras():
    """Nas duas pontas, o momento passa de viga a viga e o apoio não recebe nada; com uma viga só, a nervura de trás é o espelho da da frente, sem ir além da mesa."""
    r = _calcular(_dos_dois_lados(_na_viga(tv.FRONTAL, 15.0)))
    f, m = _reacao(r)
    assert r.casos[0].fator == 1.0 and np.abs(f).max() < 0.05 and np.abs(m).max() < 0.05
    p = _na_viga(tv.FRONTAL, 15.0)
    p.na_viga.atras = True
    assert _mm(lt.montar(p).peca("Nervura de trás"), 0) == [-82.5, -2.9]
    p = _dos_dois_lados(_na_viga(tv.FRONTAL, 15.0))
    p.na_viga.atras = True
    with pytest.raises(lm.LigacaoInvalida, match="nervura de trás"):
        lt.montar(p)


def test_viga_mais_baixa_ou_mais_alta_que_o_apoio():
    """A nervura afina da altura do apoio até a da chapa frontal quando a viga é a mais baixa, e só pega a parte comum quando ela é a mais alta."""
    baixa = lt.montar(_na_viga(tv.FRONTAL, 10.0, apoio="W 530 × 66,0"))
    na_frente = [s for s in baixa.soldas if s.nome == "Nervura da chapa frontal, na chapa frontal, direita"][0]
    s = se.secao("W 530 × 66,0")
    assert [round(1000 * float(x[2]), 1) for x in (na_frente.a, na_frente.b)] == [-170.0, round(155 - 1000 * s.tf, 1)]
    alta = lt.montar(_na_viga(tv.FRONTAL, 10.0, viga="W 530 × 66,0", apoio=VIGA))
    assert _mm(alta.peca("Nervura da chapa frontal"), 2) == [round(1000 * s.h / 2 - 310 + 9.7, 2), round(1000 * s.h / 2 - 9.7, 2)]


@pytest.mark.parametrize("muda, texto", [
    (lambda p: setattr(p, "recorte_cima", 20.0), "não se recorta"),
    (lambda p: setattr(p.na_viga, "fora", 3.0), "perto demais da mesa"),
    (lambda p: setattr(p, "furos", replace(p.furos, posicoes=[(y / 3, z) for y, z in p.furos.posicoes])), "batem na nervura"),
    (lambda p: setattr(p, "desnivel", 290.0), "menos de 60 mm da nervura"),
    (lambda p: (setattr(p.na_viga, "fora", 20.0), setattr(p, "sobra_sup", 60.0), setattr(p, "furos", replace(p.furos, posicoes=[(y, z * 150 / 110) for y, z in p.furos.posicoes]))), "afaste a chapa ao menos 33 mm"),
])
def test_frontal_que_nao_monta_diz_o_motivo(muda, texto):
    p = _na_viga(tv.FRONTAL, 10.0)
    muda(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


# --------------------------------------------------------------------------------------------------- 50
def test_onde_ficam_as_chapas_das_duas_vigas():
    """De nível: a nervura de 200 mm desce da mesa de baixo, em −155, até o pé, em −355; o pé e a tampa, de 16 mm cada, deixam o topo do pilar em −387. As chapas de topo
    vão de 0 a 16 mm de cada lado do eixo, do pé até 15 mm acima da viga."""
    p = _duas((0.0, 0.0, -30.0, 0.0, 0.0, 0.0, 0.0, -30.0, 0.0))
    g = lt.montar(p)
    for k, fim in ((1, ""), (-1, " (outro lado)")):
        assert _mm(g.peca("Chapa de topo" + fim), 0) == [k * 8.0] * 2 and _mm(g.peca("Chapa de topo" + fim), 2) == [-355.0, 155 + p.assento.sobra_topo]
        assert _mm(g.peca("Pé" + fim), 2) == [-363.0] * 2 and _mm(g.peca("Pé" + fim), 0) == sorted([0.0, k * p.assento.pe])
        assert _mm(g.peca("Nervura do pé" + fim), 2) == [-355.0, -155.0]
    assert _mm(g.peca("Pilar alma"), 2)[1] == -387.0 and _mm(g.peca(ass.TAMPA), 2) == [-379.0] * 2


def test_o_momento_passa_de_uma_viga_a_outra_pelos_parafusos():
    """50: 20 kN·m iguais nas duas, com as mesas de cima tracionadas. O pilar não recebe nada, e a fila de cima (z = 110) puxa com o braço até a mesa de baixo
    comprimida (z = −150,15): 20/0,260 = 76,9 kN nos dois parafusos."""
    r = _calcular(_duas((0.0, 0.0, 0.0, 0.0, 20.0, 0.0, 0.0, 0.0, 20.0)))
    f, m = _reacao(r)
    assert r.casos[0].fator == 1.0 and np.abs(f).max() < 0.05 and np.abs(m).max() < 0.05
    por_fila = {}
    for b in r.ligacao.parafusos:
        if b.nome.startswith("T"):
            por_fila[round(1000 * b.centro[2])] = por_fila.get(round(1000 * b.centro[2]), 0.0) + r.casos[0].parafusos[b.nome].tracao
    assert max(por_fila) == 110 and por_fila[110] == pytest.approx(76.9, rel=0.05)
    assert sum(v for z, v in por_fila.items() if z != 110) < 5.0


def test_o_pilar_recebe_o_que_as_duas_vigas_nao_equilibram():
    """30 kN e 12 kN·m de um lado, com 10 kN de tração, e 50 kN e 4 kN·m do outro: o pilar leva 80 kN, 10 kN na horizontal e, em torno do nó, 8 kN·m."""
    r = _calcular(_duas((10.0, 0.0, -30.0, 0.0, 12.0, 0.0, 0.0, -50.0, 4.0)))
    f, m = _reacao(r)
    assert r.casos[0].fator == 1.0 and f == pytest.approx([-10.0, 0.0, 80.0], abs=0.05) and m == pytest.approx([0.0, -8.0, 0.0], abs=0.05)


def test_cumeeira_em_cima_do_pilar():
    """As duas vigas caem 10 %, 5,71°, saindo do pilar: com 40 kN perpendiculares ao eixo de cada uma, o pilar leva 2 · 40 · cos 5,71° = 79,6 kN e nada na horizontal. Os topos
    encontram-se no eixo, em 155/cos 5,71° = 155,8 mm, e o pé fica na horizontal."""
    p = _duas((0.0, 0.0, -40.0, 0.0, 0.0, 0.0, 0.0, -40.0, 0.0), inclinacao=-5.71, inclinacao_outra=-5.71)
    r = _calcular(p)
    f, _ = _reacao(r)
    assert r.casos[0].fator == 1.0 and f == pytest.approx([0.0, 0.0, 79.6], abs=0.1)
    c, a = ass.as_duas_com_chapas(p)
    assert c.face(0.0, 1) == pytest.approx(0.1558, abs=1e-4) and a.face(0.0, 1) == pytest.approx(0.1558, abs=1e-4)
    assert c.face(0.5, 1) == pytest.approx(0.1558 - 0.05, abs=2e-4) and a.face(0.5, 1) == pytest.approx(0.1558 - 0.05, abs=2e-4)
    assert abs(r.ligacao.peca("Pé").normal[2]) == pytest.approx(1.0)


def test_cumeeira_com_as_vigas_carregadas_diferente():
    """As duas a 10° para baixo, com 60 kN e 12 kN·m à direita e 40 kN e 3 kN·m à esquerda, no eixo do pilar: sobem 100 · cos 10° = 98,48 kN, sobram (60 − 40) · sen 10° =
    3,47 kN na horizontal e 12 − 3 = 9 kN·m no pilar."""
    r = _calcular(_duas((0.0, 0.0, -60.0, 0.0, 12.0, 0.0, 0.0, -40.0, 3.0), inclinacao=-10.0, inclinacao_outra=-10.0))
    f, m = _reacao(r)
    assert r.casos[0].fator == 1.0 and np.abs(f) == pytest.approx([3.47, 0.0, 98.48], abs=0.02) and np.abs(m) == pytest.approx([0.0, 9.0, 0.0], abs=0.02)


def test_vigas_diferentes_com_o_topo_alinhado():
    p = _duas((0.0,) * 9, outra="W 410 × 53,0")
    g, h = lt.montar(p), 1000 * se.secao("W 410 × 53,0").h
    topo = lambda n: _mm(g.peca(n), 2)[1]  # noqa: E731
    assert topo("Chapa de topo") == topo("Chapa de topo (outro lado)")
    assert _mm(g.peca("Pé"), 2) == _mm(g.peca("Pé (outro lado)"), 2) == [round(155 - h - 200 - p.assento.t_pe / 2, 2)] * 2


@pytest.mark.parametrize("muda, texto", [
    (lambda p: setattr(p, "furos_mesa", lt.Furacao()), "não têm parafusos entre si"),
    (lambda p: setattr(p.assento, "sobra_topo", 0.0), "menor que a perna"),
    (lambda p: setattr(p.assento, "altura", 40.0), "pequena demais"),
    (lambda p: setattr(p.assento, "pe", 400.0), "passam da tampa"),
    (lambda p: setattr(p, "furos", replace(p.furos, posicoes=[(x / 3, y) for x, y in p.furos.posicoes])), "batem na chapa de topo ou na nervura"),
    (lambda p: setattr(p.assento, "largura", 150.0), "mais estreitas que a mesa"),
])
def test_duas_com_chapas_que_nao_monta_diz_o_motivo(muda, texto):
    p = _duas((0.0,) * 9)
    muda(p)
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(p)


# --------------------------------------------------------------------------------------------------- guardar, série de perfis e 3D
def test_guardar_e_ler():
    """A entrada volta igual, e as que já existiam não ganham campo novo: a assinatura delas não muda."""
    for p in (_dos_dois_lados(_na_viga(tv.COMPENSADA, 10.0)), _na_viga(tv.FRONTAL, 10.0), _duas((0.0,) * 9, inclinacao=-5.71, inclinacao_outra=-5.71)):
        d = lgd.guardar(p)
        assert lgd.guardar(lgd.ler(d)) == d
        a, b = lt.montar(p), lgd.montar(d)
        assert [(x.nome, x.t) for x in a.pecas] == [(x.nome, x.t) for x in b.pecas] and all(np.allclose(x.centro, y.centro) for x, y in zip(a.parafusos, b.parafusos))
    antiga = lt.sugerir(lt.SOBRE, _b(VIGA), _b(PILAR, "Pilar"), apoio=lt.NO_TOPO, assento=ass.Assento(duas=True))
    antiga.casos = {"A": (0.0,) * 9}
    assert not {"chapas", "t_topo", "inclinacao_outra"} & set(lgd.guardar(antiga)["assento"]) and "na_viga" not in lgd.guardar(antiga)


@pytest.mark.parametrize("viga, apoio", [("W 200 × 26,6", "W 310 × 38,7"), ("W 310 × 38,7", "W 530 × 66,0"), ("W 460 × 60,0", "W 460 × 60,0"), ("W 610 × 101,0", "W 610 × 101,0"),
                                         ("W 150 × 18,0", "W 310 × 38,7"), ("W 310 × 28,3", "W 410 × 60,0"), ("W 200 × 52,0", "W 200 × 26,6")])          # mesa de 100 mm; porca na altura da mesa do apoio
def test_medidas_sugeridas_montam_a_malha_e_cumprem_as_minimas(viga, apoio):
    casos = [_na_viga(como, 10.0, viga=viga, apoio=apoio) for como in tv.COMO]
    casos += [_dos_dois_lados(p) for p in casos]
    p = lt.sugerir(lt.SOBRE, _b(viga), _b(PILAR, "Pilar"), apoio=lt.NO_TOPO, assento=ass.Assento(duas=True, chapas=True))
    p.casos = {"A": (0.0,) * 9}
    for q in (*casos, p):
        g = lt.montar(q)
        g.elemento = 0.06
        lm.malhar(g)
        assert not [(v.elemento, v.conferencia.titulo) for v in lm._disposicao(g) if not v.conferencia.ok]  # noqa: SLF001


def test_porca_atras_da_chapa_frontal_nao_bate_na_mesa_do_apoio():
    """Viga de 206 mm e apoio de 150, com parafuso de 15,9: a porca cai na altura da mesa do apoio e precisa de 0,8 · 15,9 + 0,866 · 15,9 = 26,5 mm."""
    p = _na_viga(tv.FRONTAL, 10.0, viga="W 200 × 52,0", apoio="W 150 × 24,0")
    lm.malhar(lt.montar(p))
    assert p.na_viga.fora >= 26.5
    p.na_viga.fora = 26.0
    with pytest.raises(lm.LigacaoInvalida, match="as porcas atrás da chapa frontal"):
        lt.montar(p)


def test_sem_mesa_cortada_a_compensacao_diz_o_motivo():
    """Viga de 207 mm, 60 mm abaixo do topo do apoio de 525: passa por baixo da mesa dele sem recorte."""
    p = lt.sugerir(lt.TOPO, _b("W 200 × 26,6"), _b("W 530 × 66,0", "Viga de apoio"), apoio=lt.VIGA, desnivel=60.0, na_viga=tv.NaViga(tv.COMPENSADA))
    p.casos = {"A": (0.0,) * 6}
    with pytest.raises(lm.LigacaoInvalida, match="nenhuma mesa da viga sai no recorte"):
        lt.montar(p)


def test_a_outra_viga_tira_a_nervura_de_tras_dos_dois_lados():
    p = _na_viga(tv.FRONTAL, 10.0)
    p.na_viga.atras = True
    q = _dos_dois_lados(p)
    assert p.na_viga.atras and not q.na_viga.atras and not q.outra.na_viga.atras
    q.outra.na_viga.atras = True
    with pytest.raises(lm.LigacaoInvalida, match="nervura de trás"):
        lt.montar(q)


@pytest.mark.parametrize("viga, pilar, opcoes", [(VIGA, "W 310 × 38,7", dict(girado=True)), (VIGA, "W 150 × 18,0", {}), ("W 530 × 82,0", "W 150 × 18,0", dict(girado=True)),
                                                 (VIGA, "W 610 × 101,0", dict(inclinacao=-30.0, inclinacao_outra=-30.0)), ("W 310 × 28,3", "W 250 × 38,5", dict(outra="W 610 × 174,0"))])
def test_chapas_em_cima_de_qualquer_pilar(viga, pilar, opcoes):
    """Pilar girado, menor que os parafusos ou largo com as vigas descendo, e vigas bem diferentes: a medida sugerida se monta e cumpre as distâncias e as pernas mínimas."""
    p = lt.sugerir(lt.SOBRE, _b(viga), _b(pilar, "Pilar"), apoio=lt.NO_TOPO, assento=ass.Assento(duas=True, chapas=True, **opcoes))
    p.casos = {"A": (0.0,) * 9}
    g = lt.montar(p)
    g.elemento = 0.06
    lm.malhar(g)
    assert not [(v.elemento, v.conferencia.titulo) for v in lm._disposicao(g) if not v.conferencia.ok]  # noqa: SLF001


def test_viga_que_desce_ate_o_pe_diz_o_motivo():
    """A 30°, em 250 mm a viga desce 144: não sobram 40 mm de nervura na ponta de um pé comprido com 170 de altura."""
    p = lt.sugerir(lt.SOBRE, _b(VIGA), _b("W 610 × 101,0", "Pilar"), apoio=lt.NO_TOPO, assento=ass.Assento(duas=True, chapas=True, inclinacao=-30.0, inclinacao_outra=-30.0))
    p.casos, p.assento.altura = {"A": (0.0,) * 9}, 170.0
    with pytest.raises(lm.LigacaoInvalida, match="desce até junto da ponta do pé"):
        lt.montar(p)


def test_o_3d_recusa_dizendo_o_que_falta():
    with pytest.raises(imp.NaoVaiAo3D, match="chapas de compensação"):
        imp.parametros(_na_viga(tv.COMPENSADA, 10.0))


@pytest.mark.parametrize("como", [tv.COMPENSADA, tv.FRONTAL])
@pytest.mark.parametrize("muda, texto", [
    (lambda p: replace(p, viga=replace(p.viga, sobe=0.1)), "perfil I na horizontal"),
    (lambda p: replace(p, reforco=lt.REFORCO), "chapas de reforço da alma"),
])
def test_viga_inclinada_e_reforco_da_alma_nao_vao_com_as_chapas(como, muda, texto):
    p = _na_viga(como)
    assert not lt.pode_reforcar(p)
    with pytest.raises(lt.LigacaoInvalida, match=texto):
        lt.montar(muda(p))


@pytest.mark.parametrize("perfil", [next(n for n, q in pf.catalogo().items() if q.forma == f and 140 < q.h < 310) for f in ("U", "TR")])
def test_viga_u_e_tubo_nao_vao_com_as_chapas(perfil):
    with pytest.raises(lt.LigacaoInvalida, match="perfil I na horizontal"):
        lt.montar(_na_viga(tv.COMPENSADA, viga=perfil, desnivel=80.0))
