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


def em_z(meio, graus=90.0, **parametros):
    from estructo.modelo import barras_metalicas as bm
    a = math.radians(graus)
    fim = (3.0 + meio * math.cos(a), meio * math.sin(a), 3.0)
    pontos = [(0.0, 0.0, 3.0), (3.0, 0.0, 3.0), fim, (fim[0] + 3.0, fim[1], 3.0)]
    p, e = reta._com_viga()
    vigas = [bm.BarraMetalica(f"Z{k}", inicio=x, fim=y, perfil="W 250 × 73,0", funcao="Viga") for k, (x, y) in enumerate(zip(pontos, pontos[1:]))]
    e.barras_metalicas += vigas
    return p, e, _por(e, cj.GUARDA_CORPO, base=[b.id for b in vigas], **parametros)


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


def test_com_montante_soldado_os_suportes_do_corrimao_nao_se_encontram_no_canto():
    e, _c = em_u(fixacao=cj.EM_CIMA, ponta=0.05)
    assert [n for t, n in casos(e) if t == cf.CHOQUE or any(".CS" in x or ".CU" in x for x in n)] == []


@pytest.mark.parametrize("meio, leva", [(0.45, [0.45]), (2.0, [0.7975] * 3)])
def test_o_montante_leva_o_corrimao_ate_o_canto(meio, leva):
    """Três vigas em Z, a 90°, com W 250 × 73,0 (mesa de 254, placa de 250 × 150): o montante fica a 75 + 125 + 2,5 = 202,5 mm do canto. No pano de 45 cm só cabe o do meio, que
    leva os 45 cm inteiros. No de 2 m ficam três, a cada (2 − 2 × 0,2025) / 2 = 0,7975 m; o da ponta leva meio vão para cada lado, que passa dos 0,2025."""
    from estructo.cargas.forca_no_corrimao import montantes
    from estructo.modelo.ligacoes_modelo import dos_perfis
    _p, e, c = em_z(meio)
    achados = [m.leva for m in montantes(e, c, {b.id: b for b in e.barras_metalicas}, dos_perfis(e)).lista if m.chave.startswith("2.")]
    assert achados == pytest.approx(leva, abs=1e-4)


def test_virada_fechada_o_da_ponta_leva_mais_que_meio_vao():
    """Z com virada de 120° e placa de 250 × 150: o montante a 75 + 125·tan 60° + 2,5 = 294 mm do canto. Com um a cada 50 cm no máximo, em 2 m os vãos têm (2 − 0,588) / 3 = 0,4707 m:
    o da ponta leva 0,2353 para dentro e 0,2940 até o canto."""
    from estructo.cargas.forca_no_corrimao import montantes
    from estructo.modelo.ligacoes_modelo import dos_perfis
    _p, e, c = em_z(2.0, graus=120.0, vao_poste=0.5)
    achados = [m.leva for m in montantes(e, c, {b.id: b for b in e.barras_metalicas}, dos_perfis(e)).lista if m.chave.startswith("2.")]
    assert achados == pytest.approx([0.5293, 0.4707, 0.4707, 0.5293], abs=2e-4)


def test_viga_estreita_guarda_o_chumbador_no_lugar_minimo():
    """Montante de 50, rodapé de 6,35 e 1/2": 25 + 6,35 + 22 = 53,4, ou seja 54 mm. Na viga de 15 cm a placa de 160 não cabe, e ele fica nos 50 de antes, com a placa de 150."""
    from estructo.modelo.macros_guarda_corpo import CHUMBADOR_RENTE, _ao_chumbador, medidas_da_placa
    v = {**cj.conferir(cj.GUARDA_CORPO, {}), "t_rodape": 6.35, "diametro": '1/2"', "montante": "TQ 50 × 3,00"}
    assert (_ao_chumbador(v), medidas_da_placa(v, "")[2]) == (54.0, 160.0)
    v[CHUMBADOR_RENTE] = True
    assert (_ao_chumbador(v), medidas_da_placa(v, "")[2]) == (50.0, 150.0)


@pytest.mark.parametrize("sobra", [0.06, -0.06])
def test_a_mesa_recortada_fica_no_lugar_quando_o_canto_anda(sobra):
    """O recorte da mesa (AS.6j) se mede da ponta da viga. O começo do segundo pano vai ao cruzamento das linhas, e o recorte continua no mesmo ponto do espaço: de y = 1,00 a 1,20 m."""
    from estructo.modelo import macros_guarda_corpo as gc

    def apoio(a, b, **mais):
        return gc.Apoio("", np.array(a, float), np.array(b, float), 0.1, 0.1, "W 200 × 15,0", 0.1, **mais)
    um = apoio((0, 0, 0), (3, 0, 0))
    outro = apoio((3, sobra, 0), (3, 4, 0), sem_mesa=((1.0 - sobra, 1.2 - sobra),))
    grupos = [[um], [outro]]
    gc._fechar_cantos(grupos, False)
    novo = grupos[1][0]
    assert novo.a == pytest.approx((3, 0, 0))
    assert [novo.a[1] + x for x in novo.sem_mesa[0]] == pytest.approx([1.0, 1.2])
