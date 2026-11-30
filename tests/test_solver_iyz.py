"""S.2b2b-3: seção com produto de inércia (Iyz ≠ 0) no pórtico espacial: eixos principais no núcleo, esforços de volta
aos eixos locais da barra.

Oráculo (flexão assimétrica, Boresi e Schmidt, *Advanced Mechanics of Materials*, 6.ª ed., cap. 7; conta no próprio
teste): com ε = −(y·v'' + z·w''), a energia de flexão é ½E∫(Iz v''² + 2 Iyz v'' w'' + Iy w''²) dx, então o balanço
de comprimento L sob carga uniforme q em y tem, no topo,
    [v, w] = q L⁴ / (8 E D) · [Iy, −Iyz],   D = Iy·Iz − Iyz²,
e os momentos na base são os da estática (qL²/2 em torno do z local, nada em torno do y local), seja qual for o Iyz.
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.analitico import portico
from test_solver_snapshot import E_POR, _com_carga_lateral, _pilar_isolado

IY, IZ, IYZ = 8.0e-3, 2.0e-3, 2.5e-3          # m⁴ (D = 1,6e-5 − 6,25e-6 = 9,75e-6)


def _com_iyz(s, iyz=IYZ):
    sec = s.secoes[0]
    return replace(s, secoes=(replace(sec, iy=IY, iz=IZ, iyz=iyz),))


def test_principais_conta_a_mao():
    teta, iy1, iz1 = ss.principais(IY, IZ, IYZ)
    assert math.tan(2 * teta) == pytest.approx(-2 * IYZ / (IY - IZ))
    media, raio = (IY + IZ) / 2, math.hypot((IY - IZ) / 2, IYZ)       # círculo de Mohr
    assert (iy1, iz1) == pytest.approx((media + raio, media - raio), rel=1e-12)
    c, s = math.cos(teta), math.sin(teta)
    assert (IY - IZ) / 2 * math.sin(2 * teta) + IYZ * math.cos(2 * teta) == pytest.approx(0.0, abs=1e-15)
    assert c * c + s * s == pytest.approx(1.0)


@pytest.mark.parametrize("sinal", [1.0, -1.0])
def test_balanco_flexao_assimetrica(sinal):
    q, L = 2.0, 3.0
    s = _com_iyz(_com_carga_lateral(_pilar_isolado(), (q, 0.0, 0.0)), sinal * IYZ)   # global X = y local
    assert ss.capacidades(s, "Lateral")[0] == []
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    d = IY * IZ - IYZ ** 2
    x, y, z = r.eixos[s.barras[0].id]
    assert y == pytest.approx((1.0, 0.0, 0.0)) and z == pytest.approx((0.0, 1.0, 0.0))  # eixos locais, não os principais
    u = r.deslocamentos[topo]
    assert u[0] == pytest.approx(q * L ** 4 * IY / (8 * E_POR * d), rel=1e-9)            # v (y local = X)
    assert u[1] == pytest.approx(-sinal * q * L ** 4 * IYZ / (8 * E_POR * d), rel=1e-9)   # w (z local = Y)
    f = r.esforcos[s.barras[0].id]                     # ponta i (base): forças e momentos nos eixos locais
    assert f[1] == pytest.approx(-q * L, rel=1e-9) and f[2] == pytest.approx(0.0, abs=1e-9)
    assert abs(f[5]) == pytest.approx(q * L ** 2 / 2, rel=1e-9)
    assert f[4] == pytest.approx(0.0, abs=1e-9)


def test_sem_iyz_fica_igual():
    q = 2.0
    s = _com_iyz(_com_carga_lateral(_pilar_isolado(), (q, 0.0, 0.0)), 0.0)
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    assert r.deslocamentos[topo][0] == pytest.approx(q * 3.0 ** 4 / (8 * E_POR * IZ), rel=1e-9)
    assert r.deslocamentos[topo][1] == pytest.approx(0.0, abs=1e-15)


def test_liberacao_so_em_y_bloqueia():
    s = _com_iyz(_com_carga_lateral(_pilar_isolado(), (2.0, 0.0, 0.0)))
    b = s.barras[0]
    s = replace(s, barras=(replace(b, liberacoes_j=(False, False, False, False, True, False)),))
    with pytest.raises(ss.Bloqueado, match="S2-SECAO-IYZ"):
        ss.resolver_snapshot(s, "Lateral")


def test_pilar_em_l_do_gerador_resolve():
    """Pilar em L (K.2e3) do gerador: Iyz ≠ 0 nos eixos locais. Resolve e respeita o equilíbrio (reação = q·L em X)."""
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, forma="Poligonal", nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id,
                 vinculo="Elástico contínuo")
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.poligono = [(0.0, 0.0), (0.60, 0.0), (0.60, 0.20), (0.20, 0.20), (0.20, 0.60), (0.0, 0.60)]
    ed.pilares.append(p)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert abs(s.secoes[0].iyz) > 1e-6
    s = _com_carga_lateral(s, (2.0, 0.0, 0.0))
    r = ss.resolver_snapshot(s, "Lateral")
    base = next(n.id for n in s.nos if abs(n.z) < 1e-9)
    assert r.reacoes[base][0] == pytest.approx(-6.0, rel=1e-9)
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    assert r.deslocamentos[topo][0] > 0 and abs(r.deslocamentos[topo][1]) > 1e-9   # flete também para fora do plano


@pytest.mark.parametrize("modificadores_diferentes", [False, True])
def test_viga_t_de_borda_flete_nos_eixos_locais(modificadores_diferentes):
    """D-385 (hipótese adotada, a conferir no CT-C): na seção T de viga (mesa da laje ao lado, D-53) o Iyz não entra;
    a flexão fica nos eixos locais, com ou sem o multiplicador do diafragma em Iz. Oráculo: o mesmo balanço sem Iyz,
    v = q L⁴ / (8 E Iz·fIz) no plano da carga e w = 0 fora dele, com aviso S2-SECAO-IYZ-T."""
    q, L = 2.0, 3.0
    s = _com_iyz(_com_carga_lateral(_pilar_isolado(), (q, 0.0, 0.0)))
    s = replace(s, secoes=(replace(s.secoes[0], forma="T"),))
    fiz = 1.0
    if modificadores_diferentes:                      # o diafragma multiplica só o Iz (P16)
        fiz = 10.0
        b = s.barras[0]
        mods = tuple((c, (m[0], m[1], m[2] * fiz, m[3])) for c, m in b.modificadores)
        s = replace(s, barras=(replace(b, modificadores=mods),))
    erros, avisos = ss.capacidades(s, "Lateral")
    assert erros == [] and "S2-SECAO-IYZ-T" in {d.codigo for d in avisos}
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    f_iz = dict(s.barras[0].modificadores)[next(iter(dict(s.barras[0].modificadores)))][2]
    assert r.deslocamentos[topo][0] == pytest.approx(q * L ** 4 / (8 * E_POR * IZ * f_iz), rel=1e-9)
    assert r.deslocamentos[topo][1] == pytest.approx(0.0, abs=1e-15)


def test_modificadores_diferentes_bloqueiam():
    s = _com_iyz(_com_carga_lateral(_pilar_isolado(), (2.0, 0.0, 0.0)))
    b = s.barras[0]
    mods = tuple((c, (m[0], m[1], m[2] * 0.5, m[3])) for c, m in b.modificadores)
    s = replace(s, barras=(replace(b, modificadores=mods),))
    with pytest.raises(ss.Bloqueado, match="S2-SECAO-IYZ"):
        ss.resolver_snapshot(s, "Lateral")
