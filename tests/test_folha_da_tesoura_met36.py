"""MET.36: a folha da tesoura com o perfil em cada barra, a inclinação, a vista de cima e os cortes.

Oráculo, na mão: tesoura do exemplo de 12 m em 8 painéis de 1,5 m, com 0,5 m entre eixos na ponta e 1,1 m no meio (sobe 0,6 em 6 m, 10 %).
Diagonal do painel 4: catetos de 1500 e 0,5 + 0,6 · 4,5/6 = 0,95 m; hipotenusa √(1500² + 950²) = 1775,5 mm.
"""
import math

import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_trelica as mt
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import _completo, _galpao, _tesoura


@pytest.fixture(scope="module")
def obra():
    p, e, *_ = _completo()
    return p, e


def _folhas(p, e):
    return [d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS")]


def _textos(d):
    return [x.texto for o in d.objetos for x in (o.anotacao, o.primitiva) if x is not None and getattr(x, "texto", "")]


def test_perfil_escrito_em_cada_barra_da_alma_e_nos_banzos(obra):
    for d in _folhas(*obra):
        t = _textos(d)
        # 8 diagonais e, no quadro, 4 posições; 3 pares de linhas de banzo: 2 do superior e 1 do inferior, mais 2 no quadro
        assert t.count('L 2" × 1/4"') == 8 + 4
        assert t.count("U 150 × 60 × 3,00") == 3 + 2


def test_inclinacao_da_diagonal_e_do_banzo(obra):
    for d in _folhas(*obra):
        t = _textos(d)
        assert {"950", "1776", "10 %", "1000", "100"} <= set(t)
        assert "PT A PT (mm)" in t
        assert f"{math.hypot(1500, 500):.0f}" in t                    # a do painel baixo: no quadro, se o triângulo não couber


def test_triangulo_semelhante_ao_de_verdade(obra):
    d = _folhas(*obra)[0]
    lados = []
    for o in d.objetos:
        pts = getattr(getattr(o, "primitiva", None), "pontos", None) or []
        if o.nivel == mt.N_COTA and len(pts) == 3:
            (x0, y0), (x1, y1), _r = pts
            lados.append(abs(y1 - y0) / abs(x1 - x0))
    assert any(v == pytest.approx(0.95 / 1.5, abs=1e-6) for v in lados) and any(v == pytest.approx(0.1, abs=1e-6) for v in lados)


def test_vista_de_cima_com_os_eixos_das_tercas(obra):
    p, e = obra
    f = fb.fabricacao(e, p.criterios)
    for m in (m for m in f.barras if isinstance(m.peca, fb.Trelica)):
        assert mt.tercas(e, m.pecas, m.peca, (1.0, 0.0), 12.0) == pytest.approx([1500.0 * k for k in range(9)], abs=0.5)
    assert all("BANZO SUPERIOR, VISTA DE CIMA, E EIXOS DAS TERÇAS" in _textos(d) for d in _folhas(p, e))


def test_tercas_em_lugares_diferentes_vao_para_a_nota():
    p, e, *_ = _completo()
    vao = next(b for b in e.barras_metalicas if b.funcao == "Terça" and abs(b.inicio[0] - 1.5) < 0.01)
    vao.inicio, vao.fim = ((2.0, *q[1:]) for q in (vao.inicio, vao.fim))         # a de um só vão muda de lugar
    assert any(any("mudam de uma tesoura para outra" in t for t in _textos(d)) for d in _folhas(p, e))


def test_corte_mede_o_vao_entre_os_banzos(obra):
    # B-B, 25 mm além da aba do montante do 1º nó: entre eixos 500 + 0,1·s; entre banzos, menos 75 embaixo e 75/cos em cima
    d = _folhas(*obra)[0]
    t = _textos(d)
    assert {"CORTE A-A", "CORTE B-B"} <= set(t) and "CORTE C-C" not in t
    vaos = [500 + 0.1 * s - 75 - 75 * math.hypot(1, 0.1) for s in (1500, 1600)]
    assert any(vaos[0] - 1 <= float(x) <= vaos[1] + 1 for x in t if x.isdigit())


def test_banzos_paralelos_sem_inclinacao_no_banzo_e_sem_tercas():
    p, e = _galpao()
    _tesoura(e, contorno=cj.PARALELOS, trelicado="K", altura=1.2)
    for d in _folhas(p, e):
        t = _textos(d)
        assert not any(x.endswith(" %") for x in t) and "BANZO SUPERIOR, VISTA DE CIMA" in t
        assert {"1350", "1050"} <= set(t)                             # 1200 + 150 e 1200 − 150


def test_numero_no_meio_da_cota(obra):
    """Pedido do Eng. Rodrigo de 26/12/2026: também na cota de um trecho só, como o total."""
    from estructo.aplicacoes import metalica_vistas as mv
    from estructo.aplicacoes.metalica_folha import _Folha, _largura
    for em_pe in (False, True):
        f = _Folha(10)
        mv.corrente(f, [0.2, 1.2], 0.0, em_pe=em_pe)
        a = next(o.anotacao for o in f.objetos if o.anotacao is not None and o.anotacao.texto == "1000")
        assert a.pontos[0][1 if em_pe else 0] + _largura("1000", a.altura_texto) * f.mm / 2 == pytest.approx(0.7, abs=1e-6)
