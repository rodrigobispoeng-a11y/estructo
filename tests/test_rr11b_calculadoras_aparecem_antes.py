"""RR.11b (15/12/2026): pelo menu, a calculadora isolada aparece antes de calcular o exemplo de partida (laje 0,9–1,5
→ 0,23–0,43 s até a 1ª pintura na medida de `tools/bench/medir_janelas.py`). Oráculo: o resultado depois do cálculo
adiado é o mesmo da calculadora criada fora do menu, que calcula na hora como antes."""
from PySide6.QtWidgets import QWidget

from estructo_ui.janelas import calculo_ao_abrir as ca


class _Falsa(QWidget):
    def __init__(self):
        super().__init__()
        self.feitos = 0
        ca.calcular_ao_abrir(self)

    def calcular(self):
        self.feitos += 1


def test_fora_do_menu_calcula_na_hora(qtbot):
    j = _Falsa()
    qtbot.addWidget(j)
    assert j.feitos == 1


def test_pelo_menu_calcula_depois_de_aparecer(qtbot):
    with ca.adiado():
        j = _Falsa()
    qtbot.addWidget(j)
    assert j.feitos == 0
    j.show()
    qtbot.waitUntil(lambda: j.feitos == 1, timeout=5000)


def test_calculadora_de_laje_pelo_menu_da_o_mesmo_resultado(qtbot):
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    from estructo_ui.principal import processamento as pp
    direta = CalculadoraLaje()
    qtbot.addWidget(direta)
    pelo_menu = pp._adiada(lambda: CalculadoraLaje())
    qtbot.addWidget(pelo_menu)
    pelo_menu.show()
    qtbot.waitUntil(lambda: getattr(pelo_menu, "resultado", None) is not None, timeout=30000)
    import re

    def texto(x):       # sem os endereços e ids de objeto do Python
        return re.sub(r" at 0x[0-9a-f]+|\b1[34][0-9]{13}\b|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\bB[0-9a-f]{12}\b", "#", repr(x))
    assert texto(pelo_menu.resultado.dimensionamento) == texto(direta.resultado.dimensionamento)
    assert texto(pelo_menu.resultado.painel) == texto(direta.resultado.painel)
