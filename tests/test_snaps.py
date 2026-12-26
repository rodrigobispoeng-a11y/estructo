"""J.1: snaps da planta de lançamento (ponto, interseção, perpendicular, ortogonal, distância digitada).

Oráculos manuais (geometria analítica, conferida à mão):
- Interseção de (0; 0)–(4; 4) com (0; 4)–(4; 0): as retas y = x e y = 4 − x se cruzam em (2; 2).
- (0; 0)–(2; 0) com (3; −1)–(3; 1): as retas se cruzam em (3; 0), fora do primeiro segmento → nenhuma.
- Pé da perpendicular de (1; 3) sobre (0; 0)–(4; 0): (1; 0). Sobre (0; 0)–(4; 4): projeção t = (1 + 3)/(16 + 16)·4 → (2; 2).
- Ortogonal a partir de (1; 1) com cursor em (4; 2): |dx| = 3 > |dy| = 1 → (4; 1). Com o eixo girado de 90°, as direções
  são as mesmas (a cruz gira junto) → (4; 1). Com 45°: direções (1; 1)/√2 e (−1; 1)/√2; as componentes de (3; 1) são
  4/√2 e −2/√2; vence a primeira → (1; 1) + 2·(1; 1) = (3; 3).
- Distância 5 de (1; 1) na direção de (4; 5): vetor (3; 4), unitário (0,6; 0,8) → (4; 5).
- Polar 2 < 90°: (0; 2) a partir da base (0; 0).
"""
import math

import pytest

from estructo.geometria import snaps as sn


def test_intersecao_de_segmentos():
    assert sn.intersecao((0, 0), (4, 4), (0, 4), (4, 0)) == pytest.approx((2.0, 2.0))
    assert sn.intersecao((0, 0), (2, 0), (3, -1), (3, 1)) is None          # fora do primeiro trecho
    assert sn.intersecao((0, 0), (2, 0), (0, 1), (2, 1)) is None           # paralelos
    assert sn.intersecao((0, 0), (2, 0), (2, 0), (2, 3)) == pytest.approx((2.0, 0.0))   # tocam na ponta


def test_pe_da_perpendicular():
    assert sn.pe_perpendicular((1, 3), (0, 0), (4, 0)) == pytest.approx((1.0, 0.0))
    assert sn.pe_perpendicular((1, 3), (0, 0), (4, 4)) == pytest.approx((2.0, 2.0))
    assert sn.pe_perpendicular((6, 3), (0, 0), (4, 0)) is None             # o pé cairia fora do trecho
    assert sn.pe_perpendicular((1, 3), (2, 2), (2, 2)) is None             # trecho sem comprimento


def test_ortogonal_e_eixo_girado():
    assert sn.ortogonal((1, 1), (4, 2)) == pytest.approx((4.0, 1.0))
    assert sn.ortogonal((1, 1), (2, 5)) == pytest.approx((1.0, 5.0))
    assert sn.ortogonal((1, 1), (4, 2), math.pi / 2) == pytest.approx((4.0, 1.0))
    assert sn.ortogonal((1, 1), (4, 2), math.pi / 4) == pytest.approx((3.0, 3.0))


def test_ponto_na_distancia():
    assert sn.na_distancia((1, 1), (4, 5), 5.0) == pytest.approx((4.0, 5.0))
    assert sn.na_distancia((1, 1), (4, 5), 2.5) == pytest.approx((2.5, 3.0))
    with pytest.raises(ValueError):
        sn.na_distancia((1, 1), (1, 1), 2.0)            # sem direção


def test_ler_entrada_digitada():
    assert sn.ler_entrada("3.5") == ("distancia", 3.5)
    # D-451 (22/11/2026): sem «;», a vírgula separa X,Y como nos CADs; com «;», continua decimal
    assert sn.ler_entrada("3,5") == ("coordenada", (3.0, 5.0))
    assert sn.ler_entrada("200.5,-100") == ("coordenada", (200.5, -100.0))
    assert sn.ler_entrada("@20,10") == ("relativo", (20.0, 10.0))
    assert sn.ler_entrada("#20,10") == ("absoluto", (20.0, 10.0))
    assert sn.ler_entrada("2,5;3") == ("coordenada", (2.5, 3.0))
    assert sn.ler_entrada(" 2.25 ") == ("distancia", 2.25)
    assert sn.ler_entrada("@1,2;-3") == ("relativo", (1.2, -3.0))
    assert sn.ler_entrada("4;5") == ("coordenada", (4.0, 5.0))      # J.15f: conta do ponto de referência
    assert sn.ler_entrada("#4;5") == ("absoluto", (4.0, 5.0))
    tipo, (r, a) = sn.ler_entrada("2<90")
    assert tipo == "polar" and r == 2.0 and a == pytest.approx(math.pi / 2)
    assert sn.ponto_digitado(sn.ler_entrada("2<90"), (0, 0), (5, 5)) == pytest.approx((0.0, 2.0))
    assert sn.ponto_digitado(sn.ler_entrada("@1;2"), (3, 3), None) == pytest.approx((4.0, 5.0))
    assert sn.ponto_digitado(sn.ler_entrada("4;5"), None, None) == pytest.approx((4.0, 5.0))       # sem base: da origem
    assert sn.ponto_digitado(sn.ler_entrada("4;5"), (3, 3), None) == pytest.approx((7.0, 8.0))     # J.15f: 3+4; 3+5
    assert sn.ponto_digitado(sn.ler_entrada("#4;5"), (3, 3), None) == pytest.approx((4.0, 5.0))
    assert sn.ponto_digitado(sn.ler_entrada("5"), (1, 1), (4, 5)) == pytest.approx((4.0, 5.0))
    for ruim in ("", "abc", "1;2;3", "@", "-2", "0", "2<", "nan"):
        assert sn.ler_entrada(ruim) is None, ruim
    with pytest.raises(ValueError):
        sn.ponto_digitado(("relativo", (1.0, 1.0)), None, None)     # relativo sem ponto base


REFS = sn.Referencias(pontos=((0, 0), (4, 0), (4, 4), (0, 4)),
                      segmentos=(((0, 0), (4, 4)), ((0, 4), (4, 0)), ((0, 0), (4, 0))))


def test_resolver_prioridades():
    # perto do vértice (4; 0): o ponto vence
    s = sn.resolver((3.9, 0.05), REFS, 0.2)
    assert s.tipo == "Extremidade" and s.ponto == pytest.approx((4.0, 0.0))     # J.19: o antigo "Ponto"
    # perto do cruzamento das diagonais: interseção (2; 2)
    s = sn.resolver((2.1, 1.95), REFS, 0.2)
    assert s.tipo == "Interseção" and s.ponto == pytest.approx((2.0, 2.0))
    # com base em (1; 3), cursor perto de (1; 0): perpendicular à aresta de baixo
    s = sn.resolver((1.05, 0.1), REFS, 0.2, base=(1, 3))
    assert s.tipo == "Perpendicular" and s.ponto == pytest.approx((1.0, 0.0))
    # longe de tudo e com base: ortogonal
    s = sn.resolver((3.0, 2.6), REFS, 0.1, base=(1, 2.5))
    assert s.tipo == "Ortogonal" and s.ponto == pytest.approx((3.0, 2.5))
    # sem base, longe de tudo: livre
    assert sn.resolver((3.0, 2.6), REFS, 0.1) is None
    # snaps desligados não pegam: o vértice (0; 4) é ponta de um só segmento, então sem o snap de ponto nada pega
    assert sn.resolver((0.05, 3.9), REFS, 0.2).tipo == "Extremidade"
    assert sn.resolver((0.05, 3.9), REFS, 0.2, ativos={"Interseção"}) is None
    # (4; 0) é também o cruzamento da diagonal com a aresta de baixo: só com interseção ligada, a interseção pega
    assert sn.resolver((3.9, 0.05), REFS, 0.2, ativos={"Interseção"}).ponto == pytest.approx((4.0, 0.0))
    assert sn.resolver((3.0, 2.6), REFS, 0.1, base=(1, 2.5), ativos={"Ponto"}) is None


def test_ponto_mais_proximo_entre_varios():
    refs = sn.Referencias(pontos=((0, 0), (0.1, 0.0), (0.3, 0.0)))
    assert sn.resolver((0.12, 0.0), refs, 0.5).ponto == pytest.approx((0.1, 0.0))
    assert sn.resolver((0.12, 0.0), sn.Referencias(), 0.5) is None


def test_snap_no_eixo_de_viga_inclinada():
    # pedido de 10/11/2026: eixo de (0;0) a (4;3) (comprimento 5). Cursor (2,05; 1,45):
    # t = ((2,05·4 + 1,45·3) / 25) = (8,2 + 4,35)/25 = 0,502 → ponto (2,008; 1,506), a 0,07 do cursor (< raio 0,1)
    refs = sn.referencias([], [], [((0.0, 0.0), (4.0, 3.0))])
    s = sn.resolver((2.05, 1.45), refs, 0.10, ativos=("No eixo",))
    assert s.tipo == "No eixo" and s.ponto == (pytest.approx(2.008), pytest.approx(1.506))
    assert sn.resolver((2.05, 1.45), refs, 0.05, ativos=("No eixo",)) is None          # fora do raio
    assert sn.projecao_no_segmento((9.0, 0.0), (0.0, 0.0), (4.0, 3.0)) == (4.0, 3.0)   # limitado ao trecho


def test_referencias_de_snap_trazem_os_eixos_das_vigas():
    from estructo import planta as pl
    f = pl.Figura("V1", "Viga", "V1", (), eixo=((0.0, 0.0), (4.0, 3.0)))
    assert pl.referencias_de_snap([f]).eixos == (((0.0, 0.0), (4.0, 3.0)),)


def test_no_eixo_com_ortogonal_nao_entorta_a_viga():
    # revisão: base (1; −3), Ortogonal ligado, cursor (1,04; −0,03) perto do eixo y = 0 de (−5; 0)–(5; 0).
    # O ortogonal trava x = 1 → (1; −0,03); o raio vertical x = 1 corta o eixo em (1; 0), não em (1,04; 0)
    refs = sn.referencias([], [], [((-5.0, 0.0), (5.0, 0.0))])
    s = sn.resolver((1.04, -0.03), refs, 0.10, base=(1.0, -3.0), ativos=("No eixo", "Ortogonal"))
    assert s.tipo == "No eixo" and s.ponto == (pytest.approx(1.0), pytest.approx(0.0))


def test_intersecao_com_muitos_segmentos_da_o_mesmo_resultado_do_laco_completo():
    """P.1e3: a busca da Interseção para assim que nenhum par pode bater o melhor candidato. Oráculo: força bruta, o
    laço completo de pares com a mesma `intersecao` e a regra do `resolver` (menor distância; empate pela ordem dos
    pares), em segmentos aleatórios, paralelos, com pontas comuns e com dois cruzamentos à mesma distância."""
    import random
    rnd = random.Random(11)
    segs = [((rnd.uniform(0, 2), rnd.uniform(0, 2)), (rnd.uniform(0, 2), rnd.uniform(0, 2))) for _ in range(80)]
    segs += [((0.1 * k, 0.0), (0.1 * k + 0.3, 0.2)) for k in range(20)]                 # paralelos
    segs += [((1.0, 1.0), (1.0 + math.cos(a), 1.0 + math.sin(a))) for a in (0.1, 0.9, 2.0, 3.3)]   # pontas comuns
    # empate: a reta y = 5 corta x = 6 e x = 4 à mesma distância de (5, 5); vence o primeiro par do laço, a reta com
    # x = 6 (listada antes), em (6, 5)
    segs += [((3.0, 5.0), (7.0, 5.0)), ((6.0, 4.0), (6.0, 6.0)), ((4.0, 4.0), (4.0, 6.0))]

    def forca_bruta(cursor, raio):
        cands = [(math.hypot(p[0] - cursor[0], p[1] - cursor[1]), p) for i in range(len(segs))
                 for j in range(i + 1, len(segs)) if (p := sn.intersecao(*segs[i], *segs[j])) is not None]
        cands = [c for c in cands if c[0] <= raio]
        return min(cands, key=lambda c: round(c[0], 12))[1] if cands else None

    refs = sn.Referencias(segmentos=tuple(segs))
    for cursor, raio in [((1.0, 1.0), 3.0), ((0.7, 0.4), 3.0), ((1.3, 1.6), 0.5), ((0.25, 0.1), 3.0),
                         ((5.0, 5.0), 1.5), ((1.9, 0.3), 0.05)]:
        achado = sn.resolver(cursor, refs, raio, ativos={"Interseção"})
        esperado = forca_bruta(cursor, raio)
        assert (achado.ponto if achado else None) == esperado, cursor
    assert sn.resolver((5.0, 5.0), refs, 1.5, ativos={"Interseção"}).ponto == (6.0, 5.0)
