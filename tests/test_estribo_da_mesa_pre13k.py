"""PRE.13k (D-3703): o estribo da mesa com mísula da viga pré-moldada com o cobrimento medido na perpendicular à mísula."""
import math

import pytest
from shapely.geometry import LineString, Polygon

from estructo.aplicacoes import viga_pre_moldada_desenho as vd
from estructo.colisao import propostas as pr
from estructo.colisao import realista as rl
from estructo.colisao import viga_pre_3d as vp3
from test_viga_peca_unica_pre16c import _dados
from test_viga_pre_3d_pre13e import CASOS, _modelo, _secao


@pytest.mark.parametrize("forma", ("I", "T"))
@pytest.mark.parametrize("b, h", ((0.40, 0.80), (0.60, 0.90)))
def test_cobrimento_em_todo_o_contorno(forma, b, h):
    """A linha de fora do estribo, sem as caudas, a 2,5 cm ou mais do contorno da seção."""
    s = _secao(forma, b, h)
    d = _dados(s, dentes=(None, None))
    borda = Polygon(s.contorno).exterior
    for onde in ("cima", "baixo"):
        if vd.pv.mesa_com_misula(s, onde):
            linha, _m = vd._linha_da_mesa(d, onde)
            assert LineString(linha).distance(borda) >= d.cobrimento - 1e-6


def test_lado_do_estribo_a_mao():
    """I 40 × 80, mesa de 10 cm, mísula de 5 cm em 14 cm, alma de 12 cm e c = 2,5 cm: tan = 0,3571. Na vertical do estribo a mísula está a
    10 + 0,3571 · 2,5 = 10,89 cm da face, e o cobrimento pede 2,5 · √(1 + 0,3571²) = 2,65 cm na vertical: 8,24 cm, ou lado de 5,74 cm (era 6,25).
    A diagonal vai a 15 cm, no pé da mísula: √(21² + 6,76²) = 22,06 cm."""
    s = _secao("I", 0.40, 0.80)
    d = _dados(s, dentes=(None, None))
    assert (s.h_cima, s.misula_cima, s.bw, d.cobrimento) == pytest.approx((0.10, 0.05, 0.12, 0.025))
    _linha, (w, lado, diag, cauda) = vd._linha_da_mesa(d, "cima")
    na_face = 10.0 + 5.0 / 14.0 * 2.5 - 2.5 * math.hypot(1.0, 5.0 / 14.0)
    assert (w, lado, diag, cauda) == pytest.approx((35.0, na_face - 2.5, math.hypot(21.0, 15.0 - na_face), 10.0))


@pytest.mark.parametrize("caso", ("I", "T"))
def test_sem_aviso_grave_no_3d(caso):
    barras, concreto, contatos = vp3.colocar(_modelo(CASOS[caso]()))
    barras = rl.realista(barras, local=True, livrar=True, contatos=contatos, so_livres=True)
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(barras), list(concreto), tuple(contatos)).itens]
    assert not [i for i in itens if i.classe == "C3" and i.severidade != "leve"]
