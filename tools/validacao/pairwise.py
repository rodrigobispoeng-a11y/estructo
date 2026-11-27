"""Gerador combinatório t-wise (pairwise com t = 2; 3-wise nos grupos que interagem) determinístico e com restrições.

Camada C5 do plano de validação independente (`docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md`, seção C5; item VI.1).

O que garante:
- **cobertura t-wise:** toda combinação de t níveis de t fatores diferentes que respeita as restrições aparece em pelo
  menos um caso (conferida por `faltantes`, independente do gerador);
- **restrições declaradas:** nenhum caso viola uma restrição. Uma restrição diz os fatores que lê e uma função desses
  valores; ela fica escrita na matriz gravada (descrição), para não esconder um caso válido (plano, C5);
- **determinismo:** mesma lista de fatores, mesmas restrições, mesma força e mesma semente dão a mesma matriz, em
  qualquer máquina (só `random.Random(semente)` e ordens fixas; nada de `hash()` de texto, que muda por processo).

Algoritmo: guloso no estilo AETG (Cohen, Dalal, Fredman e Patton, "The AETG system: an approach to testing based on
combinatorial design", IEEE Trans. Software Eng. 23(7), 1997). A cada caso, gera `candidatos` casos que partem de uma
combinação ainda não coberta, completa os outros fatores em ordem sorteada escolhendo o nível que cobre mais
combinações novas (empate pelo sorteio) e fica com o que cobre mais. Não busca o mínimo absoluto de casos (problema
NP-difícil); o tamanho fica na ordem do AETG, o que basta para rodar o mesmo conjunto também no TQS.

Escolha registrada no diário do VI.1: gerador próprio em vez do PICT ou do `allpairspy` (o plano admite os dois), para
ter 3-wise só num grupo, restrições como funções Python e a matriz idêntica no Windows e no Linux sem dependência nova.
"""
from __future__ import annotations

import itertools
import json
import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

SEMENTE_PADRAO = 20261126   # data da aprovação do plano (VI.0); trocar a semente gera outra matriz igualmente válida
CANDIDATOS_PADRAO = 30


@dataclass(frozen=True)
class Fator:
    """Um critério (ou outra entrada) com os níveis a combinar. Os níveis são valores serializáveis em JSON."""
    nome: str
    niveis: tuple

    def __post_init__(self) -> None:
        if not self.nome:
            raise ValueError("fator sem nome")
        if len(self.niveis) < 1:
            raise ValueError(f"fator {self.nome}: precisa de pelo menos um nível")
        if len(set(map(_chave_nivel, self.niveis))) != len(self.niveis):
            raise ValueError(f"fator {self.nome}: níveis repetidos")


@dataclass(frozen=True)
class Restricao:
    """Combinação proibida ou exigida. `valida(*valores dos fatores, na ordem de `fatores`)` devolve True quando o caso
    é admitido. Só é avaliada quando todos os fatores que ela lê já têm valor."""
    descricao: str
    fatores: tuple[str, ...]
    valida: Callable[..., bool] = field(compare=False)

    def admite(self, caso: dict) -> bool:
        if not all(f in caso for f in self.fatores):
            return True
        return bool(self.valida(*(caso[f] for f in self.fatores)))


@dataclass
class Matriz:
    fatores: tuple[Fator, ...]
    forca: int
    semente: int
    restricoes: tuple[Restricao, ...]
    casos: list[dict]
    impossiveis: list[tuple]     # combinações que nenhuma completação válida alcança (as restrições juntas as proíbem)

    def para_json(self) -> dict:
        return {
            "forca": self.forca,
            "semente": self.semente,
            "fatores": [{"nome": f.nome, "niveis": list(f.niveis)} for f in self.fatores],
            "restricoes": [{"descricao": r.descricao, "fatores": list(r.fatores)} for r in self.restricoes],
            "impossiveis": [[[n, v] for n, v in t] for t in self.impossiveis],
            "casos": [{f.nome: c[f.nome] for f in self.fatores} for c in self.casos],
        }

    def gravar(self, caminho: str | Path, **cabecalho) -> None:
        """Grava a matriz em JSON (pasta `docs/validacao/pairwise/`, plano C5), com um cabeçalho livre (elemento, data,
        modelo-base). Ordem e formatação fixas: o arquivo só muda quando a matriz muda."""
        dados = dict(cabecalho)
        dados.update(self.para_json())
        Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _chave_nivel(v) -> str:
    """Chave estável e comparável de um nível (1 e 1.0 e True são diferentes aqui)."""
    return f"{type(v).__name__}:{v!r}"


def _admite(caso: dict, restricoes: Sequence[Restricao]) -> bool:
    return all(r.admite(caso) for r in restricoes)


def combinacoes(fatores: Sequence[Fator], forca: int, restricoes: Sequence[Restricao] = ()) -> list[tuple]:
    """Todas as combinações t-wise exigidas: tuplas ((fator, nível), ...) em ordem fixa, já sem as que uma restrição
    cujos fatores estão todos na tupla proíbe."""
    nomes = [f.nome for f in fatores]
    if len(set(nomes)) != len(nomes):
        raise ValueError("fatores com nome repetido")
    if not 1 <= forca <= len(fatores):
        raise ValueError(f"força {forca} fora de 1..{len(fatores)}")
    saida = []
    for grupo in itertools.combinations(fatores, forca):
        for valores in itertools.product(*(f.niveis for f in grupo)):
            t = tuple((f.nome, v) for f, v in zip(grupo, valores))
            if _admite(dict(t), restricoes):
                saida.append(t)
    return saida


def _chave_tupla(t: tuple) -> tuple:
    return tuple((n, _chave_nivel(v)) for n, v in t)


def faltantes(casos: Iterable[dict], fatores: Sequence[Fator], forca: int,
              restricoes: Sequence[Restricao] = ()) -> list[tuple]:
    """Combinações t-wise exigidas que nenhum caso cobre. Conferência independente do gerador (usada nos testes)."""
    cobertas = set()
    nomes = [f.nome for f in fatores]
    for c in casos:
        for grupo in itertools.combinations(nomes, forca):
            cobertas.add(tuple((n, _chave_nivel(c[n])) for n in grupo))
    return [t for t in combinacoes(fatores, forca, restricoes) if _chave_tupla(t) not in cobertas]


def gerar(fatores: Sequence[Fator], forca: int = 2, restricoes: Sequence[Restricao] = (),
          semente: int = SEMENTE_PADRAO, candidatos: int = CANDIDATOS_PADRAO) -> Matriz:
    """Matriz t-wise determinística que respeita as restrições. Ver o cabeçalho do módulo."""
    fatores = tuple(fatores)
    restricoes = tuple(restricoes)
    for r in restricoes:
        desconhecidos = set(r.fatores) - {f.nome for f in fatores}
        if desconhecidos:
            raise ValueError(f"restrição «{r.descricao}» lê fatores inexistentes: {sorted(desconhecidos)}")
    exigidas = combinacoes(fatores, forca, restricoes)
    pendentes = {_chave_tupla(t): t for t in exigidas}      # dict: ordem de inserção fixa
    rng = random.Random(semente)
    nomes = [f.nome for f in fatores]
    por_nome = {f.nome: f for f in fatores}
    casos: list[dict] = []
    impossiveis: list[tuple] = []

    def novas(caso: dict) -> int:
        n = 0
        for grupo in itertools.combinations([x for x in nomes if x in caso], forca):
            if tuple((g, _chave_nivel(caso[g])) for g in grupo) in pendentes:
                n += 1
        return n

    def ganho(caso: dict, nome: str, valor) -> int:
        """Combinações pendentes que (nome, valor) fecha com os fatores já escolhidos."""
        outros = [x for x in nomes if x in caso]
        n = 0
        for grupo in itertools.combinations(outros, forca - 1):
            t = sorted([(g, caso[g]) for g in grupo] + [(nome, valor)], key=lambda p: nomes.index(p[0]))
            if _chave_tupla(tuple(t)) in pendentes:
                n += 1
        return n

    def completar(semente_tupla: tuple) -> dict | None:
        caso = dict(semente_tupla)
        if not _admite(caso, restricoes):
            return None
        resto = [x for x in nomes if x not in caso]
        rng.shuffle(resto)
        for nome in resto:
            opcoes = []
            for v in por_nome[nome].niveis:
                caso[nome] = v
                if _admite(caso, restricoes):
                    opcoes.append((ganho({k: w for k, w in caso.items() if k != nome}, nome, v), rng.random(), v))
                del caso[nome]
            if not opcoes:
                return None
            opcoes.sort(key=lambda o: (-o[0], o[1]))
            caso[nome] = opcoes[0][2]
        return caso

    def existe_completacao(parcial: dict, resto: list[str]) -> dict | None:
        """Busca exaustiva (em profundidade, ordem fixa) de um caso válido que contém `parcial`: decide com certeza
        se uma combinação é impossível quando o guloso falha."""
        if not _admite(parcial, restricoes):
            return None
        if not resto:
            return dict(parcial)
        nome, demais = resto[0], resto[1:]
        for v in por_nome[nome].niveis:
            parcial[nome] = v
            achado = existe_completacao(parcial, demais)
            del parcial[nome]
            if achado is not None:
                return achado
        return None

    while pendentes:
        chaves = list(pendentes)
        alvo = pendentes[chaves[0]]           # o 1º candidato sempre parte da combinação pendente mais antiga
        melhor, melhor_n = None, 0
        for i in range(max(1, candidatos)):
            base = alvo if i == 0 else pendentes[chaves[rng.randrange(len(chaves))]]
            caso = completar(base)
            if caso is None and i == 0:
                caso = existe_completacao(dict(alvo), [x for x in nomes if x not in dict(alvo)])
                if caso is None:
                    break                     # as restrições juntas proíbem a combinação
            if caso is None:
                continue
            n = novas(caso)
            if n > melhor_n:
                melhor, melhor_n = caso, n
        if melhor is None:
            impossiveis.append(alvo)
            del pendentes[chaves[0]]
            continue
        casos.append({n: melhor[n] for n in nomes})
        for grupo in itertools.combinations(nomes, forca):
            pendentes.pop(tuple((g, _chave_nivel(melhor[g])) for g in grupo), None)
    return Matriz(fatores, forca, semente, restricoes, casos, impossiveis)


# ------------------------------------------------------------------ níveis a partir do catálogo de critérios (plano C5)
def niveis_do_criterio(definicao) -> tuple:
    """Níveis de um critério do catálogo pela regra do plano (C5, «Níveis de cada fator»): escolha = todas as opções;
    sim/não = os dois valores; número = mínimo admitido, padrão e máximo admitido (sem repetir). Lista, texto, cor e
    fonte não têm regra geral: o item VI.5 de cada elemento escolhe os níveis à mão (ValueError aqui)."""
    t = definicao.tipo
    if t == "escolha":
        return tuple(definicao.opcoes)
    if t == "sim/não":
        return (definicao.padrao, not definicao.padrao)
    if t == "número":
        vals = []
        for v in (definicao.minimo, definicao.padrao, definicao.maximo):
            if not any(abs(v - w) <= 1e-12 * max(1.0, abs(w)) for w in vals):
                vals.append(v)
        return tuple(vals)
    raise ValueError(f"critério {definicao.chave} ({t}): níveis do pairwise escolhidos à mão no item do elemento")


def fatores_do_catalogo(chaves: Sequence[str], niveis_manuais: dict | None = None) -> tuple[Fator, ...]:
    """Fatores a partir das chaves do catálogo `estructo.criterios`; `niveis_manuais` substitui a regra geral."""
    from estructo.criterios import POR_CHAVE
    niveis_manuais = niveis_manuais or {}
    saida = []
    for k in chaves:
        niveis = niveis_manuais.get(k)
        if niveis is None:
            niveis = niveis_do_criterio(POR_CHAVE[k])
        saida.append(Fator(k, tuple(niveis)))
    return tuple(saida)
