"""K.10e (pedido do Eng. Rodrigo de 13/11/2026 16h42): botão direito na escada › «Abrir em 3D», janela 3D destacada com
caixa de corte só na escada e no contexto dela (onde se apoia).

Oráculo à mão: no exemplo, a escada lisa de (4,5; 2,2) a (9,5; 2,2), largura 1,20 (padrão), apoiada em V5 (Início)
e V6 (Fim). Em planta a caixa é a da escada, x de 4,50 a 9,50 e y de 2,2 ± 0,60 = 1,60 a 2,80, mais a folga de
0,50 m: x de 4,00 a 10,00, y de 1,10 a 3,30 (vigas não aumentam a planta; pilares e blocos sim). Em z cobre a escada e
as duas vigas inteiras (5 cm a mais).
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc
from estructo.modelo.niveis import NivelVinculado as N

from tests.test_lancamento import janela_planta  # noqa: F401


def _lancar(janela, planta, tipo):
    from PySide6.QtCore import QPointF
    janela.comecar_escada(None, N(tipo.id, 0.0), "Lisa")
    planta.ponto_escolhido((4.55, 2.2))
    planta.botao_direito(QPointF(0.0, 0.0))
    planta.ponto_escolhido((9.45, 2.2))
    return tipo.escadas[0]


def test_caixa_da_escada(janela_planta):
    janela, planta, ed, tipo = janela_planta
    e1 = _lancar(janela, planta, tipo)
    (x0, y0, z0), (x1, y1, z1) = esc.caixa_da_escada(ed, e1.id)
    assert (x0, y0, x1, y1) == pytest.approx((4.0, 1.1, 10.0, 3.3))
    # Tipo repetido: só a 1.ª ocorrência da escada (pé em 3,00 − 2,88 = 0,12, topo 3,00) e as vigas nessa altura
    # (a 1.ª ocorrência de V5 e V6, topo 3,00); as outras ocorrências (5,88…) ficam fora
    escada = [s for s in solidos.solidos_do_elemento(ed, e1.id) if s.ocorrencia == 1]
    vigas = [s for i in (tipo.vigas[4].id, tipo.vigas[5].id) for s in solidos.solidos_do_elemento(ed, i)
             if s.ocorrencia == 1]
    pecas = escada + vigas
    assert z0 == pytest.approx(min(s.z0 for s in pecas) - 0.05) and z1 == pytest.approx(max(s.z1 for s in pecas) + 0.05)
    assert z1 == pytest.approx(3.05)
    # z0 à mão (K.10l, pedido de 13/11/2026 14h32: 17 espelhos de 2,88/17 = 0,169412, 15 pisos de 0,30 e o último de
    # ajuste com 0,50; o pé fica no trecho dos pisos normais): tg α = 0,169412/0,30 = 0,564706, 1/cos α =
    # √(1 + 0,318893) = 1,148431; K.10o (13/11/2026 14h44): espessura padrão 12 cm; fundo liso no pé:
    # 0,12 − 0,12 × 1,148431 = −0,017812; menos 5 cm: −0,067812 (as vigas, de topo 3,00, ficam acima). Antes (K.10j,
    # 16 pisos de 0,3125, h 0,10): −0,043749
    assert z0 == pytest.approx(-0.067812, abs=1e-6)


def test_caixa_inclui_pilar_de_apoio_inteiro(janela_planta):
    janela, planta, ed, tipo = janela_planta
    e1 = _lancar(janela, planta, tipo)
    pilar = next(p for p in ed.pilares if p.lance(tipo.id) is not None)
    e1.apoios = [*e1.apoios, el.ApoioEscada(pilar.id, "Pilar", "Patamar")]
    (x0, y0, _z0), (x1, y1, _z1) = esc.caixa_da_escada(ed, e1.id)
    contorno = [q for s in solidos.solidos_do_elemento(ed, pilar.id) for q in s.contorno]
    assert x0 <= min(q[0] for q in contorno) - 0.5 + 1e-9 and y0 <= min(q[1] for q in contorno) - 0.5 + 1e-9


def test_menu_abrir_em_3d(janela_planta):
    janela, planta, ed, tipo = janela_planta
    e1 = _lancar(janela, planta, tipo)
    janela._selecionar_do_3d(frozenset({e1.id}))
    menu = janela.menu_da_planta(planta, e1.id)
    acao = next(a for a in menu.actions() if a.objectName() == "abrirEscada3d")
    assert acao.isEnabled() and acao.text() == "Abrir em 3D"
    j3d = janela.abrir_escada_em_3d(e1.id)
    assert j3d is not None and "E1" in j3d.windowTitle()
    caixa = j3d.vista.cena.corte
    assert caixa is not None and tuple(caixa.minimo[:2]) == pytest.approx((4.0, 1.1))
    j3d.close()
    viga = tipo.vigas[0]                                      # outro elemento: sem a ação
    janela._selecionar_do_3d(frozenset({viga.id}))
    assert not [a for a in janela.menu_da_planta(planta, viga.id).actions() if a.objectName() == "abrirEscada3d"]
