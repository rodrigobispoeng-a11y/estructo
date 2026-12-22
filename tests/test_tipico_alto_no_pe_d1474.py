"""D-1474 (10/12/2026, obra real): o detalhe típico mais alto que a reserva do pé sobe a partir dela, na largura dela,
sem entrar na planta; o que cabe na reserva fica onde ficava."""
from types import SimpleNamespace as NS

from estructo.desenho import folha as fl
from estructo.modelo.pranchas import CriteriosPranchas


def _montar(monkeypatch, planta_y0):
    papel = NS(moldura=(25.0, 10.0, 831.0, 584.0), carimbo=(656.0, 10.0, 831.0, 200.0), reservas={"detalhes_tipicos": (25.0, 10.0, 438.7, 110.0)})
    monkeypatch.setattr(fl, "papel_da_folha", lambda folha, c: papel)
    monkeypatch.setattr(fl, "caixa_da_relacao", lambda *a: None)
    vista = NS(documento_id="planta")
    monkeypatch.setattr(fl, "vistas_da_folha", lambda ed, fid: [vista])
    monkeypatch.setattr(fl, "caixa_no_papel", lambda v, d: (35.0, planta_y0, 600.0, 574.0))
    return NS(documentos=[NS(id="planta")]), NS(id="f")


def test_alto_sobe_a_partir_da_reserva(monkeypatch):
    ed, folha = _montar(monkeypatch, 199.0)
    c = CriteriosPranchas()
    x, y = fl.lugar_no_pe(ed, folha, 125.0, 106.0, c)       # o DET-ARRANQUE-BROCA da biblioteca padrão, 1:50
    assert x + 125.0 <= 438.7 and 110.0 < y + 106.0 <= 199.0 - c.espacamento_vertical + 1e-9


def test_baixo_continua_na_reserva(monkeypatch):
    ed, folha = _montar(monkeypatch, 199.0)
    c = CriteriosPranchas()
    x, y = fl.lugar_no_pe(ed, folha, 125.0, 90.0, c)
    assert y + 90.0 <= 110.0 + 1e-9


def test_sem_lugar_nem_acima(monkeypatch):
    ed, folha = _montar(monkeypatch, 130.0)
    c = CriteriosPranchas()
    pos = fl.lugar_no_pe(ed, folha, 125.0, 106.0, c)
    assert pos is None or pos[0] >= 438.7
