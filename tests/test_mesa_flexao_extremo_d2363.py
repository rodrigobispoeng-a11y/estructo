"""VI.11z36 (20/12/2026): mesa da flexão das vigas como o «BCs» do RELGER do TQS V26 na obra-padrão.

D-2363: o meio vazio da nervurada (D-1965, b1 ≤ 0,5·b2) limita a mesa só na rigidez (.GRE e .POR); a flexão da viga usa
a mesa até 0,1·a. Obra-padrão, Piso 2: V8 vão 1 com bf 0,599 no FOR0004M.GRE e BCs 0,88 no RELGER (0,15 + 2·0,364;
a = 0,75·4,85); V5 vão 5 0,90, V1 vão 4 0,51, V4 vão 1 0,52. OBRA-4: BCs de 0,50 a 0,81 pelo vão ao lado da PavPlus,
bf 0,425 fixo no .POR. Critério `portico_mesa_flexao_sem_meio_vazio`, padrão 1.
Conta à mão (viga 15 × 50 de 5 m do `test_mesa_nervura_meio_vazio_d1965`, a = 5,0, PavPlus só do lado +y): rigidez
b3 = min(0,50; 0,5·(0,485 + 0,455)/2) = 0,235; flexão b3 = 0,1·5,0 = 0,50.

D-2323 (fechada): o «a» da mesa do apoio extremo com L do eixo EFETIVO desse apoio ao eixo do outro apoio. Obra-padrão:
V1 no P5 (0,60 ao longo da viga, h 0,50: eixo efetivo a mín(0,30; 0,15) = 0,15 da face) com L 4,85: Cobertura k = 3,
a = 2·3·4,85/12 = 2,425, BCs 0,15 + 0,2425 = 0,39; Piso 2 e Tipo k = 4, a = 3,233, BCs 0,47 (de eixo a eixo 0,40 e
0,48). Com as duas regras, 72 de 72 pontas extremas iguais ao RELGER (tools/bench/mesa_extremo_relger.py).
Conta à mão do caso abaixo (kN e m): P1 de −0,30 a 0,30 (extremo, eixo 0), P2 de 4,90 a 5,10 (eixo 5,00), h 0,50,
M(x) = 20·x·(5 − x) − 60·(1 − x/5), pontos de eixo a eixo (passo 5/12):
- M(0,41667) = 20·0,41667·4,58333 − 60·0,91667 = 38,194 − 55,000 = −16,81 < 0;
- M(0,83333) = 20·0,83333·4,16667 − 60·0,83333 = 69,444 − 50,000 = 19,44 > 0 → k = 2;
- de eixo a eixo: a = 2·2·5,00/12 = 1,66667; do eixo efetivo do P1 (0,30 − 0,15 = 0,15): L = 4,85, a = 2·2·4,85/12 =
  1,61667.
"""
from __future__ import annotations

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga
from test_mesa_nervura_meio_vazio_d1965 import PAVPLUS
from test_portico_espacial import _portico_simples, _secao

PASSO = 1.0 / 64.0


def _dims(criterio=None):
    proj, ed, _p1, _p2, v1 = _portico_simples()
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)],
                   espessura=0.35, nervura=el.NervuraLaje(PAVPLUS, 0.10, 0.0, 0.0))
    ed.pavimentos[1].lajes.append(laje)
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_flexao_sem_meio_vazio", criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    return dict(_secao(s, bv).dimensoes)


def test_flexao_com_o_decimo_do_vao_e_rigidez_com_o_meio_vazio():
    d = _dims()
    assert sorted((d["b_esq"], d["b_dir"])) == pytest.approx([0.0, 0.235])
    assert sorted((d["b_esq_flexao"], d["b_dir_flexao"])) == pytest.approx([0.0, 0.50])


def test_criterio_desligado_flexao_com_o_meio_vazio():
    d = _dims(0.0)
    assert sorted((d["b_esq"], d["b_dir"])) == pytest.approx([0.0, 0.235])
    assert "b_esq_flexao" not in d and "b_dir_flexao" not in d


def _m(x):
    return 20.0 * x * (5.0 - x) - 60.0 * (1.0 - x / 5.0)


def _caso():
    apoios = (ApoioViga("P1", PILAR, -0.3, 0.3), ApoioViga("P2", PILAR, 4.9, 5.1))
    ent = VigaEntrada("V1", "V1", 0.15, 0.50, 5.1, apoios, (VaoViga(1, 0.3, 4.9, apoios[0], apoios[1]),),
                      mesas=((-0.3, 5.1, 0.40, 0.10, 0.0, 0.0),))
    xs = [-0.3 + i * PASSO for i in range(int(round(5.4 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(_m(x) for x in xs), tuple(0.0 for _x in xs))
    return ent, EsforcoViga("V1", DIGITADO, (diag,)).envoltoria(ELU)


def test_a_do_eixo_efetivo_do_apoio_extremo():
    ent, env = _caso()
    assert _m(5 / 12) == pytest.approx(-16.806, abs=1e-3) and _m(10 / 12) == pytest.approx(19.444, abs=1e-3)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0]) == pytest.approx(5.0 / 3.0)
    assert dm.zona_negativa_extremo(ent, env, ent.apoios[0], h_a_efetivo=0.50) == pytest.approx(1.616667, abs=1e-6)
    a = dm.zona_negativa_extremo(ent, env, ent.apoios[0], h_a_efetivo=0.50)
    assert ent.mesa_apoio_extremo(ent.apoios[0], a)[0] == pytest.approx(0.161667, abs=1e-6)
