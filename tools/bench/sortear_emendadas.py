"""Sorteia barras de aço emendadas em linha e compara a pior flecha com a da mesma barra lançada inteira (MET.20q, D-3508 e D-3731).

    python tools/bench/sortear_emendadas.py [semente] [segundos]

Cada diferença acima de 3 % sai numa linha: aproveitamento da inteira, da partida, função, extremos, emendas, apoios só de prumo, o que chega à
ponta e as peças soltas no caminho. As emendas bem no pilar, com peça na ponta, diferem de propósito: o balanço lançado à parte é limite da D-3731."""
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.modelo import barras_metalicas as bm, nos_metalicos as nm  # noqa: E402
from tests.test_barras_no_portico_met20c2 import _barra  # noqa: E402
from tests.test_verificacao_metalica_met21 import _de, _flecha_de, _verificar  # noqa: E402
from tests.test_vistas_de_trabalho_met20c import _galpao  # noqa: E402

Z = 2.0


def pior(pontos, funcao, carga, nos, ponta, caminho):
    p, e = _galpao()
    barras = [_barra(e, (a, 0.0, Z), (b, 0.0, Z), funcao=funcao, carga_variavel=carga, perfil="W 200 × 46,1") for a, b in zip(pontos, pontos[1:])]
    fim = pontos[-1]
    if ponta:
        _barra(e, (fim, 0.0, Z), (fim, 1.0 if ponta == "solta" else 5.0, Z))
    if ponta == "testeira":
        _barra(e, (12.0, 5.0, Z), (fim, 5.0, Z))
    for x in caminho:
        _barra(e, (x, 0.0, Z), (x, 1.0, Z))
    e.nos_metalicos += [nm.NoMetalico(f"N{k}", ponto=(x, 0.0, Z), vinculo=nm.OUTRO, restricoes=(False, False, True, False, False, False))
                        for k, x in enumerate(nos)]
    r = _verificar(p, e)
    return max(_flecha_de(r, b).aproveitamento for b in barras if _de(r, b))


def main(semente=1, segundos=50.0):
    random.seed(semente)
    comeco, casos, diferentes = time.time(), 0, 0
    while time.time() - comeco < segundos:
        funcao = random.choice(["Barra", "Terça", "Viga de cobertura", bm.LONGARINA])
        a, b = random.choice([-3.0, -1.5, 0.0, 6.0]), random.choice([13.0, 15.0, 17.0, 20.0])
        emendas = sorted(random.sample([k / 2 for k in range(int(a * 2) + 1, int(b * 2))], random.choice([1, 1, 2])))
        nos = sorted({x for x in random.sample([14.0, 16.0, 17.0, 18.0, emendas[-1]], random.choice([0, 1, 1, 2])) if 12.0 < x <= b})
        ponta, carga = random.choice(["", "solta", "testeira"]), random.choice([2.0, 6.0])
        caminho = random.sample([x for x in (3.0, 9.0, 12.5, 13.5, 14.5, 16.5) if a < x < b], random.choice([0, 1, 2]))
        inteira, partida = (pior(pontos, funcao, carga, nos, ponta, caminho) for pontos in ((a, b), (a, *emendas, b)))
        casos += 1
        if inteira > 0.02 and abs(partida - inteira) > 0.03 * inteira:
            diferentes += 1
            print("contra" if partida < inteira else "a mais", round(inteira, 3), round(partida, 3), funcao, a, b, emendas, nos, ponta, caminho)
    print(f"{casos} casos, {diferentes} diferentes")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1, float(sys.argv[2]) if len(sys.argv) > 2 else 50.0)
