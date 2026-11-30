"""ES.5 (28/11/2026, otimização geral pedida pelo Eng. Rodrigo): o núcleo do solver guarda as matrizes de cada elemento
pelo conteúdo exato dele (`nucleo._dados_do_elemento`). Oráculos:
- o resultado com a memória é IGUAL, bit a bit, ao resolvido com a memória vazia;
- trocar qualquer propriedade (inércia, carga, nó, sinal do zero) não reaproveita a matriz antiga;
- a viga biapoiada com carga uniforme continua dando a flecha 5qL⁴/(384EI) (Timoshenko & Gere, Mecânica dos
  Sólidos, vol. 1, tabela de flechas) depois de resolver outra viga com o mesmo elemento.
"""
import math

import pytest

from estructo.analitico.solver import nucleo as nu

E, G = 25.0e6, 10.0e6


def _viga(iy=1.0e-3, q=-10.0, L=6.0, n=6, z0=0.0):
    nos = [(L * k / n, 0.0, z0) for k in range(n + 1)]
    els = [nu.Elemento(k, k + 1, e=E, g=G, a=0.06, iy=iy, iz=2.0e-4, jt=1.0e-4, q=(0.0, 0.0, q)) for k in range(n)]
    restr = {0: (True, True, True, True, False, False), n: (False, True, True, False, False, False)}
    return nu.Problema(nos, els, restr)


def _sem_memoria(p):
    nu._MEMORIA_ELEMENTOS.clear()
    r = nu.resolver(p)
    nu._MEMORIA_ELEMENTOS.clear()
    return r


def _igual(a, b):
    return (a.deslocamentos == b.deslocamentos and a.reacoes == b.reacoes and a.esforcos == b.esforcos
            and a.deslocamentos_locais == b.deslocamentos_locais)


def test_resultado_com_memoria_igual_bit_a_bit():
    p = _viga()
    ref = _sem_memoria(p)
    nu.resolver(_viga(iy=2.0e-3))                       # outra viga enche a memória
    assert _igual(nu.resolver(p), ref)                  # todos os elementos vêm da memória
    assert _igual(nu.resolver(p), ref)


@pytest.mark.parametrize("variante", [dict(iy=1.1e-3), dict(q=-12.0), dict(L=6.5), dict(z0=1.0)])
def test_trocar_o_elemento_nao_reaproveita_a_matriz(variante):
    nu.resolver(_viga())
    assert _igual(nu.resolver(_viga(**variante)), _sem_memoria(_viga(**variante)))


def test_sinal_do_zero_entra_na_chave():
    a = nu.Elemento(0, 1, e=E, g=G, a=0.06, iy=1e-3, iz=2e-4, jt=1e-4, offset_i=(0.0, 0.0, 0.0))
    b = nu.Elemento(0, 1, e=E, g=G, a=0.06, iy=1e-3, iz=2e-4, jt=1e-4, offset_i=(-0.0, 0.0, 0.0))
    nos = [(0.0, 0.0, 0.0), (3.0, 0.0, 0.0)]
    assert nu._dados_do_elemento(a, nos) is nu._dados_do_elemento(a, nos)
    assert nu._dados_do_elemento(a, nos) is not nu._dados_do_elemento(b, nos)


def test_flecha_da_biapoiada_pela_memoria():
    L, q, iy = 6.0, -10.0, 1.0e-3
    nu.resolver(_viga(iy=iy, q=q, L=L))
    r = nu.resolver(_viga(iy=iy, q=q, L=L))
    w = r.deslocamentos[3][2]                           # meio do vão
    assert w == pytest.approx(5 * q * L ** 4 / (384 * E * iy), rel=1e-9)


def test_memoria_tem_limite(monkeypatch):
    monkeypatch.setattr(nu, "MEMORIA_ELEMENTOS_MAX", 4)
    nu._MEMORIA_ELEMENTOS.clear()
    nu.resolver(_viga(n=6))
    assert len(nu._MEMORIA_ELEMENTOS) <= 4
    assert math.isfinite(nu.resolver(_viga(n=6)).deslocamentos[3][2])
