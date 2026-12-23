"""D-2616 (VI.11e3n): malha e cargas da nervurada bidirecional em volta do furo × FOR0003M.GRE do TQS V25
(`python -m tools.obra_padrao_lajes_tqs`, Piso 1, L5 com furo de 1,00 × 1,00 m, processado do zero no TQS).

Oráculo: os trechos e as seções b × h (cm, T = com a mesa) e as cargas por metro (tf/m, 3 casas) lidos no .GRE com
`tools/bench/linhas_secoes_grelha_tqs.py` e `tools/bench/cargas_secao_grelha_tqs.py`. A geometria da moldura também à mão:
furo de 7,00 a 8,00 m, nervuras inteiras em 6,586 e 8,414 com 16,05 cm de largura média: a tira vai de 6,666 a 7,000, b = 33,4 cm.
"""
import pytest

from estructo.lajes import macicos_bi as mb
from estructo.modelo import Criterio
from estructo.modelo.elementos import Abertura
from tools.bench.linhas_secoes_grelha_tqs import _do_estructo, iguais, trechos
from tools.obra_padrao_lajes_tqs import projeto_lajes

TF = 9.80665
T = "16.1x30T"
INTEIRA = [(5.0, 10.0, T)]
CORTADA = [(5.0, 6.833, T), (8.167, 10.0, T)]
TIRA = [(6.586, 8.414, "33.4x30")]
BORDA = [(5.0, 10.0, "37.2x30")]
# coordenada da linha (a L5 é simétrica: as mesmas nas duas direções) → trechos
GRE = {5.261: BORDA, 5.976: INTEIRA, 6.586: INTEIRA, 6.833: TIRA, 7.195: CORTADA, 7.805: CORTADA, 8.167: TIRA, 8.414: INTEIRA,
       9.024: INTEIRA, 9.739: BORDA}
# linha: (peso próprio, permanente, variável), tf/m
CARGAS_GRE = {5.261: (.199, .024, .035), 6.586: (.126, .030, .046), 6.833: (.157, .019, .028), 7.195: (.126, .030, .046),
              8.167: (.157, .019, .028)}


def _grelha(furo_na_planta=False, furo=None, **criterios):
    from estructo.vigas import processamento as vp
    proj = projeto_lajes()
    ed = proj.edificios[0]
    pav = ed.pavimentos[1]
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in
                       {"peso_especifico_concreto_armado": 2.5 * TF, **criterios}.items()]
    for x in pav.lajes:                       # o TQS guarda o volume da fôrma com duas casas (0,05 m³)
        x.nervura.forma.volume_vazio = 0.05
    if furo is not None:
        next(x for x in pav.lajes if x.nome == "L5").furos = [furo]
    if furo_na_planta:                       # como o furo volta do TQS: abertura da planta, não furo da laje
        for laje in pav.lajes:
            for k, f in enumerate(laje.furos):
                pav.aberturas.append(Abertura(id=f"F{laje.nome}{k}", nome=f"F{laje.nome}", tipo="Furo em laje",
                                              laje_id=laje.id, contorno=[tuple(q) for q in f]))
            laje.furos = []
    s = vp.grelha_carregada(proj, ed, pav.id)
    assert s.erros == []
    return s, {x.id: x.nome for x in pav.lajes}


@pytest.fixture(scope="module", params=[False, True], ids=["furo da laje", "abertura da planta"])
def grelha(request):
    return _grelha(request.param)


def _linhas(s):
    return trechos(_do_estructo(s, (5.05, 9.95, 5.05, 9.95)))


def _iguais_ao_gre(esperado, achado):
    """As pontas nas vigas: o TQS vai até o eixo, o Estructo até a face (0,075 m), o que já era assim."""
    perto = [(a if a > 5.2 else 5.0, b if b < 9.8 else 10.0, s) for a, b, s in achado]
    return iguais(esperado, perto)


def test_trechos_e_secoes_do_gre(grelha):
    linhas = _linhas(grelha[0])
    assert len(linhas) == 20                                            # nenhuma linha a mais nem a menos que o .GRE
    for d in "xy":
        for c, esperado in GRE.items():
            achado = [v for (dd, cc), v in linhas.items() if dd == d and abs(cc - c) < 0.0015]
            assert len(achado) == 1 and _iguais_ao_gre(esperado, achado[0]), (d, c, achado)


def test_cargas_do_gre(grelha):
    s, nomes = grelha
    quantas = 0
    q: dict = {}
    for c in s.cargas:
        if hasattr(c, "barra_id") and hasattr(c, "q"):
            q[c.barra_id, c.caso] = q.get((c.barra_id, c.caso), 0.0) - c.q[2] / TF
    for b in s.barras:
        if b.tipo != "grelha_laje" or nomes[b.origem[0].elemento_id] != "L5":
            continue
        (xi, yi), (xj, yj) = ((n.x, n.y) for n in (s.no(b.no_i), s.no(b.no_j)))
        c = xi if abs(xi - xj) < 1e-6 else yi
        k = next((k for k in CARGAS_GRE if abs(k - c) < 1.5e-3), None)
        if k is not None:
            quantas += 1
            assert [q.get((b.id, caso), 0.0) for caso in ("PP", "Permanente", "Variável")] == pytest.approx(
                CARGAS_GRE[k], abs=6e-4), (c, k)
    assert quantas > 40


def test_criterio_desligado_volta_as_linhas_das_celulas_sem_cubeta():
    linhas = _linhas(_grelha(grelha_nervurada_bi_furo_tqs=0.0)[0])
    assert not any(abs(c - 6.833) < 0.0015 for _d, c in linhas)
    assert any(abs(c - 7.5) < 0.0015 for _d, c in linhas)               # D-1941: a linha no eixo da célula


# --- a moldura (módulo puro) -----------------------------------------------------------------------------------------
NERVURAS = {d: [5.367, 5.976, 6.586, 7.195, 7.805, 8.414, 9.024, 9.633] for d in "xy"}
BW = {"x": 0.1605, "y": 0.1605}


def _ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def test_moldura_a_mao():
    m = mb.moldura(_ret(7, 8, 7, 8), NERVURAS, BW, [])
    assert m.caixa == (6.586, 8.414, 6.586, 8.414)
    eixo = (6.586 + 0.08025 + 7.0) / 2                                  # meio da tira entre a face da nervura e o furo
    assert sorted(m.tiras) == [(d, pytest.approx(c, abs=1e-6), 6.586, 8.414, pytest.approx(0.33375, abs=1e-6))
                               for d in "xy" for c in (eixo, 15.0 - eixo)]
    assert sorted(m.cortadas) == [(d, c, pytest.approx(eixo, abs=1e-6), pytest.approx(15 - eixo, abs=1e-6))
                                  for d in "xy" for c in (7.195, 7.805)]


@pytest.mark.parametrize("furo, por_que", [
    (_ret(5.1, 6.0, 7, 8), "sem nervura inteira entre o furo e a viga"),
    ([(7, 7), (8, 7), (7, 8)], "não é retângulo"),
    (_ret(7.2, 8.0, 7, 8), "a borda do furo cai dentro da largura da nervura"),
])
def test_furo_fora_do_caso_lido_fica_sem_moldura(furo, por_que):
    boas, fora = mb.molduras([furo], NERVURAS, BW, [])
    assert boas == [] and fora == [furo], por_que


def test_dois_furos_de_molduras_sobrepostas_ficam_sem():
    a, b = _ret(6.1, 6.4, 7, 8), _ret(6.8, 7.0, 7, 8)
    assert len(mb.molduras([a, b], NERVURAS, BW, [])[0]) == 2           # nervura inteira de permeio: duas molduras
    c = _ret(6.8, 7.0, 6.8, 7.0)
    d = _ret(7.3, 7.6, 6.3, 6.4)
    assert len(mb.molduras([c, d], NERVURAS, BW, [])[0]) == 2
    e = _ret(6.7, 6.9, 7.3, 7.7)
    assert mb.molduras([b, e], NERVURAS, BW, [])[1] == [b, e]           # na mesma célula


def test_capitel_e_cubeta_na_moldura_ficam_sem():
    furo = _ret(7, 8, 7, 8)
    assert mb.molduras([furo], NERVURAS, BW, [], [(8.2, 9.5, 8.2, 9.5)])[0] == []
    assert mb.molduras([furo], NERVURAS, BW, [(6.7, 7.1, 6.7, 7.1)])[0] == []


def test_furo_encostado_na_nervura_nao_faz_barra_fina():
    """Tira de menos de 1 cm: sem barra, e a nervura cortada segue até a inteira."""
    x0 = 6.586 + 0.08025 + 0.005
    m = mb.moldura(_ret(x0, 8, 7, 8), NERVURAS, BW, [])
    assert [t[1] for t in m.tiras if t[0] == "y"] == [pytest.approx(8.1669, abs=1e-3)]
    assert all(de == 6.586 for d, _c, de, _a in m.cortadas if d == "x")
