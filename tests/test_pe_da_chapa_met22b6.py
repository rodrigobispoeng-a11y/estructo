"""MET.22b6: o pé da chapa de nó soldada numa borda só (D-3406). Contas à mão em cada teste."""
import math

import numpy as np
import pytest

from estructo.aco import chapa_de_no as cn
from estructo.aco import fabricacao as fb
from estructo.aco import relatorio as rl
from estructo.aco import verificacao_chapas_de_no as vc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.modelo import barras_metalicas as bm
from tests.test_macros_metalicas_met20d import _completo

A36 = aco("ASTM A36")
LONGE = (1000.0, 1000.0)


def _chapa(comprimento=100.0):
    c = ((0.0, 0.0), (comprimento, 0.0), (comprimento, 200.0), (0.0, 200.0))
    return cn.Chapa(c, 10.0, A36, ((c[0], c[1]),), 5.0)


def _barra(x, direcao=(0.0, 1.0)):
    return cn.Ponta((x, 100.0), direcao, 100.0, 80.0)


@pytest.fixture
def aguenta(monkeypatch):
    """A ligação da barra aguenta 200 kN."""
    monkeypatch.setattr(cn, "resistencia_da_barra", lambda *_a: 200.0)


def test_cresce_para_o_lado_do_eixo_ate_a_solda_aguentar_a_barra(aguenta):
    """Dois filetes de 5 aguentam 1,524 kN/mm. 200 kN no canto de um pé de 100 mm: 200/100 + 6·200·50/100² = 8,0. Crescendo 75 mm para fora do canto: L = 175, e = 12,5:
    1,143 + 0,490 = 1,633, não basta; 80 mm: L = 180, e = 10: 1,111 + 0,370 = 1,481, basta."""
    a, b = cn.pe_maior(_chapa(), [_barra(0.0)], [(0.0, 100.0)], LONGE)
    assert a == pytest.approx((-80, 0)) and b == pytest.approx((100, 0))


def test_com_o_eixo_no_meio_cresce_para_os_dois_lados(monkeypatch):
    """400 kN pedem 400/1,524 = 262 mm centrados. O pé vai de 100 a 200 mm até o eixo ficar no meio e dali cresce dos dois lados. Com 265 mm, o eixo a 2,5 do meio dá
    1,509 + 0,085 = 1,595; com 270, centrado, 1,481, basta."""
    monkeypatch.setattr(cn, "resistencia_da_barra", lambda *_a: 400.0)
    a, b = cn.pe_maior(_chapa(), [_barra(0.0)], [(0.0, 100.0)], LONGE)
    assert a == pytest.approx((-135, 0)) and b == pytest.approx((135, 0))


def test_sem_lugar_do_lado_do_eixo_cresce_para_o_outro_ate_a_forca_minima(aguenta):
    """O eixo passa na ponta do perfil: e = L/2 e o pior ponto leva 4·N/L. Com 45 kN: 180/L ≤ 1,524 → L ≥ 118,1, em passos de 5, 120 mm."""
    a, b = cn.pe_maior(_chapa(), [_barra(0.0)], [(0.0, 100.0)], (0.0, 1000.0))
    assert a == pytest.approx((0, 0)) and b == pytest.approx((120, 0))


def test_pe_que_basta_nao_muda(aguenta):
    """Eixo no meio de 140 mm: 200/140 = 1,429 kN/mm, menos que 1,524."""
    assert cn.pe_maior(_chapa(140.0), [_barra(70.0)], [(70.0, 100.0)], LONGE) is None


def test_duas_barras_na_mesma_chapa(aguenta):
    """Duas barras a 45° que se encontram no meio da borda, com 200 kN cada. Uma puxando e a outra empurrando: 282,8 kN ao longo da borda. A chapa aguenta ali 0,6·250·10/1,10
    = 1,364 kN/mm, menos que a solda: 207,4 mm. O pé de 210 basta; o de 190 cresce 10 mm de cada lado."""
    k = math.sqrt(0.5)
    ds = [(k, k), (-k, k)]
    assert cn.pe_maior(_chapa(210.0), [_barra(105.0, d) for d in ds], [(105.0, 0.0)] * 2, LONGE) is None
    a, b = cn.pe_maior(_chapa(190.0), [_barra(95.0, d) for d in ds], [(95.0, 0.0)] * 2, LONGE)
    assert a == pytest.approx((-10, 0)) and b == pytest.approx((200, 0))


# --- no galpão com tesouras -------------------------------------------------------------------------------------------
def _das_tesouras(e, t):
    """[(Feito, no, chapa, (a, b))] das chapas soldadas só num banzo."""
    banzos = {b.id for b in e.barras_metalicas if b.funcao == "Banzo"}
    saida = []
    for f in t.contraventamentos:
        for n in f.nos:
            c = f.chapas[n.chave]
            onde = vc.apoios_da_chapa(n, tuple((1000 * x, 1000 * y) for x, y in c.contorno))
            if len(n.apoios) == 1 and n.apoios[0][0] in banzos:
                assert len(onde) == 1
                saida.append((f, n, c, onde[0][1]))
    return saida


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e, fb.nos_da_fabricacao(e, p.criterios)


def test_pe_no_banzo_dobra_e_nao_sai_dele(obra):
    """O pé tinha 52 mm; com a folga de 10 mm e os cantos de 5 em 5 mm, tem 95 (a resistência está em `test_cada_chapa`). O banzo vai de x = 0 a 6 m e de 6 a 12 m: na cumeeira, cada chapa fica a 5 mm do plano do nó."""
    _p, e, t = obra
    chapas = _das_tesouras(e, t)
    assert len(chapas) == 16
    for _f, _n, c, (a, b) in chapas:
        assert math.dist(a, b) > 94.9
        for q in (a, b):
            x = c.ponto(q[0] / 1000, q[1] / 1000)[0]
            assert -1e-3 < x < 12.001
        if min(abs(c.ponto(*q)[0] - 6.0) for q in c.contorno) < 0.3:
            assert min(abs(c.ponto(*q)[0] - 6.0) for q in c.contorno) >= 0.0049


def test_solda_aguenta_a_forca_minima_nos_dois_sentidos(obra):
    p, e, t = obra
    perfis = vc._perfis(t.edificio)
    for f, n, c, _pe in _das_tesouras(e, t):
        contorno = tuple((1000 * x, 1000 * y) for x, y in c.contorno)
        chapa = vc.da_conta(perfis, f, n, contorno, vc.apoios_da_chapa(n, contorno))
        fs = 45.0 * np.array([[b.direcao for b in n.barras]])
        assert all(x.aproveitamento <= 1.0 + 1e-6 for x, _k in cn.nos_apoios(chapa, np.concatenate([fs, -fs]), [b.eixo for b in n.barras]))


def test_chapa_da_tesoura_atende_no_processamento():
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e, *_ = _completo()
    r = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    das_tesouras = [c for c in r.chapas if "TS1" in c.nome and c.verificacoes]
    assert das_tesouras and all(c.ok for c in das_tesouras)
    assert not any(a.codigo == rl.CHAPA for a in rl.avisos_dos_perfis(p, e, r))
    passos = {q.simbolo: q.valor for c in das_tesouras for x in c.verificacoes for q in x.passos}
    assert passos["Força do pórtico elevada a"] == 45


def test_pe_para_antes_da_peca_no_caminho():
    """Uma cantoneira de prumo encostada no banzo, no caminho do pé: ele cresce menos e não a atravessa."""
    from estructo.aco import nos_tipicos as nt
    from estructo.geometria import pecas_de_aco as pa
    p, e, *_ = _completo()
    livre = next(x for x in _das_tesouras(e, fb.nos_da_fabricacao(e, p.criterios)) if abs(x[2].ponto(*x[2].contorno[0])[0]) < 0.5)
    _f, n, c, (a, b) = livre
    fim = max((a, b), key=lambda q: c.ponto(q[0] / 1000, q[1] / 1000)[0])
    g = np.array(n.apoios[0][1])
    x, y, z = c.ponto(*((np.array(fim) + 40 * g) / 1000))
    inicio = min(c.ponto(q[0] / 1000, q[1] / 1000)[0] for q in (a, b))
    x = inicio + 0.02
    e.barras_metalicas.append(bm.BarraMetalica("ESTORVO", inicio=(x, y, z - 0.4), fim=(x, y, z + 0.4), perfil='L 1.1/2" × 3/16"', funcao="Barra"))
    t = fb.nos_da_fabricacao(e, p.criterios)
    estorvo = nt._do_perfil(next(q for q in pa.prismas(e) if q.id == e.barras_metalicas[-1].id))
    outra = next(x for x in _das_tesouras(e, t) if x[1].barras[0].ident == n.barras[0].ident and x[1].apoios[0][0] == n.apoios[0][0])
    assert nt._convexos_se_atravessam(nt._da_chapa(c), estorvo)
    assert not nt._convexos_se_atravessam(nt._da_chapa(outra[2]), estorvo)
