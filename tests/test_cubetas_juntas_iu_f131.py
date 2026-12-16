"""IU.F131 (16/12/2026): as cubetas de cada laje pintadas por um item só dão os mesmos pixels que cada cubeta pintada
sozinha (oráculo: a mesma planta com `cubetas_juntas.JUNTAR` desligado, o desenho de antes), no enquadramento, de
perto, de longe (cubetas que dividem pixel), com cubetas escolhidas e depois dos comandos. O clique continua nas
cubetas; na plotagem nada se junta; a cópia do Mover leva a face tracejada.

A menor folga entre caixas tem oráculo calculado à mão."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np
import pytest

from estructo_ui.planta import cubetas_juntas as cj

# oráculo também em vista nova com o desenho de antes: tools/bench/cubetas_juntas.py (main × ramo, obras reais)

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(autouse=True)
def _pixels_identicos(monkeypatch):
    """Os testes de pixels iguais rodam no modo exato (folga de 2,2 px); o padrão desde o IU.F131b é juntar em qualquer
    zoom (0), conferido em `test_padrao_junta_de_longe_com_ate_2_tons`."""
    monkeypatch.setattr(cj, "PIXELS_SEM_TOQUE", 2.2)


def test_menor_folga_a_mao():
    # A (0..1 × 0..1), B (1,3..2 × 0..1): 0,3 em x; C (0..1 × 1,5..2,5): 0,5 em y; D (2,4..3 × 1,4..2): de B, 0,4 em
    # x e 0,4 em y → √0,32 = 0,5657; de C, 1,4 em x → a menor é a de A e B, 0,3
    caixas = np.array([[0, 0, 1, 1], [1.3, 0, 2, 1], [0, 1.5, 1, 2.5], [2.4, 1.4, 3, 2]], dtype=float)
    assert cj.menor_folga(caixas) == pytest.approx(0.3)
    assert cj.menor_folga(caixas[[1, 3]], teto=9) == pytest.approx(math.sqrt(0.4 ** 2 + 0.4 ** 2))
    assert cj.menor_folga(caixas[[1, 3]]) == cj.TETO_FOLGA == 0.5           # acima do teto, o teto
    assert cj.menor_folga(caixas[[0, 2]], teto=9) == pytest.approx(0.5)
    assert cj.menor_folga(caixas[[0, 3]], teto=9) == pytest.approx(math.hypot(1.4, 0.4))   # 1,4 em x e 0,4 em y
    assert cj.menor_folga(caixas[:1]) == cj.TETO_FOLGA
    # por extenso (todos os pares) em caixas sorteadas, com e sem teto
    rnd = np.random.default_rng(5)
    for _ in range(50):
        n = int(rnd.integers(2, 60))
        xy = rnd.uniform(0, 8, (n, 2))
        wh = rnd.uniform(0.05, 1.5, (n, 2))
        cx = np.hstack([xy, xy + wh])
        extenso = min(math.hypot(max(0.0, max(a[0], b[0]) - min(a[2], b[2])), max(0.0, max(a[1], b[1]) - min(a[3], b[3])))
                      for k, a in enumerate(cx) for b in cx[k + 1:])
        assert cj.menor_folga(cx, teto=99) == pytest.approx(extenso)
        assert cj.menor_folga(cx, teto=0.2) == pytest.approx(min(extenso, 0.2))
    # caixas que se tocam ou se cruzam: folga 0; uma grade de 400
    assert cj.menor_folga(np.array([[0, 0, 1, 1], [1, 0, 2, 1]], dtype=float)) == 0.0
    grade = np.array([[i * 1.1, j * 1.25, i * 1.1 + 1, j * 1.25 + 1] for i in range(20) for j in range(20)])
    assert cj.menor_folga(grade) == pytest.approx(0.1)


def test_blocos_cobrem_cada_cubeta_uma_vez():
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainterPath
    partes, caixas = [], []
    for i in range(37):                      # grade de 37 × 29 cubetas de 0,4 m com nervuras de 0,1 m
        for j in range(29):
            r = QRectF(i * 0.5, j * 0.5, 0.4, 0.4)
            c = QPainterPath()
            c.addRect(r)
            partes.append((c, None))
            caixas.append(r)
    blocos = cj._blocos(partes, caixas)
    n = len(partes)
    assert n / cj.CUBETAS_POR_BLOCO / 2 <= len(blocos) <= 2 * n / cj.CUBETAS_POR_BLOCO
    assert sum(b[1].elementCount() for b in blocos) == sum(c.elementCount() for c, _f in partes)
    for caixa, contorno, _faces, indices in blocos:
        assert caixa.contains(contorno.boundingRect())
        assert all(caixa.contains(caixas[k]) for k in indices)
    assert sorted(k for b in blocos for k in b[3]) == list(range(n))
    assert len(cj._blocos(partes[:5], caixas[:5])) == 1
    assert len(cj._blocos(partes[:29], caixas[:29])) == 1        # uma coluna de 29: um bloco
    assert len(cj._blocos(partes[::29], caixas[::29])) == 2      # uma linha de 37: dois


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


@pytest.fixture()
def obra_sem_cortes():
    """O edifício-modelo sem os cortes desenhados: com eles, a planta não usa as duas etapas (IU.F105)."""
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(str(EXEMPLO))
    ed = projeto.edificios[0]
    ed.cortes = []
    for pav in ed.pavimentos:
        pav.cortes = []
    return projeto


def _pavimento_nervurado(ed):
    from estructo import planta as pl
    pav = max(ed.pavimentos, key=lambda p: len(pl.figuras_das_cubetas(ed, p.id)))
    if len(pl.figuras_das_cubetas(ed, pav.id)) < 2:
        pytest.skip("modelo sem laje nervurada")
    return pav


def _vista(qtbot, ed, pav_id, escala=None, selecao=()):
    from estructo_ui.planta import VistaPlanta
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(900, 600)
    vista.show()
    if escala is not None:
        vista._aplicar_escala(escala)
    vista.selecao = frozenset(selecao)
    vista.carregar(ed, pav_id, enquadrar=escala is None)
    return vista


def _pixels(vista) -> str:
    """A tela inteira e dois pedaços (só os blocos de cubetas expostos se pintam)."""
    from PySide6.QtCore import QRect, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    cv = vista.canvas
    vp = cv.viewport()
    r = vp.rect()
    resumo = hashlib.sha1()
    # a tela, dois pedaços e a tela reduzida a 1/5 (a miniatura: zoom menor que o da vista, sem passar pela vista)
    for alvo, tamanho in ((r, r.size()), (QRect(r.width() // 3, r.height() // 3, 90, 60), None),
                          (QRect(r.width() // 2, r.height() // 4, 31, 17), None), (r, r.size() / 5)):
        img = QImage(tamanho or alvo.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.white)
        p = QPainter(img)
        p.setRenderHints(cv.renderHints())
        cv.render(p, QRectF(img.rect()), alvo, Qt.AspectRatioMode.IgnoreAspectRatio)
        p.end()
        resumo.update(bytes(img.constBits()))
    return resumo.hexdigest()


def _sozinhas(_qtbot, vista, _monkeypatch):
    """Oráculo: os pixels da mesma vista com cada cubeta pintada sozinha (os grupos soltos, como antes do IU.F131);
    depois os grupos voltam."""
    est = vista.cena.cubetas
    longe = set(est.longe)
    cj.em_dia(vista.cena, juntar=False)
    assert not est.grupos and not [i for i in vista.cena.items() if i.data(1) == cj.PAPEL_JUNTAS]
    pixels = _pixels(vista)
    est.sujas.update(est.membros)
    vista._cubetas_em_dia()
    assert est.longe == longe
    return pixels


def _conferir_estado(vista):
    """Nada marcado por refazer; cada grupo é o das cubetas da laje agora, e as juntas não se pintam."""
    est = vista.cena.cubetas
    assert est is not None and not est.sujas
    for laje, grupo in est.grupos.items():
        assert {id(i) for i in grupo.membros} == {id(i) for i in est.membros[laje].values()}
        assert grupo.item.scene() is vista.cena
        for item in grupo.membros:
            assert item.flags() & cj.SEM_CONTEUDO
            assert all(not f.isVisible() for f in item.childItems())
            assert item.pen() == grupo.caneta == grupo.item._caneta          # o item da laje com as canetas de agora
            assert all(f.pen() == grupo.caneta_face == grupo.item._caneta_face for f in item.childItems())
    juntas = [i for i in vista.cena.items() if i.data(1) == cj.PAPEL_JUNTAS]
    assert len(juntas) == len(est.grupos)


def test_pixels_iguais_as_cubetas_sozinhas(qtbot, obra, monkeypatch):
    from PySide6.QtCore import QPointF
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    _conferir_estado(vista)
    assert vista.cena.cubetas.grupos                         # a laje nervurada ficou junta
    centro = QPointF(vista.canvas.viewport().rect().center())
    est = vista.cena.cubetas
    lajes = set(est.grupos)
    for fator in (1.0, 3.0, 0.02, 60.0):                     # 0,02: a planta em poucos pixels (cubetas dividem pixel)
        vista.zoom_em(centro, fator)
        _conferir_estado(vista)
        if fator == 0.02:                                    # soltas pelo zoom: cada cubeta se pinta sozinha
            assert not est.grupos and est.longe == lajes
        else:
            assert set(est.grupos) == lajes and not est.longe
        assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch), f"zoom {fator}"
    # outro zoom e uma escolha fora das cubetas: o estilo inteiro passa de novo (tracejado do zoom novo); o item da
    # laje fica, com as canetas de agora
    vista.zoom_em(centro, 1 / 60.0)
    antes = {k: g.item for k, g in vista.cena.cubetas.grupos.items()}
    outro = next(i for i in vista.itens if "#" not in i and i not in vista.cena.cubetas.membros)
    vista.selecionar([outro])
    _conferir_estado(vista)
    assert {k: g.item for k, g in vista.cena.cubetas.grupos.items()} == antes
    assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch)


def test_cubeta_escolhida_solta_a_laje_e_o_clique_continua_nela(qtbot, obra, monkeypatch):
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    est = vista.cena.cubetas
    laje, grupo = next(iter(est.grupos.items()))
    cubeta = grupo.membros[len(grupo.membros) // 2]
    ident = cubeta.data(0)
    # o clique no meio da cubeta acha a cubeta (o item junto fica fora do clique)
    centro = cubeta.path().boundingRect().center()
    achados = [i.data(0) for i in vista.cena.items(centro) if i.data(1) == "ativo"]
    assert ident in achados
    assert not [i for i in vista.cena.items(centro) if i.data(1) == cj.PAPEL_JUNTAS]
    vista.selecionar([ident])
    _conferir_estado(vista)
    assert laje not in est.grupos                            # a caneta da escolhida é outra: cada uma sozinha
    assert not cubeta.flags() & cj.SEM_CONTEUDO
    assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch)
    vista.selecionar([])
    _conferir_estado(vista)
    assert laje in est.grupos
    assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch)


def test_comandos_e_desfazer_mantem_os_pixels(qtbot, obra_sem_cortes, monkeypatch):
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    monkeypatch.setattr(VistaPlanta, "redesenho_em_duas_etapas", True)     # o conftest desliga (IU.F105)
    obra = obra_sem_cortes
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    h = cm.Historico(obra)
    vista = _vista(qtbot, ed, pav.id)
    laje = next(lj for lj in pav.lajes if lj.nervura is not None and lj.nervura.vazios)
    vigas = [v for v in pav.vigas if v.id in {a for a in getattr(laje, "apoios", ()) or ()}] or pav.vigas
    viga = vigas[0]
    passos = [
        lambda: vista.aplicar(h.executar(cm.mover(ed, [viga.id], 0.0, 0.03))),
        lambda: vista.aplicar(h.desfazer()),
        lambda: vista.aplicar(h.executar(cm.apagar(ed, [laje.id]))),
        lambda: vista.aplicar(h.desfazer()),
        lambda: vista.aplicar(h.refazer()),
        lambda: vista.aplicar(h.desfazer()),
    ]
    feitos = 0
    etapas = 0
    for k, passo in enumerate(passos):
        try:
            passo()
        except cm.ComandoRecusado:
            continue
        feitos += 1
        etapas += bool(vista._etapa2_pendente)
        _conferir_estado(vista)                             # 1ª etapa (itens velhos escondidos, novos sozinhos)
        assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch), f"passo {k}, 1ª etapa"
        vista._completar_etapa2()                           # a 2ª etapa agora (sem esperar o quadro)
        if vista._planta_desatualizada:
            vista.redesenhar()
        _conferir_estado(vista)
        assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch), f"passo {k}"
    assert feitos >= 4 and vista.cena.cubetas.grupos
    assert etapas >= 2                                       # a 1ª etapa de fato (cubetas escondidas no quadro do clique)


def test_plotagem_sem_juntar(qtbot, obra):
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    assert vista.cena.cubetas.grupos
    vista.definir_estado_plotagem("formas")
    assert not [i for i in vista.cena.items() if i.data(1) == cj.PAPEL_JUNTAS]
    assert not [i for i in vista.cena.items() if i.flags() & cj.SEM_CONTEUDO and i.data(2) == "Cubeta"]
    vista.definir_estado_plotagem("modelador")
    _conferir_estado(vista)
    assert vista.cena.cubetas.grupos


def test_copia_do_mover_leva_a_face(qtbot, obra):
    from estructo_ui.planta.adiado import CopiaDosItens
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    grupo = next(iter(vista.cena.cubetas.grupos.values()))
    cubeta = next((i for i in grupo.membros if i.childItems()), None)
    if cubeta is None:
        pytest.skip("cubetas sem face tracejada")
    copia = CopiaDosItens([cubeta])
    assert len(copia) == 1 + len(cubeta.childItems())        # a face escondida pela junta vai na cópia


def test_cubeta_deslocada_fora_do_redesenho_solta_a_laje(qtbot, obra, monkeypatch):
    """O Mover com a tela parada desloca os itens (`moveBy`) e chama `_cubetas_mexidas`: a laje se solta."""
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    est = vista.cena.cubetas
    laje, grupo = next(iter(est.grupos.items()))
    cubeta = grupo.membros[0]
    cubeta.moveBy(0.3, 0.2)
    vista._cubetas_mexidas([cubeta])
    _conferir_estado(vista)
    assert laje not in est.grupos
    assert _pixels(vista) == _sozinhas(qtbot, vista, monkeypatch)


def test_item_da_laje_no_lugar_das_cubetas_na_pilha(qtbot, obra):
    """O item da laje entra na pilha logo antes da primeira cubeta dela (debaixo dos vazios e das cargas de mesmo Z)
    e fica fora da caixa do desenho (que as cubetas já dão)."""
    from PySide6.QtCore import Qt
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    est = vista.cena.cubetas
    pilha = [i for i in vista.cena.items(Qt.SortOrder.AscendingOrder) if i.parentItem() is None]
    for grupo in est.grupos.values():
        k = pilha.index(grupo.item)
        assert pilha[k + 1] is grupo.membros[0]
        assert all(pilha.index(m) > k for m in grupo.membros)
    caixa = vista.caixa_do_desenho()
    cj.em_dia(vista.cena, juntar=False)
    assert vista.caixa_do_desenho() == caixa


def test_caneta_larga_nao_junta(qtbot, obra):
    """A folga sem toque vale para a linha de 1 px: espessura maior no esquema deixa cada cubeta sozinha."""
    from PySide6.QtGui import QPen
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    est = vista.cena.cubetas
    laje, grupo = next(iter(est.grupos.items()))
    for item in grupo.membros:
        caneta = QPen(item.pen())
        caneta.setWidthF(3.0)
        item.setPen(caneta)
    est.sujas.add(laje)
    vista._cubetas_em_dia()
    assert laje not in est.grupos


def _imagem(vista):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    cv = vista.canvas
    r = cv.viewport().rect()
    img = QImage(r.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.white)
    p = QPainter(img)
    p.setRenderHints(cv.renderHints())
    cv.render(p, QRectF(img.rect()), r)
    p.end()
    largura = img.bytesPerLine() // 4
    return np.frombuffer(bytes(img.constBits()), dtype=np.uint8).reshape(img.height(), largura, 4)[:, :r.width()].copy()


def test_padrao_junta_de_longe_com_ate_2_tons(qtbot, obra, monkeypatch):
    """IU.F131b (Eng. Rodrigo, 16/12/2026, cartão): por padrão as cubetas ficam juntas em qualquer zoom; onde as
    nervuras dividem pixel, a mistura pode mudar até 2 tons (de 255) e só numa fração pequena dos pixels. Oráculo: a
    mesma vista com cada cubeta sozinha (`em_dia(juntar=False)`)."""
    from PySide6.QtCore import QPointF
    assert cj.PIXELS_PADRAO == 0.0
    monkeypatch.setattr(cj, "PIXELS_SEM_TOQUE", 0.0)
    ed = obra.edificios[0]
    pav = _pavimento_nervurado(ed)
    vista = _vista(qtbot, ed, pav.id)
    est = vista.cena.cubetas
    lajes = set(est.grupos)
    assert lajes
    centro = QPointF(vista.canvas.viewport().rect().center())
    for fator in (1.0, 0.02):
        vista.zoom_em(centro, fator)
        assert set(est.grupos) == lajes and not est.longe            # juntas também de longe
        juntas = _imagem(vista).astype(int)
        cj.em_dia(vista.cena, juntar=False)
        sozinhas = _imagem(vista).astype(int)
        est.sujas.update(est.membros)
        vista._cubetas_em_dia()
        diferenca = np.abs(juntas - sozinhas).max(axis=2)
        assert diferenca.max() <= 2, f"zoom {fator}"
        assert (diferenca > 0).mean() < 0.01, f"zoom {fator}"
