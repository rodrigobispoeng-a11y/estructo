"""Q.9g (D-481): blocos de contorno não retangular (triangular, 2-3, pentagonal, hexagonal).

Oráculos:
- contorno do bloco triangular de 3 estacas (catálogo, regra do FundaCalc): cálculo manual passo a passo abaixo;
- medidas do detalhe «B2=B3=B22» do escritório (bloco de 3 estacas ø50 a 125 cm, h = 75, c = 3; o DXF fica só na
  pasta privada, aqui só os números): forma 219 × 189 com lados de 172 e chanfros de 47; anel da cinta 168/43 com
  C=649; malha x «2x10 ø6.3 C/20» de retos (C − 88) 171, 194, 207, 184, 161, 138, 115, 92, 69, 46; tirante «3x4»
  U de reto 184. Onde a regra do código difere do modelo, a tolerância está escrita e a diferença na D-481.
"""
import math

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import arranjos as an
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import poligonal as pg
from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos

FCK = 25.0


def _tri(h=0.75, c=0.03, id_="B2"):
    """O bloco do modelo: ø50, eixos a 125 cm (2,5·D), folga 15 cm, pilar 19 × 40."""
    return an.bloco_padrao(an.CATALOGO[3][0], 0.50, h, 0.19, 0.40, fator=2.5, folga=0.15, cobrimento=c,
                           embutimento=0.05, fck=FCK, id_=id_)


def _lados(poli):
    return [math.hypot(b[0] - a[0], b[1] - a[1]) * 100 for a, b in zip(poli, poli[1:] + poli[:1])]


# ------------------------------------------------------------------ geometria
def test_contorno_triangular_manual_e_modelo():
    """Manual: triângulo das estacas de lado a = 125; retas paralelas aos lados a c = D/2 + folga = 40; o triângulo
    recuado tem lado a + 2·c·√3 = 263,56 e o vértice a 2c = 80 do eixo da estaca; o corte pela bissetriz a c = 40 do
    eixo tira um triângulo equilátero de altura 40, lado 2·40/√3 = 46,19 (o chanfro). Lado longo = 263,56 − 2·46,19
    = 171,18; largura = 171,18 + 46,19 = 217,37; altura = 263,56·√3/2 − 40 = 188,25.
    Modelo do escritório: 219 × 189, lados 172 e 47 (a forma dele é ao cm; diferença < 2 cm)."""
    b = _tri()
    lados = sorted(_lados(b.contorno))
    assert lados[:3] == pytest.approx([46.19] * 3, abs=0.01)
    assert lados[3:] == pytest.approx([171.18] * 3, abs=0.01)
    xs, ys = [p[0] for p in b.contorno], [p[1] for p in b.contorno]
    assert (max(xs) - min(xs)) * 100 == pytest.approx(217.37, abs=0.01)
    assert (max(ys) - min(ys)) * 100 == pytest.approx(188.25, abs=0.01)
    assert (max(xs) - min(xs)) * 100 == pytest.approx(219, abs=2.0)          # modelo
    assert (max(ys) - min(ys)) * 100 == pytest.approx(189, abs=1.0)


def test_recuar_e_corda():
    """Quadrado de 2 m recuado 0,1: lado 1,8; corda horizontal pelo centro do hexágono regular de raio 1 = 2."""
    q = [(0, 0), (2, 0), (2, 2), (0, 2)]
    assert sorted(_lados(pg.recuar(q, 0.1))) == pytest.approx([180.0] * 4)
    hexa = [(math.cos(math.radians(g)), math.sin(math.radians(g))) for g in range(0, 360, 60)]
    t0, t1 = pg.corda(hexa, (0.0, 0.0), (1.0, 0.0))
    assert t1 - t0 == pytest.approx(2.0)
    # a meia altura do lado inclinado (y = √3/4): x = ±(1 − y/√3) = ±0,75
    t0, t1 = pg.corda(hexa, (0.0, math.sqrt(3) / 4), (1.0, 0.0))
    assert t1 - t0 == pytest.approx(1.5)


def test_pentagono_no_catalogo():
    """Polígono regular de 5 estacas de lado e = 2,5·D, um vértice em cima: todos os lados = e."""
    arr = next(a for a in an.CATALOGO[5] if a.tipo == an.POLIGONO)
    pts = arr.coordenadas(0.4, 2.5)
    env = sorted(pts, key=lambda p: math.atan2(p[1], p[0]))
    assert _lados(env) == pytest.approx([100.0] * 5, abs=1e-6)
    assert max(pts, key=lambda p: p[1])[0] == pytest.approx(0.0, abs=1e-9)


# ------------------------------------------------------------------ armação do modelo B2=B3=B22
def _arm(as_lados=4.2, c=0.03):
    b = _tri(c=c)
    lados = tuple(ar.Lado(b.estacas[i].x, b.estacas[i].y, b.estacas[j].x, b.estacas[j].y, as_lados)
                  for i, j in pg.envoltoria_estacas(b))
    return b, ar.armar_bloco(b, ar.Necessidades(lados=lados))


def _por(arm, fam):
    return [p for p in arm.pecas if p.familia == fam]


def test_marcas_na_ordem_do_modelo():
    _b, arm = _arm()
    assert [(p.marca, p.familia) for p in arm.pecas] == [
        (1, "malha x"), (2, "tirante lado"), (3, "tirante lado"), (4, "tirante lado"), (5, "cinta"), (6, "cinta"),
        (7, "malha y")]


def test_cinta_em_duas_barras():
    """Cinta em duas barras abertas (Eng. Rodrigo, 22/11/2026, croqui do 3-2 e manual de boas práticas, cap. 4). Manual,
    pela face de fora a c = 3 do contorno: lado longo 171,18 − 2·3·tan 30° = 167,72; chanfro 46,19 − 3,46 = 42,72;
    o chanfro faz 60° com os lados longos (é perpendicular à bissetriz do canto de 60°).
    - Curta (base + os dois chanfros de baixo inteiros, D-481 f «face toda»): base a c, pernas a c + ø (lado a lado
      com a longa): o canto anda 0,63/sen 60° = 0,73 em cada ponta → 167,72 − 1,45 = 166,26 → 166; perna = chanfro
      42,72 + 0,73 (canto da base) − 2,18 (ponta 3ø por dentro do lado longo, 1,89/sen 60°) = 41,27 → 41;
      C = 2·41,27 + 166,26 = 248,8 → 249.
    - Longa (o resto e os dois chanfros de baixo inteiros): as pontas param 3ø (1,89) por dentro da base, a
      1,89/sen 60° = 2,18 do canto: 42,72 − 2,18 = 40,54 → 41; 41 + 168 + 43 + 168 + 41, C = 2·40,54 + 2·167,72 +
      42,72 = 459,3 → 459.
    Modelo (anel fechado, D-481): lados 168 e 43, C = 649."""
    _b, arm = _arm()
    curta, longa = _por(arm, "cinta")
    assert curta.trechos == (41, 166, 41) and curta.comprimento_cm == 249
    assert longa.trechos == (41, 168, 43, 168, 41) and longa.comprimento_cm == 459
    assert curta.quantidade == longa.quantidade and curta.espacamento_cm == longa.espacamento_cm


@pytest.mark.parametrize("n, idx, lados_curta", [(3, 0, 3), (5, 1, 3), (5, 2, 3)], ids=["triângulo", "3-2", "pentágono"])
def test_cinta_curta_no_lado_maior_de_baixo(n, idx, lados_curta):
    """A barra curta fica no lado mais longo; entre iguais, o mais horizontal e o de baixo (a base do triângulo e do
    pentágono); no 3-2 a face longa de 270 (o croqui do Eng. Rodrigo: a curta em cima, traspasse nas faces de 41)."""
    b = an.bloco_padrao(an.CATALOGO[n][idx], 0.4, 0.7, 0.2, 0.5, fator=2.5, folga=0.15)
    poli = pg.anti_horario(b.contorno)
    curta, longa = pg.lados_cinta(poli)
    assert len(curta) == lados_curta and len(longa) == len(poli) - 1
    assert set(curta) | set(longa) == set(range(len(poli)))
    assert set(curta) & set(longa) == {curta[0], curta[-1]}          # os dois lados do traspasse
    s = curta[1]
    (ax, ay), (bx, by) = poli[s], poli[(s + 1) % len(poli)]
    assert abs(by - ay) < 1e-9
    ys = [q[1] for q in poli]
    if n == 5 and idx == 1:
        assert ay == pytest.approx(max(ys)) and math.hypot(bx - ax, by - ay) == pytest.approx(2.70, abs=0.01)
    else:
        assert ay == pytest.approx(min(ys))


def test_pentagono_de_faces_regulares():
    """Eng. Rodrigo (22/11/2026): pentágono de faces regulares. Manual: estacas num pentágono de lado e = 2,5·40 =
    100, apótema e/(2·tg 36°) = 68,82; cada face paralela à das estacas a D/2 + folga = 35: apótema 103,82, lado
    2·103,82·tg 36° = 150,86 (os cinco iguais)."""
    b = an.bloco_padrao(an.CATALOGO[5][2], 0.4, 0.7, 0.2, 0.5, fator=2.5, folga=0.15)
    assert _lados(b.contorno) == pytest.approx([150.86] * 5, abs=0.01)


def test_malha_x_corda_manual_e_modelo():
    """Malha x: quantas barras = ⌊vão/20⌋ + 1 com o vão por dentro da cinta: base em y = −76,08 + 3,63 = −72,45,
    chanfro de cima em 112,17 − 3,63 = 108,54 → 180,99 − ø 0,63 = 180,36 → 10 barras (o modelo dá «2x10»).
    Espaçamento regular: a 1ª sobre o lado longo, a última sob o chanfro. Nos lados inclinados a 60°, a corda cai
    2·Δy/tan 60° de uma barra para a seguinte: Δy ≈ 180/9 = 20 → 23,1 (o modelo: 23 entre 207, 184, …, 46).
    Modelo (retos C − 88): 171, 194, 207, 184, 161, 138, 115, 92, 69, 46; a regra dá 4 cm a menos em cada um (a folga
    da dobra da cinta nos cantos, D-481, aceita pelo Eng. Rodrigo em 22/11) e fica a no máximo 5 cm do modelo; as duas
    de baixo, com as pontas nos chanfros do traspasse da cinta (duas barras lado a lado, as pernas um ø mais para
    dentro), ficam a no máximo 5 + 2·0,63/sen 60° = 6,5 cm."""
    _b, arm = _arm()
    mx = _por(arm, "malha x")[0]
    assert mx.quantidade == 10 and mx.grupos == 2 and mx.bitola == 6.3 and mx.espacamento_cm == 20
    modelo = [171, 194, 207, 184, 161, 138, 115, 92, 69, 46]
    assert len(mx.variaveis) == 10
    assert all(abs(a - m) <= 5 for a, m in list(zip(mx.variaveis, modelo))[2:])
    assert all(abs(a - m) <= 6.5 for a, m in list(zip(mx.variaveis, modelo))[:2])
    # da 3ª barra em diante as duas pontas estão nos lados inclinados: passo 2·20/√3 = 23,1 (piso ao cm: 23 ou 24)
    passos = [a - b for a, b in zip(mx.variaveis[2:], mx.variaveis[3:])]
    assert all(abs(d - 2 * 20 / math.sqrt(3)) <= 1.0 for d in passos)
    # a maior na altura do encontro do lado longo com o chanfro de baixo; a 1ª menor que a 2ª (chanfro)
    assert mx.variaveis[0] < mx.variaveis[1] < mx.variaveis[2] == max(mx.variaveis)


def test_comprimento_variavel_na_tabela():
    """Peça C=VAR: a tabela de ferros leva a média das barras para cima (o total da marca ≥ a soma das barras)."""
    _b, arm = _arm()
    mx = _por(arm, "malha x")[0]
    soma = sum(mx.comprimentos_cm)
    pos = next(p for p in arm.posicoes() if p.marca == mx.marca)
    assert pos.comprimento_cm == math.ceil(soma / len(mx.variaveis))
    assert pos.quantidade * pos.comprimento_cm >= 2 * soma            # ∩ e U (grupos = 2)
    assert mx.comprimentos_cm[0] == mx.trechos[0] * 2 + mx.variaveis[0]


def test_tirantes_nos_lados_como_o_modelo():
    """Três feixes, um por lado do triângulo, em camadas 1, 2 e 3 (os lados se cruzam dois a dois sobre as estacas).
    O modelo usa uma marca só («3x4 N2», reto 184) e as barras se cruzam no mesmo plano; aqui a camada de cima é
    cortada antes das pernas das de baixo (3D sem choque), então os retos diferem e cada feixe tem a sua marca
    (D-481, pergunta ao Eng. Rodrigo). O reto da 1ª camada não passa do modelo (184)."""
    _b, arm = _arm()
    tir = _por(arm, "tirante lado")
    assert len(tir) == 3 and len({p.marca for p in tir}) == 3
    assert sorted(p.nivel for p in tir) == [1, 2, 3]
    por_nivel = {p.nivel: p.trechos[1] for p in tir}
    assert por_nivel[1] <= 184 and por_nivel[1] > por_nivel[2] > por_nivel[3]
    assert all(p.quantidade >= 3 and p.bitola == 10.0 for p in tir)


def test_tirante_minimo_tres_barras_na_partida():
    """Sem esforço (armação de partida): 3 barras de ø8 em cada lado (D-480)."""
    b = _tri()
    arm = ar.armar_bloco(b, ar.Necessidades())
    tir = _por(arm, "tirante lado")
    assert [(p.bitola, p.quantidade) for p in tir] == [(8.0, 3)] * 3


def test_tirante_escolha_da_bitola():
    """Manual na faixa de 1,2·50 = 60 cm, a_h = máx(2,5; ø; 1,2·1,9 = 2,28): As = 4,2 → ø10: 6 barras, 6·1 + 5·2,5 =
    18,5 ≤ 60; As = 1,2 → ø10: 2 barras < 3 → ø8: ⌈1,2/0,503⌉ = 3 barras."""
    par = ar.Parametros()
    assert pg._tirante(4.2, 60.0, par) == (10.0, 6)
    assert pg._tirante(1.2, 60.0, par) == (8.0, 3)


def test_largura_do_feixe():
    """D-480: 3 ø10 cabem em 0,8·50 = 40 cm (3 + 2·2,5 = 8); 20 ø10 (20 + 19·2,5 = 67,5) não: 1,2·50 = 60."""
    assert pg.largura_feixe(50.0, 3, 10.0) == pytest.approx(40.0)
    assert pg.largura_feixe(50.0, 20, 10.0) == pytest.approx(60.0)


# ------------------------------------------------------------------ treliça
def test_lados_tirantes_da_trelica_triangular():
    """A treliça do triângulo sob carga centrada tem os três lados tracionados e iguais (simetria)."""
    b = _tri(h=0.9)
    res = bt.calcular(b, Carregamento("c", {"P1": Esforcos(N=1500.0)}, com_peso_proprio=False))
    lados = ar.lados_tirantes(res)
    assert len(lados) == 3
    areas = sorted(l.as_cm2 for l in lados.values())
    assert areas[0] > 0
    # as duas inclinadas iguais entre si (simetria em x); a de baixo próxima (pilar 19 × 40 não é quadrado)
    assert areas[-1] == pytest.approx(areas[-2], rel=1e-6) or areas[0] == pytest.approx(areas[1], rel=1e-6)


@pytest.mark.parametrize("n, idx, esperadas", [(6, 1, 9), (5, 2, 5), (5, 1, 0), (6, 0, 4)],
                         ids=["hexágono", "pentágono", "3-2 (estaca interna)", "2×3 em grade"])
def test_escoras_do_poligono(n, idx, esperadas):
    """D-481: estacas todas no contorno convexo, 5 ou mais e fora de grade: as diagonais entre as cabeças como escoras
    (n·(n − 3)/2: 9 no hexágono, 5 no pentágono); com estaca interna (3-2), nenhuma; em grade 2 × 3, só as duas
    diagonais de cada um dos 2 painéis (D-480), nenhuma a mais."""
    b = an.bloco_padrao(an.CATALOGO[n][idx], 0.4, 1.0, 0.2, 0.5, fator=2.5, folga=0.15)
    m = bt.montar(b, Carregamento("c", {"P1": Esforcos(N=1000.0)}, com_peso_proprio=False),
                  bt.rigido_6gl(b, Carregamento("c", {"P1": Esforcos(N=1000.0)}, com_peso_proprio=False)))
    estacas = {k for k, no in enumerate(m.nos) if no.tipo == "estaca"}
    escoras = [x for x in m.barras if x.tipo == "biela" and x.i in estacas and x.j in estacas]
    assert len(escoras) == esperadas


@pytest.mark.parametrize("esf", [Esforcos(N=231.0, T=50.0), Esforcos(N=231.0, Vy=50.0)], ids=["torção", "Vy"])
def test_hexagono_com_cortante_tem_equilibrio(esf):
    """Sem as escoras o anel de tirantes do hexágono é mecanismo para a torção e a cortante (antes: «treliça sem
    equilíbrio»). Fica aberto na D-481 o caso N = 231, Vx = −10,6 com h = 0,75 (resolve com h ≥ 0,80)."""
    b = an.bloco_padrao(an.CATALOGO[6][1], 0.4, 0.75, 0.5, 0.2, fator=2.5, folga=0.15)
    res = bt.calcular(b, Carregamento("c", {"P1": esf}, com_peso_proprio=False))
    assert res.barras


# ------------------------------------------------------------------ desenho e 3D
def _doc(c=0.03):
    from estructo.aplicacoes import bloco_poligonal_desenho as bp
    b, arm = _arm(c=c)
    return b, arm, bp.documento(b, arm)


def test_desenho_do_modelo():
    from estructo.desenho.ferro_desenho import FORMATO_ESCRITORIO, texto_chamada
    _b, arm, doc = _doc()
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    for t in ("PLANTA", "CORTE  A - A", "CORTE  B - B", "(ESCALA 1:25)", "VAR", "N1A", "N1J", "N7A"):
        assert t in textos
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    chamadas = [texto_chamada(f, formato=FORMATO_ESCRITORIO) for f in ferros]
    assert any(ch.startswith("2x10 N1 ø 6.3 C/20 C=VAR") for ch in chamadas)
    for m in (2, 3, 4):
        assert any(ch.startswith(f"6 N{m} ø 10") for ch in chamadas)
    assert any(ch.startswith("4 N5 ø 6.3 C=249") for ch in chamadas)
    assert any(ch.startswith("4 N6 ø 6.3 C/20 C=459") for ch in chamadas)
    # a tabela da malha x lista os comprimentos de cada barra
    mx = _por(arm, "malha x")[0]
    for i, comp in enumerate(mx.comprimentos_cm):
        assert f"N1{'ABCDEFGHIJ'[i]}" in textos and str(comp) in textos


def test_desenho_pelo_modelo_do_edificio():
    """O bloco poligonal do modelo vai para este desenho (`blocos_do_modelo._armar`)."""
    from estructo.aplicacoes import bloco_poligonal_desenho as bp
    from estructo.aplicacoes.blocos_do_modelo import _armar
    _arm_, desenhar = _armar(_tri())
    assert desenhar is bp.documento


def test_tres_d_sem_ocorrencia_grave():
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    b, arm = _arm()
    barras, hosp, cont = barras_bloco(b, list(arm.pecas))
    assert len(barras) == 2 * 10 + 2 * _por(arm, "malha y")[0].quantidade + 3 * _por(arm, "tirante lado")[0].quantidade \
        + 2 * _por(arm, "cinta")[0].quantidade
    assert [o for o in oc.verificar(barras, hosp, cont) if o.severidade == "grave"] == []


@pytest.mark.parametrize("n, idx", [(5, 1), (5, 2), (6, 1)], ids=["3-2", "pentágono", "hexágono"])
def test_tres_d_sem_ocorrencia_grave_nos_outros(n, idx):
    """Cinta em duas barras, malhas e tirantes sem choque grave também no 3-2, no pentágono e no hexágono (contorno
    hexagonal modelado: o do catálogo é retangular, D-481 e)."""
    from estructo.colisao import ocorrencias as oc
    from estructo.colisao.colocacao import barras_bloco
    from dataclasses import replace
    b = an.bloco_padrao(an.CATALOGO[n][idx], 0.4, 0.8, 0.2, 0.5, fator=2.5, folga=0.15, cobrimento=0.05)
    if n == 6:
        pts = sorted(((e.x, e.y) for e in b.estacas), key=lambda p: math.atan2(p[1], p[0]))
        b = replace(b, contorno=tuple(pg.recuar(pts, -0.35)))
    arm = ar.armar_bloco(b, ar.Necessidades())
    assert len(_por(arm, "cinta")) == 2
    barras, hosp, cont = barras_bloco(b, list(arm.pecas))
    assert [o for o in oc.verificar(barras, hosp, cont) if o.severidade == "grave"] == []


@pytest.mark.parametrize("n, idx, curta_embaixo", [(3, 0, True), (5, 1, False)], ids=["triângulo", "3-2"])
def test_croquis_da_cinta_na_posicao_da_planta(n, idx, curta_embaixo):
    """Croqui do Eng. Rodrigo (22/11/2026): no triângulo a barra curta (base) vai embaixo da longa; no 3-2 a curta
    (face de 270, em cima) vai em cima."""
    from estructo.aplicacoes import bloco_poligonal_desenho as bp
    b = an.bloco_padrao(an.CATALOGO[n][idx], 0.4, 0.7, 0.2, 0.5, fator=2.5, folga=0.15)
    arm = ar.armar_bloco(b, ar.Necessidades())
    ordem = bp._Poligonal(b, arm, 25).cintas_na_ordem_da_planta()
    assert (len(ordem[-1].lados) == 3) is curta_embaixo
