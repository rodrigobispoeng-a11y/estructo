"""S.2b2b-4: molas G7 (apoio da viga no pilar) e do centroide com o G11 desligado, pela fórmula que o TQS V22 grava
no .GRE (deduzida dos arquivos do Mod-Padrão na pasta privada; hipótese medida, D-183; o CT-D1 confirma).

Conta à mão (C30 granito: Eci = 5600·√30, αi = 0,8 + 0,2·30/80 = 0,875, Ecs = αi·Eci, NBR 6118:2023 8.2.8):
- pilar P1 de b = 0,20 (em X) × h = 0,40 (em Y), lance de baixo L = 3,00 m e nenhum acima;
- V1 (em X): d = 0,20; giro em torno do eixo da viga (X): 4·E·(b·h³/12)·(1/L)/4; flexão da viga (giro em torno de Y):
  4·E·(1,0·bw)·d³/12·(1/L)/4, bw = 0,20; Z: E·b·h/L;
- V3 (em Y): d = 0,40; giro em torno de Y: 4·E·(h·b³/12)/L/4; flexão (giro em torno de X): 4·E·bw·d³/12/L/4.
"""
import math

import numpy as np
import pytest

from estructo.analitico import cargas, grelha
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar, _pilar

pytestmark = pytest.mark.usefixtures("pp_viga_pelo_volume_antes_d2329", "vigas_sem_trecho_rigido")    # D-1078: barra da viga no nó do pilar

ECS = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1000      # kN/m²


def _molas(s, v):
    """Rigidezes (kN/m e kN·m/rad) do vínculo pelo adaptador do solver."""
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    return {(a, b): e * k for a, b, k in v.mola_regra.coeficientes}


def _vinculo(s, x, y, viga_x):
    """Vínculo do apoio da viga em X (viga_x) ou em Y junto ao pilar em (x, y)."""
    for v in s.vinculos:
        n = s.no(v.no)
        if math.hypot(n.x - x, n.y - y) < 0.3:
            barras = [b for b in s.barras if b.tipo == "grelha_viga" and v.no in (b.no_i, b.no_j)]
            a, c = s.no(barras[0].no_i), s.no(barras[0].no_j)
            if (abs(c.y - a.y) < 1e-5) == viga_x:
                return v
    raise AssertionError("vínculo não achado")


def test_g7_pilar_retangular_conta_a_mao():
    proj, ed, cob, _laje = _caso(plastifica=False)
    p1 = ed.pilares[0]
    for lc in p1.lances:
        lc.b, lc.h = 0.20, 0.40
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    L, bw = 3.0, 0.20
    k1 = _molas(s, _vinculo(s, 0.0, 0.0, True))       # V1 em X
    assert k1[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / L / 4, rel=1e-9)
    assert k1[("RY", "RY")] == pytest.approx(4 * ECS * (1.0 * bw) * 0.20 ** 3 / 12 / L / 4, rel=1e-9)
    assert k1[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / L, rel=1e-9)
    assert ("RX", "RY") not in k1                       # viga em X: sem acoplamento
    k3 = _molas(s, _vinculo(s, 0.0, 0.0, False))      # V3 em Y
    assert k3[("RY", "RY")] == pytest.approx(4 * ECS * (0.40 * 0.20 ** 3 / 12) / L / 4, rel=1e-9)
    assert k3[("RX", "RX")] == pytest.approx(4 * ECS * (1.0 * bw) * 0.40 ** 3 / 12 / L / 4, rel=1e-9)


def test_g7_soma_lance_de_baixo_e_de_cima():
    """Planta intermediária: Σ(1/L) = 1/3,00 + 1/2,50; Z só com o lance de baixo."""
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 2.5, "Tipo"),
                                                  Pavimento("Cobertura", 5.5, 2.5, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, _cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, tipo)
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = grelha.gerar(proj, ed, tipo.id)
    assert s.erros == []
    k = _molas(s, _vinculo(s, 0.0, 0.0, True))
    soma = 1 / 3.0 + 1 / 2.5
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * 0.20 ** 3 / 12 * soma / 4, rel=1e-9)
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 ** 4 / 12) * soma / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.04 / 3.0, rel=1e-9)


def test_g7_redmol_e_lepmol_dos_criterios():
    """LEPMOL 1,5 e REDMOL 2 dos critérios. P1 20 × 20 e viga de 0,20: LEPMOL·bw = 0,30 passa da largura do pilar, e
    o TQS limita Leqv = mín(LEPMOL·bw; Lapo) = 0,20 (CT-D1-0, GREFOR.LST, D-183); no P1 alargado para 0,40 em Y o
    limite sai e vale 0,30."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("grelha_lepmol", 1.5, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_redmol", 2.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    k = _molas(s, _vinculo(s, 0.0, 0.0, True))
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * 0.20 ** 3 / 12 / 3.0 / 2.0, rel=1e-9)
    for lc in ed.pilares[0].lances:
        lc.b, lc.h = 0.20, 0.40
    s = _gerar(proj, ed, cob)
    k = _molas(s, _vinculo(s, 0.0, 0.0, True))       # V1 em X: largura do pilar no apoio = 0,40 (em Y)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * (1.5 * 0.20) * 0.20 ** 3 / 12 / 3.0 / 2.0, rel=1e-9)
    k = _molas(s, _vinculo(s, 0.0, 0.0, False))      # V3 em Y: largura 0,20 < 0,30
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * 0.20 * 0.40 ** 3 / 12 / 3.0 / 2.0, rel=1e-9)


def test_grelha_padrao_resolve_com_equilibrio_e_lei_da_mola():
    """Critérios padrão (G7 ligado): resolve, com aviso de hipótese medida; Σ reações = carga (26,22 + 30,50 kN, conta
    em test_grelha_apoio_pilar_s2b2b) e, em cada apoio, R = −k·u em Z."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    r = ss.resolver_snapshot(g, "PP")
    assert any(d.codigo == "S2-MOLA-MEDIDA" for d in r.avisos)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(25 * 0.12 * 3.8 * 2.3 + 25 * 0.1 * 12.2, rel=1e-9)
    for v in g.vinculos:
        kz = _molas(g, v)[("UZ", "UZ")]
        assert r.reacoes[v.no][2] == pytest.approx(-kz * r.deslocamentos[v.no][2], rel=1e-9)


def test_g11_desligado_centroide_com_giros_do_pilar():
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    proj.criterios.append(Criterio("grelha_apoio_laje_pilar_independente", 0.0, "edifício", ed.id))
    for lc in ed.pilares[0].lances:
        lc.b, lc.h = 0.20, 0.40
    s = _gerar(proj, ed, cob)
    v = next(v for v in s.vinculos if v.origem[0].elemento_id == ed.pilares[0].id)
    assert v.restricoes == (False, False, True, False, False, False)
    k = _molas(s, v)
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 3.0 / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * (0.40 * 0.20 ** 3 / 12) / 3.0 / 4, rel=1e-9)


def test_eixo_fora_do_pilar_circular_nao_apoia():
    """TR.3 (D-1433): o eixo da viga fora do pilar circular (Ø 0,40, eixo em y = 0,21; a largura da viga encosta, D-794)
    não apoia nele, como o TQS (GREFOR.LST da OBRA-9, P26). Antes era o exemplo de mola sem fórmula, que bloqueava a
    grelha (S2-MOLA-REGRA); o bloqueio de mola sem fórmula segue coberto pelo eixo fora do pilar em L
    (`test_mola_pilar_poligonal_d375.test_eixo_fora_do_pilar_em_l_bloqueia`)."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.21), (4.0, 0.21)]))
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo == "K3-G7-CIRCULAR-FORA" for d in s.diagnosticos)
    g = cargas.carregar_grelha(proj, ed, s, cob.id)
    assert not any(d.codigo == "S2-MOLA-REGRA" for d in ss.capacidades(g, "PP")[0])
    assert not any(v.origem[0].elemento_id == p1.id for v in s.vinculos)


def test_nucleo_mola_acoplada():
    """Nó único com mola 2×2 nos giros [[a, c], [c, b]] e momento M em X: θ = K⁻¹·M (conta à mão), reação = −K·θ."""
    a, b, c, m = 300.0, 200.0, 100.0, 10.0
    p = nu.Problema([(0.0, 0.0, 0.0)], [], {0: (True, True, True, False, False, True)}, {0: (0, 0, 0, m, 0, 0)},
                    {0: (0, 0, 0, a, b, 0)}, molas_acopladas={0: ((3, 4, c),)})
    r = nu.resolver(p)
    det = a * b - c * c
    assert r.deslocamentos[0][3] == pytest.approx(b * m / det) and r.deslocamentos[0][4] == pytest.approx(-c * m / det)
    assert np.allclose(r.reacoes[0][3:5], (-m, 0.0))


def test_secao_que_muda_acima_usa_so_o_lance_de_baixo():
    """Pilar 20 × 40 embaixo (L = 3,0 m) e 20 × 20 em cima: o Mod-Padrão só mediu seção constante (D-183). Hipótese
    conservadora D-473 (22/11/2026): o lance de cima não entra, como no topo do pilar (Σ = 1/L de baixo, seção de
    baixo), com aviso. Conta à mão, V1 em X chegando no pilar 20 (X) × 40 (Y), d = 0,20, bw = 0,20, LEPMOL 1, REDMOL 4:
    giro em torno de X = 4·E·(0,20·0,40³/12)/3,0/4; flexão = 4·E·(1,0·0,20)·0,20³/12/3,0/4; Z = E·0,20·0,40/3,0."""
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 2.5, "Tipo"),
                                                  Pavimento("Cobertura", 5.5, 2.5, "Cobertura")])
    proj = Projeto(edificios=[ed])
    # D-1086 (06/12/2026): o TQS V26 usa os dois lances com a seção de baixo; este teste fica com a hipótese D-473
    proj.criterios.append(Criterio("grelha_mola_secao_varia_tqs", 0.0, "edifício", ed.id))
    fund, tipo, _cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0)), start=1):
        p = _pilar(ed, f"P{i}", x, y, fund, tipo)
        p.lances[0].h = 0.40
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = grelha.gerar(proj, ed, tipo.id)
    assert any(d.codigo == "K3-MOLA-SECAO-VARIA" and d.gravidade == "aviso" for d in s.diagnosticos)
    assert s.erros == []
    assert all(v.mola_regra.coeficientes for v in s.vinculos)
    k = _molas(s, _vinculo(s, 0.0, 0.0, True))
    L = 3.0
    assert k[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / L / 4, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * (1.0 * 0.20) * 0.20 ** 3 / 12 / L / 4, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / L, rel=1e-9)


def test_viga_quase_alinhada_usa_a_formula():
    """Arredondamento do desenho (1 µm em 4 m, como no LDF importado): a viga conta como em X e a mola sai igual à da
    viga alinhada, a menos do termo acoplado desprezível."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    v1.pontos = [(0.0, 0.0), (4.0, 1e-6)]
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo == "K3-G7-INCLINADA" for d in s.diagnosticos)
    k = _molas(s, _vinculo(s, 0.0, 0.0, True))
    assert k[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * 0.20 ** 3 / 12 / 3.0 / 4, rel=1e-6)


def test_g7_no_tipo_repetido_usa_o_pe_direito_do_tipo_dos_dois_lados():
    """D1-4 do CT-D1 (D-183): Tipo com 3 repetições. O TQS V26 faz uma grelha só, a da repetição típica, com o
    pé-direito do tipo dos dois lados: Σ = 1/3,0 + 1/3,0, e não 1/3,5 + 1/3,0 na primeira ocorrência nem
    1/3,0 + 1/2,5 na última (a Cobertura acima não entra). Fundação de 3,5, Tipo de 3,0 (cotas 3,5, 6,5 e 9,5),
    Cobertura de 2,5. Z com o mesmo h (o .LST só lista um pé-direito; hipótese)."""
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.5, "Fundação"),
                                                  Pavimento("Tipo", 3.5, 3.0, "Tipo", repeticoes=3),
                                                  Pavimento("Cobertura", 12.5, 2.5, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, cob)
    tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    soma = 1 / 3.0 + 1 / 3.0
    for k in (1, 3):
        s = grelha.gerar(proj, ed, tipo.id, k)
        assert s.erros == []
        m = _molas(s, _vinculo(s, 0.0, 0.0, True))
        assert m[("RY", "RY")] == pytest.approx(4 * ECS * 0.20 * 0.20 ** 3 / 12 * soma / 4, rel=1e-9)
        assert m[("RX", "RX")] == pytest.approx(4 * ECS * (0.20 ** 4 / 12) * soma / 4, rel=1e-9)
        assert m[("UZ", "UZ")] == pytest.approx(ECS * 0.04 / 3.0, rel=1e-9)
