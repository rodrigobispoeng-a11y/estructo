"""IU.F127 (16/12/2026, Eng. Rodrigo: nada trava a tela depois dos comandos do modelador): a miniatura 3D do edifício
com diferenças guardadas na vista 3D escondida do Início espera, como as plantas, o Início aparecer ou a máquina parar,
e põe a vista em dia uma diferença por volta do laço. Antes ela aplicava todas na linha da tela logo depois do comando
(apagar a V423 do LAZER da OBRA-7: +150 ms antes de a tela voltar). Teste de tela, sem cálculo; oráculos: as
diferenças guardadas, a miniatura na guarda e a cena igual à de uma vista que recebeu as diferenças à vista."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint

pytest.importorskip("vtkmodules")
from estructo.modelo import comandos as cm  # noqa: E402
from estructo.modelo.elementos import Viga  # noqa: E402
from estructo_ui.principal import miniaturas_modelo as mm  # noqa: E402
from estructo_ui.vista3d.renderer_vtk import RendererVTK  # noqa: E402,F401  (fábrica do OpenGL)
from estructo_ui.vista3d.widget import Vista3D  # noqa: E402

from tests.test_cena3d import _edificio  # noqa: E402


def _vigas(e, n):
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    difs = []
    for k in range(n):
        dif = cm.criar(e, Viga(f"V{10 + k}", b=0.14, h=0.4, pontos=[(0.0, 1.0 + 0.5 * k), (4.0, 1.0 + 0.5 * k)]),
                       pavimento_id=tipo.id)
        cm.aplicar(e, dif)
        difs.append(dif)
    return difs


def test_em_dia_um_passo_aplica_uma_por_vez(qtbot):
    v = Vista3D()
    qtbot.addWidget(v)
    e = _edificio()
    v.carregar(e)
    v.desenhar_agora()
    v.na_tela = True                    # simula a vista com OpenGL na tela, escondida (nunca mostrada)
    difs = _vigas(e, 3)
    for dif in difs:
        v.aplicar(dif)
    assert v._difs_escondida == difs
    ids = [d.criados[0].id for d in difs]
    assert v.em_dia_um_passo() is True and v._difs_escondida == difs[1:]
    assert any(p.elemento_id == ids[0] for p in v.cena.prismas())
    assert not any(p.elemento_id == ids[1] for p in v.cena.prismas())
    assert v.em_dia_um_passo() is True
    assert v.em_dia_um_passo() is False and v._difs_escondida == []
    referencia = Vista3D()              # a mesma cena de quem recebeu as diferenças à vista
    qtbot.addWidget(referencia)
    referencia.carregar(e)
    assert sorted(p.id for p in v.cena.prismas()) == sorted(p.id for p in referencia.cena.prismas())
    assert v.em_dia_um_passo() is False                      # nada guardado: nada a fazer
    v.na_tela = False
    v.fechar()
    referencia.fechar()


def _janela(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    p = projeto_exemplo(recursos_recentes=False)
    e = p.edificios[0]
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(p)
    qtbot.waitUntil(lambda: getattr(j, "_desenho_3d", None) is None and not j._miniaturas_pedidas, timeout=20000)
    monkeypatch.setattr(type(j), "INTERVALO_ESPERA_PLANTA_MS", 100)
    return j, e


def test_3d_do_inicio_atrasado_espera_a_maquina_parar(qtbot, monkeypatch):
    j, e = _janela(qtbot, monkeypatch)
    j.abrir_modelador(("pavimento", e.id, e.pavimentos[0].id))
    qtbot.waitUntil(lambda: not j._inicio_a_vista(), timeout=5000)
    v = j.vista_principal.vista3d
    v.na_tela = True                                        # a vista do Início com OpenGL, escondida atrás do modelador
    assert v.escondida()
    for dif in _vigas(e, 2):
        v.aplicar(dif)
    assert len(v._difs_escondida) == 2
    monkeypatch.setattr(type(j), "PARADA_PARA_PLANTA_S", 1e9)     # o engenheiro está trabalhando
    chave = mm.chave_edificio(e.id)
    antes = j.miniaturas_modelo().obter_imagem(chave)
    j.pedir_miniatura(("edificio", e.id), refazer=True)
    qtbot.wait(800)
    assert len(v._difs_escondida) == 2                       # nada aplicado na linha da tela
    assert ("edificio", e.id) in j._miniaturas_pedidas
    assert j.miniaturas_modelo().obter_imagem(chave) is antes
    monkeypatch.setattr(type(j), "PARADA_PARA_PLANTA_S", 0.2)     # máquina parada: põe em dia e desenha
    monkeypatch.setattr("PySide6.QtGui.QCursor.pos", staticmethod(lambda: QPoint(7, 7)))
    qtbot.waitUntil(lambda: not v._difs_escondida and ("edificio", e.id) not in j._miniaturas_pedidas
                    and getattr(j, "_desenho_3d", None) is None, timeout=20000)
    assert j.miniaturas_modelo().obter_imagem(chave) is not antes
    v.na_tela = False
    j.close()


def test_tecla_recente_conta_como_uso(qtbot, monkeypatch):
    """Com os avisos de entrada (`prioridade_tela`), a tecla (o Delete com o mouse parado) também zera a parada."""
    import time

    from estructo import prioridade
    j, _e = _janela(qtbot, monkeypatch)
    j.abrir_modelador(("pavimento", _e.id, _e.pavimentos[0].id))
    qtbot.waitUntil(lambda: not j._inicio_a_vista(), timeout=5000)
    monkeypatch.setattr(type(j), "PARADA_PARA_PLANTA_S", 0.2)
    monkeypatch.setattr("PySide6.QtGui.QCursor.pos", staticmethod(lambda: QPoint(7, 7)))
    j._plantas_podem_ser_desenhadas()                       # o mouse parado começa a contar aqui
    qtbot.wait(300)
    monkeypatch.setattr(prioridade, "_ultima_entrada", time.perf_counter())      # tecla agora
    assert not j._plantas_podem_ser_desenhadas()
    monkeypatch.setattr(prioridade, "_ultima_entrada", time.perf_counter() - 1.0)
    assert j._plantas_podem_ser_desenhadas()
    monkeypatch.setattr(prioridade, "_ultima_entrada", None)    # sem os avisos (testes, roteiros): só o mouse
    assert j._plantas_podem_ser_desenhadas()
    j.close()
