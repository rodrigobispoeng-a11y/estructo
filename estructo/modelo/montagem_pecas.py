"""Em que etapa e com que nome cada peça pré-moldada é montada (PRE.17, D-4542). Sem Qt.

A viga sobe na primeira etapa em que a região dela está montada até o piso dela; o pilar, peça única, sobe inteiro na primeira em que a
região passa da base dele. O que não tem região está em todas as etapas, e por isso sobe na primeira (D-3614). O que a tabela não alcança
é montado depois da última etapa.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from estructo.modelo import etapas_montagem as em
from estructo.modelo import pecas_pre_moldadas as pc


@dataclass(frozen=True)
class PecaMontada:
    marca: str                      # do grupo de fôrma, «FV1»
    letra: str                      # dela no grupo
    peca: pc.Peca
    piso: em.Piso                   # o da viga; do pilar, o em que ele nasce
    etapa: int | None               # a ordem na tabela de etapas, a partir de 0; a última é «depois da tabela»; None = sem etapas
    regiao: str = ""                # o nome
    girada: bool = False            # PRE.15d: a ponta esquerda do desenho da peça fica na ponta final da viga

    @property
    def nome(self) -> str:
        return f"{self.marca}-{self.letra}"


@dataclass
class Etapas:
    """A etapa em que cada elemento é montado, com a leitura do edifício feita uma vez."""
    edificio: object
    pisos: dict[tuple[str, int], em.Piso] = field(init=False)
    numeros: dict[str, tuple[int, int]] = field(init=False)

    def __post_init__(self) -> None:
        self.pisos = {(p.pavimento_id, p.indice): p for p in em.pisos(self.edificio)}
        self.numeros = {}
        for (pav, _k), p in self.pisos.items():
            a, b = self.numeros.get(pav, (p.numero, p.numero))
            self.numeros[pav] = (min(a, p.numero), max(b, p.numero))
        self._por_id = {x.id: x for x, _t, _pav in em.elementos(self.edificio)}
        self._regioes = {r.id: r.nome for r in self.edificio.pre_moldado.regioes}

    @property
    def tabela(self) -> list:
        return self.edificio.pre_moldado.etapas

    def nome(self, etapa: int | None) -> str:
        if etapa is None:
            return ""
        return self.tabela[etapa].nome if etapa < len(self.tabela) else f"Depois da {self.tabela[-1].nome}"

    def regiao(self, elemento_id: str) -> str:
        x = self._por_id.get(elemento_id)
        return self._regioes.get(x.regiao, "") if x is not None else ""

    def do_piso(self, elemento_id: str, piso: int) -> int | None:
        """A da viga ou da laje no piso de número `piso`."""
        return self._primeira(elemento_id, lambda etapa, regiao, _x: etapa.montada_ate(regiao) >= piso)

    def do_pilar(self, pilar_id: str) -> int | None:
        return self._primeira(pilar_id, lambda etapa, regiao, x: em._ultimo_piso(x, regiao, etapa, self.numeros) > em.NENHUM)

    def _primeira(self, elemento_id: str, de_pe) -> int | None:
        if not self.tabela:
            return None
        x = self._por_id.get(elemento_id)
        regiao = x.regiao if x is not None and x.regiao in self._regioes else ""
        if not regiao:
            return 0
        return next((k for k, etapa in enumerate(self.tabela) if de_pe(etapa, regiao, x)), len(self.tabela))


def pecas_montadas(edificio, lista) -> list[PecaMontada]:
    """Uma por peça da obra, das vigas e dos pilares de `lista` (as peças com a fôrma da prancha), na ordem das marcas e das letras: a que se
    repete sai uma vez por repetição, com a letra e a etapa dela."""
    etapas, grupos = Etapas(edificio), pc.grupos(lista)
    return [x for g, marca in zip(grupos, pc.marcas(grupos)) for p, primeiro, _ultimo in pc.nomes_na_montagem(g, marca)
            for x in da_peca(etapas, marca, p, primeiro.rsplit("-", 1)[1], pc.girada_em_relacao(p, g.peca))]


def da_peca(etapas: Etapas, marca: str, p, primeira: str, girada: bool = False) -> list[PecaMontada]:
    """As da peça `p` do modelo, uma por repetição. `primeira`: a letra da primeira."""
    saida, ja = [], _ordem(primeira) - 1
    for n, k in enumerate((p.repeticoes or (1,)) if p.elemento == pc.VIGA else (1,)):
        piso = etapas.pisos[(p.pavimento_id, k)]
        etapa = etapas.do_pilar(p.elemento_id) if p.elemento == pc.PILAR else etapas.do_piso(p.elemento_id, piso.numero)
        saida.append(PecaMontada(marca, pc.letra(ja + n), p, piso, etapa, etapas.regiao(p.elemento_id), girada))
    return saida


@dataclass(frozen=True)
class LajesDaEtapa:
    """O que uma planta de montagem de painéis ou de vigotas mostra (D-4544): as lajes que sobem numa etapa, em algumas repetições do pavimento."""
    etapa: int | None
    repeticoes: tuple[int, ...]
    vezes: int                          # repetições do pavimento no edifício
    sobem: frozenset[str]
    de_pe: frozenset[str] = frozenset()     # lajes já montadas em todas as `repeticoes`
    fora: frozenset[str] = frozenset()      # vigas, pilares e lajes de peças que em alguma delas ainda não subiram


def lajes_das_posicoes(posicoes, pavimento_id: str) -> dict[str, set[int]]:
    """Id da laje do pavimento → as repetições em que ela tem painéis das `posicoes` (`pecas_alveolares.PosicaoPainel`), para `das_lajes`."""
    saida: dict[str, set[int]] = {}
    for pav_id, vez, laje, _i in (x for p in posicoes for x in p.ocorrencias):
        if pav_id == pavimento_id:
            saida.setdefault(laje, set()).add(vez)
    return saida


def marcas_das_lajes(posicoes, pavimento_id: str, vez: int) -> dict[str, dict[int, str]]:
    """Id da laje → {índice do painel nela: marca dele} na repetição `vez` do pavimento."""
    saida: dict[str, dict[int, str]] = {}
    for p in posicoes:
        for pav_id, k, laje, i in p.ocorrencias:
            if (pav_id, k) == (pavimento_id, vez):
                saida.setdefault(laje, {})[i] = p.nome
    return saida


def das_lajes(edificio, pavimento, lajes, etapas: Etapas) -> list[LajesDaEtapa]:
    """Uma por etapa em que sobe alguma das `lajes` (ids) do `pavimento`; as repetições em que sobem as mesmas ficam juntas. Sem etapas, uma só.
    Com `lajes` num dicionário, {id: repetições em que ela é de peças}: a exceção pode trocar o tipo da laje numa delas."""
    from estructo.modelo import alveolares as al
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.pre_moldado import e_pre_moldado
    numeros = {k: p.numero for (pav, k), p in etapas.pisos.items() if pav == pavimento.id}
    vezes = len(numeros)
    onde = lajes if isinstance(lajes, dict) else {x: set(numeros) for x in lajes}
    if not etapas.tabela or not e_pre_moldado(edificio):
        return [LajesDaEtapa(None, tuple(k for k in sorted(numeros) if any(k in ks for ks in onde.values())), vezes, frozenset(onde))]
    quando = {(x, k): etapas.do_piso(x, numeros[k]) for x, ks in onde.items() for k in ks}
    iguais: dict[tuple, list[int]] = {}
    for k in sorted(numeros):
        for etapa in sorted({quando[x, k] for x in onde if k in onde[x]}):
            iguais.setdefault((etapa, frozenset(x for x in onde if quando.get((x, k)) == etapa)), []).append(k)
    for v in pavimento.vigas:
        for k, n in numeros.items():
            if pc._pre_moldada(pt.ler(v, pavimento.id, k)):         # o moldado no local sai em todas: a tabela não diz quando ele é feito
                quando[v.id, k] = etapas.do_piso(v.id, n)
    for laje in pavimento.lajes:                                     # a de peças de outro tipo, que tem a planta dela
        if laje.id not in onde and (al.e_de_paineis(laje) or laje.tipo == "Treliçada"):
            quando.update({(laje.id, k): etapas.do_piso(laje.id, n) for k, n in numeros.items()})
    for q in edificio.pilares:
        if pc._pre_moldada(q):
            quando.update({(q.id, k): etapas.do_pilar(q.id) for k in numeros})
    saida = []
    for (etapa, sobem), ks in iguais.items():
        saida.append(LajesDaEtapa(etapa, tuple(ks), vezes, sobem, frozenset(x for x in onde if all(k in onde[x] and quando[x, k] < etapa for k in ks)),
                                  frozenset(x for (x, k), quando_sobe in quando.items() if k in ks and quando_sobe > etapa)))
    return sorted(saida, key=lambda x: (x.etapa, x.repeticoes))


def de_desenho_igual(edificio, pavimento, plantas: list[LajesDaEtapa], lajes: dict[str, set[int]]) -> list[LajesDaEtapa]:
    """As `plantas` de painéis separadas pelas repetições em que eles ficam no mesmo lugar, com os mesmos cortes, faixas no local e capa: a exceção dá a uma
    repetição a distribuição dela, às vezes com as mesmas marcas em outra ordem (D-4545). `lajes`, como em `das_lajes`."""
    from estructo.modelo import pavimento_tipo as pt
    por_id = {x.id: x for x in pavimento.lajes}

    def anel(pontos):
        return tuple((round(x, 4), round(y, 4)) for x, y in pontos)

    def desenho(laje_id: str, k: int) -> tuple:
        laje = pt.ler(por_id[laje_id], pavimento.id, k)
        n = laje.nervura
        return (laje_id, round(laje.espessura, 4), round(n.capa, 4), n.armacao, tuple(map(anel, n.faixas_moldadas)),
                tuple((anel(q.contorno), tuple(map(anel, q.furos)), round(q.corte_0, 4), round(q.corte_1, 4)) for q in n.paineis))
    saida = []
    for p in plantas:
        iguais: dict[frozenset, list[int]] = {}
        for k in p.repeticoes:
            iguais.setdefault(frozenset(desenho(x, k) for x in p.sobem | p.de_pe if k in lajes[x]), []).append(k)
        saida += [replace(p, repeticoes=tuple(ks), sobem=frozenset(x for x in p.sobem if ks[0] in lajes[x])) for ks in iguais.values()]
    return saida


def nome_das_letras(marca: str, letras) -> str:
    """O nome com as letras de várias peças iguais: «FV1-a», «FV1-a/b/c» e, de quatro seguidas em diante, «FV1-a..f»."""
    return f"{marca}-{resumo_das_letras(letras, '/')}"


def resumo_das_letras(letras, separador: str = ", ") -> str:
    ordem = sorted(set(letras), key=lambda x: (len(x), x))
    numeros = [_ordem(x) for x in ordem]
    partes, i = [], 0
    while i < len(ordem):
        j = i
        while j + 1 < len(ordem) and numeros[j + 1] == numeros[j] + 1:
            j += 1
        partes += [f"{ordem[i]}..{ordem[j]}"] if j - i >= 3 else ordem[i:j + 1]
        i = j + 1
    return separador.join(partes)


def _ordem(letra: str) -> int:
    k = 0
    for c in letra:
        k = 26 * k + ord(c) - ord("a") + 1
    return k
