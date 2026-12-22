"""MS.2 (11/12/2026, «Zerar os travamentos do modelador»): a planta redesenhada só no que mudou.

Oráculo: a mesma planta desenhada inteira numa vista nova (o caminho de sempre, `cena.clear()` e tudo de novo), na
mesma escala de tela. A vista que recebeu os comandos tem de ficar igual item a item, na mesma ordem de empilhamento
(tipo, Z, dados, caixa, caneta, pincel e texto de cada item, filhos incluídos).

Também: as contas guardadas pelo valor (painéis dos eixos, cubetas de cada laje) e a triagem das pontas de viga nos
pilares pela caixa dão o mesmo que a conta por extenso.
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _retrato(vista) -> list[str]:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor
    saida = []
    for i in vista.cena.items(Qt.SortOrder.AscendingOrder):
        b = i.sceneBoundingRect()
        pen = i.pen() if hasattr(i, "pen") else None
        pincel = i.brush() if hasattr(i, "brush") else None
        caneta = (f"{pen.color().name(QColor.NameFormat.HexArgb)},{pen.widthF():.4f},{int(pen.style().value)},"
                  f"{[round(x, 6) for x in pen.dashPattern()]}" if pen is not None else "")
        fundo = f"{pincel.color().name(QColor.NameFormat.HexArgb)},{int(pincel.style().value)}" if pincel else ""
        texto = i.text() if hasattr(i, "text") else ""
        saida.append(f"{type(i).__name__}|{i.zValue():.4f}|{i.data(0)}|{i.data(1)}|{i.data(2)}|{i.data(4)}|"
                     f"{i.isVisible()}|{b.x():.6f},{b.y():.6f},{b.width():.6f},{b.height():.6f}|{caneta}|{fundo}|{texto}")
    return saida


def _desenhada_inteira(vista):
    """A mesma planta numa vista nova, desenhada inteira, com o mesmo zoom e a mesma seleção."""
    from estructo_ui.planta import VistaPlanta
    nova = VistaPlanta(None)
    nova.resize(vista.width(), vista.height())
    nova._aplicar_escala(vista._escala)
    nova.selecao = frozenset(vista.selecao)
    nova.carregar(vista.edificio, vista.pavimento_ativo, enquadrar=False)
    return nova


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(str(EXEMPLO))
    return projeto


def _pavimento_cheio(ed):
    return max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes) + len(getattr(p, "desenhos", ())))


def test_comandos_deixam_a_planta_igual_a_desenhada_inteira(qtbot, obra):
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    assert vista._partes is not None                 # a planta guardou as partes
    pilares = [p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras)]
    viga = pav.vigas[len(pav.vigas) // 2]
    pilar = pilares[len(pilares) // 2]
    def executar(*difs):
        """O primeiro comando que a validação aceita (o deslocamento pode alinhar duas vigas, C-02)."""
        for dif in difs:
            try:
                return vista.aplicar(h.executar(dif))
            except cm.ComandoRecusado:
                continue
        raise AssertionError("nenhum comando aceito")
    passos = [
        lambda: vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0))),
        lambda: executar(*(cm.mover(ed, [viga.id], dx, dy) for dx, dy in ((0.0, 0.03), (0.03, 0.0), (0.0, -0.03)))),
        lambda: vista.aplicar(h.desfazer()),
        lambda: vista.aplicar(h.refazer()),
        lambda: vista.aplicar(h.executar(cm.mover_vertice(ed, viga.id, 0, (viga.pontos[0][0] + 0.03,
                                                                             viga.pontos[0][1]), pav.id))),
        lambda: vista.selecionar(frozenset([pilar.id])),
        lambda: vista.aplicar(h.executar(cm.apagar(ed, [viga.id]))),
        lambda: vista.aplicar(h.desfazer()),
        lambda: (vista._aplicar_escala(vista._escala * 1.7), vista.redesenhar()),     # zoom e redesenho
        lambda: vista.aplicar(h.desfazer()),
    ]
    refeitas = 0
    for k, passo in enumerate(passos):
        passo()
        if vista._partes is not None:
            refeitas += 1
        inteira = _desenhada_inteira(vista)
        qtbot.addWidget(inteira)
        assert _retrato(vista) == _retrato(inteira), f"passo {k}"
    assert refeitas == len(passos)                   # todos pelo caminho por partes


def test_titulo_arrastado_e_refeito(qtbot, obra):
    """O título levado pelo grip e largado sem comando (menos de 1 px, ou comando recusado) volta ao lugar no próximo
    redesenho, como na planta inteira."""
    from PySide6.QtCore import QPointF
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    vista.carregar(ed, pav.id)
    ident = next(iter(vista.rotulos))
    titulo = vista.rotulos[ident]
    origem = (titulo.pos().x(), titulo.pos().y())
    vista._arrasto_rotulo = (ident, (0.0, 0.0), origem)
    centro = vista.canvas.viewport().rect().center()
    vista.arrastar_rotulo(QPointF(centro.x() + 40, centro.y()))
    assert vista.rotulos[ident].pos().x() != pytest.approx(origem[0])
    vista._arrasto_rotulo = None
    vista.redesenhar()
    assert (vista.rotulos[ident].pos().x(), vista.rotulos[ident].pos().y()) == pytest.approx(origem)


def test_plotagem_e_isolamento_desenham_inteiro(qtbot, obra):
    from estructo_ui.planta import VistaPlanta
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.carregar(ed, pav.id)
    assert vista._partes is not None
    vista.definir_plotagem(True)
    assert vista._partes is None
    vista.definir_plotagem(False)
    assert vista._partes is not None


# --- contas guardadas pelo valor -----------------------------------------------------------------------------------

def test_paineis_guardados_iguais_a_conta():
    eixos = [((0.0, 0.0), (6.0, 0.0)), ((6.0, 0.0), (6.0, 5.0)), ((6.0, 5.0), (0.0, 5.0)), ((0.0, 5.0), (0.0, 0.0)),
             ((3.0, 0.0), (3.0, 5.0)), ((0.0, 2.0), (8.0, 2.0))]
    pl._MEMO_PAINEIS.clear()
    a = pl.paineis(eixos)
    assert a == pl._paineis_dos_eixos(eixos) and len(a) == 4
    a.clear()                                          # a lista devolvida é nova: mexer nela não muda a guardada
    assert pl.paineis([list(e) for e in eixos]) == pl._paineis_dos_eixos(eixos)
    outros = eixos[:-1]
    assert pl.paineis(outros) == pl._paineis_dos_eixos(outros) and len(pl.paineis(outros)) == 2


def _pontas_por_extenso(figs, pilares, raio=0.6, tol=2e-3):
    """A regra de T.10f sem a triagem pela caixa (todas as seções para cada ponta e cada vértice)."""
    saida = {}
    secoes = [tuple(tuple(q) for q in c) for c in pilares if len(c) >= 3]
    for f in figs:
        eixo = f.eixo or ()
        if len(eixo) < 2 or not secoes:
            continue
        for ponta, viz in ((eixo[0], eixo[1]), (eixo[-1], eixo[-2])):
            if not any(pg.ponto_no_poligono(ponta, c) != pg.FORA
                       or min(pg.distancia_ponto_segmento(ponta, c[j], c[(j + 1) % len(c)]) for j in range(len(c)))
                       <= pl.DISTANCIA_PONTA_PILAR for c in secoes):
                continue
            u = pl._unitario(viz, ponta)
            for anel in f.contornos:
                for k in range(len(anel)):
                    a, b = tuple(anel[k]), tuple(anel[(k + 1) % len(anel)])
                    comp = math.dist(a, b)
                    if comp <= 1e-9 or abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) / comp > 0.05:
                        continue
                    if not all(math.dist(q, ponta) <= raio for q in (a, b)):
                        continue
                    alem = all((q[0] - ponta[0]) * u[0] + (q[1] - ponta[1]) * u[1] >= -tol for q in (a, b))
                    if alem or any(pl._na_borda(q, c, tol) for q in (a, b) for c in secoes):
                        saida.setdefault(f.elemento_id, set()).add((a, b))
    return saida


def test_pontas_nos_pilares_iguais_a_conta_por_extenso(obra):
    for ed in obra.edificios:
        for pav in ed.pavimentos:
            figuras = pl.figuras_da_planta(ed, pav.id, "Nenhum")
            vigas = [f for f in figuras if f.tipo == "Viga" and f.camada == "ativo"]
            pilares = [c for f in figuras if f.tipo == "Pilar" and f.contornos for c in (f.contornos[0],)]
            assert pl._pontas_nos_pilares(vigas, pilares) == _pontas_por_extenso(vigas, pilares)
    # ponta a 9,99 cm e a 10,01 cm da face de um pilar (o limite da DISTANCIA_PONTA_PILAR) e sobre o canto
    pilar = ((0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4))
    for x in (0.2999, 0.3001, 0.2, 0.3):
        viga = pl.Figura("V", "Viga", "V", (((x, 0.1), (3.0, 0.1), (3.0, 0.3), (x, 0.3)),), eixo=((x, 0.2), (3.0, 0.2)))
        assert pl._pontas_nos_pilares([viga], [pilar]) == _pontas_por_extenso([viga], [pilar])


def test_cubetas_guardadas_seguem_a_laje(obra):
    from copy import deepcopy
    ed = deepcopy(obra.edificios[0])
    pav = next((p for p in ed.pavimentos if any(lj.nervura is not None and lj.nervura.vazios for lj in p.lajes)), None)
    if pav is None:
        pytest.skip("modelo sem laje nervurada")
    laje = next(lj for lj in pav.lajes if lj.nervura is not None and lj.nervura.vazios)
    antes = pl.figuras_das_cubetas(ed, pav.id)
    assert antes == [f for lj in pav.lajes if lj.nervura is not None for f in pl._figuras_das_cubetas_da_laje(lj)]
    laje.nervura.vazios.pop()                         # mudança no lugar (sem comando): a chave pelo valor percebe
    depois = pl.figuras_das_cubetas(ed, pav.id)
    assert len(depois) == len(antes) - 1
    assert depois == [f for lj in pav.lajes if lj.nervura is not None for f in pl._figuras_das_cubetas_da_laje(lj)]


def test_apoios_e_marcas_iguais_sem_triagem(obra, monkeypatch):
    """Apoios e marcas das vigas com a triagem dos eixos pela caixa = a conta com todas as vigas (o caminho de antes),
    em todos os pavimentos do edifício-modelo; e o caso no limite da tolerância de 1 mm."""
    def figuras_de_todos():
        return [pl.figuras_da_planta(ed, pav.id, "Nenhum") for ed in obra.edificios for pav in ed.pavimentos]
    com_triagem = figuras_de_todos()
    monkeypatch.setattr(pl, "_eixos_perto", lambda viga, vigas: list(vigas))
    assert figuras_de_todos() == com_triagem
    for folga in (0.0009, 0.0011, 0.002):
        a = pl.Figura("A", "Viga", "A", (), eixo=((0.0, 0.0), (5.0, 0.0)))
        b = pl.Figura("B", "Viga", "B", (), eixo=((2.0, folga), (2.0, 4.0)))
        monkeypatch.undo()
        triado = (pl.apoios_da_viga(b, [a, b], []), pl.marcas_de_apoio(a, [a, b], []), pl.marcas_de_apoio(b, [a, b], []))
        monkeypatch.setattr(pl, "_eixos_perto", lambda viga, vigas: list(vigas))
        assert triado == (pl.apoios_da_viga(b, [a, b], []), pl.marcas_de_apoio(a, [a, b], []),
                          pl.marcas_de_apoio(b, [a, b], []))
