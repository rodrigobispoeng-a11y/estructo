"""K.9d3c (D-2728): a armadura de cima dos lances cortada onde o momento deixa de pedir. Oráculos: o ponto de corte de um diagrama
reto achado à mão, com o bloco retangular da NBR 6118 (17.2.2); a necessária de cada fila da casca refeita à mão, com a mesma conta
do teste do K.9d3a; e o comprimento da barra curta, aℓ = 1,5·d (19.4.1) mais ℓb (9.4.2.4) depois do corte."""
from __future__ import annotations

import dataclasses
import itertools
import math

import numpy as np
import pytest

from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

P = dict(largura=1.2, piso=0.28, espelho=0.17)
EM_L = an.EscadaEspecial("Em L", espessura=0.15, degraus=9, degraus_2=9, **P)
U = math.hypot(1, 17 / 28)
FYD, FCD = 50 / 1.15, 0.85 * 25000 / 1.4     # kN/cm², kN/m²


@pytest.fixture(scope="module")
def malha():
    return an.gerar_malha(EM_L, 0.075)


@pytest.fixture(scope="module")
def em_l():
    r = di.dimensionar(EM_L)
    return r, ea.armar(r)


def _barras_de_cima(**k):
    return di.Malha("Lance 1", 1, "superior", 10.0, 0.10, 0.0, (0.0, 0.0), 2.25, **k)


BAIXO = di.Malha("Lance 1", 1, "inferior", 10.0, 0.10, 0.0, (0.0, 0.0), 2.25)
D = 0.15 - 0.025 - 0.0063 - 0.005            # m
AREA = math.pi / 4 / 0.20                    # cm²/m, uma barra sim, outra não: ø10 c/20
MR = AREA * FYD * (D - AREA * FYD / FCD / 2)    # kN·m/m, à mão


def _corte(m, momento, secoes=None, cortante=None, servico=None, cima=None):
    """O corte com um momento negativo por metro `momento(ξ)` no 1º lance e, se dados, a cortante e o momento de serviço."""
    filas = m.faixas[0]
    el, ser = np.zeros((2, 1, len(m.cascas), 8))
    for i, fila in enumerate(filas):
        x = (i + 0.5) / len(filas)
        el[0, fila, 3], el[0, fila, 6] = -momento(x), cortante(x) if cortante else 0.0
        ser[0, fila, 3] = -servico(x) if servico else 0.0
    vazias = [np.zeros((1, 3))] * (len(filas) + 1)
    return di.corte_de_cima(EM_L, di.Parametros(), m, "Lance 1", BAIXO, cima or _barras_de_cima(passo=2), 6.3, el, ser, secoes or vazias)


def test_corte_de_um_diagrama_reto_a_mao(malha):
    """m = 25·(1 − 2ξ) do pé até o meio e nada depois: a malha pela metade basta a partir de ξ = (1 − MR/25)/2, e na outra
    ponta nem precisa de barras a mais. O corte cai no fim da fila que contém o ponto."""
    x0, x1 = _corte(malha, lambda x: max(0.0, 25 * (1 - 2 * x)))
    a_mao, fila = (1 - MR / 25) / 2, 1 / len(malha.faixas[0])
    assert a_mao - fila / 2 <= x0 <= a_mao + fila
    assert x1 == 1.0


def test_corte_nas_duas_pontas(malha):
    x0, x1 = _corte(malha, lambda x: 25 * abs(1 - 2 * x))
    assert x0 == pytest.approx(1 - x1) and 0 < x0 < 0.5


def test_sem_corte_quando_o_meio_pede(malha):
    assert _corte(malha, lambda x: 1.1 * MR) is None


def test_secao_inteira_tambem_segura_o_corte(malha):
    """Momento de 420 kN·m no plano do lance até a seção 8. Com as que correm são 13 ø10 embaixo e 7 em cima; em relação à borda
    comprimida, MRd,lat ≤ Σ As·fyd·x = 20 · 0,785 · 43,48 · 0,60 = 410 kN·m (todas escoando, sem descontar o concreto)."""
    n = len(malha.faixas[0])
    secoes = [np.array([[0.0, 0.0, 420.0 if i <= 8 else 0.0]]) for i in range(n + 1)]
    x0, x1 = _corte(malha, lambda x: 0.0, secoes)
    assert x0 == pytest.approx(9 / n) and x1 == 1.0


def test_cortante_segura_o_corte(malha):
    """VRd1 = 0,25·fctd·(1,6 − d)·(1,2 + 40·ρ1)·d (19.4.1) à mão: com ø10 c/10, 66 kN/m; com c/20, 60. Com 63 kN/m até ξ = 0,4
    as barras têm de ir até lá."""
    vrd = lambda a: 0.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 * 1000 * (1.6 - D) * (1.2 + 40 * a / 1e4 / D) * D
    v = (vrd(AREA) + vrd(2 * AREA)) / 2
    assert vrd(AREA) < 0.98 * v < v < 0.98 * vrd(2 * AREA)
    x0, x1 = _corte(malha, lambda x: 0.0, cortante=lambda x: v if x < 0.4 else 0.0)
    assert x0 == pytest.approx(0.4, abs=1.01 / len(malha.faixas[0])) and x1 == 1.0


def test_fissuras_seguram_o_corte(malha):
    """Com ø10 c/20, um momento de serviço igual ao MRd leva a barra a fyd = 435 MPa: wk = ø/(12,5·η1)·σs/Es·3·σs/fctm =
    10/28,1 · 435/210000 · 3 · 435/2,56 = 0,38 mm > 0,3 (17.3.3.2)."""
    assert 10 / (12.5 * 2.25) * 435 / 210000 * 3 * 435 / (0.3 * 25 ** (2 / 3)) > 0.3
    x0, x1 = _corte(malha, lambda x: 0.0, servico=lambda x: MR if x < 0.4 else 0.0)
    assert x0 == pytest.approx(0.4, abs=1.01 / len(malha.faixas[0])) and x1 == 1.0


def test_ligacoes_com_ate_20_cm(malha):
    """Barras que correm a cada 25 cm: nas duas pontas do lance ficam as curtas, mesmo sem momento (20.1)."""
    cima = dataclasses.replace(_barras_de_cima(passo=2), espacamento=0.125)
    x0, x1 = _corte(malha, lambda x: 0.0, cima=cima)
    assert (x0, 1 - x1) == pytest.approx((1 / len(malha.faixas[0]),) * 2)


def test_flecha_usa_a_armadura_entre_os_cortes(em_l, malha):
    """Um momento de serviço acima do de fissuração só no meio do lance: o fator de rigidez é o da seção com a malha que corre."""
    r, _arm = em_l
    filas = malha.faixas[0]
    el = np.zeros((len(malha.cascas), 8))
    el[filas[len(filas) // 2], 3] = -20.0
    caso = an.ResultadoCaso(np.zeros((len(malha.nos), 6)), el, {}, 0.0, [])
    x = dataclasses.replace(r.malha("Lance 1", 1, "superior"), corte=(0.2, 0.8), passo=2)
    cortada = dataclasses.replace(r, malhas=[x if q.trecho == "Lance 1" and q.direcao == 1 and q.face == "superior" else q for q in r.malhas])
    f = di._flecha_da_laje(EM_L, r.parametros, malha, {"G": caso}, [], cortada)
    d = 0.15 - 0.025 - 0.010 - x.bitola / 2000
    assert f.fator_rigidez == pytest.approx(di.fator_de_rigidez(20.0, 0.0, 1.0, 0.15, d, x.area / 2, 25.0))
    assert f.fator_rigidez > 1.05 * di.fator_de_rigidez(20.0, 0.0, 1.0, 0.15, d, x.area, 25.0)


def test_rotulo_da_barra_curta_da_helicoidal_nao_cobre_a_perna():
    from estructo.aplicacoes import escada_especial_desenho as des
    from estructo.desenho.colisao_textos import colisoes
    assert not colisoes(des.documento(_helicoidal_cortada()))


def _as_bloco(m, b, d):
    k = m / (b * d * d * FCD)
    return m / (d * (1 + math.sqrt(1 - 2 * k)) / 2 * FYD)


def test_meio_dos_lances_a_mao(em_l):
    """Fila a fila, entre os cortes: a necessária do pior (m*, n*) das combinações cabe na malha que corre."""
    r, _arm = em_l
    m = an.gerar_malha(EM_L, 0.075)
    partes = list(an.partes_da_acidental(EM_L, m))
    casos = an.analisar(EM_L, m, casos=("G", *partes))[1]
    combs = [an.combinar(casos, {"G": g} | dict(zip(partes, q))).elementos
             for g in (1.4, 1.0) for q in itertools.product((0.0, 1.4), repeat=len(partes))]
    cortados = 0
    for k, lance in ((0, "Lance 1"), (2, "Lance 2")):
        x = r.malha(lance, 1, "superior")
        if x.corte is None:
            continue
        cortados += 1
        d = 0.15 - 0.025 - (r.malha(lance, 2, "superior").bitola + x.bitola / 2) / 1000
        assert m.nomes[k] == lance
        filas = m.faixas[k]
        for i, fila in enumerate(filas):
            if not x.corte[0] <= (i + 0.5) / len(filas) <= x.corte[1]:
                continue
            for el, j in itertools.product(combs, range(len(fila) - 3)):                      # 4 × 7,5 cm = faixa de 30 cm
                ks = fila[j:j + 4]
                ns = max(0.0, float(np.mean(el[ks, 0] + np.abs(el[ks, 2]))))
                me = float(np.mean(-el[ks, 3] + np.abs(el[ks, 5]))) - ns * (d - 0.075)
                nec = _as_bloco(me, 1.0, d) + ns / FYD if me > 0 else ns / FYD / 2
                assert nec <= x.area / x.passo + 1e-6, (lance, i)
    assert cortados


def test_minima_e_espacamento_do_que_corre(em_l):
    r, _arm = em_l
    for lance in ("Lance 1", "Lance 2"):
        x = r.malha(lance, 1, "superior")
        assert x.area / x.passo >= 0.0015 * 100 * 15 - 1e-9          # Tabela 17.3, C25
        assert x.espacamento * x.passo <= 0.30 + 1e-9                # 2·h
        assert r.malha(lance, 1, "inferior").corte is None


def test_barra_curta_a_mao(em_l):
    """No trecho inclinado: ξ0·L/cos α até o corte, mais 1,5·d e ℓb (C25, boa aderência)."""
    r, arm = em_l
    lance = next(t for t in ("Lance 1", "Lance 2") if r.malha(t, 1, "superior").corte)
    x = r.malha(lance, 1, "superior")
    d = 0.15 - 0.025 - (r.malha(lance, 2, "superior").bitola + x.bitola / 2) / 1000
    lb = math.ceil(x.bitola / 40 * (500 / 1.15) / (2.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4)) / 100
    L, vistos = 9 * 0.28, 0
    for sufixo, vao in (("pé", x.corte[0]), ("topo", 1 - x.corte[1])):
        curta = [b for b in arm.da_vista(lance) if b.familia == f"superior {sufixo}"]
        assert len(curta) == (vao > 0)
        for b in curta:
            vistos += 1
            ponta = b.pontos[-1] if sufixo == "pé" else b.pontos[0]
            s = ponta[0] if sufixo == "pé" else L - ponta[0]
            assert s * U == pytest.approx(vao * L * U + 1.5 * d + lb, abs=1e-4)
    assert vistos


def test_barras_cortadas_mais_corridas_dao_a_malha(em_l):
    r, arm = em_l
    for lance in ("Lance 1", "Lance 2"):
        x = r.malha(lance, 1, "superior")
        if x.corte is None:
            continue
        corre = next(b for b in arm.da_vista(lance) if b.familia == "superior")
        assert corre.espacamento == pytest.approx(x.passo * x.espacamento)
        assert max(q - p for p, q in itertools.pairwise(corre.posicoes)) <= corre.espacamento + 1e-9
        inteira = di.posicoes_das_barras(1.2, x.espacamento, 0.025 + (r.malha(lance, 2, "superior").bitola + x.bitola / 2) / 1000)
        assert (corre.posicoes[0], corre.posicoes[-1]) == (inteira[0], inteira[-1])              # os cantos dos estribos
        for sufixo, vao in (("pé", x.corte[0]), ("topo", 1 - x.corte[1])):
            curta = [b for b in arm.da_vista(lance) if b.familia == f"superior {sufixo}"]
            if vao > 0:
                assert sorted((*corre.posicoes, *curta[0].posicoes)) == pytest.approx(inteira)


def _aco_de_cima(arm, lance):
    return sum(b.quantidade * b.comprimento_cm * b.bitola ** 2 for b in arm.da_vista(lance) if b.face == "superior")


def test_o_corte_economiza(em_l):
    """As barras curtas gastam pelo menos 10 % a menos em cima do que as mesmas barras corridas (o critério do programa, contra a
    malha escolhida sem corte, é mais exigente: ela é a de menor aço corrida)."""
    r, arm = em_l
    corridas = dataclasses.replace(r, malhas=[dataclasses.replace(x, passo=1, corte=None) for x in r.malhas])
    for lance in ("Lance 1", "Lance 2"):
        if r.malha(lance, 1, "superior").corte:
            assert _aco_de_cima(arm, lance) <= 0.9 * _aco_de_cima(ea.armar(corridas), lance)


def _helicoidal_cortada():
    e = an.EscadaEspecial("Helicoidal", espessura=0.18, degraus=18, raio=2.0, **P)
    x = di.Malha("Lance", 1, "superior", 10.0, 0.10, 0.0, (0.0, 0.0), 2.7, passo=2, corte=(0.2, 0.9))
    malhas = [dataclasses.replace(x, face="inferior", passo=1, corte=None), x,
              *(di.Malha("Lance", 2, f, 6.3, 0.20, 0.0, (0.0, 0.0), 0.0) for f in ("inferior", "superior"))]
    return ea.armar(di.Resultado(e, di.Parametros(), malhas, faixa=0.36))


def test_corte_da_helicoidal_segue_o_raio():
    """Barras curtas da helicoidal: a parte até o corte cresce com o raio, aℓ + ℓb não."""
    b = next(b for b in _helicoidal_cortada().barras if b.familia == "superior pé")
    helice = lambda y: 100 * math.hypot((2.0 + y) * 18 * 0.28 / 2.0, 18 * 0.17)
    assert b.faixa_cm[1] - b.faixa_cm[0] == pytest.approx(0.2 * (helice(max(b.posicoes)) - helice(min(b.posicoes))), abs=1.0)


def test_janela_mostra_a_malha_entre_os_cortes(qtbot, em_l):
    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    r, arm = em_l
    j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    assert j._preencher_verificacoes(r, arm, "")
    v = j.tabelas["Verificações"]
    linhas = {v.item(i, 0).text(): v.item(i, 2).text() for i in range(v.rowCount())}
    a, b = r.malha("Lance 1", 1, "superior").corte
    assert "c/ 20,0" in linhas[f"Lance 1, na subida, superior: de {100 * a:.0f} a {100 * b:.0f} % do lance"]
