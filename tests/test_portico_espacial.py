"""K.2: gerador do pórtico espacial (Modelo IV), docs/analise/MODELO-ANALITICO.md.

Oráculos escritos à mão em cada teste, antes do código. Sem solver: só conectividade, geometria, offsets, vínculos,
modificadores e determinismo.
"""
import math
import random

import pytest

from estructo.analitico import portico
from estructo.analitico.contrato import TODOS_GL
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240")   # D-2240: oráculos com os padrões de antes

TOL = 1e-9


J_TQS_POLIGONAL = 1.0e-5          # D-180: o TQS V26 grava J = 1,0·10⁻⁵ no pilar poligonal (CT-D1-0)


def _projeto(pavimentos):
    """D-1662: desde a VI.10b3b o eixo da viga fica no plano do piso por padrão; estes testes conferem a geometria do
    eixo no centroide da seção (offsets verticais de h/2 e da mesa), então fixam o critério em 0. As contas da mesa
    colaborante destes testes medem o ℓ entre os centros dos apoios: `portico_mesa_vao_eixo_efetivo` fixado em 0 (a
    D-2315, entre os eixos efetivos, está em `test_mesa_vao_eixo_efetivo_d2315`)."""
    ed = Edificio("Pórtico", "Residencial", pavimentos=pavimentos)
    return Projeto(edificios=[ed], criterios=[Criterio("portico_viga_no_plano_do_piso", 0.0, "edifício", ed.id),
                                               Criterio("portico_mesa_vao_eixo_efetivo", 0.0, "edifício", ed.id)]), ed


def _pilar(ed, nome, x, y, b, h, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _portico_simples():
    """Dois pilares 40 × 20 cm (b em x) a 5 m, de 0 a 3 m, e a viga 15 × 50 cm em cima, de eixo a eixo."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, fund)
    p2 = _pilar(ed, "P2", 5.0, 0.0, 0.40, 0.20, fund, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    cob.vigas.append(v1)
    return proj, ed, p1, p2, v1


def _coords(s):
    return sorted((round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in s.nos)


def test_dois_pilares_e_uma_viga_nos_e_barras():
    proj, ed, p1, p2, v1 = _portico_simples()
    s = portico.gerar(proj, ed)
    assert s.erros == []
    # oráculo: 4 nós (base e topo de cada pilar); a viga não tem nó próprio, liga nos topos por offset
    assert _coords(s) == [(0.0, 0.0, 0.0), (0.0, 0.0, 3.0), (5.0, 0.0, 0.0), (5.0, 0.0, 3.0)]
    assert len(s.barras) == 3
    (bp1,), (bp2,), (bv,) = s.barras_de(p1.id), s.barras_de(p2.id), s.barras_de(v1.id)
    assert (s.no(bp1.no_i).z, s.no(bp1.no_j).z) == (0.0, 3.0)        # x local do pilar para cima
    assert (s.no(bv.no_i).x, s.no(bv.no_j).x) == (0.0, 5.0)          # nó i no início do eixo
    assert bv.origem[0].intervalo == (0.0, 5.0) and bp1.origem[0].intervalo == (0.0, 3.0)


def test_offset_da_ligacao_viga_pilar_pela_altura_da_viga():
    """Método 2 (T2): trecho rígido do eixo do pilar até a face menos 0,3·h. Face a 0,20 m do eixo (b = 40 cm em x),
    0,3 × 0,50 = 0,15 → trecho rígido de 0,05 m em cada ponta. Vertical: nó da viga no centroide, 3 − 0 − 0,25 =
    2,75 m, então −0,25 m a partir do nó do pilar (3,00). Trecho deformável = vão livre 4,60 + 2 × 0,15 = 4,90 m."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    oi, oj = s.offset(bv.offset_i), s.offset(bv.offset_j)
    assert oi.vetor == pytest.approx((0.05, 0.0, -0.25), abs=TOL)
    assert oj.vetor == pytest.approx((-0.05, 0.0, -0.25), abs=TOL)
    assert oi.motivo == "ligacao_viga_pilar" and oi.base == "altura_viga" and oi.rigido
    ni, nj = s.no(bv.no_i), s.no(bv.no_j)
    a = (ni.x + oi.vetor[0], ni.y + oi.vetor[1], ni.z + oi.vetor[2])
    b = (nj.x + oj.vetor[0], nj.y + oj.vetor[1], nj.z + oj.vetor[2])
    assert math.dist(a, b) == pytest.approx(4.90, abs=TOL)


def test_sem_trecho_rigido_fica_so_o_offset_vertical():
    proj, ed, _p1, _p2, v1 = _portico_simples()
    proj.criterios.append(Criterio("portico_trecho_rigido", 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert s.offset(bv.offset_i).vetor == pytest.approx((0.0, 0.0, -0.25), abs=TOL)
    assert s.offset(bv.offset_i).base == "eixo_pilar"


def test_secoes_eixos_locais_e_modificadores():
    """Pilar b = 0,40 em y local (= x global, ângulo 0) e h = 0,20 em z local: A = 0,08 m²; Iy = b·h³/12 =
    0,40 × 0,008 / 12 = 2,6667e-4; Iz = h·b³/12 = 0,20 × 0,064 / 12 = 1,0667e-3. Viga 15 × 50: Iy = 0,15 × 0,125 / 12
    = 1,5625e-3; Iz = 0,50 × 0,003375 / 12 = 1,40625e-4. Modificadores (padrões do mapa de calibração): pilar ELU
    vertical (área × max(MULAXI 3, MULETR 10) = 10 desde a D-1054, decisão do Eng. Rodrigo em 30/11/2026, VTN do TQS;
    × 3 com o critério `portico_vtn` desligado; 0,8; 0,8; 1/100), ELU horizontal (1; 0,8; 0,8; 1/100), ELS (1; 1; 1; 1/100) (torção do pilar
    dividida por 100 como o TQS desde 30/11/2026, D-1052, decisão do Eng. Rodrigo); viga (1; 0,4; 0,4; 1/100)
    nos dois ELU e (1; 1; 1; 1/100) no ELS."""
    proj, ed, p1, _p2, v1 = _portico_simples()
    proj.criterios.append(Criterio("portico_inercia_lateral_sem_laje_alma", 0.0, "edifício", ed.id))   # D-2012 à parte
    s = portico.gerar(proj, ed)
    secoes = {x.id: x for x in s.secoes}
    (bp,), (bv,) = s.barras_de(p1.id), s.barras_de(v1.id)
    sp, sv = secoes[bp.secao_id], secoes[bv.secao_id]
    assert (sp.area, sp.iy, sp.iz) == pytest.approx((0.08, 0.40 * 0.2 ** 3 / 12, 0.20 * 0.4 ** 3 / 12))
    assert (sv.area, sv.iy, sv.iz) == pytest.approx((0.075, 0.15 * 0.5 ** 3 / 12, 0.50 * 0.15 ** 3 / 12))
    assert bp.v_ref == pytest.approx((0.0, 1.0, 0.0))         # z local do pilar na direção de h (ADR-0009, D)
    assert bv.v_ref == pytest.approx((0.0, 0.0, 1.0))         # z local da viga para cima
    assert dict(bp.modificadores) == {"ELU_vertical": (10.0, 0.8, 0.8, 0.01), "ELU_horizontal": (1.0, 0.8, 0.8, 0.01),
                                      "ELS": (1.0, 1.0, 1.0, 0.01)}
    esperado = {"ELU_vertical": (1.0, 0.4, 0.4, 0.01), "ELU_horizontal": (1.0, 0.4, 0.4, 0.01),
                "ELS": (1.0, 1.0, 1.0, 0.01)}
    mods = dict(bv.modificadores)
    assert set(mods) == set(esperado) and all(mods[k] == pytest.approx(esperado[k]) for k in esperado)


def test_criterios_mulaxi_e_divisor_da_viga():
    proj, ed, p1, _p2, v1 = _portico_simples()
    proj.criterios.append(Criterio("portico_mulaxi", 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("portico_vtn", 0.0, "edifício", ed.id))     # D-1054: só o MULAXI
    v1.divisor_torcao = 5.0                                      # a viga marcada usa o divisor dela
    s = portico.gerar(proj, ed)
    assert dict(s.barras_de(p1.id)[0].modificadores)["ELU_vertical"][0] == 1.0
    assert dict(s.barras_de(v1.id)[0].modificadores)["ELS"][3] == pytest.approx(0.2)


def test_divisor_de_flexao_da_viga_no_portico():
    """EO.5a (D-1362): o «FLE f» da viga no TQS (`Viga.divisor_flexao`, PB.8b) divide a inércia à flexão vertical (Iy)
    no pórtico: f = 0,5 → Iy × 2 nos três conjuntos (ELU 0,4 × 2 = 0,8; ELS 1 × 2 = 2); Iz e J ficam. A viga-faixa
    V901 100/30 da OBRA-3 tem FLE 0,5: com ela, o N do P105 no pórtico enrijecido passa de 2,52 a 3,69 tf contra
    3,77 tf do CARPIL.LST do TQS (caso 1)."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    proj.criterios.append(Criterio("portico_inercia_lateral_sem_laje_alma", 0.0, "edifício", ed.id))   # D-2012 à parte
    v1.divisor_flexao = 0.5
    mods = dict(portico.gerar(proj, ed).barras_de(v1.id)[0].modificadores)
    assert mods["ELU_vertical"] == pytest.approx((1.0, 0.8, 0.4, 0.01))
    assert mods["ELU_horizontal"] == pytest.approx((1.0, 0.8, 0.4, 0.01))
    assert mods["ELS"] == pytest.approx((1.0, 2.0, 1.0, 0.01))


def test_flexibilizacao_da_ligacao_marcada_nas_pontas():
    proj, ed, _p1, _p2, v1 = _portico_simples()
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert bv.mola_i is not None and bv.mola_i.lepmol == 1.5 and bv.mola_i.redmol == 1.0 and bv.mola_i.a_conferir
    proj.criterios.append(Criterio("portico_flexibilizar_ligacoes", 0.0, "edifício", ed.id))
    (bv,) = portico.gerar(proj, ed).barras_de(v1.id)
    assert bv.mola_i is None and bv.mola_j is None


def test_vinculos_da_base():
    """CT-D1 (D-185, D1-2): a base do pórtico do TQS V26 é a dos critérios do pórtico (.POR: EERRRE, UX, UY e RZ em
    mola de 50 000 tf/m e tf·m/rad, UZ, RX e RY presos), qualquer que seja o vínculo da aba Grelha/Pavimento. Em kN:
    o modelo do TQS tem E = Ecs/10 em tf/m² (D-260), então a mola equivalente é 50 000 × 10 = 500 000 kN/m."""
    proj, ed, p1, p2, _v1 = _portico_simples()
    p2.vinculo = "Articulado contínuo"
    s = portico.gerar(proj, ed)
    por_no = {v.no: v for v in s.vinculos}
    for x in (0.0, 5.0):
        base = next(n for n in s.nos if (n.x, n.z) == (x, 0.0))
        v = por_no[base.id]
        assert v.restricoes == (False, False, True, True, True, False) and not v.a_conferir
        assert dict(v.molas) == {"UX": 500000.0, "UY": 500000.0, "RZ": 500000.0}
    assert len(s.vinculos) == 2
    assert [d.elemento_id for d in s.diagnosticos if d.codigo == "K2-VINCULO-GRELHA"] == [p2.id]


def test_pilar_continuo_viga_no_meio_e_viga_apoiada_em_viga():
    """Três pilares em linha (0, 5 e 10 m) e V1 contínua por cima: o pilar do meio parte a V1 em duas barras.
    V2 sai do meio do 1.º vão (2,5; 0) para (2,5; 4) e apoia na V1 (encontro em T): mesma altura e DFS, então o nó é
    o mesmo (2,5; 0; 2,75). A outra ponta fica livre (balanço), com nó próprio. A V2 só tem esse apoio: pela D-1221
    (VI.10b, 05/12/2026, obra real) é um balanço que nasce na V1 e a ponta fica contínua; antes ficava rotulada
    (engaste_inicio = não, D-51), o que deixava o balanço girar livre (mecanismo no solver). Oráculo: nós = 3 bases + 3 topos + (2,5; 0; 2,75) + (2,5; 4;
    2,75) = 8; barras = 3 pilares + 3 da V1 (o nó da V2 parte o 1.º vão) + 1 da V2 = 7."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 10.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, 0.40, 0.20, fund, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)])
    v2 = el.Viga("V2", b=0.15, h=0.50, pontos=[(2.5, 0.0), (2.5, 4.0)])
    cob.vigas += [v1, v2]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert len(s.nos) == 8 and len(s.barras) == 7
    assert sorted(b.origem[0].intervalo for b in s.barras_de(v1.id)) == [(0.0, 2.5), (2.5, 5.0), (5.0, 10.0)]
    (b2,) = s.barras_de(v2.id)
    assert (s.no(b2.no_i).x, s.no(b2.no_i).y, s.no(b2.no_i).z) == pytest.approx((2.5, 0.0, 2.75))
    assert b2.liberacoes_i == (False,) * 6 and b2.liberacoes_j == (False,) * 6      # D-1221
    assert b2.offset_i is None and b2.offset_j is None


def test_vigas_de_alturas_diferentes_ligadas_por_elo_rigido():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, fund)
    _pilar(ed, "P2", 5.0, 0.0, 0.40, 0.20, fund, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    v2 = el.Viga("V2", b=0.15, h=0.30, pontos=[(2.5, 0.0), (2.5, 4.0)])   # nó em 3 − 0,15 = 2,85
    cob.vigas += [v1, v2]
    s = portico.gerar(proj, ed)
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido"]
    zs = sorted((s.no(elo.no_i).z, s.no(elo.no_j).z))
    assert zs == pytest.approx([2.75, 2.85])
    assert {o.elemento_id for o in elo.origem} == {v1.id, v2.id}


def test_pavimento_tipo_repetido_e_rebaixo_da_base():
    """Fundação (0 a 1,5 m) e tipo com 3 repetições de 3 m (1,5; 4,5; 7,5); pilar com rebaixo de 0,5 m na base e
    viga no tipo. Nós do pilar: −0,5 (base), 0 (planta da fundação, nó próprio do ajuste), 1,5; 4,5; 7,5 e o topo
    10,5 = 6 nós por pilar → 12; barras de pilar: 5 por pilar → 10; vigas: uma por ocorrência → 3."""
    # D-590: o lance do último tipo (7,5 → 10,5) chega a uma planta própria, a Cobertura em 10,5, sem elementos
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 1.5, "Fundação"), Pavimento("Tipo", 1.5, 3.0, "Tipo", repeticoes=3),
                         Pavimento("Cobertura", 10.5, 3.0, "Cobertura")])
    fund, tipo, _cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, tipo, rebaixo_base=0.5)
    _pilar(ed, "P2", 5.0, 0.0, 0.40, 0.20, fund, tipo)
    tipo.vigas.append(el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    s = portico.gerar(proj, ed)
    zs_p1 = sorted({round(n.z, 6) for n in s.nos if abs(n.x) < 1e-9})
    assert zs_p1 == [-0.5, 0.0, 1.5, 4.5, 7.5, 10.5]
    assert len(s.nos) == 11                     # P2 sem rebaixo: 0; 1,5; 4,5; 7,5; 10,5
    assert len(s.barras_de(p1.id)) == 5
    assert len(s.barras_de(tipo.vigas[0].id)) == 3
    assert sorted(o.ocorrencia for b in s.barras_de(tipo.vigas[0].id) for o in b.origem) == [1, 2, 3]
    base = next(n for n in s.nos if abs(n.x) < 1e-9 and abs(n.z + 0.5) < 1e-9)
    assert any(v.no == base.id for v in s.vinculos)


def test_excecao_numa_ocorrencia_muda_so_a_barra_dela():
    from estructo.modelo import comandos as cmd
    from estructo.modelo import pavimento_tipo as pt
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 1.5, "Fundação"), Pavimento("Tipo", 1.5, 3.0, "Tipo", repeticoes=3)])
    fund, tipo = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, tipo)
    _pilar(ed, "P2", 5.0, 0.0, 0.40, 0.20, fund, tipo)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    tipo.vigas.append(v1)
    cmd.Historico(proj).executar(pt.alterar_ocorrencia(ed, v1.id, tipo.id, 2, h=0.70))
    s = portico.gerar(proj, ed)
    secoes = {x.id: x for x in s.secoes}
    alturas = {b.origem[0].ocorrencia: dict(secoes[b.secao_id].dimensoes)["h"] for b in s.barras_de(v1.id)}
    assert alturas == {1: 0.50, 2: 0.70, 3: 0.50}


def test_pilar_nascendo_em_viga_sem_vinculo_e_sem_viga_da_erro():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Térreo"),
                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, ter, _cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, 0.40, 0.20, fund, fund)
    ter.vigas.append(el.Viga("VT", b=0.20, h=0.60, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    p3 = _pilar(ed, "P3", 3.0, 0.0, 0.20, 0.20, ter, ter, nasce_em="Viga")
    s = portico.gerar(proj, ed)
    assert s.erros == []
    base3 = next(n for n in s.nos if (round(n.x, 6), round(n.z, 6)) == (3.0, 3.0))
    assert not any(v.no == base3.id for v in s.vinculos)             # sem vínculo externo (D-20)
    vt = s.barras_de(ed.pavimentos[1].vigas[0].id)
    assert len(vt) == 2                                                # a VT é partida pelo pilar que nasce nela
    # viga de transição contínua sob o P3: sem mola de flexibilização e sem trecho rígido horizontal ali (D-51)
    em_p3 = [(b.mola_j, s.offset(b.offset_j)) if b.no_j == base3.id else (b.mola_i, s.offset(b.offset_i)) for b in vt]
    assert all(m is None for m, _o in em_p3)
    assert all(o is not None and o.vetor == pytest.approx((0.0, 0.0, -0.30), abs=TOL) for _m, o in em_p3)
    p3.x = 20.0                                                         # longe de qualquer viga
    # sem viga embaixo: o erro do nascimento e o do pilar solto no ar (mecanismo)
    assert sorted(d.codigo for d in portico.gerar(proj, ed).erros) == ["K2-NASCE-VIGA", "K2-SEM-APOIO"]


def test_pilar_nao_retangular_bloqueia_com_erro():
    proj, ed, p1, _p2, _v1 = _portico_simples()
    p1.forma = "Em L"
    s = portico.gerar(proj, ed)
    assert s.bloqueado and [d.codigo for d in s.erros] == ["K2-SECAO"] and s.erros[0].elemento_id == p1.id


def test_determinismo_ids_e_hash():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 10.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, 0.40, 0.20, fund, fund)
    cob.vigas += [el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)]),
                  el.Viga("V2", b=0.15, h=0.50, pontos=[(2.5, 0.0), (2.5, 4.0)])]
    a = portico.gerar(proj, ed)
    random.Random(7).shuffle(ed.pilares)
    cob.vigas.reverse()
    for p in ed.pilares:
        p.revisao += 3                                                  # outra revisão, mesmo conteúdo
    b = portico.gerar(proj, ed)
    assert a.hash == b.hash and len(a.hash) == 64
    assert [n.id for n in a.nos] == [n.id for n in b.nos]
    ed.pilares[0].lances[0].b = 0.50                                     # muda o conteúdo: muda o hash
    assert portico.gerar(proj, ed).hash != a.hash


def test_todos_os_gl_ativos_no_portico():
    proj, ed, *_ = _portico_simples()
    assert all(n.gl_ativos == TODOS_GL for n in portico.gerar(proj, ed).nos)


def test_viga_desenhada_ate_a_face_da_outra_apoia_nela():
    """V2 nasce na face da V1 (y = 0,075 = b/2 da V1), não no eixo: o encontro vale, no ponto (2,5; 0) da V1."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    v2 = el.Viga("V2", b=0.15, h=0.50, pontos=[(2.5, 0.075), (2.5, 4.0)])
    ed.pavimentos[1].vigas.append(v2)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    vigas_v1 = [b for b in s.barras_de(v1.id) if b.tipo == "portico"]
    assert len(vigas_v1) == 2                        # a V1 é partida em (2,5; 0)
    (b2,) = [b for b in s.barras_de(v2.id) if b.tipo == "portico"]
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido"]
    # elo de 7,5 cm em y entre a ponta da V2 (2,5; 0,075; 2,75) e o nó da V1 (2,5; 0; 2,75)
    assert sorted((s.no(n).y for n in (elo.no_i, elo.no_j))) == pytest.approx([0.0, 0.075])
    ligados = {elo.no_i, elo.no_j} & {b2.no_i, b2.no_j}
    assert ligados                                   # a V2 está presa na V1 (nó comum ou elo)


def test_apoio_declarado_sem_encontro_e_viga_solta_sao_erro():
    proj, ed, _p1, _p2, v1 = _portico_simples()
    solta = el.Viga("V9", b=0.15, h=0.50, pontos=[(20.0, 0.0), (25.0, 0.0)], apoios=[v1.id])
    ed.pavimentos[1].vigas.append(solta)
    codigos = sorted(d.codigo for d in portico.gerar(proj, ed).erros)
    assert codigos == ["K2-APOIO-SEM-ENCONTRO", "K2-SEM-APOIO"]


def test_criterio_por_pavimento_chega_na_barra():
    proj, ed, _p1, _p2, v1 = _portico_simples()
    proj.criterios.append(Criterio("portico_inercia_lateral_sem_laje_alma", 0.0, "edifício", ed.id))   # D-2012 à parte
    proj.criterios.append(Criterio("inercia_vigas", 0.7, "pavimento", ed.pavimentos[1].id))
    s = portico.gerar(proj, ed)
    assert dict(s.barras_de(v1.id)[0].modificadores)["ELU_horizontal"][1:3] == pytest.approx((0.7, 0.7))
    assert any(p.chave.startswith("inercia_vigas@") and p.valor == 0.7 for p in s.parametros)


def test_offset_com_a_viga_desenhada_pela_face():
    """V1 desenhada pela face superior em y = 0 (a viga fica à direita do sentido, para −y): eixo da seção em
    y = −0,075. Offset no P1 = (0,05; −0,075; −0,25), à mão: trecho rígido 0,20 − 0,15, excentricidade −b/2, vertical."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    v1.alinhamento = "Face superior"
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert s.offset(bv.offset_i).vetor == pytest.approx((0.05, -0.075, -0.25), abs=TOL)


# --- K.2b: seção T (P11) e diafragma (P16) ------------------------------------------------------------------------
def _com_laje(contorno=((0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)), espessura=0.10):
    proj, ed, p1, p2, v1 = _portico_simples()
    ed.pavimentos[1].lajes.append(el.Laje("L1", contorno=list(contorno), espessura=espessura))
    return proj, ed, p1, p2, v1


def _secao(s, b):
    return next(x for x in s.secoes if x.id == b.secao_id)


def test_mesa_colaborante_de_um_lado_com_bordo_livre():
    """Viga 15 × 50 de 5 m entre dois pilares (sem continuidade: a = ℓ = 5,0), laje de 10 cm só do lado +y até y = 3
    (bordo livre, b4 = 3 − 0,075 = 2,925). b3 = min(0,1·5,0; 2,925) = 0,50. Seção: alma 0,075 m² (z 0,25) e aba
    0,05 m² (z 0,05): A = 0,125; zc = (0,01875 + 0,0025)/0,125 = 0,17; Iy = 0,15·0,5³/12 + 0,075·0,08² + 0,5·0,1³/12
    + 0,05·0,12² = 2,8041667e-3. A barra fica no centroide: offset vertical −0,17 a partir do nó do pilar (cota 3)."""
    proj, ed, _p1, _p2, v1 = _com_laje()
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (bv,) = s.barras_de(v1.id)
    sec = _secao(s, bv)
    assert sec.forma == "T"
    assert sec.area == pytest.approx(0.125, rel=1e-12)
    assert sec.iy == pytest.approx(2.8041666666666667e-3, rel=1e-12)
    assert sorted(v for n, v in sec.dimensoes if n in ("b_esq", "b_dir")) == pytest.approx([0.0, 0.5])
    assert s.offset(bv.offset_i).vetor == pytest.approx((0.05, 0.0, -0.17), abs=TOL)
    assert s.offset(bv.offset_j).vetor == pytest.approx((-0.05, 0.0, -0.17), abs=TOL)


def test_mesa_maxima_e_fixa():
    """Máxima: sem o limite 0,1·a, a aba vai até o bordo: b = 2,925; A = 0,075 + 0,2925 = 0,3675;
    zc = (0,01875 + 0,2925·0,05)/0,3675 = 0,0908163. Fixa 0,95: aba de 0,95 − 0,15 = 0,80 no único lado com laje;
    A = 0,155; zc = (0,01875 + 0,004)/0,155 = 0,1467742."""
    proj, ed, _p1, _p2, v1 = _com_laje()
    v1.mesa = "Máxima"
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).area == pytest.approx(0.3675, rel=1e-12)
    assert s.offset(bv.offset_i).vetor[2] == pytest.approx(-0.033375 / 0.3675, abs=TOL)
    v1.mesa, v1.mesa_largura = "Fixa", 0.95
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).area == pytest.approx(0.155, rel=1e-12)
    assert s.offset(bv.offset_i).vetor[2] == pytest.approx(-0.02275 / 0.155, abs=TOL)


def test_mesa_limitada_pela_viga_vizinha():
    """Vigas 15 × 50 de 12 m em y = 0 e y = 2, laje entre elas: b2 = 2 − 0,15 = 1,85 (entre faces); a = 12 →
    0,1·a = 1,2 > 0,5·b2 = 0,925, então b1 = 0,925 em cada viga, do lado da laje."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (12.0, 0.0), (0.0, 2.0), (12.0, 2.0)), start=1):
        _pilar(ed, f"P{i}", x, y, 0.40, 0.20, fund, fund)
    va = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
    vb = el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.0), (12.0, 2.0)])
    cob.vigas += [va, vb]
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 2.0), (0.0, 2.0)], espessura=0.10))
    s = portico.gerar(proj, ed)
    for v in (va, vb):
        (b,) = s.barras_de(v.id)
        abas = dict(_secao(s, b).dimensoes)
        assert sorted((abas["b_esq"], abas["b_dir"])) == pytest.approx([0.0, 0.925])


def test_mesa_vao_entre_apoios_e_offset_no_no_da_viga():
    """V1 de (0, 0) a (10, 0) com pilares nas pontas; a V2 se apoia nela em (5, 0) (T, D-30), o que dá à V1 um nó
    próprio em z = 3 − 0,25 = 2,75, mas não parte o vão: a = ℓ = 10 (entre os pilares, sem continuidade). Laje só em
    x ∈ [0, 5], y ∈ [0, 3]: na barra [0; 5], aba = min(0,1·10; 2,925) = 1,0. A = 0,075 + 0,1 = 0,175;
    zc = (0,01875 + 0,005)/0,175 = 0,135714. No nó do encontro, offset vertical 0,25 − 0,135714. Barra [5; 10] sem laje:
    retangular, sem offset nesse nó."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (10.0, 0.0), (5.0, 3.0)), start=1):
        _pilar(ed, f"P{i}", x, y, 0.40, 0.20, fund, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)])
    v2 = el.Viga("V2", b=0.15, h=0.50, pontos=[(5.0, 0.0), (5.0, 3.0)])
    cob.vigas += [v1, v2]
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)], espessura=0.10))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    b1, b2 = sorted(s.barras_de(v1.id), key=lambda b: s.no(b.no_i).x)
    assert _secao(s, b1).area == pytest.approx(0.175, rel=1e-12)
    assert s.offset(b1.offset_j).vetor == pytest.approx((0.0, 0.0, 0.25 - 0.02375 / 0.175), abs=TOL)
    assert s.offset(b1.offset_j).motivo == "centroide_secao_t"
    assert _secao(s, b2).forma == "Retangular" and b2.offset_i is None


def test_mesa_com_continuidade_no_pilar_do_meio():
    """V1 de (0, 0) a (10, 0) com pilares em 0, 5 e 10 e laje dos dois vãos do lado +y até y = 3: cada vão tem uma
    ponta contínua (o pilar do meio), a = 0,75·5 = 3,75 e aba 0,375."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, x in enumerate((0.0, 5.0, 10.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, 0.40, 0.20, fund, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)])
    cob.vigas.append(v1)
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 3.0), (0.0, 3.0)], espessura=0.10))
    s = portico.gerar(proj, ed)
    for b in s.barras_de(v1.id):
        abas = dict(_secao(s, b).dimensoes)
        assert sorted((abas["b_esq"], abas["b_dir"])) == pytest.approx([0.0, 0.375])


def test_mesa_da_viga_de_transicao_nao_parte_o_vao():
    """Revisão do K.2b: viga 30 × 80 de 10 m entre P1 e P2, com P3 nascendo nela em x = 5 (carga, não apoio), e laje
    do lado +y até y = 3: a = ℓ = 10 (sem continuidade), aba = min(1,0; 3 − 0,15) = 1,0 nas duas barras."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura"),
                         Pavimento("Ático", 6.0, 3.0, "Cobertura")])
    fund, cob, atico = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.30, fund, fund)
    _pilar(ed, "P2", 10.0, 0.0, 0.40, 0.30, fund, fund)
    _pilar(ed, "P3", 5.0, 0.0, 0.20, 0.20, cob, cob, nasce_em="Viga")
    v1 = el.Viga("V1", b=0.30, h=0.80, pontos=[(0.0, 0.0), (10.0, 0.0)])
    cob.vigas.append(v1)
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (10.0, 0.0), (10.0, 3.0), (0.0, 3.0)], espessura=0.10))
    s = portico.gerar(proj, ed)
    barras = s.barras_de(v1.id)
    assert len(barras) == 2
    for b in barras:
        abas = dict(_secao(s, b).dimensoes)
        assert sorted((abas["b_esq"], abas["b_dir"])) == pytest.approx([0.0, 1.0])


def test_mesa_fixa_com_laje_grossa_e_diafragma_sem_mesa():
    """Revisão do K.2b: viga 15 × 20 (faixa) com laje de 20 cm e mesa "Fixa": sem aba (hf ≥ h), com aviso, sem
    exceção; o diafragma (P16) vale mesmo sem mesa (há laje ao lado): fIz = 10."""
    proj, ed, _p1, _p2, v1 = _com_laje(espessura=0.20)
    v1.h, v1.mesa, v1.mesa_largura = 0.20, "Fixa", 0.95
    # o P16 como multiplicador (regra antiga); no Modelo IV o padrão passou a 10 m⁴ fixos (D-1936)
    proj.criterios.append(Criterio("portico_inercia_lateral_vigas", 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).forma == "Retangular"
    assert "K2-MESA-ESPESSURA" in {d.codigo for d in s.diagnosticos}
    assert {c: m[2] for c, m in bv.modificadores} == {"ELS": 10.0, "ELU_horizontal": 10.0, "ELU_vertical": 10.0}


def test_viga_com_mesas_de_espessuras_diferentes():
    """Alma 0,20 × 0,50, abas de 0,30 com 10 cm (esquerda) e 12 cm (direita): A = 0,10 + 0,03 + 0,036 = 0,166;
    zc = (0,10·0,25 + 0,03·0,05 + 0,036·0,06)/0,166 = 0,02866/0,166 = 0,1726506; J = soma dos retângulos."""
    from estructo.geometria import secoes as sec
    p = sec.viga_com_mesas(0.20, 0.50, 0.30, 0.10, 0.30, 0.12)
    assert p.area == pytest.approx(0.166, rel=1e-12)
    assert p.zc == pytest.approx(0.02866 / 0.166, rel=1e-12)
    assert p.j == pytest.approx(sec.j_retangulo(0.2, 0.5) + sec.j_retangulo(0.3, 0.1) + sec.j_retangulo(0.3, 0.12))
    assert p.j_aproximado and p.iyz != 0.0


def test_sem_secao_t_e_diafragma():
    """Critério P11 desligado: seção retangular e offset −0,25. P16: a barra com laje ao lado tem a inércia lateral
    (fIz) multiplicada por 10 em todos os conjuntos; com o fator 1, volta ao redutor do conjunto."""
    proj, ed, _p1, _p2, v1 = _com_laje()
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    # o P16 como multiplicador (regra antiga); no Modelo IV o padrão passou a 10 m⁴ fixos (D-1936)
    proj.criterios.append(Criterio("portico_inercia_lateral_vigas", 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (bv,) = s.barras_de(v1.id)
    assert _secao(s, bv).forma == "Retangular"
    assert s.offset(bv.offset_i).vetor == pytest.approx((0.05, 0.0, -0.25), abs=TOL)
    assert {c: m[2] for c, m in bv.modificadores} == {"ELS": 10.0, "ELU_horizontal": 10.0, "ELU_vertical": 10.0}
    proj.criterios.append(Criterio("portico_diafragma_fator_iz", 1.0, "edifício", ed.id))
    (bv,) = portico.gerar(proj, ed).barras_de(v1.id)
    assert {c: m[2] for c, m in bv.modificadores} == {"ELS": 1.0, "ELU_horizontal": 0.4, "ELU_vertical": 0.4}


# --- K.2c: pilar poligonal e canto em L face a face ---------------------------------------------------------------
def _pilar_poligonal(ed, nome, x, y, vertices, nasce, morre):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, forma="Poligonal")
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.poligono = list(vertices)
    ed.pilares.append(p)
    return p


def test_pilar_poligonal_retangular_igual_ao_retangulo():
    """Polígono 0,40 × 0,20 centrado (ângulo 0): mesmas A = 0,08, Iy = 0,40·0,20³/12 = 2,6667e-4 e
    Iz = 0,20·0,40³/12 = 1,0667e-3 do pilar retangular; J do retângulo (um só na decomposição, exato como no pilar
    retangular): a·b³·[1/3 − 0,21·(b/a)·(1 − b⁴/(12a⁴))] com a = 0,40, b = 0,20 (Roark, tabela 10.7, caso 4).
    CT-D1-0 (D-180): no pórtico o TQS grava J = 1,0·10⁻⁵ em todo pilar poligonal (torção desprezada); o J da seção
    continua conferido em test_torcao_numerica."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar_poligonal(ed, "P1", 1.0, 2.0, [(-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1)], fund, fund)
    s = portico.gerar(proj, ed)
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert sec.forma == "Poligonal" and not sec.j_aproximado and sec.fonte == "tqs_torcao_desprezada"
    assert sec.area == pytest.approx(0.08, rel=1e-12)
    assert sec.iy == pytest.approx(0.4 * 0.2 ** 3 / 12, rel=1e-12)
    assert sec.iz == pytest.approx(0.2 * 0.4 ** 3 / 12, rel=1e-12)
    assert sec.j == J_TQS_POLIGONAL
    assert (s.no(b.no_i).x, s.no(b.no_i).y) == pytest.approx((1.0, 2.0))


def test_pilar_em_l_poligonal():
    """L de abas 0,60 com 0,20 de espessura, vértices a partir do canto (0, 0): A = 0,12 + 0,08 = 0,20; centroide
    (0,22; 0,22). Iy = [0,6·0,2³/12 + 0,12·0,12²] + [0,2·0,4³/12 + 0,08·0,18²] = 0,002128 + 0,0036587 = 0,0057867 = Iz;
    Iyz = 0,12·(0,08)(−0,12) + 0,08·(−0,12)(0,18) = −0,00288; eixos principais a 45° (Iy = Iz). J pela soma dos
    retângulos ficou para a seção; no pórtico, J = 1,0·10⁻⁵ (CT-D1, D-180: o pilar em L do .POR do TQS V26 tem
    A = 0,20, as inércias nos eixos principais e esse J simbólico)."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    vert = [(0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6)]
    p = _pilar_poligonal(ed, "P1", 0.0, 0.0, vert, fund, fund)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert sec.area == pytest.approx(0.20, rel=1e-12)
    assert (s.no(b.no_i).x, s.no(b.no_i).y) == pytest.approx((0.22, 0.22), abs=1e-12)
    assert sec.iy == pytest.approx(0.002128 + 0.2 * 0.4 ** 3 / 12 + 0.08 * 0.18 ** 2, rel=1e-9)
    assert sec.iz == pytest.approx(sec.iy, rel=1e-12)
    assert sec.iyz == pytest.approx(-0.00288, rel=1e-9)
    assert sec.angulo_principal == pytest.approx(math.pi / 4, abs=1e-12)
    assert sec.j == J_TQS_POLIGONAL and not sec.j_aproximado


def test_pilar_poligonal_girado_igual_ao_retangular_girado():
    """Retângulo 0,40 × 0,20 desenhado como polígono girado 30° e pilar com ângulo 30°: nos eixos locais é o mesmo
    retângulo: Iy = 2,6667e-4, Iz = 1,0667e-3, Iyz = 0, ângulo principal 0, v_ref = (−sen 30°, cos 30°, 0) (z local)."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    a = math.radians(30)
    c, s_ = math.cos(a), math.sin(a)
    vert = [(u * c - w * s_, u * s_ + w * c) for u, w in ((-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1))]
    p = _pilar_poligonal(ed, "P1", 0.0, 0.0, vert, fund, fund)
    p.angulo = a
    s = portico.gerar(proj, ed)
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert (sec.iy, sec.iz) == pytest.approx((0.4 * 0.2 ** 3 / 12, 0.2 * 0.4 ** 3 / 12), rel=1e-9)
    assert sec.iyz == 0.0 and sec.angulo_principal == 0.0
    assert b.v_ref == pytest.approx((-s_, c, 0.0), abs=1e-9)


def test_pilar_poligonal_com_lado_inclinado():
    """K.2e5a (D-180): o trapézio, antes erro K2-SECAO, passa. Triângulo equilátero de lado 0,5 (ângulo 0):
    A = √3/4·0,25 = 0,10825; Iy = Iz = √3·a⁴/96. J no pórtico = 1,0·10⁻⁵, o do TQS (CT-D1-0); o J numérico da seção
    (√3·a⁴/80, Timoshenko & Goodier) segue conferido em test_torcao_numerica."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    _pilar_poligonal(ed, "P1", 0.0, 0.0, [(0.0, 0.0), (0.6, 0.0), (0.4, 0.3), (0.0, 0.3)], fund, fund)
    assert "K2-SECAO" not in {d.codigo for d in portico.gerar(proj, ed).erros}
    ed.pilares.clear()
    a, h = 0.5, 0.5 * math.sqrt(3) / 2
    p = _pilar_poligonal(ed, "P1", 0.0, 0.0, [(0.0, 0.0), (a, 0.0), (a / 2, h)], fund, fund)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(p.id)
    sec = next(x for x in s.secoes if x.id == b.secao_id)
    assert sec.fonte == "tqs_torcao_desprezada" and not sec.j_aproximado
    assert sec.area == pytest.approx(math.sqrt(3) / 4 * a * a, rel=1e-12)
    assert (sec.iy, sec.iz) == pytest.approx((math.sqrt(3) * a ** 4 / 96,) * 2, rel=1e-9)
    assert sec.j == J_TQS_POLIGONAL


def test_pilar_em_l_sem_poligono_continua_erro():
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    _pilar(ed, "P1", 0.0, 0.0, 0.4, 0.2, fund, fund, forma="Em L")
    assert "K2-SECAO" in {d.codigo for d in portico.gerar(proj, ed).erros}


def test_canto_em_l_face_a_face_sem_pilar():
    """V1 (eixo y = 0, de x = 0 a 5) e V2 (eixo x = 0, desenhada da face da V1, de y = 0,1 a 4), 20 × 50, sem pilar no
    canto: as retas dos eixos se cortam em (0, 0), a 0 da ponta da V1 e a 0,1 = b/2 da ponta da V2. Encontro em L: nó
    da V1 em (0; 0; 2,75), nó da V2 em (0; 0,1; 2,75) e elo rígido de 0,1 m entre eles."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 5.0, 0.0, 0.2, 0.2, fund, fund)
    _pilar(ed, "P2", 0.0, 4.0, 0.2, 0.2, fund, fund)
    v1 = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    v2 = el.Viga("V2", b=0.20, h=0.50, pontos=[(0.0, 0.1), (0.0, 4.0)])
    cob.vigas += [v1, v2]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido"]
    pontos = sorted((round(s.no(n).x, 9), round(s.no(n).y, 9), round(s.no(n).z, 9)) for n in (elo.no_i, elo.no_j))
    assert pontos == [(0.0, 0.0, 2.75), (0.0, 0.1, 2.75)]
    assert elo.origem[0].motivo == "encontro_vigas"


def test_vigas_quase_colineares_com_folga_nao_viram_canto():
    """V1 (0, 0)–(5, 0) e V2 (5,05; 0)–(10; 0,2): ângulo de ~2°, abaixo dos 30° do canto em L; sem encontro (sem elo).
    Sem pilar nas pontas soltas: o corte (5,05; 0) fica a 0,05 da ponta da V1, dentro da meia largura, e só a regra
    dos 30° descarta o canto."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund)
    _pilar(ed, "P2", 10.0, 0.2, 0.2, 0.2, fund, fund)
    cob.vigas += [el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]),
                  el.Viga("V2", b=0.20, h=0.50, pontos=[(5.05, 0.0), (10.0, 0.2)])]
    assert [b for b in portico.gerar(proj, ed).barras if b.tipo == "elo_rigido"] == []


def test_canto_em_l_com_outro_encontro_do_mesmo_par():
    """V2 em polilinha (0; 0,1)–(0; 3)–(3; 3)–(3; −1) cruza a V1 (0, 0)–(6, 0) em (3, 0) (X) e começa na face dela em
    (0; 0,1): os dois encontros entram; o canto em (0, 0) liga por elo de 0,1 m."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 6.0, 0.0, 0.2, 0.2, fund, fund)
    _pilar(ed, "P2", 3.0, -1.0, 0.2, 0.2, fund, fund)
    cob.vigas += [el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]),
                  el.Viga("V2", b=0.20, h=0.50, pontos=[(0.0, 0.1), (0.0, 3.0), (3.0, 3.0), (3.0, -1.0)])]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    elos = [b for b in s.barras if b.tipo == "elo_rigido"]
    assert len(elos) == 1
    pts = sorted((round(s.no(n).x, 9), round(s.no(n).y, 9)) for n in (elos[0].no_i, elos[0].no_j))
    assert pts == [(0.0, 0.0), (0.0, 0.1)]


def test_canto_em_l_obliquo_desenhado_ate_a_face():
    """K.2d (D-61): V2 a 60° (eixo pela origem, direção (cos 60°, sen 60°)) e V1 no eixo y = 0, ambas 20 × 50, cada
    uma desenhada até a face da outra. A face da V2 do lado da V1 é a reta 0,866·x − 0,5·y = 0,1: em y = 0, x = 0,1 /
    sen 60° = 0,11547 (ponta da V1). A face superior da V1 é y = 0,1: no eixo da V2, t = 0,1 / sen 60° = 0,11547 →
    (0,057735; 0,1) (ponta da V2). As duas pontas ficam a b/(2·sen 60°) = 0,11547 do corte dos eixos (0, 0), além da
    meia largura (0,1) do canto a 90°. Encontro em L: elo rígido entre as duas pontas, de comprimento
    √(0,057735² + 0,1²) = 0,11547 m."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    c, s_ = math.cos(math.radians(60)), math.sin(math.radians(60))
    x1 = 0.1 / s_
    p2 = (0.1 / s_ * c, 0.1)
    _pilar(ed, "P1", 5.0, 0.0, 0.2, 0.2, fund, fund)
    _pilar(ed, "P2", 4.0 * c, 4.0 * s_, 0.2, 0.2, fund, fund)
    cob.vigas += [el.Viga("V1", b=0.20, h=0.50, pontos=[(x1, 0.0), (5.0, 0.0)]),
                  el.Viga("V2", b=0.20, h=0.50, pontos=[p2, (4.0 * c, 4.0 * s_)])]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (elo,) = [b for b in s.barras if b.tipo == "elo_rigido"]
    pts = sorted((s.no(n).x, s.no(n).y) for n in (elo.no_i, elo.no_j))
    assert pts == [pytest.approx(p2, abs=1e-9), pytest.approx((x1, 0.0), abs=1e-9)]
    assert math.dist(*pts) == pytest.approx(0.1 / s_, rel=1e-9)


def _planta_com_laje(repeticoes=2):
    """Laje 4 × 2,5 m (h 12) com vigas 20 × 50 nos quatro lados e pilares 20 × 20 nos cantos, da Fundação ao Tipo."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                         Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=repeticoes)])
    fund, tipo = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, 0.2, 0.2, fund, tipo)
    for nome, pts in {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
                      "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}.items():
        tipo.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    tipo.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    return proj, ed, tipo


def test_diafragma_mestre_escravo_por_ocorrencia():
    """K.2d (Q3 (a), D-61), critério ligado: uma restrição por ocorrência do Tipo (cotas 3 e 6 m); a Fundação não tem
    laje e fica sem. Mestre no centroide da laje, (2,0; 1,25), na cota da planta; escravos: os nós dos quatro pilares
    na cota, onde as vigas se apoiam (o mestre não é escravo de ninguém), em UX, UY e RZ. O P16 fica desligado (as
    barras de viga sem o multiplicador da inércia lateral)."""
    proj, ed, tipo = _planta_com_laje()
    proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert [(d.planta_id, d.ocorrencia, d.gl) for d in sorted(s.diafragmas, key=lambda d: d.ocorrencia)] == \
        [(tipo.id, 1, ("UX", "UY", "RZ")), (tipo.id, 2, ("UX", "UY", "RZ"))]
    for d in s.diafragmas:
        cota = 3.0 * d.ocorrencia
        m = s.no(d.mestre)
        assert (m.x, m.y, m.z) == pytest.approx((2.0, 1.25, cota), abs=1e-9)
        pts = sorted((round(s.no(n).x, 9), round(s.no(n).y, 9), round(s.no(n).z, 9)) for n in d.escravos)
        assert pts == [(0.0, 0.0, cota), (0.0, 2.5, cota), (4.0, 0.0, cota), (4.0, 2.5, cota)]
    assert len({n for d in s.diafragmas for n in d.escravos}) == 8
    vigas = {v.id for v in tipo.vigas}
    for b in s.barras:
        if b.origem and b.origem[0].elemento_id in vigas:
            assert all(m[1][1] == m[1][2] for m in b.modificadores)       # Iz com o mesmo fator do Iy (sem P16)
    assert "K2-DIAFRAGMA" in {d.codigo for d in s.diagnosticos}


def test_diafragma_com_furo_e_desligado_por_padrao():
    """Furo de 1 × 1 em [2,5; 3,5] × [0,5; 1,5]: centroide da laje (10 × (2; 1,25) − 1 × (3; 1)) / 9 = (17; 11,5) / 9 =
    (1,8889; 1,2778). Sem o critério (padrão 0), nenhum diafragma: vale o P16."""
    proj, ed, tipo = _planta_com_laje(repeticoes=1)
    tipo.lajes[0].furos.append([(2.5, 0.5), (3.5, 0.5), (3.5, 1.5), (2.5, 1.5)])
    assert portico.gerar(proj, ed).diafragmas == ()
    proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    (d,) = portico.gerar(proj, ed).diafragmas
    m = portico.gerar(proj, ed).no(d.mestre)
    assert (m.x, m.y) == pytest.approx((17.0 / 9.0, 11.5 / 9.0), rel=1e-9)


def test_diafragma_nao_prende_no_com_apoio():
    """Revisão do K.2d (seção 10, restrição contraditória): laje e vigas baldrame na Fundação (cota 0), onde os pilares
    têm a base. Com a base padrão (molas em UX, UY e RZ, P18), mola não conflita com o mestre: os quatro nós entram.
    Com as molas da base zeradas (0 = restrito, como no TQS: UX e UY presos), os quatro nós de apoio ficam fora do
    diafragma, com aviso; sem escravo nenhum, a Fundação fica sem mestre. O Tipo (cota 3) continua com o seu."""
    proj, ed, tipo = _planta_com_laje(repeticoes=1)
    fund = ed.pavimentos[0]
    for nome, pts in {"VB1": [(0.0, 0.0), (4.0, 0.0)], "VB2": [(0.0, 2.5), (4.0, 2.5)]}.items():
        fund.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    fund.lajes.append(el.Laje("LB", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert sorted(len(d.escravos) for d in s.diafragmas) == [4, 4]          # molas: a Fundação tem o seu mestre
    for chave in ("portico_mola_base_horizontal", "portico_mola_base_torcao"):   # critérios (regra de 13/11/2026)
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert [d.planta_id for d in s.diafragmas] == [tipo.id]
    apoiados = {v.no for v in s.vinculos}
    assert not apoiados & {n for d in s.diafragmas for n in d.escravos}
    assert any(d.codigo == "K2-DIAFRAGMA" and "com apoio" in d.mensagem for d in s.diagnosticos)


def test_canto_em_l_obtuso_e_trinta_graus():
    """D-61: a tolerância b/(2·sen α) vale para o ângulo entre as retas dos eixos, seja o canto agudo ou obtuso. A
    120° (sen = 0,866), V2 desenhada até a face da V1 (y = 0,1): ponta da V2 em t = 0,1/0,866 = 0,11547 da origem,
    (−0,057735; 0,1); V1 até a face da V2: x = 0,11547. Elo entre as pontas: √(0,173205² + 0,1²) = 0,2 m.
    A 30° exatos (sen = 0,5), o canto entra: tolerância 0,2 m."""
    for graus, elo_esperado in ((120.0, 0.2), (30.0, None)):
        proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
        fund, cob = ed.pavimentos
        c, s_ = math.cos(math.radians(graus)), math.sin(math.radians(graus))
        x1 = 0.1 / s_
        p2 = (0.1 / s_ * c, 0.1)
        _pilar(ed, "P1", 5.0, 0.0, 0.2, 0.2, fund, fund)
        _pilar(ed, "P2", 4.0 * c, 4.0 * s_, 0.2, 0.2, fund, fund)
        cob.vigas += [el.Viga("V1", b=0.20, h=0.50, pontos=[(x1, 0.0), (5.0, 0.0)]),
                      el.Viga("V2", b=0.20, h=0.50, pontos=[p2, (4.0 * c, 4.0 * s_)])]
        s = portico.gerar(proj, ed)
        (elo,) = [b for b in s.barras if b.tipo == "elo_rigido"]
        pts = [(s.no(n).x, s.no(n).y) for n in (elo.no_i, elo.no_j)]
        assert {tuple(round(v, 6) for v in q) for q in pts} == {tuple(round(v, 6) for v in p2), (round(x1, 6), 0.0)}
        if elo_esperado is not None:
            # os nós saem arredondados a 1e-9 m (ct.arred): o comprimento do elo carrega esse arredondamento
            assert math.dist(*pts) == pytest.approx(elo_esperado, abs=1e-8)


def test_mesa_vizinha_pela_folga_laje_viga():
    """K.3d4: a vizinha da mesa usa o critério `grelha_folga_laje_viga`. Vigas 15 × 50 de 12 m em y = 0 e y = 2,105; a
    laje vai até y = 2,00, 3 cm antes da face da V2 (2,03). O fim da laje fica a 0,105 do eixo da V2.
    Folga 0,02: 0,075 + 0,02 = 0,095 < 0,105, sem vizinha, bordo livre: b1 = min(0,1·12; 2,00 − 0,075) = 1,2.
    Folga 0,04: 0,115 ≥ 0,105, vizinha: b2 = 2,00 − 0,075 = 1,925 e b1 = min(1,2; 0,5·1,925) = 0,9625.
    O valor de edifício vai aos parâmetros do snapshot."""
    def caso(folga=None):
        proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
        fund, cob = ed.pavimentos
        for i, (x, y) in enumerate(((0.0, 0.0), (12.0, 0.0), (0.0, 2.105), (12.0, 2.105)), start=1):
            _pilar(ed, f"P{i}", x, y, 0.40, 0.20, fund, fund)
        va = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
        cob.vigas += [va, el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.105), (12.0, 2.105)])]
        cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 2.0), (0.0, 2.0)], espessura=0.10))
        if folga is not None:
            proj.criterios.append(Criterio("grelha_folga_laje_viga", folga, "edifício", ed.id))
        s = portico.gerar(proj, ed)
        (b,) = s.barras_de(va.id)
        abas = dict(_secao(s, b).dimensoes)
        return s, sorted((abas["b_esq"], abas["b_dir"]))
    s, abas = caso()
    assert abas == pytest.approx([0.0, 1.2])
    assert {p.chave: p.valor for p in s.parametros}["grelha_folga_laje_viga"] == 0.02
    s, abas = caso(0.04)
    assert abas == pytest.approx([0.0, 0.9625])
    assert {p.chave: p.valor for p in s.parametros}["grelha_folga_laje_viga"] == 0.04


def test_viga_desenhada_de_face_a_face_do_pilar():
    """K.7 (Mod-Padrão): a viga começa e termina exatamente na face dos pilares (eixo de x = 0,20 a 4,80; pilares
    40 × 20 centrados em x = 0 e x = 5). Sem trecho dentro do pilar não há trecho rígido: o offset vai do nó do
    pilar à ponta do eixo, (±0,20; 0; −0,25), e o trecho deformável é o vão livre, 4,60 m. Antes o eixo sobre a face
    contava como "dentro" e a barra sumia (K2-BARRA-CURTA). Desde a D-1968 o padrão (como o TQS) leva o trecho
    deformável até a face − 0,3·h também no retangular (`test_portico_ligacao_face_retangular_d1968.py`); este teste
    confere a regra antiga, com o critério em 0."""
    proj, ed, _p1, _p2, v1 = _portico_simples()
    proj.criterios.append(Criterio("portico_trecho_rigido_face_retangular", 0.0, "edifício", ed.id))
    v1.pontos = [(0.20, 0.0), (4.80, 0.0)]
    s = portico.gerar(proj, ed)
    assert not [d for d in s.diagnosticos if d.codigo in ("K2-BARRA-CURTA", "K2-TRECHO-NULO")]
    (bv,) = s.barras_de(v1.id)
    oi, oj = s.offset(bv.offset_i), s.offset(bv.offset_j)
    assert oi.vetor == pytest.approx((0.20, 0.0, -0.25), abs=TOL)
    assert oj.vetor == pytest.approx((-0.20, 0.0, -0.25), abs=TOL)
    ni, nj = s.no(bv.no_i), s.no(bv.no_j)
    a = (ni.x + oi.vetor[0], ni.y + oi.vetor[1], ni.z + oi.vetor[2])
    b = (nj.x + oj.vetor[0], nj.y + oj.vetor[1], nj.z + oj.vetor[2])
    assert math.dist(a, b) == pytest.approx(4.60, abs=TOL)


def test_base_do_portico_por_pilar():
    """D-185 (TQS, aba Pórtico do pilar; hipótese: na D1-3 a articulação não chegou ao .POR): "Articular o pilar: Base" solta RX e RY; os coeficientes de mola do
    pilar trocam os dos critérios, e 0 = restrito."""
    proj, ed, p1, p2, _v1 = _portico_simples()
    p1.base_articulada_portico = True
    p2.mola_base_horizontal, p2.mola_base_torcao = 0.0, 1234.0
    s = portico.gerar(proj, ed)
    por_no = {v.no: v for v in s.vinculos}
    b1 = por_no[next(n for n in s.nos if (n.x, n.z) == (0.0, 0.0)).id]
    b2 = por_no[next(n for n in s.nos if (n.x, n.z) == (5.0, 0.0)).id]
    assert b1.restricoes == (False, False, True, False, False, False)
    assert dict(b1.molas) == {"UX": 500000.0, "UY": 500000.0, "RZ": 500000.0}
    assert b2.restricoes == (True, True, True, True, True, False) and dict(b2.molas) == {"RZ": 1234.0}


def test_viga_sem_apoios_recebe_as_outras_sem_rotula_d1220():
    """VI.10b (D-1220, obra real em que o TQS avisa «Viga sem apoios»): VS (0;0)→(0;4) não tem pilar, muro, apoio
    declarado nem se apoia em outra viga; VA (0;0)→(5;0) e VB (0;4)→(5;4) se apoiam nela (apoio declarado) e no outro
    extremo nos pilares P1 (5;0) e P2 (5;4). Com a rótula do giro em torno do y local nas pontas de VA e VB sobre VS, o
    conjunto VS gira como corpo rígido em torno do próprio eixo (só a torção da VS liga os dois cantos: mecanismo).
    Oráculo: as pontas de VA e VB sobre VS ficam contínuas (liberações nulas), VS ganha o aviso K2-VIGA-SEM-APOIO, e a
    ponta apoiada numa viga que tem pilar continua rotulada (teste acima)."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 5.0, 0.0, 0.20, 0.20, fund, fund)
    _pilar(ed, "P2", 5.0, 4.0, 0.20, 0.20, fund, fund)
    vs = el.Viga("VS", b=0.10, h=0.50, pontos=[(0.0, 0.0), (0.0, 4.0)])
    va = el.Viga("VA", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)], apoios=[vs.id])
    vb = el.Viga("VB", b=0.15, h=0.50, pontos=[(0.0, 4.0), (5.0, 4.0)], apoios=[vs.id])
    cob.vigas += [vs, va, vb]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    for v in (va, vb):
        for b in s.barras_de(v.id):
            assert b.liberacoes_i == (False,) * 6 and b.liberacoes_j == (False,) * 6
    assert [d.elemento_id for d in s.diagnosticos if d.codigo == "K2-VIGA-SEM-APOIO"] == [vs.id]


def test_balanco_apoiado_so_em_viga_fica_continuo_d1221():
    """VI.10b (D-1221, obra real): V1 (0;0)→(5;0) nos pilares P1 e P2; VB (2,5;0)→(2,5;2) tem como único apoio a V1
    (apoio declarado) e a outra ponta livre: é um balanço que nasce na V1. Com a rótula no encontro o balanço gira livre
    (mecanismo). Oráculo: a barra da VB fica sem liberações e o aviso K2-BALANCO-EM-VIGA aponta a VB; uma viga com
    dois apoios em vigas continua rotulada nas pontas (D-51, teste do encontro em T acima)."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.20, fund, fund)
    _pilar(ed, "P2", 5.0, 0.0, 0.20, 0.20, fund, fund)
    v1 = el.Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    vb = el.Viga("VB", b=0.15, h=0.50, pontos=[(2.5, 0.0), (2.5, 2.0)], apoios=[v1.id])
    cob.vigas += [v1, vb]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (b,) = s.barras_de(vb.id)
    assert b.liberacoes_i == (False,) * 6 and b.liberacoes_j == (False,) * 6
    assert [d.elemento_id for d in s.diagnosticos if d.codigo == "K2-BALANCO-EM-VIGA"] == [vb.id]
