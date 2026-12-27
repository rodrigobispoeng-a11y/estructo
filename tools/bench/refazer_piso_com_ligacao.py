"""AS.6i: tempo de lançar uma ligação junto do parafuso de um piso metálico grande, que se refaz com ela na mesma ação.

python tools/bench/refazer_piso_com_ligacao.py [aberturas] [perfil: 1 mostra o cProfile]"""
import os
import sys
import time

sys.path.insert(0, os.getcwd())


def montar(quantas: int):
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_abertura_poligonal_as6e import _com
    from tests.test_macros_metalicas_met20d import _por
    from tests.test_piso_metalico_as6 import COTA, PERFIL, _mezanino
    colunas, linhas = 7, (quantas + 6) // 7
    e = _mezanino(tuple(1.5 * k for k in range(2 * colunas + 1)))[1]
    alto, largo = 2.0 * linhas + 1.0, 3.0 * colunas
    for v in e.pavimentos[1].vigas:
        v.pontos = [(v.pontos[0][0], -0.5), (v.pontos[0][0], alto + 0.5)]
    for p in e.pilares:
        p.y = alto + 0.5 if p.y > 0 else p.y
    c = _por(e, cj.PISO, [(0.0, 0.0, COTA), (largo, 0.0, COTA), (largo, alto, COTA), (0.0, alto, COTA)], requadro=cj.SEMPRE)
    formas = [[(3.0 * i + a, 2.0 * j + b) for a, b in ((0.35, 0.7), (1.15, 0.7), (1.15, 1.6), (0.35, 1.6))] for j in range(linhas) for i in range(colunas)][:quantas]
    c = _com(e, c, *formas)
    _por(e, cj.GUARDA_CORPO, base=[c.id])
    # embaixo de um parafuso do piso, longe das barras do requadro
    y = next(q[1] for g in e.parafusos_metalicos if abs(g.direcao[2]) > 0.5 for q in g.lugares
             if 1.5 < q[0] < 1.6 and all(abs(q[1] - x.inicio[1]) > 0.25 for x in e.barras_metalicas if x.funcao == bm.REQUADRO))
    b = bm.BarraMetalica("VS", inicio=(1.5, y, COTA - 0.10), fim=(3.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra")
    e.barras_metalicas.append(b)
    return e, b


def ligar(e, b):
    from estructo.modelo import ligacoes_modelo as lm
    vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
    xs = [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[x]], parametros={"diametro": '1/2"'}) for x in (1.5, 3.0)]
    return lm.ajustar_ligacoes(e, lm.lancar(e, xs))


if __name__ == "__main__":
    quantas, perfil = (int(x) for x in (sys.argv[1:] + ["35", "0"][len(sys.argv) - 1:]))
    ed, barra = montar(quantas)
    tempos = []
    for _k in range(3):
        t = time.perf_counter()
        dif = ligar(ed, barra)
        tempos.append(time.perf_counter() - t)
    assert any(x.tipo == "ParafusosMetalicos" for x in dif.alterados), "o piso não se refez"
    print(f"{quantas} aberturas, {len(ed.chapas_metalicas)} chapas, {len(ed.barras_metalicas)} barras: " + ", ".join(f"{t:.2f}" for t in tempos) + " s")
    if perfil:
        import cProfile
        import pstats
        p = cProfile.Profile()
        p.runcall(ligar, ed, barra)
        pstats.Stats(p).sort_stats("cumulative").print_stats(70)
