"""VI.11z34 (D-2362): o negativo do apoio interno sai, de cada lado, com o aℓ do vão daquele lado (18.3.2.3.1: cada
ponto do diagrama anda o aℓ do próprio trecho), não com o maior aℓ dos dois vãos.

Caso: o de `test_vigas_v6_armacao.test_dois_vaos_negativo_longo_e_curto_e_dez_phi_no_apoio_interno` (q = 24 kN/m,
L = 5 m, Mapoio = −qL²/8), com o aℓ do vão 2 trocado por um maior (o do vão 1 + 15 cm). Oráculo à mão: as pontas das
longas em x0 − aℓ1 − ℓb e 2L − x0 + aℓ2 + ℓb, com x0 = 2·RA/q = 3L/4 (M = 0 do vão 1) e ℓb de má aderência
(φ12,5; 9.3.1, 9.4.2.4). Antes (o maior aℓ dos dois lados) a da esquerda ia a x0 − aℓ2 − ℓb, 15 cm mais longa.
"""
from __future__ import annotations

from dataclasses import replace

import pytest
from test_vigas_v6_armacao import _dois_vaos, _lb, _par, _sem_abertura_do_vibrador, _viga  # noqa: F401

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

PHI = 12.5


def test_cada_lado_do_apoio_com_o_al_do_proprio_vao():
    q, L = 24.0, 5.0
    res = dm.dimensionar_viga(_viga([0.0, L, 2 * L]), EsforcoViga("V1", DIGITADO, (_dois_vaos(q, L),)), _par())
    al1 = next(t.a_l for t in res.cortante if t.vao == 1)
    al2 = al1 + 0.15
    res = replace(res, cortante=tuple(replace(t, a_l=al2) if t.vao == 2 else t for t in res.cortante))
    arm = am.armar_viga(res)
    longo = next(b for b in arm.barras if b.descricao == "negativo de P2 (longo)")
    lb = _lb(PHI, False) / 100
    x0 = 2 * (3 * q * L / 8) / q
    assert longo.s0 == pytest.approx(x0 - al1 - lb, abs=1e-4)
    assert longo.s1 == pytest.approx(2 * L - x0 + al2 + lb, abs=1e-4)
    curto = next(b for b in arm.barras if b.descricao == "negativo de P2 (curto)")
    assert (curto.s1 - L) - (L - curto.s0) == pytest.approx(al2 - al1, abs=1e-4)   # diagrama simétrico
    assert any("(esq.)" in c[2] and "(dir.)" in c[2] for c in arm.comprimentos if "P2 (longo)" in c[0])
