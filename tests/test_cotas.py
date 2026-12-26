"""Cotas da planta (pedidos do Eng. Rodrigo, 11/11/2026 00h28 a 00h32): geometria, texto e cota paramétrica.

Oráculos: contas à mão em cada teste (distâncias entre pontos dados, ângulos de triângulos conhecidos, comprimento de
arco = r·θ). Escala 1:50 → 1 mm de papel = 0,05 m no modelo.
"""
import math

import pytest

from estructo.desenho import cotas as ct

MM = lambda v: v * 50 / 1000.0          # noqa: E731  1:50
PAR = ct.ParametrosCota()


def test_numero_com_virgula_e_precisao():
    assert ct.numero(450.0, 0) == "450"
    assert ct.numero(1.2345, 2) == "1,23"
    assert ct.numero(-0.0001, 1) == "0,0"
    assert ct.formatar("Cota linear", 4.5, PAR) == "450"                       # 4,5 m em cm, sem casas
    assert ct.formatar("Cota linear", 4.5, ct.ParametrosCota(unidade="m", precisao=2)) == "4,50"
    assert ct.formatar("Cota linear", 0.125, ct.ParametrosCota(unidade="mm")) == "125"
    assert ct.formatar("Cota de raio", 0.3, PAR) == "R30"
    assert ct.formatar("Cota de diâmetro", 0.6, PAR) == "Ø60"
    assert ct.formatar("Cota angular", 60.0, PAR) == "60°"
    assert ct.formatar("Cota de arco", 1.0, PAR) == "⌒100"
    assert ct.formatar("Cota de arco", 1.0, ct.ParametrosCota(simbolo_arco="Nenhum")) == "100"


def test_orientacao_automatica_como_nos_cads():
    p1, p2 = (0.0, 0.0), (4.0, 3.0)
    assert ct.orientacao_linear(p1, p2, (2.0, 5.0)) == "horizontal"            # acima do vão em x
    assert ct.orientacao_linear(p1, p2, (6.0, 1.0)) == "vertical"              # à direita do vão em y
    assert ct.orientacao_linear(p1, p2, (6.0, 6.0)) == "horizontal"            # canto: |dx| 4 > |dy| 3


def test_cota_linear_horizontal():
    """(0;0) a (4,5;0,2), linha a y = 1: mede só o x, 4,5 m = 450 cm; linha de cota de (0;1) a (4,5;1);
    chamadas desde 1 mm de papel (0,05 m) acima dos pontos até 1,5 mm (0,075 m) acima da linha; texto 1,0 mm
    (0,05 m) acima do meio (afastamento pedido pelo Eng. Rodrigo em 23/11/2026; antes 0,8 mm)."""
    g = ct.geometria("Cota linear", [(0.0, 0.0), (4.5, 0.2), (2.0, 1.0)], PAR, MM)
    assert g.valor == pytest.approx(4.5) and g.texto == "450" and g.angulo_texto == pytest.approx(0.0)
    linha, ch1, ch2 = g.linhas
    assert linha[0] == pytest.approx((0.0, 1.0)) and linha[1] == pytest.approx((4.5, 1.0))
    assert ch1[0] == pytest.approx((0.0, 0.05)) and ch1[1] == pytest.approx((0.0, 1.075))
    assert ch2[0] == pytest.approx((4.5, 0.25)) and ch2[1] == pytest.approx((4.5, 1.075))
    assert g.ponto_texto == pytest.approx((2.25, 1.05))
    assert [a for _p, a in g.simbolos] == pytest.approx([180.0, 0.0])          # um para cada lado
    # mesmos pontos na ordem inversa: mesma cota
    h = ct.geometria("Cota linear", [(4.5, 0.2), (0.0, 0.0), (2.0, 1.0)], PAR, MM)
    assert h.linhas[0][0] == pytest.approx((0.0, 1.0)) and h.valor == pytest.approx(4.5)


def test_cota_linear_vertical_texto_de_baixo_para_cima():
    """(0;0) a (0,3;2), posição à esquerda em x = −1: mede 2 m; texto a 90° (lido de baixo para cima), deslocado para
    −x (o "em cima" do texto girado)."""
    g = ct.geometria("Cota linear", [(0.0, 0.0), (0.3, 2.0), (-1.0, 1.0)], PAR, MM)
    assert g.valor == pytest.approx(2.0) and g.texto == "200"
    assert g.linhas[0][0] == pytest.approx((-1.0, 0.0)) and g.linhas[0][1] == pytest.approx((-1.0, 2.0))
    assert g.angulo_texto == pytest.approx(90.0)
    assert g.ponto_texto == pytest.approx((-1.05, 1.0))
    assert ct.geometria("Cota linear", [(0.0, 0.0), (0.0, 2.0), (1.0, 1.0)], PAR, MM, "horizontal") is None   # dx = 0


def test_cota_alinhada_inclinada():
    """(0;0) a (3;4): 5 m; posição a 1 m do lado esquerdo do sentido (normal (−0,8; 0,6))."""
    g = ct.geometria("Cota alinhada", [(0.0, 0.0), (3.0, 4.0), (-0.8, 0.6)], PAR, MM)
    assert g.valor == pytest.approx(5.0) and g.texto == "500"
    a, b = g.linhas[0]
    assert a == pytest.approx((-0.8, 0.6)) and b == pytest.approx((2.2, 4.6))
    assert g.angulo_texto == pytest.approx(math.degrees(math.atan2(4, 3)))
    # o texto nunca fica de cabeça para baixo: medindo de (3;4) para (0;0) o ângulo segue legível
    h = ct.geometria("Cota alinhada", [(3.0, 4.0), (0.0, 0.0), (-0.8, 0.6)], PAR, MM)
    assert h.angulo_texto == pytest.approx(math.degrees(math.atan2(4, 3)))


def test_cota_angular_e_lado_da_posicao():
    """Vértice na origem, lados para (1;0) e (0;1): 90°; com a posição no quadrante oposto, o replemento 270°."""
    g = ct.geometria("Cota angular", [(0.0, 0.0), (2.0, 0.0), (0.0, 2.0), (1.0, 1.0)], PAR, MM)
    assert g.valor == pytest.approx(90.0) and g.texto == "90°"
    centro, raio, inicio, varredura = g.arcos[0]
    assert centro == pytest.approx((0.0, 0.0)) and raio == pytest.approx(math.sqrt(2)) and varredura == pytest.approx(90)
    g2 = ct.geometria("Cota angular", [(0.0, 0.0), (2.0, 0.0), (0.0, 2.0), (-1.0, -1.0)], PAR, MM)
    assert g2.valor == pytest.approx(270.0)
    # 60°: lado para (1;0) e para (cos 60; sen 60)
    g3 = ct.geometria("Cota angular", [(0.0, 0.0), (1.0, 0.0), (0.5, math.sqrt(3) / 2), (0.8, 0.3)],
                      ct.ParametrosCota(precisao_angular=1), MM)
    assert g3.texto == "60,0°"


def test_cota_de_arco_raio_e_diametro():
    """Arco de raio 2 de 0° a 90° (pontos (2;0), (√2;√2), (0;2)): comprimento π·2/2 = 3,1416 m = 314 cm."""
    g = ct.geometria("Cota de arco", [(2.0, 0.0), (math.sqrt(2), math.sqrt(2)), (0.0, 2.0), (2.5, 2.5)], PAR, MM)
    assert g.valor == pytest.approx(math.pi) and g.texto == "⌒314"
    assert g.arcos[0][1] == pytest.approx(math.hypot(2.5, 2.5)) and g.arcos[0][3] == pytest.approx(90.0)
    # mesmo arco dado do fim para o início
    h = ct.geometria("Cota de arco", [(0.0, 2.0), (math.sqrt(2), math.sqrt(2)), (2.0, 0.0), (2.5, 2.5)], PAR, MM)
    assert h.valor == pytest.approx(math.pi)
    assert ct.geometria("Cota de arco", [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (1.0, 1.0)], PAR, MM) is None
    r = ct.geometria("Cota de raio", [(1.0, 1.0), (1.3, 1.4)], PAR, MM)
    assert r.valor == pytest.approx(0.5) and r.texto == "R50" and len(r.simbolos) == 1
    d = ct.geometria("Cota de diâmetro", [(1.0, 1.0), (1.3, 1.4)], PAR, MM)
    assert d.valor == pytest.approx(1.0) and d.texto == "Ø100"
    assert d.linhas[0][0] == pytest.approx((0.7, 0.6)) and len(d.simbolos) == 2


def test_tamanhos_seguem_a_escala_da_vista():
    """Mesmo texto e chamada em mm de papel: em 1:100 o afastamento no modelo dobra em relação a 1:50."""
    p = [(0.0, 0.0), (4.0, 0.0), (2.0, 1.0)]
    g50 = ct.geometria("Cota linear", p, PAR, MM)
    g100 = ct.geometria("Cota linear", p, PAR, lambda v: v * 100 / 1000.0)
    # 1,0 mm de papel (23/11/2026): 0,05 m em 1:50 e 0,10 m em 1:100
    assert g50.ponto_texto[1] - 1.0 == pytest.approx(0.05) and g100.ponto_texto[1] - 1.0 == pytest.approx(0.10)


def test_cota_parametrica_acompanha_o_pilar():
    """Cota amarrada aos dois vértices de baixo do P1 (20/40, ângulo 0: b = 20 cm em x): b passa a 30 cm e o pilar
    anda 1 m em x; a cota mede 30 cm e anda junto (os pontos são os novos cantos, x = 1 ± 0,15). Apagado o pilar,
    usa os pontos gravados e fica perdida."""
    from estructo.modelo import DesenhoPlanta
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    mapa = ct.mapa_de_ancoras(ed, pav)
    vertices = [(k, q) for k, q in mapa.items() if k.startswith(p1.id + "|n4v")]
    assert len(vertices) == 4
    (k1, q1), (k2, q2) = sorted(sorted(vertices, key=lambda kq: kq[1][1])[:2], key=lambda kq: kq[1][0])
    assert q1 == pytest.approx((-0.1, -0.2)) and q2 == pytest.approx((0.1, -0.2))
    assert ct.ancora_no_ponto(mapa, (q1[0] + 1e-4, q1[1])) == k1
    assert ct.ancora_no_ponto(mapa, (q1[0] + 0.05, q1[1])) == ""
    cota = DesenhoPlanta("Cota linear", "CT1", pontos=[q1, q2, (0.0, -0.7)], ancoras=[k1, k2],
                         orientacao="horizontal")
    pontos, perdida = ct.pontos_da_cota(cota, mapa)
    assert not perdida and ct.geometria(cota.tipo, pontos, PAR, MM, cota.orientacao).valor == pytest.approx(0.20)
    for lance in p1.lances:
        lance.b = 0.30
    p1.x += 1.0
    pontos, perdida = ct.pontos_da_cota(cota, ct.mapa_de_ancoras(ed, pav))
    g = ct.geometria(cota.tipo, pontos, PAR, MM, cota.orientacao)
    assert not perdida and g.valor == pytest.approx(0.30) and g.texto == "30"
    assert pontos[0] == pytest.approx((0.85, -0.2)) and pontos[1] == pytest.approx((1.15, -0.2))
    assert pontos[2] == pytest.approx((0.0, -0.7))                     # a posição da linha de cota fica
    ed.pilares.remove(p1)
    pontos, perdida = ct.pontos_da_cota(cota, ct.mapa_de_ancoras(ed, pav))
    assert perdida and pontos[0] == pytest.approx(q1)
    assert ct.elementos_amarrados(cota) == {p1.id}


def test_ancoras_da_viga_no_eixo_e_nas_faces():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    v = pav.vigas[0]
    mapa = ct.mapa_de_ancoras(ed, pav)
    n = len(v.pontos)
    assert mapa[f"{v.id}|n{n}e0"] == pytest.approx(tuple(v.pontos[0]))
    faces = [k for k in mapa if k.startswith(f"{v.id}|n{n}f0v")]
    assert len(faces) == 4
    # vértice de face e ponto do eixo no mesmo lugar não acontecem; a face ganha do eixo quando coincidem
    k = faces[0]
    assert ct.ancora_no_ponto({k: mapa[k], f"{v.id}|n{n}e0": mapa[k]}, mapa[k]) == k
    # a viga ganha um vértice no meio: as âncoras antigas somem (cota perdida, não pula para outro ponto)
    from estructo.modelo import DesenhoPlanta
    cota = DesenhoPlanta("Cota linear", "CT1", pontos=[tuple(v.pontos[0]), tuple(v.pontos[-1]), (0.0, -1.0)],
                         ancoras=[f"{v.id}|n{n}e0", f"{v.id}|n{n}e{n - 1}"])
    a, b = v.pontos[0], v.pontos[1]
    v.pontos.insert(1, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    _pontos, perdida = ct.pontos_da_cota(cota, ct.mapa_de_ancoras(ed, pav))
    assert perdida


def _cota_do_p1():
    """Cota horizontal amarrada aos cantos de baixo do P1 (20/40 em (0;0)), linha em y = −0,7."""
    from estructo.modelo import DesenhoPlanta
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    mapa = ct.mapa_de_ancoras(ed, pav)
    k1 = ct.ancora_no_ponto(mapa, (-0.1, -0.2))
    k2 = ct.ancora_no_ponto(mapa, (0.1, -0.2))
    cota = DesenhoPlanta("Cota linear", "CT1", pontos=[(-0.1, -0.2), (0.1, -0.2), (0.0, -0.7)], ancoras=[k1, k2],
                         orientacao="horizontal")
    pav.desenhos.append(cota)
    return ed, pav, p1, cota


def test_copiar_cota_parametrica_com_e_sem_o_pilar():
    """Revisor J.12. Copiada junto com o P1 (dx = 5 m), a cópia amarra na cópia do pilar: mede 20 cm em x = 4,9 a 5,1.
    Copiada sozinha, solta-se onde o P1 está e anda 5 m: mede 20 cm em 4,9 a 5,1 e não volta ao original."""
    from estructo.modelo import comandos as cm
    ed, pav, p1, cota = _cota_do_p1()
    dif = cm.copiar(ed, [p1.id, cota.id], 5.0, 0.0)
    cm.aplicar(ed, dif)
    copia_pilar = next(e.objeto for e in dif.criados if e.tipo == "Pilar")
    copia = next(e.objeto for e in dif.criados if e.tipo == "DesenhoPlanta")
    assert all(a.startswith(copia_pilar.id + "|") for a in copia.ancoras)
    pontos, perdida = ct.pontos_da_cota(copia, ct.mapa_de_ancoras(ed, pav))
    assert not perdida and pontos[0] == pytest.approx((4.9, -0.2)) and pontos[1] == pytest.approx((5.1, -0.2))
    assert pontos[2] == pytest.approx((5.0, -0.7))
    # sozinha: o P1 andou antes; a cópia sai do lugar atual dele
    p1.x += 1.0
    dif2 = cm.copiar(ed, [cota.id], 5.0, 0.0)
    cm.aplicar(ed, dif2)
    so = dif2.criados[0].objeto
    assert so.ancoras == ["", ""]
    pontos, perdida = ct.pontos_da_cota(so, ct.mapa_de_ancoras(ed, pav))
    assert not perdida and pontos[0] == pytest.approx((5.9, -0.2)) and pontos[1] == pytest.approx((6.1, -0.2))


def test_girar_e_espelhar_a_cota_linear_trocam_a_direcao():
    """Revisor J.12: girada 90° com o P1 (20/40 vira 40/20 em x), a cota horizontal passa a vertical e mede os 20 cm
    da seção girada em y; girada 30° sozinha volta a ser decidida pela posição; espelhada numa reta a 45° troca."""
    from estructo.modelo import comandos as cm
    ed, pav, p1, cota = _cota_do_p1()
    cm.aplicar(ed, cm.girar(ed, [p1.id, cota.id], (0.0, 0.0), math.pi / 2))
    assert cota.orientacao == "vertical"
    pontos, perdida = ct.pontos_da_cota(cota, ct.mapa_de_ancoras(ed, pav))
    g = ct.geometria(cota.tipo, pontos, PAR, MM, cota.orientacao)
    assert not perdida and g is not None and g.valor == pytest.approx(0.20)
    cm.aplicar(ed, cm.girar(ed, [cota.id], (0.0, 0.0), math.radians(30)))
    assert cota.orientacao == ""
    _ed, _pav, _p1, outra = _cota_do_p1()
    cm.aplicar(_ed, cm.espelhar(_ed, [outra.id], (0.0, 0.0), (1.0, 1.0), apagar_originais=True))
    assert outra.orientacao == "vertical"


@pytest.mark.parametrize("apagar", [True, False])
def test_espelhar_pilar_com_a_cota_reancora_pela_geometria(apagar):
    """Revisor J.12 (2ª rodada). P1 20/40 em (0;0) e a cota na face de baixo (y = −0,2), espelhados na reta y = −1:
    a face vai para y = −2 + 0,2 = −1,8 (oráculo: reflexão y' = 2·(−1) − y). A cota tem de medir essa face, não a
    oposta (y = −2,2), amarrada ao pilar espelhado (o próprio ou a cópia)."""
    from estructo.modelo import comandos as cm
    ed, pav, p1, cota = _cota_do_p1()
    dif = cm.espelhar(ed, [p1.id, cota.id], (0.0, -1.0), (1.0, -1.0), apagar_originais=apagar)
    cm.aplicar(ed, dif)
    if apagar:
        nova, pilar = cota, p1
    else:
        nova = next(e.objeto for e in dif.criados if e.tipo == "DesenhoPlanta")
        pilar = next(e.objeto for e in dif.criados if e.tipo == "Pilar")
    assert all(a.startswith(pilar.id + "|") for a in nova.ancoras)
    pontos, perdida = ct.pontos_da_cota(nova, ct.mapa_de_ancoras(ed, pav))
    assert not perdida
    assert sorted(pontos[:2]) == [pytest.approx((-0.1, -1.8)), pytest.approx((0.1, -1.8))]


def test_espelhar_viga_reancora_o_ponto_do_eixo():
    """V1 de (0;0) a (14;0) e uma cota amarrada no início do eixo, espelhadas em x = 20 apagando os originais: o ponto
    (0;0) vai para (40;0) (x' = 2·20 − x). Também a cota que ficou, medindo a viga espelhada sozinha."""
    from estructo.modelo import DesenhoPlanta
    from estructo.modelo import comandos as cm
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    v1 = next(v for v in pav.vigas if v.nome == "V1")
    assert [tuple(q) for q in v1.pontos] == [(0.0, 0.0), (14.0, 0.0)]
    mapa = ct.mapa_de_ancoras(ed, pav)
    chave = ct.ancora_no_ponto({k: q for k, q in mapa.items() if k.startswith(v1.id)}, (0.0, 0.0))
    cota = DesenhoPlanta("Cota alinhada", "CT1", pontos=[(0.0, 0.0), (3.0, 0.0), (1.0, -1.0)], ancoras=[chave, ""])
    pav.desenhos.append(cota)
    cm.aplicar(ed, cm.espelhar(ed, [v1.id], (20.0, 0.0), (20.0, 1.0), apagar_originais=True))
    pontos, perdida = ct.pontos_da_cota(cota, ct.mapa_de_ancoras(ed, pav))
    assert not perdida and pontos[0] == pytest.approx((40.0, 0.0)) and pontos[1] == pytest.approx((3.0, 0.0))
