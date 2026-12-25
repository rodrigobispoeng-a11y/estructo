"""SE.7b: as fundações do edifício numa lista só, para o editor da janela da interação e para o relatório. Sem Qt."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from estructo.fundacoes.interacao import perfis
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

BLOCO, SAPATA, TUBULAO, ESTACA_RADIER = "Bloco sobre estacas", "Sapata", "Tubulão", "Estaca do radier"
TIPOS = (BLOCO, SAPATA, TUBULAO, ESTACA_RADIER)
NOMES = {perfis.DUAS: "Média ponderada das duas mais próximas", perfis.TODAS: "Média ponderada de todas", perfis.SIMPLES: "Média simples de todas",
         perfis.PROXIMA: "A mais próxima"}


@dataclass(frozen=True)
class Fundacao:
    id: str
    nome: str
    tipo: str                                         # um de TIPOS
    pavimento_id: str
    pilares: tuple[str, ...]                          # nomes; na estaca do radier, o do radier
    dimensoes: str
    fundo: float                                      # m, cota do fundo (bloco, sapata, base do tubulão ou ponta da estaca)
    centro: tuple[float, float]                       # m, o ponto que se compara com os furos
    contorno: tuple[tuple[float, float], ...]         # m, planta
    circulos: tuple[tuple[float, float, float], ...]  # x, y e raio: as estacas e o fuste
    elemento: Any
    dono: str = ""                                    # id da laje do radier


def _n(v: float, casas: int = 0) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, casas)


def _lados(contorno) -> str:
    xs, ys = zip(*contorno)
    return f"{_n(100 * (max(xs) - min(xs)))} × {_n(100 * (max(ys) - min(ys)))} cm"


def do_edificio(projeto, edificio) -> list[Fundacao]:
    """Na ordem dos pavimentos e de lançamento."""
    from estructo.criterios import valor_efetivo
    from estructo.geometria.poligonos import centroide
    from estructo.modelo import blocos as mb
    from estructo.modelo import desnivel_do_nivel
    from estructo.modelo import sapatas as sm
    from estructo.modelo import tubuloes as mt
    nome = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
    saida = []
    for pav in edificio.pavimentos:
        for b in getattr(pav, "blocos", ()) or ():
            estacas = mb.estacas_na_planta(b)
            contorno = mb.contorno_na_planta(b)
            if not estacas or not contorno:
                continue
            c = tuple(sum(q[k] for _e, q in estacas) / len(estacas) for k in (0, 1))
            saida.append(Fundacao(b.id, b.nome, BLOCO, pav.id, tuple(nome[i] for i in b.pilares if i in nome),
                                  f"{len(estacas)} ø{_n(100 * estacas[0][0].diametro)} cm; {_lados(b.contorno)}", mb.cota_do_topo(b, pav.cota) - b.altura, c,
                                  tuple(contorno), tuple((*q, e.diametro / 2.0) for e, q in estacas), b))
        for s in getattr(pav, "sapatas", ()) or ():
            if s.contorno:
                contorno = sm.contorno_na_planta(s)
                saida.append(Fundacao(s.id, s.nome, SAPATA, pav.id, tuple(nome[i] for i in s.pilares if i in nome), f"{s.tipo}; {_lados(s.contorno)}",
                                      sm.cota_do_topo(s, pav.cota) - s.altura, tuple(centroide(contorno)), tuple(contorno), (), s))
        for t in getattr(pav, "tubuloes", ()) or ():
            saida.append(Fundacao(t.id, t.nome, TUBULAO, pav.id, tuple(nome[i] for i in t.pilares if i in nome),
                                  f"ø{_n(100 * t.fuste)} / ø{_n(100 * t.base)} cm × {_n(t.comprimento, 1)} m", mt.cota_do_topo(t, pav.cota) - t.comprimento,
                                  tuple(t.origem), tuple(mt.circulo(t, t.base)), ((*t.origem, t.fuste / 2.0),), t))
        for laje in pav.lajes:
            for e in getattr(laje, "estacas", ()) or ():
                comprimento = e.comprimento or float(valor_efetivo("estacas_comprimento", projeto.criterios, edificio.norma, edificio=edificio.id,
                                                                   elemento=laje.id).valor)
                cabeca = pav.cota - desnivel_do_nivel(pav, laje.nivel_auxiliar) - laje.rebaixo - laje.espessura + e.embutimento
                saida.append(Fundacao(e.id, e.nome, ESTACA_RADIER, pav.id, (laje.nome,), f"ø{_n(100 * e.diametro)} cm × {_n(comprimento, 1)} m",
                                      cabeca - comprimento, (e.x, e.y), (), ((e.x, e.y, e.diametro / 2.0),), e, laje.id))
    return saida


def criterio_do_edificio(projeto, edificio) -> str:
    from estructo.criterios import valor_efetivo
    return tuple(NOMES)[round(float(valor_efetivo("portico_molas_sondagens", projeto.criterios, edificio.norma, edificio=edificio.id).valor))]


def escolha(edificio, fundacao: Fundacao) -> str:
    """A escolha da fundação por extenso."""
    s = getattr(fundacao.elemento, "sondagem", "")
    if not s:
        return "Do edifício"
    furo = next((f.nome for pav in edificio.pavimentos for f in pav.sondagens if f.id == s), None)
    return NOMES.get(s) or furo or "Furo apagado"


def furos_da(fundacao: Fundacao, furos, padrao: str) -> list[tuple[perfis.Perfil, float]]:
    """Os furos que valem na fundação e os pesos, os que o cálculo usa; [] quando não há."""
    try:
        return perfis.pesos(furos, fundacao.centro, *perfis.da_fundacao(fundacao.elemento, padrao))
    except ValueError:
        return []


def com_escolha_propria(projeto, edificio) -> list[tuple[str, str]]:
    """[(escolha, nomes das fundações)] das que não seguem o critério do edifício, para o relatório."""
    grupos: dict[str, list[str]] = {}
    for f in do_edificio(projeto, edificio):
        if f.elemento.sondagem:
            grupos.setdefault(escolha(edificio, f), []).append(f.nome if f.tipo != ESTACA_RADIER else f"{f.nome} ({f.pilares[0]})")
    return [(k, ", ".join(v)) for k, v in grupos.items()]


def linhas_fixadas(edificio) -> list[tuple[str, str]]:
    """[(furo e camada, linhas das tabelas)] das camadas com linha escolhida."""
    from estructo.fundacoes.interacao import tabelas
    saida = []
    for c, s in ((c, s) for pav in edificio.pavimentos for s in pav.sondagens for c in s.camadas):
        valem = tabelas.validas(c.tipo, c.linhas)
        partes = [f"{nome}: " + "; ".join(f"{tabelas.GRANDEZAS[g]}, {valem[k]}" for g in tabelas.DO_TIPO[t] if (k := tabelas.chave(t, g)) in valem)
                  for t, nome in tabelas.TIPOS.items() if any(k.startswith(f"{t}.") for k in valem)]
        if partes:
            saida.append((f"{s.nome}, de {_n(c.topo, 2)} a {_n(c.base, 2)} m", ". ".join(partes)))
    return saida
