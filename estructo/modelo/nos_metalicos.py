"""Nós da estrutura metálica (MET.20g, pedido do Eng. Rodrigo de 25/12/2026: criar o edifício por nós e barras em 3D, como no CYPE 3D). Sem Qt.

A ponta de toda barra, viga e pilar é um nó, achado pela geometria. Só fica guardado no edifício (`Edificio.nos_metalicos`) o nó que diz algo a
mais: o vínculo externo, as cargas ou o lugar de um ponto ainda sem barra. Força Z e carga vertical são positivas para baixo, como na carga
pontual da planta (D-462); as outras, no sentido dos eixos do edifício.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

from estructo.modelo import barras_metalicas as bm
from estructo.modelo.elementos import NATUREZAS_CARGA, _novo_id

Ponto3 = tuple[float, float, float]
PREFIXO = "N"
MESMO_NO = 0.02                  # m: pontos a até isto são o mesmo nó, como no pórtico
AUTOMATICO, LIVRE, ENGASTADO, ARTICULADO, OUTRO = "Automático", "Livre", "Engastado", "Articulado", "Personalizado"
VINCULOS = (AUTOMATICO, LIVRE, ENGASTADO, ARTICULADO, OUTRO)
GRAUS = ("X", "Y", "Z", "Giro X", "Giro Y", "Giro Z")
_RESTRICOES = {ENGASTADO: (True,) * 6, ARTICULADO: (True, True, True, False, False, False), LIVRE: (False,) * 6}
COMPONENTES = ("fx", "fy", "fz", "mx", "my", "mz")


@dataclass
class CargaNoNo:
    natureza: str = NATUREZAS_CARGA[0]
    caso: str = ""                   # id do caso do usuário; vazio = o padrão da natureza (D-460)
    fx: float = 0.0                  # kN
    fy: float = 0.0
    fz: float = 0.0                  # para baixo
    mx: float = 0.0                  # kN·m, em volta dos eixos do edifício
    my: float = 0.0
    mz: float = 0.0

    @property
    def nula(self) -> bool:
        return not any(getattr(self, c) for c in COMPONENTES)

    @property
    def forca(self) -> Ponto3:
        """Nos eixos do edifício, com o Z para cima."""
        return self.fx, self.fy, -self.fz

    @property
    def momento(self) -> Ponto3:
        return self.mx, self.my, self.mz


@dataclass
class NoMetalico:
    nome: str = "N1"
    id: str = field(default_factory=_novo_id)
    ponto: Ponto3 = (0.0, 0.0, 0.0)
    vinculo: str = AUTOMATICO        # automático: apoio só na ponta de barra que chega ao nível mais baixo (D-3142)
    restricoes: tuple[bool, ...] = (False,) * 6          # do vínculo personalizado, na ordem de GRAUS
    cargas: list[CargaNoNo] = field(default_factory=list)
    revisao: int = 0

    @property
    def presos(self) -> tuple[bool, ...] | None:
        """Os movimentos impedidos; None no automático."""
        return tuple(self.restricoes) if self.vinculo == OUTRO else _RESTRICOES.get(self.vinculo)

    @property
    def conta_na_analise(self) -> bool:
        return self.vinculo != AUTOMATICO or any(not c.nula for c in self.cargas)


@dataclass(frozen=True)
class NoVisto:
    """Um nó da estrutura: o guardado ou o que nasce da ponta de uma peça."""
    nome: str
    ponto: Ponto3
    pecas: tuple[str, ...] = ()      # ids das que terminam nele
    guardado: NoMetalico | None = None


def construir_no(dados: dict, construir) -> NoMetalico:
    dados = {**dados, **{c: tuple(dados[c]) for c in ("ponto", "restricoes") if isinstance(dados.get(c), list)}}
    if isinstance(dados.get("cargas"), list):
        dados["cargas"] = [construir(CargaNoNo, c, "carga do nó") for c in dados["cargas"]]
    return construir(NoMetalico, dados, "nó")


def validar_no(n: NoMetalico, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    nome, saida = n.nome if isinstance(n.nome, str) and n.nome.strip() else "Nó", []

    def erro(campo: str, texto: str) -> None:
        saida.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {texto}", chave=f"no:{campo}:{n.id}"))
    if nome == "Nó":
        erro("nome", "nó sem nome.")
    if not (isinstance(n.ponto, (tuple, list)) and len(n.ponto) == 3
            and all(isinstance(c, (int, float)) and math.isfinite(c) and abs(c) < 1e9 for c in n.ponto)) or abs(n.ponto[2]) > bm.COTA_MAXIMA:
        erro("ponto", "coordenada inválida.")
    if n.vinculo not in VINCULOS:
        erro("vinculo", f"vínculo desconhecido ({n.vinculo}).")
    if len(n.restricoes) != 6 or not all(isinstance(r, bool) for r in n.restricoes):
        erro("restricoes", "movimentos impedidos inválidos.")
    for c in n.cargas:
        if c.natureza not in NATUREZAS_CARGA or not all(isinstance(getattr(c, k), (int, float)) and math.isfinite(getattr(c, k))
                                                        for k in COMPONENTES):
            erro("cargas", "carga inválida.")
    return saida


# --- achar os nós ---------------------------------------------------------------------------------------------------
class _Grade:
    """Pontos agrupados a até `MESMO_NO`, sem comparar todos com todos."""

    def __init__(self) -> None:
        self.celulas: dict[tuple, list[int]] = {}
        self.pontos: list[Ponto3] = []

    def achar(self, p) -> int | None:
        i, j, k = (math.floor(c / MESMO_NO) for c in p)
        perto = [q for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for q in self.celulas.get((i + a, j + b, k + c), ())]
        melhor = min(perto, key=lambda q: math.dist(self.pontos[q], p), default=None)
        return melhor if melhor is not None and math.dist(self.pontos[melhor], p) <= MESMO_NO else None

    def por(self, p) -> int:
        k = self.achar(p)
        if k is None:
            k = len(self.pontos)
            self.pontos.append(tuple(p))
            self.celulas.setdefault(tuple(math.floor(c / MESMO_NO) for c in p), []).append(k)
        return k


def nos(edificio, pecas=None) -> list[NoVisto]:
    """Todos os nós: os guardados e as pontas das peças. O nó sem nome guardado leva o primeiro número livre, de baixo para cima, então pode
    mudar quando a estrutura muda. `pecas`: as de `aplicacoes.vista_de_trabalho.pecas`, quando já estão à mão."""
    if pecas is None:
        from estructo.aplicacoes.vista_de_trabalho import pecas as ler
        pecas = ler(edificio)
    grade, chegam = _Grade(), {}
    guardados = {}
    for n in edificio.nos_metalicos:
        guardados.setdefault(grade.por(n.ponto), n)
    for x in pecas:
        for p in (x.a, x.b):
            ids = chegam.setdefault(grade.por(p), [])
            if x.id not in ids:
                ids.append(x.id)
    usados, k = {n.nome for n in edificio.nos_metalicos}, 0
    ordem = sorted(range(len(grade.pontos)), key=lambda i: tuple(round(grade.pontos[i][c], 3) for c in (2, 1, 0)))
    nomes = {}
    for i in ordem:
        if i in guardados:
            nomes[i] = guardados[i].nome
            continue
        k += 1
        while f"{PREFIXO}{k}" in usados:
            k += 1
        nomes[i] = f"{PREFIXO}{k}"
    return [NoVisto(nomes[i], tuple(c + 0.0 for c in grade.pontos[i]), tuple(chegam.get(i, ())), guardados.get(i)) for i in ordem]


def no_em(edificio, ponto, vistos=None) -> NoVisto | None:
    return next((n for n in (nos(edificio) if vistos is None else vistos) if math.dist(n.ponto, ponto) <= MESMO_NO), None)


def soltos(edificio) -> list[NoMetalico]:
    """Os guardados sem peça que passe por eles."""
    from estructo.aplicacoes.vista_de_trabalho import pecas
    ps = pecas(edificio) if edificio.nos_metalicos else []
    return [n for n in edificio.nos_metalicos if not any(distancia(n.ponto, x.a, x.b) <= MESMO_NO for x in ps)]


def distancia(p, a, b) -> float:
    """Do ponto ao trecho reto de a a b."""
    d = [y - x for x, y in zip(a, b)]
    n2 = sum(c * c for c in d)
    t = min(1.0, max(0.0, sum((q - x) * c for q, x, c in zip(p, a, d)) / n2)) if n2 else 0.0
    return math.dist(p, [x + t * c for x, c in zip(a, d)])


def das_barras(edificio, ids) -> list[str]:
    """Os nós guardados em que só chegam barras de `ids`: acompanham o que se faz com elas."""
    ids, saida = set(ids), []
    if not any(b.id in ids for b in edificio.barras_metalicas):
        return saida
    for n in edificio.nos_metalicos:
        chegam = {b.id for b in edificio.barras_metalicas if distancia(n.ponto, b.inicio, b.fim) <= MESMO_NO}
        if n.id not in ids and chegam and chegam <= ids:
            saida.append(n.id)
    return saida


# --- comandos -------------------------------------------------------------------------------------------------------
def criar_no(edificio, ponto):
    """O nó que ainda não tem barra."""
    from estructo.modelo import comandos as cm
    ja = no_em(edificio, ponto)
    if ja is not None:
        raise cm.ComandoRecusado(f"o nó {ja.nome} já está nesse ponto")
    return cm.criar(edificio, NoMetalico(_nome_livre(edificio), ponto=tuple(float(c) for c in ponto)))


def _nome_livre(edificio) -> str:
    """Acima de todos os números à vista, para nenhum nó da tela trocar de nome."""
    maiores = [int(n.nome[1:]) for n in nos(edificio) if n.nome[:1] == PREFIXO and n.nome[1:].isdigit()]
    return f"{PREFIXO}{max(maiores, default=0) + 1}"


def definir(edificio, pontos, vinculo: str, restricoes=None, cargas=()):
    """O vínculo e as cargas dos nós de `pontos`, guardando os que ainda não eram. O nó que volta ao automático, sem carga e com peça, deixa de
    ser guardado."""
    from estructo.modelo import comandos as cm
    vistos, criados, alterados, apagados = nos(edificio), [], [], []
    cargas = [c for c in cargas if not c.nula]
    for ponto in pontos:
        v = no_em(edificio, ponto, vistos)
        if v is None:
            raise cm.ComandoRecusado("não há nó nesse ponto")
        base = v.guardado or NoMetalico(v.nome, ponto=v.ponto)
        novo = replace(base, vinculo=vinculo, restricoes=tuple(restricoes or (False,) * 6), cargas=copy.deepcopy(cargas))
        if v.guardado is None:
            if novo.conta_na_analise:
                criados.append(novo)
        elif v.pecas and not novo.conta_na_analise:
            apagados.append(v.guardado.id)
        elif novo != v.guardado:
            alterados.append(novo)
    return _juntar(edificio, f"Vínculo e cargas de {len(list(pontos))} nó(s)", criados, alterados, apagados)


def _juntar(edificio, descricao, criados=(), alterados=(), apagados=()):
    from estructo.modelo import comandos as cm
    n0 = len(edificio.nos_metalicos)
    entradas = [cm.Entrada(x.id, "NoMetalico", "", n0 + k, x) for k, x in enumerate(criados)]
    mudam = [d for x in alterados for d in cm.alterar(edificio, x.id, vinculo=x.vinculo, restricoes=x.restricoes, cargas=x.cargas).alterados]
    saem = cm.apagar(edificio, apagados).apagados if apagados else ()
    if not (entradas or mudam or saem):
        raise cm.ComandoRecusado("nada muda nos nós escolhidos")
    return cm.Diferenca(descricao, edificio.id, criados=tuple(entradas), alterados=tuple(mudam), apagados=tuple(saem))


def apagar_nos(edificio, pontos):
    """Os nós saem com as barras que chegam a eles. Pilar e viga são do pavimento e não saem por aqui."""
    from estructo.modelo import comandos as cm
    vistos = [n for n in nos(edificio) if any(math.dist(n.ponto, p) <= MESMO_NO for p in pontos)]
    barras = {b.id for b in edificio.barras_metalicas}
    for n in vistos:
        if set(n.pecas) - barras:
            raise cm.ComandoRecusado(f"ao nó {n.nome} chega um pilar ou uma viga: apague a peça")
    ids = list(dict.fromkeys([*(n.guardado.id for n in vistos if n.guardado is not None), *(i for n in vistos for i in n.pecas)]))
    if not ids:
        raise cm.ComandoRecusado("escolha o nó a apagar")
    return cm.apagar(edificio, ids)


def mover_no(edificio, ponto, destino):
    """O nó muda de lugar e as pontas ligadas a ele vão junto. O pilar é vertical e do pavimento: anda inteiro, com as pontas que chegam ao longo
    dele, e só em planta. A viga também só anda em planta."""
    from estructo.modelo import comandos as cm
    ponto, destino = (tuple(float(c) for c in p) for p in (ponto, destino))
    d = [b - a for a, b in zip(ponto, destino)]
    if math.dist(ponto, destino) < 1e-6:
        raise cm.ComandoRecusado("o nó já está nesse ponto")
    depois = copy.deepcopy(edificio)
    from estructo.aplicacoes.vista_de_trabalho import pecas
    trechos = pecas(edificio)
    colunas = {x.id for x in trechos if x.tipo == "Pilar" and distancia(ponto, x.a, x.b) <= MESMO_NO}
    eixos = [(x.a, x.b) for x in trechos if x.id in colunas]

    def vai(p) -> bool:
        return math.dist(p, ponto) <= MESMO_NO or any(distancia(p, a, b) <= MESMO_NO for a, b in eixos)

    def novo(p):
        return tuple(a + b + 0.0 for a, b in zip(p, d))
    vigas = {}                                             # id → os vértices do eixo que andam
    for x in trechos:
        if x.tipo == "Viga":
            vigas.setdefault(x.id, set()).update(p[:2] for p in (x.a, x.b) if vai(p))
    vigas = {i: ps for i, ps in vigas.items() if ps}
    if abs(d[2]) > 1e-6 and (colunas or vigas):
        raise cm.ComandoRecusado("a cota do pilar e da viga é a do pavimento: mude-a em Dados do edifício, ou lance a peça como barra")
    if colunas:
        for f in (f for pav in edificio.pavimentos for f in (*pav.sapatas, *pav.blocos, *pav.tubuloes) if colunas & set(f.pilares)):
            raise cm.ComandoRecusado(f"o pilar tem a fundação {f.nome}: mova-o na planta, com ela")
    for b in depois.barras_metalicas:
        b.inicio, b.fim = (novo(p) if vai(p) else p for p in (b.inicio, b.fim))
        if b.comprimento < bm.COMPRIMENTO_MINIMO:
            raise cm.ComandoRecusado(f"a barra {b.nome} ficaria sem comprimento")
    for n in depois.nos_metalicos:
        n.ponto = novo(n.ponto) if vai(n.ponto) else n.ponto
    from estructo.modelo.cargas_3d import defeito_do_plano
    for c in depois.cargas_de_plano:                       # MET.35: os vértices no nó vão com ele
        c.pontos = [novo(p) if vai(p) else p for p in c.pontos]
        if defeito_do_plano(c):
            raise cm.ComandoRecusado(f"a carga {c.nome} tem um vértice neste nó e deixaria de ser plana: apague-a ou mova o painel inteiro")
    for p in depois.pilares:
        if p.id in colunas:
            p.x, p.y = p.x + d[0], p.y + d[1]
    for v in (v for pav in depois.pavimentos for v in pav.vigas if v.id in vigas):
        v.pontos = [(q[0] + d[0], q[1] + d[1]) if any(math.dist(q, e) <= v.b / 2 + MESMO_NO for e in vigas[v.id]) else q for q in v.pontos]
    if (outro := no_em(depois, destino)) is not None and sum(math.dist(n.ponto, destino) <= MESMO_NO for n in depois.nos_metalicos) > 1:
        raise cm.ComandoRecusado(f"o nó {outro.nome} já está nesse ponto e os dois têm vínculo ou carga")
    dif = cm.diferenca_entre(edificio, depois, "Mover o nó")
    if dif.sem_mudanca:
        raise cm.ComandoRecusado("não há nó nesse ponto")
    return dif


def copiar(edificio, ids, vetor, vezes: int = 1, perfil: str = "", padroes=(), modo: str = "Automático"):
    """`vezes` cópias das peças a cada `vetor`; com `perfil`, uma barra liga cada nó à cópia dele, como as longarinas entre os pórticos (`modo` é o de `lancar`).
    Pilar e viga são do pavimento e só se copiam em planta."""
    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo.modelo import comandos as cm
    from estructo.modelo.cargas_3d import planos_das_pecas
    vezes, vetor = int(vezes), tuple(float(c) for c in vetor)
    if vezes < 1 or math.hypot(*vetor) < bm.COMPRIMENTO_MINIMO:
        raise cm.ComandoRecusado("informe a distância e o número de cópias")
    ids = [i for i in dict.fromkeys(ids)]
    tipos = {i: cm.localizar(edificio, i)[0] for i in ids}
    if not ids:
        raise cm.ComandoRecusado("escolha as peças a copiar")
    do_piso = [i for i, t in tipos.items() if t not in ("BarraMetalica", "NoMetalico", "CargaDePlano", "ConjuntoMetalico")]
    if do_piso and abs(vetor[2]) > 1e-6:
        raise cm.ComandoRecusado("pilares e vigas são do pavimento e só se copiam em planta")
    ids += [i for i in (*das_barras(edificio, ids), *cjm_inteiros(edificio, ids), *planos_das_pecas(edificio, ids)) if i not in tipos]
    escolhidas = [x for x in av.pecas(edificio) if x.id in tipos]
    if not escolhidas:
        raise cm.ComandoRecusado("escolha as peças a copiar")
    pontos = _Grade()
    for x in escolhidas:
        pontos.por(x.a)
        pontos.por(x.b)
    depois = copy.deepcopy(edificio)
    for k in range(1, vezes + 1):
        passo = [k * c for c in vetor]
        ja = {_chave(x.a, x.b) for x in av.pecas(depois)}
        repetida = next((x for x in escolhidas if _chave(_mais(x.a, passo), _mais(x.b, passo)) in ja), None)
        if repetida is not None:
            raise cm.ComandoRecusado(f"já existe uma peça onde cairia a cópia de {repetida.nome}")
        dif = cm.copiar(edificio, ids, passo[0], passo[1], nomear=_nomeador(depois, edificio, padroes))
        for e in dif.criados:
            if e.tipo == "BarraMetalica":
                bm.transladar(e.objeto, 0.0, 0.0, passo[2])
            elif e.tipo == "NoMetalico":
                e.objeto.ponto = _mais(e.objeto.ponto, (0.0, 0.0, passo[2]))
            elif e.tipo in ("ConjuntoMetalico", "CargaDePlano"):
                e.objeto.pontos = [_mais(p, (0.0, 0.0, passo[2])) for p in e.objeto.pontos]
            _acrescentar(depois, e, cm)
    if perfil:
        for k in range(1, vezes + 1):
            for p in pontos.pontos:
                a, b = _mais(p, [(k - 1) * c for c in vetor]), _mais(p, [k * c for c in vetor])
                if abs(p[2] - min(i.cota for i in edificio.instancias())) <= MESMO_NO and abs(vetor[2]) < 1e-6:
                    continue                                                  # as bases não se ligam
                try:
                    dif = av.lancar(depois, a, b, perfil, modo, padroes=padroes)
                except cm.ComandoRecusado:
                    continue                                                  # já há peça entre os dois
                for e in dif.criados:
                    _acrescentar(depois, e, cm)
    return cm.diferenca_entre(edificio, depois, f"Copiar {len(tipos)} peça(s) {vezes} vez(es)")


def cjm_inteiros(edificio, ids) -> list[str]:
    from estructo.modelo.conjuntos_metalicos import inteiros
    return inteiros(edificio, ids)


def _mais(p, d) -> Ponto3:
    return tuple(round(a + b, 9) + 0.0 for a, b in zip(p, d))


def _chave(a, b) -> frozenset:
    return frozenset(tuple(round(c, 2) + 0.0 for c in p) for p in (a, b))


def _acrescentar(edificio, entrada, cm) -> None:
    cm._lista(edificio, entrada.tipo, entrada.pavimento_id).append(entrada.objeto)  # noqa: SLF001


def _nomeador(depois, edificio, padroes):
    """O próximo número de cada tipo, contando as cópias anteriores."""
    from estructo.modelo.conjuntos_metalicos import proximo_nome as da_macro
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    novos: dict[str, set] = {}
    def nomear(obj, usados):
        tipo = type(obj).__name__
        if tipo in ("BarraMetalica", "NoMetalico"):
            lista = depois.barras_metalicas if tipo == "BarraMetalica" else depois.nos_metalicos
            letra = bm.PREFIXO if tipo == "BarraMetalica" else PREFIXO
            ja = {x.nome for x in lista} | novos.setdefault(tipo, set())
            if tipo == "NoMetalico":
                ja |= {n.nome for n in nos(depois)}
            k = 1
            while f"{letra}{k}" in ja:
                k += 1
            novos[tipo].add(f"{letra}{k}")
            return f"{letra}{k}"
        if tipo == "CargaDePlano":                          # MET.35
            ja, k = {c.nome for c in depois.cargas_de_plano} | novos.setdefault(tipo, set()), 1
            while f"CP{k}" in ja:
                k += 1
            novos[tipo].add(f"CP{k}")
            return f"CP{k}"
        if tipo == "ConjuntoMetalico":
            ja = [c.nome for c in depois.conjuntos_metalicos] + sorted(novos.setdefault(tipo, set()))
            nome = da_macro(depois, obj.tipo)
            while nome in ja:
                nome += "'"
            novos[tipo].add(nome)
            return nome
        rotulo = {"Pilar": "Pilar", "Viga": "Viga"}.get(tipo)
        ja = [*usados, *(p.nome for p in depois.pilares)] if tipo == "Pilar" else [*usados, *(v.nome for pv in depois.pavimentos for v in pv.vigas)] \
            if tipo == "Viga" else list(usados)
        ja += sorted(novos.setdefault(tipo, set()))
        nome = proximo_titulo(padrao_do_tipo(list(padroes), rotulo), ja) if rotulo else obj.nome
        while nome in ja:
            nome += "'"
        novos[tipo].add(nome)
        return nome
    return nomear


# --- mover, girar, espelhar -----------------------------------------------------------------------------------------
def transladar(n: NoMetalico, dx: float, dy: float) -> None:
    n.ponto = (n.ponto[0] + dx, n.ponto[1] + dy, n.ponto[2])


def transformar_em_planta(n: NoMetalico, ponto) -> None:
    """O lugar, as forças horizontais e os momentos giram com a planta. O vínculo personalizado fica nos eixos do edifício."""
    o = ponto((0.0, 0.0))

    def vetor(x, y):
        q = ponto((x, y))
        return q[0] - o[0], q[1] - o[1]
    n.ponto = (*ponto(n.ponto[:2]), n.ponto[2])
    ux, uy = vetor(1.0, 0.0), vetor(0.0, 1.0)
    sinal = 1.0 if ux[0] * uy[1] - ux[1] * uy[0] > 0 else -1.0             # no espelho o momento troca de sentido
    for c in n.cargas:
        c.fx, c.fy = vetor(c.fx, c.fy)
        c.mx, c.my = (sinal * m for m in vetor(c.mx, c.my))
        c.mz *= sinal
