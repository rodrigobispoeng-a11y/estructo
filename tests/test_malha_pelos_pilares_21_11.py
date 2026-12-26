"""Pedidos do Eng. Rodrigo (21/11/2026): eixos pelos pilares existentes, com configuração prévia (distância máxima
150 cm para criar um eixo novo) e cotagem entre eixos e acumulada. Oráculos à mão."""
import math

import pytest

from estructo.desenho import cotas_eixos as ce
from estructo.geometria import malha_eixos as me
from estructo.modelo import Eixo


def test_pilar_a_ate_150_cm_fica_no_mesmo_eixo():
    """Centros x = 0; 0; 1,2; 5,0; 5,0; 6,8 (y = 0, 4, 0, 0, 4, 4). Distância máxima 1,5 m: {0; 0; 1,2} → eixo em 0
    (dois pilares em 0); {5; 5} → 5; 6,8 − 5 = 1,8 > 1,5 → eixo novo em 6,8. Em y: 0 e 4. Origem (0; 0);
    espaçamentos X = 5,0 e 1,8; Y = 4,0."""
    pts = [(0.0, 0.0), (0.0, 4.0), (1.2, 0.0), (5.0, 0.0), (5.0, 4.0), (6.8, 4.0)]
    origem, ex, ey = me.malha_pelos_pontos(pts, 1.5)
    assert origem == pytest.approx((0.0, 0.0))
    assert ex == pytest.approx([5.0, 1.8]) and ey == pytest.approx([4.0])


def test_eixo_no_alinhamento_com_mais_pilares():
    """x = 0,3 (um pilar) e 0,5 (dois): grupo {0,3; 0,5; 0,5} → eixo em 0,5."""
    origem, ex, _ = me.malha_pelos_pontos([(0.3, 0.0), (0.5, 3.0), (0.5, 6.0)], 1.5)
    assert origem[0] == pytest.approx(0.5) and ex == []


def test_sistema_girado_90_graus():
    """Ângulo 90°: u = y, v = −x. Pilares (0;0), (0;5), (−4;0): u ∈ {0; 5}, v ∈ {0; 4}. Origem local (0; 0) volta a
    (0; 0); espaçamentos X = 5, Y = 4."""
    origem, ex, ey = me.malha_pelos_pontos([(0.0, 0.0), (0.0, 5.0), (-4.0, 0.0)], 1.5, math.pi / 2)
    assert origem == pytest.approx((0.0, 0.0)) and ex == pytest.approx([5.0]) and ey == pytest.approx([4.0])


def test_sem_pilares_recusa():
    with pytest.raises(ValueError):
        me.malha_pelos_pontos([])


def _eixos():
    """Verticais 1, 2, 3 em x = 0; 5; 9,5, de y = −1 a 7; horizontais A, B em y = 0; 6, de x = −1 a 10,5."""
    v = [Eixo(n, pontos=[(x, -1.0), (x, 7.0)], orientacao="Vertical") for n, x in (("1", 0.0), ("2", 5.0), ("3", 9.5))]
    h = [Eixo(n, pontos=[(-1.0, y), (10.5, y)], orientacao="Horizontal") for n, y in (("A", 0.0), ("B", 6.0))]
    return v + h


def test_cotas_entre_eixos_e_acumuladas():
    """1:50 (0,05 m/mm), afastamento e passo de 6 mm = 0,30 m. Verticais: acumulada na linha y = −1 + 0,30 = −0,70,
    da origem (eixo 1, x = 0) a cada eixo: 0→5 e 0→9,5; cadeia 1–2 e 2–3 mais para dentro, em −0,40. Horizontais:
    acumulada A→B (6 m) em x = −0,70 e cadeia A–B em −0,40."""
    cotas = ce.cotas_dos_eixos(_eixos(), metros_por_mm=0.05)
    hor = [c for c in cotas if c.orientacao == "horizontal"]
    assert [(c.pontos[0][0], c.pontos[1][0], c.acumulada) for c in hor] == [(0.0, 5.0, True), (0.0, 9.5, True),
                                                                           (0.0, 5.0, False), (5.0, 9.5, False)]
    assert [c.pontos[2][1] for c in hor] == pytest.approx([-0.70, -0.70, -0.40, -0.40])
    ver = [c for c in cotas if c.orientacao == "vertical"]
    assert [(c.pontos[1][1], c.acumulada) for c in ver] == [(6.0, True), (6.0, False)]
    assert [c.pontos[2][0] for c in ver] == pytest.approx([-0.70, -0.40])
    assert all(a.endswith("|n2x0") for c in cotas for a in c.ancoras)


def test_so_acumulada():
    """Sem a cadeia: só a linha acumulada, 0→5 e 0→9,5, em −0,70."""
    hor = [c for c in ce.cotas_dos_eixos(_eixos(), cadeia=False, metros_por_mm=0.05) if c.orientacao == "horizontal"]
    assert [(c.pontos[1][0], round(c.pontos[2][1], 6)) for c in hor] == [(5.0, -0.70), (9.5, -0.70)]


def test_geometria_da_cota_acumulada():
    """Origem (0;0), eixo em (9,5;0), linha em y = −0,7, 1:50 (mm → 0,05 m). Valor 9,5 m = «950» cm; uma seta só, na
    ponta do eixo (9,5; −0,7), apontando para a direita (0°), com o símbolo próprio; o texto começa à direita da ponta:
    centro em x = 9,5 + 0,8 mm·0,05 + largura/2, acima da linha (y > −0,7)."""
    from estructo.desenho import cotas as ct
    par = ct.ParametrosCota()
    mm = lambda v: v * 0.05                                     # noqa: E731
    g = ct.geometria("Cota linear", [(0.0, 0.0), (9.5, 0.0), (4.0, -0.7)], par, mm, "horizontal", "", "acumulada")
    assert g.texto == "950" and g.simbolo == "Seta alongada"
    assert g.simbolos == [((9.5, -0.7), 0.0)]
    largura = mm(ct.largura_do_texto_mm("950", par.texto_mm))
    assert g.ponto_texto[0] == pytest.approx(9.5 + mm(par.afastamento_texto_mm) + largura / 2)
    assert g.ponto_texto[1] > -0.7
    # origem à direita (eixo medido à esquerda): a seta aponta para a esquerda e o texto continua à direita da ponta
    g2 = ct.geometria("Cota linear", [(9.5, 0.0), (0.0, 0.0), (4.0, -0.7)], par, mm, "horizontal", "", "acumulada")
    assert g2.simbolos == [((0.0, -0.7), 180.0)] and g2.ponto_texto[0] > 0.0


def test_comando_cria_eixos_e_cotas_e_um_ctrl_z_desfaz(qtbot):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    ed.eixos = []
    n_des = len(tipo.desenhos)
    janela.perguntar_eixos_pelos_pilares = lambda n: {"primeiro_x": "1", "primeiro_y": "A", "distancia_maxima": 1.5,
                                                      "extensao": 1.0, "angulo": 0.0, "cadeia": True,
                                                      "acumulada": True, "todas_plantas": True}
    assert janela.registro.executar("desenho.eixos_pilares") is not False
    assert len(ed.eixos) >= 2 and len({x.grupo for x in ed.eixos}) == 2
    cotas = [d for d in tipo.desenhos[n_des:] if d.tipo == "Cota linear"]
    assert cotas and all(d.ancoras for d in cotas)
    for pav in ed.pavimentos:                              # todas as plantas recebem as mesmas cotas
        assert sum(1 for d in pav.desenhos if d.tipo == "Cota linear" and d.ancoras
                   and all("|n2x" in a for a in d.ancoras)) == len(cotas)
    assert all(x.ocultos == [] for x in ed.eixos)
    assert any(d.modo_cota == "acumulada" for d in cotas) and any(d.cadeia for d in cotas)
    janela.pilha_desfazer.undo()
    assert ed.eixos == [] and len(tipo.desenhos) == n_des


def test_janela_padrao_150_cm(qtbot):
    from estructo_ui.janelas.eixos_pilares import JanelaEixosPelosPilares
    j = JanelaEixosPelosPilares(12)
    qtbot.addWidget(j)
    p = j.pedido()
    assert p["distancia_maxima"] == pytest.approx(1.5) and p["cadeia"] and p["acumulada"] and p["todas_plantas"]


def test_dxf_da_cota_acumulada_seta_so_no_eixo(tmp_path):
    """No DXF a acumulada sai como DIMENSION linear com DIMSAH = 1, DIMBLK1 = NONE e DIMBLK2 = OPEN30."""
    import ezdxf

    from estructo.desenho import planta_dxf as pd
    t = pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (9.5, 0.0), (4.0, -0.7)),), padrao="acumulada",
                 orientacao="horizontal")
    caminho = tmp_path / "a.dxf"
    pd.gravar([t], caminho=caminho)
    dim = next(e for e in ezdxf.readfile(caminho).modelspace() if e.dxftype() == "DIMENSION")
    over = dim.override()
    assert over.get("dimsah") == 1 and over.get("dimblk1") == "NONE" and over.get("dimblk2") == "OPEN30"


def _com_cotas():
    """Edifício-exemplo com os eixos de `_eixos()` (1, 2, 3 e A, B) num grupo por direção e as cotas deles no Tipo."""
    from estructo.desenho.cotas import PREFIXO_COTA
    from estructo.modelo import DesenhoPlanta
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    ed.eixos = _eixos()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    for k, c in enumerate(ce.cotas_dos_eixos(ed.eixos, metros_por_mm=0.05)):
        extra = {"modo_cota": "acumulada"} if c.acumulada else {"cadeia": c.orientacao}
        tipo.desenhos.append(DesenhoPlanta("Cota linear", f"{PREFIXO_COTA}{900 + k}", pontos=list(c.pontos),
                                           estilo="planta", orientacao=c.orientacao, ancoras=list(c.ancoras), **extra))
    return ed, tipo


def test_apagar_eixo_numa_planta_some_so_dela_e_as_cotas_se_ajustam():
    """Apagar o eixo 2 no Tipo: ele fica oculto só no Tipo. Cotas refeitas nas mesmas linhas: acumulada 0→9,5 em
    y = −0,70 (sem a 0→5) e cadeia 1–3 (9,5) em −0,40; as horizontais (A, B) iguais. Ctrl+Z volta tudo."""
    from estructo.desenho import cotas_eixos as ce2
    from estructo.modelo import comandos as cm
    ed, tipo = _com_cotas()
    e2 = next(x for x in ed.eixos if x.nome == "2")
    antes = sorted((d.pontos[0], d.pontos[1], d.pontos[2]) for d in tipo.desenhos if ce2.e_cota_de_eixo(d))
    dif = cm.ocultar_eixos(ed, tipo.id, [e2.id])
    cm.aplicar(ed, dif)
    assert e2.ocultos == [tipo.id] and e2 in ed.eixos
    cotas = [d for d in tipo.desenhos if ce2.e_cota_de_eixo(d)]
    hor = sorted((d.pontos[0][0], d.pontos[1][0], round(d.pontos[2][1], 6), d.modo_cota) for d in cotas
                 if d.orientacao == "horizontal")
    assert hor == [(0.0, 9.5, -0.7, "acumulada"), (0.0, 9.5, -0.4, "")]
    assert sum(1 for d in cotas if d.orientacao == "vertical") == 2
    assert not any(e2.id in a for d in cotas for a in d.ancoras)
    cm.aplicar(ed, dif.inversa())
    assert e2.ocultos == []
    assert sorted((d.pontos[0], d.pontos[1], d.pontos[2]) for d in tipo.desenhos if ce2.e_cota_de_eixo(d)) == antes


def test_eixo_oculto_em_todas_as_plantas_sai_do_edificio():
    from estructo.modelo import comandos as cm
    ed, tipo = _com_cotas()
    e3 = next(x for x in ed.eixos if x.nome == "3")
    e3.ocultos = [p.id for p in ed.pavimentos if p.id != tipo.id]
    cm.aplicar(ed, cm.ocultar_eixos(ed, tipo.id, [e3.id]))
    assert e3 not in ed.eixos


def test_planta_nao_desenha_o_eixo_oculto(qtbot):
    from estructo_ui.planta.vista import VistaPlanta
    ed, tipo = _com_cotas()
    ed.eixos[1].ocultos = [tipo.id]
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, tipo.id)
    desenhados = {i.data(4) for i in v.cena.items() if i.data(1) == "eixo_locacao"}
    assert ed.eixos[1].id not in desenhados and ed.eixos[0].id in desenhados
