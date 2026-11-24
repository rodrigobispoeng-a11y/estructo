"""Revisão de otimização, item 4 (24/11/2026): a protensão usa o MESMO motor de vigas de `estructo/vigas`
(lição 51 do HANDOFF: um elemento, um motor). Guarda estrutural: as cópias do VigaCalc em
`estructo/protensao/vigacalc` (flexão, cortante, torção, ELS, parâmetros, arranjo, viga, furos) não voltam, e os
módulos da protensão importam os de `estructo/vigas`.

Oráculo de equivalência: os testes de oráculo trazidos do VigaCalc (`tests/protensao_vigacalc/`) e os da protendida
(`tests/test_protensao_*.py`) passam sem nenhuma mudança de valor esperado; o processamento das protendidas do caso
`_caso` (biapoiada 10 m e 14 m, contínua de 2 vãos) deu a mesma saída, campo a campo, antes e depois da troca.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

import estructo.protensao.vigacalc as vc
from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.protensao.vigacalc import protensao_passiva as ppas
from estructo.vigas import detalhamento, els, flexao, parametros

PASTA = Path(vc.__file__).parent


@pytest.mark.parametrize("modulo", ["flexao", "cortante", "torcao", "els", "parametros", "detalhamento", "viga",
                                    "furos"])
def test_copia_do_motor_nao_volta(modulo):
    assert not (PASTA / f"{modulo}.py").exists()
    assert importlib.util.find_spec(f"estructo.protensao.vigacalc.{modulo}") is None


def test_protensao_importa_o_motor_das_vigas():
    assert pc.fx is flexao and pc.pm is parametros
    assert ppas.fx is flexao and ppas.pm is parametros and ppas.dt is detalhamento and ppas.els is els
    assert pp.fx is flexao


def test_conversao_tf_do_app_num_ponto_so():
    """D2 do VigaCalc: 1 tf = 10 kN na entrada do app; o motor único não tem `kn_por_tf` (borda em kN, D-17)."""
    assert pc.KN_TF == 10.0 and pp.KN_TF is pc.KN_TF
    assert not hasattr(parametros.PADRAO, "kn_por_tf")
