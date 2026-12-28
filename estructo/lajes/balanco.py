"""γn da laje maciça em balanço com menos de 19 cm (NBR 6118:2023, 13.2.4.1 e Tabela 13.2; D-4172 e D-4173). Sem Qt; m.

γn = 1,95 − 0,05·h (h em cm), nos esforços solicitantes de cálculo. Como o TQS (medido nas faixas FAN/FAP de 13 lajes de quatro obras):
- é balanço a laje maciça com 30 % ou mais do contorno em bordo livre (critério `lajes_balanco_fracao_livre`); a nervurada e a treliçada, não;
- o γn vale na laje inteira, nas duas faces, e também no momento mínimo de cálculo.
- bordo livre é o que não corre sobre viga, muro ou cortina nem está num pilar; a junta com outra laje, sem viga embaixo, conta como livre;
- a rampa e a laje marcada como patamar de escada (`Laje.patamar`) não são balanço, como no TQS. A sem marca segue a regra dos 30 %, a
  favor da segurança: na OBRA-4 o TQS trata como balanço o patamar que não tem a marca no LDF.
D-4173: a mesma regra na laje protendida (`gamas_da_rpu`: a passiva de ELU e o cortante das estações da RPU sobre a laje em balanço) e na
punção (`gama_n_no_pilar`: a reação e os momentos)."""
from __future__ import annotations

import dataclasses
import math

H_SEM_GAMA_N = 0.19      # m (Tabela 13.2)
H_MINIMA = 0.10          # m, a menor laje em balanço da norma
CRITERIO = "lajes_balanco_fracao_livre"
FOLGA_CORTE = 0.01       # m, do corte da RPU dentro da laje: menos que isso é só o encosto das bordas


def gama_n(h: float) -> float:
    """γn da Tabela 13.2 para a espessura `h`. Abaixo de 10 cm a norma não dá valor (não admite a laje): segue a mesma reta, mais alta."""
    return max(1.0, 1.95 - 5.0 * h) if h < H_SEM_GAMA_N - 1e-9 else 1.0


def fracao_livre(laje, pavimento, pilares=()) -> float:
    """Fração do contorno da `laje` (lida da ocorrência) em bordo livre. `pilares`: os polígonos das seções na planta."""
    from shapely import STRtree
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    from estructo.lajes import volvente
    from estructo.modelo import contorno_lajes as cl
    pts = [tuple(map(float, q[:2])) for q in laje.contorno]
    if len(pts) < 3 or laje.rampa or laje.patamar:
        return 0.0
    linha = LineString([*pts, pts[0]])
    if linha.length <= 1e-6:
        return 0.0
    faixas = cl._faixas_laterais(pavimento.vigas, ())
    apoiado = cl.apoio_por_lado(pts, faixas)
    lados = list(zip(pts, pts[1:] + pts[:1]))
    folga = cl.FOLGA_APOIO
    outros = [Polygon(p).buffer(folga) for p in pilares if len(p) >= 3]
    outros += [LineString(eixo).buffer(meia + folga) for _motivo, eixo, meia in volvente._linhas_rigidas(pavimento) if len(eixo) > 1]
    arvore = STRtree(outros) if outros else None
    livre = 0.0
    for (a, b), sobre_viga in zip(lados, apoiado):
        comprimento = math.dist(a, b)
        resto = comprimento - sobre_viga
        if resto <= folga:
            continue
        lado = LineString([a, b])
        perto = [outros[i] for i in arvore.query(lado)] if arvore is not None else []
        nos_outros = lado.intersection(unary_union(perto)).length if perto else 0.0
        livre += max(resto - nos_outros, 0.0)
    return livre / linha.length


def e_macica(laje) -> bool:
    """A laje a que o γn se aplica: maciça e com menos de 19 cm."""
    return laje.tipo == "Maciça" and laje.nervura is None and gama_n(float(laje.espessura)) > 1.0


def gamas_do_pavimento(edificio, pavimento, fracao: float, lajes=None, pilares=None) -> dict[str, float]:
    """{id da laje: γn} das maciças em balanço com menos de 19 cm entre as `lajes` (todas as do pavimento sem elas). `pilares`: os polígonos
    das seções na planta, já lidos."""
    finas = [q for q in (pavimento.lajes if lajes is None else lajes) if len(q.contorno) >= 3 and e_macica(q)]
    if not finas:
        return {}
    if pilares is None:
        from estructo.lajes.processamento import _pilares_da_planta
        pilares = [q[2] for q in _pilares_da_planta(edificio, pavimento)]
    return {q.id: gama_n(float(q.espessura)) for q in finas if fracao_livre(q, pavimento, pilares) >= fracao - 1e-9}


def fracao_do_criterio(projeto, edificio, pavimento) -> float:
    from estructo import criterios as cr
    return float(cr.valor_efetivo(CRITERIO, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                                  pavimento=pavimento.id).valor)


def gama_n_no_pilar(laje, pavimento, poligono, gamas: dict[str, float]) -> float:
    """D-4173: o γn da punção do pilar: o da `laje` verificada e, se ela também tem menos de 19 cm, o das outras maciças em balanço que tocam
    o pilar (duas lajes da mesma altura na linha do pilar: a verificada é só a primeira pelo nome). `gamas`: as de `gamas_do_pavimento`."""
    from shapely.geometry import Polygon
    if not gamas or not e_macica(laje):
        return 1.0
    pilar = Polygon(poligono)
    return max([1.0, *(gamas[q.id] for q in pavimento.lajes
                       if q.id in gamas and (q.id == laje.id or Polygon(q.contorno).distance(pilar) <= 1e-3))])


def gamas_da_rpu(pavimento, rpu, env, gamas: dict[str, float]) -> list[float]:
    """D-4173: o γn de cada estação da envoltória da RPU: o maior das lajes em balanço que o corte dela cruza. A estação sem laje (sobre a
    viga entre duas) toma o maior das vizinhas, e o γn vai uma estação além da laje de cada lado: o negativo da borda do apoio é o da laje em
    balanço. A laje fora da altura da protendida (degrau maior que a espessura) não conta, como na seção da RPU (D-1519)."""
    n = len(env.s)
    if not gamas:
        return [1.0] * n
    from shapely import STRtree
    from shapely.geometry import LineString, Polygon

    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes import esforcos_rpu as er
    referencia = el.laje_da_rpu(pavimento, rpu)
    lajes = [q for q in pavimento.lajes if len(q.contorno) >= 3 and el.na_altura_da_laje(q, referencia)]
    if not any(q.id in gamas for q in lajes):
        return [1.0] * n
    poligonos = [Polygon(q.contorno).buffer(0) for q in lajes]
    arvore = STRtree(poligonos)
    regioes = er.regioes_da_rpu(pavimento, rpu)
    lidos: list[float | None] = []
    for p, t in zip(env.pontos, env.tangentes):
        valor = None
        for contorno, _parcela, giro in regioes:
            g = math.radians(giro)
            u = (-t[0] * math.sin(g) - t[1] * math.cos(g), t[0] * math.cos(g) - t[1] * math.sin(g))      # direção do corte
            for t0, t1 in er._intervalos_no_poligono(p, u, contorno):
                corte = LineString([(p[0] + q * u[0], p[1] + q * u[1]) for q in (t0, t1)])
                for i in arvore.query(corte):
                    if corte.intersection(poligonos[i]).length > FOLGA_CORTE:
                        valor = max(valor or 1.0, gamas.get(lajes[i].id, 1.0))
        lidos.append(valor)
    cheios = []
    for i, v in enumerate(lidos):
        if v is None:
            antes = next((q for q in reversed(lidos[:i]) if q is not None), 1.0)
            v = max(antes, next((q for q in lidos[i + 1:] if q is not None), 1.0))
        cheios.append(v)
    return [max(cheios[max(i - 1, 0):i + 2]) for i in range(n)]


def com_gama_n(proc, valor: float):
    """A grelha resolvida `proc` com os fatores das combinações de ELU multiplicados por `valor`: os esforços de cálculo saem com o γn."""
    from estructo.fundacoes.blocos import cargas as cb
    if valor <= 1.0:
        return proc
    combinacoes = [dataclasses.replace(c, parcelas=tuple((caso, f * valor) for caso, f in c.parcelas)) if c.finalidade == cb.ELU else c
                   for c in proc.combinacoes]
    return dataclasses.replace(proc, combinacoes=combinacoes)


__all__ = ["CRITERIO", "H_MINIMA", "H_SEM_GAMA_N", "com_gama_n", "e_macica", "fracao_do_criterio", "fracao_livre", "gama_n",
           "gama_n_no_pilar", "gamas_da_rpu", "gamas_do_pavimento"]
