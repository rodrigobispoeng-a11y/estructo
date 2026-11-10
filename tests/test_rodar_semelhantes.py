"""J.4 (D.2L): Rodar a seleção por três cliques (centro, referência, direção final) e Selecionar semelhantes.
Oráculo à mão: giro de 90° em volta de (c) leva (x, y) a (cx − (y − cy), cy + (x − cx))."""
from __future__ import annotations

import math

import pytest

from estructo_ui.planta.vista import VistaPlanta
from tests.test_cortes_edicao import _janela


def test_angulo_do_rodar():
    assert VistaPlanta.angulo_do_rodar((0, 0), (1, 0), (0, 2)) == pytest.approx(math.pi / 2)
    assert VistaPlanta.angulo_do_rodar((0, 0), (0, 1), (1, 0)) == pytest.approx(-math.pi / 2)
    # referência a 170° e final a −170°: o giro mais curto é +20°, não −340°
    a = VistaPlanta.angulo_do_rodar((0, 0), (math.cos(math.radians(170)), math.sin(math.radians(170))),
                                    (math.cos(math.radians(-170)), math.sin(math.radians(-170))))
    assert math.degrees(a) == pytest.approx(20.0)


def test_rodar_viga_90_graus_e_desfazer(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")             # (0; 0) → (14; 0)
    antes = list(v1.pontos)
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.registro.executar("editar.rodar") is not False
    assert planta.comando == "rodar"
    for p in ((7.0, 0.0), (10.0, 0.0), (7.0, 5.0)):               # centro (7; 0), referência +x, final +y
        planta.ponto_escolhido(p)
    # (0; 0) → (7 − 0; 0 + (0 − 7)) = (7; −7); (14; 0) → (7; 7)
    assert v1.pontos == [pytest.approx((7.0, -7.0)), pytest.approx((7.0, 7.0))]
    assert planta.comando != "rodar"
    janela.pilha_desfazer.undo()
    assert v1.pontos == antes
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_rodar_sem_selecao_avisa(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela._selecionar_do_3d(frozenset())
    assert janela.rodar_selecao() is False
    assert "Selecione" in janela.statusBar().currentMessage()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_selecionar_semelhantes_pela_secao(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    # as vigas 15 × 50 do Tipo; a V6 passada para 20 × 50 sai do grupo
    outra = next(v for v in tipo.vigas if v.nome == "V6")
    outra.b = 0.20
    janela._selecionar_do_3d(frozenset({v1.id}))
    janela.registro.executar("editar.semelhantes")
    esperadas = {v.id for v in tipo.vigas if (v.b, v.h) == (0.15, 0.5)}
    assert set(janela._selecao_3d) == esperadas and outra.id not in janela._selecao_3d and len(esperadas) >= 2
    # pilar: mesma seção nesta planta
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    lance = p1.lance(tipo.id)
    janela._selecionar_do_3d(frozenset({p1.id}))
    janela.registro.executar("editar.semelhantes")
    iguais = {p.id for p in ed.pilares if p.lance(tipo.id) is not None
              and (p.lance(tipo.id).b, p.lance(tipo.id).h, p.lance(tipo.id).poligono) == (lance.b, lance.h, lance.poligono)}
    assert set(janela._selecao_3d) == iguais and p1.id in iguais
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
