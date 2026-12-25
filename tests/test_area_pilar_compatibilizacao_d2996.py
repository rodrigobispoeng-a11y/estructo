"""D-2996 (VI.11h2): o pilar de compatibilização entra no pórtico com a área × 0,1 (CRITPOR do TQS), inércias inteiras.

Oráculo, à mão: pilares 20 × 20, A = 0,04 m². O P3, de compatibilização, fica com 0,004 m² nos casos horizontais e nos de
serviço, e com 0,004 × MULAXI (3) = 0,012 m² nas verticais. No TQS: no FOR0001.RSX da OBRA-3 a barra de um pilar 14 × 26
desses dá N·L/Δ = 107.500 tf nos casos com a área × 10 = 2,952·10⁶ tf/m² × 0,14 × 0,26 / 10 m² × 10 (com a área inteira
seriam 1.074.500 tf).
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico, vtn
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.tqs.criterios_pasta import ler_criterios_modelo
from test_pilar_nascendo_carga import _pilar

CHAVE = "portico_area_pilar_compatibilizacao"


def _gerar(*crit, modelo=None, lados=(0.20, 0.20), **p3):
    ed = Edificio("Compat", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    ps = [_pilar(ed, "P1", 0.0, 0.0, fund, fund), _pilar(ed, "P2", 6.0, 0.0, fund, fund),
          _pilar(ed, "P3", 3.0, 0.0, fund, fund, trabalho="Compatibilização", **p3)]
    for lance in ps[2].lances:
        lance.b, lance.h = lados
    if modelo:
        ed.modelo_estrutural = modelo
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    crit = [("portico_mulaxi", 3.0), *crit]
    proj = Projeto(edificios=[ed], criterios=[Criterio(c, v, "edifício", ed.id) for c, v in crit])
    return portico.gerar(proj, ed), ps


def _mods(s, pilar):
    (b,) = [b for b in s.barras if b.origem[0].motivo == "lance_pilar" and b.origem[0].elemento_id == pilar.id]
    return dict(b.modificadores), b


def test_area_vezes_um_decimo_e_inercias_inteiras():
    s, (p1, _p2, p3) = _gerar(("portico_vtn", 0.0))
    comum, compat = _mods(s, p1)[0], _mods(s, p3)[0]
    assert [comum[c][0] for c in ("ELS", "ELU_horizontal", "ELU_vertical")] == pytest.approx([1.0, 1.0, 3.0])
    assert [compat[c][0] for c in ("ELS", "ELU_horizontal", "ELU_vertical")] == pytest.approx([0.1, 0.1, 0.3])
    for c in comum:
        assert compat[c][1:] == pytest.approx(comum[c][1:])


def test_encurtamento_do_lance():
    """1.000 kN no topo do P3, sozinho: Δ = N·L/(E·0,012) nas verticais."""
    s, ps = _gerar(("portico_vtn", 0.0))
    _m, b = _mods(s, ps[2])
    base, topo = sorted((s.no(b.no_i), s.no(b.no_j)), key=lambda n: n.z)
    o = (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)
    so = replace(s, barras=(b,), nos=(base, topo), vinculos=tuple(v for v in s.vinculos if v.no == base.id),
                 diafragmas=(), casos=(ct.CasoAnalise("V", "ELU_vertical"),),
                 cargas_nodais=(ct.CargaNodal("F", "V", topo.id, (0.0, 0.0, -1000.0), (0.0, 0.0, 0.0), o),))
    r = ss.resolver_snapshot(ct.com_hash(so), "V")
    mat = next(m for m in s.materiais if m.id == b.material_id)
    # NBR 6118:2023, 8.2.8: Ecs = αi·5600·√fck (granito, fck ≤ 50 MPa), αi = 0,8 + 0,2·fck/80
    e = mat.fator_e * (0.8 + 0.2 * mat.fck / 80.0) * 5600.0 * mat.fck ** 0.5 * 1000.0
    assert r.deslocamentos[topo.id][2] - r.deslocamentos[base.id][2] == pytest.approx(
        -1000.0 * (topo.z - base.z) / (e * 0.04 * 0.1 * 3.0), rel=1e-6)


def test_vtn_e_hiperestatico_guardam_o_decimo():
    s, (p1, _p2, p3) = _gerar(("portico_vtn", 1.0), ("portico_transicao_multiplicador", 10.0))
    assert (_mods(s, p1)[0]["ELU_vertical"][0], _mods(s, p3)[0]["ELU_vertical"][0]) == pytest.approx((10.0, 1.0))
    v, h = vtn.portico_vtn(s), vtn.portico_sem_mulaxi(s)
    assert (_mods(v, p1)[0]["ELU_vertical"][0], _mods(v, p3)[0]["ELU_vertical"][0]) == pytest.approx((3.0, 0.3))
    assert (_mods(h, p1)[0]["ELU_vertical"][0], _mods(h, p3)[0]["ELU_vertical"][0]) == pytest.approx((1.0, 0.1))


def test_criterio_um_volta_a_area_inteira():
    s, (p1, _p2, p3) = _gerar((CHAVE, 1.0))
    assert _mods(s, p3)[0] == _mods(s, p1)[0]


def test_le_o_valor_do_critpor(tmp_path):
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "CRITPOR.DAT").write_bytes(
        "   0.200000         Multipl de área p/pilares de compatibilização\r\n".encode("cp1252"))
    assert ler_criterios_modelo(tmp_path).valores[CHAVE][0] == pytest.approx(0.2)


@pytest.mark.parametrize("modelo, opcao, area", [("VI", "Inércia à torção aproximada", 1.0),
                                                 ("IV", "Inércia à torção aproximada", 0.1),
                                                 ("IV", "Discretizado", 1.0)])
def test_parede_em_faixas_ou_laminas_fica_com_a_area_inteira(modelo, opcao, area):
    """P3 20 × 150: só a barra única recebe o fator, e o aviso só fala dele quando foi aplicado."""
    s, (_p1, _p2, p3) = _gerar(("portico_vtn", 0.0), modelo=modelo, lados=(0.20, 1.50), pilar_parede=opcao)
    lances = [b for b in s.barras if b.origem[0].elemento_id == p3.id and b.origem[0].motivo == "lance_pilar"]
    assert lances
    for b in lances:
        assert dict(b.modificadores)["ELS"][0] == pytest.approx(area)
    (aviso,) = [d.mensagem for d in s.diagnosticos if d.codigo == "K2-TRABALHO"]
    assert ("área × 0,1" in aviso) == (area < 1.0)
