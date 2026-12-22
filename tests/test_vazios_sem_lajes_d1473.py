"""D-1473 (10/12/2026, obra real × entrega): na folha de fôrmas, o pavimento sem nenhuma laje não leva X nos painéis;
com uma laje, os painéis sem laje continuam com X, como na tela."""
from estructo import planta as pl

ANEL = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0), (0.0, 0.0))
OUTRO = ((4.0, 0.0), (8.0, 0.0), (8.0, 3.0), (4.0, 3.0))


def _figs(*lajes):
    vigas = [pl.Figura("v1", "Viga", "V1", (), camada="ativo", eixo=ANEL),
             pl.Figura("v2", "Viga", "V2", (), camada="ativo", eixo=((4.0, 0.0), (8.0, 0.0), (8.0, 3.0), (4.0, 3.0)))]
    return vigas + [pl.Figura(f"l{k}", "Laje", "L", (c,), camada="ativo") for k, c in enumerate(lajes)]


def test_sem_laje_sem_x_na_folha():
    assert pl.vazios(_figs()) and pl.vazios_da_plotagem(_figs()) == []


def test_com_uma_laje_os_outros_paineis_tem_x():
    figs = _figs(OUTRO)
    assert pl.vazios_da_plotagem(figs) == pl.vazios(figs) and len(pl.vazios(figs)) == 1
