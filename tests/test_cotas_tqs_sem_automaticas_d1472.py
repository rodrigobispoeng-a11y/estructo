"""D-1472 (10/12/2026, obra real × entrega): planta que já tem cotas (as do TQS ou lançadas à mão) não recebe
nenhuma cota automática ao gerar a folha de fôrmas; sem cotas, recebe todas."""
from types import SimpleNamespace as NS

from estructo.desenho import cotagem_automatica as ca
from estructo.desenho import gerar_folhas as gf


def test_com_cotas_do_tqs_nenhuma_automatica(monkeypatch):
    chamadas = []
    monkeypatch.setattr(ca, "cotar", lambda *a, **k: chamadas.append(a))
    ed = NS(cotagens=[])
    pav = NS(id="p1", desenhos=[NS(tipo="Cota", cota_auto=False)])
    difs = []
    assert gf._cotar_planta(ed, pav, 50, difs) is False
    assert chamadas == [] and difs == []


def test_sem_cotas_todas_as_especies(monkeypatch):
    pedidas = []

    class Parou(Exception):
        pass

    def cotar(edificio, ids, mpm, especies):
        pedidas.append(especies)
        raise Parou
    monkeypatch.setattr(ca, "cotar", cotar)
    ed = NS(cotagens=[])
    pav = NS(id="p1", desenhos=[NS(tipo="Texto", cota_auto=False)])
    try:
        gf._cotar_planta(ed, pav, 50, [])
    except Parou:
        pass
    assert pedidas == [ca.ESPECIES]
