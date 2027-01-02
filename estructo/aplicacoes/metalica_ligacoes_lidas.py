"""As ligações parafusadas de uma estrutura lida do modelo de fabricação (AS.2y): acha cada nó pelas peças que os parafusos prendem, junta os
iguais e desenha um detalhe de cada, com as chapas, os furos, os parafusos e as soldas que o arquivo traz. Sem Qt.

Os nós de `metalica_cena.nos` são os dos tipos que o programa calcula (viga em pilar, contraventamento, suporte de terça). Aqui a ligação é a que o
projetista modelou, qualquer que seja: terça em cantoneira, corrente, mão-francesa, barra com chapa de ponta.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_criadas as mk
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import metalica_nos as mn
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    LIGACOES,
    _documento,
    _Folha,
    _largura,
    _mm,
    _unicos,
)
from estructo.desenho.projecao_metalica import deslocado
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps

LEVE = 700.0                     # mm: a peça que cabe nisto é da ligação, e não uma das que ela prende
JUNTOS = 150.0                   # mm entre os parafusos da mesma peça comprida que são do mesmo nó
EM_VOLTA = 120.0                 # mm em volta dos parafusos em que as duas ligações têm de ser iguais
IGUAL_NO_FURO, IGUAL_NO_CANTO = 1.0, 2.0          # mm: o modelo repete a mesma ligação com décimos de diferença
BEIRA = 15.0
ENCOSTADO = 4.0                  # mm: o modelo tem chapas a 3 mm da peça em que se soldam
ALEM = 110.0                     # mm das peças compridas mostrados em volta dos parafusos
ESCALA = 5                       # as chapas destas ligações têm de 50 a 300 mm
DE_FRENTE = 0.98                 # cosseno: o parafuso e a barra vistos de ponta
DA_ROSCA = 150.0                 # mm da ponta da barra redonda em que a peça que a recebe está


@dataclass(eq=False)
class Ligacao:
    """Um nó do arquivo: as peças, a que apoia as outras e os parafusos."""
    parafusos: list
    pecas: list                               # a primeira é a que apoia
    ponto: np.ndarray                         # o meio dos parafusos
    alem: float = ALEM
    do_modelo: mc.No | None = None            # AS.2z: o nó da estrutura modelada no programa, no lugar do do arquivo
    funcoes: dict = field(default_factory=dict)              # {id da peça: o que ela é}, no nó do modelo
    repetido: bool = False                    # como no nó lançado, para `metalica_plantas.etiquetas`: aqui cada um leva a sua

    @property
    def chave(self) -> int:
        return id(self)                                     # as duas pontas da mesma barra são dois nós

    @property
    def lugar(self) -> np.ndarray:
        return self.ponto

    @property
    def apoio(self) -> mc.Peca:
        return self.pecas[0]

    @property
    def vigas(self) -> list:
        """O nome que `metalica_nos.Tipo` e as elevações usam para as peças que chegam."""
        return self.pecas[1:]

    def nome(self, p: mc.Peca) -> str:
        return self.funcoes.get(id(p)) or _singular(p.nome)

    def dos(self, p: mc.Peca) -> list:
        return [b for b in self.parafusos if any(q is p for q in b.pecas)]


@dataclass(eq=False)
class Tipo(mn.Tipo):
    """As ligações iguais, com as marcas das peças de todas elas."""
    titulo: str = ""
    marcas: dict = field(default_factory=dict)               # {(função, perfil): [marcas]}


def leve(p: mc.Peca) -> bool:
    return p.elemento not in (pd.PILAR, pd.VIGA) and not redonda(p) and float(max(p.caixa[1] - p.caixa[0])) < LEVE


def _massa(p: mc.Peca) -> tuple:
    """A que apoia: o pilar, a tesoura ou a viga, e entre as iguais a mais alta de seção."""
    perfil = next((c for c in p.corpos if c.tipo == pd.PERFIL), None)
    secao = 0.0
    if perfil is not None:
        q = np.vstack(perfil.faces)
        e = np.linalg.svd(q - q.mean(0), full_matrices=False)[2]
        secao = float(np.ptp(q @ e[1]) * np.ptp(q @ e[2]))
    return (leve(p), {pd.PILAR: 0, pd.ESCADA: 1, pd.VIGA: 2}.get(p.elemento, 3), -round(secao, -2), -float(np.linalg.norm(p.caixa[1] - p.caixa[0])))


def ligacoes(cena: mc.Cena, menos=()) -> list[Ligacao]:
    """Os parafusos presos na mesma peça pequena ou vizinhos numa comprida são um nó só, com o que encosta nas chapas deles; e as barras
    redondas rosqueadas, sem parafuso, na peça que elas atravessam. `menos`: os parafusos que já têm nó."""
    fora = {id(b) for b in menos}
    bs = [b for b in cena.parafusos if id(b) not in fora and any(p.nome for p in b.pecas)]
    juntos = _juntar(len(bs), [(i, p, b.meio) for i, b in enumerate(bs) for p in b.pecas])
    saida = []
    for g in juntos:
        g = [bs[i] for i in g]
        ponto = np.mean([b.meio for b in g], 0)
        pecas = {id(p): p for b in g for p in b.pecas}
        for c in _presas(g):
            for p in cena.pecas:
                if id(p) not in pecas and not leve(p) and _encosta(c, p):
                    pecas[id(p)] = p
        saida.append(Ligacao(g, sorted(pecas.values(), key=_massa), ponto))
    return saida + _rosqueadas(cena, saida)


def _juntar(n: int, itens) -> list[list[int]]:
    """Os grupos de 0 a n − 1. `itens`: [(qual, peça, ponto)]; juntam-se os da mesma peça pequena e os próximos da mesma comprida."""
    pai = list(range(n))

    def raiz(i: int) -> int:
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    por: dict[int, list] = defaultdict(list)
    for x in itens:
        por[id(x[1])].append(x)
    for meus in por.values():
        pequena = leve(meus[0][1])
        for k, (i, _p, a) in enumerate(meus):
            for j, _q, b in meus[k + 1:]:
                if pequena or float(np.linalg.norm(a - b)) < JUNTOS:
                    pai[raiz(i)] = raiz(j)
    grupos: dict[int, list] = defaultdict(list)
    for i in range(n):
        grupos[raiz(i)].append(i)
    return list(grupos.values())


def _presas(bs) -> list[vs.Corpo]:
    """As chapas e os pedaços de perfil que os parafusos atravessam."""
    saida = {}
    for p in {id(p): p for b in bs for p in b.pecas}.values():
        for c, q, _d, *_r in p.furados:
            if float(max(c.caixa[1] - c.caixa[0])) < LEVE and any(float(np.linalg.norm(vs.cruz(q - b.p, b.d))) < mc.NO_FURO and abs(float((q - b.meio) @ b.d)) < b.mm for b in bs):
                saida[id(c)] = c
    return list(saida.values())


def _encosta(c: vs.Corpo, p: mc.Peca) -> bool:
    """Alguma face de `c` encosta num corpo de `p`: o ponto logo para fora dela cai dentro dele."""
    lo, hi = c.caixa[0] - ENCOSTADO, c.caixa[1] + ENCOSTADO
    if (p.caixa[0] > hi).any() or (p.caixa[1] < lo).any() or c.dono is p:
        return False
    perto = [k for k in p.corpos if (k.caixa[0] <= hi).all() and (k.caixa[1] >= lo).all()]
    if not perto:
        return False
    for f in c.faces:
        n, meio = vs.normal(f), f.mean(0)
        for q in (meio, *((meio + v) / 2 for v in f)):
            if any(mc._no_corpo(k, q + s * n) for s in (-ENCOSTADO, -2.5, -1.0, 1.0, 2.5, ENCOSTADO) for k in perto):
                return True
    return False


def redonda(p: mc.Peca) -> bool:
    return p.perfil.startswith("Ø")


def _rosqueadas(cena: mc.Cena, com_parafuso) -> list[Ligacao]:
    """As pontas das barras redondas sem parafuso, juntas pela peça que atravessam."""
    presas = {id(p) for n in com_parafuso for p in n.pecas}
    pontas = []
    for p in cena.pecas:
        if not p.nome or not redonda(p) or id(p) in presas and any(p is q for n in com_parafuso for b in n.parafusos for q in b.pecas):
            continue
        faces = np.vstack(p.corpos[0].faces)
        d = np.linalg.svd(faces - faces.mean(0), full_matrices=False)[2][0]
        s = (faces - faces.mean(0)) @ d
        for fim, para in ((float(s.min()), 1.0), (float(s.max()), -1.0)):
            a = faces.mean(0) + fim * d
            lo, hi = (f(a - 30.0 * para * d, a + DA_ROSCA * para * d) for f in (np.minimum, np.maximum))
            achada = None
            for q in cena.pecas:
                if q is p or redonda(q) or (q.caixa[0] > hi).any() or (q.caixa[1] < lo).any():
                    continue
                k = next((t for t in np.arange(-30.0, DA_ROSCA, 0.8) if any(mc._no_corpo(c, a + t * para * d) for c in q.corpos)), None)
                if k is not None and (achada is None or abs(k) < abs(achada[0])):
                    achada = (k, q)
            if achada is not None:
                pontas.append((p, achada[1], a + achada[0] * para * d))
    saida = []
    for g in _juntar(len(pontas), [(i, q, x) for i, (_p, q, x) in enumerate(pontas)]):
        barras = [pontas[i][0] for i in g]
        saida.append(Ligacao([], [pontas[g[0]][1], *barras], np.mean([pontas[i][2] for i in g], 0)))
    return saida


def detalhes(cena: mc.Cena, com_detalhe, primeiro: int) -> list[Tipo]:
    """As ligações do arquivo que nenhum dos detalhes de `com_detalhe` mostra, com o nome de cada nó já na cena, para as plantas e as elevações."""
    if not any(p.nome for p in cena.pecas):
        return []
    cena.lidas = ligacoes(cena, [b for d in com_detalhe for n in d.nos for b in n.todos])
    lista = tipos(cena.lidas, primeiro)
    cena.nomes.update({n.chave: t.nome for t in lista for n in t.nos})
    return lista


def na_vista(cena: mc.Cena, pecas, quem=None) -> list[Ligacao]:
    """Um nó de cada detalhe entre os que juntam duas das `pecas`, espalhados: os iguais se repetem às dezenas numa vista só. `quem(nó)`: se ele conta."""
    meus = {id(p) for p in pecas}
    por: dict[str, list] = defaultdict(list)
    for n in cena.lidas:
        if sum(id(p) in meus for p in n.pecas if not leve(p)) > 1 and (quem is None or quem(n)):
            por[cena.nomes[n.chave]].append(n)
    saida: list[Ligacao] = []
    for nos in sorted(por.values(), key=len):
        saida.append(max(nos, key=lambda n: min((float(np.linalg.norm(n.ponto - q.ponto)) for q in saida), default=0.0)))
    return saida


# --- as iguais --------------------------------------------------------------------------------------------------------------
@dataclass(eq=False)
class _Forma:
    no: Ligacao
    chave: tuple
    parafusos: np.ndarray                     # as distâncias ao meio do nó, em ordem
    cantos: dict                              # {perfil ou chapa: as distâncias dos vértices perto do nó}
    raio: float
    ao_longo: dict                            # {(função, perfil) da peça comprida: as distâncias dos parafusos ao meio do nó, ao longo dela}


def _forma(n: Ligacao) -> _Forma:
    do_meio = np.sort([float(np.linalg.norm(b.meio - n.ponto)) for b in n.parafusos])
    raio = float(max(do_meio, default=0.0)) + EM_VOLTA
    cantos: dict[str, list] = defaultdict(list)
    for c in _presas(n.parafusos):
        d = np.linalg.norm(np.vstack(c.faces) - n.ponto, axis=1)
        cantos[f"Ch {c.dados.espessura:.0f}" if c.tipo == pd.CHAPA else c.dados.nome].append(d[d < raio + BEIRA])
    ao_longo: dict[tuple, list] = defaultdict(list)
    pontas = []                                              # para quantos lados a peça comprida segue além do nó
    for p in n.pecas:
        if not leve(p):
            pontas.append((p.nome.split()[0], p.perfil, 0 if redonda(p) else _continua(n, p)))
            if n.parafusos:
                e = _eixo(_principal(n, p))
                ao_longo[pontas[-1][:2]].append(sorted(abs(float((b.meio - n.ponto) @ e)) for b in n.parafusos))
    chave = (tuple(sorted(Counter((b.nome, b.comprimento) for b in n.parafusos).items())), tuple(sorted(p.perfil for p in n.pecas if leve(p) and p.elemento != ps.CHAPA)),
             tuple(sorted(Counter(pontas).items())))
    return _Forma(n, chave, do_meio, {k: np.unique(np.round(np.concatenate(v), 1)) for k, v in cantos.items()}, raio, {k: np.array(sorted(v)) for k, v in ao_longo.items()})


def _continua(n: Ligacao, p: mc.Peca) -> int:
    """Para quantos lados a peça passa do que o detalhe mostra dela."""
    c = _principal(n, p)
    e = _eixo(c)
    s, dela = np.array([b.meio @ e for b in n.parafusos] or [n.ponto @ e]), np.vstack(c.faces) @ e
    return int(dela.min() < s.min() - ALEM) + int(dela.max() > s.max() + ALEM)


def _iguais(a: _Forma, b: _Forma) -> bool:
    """A mesma ligação, direita ou espelhada: as distâncias ao meio do nó não mudam com o giro nem com o espelho,
    nem o quanto cada parafuso se afasta dele ao longo de cada peça, que diz para que lado a furação está virada."""
    if a.chave != b.chave or len(a.parafusos) and np.abs(a.parafusos - b.parafusos).max() > IGUAL_NO_FURO:
        return False
    if any(np.abs(v - b.ao_longo[k]).max() > IGUAL_NO_FURO for k, v in a.ao_longo.items()):
        return False
    for x, y in ((a, b), (b, a)):
        for k, d in x.cantos.items():
            d = d[d < x.raio - BEIRA]
            outros = y.cantos.get(k)
            if not len(d):
                continue
            if outros is None or not len(outros) or np.abs(d[:, None] - outros[None]).min(1).max() > IGUAL_NO_CANTO:
                return False
    return True


def tipos(nos: list[Ligacao], primeiro: int = 1) -> list[Tipo]:
    """Um detalhe para cada ligação diferente: as dos pilares primeiro, depois as das tesouras, vigas e barras; em cada uma, a mais repetida na frente."""
    grupos: dict[tuple, list] = defaultdict(list)
    for n in sorted(nos, key=lambda n: tuple(np.round(n.ponto[[2, 1, 0]], -1))):
        f = _forma(n)
        for g in grupos[f.chave]:
            if _iguais(g[0], f):
                g.append(f)
                break
        else:
            grupos[f.chave].append([f])
    lista = [[f.no for f in g] for gs in grupos.values() for g in gs]
    lista.sort(key=lambda g: (_massa(g[0].apoio)[1], not g[0].parafusos, g[0].apoio.perfil, -len(g[0].parafusos), -len(g), tuple(np.round(g[0].ponto[[2, 1, 0]], -1))))
    return [_do_grupo(k, g) for k, g in enumerate(lista, primeiro)]


def _do_grupo(numero: int, nos: list[Ligacao]) -> Tipo:
    marcas: dict[tuple, dict] = {}
    for n in nos:
        for p in n.pecas:
            marcas.setdefault((_singular(p.nome), p.perfil if not leve(p) or p.elemento != ps.CHAPA else ""), {})[p.marca] = None
    n = nos[0]
    chegam = list(dict.fromkeys(_singular(p.nome) for p in n.vigas if not leve(p))) or ["Chapa"]
    apoio = _singular(n.apoio.nome)
    texto = f"Encontro de {_no_plural(apoio)}" if chegam == [apoio] else f"{' e '.join(x if not k else x.lower() for k, x in enumerate(chegam))} em {apoio.lower()}"
    return Tipo(numero, nos, titulo=texto, marcas={k: list(v) for k, v in marcas.items()})


def _singular(nome: str) -> str:
    """«Pilares laterais», como o arquivo chama o grupo, numa peça só."""
    return {"Pilares": "Pilar"}.get(nome.split()[0], nome.split()[0] if nome.startswith("Longarina") else nome)


def _no_plural(nome: str) -> str:
    """«meios banzos», «contraventos»."""
    return " ".join(x + ("es" if x.endswith("r") else "s") for x in nome.lower().split())


# --- o desenho --------------------------------------------------------------------------------------------------------------
def desenhos(o, ds: list[Tipo]) -> list:
    return [_detalhe(_montar(o, d)) for d in ds]


def linhas_do_quadro(ds: list[Tipo]) -> list[list[str]]:
    """Detalhe, quantidade, ligação, perfis que se encontram e parafusos de cada nó."""
    saida = []
    for d in ds:
        n = d.nos[0]
        bs = Counter((b.nome, b.comprimento) for b in n.parafusos)
        saida.append([d.nome, str(d.quantidade), d.titulo, " + ".join(dict.fromkeys(p.perfil for p in n.pecas if not leve(p))),
                      " + ".join(f"{q}x ø{mc.em_polegadas(x)}x{mc.em_polegadas(c)}" for (x, c), q in sorted(bs.items())) or "Rosca na ponta da barra"])
    return saida


def nome_do_desenho(d: Tipo) -> str:
    return f"Detalhe {d.numero:02d}"


def _eixo(c: vs.Corpo) -> np.ndarray:
    q = np.vstack(c.faces)
    return np.linalg.svd(q - q.mean(0), full_matrices=False)[2][0]


def _quadro(n: Ligacao) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(direita, para cima, para quem olha) da vista de frente: olhando ao longo da maioria dos parafusos, com a vertical em pé."""
    if n.parafusos:
        grupos: list[list] = []
        for b in n.parafusos:
            g = next((g for g in grupos if abs(float(g[0] @ b.d)) > DE_FRENTE), None)
            grupos.append([b.d]) if g is None else g.append(b.d)
        # entre as direções com o mesmo número de parafusos, a deitada
        para = np.array(max(grupos, key=lambda g: (len(g), -abs(float(g[0][2]))))[0], float)
    else:                                                    # a barra redonda na alma da peça: olhando de frente para a alma
        e, d = _eixo(n.apoio.corpos[0]), _eixo(n.vigas[0].corpos[0])
        para = np.cross(e, np.cross(d, e))
        para = np.cross(e, para) if np.linalg.norm(para) > 0.1 else np.cross(e, mv.Z)
    para /= np.linalg.norm(para)
    if abs(float(para[2])) > 0.9:                            # os parafusos em pé: eles se veem por cima, e a frente é a elevação da peça deitada
        cima = mv.Z if n.apoio.elemento == pd.PILAR and abs(float(para[2])) > DE_FRENTE else para * np.sign(para[2])
        deitadas = sorted((redonda(p), round(abs(float(e[2])), 1), k, e) for k, p in enumerate(n.pecas) if not leve(p) for e in [_eixo(_principal(n, p))])
        direita = deitadas[0][3] if deitadas else mv.X
        direita = direita - (direita @ cima) * cima
        direita *= (1.0 if direita[0] > 1e-3 or abs(direita[0]) <= 1e-3 and direita[1] > 0 else -1.0) / np.linalg.norm(direita)
        return direita, cima, np.cross(direita, cima)
    para = para * (1.0 if para[1] < -1e-3 or abs(para[1]) <= 1e-3 and para[0] > 0 else -1.0)
    cima = mv.Z - (mv.Z @ para) * para
    cima /= np.linalg.norm(cima)
    return np.cross(cima, para), cima, para


def _principal(n: Ligacao, p: mc.Peca) -> vs.Corpo:
    """O perfil da peça que está no nó; na tesoura, o banzo, e não a diagonal."""
    perfis = [c for c in p.corpos if c.tipo == pd.PERFIL]
    if len(perfis) < 2:
        return (perfis or p.corpos)[0]
    perto = [c for c in perfis if c.dados.nome == p.perfil] or perfis
    c = min(perto, key=lambda c: _ate(c, n.ponto))
    return c if _ate(c, n.ponto) < ALEM else min(perfis, key=lambda c: _ate(c, n.ponto))


def _ate(c: vs.Corpo, q) -> float:
    """A distância do ponto à aresta mais próxima: a caixa de um banzo inclinado passa pelo ponto mesmo com ele longe."""
    a, v = c.arestas[:, 0], c.arestas[:, 1] - c.arestas[:, 0]
    t = np.clip(((q - a) * v).sum(1) / np.maximum((v * v).sum(1), 1e-9), 0.0, 1.0)
    return float(np.linalg.norm(a + t[:, None] * v - q, axis=1).min())


@dataclass(eq=False)
class _Trecho:
    """Um pedaço da peça comprida: sem a linha do corte, para a vista de lado, que leva a de interrupção, e com ela, para a de ponta."""
    aberto: vs.Corpo
    fechado: vs.Corpo
    eixo: np.ndarray


def _vistos(corpos, para) -> list[vs.Corpo]:
    """`para` None: na perspectiva."""
    return [c if not isinstance(c, _Trecho) else c.fechado if para is None or abs(float(c.eixo @ para)) > 0.7 else c.aberto for c in corpos]


def _recortados(n: Ligacao) -> tuple[list[vs.Corpo], list[tuple]]:
    """(os corpos do nó, com as peças compridas interrompidas perto dele; [(peça, pontos do corte, direção da peça)]). Da tesoura ficam o banzo e o que
    está preso no nó."""
    pontas = np.array([p for b in n.parafusos for p in (b.p, b.p + b.d * b.mm)] or [n.ponto])
    lo, hi = pontas.min(0) - n.alem, pontas.max(0) + n.alem
    presas = {id(c) for c in _presas(n.parafusos)}
    corpos, cortes = [], []
    for p in n.pecas:
        if leve(p):
            corpos += p.corpos
            continue
        fora = {id(c) for c in p.corpos} - {id(c) for c in n.do_modelo.do_apoio} if n.do_modelo is not None and p is n.apoio else set()      # as do detalhe de outro nó
        trechos = [_principal(n, p), *(c for c in p.corpos if id(c) in presas)]
        if p.elemento == pd.ESCADA or len(p.corpos) < 8:     # a dobra do banzo, as almas da barra composta
            trechos += [c for c in p.corpos if c.tipo == pd.PERFIL and c.dados.nome == p.perfil and ml._afastado(c, n.ponto) < ALEM / 2 and _ate(c, n.ponto) < 2 * ALEM]
        limites = []
        for c in {id(c): c for c in trechos}.values():
            if float(max(c.caixa[1] - c.caixa[0])) < LEVE / 2:
                corpos.append(c)
                continue
            e = _eixo(c)
            s = pontas @ e
            a, b = float(s.min()) - n.alem, float(s.max()) + n.alem
            dele = np.vstack(c.faces) @ e
            planos = [(a * e, e), (b * e, -e)]
            x, y = ml.cortado([c], planos), mk.aparado(c, planos)
            if not x or y is None:
                continue
            limites.append((e, a, b))
            corpos.append(_Trecho(x[0], y, e))
            q = np.vstack(x[0].faces)
            cortes += [(p, q[np.abs(q @ e - t) < 1.0], e) for t, passa in ((a, dele.min() < a - 1), (b, dele.max() > b + 1)) if passa]
        for c in p.corpos:                                   # as chapas da peça junto do nó
            m = (c.caixa[0] + c.caixa[1]) / 2
            if c.tipo == pd.CHAPA and id(c) not in presas and id(c) not in fora and p.elemento != pd.ESCADA and (c.caixa[0] < hi).all() and (c.caixa[1] > lo).all() and \
                    all(a < float(m @ e) < b for e, a, b in limites):
                corpos.append(c)
    return corpos, cortes


@dataclass(eq=False)
class _Montado:
    """As quatro vistas de um detalhe, cada uma com os seus objetos, e a caixa delas (m da folha, com a origem da vista de frente em 0, 0)."""
    d: Tipo
    f: _Folha
    partes: list                              # objetos de [elevação, planta, lateral, perspectiva]
    caixas: list


def _montar(o, d: mn.Tipo, n: Ligacao | None = None) -> _Montado:
    """De frente para os parafusos, por cima e de lado, cada uma na origem dela, e a perspectiva. `n`: o nó do modelo, em `metalica_quadrantes`."""
    tipica = ESCALA if n is None else o.escala_tipica("ligacao")
    f = _Folha(o.escala(nome_do_desenho(d), min(tipica, ml.ESCALA_DO_TRAVEJAMENTO) if n is not None and n.do_modelo.tipo == mc.TRAVEJAMENTO else tipica))
    n = n or d.nos[0]
    frente = _frente_do_modelo(o, n)
    x, y, z = _quadro(n) if frente is None else frente[0]
    corpos, cortes = _recortados(n)
    if frente is not None and n.apoio.elemento == pd.PILAR:
        corpos += ml._porcas_da_base(o, n.do_modelo, [c for c in corpos if not isinstance(c, _Trecho) and c.tipo == pd.CHAPA], n.do_modelo.eixo_do_apoio)
    vistas = [(x, y), (x, -z), (-z, y)]                      # de frente, por cima e da direita
    inteiros = _vistos(corpos, None)
    falta = _chamadas(o, n, inteiros, vistas) if frente is None else [[], [], []]           # a frente já chama tudo
    partes, caixas = [], []
    f.em(0.0, 0.0)
    for k, (direita, cima) in enumerate(vistas):
        q = np.vstack([v for c in inteiros for v in c.faces]) - n.ponto
        caixa = (float((q @ direita).min()), float((q @ cima).min()), float((q @ direita).max()), float((q @ cima).max()))
        if frente is not None and k == 0:
            frente[1](f, mv.Ocupado())
        elif frente is not None and k == 2 and n.do_modelo.tipo == mc.TRAVEJAMENTO:
            ml.corte_do_travejamento(f, n.do_modelo)
        else:
            _vista(f, n, _vistos(corpos, np.cross(direita, cima)), cortes, direita, cima, caixa, falta[k])
            if frente is not None and k == 2:
                ml.alturas_na_lateral(f, mv.Ocupado(), n.do_modelo)
        partes.append(f.objetos[:])
        caixas.append(_caixa(f))
        f.objetos.clear()
    direita, cima = mp.olhar(*_de_onde(z, n))
    mp.linhas_da_perspectiva(f, [*inteiros, *mp.miudos([b for b in n.parafusos if not isinstance(b, mc.SoldaDaBarra)], [])], direita, cima)
    partes.append(f.objetos[:])
    caixas.append(_caixa(f))
    f.objetos.clear()
    return _Montado(d, f, partes, caixas)


def _caixa(f: _Folha) -> tuple:
    """A caixa da vista com os textos deitados na largura que eles têm no papel."""
    x0, y0, x1, y1 = f.caixa(f.objetos)
    textos = [o.anotacao for o in f.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and abs(o.anotacao.angulo) < 1e-6]
    return x0, y0, max([x1, *(a.pontos[0][0] + _largura(a.texto, a.altura_texto) * f.mm for a in textos)]), y1


def _frente_do_modelo(o, n: Ligacao) -> tuple | None:
    """((direita, para cima, para quem olha), como desenhar) a chapa de nó, o cruzamento e o suporte de terça do modelo, que levam de frente as medidas do
    ponto de trabalho, os rasgos e as folgas. None: a vista é a das ligações do arquivo."""
    no = n.do_modelo
    if no is None or no.tipo not in mc.DAS_BARRAS:
        return None
    x, y = ml.eixos_do_no(no)

    def desenhar(f: _Folha, oc) -> None:
        if no.tipo == mc.DE_TERCA:
            ml._suporte(o, f, oc, no)
        elif no.tipo == mc.TRAVEJAMENTO:
            ml._travejamento(f, oc, no)
        elif no.tipo == mc.DE_BARRA or no.em_tubo:
            ml._contraventamento(o, f, oc, no)
        else:
            ml._cruzamento(o, f, oc, no)
    return (x, y, np.cross(x, y)), desenhar


TITULO_MM = 16.0                 # do pé do título ao pé das vistas
ENTRE_MM = 8.0                   # de papel, entre uma vista e a outra, com as cotas e as chamadas delas


def _detalhe(m: _Montado, sob: str = ""):
    d, sob = m.d, sob or m.d.titulo.upper()
    em_quadrantes(m.f, m.partes, m.caixas, f"{d.nome} ({d.quantidade}X)", sob)
    return _documento(m.f, nome_do_desenho(d), LIGACOES, 300 + d.numero, no=d.nome, quantidade=d.quantidade, espelhados=d.espelhados)


def em_quadrantes(f: _Folha, partes, caixas, titulo: str, sob: str) -> None:
    """A planta e a perspectiva em cima, a elevação e a vista de lado embaixo, com o título no canto de baixo à esquerda. Cada vista fica a `ENTRE_MM` da
    vizinha; a planta na prumada da elevação e a vista de lado no nível dela. `partes` e `caixas`: elevação, planta, lado e perspectiva."""
    mm = f.mm
    pe_mm = TITULO_MM + 3.4 * sob.count("\n")
    e, p, l, v = caixas
    vao = ENTRE_MM * mm

    def acima(x0: float, x1: float, baixo: float, postas) -> float:
        """Quanto subir a vista de x0 a x1, com o pé em `baixo`, para passar das `postas` que ficam debaixo dela."""
        return max((c[3] + vao - baixo for c in postas if c[0] < x1 + vao and c[2] > x0 - vao), default=-math.inf)
    dl = e[2] + vao - l[0]
    lado = (l[0] + dl, l[1], l[2] + dl, l[3])
    dp = acima(p[0], p[2], p[1], [e, lado])
    planta = (p[0], p[1] + dp, p[2], p[3] + dp)
    # a perspectiva no meio da vista de lado e da planta, sem encostar em nenhuma
    largura, altura = v[2] - v[0], v[3] - v[1]
    x0 = max((lado[0] + lado[2] - largura) / 2, planta[2] + vao)
    y0 = max((planta[1] + planta[3] - altura) / 2, acima(x0, x0 + largura, 0.0, [e, lado]))
    lugares = [(0.0, 0.0), (0.0, dp), (dl, 0.0), (x0 - v[0], y0 - v[1])]
    esquerda, pe = min(e[0], planta[0]), min(e[1], lado[1])
    for objetos, (i, j) in zip(partes, lugares):
        f.objetos += [deslocado(q, i - esquerda, j - pe + pe_mm * mm) for q in objetos]
    f.em(0.0, 0.0)
    mv.titulo(f, titulo, (0.8 * mm, (pe_mm - 6.0) * mm), sob=sob)


def _de_onde(z, n: Ligacao) -> tuple[float, float]:
    """(azimute, elevação) da perspectiva. No nó do modelo visto de cima, do canto para o qual as barras saem: do outro, o banzo esconde a chapa."""
    if abs(float(z[2])) < 0.9:
        return math.degrees(math.atan2(z[1], z[0])) + 35.0, 25.0
    az = mp.AZIMUTE + 35.0
    if n.do_modelo is not None:
        d = sum(ml.para_fora(n.do_modelo, v) for v in n.do_modelo.vigas)
        if math.hypot(d[0], d[1]) > 0.2:
            az = max((az + 90.0 * k for k in range(4)), key=lambda a: round(d[0] * math.cos(math.radians(a)) + d[1] * math.sin(math.radians(a)), 6))
    return az, 25.0


def _chamadas(o, n: Ligacao, corpos, vistas) -> list[list]:
    """[das três vistas: [(textos, pontos da peça)]]: cada coisa é chamada uma vez, na vista em que ela se vê melhor e que tem menos chamadas."""
    saida: list[list] = [[], [], []]

    def por(textos, quais, pesos) -> None:
        k = max(range(3), key=lambda k: pesos[k] - 0.22 * len(saida[k]) - 0.01 * k)
        saida[k].append((textos, quais))
    aonde = [np.cross(a, b) for a, b in vistas]
    grupos: list[list] = []
    for b in n.parafusos:
        g = next((g for g in grupos if abs(float(g[0].d @ b.d)) > DE_FRENTE and (g[0].nome, g[0].comprimento) == (b.nome, b.comprimento)), None)
        grupos.append([b]) if g is None else g.append(b)
    for g in grupos:
        por(ml._textos(g), g, [abs(float(g[0].d @ p)) for p in aonde])
    vistos = set()
    for p in n.pecas:
        meus = [c for c in corpos if c.dono is p]
        compridos = [c for c in meus if c.tipo == pd.PERFIL and (n.do_modelo is not None or c.dados.nome == p.perfil) and not leve(p)]
        if compridos and (k := (n.nome(p), p.perfil)) not in vistos:
            vistos.add(k)
            c = min(compridos, key=lambda c: float(np.linalg.norm((c.caixa[0] + c.caixa[1]) / 2 - n.ponto)))
            e = _eixo(c)
            rosca = ["ROSCA E PORCAS A DEFINIR"] if redonda(p) and not n.parafusos else []
            por([n.nome(p).upper(), p.perfil, *rosca], [c], [1.0 - 0.8 * abs(float(e @ q)) for q in aonde])
        for c in meus:
            if any(c is q for q in compridos):
                continue
            marca = getattr(c.dados, "marca", "")
            if (k := marca or getattr(c.dados, "nome", "") or getattr(c.dados, "chapa", id(c))) in vistos:
                continue
            vistos.add(k)
            maior = max(c.faces, key=lambda fa: float(np.linalg.norm(np.cross(fa - fa[0], np.roll(fa, -1, 0) - fa[0]).sum(0))))
            por(_textos_da_chapa(o, n, p, c), [c], [abs(float(vs.normal(maior) @ q)) for q in aonde])
    return saida


def _textos_da_chapa(o, n: Ligacao, p: mc.Peca, c: vs.Corpo) -> list[str]:
    if n.do_modelo is not None:
        return ml._texto_da_chapa(o, n.do_modelo, c) or [n.nome(p).upper(), getattr(c.dados, "nome", "")]
    marca = c.dados.marca
    nome = f"{marca} ({_singular(p.nome).upper()} {p.marca})" if marca != p.marca else marca
    soldas = sorted({(perna, lados) for a, _b, perna, lados, *_r in p.soldas if a is c}, reverse=True)
    if soldas:
        return [nome, c.dados.nome, *(f"SOLDA {_mm(perna)} mm, {'2 LADOS' if lados == 2 else '1 LADO'}" for perna, lados in soldas), *_sem_solda(n, p, c)]
    return [nome, c.dados.nome, *_sem_solda(n, p, c)]


def _sem_solda(n: Ligacao, p: mc.Peca, c: vs.Corpo) -> list[str]:
    """A chapa solta que encosta numa peça sem parafuso: a solda das duas não está no arquivo, e não se inventa uma."""
    if p.elemento != ps.CHAPA:
        return []
    presas = {id(q) for b in n.parafusos if p in b.pecas for q in b.pecas}
    return [f"SOLDA NA PEÇA {_singular(q.nome).upper()}: A DEFINIR" for q in n.pecas if not leve(q) and id(q) not in presas and _encosta(c, q)][:1]


def _vista(f: _Folha, n: Ligacao, corpos, cortes, x, y, caixa, chamadas) -> None:
    oc, para = mv.Ocupado(), np.cross(x, y)
    ml._linhas(f, oc, corpos, n, x, y, ocultas=lambda _c: True)           # a alma atrás da mesa, a aba da cantoneira, o enrijecedor do Ue
    vistos = set()
    parafusos = [b for b in n.parafusos if not isinstance(b, mc.SoldaDaBarra)]
    for b in sorted(parafusos, key=lambda b: -float(b.meio @ para)):         # dos que caem no mesmo lugar, o da frente
        if (k := tuple(round(float(v @ u) / 4) for v in (b.p - n.ponto, b.p + b.d * b.mm - n.ponto) for u in (x, y))) not in vistos:
            vistos.add(k)
            mv.parafuso_na_vista(f, b, n.ponto, x, y, corpos)
    for b in n.parafusos:
        q = [f.p(((p - n.ponto) @ x, (p - n.ponto) @ y)) for p in (b.p, b.p + b.d * b.mm)]
        r = 0.9 * b.ø / 1000
        oc.caixa(min(q[0][0], q[1][0]) - r, min(q[0][1], q[1][1]) - r, max(q[0][0], q[1][0]) + r, max(q[0][1], q[1][1]) + r)
    for _p, q, e in cortes:
        r = np.array([e @ x, e @ y])
        if len(q) and np.linalg.norm(r) > 0.3:
            g = np.array([-r[1], r[0]]) / np.linalg.norm(r)
            ps_ = np.column_stack([(q - n.ponto) @ x, (q - n.ponto) @ y])
            w = ps_ @ g
            ml._quebra(f, oc, ps_[int(w.argmin())], ps_[int(w.argmin())] + g * float(np.ptp(w)), 14.0)
    _cotas(f, oc, n, x, y, para, caixa)
    meio = np.array([(caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2])
    itens = []
    for textos, quais in chamadas:
        if isinstance(quais[0], mc.Parafuso):
            ps_ = np.array([[(b.meio - n.ponto) @ x, (b.meio - n.ponto) @ y] for b in quais])
        else:
            q = np.vstack(quais[0].faces) - n.ponto
            ps_ = np.column_stack([q @ x, q @ y])
            ps_ = ps_ * 0.94 + ps_.mean(0) * 0.06
        itens.append((textos, ps_))
    for textos, ps_ in itens:
        # no canto da peça em que o texto fica mais livre
        cantos = np.unique(np.round(ps_), axis=0)
        cantos = sorted(cantos.tolist(), key=lambda p: -float(np.linalg.norm(np.array(p) - meio)))[:6]
        alvo = min(cantos, key=lambda p: mv.peso_da_chamada(f, oc, textos, f.p(p), tuple(_para(np.array(p) - meio)), DISTANCIAS))
        ml._chamar(f, oc, [(textos, np.array(alvo), _para(np.array(alvo) - meio))])


DISTANCIAS = ml.DISTANCIAS


def _para(v) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-6 else np.array([1.0, 1.0])


def _cotas(f: _Folha, oc, n: Ligacao, x, y, para, caixa) -> None:
    """Os furos vistos de frente e a borda das chapas que eles prendem: embaixo e à esquerda ou, na barra inclinada, ao longo dela."""
    frente = [b for b in n.parafusos if not isinstance(b, mc.SoldaDaBarra) and abs(float(b.d @ para)) > DE_FRENTE]
    no_papel = lambda p: np.array([(p - n.ponto) @ x, (p - n.ponto) @ y])
    inclinados: dict[int, tuple] = {}
    for p in n.pecas:
        perfil = next((c for c in p.corpos if c.tipo == pd.PERFIL), None)
        if leve(p) or perfil is None or p.elemento in (pd.PILAR, pd.VIGA, pd.ESCADA):
            continue
        e = _eixo(perfil)
        r = np.array([e @ x, e @ y])
        meus = [b for b in frente if p in b.pecas]
        if meus and np.linalg.norm(r) > 0.9 and min(abs(r)) > 0.05:
            inclinados[id(p)] = (p, perfil, r / np.linalg.norm(r), meus)
    ja = set()
    for p, perfil, r, meus in inclinados.values():
        q = np.array([no_papel(v) for v in np.vstack(perfil.faces)])
        furos = np.array([no_papel(b.meio) for b in meus])
        r = r if float(q.mean(0) @ r) > float(furos.mean(0) @ r) else -r
        g = np.array([-r[1], r[0]])
        g = g if float(g @ (furos.mean(0) - 0)) >= 0 or g[1] > 0 else -g
        borda = float((q @ g).max())
        s = [float((q @ r).min()), *sorted(float(v) for v in furos @ r)]
        s = _unicos(s, 1.0)
        if (medidas := tuple(round(b - a) for a, b in pairwise(s))) in ja:             # a barra igual do outro lado
            continue
        ja.add(medidas)
        ml._cadeia(f, oc, [tuple(r * v + g * borda) for v in s], tuple(g), 7.0)
    dos_inclinados = {id(b) for _p, _c, _r, meus in inclinados.values() for b in meus}
    retos = [b for b in frente if id(b) not in dos_inclinados]

    def dos_furos(bs) -> list:
        """Os furos e a borda das chapas que eles prendem."""
        saida = [no_papel(b.meio)[None] for b in bs]
        for c in _presas(bs):
            faces = [np.array([no_papel(v) for v in fa]) for fa in c.faces]
            if float(max(c.caixa[1] - c.caixa[0])) < LEVE / 2 and _no_esquadro(faces):
                q = np.vstack(faces)
                saida.append(np.array([q.min(0), q.max(0)]))
        return saida
    bordas = dos_furos(retos)
    if not n.parafusos:                                      # as barras rosqueadas vistas de ponta, e a altura da peça que elas atravessam
        pontas = []
        for p in n.vigas:
            e = _eixo(p.corpos[0])
            if abs(float(e @ para)) > 0.9:
                m = np.vstack(p.corpos[0].faces).mean(0)
                pontas.append(no_papel(m + e * float((n.ponto - m) @ e))[None])
        if pontas:
            q = np.array([no_papel(v) for v in np.vstack(_principal(n, n.apoio).faces)])
            r = int(abs(float(_eixo(_principal(n, n.apoio)) @ x)) > 0.7)             # a peça deitada: a altura é y
            extremos = np.tile(pontas[0], (2, 1))
            extremos[:, r] = q[:, r].min(), q[:, r].max()
            bordas = [*pontas, extremos]
    f.com_meio = True
    # no nó do modelo, uma corrente por viga que chega: a chapa de topo na mesa e a chapa simples na alma têm furações diferentes
    grupos = [dos_furos(g) for v in n.vigas if (g := [b for b in retos if any(q is v for q in b.pecas)])] if n.do_modelo is not None else [bordas]
    for k in (0, 1):
        postas: list[list] = []
        for g in grupos:
            vs_ = _unicos([float(v) for v in np.vstack(g)[:, k]], 1.0) if g else []
            if len(vs_) < 2 or any(len(vs_) == len(q) and np.abs(np.subtract(vs_, q)).max() < 1.0 for q in postas):
                continue
            lado, fila = (-1.0, 1.0)[len(postas) % 2], 7.0 + 6.0 * (len(postas) // 2)    # embaixo e à esquerda; a segunda, do outro lado
            postas.append(vs_)
            na_folha = [f.p((v, 0.0) if k == 0 else (0.0, v))[k] for v in vs_]
            pe = f.p((caixa[0], caixa[1]) if lado < 0 else (caixa[2], caixa[3]))[1 - k]
            antes = len(oc.caixas)
            mv.corrente(f, na_folha, pe + lado * fila * f.mm, k == 1, pes=dict.fromkeys(na_folha, pe), oc=oc)
            if n.do_modelo is not None:                      # a chamada prefere cruzar as linhas a ficar sobre um número ou encostada nele
                d = 1.2 * f.mm
                oc.caixas += [(c[0] - d, c[1] - d, c[2] + d, c[3] + d) for c in oc.caixas[antes:]] * 3


def _no_esquadro(faces) -> bool:
    """O lado mais comprido da chapa, na vista, está deitado ou em pé."""
    lados = np.vstack([np.roll(fa, -1, 0) - fa for fa in faces])
    d = lados[int(np.linalg.norm(lados, axis=1).argmax())]
    return float(min(abs(d)) / (np.linalg.norm(d) or 1.0)) < 0.02
