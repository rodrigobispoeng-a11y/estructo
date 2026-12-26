"""PRE.5d: os títulos dos consolos na planta de fôrmas não caem sobre os títulos das vigas, dos pilares nem uns sobre os
outros, e ficam no lugar de sempre onde ele está livre.

Oráculos à mão, em 1:50 (1 mm de papel = 0,05 m)."""
from __future__ import annotations

import math
from itertools import combinations

import pytest

from estructo import titulos_consolos as tc
from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.modelo.comandos import Historico

K = 0.05


def _contorno(x, y, ux, uy, l=0.4, b=0.4):
    """O retângulo do consolo com a face em (x, y): a face, os dois cantos da ponta e a volta."""
    nx, ny = -uy, ux
    p = lambda s, t: (x + ux * s + nx * t, y + uy * s + ny * t)       # noqa: E731
    return (p(0, -b / 2), p(l, -b / 2), p(l, b / 2), p(0, b / 2))


def _titulo(x, y, ux, uy):
    return tc.Titulo(_contorno(x, y, ux, uy), (ux, uy), 1.0, 0.3)


def test_sem_vizinhos_fica_no_lugar_de_sempre():
    direita, esquerda, cima, baixo = tc.colocar(
        [_titulo(0.2, 0, 1, 0), _titulo(9.8, 0, -1, 0), _titulo(20, 0.2, 0, 1), _titulo(30, -0.2, 0, -1)], [], K)
    assert direita == pytest.approx((0.6 + 0.05, -0.2 - 0.05))        # sob a viga, começa na ponta
    assert esquerda == pytest.approx((9.4 - 0.05 - 1.0, -0.2 - 0.05))       # termina na ponta
    assert cima == pytest.approx((20.25, 0.6 - 0.05))                        # à direita da ponta
    assert baixo == pytest.approx((30.25, -0.6 - 0.05))


def test_o_de_cima_sobe_ate_sair_do_titulo_da_viga():
    # o título vai de y = 0,25 a 0,55; o da viga, até 0,33: faltam 0,08 + 0,05 de folga = 0,13 m → 3 mm de papel
    (x, y), = tc.colocar([_titulo(0, 0.2, 0, 1)], [(0.2, 0.17, 1.3, 0.33)], K)
    assert (x, y) == pytest.approx((0.25, 0.55 + 0.15))


def test_o_nome_junto_do_consolo_nao_leva_chamada():
    for t in (_titulo(0.2, 0, 1, 0), _titulo(9.8, 0, -1, 0), _titulo(20, 0.2, 0, 1), _titulo(30, -0.2, 0, -1)):
        canto, = tc.colocar([t], [], K)
        assert tc.chamada(t, canto, K) is None


def test_o_da_direita_passa_para_o_outro_lado_da_viga():
    canto, = tc.colocar([_titulo(0.2, 0, 1, 0)], [(0.5, -0.7, 1.98, -0.2)], K)       # mais à frente a chamada cruzaria o título
    assert canto == pytest.approx((0.65, 0.2 + 0.05 + 0.30))


def test_o_nome_afastado_leva_chamada():
    # o título da viga vai até 0,72: o pé do nome precisa de 0,77 e, de milímetro em milímetro, para em 0,80
    t = _titulo(0, 0.2, 0, 1)
    canto, = tc.colocar([t], [(0.24, 0.1, 1.3, 0.72)], K)
    assert canto == pytest.approx((0.25, 1.10))
    (de, ate), (a, b) = tc.chamada(t, canto, K)
    assert (*de, *ate) == pytest.approx((0.25, 0.80, 0.20, 0.60))            # da ponta do traço ao canto do consolo
    assert (*a, *b) == pytest.approx((0.25, 0.80, 1.25, 0.80))               # o traço sob o nome


def test_sem_lugar_para_a_linha_o_nome_ainda_sai_de_cima_do_texto():
    canto, = tc.colocar([_titulo(0, 0.2, 0, 1)], [(0.1, 0.1, 1.3, 0.72)], K)
    assert canto == pytest.approx((0.25, 1.10))


def test_sem_lugar_livre_fica_no_de_sempre():
    (x, y), = tc.colocar([_titulo(0, 0.2, 0, 1)], [(-50, -50, 50, 50)], K)
    assert (x, y) == pytest.approx((0.25, 0.55))


def edificio_de_nove_pilares():
    """Nove pilares e seis vigas, com um consolo em cada encontro (24): o caso em que os textos se cobriam."""
    xs, ys = (0.0, 7.0, 14.0), (0.0, 5.0, 10.0)
    e = Edificio("Pré", tipo_estrutura=pm.PRE_MOLDADA,
                 pavimentos=[Pavimento("Fundação", 0.0, 4.0, "Fundação"), Pavimento("Piso 1", 4.0, 4.0, "Cobertura")])
    p = Projeto(obra=Obra("Pré", autores=["Exemplo"]))
    adicionar_edificio(p, e)
    fund, piso = e.pavimentos
    for n, (y, x) in enumerate(((y, x) for y in reversed(ys) for x in xs), 1):
        q = el.Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id, altura_fundacao=0.6)
        el.converter_pilar_antigo(e, q)
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.b = lance.h = 0.40
        e.pilares.append(q)
    for n, pontos in enumerate([[(0.0, y), (14.0, y)] for y in reversed(ys)] + [[(x, 0.0), (x, 10.0)] for x in xs], 1):
        piso.vigas.append(el.Viga(f"V{n}", b=0.30, h=0.60, pontos=pontos))
    c = ap.Conferencia(e)
    criar = next(x for a in c.pendencias for x in c.correcoes(a) if x.nome == "Criar consolo")
    Historico(p).executar(c.corrigir(criar, em_todos=True))
    return p, e


def _letras(item):
    return item.mapToScene(item.caixa_das_letras())          # o retângulo girado, não a caixa em volta dele


def _folga_mm(v, consolo, nome) -> float:
    """mm de papel entre a caixa do nome (sem giro) e o contorno do consolo, com o contorno em pontos de 1 em 1 mm da peça."""
    r = nome.mapRectToScene(nome.boundingRect())
    contorno = v.contornos_furo_viga[consolo.id]
    folga = math.inf
    for (ax, ay), (bx, by) in zip(contorno, contorno[1:] + contorno[:1]):
        n = math.ceil(math.dist((ax, ay), (bx, by)) * 1000)
        for i in range(n + 1):
            px, py = ax + (bx - ax) * i / n, ay + (by - ay) * i / n
            folga = min(folga, math.hypot(max(0.0, r.left() - px, px - r.right()), max(0.0, r.top() - py, py - r.bottom())))
    return folga * 1000.0 / v.escala_vista


def _planta(qtbot, e, escala, folha):
    pytest.importorskip("PySide6")
    from estructo_ui.planta import VistaPlanta
    v = VistaPlanta(None)
    qtbot.addWidget(v)
    v.estado_plotagem = "formas" if folha else "modelador"
    v.escala_vista = escala
    v.carregar(e, e.pavimentos[1].id)
    return v


def _conferir(v, piso):
    """As letras dos títulos dos consolos não encostam nas dos outros textos da planta."""
    from estructo_ui.desenho2d.texto_romans import TextoCad
    caixas = {}
    for c in piso.consolos:
        (nome,) = (i for i in v.itens_desenho[c.id] if isinstance(i, TextoCad))
        assert nome.text() == c.nome                         # sem as medidas (Eng. Rodrigo, 26/12/2026)
        caixas[c.nome] = _letras(nome)
        chamadas = [i for i in v.itens_desenho[c.id] if i.data(1) == "chamada"]
        assert len(chamadas) == (_folga_mm(v, c, nome) > tc.AFASTADO_MM), c.nome
    dos_consolos = {id(i) for c in piso.consolos for i in v.itens_desenho[c.id]}
    outros = [(i.text(), _letras(i)) for i in v.cena.items()
              if isinstance(i, TextoCad) and i.isVisible() and i.text() and id(i) not in dos_consolos]
    assert any("30/60" in t for t, _r in outros)
    for (a, ra), (b, rb) in combinations(caixas.items(), 2):
        assert not ra.intersects(rb), (a, b)
    for a, ra in caixas.items():
        for b, rb in outros:
            assert not ra.intersects(rb), (a, b)
    return outros


@pytest.mark.parametrize("escala", [50, 75, 100])
@pytest.mark.parametrize("folha", [False, True])
def test_na_planta_nenhum_titulo_cobre_outro(qtbot, escala, folha):
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    assert len(piso.consolos) == 24
    _conferir(_planta(qtbot, e, escala, folha), piso)


@pytest.mark.parametrize("escala", [50, 75, 100])
@pytest.mark.parametrize("folha", [False, True])
@pytest.mark.parametrize("dfs", [0.0, 0.10])
def test_desvia_da_secao_propria_do_trecho_e_do_desnivel(qtbot, escala, folha, dfs):
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    piso.vigas[1].pontos = [(0.0, 5.0), (4.0, 5.0), (10.0, 5.0), (14.0, 5.0)]
    piso.vigas[1].secoes_trecho = [{"trecho": 1, "b": 0.30, "h": 0.80, "dfs": dfs}]
    outros = _conferir(_planta(qtbot, e, escala, folha), piso)
    assert any("30/80" in t for t, _r in outros)


@pytest.mark.parametrize("folha", [False, True])
def test_desvia_da_secao_levada_pelo_grip(qtbot, folha):
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    piso.vigas[0].deslocamento_dimensao = (-0.4, -1.05)          # cai no lugar de sempre do título do C16
    _conferir(_planta(qtbot, e, 50, folha), piso)


def test_desvia_do_titulo_do_furo_de_viga(qtbot):
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    piso.furos_viga.append(el.FuroViga(viga_id=piso.vigas[0].id, posicao=0.9))
    outros = _conferir(_planta(qtbot, e, 50, False), piso)
    assert any(t == "Furo" for t, _r in outros)


def test_a_barra_da_secao_do_pilar_tambem_conta(qtbot):
    # em 1:100 a barra de «40/40» desce abaixo da caixa das letras; a caixa inteira do texto a cobre
    from estructo_ui.desenho2d.texto_romans import TextoCad
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    v = _planta(qtbot, e, 100, True)
    nomes = [_letras(i) for c in piso.consolos for i in v.itens_desenho[c.id] if isinstance(i, TextoCad)]
    for i in v.cena.items():
        if isinstance(i, TextoCad) and i.isVisible() and i.text() == "40/40":
            tinta = i.mapToScene(i.shape()).boundingRect()
            assert not any(n.boundingRect().intersects(tinta) for n in nomes)


def test_nome_e_chamada_no_dxf(qtbot):
    from estructo_ui.planta.exportar_dxf import tracos_da_planta
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    v = _planta(qtbot, e, 50, True)
    com = {c.nome for c in piso.consolos if any(i.data(1) == "chamada" for i in v.itens_desenho[c.id])}
    assert {"C1", "C5"} <= com                               # à direita do pilar, com o título dele no caminho
    tracos = tracos_da_planta(v)
    assert sorted(t.texto for t in tracos if t.objeto == "Consolo" and t.tipo == "texto") == sorted(c.nome for c in piso.consolos)
    # a mesma altura e o mesmo traço da seção do pilar, 2,4 mm em 1:50
    feitio = {(round(t.altura, 6), t.espessura_mm) for t in tracos if t.tipo == "texto" and (t.objeto == "Consolo" or t.texto == "40/40")}
    assert len(feitio) == 1 and feitio.pop()[0] == pytest.approx(0.12)
    assert sum(t.objeto == "Chamada" and t.tipo == "linha" for t in tracos) == 2 * len(com)       # a linha e a seta


def test_pilar_girado_e_viga_inclinada(qtbot):
    _p, e = edificio_de_nove_pilares()
    piso = e.pavimentos[1]
    for q in e.pilares:
        q.angulo = math.radians(30.0)
    piso.vigas[5].pontos = [(14.0, 0.0), (7.0, 10.0)]
    _conferir(_planta(qtbot, e, 50, True), piso)
