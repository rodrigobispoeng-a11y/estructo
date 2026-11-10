"""K.4a: peso próprio e somatório das cargas por caso e por ocorrência de planta (TOLERANCIAS item 3). Sem Qt.

Equilíbrio puro, sem modelo: é o número que os geradores (K.4b) têm de devolver como soma das cargas aplicadas e que
se compara com o somatório do TQS. Casos, como no TQS: peso próprio ("PP"), permanente adicional ("Permanente") e
variável ("Variável"). Hipóteses em DUVIDAS D-57:
- peso próprio da laje maciça: γ·h (kN/m²) sobre a área da laje (contorno menos furos e aberturas); da viga: γ·b·h
  (kN/m) no comprimento do eixo, salvo `Viga.sem_peso_proprio`; γ = critério `peso_especifico_concreto_armado`
  (25 kN/m³, NBR 6120:2019, tabela 1);
- a laje é medida pelo contorno desenhado, que vai até o eixo das vigas: o trecho de laje sobre a viga conta duas
  vezes (na laje e na viga). É a favor da segurança (carga a mais, da ordem de h·b/(b·h) da viga) e fica a conferir
  no primeiro caso comparativo;
- laje nervurada ou treliçada: peso próprio de maciça com a espessura total (γ·h), limite superior, até os campos de
  nervura (K.3d); hipótese conservadora, com aviso;
- pilares fora do somatório desta versão (o lance que pesa em cada planta fica para o K.4b, com o pórtico).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo import criterios as cr
from estructo.geometria import poligonos as pg
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

CASOS = ("PP", "Permanente", "Variável")
CASO_DA_NATUREZA = {"Permanente": "Permanente", "Variável": "Variável"}


@dataclass(frozen=True)
class Parcela:
    caso: str
    elemento_id: str
    nome: str
    descricao: str          # "peso próprio" ou a descrição/origem da carga lançada
    intensidade: float      # kN/m² (laje) ou kN/m (viga)
    medida: float           # m² ou m
    total: float            # kN


@dataclass
class Somatorio:
    pavimento_id: str
    ocorrencia: int
    parcelas: list[Parcela] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def total(self, caso: str) -> float:
        return sum((p.total for p in self.parcelas if p.caso == caso), 0.0)

    def por_caso(self) -> dict[str, float]:
        return {c: self.total(c) for c in CASOS}


def peso_especifico(projeto, edificio) -> float:
    v = cr.valor_efetivo("peso_especifico_concreto_armado", projeto.criterios, edificio.norma, edificio=edificio.id)
    return float(v.valor)


def peso_proprio_laje(laje, gama: float) -> float:
    """kN/m²: γ·h. Na nervurada e na treliçada é o limite superior (como se fosse maciça), D-57."""
    return gama * laje.espessura


def peso_proprio_viga(viga, gama: float) -> float:
    """kN/m: γ·b·h, zero com `sem_peso_proprio`."""
    return 0.0 if viga.sem_peso_proprio else gama * viga.b * viga.h


def area_da_laje(laje, aberturas: list) -> float:
    """m²: contorno menos furos e aberturas da laje (fórmula de Gauss pela `poligonos.area`)."""
    if len(laje.contorno) < 3:
        return 0.0
    vazios = [f for f in laje.furos if len(f) >= 3] + [a for a in aberturas if len(a) >= 3]
    return abs(pg.area(laje.contorno)) - sum(abs(pg.area(v)) for v in vazios)


def comprimento_da_viga(viga) -> float:
    return pg.comprimento([tuple(p) for p in viga.pontos]) if len(viga.pontos) >= 2 else 0.0


def somar(projeto, edificio, pavimento_id: str, ocorrencia: int = 1) -> Somatorio:
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    gama = peso_especifico(projeto, edificio)
    s = Somatorio(pavimento_id, ocorrencia)
    aberturas: dict[str, list] = {}
    for a in pav.aberturas:
        ra = pt.ler(a, pavimento_id, ocorrencia)
        aberturas.setdefault(ra.laje_id, []).append([tuple(q) for q in ra.contorno])
    for laje in sorted(pav.lajes, key=lambda x: x.id):
        r = pt.ler(laje, pavimento_id, ocorrencia)
        area = area_da_laje(r, aberturas.get(laje.id, []))
        if area <= 0.0:
            if r.cargas:
                s.avisos.append(f"{r.nome}: laje sem contorno; as cargas dela ficam fora do somatório")
            continue
        g = peso_proprio_laje(r, gama)
        descricao = "peso próprio"
        if r.tipo != "Maciça":
            descricao = "peso próprio como maciça (hipótese conservadora, D-57)"
            s.avisos.append(f"{r.nome}: laje {r.tipo.lower()} com peso próprio de maciça de {r.espessura * 100:g} cm "
                            "(hipótese conservadora até os campos de nervura)")
        s.parcelas.append(Parcela("PP", laje.id, r.nome, descricao, g, area, g * area))
        for c in _validas(r):
            s.parcelas.append(Parcela(CASO_DA_NATUREZA[c.natureza], laje.id, r.nome, _descricao(c), c.valor, area,
                                      c.valor * area))
    for viga in sorted(pav.vigas, key=lambda x: x.id):
        r = pt.ler(viga, pavimento_id, ocorrencia)
        comp = comprimento_da_viga(r)
        if comp <= 0.0:
            continue
        g = peso_proprio_viga(r, gama)
        if g:
            s.parcelas.append(Parcela("PP", viga.id, r.nome, "peso próprio", g, comp, g * comp))
        for c in _validas(r):
            s.parcelas.append(Parcela(CASO_DA_NATUREZA[c.natureza], viga.id, r.nome, _descricao(c), c.valor, comp,
                                      c.valor * comp))
    return s


def _validas(elemento) -> list:
    """As cargas do elemento; recusa (ValueError com o nome) modelo com carga inválida, que a validação já acusa."""
    for c in elemento.cargas:
        if not (isinstance(c, el.CargaAplicada) and c.natureza in CASO_DA_NATUREZA and isinstance(c.valor, (int, float))
                and not isinstance(c.valor, bool) and math.isfinite(c.valor)):
            raise ValueError(f"{elemento.nome}: carga inválida ({c!r}); corrija antes do somatório")
    return list(elemento.cargas)


def _descricao(c) -> str:
    if c.origem:
        o = c.origem
        return f"{o.get('tabela', '')} › {o.get('categoria', '')} › {o.get('descricao', '')}".strip(" ›")
    return c.descricao or "carga digitada"


def carga_da_biblioteca(item, arquivo: str) -> el.CargaAplicada:
    """CargaAplicada a partir de um item da biblioteca NBR 6120 (`biblioteca.CargaTabela`), com a origem gravada."""
    if item.grandeza not in ("pressao", "forca_por_comprimento"):
        raise ValueError(f"{item.descricao}: só carga por área (laje) ou linear (viga) entra direto ({item.aplicacao})")
    if item.faixa is not None:
        raise ValueError(f"{item.descricao}: carga por faixa precisa do valor da variável, não entra direto")
    return el.CargaAplicada("Variável" if item.variavel else "Permanente", float(item.valor), item.descricao,
                            {"arquivo": arquivo, "tabela": item.tabela, "categoria": item.categoria,
                             "descricao": item.descricao, "valor_arquivo": item.valor_arquivo,
                             "unidade_arquivo": item.unidade_arquivo})
