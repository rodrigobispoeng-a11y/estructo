"""V.1 (Fase V, D-280 a D-282): entrada da viga a partir do modelo e contrato de esforços.

Oráculos à mão, conta a conta no docstring de cada teste (NBR 6118:2023, 14.6.2.2 e 14.6.2.4)."""
from __future__ import annotations

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.vigas import entrada as en
from estructo.vigas import esforcos as ef


def _ret(xc, yc, bx, by):
    return [(xc - bx / 2, yc - by / 2), (xc + bx / 2, yc - by / 2), (xc + bx / 2, yc + by / 2),
            (xc - bx / 2, yc + by / 2)]


def test_biapoiada_vao_livre_e_efetivo():
    """Eixo de (0;0) a (6;0), pilares 20 × 40 com 20 cm ao longo do eixo, centrados nas pontas. Faces: −0,10 a 0,10
    e 5,90 a 6,10 (o eixo é prolongado até a face externa). ℓ0 = 5,90 − 0,10 = 5,80 m. h = 0,50: ai = mín(0,20/2;
    0,3 × 0,50 = 0,15) = 0,10 → ℓef = 5,80 + 0,10 + 0,10 = 6,00 m. Com pilares de 40 cm ao longo do eixo: faces em
    ±0,20, ℓ0 = 5,60, ai = mín(0,20; 0,15) = 0,15 → ℓef = 5,90 m."""
    e = en.montar_entrada("v", "V1", 0.20, 0.50, [(0, 0), (6, 0)],
                          [("P1", _ret(0, 0, 0.20, 0.40)), ("P2", _ret(6, 0, 0.20, 0.40))])
    assert [(a.nome, a.s0, a.s1) for a in e.apoios] == [("P1", pytest.approx(-0.10), pytest.approx(0.10)),
                                                        ("P2", pytest.approx(5.90), pytest.approx(6.10))]
    (v,) = e.vaos
    assert not v.balanco and v.livre == pytest.approx(5.80) and v.efetivo(0.50) == pytest.approx(6.00)
    assert e.s_inicio == pytest.approx(-0.10) and e.s_fim == pytest.approx(6.10)
    e40 = en.montar_entrada("v", "V1", 0.20, 0.50, [(0, 0), (6, 0)],
                            [("P1", _ret(0, 0, 0.40, 0.20)), ("P2", _ret(6, 0, 0.40, 0.20))])
    assert e40.vaos[0].livre == pytest.approx(5.60) and e40.vaos[0].efetivo(0.50) == pytest.approx(5.90)


def test_continua_com_balanco_e_apoio_em_viga():
    """Eixo de (0;0) a (10;0), h = 0,60. P1 em x = 0 (20 ao longo), P2 em x = 5 (30 ao longo), viga V9 (b = 0,20)
    cruzando a 90° em x = 8, ponta livre em x = 10. Apoios: P1 −0,10/0,10; P2 4,85/5,15; V9 7,90/8,10 (t = 0,20/sen
    90°). Vãos: 1) 0,10 a 4,85, ℓ0 = 4,75, ℓef = 4,75 + 0,10 + 0,15 = 5,00 (a2 = mín(0,15; 0,18)); 2) 5,15 a 7,90,
    ℓ0 = 2,75, ℓef = 2,75 + 0,15 + 0,10 = 3,00; 3) balanço 8,10 a 10,00, ℓ0 = 1,90, ℓef = 1,90 + 0,10 = 2,00.
    V9 a 60° (cruzando o eixo): t = 0,20/sen 60° = 0,23094."""
    pilares = [("P1", _ret(0, 0, 0.20, 0.20)), ("P2", _ret(5, 0, 0.30, 0.20))]
    e = en.montar_entrada("v", "V2", 0.20, 0.60, [(0, 0), (10, 0)], pilares, [("V9", (8.0, 0.0), 0.20, 90.0)])
    assert [a.nome for a in e.apoios] == ["P1", "P2", "V9"] and e.apoios[2].tipo == en.VIGA
    assert e.apoios[2].s0 == pytest.approx(7.90) and e.apoios[2].s1 == pytest.approx(8.10)
    assert [(v.indice, round(v.livre, 6), round(v.efetivo(0.60), 6), v.balanco) for v in e.vaos] == [
        (1, 4.75, 5.00, False), (2, 2.75, 3.00, False), (3, 1.90, 2.00, True)]
    e60 = en.montar_entrada("v", "V2", 0.20, 0.60, [(0, 0), (10, 0)], pilares, [("V9", (8.0, 0.0), 0.20, 60.0)])
    assert e60.apoios[2].largura == pytest.approx(0.20 / (3 ** 0.5 / 2))


def test_eixo_em_polilinha_e_viga_sem_apoio():
    """Eixo em L: (0;0)–(4;0)–(4;3), s total = 7. P1 20 × 20 em (0;0), P2 20 × 20 em (4;3). Faces: −0,10/0,10 e
    6,90/7,10 → um vão de 0,10 a 6,90, ℓ0 = 6,80. Viga sem apoio: erro."""
    e = en.montar_entrada("v", "V3", 0.15, 0.40, [(0, 0), (4, 0), (4, 3)],
                          [("P1", _ret(0, 0, 0.2, 0.2)), ("P2", _ret(4, 3, 0.2, 0.2))])
    assert e.comprimento == pytest.approx(7.0) and e.vaos[0].livre == pytest.approx(6.80)
    with pytest.raises(en.ErroEntradaViga):
        en.montar_entrada("v", "V4", 0.15, 0.40, [(0, 0), (4, 0)])
    with pytest.raises(en.ErroEntradaViga):     # pilar além da ponta, sem tocar o eixo, não é apoio
        en.montar_entrada("v", "V5", 0.15, 0.40, [(0, 0), (4, 0)], [("P9", _ret(5, 0, 0.2, 0.2))])


def test_mesa_colaborante():
    """14.6.2.2, bw = 0,20, ℓ = 6,00. Biapoiado: a = 6,00; laje interna com b2 = 3,00 → b1 = mín(1,50; 0,60) = 0,60;
    balanço b4 = 0,40 → b3 = mín(0,40; 0,60) = 0,40; bf = 0,20 + 0,60 + 0,40 = 1,20. Momentos nas duas pontas:
    a = 3,60, b1 = mín(1,50; 0,36) = 0,36, sem laje do outro lado → bf = 0,56. Situação: tramo interno de contínua
    = duas extremidades; ponta de contínua = uma; balanço = balanço."""
    m = en.largura_colaborante(0.20, 6.0, "biapoiado", ((en.LAJE_INTERNA, 3.0), (en.LAJE_BALANCO, 0.40)))
    assert (m.a, m.b_esq, m.b_dir, m.bf) == pytest.approx((6.0, 0.60, 0.40, 1.20))
    m2 = en.largura_colaborante(0.20, 6.0, "duas_extremidades", ((en.LAJE_INTERNA, 3.0), (en.SEM_LAJE, 0.0)))
    assert m2.bf == pytest.approx(0.56)
    v = en.VaoViga(1, 0, 5, en.ApoioViga("P1", "pilar", -0.1, 0), en.ApoioViga("P2", "pilar", 5, 5.2))
    assert en.situacao_do_tramo(v, True, True) == "duas_extremidades"
    assert en.situacao_do_tramo(v, False, True) == "uma_extremidade"
    assert en.situacao_do_tramo(en.VaoViga(1, 5.2, 7, v.apoio_dir, None), True, False) == "balanco"


def test_entrada_pelo_modelo():
    """Edifício com Térreo e Tipo; P1 e P2 (lance padrão 20 × 40, b = 0,20 em x) nascem no Térreo e morrem no Tipo,
    em x = 0 e x = 6; V1 20/50 no Tipo de (0;0) a (6;0), com o furo F1 20 × 20 a 3,00 m, H = 15 cm do topo. Mesmo
    oráculo do primeiro teste: faces −0,10/0,10 e 5,90/6,10, ℓ0 = 5,80; furo com o topo a 0,15 m."""
    terreo, tipo = Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    ed = Edificio("T", pavimentos=[terreo, tipo])
    for nome, x in (("P1", 0.0), ("P2", 6.0)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=terreo.id, morre_pavimento_id=tipo.id)
        el.sincronizar_lances(ed, p)
        ed.pilares.append(p)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)], protendida=True)
    tipo.vigas.append(v)
    tipo.furos_viga.append(el.FuroViga("F1", viga_id=v.id, posicao=3.0, referencia="Topo", distancia=0.15))
    e = en.entrada_da_viga(ed, tipo.id, v.id)
    assert e.nome == "V1" and e.protendida and [a.nome for a in e.apoios] == ["P1", "P2"]
    assert e.vaos[0].livre == pytest.approx(5.80)
    (f,) = e.furos
    assert (f.s, f.largura, f.altura, f.topo) == pytest.approx((3.0, 0.20, 0.20, 0.15))


def _biapoiada(q=10.0, l=6.0, n=6, nome="ELU1", tipo=ef.ELU):
    """M(x) = q·x·(ℓ − x)/2, V(x) = q·(ℓ/2 − x): q = 10 kN/m, ℓ = 6 → M(3) = 45 kN·m, V(0) = 30 kN."""
    xs = tuple(l * i / n for i in range(n + 1))
    return ef.DiagramaViga(nome, tipo, xs, tuple(q * x * (l - x) / 2 for x in xs), tuple(q * (l / 2 - x) for x in xs))


def test_contrato_de_esforcos():
    """Diagrama da biapoiada (q = 10, ℓ = 6): M(3) = 45; entre pontos, linear: M(0,5) = (0 + 25)/2 = 12,5 (o valor
    exato é 13,75; o contrato não inventa curva). Salto de V numa carga concentrada P = 20 em x = 2: dois pontos em
    x = 2, V = 10 à esquerda e −10 à direita. Envoltória de ELU1 (q = 10) e ELU2 (q = 14): M máx em 3 = 63, mínimo 45.
    Origem solver dimensiona desde a D-401 (17/11/2026; antes, D-282). tf → kN: 1 tf·m = 9,80665 kN·m (ADR-0001) e 10 com o fator do VigaCalc."""
    d1 = _biapoiada()
    assert d1.valor("m", 3.0) == pytest.approx(45.0) and d1.valor("v", 0.0) == pytest.approx(30.0)
    assert d1.valor("m", 0.5) == pytest.approx(12.5) and d1.valor("t", 2.0) == 0.0
    salto = ef.DiagramaViga("P", ef.CASO, (0, 2, 2, 4), (0, 20, 20, 0), (10, 10, -10, -10))
    assert salto.valor("v", 2, "esq") == 10 and salto.valor("v", 2, "dir") == -10 and salto.valor("v", 1) == 10
    esf = ef.EsforcoViga("v", ef.DIGITADO, (d1, _biapoiada(14.0, nome="ELU2"), salto))
    assert esf.problemas(6.0) == [] and esf.dimensiona
    env = esf.envoltoria(ef.ELU)
    i = env.x.index(3.0)
    assert env.m_max[i] == pytest.approx(63.0) and env.m_min[i] == pytest.approx(45.0)
    assert env.v_max[0] == pytest.approx(42.0) and env.v_min[-1] == pytest.approx(-42.0)
    assert len(env.x) == 7                                   # sem salto, um ponto por x
    assert ef.EsforcoViga("v", ef.SOLVER, (d1,)).dimensiona          # D-401
    ruim = ef.EsforcoViga("v", "planilha", (ef.DiagramaViga("A", "ELX", (0, 7), (0, 0), (1,)), d1, d1))
    p = ruim.problemas(6.0)
    assert any("Origem" in x for x in p) and any("mesmo nome" in x for x in p) and any("tipo" in x for x in p)
    assert any("V com 1" in x for x in p) and any("fora da viga" in x for x in p)
    tf = ef.DiagramaViga("A", ef.ELU, (0, 1), (1.0, 2.0), (0.5, 0.5))
    assert ef.de_tf(tf).m == pytest.approx((9.80665, 19.6133)) and ef.de_tf(tf, 10.0).v == pytest.approx((5.0, 5.0))


def test_encontro_em_t_na_ponta_e_apoios_sobrepostos():
    """Revisão do lote: eixo de 0 a 6, P1 20 × 20 em x = 0, ponta direita sobre o eixo da V9 (b = 0,20, a 90°) em
    x = 6 (encontro em T, o caso padrão da planta). Apoio V9 com a largura inteira, 5,90 a 6,10 (face externa além do
    eixo, como no pilar): ℓ0 = 5,90 − 0,10 = 5,80; h = 0,50: a1 = a2 = mín(0,10; 0,15) = 0,10 → ℓef = 6,00;
    s_fim = 6,10. Apoios sobrepostos: P2 20 × 20 em x = 3 dentro do trecho de uma viga V8 de b = 0,60 a 90° em x = 3
    (2,70 a 3,30): vãos 0,10 a 2,70 e 3,30 a 5,90, nenhum começando na face do apoio menor."""
    e = en.montar_entrada("v", "V1", 0.20, 0.50, [(0, 0), (6, 0)], [("P1", _ret(0, 0, 0.2, 0.2))],
                          [("V9", (6.0, 0.0), 0.20, 90.0)])
    assert (e.apoios[1].s0, e.apoios[1].s1) == pytest.approx((5.90, 6.10))
    assert e.vaos[0].efetivo(0.50) == pytest.approx(6.00) and e.s_fim == pytest.approx(6.10)
    e2 = en.montar_entrada("v", "V1", 0.20, 0.50, [(0, 0), (6, 0)],
                           [("P1", _ret(0, 0, 0.2, 0.2)), ("P2", _ret(3, 0, 0.2, 0.2))],
                           [("V8", (3.0, 0.0), 0.60, 90.0), ("V9", (6.0, 0.0), 0.20, 90.0)])
    assert [(round(v.s0, 6), round(v.s1, 6)) for v in e2.vaos] == [(0.10, 2.70), (3.30, 5.90)]


def test_salto_nas_pontas_do_diagrama():
    """Revisão do lote: reação nas pontas como salto de V (x repetido em 0 e em 6): V = 0 → 30 em x = 0 e −30 → 0 em
    x = 6. À direita de 0, V = 30; à esquerda de 6, V = −30; a envoltória guarda os 30 kN."""
    d = ef.DiagramaViga("R", ef.ELU, (0, 0, 6, 6), (0, 0, 0, 0), (0, 30, -30, 0))
    assert d.valor("v", 0, "esq") == 0 and d.valor("v", 0, "dir") == 30
    assert d.valor("v", 6, "esq") == -30 and d.valor("v", 6, "dir") == 0
    env = ef.EsforcoViga("v", ef.DIGITADO, (d,)).envoltoria()
    assert max(env.v_max) == pytest.approx(30.0) and min(env.v_min) == pytest.approx(-30.0)
