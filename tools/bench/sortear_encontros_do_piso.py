"""AS.6h: sorteia pisos metálicos com abertura, guarda-corpo e viga do pavimento e conta o que o «Conferir modelo» aponta entre as peças deles.

python tools/bench/sortear_encontros_do_piso.py [quantos] [primeira semente] [processos] [junta]

Com «junta» (AS.6j), as bordas das aberturas caem a até 6 cm da junta das peças, e conta também o lado da abertura sem rodapé."""
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())


def caso(semente: int, na_junta: bool = False) -> tuple[int, dict, list, list]:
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
    if na_junta and len(forma) == 4:                                  # as juntas ao longo do vão, em peças de até 1 m: 0,99875, 2,0 e 3,00125 m
        k = r.randrange(2)
        y0, y1 = (y + r.uniform(-0.06, 0.06) if r.random() < 0.7 else y + s * r.uniform(0.1, 0.3) for y, s in ((0.99875 + 1.00125 * k, 1), (2.0 + 1.00125 * k, -1)))
        forma = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        viga = ""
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
    if na_junta and v["rodape"] and g["onde"] == cj.SO_BORDAS:
        avisos += _sem_rodape(e, c)
    return semente, como, [(x.tipo, x.nomes, x.texto, tuple(round(k, 3) for k in x.ponto)) for x in cf.conferir(e)
                           if x.tipo not in (cf.SEM_LIGACAO, cf.SOLTA) and meus.issuperset(x.pecas[:2]) or x.tipo in (cf.CHOQUE, cf.CHAVE, cf.BORDA) and x.pecas[0] in meus
                           and any(n.startswith(("PM1", "GC", "VS", "PM")) for n in x.nomes[:1]) and not any(n.startswith("BB") for n in x.nomes)], avisos


def _sem_rodape(e, c) -> list[str]:
    """Os lados da abertura com mais de 30 mm sem rodapé."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import macros_piso as mp
    from tests.test_abertura_poligonal_as6e import _de_cima, _rodapes
    s = mp.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    tem = unary_union([_de_cima(q).buffer(0.008) for q in _rodapes(e, c).values()])
    saida = []
    for q in s.aberturas:
        falta = Polygon([s.ponto(*p)[:2] for p in q.exterior.coords]).exterior.difference(tem)
        if (pior := max((x.length for x in getattr(falta, "geoms", [falta])), default=0.0)) > 0.030:
            saida.append(f"{1000 * pior:.0f} mm da abertura sem rodapé")
    return saida


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    from functools import partial
    na_junta = "junta" in sys.argv
    quantos, primeira, processos = (int(x) for x in ([x for x in sys.argv[1:] if x != "junta"] + ["48", "0", "4"][len(sys.argv) - 1 - na_junta:]))
    conta: Counter = Counter()
    with ProcessPoolExecutor(processos) as em:
        for semente, como, achados, avisos in em.map(partial(caso, na_junta=na_junta), range(primeira, primeira + quantos)):
            if achados or avisos:
                print(semente, como)
            for x in avisos:
                print("    aviso:", x)
            for tipo, nomes, texto, ponto in achados:
                conta[tipo] += 1
                print("   ", tipo, "|", " + ".join(nomes), "|", texto, ponto)
    print(dict(conta))
