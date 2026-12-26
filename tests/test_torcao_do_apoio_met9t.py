"""MET.9t: a torção que a chapa do suporte leva à viga ou ao banzo e a flexão da terça no U de pé (D-3777). Oráculos: a solução fechada da barra em garfos,
contas à mão nas docstrings e o colapso da mesa com a casca elastoplástica do `mef`."""
import math

import numpy as np
import pytest

from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco import torcao_do_apoio as ta
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.modelo import barras_metalicas as bm
from tests.test_mesa_do_suporte_met9o import U75, _colapso
from tests.test_nos_e_barras_met20g import _b, _vazio
from tests.test_suporte_no_edificio_met9l import _verificador
from tests.test_terca_continua_edificio_met9g import UE, _criterio

U = "U 200 × 75 × 3,00"


# --- a barra em torção ------------------------------------------------------------------------------------------------
def _no_meio(t, k, L):
    """(bimomento, torção total) de `t` no meio do vão, o pior. Livre para empenar: t/(2k)·tgh(kL/2). Com um ponto fixo sem empenar, o bimomento nele anula a
    torção pura, t/2·(1 − 1/cosh(kL/2)), contra k·cotgh(kL) − 1/L, e a torção total dali cresce dele dividido por L."""
    no_fixo = t / 2 * (1 - 1 / math.cosh(k * L / 2)) / (k / math.tanh(k * L) - 1 / L)
    return max(t / (2 * k) * math.tanh(k * L / 2), no_fixo), t / 2 + no_fixo / L


def test_momento_no_meio():
    """GJ = 4, EIw = 1 (k = 2), L = 3, T = 1; a torção de empenamento é a total no ponto que não empena."""
    q = ta.esforcos(3.0, [1.5], [[1.0]], 4.0, 1.0)
    assert _no_meio(1.0, 2.0, 3.0) == pytest.approx((0.27020, 0.59007), rel=1e-4)
    assert (q.bimomento[0], q.total[0]) == pytest.approx(_no_meio(1.0, 2.0, 3.0)) and q.empena[0] == pytest.approx(q.total[0])


def test_ponta_livre_leva_tudo_ao_outro_lado():
    q = ta.esforcos(3.0, [1.0, 2.0], [[1.0, 0.5]], 4.0, 1.0, "j")
    assert q.total[0] == pytest.approx(1.5)
    assert ta.esforcos(3.0, [1.0, 2.0], [[1.0, 0.5]], 4.0, 1.0, "i").total[0] == pytest.approx(1.5)
    assert ta.esforcos(500.0, [250.0], [[1.0]], 4.0, 1.0).bimomento[0] == pytest.approx(0.25, rel=2e-3)         # comprida: T/(2k), sem estourar


def _por_elementos(L, onde, m, gj, ei, presos, n=400):
    """(maior bimomento, maior torção pura) com elementos cúbicos no giro φ e em φ′. `presos`: os graus de liberdade fixos."""
    h, K, F = L / n, np.zeros((2 * n + 2, 2 * n + 2)), np.zeros(2 * n + 2)
    kb = ei / h ** 3 * np.array([[12, 6 * h, -12, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h], [-12, -6 * h, 12, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])
    kg = gj / (30 * h) * np.array([[36, 3 * h, -36, 3 * h], [3 * h, 4 * h * h, -3 * h, -h * h], [-36, -3 * h, 36, -3 * h], [3 * h, -h * h, -3 * h, 4 * h * h]])
    for i in range(n):
        K[2 * i:2 * i + 4, 2 * i:2 * i + 4] += kb + kg
    for a, t in zip(onde, m, strict=True):
        F[2 * round(a / h)] += t
    soltos = [i for i in range(2 * n + 2) if i not in presos]
    u = np.zeros(2 * n + 2)
    u[soltos] = np.linalg.solve(K[np.ix_(soltos, soltos)], F[soltos])
    return max(np.abs((kb @ u[2 * i:2 * i + 4])[[1, 3]]).max() for i in range(n)), gj * np.abs(u[1::2]).max()


@pytest.mark.parametrize("gj", [0.05, 3.0, 40.0])
@pytest.mark.parametrize("m", [(1.0, 1.0), (1.0, -1.0), (0.3, 1.0)])
def test_por_elementos_finitos(m, gj):
    """O pior entre empenar livre e não empenar em cada ponto fixo, também com momentos opostos, em que a torção pura é maior no meio."""
    L, ei, onde = 4.0, 2.0, (1.0, 3.0)
    q = ta.esforcos(L, onde, [m], gj, ei)
    pior = np.max([_por_elementos(L, onde, m, gj, ei, (0, 800, *mais)) for mais in ((), (1,), (801,), (1, 801))], axis=0)
    assert (q.bimomento[0], q.puro[0]) == pytest.approx(tuple(pior), rel=5e-3)
    pior = np.max([_por_elementos(L, onde, m, gj, ei, presos) for presos in ((0,), (0, 1))], axis=0)
    for lugares, solta in ((onde, "j"), ([L - x for x in onde], "i")):
        q = ta.esforcos(L, lugares, [m], gj, ei, solta)
        assert (q.bimomento[0], q.puro[0]) == pytest.approx(tuple(pior), rel=5e-3)


@pytest.mark.parametrize(("gj", "m"), [(0.5, (1.0, 1.0, 1.0)), (6.0, (1.0, 1.0, 1.0)), (6.0, (1.0, 0.2, -0.5))])
def test_dois_vaos_continuos(gj, m):
    """Viga que passa pelo pilar: a conta de cada vão sozinho cobre a da viga inteira, com vãos iguais e momentos iguais no próprio valor."""
    onde, L = (1.0, 2.0, 3.0), 4.0
    segundo = tuple(0.6 * x for x in m)
    q = ta.esforcos(L, onde, [m], gj, 2.0)
    inteira = _por_elementos(2 * L, (*onde, *(2 * L - x for x in onde)), (*m, *segundo), gj, 2.0, (0, 400, 800))
    assert inteira[0] <= q.bimomento[0] * 1.002 and inteira[1] <= q.puro[0] * 1.02
    # espelhada com o sentido trocado, o meio não empena
    igual = _por_elementos(2 * L, (*onde, *(2 * L - x for x in onde)), (*m, *(-x for x in m)), gj, 2.0, (0, 400, 800))
    outra = _por_elementos(2 * L, (*onde, *(2 * L - x for x in onde)), (*m, *m), gj, 2.0, (0, 400, 800))
    assert max(igual[0], outra[0]) <= q.bimomento[0] * 1.002


def test_na_ponta_do_balanco():
    """Com o suporte na ponta: B = T·tgh(kL)/k no ponto fixo."""
    assert ta.esforcos(1.0, [1.0], [[1.0]], 4.0, 1.0, "j").bimomento[0] == pytest.approx(math.tanh(2.0) / 2)


def test_area_setorial():
    """W 200 × 15,0 (200 × 100 × 5,2): h0 = 194,8, ω = 194,8·100/4 = 4870 mm², S/t = 194,8·100²/16 = 121.750 mm³.
    U laminado de linha média b × h0 com e = 3b²tf/(6b·tf + h0·tw): na ponta da mesa, (b − e)·h0/2; S/t na mesa, h0·(b − e)²/4; na
    alma, junto da mesa, h0·((b − e)² − e²)/4·tf/tw, que aqui é o maior (no meio dela, menos e·h0²/8)."""
    assert ta.setorial(secao("W 200 × 15,0")) == pytest.approx((4870e-6, 121750e-9), rel=1e-6)
    s = secao('U 8" × 17,10')
    b, h0 = s.b - s.tw / 2, s.h - s.tf
    e = 3 * b * b * s.tf / (6 * b * s.tf + h0 * s.tw)
    w, estatico = ta.setorial(s)
    assert w == pytest.approx((b - e) * h0 / 2, rel=1e-6)
    na_mesa, no_canto = h0 * (b - e) ** 2 / 4, h0 * ((b - e) ** 2 - e ** 2) / 4 * s.tf / s.tw
    assert no_canto > max(na_mesa, abs(no_canto - e * h0 ** 2 / 8)) and estatico == pytest.approx(no_canto, rel=1e-6)
    with pytest.raises(NaoPrevisto):
        ta.setorial(secao(next(n for n in _nomes() if secao(n).forma == "L")))


def _nomes():
    from estructo.modelo import perfis_metalicos as pf
    return pf.catalogo()


def test_soma_no_perfil_aberto():
    """W 200 × 15,0 de 3 m com 0,1 kN·m no meio: σ = B·ω/Cw e τ = Mt·tf/J + Mw·S/(t·Cw), somados ao que a viga já usa."""
    s, a = secao("W 200 × 15,0"), aco("ASTM A572 Gr. 50")
    k = math.sqrt(77.0 * s.j / (200.0 * s.cw))
    b, total = _no_meio(0.1, k, 3.0)
    r = ta.verificar(s, a, 3.0, [1.5], [[0.1]], 0.4, 0.1)
    sigma = b * 4870e-6 / s.cw / 1000
    assert r.normal[0] == pytest.approx(sigma, rel=1e-6)
    assert r.aproveitamento[0] == pytest.approx(0.4 + sigma / (345 / 1.1), rel=1e-6)
    puro = max(_por_elementos(3.0, (1.5,), (0.1,), 77e6 * s.j, 200e6 * s.cw, p)[1] for p in ((0, 800), (0, 1, 800), (0, 1, 800, 801)))
    assert r.cortante[0] == pytest.approx((puro * 0.0052 / s.j + total * 121750e-9 / s.cw) / 1000, rel=0.02)


def test_tubo_pela_norma():
    """5.5.2.2: até 20 % da resistência à torção não soma; acima, M + (V + T)²."""
    s, a = secao("TQ 100 × 3,00"), aco("NBR 8261 B quadrado e retangular")
    trd = ta.verificar(s, a, 3.0, [1.5], [[1.0]], 0.4, 0.1).trd
    # Wt = 2·97²·3 − 4,5·(4 − π)·27 = 56.350 mm³; 0,6·317·Wt/1,1
    assert trd == pytest.approx(0.6 * 317 * (2 * 97 ** 2 * 3 - 4.5 * (4 - math.pi) * 27) / 1.1e6, rel=1e-6)
    pouca, muita = (ta.verificar(s, a, 3.0, [1.5], [[2 * f * trd]], 0.4, 0.1).aproveitamento[0] for f in (0.15, 0.5))
    assert (pouca, muita) == pytest.approx((0.15, 0.4 + 0.6 ** 2))


# --- no suporte -------------------------------------------------------------------------------------------------------
def _um(p, reserva=None, parafusos=2, **k):
    ponta = st.Ponta((secao(UE),), 0.0127, "ASTM A307", parafusos, 0.08 if parafusos == 2 else 0.04, reserva=reserva)
    return st.verificar(st.Suporte(aco("ASTM A36"), 0.0063, 0.075, 0.18), (ponta,), [[p]], [[0.0]], [[0.0]], ["C1"], mesa=0.075, faces=(U75,), **k)


def test_flexao_da_terca_no_u_de_pe():
    """3 kN no meio da mesa, a 36 mm da alma: 0,108 kN·m. A terça vai a 0,5 + 0,108/6, e cada parafuso leva √(1,5² + (0,108/0,08)²)."""
    for p in (3.0, -3.0):
        v = _um(p, (0.5, 6.0, 5.0))
        assert v[st.NA_TERCA].aproveitamento == pytest.approx(0.5 + 0.108 / 6.0)
        assert v[st.FUROS].solicitante == pytest.approx(math.hypot(1.5, 1.35))
        assert v[st.FACE].passos[2].valor == 0.0


def test_a_chapa_e_a_solda_levam_o_momento_que_a_terca_segura():
    """3 kN na alma do U, a 36 mm do meio da chapa de 75 × 6,3: 0,108 kN·m no plano dela; com 1 kN ao longo da terça, a 110 mm, 0,218 na chapa e 0,110 na
    solda. O módulo no plano é 6,3·75²/6 = 5906 mm³, e Mrd = 1,3423 kN·m."""
    def conta(a, **k):
        ponta = st.Ponta((secao(UE),), 0.0127, "ASTM A307", 2, 0.08, reserva=(0.5, 6.0, 5.0))
        v = st.verificar(st.Suporte(aco("ASTM A36"), 0.0063, 0.075, 0.18), (ponta,), [[3.0]], [[0.0]], [[a]], ["C1"], mesa=0.075, **k)
        return [{x.simbolo: x.valor for x in v[nome].passos} for nome in (st.CHAPA, st.SOLDA)], v
    (chapa, solda), v = conta(0.0, faces=(U75,))
    assert chapa["M no plano"] == solda["M no plano"] == pytest.approx(0.108) and chapa["Mrd no plano"] == pytest.approx(5906.25 * 250 / 1.1e6)
    _passos, antes = conta(0.0, gira=True)
    assert v[st.CHAPA].aproveitamento - antes[st.CHAPA].aproveitamento == pytest.approx(0.108 / 1.34233, rel=1e-4)
    (chapa, solda), _v = conta(1.0, faces=(U75,))
    assert (chapa["M no plano"], solda["M no plano"]) == pytest.approx((0.218, 0.110))


def test_sem_a_terca_a_mesa_do_u_leva_a_forca_fora_da_alma():
    for v in (_um(1.0), _um(1.0, (0.5, 6.0, 5.0), 1), _um(1.0, (1.0, 6.0, 5.0))):
        assert st.NA_TERCA not in v and v[st.FACE].passos[2].valor == pytest.approx(0.036)
    assert _um(1.0, (1.0, 6.0, 5.0), so_na_terca=True)[st.NA_TERCA].aproveitamento == pytest.approx(1.006)


def test_momento_que_vai_a_viga():
    """p = 2 e 1 kN a ∓45 mm e a = 0,5 kN em cada, a 110 mm: −0,09 + 0,045 + 0,11 = 0,065; com o centro de cisalhamento a −60 mm do meio, mais 3·0,06;
    até o eixo da viga, 100 mm abaixo da face, mais 1·0,1."""
    pontas = tuple(st.Ponta((secao(UE),), 0.0127, "ASTM A307", 2, 0.08, x=x) for x in (-0.045, 0.045))
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.150, 0.18)
    assert st.torque(s, pontas, [[2.0, 1.0]], [[0.5, 0.5]], 0.0) == pytest.approx([0.065])
    assert st.torque(s, pontas, [[2.0, 1.0]], [[0.5, 0.5]], -0.060) == pytest.approx([0.245])
    assert st.torque(s, pontas, [[2.0, 1.0]], [[0.5, 0.5]], -0.060, 0.100) == pytest.approx([0.345])


@pytest.mark.parametrize(("nome", "h", "larg", "ponta", "sinal"), [
    (U, 0.197, 0.075, None, 1), (U, 0.197, 0.075, 0.1, 1), pytest.param("U 200 × 75 × 4,75", 0.195, 0.075, None, 1, marks=pytest.mark.lento),
    pytest.param("U 100 × 50 × 2,00", 0.098, 0.05, None, 1, marks=pytest.mark.lento), pytest.param(U, 0.197, 0.075, None, -1, marks=pytest.mark.lento)])
def test_a_forca_no_meio_da_mesa_do_u_com_a_chapa_solta(nome, h, larg, ponta, sinal):
    """Sem o γa1 e na linha média das chapas. Só com a força na alma, como antes, o colapso ficava em 46 % da conta."""
    a = ms.do_perfil(nome, 0.0, 250.0)
    nrd, mrd = ms.resistencias(a, larg, 0.0, na_ponta=ponta is not None)[1], ms.no_plano(a, larg, 0.0, ponta or math.inf)
    p = 1.1 / (1 / nrd + abs(a.almas[0]) / mrd)
    fator = _colapso(a, h, larg, (), 0.0, 0.0, sinal * p, ponta=ponta, no_plano=1e-6)
    assert 1.0 < fator < 3.5
    if nome == U and ponta is None:
        assert fator * p < 0.5 * 1.1 * nrd


# --- no edifício ------------------------------------------------------------------------------------------------------
def _portico(viga=U, parafusos=1.0, apoiada=True, x=3.0, permanente=1.0, angulo=0.0):
    """Duas vigas de 6 m entre pilares e uma terça de 5 m em x. Sem `apoiada`, a viga passa 1 m do pilar e a terça fica na ponta."""
    p, e = _vazio()
    _criterio(p, "metalicas_terca_parafusos_suporte", parafusos)
    for y in (0.0, 5.0):
        for px in (0.0, 6.0):
            _b(e, (px, y, 0.0), (px, y, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
        _b(e, (0.0, y, 4.0), (6.0 if apoiada else 7.0, y, 4.0), perfil=viga, funcao="Viga de cobertura", angulo=angulo)
    _b(e, (x, 0.0, 4.0), (x, 5.0, 4.0), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=permanente)
    return p, e


def _suportes(p, e):
    v = _verificador(p, e)
    leitor = sd._Leitor(v)
    return v, sorted(leitor.nos(), key=lambda n: n.apoio), sd.suportes(v)


def _acha(suportes, nome):
    return [q for s in suportes for q in s.verificacoes if q.nome == nome]


def test_torcao_do_u_entre_os_pilares():
    """Terça com um parafuso no meio de 6 m: T = R·(b/2 + distância das costas da alma ao centro de cisalhamento), com a torção e o bimomento da
    solução fechada. A tensão se soma ao que a viga já usa."""
    v, nos, feitos = _suportes(*_portico())
    s = secao(U)
    for n in nos:
        assert (n.trecho.comprimento, n.trecho.onde, n.trecho.solta) == (pytest.approx(6.0), pytest.approx(3.0), "")
        assert abs(n.trecho.centro) == pytest.approx(s.b / 2 - s.xg - s.x0) and n.trecho.ate_o_eixo == pytest.approx(0.1)
    q = max(_acha(feitos, sd.TORCAO), key=lambda q: q.aproveitamento)
    valor = {x.simbolo: x.valor for x in q.passos}
    i = nos[0].nomes.index(q.combinacao)
    t = float(nos[0].forcas[i, 0, 0]) * (s.b / 2 - s.xg - s.x0)
    k = math.sqrt(77.0 * s.j / (200.0 * s.cw))
    bi, total = _no_meio(t, k, 6.0)
    assert valor["Torção"] == pytest.approx(total, rel=0.01) and valor["Bimomento"] == pytest.approx(bi, rel=0.01)
    das_vigas = [x for x in (v.peca(j) for j in range(len(v.pecas))) if x.tipo == "Viga de cobertura"]
    assert valor["Aproveitamento sem a torção"] == pytest.approx(max(sd._uso(x.verificacoes) for x in das_vigas), rel=1e-6)
    aco_ = v._aco_do(U)
    assert q.aproveitamento == pytest.approx(valor["Aproveitamento sem a torção"] + bi * ta.setorial(s)[0] / s.cw / 1000 / (aco_.fy / 1.1), rel=0.01)


def test_com_dois_parafusos_a_terca_segura():
    _v, nos, feitos = _suportes(*_portico(parafusos=2.0))
    assert not _acha(feitos, sd.TORCAO)
    q = _acha(feitos, st.NA_TERCA)[0]
    r = max(abs(float(n.forcas[n.nomes.index(q.combinacao), 0, 0])) for n in nos)
    assert q.passos[1].valor == pytest.approx(r * 0.036, rel=1e-3)


def test_na_viga_i_a_carga_no_eixo_nao_torce():
    _v, _nos, feitos = _suportes(*_portico(viga="W 200 × 26,6"))
    assert feitos and not _acha(feitos, sd.TORCAO) and not any("torção" in a for s in feitos for a in s.avisos)


def test_na_ponta_em_balanco_a_torcao_vai_toda_ao_pilar():
    _v, nos, feitos = _suportes(*_portico(apoiada=False, x=6.8))
    for n in nos:
        assert n.trecho.solta in ("i", "j") and n.trecho.comprimento == pytest.approx(1.0)
    q = _acha(feitos, sd.TORCAO)[0]
    n = nos[0]
    t = max(abs(float(m.forcas[m.nomes.index(q.combinacao), 0, 0])) * abs(m.trecho.centro) for m in nos)
    assert q.passos[2].valor == pytest.approx(t, rel=0.01) and n.trecho.onde in (pytest.approx(0.8), pytest.approx(0.2))


def test_a_viga_que_nao_aguenta_devolve_a_terca(monkeypatch):
    """A terça já toda usada deixa o momento na mesa de 4,75 mm, que o aguenta; a viga não aguenta a torção, e ele volta para a terça."""
    monkeypatch.setattr(sd._Leitor, "_reserva", lambda self, k: (1.0, 6.0, 5.0))
    marcados = []
    antes = sd._do_grupo

    def grava(g, escolha, leitor):
        c = antes(g, escolha, leitor)
        marcados.append([(n.so_na_terca, st.NA_TERCA in r) for n, r in zip(c.nos, c.contas, strict=True)])
        return c
    monkeypatch.setattr(sd, "_do_grupo", grava)
    _v, _nos, feitos = _suportes(*_portico(viga="U 200 × 75 × 4,75", parafusos=2.0, permanente=1.3))
    assert marcados[0] == [(False, False)] * 2 and marcados[1] == [(True, True)] * 2
    assert not _acha(feitos, sd.TORCAO) and _acha(feitos, st.NA_TERCA)[0].aproveitamento > 1.0


def test_sem_ter_onde_se_prender_avisa():
    """Banzo da tesoura: nada nas pontas o impede de girar, e com um parafuso a terça não o segura."""
    from tests.test_macros_metalicas_met20e import _com_tercas
    p, e, *_ = _com_tercas()
    _criterio(p, "metalicas_terca_parafusos_suporte", 1.0)
    _v, _nos, feitos = _suportes(p, e)
    assert any("não há onde a viga se prenda" in a for s in feitos for a in s.avisos)
    _criterio(p, "metalicas_terca_parafusos_suporte", 2.0)
    assert not any("torção" in a for s in _suportes(p, e)[2] for a in s.avisos)


def test_pilar_que_nasce_na_viga_nao_a_prende():
    p, e = _portico()
    for y in (0.0, 5.0):
        _b(e, (2.0, y, 4.0), (2.0, y, 5.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
    assert [n.trecho.comprimento for n in _suportes(p, e)[1]] == pytest.approx([6.0, 6.0])
