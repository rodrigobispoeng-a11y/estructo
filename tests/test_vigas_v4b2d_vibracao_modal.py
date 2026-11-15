"""V.4b2d: vibração da viga (23.3) pela análise modal da grelha (S.10), no lugar da estimativa da D-292.

Oráculo independente (Blevins, *Formulas for Natural Frequency and Mode Shape*, 1979, tabela 8-1, apoiada–apoiada):
viga biapoiada de massa uniforme, f1 = π/(2L²)·√(EI/m). E = 2,5e7 kN/m², 20 × 50 (I = 2,0833e-3 m⁴), w = 10 kN/m
(m = 10/9,80665 = 1,0197 t/m), L = 4 m: f1 = 22,19 Hz > 1,2·4 = 4,8 Hz (escritórios): passa. Com E/1000:
f1 = 22,19/√1000 = 0,70 Hz, abaixo de 4,8 Hz: VIG-08.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo import avisos as av
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.vigas import central
from estructo.vigas import servico as sv

E, L, W = 2.5e7, 4.0, 10.0
I = 0.2 * 0.5 ** 3 / 12
F1 = math.pi / (2 * L ** 2) * math.sqrt(E * I / (W / 9.80665))


def _modal(e: float) -> ss.ResultadoModal:
    n = 8
    nos = [(L * k / n, 0.0, 0.0) for k in range(n + 1)]
    els = [nu.Elemento(k, k + 1, e=e, g=e / 2.4, a=0.1, iy=I, iz=0.5 * 0.2 ** 3 / 12, jt=1e-3, v_ref=(0.0, 0.0, 1.0),
                       q=(0.0, 0.0, -W)) for k in range(n)]
    pino = (False, False, True, True, False, False)
    prob = nu.Problema(nos, els, restricoes={0: pino, n: pino},
                       gl_ativos={k: (False, False, True, True, True, False) for k in range(n + 1)})
    r = nu.modos(prob, 3)
    return ss.ResultadoModal("h", "FREQ1", "grelha", r.metodo, r.frequencias, (), r.massa)


def test_oraculo_numerico():
    assert F1 == pytest.approx(22.19, abs=0.01)


def test_modal_passa_e_central_sem_aviso_de_estimativa():
    vib = sv.vibracao_modal(_modal(E))
    assert vib.modal and vib.governa == "análise modal"
    assert vib.f == pytest.approx(F1, rel=1e-3) and vib.ok and vib.avisos == ()
    r = central.ResultadoVigaEdificio("T1", "V1", None, erro="teste", vibracao=vib)
    lista = central.avisos_de_vigas(None, SimpleNamespace(pavimentos=[]), [r])
    assert not [a for a in lista if a.codigo == "VIG-08"]
    assert not any("análise modal" in a.mensagem and "estimativa" in a.mensagem for a in lista)


def test_modal_abaixo_do_limite_vira_erro():
    vib = sv.vibracao_modal(_modal(E / 1000))
    assert vib.f == pytest.approx(F1 / math.sqrt(1000), rel=1e-3) and not vib.ok
    assert any("análise modal do pavimento" in a and "4,80 Hz" in a for a in vib.avisos)
    r = central.ResultadoVigaEdificio("T1", "V1", None, erro="teste", vibracao=vib)
    [a] = [a for a in central.avisos_de_vigas(None, SimpleNamespace(pavimentos=[]), [r]) if a.codigo == "VIG-08"]
    assert a.gravidade == av.ERRO and "análise modal" in a.mensagem


def test_sem_modo_ou_caso_desconhecido():
    vazio = ss.ResultadoModal("h", "FREQ1", "grelha", "denso", (), (), 0.0)
    with pytest.raises(ValueError, match="nenhum|sem|não achou"):
        sv.vibracao_modal(vazio)
    with pytest.raises(ValueError, match="desconhecido"):
        sv.vibracao_modal(_modal(E), "boate")
