"""RS.4: o reservatório da calculadora no modelo do edifício e de volta (pedido do Eng. Rodrigo, 23/12/2026: «possibilite
integrar isso ao modelador, para que o reservatório fique vinculado a um edifício existente»). Sem Qt e sem cálculo.

- `lancar`: as paredes, a laje de fundo e a piscina (uso «Reservatório») numa diferença só, com um desfazer;
- `atualizar`: as medidas novas no reservatório lançado, no mesmo lugar e com os mesmos IDs enquanto o número de células
  não muda. O que o edifício dá por herança (solo, lençol, fck) continua herdado se o valor não mudou;
- `previa`: o edifício com a diferença aplicada numa cópia rasa, para a calculadora calcular antes de gravar.

As barras adotadas usam o nome da peça («PAR.1|a|externa»); `renomear_barras` passa as da calculadora para os nomes que
as paredes receberam no pavimento.
"""
from __future__ import annotations

import copy
import itertools

from estructo.modelo import modelos_reservatorio as mr
from estructo.modelo import piscinas as ps
from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada, localizar


def _pavimento(edificio, pavimento_id: str):
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado("o pavimento do reservatório não existe mais")
    return pav


def renomear_barras(barras: dict, de: list[str], para: list[str]) -> dict:
    """As barras adotadas com o nome das peças trocado, na ordem das listas; o que não está em `de` fica como está."""
    mapa = dict(zip(de, para))
    saida = {}
    for chave, b in (barras or {}).items():
        nome, resto = chave.split("|", 1)
        saida[f"{mapa.get(nome, nome)}|{resto}"] = list(b)
    return saida


def nomes_das_pecas(pavimento, pis) -> list[str]:
    """Paredes na ordem canônica (de cima, de baixo, verticais, divisórias horizontais), a laje de fundo e a tampa."""
    lajes = [lj.nome for lj in pavimento.lajes if lj.id in pis.lajes]
    return [p.nome for p in _na_ordem([p for p in pavimento.paredes if p.id in pis.paredes])] + lajes + ["Tampa"]


def _na_ordem(paredes: list) -> list:
    """As paredes na ordem de `modelos_reservatorio.gerar`: a de cima, a de baixo, as verticais da esquerda para a direita
    e as divisórias horizontais de baixo para cima."""
    hor = sorted((p for p in paredes if abs(p.pontos[0][1] - p.pontos[-1][1]) < 1e-4), key=lambda p: p.pontos[0][1])
    ver = sorted((p for p in paredes if abs(p.pontos[0][1] - p.pontos[-1][1]) >= 1e-4), key=lambda p: p.pontos[0][0])
    return hor[-1:] + hor[:1] + ver + hor[1:-1] if len(hor) > 1 else hor + ver


def _entradas(pav, criados) -> tuple[Entrada, ...]:
    from estructo.modelo.comandos import LISTAS
    saida, k = [], {}
    for x in criados:
        tipo = type(x).__name__
        i = k.get(tipo, len(getattr(pav, LISTAS[tipo])))
        k[tipo] = i + 1
        saida.append(Entrada(x.id, tipo, pav.id, i, x))
    return tuple(saida)


def lancar(edificio, pavimento_id: str, d: mr.DadosReservatorio, origem=(0.0, 0.0), barras: dict | None = None) -> Diferenca:
    """Cria o reservatório `d` no pavimento, com o canto externo inferior esquerdo em `origem`. ValueError com o motivo."""
    pav = _pavimento(edificio, pavimento_id)
    usados = {p.nome for p in pav.piscinas}
    if d.nome in usados:
        d = copy.copy(d)
        d.nome = ps.proximo_nome(pav.piscinas, "RES")
    g = mr.gerar(d, pav, (float(origem[0]), float(origem[1])))
    if barras:
        de = [f"PAR.{k + 1}" for k in range(len(g.paredes))] + ["LR1", "Tampa"]
        g.piscina.barras_adotadas = renomear_barras(barras, de, [p.nome for p in g.paredes] + [g.laje.nome, "Tampa"])
    return Diferenca(f"Lançar {g.piscina.nome}", edificio.id, criados=_entradas(pav, [*g.paredes, g.laje, g.piscina]))


class _Vizinhos:
    """O pavimento sem o reservatório, para `gerar` não esbarrar nos nomes dele."""

    def __init__(self, pav, pis) -> None:
        self.cota = pav.cota
        self.paredes = [p for p in pav.paredes if p.id not in pis.paredes]
        self.lajes = [x for x in pav.lajes if x.id not in pis.lajes]
        self.piscinas = [x for x in pav.piscinas if x.id != pis.id]


# campo da piscina → campo das medidas: o que se herda do edifício quando vazio
_HERDADOS = {"gama": "gama", "phi": "phi", "sobrecarga": "sobrecarga_terreno", "fck": "fck", "kv": "kv"}
# campos da piscina que as medidas não dão: ficam como estão
_FICAM = ("id", "nome", "revisao", "escadas", "enchimentos", "cortes", "gama_sat", "uso", "paredes", "lajes",
          "barras_adotadas")


def atualizar(edificio, piscina_id: str, d: mr.DadosReservatorio, barras: dict | None = None) -> Diferenca:
    """As medidas `d` no reservatório lançado, com o canto externo inferior esquerdo no lugar. `barras` (None = as que
    estão) com os nomes das peças do pavimento. ValueError se ele não é mais o retângulo de células da calculadora."""
    _tipo, pav_id, _i, pis = localizar(edificio, piscina_id)
    pav = _pavimento(edificio, pav_id)
    antes = mr.dados_do_modelo(edificio, pav, pis)
    paredes = _na_ordem([p for p in pav.paredes if p.id in pis.paredes])
    laje = next(x for x in pav.lajes if x.id in pis.lajes)
    t = paredes[0].espessura
    x0 = min(q[0] for p in paredes for q in p.pontos) - t / 2
    y0 = min(q[1] for p in paredes for q in p.pontos) - t / 2
    vizinhos = _Vizinhos(pav, pis)
    novo, velho = mr.gerar(d, vizinhos, (x0, y0)), mr.gerar(antes, vizinhos, (x0, y0))
    # o topo real pode não estar na cota da planta (tanque com solo em cima, terreno rebaixado): a diferença se mantém
    desce = min(float(p.dfs) for p in paredes) - min(p.dfs for p in novo_topo(velho)) if d.situacao == antes.situacao else 0.0
    for p in novo.paredes:
        p.dfs += desce
    novo.laje.rebaixo += desce
    mesmas = len(d.vaos_x) == len(antes.vaos_x) and len(d.vaos_y) == len(antes.vaos_y)

    alterados, criados, apagados = [], [], []

    def alterar(tipo, obj, campos):
        depois = copy.deepcopy(obj)
        for k, v in campos.items():
            setattr(depois, k, v)
        if any(getattr(obj, k) != getattr(depois, k) for k in campos):
            alterados.append(Entrada(obj.id, tipo, pav_id, antes=copy.deepcopy(obj), depois=depois))

    if mesmas:
        for p, n in zip(paredes, novo.paredes):
            # a ordem dos pontos do lançamento se mantém: ela dá o lado do título
            pts = n.pontos if p.pontos[0] <= p.pontos[-1] else n.pontos[::-1]
            alterar("Parede", p, {"pontos": [tuple(q) for q in pts], "espessura": n.espessura, "altura": n.altura,
                                  "dfs": n.dfs})
        ids = [p.id for p in paredes]
    else:
        lista = pav.paredes
        apagados = [Entrada(p.id, "Parede", pav_id, next(k for k, q in enumerate(lista) if q.id == p.id), p)
                    for p in paredes]
        ids = [p.id for p in novo.paredes]
        base = len(lista) - len(paredes)
        criados = [Entrada(p.id, "Parede", pav_id, base + k, p) for k, p in enumerate(novo.paredes)]
    alterar("Laje", laje, {"contorno": novo.laje.contorno, "espessura": novo.laje.espessura,
                           "rebaixo": novo.laje.rebaixo})
    campos = {k: v for k, v in vars(novo.piscina).items() if k not in _FICAM}
    for k, medida in _HERDADOS.items():
        if getattr(pis, k) is None and abs(getattr(d, medida) - getattr(antes, medida)) < 1e-9:
            campos[k] = None
    if d.situacao == antes.situacao:
        campos["desnivel_terreno"] = pis.desnivel_terreno
    if d.profundidade_lencol == antes.profundidade_lencol and d.situacao == antes.situacao:
        campos["nivel_agua_externo"] = pis.nivel_agua_externo
    elif d.profundidade_lencol is not None and not campos["elevada"]:
        campos["nivel_agua_externo"] = float(pav.cota) - campos["desnivel_terreno"] - d.profundidade_lencol
    if (d.vaos_x, d.vaos_y, d.parede, d.abertura, d.abertura_dist) == \
            (antes.vaos_x, antes.vaos_y, antes.parede, antes.abertura, antes.abertura_dist) and (d.tampa > 0) == (antes.tampa > 0):
        campos["aberturas"] = copy.deepcopy(pis.aberturas)          # as movidas à mão ficam onde estão
    campos["paredes"] = ids
    campos["barras_adotadas"] = copy.deepcopy(pis.barras_adotadas if barras is None else barras)
    if not mesmas and barras is None:
        campos["barras_adotadas"] = {}                              # outras peças: as barras voltam às do cálculo
    alterar("Piscina", pis, campos)
    return Diferenca(f"Alterar {pis.nome}", edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                     apagados=tuple(apagados))


def novo_topo(g: mr.ElementosReservatorio) -> list:
    """As paredes do contorno, as de topo mais alto."""
    alto = min(p.dfs for p in g.paredes)
    return [p for p in g.paredes if abs(p.dfs - alto) < 1e-9]


def previa(edificio, dif: Diferenca):
    """(edifício, pavimento, piscina) com a diferença aplicada, sem tocar no original: só o pavimento e os elementos do
    reservatório são cópias."""
    todas = (*dif.criados, *dif.alterados, *dif.apagados)
    pav = _pavimento(edificio, todas[0].pavimento_id)
    pav2, ed2 = copy.copy(pav), copy.copy(edificio)
    fora = {e.id for e in dif.apagados}
    trocas = {e.id: e.depois for e in dif.alterados}
    for tipo, campo in (("Parede", "paredes"), ("Laje", "lajes"), ("Piscina", "piscinas")):
        lista = [trocas.get(x.id, x) for x in getattr(pav, campo) if x.id not in fora]
        lista += [e.objeto for e in dif.criados if e.tipo == tipo]
        setattr(pav2, campo, lista)
    ed2.pavimentos = [pav2 if p is pav else p for p in edificio.pavimentos]
    ident = next((e.id for e in itertools.chain(dif.criados, dif.alterados) if e.tipo == "Piscina"), None)
    if ident is None:                                   # nada mudou na piscina: a das paredes alteradas
        ident = next(p.id for p in pav2.piscinas if {e.id for e in todas} & {*p.paredes, *p.lajes})
    return ed2, pav2, next(p for p in pav2.piscinas if p.id == ident)
