"""T.1b (D-411, D-523): na planta, o trecho de viga com seção própria sai com a largura dele e com a seção escrita
sobre ele, sem o nome («14/35»), como na forma do TQS (V2 do Tipo do Mod-Padrão: 14/50 e, depois do P5, 14/35)."""
import pytest

from estructo import planta as pl
from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import Viga


def test_trecho_com_secao_propria():
    v = Viga("V2", b=0.14, h=0.50, pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0)],
             secoes_trecho=[{"trecho": 1, "b": 0.20, "h": 0.35}])
    pav = Pavimento("Tipo", 3.0, 3.0, "Tipo", vigas=[v])
    e = Edificio("T", pavimentos=[pav])
    (f,) = [x for x in pl.figuras_da_planta(e, pav.id) if x.tipo == "Viga"]
    assert f.rotulo == "V2 14/50"
    (pos, ang, anc, texto, desnivel, abaixo), = f.dimensoes_trecho
    assert not abaixo
    assert desnivel is None
    assert texto == "20/35" and ang == pytest.approx(0.0) and anc == "inicio"
    # no meio do trecho (4,50 m) mais a folga do título, sobre a face de cima (y = b/2 = 0,10)
    assert pos[0] == pytest.approx(4.5, abs=0.3) and pos[1] == pytest.approx(0.10)
    # contorno: faces em y = ±0,07 (14 cm) no trecho 0 e ±0,10 (20 cm) no trecho 1 (eixo centrado)
    ys = {round(y, 6) for contorno in f.contornos for _x, y in contorno}
    assert {0.07, -0.07, 0.10, -0.10} <= ys


def test_sem_secao_de_trecho_nada_muda():
    v = Viga("V1", b=0.14, h=0.35, pontos=[(0.0, 0.0), (3.0, 0.0)])
    pav = Pavimento("Tipo", 3.0, 3.0, "Tipo", vigas=[v])
    (f,) = [x for x in pl.figuras_da_planta(Edificio("T", pavimentos=[pav]), pav.id) if x.tipo == "Viga"]
    assert f.dimensoes_trecho == ()
