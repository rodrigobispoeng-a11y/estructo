"""IU.F151 (20/12/2026): a rampa da laje (`planta.rampa_da_laje`) com a triagem pelas caixas (`_duas_vigas_perto`) e
guardada pelo contorno e pelas vigas inclinadas (`_rampa_guardada`) dá o mesmo que a conta inteira pelo shapely.

Oráculo independente: a própria conta de antes (a triagem desligada, `_duas_vigas_perto` sempre verdadeira), em lajes e
vigas inclinadas sorteadas perto, longe e encostadas na borda, e na rampa feita à mão (duas vigas inclinadas nas bordas
de um retângulo: tem de ser rampa)."""
import random

from estructo import planta as pl


def _sem_triagem(monkeypatch_ctx, contorno, inclinadas):
    with monkeypatch_ctx.context() as m:
        m.setattr(pl, "_duas_vigas_perto", lambda *a: True)
        return pl.rampa_da_laje(contorno, inclinadas)


def _caso(r: random.Random):
    x0, y0 = r.uniform(-20, 20), r.uniform(-20, 20)
    w, h = r.uniform(2, 8), r.uniform(2, 8)
    contorno = ((x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h))
    vigas = []
    for _ in range(r.randint(0, 5)):
        modo = r.random()
        if modo < 0.4:      # numa borda (até 6 cm fora): a que faz rampa
            y = r.choice([y0, y0 + h]) + r.uniform(-0.06, 0.06)
            pts = ((x0 + r.uniform(-1, 1), y), (x0 + w + r.uniform(-1, 1), y))
        elif modo < 0.7:    # longe
            dx = r.choice([-1, 1]) * r.uniform(w + 0.2, 30)
            pts = ((x0 + dx, y0), (x0 + dx, y0 + h))
        else:               # qualquer lugar
            pts = tuple((r.uniform(-30, 30), r.uniform(-30, 30)) for _ in range(r.randint(2, 3)))
        d0 = r.uniform(-1.5, 0.0)
        fim = r.choice([None, 0.0, r.uniform(-2, 2)])
        vigas.append((pts, d0, None if fim is None else d0 + fim))
    return contorno, tuple(vigas)


def test_triagem_igual_a_conta_inteira(monkeypatch):
    r = random.Random(151)
    rampas = 0
    for _ in range(1200):
        contorno, vigas = _caso(r)
        esperado = _sem_triagem(monkeypatch, contorno, vigas)
        assert pl.rampa_da_laje(contorno, vigas) == esperado
        assert pl._rampa_guardada(contorno, vigas) == esperado
        assert pl._rampa_guardada(contorno, vigas) == esperado          # a 2ª vez, da guarda
        rampas += esperado is not None
    assert rampas > 0                                                   # o sorteio chega a fazer rampas


def test_rampa_a_mao(monkeypatch):
    contorno = ((0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0))
    vigas = (((( 0.0, 0.0), (6.0, 0.0)), 0.0, -1.5), (((0.0, 4.0), (6.0, 4.0)), 0.0, -1.5))
    r = pl._rampa_guardada(contorno, vigas)
    assert r is not None and r == _sem_triagem(monkeypatch, contorno, vigas)
    longe = (((( 50.0, 0.0), (56.0, 0.0)), 0.0, -1.5), (((50.0, 4.0), (56.0, 4.0)), 0.0, -1.5))
    assert pl._duas_vigas_perto(contorno, longe) is False and pl.rampa_da_laje(contorno, longe) is None


def test_contorno_que_nao_se_guarda():
    contorno = [[0.0, 0.0], [6.0, 0.0], [6.0, 4.0], [0.0, 4.0]]          # listas: a conta direta
    vigas = ((((0.0, 0.0), (6.0, 0.0)), 0.0, -1.5), (((0.0, 4.0), (6.0, 4.0)), 0.0, -1.5))
    assert pl._rampa_guardada(contorno, vigas) == pl.rampa_da_laje(contorno, vigas)
