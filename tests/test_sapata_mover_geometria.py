"""16/12/2026 (Eng. Rodrigo: «mover uma sapata ainda causa um bug na geometria da sapata»): a sapata movida sem o pilar
que nasce nela desenhava a plataforma invertida, ligada à base por uma diagonal.

Caso à mão (o mesmo do `test_sapata_p6i3a`): pilar P1 40 × 40 em (5; 2); S1 isolada 2,00 × 2,00 sob ele (local
u, v ∈ [−1; 1]), h1 = 0,60, h0 = 0,25, folga 0,05.
- S1 movida (0,5; 0): origem (5,5; 2); o pilar fica em u ∈ [−0,7; −0,3], v ∈ [−0,2; 0,2], ainda dentro da base.
  Plataforma = pilar ± folga limitada à base = (−0,75; −0,25; −0,25; 0,25).
- S1 movida (0,9; 0): pilar em u ∈ [−1,1; −0,7], sai 0,10 da base → a S1 se solta do P1 (cartão do Eng. Rodrigo,
  16/12, «Mover e soltar do pilar») e guarda a plataforma que tinha, (−0,25; 0,25; −0,25; 0,25) local: a forma não muda.
- S1 movida (−3; −2) (a captura): idem; movida de volta (3; 2), volta a ser do P1.
- Obra antiga com a origem já longe do pilar: a plataforma não sai invertida: None (prisma reto, sem as quinas).
- Pilar em u ∈ [0,9; 1,3] (meio dentro): plataforma (0,85; 1,00; −0,25; 0,25), ordenada.
"""
import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import sapatas as sp
from tests.test_sapata_p6i3a import _caso


def _mover(ed, ids, dx, dy):
    dif = cm.mover(ed, ids, dx, dy)
    cm.aplicar(ed, dif)
    return dif


def _sapata(ed, fund):
    return next(s for s in fund.sapatas if s.nome == "S1")


def test_mover_sapata_dentro_da_base_fica_excentrica_e_integra():
    ed, fund, s = _caso()
    _mover(ed, [s.id], 0.5, 0.0)
    s = _sapata(ed, fund)
    assert s.origem == pytest.approx((5.5, 2.0))
    u0, u1, v0, v1 = sp.plataforma(ed, fund.id, s)
    assert (u0, u1, v0, v1) == pytest.approx((-0.75, -0.25, -0.25, 0.25))
    assert u0 < u1 and v0 < v1


@pytest.mark.parametrize("dx, dy", [(0.9, 0.0), (-3.0, -2.0), (0.0, 1.5)])
def test_mover_sapata_para_longe_solta_do_pilar_e_mantem_a_forma(dx, dy):
    from estructo.modelo import AVISO
    ed, fund, s = _caso()
    _mover(ed, [s.id], dx, dy)
    s = _sapata(ed, fund)
    assert s.pilares == [] and s.origem == pytest.approx((5.0 + dx, 2.0 + dy))
    assert sp.plataforma(ed, fund.id, s) == pytest.approx((-0.25, 0.25, -0.25, 0.25))
    vert, tris, ares = sp.malha_da_sapata(ed, fund.id, s, 0.0)
    assert len(vert) == 12                                        # continua chanfrada
    avisos = [p for p in sp.validar_sapata(s, "s", ed, fund) if p.severidade == AVISO]
    assert any("sem pilar" in p.mensagem for p in avisos)


def test_sapata_solta_volta_ao_pilar_quando_movida_de_volta():
    ed, fund, s = _caso()
    dif = _mover(ed, [s.id], -3.0, -2.0)
    assert _sapata(ed, fund).pilares == []
    _mover(ed, [s.id], 3.0, 2.0)
    s = _sapata(ed, fund)
    assert s.pilares == ["P1"] and s.plataforma_solta is None
    assert sp.plataforma(ed, fund.id, s) == pytest.approx((-0.25, 0.25, -0.25, 0.25))
    assert dif is not None


def test_desfazer_o_mover_devolve_o_pilar():
    ed, fund, s = _caso()
    dif = _mover(ed, [s.id], -3.0, -2.0)
    cm.reverter(ed, dif)
    s = _sapata(ed, fund)
    assert s.pilares == ["P1"] and s.plataforma_solta is None and s.origem == pytest.approx((5.0, 2.0))


def test_mover_o_pilar_sozinho_para_fora_da_base_solta_a_sapata():
    ed, fund, s = _caso()
    _mover(ed, ["P1"], 0.3, 0.0)                                  # dentro: a sapata fica excêntrica
    assert sp.plataforma(ed, fund.id, _sapata(ed, fund)) == pytest.approx((0.05, 0.55, -0.25, 0.25))
    _mover(ed, ["P1"], 2.0, 0.0)
    s = _sapata(ed, fund)
    assert s.pilares == [] and sp.plataforma(ed, fund.id, s) == pytest.approx((0.05, 0.55, -0.25, 0.25))


def test_mover_sapata_e_pilar_juntos_mantem_a_plataforma_centrada():
    ed, fund, s = _caso()
    _mover(ed, [s.id, "P1"], -3.0, -2.0)
    s = _sapata(ed, fund)
    assert s.origem == pytest.approx((2.0, 0.0))
    assert sp.plataforma(ed, fund.id, s) == pytest.approx((-0.25, 0.25, -0.25, 0.25))
    vert, tris, ares = sp.malha_da_sapata(ed, fund.id, s, 0.0)
    assert len(vert) == 12
    plat = [(round(x, 9), round(y, 9)) for x, y, z in vert[8:]]
    assert sorted(plat) == [(1.75, -0.25), (1.75, 0.25), (2.25, -0.25), (2.25, 0.25)]


def test_plataforma_nunca_invertida_com_o_pilar_fora_da_base():
    """Obra gravada antes da correção: a origem já longe do pilar. Sem plataforma (prisma reto), nunca a diagonal."""
    from estructo.planta import figuras_da_planta
    ed, fund, s = _caso()
    s.origem = (2.0, 0.0)                                         # pilar em u ∈ [2,8; 3,2]: todo fora
    assert sp.plataforma(ed, fund.id, s) is None
    (f,) = [x for x in figuras_da_planta(ed, fund.id) if x.elemento_id == s.id]
    assert len(f.arestas) == 0
    # ainda ligada ao pilar (só conta o pilar que DEIXA de ser coberto): pode voltar para debaixo dele
    _mover(ed, [s.id], 3.0, 2.0)
    assert _sapata(ed, fund).pilares == ["P1"]
    assert sp.plataforma(ed, fund.id, _sapata(ed, fund)) == pytest.approx((-0.25, 0.25, -0.25, 0.25))


def test_plataforma_com_o_pilar_meio_dentro_fica_ordenada():
    ed, fund, s = _caso()
    s.origem = (3.9, 2.0)                                         # pilar em u ∈ [0,9; 1,3]
    assert sp.plataforma(ed, fund.id, s) == pytest.approx((0.85, 1.0, -0.25, 0.25))


def test_copiar_a_sapata_sozinha_nao_leva_o_pilar_e_fica_reta():
    ed, fund, s = _caso()
    dif = cm.copiar(ed, [s.id], -3.0, -2.0)
    cm.aplicar(ed, dif)
    (copia,) = [x for x in fund.sapatas if x.id != s.id]
    assert copia.pilares == [] and sp.plataforma(ed, fund.id, copia) is None
    assert sp.plataforma(ed, fund.id, _sapata(ed, fund)) == pytest.approx((-0.25, 0.25, -0.25, 0.25))
