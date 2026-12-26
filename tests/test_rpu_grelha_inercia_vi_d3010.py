"""D-3010 (VI.11b2c11, OBRA-7): no Modelo VI as RPUs tiram os momentos e o hiperestático da grelha com a inércia da análise
global (NBR 6118:2023, 15.7.3: lajes 0,3·Ic, vigas 0,4·Ic) e as molas dos pilares inteiras, como o FOR<nnnn>M.GRE do TQS.

Oráculo (à mão, método das forças; barra de vão L com uma mola de giro k em cada ponta):
- carga distribuída q: giro da ponta isostática qL³/(24EI); M do apoio reduz ML/(2EI) e deforma a mola M/k, logo
  M = (qL²/12)/(1 + 2EI/(kL));
- P·e constante: giro isostático P·e·L/(2EI), logo o hiperestático vale P·e/(1 + 2EI/(kL)).
Com EI × 0,3 e a mesma mola, o apoio fica relativamente mais rígido e os dois crescem."""
from __future__ import annotations

import math
import pickle

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl
from estructo.vigas import processamento as vp

L, I, Q, PE, KI = 6.0, 1e-3, 5.0, 20.0, 4e-4        # m, m⁴, kN/m, kN·m; mola = E·KI (kN·m/rad)


def _org(ident, tipo="barra"):
    return (ct.OrigemAnalitica(ident, 1, tipo, None, 1, 1, "teste"),)


def _barra_com_molas(tipo):
    nos = tuple(ct.NoAnalitico(n, x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(n)) for n, x in (("A", 0.0), ("B", L)))
    barra = ct.BarraAnalitica("B1", tipo, "A", "B", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6, (False,) * 6,
                              None, None, None, None, (("grelha", (1.0, 1.0, 1.0, 1.0)),), "", _org("L1"))
    mola = ct.MolaLigacao("teste", 1.0, 1.0, coeficientes=(("RY", "RY", KI),), material_id="M")
    vinc = tuple(ct.Vinculo("V" + n, n, (True, True, True, True, False, True), (), "", False, _org(n), mola) for n in "AB")
    return ct.com_hash(ct.AnalysisSnapshot(
        ct.VERSAO_ESQUEMA, 1, "h", "VI", "teste", (), nos, (barra,),
        (ct.SecaoAnalitica("S", "Retangular", 0.1, I, I, 0.0, 0.0, I, False, ()),), (ct.MaterialAnalitico("M", 40.0),), (),
        vinc, (ct.ConjuntoRigidez("grelha", "teste"),), (), casos=(ct.CasoAnalise("PP", "grelha"), ct.CasoAnalise(hp.CASO, "grelha")),
        cargas=(ct.CargaBarra("Q1", "PP", "B1", (0.0, 0.0, -Q), _org("Q1")),),
        engastamentos=(ct.EngastamentoBarra("E1", hp.CASO, "B1", (0.0, PE, 0.0), _org("E1")),)))


def _apoio(proc, caso):
    return abs(proc.resultados[caso].reacoes["A"][4])


@pytest.mark.parametrize("tipo,fator", [("grelha_laje", 0.3), ("grelha_viga", 0.4)])
def test_momento_e_hiperestatico_pela_inercia_reduzida(tipo, fator):
    snap = _barra_com_molas(tipo)
    proc = vp.ProcessamentoGrelha("P", snap, {c.id: grelha.resolvido(snap, c.id) for c in snap.casos}, [],
                                  inercia_rpus=(0.3, 0.4, {}))
    das_rpus = vp.grelha_das_rpus(proc)
    for p, f in ((proc, 1.0), (das_rpus, fator)):
        alivio = 1.0 + 2.0 * f * I / (KI * L)                     # o E da barra e o da mola é o mesmo
        assert _apoio(p, "PP") == pytest.approx(Q * L * L / 12.0 / alivio, rel=1e-6)
        assert _apoio(p, hp.CASO) == pytest.approx(PE / alivio, rel=1e-6)
    assert vp.grelha_das_rpus(proc) is das_rpus                      # resolvida uma vez
    assert proc.snapshot is snap                                    # flechas e fissuração seguem com a inércia inteira
    copia = pickle.loads(pickle.dumps(proc))
    assert "_das_rpus" not in copia.__dict__ and copia.inercia_rpus == (0.3, 0.4, {})


def test_reducao_por_laje_do_radier():
    snap = _barra_com_molas("grelha_laje")
    proc = vp.ProcessamentoGrelha("P", snap, {c.id: ss.resolver_snapshot(snap, c.id) for c in snap.casos}, [],
                                  inercia_rpus=(0.3, 0.4, {"L1": 1.0}))
    assert _apoio(vp.grelha_das_rpus(proc), "PP") == pytest.approx(_apoio(proc, "PP"), rel=1e-9)


def test_so_no_modelo_vi_com_rpu_e_o_criterio():
    from estructo.modelo import Criterio
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes and any(len(v.pontos) == 2 for v in p.vigas))
    ed.modelo_estrutural = "VI"
    assert vp.inercia_das_rpus(proj, ed, pav) is None                 # sem RPU
    viga = max((v for v in pav.vigas if len(v.pontos) == 2), key=lambda v: math.dist(*v.pontos))
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU 1", pontos=list(viga.pontos), largura=0.3))
    assert vp.inercia_das_rpus(proj, ed, pav) == (0.3, 0.4, {})
    ed.modelo_estrutural = "IV"
    assert vp.inercia_das_rpus(proj, ed, pav) is None
    ed.modelo_estrutural = "VI"
    proj.criterios.append(Criterio("lajes_prot_grelha_inercia_vi", "Não", "edifício", ed.id))
    assert vp.inercia_das_rpus(proj, ed, pav) is None
