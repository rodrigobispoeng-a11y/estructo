"""J.1: o que a planta de lançamento desenha (sem Qt), no edifício de exemplo (`tools/exemplo_3d.py`).

Oráculos manuais, contados no código do exemplo:
- Fundação: os 12 pilares nascem nela. Térreo: os 12 passam; 7 vigas (3 em x, 4 em y), 6 lajes e a abertura A1.
- Tipo com o vizinho de baixo (Térreo): 7 vigas + 6 lajes + 1 abertura esmaecidas = 14 figuras na camada "abaixo".
- Cobertura: os 8 pilares de fora do núcleo têm o último lance no Tipo, então morrem nela (cinza cheio); os 4 do núcleo
  passam com variação de seção: chegam do Tipo com 30/60 e sobem com 25/50 (sup). Reservatório: os 4 do núcleo morrem (lance 25/50).
- P6 (4,5; 5,0), núcleo 30/60, centro: cantos (4,35; 4,70), (4,65; 4,70), (4,65; 5,30), (4,35; 5,30).
- P2 (4,5; 0,0), fachada 20×50 girada 90°: o b (20) fica em y e o h (50) em x → x de 4,25 a 4,75, y de −0,10 a 0,10.
- Caixa do Tipo: P1 de canto 20×40 sem giro em (0; 0) → x desde −0,10 e y desde −0,20; P4 em x = 14 → até 14,10.
- V1 do Tipo (y = 0, b = 15, eixo): faixa de y = −0,075 a +0,075, x de 0 a 14.
- Passo da grade com 24 px no mínimo: 100 px/m → 0,24 m → 0,5 m; 1000 px/m → 0,024 → 0,05; 2 px/m → 12 → 20.
"""
import math

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from estructo.geometria import snaps
from tools.exemplo_3d import edificio_exemplo


@pytest.fixture(scope="module")
def ed():
    return edificio_exemplo()


def _pav(ed, nome):
    return next(p for p in ed.pavimentos if p.nome == nome)


def _caixa(contorno):
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _por_tipo(figs, tipo, camada="ativo"):
    return [f for f in figs if f.tipo == tipo and f.camada == camada]


def test_pilares_nascem_passam_e_morrem(ed):
    fund = pl.figuras_da_planta(ed, _pav(ed, "Fundação").id)
    assert len(_por_tipo(fund, "Pilar")) == 12 and {f.situacao for f in fund if f.tipo == "Pilar"} == {"nasce"}
    terreo = pl.figuras_da_planta(ed, _pav(ed, "Térreo").id)
    assert {f.situacao for f in _por_tipo(terreo, "Pilar")} == {"passa"}
    cob = _por_tipo(pl.figuras_da_planta(ed, _pav(ed, "Cobertura").id), "Pilar")
    morrem = [f for f in cob if f.situacao == "morre"]
    passam = [f for f in cob if f.situacao == "passa"]
    assert len(morrem) == 8 and len(passam) == 4 and {f.preenchimento for f in morrem} == {"cheio"}
    assert {f.preenchimento for f in passam} == {"hachura"}
    # variação de seção (exemplo do Eng. Rodrigo): chegam do Tipo com 30/60 e sobem com 25/50
    assert {(f.dimensao, f.dimensao_superior) for f in passam} == {("30/60", "25/50 (sup)")}
    assert all(f.hachura_clara for f in passam) and not any(f.hachura_clara for f in morrem)
    p6 = next(f for f in passam if f.nome == "P6")       # 30×60 em (4,5; 5,0): x 4,35–4,65, y 4,70–5,30
    assert min(q[0] for q in p6.contorno_abaixo) == pytest.approx(4.35) and max(q[1] for q in p6.contorno_abaixo) == pytest.approx(5.3)
    assert p6.posicao_rotulo == pytest.approx((4.65, 4.70))   # canto de baixo à direita da maior
    assert all(not f.contorno_abaixo and not f.dimensao_superior
               for f in _por_tipo(pl.figuras_da_planta(ed, _pav(ed, "Tipo").id), "Pilar"))
    res = _por_tipo(pl.figuras_da_planta(ed, _pav(ed, "Reservatório").id), "Pilar")
    assert len(res) == 4 and {f.situacao for f in res} == {"morre"} and {f.rotulo.split()[1] for f in res} == {"25/50"}
    assert all(f.tracos_nos_cantos and f.preenchimento == "vazio" and not f.diagonais for f in _por_tipo(fund, "Pilar"))


def test_secao_do_pilar_em_planta(ed):
    tipo = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    p6 = next(f for f in tipo if f.nome == "P6")
    esperado = sorted([(4.35, 4.7), (4.65, 4.7), (4.65, 5.3), (4.35, 5.3)])
    assert [c for p in sorted(p6.contornos[0]) for c in p] == pytest.approx([c for p in esperado for c in p])
    assert p6.rotulo == "P6 30/60" and p6.eixo == ((4.5, 5.0),)
    p2 = next(f for f in tipo if f.nome == "P2")
    assert _caixa(p2.contornos[0]) == pytest.approx((4.25, -0.10, 4.75, 0.10))


def test_vigas_lajes_e_aberturas(ed):
    terreo = pl.figuras_da_planta(ed, _pav(ed, "Térreo").id)
    assert len(_por_tipo(terreo, "Viga")) == 7 and len(_por_tipo(terreo, "Laje")) == 6
    assert [f.nome for f in _por_tipo(terreo, "Abertura")] == ["A1"] and _por_tipo(terreo, "Abertura")[0].diagonais
    tipo = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    v1 = next(f for f in _por_tipo(tipo, "Viga") if f.nome == "V1")
    # acabamento dos encontros (09/11/2026): a seção dos pilares corta a viga; V1 entre as faces de P1 (x = 0,10),
    # P2 (4,25 a 4,75), P3 (9,25 a 9,75) e P4 (x = 13,90)
    assert [_caixa(c) for c in v1.contornos] == [pytest.approx(c) for c in (
        (0.10, -0.075, 4.25, 0.075), (4.75, -0.075, 9.25, 0.075), (9.75, -0.075, 13.90, 0.075))]
    assert v1.rotulo == "V1 15/50" and v1.eixo == ((0.0, 0.0), (14.0, 0.0))
    em_l = next(f for f in _por_tipo(tipo, "Viga") if len(f.eixo) == 4)
    assert len(em_l.contornos) == 1 and len(em_l.contornos[0]) == 8    # U num contorno só, sem linha nos vértices
    com_furo = next(f for f in _por_tipo(tipo, "Laje") if f.furos)
    assert _caixa(com_furo.furos[0]) == pytest.approx((6.5, 2.0, 7.5, 3.2))
    # nível do topo em relação ao +0,00: Tipo na cota 3,00; sacada rebaixada 5 cm → 2,95; as outras 3,00
    sacada = next(f for f in _por_tipo(tipo, "Laje") if f.nivel < 3.0 - 1e-9)
    assert sacada.rotulo.endswith("h=10") and sacada.nivel == pytest.approx(2.95)
    assert {round(f.nivel, 6) for f in _por_tipo(tipo, "Laje")} == {2.95, 3.0}
    cob = pl.figuras_da_planta(ed, _pav(ed, "Cobertura").id)
    # viga invertida: dfs −0,50 (positivo para baixo) → topo 50 cm acima do nível: desnível +0,50
    v20 = next(f for f in cob if f.nome == "V20")
    assert v20.rotulo == "V20 15/60" and v20.desnivel == pytest.approx(0.50)
    assert next(f for f in cob if f.nome == "V1").desnivel is None
    # hachura cinza-claro: a V20 (com desnível) sim, a V1 não; a laje rebaixada também, desde o pedido de 11/11/2026
    # 09h10 (antes eram só vigas e pilares); a parte do esquema diz o sinal do desnível
    assert v20.hachura_clara and not next(f for f in cob if f.nome == "V1").hachura_clara
    assert sacada.hachura_clara and sacada.parte_do_desnivel == "desnivel_negativo"
    assert v20.parte_do_desnivel == "desnivel_positivo"
    assert sacada.desnivel == pytest.approx(-0.05)       # rebaixo de 5 cm: topo 5 cm abaixo


def test_vizinhos_esmaecidos(ed):
    tipo = _pav(ed, "Tipo").id
    abaixo = [f for f in pl.figuras_da_planta(ed, tipo) if f.camada == "abaixo"]
    assert len(abaixo) == 14 and not any(f.tipo == "Pilar" for f in abaixo)
    assert not [f for f in pl.figuras_da_planta(ed, tipo, "Nenhum") if f.camada != "ativo"]
    acima = [f for f in pl.figuras_da_planta(ed, tipo, "Acima") if f.camada != "ativo"]
    assert {f.camada for f in acima} == {"acima"} and len(acima) == 7 + 1 + 6     # cobertura: V1–V7, V20 e 6 lajes
    assert len([f for f in pl.figuras_da_planta(ed, tipo, "Abaixo e acima") if f.camada != "ativo"]) == 28
    assert not [f for f in pl.figuras_da_planta(ed, _pav(ed, "Fundação").id) if f.camada != "ativo"]
    with pytest.raises(ValueError):
        pl.figuras_da_planta(ed, tipo, "Todos")
    assert pl.figuras_da_planta(ed, "inexistente") == []


def test_referencias_de_snap_so_do_ativo(ed):
    figs = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    refs = pl.referencias_de_snap(figs)
    assert (4.5, 0.0) in refs.pontos                      # ponto de inserção do P2 e cruzamento de eixos
    assert ((0.0, 0.0), (14.0, 0.0)) in refs.segmentos     # eixo da V1
    assert len(refs.pontos) == len(set(refs.pontos))
    s = snaps.resolver((4.52, 0.03), refs, 0.05)
    assert s.tipo == "Extremidade" and s.ponto == pytest.approx((4.5, 0.0))      # J.19: o antigo "Ponto"
    so_vizinhos = [f for f in figs if f.camada != "ativo"]
    assert pl.referencias_de_snap(so_vizinhos).pontos == ()


def test_caixa_e_passo_da_grade(ed):
    figs = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    xmin, ymin, xmax, ymax = pl.caixa(figs)
    assert xmin == pytest.approx(-0.10) and xmax == pytest.approx(14.10) and ymin == pytest.approx(-0.20)
    assert ymax == pytest.approx(12.075)                # trecho de cima da viga em L (y = 12, b = 15)
    assert pl.caixa([]) is None
    assert pl.passo_grade(0.01) == pytest.approx(0.5)
    assert pl.passo_grade(0.001) == pytest.approx(0.05)
    assert pl.passo_grade(0.5) == pytest.approx(20.0)
    assert pl.passo_grade(0.01, 50) == pytest.approx(0.5)
    assert pl.passo_grade(0.01, 51) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        pl.passo_grade(0.0)


def test_hachura_e_tracos_do_pilar():
    """Oráculo manual: quadrado (0;0)–(1;1), linhas a 45° (direção (1; 1)/√2, normal (−1; 1)/√2).
    A projeção na normal é (−x + y)/√2; com espaçamento √2/8 as retas internas têm −x + y = k·0,25 (k = −3..3, as de k = ±4 só tocam o canto):
    7 linhas; a do meio (k = 0) vai de (0;0) a (1;1), comprimento √2; a de k = 1 vai de (0;0,25) a (0,75;1)."""
    linhas = pl.linhas_hachura([(0, 0), (1, 0), (1, 1), (0, 1)], 2 ** 0.5 / 8)
    assert len(linhas) == 7
    meio = linhas[3]
    assert [c for p in meio for c in p] == pytest.approx([0, 0, 1, 1], abs=1e-12)
    assert [c for p in linhas[4] for c in p] == pytest.approx([0, 0.25, 0.75, 1], abs=1e-12)
    assert pl.linhas_hachura([(0, 0), (1, 0)], 0.1) == [] and pl.linhas_hachura([(0, 0), (1, 0), (1, 1)], 0) == []
    # traços a 45° (pedido de 11/11/2026 19h17): retângulo 2 × 1 centrado em (1; 0,5); canto (2; 1): bissetriz externa
    # (1; 1)/√2, comprimento 0,3·|(1; 0,5)| = 0,3·√1,25 = 0,33541 → ponta (2 + 0,23717; 1 + 0,23717)
    tracos = pl.tracos_dos_cantos([(0, 0), (2, 0), (2, 1), (0, 1)])
    assert len(tracos) == 4 and tracos[2][0] == (2, 1)
    assert tracos[2][1] == pytest.approx((2.23717, 1.23717), abs=1e-5)
    # canto reentrante do L (0;0)(2;0)(2;1)(1;1)(1;2)(0;2): no (1; 1) o traço vai para (+1; +1), a região livre
    l = pl.tracos_dos_cantos([(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)])
    (x0, y0), (x1, y1) = l[3]
    assert (x0, y0) == (1, 1) and x1 > 1 and y1 > 1 and x1 - 1 == pytest.approx(y1 - 1)


def test_apoios_das_vigas(ed):
    """Oráculo pela geometria do exemplo: no Tipo a V1 (y = 0, de x 0 a 14) passa pelos pilares P1–P4 nos vértices
    (0; 0) e (14; 0) (os de x 4,5 e 9,5 não são vértices do eixo); na Cobertura a V20 (y = 7,5, de 0 a 14) nasce e
    morre sobre os eixos da V4 (x = 0) e da V7 (x = 14), longe das pontas delas (0 e 10,5): dois apoios em viga, nas
    vigas verticais (ângulo ±90°). A viga em L do Tipo apoia nos pilares P10 e P11 pelas duas pontas."""
    tipo = pl.figuras_da_planta(ed, _pav(ed, "Tipo").id)
    v1 = next(f for f in _por_tipo(tipo, "Viga") if f.nome == "V1")
    assert [(t, p) for t, p, _a in v1.apoios] == [("pilar", (0.0, 0.0)), ("pilar", (14.0, 0.0))]
    em_l = next(f for f in _por_tipo(tipo, "Viga") if len(f.eixo) == 4)
    assert [t for t, _p, _a in em_l.apoios] == ["pilar", "pilar"]
    cob = pl.figuras_da_planta(ed, _pav(ed, "Cobertura").id)
    v20 = next(f for f in cob if f.nome == "V20")
    assert [(t, p) for t, p, _a in v20.apoios] == [("viga", (0.0, 7.5)), ("viga", (14.0, 7.5))]
    assert all(abs(abs(a) - 90.0) < 1e-9 for _t, _p, a in v20.apoios)
    assert all(f.apoios == () for f in cob if f.camada != "ativo")


def test_titulo_da_viga_no_inicio():
    """Convenção do TQS (Eng. Rodrigo, 09/11/2026): lançamento da esquerda para a direita e de cima para baixo
    (`inicio_da_viga`). O título fica no início de leitura (Eng. Rodrigo, 09/11/2026, 16h58, corrige a posição da
    vertical: "sempre no início, extremidade esquerda do ponto de vista do observador"). Oráculos: (10;0)→(0;0),
    texto a 0°, começa 0,15 depois da ponta da esquerda: (0,15; 0). Vertical (0;0)→(0;5): o texto a 90° lê de baixo
    para cima, então começa 0,15 acima da ponta de baixo: (0; 0,15). Inclinada (0;0)→(4;3): 36,87°, (0,12; 0,09)."""
    assert pl.inicio_da_viga([(10, 0), (0, 0)]) == 1 and pl.inicio_da_viga([(0, 0), (0, 5)]) == 1
    assert pl.inicio_da_viga([(0, 5), (0, 0)]) == 0
    pos, ang, anc = pl.rotulo_da_viga([(10, 0), (0, 0)])
    assert pos == pytest.approx((0.15, 0.0)) and ang == pytest.approx(0.0) and anc == "inicio"
    pos, ang, anc = pl.rotulo_da_viga([(0, 0), (0, 5)])
    assert pos == pytest.approx((0.0, 0.15)) and ang == pytest.approx(90.0) and anc == "inicio"
    assert pl.rotulo_da_viga([(0, 5), (0, 0)])[:2] == (pytest.approx((0.0, 0.15)), pytest.approx(90.0))
    pos, ang, anc = pl.rotulo_da_viga([(0, 0), (4, 3)])
    assert pos == pytest.approx((0.12, 0.09)) and ang == pytest.approx(36.8698976) and anc == "inicio"
    # viga em L (4,5;10,5)→(4,5;12)→(9,5;12)→(9,5;10,5): direção geral em x, começa na ponta da esquerda, trecho
    # vertical subindo: texto a 90° lendo para cima, começa 0,15 acima → (4,5; 10,65)
    pos, ang, anc = pl.rotulo_da_viga([(4.5, 10.5), (4.5, 12.0), (9.5, 12.0), (9.5, 10.5)])
    assert pos == pytest.approx((4.5, 10.65)) and ang == pytest.approx(90.0) and anc == "inicio"
    # acima da face superior (Eng. Rodrigo, 09/11/2026): faixa de 15 cm centrada no eixo (0;0)→(10;0) → face de cima
    # em y = 0,075, ponto (0,15; 0,075). Vertical (0;0)→(0;5) com faixa de 20 cm: o texto lê para cima, o "acima"
    # dele é −x → face em x = −0,10, ponto (−0,10; 0,15). Faixa com excentricidade (de y = 0 a 0,30) → (0,15; 0,30).
    faixa = ((0.0, -0.075), (10.0, -0.075), (10.0, 0.075), (0.0, 0.075))
    assert pl.rotulo_da_viga([(10, 0), (0, 0)], faixa)[0] == pytest.approx((0.15, 0.075))
    faixa_v = ((-0.1, 0.0), (0.1, 0.0), (0.1, 5.0), (-0.1, 5.0))
    assert pl.rotulo_da_viga([(0, 0), (0, 5)], faixa_v)[0] == pytest.approx((-0.10, 0.15))
    assert pl.rotulo_da_viga([(0, 0), (10, 0)], ((0, 0), (10, 0), (10, 0.3), (0, 0.3)))[0] == pytest.approx((0.15, 0.30))


def test_titulo_da_viga_em_l_vertical_acima_da_face():
    """Revisor M1 (09/11/2026): viga em L (0;0)→(0;5)→(3;5), b = 20 cm, direção geral vertical: o título vai para a
    ponta de baixo (0;0) e sobe 0,15 → (0; 0,15); a faixa usada é a do trecho vertical (x de −0,10 a 0,10), cuja face
    de cima no sentido de leitura (para −x) está em x = −0,10 → (−0,10; 0,15)."""
    from estructo.modelo.elementos import Viga
    ed = edificio_exemplo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    viga = Viga(nome="VL", b=0.20, h=0.50, pontos=[(20.0, 0.0), (20.0, 5.0), (23.0, 5.0)])
    tipo.vigas.append(viga)
    assert pl.ponta_do_titulo(viga.pontos) == 0
    f = next(f for f in pl.figuras_da_planta(ed, tipo.id) if f.elemento_id == viga.id)
    assert f.posicao_rotulo == pytest.approx((19.90, 0.15))


def test_titulo_da_viga_movido_pelo_usuario():
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    auto = next(f for f in pl.figuras_da_planta(ed, tipo.id) if f.elemento_id == v1.id).posicao_rotulo
    v1.deslocamento_titulo = (0.5, -1.0)
    movido = next(f for f in pl.figuras_da_planta(ed, tipo.id) if f.elemento_id == v1.id).posicao_rotulo
    assert movido == pytest.approx((auto[0] + 0.5, auto[1] - 1.0))


def test_altura_das_anotacoes_pela_escala_da_vista():
    # Oráculo manual: texto de 2,0 mm no papel em 1:50 tem 2,0 × 50 = 100 mm = 0,10 m no modelo; em 1:100, 0,20 m;
    # título de 2,5 mm em 1:50, 0,125 m.
    assert pl.altura_no_modelo(2.0, 50) == pytest.approx(0.10)
    assert pl.altura_no_modelo(2.0, 100) == pytest.approx(0.20)
    assert pl.altura_no_modelo(2.5, 50) == pytest.approx(0.125)
    assert pl.ESCALA_VISTA_PADRAO == 50
    # referência do escritório (DXF 1:50 em cm): título 16 cm, seção 12 cm, nível 12,5 cm, cota 10 cm → ÷ 50 no papel
    assert pl.ALTURAS_TEXTO_MM == {"titulo": 16 * 10 / 50, "dimensao": 12 * 10 / 50, "nivel": 12.5 * 10 / 50,
                                   "cota": 10 * 10 / 50, "eixo": 20 * 10 / 50,
                                   "furo_viga": 2.0,            # pedido de 11/11/2026: texto do furo em viga, 2 mm
                                   "consolo": 12 * 10 / 50}    # Eng. Rodrigo, 26/12/2026: a mesma altura da seção do pilar
    assert pl.altura_no_modelo(pl.ALTURAS_TEXTO_MM["titulo"], 50) == pytest.approx(0.16)
    with pytest.raises(ValueError):
        pl.altura_no_modelo(2.0, 0)


def test_ler_e_escrever_escala():
    assert pl.ler_escala("1:50") == 50
    assert pl.ler_escala(" 1 / 100 ") == 100
    assert pl.ler_escala("75") == 75
    assert pl.ler_escala("1:62,5") == 62.5
    for ruim in ("", "2:50", "1:0", "1:-5", "abc", "1:x", "1:nan"):
        assert pl.ler_escala(ruim) is None, ruim
    assert pl.texto_da_escala(94.488) == "1:94"
    assert pl.texto_da_escala(100) == "1:100"
    assert pl.texto_da_escala(2.5) == "1:2,5"
    assert pl.ESCALAS[0] == 20 and 100 in pl.ESCALAS and 50 in pl.ESCALAS


def test_paineis_fechados_por_vigas():
    # Oráculo à mão: grade 2 × 1 de 4 m × 3 m (verticais em x = 0, 4, 8; horizontais em y = 0 e 3) mais um balanço de
    # (8; 3) a (10; 3) e uma viga solta de (2; 5) a (4; 5): dois painéis, [0,4]×[0,3] e [4,8]×[0,3], de 12 m² cada.
    eixos = [((0.0, 0.0), (8.0, 0.0)), ((0.0, 3.0), (10.0, 3.0)), ((0.0, 0.0), (0.0, 3.0)), ((4.0, 3.0), (4.0, 0.0)),
             ((8.0, 0.0), (8.0, 3.0)), ((2.0, 5.0), (4.0, 5.0))]
    p = pl.paineis(eixos)
    assert sorted(round(pg.area(x), 9) for x in p) == [12.0, 12.0]
    assert all(pg.area_assinada(x) > 0 and len(x) == 4 for x in p)          # anti-horários, sem o nó do meio
    caixas = sorted((min(q[0] for q in x), max(q[0] for q in x)) for x in p)
    assert caixas == [(0.0, 4.0), (4.0, 8.0)]
    # cruzamento sem nó nas pontas: duas vigas em X dentro de um quadrado 4 × 4 → quatro triângulos de 4 m²
    quadrado = [((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0), (0.0, 0.0)), ((0.0, 0.0), (4.0, 4.0)),
                ((4.0, 0.0), (0.0, 4.0))]
    assert sorted(round(pg.area(x), 9) for x in pl.paineis(quadrado)) == [4.0] * 4
    # diagonais do retângulo: cantos opostos
    # laje e vazio (achado M1 do revisor): painel 4 × 3 fechado por quatro vigas de 15 cm
    anel = [((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0), (0.0, 0.0))]

    def figs(*lajes):
        vigas = [pl.Figura("v", "Viga", "V", (), camada="ativo", eixo=anel[0])]
        return vigas + [pl.Figura(f"l{k}", "Laje", "L", (c,), camada="ativo") for k, c in enumerate(lajes)]
    assert len(pl.vazios(figs())) == 1
    faces = ((0.075, 0.075), (3.925, 0.075), (3.925, 2.925), (0.075, 2.925))   # laje pelas faces internas
    assert pl.vazios(figs(faces)) == []
    assert pl.vazios(figs(((1.0, 1.0), (3.0, 1.0), (3.0, 2.0), (1.0, 2.0)))) == []    # laje só no meio
    assert pl.vazios(figs(((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)))) == []    # laje igual ao painel
    vizinha = ((4.0, 0.0), (8.0, 0.0), (8.0, 3.0), (4.0, 3.0))                        # só encosta no lado x = 4
    assert len(pl.vazios(figs(vizinha))) == 1
    atravessa = ((-1.0, 1.0), (5.0, 1.0), (5.0, 2.0), (-1.0, 2.0))                   # sem vértice dentro, cruza
    assert pl.vazios(figs(atravessa)) == []
    metade = ((2.0, 0.0), (6.0, 0.0), (6.0, 3.0), (2.0, 3.0))       # lados colineares, cobre x de 2 a 4 (rodada 2)
    assert pl.vazios(figs(metade)) == []
    # área em comum à mão: [0,4]×[0,3] com [2,6]×[0,3] = 2 × 3 = 6 m²; com o triângulo (0,0)-(4,0)-(0,3) = 6 m²;
    # com [3,5]×[2,4] = 1 × 1 = 1 m²; com a vizinha [4,8]×[0,3] = 0
    painel = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0))
    assert pl.area_em_comum(painel, metade) == pytest.approx(6.0)
    assert pl.area_em_comum(painel, ((0.0, 0.0), (4.0, 0.0), (0.0, 3.0))) == pytest.approx(6.0)
    assert pl.area_em_comum(painel, ((3.0, 2.0), (5.0, 2.0), (5.0, 4.0), (3.0, 4.0))) == pytest.approx(1.0)
    assert pl.area_em_comum(painel, vizinha) == pytest.approx(0.0, abs=1e-12)
    em_l = ((0.0, 0.0), (4.0, 0.0), (4.0, 1.0), (1.0, 1.0), (1.0, 3.0), (0.0, 3.0))  # L: 4·1 + 1·2 = 6 m²
    assert pl.area_em_comum(painel, em_l) == pytest.approx(6.0)
    d = pl.diagonais_do_vazio(((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)))
    assert {frozenset(s) for s in d} == {frozenset({(0.0, 0.0), (4.0, 3.0)}), frozenset({(4.0, 0.0), (0.0, 3.0)})}


def test_vazio_sem_laje():
    ed = edificio_exemplo()                              # cópia própria: o teste tira uma laje
    tipo = _pav(ed, "Tipo")
    figuras = pl.figuras_da_planta(ed, tipo.id)
    assert pl.vazios(figuras) == []                      # todos os painéis do Tipo têm laje
    alvo = tipo.lajes[0]
    caixa_laje = _caixa(alvo.contorno)
    tipo.lajes.remove(alvo)
    v = pl.vazios(pl.figuras_da_planta(ed, tipo.id))
    assert len(v) == 1
    # o vazio é o painel entre os eixos das vigas em volta da laje retirada: contém o centro da laje
    cx, cy = (caixa_laje[0] + caixa_laje[2]) / 2, (caixa_laje[1] + caixa_laje[3]) / 2
    assert pg.ponto_no_poligono((cx, cy), v[0]) == pg.DENTRO


def test_deslocamento_do_titulo_grava_e_valida():
    import json
    from estructo.modelo import Obra, Projeto, validar
    from estructo.modelo import arquivo_provisorio as ap
    ed = edificio_exemplo()
    v1 = next(v for v in _pav(ed, "Tipo").vigas if v.nome == "V1")
    v1.deslocamento_titulo = (0.25, -0.5)
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    lido = ap.de_dicionario(json.loads(json.dumps(ap.para_dicionario(projeto))))
    v1b = next(v for v in _pav(lido.edificios[0], "Tipo").vigas if v.nome == "V1")
    assert v1b.deslocamento_titulo == (0.25, -0.5)
    assert not [p for p in validar(lido) if "deslocamento_titulo" in p.caminho]
    v1b.deslocamento_titulo = (float("nan"), 0.0)
    assert [p for p in validar(lido) if "deslocamento_titulo" in p.caminho]


def test_mover_o_titulo_nao_desatualiza_o_processamento():
    """Posição do título é desenho (D-16, FORA_DA_ASSINATURA): o hash do modelo não muda."""
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.revisoes import calcular_hash
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    antes = calcular_hash(projeto, ed)
    next(v for v in _pav(ed, "Tipo").vigas if v.nome == "V1").deslocamento_titulo = (0.3, 0.4)
    assert calcular_hash(projeto, ed) == antes
    next(v for v in _pav(ed, "Tipo").vigas if v.nome == "V1").b = 0.20      # mudar o modelo continua mudando
    assert calcular_hash(projeto, ed) != antes


def test_mover_o_titulo_nao_muda_as_assinaturas_do_processamento():
    """Revisor J.1g M1: o plano de processamento (D-16) também ignora o deslocamento do título."""
    from estructo.processamento import assinaturas
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    antes = assinaturas(ed)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    v1.deslocamento_titulo = (0.3, 0.4)
    assert assinaturas(ed) == antes
    tipo.lajes[0].deslocamento_titulo = (0.2, 0.1)            # J.1j (revisão M1): laje e pilar também
    ed.pilares[0].deslocamento_titulo = (1.0, -1.0)
    assert assinaturas(ed) == antes
    v1.b = 0.20
    depois = assinaturas(ed)
    assert depois[tipo.id] != antes[tipo.id]


def test_linha_de_chamada_do_titulo_movido():
    """PLA-37: título movido pelo grip para longe do elemento ganha linha de chamada até o ponto mais perto do
    contorno (seta ali). Oráculo manual: pilar 20 × 40 centrado na origem (x de −0,10 a 0,10, y de −0,20 a 0,20)."""
    contorno = ((-0.10, -0.20), (0.10, -0.20), (0.10, 0.20), (-0.10, 0.20))
    f = pl.Figura("P", "Pilar", "P1", (contorno,), posicao_rotulo=(1.10, 0.0), titulo_movido=True)
    # o ponto mais perto do contorno é (0,10; 0) na face direita, a 1,00 m: passa do limite de 0,25 m
    assert pl.linha_de_chamada(f, 0.25) == (pytest.approx((1.10, 0.0)), pytest.approx((0.10, 0.0)))
    assert pl.linha_de_chamada(f, 1.5) is None                              # perto: sem linha
    canto = pl.Figura("P", "Pilar", "P1", (contorno,), posicao_rotulo=(0.40, -0.60), titulo_movido=True)
    # fora do canto (0,10; −0,20): distância √(0,3² + 0,4²) = 0,5 m
    seg = pl.linha_de_chamada(canto, 0.25)
    assert seg[1] == pytest.approx((0.10, -0.20)) and math.dist(*seg) == pytest.approx(0.5)
    parado = pl.Figura("P", "Pilar", "P1", (contorno,), posicao_rotulo=(1.10, 0.0))
    assert pl.linha_de_chamada(parado, 0.25) is None                      # posição automática: nunca
    dentro = pl.Figura("L", "Laje", "L1", (((0, 0), (5, 0), (5, 4), (0, 4)),), posicao_rotulo=(1.0, 1.0),
                       titulo_movido=True)
    assert pl.linha_de_chamada(dentro, 0.1) is None                       # título dentro da laje: sem linha


def test_deslocamento_do_titulo_do_pilar_e_da_laje():
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    pilar, laje = e.pilares[0], tipo.lajes[0]
    antes = {f.elemento_id: f.posicao_rotulo for f in pl.figuras_da_planta(e, tipo.id)}
    pilar.deslocamento_titulo, laje.deslocamento_titulo = (1.0, -0.5), (0.3, 0.2)
    depois = {f.elemento_id: f for f in pl.figuras_da_planta(e, tipo.id) if f.camada == "ativo"}
    assert depois[pilar.id].posicao_rotulo == pytest.approx((antes[pilar.id][0] + 1.0, antes[pilar.id][1] - 0.5))
    assert depois[laje.id].posicao_rotulo == pytest.approx((antes[laje.id][0] + 0.3, antes[laje.id][1] + 0.2))
    assert depois[pilar.id].titulo_movido and depois[laje.id].titulo_movido


def _viga(ident, eixo, b=0.20, alturas=(-0.50, 0.0)):
    from estructo.geometria.solidos import faixa_viga
    return (ident, tuple(eixo), tuple(faixa_viga(a, c, b) for a, c in zip(eixo, eixo[1:])), alturas)


def _cantos(contorno):
    return sorted((round(x, 6), round(y, 6)) for x, y in contorno)


def test_acabamento_do_canto_em_l_sem_pilar():
    """Pedido do Eng. Rodrigo (09/11/2026, captura do canto): duas vigas 20 cm em L, eixos (0,0)–(4,0) e (0,0)–(0,3),
    mesma altura. Cálculo manual: a A (primeira nos IDs) vai até a face de fora da B, x = −0,10, e fecha o canto
    (sem o dente de 10 × 10 cm); a B para na face de cima da A, y = +0,10. Áreas: A = 4,10 × 0,20 = 0,82 m²;
    B = 2,90 × 0,20 = 0,58 m²; soma = área do L sem sobreposição."""
    r = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (4, 0)]), _viga("B", [(0, 0), (0, 3)])])
    assert _cantos(r["A"][0]) == _cantos([(-0.1, -0.1), (4.0, -0.1), (4.0, 0.1), (-0.1, 0.1)])
    assert _cantos(r["B"][0]) == _cantos([(-0.1, 0.1), (0.1, 0.1), (0.1, 3.0), (-0.1, 3.0)])
    assert abs(pg.area_assinada(r["A"][0])) + abs(pg.area_assinada(r["B"][0])) == pytest.approx(0.82 + 0.58)


def test_acabamento_do_t_e_da_polilinha():
    """T: a B chega no meio da A (eixo (−2,0)–(4,0)). Mais alta (1 m contra 50 cm), a B fica inteira até a face de fora
    da A, y = −0,10, e a A sai em dois pedaços, como a fôrma do TQS (decisão do Eng. Rodrigo de 29/11/2026, «desenhar o
    encontro como o TQS», conferida nos edifícios de teste EST-ENC-T do TQS V26 sem edição; antes, a B parava na face da
    A, y = 0,10). Com a mesma altura, a B para na face da A. Polilinha em U (0,3)–(0,0)–(4,0)–(4,3), 20 cm: um contorno só de 8 vértices; área = 2 × 3,10 × 0,20 + 4,20 × 0,20
    − 2 × 0,20 × 0,20 (cantos contados duas vezes) = 1,24 + 0,84 − 0,08 = 2,00 m²."""
    r = pl.acabamento_dos_encontros([_viga("A", [(-2, 0), (4, 0)]), _viga("B", [(0, 0), (0, 3)], alturas=(-1.0, 0.0))])
    assert sorted(_caixa(c) for c in r["A"]) == [pytest.approx((-2.0, -0.1, -0.1, 0.1)),
                                                  pytest.approx((0.1, -0.1, 4.0, 0.1))]
    assert _cantos(r["B"][0]) == _cantos([(-0.1, -0.1), (0.1, -0.1), (0.1, 3.0), (-0.1, 3.0)])
    r = pl.acabamento_dos_encontros([_viga("A", [(-2, 0), (4, 0)]), _viga("B", [(0, 0), (0, 3)])])
    assert _cantos(r["A"][0]) == _cantos([(-2, -0.1), (4, -0.1), (4, 0.1), (-2, 0.1)])
    assert _cantos(r["B"][0]) == _cantos([(-0.1, 0.1), (0.1, 0.1), (0.1, 3.0), (-0.1, 3.0)])
    u = pl.acabamento_dos_encontros([_viga("U", [(0, 3), (0, 0), (4, 0), (4, 3)])])["U"]
    assert len(u) == 1 and len(u[0]) == 8 and abs(pg.area_assinada(u[0])) == pytest.approx(2.00)
    # continuação em linha reta de outra viga: nada a esticar (a ponta fica no eixo)
    reta = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (4, 0)]), _viga("B", [(4, 0), (8, 0)])])
    assert _caixa(reta["A"][0]) == pytest.approx((0.0, -0.1, 4.0, 0.1))


def test_acabamento_com_pilar_no_canto():
    """L com pilar 30 × 30 centrado no canto: o pilar corta as duas vigas (pilar > viga, como no 3D). Cálculo manual:
    A de x = 0,15 (face do pilar) a 4,00; B de y = 0,15 a 3,00."""
    pilar = [(-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)]
    r = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (4, 0)]), _viga("B", [(0, 0), (0, 3)])], [pilar])
    assert _caixa(r["A"][0]) == pytest.approx((0.15, -0.1, 4.0, 0.1))
    assert _caixa(r["B"][0]) == pytest.approx((-0.1, 0.15, 0.1, 3.0))


def test_linha_do_encontro_some_com_fundos_alinhados():
    """PLA-49 (Eng. Rodrigo, 09/11/2026): L de vigas 20 cm, (0,0)–(4,0) e (0,0)–(0,3). Mesmo fundo (−0,50): a linha
    y = 0,10 de x = −0,10 a 0,10, comum às duas, some das duas; o resto do contorno fica (A: 4 lados, o de cima de 0,10
    a 4,00; B: 3 lados). Fundo diferente (B com 40 cm, fundo −0,40): a linha fica nas duas (A e B com 4 lados)."""
    c = pl.acabamento_dos_encontros([_viga("A", [(0, 0), (4, 0)]), _viga("B", [(0, 0), (0, 3)])])
    a = pl.arestas_visiveis(c, {"A": -0.5, "B": -0.5})
    def tem(segs, p, q):
        return any(_cantos([x, y]) == _cantos([p, q]) for x, y in segs)
    assert len(a["A"]) == 4 and tem(a["A"], (4.0, 0.1), (0.1, 0.1)) and not tem(a["A"], (4.0, 0.1), (-0.1, 0.1))
    assert len(a["B"]) == 3 and not tem(a["B"], (-0.1, 0.1), (0.1, 0.1))
    a = pl.arestas_visiveis(c, {"A": -0.5, "B": -0.4})
    assert len(a["A"]) == 4 and tem(a["A"], (4.0, 0.1), (-0.1, 0.1))
    assert len(a["B"]) == 4 and tem(a["B"], (-0.1, 0.1), (0.1, 0.1))
