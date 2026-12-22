"""M8: o ajuste das lajes depois de mexer em vigas e bordos (J.3c) só refaz o apoio das lajes perto do que mudou e,
em cada lado, só contra as faixas perto dele. Oráculo: a mesma função refazendo todas as lajes contra todas as faixas
(as duas triagens desligadas), em comandos sorteados no edifício-modelo:
mover vértice (pouco e muito), mover a viga, apagar a viga; a diferença tem de sair igual."""
import random
from pathlib import Path

import pytest

from estructo.modelo import arquivo, comandos as cm, contorno_lajes as cl
from estructo.modelo.ids import ids_reproduziveis

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _comandos(ed, rnd):
    for pav in ed.pavimentos:
        if not pav.lajes or not pav.vigas:
            continue
        for v in rnd.sample(pav.vigas, min(6, len(pav.vigas))):
            k = rnd.randrange(len(v.pontos))
            for d in (0.05, 0.5, 3.0):
                p = v.pontos[k]
                yield lambda v=v, k=k, p=p, d=d, pav=pav: cm.mover_vertice(ed, v.id, k, (p[0] + d, p[1] - d / 2), pav.id)
            yield lambda v=v: cm.mover(ed, [v.id], 0.0, rnd.choice((0.03, 0.4, 2.0)))
            yield lambda v=v: cm.apagar(ed, [v.id])


@pytest.mark.parametrize("semente", [1, 2])
def test_ajuste_das_lajes_igual_a_refazer_todas(monkeypatch, semente):
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo não gerado")
    projeto = arquivo.abrir(str(EXEMPLO))
    ed = projeto.edificios[0]
    rnd = random.Random(semente)
    original, triagem = cl._perto_do_que_mudou, cl._triagem_das_faixas
    n = abertas = 0
    for comando in _comandos(ed, rnd):
        try:
            dif = comando()
        except cm.ComandoRecusado:
            continue
        with ids_reproduziveis("m8"):                  # lajes novas da divisão (D-510) com os mesmos ids
            com_triagem = cl.ajustar_lajes(ed, dif)
        monkeypatch.setattr(cl, "_perto_do_que_mudou", lambda *a: (lambda contorno, paralelo=False: True))
        monkeypatch.setattr(cl, "_triagem_das_faixas", lambda *a: None)
        with ids_reproduziveis("m8"):
            todas = cl.ajustar_lajes(ed, dif)
        monkeypatch.setattr(cl, "_perto_do_que_mudou", original)
        monkeypatch.setattr(cl, "_triagem_das_faixas", triagem)
        assert repr(com_triagem) == repr(todas)
        n += 1
        abertas += com_triagem is not dif
    assert n > 30 and abertas > 3           # comandos de verdade, e alguns abriram ou dividiram lajes
