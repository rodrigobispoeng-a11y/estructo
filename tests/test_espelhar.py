"""Espelhar a seleção pelo eixo de dois pontos (pedido do Eng. Rodrigo, 09/11/2026 22h34; perguntar se apaga os
originais: decisão das 22h37). Oráculos à mão: reflexão por x = 7 é (x, y) → (14 − x, y); por y = x é (x, y) → (y, x)."""
from __future__ import annotations

import math

import pytest

from estructo.geometria.solidos import contorno_do_pilar, retangulo_pilar
from estructo.modelo import Obra, Pilar, Projeto
from estructo.modelo import comandos as cm
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _modelo():
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    return projeto, ed, _pav(ed, "Tipo"), cm.Historico(projeto)


def _conjunto(pontos):
    return sorted((round(x, 9), round(y, 9)) for x, y in pontos)


def test_pilar_com_canto_fixo_espelhado_por_x_igual_a_7():
    """Pilar 20×40 com o Canto 1 em (2; 1), ângulo 0: cantos (2;1) (2,2;1) (2,2;1,4) (2;1,4); espelhados por x = 7:
    (12;1) (11,8;1) (11,8;1,4) (12;1,4). O canto fixo continua no mesmo canto físico, em (12; 1)."""
    projeto, ed, tipo, hist = _modelo()
    p = ed.pilares[0]
    p.x, p.y, p.angulo, p.insercao = 2.0, 1.0, 0.0, "Canto 1"
    for lc in p.lances:
        lc.b, lc.h = 0.2, 0.4
    dif = cm.espelhar(ed, [p.id], (7.0, 0.0), (7.0, 10.0), apagar_originais=True)
    novo = dif.alterados[0].depois
    assert (novo.x, novo.y) == pytest.approx((12.0, 1.0))
    esperado = [(12.0, 1.0), (11.8, 1.0), (11.8, 1.4), (12.0, 1.4)]
    assert _conjunto(retangulo_pilar(novo.x, novo.y, 0.2, 0.4, novo.angulo, novo.insercao)) == _conjunto(esperado)


def test_pilar_poligonal_espelhado_por_y_igual_a_x():
    projeto, ed, tipo, hist = _modelo()
    p = ed.pilares[0]
    p.x, p.y = 1.0, 0.0
    for lc in p.lances:
        lc.poligono = [(0.0, 0.0), (0.3, 0.0), (0.0, 0.2)]          # triângulo com vértice em (1; 0)
    novo = cm.espelhar(ed, [p.id], (0.0, 0.0), (5.0, 5.0), apagar_originais=True).alterados[0].depois
    lance = novo.lances[0]
    # (1;0) (1,3;0) (1;0,2) → (0;1) (0;1,3) (0,2;1)
    assert _conjunto(contorno_do_pilar(novo, lance)) == _conjunto([(0.0, 1.0), (0.0, 1.3), (0.2, 1.0)])


def test_copia_espelhada_mantem_os_originais_e_espelha_laje_e_viga():
    projeto, ed, tipo, hist = _modelo()
    l1 = next(lj for lj in tipo.lajes if lj.nome == "L1")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    tipo.vigas.remove(next(v for v in tipo.vigas if v.nome == "V4"))   # a V1' cairia sobre a V4 (C-02, 10/11/2026)
    nl, nv = len(tipo.lajes), len(tipo.vigas)
    hist.executar(cm.espelhar(ed, [l1.id, v1.id], (0.0, 0.0), (5.0, 5.0)))
    assert len(tipo.lajes) == nl + 1 and len(tipo.vigas) == nv + 1
    assert l1.contorno == [(0.0, 0.0), (4.5, 0.0), (4.5, 5.0), (0.0, 5.0)]          # original intacto
    copia = tipo.lajes[-1]
    assert _conjunto(copia.contorno) == _conjunto([(0.0, 0.0), (0.0, 4.5), (5.0, 4.5), (5.0, 0.0)])
    assert copia.id != l1.id and copia.nome != l1.nome
    # viga (0;0)→(14;0) espelhada por y = x, em ordem inversa: (0;14)→(0;0)
    assert tipo.vigas[-1].pontos == [pytest.approx((0.0, 14.0)), pytest.approx((0.0, 0.0))]


def test_eixo_sem_comprimento_recusado():
    projeto, ed, tipo, hist = _modelo()
    with pytest.raises(cm.ComandoRecusado):
        cm.espelhar(ed, [ed.pilares[0].id], (1.0, 1.0), (1.0, 1.0))


def test_espelhar_na_planta_pergunta_e_linha_temporaria(qtbot):
    """Planta: Espelhar pede os dois pontos do eixo e pergunta se apaga os originais; Linha (L) desenha linhas de
    construção que dão snap e somem no zoom e no fim do próximo comando."""
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    n = len(ed.pilares)
    # Linha: dois trechos encadeados
    assert janela.registro.executar("desenho.linha") is not False and planta.comando == "linha"
    for p in ((8.0, -1.0), (8.0, 11.0), (9.0, 11.0)):
        planta.ponto_escolhido(p)
    assert planta.linhas_temporarias == [((8.0, -1.0), (8.0, 11.0)), ((8.0, 11.0), (9.0, 11.0))]
    assert (8.0, -1.0) in planta.referencias.pontos       # dão snap
    planta.cancelar()
    planta.cancelar()
    assert planta.comando is None and planta.linhas_temporarias    # sair da Linha não apaga as linhas
    # Espelhar P1 pela linha x = 8 (não 7: a cópia cairia sobre o P4, C-01), mantendo o original: cópia em (16; 0)
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.perguntar_apagar_originais = lambda: False
    assert janela.espelhar_selecao() and planta.comando == "espelhar"
    planta.ponto_escolhido((8.0, -1.0))
    planta.ponto_escolhido((8.0, 11.0))
    assert len(ed.pilares) == n + 1 and (ed.pilares[-1].x, ed.pilares[-1].y) == pytest.approx((16.0, 0.0))
    assert (p1.x, p1.y) == (0.0, 0.0)
    assert planta.linhas_temporarias == []               # o Espelhar terminou: as linhas sumiram
    janela.pilha_desfazer.undo()
    assert len(ed.pilares) == n
    # apagando os originais: o próprio P1 vai para (16; 0); cancelar não faz nada
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.perguntar_apagar_originais = lambda: None
    janela.espelhar_selecao()
    planta.ponto_escolhido((8.0, -1.0))
    planta.ponto_escolhido((8.0, 11.0))
    assert (p1.x, p1.y) == (0.0, 0.0)
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.perguntar_apagar_originais = lambda: True
    janela.espelhar_selecao()
    planta.ponto_escolhido((8.0, -1.0))
    planta.ponto_escolhido((8.0, 11.0))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    assert (p1.x, p1.y) == pytest.approx((16.0, 0.0)) and len(ed.pilares) == n
    # zoom apaga as linhas
    janela.registro.executar("desenho.linha")
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((1.0, 0.0))
    assert planta.linhas_temporarias
    planta.zoom_em(_pixel(planta, 0.0, 0.0), 1.2)
    assert planta.linhas_temporarias == []
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_viga_espelhada_leva_o_engaste_e_a_face():
    """Revisor M1: V1 (0;0)→(14;0) engastada no início, alinhada pela face inferior (lado direito do sentido 0→14,
    y < 0), espelhada por x = 7 apagando a original: o engaste vai para a ponta (14;0), imagem de (0;0); a faixa
    continua do lado y < 0 (o espelho por uma reta vertical não muda o lado em y)."""
    from estructo.geometria.solidos import faixa_viga
    projeto, ed, tipo, hist = _modelo()
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    v1.engaste_inicio, v1.alinhamento = True, "Face inferior"
    antes = faixa_viga(v1.pontos[0], v1.pontos[1], v1.b, v1.alinhamento)
    novo = cm.espelhar(ed, [v1.id], (7.0, -1.0), (7.0, 11.0), apagar_originais=True).alterados[0].depois
    engastada = novo.pontos[0] if novo.engaste_inicio else novo.pontos[-1]
    assert engastada == pytest.approx((14.0, 0.0)) and not (novo.engaste_inicio and novo.engaste_fim)
    depois = faixa_viga(novo.pontos[0], novo.pontos[1], novo.b, novo.alinhamento)
    assert _conjunto(depois) == _conjunto([(14.0 - x, y) for x, y in antes])


def test_pilar_girado_em_eixo_obliquo():
    """Pilar 20×40 a 30° com o Canto 2 em (3; 1), eixo y = x (reflexão (x, y) → (y, x)): o contorno espelhado é o
    reflexo ponto a ponto do original."""
    projeto, ed, tipo, hist = _modelo()
    p = ed.pilares[0]
    p.x, p.y, p.angulo, p.insercao = 3.0, 1.0, math.radians(30), "Canto 2"
    for lc in p.lances:
        lc.b, lc.h = 0.2, 0.4
    original = retangulo_pilar(3.0, 1.0, 0.2, 0.4, math.radians(30), "Canto 2")
    novo = cm.espelhar(ed, [p.id], (0.0, 0.0), (2.0, 2.0), apagar_originais=True).alterados[0].depois
    assert _conjunto(retangulo_pilar(novo.x, novo.y, 0.2, 0.4, novo.angulo, novo.insercao)) == \
        _conjunto([(y, x) for x, y in original])
    assert (novo.x, novo.y) == pytest.approx((1.0, 3.0))


def test_espelho_vertical_sem_ruido():
    projeto, ed, tipo, hist = _modelo()
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    novo = cm.espelhar(ed, [v1.id], (7.0, 0.0), (7.0, 10.0), apagar_originais=True).alterados[0].depois
    assert all(math.copysign(1, y) == 1 and y == 0.0 for _, y in novo.pontos)
