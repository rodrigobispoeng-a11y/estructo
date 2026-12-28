"""As peças de aço da obra, uma por linha, para listar, buscar, pesar e pôr em lotes e fases (AS.8). Sem Qt.

A peça é a que sai da fábrica: o pilar com a base e os enrijecedores, o trecho de viga, a tesoura inteira, o conjunto soldado ou a chapa solta.
Marcas, medidas e pesos são os de `aco.fabricacao`, os mesmos das pranchas.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aco import pecas_exatas as px
from estructo.geometria.centro_de_massa import centro
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import lotes_aco as la
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.marcas_fixas import SEPARADOR
from estructo.modelo.perfis_metalicos import escrito, separado

SEM_LUGAR = "do arquivo IFC, sem o lugar"
NO_NIVEL = 100.0                 # mm: a peça que passa isto do nível do pavimento já é do de cima


@dataclass(frozen=True)
class Perfil:
    """Uma barra a cortar."""
    nome: str
    aco: str
    comprimento: float           # mm
    peso: float                  # kg
    pintura: float               # m²


@dataclass(frozen=True)
class Peca:
    """Uma peça que sai da fábrica, no lugar dela."""
    chave: str                   # «id#n» (D-3640); vazia: a chapa solta do IFC, sem lugar guardado
    marca: str
    funcao: str
    nome: str
    perfil: str
    aco: str
    comprimento: float           # mm, com as chapas das pontas; no perfil curvo, o desenvolvimento do eixo
    peso: float                  # kg
    centro: tuple[float, float, float] | None      # m
    pavimento: str = ""
    lote: str = ""
    fase: str = ""
    ids: tuple[str, ...] = ()    # no modelo
    perfis: tuple[Perfil, ...] = field(default=(), compare=False)
    chapas: tuple = field(default=(), compare=False)          # as formas de `Fabricacao.chapas`, uma por chapa
    de_eixo: bool = False        # comprimento de eixo a eixo
    caixa: tuple | None = field(default=None, compare=False)      # (origem, eixos, menor canto, maior canto) em mm; None nas que são uma peça só no elemento

    @property
    def pintura(self) -> float:
        return sum(p.pintura for p in self.perfis) + sum(c.pintura for c in self.chapas)

    def longe(self, ponto) -> float:
        """mm do ponto à caixa da peça."""
        if self.caixa is None:
            return 0.0
        o, eixos, lo, hi = self.caixa
        p = eixos @ (np.array(ponto, float) - o)
        return float(np.linalg.norm(np.maximum(np.maximum(lo - p, p - hi), 0.0)))


# --- a leitura ----------------------------------------------------------------------------------------------------------
class _Leitor:
    def __init__(self, edificio, criterios, f: fb.Fabricacao) -> None:
        self.e, self.criterios, self.f = edificio, criterios, f
        self.niveis = sorted((1000.0 * p.cota, p.nome) for p in edificio.pavimentos)
        self.vezes: Counter = Counter()
        self._centros: dict = {}
        self._acos: dict[str, str] = {}
        self._peles: dict[str, float] = {}

    def aco(self, perfil: str) -> str:
        if perfil not in self._acos:
            self._acos[perfil] = fb._aco_do_perfil(self.e, self.criterios, perfil)  # noqa: SLF001
        return self._acos[perfil]

    def pele(self, perfil: str) -> float:
        if perfil not in self._peles:
            self._peles[perfil] = fb.perimetro(perfil)
        return self._peles[perfil]

    def chave(self, onde: str) -> str:
        """Sempre com o número do trecho: o «id» sozinho é o elemento inteiro."""
        if not onde:
            return ""
        chave = onde if SEPARADOR in onde else f"{onde}{SEPARADOR}1"
        self.vezes[chave] += 1
        if (n := self.vezes[chave]) > 1:                     # a peça lida do IFC não diz o trecho
            chave = f"{onde}{SEPARADOR}{n}"
        return chave

    def pavimento(self, alto: float) -> str:
        """O primeiro com o nível no alto da peça ou acima dele: a viga e o pilar são do pavimento que carregam."""
        return next((nome for z, nome in self.niveis if z >= alto - NO_NIVEL), self.niveis[-1][1] if self.niveis else "")

    def nova(self, onde: str, alto: float | None, **campos) -> Peca:
        chave = self.chave(onde)
        return Peca(chave, pavimento=self.pavimento(alto) if alto is not None else "", **campos)

    # -- o centro, nos eixos da peça
    def _guardado(self, chave, partes: Callable) -> tuple[np.ndarray, np.ndarray]:
        """(centro, cantos da caixa) em mm, uma conta por forma."""
        if chave not in self._centros:
            pesos, centros, pontos = [], [], []
            for peso, faces, vazios in partes():
                pesos.append(peso)
                centros.append(centro(faces, vazios)[0])
                pontos.append(np.vstack(faces))
            p = np.vstack(pontos)
            lo, hi = p.min(0), p.max(0)
            cantos = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            self._centros[chave] = np.average(centros, axis=0, weights=pesos), cantos
        return self._centros[chave]

    @staticmethod
    def _caixa(x, cantos) -> tuple:
        o, *eixos = x.origem
        return np.array(o, float), np.array(eixos, float), cantos.min(0), cantos.max(0)

    @staticmethod
    def _no_edificio(x, p) -> np.ndarray:
        o, es, eu, ev = x.origem
        return np.asarray(p, float) @ np.array([es, eu, ev], float) + np.array(o, float)

    def conjunto(self, x: fb.Conjunto) -> tuple[np.ndarray, float, tuple]:
        """(centro em mm, alto em mm, caixa) da peça pelos critérios."""
        reto = replace(x, origem=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), elemento_id="", nome="", onde="", funcao="")

        def partes():
            return [(peso, p.faces, p.vazios) for peso, p in zip([x.peso_do_perfil, *(q.chapa.peso for q in x.partes)], cs._do_conjunto(reto))]  # noqa: SLF001
        c, cantos = self._guardado(reto, partes)
        return self._no_edificio(x, c), float(self._no_edificio(x, cantos)[:, 2].max()), self._caixa(x, cantos)

    def exata(self, x: px.Exata) -> tuple[np.ndarray, float, tuple]:
        def partes():
            g = x.geometria
            return [(q.peso, p.faces, p.vazios) for p, q in (*g.perfis, *g.chapas)]
        c, cantos = self._guardado(id(x.geometria), partes)
        return self._no_edificio(x, c), float(self._no_edificio(x, cantos)[:, 2].max()), self._caixa(x, cantos)

    @staticmethod
    def trelica(x: fb.Trelica) -> tuple[np.ndarray, float]:
        """As barras, no lugar do perfil e com o comprimento que o peso delas usa, e as chapas soldadas nela."""
        pesos, centros, alto = [c.chapa.peso for c in x.chapas], [centro(c.faces)[0] for c in x.chapas], -np.inf
        for _k, b in x.barras:
            a, z = (1000 * np.array(p, float) for p in bm.eixo_montado(b))
            alto = max(alto, a[2], z[2])
            pedacos = x.cortadas.get(b.id)
            if pedacos:                                      # cortada pelas ligações (MET.28c)
                pesos += [c.peso_do_perfil for c in pedacos]
                centros += [np.array(c.origem[0], float) + (c.s0 + c.s1) / 2 * np.array(c.origem[1], float) for c in pedacos]
            else:
                pesos.append(x.peso_da(b))
                centros.append((a + z) / 2)
        return np.average(centros, axis=0, weights=pesos), float(alto)

    # -- as peças
    def da_marca(self, m: fb.Marca) -> list[Peca]:
        saida, do_modelo = [], self.f.conjuntos.get(m.marca, [])
        for k, x in enumerate(m.pecas):
            if isinstance(x, fb.Trelica):
                c, alto = self.trelica(x)
                barras = [b for _k, b in x.barras]
                perfis = tuple(Perfil(um, self.aco(b.perfil), 1000 * metros, peso / n, self.pele(b.perfil) * metros / n)
                               for b in barras for um, n in (separado(b.perfil),) for metros, peso in ([(c.comprimento / 1000, c.peso_do_perfil) for c in x.cortadas.get(b.id, ())]
                                                                or [(x.comprimento_da(b), x.peso_da(b))]) for _k in range(n))
                pontas = np.array([p for b in barras for p in (b.inicio, b.fim)], float)
                vao = 1000 * max(float(np.hypot(*np.ptp(pontas[:, :2], axis=0))), float(np.ptp(pontas[:, 2])))
                saida.append(self.nova(x.onde, alto, marca=m.marca, funcao=x.tipo, nome=x.nome, perfil=", ".join(dict.fromkeys(escrito(b.perfil) for b in barras)),
                                       aco=", ".join(dict.fromkeys(p.aco for p in perfis)), comprimento=vao, peso=x.peso, centro=_m(c),
                                       ids=tuple(b.id for b in barras) + tuple(q.dono for q in x.chapas if q.dono), perfis=perfis,
                                       chapas=tuple(q.chapa for q in x.chapas), de_eixo=any(b.id not in x.cortadas for b in barras)))
                continue
            funcao = fb.nome_na_lista(x)
            a, b = x.acabado
            if isinstance(x, px.Exata):
                c, alto, caixa = self.exata(x)
                perfis = tuple(Perfil(p.nome, p.aco, p.comprimento, p.peso, p.perimetro * p.comprimento / 1000) for _q, p in x.geometria.perfis)
                chapas = tuple(q for _p, q in x.geometria.chapas)
                onde = x.onde or x.elemento_id or f"{pd.AVULSA} {m.marca}"           # a do arquivo sem elemento: pela marca e pela ordem dela
            else:
                c, alto, caixa = self.conjunto(x)
                um, n = separado(x.perfil)
                perfis = (Perfil(um, x.aco, x.comprimento, x.peso_do_perfil / n, fb.perimetro_da_secao(x.seccao_media) * x.comprimento / 1000 / n),) * n
                chapas, onde = tuple(p.chapa.forma for p in x.partes), x.onde
            ids = do_modelo[k] if k < len(do_modelo) else (x.elemento_id,)
            if isinstance(x, px.Exata):
                ids = dict.fromkeys((*ids, *x.lugar.outros))         # todas as barras da peça que o arquivo traz inteira
            saida.append(self.nova(onde, alto, marca=m.marca, funcao=funcao, nome=x.nome, perfil=escrito(x.perfil), aco=x.aco, comprimento=b - a if x.curva is None else x.comprimento,
                                   peso=x.peso, centro=_m(c), ids=tuple(i for i in ids if i), perfis=perfis, chapas=chapas, de_eixo=x.eixo_a_eixo, caixa=caixa))
        return saida

    def soltas(self) -> list[Peca]:
        """As chapas que não vão em peça nenhuma."""
        saida, faltam = [], Counter(self.f.avulsas)
        for c in self.e.chapas_metalicas if faltam else ():
            forma = self.f.formas_do_modelo.get(c.id)
            if forma is None or not faltam[forma] or c.id in self.em_conjunto:
                continue
            faltam[forma] -= 1
            faces = cs._da_chapa(self.e, c).faces  # noqa: SLF001
            saida.append(self.nova(c.id, float(max(p[:, 2].max() for p in faces)), marca=self.f.chapas[forma], funcao=ps.CHAPA, nome=c.nome,
                                   perfil=_da_chapa(forma), aco=c.aco, comprimento=forma.largura, peso=forma.peso, centro=_m(centro(faces)[0]), ids=(c.id,),
                                   chapas=(forma,)))
        for forma, n in faltam.items():
            saida += [self.nova("", None, marca=self.f.chapas[forma], funcao=ps.CHAPA, nome=SEM_LUGAR, perfil=_da_chapa(forma), aco=forma.aco,
                                comprimento=forma.largura, peso=forma.peso, centro=None, chapas=(forma,))] * n
        return saida

    def pecas(self) -> list[Peca]:
        saida = [p for m in self.f.marcas for p in self.da_marca(m)]
        self.em_conjunto = {i for p in saida for i in p.ids}
        return com_lotes(self.e, saida + self.soltas())


def _m(c) -> tuple[float, float, float]:
    return tuple(float(v) / 1000.0 for v in c)


def _da_chapa(c) -> str:
    from estructo.unidades import formatar_numero
    return "Ch " + " × ".join(formatar_numero(v, 1 if abs(v - round(v)) > 0.05 else 0) for v in (c.largura, c.altura, c.t))


def pecas(edificio, criterios=(), f: fb.Fabricacao | None = None) -> list[Peca]:
    """Todas as peças da obra, na ordem das marcas. `f`: a fabricação, se quem chama já a tem."""
    return _Leitor(edificio, criterios, f or fb.fabricacao(edificio, criterios)).pecas()


def com_lotes(edificio, todas: Iterable[Peca]) -> list[Peca]:
    """As mesmas peças com o lote e a fase de agora, sem ler o modelo de novo."""
    todas = list(todas)
    valores = la.valores(la.da(edificio), _lugares(todas))
    return [replace(p, lote=valores[p.chave][0], fase=valores[p.chave][1]) if p.chave else p for p in todas]


def _lugares(todas: Iterable[Peca]) -> dict[str, tuple]:
    return {p.chave: p.centro for p in todas if p.chave}


def sem_peca(edificio, todas: Iterable[Peca]) -> list[str]:
    """Os nomes dos pilares, vigas e barras de aço que não estão em peça nenhuma, como a viga curva, sem detalhe de fabricação."""
    dentro = {i for p in todas for i in p.ids}
    xs = [p for p in edificio.pilares if any(x.perfil for x in p.lances)] + [v for pav in edificio.pavimentos for v in pav.vigas if v.perfil]
    return list(dict.fromkeys(x.nome or "sem nome" for x in (*xs, *edificio.barras_metalicas) if x.id not in dentro))


def do_modelo(todas: Iterable[Peca], ids: Iterable[str]) -> list[Peca]:
    """As peças que levam estes elementos do modelo."""
    ids = set(ids)
    return [p for p in todas if not ids.isdisjoint(p.ids)]


# --- peso e centro de gravidade -----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Pesagem:
    quantidade: int
    peso: float                                      # kg
    centro: tuple[float, float, float] | None        # m; None se falta o lugar de alguma


def pesar(escolhidas: Iterable[Peca]) -> Pesagem:
    """Peso e centro de gravidade do aço das peças, sem os parafusos nem o metal da solda (D-3641)."""
    xs = list(escolhidas)
    peso = sum(p.peso for p in xs)
    if not xs or peso <= 0 or any(p.centro is None for p in xs):
        return Pesagem(len(xs), peso, None)
    return Pesagem(len(xs), peso, tuple(sum(p.peso * p.centro[k] for p in xs) / peso for k in range(3)))


# --- parafusos ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Parafusos:
    """Parafusos ou chumbadores iguais, com a peça com que eles vão para a obra."""
    item: tuple[str, str, str]                       # (ø, comprimento, aço)
    quantidade: int
    peca: Peca | None                                # None: os lidos de IFC, que não dizem o que prendem
    arruelas: int = 0                                # de chapa, dos chumbadores

    @property
    def chumbador(self) -> bool:
        return e_chumbador(self.item)


def e_chumbador(item: tuple[str, str, str]) -> bool:
    return "mm" in item[1]


def parafusos(f: fb.Fabricacao, todas: Iterable[Peca]) -> list[Parafusos]:
    """Todos os parafusos da obra, cada um no lote da última peça montada entre as que ele prende (D-3642). `todas`: as peças da obra inteira.
    A soma por item é a de `f.parafusos`."""
    do_id: dict[str, list[Peca]] = {}
    for p in todas:
        for i in p.ids:
            do_id.setdefault(i, []).append(p)
    saida, faltam = [], Counter(f.parafusos)
    for x in f.fixacoes:
        presas = [min(do_id[i], key=lambda p, q=ponto: p.longe(q)) for i, ponto in x.pecas if i in do_id]
        saida.append(Parafusos(x.item, x.quantidade, _ultima(presas), x.quantidade if x.arruelas else 0))
        faltam[x.item] -= x.quantidade
    return saida + [Parafusos(item, n, None) for item, n in faltam.items() if n > 0]


def _ultima(presas: list[Peca]) -> Peca | None:
    """A da última fase e, na mesma fase, a do último lote, pela ordem dos nomes. A sem lote e sem fase só vale se todas são assim; no empate, o parafuso vai
    com o que chega no pilar, não com ele."""
    if not presas:
        return None
    return max([p for p in presas if p.lote or p.fase] or presas, key=lambda p: (bool(p.fase), ordem(p.fase), ordem(p.lote), p.funcao != fb.PILAR))


# --- busca --------------------------------------------------------------------------------------------------------------
_LER: dict[str, Callable[[Peca], tuple]] = {
    "Peça": lambda p: (p.funcao,), "Marca": lambda p: (p.marca,), "Nome": lambda p: (p.nome,),
    "Perfil": lambda p: tuple(dict.fromkeys((p.perfil, *(x.nome for x in p.perfis)))), "Aço": lambda p: tuple(dict.fromkeys((p.aco, *(x.aco for x in p.perfis)))),
    "Pavimento": lambda p: (p.pavimento,), "Lote": lambda p: (p.lote,), "Fase": lambda p: (p.fase,), "Comprimento (mm)": lambda p: (p.comprimento,),
    "Peso (kg)": lambda p: (p.peso,), "Espessura de chapa (mm)": lambda p: tuple(sorted({c.t for c in p.chapas}))}
FOLGA = {"Comprimento (mm)": 0.5, "Peso (kg)": 0.05, "Espessura de chapa (mm)": 0.05}      # meia unidade do que a tela mostra


def _simples(texto: str) -> str:
    """Sem maiúsculas e sem o espaço repetido; «W 310 x 38,7» acha «W 310 × 38,7»."""
    texto = re.sub(r"(?<=[\d\s])x(?=[\d\s])", "×", texto.casefold())
    return re.sub(r"\s*×\s*", "×", " ".join(texto.split()))


def _cumpre(p: Peca, c: la.CondicaoDeBusca) -> bool:
    valores = _LER[c.campo](p)
    if la.CAMPOS[c.campo] == la.NUMERO:
        alvo, folga = la.numero(c.valor), FOLGA[c.campo]
        return any({"é": abs(v - alvo) <= folga, "a partir de": v >= alvo - folga, "até": v <= alvo + folga}[c.operador] for v in valores)
    alvo, textos = _simples(c.valor), [_simples(v) for v in valores]
    if c.operador in ("não é", "não contém"):
        return not _cumpre(p, replace(c, operador=c.operador.removeprefix("não ")))
    return any({"é": t == alvo, "contém": alvo in t, "começa com": t.startswith(alvo)}[c.operador] for t in textos)


def buscar(todas: Iterable[Peca], busca: la.BuscaSalva) -> list[Peca]:
    """As peças que cumprem a busca."""
    if problema := la.problema_da_busca(busca):
        raise ValueError(problema)
    junta = all if busca.todas else any
    return [p for p in todas if junta(_cumpre(p, c) for c in busca.condicoes)]


def valores(todas: Iterable[Peca], campo: str) -> list[str]:
    """O que há na obra neste campo, para escolher."""
    if la.CAMPOS[campo] == la.NUMERO:
        return []
    return sorted({v for p in todas for v in _LER[campo](p) if v}, key=ordem)


def ordem(texto: str) -> tuple:
    """«Lote 2» antes de «Lote 10»."""
    return tuple((0, int(t), "") if t.isdecimal() else (1, 0, t.casefold()) for t in re.split(r"(\d+)", texto) if t)


# --- lote e fase --------------------------------------------------------------------------------------------------------
def definir(edificio, escolhidas: Iterable[Peca], todas: Iterable[Peca], lote: str | None = None, fase: str | None = None):
    """A diferença que põe as peças num lote ou numa fase; "" tira."""
    from estructo.modelo import comandos as cm
    escolhidas = list(escolhidas)
    if escolhidas and not any(p.chave for p in escolhidas):
        raise cm.ComandoRecusado("as chapas soltas do arquivo IFC não têm lugar guardado e não entram em lote")
    return la.definir(edificio, (p.chave for p in escolhidas), _lugares(todas), lote, fase)


def ordenadas(xs: Iterable[Peca]) -> list[Peca]:
    return sorted(xs, key=lambda p: (nu.ordem_da_marca(p.marca), ordem(p.lote), ordem(p.fase), ordem(p.nome), p.chave))
