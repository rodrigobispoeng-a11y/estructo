"""IU.F141 (19/12/2026, medição no notebook): a planta com cortes (as obras importadas do TQS trazem os rebatidos, tipo
«local») também vai em duas etapas. Antes, qualquer corte desenhado mandava todo comando para o redesenho inteiro na
hora: mover viga no LAZER da OBRA-7 importada 150–250 ms até o 1º quadro (≈ 40 ms sem cortes).

- 1ª etapa: só os itens do elemento mexido saem de vista; o resto (cortes inclusive) fica como estava;
- 2ª etapa: a planta é igual à desenhada inteira (oráculo: retrato do MS.2 de uma vista nova), com os cortes locais e
  completos refeitos;
- a caixa da planta (varredura da cena inteira) só é medida quando há corte completo, o único que a usa.
"""
from __future__ import annotations

from pathlib import Path

import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _montar(qtbot, monkeypatch, tipos: tuple[str, ...]):
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import CortePlanta, arquivo
    from estructo.modelo import comandos as cm
    from estructo_ui.planta import VistaPlanta
    monkeypatch.setattr(VistaPlanta, "redesenho_em_duas_etapas", True)
    obra = arquivo.abrir(str(EXEMPLO))
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    viga = pav.vigas[len(pav.vigas) // 2]
    (ax, ay), (bx, by) = viga.pontos[0], viga.pontos[-1]
    mx, my = (ax + bx) / 2, (ay + by) / 2
    c = max(((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5, 1e-9)
    nx, ny = -(by - ay) / c, (bx - ax) / c                  # perpendicular à viga, 1 m para cada lado
    pav.cortes = [CortePlanta(titulo=chr(65 + k), a=(mx - nx, my - ny), b=(mx + nx, my + ny), tipo=t,
                              profundidade=0.0 if t == "local" else 2.0) for k, t in enumerate(tipos)]
    ed.cortes = []
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    return ed, pav, viga, vista, cm.Historico(obra), cm


def _igual_a_inteira(vista) -> None:
    from tests.test_planta_por_partes_ms2 import _desenhada_inteira, _retrato
    inteira = _desenhada_inteira(vista)
    try:
        assert _retrato(vista) == _retrato(inteira)
    finally:
        inteira.deleteLater()


def _visiveis(vista) -> set:
    return {i for i in vista.cena.items() if i.isVisible()}


@pytest.mark.parametrize("tipos", [("local",), ("local", "completo")])
def test_viga_cortada_apagada_e_desfeita_em_duas_etapas(qtbot, monkeypatch, tipos):
    ed, pav, viga, vista, h, cm = _montar(qtbot, monkeypatch, tipos)
    assert vista.ids_dos_cortes()
    antes = _visiveis(vista)
    from estructo.modelo.contorno_lajes import ajustar_lajes
    vista.aplicar(h.executar(ajustar_lajes(ed, cm.apagar(ed, [viga.id]))))
    assert vista._etapa2_pendente                 # antes: o redesenho inteiro na hora (havia corte)
    assert _visiveis(vista) < antes               # só saíram os itens da viga; os do corte ficam até a 2ª etapa
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    _igual_a_inteira(vista)
    vista.aplicar(h.desfazer())
    assert vista._etapa2_pendente
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=2000)
    assert not vista._fantasmas
    _igual_a_inteira(vista)


def test_viga_cortada_movida_e_dois_comandos_no_mesmo_quadro(qtbot, monkeypatch):
    ed, pav, viga, vista, h, cm = _montar(qtbot, monkeypatch, ("local", "completo"))
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))
    assert vista._etapa2_pendente
    vista.aplicar(h.executar(cm.mover(ed, [pav.vigas[0].id], 0.0, 0.03)))   # antes do quadro
    assert vista._etapa2_pendente
    vista._completar_etapa2()
    _igual_a_inteira(vista)


def test_caixa_da_planta_so_com_corte_completo(qtbot, monkeypatch):
    from estructo_ui.planta import VistaPlanta
    contagem = [0]
    original = VistaPlanta.caixa_do_desenho

    def contar(self, *a):
        contagem[0] += 1
        return original(self, *a)
    monkeypatch.setattr(VistaPlanta, "caixa_do_desenho", contar)
    ed, pav, viga, vista, h, cm = _montar(qtbot, monkeypatch, ("local",))
    vista.redesenhar()
    assert contagem[0] == 0
    pav.cortes[0].tipo = "completo"
    pav.cortes[0].profundidade = 2.0
    vista.redesenhar()
    assert contagem[0] == 1
    assert vista.caixa_cortes is not None           # o completo saiu abaixo da planta
