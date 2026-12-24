"""SE.3b: a fundação discretizada na base do pórtico, com os termos cruzados, e os esforços de volta às estacas."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from tests.test_portico_molas_dos_blocos_p12e6 import QUATRO, _avisos, _edificio

TRES = [(-0.8, -0.5), (0.8, -0.5), (0.0, 0.9)]


def _resolvido(*a, forca=(60.0, -35.0, -1000.0), torcao=0.0, **k):
    ed, _p, projeto = _edificio(*a, modelo=3, **k)
    s = portico.gerar(projeto, ed)
    topo = next(n for n in s.nos if abs(n.z - 3.0) < 1e-9)
    s = replace(s, cargas_nodais=(ct.CargaNodal("C", "V", topo.id, forca, (0.0, 0.0, torcao), ()),), casos=(ct.CasoAnalise("V", "ELS"),))
    return ed, projeto, s, ss.resolver_snapshot(s, "V"), topo


def test_carga_do_pilar_chega_ao_solo_pelas_estacas():
    """Pilar excêntrico de 3 m com força nas três direções no topo: a soma das forças do solo nos fustes é a carga, e os momentos no nó
    da base (força × altura) são os das cabeças das estacas."""
    ed, projeto, s, r, topo = _resolvido(TRES, excentricidade=0.25)
    [v] = s.vinculos
    assert v.acopladas and not any(v.restricoes[:5]) and "discretizada" in _avisos(s)[0]
    no = s.no(v.no)
    assert r.reacoes[v.no][:3] == pytest.approx((-60.0, 35.0, 1000.0), abs=1e-3)
    [estacas] = [x["V"] for x in mbl.esforcos_das_estacas(projeto, ed, s, {"V": r}).values()]
    sub = mbl.discretizada(projeto, ed, ed.pavimentos[0], ed.pavimentos[0].blocos[0], (no.x, no.y, no.z)).subestrutura
    solo, momento = np.zeros(3), np.zeros(3)
    for e, fuste in zip(sub.estacas, estacas):
        kh, kz = np.array([n.kh for n in e.fuste.nos]), np.array([n.kz for n in e.fuste.nos])
        for z, f in zip(fuste.z, np.stack((kh * fuste.ux, kh * fuste.uy, -kz * fuste.recalque), axis=1)):
            solo += f
            momento += np.cross((e.x - no.x, e.y - no.y, -0.60 - z - no.z), f)
    assert solo == pytest.approx((60.0, -35.0, -1000.0), abs=1e-3)
    # no nó da base: r × F do topo, 3 m acima, menos o que o RZ do critério leva
    assert momento[:2] == pytest.approx(np.cross((topo.x - no.x, topo.y - no.y, topo.z - no.z), (60.0, -35.0, -1000.0))[:2], abs=1e-2)


def test_deslocamento_do_no_igual_ao_da_fundacao_sozinha():
    """O nó da base anda o que a fundação sozinha anda com a carga do pilar, também com o módulo do concreto do pórtico trocado."""
    ed, projeto, s, r, topo = _resolvido(QUATRO)
    [v] = s.vinculos
    no = s.no(v.no)
    sub = mbl.discretizada(projeto, ed, ed.pavimentos[0], ed.pavimentos[0].blocos[0], (no.x, no.y, no.z)).subestrutura
    m = np.cross((topo.x - no.x, topo.y - no.y, topo.z - no.z), (60.0, -35.0, -1000.0))
    u = sub.deslocamentos([60.0, -35.0, -1000.0, *m])
    assert r.deslocamentos[v.no][:5] == pytest.approx(u[:5], rel=1e-4, abs=1e-8)
    outro = ss.resolver_snapshot(replace(s, materiais=tuple(replace(x, fator_e=0.5) for x in s.materiais), hash=""), "V")
    assert outro.deslocamentos[v.no][:5] == pytest.approx(u[:5], rel=1e-4, abs=1e-8)


def test_torcao_vai_as_estacas():
    """Mz = 50 kN·m no pilar sobre quatro estacas a ±0,5 m: o binário das forças do solo é o momento inteiro. Na estaca única, que não
    resiste à torção, o giro fica com a mola do critério."""
    ed, projeto, s, r, _topo = _resolvido(QUATRO, forca=(0.0, 0.0, -1000.0), torcao=50.0)
    [v] = s.vinculos
    [estacas] = [x["V"] for x in mbl.esforcos_das_estacas(projeto, ed, s, {"V": r}).values()]
    sub = mbl.discretizada(projeto, ed, ed.pavimentos[0], ed.pavimentos[0].blocos[0], (0.0, 0.0, 0.0)).subestrutura
    mz = 0.0
    for e, f in zip(sub.estacas, estacas):
        kh = np.array([n.kh for n in e.fuste.nos])
        mz += e.x * (kh @ f.uy) - e.y * (kh @ f.ux)
    assert mz == pytest.approx(50.0, abs=1e-3)
    ed, _p, projeto = _edificio([(0.0, 0.0)], modelo=3)
    [so] = portico.gerar(projeto, ed).vinculos
    ed, _p, projeto = _edificio([(0.0, 0.0)], modelo=0)
    [criterio] = portico.gerar(projeto, ed).vinculos
    assert dict(so.molas)["RZ"] == pytest.approx(dict(criterio.molas)["RZ"])


def test_informado_pelo_engenheiro_e_falta_de_sondagem():
    ed, (p,), projeto = _edificio(QUATRO, modelo=3)
    for campo in ("mola_base_horizontal", "mola_base_torcao"):
        setattr(p, campo, 777.0)
        s = portico.gerar(projeto, ed)
        assert not s.vinculos[0].acopladas and "informada" in _avisos(s)[0]
        setattr(p, campo, None)
    ed.pavimentos[0].blocos[0].estacas[0] = replace(ed.pavimentos[0].blocos[0].estacas[0], rigidez_axial=5e4)
    assert "axial informada" in _avisos(portico.gerar(projeto, ed))[0]
    ed, _p, projeto = _edificio(QUATRO, modelo=3, sondagem=False)
    s = portico.gerar(projeto, ed)
    assert not s.vinculos[0].acopladas and "sem sondagem" in _avisos(s)[0]


def test_vazio_nao_muda_o_hash():
    """O campo novo do vínculo só entra no texto do hash quando tem termo."""
    v = ct.Vinculo("V", "N", (True,) * 6, (), "", False, ())
    assert "acopladas" not in ct._canonico_direto(v)
    assert ct._canonico_direto(replace(v, acopladas=(("UX", "RY", 1.0),)))["acopladas"] == [["UX", "RY", 1.0]]
