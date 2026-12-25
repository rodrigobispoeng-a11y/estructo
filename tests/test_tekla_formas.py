"""Ponte com o Tekla (TK.3): sapatas, escadas, muros e tubulões como placas cortadas por planos.

Oráculos: o volume das placas, medido por varredura independente (a peça é a interseção de semiespaços com o contorno), contra as fórmulas
de cada forma; e a posição das faces."""
import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo.muros import Muro
from estructo.tekla import malhas
from estructo.tekla.casar import casar
from estructo.tekla.enviar import LIMITE_ID, edificio_para_tekla
from estructo.tekla.marca import iguais, marca
from estructo.tekla.receber import ler_modelo
from tekla_de_mentira import leitura


def _ret(a, b):
    return [(-a / 2, -b / 2), (a / 2, -b / 2), (a / 2, b / 2), (-a / 2, b / 2)]


def _edificio(**listas):
    pav = Pavimento("Fundação", cota=0.0, pe_direito=3.0)
    for nome, itens in listas.items():
        setattr(pav, nome, itens)
    return Edificio(nome="OBRA-1", pavimentos=[pav])


def _volume(d, passos=60):
    """m³ da peça enviada, somando as linhas na direção da espessura: contorno menos furos, entre os planos."""
    c = np.array(d["contorno"]) / 1000.0
    n = sum(np.cross(p - c[0], q - c[0]) for p, q in zip(c, np.roll(c, -1, axis=0)))
    n = n / np.linalg.norm(n)
    x = (c[1] - c[0]) / np.linalg.norm(c[1] - c[0])
    y = np.cross(n, x)

    def no_plano(pontos):
        w = np.array(pontos) - c[0]
        return np.column_stack([w @ x, w @ y])
    area = Polygon(no_plano(c), [no_plano(np.array(f["contorno"]) / 1000.0) for f in d["cortes"]])
    h = float(d["perfil"]) / 1000.0
    if not d.get("planos"):
        return area.area * h
    x0, y0, x1, y1 = area.bounds
    dx, dy = (x1 - x0) / passos, (y1 - y0) / passos
    soma = 0.0
    for i in range(passos):
        for j in range(passos):
            u, v = x0 + (i + 0.5) * dx, y0 + (j + 0.5) * dy
            if not area.covers(Point(u, v)):
                continue
            q, a, b = c[0] + u * x + v * y, -h / 2, h / 2
            for o, m in d["planos"]:
                f, g = (np.array(o) / 1000.0 - q) @ np.array(m), n @ np.array(m)
                a, b = (a, min(b, f / g)) if g > 0 else (max(a, f / g), b)
            soma += max(b - a, 0.0) * dx * dy
    return soma


def test_sapata_chanfrada():
    s = el.Sapata("S1", contorno=_ret(2.0, 1.6), altura=0.60, altura_borda=0.20, plataforma_solta=(-0.2, 0.2, -0.3, 0.3), angulo=0.3, origem=(1, 2))
    (d,) = edificio_para_tekla(_edificio(sapatas=[s]))["pecas"]
    assert (d["classe"], d["perfil"], len(d["contorno"]), len(d["planos"]), d["tipo"]) == ("ContourPlate", "600", 4, 4, "Sapata")
    # base + tronco: h/6·(A1 + 4Am + A2), exato para as faces planas
    tronco = 0.40 / 6 * (2.0 * 1.6 + 4 * 1.2 * 1.1 + 0.4 * 0.6)
    assert _volume(d, 160) == pytest.approx(2.0 * 1.6 * 0.20 + tronco, rel=0.003)
    assert {q[2] for q in d["contorno"]} == {-300.0}


def test_sapata_reta_e_viga_alavanca():
    s1 = el.Sapata("S1", id="S1", contorno=_ret(1.0, 1.0), altura=0.5, altura_borda=0.5)
    s2 = el.Sapata("S2", id="S2", contorno=_ret(1.2, 1.2), altura=0.5, altura_borda=0.5, origem=(4.0, 0.0))
    e = _edificio(sapatas=[s1, s2], vigas_alavanca=[el.VigaAlavanca("VA1", sapata_divisa="S1", equilibrio="S2", b=0.25, h=0.60)])
    pecas = {d["nome"]: d for d in edificio_para_tekla(e)["pecas"]}
    assert pecas["S1"]["planos"] == [] and _volume(pecas["S1"]) == pytest.approx(0.5)
    assert pecas["VA1"]["classe"] == "Viga" and pecas["VA1"]["perfil"] == "600*250"


def test_escada_lisa_e_um_perfil_na_largura():
    esc = el.Escada("E1", pontos=[(0.0, 0.0), (2.8, 0.0)], largura=1.20, espessura=0.12, espelho=0.175, piso=0.28, desnivel_inicio=0.0, desnivel_fim=-1.75)
    (d,) = edificio_para_tekla(_edificio(escadas=[esc]))["pecas"]
    assert (d["perfil"], d["planos"], d["cortes"]) == ("1200", [], [])
    from estructo.modelo.escadas import volume
    assert _volume(d) == pytest.approx(volume(esc), rel=0.001)
    assert {q[1] for q in d["contorno"]} == {0.0}


@pytest.mark.parametrize("tipo", ("Plissada", "Espinha de peixe", "Balanço", "Em L", "Em U"))
def test_as_outras_escadas_vao_com_o_volume_delas(tipo):
    esc = el.Escada("E1", id="E1", tipo=tipo, pontos=[(0.0, 0.0), (4.2, 0.0)], desnivel_inicio=2.8)
    e = _edificio(escadas=[esc])
    envio = edificio_para_tekla(e)
    assert not envio["avisos"]
    assert sum(_volume(d, 120) for d in envio["pecas"]) == pytest.approx(sum(p.volume for p in solidos_do_edificio(e)["E1"]), rel=0.01)


def test_muro_em_L_vai_em_dois_trechos_com_esquadria():
    m = Muro("M1", pontos=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0)], altura=3.0, espessura_topo=0.20, espessura_base=0.30, altura_base=0.30, largura_base=2.0)
    from estructo.modelo.muros import volume
    pecas = edificio_para_tekla(_edificio(muros=[m]))["pecas"]
    assert [len(d["planos"]) for d in pecas] == [1, 1]
    assert sum(_volume(d, 200) for d in pecas) == pytest.approx(volume(m), rel=0.005)


def test_tubulao_com_base_alargada():
    t = el.Tubulao("T1", fuste=0.9, base=1.8, comprimento=6.0, altura_base=1.0, rodape=0.2)
    rodape, cone, fuste = edificio_para_tekla(_edificio(tubuloes=[t]))["pecas"]
    assert (rodape["perfil"], fuste["perfil"]) == ("D1800", "D900")
    assert (rodape["inicio"][2], rodape["fim"][2], fuste["inicio"][2], fuste["fim"][2]) == (-6000.0, -5800.0, -5000.0, 0.0)
    assert _volume(cone, 200) == pytest.approx(math.pi * 0.8 / 3 * (0.9 ** 2 + 0.9 * 0.45 + 0.45 ** 2), rel=0.01)


def test_helicoidal_fica_fora_e_e_dita():
    esc = el.Escada("E1", tipo="Helicoidal", pontos=[(0.0, 0.0), (1.0, 0.0)], desnivel_inicio=2.8)
    envio = edificio_para_tekla(_edificio(escadas=[esc]))
    assert not envio["pecas"] and "Escada (1)" in envio["avisos"][0]


def test_forma_que_nao_e_placa():
    # dois cubos em L no espaço: nenhuma direção serve a todas as faces
    v, t = [], []
    for o in ((0, 0, 0), (1, 1, 1)):
        k = len(v)
        v += [(o[0] + a, o[1] + b, o[2] + c) for c in (0, 1) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
        t += [tuple(k + i for i in q) for q in ((0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6),
                                               (3, 0, 4), (3, 4, 7))]
    assert malhas.como_placa(v[:8], t[:12]) and not malhas.como_placa(v, t)


def _varios():
    # os ids do programa têm 36 caracteres; com o do pavimento e o nome da parte, passam do que cabe numa propriedade do Tekla
    m = Muro("M1", pontos=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0)])
    esc = el.Escada("E1", tipo="Plissada", pontos=[(10.0, 0.0), (12.8, 0.0)], desnivel_inicio=1.75)
    s = el.Sapata("S1", contorno=_ret(2.0, 1.6), origem=(20.0, 0.0), plataforma_solta=(-0.2, 0.2, -0.3, 0.3))
    v = el.Viga("V1", pontos=[(0.0, 10.0), (5.0, 10.0)], b=0.2, h=0.5)
    return _edificio(muros=[m], escadas=[esc], sapatas=[s], vigas=[v])


def test_identificacao_cabe_na_propriedade_do_tekla():
    pecas = edificio_para_tekla(_varios())["pecas"]
    ids = [d["id"] for d in pecas]
    assert len(set(ids)) == len(ids) and max(map(len, ids)) <= LIMITE_ID
    assert all(len(b) < 80 for d in pecas for b in d["base"])


def test_segundo_envio_atualiza_e_a_mudanca_no_tekla_e_vista():
    e = _varios()
    envio = edificio_para_tekla(e)
    lido = leitura(envio)
    assert all(iguais(marca(p), p["base"]) for p in lido["pecas"])
    pronto = casar(envio, envio, lido)
    assert len(pronto["pecas"]) == len(envio["pecas"]) and not pronto["manter"]
    degrau = next(p for p in lido["pecas"] if p["tipo"] == "Escada")
    for q in degrau["contorno"]:
        q["p"][2] += 50.0
    assert casar(envio, envio, lido)["manter"] == [degrau["id"]]


def test_mesmo_edificio_com_outros_ids_nao_dobra():
    envio, outro = edificio_para_tekla(_varios()), edificio_para_tekla(_varios())
    pronto = casar(outro, outro, leitura(envio))
    guids = [d.get("guid") for d in pronto["pecas"]]
    assert all(guids) and len(set(guids)) == len(guids)


def test_na_volta_ficam_no_tekla_e_sao_contadas():
    r = ler_modelo(leitura(edificio_para_tekla(_varios())))
    assert len(r.e.pavimentos[0].sapatas) == 1 and r.fora["muros, paredes, escadas e consolos"] > 2 and not r.lajes
