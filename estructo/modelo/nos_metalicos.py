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
    """Pontos agrupados a até `MESMO_NO`, sem comparar todos com todos. MT.1: em cubos largos, quase todo ponto só tem o dele para olhar."""
    LADO = 25 * MESMO_NO

    def __init__(self) -> None:
        self.celulas: dict[tuple, list[int]] = {}
        self.pontos: list[Ponto3] = []
        self.iguais: dict[tuple, int] = {}

    def achar(self, p) -> int | None:
        if (igual := self.iguais.get(tuple(p))) is not None:             # MT.1: as barras chegam quase todas no mesmo ponto exato
            return igual
        faixas = []
        for c in p:
            a, b = math.floor((c - 1.01 * MESMO_NO) / self.LADO), math.floor((c + 1.01 * MESMO_NO) / self.LADO)
            faixas.append((a,) if a == b else (a, b))
        perto = [(d, q) for a in faixas[0] for b in faixas[1] for c in faixas[2] for q in self.celulas.get((a, b, c), ())
                 if (d := math.dist(self.pontos[q], p)) <= MESMO_NO]
        if len(perto) < 2:
            return perto[0][1] if perto else None
        # à mesma distância fica o do cubo de `MESMO_NO` mais para trás, e nele o mais antigo
        return min(perto, key=lambda x: (x[0], tuple(math.floor(c / MESMO_NO) for c in self.pontos[x[1]]), x[1]))[1]

    def por(self, p) -> int:
        k = self.achar(p)
        if k is None:
            k = len(self.pontos)
            self.pontos.append(tuple(p))
            self.iguais[tuple(p)] = k
            self.celulas.setdefault(tuple(math.floor(c / self.LADO) for c in p), []).append(k)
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
    iguais = grade.iguais
    for x in pecas:
        for p in (x.a, x.b):
            k = iguais.get(p)
            ids = chegam.setdefault(grade.por(p) if k is None else k, [])
            if x.id not in ids:
                ids.append(x.id)
    usados, k = {n.nome for n in edificio.nos_metalicos}, 0
    chaves = [(round(z, 3), round(y, 3), round(x, 3)) for x, y, z in grade.pontos]
    ordem = sorted(range(len(chaves)), key=chaves.__getitem__)
    nomes = {}
    for i in ordem:
        if i in guardados:
            nomes[i] = guardados[i].nome
            continue
        k += 1
        while (nome := f"{PREFIXO}{k}") in usados:
            k += 1
        nomes[i] = nome
    return [NoVisto(nomes[i], (grade.pontos[i][0] + 0.0, grade.pontos[i][1] + 0.0, grade.pontos[i][2] + 0.0), tuple(chegam.get(i, ())), guardados.get(i)) for i in ordem]


def no_em(edificio, ponto, vistos=None) -> NoVisto | None:
    return next((n for n in (nos(edificio) if vistos is None else vistos) if math.dist(n.ponto, ponto) <= MESMO_NO), None)


def soltos(edificio) -> list[NoMetalico]:
    """Os guardados sem peça que passe por eles."""
    from estructo.aplicacoes.vista_de_trabalho import pecas
    ps = pecas(edificio) if edificio.nos_metalicos else []
    return [n for n in edificio.nos_metalicos if not any(distancia(n.ponto, a, b) <= MESMO_NO for x in ps for a, b in zip(x.linha, x.linha[1:]))]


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
        chegam = {b.id for b in edificio.barras_metalicas if math.dist(n.ponto, bm.ponto_em(b, bm.abscissa_de(b, n.ponto))) <= MESMO_NO}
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
    return cm.apagar(edificio, ids, propagar=True)             # a fundação sob a barra fica, sem ela


def mover_no(edificio, ponto, destino):
    """O nó muda de lugar e as pontas ligadas a ele vão junto (`mover_nos`)."""
    return mover_nos(edificio, [(ponto, destino)])


def mover_nos(edificio, pares):
    """Os nós de `pares` (ponto, destino) mudam de lugar ao mesmo tempo e as pontas ligadas vão junto. O pilar é vertical e do pavimento: anda
    inteiro, com as pontas que chegam ao longo dele, e só em planta. A viga também só anda em planta. A fundação de uma barra só acompanha o pé
    dela (D-3430)."""
    from estructo.aplicacoes.vista_de_trabalho import pecas
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cjm
    pares = [tuple(tuple(float(c) for c in p) for p in par) for par in pares]
    pares = [(a, b) for a, b in pares if math.dist(a, b) >= 1e-6]
    if not pares:
        raise cm.ComandoRecusado("o nó já está nesse ponto")
    depois, trechos = copy.deepcopy(edificio), pecas(edificio)
    grade, passos = _Grade(), []
    for a, b in pares:
        if grade.por(a) == len(passos):
            passos.append(tuple(y - x for x, y in zip(a, b)))
    colunas: dict[str, tuple] = {}                         # id do pilar → o passo dele
    eixos = [x for x in trechos if x.tipo == "Pilar"]
    for a, d in zip(grade.pontos, passos):
        for x in eixos:
            if distancia(a, x.a, x.b) <= MESMO_NO and math.dist(colunas.setdefault(x.id, d), d) > 1e-6:
                raise cm.ComandoRecusado(f"o pilar {x.nome} é vertical: os dois nós dele têm de andar juntos")
    eixos = [(x.a, x.b, colunas[x.id]) for x in eixos if x.id in colunas]

    def passo(p):
        k = grade.achar(p)
        return passos[k] if k is not None else next((d for a, b, d in eixos if distancia(p, a, b) <= MESMO_NO), None)

    def novo(p):
        d = passo(p)
        return p if d is None else tuple(a + b + 0.0 for a, b in zip(p, d))
    vigas: dict[str, dict] = {}                            # id → os vértices do eixo que andam, com o passo
    for x in trechos:
        if x.tipo == "Viga":
            for p in (x.a, x.b):
                if (d := passo(p)) is not None:
                    vigas.setdefault(x.id, {})[p[:2]] = d
    if any(abs(d[2]) > 1e-6 for d in (*colunas.values(), *(d for ps in vigas.values() for d in ps.values()))):
        raise cm.ComandoRecusado("a cota do pilar e da viga é a do pavimento: mude-a em Dados do edifício, ou lance a peça como barra")
    for f in (f for pav in edificio.pavimentos for f in (*pav.sapatas, *pav.blocos, *pav.tubuloes) if set(colunas) & set(f.pilares)):
        raise cm.ComandoRecusado(f"o pilar tem a fundação {f.nome}: mova-o na planta, com ela")
    pes = {q.id: d for q in cjm.prumos_da_fundacao(edificio) if (d := passo(q.pe)) is not None}
    for f in (f for pav in depois.pavimentos for f in (*pav.sapatas, *pav.blocos, *pav.tubuloes) if set(pes) & set(f.pilares)):
        d = pes[next(i for i in f.pilares if i in pes)]
        if any(i not in pes or math.dist(pes[i], d) > 1e-6 for i in f.pilares):
            raise cm.ComandoRecusado(f"a fundação {f.nome} também é de outro pilar: mova-a na planta")
        if abs(d[2]) > 1e-6:
            raise cm.ComandoRecusado(f"a fundação {f.nome} está no nível mais baixo: solte-a antes de mudar a cota do pé")
        cm._transladar(f, d[0], d[1])  # noqa: SLF001
    for b in depois.barras_metalicas:
        pontas = [novo(b.inicio), novo(b.fim)]
        b.transpasses = bm.transpasses_na_nova_posicao(b, *pontas)
        b.inicio, b.fim = pontas
        if b.comprimento < bm.COMPRIMENTO_MINIMO:
            raise cm.ComandoRecusado(f"a barra {b.nome} ficaria sem comprimento")
        if b.flecha and (erro := bm.erro_da_curva(b)):
            raise cm.ComandoRecusado(f"{b.nome}: {erro}")
    for n in depois.nos_metalicos:
        n.ponto = novo(n.ponto)
    from estructo.modelo.cargas_3d import defeito_do_plano
    for c in depois.cargas_de_plano:                       # MET.35: os vértices no nó vão com ele
        c.pontos = [novo(p) for p in c.pontos]
        if defeito_do_plano(c):
            raise cm.ComandoRecusado(f"a carga {c.nome} tem um vértice neste nó e deixaria de ser plana: apague-a ou mova o painel inteiro")
    for p in depois.pilares:
        if p.id in colunas:
            p.x, p.y = p.x + colunas[p.id][0], p.y + colunas[p.id][1]
    for v in (v for pav in depois.pavimentos for v in pav.vigas if v.id in vigas):
        v.pontos = [next(((q[0] + d[0], q[1] + d[1]) for e, d in vigas[v.id].items() if math.dist(q, e) <= v.b / 2 + MESMO_NO), q) for q in v.pontos]
    juntos = _Grade()
    ocupados: dict[int, str] = {}
    for n in depois.nos_metalicos:
        outro = ocupados.setdefault(juntos.por(n.ponto), n.nome)
        if outro != n.nome:
            raise cm.ComandoRecusado(f"os nós {outro} e {n.nome} ficariam no mesmo ponto, e os dois têm vínculo ou carga")
    dif = cm.diferenca_entre(edificio, depois, "Mover o nó" if len(pares) == 1 else f"Mover {len(pares)} nós")
    if not (dif.criados or dif.alterados or dif.apagados):
        raise cm.ComandoRecusado("não há nó nesse ponto")
    return dif


# --- a tabela de nós ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LinhaDaTabela:
    """Uma linha da tabela de nós depois de editada ou colada. `era`: onde o nó está no edifício; None no nó novo."""
    ponto: Ponto3
    vinculo: str = AUTOMATICO
    nome: str = ""
    era: Ponto3 | None = None


def ler_colado(texto: str) -> list[list[str]]:
    """As células de um bloco copiado de uma planilha ou de um texto: tabulação, ponto e vírgula ou espaços separam as colunas."""
    linhas = [x.strip("\r") for x in texto.split("\n")]
    sep = "\t" if "\t" in texto else ";" if ";" in texto else None
    return [[c.strip() for c in x.split(sep)] for x in linhas if x.strip()]


def numero(texto: str) -> float | None:
    """A coordenada escrita com vírgula ou com ponto decimal; None no que não é número."""
    t = texto.strip().replace(" ", "")
    if "," in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def da_tabela(edificio, linhas):
    """(diferença, quantas linhas novas caíram em nó que já existe) da tabela: num comando só, move os nós que mudaram de lugar com as pontas
    ligadas, cria os novos e troca os vínculos. As cargas dos nós ficam."""
    from estructo.modelo import comandos as cm
    linhas = list(linhas)
    pares = [(x.era, x.ponto) for x in linhas if x.era is not None and math.dist(x.era, x.ponto) >= 1e-6]
    depois = copy.deepcopy(edificio)
    if pares:
        cm.aplicar(depois, mover_nos(edificio, pares))
    vistos, repetidos = nos(depois), 0
    grade, por_indice = _Grade(), {}
    for v in vistos:
        por_indice[grade.por(v.ponto)] = v
    usados = {n.nome for n in depois.nos_metalicos} | {x.nome for x in linhas if x.era is not None}          # os nomes que a tabela mostra
    k = max((int(n[1:]) for n in usados if n[:1] == PREFIXO and n[1:].isdigit()), default=0)
    for x in linhas:
        i = grade.achar(x.ponto)
        v = por_indice.get(i)
        if v is None:                                      # novo
            nome = x.nome.strip()
            if not nome or nome in usados:
                k += 1
                while f"{PREFIXO}{k}" in usados:
                    k += 1
                nome = f"{PREFIXO}{k}"
            usados.add(nome)
            n = NoMetalico(nome, ponto=tuple(float(c) for c in x.ponto), vinculo=x.vinculo)
            depois.nos_metalicos.append(n)
            por_indice[grade.por(n.ponto)] = NoVisto(nome, n.ponto, (), n)
            continue
        if x.era is None:
            repetidos += 1
            if x.vinculo == AUTOMATICO:
                continue
        atual = v.guardado.vinculo if v.guardado is not None else AUTOMATICO
        if x.vinculo == atual:
            continue
        if v.guardado is None:
            n = NoMetalico(x.nome if x.era is not None and x.nome else v.nome, ponto=v.ponto, vinculo=x.vinculo)
            depois.nos_metalicos.append(n)
            por_indice[i] = replace(v, guardado=n)
        else:
            n = v.guardado
            n.vinculo = x.vinculo
            n.restricoes = n.restricoes if x.vinculo == OUTRO else (False,) * 6
            if v.pecas and not n.conta_na_analise:
                depois.nos_metalicos.remove(n)
                por_indice[i] = replace(v, guardado=None)
    dif = cm.diferenca_entre(edificio, depois, "Tabela de nós")
    if not (dif.criados or dif.alterados or dif.apagados):
        raise cm.ComandoRecusado("nada mudou na tabela" if not repetidos else "já há nó em todos os pontos colados")
    return dif, repetidos


def copiar(edificio, ids, vetor, vezes: int = 1, perfil: str = "", padroes=(), modo: str = "Automático"):
    """`vezes` cópias das peças a cada `vetor`; com `perfil`, uma barra liga cada nó à cópia dele, como as longarinas entre os pórticos (`modo` é o de `lancar`).
    Pilar e viga são do pavimento e só se copiam em planta."""
    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo.modelo import ajuste_de_pecas as aj
    from estructo.modelo import comandos as cm
    from estructo.modelo.cargas_3d import planos_das_pecas
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo.modelo import pecas_soldadas as ps
    vezes, vetor = int(vezes), tuple(float(c) for c in vetor)
    if vezes < 1 or math.hypot(*vetor) < bm.COMPRIMENTO_MINIMO:
        raise cm.ComandoRecusado("informe a distância e o número de cópias")
    pedidas = len(set(ids))
    ids = aj.com_o_que_vai_junto(edificio, ids)                               # MET.34: as chapas, os parafusos, as soldas e as ligações
    tipos = {i: cm.localizar(edificio, i)[0] for i in ids}
    if not ids:
        raise cm.ComandoRecusado("escolha as peças a copiar")
    do_piso = [i for i, t in tipos.items() if t not in ("BarraMetalica", "NoMetalico", "CargaDePlano", "ConjuntoMetalico", "ChapaMetalica", "ParafusosMetalicos", "SoldaMetalica", "LigacaoMetalica")]
    if do_piso and abs(vetor[2]) > 1e-6:
        raise cm.ComandoRecusado("pilares e vigas são do pavimento e só se copiam em planta")
    ids += [i for i in (*das_barras(edificio, ids), *cjm_inteiros(edificio, ids), *planos_das_pecas(edificio, ids)) if i not in tipos]
    escolhidas = [x for x in av.pecas(edificio) if x.id in tipos]
    if not escolhidas and not any(t in ("ChapaMetalica", "ParafusosMetalicos") for t in tipos.values()):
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
        dif = cm.copiar.__wrapped__(edificio, ids, passo[0], passo[1], nomear=aj.nomeador(depois, padroes, edificio))
        aj.nomes_das_macros(dif)
        for e in dif.criados:
            if e.tipo == "BarraMetalica":
                bm.transladar(e.objeto, 0.0, 0.0, passo[2])
            elif e.tipo == "NoMetalico":
                e.objeto.ponto = _mais(e.objeto.ponto, (0.0, 0.0, passo[2]))
            elif e.tipo in ("ConjuntoMetalico", "CargaDePlano"):
                e.objeto.pontos = [_mais(p, (0.0, 0.0, passo[2])) for p in e.objeto.pontos]
            elif e.tipo in ("ChapaMetalica", "ParafusosMetalicos"):
                ps.transladar(e.objeto, 0.0, 0.0, passo[2])
            elif e.tipo == "LigacaoMetalica":
                lgm.transladar(e.objeto, 0.0, 0.0, passo[2])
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
    return cjm_ajustar(edificio, cm.diferenca_entre(edificio, depois, f"Copiar {pedidas} peça(s) {vezes} vez(es)"))


def cjm_ajustar(edificio, dif):
    from estructo.modelo.conjuntos_metalicos import ajustar_paredes
    return ajustar_paredes(edificio, dif)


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
    """O lugar, as forças horizontais e os momentos giram com a planta. O vínculo personalizado fica nos eixos do edifício: o
    quarto de volta troca o X pelo Y, e no giro que não é reto ele não muda."""
    o = ponto((0.0, 0.0))

    def vetor(x, y):
        q = ponto((x, y))
        return q[0] - o[0], q[1] - o[1]
    n.ponto = (*ponto(n.ponto[:2]), n.ponto[2])
    ux, uy = vetor(1.0, 0.0), vetor(0.0, 1.0)
    if abs(ux[0]) < 1e-9:
        x, y, z, gx, gy, gz = n.restricoes
        n.restricoes = (y, x, z, gy, gx, gz)
    sinal = 1.0 if ux[0] * uy[1] - ux[1] * uy[0] > 0 else -1.0             # no espelho o momento troca de sentido
    for c in n.cargas:
        c.fx, c.fy = vetor(c.fx, c.fy)
        c.mx, c.my = (sinal * m for m in vetor(c.mx, c.my))
        c.mz *= sinal
