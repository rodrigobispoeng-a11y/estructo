"""P.3d4: grips do ferro: vértices do eixo, o gancho anda inteiro com o canto, pontas da faixa. Oráculos à mão."""
import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fdoc
from estructo.desenho import ferro_desenho as fdz


def _r(pts):
    return [tuple(round(c, 9) for c in p) for p in pts]


def _criar(doc, nome, pontos, **op):
    f = fdoc.nova(nome, **op)
    dif = None
    for p in pontos:
        dif = f.clicar(doc, [], p) or dif
    cd.aplicar(doc, dif)
    return doc.objetos[-1].id


def _estribo_real(doc, p0, p1, bitola, aco):
    """O estribo real (eixo com os ganchos de 135°) entre dois cantos: desde 24/11/2026 a ferramenta Estribo grava o
    croqui padrão do escritório; os grips do estribo real continuam valendo para o que já está no desenho."""
    from estructo.desenho import tipos_ferro as tf
    (x0, y0), (x1, y1) = p0, p1
    xa, ya = min(x0, x1), min(y0, y1)
    e = tf.estribo_retangular(abs(x1 - x0), abs(y1 - y0), bitola, aco)
    f = fdz.Ferro(pontos=[(x + xa, y + ya) for x, y in e.pontos], bitola=e.bitola, aco=e.aco, uso="estribo",
                  pino=e.pino, tipo="estribo", ganchos_no_eixo=True, pontas_gancho=[1, 1])
    o = dd.ObjetoDesenho(1, ferro=f)
    doc.objetos.append(o)
    return o.id


def _ferro(doc, ident):
    return next(o for o in doc.objetos if o.id == ident).ferro


def test_canto_do_gancho_leva_o_gancho():
    # reto ø10 de (0,0) a (1,0) com gancho de 90° no fim: (0,0),(1,0),(1;0,11); pontas_gancho [0, 1].
    # O canto (1,0) para (1,5;0): o gancho vai junto → (1,5;0,11); a ponta reta continua 0,08 = 8ø
    doc = dd.DocumentoDesenho()
    i = _criar(doc, "Ferro reto", [(0, 0), (1, 0)], bitola=10.0, gancho_fim=90)
    assert _ferro(doc, i).pontas_gancho == [0, 1]
    cd.aplicar(doc, cd.mover_vertice(doc, i, 1, (1.5, 0.0)))
    assert _r(_ferro(doc, i).pontos) == [(0.0, 0.0), (1.5, 0.0), (1.5, 0.11)]
    # a ponta do gancho para (2;1): desloca (0,5;0,89) o gancho inteiro → canto em (2;0,89); o trecho que chega ao
    # canto girou, e o gancho gira com ele (dobra de 90° e ponta de 8ø continuam, revisão da P.3d4)
    cd.aplicar(doc, cd.mover_vertice(doc, i, 2, (2.0, 1.0)))
    f = _ferro(doc, i)
    assert _r(f.pontos)[:2] == [(0.0, 0.0), (2.0, 0.89)]
    th, ponta = _dobra_e_ponta(f, 1, 0, 2)
    assert th == pytest.approx(90.0) and ponta == pytest.approx(0.08)
    # o vértice sem gancho anda sozinho
    cd.aplicar(doc, cd.mover_vertice(doc, i, 0, (0.0, -1.0)))
    assert _r(_ferro(doc, i).pontos)[0] == (0.0, -1.0)


def test_gancho_semicircular_e_estribo():
    # gancho de 180° no início: pontas_gancho [2, 0]; o canto (índice 2) leva os índices 0, 1 e 2
    doc = dd.DocumentoDesenho()
    i = _criar(doc, "Ferro reto", [(0, 0), (1, 0)], bitola=10.0, gancho_inicio=180)
    f = _ferro(doc, i)
    assert f.pontas_gancho == [2, 0] and fdz.grupo_do_vertice(f, 2) == [0, 1, 2]
    antes = list(f.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, i, 2, (-0.5, 0.0)))
    depois = _ferro(doc, i).pontos
    assert _r(depois[:3]) == _r([(x - 0.5, y) for x, y in antes[:3]]) and depois[3] == antes[3]
    # estribo: os dois ganchos nascem no mesmo canto; mover um dos cantos leva os dois ganchos e as duas cópias dele
    e = _estribo_real(doc, (0, 0), (0.2, 0.5), 5.0, "60A")
    f = _ferro(doc, e)
    n = len(f.pontos)
    assert f.pontas_gancho == [1, 1] and fdz.grupo_do_vertice(f, 1) == [0, 1, n - 2, n - 1]
    antes = list(f.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, e, n - 2, (antes[1][0], antes[1][1] + 0.1)))
    f = _ferro(doc, e)
    depois = f.pontos
    for k in (1, n - 2):                       # as duas cópias do canto sobem 0,1
        assert depois[k] == pytest.approx((antes[k][0], antes[k][1] + 0.1))
    assert depois[2] == antes[2]
    # os lados que chegam ao canto giraram; os ganchos giram com eles e ficam de 135° com a ponta de 5 cm
    for canto, viz, ponta in ((n - 2, n - 3, n - 1),):
        th, pr = _dobra_e_ponta(f, canto, viz, ponta)
        assert th == pytest.approx(135.0) and pr == pytest.approx(0.05)
    inv = fdz.Ferro(pontos=list(reversed(depois[:3])), bitola=5.0, aco="60A", uso="estribo")
    th, pr = _dobra_e_ponta(inv, 1, 0, 2)
    assert th == pytest.approx(135.0) and pr == pytest.approx(0.05)


def test_pontas_da_faixa():
    doc = dd.DocumentoDesenho()
    e = _estribo_real(doc, (0, 0), (0.2, 0.5), 5.0, "60A")
    cd.aplicar(doc, cd.editar_ferro(doc, e, faixa=[(1.0, 0.0), (1.0, 1.44), 0.18]))
    f = _ferro(doc, e)
    n = len(f.pontos)
    assert len(fdz.pontos_do_grip(f)) == n + 2
    cd.aplicar(doc, cd.mover_vertice(doc, e, n + 1, (1.0, 1.80)))
    f = _ferro(doc, e)
    assert f.faixa[1] == (1.0, 1.8) and fdz.quantidade_total(f) == 11      # 1,80/0,18 = 10 → 11
    with pytest.raises(cd.ComandoRecusado):
        cd.mover_vertice(doc, e, n + 2, (0, 0))


def test_eixo_com_gancho_nao_muda_por_editar_ferro_e_validacao():
    doc = dd.DocumentoDesenho()
    i = _criar(doc, "Ferro reto", [(0, 0), (1, 0)], bitola=10.0, gancho_fim=90)
    for campos in ({"pontos": [(0, 0), (2, 0)]}, {"pontas_gancho": [0, 0]}):
        with pytest.raises(cd.ComandoRecusado):
            cd.editar_ferro(doc, i, **campos)
    assert fdz.validar_ferro(fdz.Ferro(pontos=[(0, 0), (1, 0)], pontas_gancho=[1, 1]))      # maior que o eixo
    assert fdz.validar_ferro(fdz.Ferro(pontos=[(0, 0), (1, 0), (1, 1)], pontas_gancho=[3, 0]))
    assert fdz.validar_ferro(fdz.Ferro(pontos=[(0, 0), (1, 0), (1, 1)], pontas_gancho=[True, 0]))


def _dobra_e_ponta(f, canto, vizinho, ponta):
    """Deflexão no canto (graus) e ponta reta depois do arco: |trecho do gancho| − r·tan(θ/2)."""
    import math
    from estructo.desenho import barra as br
    a, p, c = f.pontos[vizinho], f.pontos[canto], f.pontos[ponta]
    u = (p[0] - a[0], p[1] - a[1])
    v = (c[0] - p[0], c[1] - p[1])
    th = abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]))
    r = br.raio_eixo(fdz.barra_de(f))
    return math.degrees(th), math.dist(p, c) - r * math.tan(th / 2)


@pytest.mark.parametrize("indice, ponto", [(0, (0.0, 0.5)), (1, (1.0, -0.5)), (0, (0.0, 0.2))])
def test_gancho_gira_com_o_trecho_e_a_ponta_fica(indice, ponto):
    # reto ø10 com gancho de 90° no fim: depois de qualquer grip, a dobra no canto continua 90° e a ponta reta
    # continua 8ø = 0,08 m (sonda da revisão: sem girar o gancho, a ponta caía para 0,0615 m)
    doc = dd.DocumentoDesenho()
    i = _criar(doc, "Ferro reto", [(0, 0), (1, 0)], bitola=10.0, gancho_fim=90)
    cd.aplicar(doc, cd.mover_vertice(doc, i, indice, ponto))
    th, ponta = _dobra_e_ponta(_ferro(doc, i), 1, 0, 2)
    assert th == pytest.approx(90.0) and ponta == pytest.approx(0.08)


def test_estribo_canto_vizinho_ao_fecho_mantem_os_ganchos():
    # estribo ø5 CA-60 com ganchos de 135°: puxar o canto de cima à direita (índice 2) gira o lado de cima; o gancho
    # do início gira junto e as duas dobras do fecho continuam de 135° com a ponta de 5 cm
    doc = dd.DocumentoDesenho()
    e = _estribo_real(doc, (0, 0), (0.2, 0.5), 5.0, "60A")
    f = _ferro(doc, e)
    n = len(f.pontos)
    x, y = f.pontos[2]
    cd.aplicar(doc, cd.mover_vertice(doc, e, 2, (x + 0.05, y + 0.1)))
    f = _ferro(doc, e)
    th, ponta = _dobra_e_ponta(fdz.Ferro(pontos=list(reversed(f.pontos[:3])), bitola=5.0, aco="60A", uso="estribo"),
                               1, 0, 2)
    assert th == pytest.approx(135.0) and ponta == pytest.approx(0.05)
    th, ponta = _dobra_e_ponta(f, n - 2, n - 3, n - 1)
    assert th == pytest.approx(135.0) and ponta == pytest.approx(0.05)
