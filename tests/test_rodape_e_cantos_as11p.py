"""AS.11p: o guarda-corpo sem choques nos cantos em planta, no joelho da escada e na viga de concreto.

As medidas esperadas são contas à mão, em mm."""
import math

import numpy as np
import pytest
import test_escada_com_giro_as11 as giro
import test_escada_helicoidal_piso_as10d as concreto
import test_escada_metalica_as5 as reta
from test_macros_metalicas_met20d import _por

from estructo.aco import conferencia_modelo as cf
from estructo.modelo import conjuntos_metalicos as cj

# na escada em L, só os três primeiros: a VE fica na saída do segundo lance, e a V2 está 28 mm fora da linha da 2.LD1
FORA = ("1.LD1", "VD", "V2", "VE", "2.LD1")


def casos(e) -> list:
    return [(c.tipo, c.nomes) for c in cf.conferir(e) if c.tipo != cf.SEM_LIGACAO]


def em_u(forma=cj.EM_U, **parametros):
    _p, e = giro._mezanino()
    c = giro._escada(e, forma, cj.VIRA_A_ESQUERDA)
    return e, _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in (FORA if forma == cj.EM_U else FORA[:3])], **parametros)


def na_reta(**parametros):
    _p, e = reta._com_viga()
    c = reta._escada(e, linha=cj.NA_ESQUERDA)
    return e, _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], **parametros)


def no_concreto(quantas=4, **parametros):
    _p, e = concreto._predio()
    return e, _por(e, cj.GUARDA_CORPO, base=[x.id for x in e.pavimentos[-1].vigas[:quantas]], **parametros)


def barra(e, nome):
    return next(b for b in e.barras_metalicas if b.nome == nome)


@pytest.mark.parametrize("caso", [lambda: em_u(), lambda: em_u(t_placa=19.0, vao_escada=0.5), lambda: em_u(cj.EM_L), lambda: na_reta(), lambda: na_reta(t_placa=19.0, rodape=150.0),
                                  lambda: no_concreto(), lambda: no_concreto(2, lado="À direita"), lambda: no_concreto(t_placa=25.0, desvio=0.02)],
                         ids=["U", "U placa 19", "L", "reta", "reta placa 19", "concreto", "concreto em L", "concreto com desvio"])
def test_nada_se_choca(caso):
    assert casos(caso()[0]) == []


def test_os_tubos_se_encontram_no_canto_mesmo_com_a_viga_passando_dele():
    """A viga V2 do patamar passa 33 mm do eixo da lateral. O corrimão e o mais baixo de um lado acabam onde começam os do outro, nas linhas dos dois."""
    e, _c = em_u()
    for tubo in ("CM.2", "CI.3"):
        um, outro = barra(e, f"GC1-1.{tubo}"), barra(e, f"GC1-2.{tubo[:2]}")
        assert math.dist(um.fim, outro.inicio) == pytest.approx(0.0, abs=1e-6)
        assert um.fim[0] == pytest.approx(um.inicio[0]) and outro.inicio[1] == pytest.approx(outro.fim[1])           # cada um na sua linha
    assert barra(e, "GC1-1.CM.2").fim[1] == pytest.approx(-3.79448, abs=1e-5)                                         # o eixo da V2


def test_na_viga_de_concreto_a_chave_gira_entre_o_rodape_e_o_chumbador():
    """Montante de 50, rodapé de 4,75 rente a ele e chave de 22 mm: o chumbador a 25 + 4,75 + 22 = 51,75, ou seja 52 mm do meio. A placa segue com 150."""
    e, c = no_concreto(2)
    por_nome = {x.nome: x for x in e.chapas_metalicas}
    placa = por_nome["GC1.1.PL2"]
    assert np.ptp(1000 * np.array(placa.contorno), axis=0) == pytest.approx([150.0, 150.0])
    [grupo] = [x for x in e.parafusos_metalicos if x.nome == "GC1.1.PM2"]
    ys = sorted({round(1000 * (q[1] - barra(e, "GC1-1.M2").inicio[1]), 1) for q in grupo.lugares})
    assert ys == [-52.0, 52.0]


def test_no_canto_as_placas_dos_dois_lados_nao_se_encontram():
    """Placas de 150 × 150: o montante fica a 75 + 75 + 2,5 = 152,5 mm do cruzamento dos eixos das vigas, e não a 100 da face de fora."""
    e, _c = no_concreto(2)
    n = max(int(b.nome.rpartition("M")[2]) for b in e.barras_metalicas if b.nome.startswith("GC1-1.M"))
    um, outro = (np.array(barra(e, q).inicio[:2]) for q in (f"GC1-1.M{n}", "GC1-2.M1"))
    assert np.abs(1000 * (um - outro)) == pytest.approx([152.5, 152.5], abs=0.1)


def test_no_joelho_o_rodape_comeca_acima_da_longarina_do_patamar():
    """A longarina U 12\" do patamar tem o eixo em 2962,5 e a face de cima em 2962,5 + 152,4 = 3114,9: o rodapé do lance de cima começa 10 mm acima dela."""
    e, _c = na_reta()
    c = next(x for x in e.chapas_metalicas if x.nome == "GC1.RD3")
    embaixo = min(z for _x, _y, z in (np.array(c.origem) + a * np.array(c.u) + b * np.array(c.v) for a, b in c.contorno))
    assert 1000 * embaixo == pytest.approx(3124.9, abs=0.2)
