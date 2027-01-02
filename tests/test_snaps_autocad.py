"""J.19 (pedido de 11/11/2026 19h22): modos de captura do AutoCAD. Oráculos por geometria analítica feita à mão em cada
teste (pontos médios, centroides por decomposição em retângulos, tangentes por α = acos(r/d), retas prolongadas)."""
from __future__ import annotations

import math

import pytest

from estructo.geometria import snaps as sn

R = 0.2      # raio de captura (m)


def _so(tipo, cursor, refs, **kw):
    return sn.resolver(cursor, refs, R, ativos={tipo}, **kw)


def test_ponto_medio():
    refs = sn.referencias(segmentos=[((0, 0), (4, 0))])
    s = _so("Ponto médio", (2.1, 0.05), refs)
    assert s.tipo == "Ponto médio" and s.ponto == pytest.approx((2.0, 0.0))


def test_centro_pelo_centro_e_pela_curva():
    c = ((1.0, 1.0), 2.0, 0.0, 2 * math.pi)
    refs = sn.referencias(circulos=[c])
    assert _so("Centro", (1.1, 0.95), refs).ponto == pytest.approx((1.0, 1.0))
    # sobre a curva a 45° (1 + 2·cos 45°; 1 + 2·sen 45°) = (2,41421; 2,41421): o centro dela
    s = _so("Centro", (2.42, 2.40), refs)
    assert s.tipo == "Centro" and s.ponto == pytest.approx((1.0, 1.0))
    # com todos os modos ligados, o Mais próximo (sobre a mesma curva) vem antes do centro pela curva
    assert sn.resolver((2.42, 2.40), refs, R).tipo == "Mais próximo"


def test_quadrante_so_no_trecho_do_arco():
    arco = ((0.0, 0.0), 1.0, 0.0, math.pi / 2)          # de 0° a 90°, anti-horário
    refs = sn.referencias(circulos=[arco])
    assert _so("Quadrante", (0.95, 0.05), refs).ponto == pytest.approx((1.0, 0.0))
    assert _so("Quadrante", (0.05, 0.95), refs).ponto == pytest.approx((0.0, 1.0))
    assert _so("Quadrante", (-0.95, 0.0), refs) is None  # 180° fora do arco


def test_tangente_pelo_ponto_base():
    # base (5; 0), círculo de centro na origem e raio 3: d = 5, α = acos(3/5); tangência em (3·0,6; ±3·0,8) = (1,8; ±2,4)
    refs = sn.referencias(circulos=[((0.0, 0.0), 3.0, 0.0, 2 * math.pi)])
    s = _so("Tangente", (1.85, 2.35), refs, base=(5.0, 0.0))
    assert s.tipo == "Tangente" and s.ponto == pytest.approx((1.8, 2.4))
    assert _so("Tangente", (1.85, 2.35), refs) is None                      # sem ponto base não há tangente


def test_centro_geometrico_do_l():
    # L = retângulo [0;2]×[0;1] (área 2, centro (1; 0,5)) + [0;1]×[1;2] (área 1, centro (0,5; 1,5)):
    # centroide = ((2·1 + 1·0,5)/3; (2·0,5 + 1·1,5)/3) = (0,83333; 0,83333)
    anel = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]
    assert sn.centroide(anel) == pytest.approx((5 / 6, 5 / 6))
    refs = sn.referencias(poligonos=[anel])
    assert _so("Centro geométrico", (0.9, 0.8), refs).ponto == pytest.approx((5 / 6, 5 / 6))
    assert _so("Centro geométrico", (1.5, 0.02), refs) is None             # contorno estrutural: só perto do centroide
    desenho = sn.referencias(desenhados=[anel])
    s = _so("Centro geométrico", (1.5, 0.02), desenho)                     # forma desenhada: sobre o contorno também
    assert s.ponto == pytest.approx((5 / 6, 5 / 6))


def test_centro_geometrico_nao_rouba_o_lancamento_perto_da_laje():
    # revisor J.19: laje 6×5 como contorno estrutural; base (−2; 5), cursor (3,03; 4,98) perto da borda de cima:
    # o Ortogonal segue guiando para (3,03; 5), sem saltar para o centroide (3; 2,5)
    laje = [(0, 0), (6, 0), (6, 5), (0, 5)]
    refs = sn.referencias(poligonos=[laje])
    s = sn.resolver((3.03, 4.98), refs, R, base=(-2.0, 5.0), ativos={"Centro geométrico", "Ortogonal", "No eixo"})
    assert s.tipo == "Ortogonal" and s.ponto == pytest.approx((3.03, 5.0))
    # forma desenhada com o Ortogonal guiando: o Ortogonal também vence
    refs2 = sn.referencias(desenhados=[laje])
    s = sn.resolver((3.03, 4.98), refs2, R, base=(-2.0, 5.0), ativos={"Centro geométrico", "Ortogonal"})
    assert s.tipo == "Ortogonal"


def test_tangente_com_o_centro_ligado():
    # revisor J.19: com as capturas de fábrica (Centro ligado), o cursor sobre a curva perto da tangência dá a Tangente,
    # não o centro. Mesmo oráculo de test_tangente_pelo_ponto_base: tangência em (1,8; 2,4)
    refs = sn.referencias(circulos=[((0.0, 0.0), 3.0, 0.0, 2 * math.pi)])
    s = sn.resolver((1.85, 2.35), refs, R, base=(5.0, 0.0), ativos={"Centro", "Tangente", "Extremidade"})
    assert s.tipo == "Tangente" and s.ponto == pytest.approx((1.8, 2.4))
    s = sn.resolver((-2.1, 2.1), refs, R, base=(5.0, 0.0), ativos={"Centro", "Tangente"})   # longe da tangência
    assert s.tipo == "Centro" and s.ponto == pytest.approx((0.0, 0.0))


def test_ponto_medio_do_arco():
    # arco de raio 1 e centro na origem, de 0° a 180°: o meio é (0; 1)
    refs = sn.referencias(circulos=[((0.0, 0.0), 1.0, 0.0, math.pi)], medios_extra=[(0.0, 1.0)])
    assert _so("Ponto médio", (0.05, 1.03), refs).ponto == pytest.approx((0.0, 1.0))


def test_linha_adquirida_apagada_sai():
    # revisor J.19: a linha adquirida que já não existe (apagada, outro pavimento) não guia mais a Extensão
    seg = ((0.0, 0.0), (2.0, 0.0))
    adq = sn.adquirir((1.0, 0.05), sn.referencias(segmentos=[seg]), R)
    outra = sn.referencias(segmentos=[((10.0, 10.0), (12.0, 10.0))])
    assert sn.adquirir((50.0, 50.0), outra, R, adq) == ()


def test_no_e_insercao():
    refs = sn.referencias(nos=[(3.0, 3.0)], insercoes=[(5.0, 5.0)])
    assert _so("Nó", (3.05, 2.9), refs).ponto == pytest.approx((3.0, 3.0))
    assert _so("Inserção", (5.1, 5.0), refs).ponto == pytest.approx((5.0, 5.0))
    assert _so("Nó", (5.1, 5.0), refs) is None


def test_extensao_da_linha_adquirida():
    seg = ((0.0, 0.0), (2.0, 0.0))
    refs = sn.referencias(segmentos=[seg])
    adq = sn.adquirir((1.0, 0.05), refs, R)
    assert adq == (seg,)
    s = _so("Extensão", (3.0, 0.05), refs, adquiridas=adq)
    assert s.tipo == "Extensão" and s.ponto == pytest.approx((3.0, 0.0))
    assert _so("Extensão", (1.0, 0.05), refs, adquiridas=adq) is None      # dentro do trecho não é extensão
    assert _so("Extensão", (3.0, 0.05), refs) is None                      # sem linha adquirida


def test_paralelo_pela_base():
    # linha adquirida a 45°; base (5; 0); cursor (6; 1,03) a 0,85° dela: o ponto vai para a paralela pela base,
    # a (1 + 1,03)/√2 = 1,43543 ao longo dela: (5 + 1,015; 1,015)
    seg = ((0.0, 0.0), (1.0, 1.0))
    refs = sn.referencias(segmentos=[seg])
    s = _so("Paralelo", (6.0, 1.03), refs, base=(5.0, 0.0), adquiridas=(seg,))
    assert s.tipo == "Paralelo" and s.ponto == pytest.approx((6.015, 1.015))
    assert _so("Paralelo", (6.0, 1.5), refs, base=(5.0, 0.0), adquiridas=(seg,)) is None   # 11,3° fora da tolerância


def test_intersecao_aparente_das_retas_prolongadas():
    # as retas y = 0 e x = 2 se cruzam em (2; 0), fora dos dois trechos
    a, b = ((0.0, 0.0), (1.0, 0.0)), ((2.0, -1.0), (2.0, -0.5))
    refs = sn.referencias(segmentos=[a, b])
    s = _so("Interseção aparente", (2.05, 0.05), refs, adquiridas=(a, b))
    assert s.tipo == "Interseção aparente" and s.ponto == pytest.approx((2.0, 0.0))
    assert _so("Interseção", (2.05, 0.05), refs) is None                    # a interseção de verdade não existe


def test_mais_proximo_na_linha_e_no_circulo():
    refs = sn.referencias(segmentos=[((0, 0), (4, 0))], circulos=[((10.0, 0.0), 1.0, 0.0, 2 * math.pi)])
    assert _so("Mais próximo", (1.3, 0.05), refs).ponto == pytest.approx((1.3, 0.0))
    # no círculo: o ponto da curva na direção centro→cursor, (10 + cos 30°; sen 30°)
    q = (10 + 1.1 * math.cos(math.radians(30)), 1.1 * math.sin(math.radians(30)))
    assert _so("Mais próximo", q, refs).ponto == pytest.approx((10 + math.cos(math.radians(30)), 0.5))


def test_distancia_decide_entre_os_de_ponto_e_apelido_antigo():
    refs = sn.referencias(pontos=[(0.0, 0.0)], segmentos=[((0, 0), (0.3, 0))], insercoes=[(0.12, 0.05)])
    assert sn.resolver((0.13, 0.04), refs, R).tipo == "Inserção"           # mais perto que a extremidade e o médio
    assert sn.normalizar_ativos({"Ponto"}) == {"Extremidade", "Inserção", "Centro", "Quadrante", "Nó"}


def test_adquirir_guarda_as_ultimas():
    segs = [((float(k), 0.0), (float(k), 1.0)) for k in range(6)]
    refs = sn.referencias(segmentos=segs)
    adq = ()
    for k in range(6):
        adq = sn.adquirir((k + 0.02, 0.5), refs, R, adq)
    assert adq == tuple(segs[-sn.MAX_ADQUIRIDAS:])
    assert sn.adquirir((50.0, 50.0), refs, R, adq) == adq                   # longe de tudo: nada muda


def test_trechos_vizinhos_da_curva_nao_dao_intersecao():
    # o círculo é desenhado em trechos retos; as pontas comuns de dois trechos não são interseção (sobre a curva vale o
    # centro). Uma linha que corta a curva dá interseção normalmente.
    from estructo.geometria import formas as fm
    f = fm.circulo((0.0, 0.0), (1.0, 0.0))
    refs = sn.referencias(curvas=f.segmentos(), circulos=[f.circulo])
    v = f.pontos[3]                                         # vértice do traçado, a 15°
    s = sn.resolver((v[0] + 0.01, v[1]), refs, R, ativos={"Interseção", "Centro"})
    assert s.tipo == "Centro"
    refs2 = sn.referencias(segmentos=[((-2.0, 0.5), (2.0, 0.5))], curvas=f.segmentos())
    x = (1 - 0.25) ** 0.5                                   # y = 0,5 corta x² + y² = 1 em x = √0,75 (no traçado, perto)
    s = sn.resolver((x, 0.5), refs2, R, ativos={"Interseção"})
    assert s.tipo == "Interseção" and s.ponto == pytest.approx((x, 0.5), abs=0.01)


def test_intersecao_de_circunferencias_e_exata():
    # a curva é desenhada em cordas de 5°; num raio de 4 m a corda passa a 4 mm do arco, e o cruzamento saía errado.
    # Oráculo: triângulo 3-4-5. Círculos r = 3 em (0; 0) e r = 4 em (5; 0) cruzam em x = 3²/5 = 1,80 e y = 3·4/5 = 2,40.
    from estructo.geometria import formas as fm
    a, b = fm.circulo((0.0, 0.0), (3.0, 0.0)), fm.circulo((5.0, 0.0), (1.0, 0.0))
    refs = sn.referencias(curvas=[*a.segmentos(), *b.segmentos()], circulos=[a.circulo, b.circulo])
    for y in (2.4, -2.4):
        assert _so("Interseção", (1.82, y * 0.99), refs).ponto == pytest.approx((1.8, y), abs=1e-9)
    # reta y = 0,5 com r = 3: x = √(9 − 0,25)
    refs = sn.referencias(segmentos=[((-4.0, 0.5), (4.0, 0.5))], curvas=a.segmentos(), circulos=[a.circulo])
    assert _so("Interseção", (2.97, 0.51), refs).ponto == pytest.approx((math.sqrt(8.75), 0.5), abs=1e-9)
    assert _so("Interseção", (-2.97, 0.51), refs).ponto == pytest.approx((-math.sqrt(8.75), 0.5), abs=1e-9)
