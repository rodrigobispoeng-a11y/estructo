"""MET.29q: a flambagem do tubo laminado a quente ou aliviado e o tubo soldado na face de outro, pela NBR 16239:2013 (D-4420, D-3712 e D-3716).

Oráculos: valores da Tabela 1 da norma, contas à mão e o mecanismo de charneiras da face, montado aqui linha a linha, sem as fórmulas da norma."""
import math
from dataclasses import dataclass, replace

import numpy as np
import pytest
from scipy.optimize import minimize, minimize_scalar

from estructo.aco import barras as ba
from estructo.aco import helicoidal as ah
from estructo.aco import marinheiro as am
from estructo.aco import materiais as mt
from estructo.aco import no_de_tubos as nt
from estructo.aco import parede_do_tubo as pt
from estructo.aco import verificacao_edificio as ve
from estructo.aco.secoes import secao
from estructo.criterios.catalogo.metalicas import TUBO_A_FRIO, TUBO_ALIVIADO
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_diagonal_so_tracao_met21c import _verificador
from tests.test_telha_nas_tercas_met9h import _criterio
from tests.test_vistas_de_trabalho_met20c import _galpao

A500 = mt.aco("ASTM A500 Gr. B")


# --- curva de flambagem -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("lambda0,chi", [(0.10, 1.000), (0.50, 0.981), (0.80, 0.869), (1.00, 0.734), (1.25, 0.556), (1.50, 0.416), (2.00, 0.245), (3.00, 0.111)])
def test_curva_da_tabela_1(lambda0, chi):
    assert ba.chi_do_tubo_aliviado(lambda0) == pytest.approx(chi, abs=6e-4)


def test_tubo_aliviado_a_mao():
    """TC 141,30 × 6,30, 4 m, fy 290: A = π·135·6,3 = 2.671,9 mm²; I = π/64·(141,3⁴ − 128,7⁴) = 6,101e6 mm⁴; Ne = π²·200.000·6,101e6/4.000² = 752,7 kN;
    λ0 = √(774,9/752,7) = 1,0146; χ = (1 + 1,0146^4,48)^(−1/2,24) = 0,7231 contra 0,658^1,0294 = 0,6500 da NBR 8800."""
    s, livre = secao("TC 141,30 × 6,30"), mt.aliviado(A500)
    frio, quente = ba.compressao(s, A500, 4.0, 4.0), ba.compressao(s, livre, 4.0, 4.0)
    assert frio.rd == pytest.approx(0.6500 * 774.9 / 1.1, rel=1e-3) and quente.rd == pytest.approx(0.7231 * 774.9 / 1.1, rel=1e-3)
    assert next(p.item for p in quente.passos if p.simbolo == "χ") == "NBR 16239, 5.2"


def test_so_o_tubo_e_so_na_compressao():
    livre = mt.aliviado(A500)
    for nome in ("W 200 × 35,9", 'L 2" × 3/16"'):
        s = secao(nome)
        assert ba.compressao(s, livre, 3.0, 3.0) == ba.compressao(s, A500, 3.0, 3.0)
    s = secao("TQ 100 × 3,00")
    assert ba.tracao(s, livre) == ba.tracao(s, A500) and ba.flexao_x(s, livre, 3.0) == ba.flexao_x(s, A500, 3.0)
    assert type(mt.sem_alivio(livre)) is mt.Aco and mt.sem_alivio(livre) == A500


def _escora(criterio, **k):
    p, e = _galpao()
    b = _barra(e, (0.0, 0.0, 3.0), (6.0, 0.0, 3.0), perfil="TC 88,90 × 3,00", funcao="Contraventamento", articulada_inicio=True, articulada_fim=True, **k)
    if criterio:
        _criterio(p, "metalicas_tubo_fabricacao", criterio)
    v = _verificador(p, e)
    return v, next(i for i, q in enumerate(v.pecas) if q.elemento is b)


def test_criterio_da_obra_chega_na_barra():
    """Sem o critério, e com ele em «Formados a frio», nada muda; aliviado, a resistência sobe só pela razão das duas curvas."""
    rd = {}
    for criterio in ("", TUBO_A_FRIO, TUBO_ALIVIADO):
        v, k = _escora(criterio)
        q, aco, _f = v._com(k, "")                                                       # noqa: SLF001
        rd[criterio] = ve._rd_fixas(secao(q.perfil), aco, False, q.lx, q.ly, 0.0)["C"]    # noqa: SLF001
        assert type(v._aco_do("W 200 × 35,9")) is mt.Aco                                 # noqa: SLF001
    assert rd[""].rd == rd[TUBO_A_FRIO].rd
    lam = rd[""].passo("λ0")
    assert lam > 1.5 and rd[TUBO_ALIVIADO].rd / rd[""].rd == pytest.approx((1 + lam ** 4.48) ** (-1 / 2.24) / (0.877 / lam ** 2), rel=1e-6)


def test_barra_curva_perde_o_alivio():
    """Curvar a frio põe de novo tensões na barra: a compressão dela fica na curva da NBR 8800."""
    rds = []
    for criterio in (TUBO_A_FRIO, TUBO_ALIVIADO):
        v, k = _escora(criterio, flecha=0.5, carga_variavel=1.0)
        r = next(x for x in v.resultado().perfis if x.elemento_id == v.pecas[k].elemento.id)
        rds.append([q.resistente for q in r.verificacoes if q.nome == "Compressão"])
    assert rds[0] and rds[0] == rds[1]


def test_escada_fica_na_curva_da_nbr_8800(monkeypatch):
    from estructo.aco import escadas
    p, e = _galpao()
    _barra(e, (0.0, 0.0, 3.0), (6.0, 0.0, 3.0), perfil="TC 88,90 × 3,00", funcao="Contraventamento")
    _criterio(p, "metalicas_tubo_fabricacao", TUBO_ALIVIADO)
    v, vistos = _verificador(p, e), []
    assert type(v._aco_do("TC 88,90 × 3,00")) is mt.AcoAliviado                          # noqa: SLF001
    monkeypatch.setattr(escadas, "verificar", lambda _e, do_perfil, *_a: vistos.append(do_perfil("TC 88,90 × 3,00")) or [])
    v.resultado()
    assert type(vistos[0]) is mt.Aco


# --- nó de tubos --------------------------------------------------------------------------------------------------------
def _no(beta, eta, **k):
    return nt.NoT(**{**dict(b0=100.0, h0=100.0, t0=4.0, fy0=290.0, b1=100 * beta, h1=100 * eta, t1=4.0, fy1=290.0), **k})


def _declive(p, q, r, w):
    return np.linalg.solve(np.array([q - p, r - p]), [w[1] - w[0], w[2] - w[0]])


def _de_lado(b, h):
    """Trabalho das charneiras ÷ (mp · b0), com o tubo que chega girando de lado: em cada ponta, duas faces planas de cada lado do meio, com a quina livre em Q."""
    a, d = (1 - b) / 2, b / 2
    meio, quina, borda, zero = np.array([0, 0.0]), np.array([0, b / 2]), np.array([0, 0.5]), np.zeros(2)

    def ponta(x):
        q = np.array(x)
        if q[0] < 1e-3:
            return 1e9
        g1, g2 = _declive(meio, quina, q, (0, d, 0)), _declive(quina, borda, q, (d, 0, 0))
        linhas = ((meio, q, g1, zero), (q, borda, g2, zero), (quina, q, g1, g2), (meio, quina, g1, np.array([0, 1.0])), (quina, borda, g2, np.array([0, -d / a])))
        return sum(np.linalg.norm(u - v) * np.linalg.norm(g - k) for u, v, g, k in linhas)
    return 4 * min(minimize(ponta, x, method="Nelder-Mead").fun for x in ((0.3, 0.4), (0.2, 0.25), (0.5, 0.5))) + 2 * h * (2 * d / a + 1)


def _ponta(b, c):
    """Uma ponta que afunda 1, com a face cedendo até `c`: a linha do fim, a do tubo que chega, as duas diagonais e as duas paredes de lado."""
    a = (1 - b) / 2
    return (1 + b) / c + 2 * (a * a + c * c) / (a * c) + 2 * c / a


@pytest.mark.parametrize("beta", [0.40, 0.56, 0.70])
def test_face_pelo_mecanismo_de_charneiras(beta):
    """mp = fy·t²/4 por mm, tubo quadrado que chega (η = β). A força: igual ao mecanismo. Ao longo do tubo: as pontas afundam φ·h/2 e giram φ na linha do tubo que chega; cada
    faixa de lado, torcida, gasta φ·h²/(2·a) nas duas linhas e 2·φ·h na torção. De lado, a norma fica abaixo do mecanismo, até 15 %."""
    no, mp = _no(beta, beta), 290 * 4 ** 2 / 4 / 1.0
    n, m, lado = nt.resistencias(no)
    ponta, a = minimize_scalar(lambda c: _ponta(beta, c), bounds=(0.05, 2), method="bounded").fun, (1 - beta) / 2
    assert n == pytest.approx(mp * (2 * ponta + 2 * 2 * beta / a) / 1e3, rel=1e-3)
    mecanismo = mp * 100 * (ponta * beta + 2 * beta + beta ** 2 / a + 2 * 2 * beta) / 1e6
    # acima daí a fórmula da norma passa do mecanismo: 6 % em β = 0,70
    if beta < 0.6:
        assert m == pytest.approx(mecanismo, rel=0.03)
    assert 0.85 < lado / (mp * 100 * _de_lado(beta, beta) / 1e6) <= 1.0


def test_tubo_largo_a_mao():
    """100 × 100 × 4 com tubo de 90 × 90 × 3, os dois de 290 MPa; 1,1/γa1 = 1. bef = 10·4/100·(4/3)·90 = 48 mm.
    N, modo E: 290·3·(2·90 − 4·3 + 2·48) = 229,7 kN; modo D (β ≤ 1 − 2·4/100): 0,6·290·4·(2·90 + 2·36) = 175,4 kN.
    Face com β = 0,85: 290·16·(1,8 + 4·√0,15)/0,15 = 103,6 kN; paredes: λ0 = 3,46·23/(π·√(200.000/290)) = 0,9646, χ = 0,6774, 0,6774·290·4·(2·90 + 4) = 144,6 kN, que não
    governam. Ao longo: Z = (90³ − 84³)/4 = 34.074 mm³; 290·(34.074 − 42·90·3) = 6,593 kN·m contra 0,55·290·4·110² = 7,720 das paredes e a face,
    290·16·90·(1/1,8 + 2/√0,15 + 0,9/0,15) = 4,894. De lado: 290·(34.074 − 0,5·42²·3) = 9,114; paredes 290·4·96·110 = 12,25; face,
    4.640·(90·1,85/0,3 + √(2·100·85·1,85/0,15)) = 4,700; a seção em losango, 2·1.160·(360 + √(100·100·4·200)) = 7,397."""
    n, m, lado = nt.resistencias(_no(0.9, 0.9, t1=3.0))
    assert (n, m, lado) == (pytest.approx(103.6, rel=1e-3), pytest.approx(4.894, rel=1e-3), pytest.approx(4.700, rel=1e-3))
    # tubo que recebe grosso e o que chega fino e deitado: a parte da parede de través em que a força passa governa: bef = 100, tudo; 290·2,5·(2·50 − 10 + 200) = 210,3 kN
    n = nt.resistencias(_no(1.0, 0.5, t0=8.0, t1=2.5))[0]
    assert n == pytest.approx(210.25, rel=1e-3)
    # na largura toda, com o de 100 × 50 × 4 num tubo de 4: 10·4/100·100 = 40; 290·4·(100 − 16 + 80) = 190,2 e a face com as paredes de lado, menos
    assert nt.largura_eficaz(_no(1.0, 0.5)) == pytest.approx(40.0)


def test_aco_de_alta_compressao_e_tubo_redondo():
    base = nt.resistencias(_no(0.5, 0.5))
    assert [x / y for x, y in zip(nt.resistencias(_no(0.5, 0.5, fy0=360.0)), base)] == pytest.approx([360 / 290 / 1.1] * 3)      # 6.1.2 g)
    assert [x / y for x, y in zip(nt.resistencias(_no(0.5, 0.5, redondo=True)), base)] == pytest.approx([math.pi / 4] * 3)
    assert [x / y for x, y in zip(nt.resistencias(_no(0.5, 0.5, n=0.6)), base)] == pytest.approx([1.3 - 0.4 * 0.6 / 0.5] * 3)
    assert _no(0.95, 0.95, n=0.9).kn == pytest.approx(1.3 - 0.4 * 0.9 / 0.85)            # a face, com β = 0,85


@pytest.mark.parametrize("k,trecho", [
    (dict(), ""), (dict(t0=2.0), "2,5 mm"), (dict(t1=2.0), "2,5 mm"), (dict(b1=20.0, h1=20.0), "0,20 da face"), (dict(b1=30.0, h1=30.0, redondo=True), "0,30 da face"),
    (dict(b1=85.0, h1=85.0, redondo=True), "0,85 da face"), (dict(h0=210.0, t0=8.0), "dobro"), (dict(h1=110.0), "dobro"), (dict(t0=2.7), "37,0 vezes"),
    (dict(b1=95.0, h1=95.0, t1=2.6), "36,5 vezes")])
def test_limites_da_tabela_7(k, trecho):
    motivo = nt.fora_dos_limites(_no(0.5, 0.5, **k))
    assert (trecho in motivo) if trecho else not motivo


# --- escadas ------------------------------------------------------------------------------------------------------------
def _conta(nome, uso):
    return ve.Verificacao(nome, uso, 1.0, "", uso, "caso", "", None, "")


def test_fora_da_norma_so_reprova():
    @dataclass(frozen=True)
    class Perfil:
        verificacoes: tuple
    avisos: list = []
    r = am.so_reprova([Perfil((_conta("a", 0.4), _conta("b", 1.2), _conta("c", 0.9)))], "montante", {"a": "motivo um", "b": "motivo um"}, avisos.append)
    assert [v.nome for v in r[0].verificacoes] == ["b", "c"]
    assert avisos == ["parede do montante nas soldas, fora a conta que já reprova: a conta dá até 40 % (a), mas motivo um"]


def test_corte_da_parede_do_poste_com_a_forca_ao_longo():
    """TC 141,30 × 4,75, chapa de 120: 3 kN·m puxam 1,25 kN/mm na ponta; 30 kN ao longo do poste, 0,25: √(1,25² + 0,25²) = 1,2748 contra 2·4,75·0,6·290/1,1 = 1,5027 kN/mm."""
    f = np.array([[0.0, 0.0, 30.0, 0.0, 3.0, 0.0], [0.0, 0.0, 0.0, 0.0, 1.0, 0.0]])
    q = ah.parede_do_tubo("Parede do poste", f, secao("TC 141,30 × 4,75"), 120.0, 40.0, A500, 0.0)[1]
    assert (q.sd, q.rd) == (pytest.approx(1.2748, rel=1e-3), pytest.approx(1.5027, rel=1e-3)) and q.titulo == "Punção na parede do poste"


def test_parede_do_poste_e_a_do_no_de_trelica():
    """A mesma conta da MET.29p, com N, V e M do pior caso e a compressão do poste."""
    s, f = secao("TC 141,30 × 6,30"), np.array([[5.0, 0.0, 8.0, 0.0, 2.0, 0.1]])
    p = pt.Parede(True, 141.3, 141.3, 6.3, A500.fy, A500.fu, 0.0, 140.0, 0.4 * 1.1)
    certo, achado = pt.verificar(p, 5.0 + 0.1e3 / 40.0, 8.0, 2.0), ah.parede_do_tubo("Parede", f, s, 140.0, 40.0, A500, 0.4)
    assert [(q.sd, q.rd) for q in achado] == [(pytest.approx(q.sd), pytest.approx(q.rd)) for q in certo]


def test_poste_fora_dos_limites_da_norma():
    assert not ah._limites_da_parede(secao("TC 141,30 × 6,30"))                          # noqa: SLF001
    fino = ah._limites_da_parede(replace(secao("TC 141,30 × 6,30"), tw=0.0024))          # noqa: SLF001
    assert "2,40 mm" in fino and "de 2,83 a 14,13 mm" in fino and "6.2.1" in fino
