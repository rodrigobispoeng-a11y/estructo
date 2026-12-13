"""M3 (13/12/2026, grip e mover a 100 ms): os atalhos das contas do comando dão o mesmo que as contas antigas.

- `pg.ponto_no_poligono_preparado` × `pg.ponto_no_poligono` em pontos sorteados, nos lados e nos vértices;
- `_linha_sobre_a_laje` guardada pelo valor × a mesma conta sem a memória (oráculo: o laço antigo, copiado aqui);
- o `deepcopy` próprio dos vazios, das vigotas e das cargas lineares × o `deepcopy` genérico do Python;
- as figuras das cubetas guardadas quando só o contorno da laje muda × refeitas do zero."""
import copy
import random

from estructo.geometria import poligonos as pg
from estructo.modelo import elementos as el
from estructo.modelo.elementos import (CargaLinearLaje, Laje, NervuraLaje, VazioLaje, VigotasJustapostas)
import estructo.planta as pl


def _poligono(rnd):
    n = rnd.randrange(3, 9)
    return [(rnd.uniform(-5, 5), rnd.uniform(-5, 5)) for _ in range(n)]


def test_ponto_no_poligono_preparado_igual():
    rnd = random.Random(7)
    for _ in range(300):
        pol = _poligono(rnd) if rnd.random() < .7 else [(0, 0), (4, 0), (4, 3), (0, 3)]
        prep = pg.preparar_poligono(pol)
        pontos = [(rnd.uniform(-6, 6), rnd.uniform(-6, 6)) for _ in range(40)] + list(pol)
        pontos += [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(pol, pol[1:] + pol[:1])]
        pontos += [(p[0] + 1e-7, p[1]) for p in pol] + [(p[0] + 3e-6, p[1]) for p in pol]
        for p in pontos:
            assert pg.ponto_no_poligono_preparado(p, prep) == pg.ponto_no_poligono(p, pol)


def _linha_antiga(pontos, contorno, furos, divisoes=32):
    """O laço de `_linha_sobre_a_laje` antes do M3 (oráculo)."""
    furos = list(zip(furos, [pg.caixa_do_poligono(f) for f in furos]))
    for (xa, ya), (xb, yb) in zip(pontos, pontos[1:]):
        for k in range(divisoes + 1):
            t = k / divisoes
            q = (xa + t * (xb - xa), ya + t * (yb - ya))
            if pg.ponto_no_poligono(q, contorno) == pg.FORA:
                return False
            if any(pg.ponto_no_poligono(q, f) == pg.DENTRO for f, cx in furos if not pg.fora_da_caixa(q, cx)):
                return False
    return True


def test_linha_sobre_a_laje_guardada_igual_a_conta():
    rnd = random.Random(3)
    contornos = [[(0, 0), (6, 0), (6, 4), (0, 4)], [(0, 0), (6, 0), (6, 2), (3, 2), (3, 4), (0, 4)]]
    furos = [[], [[(1, 1), (2, 1), (2, 2), (1, 2)]]]
    vistos = set()
    for _ in range(400):
        c = rnd.choice(contornos)
        f = rnd.choice(furos)
        linha = [(round(rnd.uniform(-1, 7), 1), round(rnd.uniform(-1, 5), 1)) for _ in range(rnd.randrange(2, 4))]
        esperado = _linha_antiga(linha, c, f)
        assert el._linha_sobre_a_laje(linha, c, f) == esperado
        assert el._linha_sobre_a_laje(list(map(list, linha)), c, f) == esperado     # de novo, pela memória
        vistos.add(esperado)
    assert vistos == {True, False}
    assert el._linha_sobre_a_laje([(1, 1), (5, 1)], [], []) is False          # sem contorno: fora, como antes


def test_copia_funda_igual_ao_deepcopy_generico(monkeypatch):
    vazios = [VazioLaje((i * .1, -i * .2), .3 if i % 2 else 0.0, 0.0) for i in range(50)]
    vazios.append(vazios[3])                                        # o mesmo objeto duas vezes: continua compartilhado
    vazios[7].extra = {"a": [1, 2]}                                 # atributo fora dos campos também é copiado fundo
    nerv = NervuraLaje(vazios=vazios, justapostas=[VigotasJustapostas((0, 0), (5, 0), 3)])
    cargas = [CargaLinearLaje(pontos=[(0, 0), (1, 0)], valor=2.0, origem={"x": [1]})]
    original = (nerv, cargas)
    novo = copy.deepcopy(original)
    for cls in (VazioLaje, VigotasJustapostas, CargaLinearLaje):
        monkeypatch.delattr(cls, "__deepcopy__")
    generico = copy.deepcopy(original)
    assert repr(novo) == repr(generico) == repr(original)
    assert novo[0].vazios[3] is novo[0].vazios[-1] and novo[0].vazios[3] is not vazios[3]
    assert novo[0].vazios[7].extra == {"a": [1, 2]} and novo[0].vazios[7].extra is not vazios[7].extra
    assert novo[1][0].pontos is not cargas[0].pontos and novo[1][0].origem is not cargas[0].origem
    assert all(type(a) is type(b) for a, b in zip(novo[0].vazios, generico[0].vazios))


def test_cubetas_guardadas_quando_so_o_contorno_muda():
    from estructo.modelo.formas_nervura import FormaNervura

    class Pav:
        id = "pav-m3"

        def __init__(self, laje):
            self.lajes = [laje]

    class Ed:
        def __init__(self, pav):
            self.pavimentos = [pav]

    laje = Laje(nome="L9", id="laje-m3", tipo="Nervurada", contorno=[(0, 0), (5, 0), (5, 4), (0, 4)],
                nervura=NervuraLaje(forma=FormaNervura(), vazios=[VazioLaje((1, 1)), VazioLaje((2, 1))]))
    ed = Ed(Pav(laje))
    primeira = pl.figuras_das_cubetas(ed, "pav-m3")
    laje.contorno = [(0, 0), (6, 0), (6, 4), (0, 4)]
    assert pl.figuras_das_cubetas(ed, "pav-m3") == pl._figuras_das_cubetas_da_laje(laje) == primeira
    # com vigotas justapostas o contorno entra na figura: refeita
    laje.nervura.forma = FormaNervura(tipo="unidirecional")
    laje.nervura.justapostas = [VigotasJustapostas((0, 2), (6, 2), 2)]
    antes = pl.figuras_das_cubetas(ed, "pav-m3")
    laje.contorno = [(0, 0), (7, 0), (7, 4), (0, 4)]
    depois = pl.figuras_das_cubetas(ed, "pav-m3")
    assert depois == pl._figuras_das_cubetas_da_laje(laje)
    assert antes != depois                              # as vigotas vão até o contorno novo
