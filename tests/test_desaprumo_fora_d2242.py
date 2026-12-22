"""AT.3 (D-2242, decisão do Eng. Rodrigo em 13/12/2026, «Como o TQS: sem desaprumo»): o TQS V26 não aplica o
desaprumo no pórtico (CARRPOR.DAT, caso DESA com «Número de casos» = 0, nos critérios de fábrica e nas obras do
escritório); só mostra o momento de desaprumo (Mig) no PORALF. O padrão do Estructo passa a ser esse; o critério
`desaprumo_no_portico` = 1 volta à aplicação pela norma (11.3.3.4.1, regra de 30 %).

Oráculo (o mesmo de `test_desaprumo_regra_30`): Mig = θ1·Σ(−Fz)·(z − z0) com θ1 = 1/(100·√H) sem o mínimo, H = 6 m,
pela soma das cargas verticais do pórtico. Sem vento (V0 = 0), pela norma entraria só o desaprumo, com θ1,mín.
"""
import math
import re

import pytest
from test_desaprumo_regra_30 import _modelo, _soma_vz

from estructo.analitico import cargas, portico
from estructo.analitico import vento as vt
from estructo.modelo import Criterio


def _rodar(no_portico=None):
    proj, ed = _modelo()
    ed.vento.v0 = 0.0
    ed.vento.casos = []
    if no_portico is not None:
        proj.criterios.append(Criterio("desaprumo_no_portico", no_portico, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, avisos = vt.acoes_horizontais(proj, ed, snap)
    return snap, s, avisos


def test_padrao_como_o_tqs_sem_desaprumo_e_com_o_mig_no_aviso():
    snap, s, avisos = _rodar()
    assert not any(k.id.startswith("Desaprumo") for k in s.casos)
    assert len(s.cargas_nodais) == len(snap.cargas_nodais)
    aviso = next(a for a in avisos if a.startswith("DESAPRUMO-FORA"))
    soma, _z0 = _soma_vz(snap)
    mig = soma / (100 * math.sqrt(6.0))
    valores = [float(v) for v in re.findall(r"°\s(-?[\d.]+)", aviso)]
    assert len(valores) == 4 and valores[0] == pytest.approx(mig, abs=0.06)


def test_pela_norma_com_o_criterio():
    _snap, s, avisos = _rodar(1.0)
    ids = {k.id for k in s.casos}
    assert {"Desaprumo 0°", "Desaprumo 90°", "Desaprumo 180°", "Desaprumo 270°"} <= ids
    assert not any(a.startswith("DESAPRUMO-FORA") for a in avisos)
