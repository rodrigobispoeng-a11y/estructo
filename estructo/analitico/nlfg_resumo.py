"""NLFG.2 (VI.12): o resultado do pórtico não linear em linhas de relatório, por combinação e por elemento (lance de pilar
ou viga). Só arruma o que o `analitico.nlfg` calculou, nada de cálculo novo. Sem Qt; EI/EIc sem unidade, mm."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.analitico import nlfg

PASSA, NAO_PASSA, SEM_VERIFICACAO, INSTAVEL = "passa", "não passa", "sem verificação", "sem equilíbrio"


@dataclass(frozen=True)
class LinhaCombinacao:
    nome: str
    rigidez_pilares: float | None        # média de EI/EIc (My e Mz)
    rigidez_vigas: float | None          # média de EI/EIc, flexão vertical
    deslocamento: float | None           # maior deslocamento horizontal de um nó, mm (cargas de ELU ÷ γf3)
    cota: float | None                   # a do nó, m
    aproveitamento: float | None         # maior S/R; inf: a força normal está fora da curva
    rompidas: int
    situacao: str
    erro: str = ""


@dataclass(frozen=True)
class LinhaElemento:
    tipo: str                            # nlfg.PILAR | nlfg.VIGA
    elemento_id: str
    nome: str
    local: str                           # pavimento (do lance: o do topo)
    rigidez_media: float | None
    rigidez_minima: float | None
    aproveitamento: float | None         # None: alguma barra sem verificação e nenhuma acima de 1
    combinacao: str                      # a do aproveitamento
    barras: int
    rompidas: int                        # barras acima de 1 em alguma combinação
    situacao: str
    planta_id: str = ""
    local_id: str = ""                   # chave do lance («planta#ocorrência») ou da planta


@dataclass(frozen=True)
class LinhaTrecho:
    """Um pedaço do elemento na combinação do maior aproveitamento dele (ou na pedida)."""
    inicio: float                        # viga: posição no eixo, m; pilar: altura acima da base do lance, m
    fim: float
    combinacao: str
    normal: float                        # compressão +, kN
    my: float                            # maior das duas pontas, em módulo, kN·m
    mz: float
    rigidez_y: float | None
    rigidez_z: float | None              # None nas vigas (fica a do modelo)
    aproveitamento: float | None


@dataclass(frozen=True)
class Resumo:
    combinacoes: tuple[LinhaCombinacao, ...]
    elementos: tuple[LinhaElemento, ...]                       # envoltória de todas as combinações
    por_combinacao: dict[str, tuple[LinhaElemento, ...]]
    avisos: tuple[str, ...]
    resultados: tuple = ()                                     # os `ResultadoNLFG`, para os trechos

    def trechos(self, linha: LinhaElemento, combinacao: str | None = None) -> list[LinhaTrecho]:
        """Os pedaços do elemento em ordem, do início da viga ou da base do lance."""
        pior: dict[tuple[float, float], LinhaTrecho] = {}
        for r in self.resultados:
            origem = {b.id: o.intervalo for b in r.snapshot.barras for o in b.origem[:1]}
            meus = [b for b, (t, el, local) in r.elementos.items()
                    if (t, el, local) == (linha.tipo, linha.elemento_id, linha.local_id)]
            base = min((origem[b][0] for b in meus), default=0.0) if linha.tipo == nlfg.PILAR else 0.0
            for c in r.combinacoes:
                if c.erro is not None or combinacao not in (None, c.combinacao):
                    continue
                for b in meus:
                    chave = (round(origem[b][0] - base, 6), round(origem[b][1] - base, 6))
                    a = c.aproveitamento.get(b)
                    if chave in pior and (a or 0.0) <= (pior[chave].aproveitamento or 0.0):
                        continue
                    e, ei, eic = c.esforcos[b], c.rigidez.get(b), r.ei_bruta[b]
                    pior[chave] = LinhaTrecho(
                        *chave, c.combinacao, (e[0] - e[6]) / 2.0, max(abs(e[4]), abs(e[10])), max(abs(e[5]), abs(e[11])),
                        None if ei is None else float(ei[0] / eic[0]),
                        None if ei is None or ei[1] is None else float(ei[1] / eic[1]), a)
        return [pior[k] for k in sorted(pior)]

    def contagem(self) -> dict[str, int]:
        saida = dict.fromkeys((PASSA, NAO_PASSA, SEM_VERIFICACAO), 0)
        for e in self.elementos:
            saida[e.situacao] += 1
        return saida

    @property
    def ok(self) -> bool:
        return bool(self.elementos) and all(e.situacao == PASSA for e in self.elementos) and all(
            c.situacao == PASSA for c in self.combinacoes)


def montar(edificio, resultados: list[nlfg.ResultadoNLFG]) -> Resumo:
    combinacoes = [_combinacao(r, c) for r in resultados for c in r.combinacoes]
    por = {c.combinacao: tuple(_elementos(edificio, [(r, [c])])) for r in resultados for c in r.combinacoes}
    todos = _elementos(edificio, [(r, r.combinacoes) for r in resultados])
    avisos = dict.fromkeys(a for r in resultados for a in r.avisos)
    return Resumo(tuple(combinacoes), tuple(todos), por, tuple(avisos), tuple(resultados))


def _combinacao(r: nlfg.ResultadoNLFG, c: nlfg.ResultadoCombinacao) -> LinhaCombinacao:
    if c.erro is not None:
        return LinhaCombinacao(c.combinacao, None, None, None, None, None, 0, INSTAVEL, c.erro)
    no, d = max(((n, math.hypot(v[0], v[1])) for n, v in c.deslocamentos.items()), key=lambda x: x[1])
    pior = max(c.aproveitamento.values(), default=None)
    fora = any(b not in c.aproveitamento for b in r.tipos)
    return LinhaCombinacao(c.combinacao, *(None if m is None else float(m) for m in (
        r.media(nlfg.PILAR, c.combinacao), r.media(nlfg.VIGA, c.combinacao))), 1000.0 * d,
                           r.snapshot.no(no).z, pior, len(c.rompidas),
                           NAO_PASSA if c.rompidas else SEM_VERIFICACAO if fora else PASSA)


def _elementos(edificio, partes) -> list[LinhaElemento]:
    """Uma linha por elemento, os que não passam primeiro. `partes` = [(resultado, combinações dele)]."""
    nomes = {p.id: p.nome for p in edificio.pilares}
    nomes.update((v.id, v.nome) for p in edificio.pavimentos for v in p.vigas)
    plantas = {p.id: (i, p.nome) for i, p in enumerate(edificio.pavimentos)}
    rigidez, piores, faltam, barras, rompidas = {}, {}, set(), {}, {}
    for r, combs in partes:
        for b, chave in r.elementos.items():
            barras.setdefault(chave, set()).add(b)
        for c in combs:
            for b, chave in r.elementos.items():
                a = c.aproveitamento.get(b)
                if a is None:
                    faltam.add(chave)
                else:
                    if chave not in piores or a > piores[chave][0]:
                        piores[chave] = (a, c.combinacao)
                    if a > 1.0 + 1e-6:
                        rompidas.setdefault(chave, set()).add(b)
                if b in c.rigidez and c.erro is None:
                    (ey, ez), (by, bz) = c.rigidez[b], r.ei_bruta[b]
                    rigidez.setdefault(chave, []).extend([ey / by] if ez is None else [ey / by, ez / bz])
    saida = []
    for chave, bs in barras.items():
        tipo, el, local = chave
        planta, _, ocorrencia = local.partition("#")
        ordem, nome_planta = plantas.get(planta, (0, planta))
        q, n = rigidez.get(chave), len(rompidas.get(chave, ()))
        pior = piores.get(chave)
        situacao = NAO_PASSA if n else SEM_VERIFICACAO if chave in faltam or pior is None else PASSA
        saida.append((ordem, LinhaElemento(
            tipo, el, nomes.get(el, el), nome_planta + (f" ({ocorrencia})" if ocorrencia else ""),
            float(sum(q) / len(q)) if q else None, float(min(q)) if q else None,
            None if pior is None or situacao == SEM_VERIFICACAO else pior[0],
            "" if pior is None or situacao == SEM_VERIFICACAO else pior[1], len(bs), n, situacao, planta, local)))
    peso = {NAO_PASSA: 0, SEM_VERIFICACAO: 1, PASSA: 2}
    saida.sort(key=lambda x: (peso[x[1].situacao], -(x[1].aproveitamento or 0.0), x[1].tipo, x[0], x[1].nome))
    return [e for _o, e in saida]


__all__ = ["INSTAVEL", "LinhaCombinacao", "LinhaElemento", "NAO_PASSA", "PASSA", "Resumo", "SEM_VERIFICACAO", "montar"]
