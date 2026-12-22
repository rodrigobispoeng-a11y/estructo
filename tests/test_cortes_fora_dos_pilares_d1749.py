"""D-1749 (Eng. Rodrigo, 11/12/2026, Cobertura da OBRA-2): «evite posicionar os cortes rebatidos de forma que fiquem
sobrepostos sobre algum pilar»; «os cortes ficam alinhados por uma reta horizontal/vertical ao longo de toda a planta».

Oráculo à mão: dois cortes horizontais na reta y = 0 (vigas V1 em x 0–0,2 e V2 em x 5–5,2, verticais de y −3 a 3); a
seção rebatida de cada um é o retângulo da viga por 0,5 m acima da reta (y a y + 0,5). Um pilar P1 em x 5–5,2,
y 0,3–0,6 encosta na seção da V2 enquanto y + 0,5 > 0,3, ou seja y > −0,2, e y < 0,6. A reta toda anda de 5 em 5 cm
para o lado mais perto sem pilar: para cima precisa y ≥ 0,6 (12 passos); para baixo y ≤ −0,2 (4 passos) → y = −0,2,
os dois cortes juntos (o da V1, que não tocava pilar, anda também). Um corte vertical solto em x = 9 fica onde está."""
import pytest

from estructo import corte_rebatido as cr
from estructo.modelo import CortePlanta


def _ret(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _secoes(_ed, _pav, a, b, tipo="local"):
    y = a[1]
    saida = []
    for nome, x0 in (("V1", 0.0), ("V2", 5.0)):
        if min(a[0], b[0]) <= x0 and max(a[0], b[0]) >= x0 + 0.2 and -3.0 <= y <= 3.0 and abs(a[1] - b[1]) < 1e-9:
            saida.append(cr.SecaoRebatida(nome, "Viga", x0, x0 + 0.2, 0.0, 0.5, _ret(x0, y, x0 + 0.2, y + 0.5)))
    return saida


def test_a_reta_inteira_anda_ate_sair_do_pilar(monkeypatch):
    monkeypatch.setattr(cr, "secoes_do_pavimento", _secoes)
    monkeypatch.setattr(cr, "contornos_dos_pilares", lambda _e, _p: [_ret(5.0, 0.3, 5.2, 0.6)])
    cortes = [CortePlanta("", (-0.5, 0.0), (0.7, 0.0), "local"), CortePlanta("", (4.5, 0.0), (5.7, 0.0), "local"),
              CortePlanta("", (9.0, -1.0), (9.0, 1.0), "local")]
    novos = cr.retas_fora_dos_pilares(None, "p", cortes)
    assert novos[0].a[1] == pytest.approx(-0.2) and novos[1].a[1] == pytest.approx(-0.2)
    assert novos[0].a[0] == -0.5 and novos[1].b == (5.7, pytest.approx(-0.2))
    assert novos[2] is cortes[2]
    assert novos[0].id == cortes[0].id


def test_reta_sem_pilar_fica(monkeypatch):
    monkeypatch.setattr(cr, "secoes_do_pavimento", _secoes)
    monkeypatch.setattr(cr, "contornos_dos_pilares", lambda _e, _p: [_ret(20.0, 0.0, 20.2, 0.3)])
    cortes = [CortePlanta("", (-0.5, 0.0), (0.7, 0.0), "local")]
    assert cr.retas_fora_dos_pilares(None, "p", cortes) == cortes
