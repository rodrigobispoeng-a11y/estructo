"""SE.1: coeficientes de reação do solo e molas da fundação discretizada. Oráculos: contas à mão e soluções fechadas."""
import math

import numpy as np
import pytest

from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import perfis, profundas, rasas
from estructo.fundacoes.interacao.perfis import Perfil

KGF = 9806.65


def furo(nome="SP-01", x=0.0, y=0.0, solo="Areia argilosa", n=12.0, fim=30, **k):
    return Perfil(nome, (CamadaSolo(0.0, float(fim), solo),), tuple((float(z), float(n)) for z in range(1, fim + 1)), x, y, **k)


# ------------------------------------------------------------------------------------------------ sondagens
def test_pesos_das_sondagens_pelo_inverso_da_distancia():
    """Furos a 1, 3 e 6 m: as duas mais próximas pesam 1 e 1/3 (3/4 e 1/4); as três, 1, 1/3 e 1/6 (6/9, 2/9 e 1/9)."""
    furos = [furo("A", 1.0), furo("B", -3.0), furo("C", 0.0, 6.0)]
    valor = {"A": 10.0, "B": 20.0, "C": 60.0}

    def media(criterio, nome=""):
        return perfis.media(furos, (0.0, 0.0), lambda p: valor[p.nome], criterio, nome)
    assert media(perfis.DUAS) == pytest.approx(12.5)
    assert media(perfis.TODAS) == pytest.approx((6 * 10 + 2 * 20 + 60) / 9)
    assert media(perfis.SIMPLES) == pytest.approx(30.0)
    assert media(perfis.PROXIMA) == 10.0
    assert media(perfis.ESCOLHIDA, "C") == 60.0
    assert perfis.pesos(furos, (1.0, 0.0)) == [(furos[0], 1.0)]          # em cima do furo
    with pytest.raises(ValueError, match="não existe"):
        media(perfis.ESCOLHIDA, "Z")
    with pytest.raises(ValueError, match="Sem sondagem"):
        perfis.pesos([], (0.0, 0.0))


# ------------------------------------------------------------------------------------------------ fundação rasa
def test_ensaio_de_placa_terzaghi_a_mao():
    """Areia B = 3 m: (3,30/6)² = 0,3025. Argila 2 × 4 m: 0,30/2 · (2 + 0,5)/3 = 0,125. Placa de 30 cm: o próprio K30."""
    assert rasas.crv_da_placa(1000.0, 3.0, 5.0, True) == pytest.approx(302.5)
    assert rasas.crv_da_placa(1000.0, 4.0, 2.0, False) == pytest.approx(125.0)
    assert rasas.crv_da_placa(1000.0, 0.3, 0.3, True) == pytest.approx(1000.0)
    assert rasas.crv_da_placa(1000.0, 0.3, 0.3, False) == pytest.approx(1000.0)


def test_k30_pelo_estado_do_solo():
    """Terzaghi (1955): areia média 4,2 e submersa 2,6 kgf/cm³; argila pelas faixas do critério (D-2791):
    até N 10, 2,4; rija (11 a 19), 4,8; dura, 9,6; N = 12 na areia argilosa."""
    r = rasas.calcular(furo(), 3.0, 3.0, 1.0, rasas.PLACA)
    assert r.kv == pytest.approx(4.2 * KGF * 0.3025)
    assert rasas.calcular(furo(nivel_agua=2.0), 3.0, 3.0, 1.0, rasas.PLACA).kv == pytest.approx(2.6 * KGF * 0.3025)
    argila = rasas.calcular(furo(solo="Argila"), 1.0, 1.0, 1.0, rasas.PLACA)
    assert argila.kv == pytest.approx(4.8 * KGF * 0.30) and "dobro" in argila.avisos[0]
    assert [rasas.k30_terzaghi(False, n) / KGF for n in (10, 11, 19, 20)] == pytest.approx([2.4, 4.8, 4.8, 9.6])
    mole = rasas.calcular(furo(solo="Argila", n=4), 1.0, 1.0, 1.0, rasas.PLACA)
    assert mole.kv == pytest.approx(2.4 * KGF * 0.30) and "extrapolado" in mole.avisos[0]


def test_valores_padronizados():
    """Argila úmida 4 a 5: 4,5 kgf/cm³. N = 10 → σadm = 2 kgf/cm² → 4,0 kgf/cm³ (tabela de Morrison)."""
    assert rasas.calcular(furo(), 2.0, 2.0, 1.0, rasas.TIPO_DE_SOLO, solo_tabela="Argila úmida").kv == pytest.approx(4.5 * KGF)
    assert rasas.calcular(furo(n=10), 2.0, 2.0, 1.0, rasas.TENSAO).kv == pytest.approx(4.0 * KGF)
    assert rasas.calcular(furo(), 2.0, 2.0, 1.0, rasas.TENSAO, tensao=0.5 * 98.0665).kv == pytest.approx(1.3 * KGF)


def test_recalque_estimado_no_semiespaco(monkeypatch):
    """Quadrado flexível no semiespaço: recalque médio 0,95·q·B·(1 − ν²)/E (Timoshenko e Goodier, *Theory of Elasticity*,
    3.ª ed., item 139). Areia, N = 10: E = 3·0,9·10 = 27 MPa, ν = 0,35. A malha de 8 × 8 pontos dá a média com 1 %."""
    monkeypatch.setattr(rasas, "FATOR_PROFUNDIDADE", 1000.0)
    solo = Perfil("S", (CamadaSolo(0.0, 5000.0, "Areia"),), ((5000.0, 10.0),))
    esperado = 27000.0 / (0.95 * 2.0 * (1.0 - 0.35 ** 2))
    assert rasas.calcular(solo, 2.0, 2.0, 0.0, rasas.RECALQUE).kv == pytest.approx(esperado, rel=0.01)
    # argila siltosa: Teixeira e Godoy E = 7·K·N; Schmertmann 3·K·N
    argila = Perfil("S", (CamadaSolo(0.0, 5000.0, "Argila siltosa"),), ((5000.0, 10.0),))
    tg = rasas.calcular(argila, 2.0, 2.0, 0.0, rasas.RECALQUE).kv
    assert rasas.calcular(argila, 2.0, 2.0, 0.0, rasas.RECALQUE, modulo=rasas.SCHMERTMANN).kv == pytest.approx(tg * 3.0 / 7.0)


def test_sondagem_curta_avisa_e_rocha_recusa():
    assert "termina" in rasas.calcular(furo(fim=5), 3.0, 3.0, 1.0, rasas.RECALQUE).avisos[0]
    rocha = Perfil("R", (CamadaSolo(0.0, 1.0, "Areia"), CamadaSolo(1.0, 9.0, pm.ROCHA_SA)), ((1.0, 20.0), (9.0, 50.0)))
    with pytest.raises(ValueError, match="rocha"):
        rasas.calcular(rocha, 2.0, 2.0, 1.0, rasas.RECALQUE)


def test_molas_dos_nos_somam_a_base():
    """Malha 2 × 3 m irregular: a soma é kv·B·L. Canto 0,25 × 0,50 m, borda 0,50 × 0,50 e interno 0,50 × 1,00."""
    xs, ys = [0.0, 0.5, 1.0, 2.0], [0.0, 1.0, 2.0, 3.0]
    k = rasas.molas_dos_nos(xs, ys, 1000.0)
    assert k.sum() == pytest.approx(6000.0)
    assert k[0, 0] == pytest.approx(125.0) and k[1, 0] == pytest.approx(250.0) and k[1, 1] == pytest.approx(500.0)
    with pytest.raises(ValueError):
        rasas.areas_dos_nos([0.0, 0.0], ys)


def test_por_ponto_borda_mais_rigida():
    kv = rasas.por_ponto(furo(), 2.0, 2.0, 1.0, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)])
    assert kv[0] < kv[1] < kv[2]
    with pytest.raises(ValueError, match="fora da base"):
        rasas.por_ponto(furo(), 2.0, 2.0, 1.0, [(3.0, 0.0)])


@pytest.mark.parametrize("dado", [{"tensao": 0.0}, {"k30": -1.0}])
def test_dado_nao_positivo_recusa(dado):
    with pytest.raises(ValueError, match="maiores que zero"):
        rasas.calcular(furo(), 2.0, 2.0, 1.0, rasas.TENSAO, **dado)
    with pytest.raises(ValueError, match="acima da boca"):
        rasas.calcular(furo(), 2.0, 2.0, -0.5)


# ------------------------------------------------------------------------------------------------ estacas
def grupo(pos, n, mx=0.0, my=0.0, **k):
    """Com os critérios do FundaCalc; os da interação estão em `test_interacao_padrao_se9`."""
    return profundas.estacas_do_grupo(furo(n=15, fim=25), pm.HELICE, 0.40, 1.0, 10.4, pos, n, mx, my, par=pm.Parametros(), **k)


def recalque_da_barra(f, carga):
    """A barra axial com as molas dos nós, montada e resolvida aqui: (deslocamentos, forças no solo)."""
    zs = [no.z for no in f.nos]
    k = np.diag([no.kz for no in f.nos])
    for i, (a, b) in enumerate(zip(zs, zs[1:])):
        k[i:i + 2, i:i + 2] += f.ea / (b - a) * np.array([[1, -1], [-1, 1]])
    u = np.linalg.solve(k, np.eye(len(zs))[0] * carga)
    return u, u * np.diag(np.diag([no.kz for no in f.nos]))


def test_estaca_discretizada_devolve_o_recalque_de_aoki_e_lopes():
    [e] = grupo([(0.0, 0.0)], 500.0)
    u, solo = recalque_da_barra(e.fuste, 500.0)
    assert e.carga == pytest.approx(500.0)
    assert u[0] == pytest.approx(e.recalque, rel=1e-9)
    assert solo.sum() == pytest.approx(500.0)
    assert profundas.rigidez_axial(e.fuste) == pytest.approx(500.0 / e.recalque, rel=1e-9)
    assert [no.z for no in e.fuste.nos] == pytest.approx([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10.4])


def test_forca_do_no_no_solo_a_mao():
    """Hélice Ø 40, 10,4 m em areia argilosa uniforme, N = 15. A repartição é a do método de menor carga admissível. Aoki e Velloso
    (K = 600 kPa, α = 3 %, F1 = 2, F2 = 4): atrito 67,5 kPa e ponta 4500 kPa, 1447,6 kN. Décourt e Quaresma (hélice em areia, α = 0,3
    e β = 1; C = 400 kPa): atrito 10·(15/3 + 1) = 60 kPa e ponta 0,3·400·15 = 1800 kPa; 75,398 kN/m e 226,195 kN, total 1010,34 kN,
    que governa. O nó interno passa 75,398/1010,34 = 7,4627 % da carga; o da ponta, 22,3881 % mais 0,7 m de atrito (5,2239 %)."""
    [e] = grupo([(0.0, 0.0)], 500.0)
    _u, solo = recalque_da_barra(e.fuste, 500.0)
    assert solo[3] == pytest.approx(500.0 * 0.074627, rel=1e-4)
    assert solo[-1] == pytest.approx(500.0 * (0.223881 + 0.052239), rel=1e-4)


def test_estaca_que_para_na_rocha():
    """Rocha sã a 8 m, hélice da cota 1 m com 11 m pedidos: a barra tem 7 m, com o aviso, e é a mesma dos 7 m pedidos."""
    perfil = Perfil("R", (CamadaSolo(0.0, 8.0, "Areia argilosa"), CamadaSolo(8.0, 25.0, pm.ROCHA_SA)),
                    tuple((float(z), 15.0) for z in range(1, 26)))
    [longa] = profundas.estacas_do_grupo(perfil, pm.HELICE, 0.40, 1.0, 11.0, [(0.0, 0.0)], 500.0)
    [certa] = profundas.estacas_do_grupo(perfil, pm.HELICE, 0.40, 1.0, 7.0, [(0.0, 0.0)], 500.0)
    assert longa.fuste.nos[-1].z == pytest.approx(7.0) and "rocha" in longa.avisos[0]
    assert longa.fuste == certa.fuste and not certa.avisos


def test_grupo_igual_ao_ciclo_de_iwamoto():
    """O ciclo do método, feito aqui passo a passo: reações do bloco rígido com as rigidezes (Schiel) → recalques de todas as
    estacas → rigidezes novas, até parar de mudar. 3 em linha com momento: a de dentro leva menos que as de fora."""
    pos = [(-1.0, 0.0), (0.0, 0.0), (1.0, 0.0)]
    flex = np.array([[grupo_flex(p, q) for q in pos] for p in pos])
    a = np.array([[1.0, x] for x, _y in pos])
    k = np.ones(3) * 1e5
    for _ in range(200):
        plano = np.linalg.solve(a.T @ (k[:, None] * a), [1500.0, 100.0])
        p = k * (a @ plano)
        k = 0.5 * k + 0.5 * p / (flex @ p)
    es = grupo(pos, 1500.0, my=100.0)
    assert [e.carga for e in es] == pytest.approx(list(p), rel=1e-6)
    assert [e.recalque for e in es] == pytest.approx(list(flex @ p), rel=1e-6)
    sem_momento = [e.carga for e in grupo(pos, 1500.0)]
    assert sem_momento[1] < sem_momento[0] == pytest.approx(sem_momento[2])


def grupo_flex(p, q):
    """Flexibilidade do par pela função já conferida do FundaCalc (`recalques_do_bloco`), com as três estacas do bloco."""
    from estructo.fundacoes.estacas import calculadora as ce
    from estructo.fundacoes.estacas.fundacalc import calculo as calc
    from estructo.fundacoes.estacas.fundacalc import recalque as rec
    f, par = furo(n=15, fim=25), pm.Parametros()
    res = ce.calcular(ce.DadosEstacaIsolada(tipo=pm.HELICE, diametro=0.40, topo=1.0, ponta=11.4, camadas=list(f.camadas),
                                            spt=list(f.spt)), par)
    fl = rec.flexibilidade_do_grupo(res, [calc.Camada(0.0, 25.0, "Areia argilosa")], par,
                                    [(-1.0, 0.0), (0.0, 0.0), (1.0, 0.0)])
    ind = {-1.0: 0, 0.0: 1, 1.0: 2}
    return fl[ind[p[0]]][ind[q[0]]]


def test_equilibrio_com_momentos_e_vizinhas():
    pos = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
    es = grupo(pos, 2000.0, 80.0, 150.0)
    p = np.array([e.carga for e in es])
    assert p.sum() == pytest.approx(2000.0)
    assert sum(q * y for q, (_x, y) in zip(p, pos)) == pytest.approx(80.0)
    assert sum(q * x for q, (x, _y) in zip(p, pos)) == pytest.approx(150.0)
    perto = grupo(pos, 2000.0, vizinhas=[(2.4, 0.0, 800.0)])
    so = grupo(pos, 2000.0)
    assert sum(e.carga for e in perto) == pytest.approx(2000.0)
    assert np.mean([e.recalque for e in perto]) > np.mean([e.recalque for e in so])
    # vizinha no eixo de simetria: N e os dois momentos nulos já dão as quatro cargas iguais (P1 = P2, P0 = P3 e ΣP·x = 0)
    assert [e.carga for e in perto] == pytest.approx([500.0] * 4)
    # na diagonal sobra o modo que a estática não fixa: a vizinha alivia a estaca do lado dela e a oposta, e as outras duas recebem
    canto = [e.carga for e in grupo(pos, 2000.0, vizinhas=[(1.8, 1.8, 800.0)])]
    assert canto[0] == pytest.approx(canto[2]) and canto[1] == pytest.approx(canto[3])
    assert canto[2] < 499.0 and canto[1] == pytest.approx(1000.0 - canto[2])


def test_estaca_tracionada_e_momento_sem_braco():
    es = grupo([(-0.6, 0.0), (0.6, 0.0)], 100.0, my=300.0)
    assert [e.carga for e in es] == pytest.approx([50.0 - 250.0, 50.0 + 250.0])
    assert all(no.kz > 0 for no in es[0].fuste.nos)
    with pytest.raises(ValueError, match="não absorvem"):
        grupo([(-0.6, 0.0), (0.6, 0.0)], 100.0, mx=50.0)
    with pytest.raises(ValueError, match="compressão"):
        grupo([(0.0, 0.0)], 0.0)


MALHA = [(1.2 * i, 1.2 * j) for i in (-1, 0, 1) for j in (-1, 0, 1)]


def conferir_unilateral(flex, pos, cargas, w, externo):
    """A solução cumpre w_i = f_ii·P_i + Σ f_ij·max(P_j; 0) + externo_i com as cabeças num plano."""
    fora = flex - np.diag(np.diag(flex))
    assert np.diag(flex) * cargas + fora @ np.maximum(cargas, 0.0) + externo == pytest.approx(w, rel=1e-6, abs=1e-12)
    a = np.array([[1.0, y, x] for x, y in pos])
    assert a @ np.linalg.lstsq(a, w, rcond=None)[0] == pytest.approx(w, rel=1e-6, abs=1e-12)


def test_tracao_por_vizinhas_nao_derruba_o_recalque():
    """9 estacas com 900 kN e três vizinhas que crescem de 2800 para 3000 kN: uma estaca passa a tracionada e o recalque
    continua a crescer aos poucos."""
    def medio(carga):
        es = grupo(MALHA, 900.0, vizinhas=[(2.4, y, carga) for y in (-1.2, 0.0, 1.2)])
        assert sum(e.carga for e in es) == pytest.approx(900.0)
        return np.mean([e.recalque for e in es]), min(e.carga for e in es)
    (a, _pa), (b, pb), (c, pc) = medio(2800.0), medio(3000.0), medio(3600.0)
    assert a < b < c < 1.4 * a and pc < pb


def test_momento_crescente_sem_salto():
    """Excentricidade de 0,6 a 1,2 m: a fila aliviada vai da compressão à tração sem salto e a solução cumpre a lei unilateral."""
    menores = [min(e.carga for e in grupo(MALHA, 1000.0, my=1000.0 * e0)) for e0 in np.arange(0.6, 1.25, 0.1)]
    assert menores[0] > 0.0 > menores[-1]
    assert (np.diff(menores) < 0.0).all() and np.abs(np.diff(menores)).max() < 40.0


def test_bloco_rigido_em_casos_sorteados():
    sorte = np.random.default_rng(1)
    pos = np.array(MALHA)
    d = np.linalg.norm(pos[:, None] - pos[None], axis=2)
    flex = 1e-5 * np.where(d == 0.0, 1.0, 0.2 / np.maximum(d, 1e-9))
    for _ in range(300):
        n, mx, my = sorte.uniform(50, 2000), *sorte.uniform(-3000, 3000, 2)
        externo = sorte.uniform(0.0, 0.02, 9)
        cargas, w = profundas.cargas_no_bloco_rigido(flex, MALHA, n, mx, my, externo)
        assert cargas.sum() == pytest.approx(n, abs=1e-6)
        assert cargas @ pos[:, 0] == pytest.approx(my, abs=1e-6) and cargas @ pos[:, 1] == pytest.approx(mx, abs=1e-6)
        conferir_unilateral(flex, MALHA, cargas, w, externo)


def test_dados_impossiveis_das_estacas():
    with pytest.raises(ValueError, match="sobrepostas"):
        grupo([(0.0, 0.0), (0.1, 0.0)], 500.0)
    with pytest.raises(ValueError, match="sobrepostas"):
        grupo([(0.0, 0.0)], 500.0, vizinhas=[(0.0, 0.0, 100.0)])
    with pytest.raises(ValueError, match="acima da boca"):
        profundas.estacas_do_grupo(furo(), pm.HELICE, 0.40, -3.0, 10.0, [(0.0, 0.0)], 500.0)
    curta = profundas.estacas_do_grupo(furo(n=15, fim=12), pm.HELICE, 0.40, 1.0, 10.4, [(0.0, 0.0)], 500.0)
    assert "sondagem termina" in curta[0].avisos[0]


def test_mola_horizontal_do_no_a_mao():
    """Areia argilosa N = 15: m = 400 + (15 − 10)/20·200 = 450 tf/m⁴. Nó a 3 m, influência de 1 m, Ø 40:
    450 · 3 · 0,40 · 1 = 540 tf/m."""
    [e] = grupo([(0.0, 0.0)], 500.0)
    assert e.fuste.nos[3].z == 3.0
    assert e.fuste.nos[3].kh == pytest.approx(540.0 * 9.80665)


def test_minimo_e_maximo():
    [e] = grupo([(0.0, 0.0)], 500.0)
    a, b = e.fuste.minimo_e_maximo(profundas.Fatores(0.5, 1.5, 0.7, 1.3))
    no, na, nb = e.fuste.nos[4], a.nos[4], b.nos[4]
    assert (na.kz, na.kh, nb.kz, nb.kh) == pytest.approx((0.5 * no.kz, 0.7 * no.kh, 1.5 * no.kz, 1.3 * no.kh))


# ------------------------------------------------------------------------------------------------ tubulão
def test_tubulao_so_a_base_e_o_fuste_na_horizontal():
    """CRV digitado pela tabela (argila seca endurecida, 10 kgf/cm³), base Ø 2,0 m: Kz = 98066,5·π = 308 085 kN/m e
    Kr = 98066,5·π·2⁴/64 = 77 021 kN·m/rad. Fuste sem atrito."""
    t = profundas.tubulao(furo(solo="Argila"), 0.8, 2.0, 1.0, 8.0, metodo=rasas.TIPO_DE_SOLO,
                          solo_tabela="Argila seca endurecida")
    assert t.nos[-1].kz == pytest.approx(308085.0, rel=1e-5)
    assert t.nos[-1].kr == pytest.approx(77021.2, rel=1e-5)
    assert all(no.kz == 0.0 and no.kr == 0.0 for no in t.nos[:-1])
    assert all(no.kh > 0.0 for no in t.nos[1:])
    assert t.ea == pytest.approx(25e6 * math.pi * 0.16)
    with pytest.raises(ValueError, match="menor que o fuste"):
        profundas.tubulao(furo(), 1.0, 0.8, 1.0, 8.0)
