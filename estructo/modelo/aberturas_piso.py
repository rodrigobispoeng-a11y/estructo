"""Aberturas no steel deck e nos painéis de piso (AS.9s, D-3906 a D-3909): o vão na área, o que ele pede pela largura e as peças do requadro. Sem Qt.

A abertura é uma macro à parte, com dois cantos marcados em planta. A área de steel deck ou de painel em que ela cai lê o vão e o desconta das chapas e do concreto. Com o
requadro, a laje chega às travessas de um lado e do outro e a carga do vão some; sem ele, a laje segue contada inteira nas vigas, a favor da segurança.

As medidas são em (t, s) da face da área, em m: t ao longo das vigas, de través às chapas; s ao longo das chapas.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras, _escalar, _soma, _unitario

PEQUENO, MEDIO = 0.30, 0.70          # m de través: até aqui sem reforço; até aqui, só com armadura (SCI P300, na AD 447)
MENOR = 0.05                         # m
JUNTO = 0.10                         # m: a borda do vão com requadro a menos disto de uma viga vai até o eixo dela
AFASTADOS, POR_LARGURA = 0.666, 1.5  # vãos com menos do que isto de laje entre eles contam como um só (SMD TGN 5.6)
ENTRE_PECAS = 0.15                   # m: folga mínima entre as barras de dois requadros
FORA = 0.01                          # m
NA_LINHA = 0.05                      # m, a mesma dos apoios da área
NA_ALTURA = 0.30                     # m: do topo da barra ao plano da área, quando o perfil foi trocado sem acertar o eixo

SEM_REFORCO, REFORCO, REQUADRO, SEM_REQUADRO = "Sem reforço", "Com armadura", "Com requadro", "Sem requadro"


@dataclass(frozen=True)
class VaoDoPiso:
    nome: str
    id: str                                   # da macro da abertura
    t0: float
    t1: float
    s0: float
    s1: float
    v: dict                                   # os parâmetros da abertura
    classe: str = SEM_REFORCO
    grupo: tuple[float, float, float, float] = ()            # (t0, t1, s0, s1) dos vãos que contam como um só
    juntos: tuple[str, ...] = ()              # os nomes deles
    apoios: tuple[tuple[float, float], ...] = ()             # s das vigas antes e depois, em t0 e em t1
    nas_vigas: tuple[bool, bool, bool, bool] = (False,) * 4  # se t0, t1, s0 e s1 já estão sobre uma viga
    lados: tuple[tuple[str, str], ...] = ()                  # AS.9u5: (a chave do lado na macro, "t0", "t1", "s0" ou "s1")

    @property
    def largura(self) -> float:
        """De través."""
        return self.t1 - self.t0

    @property
    def comprimento(self) -> float:
        return self.s1 - self.s0

    @property
    def abre(self) -> bool:
        """Se a laje acaba no vão, com apoio nas bordas: a carga segue o requadro."""
        return self.classe == REQUADRO

    def pecas(self) -> list[tuple[str, tuple[float, float], tuple[float, float]]]:
        """(nome, ponta, ponta) em (t, s): os barrotes B, de viga a viga, e as travessas T entre eles."""
        if not self.abre:
            return []
        saida = [(f"B{k + 1}", (t, self.apoios[k][0]), (t, self.apoios[k][1])) for k, t in enumerate((self.t0, self.t1)) if not self.nas_vigas[k]]
        return saida + [(f"T{k + 1}", (self.t0, s), (self.t1, s)) for k, s in enumerate((self.s0, self.s1)) if not self.nas_vigas[2 + k]]


@dataclass
class NaFace:
    """O que as aberturas fazem numa face da área."""
    vaos: list[VaoDoPiso] = field(default_factory=list)
    falhas: dict[str, str] = field(default_factory=dict)     # id da macro → por que o vão não vale


# --- onde o vão cai -------------------------------------------------------------------------------------------------
def cantos(c) -> list[tuple[str, str, list]]:
    """(prefixo, nome, os quatro cantos no edifício) de cada vão da macro."""
    if len(c.pontos) != 4:
        raise ConjuntoInvalido("faltam pontos")
    v = {**cj.padroes(cj.VAZAR), **c.parametros}
    a, b, _c, d = c.pontos
    lados = math.dist(a, b), math.dist(a, d)
    if min(lados) < 1e-3:
        raise ConjuntoInvalido("marque dois cantos opostos do vão")
    u, w = _unitario([q - p for p, q in zip(a, b)]), _unitario([q - p for p, q in zip(a, d)])
    x, y = v["largura"] or lados[0], v["comprimento"] or lados[1]
    if min(x, y) < MENOR - 1e-6:
        raise ConjuntoInvalido(f"{c.nome}: o vão tem pelo menos {100 * MENOR:.0f} cm de cada lado")
    o = _soma(a, (lados[0] / 2 + v["andar"] - x / 2, u), (lados[1] / 2 + v["subir"] - y / 2, w))
    saida = []
    for r, desvio in cj._repeticoes(v, (0.0, 0.0, 1.0)):  # noqa: SLF001
        p = _soma(o, (1.0, desvio))
        saida.append((r, f"{c.nome}.{r.rstrip('|')}" if r else c.nome, [p, _soma(p, (x, u)), _soma(p, (x, u), (y, w)), _soma(p, (y, w))]))
    return saida


def na_face(aberturas, produto_com_concreto: bool, o, t, s, n, lados, donos, paralelas, obliquas) -> NaFace:
    """Os vãos que caem na face de origem `o`, direções `t` e `s`, normal `n` e lados (lt, ls). `obliquas(t0, s0, t1, s1)`: as peças tortas que cruzam o retângulo."""
    saida = NaFace()
    achados: list[VaoDoPiso] = []
    for c in aberturas:
        try:
            for _r, nome, pontos in cantos(c):
                x = _no_plano(c, nome, pontos, o, t, s, n, lados)
                if x is not None:
                    achados.append(x)
        except ConjuntoInvalido as erro:
            saida.falhas[c.id] = str(erro)
    achados = [x for x in achados if x.id not in saida.falhas]
    for k, x in enumerate(achados):
        for y in achados[:k]:
            if min(x.t1, y.t1) - max(x.t0, y.t0) > 1e-6 and min(x.s1, y.s1) - max(x.s0, y.s0) > 1e-6:
                saida.falhas[x.id] = f"{x.nome} e {y.nome} se sobrepõem: faça um vão só"
    achados = _classificar([x for x in achados if x.id not in saida.falhas], produto_com_concreto, lados, donos)
    for x in achados:
        try:
            if x.abre:
                x = _requadrar(x, lados, donos, paralelas)
            _sem_viga_no_meio(x, donos, paralelas, obliquas)
            for y in saida.vaos:
                _conferir_vizinho(x, y)
            saida.vaos.append(x)
        except ConjuntoInvalido as erro:
            saida.falhas[x.id] = str(erro)
    saida.vaos = [x for x in saida.vaos if x.id not in saida.falhas]
    return saida


def _no_plano(c, nome: str, pontos, o, t, s, n, lados) -> VaoDoPiso | None:
    locais = [[_escalar([a - b for a, b in zip(p, o)], e) for e in (t, s, n)] for p in pontos]
    if max(abs(q[2]) for q in locais) > NA_LINHA:
        return None                                          # outro piso
    ts, ss = [q[0] for q in locais], [q[1] for q in locais]
    t0, t1, s0, s1 = min(ts), max(ts), min(ss), max(ss)
    if t1 <= FORA or t0 >= lados[0] - FORA or s1 <= FORA or s0 >= lados[1] - FORA:
        return None                                          # outra área
    if (t1 - t0) * (s1 - s0) > 1.001 * math.dist(pontos[0], pontos[1]) * math.dist(pontos[0], pontos[3]):
        raise ConjuntoInvalido(f"{nome} está girado em relação às chapas: marque o vão no esquadro da área")
    if t0 < -FORA or s0 < -FORA or t1 > lados[0] + FORA or s1 > lados[1] + FORA:
        raise ConjuntoInvalido(f"{nome} passa da borda da área: o vão fica dentro de uma área só")
    v = {**cj.padroes(cj.VAZAR), **c.parametros}
    return VaoDoPiso(nome, c.id, max(t0, 0.0), min(t1, lados[0]), max(s0, 0.0), min(s1, lados[1]), v, lados=tuple(bv.onde_cai(pontos, t, s).items()))


# --- o que o vão pede -----------------------------------------------------------------------------------------------
def _entre_vigas(x, donos, em: float) -> tuple[float | None, float | None]:
    """s da última viga antes do vão e da primeira depois, na linha t = `em`."""
    aqui = [a.s for a in donos if a.t0 - NA_LINHA <= em <= a.t1 + NA_LINHA]
    return max((q for q in aqui if q <= x.s0 + FORA), default=None), min((q for q in aqui if q >= x.s1 - FORA), default=None)


def entre_vigas(x: VaoDoPiso, donos) -> tuple[float, float]:
    """s da viga antes e da viga depois do grupo do vão com armadura."""
    t0, t1, s0, s1 = x.grupo
    return _entre_vigas(replace(x, s0=s0, s1=s1), donos, (t0 + t1) / 2)


def _classificar(vaos: list[VaoDoPiso], com_concreto: bool, lados, donos) -> list[VaoDoPiso]:
    grupos = [{k} for k in range(len(vaos))]
    vigas = [_entre_vigas(x, donos, (x.t0 + x.t1) / 2) for x in vaos]
    trecho = [(0.0 if a is None else a, lados[1] if b is None else b) for a, b in vigas]
    for i, x in enumerate(vaos):
        for j, y in enumerate(vaos[:i]):
            livre = max(x.t0, y.t0) - min(x.t1, y.t1)
            if min(trecho[i][1], trecho[j][1]) - max(trecho[i][0], trecho[j][0]) > FORA and livre < max(AFASTADOS, POR_LARGURA * max(x.largura, y.largura)) - 1e-6:
                a, b = (next(g for g in grupos if k in g) for k in (i, j))
                if a is not b:
                    grupos.remove(b)
                    a |= b
    saida = []
    for i, x in enumerate(vaos):
        deles = [vaos[k] for k in sorted(next(g for g in grupos if i in g))]
        g = (min(y.t0 for y in deles), max(y.t1 for y in deles), min(y.s0 for y in deles), max(y.s1 for y in deles))
        largura = g[1] - g[0]
        faltam = None in vigas[i] or min(g[0], lados[0] - g[1]) < largura / 2 - 1e-6                      # no balanço ou sem laje ao lado para o reforço
        classe = SEM_REFORCO if largura <= PEQUENO + 1e-6 else REFORCO if com_concreto and largura <= MEDIO + 1e-6 and not faltam else REQUADRO
        if x.v["requadro"] == cj.SEMPRE or x.v["requadro"] == cj.PELA_LARGURA and bv.tem(x.v):                     # a parede na borda não fica sobre a laje cortada
            classe = REQUADRO
        elif x.v["requadro"] == cj.NUNCA and classe == REQUADRO:
            classe = SEM_REQUADRO
        saida.append(replace(x, classe=classe, grupo=g, juntos=tuple(y.nome for y in deles)))
    return saida


def _requadrar(x: VaoDoPiso, lados, donos, paralelas) -> VaoDoPiso:
    """Leva ao eixo da viga a borda que está junto dela e acha as vigas em que os barrotes se apoiam."""
    def junto(vigas, q, de, ate):
        """O eixo da viga que acompanha a borda inteira."""
        return min((a.s for a in vigas if abs(a.s - q) <= JUNTO + 1e-6 and a.t0 <= de + NA_LINHA and a.t1 >= ate - NA_LINHA), key=lambda s: abs(s - q), default=None)
    bordas = [junto(vigas, q, *lado) for vigas, q, lado in ((paralelas, x.t0, (x.s0, x.s1)), (paralelas, x.t1, (x.s0, x.s1)), (donos, x.s0, (x.t0, x.t1)), (donos, x.s1, (x.t0, x.t1)))]
    t0, t1, s0, s1 = (q if b is None else min(max(b, 0.0), lado) for q, b, lado in zip((x.t0, x.t1, x.s0, x.s1), bordas, (lados[0], lados[0], lados[1], lados[1])))
    x = replace(x, t0=t0, t1=t1, s0=s0, s1=s1, nas_vigas=tuple(b is not None for b in bordas))
    if min(x.largura, x.comprimento) < MENOR:
        raise ConjuntoInvalido(f"{x.nome} fica em cima de uma viga")
    apoios = tuple(_entre_vigas(x, donos, t) for t in (t0, t1))
    if any(None in q for q, sobre in zip(apoios, x.nas_vigas) if not sobre) or any(None in q for q in apoios) and not all(x.nas_vigas[:2]):
        raise ConjuntoInvalido(f"o requadro de {x.nome} não chega a uma viga de cada lado do vão: ponha a viga que falta ou mude o vão de lugar")
    return replace(x, apoios=tuple((q[0] or 0.0, q[1] or 0.0) for q in apoios))


def _sem_viga_no_meio(x: VaoDoPiso, donos, paralelas, obliquas) -> None:
    nomes = [a.nome for a in donos if x.s0 + FORA < a.s < x.s1 - FORA and min(a.t1, x.t1) - max(a.t0, x.t0) > FORA]
    nomes += [a.nome for a in paralelas if x.t0 + FORA < a.s < x.t1 - FORA and min(a.t1, x.s1) - max(a.t0, x.s0) > FORA]
    if x.abre:                                               # nem pelos barrotes
        nomes += obliquas(x.t0, min(q[0] for q in x.apoios), x.t1, max(q[1] for q in x.apoios))
    else:
        nomes += obliquas(x.t0, x.s0, x.t1, x.s1)
    if nomes := list(dict.fromkeys(nomes)):
        raise ConjuntoInvalido(f"{', '.join(nomes[:4])} {'passam' if len(nomes) > 1 else 'passa'} por {x.nome}: mude o vão de lugar ou corte a viga")


def _conferir_vizinho(x: VaoDoPiso, y: VaoDoPiso) -> None:
    """O requadro de um vão não atravessa o outro nem encosta no dele."""
    for a, b in ((x, y), (y, x)):
        for nome, (t, p), (t_, q) in a.pecas():
            if nome[0] == "B" and b.t0 + FORA < t < b.t1 - FORA and min(q, b.s1) - max(p, b.s0) > FORA:
                raise ConjuntoInvalido(f"o requadro de {a.nome} passa por {b.nome}: alinhe os vãos ou faça um só em volta dos dois")
    for _n, a, b in x.pecas():
        for _m, c, d in y.pecas():
            k = 0 if a[0] == b[0] else 1                      # a coordenada que não muda na peça
            if c[k] != d[k]:
                continue
            perto, junto = abs(a[k] - c[k]), min(b[1 - k], d[1 - k]) - max(a[1 - k], c[1 - k])
            if FORA < perto < ENTRE_PECAS - 1e-6 and junto > FORA:
                raise ConjuntoInvalido(f"os requadros de {x.nome} e {y.nome} ficam a menos de {100 * ENTRE_PECAS:.0f} cm um do outro: faça um vão só em volta dos dois")


# --- a macro --------------------------------------------------------------------------------------------------------
def das_areas(edificio, conjunto=None) -> list[tuple[object, object]]:
    """[(macro da área, face)] das áreas horizontais, com os vãos resolvidos; `conjunto`, se dado, entra no lugar da macro de mesmo id."""
    from estructo.modelo import cargas_steel_deck as csd
    if conjunto is not None:
        edificio = copy.copy(edificio)
        outros = [c for c in edificio.conjuntos_metalicos if c.id != conjunto.id]
        posicao = next((k for k, c in enumerate(edificio.conjuntos_metalicos) if c.id == conjunto.id), len(outros))
        edificio.conjuntos_metalicos = [*outros[:posicao], conjunto, *outros[posicao:]]
    return [(c, f) for c, _v, faces in csd.horizontais(edificio) for f in faces]


def barras(conjunto, v: dict, edificio) -> _Barras:
    """As barras do requadro. Vazio quando o vão não pede nenhuma; `ConjuntoInvalido` com o motivo quando ele não cabe."""
    from estructo.modelo.perfis_metalicos import perfil
    saida, achados = _Barras(), {}
    for _c, face in das_areas(edificio, conjunto):
        if conjunto.id in face.falhas:
            raise ConjuntoInvalido(face.falhas[conjunto.id])
        achados.update((x.nome, (x, face)) for x in face.domos if x.id == conjunto.id)
    if bv.tem(v):
        for x, face in achados.values():
            bv.do_piso(edificio, face, x)                    # recusa a parede sem altura
    nomes = {nome: r for r, nome, _p in cantos(conjunto)}
    if faltam := [n for n in nomes if n not in achados]:
        raise ConjuntoInvalido(f"não há steel deck nem painel na horizontal em {', '.join(faltam[:4])}: marque o vão em planta, no nível da área")
    eixo = -perfil(v["perfil"]).h / 2000
    for nome, (x, face) in achados.items():
        for peca, a, b in x.pecas():
            pontas = [tuple(float(q) + 0.0 for q in face.no_espaco(t, s, eixo - face.afastamento)) for t, s in (a, b)]
            saida.por(nomes[nome] + peca, *pontas, v["perfil"], bm.REQUADRO, (True, True))
    return saida


def resumo(edificio, conjunto) -> str:
    """O que o vão pede, para o painel da macro."""
    from estructo.unidades import formatar_numero as num
    feitas = barras(conjunto, cj.conferir(conjunto.tipo, conjunto.parametros), edificio)
    saida = {}
    for _c, face in das_areas(edificio, conjunto):
        for x in face.domos:
            if x.id == conjunto.id:
                largura = x.grupo[1] - x.grupo[0]
                com = [n for n in x.juntos if n != x.nome]
                saida[x.nome] = (f"{num(x.largura, 2)} m de través às chapas por {num(x.comprimento, 2)} m ao longo delas" + (f"; com {', '.join(com)} conta como um vão de {num(largura, 2)} m" if com else "")
                                 + f". {x.classe}.")
                if bv.tem(x.v):
                    saida[x.nome] += "\n" + bv.texto(bv.do_piso(edificio, face, x), x.v)
    linhas = list(dict.fromkeys(saida.values())) + [texto for nomes, texto in entre_areas(das_areas(edificio, conjunto)) if set(nomes) & set(saida)]
    if feitas:
        linhas.append(f"{len(feitas)} barras, {num(sum(bm.massa(b) for b in feitas.values()), 0)} kg. {da_ligacao(edificio, conjunto.barras.values())}")
    return "\n".join(linhas)


def da_ligacao(edificio, ids) -> str:
    """O que as «Ligações do projeto» já têm das duas pontas das barras `ids` do requadro (AS.9u2). Vai também às folhas, cuja letra não tem aspas angulares."""
    from estructo.modelo import ligacoes_projeto as lgp
    nomes_das_barras = {b.id: b.nome for b in edificio.barras_metalicas if b.id in set(ids)}
    if not nomes_das_barras:
        return "A ligação das barras calcula-se em Ligações do projeto, depois de lançar o vão."
    prontas, nomes = {i: set() for i in nomes_das_barras}, set()
    for x in edificio.ligacoes_projeto:
        if x.origem != lgp.DE_EXEMPLO and x.resultado.get("ok") and x.resultado.get("assinatura") == lgp.assinatura(x.entrada):
            for q in x.lugares:
                if len(q.pecas) == 2 and q.pecas[0] in prontas:
                    prontas[q.pecas[0]].add(q.pecas[1])
                    nomes.add(x.nome)
    faltam = sorted(nomes_das_barras[i] for i, apoios in prontas.items() if len(apoios) < 2)
    if faltam:
        return f"Falta dimensionar a ligação de {', '.join(faltam)} (Ligações do projeto)."
    return f"Ligação das barras: {', '.join(sorted(nomes))} (Ligações do projeto)."


def pecas_no_lugar(face, x: VaoDoPiso, da_obra) -> dict[str, object]:
    """{nome da peça: a barra dela} das que estão no lugar, com a face de cima no plano da área."""
    from estructo.modelo.perfis_metalicos import catalogo
    saida = {}
    for nome, a, b in x.pecas():
        p, q = (face.no_espaco(t, s, -face.afastamento) for t, s in (a, b))
        for y in da_obra:
            if y.funcao != bm.REQUADRO or y.perfil not in catalogo():
                continue
            topo = catalogo()[y.perfil].h / 2000
            if max(abs(z[2] + topo - w[2]) for z in (y.inicio, y.fim) for w in (p, q)) > NA_ALTURA:
                continue
            pontas = [(*z[:2], w[2]) for z, w in zip((y.inicio, y.fim), (p, q))]
            if min(max(math.dist(pontas[0], p), math.dist(pontas[1], q)), max(math.dist(pontas[0], q), math.dist(pontas[1], p))) <= NA_LINHA:
                saida[nome] = y
                break
    return saida


def da_face(face, x: VaoDoPiso, da_obra) -> tuple[list, list]:
    """(as travessas, os barrotes) de `x` como `Apoio` da face, das barras que estão no lugar."""
    from estructo.modelo.fechamentos import Apoio
    saida: tuple[list, list] = ([], [])
    onde = {nome: (a, b) for nome, a, b in x.pecas()}
    for nome, y in pecas_no_lugar(face, x, da_obra).items():
        k = 1 if nome[0] == "T" else 0                       # a coordenada que não muda
        (a, b), comeca = onde[nome], face.no_espaco(*onde[nome][0], -face.afastamento)
        sentido = 1.0 if math.dist(y.inicio[:2], comeca[:2]) <= math.dist(y.fim[:2], comeca[:2]) else -1.0
        saida[1 - k].append(Apoio(a[k], a[1 - k], b[1 - k], "Barra", y.id, y.nome, "", 1, 0.0 if sentido > 0 else y.comprimento, sentido))
    return saida


def entre_areas(areas) -> list[tuple[tuple[str, str], str]]:
    """Os vãos próximos em áreas diferentes: cada um foi classificado sozinho, e juntos pedem mais."""
    vaos = [(k, face, x) for k, (_c, face) in enumerate(areas) for x in face.domos]
    saida = []
    for i, (k, face, x) in enumerate(vaos):
        for m, outra, y in vaos[:i]:
            if k == m or x.abre and y.abre:
                continue
            ps = [_local(face, outra.no_espaco(t, s, 0.0)) for t in (y.t0, y.t1) for s in (y.s0, y.s1)]
            (a0, b0, n0), (a1, b1, n1) = (tuple(f(p[j] for p in ps) for j in range(3)) for f in (min, max))
            em_s = min(x.s1, b1) - max(x.s0, b0)
            limite = max(AFASTADOS, POR_LARGURA * max(x.largura, a1 - a0))
            if max(abs(n0), abs(n1)) > NA_LINHA or max(x.t0, a0) - min(x.t1, a1) >= limite or -em_s >= limite:
                continue
            if max(x.t1, a1) - min(x.t0, a0) > PEQUENO + 1e-6:
                saida.append(((x.nome, y.nome), f"{y.nome} e {x.nome} estão em áreas diferentes e perto um do outro: contam como um vão só e o reforço deles não foi verificado. "
                              "Una as áreas ou peça o requadro de aço nos dois."))
    return saida


def _local(face, p) -> tuple[float, float, float]:
    o = face.no_espaco(0.0, 0.0, 0.0)
    return tuple(_escalar([a - b for a, b in zip(p, o)], [a - b for a, b in zip(face.no_espaco(*e), o)]) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))


# --- avisos ---------------------------------------------------------------------------------------------------------
def avisos_da_face(face, da_obra) -> list[str]:
    from estructo.unidades import formatar_numero as num
    saida = []
    for x in face.domos:
        faltam = [nome for nome, *_p in x.pecas() if nome not in pecas_no_lugar(face, x, da_obra)]
        if faltam:
            saida.append(f"{x.nome}: o requadro não está no lugar ({', '.join(faltam)}). Abra a macro da abertura e aplique de novo.")
        if x.classe == SEM_REQUADRO:
            saida.append(f"{x.nome}: vão de {num(x.grupo[1] - x.grupo[0], 2)} m de través às chapas sem requadro. A laje em volta dele não foi verificada.")
    return saida + bv.avisos((x.nome, x.v, x.abre) for x in face.domos)


def em_dobro(edificio, aberturas) -> list[str]:
    """AS.9u5: a parede escolhida na macro e, na barra do mesmo vão, uma carga digitada à mão."""
    por_id = {b.id: b for b in edificio.barras_metalicas}
    saida = []
    for c in aberturas:
        nomes = [b.nome for b in (por_id.get(i) for i in c.barras.values()) if b is not None and (b.carga_permanente or b.carga_variavel)]
        if nomes and bv.tem(c.parametros):
            saida.append(f"{c.nome}: {', '.join(nomes)} {'têm' if len(nomes) > 1 else 'tem'} carga digitada além da parede ou do guarda-corpo da borda. Confira se não é a mesma, contada duas vezes.")
    return saida


def avisos(edificio) -> list[str]:
    """As aberturas que não valem mais, porque mudou a área ou a estrutura em volta, e os requadros fora do lugar."""
    aberturas = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.VAZAR]
    if not aberturas:
        return []
    saida, achados, falhas = [], set(), {}
    areas = das_areas(edificio)
    vivas, no_lugar, faltando, valem = {b.id: b.nome for b in edificio.barras_metalicas}, set(), set(), set()
    for _c, face in areas:
        for x in face.domos:
            achadas = pecas_no_lugar(face, x, edificio.barras_metalicas)
            no_lugar |= {b.id for b in achadas.values()}
            valem.add(x.id)
            faltando |= {x.id} if len(achadas) < len(x.pecas()) else set()
        saida += avisos_da_face(face, edificio.barras_metalicas)
        falhas |= face.falhas
        achados |= {x.nome for x in face.domos}
    for c in aberturas:
        sobram = [vivas[i] for i in c.barras.values() if i in vivas and i not in no_lugar]
        if sobram and c.id in valem and c.id not in faltando:
            saida.append(f"{c.nome}: o requadro já não é preciso ou mudou de lugar, e sobram barras ({', '.join(sobram[:4])}). Abra a macro da abertura e aplique de novo.")
        faltam = [n for _r, n, _p in cantos(c) if n not in achados] if len(c.pontos) == 4 else [c.nome]
        if c.id in falhas or faltam:
            saida.append(f"{c.nome} não vale mais: {falhas.get(c.id, 'não há steel deck nem painel nesse lugar')}. O vão não é recortado na laje nem descontado da carga. "
                         "Mude ou apague a abertura.")
    saida += [texto for _nomes, texto in entre_areas(areas)] + em_dobro(edificio, aberturas)
    return list(dict.fromkeys(saida))
