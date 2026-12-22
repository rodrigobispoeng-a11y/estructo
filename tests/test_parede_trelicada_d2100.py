"""D-2100: parede (carga linear) sobre a laje treliçada vai inteira à barra mais próxima de cada pedaço, como o TQS.

Medida no TQS V22 (OBRA-9, Superior, FOR0004MSE.GRE): a parede L206 paralela às vigotas, a 4,5 cm da vigota justaposta
de y = 1,312, vira cargas FCZLL só nessa vigota; a perpendicular (L205, x = 25,956) vai à barra que passa sob ela. O
Estructo espalhava num raio de um passo da malha (D-111), e a vigota sob a parede recebia ~1/3 da carga.

Caso (o da S.5a1, `test_grelha_trelicada_s5a._caso`): laje treliçada de 3,00 × 2,40 m, vigotas correndo em x, vigas
20 × 50 nos eixos x = 0 e 3,0, y = 0 e 2,4. Os oráculos são a regra aplicada à mão sobre as linhas da malha (dados de
entrada da carga, conferidos no próprio teste), sem o código da repartição:
- parede paralela em y = 1,10, de x = 0,5 a 2,5, 3 kN/m: F = 3 × 2,0 = 6 kN, toda na linha mais próxima (a de 1,05;
  |1,10 − 1,05| = 0,05 contra 0,37 da de 1,47); centroide da carga na linha em x = 1,5 → Σ F·x = 9 kN·m;
- parede perpendicular em x = 1,5, de y = 0,30 a 2,00, 2 kN/m: F = 2 × 1,7 = 3,4 kN; cada linha leva q × o comprimento
  da parede mais perto dela que de qualquer outra (bissetrizes entre linhas vizinhas, e as vigas V1 em y = 0 e V2 em
  y = 2,4 também concorrem); Σ F·x = 3,4 × 1,5 = 5,1 kN·m (cada pedaço fica no ponto em que cruza a linha).
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_trelicada_s5a import _caso

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303", "area_de_carga_nos_eixos")


def _carregada(proj, ed, cob):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)


def _da_parede(snap, laje_id, caso="Permanente"):
    """(direção, coordenada da linha, x ou y do centro da carga, F em kN) de cada carga de parede nas barras."""
    geo = cg._Geometria(snap)
    saida = []
    for c in snap.cargas:
        if c.caso != caso or not any(o.elemento_id == laje_id for o in c.origem):
            continue
        a, b, comp = geo.trecho(c.barra_id)
        t0, t1 = c.trecho if c.trecho is not None else (0.0, comp)
        u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
        meio = (t0 + t1) / 2
        p = (a[0] + u[0] * meio, a[1] + u[1] * meio)
        d = "x" if abs(b[1] - a[1]) < 1e-9 else ("y" if abs(b[0] - a[0]) < 1e-9 else "?")
        saida.append((d, round(a[1], 6) if d == "x" else round(a[0], 6), p, -c.q[2] * (t1 - t0)))
    return saida


def _linhas_x(snap, laje_id):
    return sorted({round(snap.no(b.no_i).y, 6) for b in snap.barras if b.tipo == "grelha_laje"
                   and b.origem[0].elemento_id == laje_id and abs(snap.no(b.no_i).y - snap.no(b.no_j).y) < 1e-9})


def test_parede_paralela_vai_toda_a_vigota_mais_proxima():
    proj, ed, cob, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje([(0.5, 1.10), (2.5, 1.10)], "Permanente", 3.0, "alvenaria")]
    snap = _carregada(proj, ed, cob)
    linhas = _linhas_x(snap, laje.id)
    assert 1.05 in linhas and 1.47 in linhas and not any(1.05 < y < 1.47 for y in linhas)    # dados do oráculo
    cargas = _da_parede(snap, laje.id)
    total = sum(f for *_r, f in cargas)
    assert total == pytest.approx(6.0, rel=1e-9)
    na_linha = [(p, f) for d, c, p, f in cargas if d == "x" and c == pytest.approx(1.05)]
    assert sum(f for _p, f in na_linha) == pytest.approx(6.0, rel=1e-9)               # nada nas outras linhas
    assert sum(f * p[0] for p, f in na_linha) == pytest.approx(9.0, rel=1e-9)          # no trecho x = 0,5 a 2,5


def test_parede_perpendicular_reparte_pelas_bissetrizes():
    proj, ed, cob, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje([(1.5, 0.30), (1.5, 2.00)], "Permanente", 2.0, "alvenaria")]
    snap = _carregada(proj, ed, cob)
    linhas = _linhas_x(snap, laje.id)
    assert not [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id
                and abs(snap.no(b.no_i).x - snap.no(b.no_j).x) < 1e-9]                # só vigotas (S.5d3)
    # à mão: as linhas candidatas (vigotas e os eixos das vigas V1/V2) e a parte da parede mais perto de cada uma
    cand = sorted(set(linhas) | {0.0, 2.4})
    esperado = {}
    for i, y in enumerate(cand):
        lo = (cand[i - 1] + y) / 2 if i else -1e9
        hi = (y + cand[i + 1]) / 2 if i + 1 < len(cand) else 1e9
        parte = max(0.0, min(hi, 2.00) - max(lo, 0.30))
        if parte > 1e-9:
            esperado[round(y, 6)] = 2.0 * parte
    cargas = _da_parede(snap, laje.id)
    obtido = {}
    for d, c, _p, f in cargas:
        assert d == "x"
        obtido[c] = obtido.get(c, 0.0) + f
    assert sum(obtido.values()) == pytest.approx(3.4, rel=1e-9)
    assert obtido == pytest.approx(esperado, abs=2.0 * cg.PASSO_LINHA + 1e-9)          # a menos de um pedaço por linha
    assert sum(f * p[0] for *_r, p, f in cargas) == pytest.approx(5.1, rel=1e-9)        # cada pedaço em x = 1,5


def test_criterio_desligado_volta_a_espalhar():
    proj, ed, cob, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje([(0.5, 1.10), (2.5, 1.10)], "Permanente", 3.0, "alvenaria")]
    proj.criterios.append(Criterio("grelha_parede_trelicada_mais_proxima", 0.0, "edifício", ed.id))
    cargas = _da_parede(_carregada(proj, ed, cob), laje.id)
    assert sum(f for *_r, f in cargas) == pytest.approx(6.0, rel=1e-9)                # resultante igual (D-111)
    assert len({(d, c) for d, c, _p, _f in cargas}) > 1                            # mas em mais de uma linha


def test_so_a_trelicada_usa_a_regra():
    class R:
        tipo, cargas_lineares = "Maciça", [object()]
    proj, ed, _cob, laje = _caso()
    assert not cg._parede_na_mais_proxima(proj, ed, laje, R())
    R.tipo = "Treliçada"
    assert cg._parede_na_mais_proxima(proj, ed, laje, R())
    R.cargas_lineares = []
    assert not cg._parede_na_mais_proxima(proj, ed, laje, R())
