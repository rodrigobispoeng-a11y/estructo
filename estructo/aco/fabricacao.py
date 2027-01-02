"""Peças de fabricação do edifício metálico (MET.22, pedido do Eng. Rodrigo de 25/12/2026): o que a fábrica corta, fura e solda, com a
marca de montagem de cada peça. Sem Qt.

O modelo guarda os eixos e os perfis; daqui saem os conjuntos (pilar com a base, os enrijecedores e as chapas que recebem as vigas; viga com
os recortes, os furos e as chapas de topo), as chapas iguais juntas, os parafusos e os chumbadores. As ligações são típicas, montadas pelos
critérios «Metálicas: detalhe» e pelas distâncias da NBR 8800:2024 (6.3.9 e 6.3.11); a resistência delas não é verificada aqui (D-3160).

Tudo em mm. Cada conjunto tem eixos próprios: `s` ao longo da peça, `u` na largura da mesa e `v` na altura do perfil, com a origem de `u` e
`v` no centro da caixa. As chapas são caixas nesses eixos e os furos, cilindros paralelos a um deles.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import pairwise
from typing import ClassVar

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import ligacoes as lg
from estructo.aco import numeracao as nu
from estructo.aco import pecas_exatas as px
from estructo.aco.peca_curva import CurvaDaPeca, da_barra
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria.canto_do_recorte import raio_que_cabe
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import dos_perfis

PILAR, VIGA, BARRA, TRELICA = "Pilar", "Viga", "Barra", "Treliça"
PELA_VINCULACAO, SIMPLES, TOPO = "Pela vinculação do modelo", "Chapa simples na alma", "Chapa de topo"
LIGACOES = (PELA_VINCULACAO, SIMPLES, TOPO)
BASE, DE_TOPO, ENRIJECEDOR, DE_LIGACAO, ARRUELA = "B", "TP", "ER", "LT", "AR"       # prefixos das chapas
CANTONEIRA = "Cantoneira de ligação"        # MET.28d: a função do pedaço de perfil das ligações
EM_TRELICA = (cj.TESOURA, cj.PILAR)
# parafuso em polegada: (mm, furo-padrão em mm, o que passa da pega com a porca e a arruela em mm); furos da série de montagem do escritório
PERTO_DA_PONTA = 0.6            # m: de uma peça à ponta livre de um perfil curvo
PARAFUSOS = {'3/8"': (9.5, 11.0, 18.0), '1/2"': (12.7, 14.0, 21.5), '5/8"': (15.9, 18.0, 26.0), '3/4"': (19.05, 21.0, 29.5),
             '7/8"': (22.2, 24.0, 32.5), '1"': (25.4, 27.0, 36.0), '1 1/4"': (31.8, 34.0, 45.5), '1 1/2"': (38.1, 42.0, 52.0),
             '1 3/4"': (44.5, 48.0, 62.0), '2"': (50.8, 54.0, 70.0)}
CHAPAS_COMERCIAIS = (4.75, 6.35, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0, 31.5, 37.5, 44.5, 50.0)
CHANFRO = 20.0                  # mm, no canto do enrijecedor junto do raio de concordância
FOLGA_DO_RECORTE = 10.0         # mm, entre a mesa recortada e a da viga que apoia
RETO = math.radians(1.0)        # a viga que chega ao pilar ou à viga fora do esquadro por mais do que isto não ganha ligação típica
PERTO = 0.03                    # m
DENSIDADE = 7850e-9             # kg/mm³
POLEGADA = 25.4
SEM_RESISTENCIA = ("ligações e bases típicas, montadas pelos critérios, sem verificação da resistência, salvo as chapas de nó dos contraventamentos, no processamento "
                   "global: confira na calculadora «Ligação metálica» antes de fabricar.")


# --- o que se fabrica -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Furo:
    eixo: str                   # "s", "u" ou "v": a direção do furo
    s: float
    u: float
    v: float
    d: float


@dataclass(frozen=True)
class Chapa:
    """Uma chapa como sai do corte: `largura` × `altura` × `t`, com os furos (x, y, ø) a partir do canto de baixo à esquerda."""
    prefixo: str
    largura: float
    altura: float
    t: float
    aco: str
    furos: tuple = ()
    chanfros: tuple = ()         # cantos chanfrados: 0 embaixo à esquerda, 1 embaixo à direita, 2 em cima à direita, 3 em cima à esquerda
    grade: ClassVar[str] = ""       # AS.5: a chapa das ligações nunca é grade de piso; ver `pecas_exatas.ChapaExata`
    barra: ClassVar[str] = ""       # AS.10: nem barra chata
    madeira: ClassVar[str] = ""     # AS.11c: nem prancha
    esticador: ClassVar[str] = ""   # MET.39b: nem esticador
    comprada: ClassVar[bool] = False
    rotulo: ClassVar[str] = ""
    dobras: ClassVar[tuple] = ()
    texto, espessura_escrita = px.ChapaExata.texto, px.ChapaExata.espessura_escrita

    @property
    def contorno(self) -> list[tuple[float, float]]:
        a, b, c = self.largura, self.altura, CHANFRO
        cantos = (((0.0, c), (c, 0.0)), ((a - c, 0.0), (a, c)), ((a, b - c), (a - c, b)), ((c, b), (0.0, b - c)))
        retos = ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b))
        return [p for k in range(4) for p in (cantos[k] if k in self.chanfros else (retos[k],))]

    @property
    def area(self) -> float:
        return self.largura * self.altura - len(self.chanfros) * CHANFRO ** 2 / 2 - sum(math.pi * d * d / 4 for _x, _y, d in self.furos)

    @property
    def peso(self) -> float:
        return self.area * self.t * DENSIDADE

    @property
    def pintura(self) -> float:
        """m², as duas faces."""
        return 2 * self.area * 1e-6

    def _girada(self, k: int) -> Chapa:
        """k: 1 espelha na largura, 2 na altura, 3 nas duas."""
        furos, a, b = self.furos, self.largura, self.altura
        trocas = {1: (1, 0, 3, 2), 2: (3, 2, 1, 0), 3: (2, 3, 0, 1)}.get(k)
        if trocas is None:
            return replace(self, furos=tuple(sorted(furos)), chanfros=tuple(sorted(self.chanfros)))
        return replace(self, furos=tuple(sorted((a - x if k & 1 else x, b - y if k & 2 else y, d) for x, y, d in furos)),
                       chanfros=tuple(sorted(trocas[c] for c in self.chanfros)))

    @property
    def forma(self) -> Chapa:
        """A mesma chapa, virada ou não, dá a mesma forma."""
        return min((_redondo(self._girada(k)) for k in range(4)), key=lambda c: (c.furos, c.chanfros))


def _redondo(c: Chapa) -> Chapa:
    return replace(c, largura=round(c.largura, 1), altura=round(c.altura, 1), t=round(c.t, 3),       # o resto da subtração não faz outra chapa
                   furos=tuple(tuple(round(x, 1) + 0.0 for x in f) for f in c.furos))


@dataclass(frozen=True)
class Parte:
    """Chapa soldada no conjunto: a caixa (s0, s1, u0, u1, v0, v1)."""
    prefixo: str
    caixa: tuple[float, ...]
    furos: tuple[Furo, ...] = ()
    aco: str = ""
    chanfros: tuple = ()

    @property
    def normal(self) -> int:
        """O eixo da espessura: 0 s, 1 u, 2 v."""
        lados = [self.caixa[2 * k + 1] - self.caixa[2 * k] for k in range(3)]
        return lados.index(min(lados))

    @property
    def chapa(self) -> Chapa:
        n = self.normal
        x, y = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[n]
        c = self.caixa
        furos = tuple(((f.s, f.u, f.v)[x] - c[2 * x], (f.s, f.u, f.v)[y] - c[2 * y], f.d) for f in self.furos)
        return Chapa(self.prefixo, c[2 * x + 1] - c[2 * x], c[2 * y + 1] - c[2 * y], c[2 * n + 1] - c[2 * n], self.aco, furos, self.chanfros)


@dataclass(frozen=True)
class Conjunto:
    """Uma peça que sai pronta da fábrica: o perfil de `s0` a `s1`, as chapas soldadas, os furos e os recortes (s0, s1, v0, v1, raio) dele."""
    elemento: str
    elemento_id: str
    nome: str
    perfil: str
    aco: str
    s0: float
    s1: float
    partes: tuple[Parte, ...] = ()
    furos: tuple[Furo, ...] = ()
    recortes: tuple = ()
    funcao: str = ""
    eixo_a_eixo: bool = False    # sem as pontas detalhadas
    origem: tuple = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))      # ponto (mm) e direções de s, u e v no edifício
    lado: int = 1                # MET.28c: para que lado de u fica a alma do U; -1 na peça lida da outra ponta
    onde: str = ""               # AS.2: o elemento e o trecho dele, para a numeração reconhecer a peça
    pontas: tuple = ()           # MET.28: a normal do corte, nos eixos da peça, de cada ponta fora do esquadro; () no esquadro
    contraflecha: float = 0.0    # AS.9l: mm, no meio do vão
    alturas: tuple = ()          # AS.4b: na altura variável, (altura, v do meio da seção) em `s0` e em `s1`
    bocas: tuple = ()            # MET.34b: (O, eixo, raio) em mm, nos eixos da peça, da boca de lobo de cada ponta, ou None
    uma_ponta: bool = False      # MET.34b: com `eixo_a_eixo`, uma das pontas já é a da ligação
    rasgos: tuple = ()           # MET.22b10: do tubo, um por parede: (A, B, normal da chapa, largura), nos eixos da peça
    curva: CurvaDaPeca | None = None         # AS.4c: a da barra calandrada, com `s` ao longo da corda
    aberturas: tuple = ()        # MET.42d: na alma, (s0, s1, v0, v1, raio)

    @property
    def comprimento(self) -> float:
        """Do perfil; no curvo, o desenvolvimento do eixo."""
        return self.s1 - self.s0 if self.curva is None else self.curva.desenvolvimento

    @property
    def acabado(self) -> tuple[float, float]:
        return (min([self.s0, *(p.caixa[0] for p in self.partes)]), max([self.s1, *(p.caixa[1] for p in self.partes)]))

    @property
    def seccao_media(self) -> pf.Perfil:
        """O perfil ou, na altura variável, o da altura média da peça, que dá o peso e a pintura."""
        p = pf.perfil(self.perfil)
        if not p.alturas:
            return p
        (h0, _c0), (h1, _c1) = self.variacao
        return pf.na_altura(replace(p, alturas=(h0, h1)), 0.5)

    @property
    def variacao(self) -> tuple:
        """`alturas`; na peça que não as traz (a barra de treliça), as do perfil inteiro. Vazio na altura constante."""
        return self.alturas or tuple((h, 0.0) for h in pf.perfil(self.perfil).alturas)

    def em(self, s: float) -> tuple[float, float]:
        """(altura, v do meio) da seção variável na abscissa `s`."""
        (h0, c0), (h1, c1) = self.variacao
        t = (s - self.s0) / self.comprimento
        return h0 + (h1 - h0) * t, c0 + (c1 - c0) * t

    def eixos_dos_cortes(self, secao) -> tuple[float, float]:
        """A abscissa em que o corte de cada ponta passa pelo eixo: a peça vai até o vértice mais comprido, em `s0` e em `s1`."""
        saida = []
        for k, (ponta, s) in enumerate(zip(self.pontas or ((), ()), (self.s0, self.s1))):
            e = s
            for _ in range(8 if ponta and self.variacao else 1 if ponta else 0):
                e = s - (-1.0, 1.0)[k] * _sobra(ponta, k, secao, *self._no_eixo_da_ponta(e))
            saida.append(e)
        return saida[0], saida[1]

    def _no_eixo_da_ponta(self, s: float) -> tuple:
        if not self.variacao:
            return ()
        (h0, c0), (h1, c1) = self.variacao
        return pf.perfil(self.perfil).h, self.em(s)[0], (h1 - h0) / self.comprimento, (c1 - c0) / self.comprimento

    def normais_das_mesas(self) -> tuple:
        """Nos eixos da peça, a da mesa de v menor e a da outra: na altura variável elas não estão no esquadro do eixo."""
        if not self.variacao:
            return (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)
        (h0, c0), (h1, c1) = self.variacao
        saida = []
        for lado in (-0.5, 0.5):
            m = (c1 - c0 + lado * (h1 - h0)) / self.comprimento
            saida.append((-m / math.hypot(1.0, m), 0.0, 1.0 / math.hypot(1.0, m)))
        return tuple(saida)

    def direcao_do_furo(self, f: Furo) -> tuple[float, float, float]:
        """Nos eixos da peça: o da mesa inclinada é no esquadro dela (AS.4h)."""
        if f.eixo == "v" and self.variacao:
            return self.normais_das_mesas()[f.v > self.em(f.s)[1]]
        return {"s": (1.0, 0.0, 0.0), "u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}[f.eixo]

    def _mesas(self, s, v):
        """A mesa que cada nível `v` acompanha, 1 a de cima: a do lado dele, e na borda de um recorte a que ele tira, também quando passa do meio da altura (D-4372)."""
        import numpy as np
        lado, meia = np.sign(v), pf.perfil(self.perfil).h / 2
        for s0, s1, v0, v1, _raio in self.recortes:
            aqui = (s > s0 - 0.1) & (s < s1 + 0.1)
            lado = np.where(aqui & (v > v0 - 0.01), 1.0, lado) if v1 >= meia - 0.1 else np.where(aqui & (v < v1 + 0.01), -1.0, lado)
        return lado

    def afunilado(self, pontos, retos=None):
        """Os pontos (s, u, v) da peça com a maior altura constante levados à altura de cada seção: a mesa acompanha a inclinação e a alma
        encolhe. Sem mudança no perfil de altura constante. `retos`: os mesmos pontos antes de as pontas irem ao corte."""
        if not self.variacao:
            return pontos
        import numpy as np
        p = np.array(pontos, float)
        h, c = self.em(p[..., 0])
        lado = self._mesas((p if retos is None else retos)[..., 0], p[..., 2])
        p[..., 2] += c - lado * (pf.perfil(self.perfil).h - h) / 2
        return p

    @property
    def peso_do_perfil(self) -> float:
        return self.seccao_media.massa * self.comprimento / 1000.0

    @property
    def peso(self) -> float:
        return self.peso_do_perfil + sum(p.chapa.peso for p in self.partes)

    @property
    def pintura(self) -> float:
        return perimetro_da_secao(self.seccao_media) * self.comprimento / 1000.0 + sum(p.chapa.pintura for p in self.partes)

    def ponto(self, s: float, u: float, v: float) -> tuple[float, float, float]:
        o, es, eu, ev = self.origem
        return tuple(o[k] + s * es[k] + u * eu[k] + v * ev[k] for k in range(3))

    def s_na_ponta(self, k: int, u: float, v: float) -> float:
        """Onde o perfil acaba neste ponto da seção: `s0` e `s1` são os da quina mais comprida da ponta cortada fora do esquadro."""
        s, n = (self.s0, self.s1)[k], self.pontas[k] if self.pontas else ()
        if self.bocas and self.bocas[k]:
            fora = 1.0 if k else -1.0
            (o, *no_plano), eixo, raio = self.bocas[k]
            boca = tuple(round(x, 6) + 0.0 for x in (o - s, *no_plano)), tuple(round(x, 9) + 0.0 for x in eixo), round(raio, 6)
            return s + fora * _recuo(pf.perfil(self.perfil), round(u, 6), round(v, 6), fora, boca)
        if not n:
            return s
        eixo = self.eixos_dos_cortes([(1000 * a, 1000 * b) for a, b in pf.contorno(pf.perfil(self.perfil))])[k]
        return eixo - (n[1] * u + n[2] * v) / n[0]

    def recortes_na_curva(self) -> list[tuple]:
        """MET.25s: [(ponto do corte na mesa, direção para fora, raio, fundo)], em mm, das pontas do perfil aberto na curva de um tubo; a do tubo tem o gabarito."""
        p, saida = _p(self.perfil), []
        for k, boca in enumerate(self.bocas if p.forma not in bl.DE_TUBO else ()):
            if boca:
                fora = 1.0 if k else -1.0
                na_mesa = [fora * self.s_na_ponta(k, u, p.h / 2) for u in bl.larguras([(1000 * u, 1000 * v) for u, v in pf.contorno(p)])]
                fundo = max(na_mesa) - min(na_mesa)              # na própria mesa: na viga inclinada, o esquadro da altura não entra
                saida.append(((self.s_na_ponta(k, p.b / 4, p.h / 2), p.b / 4, p.h / 2), (fora, 0.0, 0.0), boca[2], fundo))
        return saida

    def _giros(self) -> tuple[int, ...]:
        """As posições em que a barra sem chapas se monta igual (MET.22b): 3, o U de cabeça para baixo e lido da outra ponta; 4, a cantoneira de
        abas iguais com uma aba no lugar da outra."""
        p = _p(self.perfil)
        if any(self.pontas) or self.recortes or self.partes:
            return ()
        return {"U": (3,), "Ue": (3,), "L": (4,) if abs(p.b - p.h) < 0.1 else (), "I": (1, 2)}.get(p.forma, ())

    def _na_barra(self, k: int) -> tuple:
        """A chave com a barra num dos giros 3 ou 4."""
        a, b = self.acabado
        furos = tuple(replace(f, s=a + b - f.s, v=-f.v) if k == 3 else Furo({"u": "v", "v": "u"}.get(f.eixo, f.eixo), a + b - f.s, f.v, f.u, f.d) for f in self.furos)
        aberturas = tuple((a + b - s1, a + b - s0, -v1, -v0, r) for s0, s1, v0, v1, r in self.aberturas)       # só o I e o U as têm: 3
        return replace(self, furos=furos, aberturas=aberturas)._chave()

    def _virado(self, k: int) -> Conjunto:
        """k 0: como está; 1: a viga lida da outra ponta (o alto fica); 2: o pilar girado 180° em torno do eixo."""
        if not k:
            return self
        a, b = self.acabado
        fs = (lambda s: a + b - s) if k == 1 else (lambda s: s)
        fv = -1.0 if k == 2 else 1.0

        def furo(f: Furo) -> Furo:
            return replace(f, s=fs(f.s), u=-f.u, v=fv * f.v)

        def caixa(c):
            s0, s1, u0, u1, v0, v1 = c
            return (*sorted((fs(s0), fs(s1))), -u1, -u0, *sorted((fv * v0, fv * v1)))
        o, es, eu, ev = self.origem
        neg = lambda e: tuple(-x for x in e)
        origem = (self.ponto(a + b, 0.0, 0.0), neg(es), neg(eu), ev) if k == 1 else (o, es, neg(eu), neg(ev))
        pontas = tuple(n and ((n[0], n[1], -n[2]) if k == 1 else (n[0], -n[1], -n[2])) for n in (self.pontas[::-1] if k == 1 else self.pontas))
        bocas = tuple(x and ((fs(x[0][0]), -x[0][1], fv * x[0][2]), ((-1.0 if k == 1 else 1.0) * x[1][0], -x[1][1], fv * x[1][2]), x[2])
                      for x in (self.bocas[::-1] if k == 1 else self.bocas))
        alturas = tuple((h, fv * c) for h, c in self.variacao)
        curva = self.curva
        if curva is not None:
            (s, u, v), (nu, nv) = curva.centro, curva.n
            curva = replace(curva, centro=(fs(s), -u, fv * v), n=(-nu, fv * nv))
        return replace(self, s0=min(fs(self.s0), fs(self.s1)), s1=max(fs(self.s0), fs(self.s1)), origem=origem, curva=curva,
                       perfil=pf.invertido(self.perfil) if k == 1 else self.perfil, alturas=alturas[::-1] if k == 1 else alturas,
                       pontas=pontas, bocas=bocas, lado=-self.lado,
                       partes=tuple(replace(p, caixa=caixa(p.caixa), furos=tuple(map(furo, p.furos))) for p in self.partes),
                       furos=tuple(map(furo, self.furos)),
                       recortes=tuple((*sorted((fs(x[0]), fs(x[1]))), *sorted((fv * x[2], fv * x[3])), x[4]) for x in self.recortes),
                       aberturas=tuple((*sorted((fs(x[0]), fs(x[1]))), *sorted((fv * x[2], fv * x[3])), x[4]) for x in self.aberturas))

    def _chave(self) -> tuple:
        medidas = self._medidas()
        # o lado das costas do U só não muda a peça quando ela girada em torno do eixo é a mesma: com um recorte só em cima, muda
        conta = pf.perfil(self.perfil).forma in ("U", "Ue") and (any(self.pontas) or medidas != self._virado(2)._medidas())
        return (*medidas, self.lado if conta else 1)

    def _medidas(self) -> tuple:
        a = self.acabado[0]

        def n(x):
            return round(round(x, 3), 0) + 0.0            # a medida terminada em meio milímetro não muda de lado pelo ruído da conta

        def furo(f):
            return (f.eixo, n(f.s - a), n(f.u) if f.eixo != "u" else 0.0, n(f.v) if f.eixo != "v" else 0.0, float(f.d), *getattr(f.d, "medidas", ())[1:])
        curva = () if self.curva is None else (round(self.curva.raio), round(self.curva.desenvolvimento), *(round(x, 3) + 0.0 for x in self.curva.n))
        return (*([self.contraflecha] if self.contraflecha else []), self.elemento, self.funcao, self.perfil, curva, tuple(n(x) for h, c in self.variacao for x in (h, c - self.variacao[0][1])), self.aco,
                n(self.s0 - a), n(self.s1 - a),
                tuple(sorted((p.prefixo, *(n(x - a) for x in p.caixa[:2]), *map(n, p.caixa[2:]), round(p.chapa.t, 1), p.aco,
                              tuple(sorted(map(furo, p.furos)))) for p in self.partes)),
                tuple(sorted(map(furo, self.furos))), tuple(sorted((n(x[0] - a), n(x[1] - a), n(x[2]), n(x[3]), n(x[4])) for x in self.recortes)),
                tuple(tuple(round(c, 2) + 0.0 for c in p) for p in self.pontas) if any(self.pontas) else (),
                tuple(tuple(n(self.s_na_ponta(k, 1000 * u, 1000 * v) - a) for u, v in pf.contorno(pf.perfil(self.perfil))) if b else ()
                      for k, b in enumerate(self.bocas)),
                self._chave_dos_rasgos(), *((tuple(sorted((n(x[0] - a), n(x[1] - a), *map(n, x[2:])) for x in self.aberturas)),) if self.aberturas else ()))

    def _chave_dos_rasgos(self) -> tuple:
        """O tubo com os mesmos rasgos é a mesma peça, girado em torno do eixo ou lido da outra ponta."""
        if not self.rasgos:
            return ()
        a, b = self.acabado
        volta = [(p[0] - a, q[0] - a, math.degrees(math.atan2(p[2], p[1])), largura) for p, q, _n, largura in self.rasgos]
        p = _p(self.perfil)
        passo = 0.0 if p.forma == "TC" else 90.0 if abs(p.b - p.h) < 0.1 else 180.0
        chaves = []
        for lado in (1, -1):
            lida = volta if lado > 0 else [(b - a - s1, b - a - s0, -g, w) for s0, s1, g, w in volta]
            for giro in [x[2] for x in lida] if not passo else [k * passo for k in range(round(360 / passo))]:
                chaves.append(tuple(sorted((round(s0), round(s1), round(g - giro) % 360, w) for s0, s1, g, w in lida)))
        return min(chaves)

    @property
    def forma(self) -> tuple:
        """Igual nas peças que saem do mesmo desenho, em qualquer das posições em que se montam."""
        if self.elemento == BARRA and self.curva is None:
            giros = self._giros()
            ambos = [self._virado(1)._virado(2)._chave()] if self.aberturas and giros else []      # MET.42d: com lado na altura, também a virada nos dois sentidos
            return min([self._chave(), *ambos, *(self._na_barra(k) if k > 2 else self._virado(k)._chave() for k in giros)])
        vira = self.variacao or self.curva is not None and pf.perfil(self.perfil).forma in ("I", *pf.FECHADAS)      # a seção volta sobre ela mesma
        return min(self._virado(k)._chave() for k in ((0, 1, 2) if vira else (0, {PILAR: 2, VIGA: 1}.get(self.elemento, 0))))


def _sobra(n, k: int, secao, cheia: float = 0.0, altura: float = 0.0, dh: float = 0.0, dc: float = 0.0) -> float:
    """mm que a ponta `k`, cortada no plano de normal `n`, passa do eixo no vértice mais comprido. Na altura variável, `secao` é a da altura `cheia`, e na
    ponta a peça tem `altura`, que cresce `dh` por mm com o meio dela a subir `dc`: cada vértice corre na mesa dele (AS.4h)."""
    saida = [0.0]
    for u, v in secao:
        lado = math.copysign(1.0, v)
        v, m = (lado * (altura / 2 - cheia / 2 + abs(v)), dc + lado * dh / 2) if cheia else (v, 0.0)
        saida.append((-1.0, 1.0)[k] * -(n[1] * u + n[2] * v) / (n[0] + n[2] * m))
    return max(saida)


def _no_angulo(c: Conjunto, normais) -> Conjunto:
    """A peça com as pontas nestes planos (normais no edifício, no sentido de s; None no esquadro), que passam pelo eixo em `s0` e `s1`: o lado
    cortado fora do esquadro passa do eixo até a quina mais comprida."""
    locais = [tuple(_esc(n, e) for e in c.origem[1:]) if n else (1.0, 0.0, 0.0) for n in normais]
    pontas = tuple(n if abs(n[0]) < 0.99999 else () for n in locais)
    if not any(pontas):
        return c
    contorno = [(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(c.perfil))]
    a, b = (_sobra(n, k, contorno) if n else 0.0 for k, n in enumerate(pontas))
    # o recorte que começa na ponta vai com ela até a quina
    recortes = tuple((r[0] - a if r[0] < c.s0 + 1.0 else r[0], r[1] + b if r[1] > c.s1 - 1.0 else r[1], *r[2:]) for r in c.recortes)
    return replace(c, s0=c.s0 - a, s1=c.s1 + b, pontas=pontas, recortes=recortes)


@lru_cache(maxsize=65536)
def _recuo(p, u: float, v: float, fora: float, boca) -> float:
    """mm, da quina mais comprida ao corte da boca neste ponto da seção. Guardado: a escada helicoidal tem dezenas de travessas iguais (AS.11n)."""
    return float(bl.recuos(p, [(u, v)], (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (fora, 0.0, 0.0), boca, 1.0)[0])


def _bocas_nos_eixos(x, pontas, origem) -> tuple:
    """As bocas de lobo que as ligações `x` cortam nas duas pontas (m), nos eixos da peça e em mm; vazio sem nenhuma."""
    o, *eixos = origem
    achadas = [x.boca_em(p) if x is not None else None for p in pontas]
    return tuple(b and (tuple(_esc([1000 * c - d for c, d in zip(b[0], o)], e) for e in eixos), tuple(_esc(b[1], e) for e in eixos), 1000 * b[2])
                 for b in achadas) if any(achadas) else ()


def _aberturas_em(x, local, s0: float, s1: float) -> list[tuple]:
    """MET.42d: as aberturas na alma que estão entre `s0` e `s1` desta peça, em mm. `local`: um ponto do edifício (mm) nos eixos dela."""
    saida = []
    for a, b, v0, v1, raio in x.vazios:
        p, q = (local([1000 * c for c in k]) for k in (a, b))
        if abs(p[1]) < 5.0 and abs(p[2]) < 5.0 and min(p[0], q[0]) > s0 and max(p[0], q[0]) < s1:      # a da outra repetição do pavimento está noutra altura
            saida.append((min(p[0], q[0]), max(p[0], q[0]), 1000 * v0, 1000 * v1, 1000 * raio))
    return saida


def _rasgos_no_trecho(x, t, R) -> tuple:
    """Os rasgos da barra que estão neste trecho dela, em mm nos eixos dele."""
    L, saida = 1000 * math.dist(t.a, t.b), []
    for a, b, n, largura in x.rasgos if x else ():
        p, q = sorted(tuple(1000 * _esc([i - j for i, j in zip(c, t.a)], e) for e in R) for c in (a, b))
        if q[0] > 1.0 and p[0] < L - 1.0:
            saida.append((p, q, tuple(_esc(n, e) for e in R), largura))
    return tuple(saida)


def perimetro(nome: str) -> float:
    """m, o contorno de fora da seção; na dupla cantoneira, o das duas. O cabo é galvanizado e não se pinta."""
    if pf.do_cabo(nome):
        return 0.0
    return perimetro_da_secao(pf.na_altura(pf.perfil(nome), 0.5))


def perimetro_da_secao(p: pf.Perfil) -> float:
    return sum(math.dist(a, b) for c in pf.contornos(p) for a, b in zip(c.contorno, [*c.contorno[1:], c.contorno[0]]))


@dataclass
class Trelica:
    """Tesoura ou pilar treliçado: as barras soldadas num conjunto só, no plano dele."""
    nome: str
    tipo: str
    barras: list                 # (chave na macro, BarraMetalica)
    elemento: str = TRELICA
    chapas: list = field(default_factory=list)               # as do modelo soldadas nela (`conjuntos_soldados._Parte`)
    onde: str = ""
    cortadas: dict[str, list[Conjunto]] = field(default_factory=dict)      # id da barra → os pedaços dela, como as ligações a cortam (MET.22b e 28c)
    cruzadas: bool = False                                   # com diagonais em X, uma de cada lado do plano

    @property
    def perfis(self) -> list:
        """[(chave, Conjunto)] de todas as barras."""
        return [(k, c) for k, b in self.barras for c in self.cortadas.get(b.id, ())]

    def comprimento_da(self, barra) -> float:
        """m, o de corte."""
        return sum(c.comprimento for c in self.cortadas[barra.id]) / 1000.0

    def peso_da(self, barra) -> float:
        return sum(c.peso for c in self.cortadas[barra.id])

    @property
    def peso(self) -> float:
        return sum(c.peso for _k, c in self.perfis) + sum(c.chapa.peso for c in self.chapas)

    @property
    def forma(self) -> tuple:
        o = min((p for _k, b in self.barras for p in (b.inicio, b.fim)), key=lambda p: (round(p[2], 3), round(p[0], 3), round(p[1], 3)))

        def dist(p):
            return round(math.dist(p[:2], o[:2]), 3), round(p[2] - o[2], 3)
        def curva(b):                                        # AS.4o: vazia na barra reta, que guarda a assinatura de antes
            return tuple(dist(p) for p in (bm.ponto_em(b, bm.desenvolvimento(b) / 2),)) if b.flecha else ()
        return (TRELICA, self.tipo, tuple(sorted((k, b.perfil, tuple(sorted((dist(b.inicio), dist(b.fim)))) + curva(b),
                                                  tuple(c._chave()[4:6] + c._chave()[11:] for c in self.cortadas.get(b.id, ()))) for k, b in self.barras)),
                tuple(sorted((c.chapa.contorno, c.chapa.furos, c.chapa.t, c.aco, dist(sum(sum(f) / len(f) for f in c.faces) / len(c.faces) / 1000.0))
                             for c in self.chapas)))


@dataclass
class Marca:
    """As peças iguais: a marca de montagem e uma delas, que se desenha."""
    marca: str
    peca: object
    pecas: list
    perfil: str = ""             # AS.2w: no conjunto soldado, a marca do perfil principal (`Fabricacao.perfis`)
    notas: tuple = ()                # AS.2y: o que se escreve embaixo do desenho dela
    pontas: bool = False             # AS.2y: o desenho cota o corte inclinado das pontas

    @property
    def quantidade(self) -> int:
        return len(self.pecas)

    @property
    def elementos(self) -> list[str]:
        """Os ids, no modelo, de tudo o que esta marca cobre: a viga, o pilar ou a barra de cada peça; na treliça, todas as barras."""
        ids = [i for p in self.pecas for i in ([b.id for _k, b in p.barras] if isinstance(p, Trelica) else getattr(p, "elementos", None) or [p.elemento_id])]
        return list(dict.fromkeys(i for i in ids if i))


@dataclass
class MarcaDoPerfil(Marca):
    """AS.2w: o perfil principal igual em um ou mais conjuntos soldados, sem o que se solda nele. `peca` é a do primeiro conjunto, a que se desenha."""
    conjuntos: list[Marca] = field(default_factory=list)


@dataclass(frozen=True)
class Ligacao:
    """Onde a viga se prende: o desenho de ligação sai de uma de cada forma."""
    tipo: str                    # SIMPLES ou TOPO
    onde: str                    # "mesa", "alma" ou "viga"
    viga_id: str
    apoio_id: str
    ponto: tuple[float, float, float]        # mm, na face do apoio, no topo da viga
    direcao: tuple[float, float]             # do apoio para a viga, em planta
    parafusos: int
    diametro: str
    comprimento: str             # do parafuso, em polegadas
    perfil: str
    perfil_do_apoio: str
    pernas: tuple[float, float] = (0.0, 0.0)          # filetes: da chapa no apoio e da chapa na viga (0 = não há)

    @property
    def forma(self) -> tuple:
        return (self.tipo, self.onde, self.perfil, self.perfil_do_apoio, self.parafusos, self.comprimento)


NA_PECA = 100.0                  # mm: da ponta para dentro da peça, onde o ponto já é só dela


@dataclass(frozen=True)
class Fixacao:
    """Parafusos ou chumbadores iguais que prendem as mesmas peças (AS.8b)."""
    item: tuple[str, str, str]                        # (ø, comprimento, aço), como em `Fabricacao.parafusos`
    quantidade: int
    pecas: tuple[tuple[str, tuple], ...]              # (elemento, ponto dentro da peça dele em mm), porque o elemento pode ter vários trechos
    arruelas: bool = False                            # chumbadores da base típica, com uma arruela de chapa em cada um


@dataclass
class Fabricacao:
    pilares: list[Marca] = field(default_factory=list)
    vigas: list[Marca] = field(default_factory=list)
    barras: list[Marca] = field(default_factory=list)
    trelicas: list[Marca] = field(default_factory=list)
    perfis: list[MarcaDoPerfil] = field(default_factory=list)
    chapas: dict[Chapa, str] = field(default_factory=dict)                    # forma → marca
    quantas: Counter = field(default_factory=Counter)                         # forma → quantidade no edifício
    parafusos: Counter = field(default_factory=Counter)                       # (ø, comprimento, aço) → quantidade
    fixacoes: list[Fixacao] = field(default_factory=list)                     # os mesmos parafusos com as peças que prendem; os lidos de IFC não as dizem
    ligacoes: list[Ligacao] = field(default_factory=list)
    detalhes: dict[tuple, int] = field(default_factory=dict)                  # forma da ligação → número do detalhe
    bases: dict[tuple, int] = field(default_factory=dict)                     # forma da base → número
    avulsas: Counter = field(default_factory=Counter)                         # das já detalhadas: chapa solta → quantidade
    avisos: list[str] = field(default_factory=list)
    do_modelo: object = None                          # MET.25: os conjuntos soldados e as chapas lançadas, como peças já detalhadas
    absorvidos: list = field(default_factory=list)    # as peças dos critérios que viraram parte de um conjunto do modelo (a placa de base continua nelas)
    trocados: set = field(default_factory=set)        # id() dos lugares lidos de um detalhamento que passaram a um conjunto do modelo
    trelicas_sem_conta: list = field(default_factory=list)     # MET.37g: de `nos_tipicos.Tipicos`
    fora_das_mesas: set = field(default_factory=set)  # MET.37: nomes das barras em duas cantoneiras em U que não encostam nas mesas do banzo
    chapas_de_no: set = field(default_factory=set)    # as marcas das típicas dos contraventamentos (MET.22b)
    conjuntos: dict = field(default_factory=dict)     # marca → [(ids das peças do modelo)] dos conjuntos soldados
    formas_do_modelo: dict = field(default_factory=dict)       # MET.30: id da chapa lançada no modelo → a forma dela em `chapas`
    pontos: dict = field(default_factory=dict)        # MET.37: id da barra solta → (início, fim), mm: os pontos de trabalho com que ela foi cortada
    esticadas: dict = field(default_factory=dict)     # MET.39b: id da barra redonda → (centro do esticador, mm; direção de baixo para cima; diâmetro)
    edificio: object = None                           # MET.28d: o edifício com as ligações típicas que as macros montam (`ligacoes_tipicas`)
    numeracao: nu.Numerador | None = None             # AS.2: de onde veio cada marca

    @property
    def marcas(self) -> list[Marca]:
        return [*self.pilares, *self.vigas, *self.trelicas, *self.barras]

    def marca_da_chapa(self, parte: Parte) -> str:
        return self.chapas[parte.chapa.forma]

    @property
    def peso(self) -> float:
        avulsas = sum(c.peso * n for c, n in self.quantas.items() if c.prefixo == ARRUELA) + sum(c.peso * n for c, n in self.avulsas.items())
        return sum(m.peca.peso * m.quantidade for m in self.marcas) + avulsas


def lado_da_arruela(d: float) -> float:
    """mm: a arruela quadrada do chumbador, de 3 diâmetros, de 5 em 5."""
    return 5.0 * math.ceil(3 * d / 5.0 - 1e-9)


# --- critérios --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Regras:
    ligacao: str = PELA_VINCULACAO
    aco_chapas: str = "ASTM A36"
    classe: str = "ASTM A325"
    parafuso: str = '3/4"'
    t_simples: float = 9.5
    t_topo: float = 16.0
    folga: float = 10.0
    passo: float = 75.0
    t_base: float = 25.0
    chumbador: str = '1"'
    chumbadores: int = 4
    embutimento: float = 500.0
    grout: float = 50.0
    barra_maxima: float = 12000.0
    emenda: float = 500.0
    no_trelica: str = "Barras soldadas nos banzos"          # MET.22b, de `nos_tipicos`
    parafusos_contraventamento: int = 2
    ponto_de_trabalho: str = "Junto da viga, com a chapa menor"        # MET.22b11, de `nos_tipicos`
    esticador: str = "Com esticador"                         # MET.39b, de `nos_tipicos`

    @property
    def d(self) -> float:
        return PARAFUSOS[self.parafuso][0]

    @property
    def furo(self) -> float:
        return PARAFUSOS[self.parafuso][1]

    @property
    def borda(self) -> float:
        """Do furo à borda: o dobro do diâmetro, nunca menos que a mínima da Tabela 14, de 5 em 5 mm."""
        return max(5.0 * math.ceil(2 * self.d / 5.0 - 1e-9), 5.0 * math.ceil(lg.borda_minima(self.d) / 5.0 - 1e-9))

    @property
    def lado_da_arruela(self) -> float:
        """A quadrada do chumbador, na lista e no detalhe: três diâmetros, de 5 em 5 mm (nunca menos que a da NBR 8800, Tabela 18)."""
        return lado_da_arruela(PARAFUSOS[self.chumbador][0])

    @property
    def rosca_do_chumbador(self) -> float:
        """Do topo do bloco à ponta: grout, chapa, arruela, porca, contraporca e folga, de 10 em 10 mm."""
        return 10.0 * math.ceil((self.grout + self.t_base + 9.5 + 3 * PARAFUSOS[self.chumbador][0] + 10) / 10.0)

    @property
    def corte_do_chumbador(self) -> float:
        """A barra reta antes de dobrar: a haste, o gancho de meia volta com raio 2·d no eixo e a ponta de 2·d, de 10 em 10 mm para cima."""
        d = PARAFUSOS[self.chumbador][0]
        return 10.0 * math.ceil((self.embutimento + self.rosca_do_chumbador - 2.5 * d + 2 * math.pi * d + 2 * d) / 10.0 - 1e-9)

    @property
    def borda_do_chumbador(self) -> float:
        d = PARAFUSOS[self.chumbador][0]
        return max(50.0, 5.0 * math.ceil(2 * d / 5.0 - 1e-9))


def regras(edificio, criterios=()) -> Regras:
    from estructo.criterios import valor_efetivo

    def v(chave):
        return valor_efetivo("metalicas_detalhe_" + chave, criterios, edificio.norma, edificio=edificio.id).valor
    return Regras(v("ligacao"), v("aco_chapas"), v("classe_parafuso"), v("parafuso"), v("chapa_simples"), v("chapa_topo"), v("folga"),
                  v("passo"), v("chapa_base"), v("chumbador"), int(v("chumbadores")), v("embutimento"), v("grout"), v("barra_maxima"),
                  v("emenda"), v("no_trelica"), int(v("parafusos_contraventamento")), v("ponto_de_trabalho"), v("esticador"))


def emendas_do_pilar(lances, z: float, r: Regras, macro=None) -> tuple[list, list, float | None, float]:
    """([(altura, perfil de baixo, perfil de cima)], as faixas das emendas lançadas, o fim da faixa da base, o topo), em mm a partir de `z`, a origem do
    pilar. `lances`: [(z0, z1, perfil)] em mm. MET.28: a placa de base e as emendas lançadas no modelo (`macro`) valem no lugar das típicas."""
    topo = lances[-1][1] - z
    # emendas: acima do nível em que o perfil muda ou em que a barra passaria do comprimento de fornecimento
    cortes, inicio, faixas = [], 0.0, []
    if macro:                                                # e a do topo o corta ou estica (AS.4h)
        from estructo.geometria.solidos_metalicos import faixas_do_pilar
        em_z, (_lancado, novo) = faixas_do_pilar(macro.cortes, lances[-1][1] / 1000)
        faixas, topo = sorted((1000 * a - z, 1000 * b - z) for a, b in em_z), 1000 * novo - z
    pe = max((b for a, b in faixas if a < 0.0), default=None)
    dela = [(a, b) for a, b in faixas if a > 0.0]
    for (_a, b, nome), (_c, d, seguinte) in pairwise(lances) if not dela else ():
        s = b - z + r.emenda
        if nome != seguinte or d - z + (r.emenda if d < lances[-1][1] else 0.0) - inicio > r.barra_maxima:
            cortes.append((s, nome, seguinte))
            inicio = s
    for a, b in dela:
        altura = (a + b) / 2 + z
        cortes.append((a, next(n for z0, z1, n in lances if altura - 1 <= z1), next((n for z0, z1, n in lances if altura + 1 < z1), lances[-1][2])))
    return cortes, dela, pe, topo


def linhas_de_parafusos(altura: float, passo: float, borda: float, d: float) -> tuple[int, float, float]:
    """(linhas, passo, borda) que cabem na altura livre da alma: o passo do critério; se não couberem duas, a borda mínima e o maior passo, de
    5 em 5 mm, até 2,7·d. Uma linha quando nem assim cabem duas; zero sem lugar."""
    n = math.floor((altura - 2 * borda) / passo + 1e-9) + 1 if altura >= 2 * borda else 0
    if n >= 2:
        return n, passo, borda
    minima = lg.borda_minima(d)
    curto = 5.0 * math.floor((altura - 2 * minima) / 5.0 + 1e-9)
    if curto >= lg.espacamento_minimo(0.0, d).rd:
        return 2, curto, minima
    return (1, passo, minima) if altura >= 2 * minima else (0, passo, borda)


def comprimento_do_parafuso(nome: str, pega: float) -> str:
    """O comercial, de 1/4" em 1/4", que passa da pega com a porca e uma arruela (D-3161)."""
    return em_quartos(math.ceil((pega + PARAFUSOS[nome][2]) / (POLEGADA / 4) - 1e-9))


def em_quartos(quartos: int) -> str:
    """«1 1/4"» de 5 quartos de polegada."""
    inteiro, resto = divmod(quartos, 4)
    return " ".join(x for x in (str(inteiro) if inteiro else "", {0: "", 1: "1/4", 2: "1/2", 3: "3/4"}[resto]) if x) + '"'


def polegadas(texto: str) -> float:
    """mm de «3 1/2"»; o corte do chumbador já vem em mm («430 mm»)."""
    if texto.endswith("mm"):
        return float(texto.removesuffix("mm").replace(",", "."))
    v = 0.0
    for t in texto.replace('"', " ").replace(".", " ").split():
        a, _s, b = t.partition("/")
        v += float(a) / float(b or 1)
    return v * POLEGADA


# --- geometria --------------------------------------------------------------------------------------------------------
def _p(nome: str):
    return pf.perfil(nome)


def _raio(nome: str) -> float:
    """mm, da mesa ao começo da parte plana da alma."""
    p = _p(nome)
    return 1000.0 * pf.distancia_k(p) - p.tf if p.familia in (pf.W_HP, pf.U_LAMINADO, pf.T_LAMINADO) else lg.perna_minima(p.tw)


def niveis_das_mesas(p) -> tuple[float, ...]:
    """mm, do meio da altura ao meio de cada mesa, a de cima primeiro; no T, só ela."""
    (_, ts), (_, ti) = pf.mesas_do_i(p)
    return (p.h / 2 - ts / 2, -p.h / 2 + ti / 2)[:2 if ti else 1]


def entre_as_mesas(p) -> tuple[float, float]:
    """mm, do meio da altura: a face de dentro da mesa de baixo e a da de cima. Com mesas iguais, a chapa fica em milímetros inteiros."""
    (_, ts), (_, ti) = pf.mesas_do_i(p)
    folga = (p.h - ts - ti - math.floor(p.h - ts - ti)) / 2
    return -p.h / 2 + ti + folga, p.h / 2 - ts - folga


def _aco_do_perfil(edificio, criterios, nome: str) -> str:
    from estructo.aco.verificacao_edificio import CRITERIO_DO_ACO
    from estructo.criterios import valor_efetivo
    return valor_efetivo(CRITERIO_DO_ACO[_p(nome).familia], criterios, edificio.norma, edificio=edificio.id).valor


def _esc(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _no_eixo(p, t) -> tuple:
    """A projeção do ponto na reta do trecho."""
    d = [b - a for a, b in zip(t.a, t.b)]
    k = _esc([x - a for x, a in zip(p, t.a)], d) / _esc(d, d)
    return tuple(a + k * c for a, c in zip(t.a, d))


def _no_suporte(b, x, t, k: int, p) -> bool:
    """MET.9m: a ponta que o suporte da terça ou da longarina já pôs no lugar, ou a do transpasse, que é a do perfil do vão."""
    from estructo.modelo.ligacoes_modelo import INTEIRA
    if INTEIRA not in x.desvios:
        return False
    longe = [math.dist(p, [a + c for a, c in zip(q, x.desvio(j))]) for j, q in enumerate(bm.eixo_montado(b))]
    return k in x.desvios if longe[k] < 0.02 else bool(t.perfil)


def _reto(dx: float) -> bool:
    return abs(dx) >= math.cos(RETO)


@dataclass
class _Quadro:
    """O referencial de uma peça em montagem, com o que as outras penduram nela."""
    origem: tuple                # mm
    es: tuple
    eu: tuple
    ev: tuple
    perfil: str
    partes: list = field(default_factory=list)
    furos: list = field(default_factory=list)
    recortes: list = field(default_factory=list)
    aberturas: list = field(default_factory=list)
    dono: _Quadro | None = None          # no referencial da ligação: a barra da viga que se prende nela

    def local(self, p) -> tuple[float, float, float]:
        d = [a - b for a, b in zip(p, self.origem)]
        return _esc(d, self.es), _esc(d, self.eu), _esc(d, self.ev)

    def mundo(self, s: float, u: float, v: float) -> tuple[float, float, float]:
        return tuple(o + s * a + u * b + v * c for o, a, b, c in zip(self.origem, self.es, self.eu, self.ev))

    def receber(self, de: _Quadro, caixa=None, furos=(), **k) -> int:
        """Chapa (`caixa`) ou furos dados no referencial de outra peça, no esquadro com esta. Devolve quantos furos são novos."""
        meus = []
        for f in furos:
            s, u, v = self.local(de.mundo(f.s, f.u, f.v))
            direcao = {"s": de.es, "u": de.eu, "v": de.ev}[f.eixo]
            eixo = max("suv", key=lambda e: abs(_esc(direcao, {"s": self.es, "u": self.eu, "v": self.ev}[e])))
            meus.append(Furo(eixo, s, u, v, f.d))
        if caixa is None:
            novos = [f for f in meus if not any(_mesmo_furo(f, g) for g in self.furos)]
            self.furos += novos
            return len(novos)
        cantos = [self.local(de.mundo(s, u, v)) for s in caixa[:2] for u in caixa[2:4] for v in caixa[4:]]
        nova = tuple(f(c[i] for c in cantos) for i in range(3) for f in (min, max))
        self.partes.append(Parte(caixa=nova, furos=tuple(meus), **k))
        return len(meus)


def _mesmo_furo(f: Furo, g: Furo) -> bool:
    """O mesmo furo, marcado de uma face ou da outra da chapa que ele atravessa."""
    return f.eixo == g.eixo and all(abs(getattr(f, e) - getattr(g, e)) < (40.0 if e == f.eixo else 2.0) for e in "suv")


def _cantos(contorno) -> list:
    """Sem os vértices no meio de um lado reto: a viga com um ponto intermediário alinhado continua reta (MET.28)."""
    n = len(contorno)
    return [q for k, q in enumerate(contorno) if abs((q[0] - (a := contorno[k - 1])[0]) * ((b := contorno[(k + 1) % n])[1] - q[1])
                                                     - (q[1] - a[1]) * (b[0] - q[0])) > 1e-6 * math.dist(a, b)]


def _retas_da_viga(prismas, viga):
    """[(prisma, ponta inicial, ponta final em mm no topo, direção)] das barras retas e horizontais."""
    from estructo.modelo import pavimento_tipo as pt
    do_tipo = viga
    for p in prismas:
        viga = pt.ler(do_tipo, p.pavimento_id, p.ocorrencia)           # a repetição pode ter outra inclinação
        c = _cantos(p.contorno)
        if len(c) != 4 or viga.dfs_fim is not None and abs(viga.dfs_fim - viga.dfs) > 1e-6:
            yield p, None, None, None
            continue
        a, b = viga.pontos[0], viga.pontos[-1]
        lados = [((c[k][0] + c[(k + 1) % 4][0]) / 2, (c[k][1] + c[(k + 1) % 4][1]) / 2, math.dist(c[k], c[(k + 1) % 4])) for k in range(4)]
        # os dois lados curtos (as pontas) são opostos; na peça mais curta que a mesa, os perpendiculares ao eixo da viga
        d = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n) if n > 1e-9 else (1.0, 0.0)
        reta = all(abs((x - a[0]) * d[1] - (y - a[1]) * d[0]) < 1e-4 for x, y in viga.pontos)
        pares = [(lados[k], lados[k + 2]) for k in (0, 1)]
        q, r = max(pares, key=lambda x: abs((x[1][0] - x[0][0]) * d[0] + (x[1][1] - x[0][1]) * d[1])) if reta else \
            max(pares, key=lambda x: math.dist(x[0][:2], x[1][:2]))
        if (r[0] - q[0]) * d[0] + (r[1] - q[1]) * d[1] < 0:
            q, r = r, q
        w = (r[0] - q[0], r[1] - q[1])
        L = math.hypot(*w)
        yield p, (q[0] * 1000, q[1] * 1000, p.z1 * 1000), (r[0] * 1000, r[1] * 1000, p.z1 * 1000), (w[0] / L, w[1] / L)


def _articulada(viga, ponto, lado: str) -> bool:
    from estructo.analitico.articulacao import fatores
    s, melhor = 0.0, (1e9, 0.0)
    alvo = (ponto[0] / 1000, ponto[1] / 1000)
    for a, b in zip(viga.pontos, viga.pontos[1:]):
        L = math.dist(a, b)
        t = min(L, max(0.0, ((alvo[0] - a[0]) * (b[0] - a[0]) + (alvo[1] - a[1]) * (b[1] - a[1])) / L)) if L else 0.0
        q = (a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L) if L else a
        melhor = min(melhor, (math.dist(q, alvo), s + t))
        s += L
    return any(isinstance(x, dict) and x.get("lado") == lado and abs(float(x.get("s", -9.0)) - melhor[1]) < 0.60 and fatores(x)[0] < 0.5
               for x in viga.articulacoes or ())


# --- montagem ---------------------------------------------------------------------------------------------------------
class _Montador:
    def __init__(self, edificio, criterios=(), do_zero: bool = False, tipicos=None) -> None:
        self.tipicos = tipicos                               # MET.22b: `nos_tipicos.Tipicos`
        from estructo.aco import ligacoes_tipicas as lt
        self.num = nu.numerador(edificio, criterios, do_zero)                             # AS.2
        self._direcoes: list | None = None                                               # AS.2z: as das vigas e das terças em planta
        self.criterios, self.r = criterios, regras(edificio, criterios)
        self.cobertos, self.grupos, self.avulsas, self.dos_nos = px.exatas(edificio)      # as já detalhadas (`modelo.pecas_detalhadas`)
        self.tipicas = lt.montar(edificio, self.r, self.cobertos)                         # MET.28d: as da viga inclinada e do pilar U
        self.e = self.tipicas.edificio
        self.f = Fabricacao(edificio=self.e)
        self.pilares: dict[str, _Quadro] = {}
        self.lances: dict[str, list[tuple[float, float, str]]] = {}          # pilar → (z0, z1, perfil) em mm
        self.alcances: dict[str, float] = {}
        self.vigas: dict[str, list[tuple[_Quadro, float, object]]] = {}       # viga → [(quadro, comprimento entre faces, prisma)]
        self.inclinadas: list = []                                            # MET.28c: (viga, trecho do eixo) das inclinadas e retas
        self.oblicuas: list[str] = []
        self.sem_ligacao: list[str] = []
        self.porque: dict[str, list[str]] = {}              # viga → por que a ligação típica não coube
        self.sem_topo: list[str] = list(self.tipicas.sem_topo)
        self.soldadas = cs.Montagem(self)                                                 # MET.25
        self.acos: dict[str, str] = {}
        self.pecas_da_vista: list | None = None
        self.ligadas = dos_perfis(self.e)                                               # MET.28: o que as macros de ligação cortam

    def aco(self, perfil: str) -> str:
        if perfil not in self.acos:
            self.acos[perfil] = _aco_do_perfil(self.e, self.criterios, perfil)
        return self.acos[perfil]

    # -- pilares
    def ler_pilares(self) -> None:
        from estructo.geometria.solidos import PilarDeAco, solidos_do_pilar
        fora, inclinados = [], []
        for p in self.e.pilares:
            if not p.lances or not all(lc.perfil in pf.catalogo() for lc in p.lances):
                fora += [p.nome] if any(lc.perfil for lc in p.lances) and p.id not in self.cobertos else []
                continue
            prismas = solidos_do_pilar(self.e, p)
            if not prismas or not all(isinstance(x, PilarDeAco) for x in prismas):
                inclinados += [p.nome] if p.id not in self.cobertos else []
                continue
            c, s = math.cos(p.angulo), math.sin(p.angulo)
            ex, ey = (c, s, 0.0), (-s, c, 0.0)
            base = prismas[0]
            us, vs = [_esc((*q, 0.0), ex) for q in base.contorno], [_esc((*q, 0.0), ey) for q in base.contorno]
            u, v = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
            z = base.z0 * 1000 + self.r.grout
            origem = (1000 * (u * ex[0] + v * ey[0]), 1000 * (u * ex[1] + v * ey[1]), z)
            self.pilares[p.id] = _Quadro(origem, (0.0, 0.0, 1.0), ex, ey, base.perfil)
            self.lances[p.id] = [(x.z0 * 1000, x.z1 * 1000, x.perfil) for x in prismas]
        if fora:
            self.f.avisos.append("pilares com lance de concreto, sem detalhe de fabricação: " + ", ".join(fora) + ".")
        if inclinados:
            self.f.avisos.append("pilares inclinados, sem detalhe de fabricação: " + ", ".join(inclinados) + ".")

    def ler_vigas(self) -> None:
        from estructo.geometria.solidos_metalicos import das_vigas, reta_inclinada
        por_viga = das_vigas(self.e)
        tortas = []
        for pav in self.e.pavimentos:
            for v in pav.vigas:
                for prisma, a, b, d in _retas_da_viga(por_viga.get(v.id, ()), v):
                    if a is None and (t := reta_inclinada(v, prisma, self.ligadas.get(v.id))) is not None:
                        self.inclinadas.append((v, t))
                        continue
                    if a is None:
                        tortas += [v.nome] if v.id not in self.cobertos else []
                        continue
                    h = _p(v.perfil).h
                    q = _Quadro((a[0], a[1], a[2] - h / 2), (*d, 0.0), (-d[1], d[0], 0.0), (0.0, 0.0, 1.0), v.perfil)
                    self.vigas.setdefault(v.id, []).append((q, math.dist(a, b), prisma))
        if tortas:
            self.f.avisos.append("vigas com o eixo quebrado ou curvo, sem detalhe de fabricação: " + ", ".join(dict.fromkeys(tortas)) + ".")

    def _pilar_em(self, ponto, z0: float, z1: float) -> tuple[str, str] | None:
        """(id, perfil) do pilar em cuja face está o ponto."""
        x, y = ponto[0], ponto[1]
        for i, q in self.pilares.items():
            if math.hypot(x - q.origem[0], y - q.origem[1]) > self._alcance(i):          # MT.2h: a prumo, fora de qualquer lance dele
                continue
            for a, b, nome in self.lances[i]:
                if a < z1 - 1 and b > z0 + 1:
                    _s, u, v = q.local(ponto)
                    p = _p(nome)
                    if abs(u) <= p.b / 2 + 1000 * PERTO and abs(v) <= p.h / 2 + 1000 * PERTO:
                        return i, nome
        return None

    def _alcance(self, pilar: str) -> float:
        """mm em planta, do eixo do pilar ao ponto mais longe que ainda está na face de um lance dele."""
        if pilar not in self.alcances:
            ps = [_p(nome) for _a, _b, nome in self.lances[pilar]]
            self.alcances[pilar] = max(math.hypot(p.b, p.h) / 2 for p in ps) + 2000 * PERTO
        return self.alcances[pilar]

    def _viga_em(self, ponto, propria: str, z0: float, z1: float):
        """(quadro, comprimento) da viga em cuja alma está o ponto."""
        x, y = ponto[0], ponto[1]
        for i, lista in self.vigas.items():
            for q, L, _p1 in lista if i != propria else ():
                if abs((x - q.origem[0]) * q.eu[0] + (y - q.origem[1]) * q.eu[1]) > _p(q.perfil).tw / 2 + 2000 * PERTO:          # MT.2h
                    continue
                s, u, _v = q.local(ponto)
                p = _p(q.perfil)
                topo = q.origem[2] + p.h / 2
                if -5 <= s <= L + 5 and abs(u) <= p.tw / 2 + 1000 * PERTO and topo > z0 + 1 and topo - p.h < z1 - 1:
                    return i, q
        return None

    def _na_inclinada(self, ponto, propria: str, z0: float, z1: float) -> bool:
        """O ponto está na alma de uma viga inclinada (MET.28c)? Só a macro faz essa ligação."""
        for viga, t in self.inclinadas:
            a, b = ([1000 * c for c in p] for p in (t.a, t.b))
            d = [q - p for p, q in zip(a[:2], b[:2])]
            L = math.hypot(*d)
            k = _esc([p - q for p, q in zip(ponto, a[:2])], d) / L ** 2
            p = _p(viga.perfil)
            longe = abs((ponto[0] - a[0]) * d[1] - (ponto[1] - a[1]) * d[0]) / L
            z, meia = a[2] + k * (b[2] - a[2]), p.h / 2 * math.hypot(1.0, (b[2] - a[2]) / L)
            if viga.id != propria and -5 <= k * L <= L + 5 and longe <= p.tw / 2 + 1000 * PERTO and z + meia > z0 + 1 and z - meia < z1 - 1:
                return True
        return False

    def ligar(self) -> None:
        por_id = {v.id: v for pav in self.e.pavimentos for v in pav.vigas}
        prontas = []
        for i, lista in self.vigas.items():
            prontas += [(por_id[i], q, L, {}) for q, L, _prisma in lista if i not in self.cobertos]
        # primeiro as que chegam às mesas: os enrijecedores delas dizem o que ainda cabe na alma do pilar
        for na_alma in (False, True):
            for viga, q, L, recuo in prontas:
                recuo.update({k: self._ponta(viga, q, L, k) for k in (0, 1) if self._na_alma_do_pilar(viga, q, L, k) is na_alma})
        for viga, q, L, recuo in prontas:
            s0, s1 = recuo[0], L - recuo[1]
            if s1 - s0 < 50:
                self.f.avisos.append(f"{viga.nome}: trecho curto demais entre os apoios, sem detalhe de fabricação.")
                continue
            q.recortes[:] = [(max(r[0], s0), min(r[1], s1), *r[2:]) for r in q.recortes if r[1] > s0 + 0.5 and r[0] < s1 - 0.5]
            if viga.id in self.ligadas:
                q.aberturas[:] = _aberturas_em(self.ligadas[viga.id], q.local, s0, s1)
            self._conjunto(VIGA, viga.id, viga.nome, q, s0, s1, contraflecha=self._contraflecha(viga, q, L))
            if viga.id in self.ligadas:                      # MET.34
                pontos = [[c / 1000 for c in q.mundo(s, 0.0, 0.0)] for s in (s0, s1)]
                x = self.prontos[-1] = _no_angulo(self.prontos[-1], [self.ligadas[viga.id].normal_em(p, q.es) for p in pontos])
                self.prontos[-1] = replace(x, bocas=_bocas_nos_eixos(self.ligadas[viga.id], pontos, x.origem))
        sem_macro = []
        for viga, t in self.inclinadas:
            # a ponta livre não pede ligação; a que chega a um apoio, sim. As duas já saem com o comprimento de corte
            x = replace(self._cortado(VIGA, viga, t, self.ligadas.get(viga.id)), eixo_a_eixo=False)
            h = _p(viga.perfil).h / 2
            for p, solta in zip((t.a, t.b), self._pontas_soltas(viga.id, t)):
                p = [1000 * c for c in p]
                if solta and (self._pilar_em(p, p[2] - h, p[2] + h) or self._viga_em(p, viga.id, p[2] - h, p[2] + h)
                              or self._na_inclinada(p, viga.id, p[2] - h, p[2] + h)):
                    sem_macro += [viga.nome] if viga.id not in self.cobertos else []
            self.prontos.append(x)
        if sem_macro:
            self.f.avisos.append("vigas inclinadas sem lugar para a ligação típica: saem cortadas a prumo na face dele, sem chapas nem parafusos; "
                                 "crie a ligação pelas macros: " + self._com_motivo(sem_macro) + ".")
        if self.oblicuas:
            self.f.avisos.append("vigas que chegam fora do esquadro ao apoio, sem a ligação detalhada: " + ", ".join(dict.fromkeys(self.oblicuas)) + ".")
        if self.sem_topo:
            self.f.avisos.append("vigas engastadas no modelo que saíram com chapa simples, que não transmite momento, porque a chapa de topo não cabe no "
                                 "pilar com as outras vigas do nó (articule a ponta no modelo ou detalhe a ligação à parte): "
                                 + ", ".join(dict.fromkeys(self.sem_topo)) + ".")
        if self.sem_ligacao:
            self.f.avisos.append("vigas sem lugar para a ligação típica, a detalhar à parte: " + self._com_motivo(self.sem_ligacao) + ".")

    def _com_motivo(self, vigas: list[str]) -> str:
        """Os nomes, cada um com o motivo quando a ligação típica foi tentada e não coube."""
        saida = []
        for n in dict.fromkeys(vigas):
            m = dict.fromkeys([*self.tipicas.porque.get(n, ()), *self.porque.get(n, ())])
            saida.append(f"{n} ({'; '.join(m)})" if m else n)
        return "; ".join(saida)

    def _sem(self, viga, motivo: str = "") -> None:
        self.sem_ligacao.append(viga.nome)
        if motivo:
            self.porque.setdefault(viga.nome, []).append(motivo)

    def _na_alma_do_pilar(self, viga, q: _Quadro, L: float, ponta: int) -> bool:
        meia = _p(viga.perfil).h / 2
        pilar = self._pilar_em(q.mundo(L if ponta else 0.0, 0.0, 0.0), q.origem[2] - meia, q.origem[2] + meia)
        return pilar is not None and _reto(_esc(q.es, self.pilares[pilar[0]].eu))

    def _contraflecha(self, viga, q: _Quadro, L: float) -> float:
        """AS.9l: mm, no meio do vão; a peça com uma ponta solta é balanço e sai reta."""
        if not viga.contraflecha:
            return 0.0
        z1 = q.origem[2] + _p(viga.perfil).h / 2
        z0 = z1 - _p(viga.perfil).h
        if all(self._pilar_em(f, z0, z1) or self._viga_em(f, viga.id, z0, z1) for f in (q.mundo(0.0, 0.0, 0.0), q.mundo(L, 0.0, 0.0))):
            return round(1000 * viga.contraflecha, 1)
        self.f.avisos.append(f"{viga.nome}: o trecho com uma ponta sem apoio sai sem a contraflecha.")
        return 0.0

    def _ponta(self, viga, q: _Quadro, L: float, ponta: int) -> float:
        """Prende a ponta da viga no apoio e devolve quanto o perfil recua da face dele."""
        z1 = q.origem[2] + _p(viga.perfil).h / 2
        z0 = z1 - _p(viga.perfil).h
        face = q.mundo(L if ponta else 0.0, 0.0, 0.0)
        if self._na_macro(viga.id, q, face):                 # MET.28: a macro já cortou o perfil e pôs as chapas
            return 0.0
        # o referencial da ligação: x sai do apoio para dentro da viga
        d = tuple(-c for c in q.es) if ponta else q.es
        g = _Quadro(face, d, tuple(-c for c in q.eu) if ponta else q.eu, q.ev, viga.perfil, dono=q)
        pilar = self._pilar_em(face, z0, z1)
        if pilar is not None and self.soldadas.juntas(viga.id, pilar[0]):          # MET.25: soldada de fábrica, sem chapa nem parafuso
            return 0.0
        if pilar is not None:
            apoio = self.pilares[pilar[0]]
            na_mesa, na_alma = _reto(_esc(d, apoio.ev)), _reto(_esc(d, apoio.eu))
            p = _p(pilar[1])
            if (viga.id, pilar[0]) in self.tipicas.sem_lugar:
                self._sem(viga)
                return self.r.folga
            if not (na_mesa or na_alma) or p.forma not in ("I", "TR"):
                self.oblicuas.append(viga.nome)
                return self.r.folga
            onde = "mesa" if na_mesa or p.forma == "TR" else "alma"
            tipo = self.r.ligacao
            if tipo == PELA_VINCULACAO:
                tipo = SIMPLES if _articulada(viga, face, "fim" if ponta else "inicio") else TOPO
            if tipo == TOPO:
                if any(self._dentes(g)):
                    self.f.avisos.append(f"{viga.nome}: com a mesa recortada na ponta não há onde soldar a chapa de topo; saiu com chapa simples, que não "
                                         "transmite momento.")
                elif p.forma == "I" and self._de_topo(viga, g, pilar, apoio, onde):
                    return self.r.t_topo
                else:
                    self.sem_topo.append(viga.nome)
            fora = (p.b - p.tw) / 2 if onde == "alma" else 0.0
            return self._simples(viga, g, pilar[0], pilar[1], apoio, onde, fora, 0.0, 0.0, p.tw if onde == "alma" else p.tf)
        outra = self._viga_em(face, viga.id, z0, z1)
        if outra is None:
            if self._na_inclinada(face, viga.id, z0, z1):
                self._sem(viga)
            return 0.0
        i, apoio = outra
        if not _reto(_esc(d, apoio.eu)) or _p(apoio.perfil).forma != "I":
            self.oblicuas.append(viga.nome)
            return self.r.folga
        # o eixo da viga pode ir até o da outra: a ligação começa na face da alma do lado de cá
        lado = _esc(d, apoio.eu)
        ate_a_alma = _p(apoio.perfil).tw / 2 - apoio.local(face)[1] * (1 if lado > 0 else -1)
        g = replace(g, origem=g.mundo(ate_a_alma, 0.0, 0.0), partes=[], furos=[], recortes=[], aberturas=[])
        return ate_a_alma + self._na_viga(viga, g, i, apoio, z0, z1)

    def _na_macro(self, ident: str, q: _Quadro, face) -> bool:
        """Uma ligação do modelo cortou o perfil nesta ponta? Leva os recortes dela para a peça."""
        x = self.ligadas.get(ident)
        if x is None:
            return False
        for a, b, v0, v1, raio in x.recortes:
            p0, p1 = (q.local([1000 * c for c in p]) for p in (a, b))
            if abs(p0[2]) < 5.0 and min(math.dist([1000 * c for c in p], face) for p in (a, b)) < 5.0:
                q.recortes.append((min(p0[0], p1[0]), max(p0[0], p1[0]), 1000 * v0, 1000 * v1, 1000 * raio))
        # o recorte que só tira um dente não é ligação: a viga continua com a típica dela (MET.42)
        return any(math.dist([1000 * c for c in p], face) < 5.0 for a, b, _n in x.cortes for p in (a, b))

    def _dentes(self, g: _Quadro) -> tuple[float, float]:
        """mm que o usuário já tirou em cima e embaixo desta ponta (MET.42)."""
        s, saida, no_fim = g.dono.local(g.origem)[0], [0.0, 0.0], _esc(g.es, g.dono.es) < 0
        for a, b, v0, v1, _raio in g.dono.recortes:
            if abs((b if no_fim else a) - s) < 200.0:        # a face pode ser a da mesa ou a da alma do apoio
                k = 0 if v0 + v1 > 0 else 1
                saida[k] = max(saida[k], v1 - v0)
        return saida[0], saida[1]

    def _na_viga(self, viga, g: _Quadro, i: str, apoio: _Quadro, z0: float, z1: float) -> float:
        """A viga apoiada em viga: a alma chega à alma, com as mesas recortadas onde encontram as da outra."""
        p, w = _p(viga.perfil), _p(apoio.perfil)
        topo = apoio.origem[2] + w.h / 2
        fora = (w.b - w.tw) / 2
        # quanto se tira em cima e embaixo, de 5 em 5 mm, com a folga
        em_cima = 5.0 * math.ceil((z1 - (topo - w.tf) + FOLGA_DO_RECORTE) / 5.0 - 1e-9) if z1 > topo - w.tf - FOLGA_DO_RECORTE and z0 < topo else 0.0
        embaixo = 5.0 * math.ceil(((topo - w.h + w.tf) - z0 + FOLGA_DO_RECORTE) / 5.0 - 1e-9) if z0 < topo - w.h + w.tf + FOLGA_DO_RECORTE else 0.0
        comprimento = fora + FOLGA_DO_RECORTE
        # a mesa que o usuário já recortou fica com o recorte dele (MET.42)
        dele = self._dentes(g)
        if any(0.0 < a < b for a, b in zip(dele, (em_cima, embaixo))):
            self.f.avisos.append(f"{viga.nome}: o recorte na ponta é menor que o que a mesa da viga de apoio pede; confira a interferência.")
        em_cima, embaixo = (a or b for a, b in zip(dele, (em_cima, embaixo)))
        if em_cima + embaixo > p.h - 100:
            self._sem(viga, "os recortes tiram quase toda a alma")
            return self.r.folga
        recuo = 0.0 if self.soldadas.juntas(viga.id, i) else self._simples(viga, g, i, apoio.perfil, apoio, "viga", 0.0, em_cima, embaixo, w.tw)
        q = g.dono
        raio = raio_que_cabe(((em_cima, p.tf), (embaixo, p.tf)), comprimento - recuo) if p.forma not in ("TR", "TC") else 0.0
        for (alto, baixo), feito in zip(((p.h / 2, p.h / 2 - em_cima), (-p.h / 2 + embaixo, -p.h / 2)), dele):
            if alto - baixo > 0.1 and not feito:
                a, b = q.local(g.mundo(recuo, 0, 0))[0], q.local(g.mundo(comprimento, 0, 0))[0]
                q.recortes.append((min(a, b), max(a, b), baixo, alto, raio))
        return recuo

    def _simples(self, viga, g: _Quadro, apoio_id, perfil_apoio, apoio: _Quadro, onde: str, fora: float, em_cima: float, embaixo: float,
                 t_apoio: float) -> float:
        """Chapa simples soldada no apoio e parafusada na alma da viga. `fora`: da face em que a chapa é soldada até a ponta das mesas do pilar."""
        r, p = self.r, _p(viga.perfil)
        k = p.tf + _raio(viga.perfil)
        em_cima, embaixo = (max(a, b) for a, b in zip(self._dentes(g), (em_cima, embaixo)))
        alto, baixo = p.h / 2 - max(em_cima, k), -p.h / 2 + max(embaixo, k)
        n, passo, borda = linhas_de_parafusos(alto - baixo, r.passo, r.borda, r.d)
        if not n or p.forma not in ("I", "T", "U", "Ue"):
            self._sem(viga, "não cabe parafuso na alma" if p.forma in ("I", "T", "U", "Ue") else "a chapa simples pede um perfil com alma: I, T, U ou Ue")
            return fora + r.folga
        if n == 1:
            self.f.avisos.append(f"{viga.nome}: só cabe um parafuso de {r.parafuso} na alma; use um diâmetro menor ou um perfil mais alto.")
        recuo = fora + r.folga
        x = recuo + r.borda
        # no meio da altura da viga, sempre que cabe
        meia = ((n - 1) * passo + 2 * borda) / 2
        meio = min(max(0.0, baixo + meia), alto - meia)
        ys = [meio + (j - (n - 1) / 2) * passo for j in range(n)]
        # a chapa encosta na alma, sempre do mesmo lado
        a, b = p.tw / 2, p.tw / 2 + r.t_simples
        if p.forma in ("U", "Ue"):                               # a alma fica num lado só da viga, e o eixo u vira na ponta final
            lado = 1 if _esc(g.eu, g.dono.eu) > 0 else -1
            a, b = sorted((lado * (p.tw - p.b / 2), lado * (p.tw - p.b / 2 + r.t_simples)))
        furos = [Furo("u", x, 0.0, y, r.furo) for y in ys]
        chapa = (0.0, x + r.borda, a, b, meio - meia, meio + meia)
        apoio.receber(g, chapa, furos, prefixo=DE_LIGACAO, aco=r.aco_chapas)
        g.dono.receber(g, None, furos)
        self._registrar(SIMPLES, onde, viga, g, apoio_id, perfil_apoio, n, r.t_simples + p.tw,
                        (lg.perna_minima(min(r.t_simples, t_apoio)), 0.0))
        return recuo

    def _de_topo(self, viga, g: _Quadro, pilar, apoio: _Quadro, onde: str) -> bool:
        """Chapa de topo soldada na viga e parafusada no pilar, com enrijecedores nele na altura das mesas da viga."""
        r, p, w = self.r, _p(viga.perfil), _p(pilar[1])
        if p.forma != "I":
            return False
        largura = 5.0 * math.ceil(max(p.b, p.tw + 2 * r.d + 2 * r.borda + 20) / 5.0 - 1e-9)
        # na mesa do pilar a chapa pode sobrar dos lados: quem manda é a furação; na alma, ela entra entre as mesas
        estreita = min(b for b, _t in pf.mesas_do_i(w))               # a chapa pode chegar por qualquer das duas mesas
        cabe = min(estreita, largura) if onde == "mesa" else w.h - 2 * (w.tf + _raio(pilar[1]))
        if onde == "alma" and largura > cabe + 0.5:
            largura = 5.0 * math.floor(p.b / 5.0 + 1e-9)
        gabarito = 5.0 * math.floor((largura - 2 * lg.borda_minima(r.d)) / 5.0 + 1e-9)
        gabarito = min(gabarito, 5.0 * math.floor((cabe - 2 * lg.borda_minima(r.d)) / 5.0 + 1e-9), max(100.0, 5.0 * round((p.tw + 4.5 * r.d) / 5.0)))
        livre = max(p.tw, w.tw if onde == "mesa" else 0.0) + 2 * max(_raio(viga.perfil), _raio(pilar[1]) if onde == "mesa" else 0.0) + 1.25 * r.d
        interno = p.h - 2 * p.tf - 2 * r.borda
        if onde == "alma" and largura > cabe + 0.5 or gabarito < livre or interno < r.passo:
            return False
        vaos = max(1, math.ceil(interno / 150.0 - 1e-9))             # linhas a no máximo 150 mm
        meia = 5.0 * math.ceil((p.h + 30.0) / 5.0 - 1e-9) / 2         # a chapa passa uns 15 mm de cada mesa
        passo = 5.0 * math.floor(interno / vaos / 5.0 + 1e-9)
        ys = [(j - vaos / 2) * passo for j in range(vaos + 1)]
        furos = [Furo("s", 0.0, lado * gabarito / 2, y, r.furo) for y in ys for lado in (-1, 1)]
        if onde == "alma" and not self._cabe_na_alma(g, apoio, meia, furos):
            return False
        g.dono.receber(g, (0.0, r.t_topo, -largura / 2, largura / 2, -meia, meia), furos, prefixo=DE_TOPO, aco=r.aco_chapas)
        novos = apoio.receber(g, None, furos)
        if onde == "mesa":
            self._enrijecer(apoio, pilar[1], [apoio.local(g.mundo(0, 0, y))[0] for y in niveis_das_mesas(p)], p.tf, self.lances[pilar[0]][-1][1] - apoio.origem[2])
        self._registrar(TOPO, onde, viga, g, pilar[0], pilar[1], len(furos), r.t_topo + (w.tf if onde == "mesa" else w.tw),
                        (0.0, lg.perna_minima(min(r.t_topo, p.tf))), passante=onde == "alma" and not novos)
        return True

    def _cabe_na_alma(self, g: _Quadro, apoio: _Quadro, meia: float, furos) -> bool:
        """Entre as mesas do pilar a chapa e a viga não passam pelos enrijecedores das que chegam às mesas, e os furos são os mesmos da viga
        do outro lado ou ficam longe deles."""
        a, b = sorted(apoio.local(g.mundo(0, 0, v))[0] for v in (-meia, meia))
        if any(x.prefixo == ENRIJECEDOR and x.caixa[0] < b and x.caixa[1] > a for x in apoio.partes):
            return False
        meus = [apoio.local(g.mundo(f.s, f.u, f.v)) for f in furos]
        # os da alma são os que a atravessam: os das mesas têm outro eixo
        dela = [f for f in apoio.furos if f.eixo == "u"]
        perto = [f for f in dela if any(math.dist((f.s, f.v), (m[0], m[2])) < lg.espacamento_minimo(0.0, self.r.d).rd for m in meus)]
        return not perto or len(perto) == len(meus) and all(any(math.dist((f.s, f.v), (m[0], m[2])) < 2.0 for m in meus) for f in perto)

    def _enrijecer(self, apoio: _Quadro, perfil: str, niveis, tf: float, topo: float) -> None:
        """Um par na altura de cada mesa da viga, sem passar da ponta do pilar."""
        w = _p(perfil)
        t = next((c for c in CHAPAS_COMERCIAIS if c >= tf - 0.4), CHAPAS_COMERCIAIS[-1])
        largura, (baixo, cima) = math.floor((min(b for b, _t in pf.mesas_do_i(w)) - w.tw) / 2), entre_as_mesas(w)
        for s in (min(s, topo - t / 2) for s in niveis):
            if any(x.prefixo == ENRIJECEDOR and abs((x.caixa[0] + x.caixa[1]) / 2 - s) < 40 for x in apoio.partes):
                continue                                         # já há um da viga do outro lado, à mesma altura
            for lado in (-1, 1):
                u = sorted((lado * w.tw / 2, lado * (w.tw / 2 + largura)))
                apoio.partes.append(Parte(ENRIJECEDOR, (s - t / 2, s + t / 2, *u, baixo, cima), (), self.r.aco_chapas,
                                          (1, 2) if lado < 0 else (0, 3)))

    def _registrar(self, tipo: str, onde: str, viga, g: _Quadro, apoio_id, perfil_apoio, n: int, pega: float, pernas,
                   passante: bool = False) -> None:
        """`passante`: os furos já eram os da viga do outro lado da alma, e o mesmo parafuso prende as duas."""
        r, f = self.r, self.f
        ponto = g.mundo(0, 0, _p(viga.perfil).h / 2)
        na_viga = (viga.id, g.mundo(NA_PECA, 0, 0))
        outra = next((k for k, x in enumerate(f.ligacoes) if passante and x.apoio_id == apoio_id and x.tipo == tipo and x.onde == onde
                      and x.parafusos == n and math.dist(x.ponto, ponto) < 60), None)
        comprimento = comprimento_do_parafuso(r.parafuso, pega + (r.t_topo if outra is not None else 0.0))
        if outra is not None:
            f.parafusos[(r.parafuso, f.ligacoes[outra].comprimento, r.classe)] -= n
            f.ligacoes[outra] = replace(f.ligacoes[outra], comprimento=comprimento)
            k = self.fixacao_da_ligacao[outra]
            f.fixacoes[k] = replace(f.fixacoes[k], item=(r.parafuso, comprimento, r.classe), pecas=(*f.fixacoes[k].pecas, na_viga))
        else:
            k = len(f.fixacoes)
            f.fixacoes.append(Fixacao((r.parafuso, comprimento, r.classe), n, (na_viga, (apoio_id, ponto))))
        self.fixacao_da_ligacao[len(f.ligacoes)] = k
        f.ligacoes.append(Ligacao(tipo, onde, viga.id, apoio_id, ponto, g.es[:2], n, r.parafuso, comprimento, viga.perfil, perfil_apoio, pernas))
        f.parafusos[(r.parafuso, comprimento, r.classe)] += n

    # -- os conjuntos
    def _conjunto(self, elemento: str, ident: str, nome: str, q: _Quadro, s0: float, s1: float, funcao: str = "", contraflecha: float = 0.0) -> None:
        self.prontos.append(Conjunto(elemento, ident, nome, q.perfil, self.aco(q.perfil), s0, s1, tuple(q.partes), tuple(q.furos),
                                     tuple(q.recortes), funcao, origem=(q.origem, q.es, q.eu, q.ev), aberturas=tuple(q.aberturas), contraflecha=contraflecha))

    def montar_pilares(self) -> None:
        por_id = {p.id: p for p in self.e.pilares}
        for i, q in self.pilares.items():
            self._montar_pilar(por_id[i], q, self.lances[i])

    def _montar_pilar(self, pilar, q: _Quadro, lances) -> None:
        r = self.r
        cortes, dela, pe, topo = emendas_do_pilar(lances, q.origem[2], r, self.ligadas.get(pilar.id))
        limites = [r.t_base, *(c[0] for c in cortes), topo]
        if any(b - a > r.barra_maxima + 1 for a, b in pairwise(limites)):
            self.f.avisos.append(f"{pilar.nome}: barra maior que o comprimento de fornecimento; falta emenda no meio do lance.")
        perfis = [lances[0][2], *(c[2] for c in cortes)]
        if pe is None:
            self._base(q, perfis[0])
        for s, de, para in cortes if not dela else ():
            self._emenda(q, s, de, para, pilar.id)
        for k, nome in enumerate(perfis):
            a = 0.0 if k == 0 else limites[k]
            b = limites[k + 1]
            # o que é do trecho; as chapas da emenda ficam uma em cada peça
            meus = [x for x in q.partes if a - 0.1 <= (x.caixa[0] + x.caixa[1]) / 2 <= b + 0.1 or k == len(perfis) - 1 and x.caixa[0] > b]
            furos = [x for x in q.furos if a < x.s < b]
            fundo = r.t_base if k == 0 else a + r.t_topo
            alto = b - r.t_topo if k < len(perfis) - 1 else b
            if dela:
                fundo, alto = r.t_base if k == 0 else dela[k - 1][1], dela[k][0] if k < len(dela) else b
            if k == 0 and pe is not None:
                fundo = pe
            parte = _Quadro(q.origem, q.es, q.eu, q.ev, nome, meus, furos)
            self._conjunto(PILAR, pilar.id, pilar.nome + (f" ({k + 1})" if len(perfis) > 1 else ""), parte, fundo, alto)

    def _base(self, q: _Quadro, perfil: str) -> None:
        q.partes.append(base_tipica(self.r, perfil))

    def _emenda(self, q: _Quadro, s: float, de: str, para: str, ident: str) -> None:
        r, a, b = self.r, _p(de), _p(para)
        larg, alt = max(a.b, b.b), max(a.h, b.h) + 30
        g = 5.0 * math.floor((min(x for p in (a, b) for x, t in pf.mesas_do_i(p) if t) - 2 * lg.borda_minima(r.d)) / 5.0)
        v = 5.0 * math.floor((min(a.h - 2 * a.tf, b.h - 2 * b.tf) / 2 - r.borda) / 5.0)
        furos = tuple(Furo("s", s, lado * g / 2, w * v, r.furo) for w in (-1, 1) for lado in (-1, 1))
        for x0 in (s - r.t_topo, s):
            q.partes.append(Parte(DE_TOPO, (x0, x0 + r.t_topo, -larg / 2, larg / 2, -alt / 2, alt / 2), furos, r.aco_chapas))
        item = (r.parafuso, comprimento_do_parafuso(r.parafuso, 2 * r.t_topo), r.classe)
        self.f.parafusos[item] += len(furos)
        self.f.fixacoes.append(Fixacao(item, len(furos), tuple((ident, q.mundo(s + k * NA_PECA, 0, 0)) for k in (1, -1))))

    def _ponta_livre(self, b, k: int) -> bool:
        """AS.4f: a ponta 0 ou 1 do perfil curvo não chega a nada (a da marquise): ela já é o fim da peça. Na dúvida, com peça perto, no nível mais
        baixo ou num nó preso, falta a ligação."""
        from estructo.aplicacoes.vista_de_trabalho import pecas
        from estructo.modelo.nos_metalicos import distancia
        from estructo.modelo.pilar_inclinado import eh_inclinado                          # as peças da vista não o trazem
        if any(map(eh_inclinado, self.e.pilares)):
            return False
        if self.pecas_da_vista is None:
            self.pecas_da_vista = [(q.id, list(q.linha)) for q in pecas(self.e)]
        p = bm.ponto_em(b, 0.0 if k == 0 else bm.desenvolvimento(b))
        baixo = min(r[2] for _i, linha in self.pecas_da_vista for r in linha)
        return (p[2] > baixo + PERTO_DA_PONTA and not any(any(n.presos or ()) and math.dist(n.ponto, p) < PERTO_DA_PONTA for n in self.e.nos_metalicos)
                and not any(distancia(p, u, v) < PERTO_DA_PONTA for i, linha in self.pecas_da_vista if i != b.id for u, v in pairwise(linha)))

    def montar_barras(self) -> None:
        """As barras em qualquer posição: as das treliças juntas; as outras uma a uma, como as ligações do modelo (MET.28) ou as chapas de nó
        típicas (MET.22b) as cortam, ou de eixo a eixo (D-3162)."""
        nas_trelicas: set[str] = set()
        for nome, tipo, barras, onde in das_trelicas(self.e):
            nas_trelicas |= {b.id for _k, b in barras}
            barras = [(k, b) for k, b in barras if b.perfil in pf.catalogo()]
            self.trelicas.append(Trelica(nome, tipo, barras, cortadas={b.id: self._pedacos(b) for _k, b in barras}, onde=onde,
                                         cruzadas=self.tipicos is not None and any(b.id in self.tipicos.cruzadas for _k, b in barras)))
        for b in self.e.barras_metalicas:
            if b.id in nas_trelicas or b.id in self.cobertos or b.perfil not in pf.catalogo():
                continue
            self.f.pontos[b.id] = tuple(tuple(1000 * c for c in p) for p in (b.inicio, b.fim))
            self.prontos += self._pedacos(b)

    def _pedacos(self, b) -> list[Conjunto]:
        """A barra como as ligações do modelo a cortam: um conjunto por pedaço."""
        from estructo.geometria.solidos_metalicos import pontas_cortadas, trechos_da_barra
        x = self.ligadas.get(b.id)
        if b.flecha:                                         # AS.4c
            solta = x is None or not all(cortada or self._ponta_livre(b, k) for k, cortada in enumerate(pontas_cortadas(b, x)))
            curva, origem = da_barra(b, x)
            s0, s1 = curva.extremos([(1000 * u, 1000 * v) for u, v in pf.contorno(pf.perfil(b.perfil))])
            return [Conjunto(BARRA, b.id, b.nome, b.perfil, self.aco(b.perfil), s0, s1, funcao=b.funcao, eixo_a_eixo=solta, origem=origem, curva=curva)]
        contra = round(1000 * b.contraflecha, 1) if b.funcao in bm.COM_CONTRAFLECHA else 0.0
        return [replace(self._cortado(BARRA, b, t, x, b.angulo, b.funcao), contraflecha=contra) for t in trechos_da_barra(b, x)]

    def _pontas_soltas(self, ident: str, t) -> tuple[bool, bool]:
        """Quais pontas do trecho nenhuma ligação do modelo corta."""
        x = self.ligadas.get(ident)
        return tuple(x is None or not any(math.dist(p, _no_eixo(c, t)) < 0.005 for a, z, _n in x.cortes for c in (a, z)) for p in (t.a, t.b))

    def _cortado(self, elemento: str, peca, t, x, angulo: float = 0.0, funcao: str = "") -> Conjunto:
        """Um trecho reto em qualquer posição, com as pontas no esquadro do corte de cada uma."""
        from estructo.geometria.solidos_metalicos import eixos_do_trecho
        es, eu, ev = R = bm.eixos_locais(t.a, t.b, angulo + t.giro) if elemento != BARRA else eixos_do_trecho(peca, t)
        nome = getattr(t, "perfil", "") or peca.perfil             # MET.9i: na terça com transpasse, um por vão
        p, reta = pf.perfil(nome), [1000 * (q - r) for q, r in zip(t.b, t.a)]
        comprimento = _esc(reta, es)                         # na altura variável `s` corre na linha lançada, e o meio da seção se afasta dela (AS.4b)
        # o lado cortado fora do esquadro passa do eixo até a ponta mais comprida
        normais = [tuple(_esc(n, e) for e in R) for n in (t.na, t.nb)]
        secao = [(1000 * u, 1000 * v) for u, v in pf.contorno(p)]
        h0, h1, sobe = pf.na_altura(p, t.t0).h, pf.na_altura(p, t.t1).h, _esc(reta, ev)
        varia = lambda h: (p.h, h, (h1 - h0) / comprimento, sobe / comprimento) if p.alturas else ()  # noqa: E731
        sobras = [_sobra(n, k, secao, *varia((h0, h1)[k])) if abs(n[0]) < 0.99999 else 0.0 for k, n in enumerate(normais)]
        s0, s1 = -sobras[0], comprimento + sobras[1]
        alturas = ()
        if p.alturas:
            alturas = tuple((h0 + (h1 - h0) * s / comprimento, sobe * s / comprimento) for s in (s0, s1))
        soltas = self._pontas_soltas(peca.id, t)
        if x is not None and elemento == BARRA:
            soltas = tuple(solta and not _no_suporte(peca, x, t, k, q) for k, (solta, q) in enumerate(zip(soltas, (t.a, t.b))))
        recortes = []
        for r in x.recortes if x else ():
            p0, p1 = ([1000 * _esc([p - q for p, q in zip(c, t.a)], e) for e in R] for c in r[:2])
            a, b = sorted((p0[0], p1[0]))
            # os do outro pedaço e, na viga, os das outras repetições do pavimento ficam com eles
            if b > s0 and a < s1 and (elemento != VIGA or abs(p0[2]) < 5.0):
                # o que começa no corte pega a sobra oblíqua toda; na ponta muito inclinada ele acaba antes de o eixo começar (D-4372)
                if abs(p0[0]) < 1.0 and p1[0] < 0.0:
                    b = p1[0]
                elif abs(p0[0] - comprimento) < 1.0 and p1[0] > comprimento:
                    a = p1[0]
                a, b = s0 if a < 1.0 else a, s1 if b > s1 - sobras[1] - 1.0 else b
                recortes.append((a, b, *(1000 * k for k in r[2:])))
        return Conjunto(elemento, peca.id, peca.nome, nome, self.aco(nome), s0, s1, recortes=tuple(recortes), funcao=funcao,
                        bocas=_bocas_nos_eixos(x, (t.a, t.b), ([1000 * c for c in t.a], *R)), uma_ponta=elemento == BARRA and sum(soltas) == 1, eixo_a_eixo=any(soltas), origem=(tuple(1000 * c for c in t.a), es, eu, ev),
                        pontas=tuple(n if s else () for n, s in zip(normais, sobras)), alturas=alturas, rasgos=_rasgos_no_trecho(x, t, R),
                        aberturas=tuple(_aberturas_em(x, lambda p: tuple(_esc([a - 1000 * b for a, b in zip(p, t.a)], e) for e in R), s0, s1)) if x else ())

    # -- marcas
    def montar(self) -> Fabricacao:
        self.prontos: list[Conjunto] = []
        self.trelicas: list[Trelica] = []
        self.soldados: dict[str, cs.Soldado] = {}            # marca → um dos conjuntos soldados dela
        self.fixacao_da_ligacao: dict[int, int] = {}         # nº da ligação → nº da fixação dela
        todos = {p.id for p in self.e.pilares} | {v.id for pav in self.e.pavimentos for v in pav.vigas}
        if todos - self.cobertos:                          # com tudo já detalhado, nada a montar pelos critérios
            self.ler_pilares()
            self.ler_vigas()
            self.ligar()
            self.montar_pilares()
        self.prontos = [x for x in self.prontos if x.elemento_id not in self.cobertos]
        self.montar_barras()
        self.prontos += [_pedaco_de_perfil(c) for c in self.e.chapas_metalicas if c.perfil in pf.catalogo()]
        trechos: Counter = Counter()
        for k, x in enumerate(self.prontos):
            trechos[x.elemento_id] += 1
            self.prontos[k] = replace(x, onde=x.elemento_id + (f"{mf.SEPARADOR}{n}" if (n := trechos[x.elemento_id]) > 1 else ""))
        if self.soldadas.ativa:
            self.soldadas.furar()
            self.soldadas.montar()
        f = self.f
        f.numeracao = self.num
        self.num.reservar(mf.PECA, (g[0] for g in self.grupos))
        formas = [(x, nu.assinatura(x.forma)) for x in (*self.prontos, *self.trelicas)]
        dos_soldados = [(x, nu.assinatura(x.chave)) for x in self.soldadas.soldados]
        cantoneiras = [(p, nu.assinatura(p.solta.forma)) for p in self.soldadas.cantoneiras()]
        self.num.preparar(mf.PECA, [*((forma, funcao(x), x.onde, x) for x, forma in (*formas, *dos_soldados)),
                                    *((forma, CANTONEIRA, p.dono, p.solta) for p, forma in cantoneiras)])
        for alvo, elemento in ((f.pilares, PILAR), (f.vigas, VIGA), (f.barras, BARRA), (f.trelicas, TRELICA)):
            alvo += self._marcar([x for x in formas if x[0].elemento == elemento])
        for p, forma in cantoneiras:
            p.marca = self.num.marca(mf.PECA, forma, self.num.prefixo(mf.PECA, CANTONEIRA))
        ordem = {p: k for k, p in enumerate((BASE, DE_TOPO, DE_LIGACAO, ENRIJECEDOR, ARRUELA))}
        for m, pecas in (*((m, m.pecas) for m in (*f.pilares, *f.vigas)), (None, self.soldadas.absorvidos)):
            for x in pecas:
                for p in x.partes:
                    f.quantas[p.chapa.forma] += 1
                    if p.prefixo == BASE:
                        f.quantas[self._arruela()] += len(p.furos)
                        item, (o, es, *_uv) = (self.r.chumbador, f"{self.r.corte_do_chumbador:.0f} mm", CHUMBADOR), x.origem
                        f.parafusos[item] += len(p.furos)
                        f.fixacoes.append(Fixacao(item, len(p.furos), ((x.elemento_id, tuple(a + NA_PECA * b for a, b in zip(o, es))),), arruelas=True))
                        f.bases.setdefault((x.perfil, p.chapa.forma), len(f.bases) + 1)
                self._conferir(m, x)
        self._preparar_chapas()
        for c in sorted(f.quantas, key=lambda c: (ordem[c.prefixo], -c.t, -c.largura * c.altura, c.furos)):
            f.chapas[c] = self._marca_da_chapa(c)
        self._juntar_as_exatas()
        for x in f.ligacoes:
            f.detalhes.setdefault(x.forma, len(f.detalhes) + 1)
        if self.num.numerada:                              # as listas e as folhas seguem os números, não a ordem do modelo
            for lista in (f.pilares, f.vigas, f.barras, f.trelicas):
                lista.sort(key=lambda m: nu.ordem_da_marca(m.marca))
        self._marcar_os_perfis()
        f.avisos += self.num.conferir()
        self._avisar_dos_vencidos()
        f.avisos = list(dict.fromkeys(f.avisos))
        self._avisar_das_pontas()
        if f.ligacoes or f.bases or self.tipicos is not None and self.tipicos.chapas or any(x.id.startswith("tipica:") for x in self.e.ligacoes_metalicas):
            f.avisos.append(SEM_RESISTENCIA)
        return f

    def _do_prefixo(self, x) -> str:
        """AS.2z: o contraventamento deitado e atravessado em planta é o da cobertura; o das paredes, mesmo pouco inclinado, é paralelo a elas."""
        from estructo.aco import marcas_por_funcao as mpf
        nome = funcao(x)
        if nome != "Contraventamento":
            return nome
        if self._direcoes is None:
            pecas = (*self.prontos, *self.soldadas.soldados)
            self._direcoes = mpf.em_planta(_ao_longo(y) for y in pecas if y.elemento == VIGA or funcao(y) in ("Terça", "Longarina", "Viga de cobertura"))
        return nu.DA_COBERTURA if mpf.atravessado(_ao_longo(x), self._direcoes) else nome

    def _marcar(self, pecas: list) -> list[Marca]:
        """[(peça, assinatura)] → as iguais juntas, cada grupo com a marca dele."""
        grupos: dict[str, list] = {}
        for x, forma in pecas:
            grupos.setdefault(forma, []).append(x)
        return [Marca(self.num.marca(mf.PECA, forma, self.num.prefixo(mf.PECA, self._do_prefixo(xs[0]))), xs[0], xs) for forma, xs in grupos.items()]

    def _marcar_os_perfis(self) -> None:
        """AS.2w (D-4570): por último, para as marcas das peças e das chapas não mudarem com as dos perfis."""
        f, itens, grupos = self.f, [], {}
        self.num.reservar(mf.PERFIL, (p.marca for _m, _e, g, _p in self.grupos for p, _q in g.perfis if p.marca))
        contraflechas = {x.onde: x.contraflecha for x in self.soldadas.absorvidos}
        for m in (*f.pilares, *f.vigas, *f.barras):
            if isinstance(m.peca, Conjunto):
                parte = cs.so_o_perfil(m.peca) if m.peca.partes else None
            else:
                parte = s.partes[0] if (s := self.soldados.get(m.marca)) is not None and len(s.partes) > 1 else None
            if parte is None or parte.tipo != pd.PERFIL:
                continue
            x = cs.perfil_sozinho(m.peca, parte)
            contraflecha = getattr(m.peca, "contraflecha", 0.0) or contraflechas.get(m.peca.onde, 0.0)
            forma = nu.assinatura((x.chave, contraflecha, m.peca.eixo_a_eixo, sorted(round(r[4], 1) for r in parte.recortes)))
            itens += [(forma, mf.PERFIL, y.onde, x) for y in m.pecas]
            grupos.setdefault(forma, []).append(m)
        self.num.preparar(mf.PERFIL, itens)
        for forma, ms in grupos.items():
            marca = self.num.marca(mf.PERFIL, forma, self.num.prefixo(mf.PERFIL, self._do_prefixo(ms[0].peca)))
            f.perfis.append(MarcaDoPerfil(marca, ms[0].peca, [x for m in ms for x in m.pecas], marca, conjuntos=ms))
            for m in ms:
                m.perfil = marca

    def _marca_da_chapa(self, c) -> str:
        return self.num.marca(mf.CHAPA, nu.assinatura(nu.da_chapa(c)), self.num.prefixo(mf.CHAPA, c.prefixo))

    def _preparar_chapas(self) -> None:
        """Onde está cada chapa: a dos critérios, na peça e na ordem dela; a do modelo tem o próprio id."""
        itens = []
        for x in (*self.prontos, *self.soldadas.absorvidos):
            quantas: Counter = Counter()
            for p in x.partes:
                quantas[p.prefixo] += 1
                itens.append((p.chapa.forma, f"{x.onde}/{p.prefixo}{quantas[p.prefixo]}"))
        itens += [(c, ARRUELA) for c in self.f.quantas if c.prefixo == ARRUELA]
        das_tipicas = self.tipicos.onde if self.tipicos is not None else {}
        itens += [(c, das_tipicas.get(i, i)) for i, c in self.soldadas.formas.items()]
        self.num.preparar(mf.CHAPA, [(nu.assinatura(nu.da_chapa(c)), c.prefixo, onde, c) for c, onde in itens])

    def _avisar_das_pontas(self) -> None:
        """As peças que ainda saem de eixo a eixo e, do contraventamento e da treliça, o que falta no nó (MET.22b)."""
        sem_no = self.tipicos.sem_no if self.tipicos is not None else {}
        por_motivo: dict[str, list[str]] = {}
        for nome, motivo in sem_no.items():
            por_motivo.setdefault(motivo, []).append(nome)
        for motivo, nomes in por_motivo.items():
            quais = ", ".join(sorted(nomes)[:6]) + (f" e mais {len(nomes) - 6}" if len(nomes) > 6 else "")
            self.f.avisos.append(f"sem a chapa de nó típica, com a ponta no eixo do nó: {quais} ({motivo}).")
        if so_no_pilar := sorted(set(self.tipicos.sem_viga)) if self.tipicos is not None else []:
            self.f.avisos.append("chapa de nó soldada só no pilar, por não caber na viga do nó: " + ", ".join(so_no_pilar[:6])
                                 + (f" e mais {len(so_no_pilar) - 6}" if len(so_no_pilar) > 6 else "") + ". Confira se ela não bate na viga.")
        if cruzam := sorted(set(self.tipicos.sem_cruzamento)) if self.tipicos is not None else []:
            self.f.avisos.append("barras que se cruzam, com o cruzamento a detalhar à parte: " + ", ".join(cruzam[:6])
                                 + (f" e mais {len(cruzam) - 6}" if len(cruzam) > 6 else "") + ".")
        if fora := sorted(self.tipicos.fora_das_mesas) if self.tipicos is not None else []:
            self.f.fora_das_mesas = set(fora)
            self.f.avisos.append("duas cantoneiras em U que não encostam nas mesas do banzo, cortadas na face dele: " + ", ".join(fora[:6])
                                 + (f" e mais {len(fora) - 6}" if len(fora) > 6 else "") + ". Use o par com a altura entre as mesas do banzo.")
        if curtos := sorted(set(self.tipicos.sem_esticador)) if self.tipicos is not None else []:
            self.f.avisos.append("tirantes de barra redonda sem esticador (curtos demais para ele, ou por critério), sem o modo de apertar no desenho: "
                                 + ", ".join(curtos[:6]) + (f" e mais {len(curtos) - 6}" if len(curtos) > 6 else "")
                                 + ". A verificação conta com a barra esticada: detalhe à parte como ela se aperta.")
        if juntas := sorted(set(self.tipicos.redondas_juntas)) if self.tipicos is not None else []:
            self.f.avisos.append("tirantes flexíveis que se atravessam no cruzamento: " + ", ".join(juntas[:6])
                                 + (f" e mais {len(juntas) - 6}" if len(juntas) > 6 else "") + ". Ponha um de cada lado das chapas de nó, com espessura para isso, ou detalhe o cruzamento à parte.")
        if juntas := sorted(set(self.tipicos.terminais_no_cruzamento)) if self.tipicos is not None else []:
            self.f.avisos.append("cabos que se cruzam no esticador ou no laço de um deles: " + ", ".join(juntas[:6])
                                 + (f" e mais {len(juntas) - 6}" if len(juntas) > 6 else "") + ". As peças podem se encostar: use barra redonda ou detalhe o cruzamento à parte.")
        outras = dict.fromkeys(m.peca.funcao for m in self.f.barras if m.peca.eixo_a_eixo and not {p.nome for p in m.pecas} <= set(sem_no))
        if outras:
            self.f.avisos.append("saem com o comprimento de eixo a eixo, sem a ligação das pontas: " + ", ".join(sorted(x or "Barra" for x in outras)) + ".")

    def _avisar_dos_vencidos(self) -> None:
        """O elemento que mudou depois do detalhe do arquivo volta aos critérios; o vizinho dele continua com o do arquivo."""
        nomes = {i: x.nome for i, x in pd.elementos(self.e).items()}
        fora = {nomes[i] for d in self.e.detalhamentos_metalicos for i in pd.vencidos(self.e, d) if i in nomes}
        if fora:
            self.f.avisos.append("mudaram no modelo depois do detalhe lido do IFC e agora seguem os critérios: " + ", ".join(sorted(fora)) + ".")
        if any(pd.vencidos(self.e, d) for d in self.e.detalhamentos_metalicos):
            self.f.avisos.append("os parafusos do IFC saíram com as peças mudadas ou apagadas; confira as ligações das vizinhas que elas prendiam.")
        retas = {v.nome for p in self.e.pavimentos for v in p.vigas if v.contraflecha and v.id in self.cobertos}
        if retas:                                                # AS.9l
            self.f.avisos.append("têm contraflecha no modelo, e a folha com o detalhe lido do IFC não a mostra: " + ", ".join(sorted(retas)) + ".")
        vizinhos = {nomes[x.apoio_id] for x in self.f.ligacoes if x.apoio_id in self.cobertos and x.apoio_id in nomes}
        if vizinhos:
            self.f.avisos.append("recebem viga detalhada pelos critérios, mas saem com as chapas e os furos do IFC; confira a ligação: "
                                 + ", ".join(sorted(vizinhos)) + ".")

    def _juntar_as_exatas(self) -> None:
        """As já detalhadas na frente, com as marcas e as chapas do detalhamento delas."""
        f, novas = self.f, {"Pilar": [], "Viga": []}
        marcas = set(f.chapas.values())
        self.num.reservar(mf.CHAPA, (c.marca for _m, _e, g, _p in self.grupos for _x, c in g.chapas if c.marca))
        for marca, elemento, g, pecas in self.grupos:
            novas.get(elemento, f.barras).append(Marca(marca, pecas[0], pecas))
            for _p, c in g.chapas:
                f.quantas[c] += len(pecas)
        f.pilares[:0], f.vigas[:0] = novas["Pilar"], novas["Viga"]
        f.quantas.update(self.avulsas)
        f.avulsas = self.avulsas
        do_modelo = self._juntar_as_do_modelo() if self.soldadas.ativa else []
        for c in f.quantas:
            if c not in f.chapas and not c.marca:              # a do modelo: um número por forma
                f.chapas[c] = self._marca_da_chapa(c)
                marcas.add(f.chapas[c])
            elif c not in f.chapas:
                marca, k = c.marca, 1
                while marca in marcas:                     # a mesma marca com outra forma
                    marca, k = f"{c.marca}-{chr(65 + k)}", k + 1
                marcas.add(marca)
                f.chapas[c] = marca
        f.chapas = dict(sorted(f.chapas.items(), key=lambda i: nu.ordem_da_marca(i[1]))) if self.grupos or self.num.numerada else f.chapas
        f.parafusos.update(self.dos_nos)
        if self.soldadas.ativa:
            for _marca, g, _iguais, _pecas in do_modelo:
                for parte, c in g.chapas:
                    parte.marca = f.chapas[c]
            f.do_modelo = self.soldadas.detalhamento(do_modelo, f.chapas)
            tipicas = self.tipicos.ids if self.tipicos is not None else ()
            f.trelicas_sem_conta = list(self.tipicos.trelicas_sem_conta) if self.tipicos is not None else []
            f.esticadas = dict(self.tipicos.esticadas) if self.tipicos is not None else {}
            f.chapas_de_no = {f.chapas[c] for i, c in self.soldadas.formas.items() if i in tipicas and c in f.chapas}

    def _juntar_as_do_modelo(self) -> list:
        """MET.25: os conjuntos soldados, depois das outras peças, e as chapas lançadas no modelo."""
        f, tipicas = self.f, self.tipicos.ids if self.tipicos is not None else ()
        saida = self.soldadas.marcar(lambda x: self.num.marca(mf.PECA, nu.assinatura(x.chave), self.num.prefixo(mf.PECA, self._do_prefixo(x))))
        for marca, g, iguais, pecas in saida:
            {PILAR: f.pilares, VIGA: f.vigas}.get(iguais[0].elemento, f.barras).append(Marca(marca, pecas[0], pecas))
            self.soldados[marca] = iguais[0]
            f.conjuntos[marca] = [tuple(i for i in x.ids if i not in tipicas) for x in iguais]
            for _p, c in g.chapas:
                if isinstance(c, px.ChapaExata):               # as dos critérios já foram contadas
                    f.quantas[c] += len(pecas)
        for t in self.trelicas:
            f.quantas.update(c.chapa for c in t.chapas)
        f.quantas.update(self.soldadas.soltas)
        f.avulsas = f.avulsas + self.soldadas.soltas
        f.trocados, f.absorvidos = self.soldadas.substituidos, self.soldadas.absorvidos
        f.formas_do_modelo = {i: c for i, c in self.soldadas.formas.items() if i not in tipicas}
        return saida

    def _arruela(self) -> Chapa:
        furo = PARAFUSOS[self.r.chumbador][1]
        lado = self.r.lado_da_arruela
        return Chapa(ARRUELA, lado, lado, 9.5, self.r.aco_chapas, ((lado / 2, lado / 2, furo),)).forma

    def _conferir(self, m: Marca | None, x: Conjunto) -> None:
        if m is None or x is not m.peca:
            return
        for k, a in enumerate(x.partes):
            for b in x.partes[k + 1:]:
                if all(a.caixa[2 * j] < b.caixa[2 * j + 1] - 1 and b.caixa[2 * j] < a.caixa[2 * j + 1] - 1 for j in range(3)):
                    self.f.avisos.append(f"{m.marca}: chapas de duas ligações se cruzam; confira o conjunto.")
                    return


CHUMBADOR = "ASTM A36"


def perna_no_banzo(chapa: Chapa, banzo: str) -> float:
    """mm, a perna mínima da chapa de nó no banzo, pela mais fina das duas peças (NBR 8800:2024, 6.2.6.2.1)."""
    p = _p(banzo)
    return lg.perna_minima(min(chapa.t, max(p.tw, p.tf or 0.0)))


def _pedaco_de_perfil(c) -> Conjunto:
    """A cantoneira de ligação lançada no modelo (`pecas_soldadas.ChapaMetalica.perfil`), como barra."""
    return Conjunto(BARRA, c.id, c.nome, c.perfil, c.aco, 0.0, c.espessura, funcao=CANTONEIRA,
                    origem=(tuple(1000 * x for x in c.ponto(0.0, 0.0, c.faixa[0])), c.normal, c.u, c.v))


def pernas_dos_criterios(c: Conjunto) -> list[tuple[Chapa, float]]:
    """(forma, mm): a perna mínima de cada chapa que os critérios montam na peça, pela NBR 8800:2024, 6.2.6.2.1."""
    p = _p(c.perfil)
    return [(q.chapa.forma, lg.perna_minima(min(q.chapa.t, p.tf if q.prefixo in (BASE, DE_TOPO, ENRIJECEDOR) else p.tw))) for q in c.partes]


def nome_na_lista(x) -> str:
    """Pilar, viga, terça, escada, treliça: o que a peça é, nas listas."""
    if x.elemento == BARRA:
        return x.funcao or "Barra"
    if not isinstance(x, px.Exata):
        return x.elemento
    return x.geometria.nome if x.elemento != VIGA else x.geometria.peca.nome or x.geometria.nome          # AS.2y: a longarina que trabalha como viga


def _ao_longo(x) -> np.ndarray:
    """A direção da peça no edifício; a do conjunto soldado é a da principal dele."""
    return x.R[:, 0] if isinstance(x, cs.Soldado) else np.array(x.origem[1], float)


def funcao(x) -> str:
    """A função que dá o prefixo da marca (`numeracao.DA_FUNCAO`)."""
    if x.elemento == TRELICA:
        return x.tipo
    if x.elemento == BARRA:
        return x.funcao or "Barra"
    return x.elemento if x.elemento in (PILAR, VIGA) else "Conjunto de chapas"


def das_trelicas(edificio) -> list[tuple]:
    """[(nome, tipo, [(chave na macro, barra)], onde)] das tesouras e dos pilares treliçados, uma por repetição."""
    por_id, saida = {b.id: b for b in edificio.barras_metalicas}, []
    for c in edificio.conjuntos_metalicos:
        if c.tipo not in EM_TRELICA:
            continue
        grupos: dict[str, list] = {}
        for chave, i in c.barras.items():
            if i in por_id:
                r, _x, resto = chave.rpartition("|")
                grupos.setdefault(r, []).append((resto, por_id[i]))
        saida += [(c.nome + (f".{r}" if len(grupos) > 1 else ""), c.tipo, barras, c.id + (f"{mf.SEPARADOR}{r}" if r else "")) for r, barras in grupos.items()]
    return saida


def base_tipica(r: Regras, perfil: str) -> Parte:
    """A chapa de base dos critérios, no quadro do pilar: s para cima a partir do grout, com os furos dos chumbadores."""
    p = _p(perfil)
    linhas = r.chumbadores // 2
    e, furo = r.borda_do_chumbador, PARAFUSOS[r.chumbador][1]
    u = 5.0 * math.ceil((p.b / 2 + e) / 5.0)
    v = 5.0 * math.ceil((p.h / 2 if linhas > 2 else p.h / 4) / 5.0)
    furos = tuple(Furo("s", 0.0, lado * u, -v + 2 * v * k / (linhas - 1), furo) for k in range(linhas) for lado in (-1, 1))
    meia = 5.0 * math.ceil((p.h / 2 + e) / 5.0)
    return Parte(BASE, (0.0, r.t_base, -u - e, u + e, -meia, meia), furos, r.aco_chapas)


def nos_da_fabricacao(edificio, criterios=()):
    """O edifício com as chapas de nó típicas (`nos_tipicos.Tipicos`)."""
    from estructo.aco import nos_tipicos as nt
    return nt.completar(edificio, regras(edificio, criterios), frozenset(px.exatas(edificio)[0]) if edificio.barras_metalicas else frozenset(),
                        [[b for _k, b in barras] for _n, _t, barras, _o in das_trelicas(edificio)], lambda perfil: _aco_do_perfil(edificio, criterios, perfil))


def fabricacao(edificio, criterios=(), do_zero: bool = False) -> Fabricacao:
    """`do_zero`: com as marcas que a obra teria se nunca tivesse sido numerada (AS.2)."""
    from estructo.geometria.pecas_de_aco import lendo
    tipicos = nos_da_fabricacao(edificio, criterios)
    with lendo(tipicos.edificio):
        return _Montador(tipicos.edificio, criterios, do_zero, tipicos).montar()
