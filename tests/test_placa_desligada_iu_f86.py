"""IU.F86 (14/12/2026, Eng. Rodrigo: «desenhar pela placa não foi muito bom, muitos problemas têm ocorrido depois disso»):
a planta pela placa de vídeo volta a ficar desligada por padrão; só liga com ESTRUCTO_PLANTA_PLACA=1."""
from estructo_ui.desenho2d import placa


def test_placa_desligada_sem_a_variavel(monkeypatch):
    monkeypatch.delenv("ESTRUCTO_PLANTA_PLACA", raising=False)
    assert placa.ligada() is False


def test_placa_so_liga_com_1(monkeypatch):
    for valor, esperado in (("1", True), (" 1 ", True), ("0", False), ("", False), ("sim", False)):
        monkeypatch.setenv("ESTRUCTO_PLANTA_PLACA", valor)
        assert placa.ligada() is esperado, valor
