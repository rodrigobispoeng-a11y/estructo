"""Modos de câmera e giro contínuo na janela 3D (28/11/2026). Oráculo: a câmera do VTK lida de volta, comparada com o
cálculo à mão (altura dos olhos = topo da laje de baixo + 1,60 m; giro de 90° em torno do centro da caixa do
edifício mantém a distância horizontal do olho ao eixo)."""
from __future__ import annotations

import math

import pytest


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0], selecao_propria=True)
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    return j


def _cam(v):
    c = v.renderer.ren.GetActiveCamera()
    return c.GetPosition(), c.GetFocalPoint()


def test_menu_sem_itens_em_construcao(janela):
    from estructo_ui.tema import caminho_icone
    for chave in ("olhar", "caminhar", "percurso"):
        a = janela.acoes_camera[chave]
        assert a.isEnabled() and a.toolTip() and "construção" not in a.toolTip() and not a.icon().isNull()
    assert janela.acao_giro.toolTip() and not janela.acao_giro.icon().isNull()
    for nome in ("olhar_em_volta", "caminhada", "percurso", "giro_continuo"):
        assert caminho_icone(nome).exists()


def test_caminhada_na_altura_dos_olhos_e_teclas(janela):
    v = janela.vista
    topos = v.topos_dos_pisos()
    olho, alvo = _cam(v)
    janela.definir_modo_camera("caminhar")
    assert v.modo_esquerdo == "caminhar" and not v.renderer.ren.GetActiveCamera().GetParallelProjection()
    olho2, alvo2 = _cam(v)
    piso = max(z for z in topos if z <= olho[2] - 1.60 + 0.05)
    assert olho2[2] == pytest.approx(piso + 1.60) and alvo2[2] == pytest.approx(olho2[2])     # olha na horizontal
    assert (olho2[0], olho2[1]) == pytest.approx((olho[0], olho[1]))
    assert v.tecla_navegacao("w")
    olho3, _a = _cam(v)
    assert math.hypot(olho3[0] - olho2[0], olho3[1] - olho2[1]) == pytest.approx(0.5)
    assert not v.tecla_navegacao("x")


def test_olhar_em_volta_fica_no_lugar(janela):
    v = janela.vista
    janela.definir_modo_camera("olhar")
    olho, _alvo = _cam(v)
    largura, _altura = v.renderer.ren.GetSize()
    v.navegar("olhar", -largura * 0.75, 0)                     # 3/4 da largura × 120° = 90° para a esquerda
    olho2, alvo2 = _cam(v)
    assert olho2 == pytest.approx(olho)
    from estructo.geometria.navegacao import angulos
    g0 = angulos(olho, _alvo)[0]
    assert (angulos(olho2, alvo2)[0] - g0) % 360 == pytest.approx(90.0)


def test_percurso_anda_pelo_relogio(janela):
    v = janela.vista
    janela.definir_modo_camera("percurso")
    olho, alvo = _cam(v)
    _l, altura = v.renderer.ren.GetSize()
    v._nav_inicio = (100, 100)
    v.passo_percurso(1.0, mouse=(100, 100 + altura / 2))       # mouse na borda de cima: 6 m/s por 1 s
    v._nav_inicio = None
    olho2, _a = _cam(v)
    assert math.dist(olho, olho2) == pytest.approx(6.0)


def test_giro_continuo_em_torno_do_eixo(janela):
    v = janela.vista
    caixa = v.cena.caixa(v.cena.mostrados())
    cx, cy = (caixa[0] + caixa[3]) / 2, (caixa[1] + caixa[4]) / 2
    olho, _alvo = _cam(v)
    janela.acao_giro.setChecked(True)
    assert v.girando and v._tempo_giro().isActive()
    v.passo_giro(6.0)                                          # 15°/s × 6 s = 90°
    olho2, _a = _cam(v)
    assert math.hypot(olho2[0] - cx, olho2[1] - cy) == pytest.approx(math.hypot(olho[0] - cx, olho[1] - cy))
    ang = math.degrees(math.atan2(olho2[1] - cy, olho2[0] - cx) - math.atan2(olho[1] - cy, olho[0] - cx))
    assert ang % 360 == pytest.approx(90.0) and olho2[2] == pytest.approx(olho[2])
    janela.acao_giro.setChecked(False)
    assert not v._tempo_giro().isActive()
