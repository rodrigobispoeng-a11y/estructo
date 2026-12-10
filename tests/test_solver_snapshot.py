"""S.2b: o `AnalysisSnapshot` dos geradores resolvido pelo núcleo do solver (ADR-0009).

Oráculos independentes, calculados à mão nos testes:
- módulo: NBR 6118:2023 8.2.8, Eci = αE · 5600 · √fck, αi = 0,8 + 0,2 · fck/80, Ecs = αi · Eci; 8.2.9, Gc = Ecs/2,4;
- viga biapoiada com carga uniforme: δ = 5qL⁴/(384EI), M = qL²/8, R = qL/2 (Timoshenko & Gere, *Mechanics of
  Materials*, apêndice G, caso 1);
- pilar em balanço com carga uniforme: δ = qL⁴/(8EI), M = qL²/2 (idem, caso de viga em balanço);
- equilíbrio: a soma das reações é a soma das cargas do caso (`cargas.balanco`, calculado pelo gerador).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.analitico import cargas, contrato as ct, portico
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

from test_grelha_pavimento import _caso, _gerar

# C30, granito (αE = 1,0): Eci = 5600 · √30 = 30 672,46 MPa; αi = 0,8 + 0,2 · 30/80 = 0,875;
# Ecs = 26 838,40 MPa = 2,683840e7 kN/m²; Gc = 1,118267e7 kN/m²
E_C30 = 0.875 * 5600.0 * math.sqrt(30.0) * 1000.0
E_POR = 1.1 * E_C30            # D-261 (CT-D1-0): o pórtico do TQS usa "Secante+10%", critério portico_fator_modulo


def test_modulos_pela_norma():
    assert E_C30 == pytest.approx(2.683840e7, rel=1e-6)
    e, g = ss.modulos(30.0)
    assert e == pytest.approx(E_C30, rel=1e-12)
    assert g == pytest.approx(E_C30 / 2.4, rel=1e-12)
    # basalto, αE = 1,2: C25, Eci = 1,2 · 5600 · 5 = 33 600 MPa; αi = 0,8625; Ecs = 28 980 MPa
    assert ss.modulos(25.0, "basalto ou diabásio")[0] == pytest.approx(2.898e7, rel=1e-12)


def _grelha_v1(q=5.0):
    """V1 20×50 de (0; 0) a (4; 0) entre P1 e P2, sem laje, com G7 desligado: apoio simples em Z no centroide de cada
    pilar (vão 4,00) e 4 barras de 1,00 (grelha_barra_maxima)."""
    proj, ed, cob, laje = _caso(vigas=("V1",), plastifica=False)
    cob.lajes.remove(laje)
    proj.criterios.append(Criterio("grelha_apoio_elastico_independente", 0.0, "edifício", ed.id))
    cob.vigas[0].cargas.append(el.CargaAplicada("Permanente", q))
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert s.erros == []
    # viga reta isolada: nada impede o giro dela em torno do próprio eixo (RX); apoio de garfo nas pontas, como no
    # caso clássico da viga biapoiada (só a viga, sem as vigas transversais que fazem isso na grelha real)
    garfo = (False, False, True, True, False, False)
    return replace(s, vinculos=tuple(replace(v, restricoes=garfo) for v in s.vinculos))


def test_viga_biapoiada_na_grelha():
    """q = 5 kN/m, L = 4 m, I = 0,20 · 0,50³/12 = 2,0833e-3 m⁴ (z local vertical: flexão em torno do y local).
    δ = 5 · 5 · 4⁴ / (384 · 2,68384e7 · 2,0833e-3) = 2,9808e-4 m; M = 5 · 16 / 8 = 10 kN·m; R = 10 kN."""
    s = _grelha_v1()
    assert [m.fck for m in s.materiais] == [30.0]
    r = ss.resolver_snapshot(s, "Permanente")
    assert r.conjunto == "grelha"
    ei = E_C30 * 0.20 * 0.50 ** 3 / 12
    meio = next(n.id for n in s.nos if abs(n.x - 2.0) < 1e-9 and abs(n.y) < 1e-9)
    assert r.deslocamentos[meio][2] == pytest.approx(-5 * 5.0 * 4.0 ** 4 / (384 * ei), rel=1e-9)
    assert r.deslocamentos[meio][2] == pytest.approx(-2.9808e-4, rel=1e-4)
    assert sorted(v[2] for v in r.reacoes.values()) == pytest.approx([10.0, 10.0], rel=1e-9)
    # barra que termina no meio do vão: momento em torno do y local na ponta j = qL²/8 em módulo
    b = next(b for b in s.barras if abs(s.no(b.no_j).x - 2.0) < 1e-9 or abs(s.no(b.no_i).x - 2.0) < 1e-9)
    ponta = 10 if abs(s.no(b.no_j).x - 2.0) < 1e-9 else 4
    assert abs(r.esforcos[b.id][ponta]) == pytest.approx(10.0, rel=1e-9)


def test_metodos_banda_e_superlu_iguais():
    s = _grelha_v1()
    a = ss.resolver_snapshot(s, "Permanente", metodo="banda")
    b = ss.resolver_snapshot(s, "Permanente", metodo="superlu")
    assert (a.metodo, b.metodo) == ("banda", "superlu")
    for k, v in a.deslocamentos.items():
        assert v == pytest.approx(b.deslocamentos[k], rel=1e-9, abs=1e-15)


def _engastado(s):
    """D-185 (CT-D1, D1-2): a base do pórtico vem dos critérios (molas P18), não do vínculo do pilar; o teste do balanço
    prende os seis GL da base no próprio snapshot."""
    return replace(s, vinculos=tuple(replace(v, restricoes=(True,) * 6, molas=()) for v in s.vinculos))


def _pilar_isolado(angulo=0.0, vtn=True):
    """Pilar 20×60 de 0 a 3 m engastado na base (o teste prende os seis GL, `_engastado`), topo livre. `vtn=False`:
    critério `portico_vtn` desligado (área × MULAXI nas verticais, como antes da D-1054)."""
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, angulo=angulo, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id,
                 vinculo="Elástico contínuo")
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.60
    ed.pilares.append(p)
    if not vtn:
        proj.criterios.append(Criterio("portico_vtn", 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == [] and len(s.barras) == 1
    return _engastado(s)


def _com_carga_lateral(s, q):
    """O gerador não tem casos horizontais ainda: o teste põe um caso com q global na barra do pilar, rigidez ELS."""
    b = s.barras[0]
    return replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                   cargas=(ct.CargaBarra("Q1", "Lateral", b.id, q, ()),))


@pytest.mark.parametrize("angulo, direcao, inercia", [
    (0.0, 0, 0.60 * 0.20 ** 3 / 12),      # b = 0,20 em X: carga em X flete pela dimensão de 0,20
    (0.0, 1, 0.20 * 0.60 ** 3 / 12),      # carga em Y: pela dimensão de 0,60
    (math.pi / 2, 0, 0.20 * 0.60 ** 3 / 12),     # pilar girado 90° (ângulo em rad): as inércias trocam
    (math.pi / 2, 1, 0.60 * 0.20 ** 3 / 12),
])
def test_pilar_em_balanco_eixos_locais(angulo, direcao, inercia):
    """v_ref do pilar (direção de b, D-92) lido pela vista: q = 2 kN/m, L = 3 m, δ = qL⁴/(8EI), M = qL²/2 = 9."""
    q = [0.0, 0.0, 0.0]
    q[direcao] = 2.0
    s = _com_carga_lateral(_pilar_isolado(angulo), tuple(q))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    base = next(n.id for n in s.nos if abs(n.z) < 1e-9)
    assert r.deslocamentos[topo][direcao] == pytest.approx(2.0 * 3.0 ** 4 / (8 * E_POR * inercia), rel=1e-9)
    assert r.deslocamentos[topo][1 - direcao] == pytest.approx(0.0, abs=1e-12)
    momento = r.reacoes[base][4 if direcao == 0 else 3]
    assert abs(momento) == pytest.approx(9.0, rel=1e-9)
    assert r.reacoes[base][direcao] == pytest.approx(-6.0, rel=1e-9)


def test_modificadores_do_conjunto():
    """Peso próprio do pilar no ELU_vertical: A × fA (MULAXI = 3). Encurtamento do topo sob carga axial uniforme
    w = 25 · 0,12 = 3 kN/m: δ = wL²/(2 · E · 3A) = 3 · 9 / (2 · E · 0,36). Com o critério `portico_vtn` (D-1054) o
    pórtico principal usa max(MULAXI, MULETR) = 10: δ = wL²/(2 · E · 10A)."""
    s = _pilar_isolado(vtn=False)
    b = s.barras[0]
    s = replace(s, casos=(ct.CasoAnalise("PP", "ELU_vertical", "teste"),),
                cargas=(ct.CargaBarra("Q1", "PP", b.id, (0.0, 0.0, -3.0), ()),))
    r = ss.resolver_snapshot(s, "PP")
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    assert r.deslocamentos[topo][2] == pytest.approx(-3.0 * 9.0 / (2 * E_POR * 3 * 0.12), rel=1e-9)
    s = _pilar_isolado()
    b = s.barras[0]
    s = replace(s, casos=(ct.CasoAnalise("PP", "ELU_vertical", "teste"),),
                cargas=(ct.CargaBarra("Q1", "PP", b.id, (0.0, 0.0, -3.0), ()),))
    r = ss.resolver_snapshot(s, "PP")
    assert r.deslocamentos[topo][2] == pytest.approx(-3.0 * 9.0 / (2 * E_POR * 10 * 0.12), rel=1e-9)


def test_grelha_com_laje_equilibrio():
    """Laje L1 4,00 × 2,50 sobre V1–V4, G7 e G11 desligados (apoios simples nos centroides): a soma das reações em
    Z de cada caso é a carga do caso (balanço do gerador)."""
    proj, ed, cob, laje = _caso(plastifica=False)
    for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    laje.cargas.append(el.CargaAplicada("Variável", 2.0))
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert s.erros == []
    total = cargas.balanco(s)
    for caso in ("PP", "Variável"):
        r = ss.resolver_snapshot(s, caso)
        assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(total[caso][0], rel=1e-9)
        assert total[caso][0] > 0


def test_capacidades_bloqueiam_molas_g7():
    """Mola sem fórmula: sem resultado. O caso real que restava (eixo da viga fora do pilar circular no G7, D-794) deixou
    de gerar mola com a TR.3 (D-1433, como o TQS: a viga com o eixo fora do círculo não apoia nele; aqui, sem outro
    apoio, o gerador bloqueia com K3-SEM-APOIO); a capacidade do solver continua conferida com a regra sem coeficientes
    num vínculo do snapshot."""
    proj, ed, cob, laje = _caso(vigas=(), plastifica=False)
    cob.lajes.clear()
    # D-375: a L com viga inclinada ganhou a regra das cordas; sem fórmula continua o eixo da viga fora do pilar
    # circular (Ø 0,40, eixo em y = 0,21; o apoio vem da largura da viga, D-794)
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.21), (4.0, 0.21)]))
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    s = _gerar(proj, ed, cob)
    s = replace(s, casos=(ct.CasoAnalise("PP", "grelha"),))
    with pytest.raises(ss.Bloqueado) as erro:
        ss.resolver_snapshot(s, "PP")
    assert {d.codigo for d in erro.value.diagnosticos} == {"S2-SNAPSHOT"}
    assert any("K3-SEM-APOIO" in d.mensagem for d in erro.value.diagnosticos)
    # a capacidade: uma mola G7 sem fórmula (coeficientes vazios) bloqueia o snapshot
    proj, ed, cob, laje = _caso(vigas=(), plastifica=False)
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    s = _gerar(proj, ed, cob)
    molas = [v for v in s.vinculos if v.mola_regra is not None and v.mola_regra.coeficientes]
    assert molas
    v0 = molas[0]
    s = replace(s, casos=(ct.CasoAnalise("PP", "grelha"),),
                vinculos=tuple(replace(v, mola_regra=replace(v.mola_regra, coeficientes=())) if v is v0 else v
                               for v in s.vinculos))
    with pytest.raises(ss.Bloqueado) as erro:
        ss.resolver_snapshot(s, "PP")
    assert {d.codigo for d in erro.value.diagnosticos} == {"S2-MOLA-REGRA"}


def test_capacidades_caso_diafragma_iyz_formulacao():
    s = _pilar_isolado()
    with pytest.raises(ss.Bloqueado, match="S2-CASO"):
        ss.resolver_snapshot(s, "Vento")
    s = _com_carga_lateral(s, (1.0, 0.0, 0.0))
    b = s.barras[0]
    sec = s.secoes[0]
    ruim = replace(s, barras=(replace(b, formulacao="timoshenko",           # Iyz com liberação só em y (S.2b2b-3)
                                      liberacoes_i=(False, False, False, False, True, False)),),
                   secoes=(replace(sec, iyz=1e-4),),
                   diafragmas=(ct.DiafragmaRigido("D", s.nos[0].id, ("N-inexistente",), ("UX", "UY", "RZ"), "x", 1,
                                                  "c", ()),))
    erros, _avisos = ss.capacidades(ruim, "Lateral")
    assert {d.codigo for d in erros} == {"S2-FORMULACAO", "S2-SECAO-IYZ", "S2-DIAFRAGMA"}
    assert ss.capacidades(s, "Lateral")[0] == []


def test_molas_numericas_e_aviso_a_conferir():
    """Base "Conforme critérios": molas P18 de 50 000 em UX, UY e RZ (unidade a conferir, D-18), UZ, RX e RY presos.
    Carga lateral em X: a mola de translação da base cede F/k = 6/50 000 além da flexão; aviso S2-MOLA-A-CONFERIR."""
    s = _pilar_isolado()
    v = s.vinculos[0]
    s = replace(s, vinculos=(replace(v, restricoes=(False, False, True, True, True, False),
                                     molas=(("RZ", 5e4), ("UX", 5e4), ("UY", 5e4)), a_conferir=True),))
    s = _com_carga_lateral(s, (2.0, 0.0, 0.0))
    r = ss.resolver_snapshot(s, "Lateral")
    assert "S2-MOLA-A-CONFERIR" in {a.codigo for a in r.avisos}
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    base = next(n.id for n in s.nos if abs(n.z) < 1e-9)
    ei = E_POR * 0.60 * 0.20 ** 3 / 12
    assert r.deslocamentos[base][0] == pytest.approx(6.0 / 5e4, rel=1e-9)
    assert r.deslocamentos[topo][0] == pytest.approx(6.0 / 5e4 + 2.0 * 3.0 ** 4 / (8 * ei), rel=1e-9)
    assert r.reacoes[base][0] == pytest.approx(-6.0, rel=1e-9)


def test_mecanismo_continua_sendo_do_nucleo():
    """Pilar sem vínculo nenhum: o núcleo acusa o mecanismo, o adaptador não esconde."""
    s = _com_carga_lateral(replace(_pilar_isolado(), vinculos=()), (1.0, 0.0, 0.0))
    with pytest.raises(nu.Mecanismo):
        ss.resolver_snapshot(s, "Lateral")


def _pilar_de_canto():
    """Pilar de canto que muda de seção (0,20×0,60 de 0 a 3 m, depois 0,20×0,40 de 3 a 6 m): o gerador põe um elo
    rígido horizontal entre os eixos dos dois lances, na cota 3."""
    from estructo.geometria import solidos
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos[0], ed.pavimentos[1]
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                 vinculo="Elástico contínuo")
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    p.lances[0].b, p.lances[0].h = 0.20, 0.60
    p.lances[1].b, p.lances[1].h = 0.20, 0.40
    p.insercao = list(solidos._CANTOS)[1]
    ed.pilares.append(p)
    return _engastado(portico.gerar(proj, ed))


def test_elo_rigido_na_mudanca_de_secao():
    """q = 2 kN/m em X só no lance de baixo (balanço de 3 m, I1 = 0,60·0,20³/12): δ = qL⁴/(8EI1), θ = qL³/(6EI1) no
    topo dele. O elo é horizontal (θy não move X pelo braço) e o lance de cima, sem carga, gira como corpo rígido: o topo
    em 6 m anda δ + θ·3 em X."""
    s = _pilar_de_canto()
    elos = [b for b in s.barras if b.tipo == "elo_rigido"]
    assert len(elos) == 1 and abs(s.no(elos[0].no_i).z - 3.0) < 1e-9 and abs(s.no(elos[0].no_j).z - 3.0) < 1e-9
    baixo = next(b for b in s.barras if b.tipo == "portico" and min(s.no(b.no_i).z, s.no(b.no_j).z) < 1e-9)
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", baixo.id, (2.0, 0.0, 0.0), ()),))
    r = ss.resolver_snapshot(s, "Lateral")
    ei = E_POR * 0.60 * 0.20 ** 3 / 12
    delta, theta = 2.0 * 3.0 ** 4 / (8 * ei), 2.0 * 3.0 ** 3 / (6 * ei)
    topo = next(n.id for n in s.nos if abs(n.z - 6.0) < 1e-9)
    assert r.deslocamentos[topo][0] == pytest.approx(delta + theta * 3.0, rel=1e-9)
    assert r.deslocamentos[topo][4] == pytest.approx(theta, rel=1e-9)
    assert elos[0].id not in r.esforcos


def test_diafragma_do_portico():
    """Pórtico de 4 pilares e 4 vigas com laje e diafragma por nó mestre (Q3 (a)). Carga lateral num pilar: a soma das
    reações em X equilibra a carga e todos os escravos seguem o corpo rígido do mestre no plano (u = u_m − θz·dy,
    v = v_m + θz·dx)."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    for chave in ("portico_flexibilizar_ligacoes", "portico_secao_t"):      # molas P1 (D-183) e Iyz da mesa: S.2b2
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == [] and len(s.diafragmas) == 1
    pilar = next(b for b in s.barras if any(o.motivo == "lance_pilar" for o in b.origem))
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas=(ct.CargaBarra("Q1", "Lateral", pilar.id, (2.0, 0.0, 0.0), ()),))
    r = ss.resolver_snapshot(s, "Lateral")
    assert sum(v[0] for v in r.reacoes.values()) == pytest.approx(-2.0 * 3.0, rel=1e-9)
    d = s.diafragmas[0]
    m = s.no(d.mestre)
    um, vm, tz = r.deslocamentos[d.mestre][0], r.deslocamentos[d.mestre][1], r.deslocamentos[d.mestre][5]
    assert um > 0
    for e in d.escravos:
        n = s.no(e)
        ue = r.deslocamentos[e]
        assert ue[0] == pytest.approx(um - tz * (n.y - m.y), rel=1e-9, abs=1e-15)
        assert ue[1] == pytest.approx(vm + tz * (n.x - m.x), rel=1e-9, abs=1e-15)
        assert ue[5] == pytest.approx(tz, rel=1e-9, abs=1e-15)


def _portico_canto_com_diafragma():
    """Pórtico de 2 pavimentos, 4 pilares, vigas e laje, diafragma por nó mestre; P1 de canto muda de seção na cota 3
    (elo rígido horizontal com uma só ponta no diafragma do Tipo)."""
    from estructo.geometria import solidos
    ed = Edificio("P", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                  Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                     vinculo="Elástico contínuo")
        el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
        el.sincronizar_lances(ed, p)
        p.lances[0].b, p.lances[0].h = 0.20, 0.60
        p.lances[1].b, p.lances[1].h = 0.20, (0.40 if i == 1 else 0.60)
        if i == 1:
            p.insercao = list(solidos._CANTOS)[1]
        ed.pilares.append(p)
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
             "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
    for pav in (tipo, cob):
        for nome, e in eixos.items():
            pav.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=e))
        pav.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)],
                                 espessura=0.12))
    proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    for chave in ("portico_flexibilizar_ligacoes", "portico_secao_t"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    pilar = next(b for b in s.barras if any(o.motivo == "lance_pilar" for o in b.origem))
    return replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                   cargas=(ct.CargaBarra("Q1", "Lateral", pilar.id, (2.0, 0.0, 0.0), ()),))


def test_raiz_do_elo_nao_depende_do_hash():
    """O mesmo modelo com a outra ponta do elo no diafragma (o que outra ordem dos IDs daria) resolve igual: a raiz é
    o nó do diafragma, não o menor ID. A ponta fora do diafragma segue a raiz como corpo rígido."""
    s = _portico_canto_com_diafragma()
    elo = next(b for b in s.barras if b.tipo == "elo_rigido")
    a, b = elo.no_i, elo.no_j
    d0 = next(d for d in s.diafragmas if a in d.escravos or b in d.escravos)
    dentro, fora = (a, b) if a in d0.escravos else (b, a)
    trocado = replace(d0, escravos=tuple(sorted((set(d0.escravos) - {dentro}) | {fora})))
    s2 = replace(s, diafragmas=tuple(trocado if d is d0 else d for d in s.diafragmas))
    for snap in (s, s2):
        r = ss.resolver_snapshot(snap, "Lateral")
        assert sum(v[0] for v in r.reacoes.values()) == pytest.approx(-6.0, rel=1e-9)
    # as duas pontas no mesmo diafragma: a não raiz sai dele, sem conflito
    ambos = replace(d0, escravos=tuple(sorted(set(d0.escravos) | {a, b})))
    s3 = replace(s, diafragmas=tuple(ambos if d is d0 else d for d in s.diafragmas))
    assert ss.capacidades(s3, "Lateral")[0] == []


def test_conflitos_de_elo_e_diafragma():
    s = _portico_canto_com_diafragma()
    elo = next(b for b in s.barras if b.tipo == "elo_rigido")
    d0 = next(d for d in s.diafragmas if elo.no_i in d.escravos or elo.no_j in d.escravos)
    # as pontas do elo em diafragmas diferentes
    outro = next(d for d in s.diafragmas if d is not d0)
    fora = elo.no_j if elo.no_i in d0.escravos else elo.no_i
    s2 = replace(s, diafragmas=tuple(replace(d, escravos=d.escravos + (fora,)) if d is outro else d
                                     for d in s.diafragmas))
    assert {e.codigo for e in ss.capacidades(s2, "Lateral")[0]} == {"S2-ELO-DIAFRAGMA"}
    # elo entre dois nós apoiados
    v = s.vinculos[0]
    s3 = replace(s, diafragmas=(), vinculos=(replace(v, id="Va", no=elo.no_i), replace(v, id="Vb", no=elo.no_j)))
    assert {e.codigo for e in ss.capacidades(s3, "Lateral")[0]} == {"S2-ELO-APOIO"}
    # mestre com barra
    b0 = next(b for b in s.barras if b.tipo == "portico")
    s4 = replace(s, diafragmas=(replace(d0, mestre=b0.no_i),) + tuple(d for d in s.diafragmas if d is not d0))
    assert "S2-DIAFRAGMA" in {e.codigo for e in ss.capacidades(s4, "Lateral")[0]}


def test_contrato_inconsistente_nao_passa_calado():
    s = _com_carga_lateral(_pilar_isolado(), (1.0, 0.0, 0.0))
    v = s.vinculos[0]
    ruim = replace(s, versao_esquema=1, vinculos=(v, replace(v, id="V2")),
                   cargas=s.cargas + (ct.CargaBarra("Q2", "Lateral", "B-inexistente", (1.0, 0.0, 0.0), ()),),
                   barras=(replace(s.barras[0], offset_i="O-inexistente"),))
    erros, _avisos = ss.capacidades(ruim, "Lateral")
    assert {d.codigo for d in erros} == {"S2-ESQUEMA", "S2-VINCULO", "S2-CARGA", "S2-OFFSET"}


def test_avisos_do_gerador_seguem_no_resultado():
    s = _com_carga_lateral(_pilar_isolado(), (1.0, 0.0, 0.0))
    s = replace(s, diagnosticos=s.diagnosticos + (ct.Diagnostico("aviso", "K2-TESTE", "aviso do gerador"),))
    assert "K2-TESTE" in {a.codigo for a in ss.resolver_snapshot(s, "Lateral").avisos}


def test_carga_concentrada_do_contrato():
    """Pilar em balanço (L = 3, I = 0,60·0,20³/12 em X) com força concentrada P = 5 em X a a = 2 do pé:
    δ_topo = P·a²·(3L − a)/(6EI) (Gere & Goodno, tabela G-1, balanço com carga concentrada)."""
    s = _pilar_isolado()
    b = s.barras[0]
    s = replace(s, casos=(ct.CasoAnalise("Lateral", "ELS", "teste"),),
                cargas_concentradas=(ct.CargaConcentrada("P1", "Lateral", b.id, 2.0, (5.0, 0.0, 0.0), (0.0, 0.0, 0.0),
                                                         ()),))
    r = ss.resolver_snapshot(s, "Lateral")
    topo = next(n.id for n in s.nos if abs(n.z - 3.0) < 1e-9)
    ei = E_POR * 0.60 * 0.20 ** 3 / 12
    assert r.deslocamentos[topo][0] == pytest.approx(5.0 * 4.0 * (9.0 - 2.0) / (6 * ei), rel=1e-9)
    fora = replace(s, cargas_concentradas=(replace(s.cargas_concentradas[0], posicao=3.5),))
    assert {d.codigo for d in ss.capacidades(fora, "Lateral")[0]} == {"S2-CARGA"}
