"""FA.1 (Eng. Rodrigo, 17/12/2026 8h19 Cuiabá): a viga apenas apoiada na face de um pilar ou de outra viga também fecha
uma região para receber laje. Oráculo: geometria montada à mão, coordenadas conferidas abaixo.

Planta (m): retângulo de 5 × 4 com pilares 0,20 × 0,40 (P3) no canto (5; 0).
- V1: (0; 0) → (4,90; 0), termina na face esquerda do P3 (que vai de x = 4,90 a 5,10; y = −0,20 a 0,20).
- V3: (5; 0,20) → (5; 4), começa na face de cima do P3.
- V2: (0; 4) → (5; 4) e V4: (0; 0) → (0; 4) fecham o resto pelos eixos.
Antes de FA.1 as pontas (4,90; 0) e (5; 0,20) não se tocam: nenhum painel. Com o apoio na face, as duas ligam ao
centroide do P3, (5; 0): o painel é o retângulo (0;0), (5;0), (5;4), (0;4), área 20 m².
"""
from estructo.geometria import poligonos as pg
from estructo.planta import eixos_com_ligacoes, ligacoes_pela_face, paineis

P3 = ((4.9, -0.2), (5.1, -0.2), (5.1, 0.2), (4.9, 0.2))


def _r(lig):
    """Ligações arredondadas a 1e-9 m (o centroide sai da soma de áreas, com resíduo de ponto flutuante)."""
    return sorted(tuple(tuple(round(c, 9) + 0.0 for c in q) for q in s) for s in lig)


EIXOS = [[(0.0, 0.0), (4.9, 0.0)], [(5.0, 0.2), (5.0, 4.0)], [(0.0, 4.0), (5.0, 4.0)], [(0.0, 0.0), (0.0, 4.0)]]


def test_sem_pilar_nao_fecha_como_antes():
    assert paineis(EIXOS) == []
    assert ligacoes_pela_face(EIXOS) == []


def test_viga_na_face_do_pilar_fecha_o_painel_pelo_centroide():
    lig = ligacoes_pela_face(EIXOS, [P3])
    assert _r(lig) == _r([((4.9, 0.0), (5.0, 0.0)), ((5.0, 0.2), (5.0, 0.0))])
    (painel,) = paineis(eixos_com_ligacoes(EIXOS, [P3]))
    assert abs(pg.area(list(painel)) - 20.0) < 1e-9
    assert {tuple(round(c, 9) for c in q) for q in painel} == {(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)}


def test_viga_na_face_de_outra_viga_liga_ao_eixo_dela():
    # V5 de 0,20 de largura no eixo x = 5 (faixa 4,90..5,10); V6 (0; 2) → (4,90; 2) para na face dela.
    # Pé da perpendicular no eixo da V5: (5; 2). Com V7 (0;0)→(5;0), V8 (0;2)... fecham o painel 5 × 2 = 10 m².
    v5 = [(5.0, 0.0), (5.0, 2.0)]
    eixos = [v5, [(0.0, 2.0), (4.9, 2.0)], [(0.0, 0.0), (5.0, 0.0)], [(0.0, 0.0), (0.0, 2.0)]]
    faixa_v5 = ((4.9, 0.0), (5.1, 0.0), (5.1, 2.0), (4.9, 2.0))
    assert paineis(eixos) == []
    lig = ligacoes_pela_face(eixos, faixas=[(0, faixa_v5)])
    assert _r(lig) == _r([((4.9, 2.0), (5.0, 2.0))])
    (painel,) = paineis(eixos_com_ligacoes(eixos, faixas=[(0, faixa_v5)]))
    assert abs(pg.area(list(painel)) - 10.0) < 1e-9


def test_ponta_longe_da_face_nao_liga():
    # V1 parando a 5 cm da face (x = 4,85): não apoia (folga de 1 cm); nada muda
    eixos = [[(0.0, 0.0), (4.85, 0.0)]] + EIXOS[1:]
    lig = ligacoes_pela_face(eixos, [P3])
    assert _r(lig) == _r([((5.0, 0.2), (5.0, 0.0))])
    assert paineis(eixos_com_ligacoes(eixos, [P3])) == []


def test_ponta_que_ja_toca_outro_eixo_nao_ganha_ligacao():
    eixos = [[(0.0, 0.0), (5.0, 0.0)], [(5.0, 0.0), (5.0, 4.0)]]
    assert ligacoes_pela_face(eixos, [P3]) == []


def _edificio():
    """Planta 5 × 4 m com P3 40 × 40 centrado em (5; 0) (x 4,80..5,20; y −0,20..0,20) e pilares nos outros cantos.
    V1 (0;0)→(4,80;0) e V3 (5;0,20)→(5;4) param nas faces do P3 (a captura do Rodrigo de 17/12); V2 e V4 pelos eixos."""
    from estructo.modelo import Edificio, Pavimento
    from estructo.modelo.elementos import LancePilar, Pilar, Viga
    baixo, pav = Pavimento(nome="Térreo", cota=0.0), Pavimento(nome="Tipo", cota=3.0)
    cantos = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]
    pilares = [Pilar(nome=f"P{k + 1}", x=x, y=y, nasce_pavimento_id=baixo.id, morre_pavimento_id=pav.id,
                     lances=[LancePilar(pavimento_id=pav.id, b=0.4, h=0.4)])
               for k, (x, y) in enumerate(cantos)]
    pav.vigas += [Viga(nome="V1", pontos=[(0.0, 0.0), (4.8, 0.0)], b=0.15, h=0.5),
                  Viga(nome="V3", pontos=[(5.0, 0.2), (5.0, 4.0)], b=0.14, h=0.4),
                  Viga(nome="V2", pontos=[(5.0, 4.0), (0.0, 4.0)], b=0.15, h=0.5),
                  Viga(nome="V4", pontos=[(0.0, 4.0), (0.0, 0.0)], b=0.15, h=0.5)]
    return Edificio(nome="E", pilares=pilares, pavimentos=[baixo, pav]), pav


def test_planta_mostra_o_vazio_e_o_modelo_acha_o_painel():
    """Tela (`planta.vazios` das figuras) e modelo (`comandos.painel_vazio`): o mesmo painel 5 × 4 = 20 m², com as
    quatro vigas na lista do contorno."""
    from estructo import planta as pl
    from estructo.modelo import comandos as cm
    ed, pav = _edificio()
    (vazio,) = pl.vazios(pl.figuras_da_planta(ed, pav.id))
    assert abs(pg.area(list(vazio)) - 20.0) < 1e-6
    contorno, ids = cm.painel_vazio(ed, pav.id, (2.0, 2.0))
    assert abs(pg.area(list(contorno)) - 20.0) < 1e-6
    assert sorted(ids) == sorted(v.id for v in pav.vigas)
