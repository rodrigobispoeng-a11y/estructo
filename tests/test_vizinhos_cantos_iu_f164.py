"""IU.F164 (24/12/2026): o recorte do 3D se atualiza quando a edição só mexe com o canto fechado de duas vigas.

`fechar_cantos` estica as vigas até a face de fora do canto em L, e os vizinhos a refazer eram procurados pela viga
sem esticar: apagar um pilar que só tocava o canto deixava o recorte antigo até reabrir a obra.

Oráculos: a área do canto contada à mão e, em toda edição, a cena aberta de novo (`Cena3D.carregar`) no estado do
edifício depois dela."""
from __future__ import annotations

import random

import pytest

from estructo.cena3d import Cena3D
from estructo.geometria import encontros as en
from estructo.geometria import poligonos as pg
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo.elementos import Laje, Pilar, Viga, sincronizar_lances


@pytest.fixture(params=["nucleo", "python"], autouse=True)
def recorte(request, monkeypatch):
    if request.param == "python":
        monkeypatch.setattr(en, "RECORTE_NO_NUCLEO", False)


def _pilar(e, nome, x, y, lado=0.30):
    p = Pilar(nome, x=x, y=y, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=e.pavimentos[1].id)
    el.converter_pilar_antigo(e, p)
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b = lc.h = lado
    e.pilares.append(p)
    return p


def _edificio(repeticoes=2):
    """V1 e V2 (20 × 50) em L no (0, 0): o canto fechado é o quadrado de 10 × 10 cm de (−0,1; −0,1) a (0; 0)."""
    tipo = Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=repeticoes)
    e = Edificio("T", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), tipo,
                                                 Pavimento("Cobertura", 3.0 + 3.0 * repeticoes, 3.0, "Cobertura")])
    tipo.vigas += [Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]),
                   Viga("V2", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.0, 5.0)])]
    return e


def _abrir(e):
    cena = Cena3D()
    cena.carregar(e)
    return cena


def _executar(e, cena, dif):
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert _formas(cena) == _formas(_abrir(e))


def _formas(cena):
    """Cada prisma exibido pelo desenho dele: o elemento que volta no desfazer entra no fim da ordem da cena, e o
    Clipper pode começar o mesmo polígono noutro vértice."""
    def anel(a):
        k = a.index(min(a))
        return a[k:] + a[:k]
    return sorted((p.elemento_id, p.ocorrencia, p.z0, p.z1, anel(p.contorno), sorted(map(anel, p.furos)))
                  for p in cena.exibidos.values())


def _area(cena, ident):
    prismas = [p for p in cena.exibidos.values() if p.elemento_id == ident]
    andares = {p.ocorrencia for p in prismas}
    return sum(pg.area(p.contorno) - sum(map(pg.area, p.furos)) for p in prismas) / len(andares)


def test_apagar_pilar_que_so_toca_o_canto_e_desfazer():
    e = _edificio()
    # face do pilar em −0,05: cobre 5 × 5 cm do canto e não toca nenhuma das vigas sem esticar
    pilar = _pilar(e, "P1", -0.20, -0.20)
    cena = _abrir(e)
    v1, v2 = (v.id for v in e.pavimentos[1].vigas)
    # V1 com o canto: 5,1 × 0,2 = 1,02 m²; a V2 para na face da V1: 4,9 × 0,2 = 0,98 m²
    assert _area(cena, v1) == pytest.approx(1.02 - 0.05 * 0.05, abs=1e-6)
    dif = cm.apagar(e, [pilar.id])
    _executar(e, cena, dif)
    assert _area(cena, v1) == pytest.approx(1.02, abs=1e-6)
    assert _area(cena, v2) == pytest.approx(0.98, abs=1e-6)
    _executar(e, cena, dif.inversa())
    assert _area(cena, v1) == pytest.approx(1.02 - 0.05 * 0.05, abs=1e-6)


def test_mover_pilar_para_o_canto_e_para_longe():
    e = _edificio()
    pilar = _pilar(e, "P1", -2.0, -2.0)
    cena = _abrir(e)
    _executar(e, cena, cm.mover(e, [pilar.id], 1.8, 1.8))
    _executar(e, cena, cm.mover(e, [pilar.id], -1.8, -1.8))


def test_apagar_viga_desfaz_o_canto_da_outra_e_o_terceiro_se_atualiza():
    """Sem a V2 a V1 volta à ponta dela; a laje de fora, que só tocava o canto da V1, perde o recorte."""
    e = _edificio()
    e.pavimentos[1].lajes.append(Laje("L1", espessura=0.12, contorno=[(-3.0, -3.0), (-0.05, -3.0), (-0.05, -0.05),
                                                                      (-3.0, -0.05)]))
    cena = _abrir(e)
    laje = e.pavimentos[1].lajes[0].id
    assert _area(cena, laje) == pytest.approx(2.95 * 2.95 - 0.05 * 0.05, abs=1e-6)
    dif = cm.apagar(e, [e.pavimentos[1].vigas[1].id])
    _executar(e, cena, dif)
    assert _area(cena, laje) == pytest.approx(2.95 * 2.95, abs=1e-6)
    _executar(e, cena, dif.inversa())


def test_montagem_noutra_linha_ja_traz_os_vizinhos():
    e = _edificio()
    pilar = _pilar(e, "P1", -0.20, -0.20)
    cena = Cena3D()
    cena.recorte_em_segundo_plano = True
    cena.carregar(e)
    cena.iniciar_recorte()
    cena.concluir_recorte(esperar=True)
    assert cena._cantos is not None and cena._indice_vizinhos is not None
    _executar(e, cena, cm.apagar(e, [pilar.id]))


@pytest.mark.parametrize("semente", range(20))
def test_edicoes_sorteadas_iguais_a_abrir_de_novo(semente):
    """Vigas em malha com cantos, polilinhas e oblíquas, pilares e lajes perto dos cantos: executar e desfazer."""
    rnd = random.Random(164 + semente)
    e = _edificio()
    tipo = e.pavimentos[1]
    for k in range(10):
        x, y = 1.5 * rnd.randint(0, 4), 1.5 * rnd.randint(0, 4)
        fim = rnd.choice([(x + 1.5, y), (x, y + 1.5), (x + 1.5, y + 1.5)])
        pontos = [(x, y), fim] + ([(fim[0], fim[1] + 1.5)] if rnd.random() < 0.3 else [])
        tipo.vigas.append(Viga(f"V{k + 3}", b=rnd.choice((0.14, 0.20, 0.40)), h=rnd.choice((0.40, 0.50)), pontos=pontos))
    for k in range(6):
        _pilar(e, f"P{k + 1}", 1.5 * rnd.randint(0, 5) + rnd.uniform(-0.3, 0.3),
               1.5 * rnd.randint(0, 5) + rnd.uniform(-0.3, 0.3), 0.20)
    for k in range(3):
        x, y = 1.5 * rnd.randint(-1, 4) + 0.05, 1.5 * rnd.randint(-1, 4) + 0.05
        tipo.lajes.append(Laje(f"L{k + 1}", espessura=0.12,
                               contorno=[(x, y), (x + 1.4, y), (x + 1.4, y + 1.4), (x, y + 1.4)]))
    cena = _abrir(e)
    for _ in range(12):
        alvo = rnd.choice([*tipo.vigas, *e.pilares, *tipo.lajes])
        dif = (cm.apagar(e, [alvo.id]) if alvo in tipo.lajes or rnd.random() < 0.4       # laje não se move sozinha
               else cm.mover(e, [alvo.id], rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3)))
        _executar(e, cena, dif)
        if rnd.random() < 0.6:
            _executar(e, cena, dif.inversa())
