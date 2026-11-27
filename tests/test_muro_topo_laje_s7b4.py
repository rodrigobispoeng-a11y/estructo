"""S.7b4: a laje apoiada no muro integrado trava o topo do fuste pelo diafragma da planta (D-193 item 5). Oráculos:

1. Ligação (por construção): os nós do topo ao alcance da laje entram como escravos do diafragma da ocorrência, em UX,
   UY e RZ; topo abaixo do fundo da laje ou longe dela fica livre, com aviso; laje só sobre parte do muro trava só
   essa parte.
2. Simetria, exato: dois muros iguais frente a frente, ligados pela laje entre eles, com o mesmo empuxo triangular
   empurrando os dois para dentro. O carregamento é simétrico em relação aos planos y = D/2 e x = L/2, então o mestre
   do diafragma não se move (UX = UY = RZ = 0) e cada muro trabalha como se o topo tivesse apoio em UX, UY e RZ em cada
   nó. O modelo de referência é o muro sozinho com esses apoios explícitos: as reações na base são as mesmas.
3. Viga apoiada-engastada (aproximado, Beer e Johnston, *Mechanics of Materials*, apêndice D, ou cálculo à mão abaixo):
   carga triangular de p0 no engaste a 0 no apoio, vão L: o balanço (engaste só) tem flecha na ponta p0·L⁴/(30·EI); a
   reação R do apoio dá R·L³/(3·EI); igualando, R = p0·L/10, e a base fica com p0·L/2 − p0·L/10 = 0,4·p0·L por metro.
   Na placa entram a deformação por cortante (φ = 12EI/(κGAL²) ≈ 0,017 com t/L = 0,2/2,6) e as bordas verticais
   livres; tolerância de 3 %, fixada antes de rodar.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu

L, D, H, H_BASE, T, P0 = 4.0, 4.0, 3.0, 0.4, 0.2, 30.0


def _muro(nome, pontos, dfs=0.0):
    return mu.Muro(nome=nome, pontos=pontos, altura=H, altura_base=H_BASE, largura_base=2.0, ponta=0.3,
                   espessura_topo=T, espessura_base=T, dfs=dfs, integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0,
                   lado_aterro="Direito")


def _projeto(muros, lajes=(), engastada=False, diafragma=None, rebaixo=0.0):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    pav = ed.pavimentos[0]
    pav.muros.extend(muros)
    for k, c in enumerate(lajes):
        pav.lajes.append(el.Laje(f"L{k + 1}", contorno=c, espessura=0.12, rebaixo=rebaixo))
    proj = Projeto(edificios=[ed])
    if engastada:
        proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    if diafragma is not None:
        proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", diafragma, "edifício", ed.id))
    return proj, ed


def _topo(s, muro_id):
    z = max(s.no(n).z for c in s.cascas if c.origem[0].elemento_id == muro_id for n in c.nos)
    return {n for c in s.cascas if c.origem[0].elemento_id == muro_id for n in c.nos if abs(s.no(n).z - z) < 1e-9}


def _codigos(s):
    return {d.codigo for d in s.diagnosticos}


def test_laje_trava_o_topo_pelo_diafragma():
    m = _muro("M1", [(0.0, 0.0), (L, 0.0)])
    proj, ed = _projeto([m], [[(0.0, 0.0), (L, 0.0), (L, D), (0.0, D)]])
    s = portico.gerar(proj, ed)
    assert s.erros == []
    (d,) = s.diafragmas                       # P16 por padrão: o diafragma só nesta planta, pelo muro (D-197)
    assert d.gl == ("UX", "UY", "RZ") and set(d.escravos) == _topo(s, m.id)
    assert "S7-MURO-DIAFRAGMA" in _codigos(s) and "S7-MURO-TOPO" not in _codigos(s)
    proj, ed = _projeto([m], [[(0.0, 0.0), (L, 0.0), (L, D), (0.0, D)]], diafragma=1.0)
    s = portico.gerar(proj, ed)
    (d,) = s.diafragmas
    assert set(d.escravos) == _topo(s, m.id) and "S7-MURO-DIAFRAGMA" not in _codigos(s)


def test_topo_livre_longe_da_laje_ou_abaixo_dela():
    longe = [(0.0, 1.0), (L, 1.0), (L, D), (0.0, D)]
    proj, ed = _projeto([_muro("M1", [(0.0, 0.0), (L, 0.0)])], [longe])
    s = portico.gerar(proj, ed)
    assert s.diafragmas == () and "S7-MURO-TOPO" in _codigos(s)
    perto = [(0.0, 0.0), (L, 0.0), (L, D), (0.0, D)]
    for dfs, travado in ((0.12, True), (0.13, False), (-0.05, False)):     # fundo da laje a 0,12 m da cota
        proj, ed = _projeto([_muro("M1", [(0.0, 0.0), (L, 0.0)], dfs)], [perto])
        s = portico.gerar(proj, ed)
        assert bool(s.diafragmas) is travado, dfs
    # laje rebaixada 0,20 m: a altura dela vai de 0,20 a 0,32 m abaixo da cota (revisão do S.7b4)
    for dfs, travado in ((0.0, False), (0.19, False), (0.25, True), (0.32, True), (0.33, False)):
        proj, ed = _projeto([_muro("M1", [(0.0, 0.0), (L, 0.0)], dfs)], [perto], rebaixo=0.20)
        s = portico.gerar(proj, ed)
        assert bool(s.diafragmas) is travado, dfs


def test_laje_de_outro_tipo_tambem_trava():
    proj, ed = _projeto([_muro("M1", [(0.0, 0.0), (L, 0.0)])], [[(0.0, 0.0), (L, 0.0), (L, D), (0.0, D)]])
    laje = ed.pavimentos[0].lajes[0]
    for tipo in el.TIPOS_LAJE:
        laje.tipo = tipo
        assert len(portico.gerar(proj, ed).diafragmas) == 1, tipo


def test_laje_sobre_parte_do_muro_trava_so_essa_parte():
    m = _muro("M1", [(0.0, 0.0), (L, 0.0)])
    proj, ed = _projeto([m], [[(0.0, 0.0), (2.0, 0.0), (2.0, D), (0.0, D)]])
    s = portico.gerar(proj, ed)
    (d,) = s.diafragmas
    # alcance: (0,2 + 0,2)/4 + 0,02 = 0,12 m além da borda x = 2 da laje; malha de 0,5 m: nós em x = 0 … 2
    assert sorted(round(s.no(n).x, 9) for n in d.escravos) == [0.0, 0.5, 1.0, 1.5, 2.0]
    assert any(x.codigo == "S7-MURO-TOPO" and "5 de 9" in x.mensagem for x in s.diagnosticos)


def _com_empuxo(sc, muros):
    """Caso "E" com o empuxo triangular no fuste: p0 no pé do fuste, 0 no topo, pressão positiva (do aterro para o
    lado livre, `muro_casca`)."""
    cargas_ = []
    for c in sc.cascas:
        if c.trabalho != "muro_fuste" or c.origem[0].elemento_id not in muros:
            continue
        zs = [sc.no(n).z for n in c.nos]
        z0, z1 = -H + H_BASE, 0.0
        cargas_.append(ct.CargaSuperficie(f"E{c.id}", "E", c.id, tuple(P0 * (z1 - z) / (z1 - z0) for z in zs),
                                          (0.0, 0.0, 0.0), c.origem))
    snap = replace(sc, casos=sc.casos + (ct.CasoAnalise("E", "ELU_horizontal"),),
                   cargas_de_superficie=sc.cargas_de_superficie + tuple(cargas_))
    return ct.com_hash(snap)


def _base_y(snap, r, muro_id):
    ids = {n for v in snap.vinculos if v.origem[0].elemento_id == muro_id for n in [v.no]}
    return sum(r.reacoes[n][1] for n in ids)


def test_simetria_dois_muros_igual_ao_topo_apoiado_e_viga_apoiada_engastada():
    m1 = _muro("M1", [(0.0, 0.0), (L, 0.0)])
    m2 = _muro("M2", [(L, D), (0.0, D)])                 # espelho de M1 em y = D/2, aterro para fora
    proj, ed = _projeto([m1, m2], [[(0.0, 0.0), (L, 0.0), (L, D), (0.0, D)]], engastada=True)
    s = portico.gerar(proj, ed)
    assert s.erros == [] and len(s.diafragmas) == 1
    snap = _com_empuxo(cargas.carregar_portico(proj, ed, s), {m1.id, m2.id})
    r = ss.resolver_snapshot(snap, "E")
    mestre = r.deslocamentos[s.diafragmas[0].mestre]
    assert max(abs(mestre[k]) for k in (0, 1, 5)) < 1e-12

    proj1, ed1 = _projeto([m1], engastada=True)           # referência: M1 só, com o topo apoiado em UX, UY e RZ
    s1 = portico.gerar(proj1, ed1)
    topo = sorted(_topo(s1, m1.id))
    apoios = tuple(ct.Vinculo(f"VT{k}", n, (True, True, False, False, False, True), (), "kN/m", False,
                              (ct.OrigemAnalitica("TOPO", 1, "apoio", None, 0, 1, "teste"),)) for k, n in enumerate(topo))
    sc1 = cargas.carregar_portico(proj1, ed1, s1)
    ref = _com_empuxo(ct.com_hash(replace(sc1, vinculos=sc1.vinculos + apoios)), {m1.id})
    r1 = ss.resolver_snapshot(ref, "E")
    fy = _base_y(snap, r, m1.id)
    assert fy == pytest.approx(_base_y(ref, r1, m1.id), rel=1e-8)
    # M1 empurrado para +Y (aterro em −Y): a base reage em −Y com 0,4·p0·Lf·b (viga apoiada-engastada)
    lf = H - H_BASE
    assert -fy == pytest.approx(0.4 * P0 * lf * L, rel=0.03)
