"""VI.11z9 (D-2333, 15/12/2026): a faixa maciça de borda da nervurada vai da face ao vazio na largura média (meia
altura da fôrma), como o FOR*M.GRE do TQS V26.

Medido no FOR0004M.GRE da obra-padrão (Piso 2, L9; dados só no material privado): fôrma de intereixo 0,6095, vazio
0,4845 embaixo e 0,4135 em cima (média 0,449); vazio da ponta centrado em x = 19,3285, face da V4 em 19,925. A linha
de borda do TQS está em x = 19,739 com b = 0,372 = 19,925 − (19,3285 + 0,449/2); com o vazio embaixo o Estructo dava
x = 19,748 e b = 0,354. O mesmo nas quatro bordas da L9 (y = 0,261, b = 0,372).

Oráculo à mão no caso do `test_grelha_nervurada` (laje 2,60 × 1,95, vigas 20 × 50, faces x = 0,10 e 2,50; fôrma C65,
vazio 0,60 embaixo e 0,56 em cima, média 0,58; vazios centrados em x = 0,975 e 1,625):
- borda esquerda: 0,975 − 0,29 = 0,685 → b = 0,685 − 0,10 = 0,585, linha em 0,3925;
- borda direita: 1,625 + 0,29 = 1,915 → b = 2,50 − 1,915 = 0,585, linha em 2,2075;
- seção da faixa: I = 0,585 · 0,25³/12 = 7,6172e-4 m⁴. Com o critério 0, a base: 0,3875 e 2,2125 (S.5d5).
"""
import pytest

from estructo.modelo import Criterio
from tests.test_grelha_bordas_s5d5 import _barra_em
from tests.test_grelha_nervurada import _caso
from tests.test_grelha_pavimento import _gerar
from tests.test_grelha_trelicada_s5a import _linhas

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo")   # D-2414: oráculos sem as células sem fôrma


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_faixa_ate_o_vazio_medio_como_o_tqs():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == pytest.approx([0.3925, 1.3, 2.2075])
    secoes = {x.id: x for x in s.secoes}
    assert secoes[_barra_em(s, "y", 0.3925, 0.975).secao_id].iy == pytest.approx(0.585 * 0.25 ** 3 / 12, rel=1e-9)
    assert 0.585 * 0.25 ** 3 / 12 == pytest.approx(7.6172e-4, rel=1e-4)


@pytest.mark.usefixtures("malha_da_nervurada_antes_d2995")
def test_criterio_0_volta_a_base_do_vazio():
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_nervurada_faixa_borda_vazio_medio", 0.0, "edifício", ed.id))
    assert _linhas(_gerar(proj, ed, cob), "y") == pytest.approx([0.3875, 1.3, 2.2125])
