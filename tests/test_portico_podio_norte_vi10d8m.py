"""VI.10d8m (OBRA-4, faixa norte do pódio): D-2019, D-2210, D-2211, D-2212 e D-2213.

Origem dos oráculos: leitura do FOR0001.POR do TQS V26 da OBRA-4 (pasta privada, scripts em privado/OBRA4/vi10d8m). As
regras lidas ali viram aqui casos pequenos com o resultado escrito à mão antes de rodar o código.

1. D-2019 (laje da rampa só nas vigas inclinadas). No .POR, as vigas inclinadas V8003/V8004 (barras 1156–1170) levam a
   laje da rampa (I3 = 10) e a viga plana da planta que corre por cima da borda dela (barras 1178 e 1181, 25/60) sai
   retangular e com I3 = 0 (sem laje). Caso: P1 (0; 0), P2 (6; 0), P3 (0; 4), P4 (6; 4); V1 e V2 inclinadas
   (dfs 0 → 1,00 m) de P1 a P2 e de P3 a P4; V3 plana 14/40 de P3 a P4 por cima da V2; laje L1 de (0; 0) a (6; 4). A L1
   tem duas arestas sobre vigas inclinadas diferentes: é da rampa. Então a V3 fica retangular, sem laje: inércia lateral
   da alma h·b³/12 = 0,40 × 0,14³ / 12 = 7,317·10⁻⁴ m⁴ (D-2012); com o critério 0, ganha a mesa da L1.
2. D-2213 (área da alma na rampa). No .POR a seção das rampas (25/50) não tem área própria (A = 0, a da alma b·h); a
   mesa só entra nas inércias. Caso 1: as barras de V1 e V2 em T levam fA = b·h / A(T), isto é, fA·A(T) = 0,14 × 0,40 =
   0,056 m².
3. D-2210 (espera só na primeira rodada). No .POR a ordem das barras de diafragma a 6,43 m é P19, P21, P970 (rodada 1)
   e P16, P17, P914, P915, …, P940 (rodada 2), e na rodada 2 nenhum pilar espera: o P920 vai ao P919 a 7,70 m com o P921,
   ainda solto, a 7,58 m. Caso (soltos A, B, C nessa ordem de nome; presos NA (0; 3), NB (4; 3), NC (8; 3), W (−5; 0),
   E (10,5; 0), ligados pelas vigas W–NA, NA–NB, NB–NC, NC–E):
   - A (0; 0): NA a 3,00 (norte); a seguinte presa é W a 5,00 (oeste, 90°; NB também a 5,00, depois de W pelo y). B,
     solto, a 4,00 (leste, 90°) é mais perto: espera.
   - B (4; 0): NB a 3,00; NA e NC a 5,00; A e C, soltos, a 4,00: espera.
   - C (8; 0): E a 2,50 (leste); NC a 3,00 (norte, 90°); B a 4,00 > 3,00: C → E e NC (rodada 1).
   - Rodada 2 com a D-2210: A não espera mais: A → NA e W. B: NB a 3,00; A (já preso) e C a 4,00, A primeiro pelo y e x
     (0 < 8): B → NB e A.
   - Com o critério 0 (D-2018): A espera de novo (B ainda solto); B → NB e C (A ainda solto não conta como alvo);
     rodada 3: A → NA e B (4,00 < 5,00).
4. D-2211 (pilar de ilha fora da laje). No .POR o P970 (14/30, no vazio junto ao núcleo, numa ilha de vigas com o P19 e
   o P21) tem as barras 1124 e 1125 até o P18 e o P13. Caso: principal de 4 pilares (0/5 × 0/5) com vigas no contorno,
   ilha P5 (10; 0)–P6 (10; 5) ligada só entre si; abertura em volta do P6. O P6 fica fora da laje, mas a ilha toca a
   laje pelo P5: as 4 faixas da D-1960 (P5 → P2 e P3; P6 → P3 e P2). Com o critério 0 o P6 fica sem faixa (2 faixas).
   Ilha sem nenhum pilar na laje (abertura em volta dos dois): nenhuma faixa, como o P964/P968/P971 no .POR.
5. D-2212 (caminho pelos pilares). No .POR a barra 529 liga o P13 ao P10 a 3,01 m, e o nó do P10 (25/150) fica na
   ponta dele: um dos 9 pontos do caminho cai dentro do próprio pilar, fora da laje. Caso: P1 (0; 5) 20 × 300 (y de
   3,5 a 6,5) dentro de uma abertura do mesmo tamanho, P2 (6; 0) e P3 (−6; 0) presos pelas vigas P1–P2 e P1–P3; solto
   S (0; 0). Pontos do caminho S–P1 a y = 4,0 e 4,5 caem no P1 (e na abertura). Com a D-2212: S → P1 a 5,00 e P3 a
   6,00 (90°; P2 também a 6,00, depois do P3 pelo x). Com o critério 0: P1 sem caminho; S → P3 a 6,00, e o P2 a 6,00
   fica do lado oposto (180° ≥ 165°): só 1 faixa.
"""
from __future__ import annotations

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _edificio():
    ed = Edificio("VI10d8m", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Piso", 3.0, 3.0, "Tipo")])
    return ed, ed.pavimentos[0], ed.pavimentos[1]


def _pilar(ed, fund, nome, x, y, b=0.20, h=0.20):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _projeto(ed, **criterios):
    proj = Projeto(edificios=[ed])
    for k, v in criterios.items():
        proj.criterios.append(Criterio(k, v, "edifício", ed.id))
    return proj


def _faixas(s):
    pares = []
    for b in s.barras:
        if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto":
            pares.append(tuple(sorted((round(s.no(n).x, 6), round(s.no(n).y, 6)) for n in (b.no_i, b.no_j))))
    return sorted(pares)


def _esperado(*pares):
    return sorted(tuple(sorted(p)) for p in pares)


# ---------------------------------------------------------------- 1 e 2: laje da rampa e área da alma (D-2019, D-2213)
def _rampa(**criterios):
    ed, fund, piso = _edificio()
    for nome, (x, y) in {"P1": (0.0, 0.0), "P2": (6.0, 0.0), "P3": (0.0, 4.0), "P4": (6.0, 4.0)}.items():
        _pilar(ed, fund, nome, x, y, 0.25, 0.25)
    piso.vigas += [el.Viga("V1", id="V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (6.0, 0.0)], dfs=0.0, dfs_fim=1.0),
                   el.Viga("V2", id="V2", b=0.14, h=0.40, pontos=[(0.0, 4.0), (6.0, 4.0)], dfs=0.0, dfs_fim=1.0),
                   el.Viga("V3", id="V3", b=0.14, h=0.40, pontos=[(0.0, 4.0), (6.0, 4.0)])]
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)], espessura=0.12))
    s = portico.gerar(_projeto(ed, **criterios), ed)
    assert s.erros == []
    return s


def _barras(s, viga):
    return [b for b in s.barras if b.origem and b.origem[0].elemento_id == viga
            and b.origem[0].motivo == "trecho_viga"]


def _iz_horizontal(s, b):
    sec = {x.id: x for x in s.secoes}[b.secao_id]
    return sec.iz * dict(b.modificadores)["ELU_horizontal"][2], sec


def test_viga_plana_na_borda_da_laje_da_rampa_fica_sem_laje():
    s = _rampa()
    for b in _barras(s, "V3"):
        iz, sec = _iz_horizontal(s, b)
        assert sec.forma == "Retangular"
        assert iz == pytest.approx(0.40 * 0.14 ** 3 / 12.0, rel=1e-9)
    for v in ("V1", "V2"):                                     # as inclinadas levam a laje (o «10» do .POR)
        for b in _barras(s, v):
            assert _iz_horizontal(s, b)[0] == pytest.approx(10.0)


def test_laje_plana_com_o_recorte_da_rampa_nao_e_da_rampa():
    """D-2935 (L303 da GARAGEM da OBRA-7): a laje plana em U em volta da rampa encosta nas duas vigas inclinadas por fora. Não é da rampa:
    a viga plana V4, no bordo dela em y = −2, segue com a mesa e o «10» do .POR (no TQS, V313 e V333 em T)."""
    ed, fund, piso = _edificio()
    for nome, (x, y) in {"P1": (0.0, 0.0), "P2": (6.0, 0.0), "P3": (0.0, 4.0), "P4": (6.0, 4.0), "P5": (-2.0, -2.0), "P6": (6.0, -2.0)}.items():
        _pilar(ed, fund, nome, x, y, 0.25, 0.25)
    piso.vigas += [el.Viga("V1", id="V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (6.0, 0.0)], dfs=0.0, dfs_fim=1.0),
                   el.Viga("V2", id="V2", b=0.14, h=0.40, pontos=[(0.0, 4.0), (6.0, 4.0)], dfs=0.0, dfs_fim=1.0),
                   el.Viga("V4", id="V4", b=0.14, h=0.40, pontos=[(-2.0, -2.0), (6.0, -2.0)])]
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)], espessura=0.12))
    piso.lajes.append(el.Laje("L2", contorno=[(-2.0, -2.0), (6.0, -2.0), (6.0, 0.0), (0.0, 0.0), (0.0, 4.0), (6.0, 4.0), (6.0, 6.0),
                                              (-2.0, 6.0)], espessura=0.12))
    s = portico.gerar(_projeto(ed), ed)
    assert _barras(s, "V4")
    for b in _barras(s, "V4"):
        iz, sec = _iz_horizontal(s, b)
        assert iz == pytest.approx(10.0) and sec.forma == "T"


def test_rampa_em_l_continua_da_rampa():
    """D-2935: rampa em L de 3 m de largura, V1 por fora (0; 0)–(10; 0)–(10; 10) e V2 por dentro (0; 3)–(7; 3)–(7; 10). O meio entre a
    primeira aresta de uma e a última da outra pode cair fora da laje; entre as arestas que se olham, (5; 0) e (3,5; 3), cai dentro."""
    ed, fund, piso = _edificio()
    fora, dentro = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)], [(0.0, 3.0), (7.0, 3.0), (7.0, 10.0)]
    for k, (x, y) in enumerate(fora + dentro):
        _pilar(ed, fund, f"P{k + 1}", x, y, 0.25, 0.25)
    piso.vigas += [el.Viga("V1", id="V1", b=0.14, h=0.40, pontos=fora, dfs=0.0, dfs_fim=1.0),
                   el.Viga("V2", id="V2", b=0.14, h=0.40, pontos=dentro, dfs=0.0, dfs_fim=1.0),
                   el.Viga("V3", id="V3", b=0.14, h=0.40, pontos=[(7.0, 3.0), (7.0, 10.0)])]
    piso.lajes.append(el.Laje("L1", contorno=fora + dentro[::-1], espessura=0.12))
    for inverter in (False, True):                             # a ordem das arestas do contorno não muda a resposta
        piso.lajes[0].contorno = (fora + dentro[::-1])[2:] + (fora + dentro[::-1])[:2] if inverter else fora + dentro[::-1]
        s = portico.gerar(_projeto(ed), ed)
        assert _barras(s, "V3") and all(_iz_horizontal(s, b)[1].forma == "Retangular" for b in _barras(s, "V3"))


def test_criterio_desligado_viga_plana_com_a_laje_da_rampa():
    s = _rampa(portico_laje_rampa_so_inclinadas=0.0)
    assert all(_iz_horizontal(s, b)[0] == pytest.approx(10.0) for b in _barras(s, "V3"))


def test_rampa_com_a_area_da_alma():
    s = _rampa()
    secoes = {x.id: x for x in s.secoes}
    barras = _barras(s, "V1") + _barras(s, "V2")
    assert barras and all(secoes[b.secao_id].forma == "T" for b in barras)
    for b in barras:
        for _c, (fa, *_r) in b.modificadores:
            assert fa * secoes[b.secao_id].area == pytest.approx(0.14 * 0.40, rel=1e-9)
    s0 = _rampa(portico_rampa_area_da_alma=0.0)
    assert all(m[1][0] == 1.0 for b in _barras(s0, "V1") for m in b.modificadores)


# ---------------------------------------------------------------- 3: espera só na primeira rodada (D-2210)
A, B, C = (0.0, 0.0), (4.0, 0.0), (8.0, 0.0)
NA, NB, NC, W, E = (0.0, 3.0), (4.0, 3.0), (8.0, 3.0), (-5.0, 0.0), (10.5, 0.0)


def _espera(**criterios):
    ed, fund, piso = _edificio()
    pts = {"P10": A, "P11": B, "P12": C, "P20": NA, "P21": NB, "P22": NC, "P23": W, "P24": E}
    for nome, (x, y) in pts.items():
        _pilar(ed, fund, nome, x, y)
    for k, (a, b) in enumerate(((W, NA), (NA, NB), (NB, NC), (NC, E)), start=1):
        piso.vigas.append(el.Viga(f"V{k}", id=f"V{k}", b=0.20, h=0.50, pontos=[a, b]))
    piso.lajes.append(el.Laje("L1", contorno=[(-6.0, -1.0), (11.5, -1.0), (11.5, 4.0), (-6.0, 4.0)], espessura=0.12))
    s = portico.gerar(_projeto(ed, **criterios), ed)
    assert s.erros == []
    return _faixas(s)


def test_pilar_solto_espera_so_na_primeira_rodada():
    # D-2428: o empate do A (W e NB a 5,00 de eixo) era desfeito por y; preso aqui como na D-2210 (com o desempate do
    # TQS pela face o NB, na diagonal, fica mais perto: 4,72 contra 4,80)
    assert _espera(portico_faixa_desempate_tqs=0.0) == _esperado((C, E), (C, NC), (A, NA), (A, W), (B, NB), (B, A))


def test_criterio_desligado_espera_enquanto_houver_vizinho():
    assert _espera(portico_faixa_espera_uma_rodada=0.0) == _esperado((C, E), (C, NC), (B, NB), (B, C), (A, NA), (A, B))


# ---------------------------------------------------------------- 4: pilar de ilha fora da laje (D-2211)
PRINCIPAL = [(0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 5.0)]
P5, P6 = (10.0, 0.0), (10.0, 5.0)


def _ilha(aberturas, **criterios):
    ed, fund, piso = _edificio()
    for i, (x, y) in enumerate(PRINCIPAL + [P5, P6], start=1):
        _pilar(ed, fund, f"P{i}", x, y)
    contorno = PRINCIPAL + [PRINCIPAL[0]]
    for k, (a, b) in enumerate(zip(contorno, contorno[1:]), start=1):
        piso.vigas.append(el.Viga(f"V{k}", id=f"V{k}", b=0.20, h=0.50, pontos=[a, b]))
    piso.vigas.append(el.Viga("V5", id="V5", b=0.20, h=0.50, pontos=[P5, P6]))
    piso.lajes.append(el.Laje("L1", contorno=[(-1.0, -1.0), (11.0, -1.0), (11.0, 6.0), (-1.0, 6.0)], espessura=0.12))
    for c in aberturas:
        piso.aberturas.append(el.Abertura(contorno=c, laje_id=piso.lajes[0].id))
    s = portico.gerar(_projeto(ed, **criterios), ed)
    assert s.erros == []
    return _faixas(s)


VAZIO_P6 = [(9.5, 4.5), (10.5, 4.5), (10.5, 5.5), (9.5, 5.5)]
VAZIO_P5 = [(9.5, -0.5), (10.5, -0.5), (10.5, 0.5), (9.5, 0.5)]


def test_pilar_da_ilha_fora_da_laje_ganha_faixas():
    assert _ilha([VAZIO_P6]) == _esperado((P5, (5.0, 0.0)), (P5, (5.0, 5.0)), (P6, (5.0, 5.0)), (P6, (5.0, 0.0)))


def test_criterio_desligado_pilar_da_ilha_fora_da_laje_sem_faixa():
    assert _ilha([VAZIO_P6], portico_faixa_ilha_fora_da_laje=0.0) == _esperado((P5, (5.0, 0.0)), (P5, (5.0, 5.0)))


def test_ilha_sem_pilar_na_laje_fica_sem_faixa():
    assert _ilha([VAZIO_P6, VAZIO_P5]) == []


# ---------------------------------------------------------------- 5: caminho pelos pilares (D-2212)
S, Q1, Q2, Q3 = (0.0, 0.0), (0.0, 5.0), (6.0, 0.0), (-6.0, 0.0)


def _caminho(**criterios):
    ed, fund, piso = _edificio()
    _pilar(ed, fund, "P1", *Q1, b=0.20, h=3.00)
    _pilar(ed, fund, "P2", *Q2)
    _pilar(ed, fund, "P3", *Q3)
    _pilar(ed, fund, "P4", *S)
    piso.vigas += [el.Viga("V1", id="V1", b=0.20, h=0.50, pontos=[Q1, Q2]),
                   el.Viga("V2", id="V2", b=0.20, h=0.50, pontos=[Q1, Q3])]
    piso.lajes.append(el.Laje("L1", contorno=[(-7.0, -1.0), (7.0, -1.0), (7.0, 7.0), (-7.0, 7.0)], espessura=0.12))
    piso.aberturas.append(el.Abertura(contorno=[(-0.1, 3.5), (0.1, 3.5), (0.1, 6.5), (-0.1, 6.5)],
                                      laje_id=piso.lajes[0].id))
    s = portico.gerar(_projeto(ed, **criterios), ed)
    assert s.erros == []
    return _faixas(s)


def test_caminho_dentro_do_pilar_nao_e_vazio():
    assert _caminho() == _esperado((S, Q1), (S, Q3))


def test_criterio_desligado_caminho_so_pela_laje():
    assert _caminho(portico_faixa_caminho_pelos_pilares=0.0) == _esperado((S, Q3))
