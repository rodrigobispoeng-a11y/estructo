"""MET.29m: a chapa de nó soldada na parede de um banzo ou pilar em tubo (D-3522). Oráculos: charneiras plásticas e contas à mão com as Tabelas 7.3 e 7.13 da
EN 1993-1-8, equilíbrio das forças do nó e a carga de colapso da malha elastoplástica, que não usa essas fórmulas."""
from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.optimize import minimize_scalar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import parede_do_tubo as pt
from estructo.aco import secoes as se

A36 = lm.Aco("ASTM A36", 250.0, 400.0)
QUADRADO, RETANGULO = se.secao_tubo_retangular(0.100, 0.100, 0.005), se.secao_tubo_retangular(0.150, 0.100, 0.005)
REDONDO = se.secao_tubo_circular(0.1143, 0.005)
BARRA = se.secao_tubo_circular(0.0603, 0.003)


def _no(tubo, angulos, forcas, **campos) -> lt.Parametros:
    p = lt.Parametros(tipo=lt.TRELICA, pilar=lt.Barra("Pilar", tubo, A36), aco_chapa=A36, t_chapa=8.0, altura_chapa=200.0, solda_alma=5.0 / 2 ** 0.5, folga=15.0,
                      cobre=90.0, no_x=500 * tubo.h, casos={"A": tuple(forcas)},
                      diagonais=[lt.Diagonal(lt.Barra(f"D{k + 1}", BARRA, A36), a, pecas=1) for k, a in enumerate(angulos)])
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


def _parede(**campos) -> pt.Parede:
    return pt.Parede(**{**dict(redondo=False, largura=100.0, altura=100.0, t=5.0, fy=250.0, fu=400.0, chapa=8.0, comprimento=200.0), **campos})


# --- as resistências ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("b, t0, t1, h1", ((100, 5, 8, 200), (150, 6.3, 12.5, 180), (60, 3, 6.3, 100)))
def test_retangular_e_o_mecanismo_de_charneiras(b, t0, t1, h1):
    """A face engastada nas laterais, com a chapa subindo δ. Cada região gira em torno da borda dela e o trabalho é m·(comprimento projetado das charneiras)·giro: as duas
    laterais, de giro δ/c com c = (b − t1)/2, têm h1 + 2x em cada charneira; as duas pontas, de giro δ/x, têm b. Por δ: 4·(h1 + 2x)/c + 4·b/x, com m = fy·t0²/4 e x o que dá o menor."""
    c, m = (b - t1) / 2, 250 * t0 ** 2 / 4
    colapso = minimize_scalar(lambda x: m * (4 * (h1 + 2 * x) / c + 4 * b / x), bounds=(1, 10 * b), method="bounded").fun
    # a EN deixa de fora o 1/(1 − t1/b), que passa de 1: fica a favor da segurança
    rd = pt.forca_resistente(_parede(largura=b, altura=b, t=t0, chapa=t1, comprimento=h1))
    assert rd == pytest.approx(colapso * (1 - t1 / b) / 1.1 / 1000, rel=1e-4)


def test_redondo_a_mao():
    """114,3 × 5 com 200 mm de chapa, sem compressão: 5·250·25·(1 + 0,25·200/114,3)/1,1 = 40,84 kN."""
    p = _parede(redondo=True, largura=114.3, altura=114.3)
    assert pt.forca_resistente(p) == pytest.approx(40.84, abs=0.01)
    assert pt.forca_resistente(_parede(redondo=True, largura=114.3, altura=114.3, comprimento=600.0)) == pytest.approx(5 * 250 * 25 * 2 / 1.1 / 1000)     # até 4 diâmetros


@pytest.mark.parametrize("redondo, uso, k", ((True, 0.0, 1.0), (True, 0.5, 0.775), (True, 1.0, 0.4), (False, 0.2, 1.0), (False, 0.5, 0.65), (False, 1.0, 0.01), (True, -0.5, 1.0)))
def test_compressao_no_banzo(redondo, uso, k):
    """kp = 1 − 0,3·n·(1 + n) e km = 1,3·(1 − n), no máximo 1; a tração no tubo não tira nem dá resistência."""
    assert pt.fator_da_compressao(redondo, uso) == pytest.approx(k)
    assert pt.forca_resistente(_parede(redondo=redondo, uso=uso)) == pytest.approx(k * pt.forca_resistente(_parede(redondo=redondo)))


def test_forca_e_momento_juntos():
    """N = 20 kN, V = 30 kN e M = 1 kN·m em 200 mm: força equivalente 20 + 2·1000/200 = 30 kN contra 250·25·(4 + 4·√0,92)/1,1 = 44,53 kN; na ponta, 20/200 + 6·1000/200² = 0,25 e
    30/200 = 0,15 kN/mm, resultante 0,2915, contra 2·5·0,6·250/1,1 = 1,364 kN/mm."""
    flexao, puncao = pt.verificar(_parede(), -20.0, 30.0, -1.0)
    assert (flexao.sd, flexao.rd) == (pytest.approx(30.0), pytest.approx(44.53, abs=0.01))
    assert (puncao.sd, puncao.rd) == (pytest.approx(0.2915, abs=1e-4), pytest.approx(1.3636, abs=1e-4))


def test_aco_acima_de_355():
    """A EN tira 10 % acima de 355 MPa."""
    assert pt.forca_resistente(_parede(fy=420.0)) == pytest.approx(0.9 * 420 / 250 * pt.forca_resistente(_parede()))
    assert pt.verificar(_parede(fy=420.0, fu=600.0), 1.0, 0.0, 0.0)[1].rd == pytest.approx(0.9 * 420 / 250 * pt.verificar(_parede(), 1.0, 0.0, 0.0)[1].rd)


@pytest.mark.parametrize("campos, falha", (({}, set()), ({"t": 2.8}, {pt.ESBELTEZ}), ({"altura": 210.0, "t": 6.1}, {pt.PROPORCAO}), ({"chapa": 22.4}, {pt.CHAPA_GROSSA}),
                                           ({"redondo": True, "t": 2.1}, set()), ({"redondo": True, "t": 1.9}, {pt.ESBELTEZ}), ({"redondo": True, "t": 10.1}, {pt.MAIS_GROSSO})))
def test_limites_das_formulas(campos, falha):
    assert {c.titulo for c in pt.disposicoes(_parede(**campos)) if not c.ok} == falha


def test_o_tubo_comprimido_tem_de_ser_de_classe_2():
    """fy = 350: 70·235/350 = 47,0 no redondo e 38·√(235/350) + 3 = 34,1 no retangular. Com 100 mm, 2,05 mm dá 48,8 e 2,9 mm dá 34,5: só passam sem compressão."""
    for campos in ({"redondo": True, "t": 2.05}, {"t": 2.9}):
        assert [all(c.ok for c in pt.disposicoes(_parede(fy=350.0, uso=uso, **campos))) for uso in (0.0, 0.1)] == [True, False]


# --- o que o nó leva à parede ------------------------------------------------------------------------------------------------
def test_no_equilibrado_so_deixa_momento():
    """60 kN de tração a 45° e de compressão a −45°: nada perpendicular ao tubo, 60·√2 = 84,85 kN ao longo dele e, com o encontro no eixo, 84,85 × 0,05 = 4,243 kN·m na face."""
    g = lt.montar(_no(QUADRADO, (45.0, -45.0), (60.0, -60.0)))
    assert np.abs(g.apoio.forcas(g, "A")) == pytest.approx([0.0, 84.853, 4.2426], abs=1e-3)


def test_uma_barra_inclinada():
    """Uma barra só: o momento é a força vezes a distância da linha dela ao centro do trecho soldado."""
    g = lt.montar(_no(QUADRADO, (30.0,), (-50.0,)))
    z = (g.soldas[0].a + g.soldas[0].b)[2] / 2
    d = abs(z * math.cos(math.radians(30)) - 0.050 * math.sin(math.radians(30)))
    assert np.abs(g.apoio.forcas(g, "A")) == pytest.approx([50 * math.cos(math.radians(30)), 25.0, 50 * d], abs=1e-6)


@pytest.fixture(scope="module")
def malhado() -> lm.Resultado:
    return lm.calcular(lt.montar(_no(REDONDO, (45.0, -45.0), (25.0, -15.0))))


def test_equilibrio_e_conferencias_no_resultado(malhado):
    c = math.cos(math.radians(45))
    r = malhado.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)
    assert malhado.casos[0].fator == 1.0 and r == pytest.approx([-10 * c, 0.0, -40 * c], abs=0.02)
    meus = {v.conferencia.titulo: v for v in malhado.verificacoes if v.elemento == "Pilar face ligada"}
    assert {pt.FLEXAO, pt.PUNCAO, pt.ESBELTEZ} <= set(meus) and meus[pt.FLEXAO].grupo == "Perfis"
    assert meus[pt.FLEXAO].conferencia.sd == pytest.approx(10 * c + 2000 * 40 * c * 0.05715 / 200, rel=1e-4)


# --- a malha ----------------------------------------------------------------------------------------------------------------
def test_colapso_da_malha_e_o_da_formula():
    """Barra a 90° no tubo quadrado: a malha, sem a fórmula, para de aceitar carga entre 1,0 e 1,25 vez a força resistente. Passa um pouco porque os filetes alargam a chapa."""
    g = lt.montar(_no(QUADRADO, (0.0,), (1.0,)))
    rd = pt.forca_resistente(g.apoio.parede)
    r = lm.calcular(lt.montar(_no(QUADRADO, (0.0,), (1.5 * rd,))), rigidez=False)
    assert r.casos[0].fator < 1 and 1.0 < 1.5 * r.casos[0].fator < 1.25


def test_redondo_leva_a_da_formula_com_pouca_deformacao():
    g = lt.montar(_no(REDONDO, (0.0,), (1.0,)))
    r = lm.calcular(lt.montar(_no(REDONDO, (0.0,), (pt.forca_resistente(g.apoio.parede),))), rigidez=False)
    assert r.casos[0].fator == 1.0 and r.casos[0].deformacao.max() < 0.01


@pytest.mark.parametrize("secao, apoio, face, largura, faces", ((QUADRADO, lt.MESA, 50.0, 100.0, 4), (RETANGULO, lt.MESA, 75.0, 100.0, 4), (RETANGULO, lt.ALMA, 50.0, 150.0, 4),
                                                              (REDONDO, lt.MESA, 57.15, 114.3, 16), (REDONDO, lt.ALMA, 57.15, 114.3, 16)))
def test_o_tubo_na_malha(secao, apoio, face, largura, faces):
    """A chapa encosta na face de fora; a parede ligada fica meia espessura para dentro, centrada na chapa; no redondo, as faces somam a área do tubo."""
    g = lt.montar(_no(secao, (30.0, -30.0), (10.0, 10.0), apoio=apoio, no_x=face))
    dele = [p for p in g.pecas if p.barra == "Pilar"]
    ligada = np.concatenate(g.peca("Pilar face ligada").poligonos)
    assert len(dele) == faces and g.peca(lt.CHAPA_DE_NO).poligonos[0][:, 0].min() == pytest.approx(face / 1000)
    assert ligada[:, 0] == pytest.approx(face / 1000 - secao.tw / 2) and ligada[:, 1].min() == pytest.approx(-ligada[:, 1].max())
    assert g.apoio.parede.largura == pytest.approx(largura) and g.apoio.centro[0] == pytest.approx(face / 1000)
    if secao.forma == "TC":
        area = sum(t * np.linalg.norm(b - a) for a, b, t in lm._cortes(g, g.extremos[0], espessura=True))  # noqa: SLF001
        assert area == pytest.approx(secao.area, rel=1e-6)
    lm.malhar(g)


@pytest.mark.parametrize("diametro, faces", ((0.1143, 16), (0.0889, 14), (0.0603, 10)))
def test_menos_faces_no_tubo_fino(diametro, faces):
    """A chapa de 8 mm com dois filetes de 5 ocupa 18 mm: a face tem de ter isso."""
    g = lt.montar(_no(se.secao_tubo_circular(diametro, 0.004), (0.0,), (5.0,)))
    n = sum(p.barra == "Pilar" for p in g.pecas)
    assert n == max(q for q in lt.FACES_DO_APOIO if 1000 * math.pi * (diametro - 0.004) / q >= 18) and n <= faces
    lm.malhar(g)


@pytest.mark.parametrize("apoio, campos, motivo", (
    (se.secao_tubo_circular(0.0423, 0.003), {}, "não cabem na face do tubo"),
    (se.secao_tubo_retangular(0.030, 0.030, 0.003), {"t_chapa": 16.0}, "não cabem na face do tubo"),
    (QUADRADO, {"diagonais": [lt.Diagonal(lt.Barra("D1", se.secao_l(0.05, 0.05, 0.005), A36), 40, pecas=1)]}, "uma peça só"),
))
def test_no_que_nao_monta_diz_o_motivo(apoio, campos, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lm.malhar(lt.montar(_no(apoio, (30.0,), (10.0,), **campos)))


def test_outra_ligacao_continua_pedindo_perfil_i():
    viga = lt.Barra("Viga", se.secao("W 200 × 46,1"), A36)
    p = lt.sugerir(lt.CHAPA_SIMPLES, viga, viga)
    p.pilar, p.casos = lt.Barra("Pilar", QUADRADO, A36), {"A": (0.0, 0.0, -10.0, 0.0, 0.0, 0.0)}
    with pytest.raises(lm.LigacaoInvalida, match="perfil I ou H"):
        lt.montar(p)


# --- partida e arquivo ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil", ("TC 88,90 × 3,75", "TC 141,30 × 4,75", "TQ 100 × 4,75", "TR 160 × 80 × 8,00"))
@pytest.mark.parametrize("duplas", (False, True))
def test_medidas_sugeridas_montam(perfil, duplas):
    """Com tubos soldados e com duas cantoneiras parafusadas."""
    barra = se.secao_l(0.0508, 0.0508, 0.0048) if duplas else BARRA
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", se.secao(perfil), A36),
                   diagonais=[lt.Diagonal(lt.Barra(f"D{a}", barra, A36), a, pecas=1 + duplas) for a in (45, -45)])
    p.casos = {"A": (5.0, -5.0)}
    g = lt.montar(p)
    lm.malhar(g)
    assert p.no_x == pytest.approx(500 * se.secao(perfil).h) and all(v.conferencia.ok for v in lm._disposicao(g))  # noqa: SLF001


def test_guardar_e_ler():
    p = _no(se.secao("TQ 100 × 4,75"), (45.0, -45.0), (10.0, -10.0), uso_do_apoio=40.0)
    for d in p.diagonais:
        d.barra = lt.Barra(d.barra.nome, se.secao("TC 60,30 × 3,00"), A36)
    q = gd.ler(gd.guardar(p))
    assert q.uso_do_apoio == 40.0 and lt.montar(q).apoio.parede.uso == pytest.approx(0.4)
