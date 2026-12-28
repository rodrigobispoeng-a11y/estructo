"""REV (26/12/2026), sólido do bloco: isolinhas na sela e no nó com o valor do nível; traços das principais no corte."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from estructo.fundacoes.blocos import campo as cb


def _mapa(valores):
    v = np.array(valores, float)
    return SimpleNamespace(xs=np.arange(v.shape[1], dtype=float), ys=np.arange(v.shape[0], dtype=float), valores=v)


def test_isolinha_na_sela_isola_os_cantos_certos():
    """Quadrado unitário com 2 nos cantos (0,0) e (1,1) e 0 nos outros; nível 0,5, abaixo da média 1. O centro fica acima do
    nível, ligado aos cantos altos: a curva isola (1,0) e (0,1), e cada trecho tem os dois pontos a 0,25 do canto baixo."""
    for nivel, cantos in ((0.5, [(1, 0), (0, 1)]), (1.5, [(0, 0), (1, 1)])):
        trechos = cb.isolinhas(_mapa([[2, 0], [0, 2]]), [nivel])[nivel]
        assert len(trechos) == 2
        achados = []
        for a, b in trechos:
            canto = next(q for q in ((0, 0), (1, 0), (1, 1), (0, 1))
                         if all(abs(p[0] - q[0]) + abs(p[1] - q[1]) == pytest.approx(0.25) for p in (a, b)))
            achados.append(canto)
        assert sorted(achados) == sorted(cantos)


def test_isolinha_nao_se_interrompe_no_no_com_o_valor_do_nivel():
    """V = x numa malha de passo 1: a curva V = 1 é a reta x = 1 de y = 0 a y = 2, em cima dos nós."""
    trechos = cb.isolinhas(_mapa([[0, 1, 2]] * 3), [1.0])[1.0]
    assert sorted(sorted(t) for t in trechos) == [[(1.0, 0.0), (1.0, 1.0)], [(1.0, 1.0), (1.0, 2.0)]]


@pytest.mark.parametrize("corte, ficam", [(None, 8), (("x", 0.0), 4), (("y", -0.9), 0)])
def test_tracos_das_principais_respeitam_o_corte(corte, ficam):
    """Oito elementos, com centros em ±0,5: o corte em x = 0 deixa os quatro de x negativo."""
    from estructo_ui.blocos.campo_tensoes import Vista3DCampo
    c = np.array([(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (0.5, 1.5)])
    campo = SimpleNamespace(centros=c, pontos=np.array([(-1.0, -1.0, 0.0), (1.0, 1.0, 2.0)]))
    vista = SimpleNamespace(campo=campo, opcoes={"corte": corte},
                            _escala_tracos=lambda _q: (np.ones(8), np.tile([0.0, 0.0, 1.0], (8, 1)), 1.0),
                            _lut_tracos=lambda q, fim: Vista3DCampo._lut_tracos(None, q, fim))
    (ator,) = Vista3DCampo._tracos(vista, "σ3", 0.0)
    assert ator.GetMapper().GetInput().GetNumberOfLines() == ficam
