"""D-3516 (VI.11g6): no Modelo VI, a barra de laje do pórtico guarda no plano do piso a inércia inteira h·b³/12; a redução da
laje fissurada (`inercia_lajes`, NBR 6118:2023 15.7.3) fica só na flexão da laje.

Medida (TQS V26.8, seções do FOR0004MSE.GRE da EST-OP-NUCLEO, laje de 14 cm em malha de 35 cm): I2 = 2,401·10⁻⁵ m⁴ =
0,3 · 0,35 · 0,14³/12 e I3 = 5,002·10⁻⁴ m⁴ = 0,14 · 0,35³/12, a inteira, também na barra com I2/40.

Oráculo à mão: a inércia do retângulo b × h (Beer e Johnston, *Estática*, 9.ª ed., cap. 9) com a largura e a altura da
própria seção, e a conta acima com os números do arquivo do TQS.
"""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import modelo_vi, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from test_pilar_nasce_laje_ip2 import _caso


def _lajes(valor=None):
    proj, ed, *_ = _caso()
    if valor is not None:
        proj.criterios.append(Criterio("portico_vi_laje_inercia_no_plano", valor, "edifício", ed.id))
    s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    sec = {x.id: x for x in s.secoes}
    barras = [b for b in s.barras if b.tipo == "grelha_laje"]
    assert barras
    return [(sec[b.secao_id], dict(b.modificadores)) for b in barras]


def test_oraculo_do_arquivo_do_tqs():
    assert 0.14 * 0.35 ** 3 / 12 == pytest.approx(5.002e-4, rel=1e-3)
    assert 0.3 * 0.35 * 0.14 ** 3 / 12 == pytest.approx(2.401e-5, rel=1e-3)


@pytest.mark.parametrize("conjunto", modelo_vi.CONJUNTOS)
def test_no_plano_a_inercia_inteira(conjunto):
    for sec, mods in _lajes():
        d = dict(sec.dimensoes)
        assert sec.iz * mods[conjunto][2] == pytest.approx(d["h"] * d["b"] ** 3 / 12)


def test_na_flexao_segue_a_reducao():
    for _sec, mods in _lajes():
        assert mods["ELU_vertical"][1] == pytest.approx(0.3 * mods["ELS"][1])


def test_desligado_reduz_tambem_no_plano():
    for _sec, mods in _lajes(0.0):
        assert mods["ELU_vertical"][2] == pytest.approx(0.3 * mods["ELS"][2])


def test_equilibrio_com_a_inercia_inteira():
    """Σ reações = − Σ cargas (Beer e Johnston, *Estática*, 9.ª ed., 4.1), dentro do resíduo relativo que o solver aceita
    (1e-6 da carga, `nucleo.RESIDUO_RELATIVO`, D-1443)."""
    proj, ed, *_ = _caso()
    s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    no = {(round(n.x, 6), round(n.y, 6), round(n.z, 6)): n.id for n in s.nos}
    cargas = ((no[3.0, 3.0, 6.0], (0.0, 0.0, -100.0)), (no[0.0, 0.0, 3.0], (7.0, -3.0, 0.0)))
    s = replace(s, casos=(ct.CasoAnalise("T", "ELU_vertical"),), cargas=(), cargas_concentradas=(),
                cargas_nodais=tuple(ct.CargaNodal(f"C{k}", "T", n, f, (0.0, 0.0, 0.0), ()) for k, (n, f) in enumerate(cargas)))
    soma = np.sum([v[:3] for v in ss.resolver_snapshot(s, "T").reacoes.values()], axis=0)
    assert soma == pytest.approx([-7.0, 3.0, 100.0], abs=1e-6 * 100.0)
