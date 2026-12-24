"""O limite da flecha das escadas em L e em U (13.3, ℓ/250) à mão: ℓ é o eixo em planta de apoio a apoio (D-2726). Com a borda de
fora do patamar apoiada há dois vãos, cada um do lance até essa borda, e vale o maior. A altura útil da rigidez conta a barra que passa
por fora, com 10 mm no mínimo."""
from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

P = dict(largura=1.2, piso=0.28, espelho=0.17, espessura=0.15)
EM_L = an.EscadaEspecial("Em L", degraus=9, degraus_2=7, **P)
EM_U = an.EscadaEspecial("Em U", degraus=9, degraus_2=7, patamar=1.5, vao_central=0.2, **P)


@pytest.mark.parametrize("escada, apoiado, vao", [
    (EM_L, False, 2.52 + 0.6 + 0.6 + 1.96),              # até o centro do patamar e dele ao 2º lance
    (EM_L, True, 2.52 + 1.2),
    (EM_U, False, 2.52 + 0.75 + 1.4 + 0.75 + 1.96),      # meio patamar, de eixo a eixo dos lances e meio patamar
    (EM_U, True, 2.52 + 1.5),
    (dataclasses.replace(EM_U, degraus=6, degraus_2=8), True, 2.24 + 1.5),
])
def test_vao_do_limite_de_apoio_a_apoio(escada, apoiado, vao):
    assert di.vao_da_flecha(dataclasses.replace(escada, patamar_apoiado=apoiado)) == pytest.approx(vao)


def test_vao_sem_patamar_e_o_eixo_inteiro():
    e = an.EscadaEspecial("Helicoidal", degraus=16, raio=1.8, **P)
    assert di.vao_da_flecha(e) == pytest.approx(16 * 0.28)


def test_altura_util_da_flecha_desconta_a_barra_de_fora():
    """Só um momento positivo na direção 1 do patamar, com ø16 por fora na direção 2: d = 15 − 2,5 − 1,6 − 0,5 = 10,4 cm."""
    m = an.gerar_malha(EM_U, 0.075)
    filas = m.faixas[m.nomes.index("Patamar")]
    el = np.zeros((len(m.cascas), 8))
    el[np.concatenate([np.ravel(f) for f in filas]), 3] = 25.0
    malhas = [di.Malha(t, k, face, 16.0 if (t, k) == ("Patamar", 2) else 10.0, 0.10, 0.0, (0.0, 0.0), 2.25)
              for t in m.nomes for k in (1, 2) for face in ("inferior", "superior")]
    par = di.Parametros()
    r = di.Resultado(EM_U, par, malhas=malhas, faixa=0.30)
    caso = an.ResultadoCaso(np.zeros((len(m.nos), 6)), el, {}, 0.0, [])
    f = di._flecha_da_laje(EM_U, par, m, {"G": caso}, [], r)
    area = 0.7853981633974483 / 0.10
    assert f.fator_rigidez == pytest.approx(di.fator_de_rigidez(25.0, 0.0, 1.0, 0.15, 0.104, area, 25.0))
