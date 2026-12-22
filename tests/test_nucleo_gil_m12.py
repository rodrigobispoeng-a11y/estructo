"""M12 (13/12/2026): as chamadas longas do núcleo compilado (`estructo_nucleo`, Rust) soltam a trava do Python (GIL).

- Enquanto uma linha de fundo está numa conta longa do núcleo, a linha principal continua rodando Python: o maior
  intervalo entre duas batidas dela fica muito abaixo da duração da conta (sem soltar, a linha principal ficaria parada
  a conta inteira, porque o núcleo não devolve a trava no meio).
- A conta sem a trava dá o mesmo resultado bit a bit: a verificação ELU (`EluNucleo`, que chama a referência em Python
  em alguns casos e guarda memória num `Mutex`) rodada em várias linhas ao mesmo tempo, sobre o mesmo objeto, dá os
  mesmos aproveitamentos da referência em Python, na ordem.

Oráculo: a referência em Python (`elu._aproveitamentos_em_ordem_py`, `poligonos.ponto_no_poligono`) e o relógio
da linha principal."""
from __future__ import annotations

import itertools
import os
import random
import threading
import time

import numpy as np
import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.geometria import nucleo
from estructo.geometria import poligonos as pg

rs = nucleo.modulo()
pytestmark = pytest.mark.skipif(
    rs is None and not os.environ.get("ESTRUCTO_EXIGIR_NUCLEO"),
    reason="núcleo compilado ausente (a reserva em Python não solta a trava)")


def _circulo(n: int, r: float) -> list[tuple[float, float]]:
    return [(r * np.cos(2 * np.pi * k / n), r * np.sin(2 * np.pi * k / n)) for k in range(n)]


def test_linha_principal_anda_durante_a_conta_do_nucleo():
    contorno = _circulo(400, 10.0)
    regiao = rs.Regiao(contorno, [_circulo(60, 2.0)])
    rnd = np.random.default_rng(13)
    # 180 mil pontos: com 60 mil a conta levou 49,99 ms numa máquina rápida do CI (22/12/2026), menos que os 50 exigidos
    pontos = (rnd.random((180_000, 2)) * 24.0 - 12.0).tolist()
    resposta: dict = {}
    pronto = threading.Event()

    def fundo():
        pronto.wait()
        time.sleep(0.02)                    # a linha principal já está batendo
        t = time.perf_counter()
        resposta["r"] = regiao.dentro_lote(pontos)
        resposta["janela"] = (t, time.perf_counter())

    linha = threading.Thread(target=fundo)
    linha.start()
    batidas = []
    pronto.set()
    while linha.is_alive():
        batidas.append(time.perf_counter())
    linha.join()
    ini, fim = resposta["janela"]
    dur = fim - ini
    assert dur > 0.05, "conta curta demais para o teste valer"
    marcas = [ini] + [b for b in batidas if ini < b < fim] + [fim]
    maior = max(b - a for a, b in itertools.pairwise(marcas))
    # sem soltar a trava, a linha principal não bate durante a conta inteira (maior = dur)
    assert maior < 0.5 * dur, (maior, dur)
    # e o resultado é o da referência em Python
    furo = _circulo(60, 2.0)
    amostra = range(0, len(pontos), 97)
    ref = [pg.ponto_no_poligono(pontos[i], contorno) == "dentro" and pg.ponto_no_poligono(pontos[i], furo) == "fora"
           for i in amostra]
    assert [resposta["r"][i] for i in amostra] == ref


def _secoes():
    return [
        SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, [Barra(x, y, 16.0) for x in (-0.06, 0.06)
                                                            for y in (-0.21, 0.0, 0.21)]),
        SecaoConcreto.retangular(Concreto(25.0), 0.19, 0.6, [Barra(-0.055, y, 10.0) for y in (-0.25, 0.25)]
                                 + [Barra(0.055, y, 20.0) for y in (-0.25, 0.0, 0.25)]),
    ]


def _bits(us):
    return [np.float64(u).view(np.uint64) for u in us]


@pytest.mark.skipif(not hasattr(rs, "EluNucleo"), reason="ELU fica no Python")
def test_elu_em_varias_linhas_igual_ao_python():
    rnd = random.Random(20261213)
    casos = []
    for s in _secoes():
        n_min, n_max = elu.limites_normal(s)
        for _ in range(6):
            n = rnd.choice((rnd.uniform(n_min, n_max), rnd.uniform(0.05, 0.95) * n_max))
            ms = [(rnd.uniform(-1, 1) * 10 ** rnd.uniform(-1, 2.5), rnd.uniform(-1, 1) * 10 ** rnd.uniform(-1, 2.5))
                  for _ in range(6)] + [(0.0, 0.0), (5.0, 0.0)]
            casos.append((s, n, ms))
    refs = [_bits(elu._aproveitamentos_em_ordem_py(s, n, ms)) for s, n, ms in casos]
    # um objeto do núcleo por seção, dividido pelas linhas (a memória dele é disputada de verdade)
    objetos = {id(s): elu._elu_nucleo(s) for s, _n, _ms in casos}
    saidas: dict = {}
    erros: list = []

    def rodar(k0: int):
        try:
            for k in range(k0, len(casos)) if k0 % 2 == 0 else reversed(range(len(casos))):
                s, n, ms = casos[k]
                saidas.setdefault(k, []).append(_bits(elu._aproveitamentos_no_nucleo(objetos[id(s)], s, n, ms)))
        except Exception as e:  # noqa: BLE001
            erros.append(e)

    linhas = [threading.Thread(target=rodar, args=(i,)) for i in range(4)]
    for t in linhas:
        t.start()
    for t in linhas:
        t.join(timeout=120)
    assert not erros, erros
    assert not any(t.is_alive() for t in linhas), "linha presa (trava do núcleo × trava do Python)"
    for k, ref in enumerate(refs):
        assert saidas[k], k
        for r in saidas[k]:
            assert r == ref, k
