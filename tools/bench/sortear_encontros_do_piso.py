"""AS.6h: sorteia pisos metálicos com abertura, guarda-corpo e viga do pavimento e conta o que o «Conferir modelo» aponta entre as peças deles.

python tools/bench/sortear_encontros_do_piso.py [quantos] [primeira semente] [processos]"""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())


def caso(semente: int) -> tuple[int, dict, list, list]:
    from estructo.aco import conferencia_modelo as cf
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import ligacoes_modelo as lm
    from tests.test_abertura_poligonal_as6e import _com
    from tests.test_macros_metalicas_met20d import _por
    from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _mezanino
    r = random.Random(semente)
    e = _mezanino()[1]
    for k, y in enumerate((0.0, 4.0)):
        e.barras_metalicas.append(bm.BarraMetalica(f"BB{k}", inicio=(0.0, y, COTA - 0.10), fim=(6.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra"))
    x0, y0 = r.uniform(0.15, 3.8), r.uniform(0.3, 2.2)
    if r.random() < 0.7:
        x1, y1 = x0 + r.uniform(0.5, 1.6), y0 + r.uniform(0.5, 1.4)
        forma = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    else:
        raio = r.uniform(0.25, 0.6)
        x1, y1 = x0 + 2 * raio, y0 + 2 * raio
        forma = [(x0 + raio, y0 + raio), (x0 + 2 * raio, y0 + raio)]
    v = {"requadro": cj.SEMPRE, "diametro": r.choice(('3/8"', '1/2"', '5/8"')), "parafuso_requadro": r.choice(('1/2"', '5/8"', '3/4"')),
         "passo_fixacao": r.choice((0.15, 0.3, 0.6)), "rodape": r.choice((0.0, 100.0))}
    if r.random() < 0.35:
        v |= {"piso": cj.DE_XADREZ, "fixacao": cj.PARAFUSADO}
    elif r.random() < 0.4:
        v["grade"] = r.choice(cj.GRADES)
    g = {"onde": r.choice((cj.BORDAS_E_ABERTURAS, cj.SO_ABERTURAS, cj.SO_BORDAS)), "diametro": r.choice(('3/8"', '1/2"', '5/8"')), "vao_poste": r.choice((0.8, 1.2))}
    viga = r.choice(("", "antes", "depois"))
    y, a = r.uniform(0.3, 3.7), 1.5 * r.randrange(4)
    b = bm.BarraMetalica("VS", inicio=(a, y, COTA - 0.10), fim=(a + 1.5, y, COTA - 0.10), perfil=PERFIL, funcao="Barra")
    if a < x1 + 0.3 and a + 1.5 > x0 - 0.3 and y0 - 0.4 < y < y1 + 0.4:          # a viga não passa pela abertura nem pelo requadro dela
        viga = ""

    def ligar():
        e.barras_metalicas.append(b)
        vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
        xs = [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[x]], parametros={"diametro": v["parafuso_requadro"]}) for x in (a, a + 1.5)]
        cm.aplicar(e, lm.ajustar_ligacoes(e, lm.lancar(e, xs)))
    como = {"forma": [(round(p, 3), round(q, 3)) for p, q in forma], **v, "gc": g, "viga": viga and (viga, a, round(y, 3))}
    try:
        if viga == "antes":
            ligar()
        c = _por(e, cj.PISO, CANTOS, **v)
        c = _com(e, c, forma)
        q = _por(e, cj.GUARDA_CORPO, base=[c.id], **g)
        if viga == "depois":
            ligar()
    except cm.ComandoRecusado as erro:
        return semente, como, [], [f"recusado: {erro}"]
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    meus = {i for x in e.conjuntos_metalicos for i in (*x.criadas.values(), *x.barras.values())} | {b.id}
    meus |= {x.id for lista in (e.chapas_metalicas, e.parafusos_metalicos) for x in lista}
    from estructo.modelo import macros_piso as mp
    avisos = [x for x in mp.piso(c, cj.conferir(c.tipo, c.parametros), e).avisos if "sem lugar" in x]
    return semente, como, [(x.tipo, x.nomes, x.texto, tuple(round(k, 3) for k in x.ponto)) for x in cf.conferir(e)
                           if x.tipo not in (cf.SEM_LIGACAO, cf.SOLTA) and meus.issuperset(x.pecas[:2]) or x.tipo in (cf.CHOQUE, cf.CHAVE, cf.BORDA) and x.pecas[0] in meus
                           and any(n.startswith(("PM1", "GC", "VS", "PM")) for n in x.nomes[:1]) and not any(n.startswith("BB") for n in x.nomes)], avisos


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    quantos, primeira, processos = (int(x) for x in (sys.argv[1:] + ["48", "0", "4"][len(sys.argv) - 1:]))
    conta: Counter = Counter()
    with ProcessPoolExecutor(processos) as em:
        for semente, como, achados, avisos in em.map(caso, range(primeira, primeira + quantos)):
            if achados or avisos:
                print(semente, como)
            for x in avisos:
                print("    aviso:", x)
            for tipo, nomes, texto, ponto in achados:
                conta[tipo] += 1
                print("   ", tipo, "|", " + ".join(nomes), "|", texto, ponto)
    print(dict(conta))
