"""A geometria das macros de ligação (MET.28): das peças e dos parâmetros às chapas, furos, parafusos, chumbadores, soldas e cortes. Sem Qt.

Cada macro monta um referencial na ligação e desenha nele em mm; o edifício guarda em m. As peças entram inteiras, sem o corte que outra
ligação já fez nelas. As medidas que o usuário deixa vazias saem das mesmas regras do detalhe pelos critérios (`aco.fabricacao`) e ficam em
`Feito.auto`, para a tela mostrar o que a macro escolheu.
"""
from __future__ import annotations

import math
import threading
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import canto_do_recorte as cr
from estructo.geometria import medidas_redondas
from estructo.modelo import cabos
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

ALEM = 0.35                      # m, da ponta da peça até a face do apoio
PARA_FORA = 0.60                 # m, do corte até bem depois da ponta da peça
FOLGA_DO_RECORTE = 10.0          # mm, entre a mesa recortada e a da viga que apoia
FORA_DO_PLANO = 0.02             # seno: as barras da chapa de nó estão no plano dela
ESQUADRO = 0.02
ACERTO = 10.0                    # mm: o desencontro das duas pontas da viga inclinada numa alma, que a chapa de topo absorve (D-3420)
QUEBRA_NA_TALA = 0.005           # m/m: a mesma da calculadora (D-3695)
TOCO = 0.10                      # m: a sobra da viga além do apoio não é ponta que se ligue
ABERTURA_MINIMA = math.radians(12.0)
CANTO_DO_OLHAL = 5.0             # mm: da borda da chapa de nó ao começo do estreitamento da chapa de olhal
FOLGA_DA_REDONDA = 2.0           # mm: quanto o rasgo da chapa de ponta passa do diâmetro da barra
RASGO = 3.0                      # mm: quanto o rasgo do tubo passa da espessura da chapa
CONTATO_MINIMO = 15.0            # mm, da face plana da barra que encosta na chapa
BAIXA_PRIMEIRO = "Com alturas diferentes e as filas no automático, lance primeiro a viga mais baixa: a outra se acerta por ela."


# --- o que a macro devolve ----------------------------------------------------------------------------------------------
@dataclass
class Vista:
    """O desenho do painel: a chapa principal de frente, em mm."""
    contorno: list
    furos: list = field(default_factory=list)                # [(x, y, ø)]
    perfis: list = field(default_factory=list)               # contornos do que se vê atrás ou na frente
    titulo: str = ""
    altura: float | None = None                              # a do lado a prumo, na chapa inclinada; sem ela, a do contorno
    inteira: bool = False                                    # os `perfis` também cabem no quadro


@dataclass
class Base:
    """A chapa de base do pilar que recebe a chapa de nó, com os chumbadores: em m, no edifício; `d` e `alto` em mm."""
    topo: float
    contorno: tuple              # [(x, y)]
    chumbadores: tuple           # [(x, y)]
    d: float
    alto: float                  # do topo da chapa à ponta do chumbador
    chapa: str = ""              # id da lançada; vazio na dos critérios, que é do conjunto do pilar
    folga: float = 15.0          # da barra ao topo da chapa
    solda: bool = True           # falso: a chapa de nó só não desce de `topo`, sem se soldar ali (MET.20r)

    def alcance(self, o, direcao) -> float:
        """mm, de `o` à borda da chapa de base."""
        from shapely.geometry import LineString, Polygon
        d = _uni(np.array(direcao, float)[:2])
        a = np.array(o, float)[:2]
        r = LineString([a, a + 5.0 * d]).intersection(Polygon(self.contorno))
        return 0.0 if r.is_empty else 1000.0 * max(float((np.array(q) - a) @ d) for q in r.coords)


@dataclass
class PontaNaChapa:
    """A ponta de uma barra na chapa de nó, em mm no plano dela."""
    ident: str
    ponta: int
    eixo: tuple                  # um ponto do eixo da barra
    direcao: tuple               # da ponta para dentro da barra
    inicio: tuple                # onde a ligação começa, do lado do nó: a ponta do tubo ou o primeiro furo
    comprimento: float
    largura: float               # da face encostada na chapa, ou do tubo
    furos: int = 0
    borda: float = 0.0           # do último furo à ponta da barra e à borda da chapa
    chapa: str = ""              # MET.39b: em `Feito.chapas`, a de ponta em que a barra redonda se solda ou a de olhal do cabo
    pino: float = 0.0            # MET.39c: o diâmetro do pino do terminal do cabo, na chapa de olhal


@dataclass(frozen=True)
class ChapaDeNo:
    chave: str                   # em `Feito.chapas`
    apoios: tuple                # [(id, direção para fora da face, mm até ela)]
    barras: tuple[PontaNaChapa, ...]
    na_base: tuple = ()          # (direção, mm): até onde a chapa de base recebe solda; a de nó pode passar rente além dela


@dataclass
class Feito:
    chapas: dict = field(default_factory=dict)
    parafusos: dict = field(default_factory=dict)
    soldas: dict = field(default_factory=dict)
    cortes: list = field(default_factory=list)
    recortes: list = field(default_factory=list)
    comuns: list = field(default_factory=list)               # ids das chapas de outra ligação que esta usa (AS.3b)
    desvios: list = field(default_factory=list)
    bocas: list = field(default_factory=list)
    rasgos: list = field(default_factory=list)
    vazios: list = field(default_factory=list)
    auto: dict = field(default_factory=dict)                 # parâmetro vazio → o valor que a macro escolheu
    avisos: list = field(default_factory=list)
    do_no: list = field(default_factory=list)                # MET.20z: destes avisos, os da chapa de nó no pé do pilar
    vista: Vista | None = None
    corre: list = field(default_factory=list)                # MET.36c: (prismas, começo, eixo, comprimento em m) da peça em que «posicao» se mede
    nos: list = field(default_factory=list)                  # `ChapaDeNo`, para a verificação da resistência
    linhas: list = field(default_factory=list)               # [(ponto, ponto)] do corte, para a prévia da que não tem chapa (MET.34)

    def objetos(self) -> dict:
        return {**self.chapas, **self.parafusos, **self.soldas}

    def avisar(self, texto: str) -> None:
        if texto not in self.avisos:
            self.avisos.append(texto)

    def chapa(self, chave: str, origem, u, v, contorno, t: float, aco: str, furos=(), perfil: str = "", biseis=(), calandrada: float = 0.0, aba: float = 0.0) -> None:
        """`contorno` e `furos` em mm no plano do meio da espessura ou, com `aba`, no da face de fora da dobrada. Com `perfil`, um pedaço dele: a seção e o comprimento."""
        c = ps.ChapaMetalica(chave, origem=_t(origem), u=_t(u), v=_t(v), contorno=[(round(x / 1000, 7), round(y / 1000, 7)) for x, y in contorno],
                             espessura=float(t), aco=aco, furos=[(round(x / 1000, 7), round(y / 1000, 7), float(d)) for x, y, d in furos], perfil=perfil, biseis=list(biseis),
                             calandrada=float(calandrada),
                             posicao=ps.FRENTE if aba else ps.CENTRADA, aba=round(aba / 1000, 7))
        for _campo, erro in ps._erros_da_chapa(c):  # noqa: SLF001
            raise LigacaoInvalida(erro.rstrip("."))
        self.chapas[chave] = c

    def parafusar(self, chave: str, lugares, direcao, v: dict, **k) -> None:
        if len(lugares):
            self.parafusos[chave] = ps.ParafusosMetalicos(chave, lugares=[_t(p) for p in lugares], direcao=_t(direcao), diametro=v["diametro"],
                                                          classe=v["classe"], **k)

    def soldar(self, chave: str, principal: str, secundarias, v: dict, uniao: str = ps.FABRICA, lados: str = "", **k) -> None:
        tipo = v.get("solda", ps.FILETE)                     # as macros sem a escolha, como as da escada e do guarda-corpo, soldam com filete
        self.soldas[chave] = ps.SoldaMetalica(chave, principal=principal, secundarias=list(secundarias), uniao=uniao, tipo=tipo,
                                              perna=float(v["perna"] or 0.0) if tipo == ps.FILETE else 0.0, lados=lados or v["lados"], **k)

    def cortar(self, ident: str, a, b, n) -> None:
        self.cortes.append((ident, _t(a), _t(b), _t(n)))

    def rasgar(self, ident: str, a, b, n, espessura: float) -> None:
        """O rasgo de uma parede do tubo, de `a` a `b` na face de fora dela, para a chapa de normal `n` e `espessura` (mm)."""
        self.rasgos.append((ident, _t(a), _t(b), _t(n), round(espessura + RASGO, 2)))


def _t(p) -> tuple[float, float, float]:
    return tuple(round(float(c), 9) + 0.0 for c in p)


def _uni(v) -> np.ndarray:
    return np.asarray(v, float) / float(np.linalg.norm(v))


def _acima(x: float, passo: float = 5.0) -> float:
    return passo * math.ceil(x / passo - 1e-9)


def _abaixo(x: float, passo: float = 5.0) -> float:
    return passo * math.floor(x / passo + 1e-9)


def _retangulo(x0, x1, y0, y1, c: float = 0.0, cantos=(0, 1, 2, 3)) -> list:
    """`cantos` chanfrados: 0 embaixo à esquerda, 1 embaixo à direita, 2 em cima à direita, 3 em cima à esquerda."""
    na_largura, na_altura = (1 + any(a in cantos and b in cantos for a, b in pares) for pares in (((0, 1), (3, 2)), ((0, 3), (1, 2))))
    if c > 0 and (na_largura * c >= x1 - x0 - 1.0 or na_altura * c >= y1 - y0 - 1.0):
        raise LigacaoInvalida("o chanfro é maior que a chapa")
    retos = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    cortados = (((x0, y0 + c), (x0 + c, y0)), ((x1 - c, y0), (x1, y0 + c)), ((x1, y1 - c), (x1 - c, y1)), ((x0 + c, y1), (x0, y1 - c)))
    return [p for k in range(4) for p in (cortados[k] if c > 0 and k in cantos else (retos[k],))]


# --- as peças -----------------------------------------------------------------------------------------------------------
_LIDAS = threading.local()
ENTRA_NA_CURVA = 20.0            # mm que a chapa do canto avança no segundo perfil, curvo, antes de se cortar na face dele
FLECHA_NA_CHAPA = 3.0            # mm: o que o perfil curvo se afasta da reta no comprimento da chapa parafusada na alma
MEIO_DA_PONTA = 0.25             # m, da ponta do perfil curvo a onde se lê a tangente dela, enquanto não se sabe onde ela cobre a chapa (D-4060)
FOLGA_NO_CANTO = 2.0             # mm, entre a chapa de topo do banzo e o recorte da chapa de nó
TORCE = 2.0                      # mm que a borda da aba se afasta da chapa inclinada em relação a ela, dos dois lados do meio, e que o aperto assenta
PE_NO_CANTO = 60.0               # mm da chapa de nó no apoio e no banzo, além da chapa de topo dele
SOBRA_NO_TOPO = 10.0             # mm que o perfil que acaba no nó passa do que se prende nele
SEM_CHAO = -5000.0               # mm: a chapa que nada limita por baixo
EM_PE = 0.90                     # cosseno: o perfil a prumo ou quase
TOMBADA = 0.20                   # seno: até onde a chapa do contraventamento se inclina em relação ao plano que tangencia a curva
FRESTA_NO_ARCO = 1.0             # mm: o maior vão entre a borda reta da chapa de nó e a face do perfil curvo (D-3738)
MUITAS = 4                       # ligações: daí em diante compensa ler o edifício inteiro uma vez


@contextmanager
def muitas(edificio, quantas: int, de_novo: bool = False):
    """Quem gera várias ligações, sem mexer nos perfis, lê os prismas deles uma vez só. `de_novo`: os perfis não estão onde quem chamou os leu."""
    antes = getattr(_LIDAS, "por_id", None), getattr(_LIDAS, "pecas", None)
    if de_novo:
        _LIDAS.por_id = _LIDAS.pecas = None
    try:
        with lidas(edificio) if quantas > MUITAS else nullcontext():
            yield
    finally:
        _LIDAS.por_id, _LIDAS.pecas = antes


@contextmanager
def lidas(edificio, **quais):
    """Os perfis lidos uma vez só: todos, ou os que `quais` diz a `prismas`. Quem já está dentro de outra leitura fica com ela."""
    from estructo.geometria.pecas_de_aco import prismas
    antes, pecas = getattr(_LIDAS, "por_id", None), getattr(_LIDAS, "pecas", None)
    if antes is None:
        _LIDAS.pecas = {i: q for i, q in ps.pecas(edificio).items() if q[0] != ps.CHAPA}         # MT.1: só as chapas mudam enquanto ele vale
        chapas, _LIDAS.por_id = {c.id for c in edificio.chapas_metalicas}, {}
        for q in prismas(edificio, inteiras=True, **quais):
            if q.id not in chapas:
                _LIDAS.por_id.setdefault(q.id, []).append(q)
    try:
        yield
    finally:
        _LIDAS.por_id, _LIDAS.pecas = antes, pecas


class PorLugar:
    """MT.1: os parafusos e as chapas de um edifício em cubos de `LADO` m, para cada ligação de um lote ver só o que está em volta dela."""
    LADO = 0.5

    def __init__(self, edificio) -> None:
        self.cubos: dict[tuple, dict[str, object]] = {}
        self.de: dict[str, list[tuple]] = {}
        self.por((*edificio.parafusos_metalicos, *edificio.chapas_metalicas))

    @classmethod
    def _cubo(cls, p) -> tuple:
        return tuple([math.floor(c / cls.LADO) for c in p])

    def por(self, objetos) -> None:
        for o in objetos:
            parafusos = isinstance(o, ps.ParafusosMetalicos)
            self.de[o.id] = [(parafusos, *self._cubo(p)) for p in (o.lugares if parafusos else [o.origem])]
            for c in self.de[o.id]:
                self.cubos.setdefault(c, {})[o.id] = o

    def tirar(self, ids) -> None:
        for i in ids:
            for c in self.de.pop(i, ()):
                self.cubos[c].pop(i, None)

    def perto(self, parafusos: bool, pontos, raio: float) -> list:
        """Os grupos com parafuso, ou as chapas com a origem, na caixa dos pontos com `raio` m de folga (e alguns de perto dela)."""
        ps_ = np.asarray(pontos, float).reshape(-1, 3)
        (x0, y0, z0), (x1, y1, z1) = self._cubo(ps_.min(0) - raio), self._cubo(ps_.max(0) + raio)
        return list({i: o for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) for z in range(z0, z1 + 1)
                     for i, o in self.cubos.get((parafusos, x, y, z), {}).items()}.values())


def _inteiras(edificio, ids) -> dict[str, list]:
    from estructo.geometria.pecas_de_aco import prismas
    lidas = getattr(_LIDAS, "por_id", None)
    if lidas is not None:
        return {i: lidas.get(i, []) for i in ids}
    saida: dict[str, list] = {i: [] for i in ids}
    for q in prismas(edificio, set(ids), inteiras=True):
        saida[q.id].append(q)
    return saida


class _Obra:
    """As peças da ligação e o que a macro precisa saber delas."""

    def __init__(self, edificio, x: lm.LigacaoMetalica, so_ler: bool = False) -> None:
        self.e, self.x = edificio, x
        self.lados: dict = {}
        self.tipica = False
        self.base: Base | None = None
        self.todas = getattr(_LIDAS, "pecas", None)
        if self.todas is None or any(i not in self.todas for i in x.pecas):
            self.todas = ps.pecas(edificio)
        if not x.pecas or any(i not in self.todas for i in x.pecas):
            raise LigacaoInvalida("uma das peças desta ligação não existe mais")
        self.arcos: dict[str, object] = {}                       # AS.4f: os dos perfis curvos
        self.trechos: dict[str, list] = {}                       # MET.34d: os trechos retos do arco inteiro
        self.de: dict[str, list] = _inteiras(edificio, x.pecas)
        for k, i in enumerate(x.pecas):
            if not self.de[i]:
                raise LigacaoInvalida(f"{self.nome(i)} não é um perfil de aço reto: a macro não serve à viga curva ou com o eixo quebrado (D-3204)")
            if x.tipo not in (lm.NO, lm.TRAVEJAMENTO, *lm.DEPOIS_DAS_PONTAS) and not so_ler and _dupla(self.de[i][0]):
                raise LigacaoInvalida(f"{self.nome(i)} é {_do_par(self.de[i][0])[0]}: desse perfil só existe a chapa de nó (D-3268)")
            if pf.perfil(self.de[i][0].nome).alturas and x.tipo in (lm.NO, lm.ABERTURA):
                raise LigacaoInvalida(f"{self.nome(i)} tem altura variável: a chapa de nó e a abertura na alma ainda não a aceitam (D-3696)")
            if pf.perfil(self.de[i][0].nome).alturas and x.tipo in (lm.MESAS, *lm.DEPOIS_DAS_PONTAS):
                raise LigacaoInvalida(f"{self.nome(i)} tem altura variável: esta ligação ainda não a aceita (D-3696)")
            if getattr(self.todas[i][1], "flecha", 0.0):
                self._curvo(i, k)
        for i in x.pecas:
            if i not in self.arcos:                              # o curvo já saiu assim de `na_tangente`
                self.de[i] = [self._como_antes_do_espelho(i, q) for q in self.de[i]]
        self.esticados = _esticar(self, *x.pecas[:2]) if x.tipo in lm.DE_PONTA and len(x.pecas) > 1 and x.pecas[0] in self.arcos else []

    def _como_antes_do_espelho(self, i: str, q):
        """O mesmo sólido, com os eixos que são o reflexo dos de antes: as medidas e os lados da macro continuam valendo (D-4241 e D-4245)."""
        for campo, eixo in _EIXOS_DO_ESPELHO.items():
            if i in getattr(self.x, campo) and self.x.tipo in _LEEM_O_EIXO[campo]:
                q = _ao_contrario(q, eixo)
        return q

    def perto(self, parafusos: bool, pontos, raio: float) -> list:
        """Os parafusos ou as chapas do edifício a até `raio` m destes pontos; com poucas ligações, todos."""
        por_lugar = getattr(self.e, "_por_lugar", None)
        if por_lugar is None:
            return self.e.parafusos_metalicos if parafusos else self.e.chapas_metalicas
        return por_lugar.perto(parafusos, pontos, raio)

    def nome(self, i: str) -> str:
        return self.todas[i][1].nome if i in self.todas else "a placa de base"             # `NA_BASE`

    def tipo(self, i: str) -> str:
        return self.todas[i][0]

    def _curvo(self, i: str, k: int) -> None:
        """AS.4f: o perfil curvo entra na ligação pelas pontas, cada uma um pedaço reto na tangente do arco (D-3506)."""
        from estructo.modelo.barras_metalicas import arco_montado
        tipo = self.x.tipo
        if tipo == lm.NO and k == 0:                             # AS.4q: o pedaço dele só se sabe com o ponto das barras (`_no`)
            self.arcos[i] = arco_montado(self.todas[i][1])
            return
        no_encontro = tipo == lm.ENCONTRO and self.x.parametros.get("forma") != lm.MEIA_ESQUADRIA                   # MET.34d
        if not (tipo in lm.DE_PONTA and tipo != lm.MESAS and k == 0 or tipo == lm.EMENDA_TOPO and len(self.x.pecas) > 1 or tipo in (lm.BASE, lm.NO, lm.TAMPA) or no_encontro):
            raise LigacaoInvalida(f"{self.nome(i)} é um perfil curvo: " + (
                "a emenda dele é a de chapa de topo, com a barra dividida antes" if tipo in lm.DE_EMENDA else
                "esta ligação pede duas vigas retas" if tipo == lm.DUAS else
                "as chapas das mesas pedem viga reta" if tipo == lm.MESAS and k == 0 else
                "ele ainda não recebe a ponta de outra peça" if tipo in lm.DE_PONTA else
                "a meia esquadria é só de peças retas; corte uma na face da outra" if tipo == lm.ENCONTRO else
                "o recorte na ponta é só da peça reta" if tipo == lm.NA_PONTA else
                "a abertura na alma é só da peça reta" if tipo == lm.ABERTURA else
                "o travejamento é só de perfis retos" if tipo == lm.TRAVEJAMENTO else
                "esta ligação pede barra reta" if tipo in lm.DEPOIS_DAS_PONTAS else
                "os enrijecedores nele ainda não existem") + " (D-3506)")
        self.arcos[i] = arco = arco_montado(self.todas[i][1])
        self.trechos[i] = self.de[i]
        self.de[i] = [self.na_tangente(i, a, fora) for a, fora in ((arco.a0, -1.0), (arco.a1, 1.0))]

    def na_tangente(self, i: str, a: float, fora: float):
        """O pedaço reto que toca o arco no ângulo `a` e dali vai para dentro da peça."""
        return self._como_antes_do_espelho(i, _na_tangente(self.todas[i][1], self.arcos[i], self.trechos[i][0], a, fora))

    def no_ponto(self, i: str, p) -> None:
        """AS.4q: o perfil curvo que recebe a chapa de nó entra como o pedaço reto na tangente do arco em frente a `p`, até as pontas dele."""
        self.de[i] = [em_frente(self.todas[i][1], self.de[i][0], p)]

    def ao_lado(self, i: str, ponto):
        """MET.34d: o pedaço reto que toca o arco no lugar dele mais perto de `ponto`, para os dois lados; None além das pontas dele."""
        arco = self.arcos[i]
        d = np.asarray(ponto, float) - np.array(arco.centro)
        a = math.atan2(float(d @ np.array(arco.x)), float(d @ np.array(arco.n)))
        if not arco.a0 - 0.05 / arco.raio <= a <= arco.a1 + 0.05 / arco.raio:
            return None
        q = self.na_tangente(i, a, -1.0)
        return replace(q, s0=-q.s1)

    def pontas(self, i: str) -> list[tuple]:
        """[(prisma, ponta, direção para fora)] da peça; do pedaço de um arco, só a ponta de verdade."""
        if i in self.arcos:
            return [(q, q.origem, n) for q, (_p, n) in zip(self.de[i], (_pontas(self.de[i][0])[0], _pontas(self.de[i][1])[1]))]
        return [(q, p, n) for q in self.de[i] for p, n in _pontas(q)]


def _na_tangente(b, arco, q, a: float, fora: float):
    from estructo.geometria.solidos_metalicos import eixos_no_arco
    L = min(2.0, arco.comprimento, arco.raio / 2)
    return replace(q, origem=np.array(arco.ponto(a)), R=np.column_stack(eixos_no_arco(b, arco, a)), s0=0.0 if fora < 0 else -L,
                   s1=0.0 if fora > 0 else L, n0=None, n1=None)


def na_ponta(b, q, ponta: int, s: float = MEIO_DA_PONTA):
    """AS.4r: a ponta 0 ou 1 do perfil curvo `b`, de que `q` é um trecho, como o pedaço reto na tangente a `s` m dela, onde a peça cobre a chapa: ali o eixo
    reto e a curva quase não se afastam."""
    from estructo.modelo.barras_metalicas import arco_montado
    arco = arco_montado(b)
    s = min(s, arco.comprimento / 2)
    p = _na_tangente(b, arco, q, arco.a1 - s / arco.raio if ponta else arco.a0 + s / arco.raio, 1.0 if ponta else -1.0)
    return replace(p, s1=s) if ponta else replace(p, s0=-s)


def em_frente(b, q, p):
    """AS.4q: o prisma `q`, um trecho do perfil curvo `b`, como o pedaço reto que toca em frente a `p` o círculo dele, e as pontas do perfil, que o nó pode
    passar um pouco."""
    from estructo.geometria.solidos_metalicos import eixos_no_arco
    from estructo.modelo.barras_metalicas import arco_montado
    arco = arco_montado(b)
    d = np.array(p, float) - arco.centro
    a = math.atan2(float(d @ np.array(arco.x)), float(d @ np.array(arco.n)))
    s = (a - arco.a0) * arco.raio
    return replace(q, origem=np.array(arco.ponto(a)), R=np.column_stack(eixos_no_arco(b, arco, a)), s0=-s, s1=arco.comprimento - s, n0=None, n1=None)


_EIXOS_DO_ESPELHO = {"invertidas": 0, "trocadas": 1, "viradas": 2}          # campo da ligação → coluna de R
# as que têm lado, posição ou altura contados nos eixos da peça; a chapa de nó tem o seu jeito, em `_no`, e o suporte lê a figura no edifício
_LEEM_O_EIXO = {"invertidas": (*lm.DE_EMENDA, lm.ENRIJECEDORES, lm.TAMPA, lm.MONTADA),
                "viradas": (*lm.DE_PONTA, lm.DUAS, *lm.DE_EMENDA, lm.ENCONTRO, lm.ENRIJECEDORES, lm.TRAVEJAMENTO, lm.BASE),
                "trocadas": (*lm.DE_PONTA, lm.DUAS, *lm.DE_EMENDA, lm.ENRIJECEDORES, lm.REFORCO, lm.BASE)}


def _igual_dos_dois_lados(q, sinal) -> bool:
    return all((round(u * sinal[1], 6) + 0.0, round(v * sinal[2], 6) + 0.0) in cantos for s in (q.secao, q.secao1)
               for cantos in ({(round(u, 6) + 0.0, round(v, 6) + 0.0) for u, v in s},) for u, v in s)


def _ao_contrario(q, eixo: int):
    """O mesmo sólido, com um dos eixos da peça medido para o outro lado. A largura e a altura, só na seção igual nas duas metades: a outra não
    tem reflexo, e o lado dela é o que se vê."""
    sinal = np.array([-1.0 if k == eixo else 1.0 for k in range(3)])
    n0, n1 = (tuple(float(a * b) for a, b in zip(n, sinal)) if n else n for n in (q.n0, q.n1))
    if eixo == 0:
        return replace(q, R=q.R * sinal, s0=-q.s1, s1=-q.s0, n0=n1, n1=n0, **({"secao": q.secao1, "secao1": q.secao} if q.secao1 else {}))
    if not _igual_dos_dois_lados(q, sinal):
        return q
    # de trás para a frente: o contorno continua no mesmo sentido, de que se tira o lado de fora das faces
    secao, vazio, secao1 = (tuple((u * sinal[1], v * sinal[2]) for u, v in reversed(s)) for s in (q.secao, q.vazio, q.secao1))
    return replace(q, R=q.R * sinal, secao=secao, vazio=vazio, secao1=secao1, n0=n0, n1=n1)


def _raio(nome: str) -> float:
    from estructo.aco.fabricacao import _raio as raio
    return raio(nome)


def _d(v: dict) -> tuple[float, float]:
    from estructo.aco.fabricacao import PARAFUSOS
    return PARAFUSOS[v["diametro"]][:2]


def _borda(d: float) -> float:
    return max(_acima(2 * d), _acima(lg.borda_minima(d)))


def _secao_mm(q) -> list:
    return [(1000 * a, 1000 * b) for a, b in q.secao]


def _alma(q) -> tuple[float, float]:
    """mm: as duas faces da alma na largura do perfil."""
    ys = [1000 * (a[0] + (b[0] - a[0]) * (-a[1]) / (b[1] - a[1])) for a, b in zip(q.secao, (*q.secao[1:], q.secao[0])) if a[1] * b[1] < 0]
    return min(ys), max(ys)


def _pontas(q):
    """(ponta, direção para fora) no começo e no fim."""
    a = q.R[:, 0]
    return (q.origem + q.s0 * a, -a), (q.origem + q.s1 * a, a)


def _faces_em(q, s: float) -> tuple[float, float]:
    """m: (v de baixo, v de cima) da seção do prisma na abscissa `s`; na altura variável, na reta de cada mesa."""
    a, b = (min(v for _u, v in q.secao), max(v for _u, v in q.secao))
    if not q.secao1:
        return a, b
    t = (s - q.s0) / (q.s1 - q.s0)
    c, d = min(v for _u, v in q.secao1), max(v for _u, v in q.secao1)
    return a + (c - a) * t, b + (d - b) * t


def _meio_em(q, s: float) -> np.ndarray:
    """O ponto no meio da altura da seção em `s`: na altura variável ele se afasta da reta do prisma."""
    return q.origem + s * q.R[:, 0] + (sum(_faces_em(q, s)) / 2 if q.secao1 else 0.0) * q.R[:, 2]


def _com_altura(nome: str, h: float) -> pf.Perfil:
    """O perfil de altura variável como o de altura constante `h` (mm) que ele é naquele lugar."""
    p = pf.perfil(nome)
    return replace(p, h=h, alturas=()) if p.alturas else p


def _apoio_no_lugar(q, ponto, meia: float):
    """O apoio de altura variável como um prisma de altura constante: em `ponto`, com cada mesa onde ela mais entra em `meia` metros para cada lado."""
    if not q.secao1:
        return q
    s = float(q.local(ponto)[0])
    faixas = [_faces_em(q, min(q.s1, max(q.s0, x))) for x in (s - meia, s, s + meia)]
    baixo, cima = max(a for a, _b in faixas), min(b for _a, b in faixas)
    meio = (baixo + cima) / 2
    return replace(q, secao=tuple((u, v + meio) for u, v in pf.contorno(_com_altura(q.nome, 1000 * (cima - baixo)))), secao1=())


@dataclass
class _Encontro:
    """A ponta de um perfil na face de um apoio. X sai do apoio para dentro do perfil, Y é a largura do perfil, Z sobe com a altura dele."""
    q: object                    # o prisma do perfil
    w: object                    # o do apoio
    o: np.ndarray                # onde o eixo do perfil encontra a face
    X: np.ndarray
    Y: np.ndarray
    Z: np.ndarray
    tan: float
    cos: float
    fim: np.ndarray              # a ponta da peça inteira: o corte vai até ela, porque a viga pode seguir do outro lado do apoio
    em_pe: bool                  # o apoio corre na direção de Z (pilar); se não, na de Y (viga)
    h: float = 0.0               # mm: na altura variável, a altura da viga no plano da face, com `o` no meio dela, e
    mesas: tuple[float, float] = ()          # quanto a mesa de baixo e a de cima sobem por metro
    eixo: tuple[float, float] = ()           # (mm na face, quanto sobe por metro) da linha do meio das seções, em que a barra se corta
    apoio: object = None         # o prisma do apoio inteiro, quando `w` é o de altura constante que faz as vezes dele

    def p(self, x, y, z) -> np.ndarray:
        return self.o + (x * self.X + y * self.Y + z * self.Z) / 1000.0

    def desce(self, x: float) -> float:
        """mm, quanto o meio da altura sobe a `x` da face."""
        return x * (sum(self.mesas) / 2 if self.mesas else self.tan)

    def faces(self, x: float) -> tuple[float, float]:
        """mm: (baixo, cima) da viga de altura variável a `x` da face."""
        return -self.h / 2 + x * self.mesas[0], self.h / 2 + x * self.mesas[1]

    @property
    def segue(self) -> float:
        """Quanto a linha dos furos da chapa simples sobe por metro: a barra; na altura variável, a mais nivelada entre as mesas e o meio da altura (D-3694)."""
        return min((*self.mesas, sum(self.mesas) / 2), key=abs) if self.mesas else self.tan

    def perfil(self, x: float = 0.0) -> pf.Perfil:
        """O da viga, com a altura que ela tem a `x` da face, medida no esquadro dela."""
        if not self.mesas:
            return pf.perfil(self.q.nome)
        baixo, cima = self.faces(x)
        return _com_altura(self.q.nome, (cima - baixo) * self.cos)

    def secao(self, x: float = 0.0) -> list:
        """mm, o contorno da viga a `x` da face, com o meio na origem."""
        return [(1000 * a, 1000 * b) for a, b in pf.contorno(self.perfil(x))] if self.mesas else _secao_mm(self.q)

    def no_eixo(self, x: float) -> np.ndarray:
        return self.p(x, 0.0, self.eixo[0] + x * self.eixo[1] if self.eixo else self.desce(x))

    def corte(self, x: float) -> tuple[np.ndarray, np.ndarray]:
        """Do plano do corte até depois da ponta; a peça que acaba antes dele é a que se estica (MET.28c)."""
        a, fora = self.no_eixo(x), -(self.X + self.tan * self.Z)
        return a, self.fim if float((self.fim - a) @ fora) > 0.0 else a + 0.005 * _uni(fora)


TORTA = "fora do esquadro"


def _um_encontro(obra: _Obra, viga: str, apoio: str, q, ponta, fora, ler: bool) -> _Encontro | str | None:
    """Uma ponta na face do apoio: `TORTA` se chega fora do esquadro, None se não chega."""
    dentro = min(1.0, (q.s1 - q.s0) / 2)
    if q.secao1:
        ponta = _meio_em(q, float(q.local(ponta)[0]))
    p, longe = ponta - dentro * fora, ponta + ALEM * fora
    lo, hi = np.minimum(p, longe) - 0.001, np.maximum(p, longe) + 0.001
    batidas = [(ts[0][0], w) for w in obra.de[apoio] if (w.caixa[0] <= hi).all() and (w.caixa[1] >= lo).all() and (ts := [t for t in w.trechos(p, fora) if t[1] > 1e-6])]
    batidas = [b for b in batidas if -1e-6 <= b[0] <= dentro + ALEM]
    if not batidas:
        return None
    t, w = min(batidas, key=lambda b: b[0])
    face = p + t * fora
    n = _normal(w, face, fora)
    cos = float(-n @ fora)
    y = q.R[:, 1]
    if cos < 0.5 or abs(float(n @ y)) > ESQUADRO:
        return TORTA
    Z = _uni(np.cross(n, y))
    lado = 1.0 if Z @ q.R[:, 2] > 0 else -1.0
    Z, Y = Z * lado, _uni(y - (y @ n) * n)
    em_pe = abs(float(w.R[:, 0] @ Z)) >= abs(float(w.R[:, 0] @ Y))
    tan = float(-fora @ Z) / cos
    e = _Encontro(q, w, face, n, Y, Z, tan, cos, ponta + 0.005 * fora, em_pe)
    if q.secao1:
        _abrir(e)
    if w.secao1:
        if not ler and _extensao(_apoio_no_lugar(w, e.o, 0.0), e, e.X)[1] <= 1.0:
            raise LigacaoInvalida(f"{obra.nome(viga)} chega à mesa de {obra.nome(apoio)}, que tem altura variável: ligue com o joelho de pórtico")
        p = e.perfil()
        e.apoio, e.w = w, _apoio_no_lugar(w, e.o, (p.h / cos if em_pe else p.b) / 2000)
    return e


def _na_curva(obra: _Obra, viga: str, apoio: str, e: _Encontro, fim, sentido: float, ler: bool) -> _Encontro | str | None:
    """AS.4f: o encontro pela tangente no ponto em que o arco chega à face, e não na ponta da linha, que fica no eixo do apoio."""
    from estructo.geometria.solidos_metalicos import no_plano
    arco = obra.arcos[viga]
    for _ in range(3):                                           # a face pode ser curva, a do tubo redondo
        q = obra.na_tangente(viga, no_plano(arco, e.o, e.X), sentido)
        e = _um_encontro(obra, viga, apoio, q, q.origem, sentido * q.R[:, 0], ler)
        if not isinstance(e, _Encontro):
            return e
    e.fim = fim
    return e


def _encontros(obra: _Obra, viga: str, apoio: str, ler: bool = False) -> list[_Encontro]:
    """Cada ponta da viga (em cada repetição do pavimento) que chega à face do apoio. `ler`: só para saber onde ela chega, também na mesa inclinada."""
    saida, torta = [], False
    for q, ponta, fora in obra.pontas(viga):
        if q.s1 - q.s0 < TOCO:
            continue
        e = _um_encontro(obra, viga, apoio, q, ponta, fora, ler)
        if isinstance(e, _Encontro) and viga in obra.arcos:
            e = _na_curva(obra, viga, apoio, e, ponta + 0.005 * fora, 1.0 if fora @ q.R[:, 0] > 0 else -1.0, ler)
        if isinstance(e, _Encontro):
            saida.append(e)
        torta = torta or e == TORTA
    if not saida:
        raise LigacaoInvalida(f"{obra.nome(viga)} chega fora do esquadro a {obra.nome(apoio)}" if torta else
                              f"nenhuma ponta de {obra.nome(viga)} chega a {obra.nome(apoio)}")
    return sorted(saida, key=lambda e: (round(float(e.o[2]), 3), *np.round(e.o[:2], 3).tolist()))


def _abrir(e: _Encontro) -> None:
    """Onde as duas mesas da viga de altura variável furam o plano da face, e a inclinação de cada uma."""
    q, a, v, retas = e.q, e.q.R[:, 0], e.q.R[:, 2], []
    for t in (0.0, 1.0, 0.5):
        p, r = (q.origem + s * a + (b + t * (c - b)) * v for s in (q.s0, q.s1) for b, c in (_faces_em(q, s),))
        d = r - p
        corte = p + float((e.o - p) @ e.X) / float(d @ e.X) * d
        retas.append((1000 * float((corte - e.o) @ e.Z), float(d @ e.Z) / float(d @ e.X)))
    baixo, cima = sorted(retas[:2])
    meio = (baixo[0] + cima[0]) / 2
    e.o = e.o + meio / 1000 * e.Z
    e.h, e.mesas, e.eixo = cima[0] - baixo[0], (baixo[1], cima[1]), (retas[2][0] - meio, retas[2][1])


def _normal(w, ponto, fora) -> np.ndarray:
    """A normal, para fora do apoio, da face em que o ponto está."""
    if pf.perfil(w.nome).forma == "TC":
        a = w.R[:, 0]
        return _uni(-(fora - (fora @ a) * a))
    _s, u, v = w.local(ponto)
    melhor = (1e9, None)
    for a, b in zip(w.secao, (*w.secao[1:], w.secao[0])):
        d = (b[0] - a[0], b[1] - a[1])
        L = math.hypot(*d)
        k = min(1.0, max(0.0, ((u - a[0]) * d[0] + (v - a[1]) * d[1]) / L ** 2))
        longe = math.hypot(u - a[0] - k * d[0], v - a[1] - k * d[1])
        n = (d[1] / L) * w.R[:, 1] - (d[0] / L) * w.R[:, 2]              # contorno anti-horário
        if longe < melhor[0] - 1e-6 or longe < melhor[0] + 1e-6 and n @ fora < melhor[1] @ fora:
            melhor = (longe, n)
    return _uni(melhor[1])


def _extensao(q, e: _Encontro, eixo) -> tuple[float, float]:
    """mm: do ponto do encontro, a faixa da seção do apoio numa direção, no plano que corta o apoio ali (o inclinado sai mais alto, MET.28c)."""
    a, n = q.R[:, 0], e.Z if e.em_pe else e.Y
    xs = []
    for u, v in q.secao:
        p = q.origem - e.o + u * q.R[:, 1] + v * q.R[:, 2]
        xs.append(1000 * float((p - float(p @ n) / float(a @ n) * a) @ eixo))
    return min(xs), max(xs)


def _queda(e: _Encontro) -> tuple[float, float]:
    """(tangente, cosseno) da inclinação da viga de apoio, na largura da que chega (D-3420)."""
    a = e.w.R[:, 0]
    t = abs(float(a @ e.Z) / float(a @ e.Y)) if not e.em_pe else 0.0
    return (t, 1.0 / math.hypot(1.0, t)) if t > 1e-6 else (0.0, 1.0)


def _numero(k: int) -> str:
    return "" if k == 0 else f"-{k + 1}"


# --- a chapa de topo ----------------------------------------------------------------------------------------------------
def _placa_de_topo(f: Feito, v: dict, q, cos: float = 1.0, cabe: float = math.inf, estreita: float = math.inf, raio_do_apoio: float = 0.0,
                   alma_do_apoio: float = 0.0, recortes=(0.0, 0.0), livre=(-math.inf, math.inf), altura: float = 0.0) -> tuple[list, list]:
    """(contorno, furos) da chapa no topo do perfil, em mm: na largura dele e na altura, do eixo. `cabe`: a largura entre as mesas do apoio;
    `estreita`: a mesa do apoio, que limita a furação. `recortes`: o que se tira do perfil em cima e embaixo; `livre`: onde a chapa pode estar;
    `altura`: a do perfil variável na chapa, no esquadro dele."""
    from shapely.geometry import Point, Polygon
    p = _com_altura(q.nome, altura)
    d, furo = _d(v)
    minima, tubo = lg.borda_minima(d), p.forma in pf.FECHADAS
    h, tf = p.h / cos, p.tf / cos
    folgada = _acima(2 * max(minima, 1.5 * d)) if tubo else 15.0
    # no lado recortado a chapa acaba com a alma; no outro, antes da mesa do apoio
    tira = [r / cos for r in recortes]
    f.auto.update({c: _abaixo(min(-r, cabe_ali - h / 2)) if r else max(0.0, min(folgada, _abaixo(cabe_ali - h / 2))) if math.isfinite(cabe_ali) else folgada
                   for c, r, cabe_ali in (("sobra_cima", tira[0], livre[1]), ("sobra_baixo", tira[1], -livre[0]))})
    cima, baixo = (v[c] if v[c] is not None else f.auto[c] for c in ("sobra_cima", "sobra_baixo"))
    alto, fundo = h / 2 + cima, -h / 2 - baixo
    tw = p.b if tubo else p.tw
    borda = _borda(d)
    # colunas
    quatro = v["colunas"] == "4"
    passo = v["passo_colunas"] or _acima(3 * d)
    centro = sum(_alma(q)) / 2 if p.forma == "U" else 0.0        # no U a chapa e os furos se centram na alma, não na seção
    largura = v["largura"] or min(_acima(max(p.b + 2 * abs(centro), p.tw + 2 * d + 2 * borda + 20)), _abaixo(cabe) if math.isfinite(cabe) else cabe)
    if tubo:
        gabarito = max(_abaixo(p.b - 2 * minima), _acima(3 * d))
    else:
        cresce = quatro and v["largura"] is None             # a chapa se alarga para as duas colunas de fora
        limite = min(cabe if cresce else largura, estreita)
        maior = _abaixo(limite - 2 * minima - (2 * passo if quatro else 0.0)) if math.isfinite(limite) else math.inf
        gabarito = min(maior, max(100.0, 5.0 * round((p.tw + 4.5 * d) / 5.0)))
        livre = max(tw, alma_do_apoio) + 2 * max(_raio(q.nome), raio_do_apoio) + 1.25 * d
        if v["gabarito"] is None and gabarito < livre and v["largura"] is None and not quatro:
            raise LigacaoInvalida(f"não cabem dois parafusos de {v['diametro']} lado a lado: use um diâmetro menor")
    gabarito = v["gabarito"] or gabarito
    if quatro and v["largura"] is None:
        largura = max(largura, _acima(gabarito + 2 * passo + 2 * minima))
    f.auto.update(largura=largura, gabarito=gabarito, passo_colunas=passo)
    if largura > cabe + 0.5:
        raise LigacaoInvalida(f"a chapa de {largura:.0f} mm não cabe entre as mesas do apoio, a {cabe:.0f} mm uma da outra")
    # linhas
    por_fora = [s >= 2 * minima for s in (cima, baixo)]
    de_cima, de_baixo = min(h / 2 - tf, alto) - borda, max(-h / 2 + tf, fundo) + borda          # a chapa mais baixa que o perfil também limita
    interno, no_meio = de_cima - de_baixo, (de_cima + de_baixo) / 2
    if v["passos"] or v["borda"] is not None:
        n = v["linhas"] or (len(v["passos"].split(";")) + 1 if ";" in v["passos"] else max(2, 1 + math.ceil((alto - fundo - 2 * (v["borda"] or borda)) / 150.0)))
        if v["passos"]:
            vaos = lm.passos(v["passos"], n - 1)
            topo = alto - v["borda"] if v["borda"] is not None else (alto + fundo) / 2 + sum(vaos) / 2
        else:
            topo = alto - v["borda"]
            vaos = [(alto - fundo - 2 * v["borda"]) / (n - 1)] * (n - 1) if n > 1 else []
        zs = [topo - sum(vaos[:k]) for k in range(n)]
    else:
        fora = [alto - z for z in _linhas_na_sobra(cima, d)] + [fundo + z for z in _linhas_na_sobra(baixo, d)]
        if tubo:
            if not all(por_fora):
                raise LigacaoInvalida("no tubo os parafusos ficam fora da seção: deixe sobra em cima e embaixo")
            n_dentro = 0
        elif v["linhas"]:
            n_dentro = v["linhas"] - len(fora)
        else:
            n_dentro = max(1, math.ceil(interno / 150.0 - 1e-9)) + 1
        if n_dentro < 0 or n_dentro == 0 and len(fora) < 2 or n_dentro and interno < 0 or n_dentro > 1 and interno / (n_dentro - 1) < 2.7 * d - 0.5:
            raise LigacaoInvalida(f"as linhas de parafusos de {v['diametro']} não cabem na altura do perfil")
        vao = _abaixo(interno / (n_dentro - 1)) if n_dentro > 1 else 0.0
        zs = sorted([*fora, *(no_meio + (k - (n_dentro - 1) / 2) * vao for k in range(n_dentro))], reverse=True)
    f.auto.update(linhas=len(zs), borda=alto - max(zs))
    if len(zs) > 1:
        f.auto["passos"] = "; ".join(f"{a - b:.0f}" for a, b in zip(zs, zs[1:]))
    ys = [gabarito / 2, *([gabarito / 2 + passo] if quatro else [])]
    furos = [(centro + lado * y, z, furo) for z in zs for y in ys for lado in (-1, 1)]
    if centro and abs(centro) + largura / 2 > cabe / 2 + 0.5:
        raise LigacaoInvalida("a chapa, centrada na alma do U, não cabe entre as mesas do apoio")
    # fora do eixo do apoio, cada lado se confere: a mesa dele acaba de um lado e a alma com o raio fica do outro
    if centro and any(abs(y) > estreita / 2 - minima + 0.5 or alma_do_apoio and abs(y) < alma_do_apoio / 2 + raio_do_apoio + 0.625 * d
                      for y, _z, _d0 in furos):
        raise LigacaoInvalida("os parafusos, centrados na alma do U, caem fora da mesa do pilar ou em cima da alma dele: use um perfil I ou "
                              "ligue o U com chapa simples na alma")
    contorno = _retangulo(centro - largura / 2, centro + largura / 2, fundo, alto, v["chanfro"])
    secao = Polygon(_secao_recortada(q, p, cos, recortes))
    if any(secao.distance(Point(y, z)) < 0.75 * d for y, z, _d0 in furos):
        raise LigacaoInvalida("há parafuso em cima do perfil: mude o espaçamento, o gabarito ou a sobra")
    _conferir_furos(f, contorno, furos, d)
    return contorno, furos


def _raio_de_fora(w) -> float:
    """mm, o do canto do tubo ou do caixão."""
    return 1000 * pf.raios(w)[1]


def _placa_soldada(f: Feito, v: dict, q, cos: float, face: float, altura: float) -> tuple[list, list]:
    """(contorno, nenhum furo) da chapa soldada no apoio, em mm, como em `_placa_de_topo`: passa do perfil o que os filetes pedem. `face`: a largura plana do apoio (MET.25q)."""
    p = _com_altura(q.nome, altura)
    centro = sum(_alma(q)) / 2 if p.forma == "U" else 0.0
    sobra = max(15.0, _acima((v["perna"] or 0.0) + 5.0))
    no_apoio = max(v["perna_apoio"] or 0.0, 8.0)             # o filete dos lados da chapa cabe na face
    largura = v["largura"] or max(min(_acima(p.b + 2 * abs(centro) + 2 * sobra), _abaixo(face - 2 * abs(centro) - 2 * no_apoio) if math.isfinite(face) else face), 30.0)
    f.auto.update(largura=largura, sobra_cima=sobra, sobra_baixo=sobra)
    if largura + 2 * abs(centro) > face + 0.5:
        raise LigacaoInvalida(f"a chapa de {largura:.0f} mm não cabe na face do apoio, que tem {face:.0f} mm")
    if largura / 2 < p.b / 2 + abs(centro) - 0.5:
        f.avisar(f"A chapa, de {largura:.0f} mm, não cobre o perfil, de {p.b:.0f} mm: as pontas das mesas ficam sem solda.")
    cima, baixo = (v[c] if v[c] is not None else sobra for c in ("sobra_cima", "sobra_baixo"))
    return _retangulo(centro - largura / 2, centro + largura / 2, -p.h / cos / 2 - baixo, p.h / cos / 2 + cima, v["chanfro"]), []


def _secao_recortada(q, p, cos: float, recortes=(0.0, 0.0)) -> list:
    """mm: o contorno do perfil `p`, o do prisma `q` na altura que ele tem na chapa de topo, sem as mesas recortadas."""
    pontos = [(a, b / cos) for a, b in ([(1000 * c, 1000 * g) for c, g in pf.contorno(p)] if q.secao1 else _secao_mm(q))]
    if not any(recortes):
        return pontos
    from shapely.geometry import Polygon, box
    h = p.h / 2
    resto = Polygon(pontos).intersection(box(-1e4, (-h + recortes[1]) / cos, 1e4, (h - recortes[0]) / cos))
    # no Ue pode sobrar um pedaço solto do enrijecedor da mesa: vale a parte da alma
    return list(max((p for p in getattr(resto, "geoms", [resto]) if p.geom_type == "Polygon"), key=lambda p: p.area).exterior.coords)[:-1]


def _linhas_na_sobra(sobra: float, d: float) -> list[float]:
    """mm da borda da chapa às linhas de parafusos para fora da mesa: uma no meio e, com lugar para 3 d entre elas, mais (D-3840)."""
    if sobra < 2 * lg.borda_minima(d):
        return []
    borda = _borda(d)
    n = 1 + max(0, math.floor((sobra - 2 * borda) / _acima(3 * d) + 1e-9))
    return [sobra / 2] if n == 1 else [borda + k * (sobra - 2 * borda) / (n - 1) for k in range(n)]


def _conferir_furos(f: Feito, contorno, furos, d: float, minima: float | None = None) -> None:
    """Furo fora da chapa não passa; perto demais da borda ou de outro, avisa (NBR 8800, 6.3.9 e 6.3.11)."""
    from shapely.geometry import Point, Polygon
    chapa = Polygon(contorno)
    borda = chapa.exterior
    minima = lg.borda_minima(d) if minima is None else minima
    for k, (x, y, furo) in enumerate(furos):
        p = Point(x, y)
        if not chapa.contains(p) or borda.distance(p) < furo / 2 + 2.0:
            raise LigacaoInvalida("há furo fora da chapa ou na borda dela: aumente a chapa ou diminua o espaçamento")
        if borda.distance(p) < minima - 0.5:
            f.avisar(f"Furo a {borda.distance(p):.0f} mm da borda; a mínima da NBR 8800 é {minima:.0f} mm.")
        for g in furos[:k]:
            longe = math.dist((x, y), g[:2])
            if longe < furo:
                raise LigacaoInvalida("há furos um em cima do outro: aumente o espaçamento")
            if longe < 2.7 * d - 0.5:
                f.avisar(f"Furos a {longe:.0f} mm um do outro; o mínimo da NBR 8800 é {2.7 * d:.0f} mm.")


def _topo(obra: _Obra, v: dict, f: Feito) -> None:
    viga, apoio = obra.x.pecas[:2]
    for k, e in enumerate(_encontros(obra, viga, apoio)):
        s, w, p = _numero(k), pf.perfil(e.w.nome), e.perfil()
        y0, y1 = _extensao(e.w, e, e.Y)
        x1 = _extensao(e.w, e, e.X)[1]
        na_alma = x1 > 1.0                                    # a face do apoio fica atrás das mesas dele
        cabe = math.inf
        if na_alma and e.em_pe:
            cabe = y1 - y0 - 2 * (w.tf + _raio(e.w.nome))
        t, z, soldada = v["espessura"], e.desce(v["espessura"]), v["uniao"] == lm.SOLDADA
        if soldada:                                           # o recorte escolhido para a parafusada some do painel e não vale aqui
            v = {**v, "recorte_cima": None, "recorte_baixo": None}
        cima, baixo, ate, raio = _recortes(f, v, e, p, w, x1 if na_alma else 0.0, t)
        if viga in obra.arcos and cima + baixo > 0:
            raise LigacaoInvalida(f"{obra.nome(viga)}: as mesas do apoio pedem recorte no perfil curvo, que ainda não existe (D-3506)")
        if (cima or baixo) and p.forma not in ("I", "U", "Ue"):
            raise LigacaoInvalida("as mesas da viga de apoio impedem a chapa de topo, e só se recorta o perfil com alma (I, U ou Ue)")
        if min(cima - f.auto["recorte_cima"], baixo - f.auto["recorte_baixo"]) < -FOLGA_DO_RECORTE:
            raise LigacaoInvalida("as mesas da viga batem nas da viga de apoio: aumente o recorte")
        if (f.auto["recorte_cima"] or f.auto["recorte_baixo"]) and ate < x1 - 0.5:
            raise LigacaoInvalida(f"o recorte acaba antes da ponta da mesa da viga de apoio, a {x1:.0f} mm da alma: aumente o comprimento dele")
        estreita = pf.mesa_do_lado(w, float(e.X @ e.w.R[:, 2]))[0] if e.em_pe and not na_alma and w.forma != "TC" else math.inf
        if e.em_pe and not na_alma and w.forma in ("U", "Ue") and abs(float(e.X @ e.w.R[:, 1])) > 0.5:
            estreita = y1 - y0 - 2 * (w.tf + _raio(e.w.nome))                     # pelas costas do U: os parafusos na parte reta da alma
        if soldada and w.forma == "TC":
            raise LigacaoInvalida("a chapa plana só encosta no tubo circular numa linha: use uma chapa de nó")
        if soldada and (cima or baixo):
            raise LigacaoInvalida("as mesas da viga de apoio impedem a chapa soldada na alma dela: use a parafusada, que recorta o perfil, ou a chapa simples")
        redondo = 2 * _raio_de_fora(w) if soldada and w.forma in pf.FECHADAS else 0.0          # a parte plana da face do tubo
        face = min(cabe, y1 - y0 - redondo) if e.em_pe else math.inf                          # na viga de apoio, a face segue ao longo dela
        contra_mesa = w.forma == "I" and e.em_pe and not na_alma
        z0, z1 = _extensao(e.w, e, e.Z)
        tan, cos = _queda(e)
        canto = (w.tf + _raio(e.w.nome) if na_alma else redondo / 2) / cos

        def livre(meia: float) -> tuple[float, float]:
            """Onde a chapa de meia largura `meia` cabe na alma da viga de apoio, que inclinada entra mais nos cantos dela."""
            return (-math.inf, math.inf) if e.em_pe else (z0 + canto + tan * meia - z, z1 - canto - tan * meia - z)

        meia = p.b / 2
        for _vez in range(2 if tan else 1):
            contorno, furos = _placa_soldada(f, v, e.q, e.cos, face, e.perfil(t).h) if soldada else \
                _placa_de_topo(f, v, e.q, e.cos, cabe, estreita, _raio(e.w.nome) if contra_mesa else 0.0, w.tw if contra_mesa else 0.0, (cima, baixo), livre(meia), e.perfil(t).h)
            meia = max(abs(c[0]) for c in contorno)
        if not soldada and na_alma and abs(e.tan) < 1e-9 and (outros := _filas_da_outra(obra, f, v, e, t, z, contorno, furos)):
            contorno, furos = _placa_de_topo(f, {**v, **outros}, e.q, e.cos, cabe, estreita, 0.0, 0.0, (cima, baixo), livre(meia), e.perfil(t).h)
        if e.tan and not soldada:
            z += _acerto(obra, f, [e.p(t, y, z + c) for y, c, _o in furos], e)
        zs = [c[1] for c in contorno]
        if max(zs) > livre(meia)[1] + 0.5 or min(zs) < livre(meia)[0] - 0.5:
            raise LigacaoInvalida("a chapa de topo não cabe entre as mesas da viga de apoio: diminua a sobra ou use a chapa simples na alma")
        f.chapa(f"CH{s}", e.p(t / 2, 0.0, z), e.Y, e.Z, contorno, t, v["aco"], ())
        if v["reforcar"] and not soldada:
            _reforcar_a_alma(f, v, e, viga, s, (cima, baixo, ate), (min(zs) + z, max(zs) + z))
        if soldada or not v["reforcar"] or not (cima and baixo):         # sem as duas mesas, quem se solda na chapa são as do reforço
            f.soldar(f"S{s}", viga, [f"CH{s}"], v)
        if soldada:
            f.soldar(f"SA{s}", apoio, [f"CH{s}"], {**v, "perna": v["perna_apoio"]}, uniao=v["onde"], lados=ps.CONTORNO)
        else:
            lugares = [e.p(t, y, z + c) for y, c, _o in furos]
            faltam = _a_furar(obra, f, lugares, e.X, _d(v)[1])
            f.parafusar(f"PF{s}", faltam, -e.X, v)
            if na_alma:
                _conferir_a_outra(obra, f, f.chapas[f"CH{s}"], lugares, faltam, e.X, _d(v)[0])
        if w.forma in pf.FECHADAS and not soldada:
            f.avisar("Parafuso em perfil fechado: confira o acesso para apertar a porca.")
        f.cortar(viga, *e.corte(t), -e.X)
        _recortar(f, viga, e, t, cima, baixo, ate, raio)
        if e.em_pe and v["enrijecer"] and w.forma == "I" and (not na_alma or v["atras"]):
            # onde cada conta os põe: no banzo curvo, na altura em que as mesas chegam à chapa (D-4064); na viga reta, à face do pilar (D-4376)
            _enrijecer_o_apoio(obra, f, v, e, p, w, apoio, s, t * e.tan if getattr(obra.todas[viga][1], "flecha", 0.0) else 0.0, na_alma)
        if f.vista is None:
            f.vista = Vista(contorno, furos, [_secao_recortada(e.q, e.perfil(t), e.cos, (cima, baixo))], "Chapa de topo, vista da viga")


def _reforcar_a_alma(f: Feito, v: dict, e: _Encontro, viga: str, s: str, recorte: tuple[float, float, float], chapa: tuple[float, float]) -> None:
    """Uma chapa de cada lado da alma, da chapa de topo até além do recorte, como na calculadora (D-4048)."""
    from estructo.aco import ligacao_viga_inclinada as vi
    from estructo.aco.ligacao_tipos import faixa_do_reforco, ponta_do_reforco
    (cima, baixo, ate), p, t = recorte, e.perfil(), v["t_reforco"]
    if p.forma != "I" or not (cima or baixo):
        raise LigacaoInvalida("as chapas de reforço são para a alma de um perfil I com a mesa recortada")
    tan = 0.0 if e.mesas or abs(e.tan) < 1e-6 else e.tan
    if abs(tan) > vi.limite() + 1e-9:
        raise LigacaoInvalida(f"as chapas de reforço da alma vão até {vi.GRAUS:.0f}° de inclinação da viga")
    x0, x1 = v["espessura"], ponta_do_reforco(v["espessura"], ate, v["reforco_comprimento"])
    faces = [e.faces(x) if e.mesas else (-p.h / 2, p.h / 2) for x in (x0, x1)]
    fundo, topo = max(q[0] for q in faces), min(q[1] for q in faces)
    (_, ts), (_, ti) = pf.mesas_do_i(p)
    raio = _raio(e.q.nome)
    if tan:
        chapa = [vi.nivel(z, x0, tan) for z in chapa]        # os níveis passam a ser no esquadro da viga
    z0, z1 = faixa_do_reforco(fundo + (baixo or ti + raio), topo - (cima or ts + raio), *chapa, v["perna_reforco"])
    if z1 - z0 < 40:
        raise LigacaoInvalida("a chapa de reforço ficaria com menos de 40 mm de altura na alma que sobra do recorte")
    contorno = _retangulo(x0, x1, z0, z1)
    if tan:
        contorno = vi.contorno_do_reforco(x0, tan, z0, z1, vi.fins(p.h, tan, cima, baixo, ate), v["reforco_comprimento"])
    a, b = _alma(e.q)
    nomes = [f"RA1{s}", f"RA2{s}"]
    for nome, y in zip(nomes, (a - t / 2, b + t / 2)):
        f.chapa(nome, e.p(0.0, y, 0.0), e.X, e.Z, contorno, t, v["aco"])
    solda = {**v, "solda": ps.FILETE, "perna": v["perna_reforco"]}
    f.soldar(f"SR{s}", viga, nomes, solda, lados=ps.CONTORNO)
    f.soldar(f"ST{s}", f"CH{s}", nomes, solda, lados=ps.UM_LADO)


def _outros_parafusos(obra: _Obra, f: Feito, direcao, lugares, sem=()) -> list:
    """Os das outras ligações, nesta direção, em volta dos `lugares`."""
    meus = {*obra.x.criadas.values(), *sem}
    return [p for g in (*obra.perto(True, lugares, 0.21), *f.parafusos.values()) if g.id not in meus and abs(np.array(g.direcao) @ direcao) > 0.999 for p in g.lugares]


def _acerto(obra: _Obra, f: Feito, lugares, e: _Encontro) -> float:
    """mm a subir a chapa da viga inclinada que segue do outro lado da alma, para os mesmos parafusos prenderem as duas (D-3420)."""
    outros = np.array(_outros_parafusos(obra, f, e.X, lugares), float).reshape(-1, 3)
    d = [(outros - p) @ np.column_stack([e.X, e.Y, e.Z]) * 1000 for p in lugares]
    perto = [q[(np.abs(q[:, 0]) < 120) & (np.abs(q[:, 1]) < 2) & (np.abs(q[:, 2]) < ACERTO)] for q in d]
    if not perto or any(len(q) != 1 for q in perto):
        return 0.0
    sobe = [float(q[0, 2]) for q in perto]
    return sobe[0] if max(sobe) - min(sobe) < 0.5 else 0.0


def _que_cedem(obra: _Obra) -> set[str]:
    """As peças desta ligação e das lançadas depois dela, que se refazem em seguida e se acertam por ela."""
    todas = obra.e.ligacoes_metalicas
    k = next((k for k, x in enumerate(todas) if x.id == obra.x.id), len(todas))
    return {i for x in (obra.x, *todas[k:]) for i in x.criadas.values()}


def _chapas_da_outra(obra: _Obra, direcao, meio) -> list:
    """As chapas das ligações já lançadas que encostam na mesma alma, do outro lado dela: paralelas, a menos de 12 cm de `meio`. A cantoneira não entra."""
    cedem, d = _que_cedem(obra), np.asarray(direcao, float)
    return [c for c in obra.e.chapas_metalicas if c.id not in cedem and not c.perfil and abs(np.array(c.normal) @ d) > 0.999
            and abs(float((np.array(c.origem) - meio) @ d)) < 0.12]


def _pega(chapa, lugar, folga: float) -> bool:
    """Se a porca do parafuso em `lugar`, de raio `folga` (mm), encosta na chapa."""
    from shapely.geometry import Point, Polygon
    return Polygon(chapa.contorno).distance(Point(*chapa.no_plano(lugar)[:2])) < folga / 1000.0


def _sem_furo_na_outra(obra: _Obra, f: Feito, minha, lugares, faltam, direcao, d: float) -> tuple[list, list]:
    """(os parafusos desta que saem na chapa do outro lado, os de lá que saem nesta), sem furo para eles."""
    chapas = _chapas_da_outra(obra, direcao, np.mean(lugares, axis=0))
    if not chapas:
        return [], []
    eixo, folga = np.asarray(direcao, float), 0.866 * d
    comum = lambda o: any(np.linalg.norm(np.cross(np.subtract(o, p), eixo)) < 0.002 for p in lugares)  # noqa: E731
    dela = [o for o in _outros_parafusos(obra, f, direcao, [minha.ponto(*q) for q in minha.contorno], _que_cedem(obra)) if abs(float(np.subtract(o, minha.origem) @ eixo)) < 0.12 and _pega(minha, o, folga) and not comum(o)]
    return [p for p in faltam if any(_pega(c, p, folga) for c in chapas)], dela


def _conferir_a_outra(obra: _Obra, f: Feito, minha, lugares, faltam, direcao, d: float) -> None:
    """Onde as chapas dos dois lados da alma se cobrem, as filas têm de ser as mesmas; fora dali, cada uma tem as suas (D-4200)."""
    daqui, dela = _sem_furo_na_outra(obra, f, minha, lugares, faltam, direcao, d)
    if n := len(daqui) + len(dela):
        f.avisar(f"{n} {'parafuso sai' if n == 1 else 'parafusos saem'} na chapa do outro lado da alma, sem furo: onde as duas chapas se cobrem, use as mesmas filas. "
                 f"{BAIXA_PRIMEIRO}")


def _filas_da_outra(obra: _Obra, f: Feito, v: dict, e: _Encontro, t: float, z: float, contorno, furos) -> dict:
    """Com as filas no automático, as da chapa que já está do outro lado da alma, onde as duas se cobrem, e as próprias no resto (D-4200): os parâmetros que as
    dão, ou nada quando as usuais já servem ou não há como."""
    from estructo.aco import ligacao_tipos as lt
    if v["linhas"] or v["passos"] or v["borda"] is not None or v["colunas"] != "2":
        return {}
    lugares = [e.p(t, y, z + c) for y, c, _o in furos]
    d, minha = _d(v)[0], ps.ChapaMetalica(origem=_t(e.p(t / 2, 0.0, z)), u=_t(e.Y), v=_t(e.Z), contorno=[(a / 1000, b / 1000) for a, b in contorno])
    cedem = _que_cedem(obra)
    ja = [o for o in _outros_parafusos(obra, f, e.X, lugares, cedem) if abs(minha.no_plano(o)[2]) < 0.12]
    faltam = [p for p in lugares if not any(np.linalg.norm(np.cross(np.subtract(o, p), e.X)) < 0.002 for o in ja)]
    if not any(_sem_furo_na_outra(obra, f, minha, lugares, faltam, e.X, d)):
        return {}
    na_minha = lambda p: [1000 * c for c in minha.no_plano(p)[:2]]  # noqa: E731
    chapas = _chapas_da_outra(obra, e.X, np.mean(lugares, axis=0))
    outros = {(round(y, 1), round(c, 1)) for g in obra.e.parafusos_metalicos if g.id not in cedem and g.diametro == v["diametro"]
              and abs(np.array(g.direcao) @ e.X) > 0.999 for p in g.lugares if abs(minha.no_plano(p)[2]) < 0.12 and any(_pega(c, p, 1.0) for c in chapas)
              for y, c in [na_minha(p)]}
    ys = sorted({y for y, _c in outros})
    if len(ys) != 2 or abs(ys[0] + ys[1]) > 1.0 or v["gabarito"] is not None and abs(v["gabarito"] - ys[1] + ys[0]) > 1.0:
        return {}
    h, borda = e.perfil(t), _borda(d)
    alto, fundo = max(c[1] for c in contorno), min(c[1] for c in contorno)
    de, ate = max(-h.h / 2 + h.tf, fundo) + borda, min(h.h / 2 - h.tf, alto) - borda
    comuns = sorted({c for _y, c in outros if de - 0.5 <= c <= ate + 0.5})
    cobre = [na_minha(c.ponto(*q))[1] for c in chapas for q in c.contorno]
    livre, passo, zs = lt.da_porca_a_chapa(d), _acima(3 * d), list(comuns)
    for sinal, c in ((-1, min([ate, min(cobre) - livre, *(q - passo for q in comuns[:1])])), (1, max([de, max(cobre) + livre, *(q + passo for q in comuns[-1:])]))):
        cabe = c - de if sinal < 0 else ate - c
        if cabe >= -0.5:                                     # do lado livre, as filas a no máximo 150 mm umas das outras
            n = math.ceil(max(cabe, 0.0) / 150.0 - 1e-9)
            zs += [c + sinal * cabe * k / n for k in range(n + 1)] if n and cabe / n >= 2.7 * d else [c]
    zs = sorted({round(c, 1) for c in zs}, reverse=True)
    if len(zs) < 2:
        return {}
    largura = max(f.auto["largura"], _acima(ys[1] - ys[0] + 2 * lg.borda_minima(d)))
    return {"linhas": len(zs), "borda": alto - zs[0], "passos": "; ".join(f"{a - b:.1f}" for a, b in zip(zs, zs[1:])), "gabarito": ys[1] - ys[0],
            "largura": v["largura"] or largura}


def _a_furar(obra: _Obra, f: Feito, lugares, direcao, furo: float, cantoneira: bool = False) -> list:
    """Os `lugares` em que outra ligação ainda não pôs parafuso: na alma entre duas vigas, o que é comum às duas chapas é um só. Recusa o furo que bate
    num dela."""
    d = [float(c) for c in direcao]

    def na_linha(p, o) -> bool:
        w = [a - b for a, b in zip(p, o)]
        s = sum(a * b for a, b in zip(w, d))
        return abs(s) < 0.12 and math.dist(w, [s * c for c in d]) < 0.002
    outros = _outros_parafusos(obra, f, direcao, lugares)
    faltam = [p for p in lugares if not any(abs(p[2] - o[2]) < 0.15 and na_linha(p, o) for o in outros)]
    for p in faltam:
        for o in outros:
            w = np.subtract(p, o)
            ao_longo = float(w @ np.array(d))
            if abs(ao_longo) < 0.12 and 1000 * np.linalg.norm(w - ao_longo * np.array(d)) < furo:
                raise LigacaoInvalida("os furos batem nos da ligação do outro lado da alma: use a mesma furação e a mesma altura nas duas" +
                                     ("" if cantoneira else f". {BAIXA_PRIMEIRO}"))
    if len(faltam) < len(lugares) or not cantoneira:
        return faltam
    meio = np.mean(lugares, axis=0)
    if any(math.dist(o, meio) < 0.20 and abs(float((np.array(o) - meio) @ np.array(d))) < 0.12 for o in outros):
        f.avisar("A ligação do outro lado da alma tem os parafusos noutra posição: use a mesma furação nas duas.")
    return faltam


def _enrijecer_o_apoio(obra, f: Feito, v: dict, e: _Encontro, p, w, apoio: str, s: str, z: float, atras: bool = False, niveis: dict | None = None) -> None:
    """Um par na altura de cada mesa da viga, da alma às pontas das mesas do pilar. `z`: mm que eles sobem com a viga, da face do apoio à chapa.
    `atras`: só a chapa do outro lado da alma, na viga que chega a ela. `niveis`: mm, a altura das duas mesas no pilar, quando uma delas é a da mísula."""
    from estructo.aco.fabricacao import CHAPAS_COMERCIAIS, entre_as_mesas, niveis_das_mesas
    t = v["t_enrijecedor"] or next((c for c in CHAPAS_COMERCIAIS if c >= p.tf - 0.4), CHAPAS_COMERCIAIS[-1])
    f.auto["t_enrijecedor"] = t
    a, u, h = e.w.R[:, 0], e.w.R[:, 1], e.w.R[:, 2]
    largura, livre, real = math.floor((min(b for b, _t in pf.mesas_do_i(w)) - w.tw) / 2), entre_as_mesas(w), e.apoio
    minhas = set(obra.x.criadas.values())
    # a mesa da mísula rasa também corre de través, mas não enrijece
    minhas |= {i for y in obra.e.ligacoes_metalicas for n, i in y.criadas.items() if n.startswith("MM")}
    da_mesa = e.p(0.0, 0.0, 0.0)
    da_mesa = da_mesa + ((e.w.origem - da_mesa) @ u) * u + ((e.w.origem - da_mesa) @ h) * h                 # no eixo do pilar
    alto = max([p.h / e.cos, *(abs(x) for x in (niveis or {}).values())])                                   # com mísula, o nível dela passa da altura da viga
    perto = obra.perto(False, [da_mesa], ((1.0 if real is None else 1.5) * w.h + alto) / 1000.0)            # na altura variável, o meio da seção se afasta do eixo
    outras = [c for c in (*perto, *(c for n, c in f.chapas.items() if not n.startswith("MM"))) if c.id not in minhas and abs(np.array(c.normal) @ a) > 0.99]
    feitas = []
    for nome, nivel in zip("CB", niveis_das_mesas(p)):
        ponto = e.p(0.0, 0.0, (niveis or {}).get(nome, z + nivel / e.cos))
        sa = float((ponto - e.w.origem) @ a)
        topo = max(x.s1 for x in obra.de[apoio]) if a[2] > 0 else math.inf
        sa = min(sa, topo - t / 2000)
        meio = e.w.origem + sa * a
        if real is not None:                                 # AS.4j: cada par na altura que o pilar tem ali, na mesa que mais entra
            faixas = [_faces_em(real, x) for x in (sa - t / 2000, sa + t / 2000)]
            baixo, cima = max(x for x, _y in faixas), min(y for _x, y in faixas)
            meio, meia = meio + (baixo + cima) / 2 * h, math.floor(1000 * (cima - baixo) - 2 * w.tf) / 2
            livre = -meia, meia
        if ja := [c for c in outras if abs((np.array(c.origem) - meio) @ a) < 0.040 and np.linalg.norm(np.array(c.origem) - meio) < w.h / 1000]:
            longe = min(1000 * abs(float((np.array(c.origem) - meio) @ a)) for c in ja)
            if atras and longe > min(t, *(c.espessura for c in ja)) / 2:
                f.avisar(f"O enrijecedor que já existe atrás da alma está a {longe:.0f} mm da altura da mesa da viga, e não conta para ela.")
            continue                                     # já há o da viga do outro lado, à mesma altura
        for letra, lado in (("1", 1.0), ("2", -1.0)):
            if atras and lado * float(u @ e.X) > 0:
                continue
            c = v["chanfro_enrijecedor"]
            f.chapa(f"EN{nome}{letra}{s}", meio + lado * w.tw / 2000 * u, lado * u, h, _retangulo(0.0, largura, *livre, c, (0, 3)), t, v["aco"])
            feitas.append(f"EN{nome}{letra}{s}")
    if feitas:
        f.soldar(f"SE{s}", apoio, feitas, {**v, "solda": ps.FILETE, "perna": v["perna_enrijecedor"]}, lados=ps.CONTORNO)


# --- a viga soldada ---------------------------------------------------------------------------------------------------------
def na_curva(e: _Encontro, p, w, folga: float, peca: str, f: Feito) -> None:
    """O perfil `p` até o tubo redondo `w`, com a ponta na curva dele. O corte reto da ligação fica na geratriz mais comprida (MET.34b)."""
    x, Y, Z = e.q.R.T
    fora = -x if x @ e.X > 0 else x
    secao = bl.adensada(pf.contorno(p), p.forma)
    o, eixo, raio = e.w.origem, e.w.R[:, 0], (w.b / 2 + folga) / 1000
    bl.na_largura(p, Y, fora, (o, eixo, raio))
    andam = bl.recuos(p, secao, e.o, Y, Z, fora, (o, eixo, raio))
    ponto = e.o + float(andam.max()) * fora
    f.cortar(peca, ponto, e.fim if (e.fim - ponto) @ fora > 0.005 else ponto + 0.01 * fora, fora)
    f.bocas.append((peca, _t(ponto), _t(o + float((ponto - o) @ eixo) * eixo), _t(eixo), round(raio, 9)))
    curva = [_t(e.o + a * Y + b * Z + s * fora) for (a, b), s in zip(secao, andam)]
    f.linhas += list(zip(curva, [*curva[1:], curva[0]]))


def _corte_da_viga_soldada(obra: _Obra, e: _Encontro, p, w, viga: str, f: Feito) -> None:
    """Rente à face do pilar ou, no tubo redondo, na curva dele (MET.25s)."""
    if w.forma == "TC":
        try:
            if p.forma not in bl.QUE_CHEGAM or e.mesas or viga in obra.arcos:
                raise bl.ForaDoTubo("o recorte na curva é da viga reta de altura constante")
            return na_curva(e, p, w, 0.0, viga, f)
        except bl.ForaDoTubo as erro:
            f.avisar(f"A ponta de {obra.nome(viga)} sai plana, sem o recorte na curva do tubo: {erro}.")
    f.cortar(viga, *e.corte(0.0), -e.X)


def _viga_soldada(obra: _Obra, v: dict, f: Feito) -> None:
    """A viga cortada na face do pilar e soldada nele em todo o contorno (MET.29)."""
    viga, apoio = obra.x.pecas[:2]
    for k, e in enumerate(_encontros(obra, viga, apoio)):
        p, w = e.perfil(), pf.perfil(e.w.nome)
        na_alma = _extensao(e.w, e, e.X)[1] > 1.0
        if not e.em_pe:
            raise LigacaoInvalida("a viga soldada pede um pilar; em outra viga, use a chapa simples na alma")
        y0, y1 = _extensao(e.w, e, e.Y)
        if na_alma and p.b > y1 - y0 - 2 * (w.tf + _raio(e.w.nome)) + 0.5:
            raise LigacaoInvalida("a viga não cabe entre as mesas do pilar")
        _corte_da_viga_soldada(obra, e, p, w, viga, f)
        cabe = y1 - y0 - 2 * (w.tf + _raio(e.w.nome)) if na_alma else math.inf
        niveis, frente = _misulas_na_viga(obra, v, f, e, viga, apoio, _numero(k), cabe)
        if v["enrijecer"] and w.forma == "I" and (not na_alma or v["atras"]):
            _enrijecer_o_apoio(obra, f, v, e, p, w, apoio, _numero(k), 0.0, na_alma, niveis)
        elif na_alma and niveis and w.forma == "I" and v["enrijecer"]:
            f.avisar("A alma do pilar recebe a força das mesas de través: ponha os enrijecedores atrás dela ou confira a flexão na aba «Soldas».")
        if f.vista is None:
            f.vista = Vista([(a, b / e.cos) for a, b in e.secao()], [], frente, "Viga soldada, vista da viga", inteira=bool(frente))
    f.soldar("S", apoio, [viga], v, uniao=v["onde"])


NARIZ = 20.0                     # mm, a altura da alma da mísula onde ela acaba, antes da ponta da mesa: a do joelho (`aco.ligacao_portico`)


def _misulas_na_viga(obra: _Obra, v: dict, f: Feito, e: _Encontro, viga: str, apoio: str, s: str, cabe: float) -> tuple[dict, list]:
    """A mísula de chapas da viga soldada, na mesa ou na alma do pilar (MET.25n): ({mesa «C» ou «B»: a altura da mesa dela no pilar, mm}, os contornos de frente).
    `cabe`: mm, a largura livre entre as mesas do pilar. A mesa acaba onde a primeira quina dela encosta ou, em bisel, rente à face do pilar."""
    from estructo.aco.fabricacao import CHAPAS_COMERCIAIS
    lados = {lm.MISULA_EMBAIXO: (-1,), lm.MISULA_EM_CIMA: (1,), lm.MISULA_DOIS: (-1, 1)}.get(v["misula"], ())
    if not lados:
        return {}, []
    p = e.perfil()
    if p.forma != "I":
        raise LigacaoInvalida("a mísula é de viga de perfil I ou H")
    comercial = lambda t: next((c for c in CHAPAS_COMERCIAIS if c >= t - 0.4), CHAPAS_COMERCIAIS[-1])  # noqa: E731
    f.auto["misula_h"] = h = v["misula_h"] or _abaixo(p.h)
    f.auto["misula_l"] = comp = v["misula_l"] or 3 * h
    f.auto["misula_b"] = b = v["misula_b"] or min(p.b, _abaixo(cabe) if cabe < math.inf else p.b)
    f.auto["misula_tf"] = tf = v["misula_tf"] or comercial(p.tf)
    f.auto["misula_tw"] = tw = v["misula_tw"] or comercial(max(p.tw, 6.3))
    if b > cabe + 0.5:
        raise LigacaoInvalida(f"a mesa da mísula, de {b:.0f} mm, não cabe entre as mesas do pilar: sobram {cabe:.0f} mm")
    if h < tf + 3 * NARIZ or comp < h:
        raise LigacaoInvalida("a mísula é baixa demais" if h < tf + 3 * NARIZ else "a mísula é curta demais para a altura dela: o comprimento tem de ser pelo menos a altura")
    livre = 1000 * max(q.s1 - q.s0 for q in obra.de[viga])
    if comp > livre:
        raise LigacaoInvalida("a mísula é mais comprida que a viga")
    niveis, frente = {}, []
    for k in lados:
        def face(x: float, k=k) -> float:                    # mm, a de fora da mesa da viga a `x` do pilar
            return e.faces(x)[k > 0] if e.mesas else e.tan * x + k * p.h / 2 / e.cos
        ponta, fim = np.array([comp, face(comp)]), 1 - NARIZ / h
        canto = np.array([0.0, face(0.0) + k * h])
        for _ in range(5):                                   # do fundo da mesa ao meio dela, na vertical
            d = _uni(ponta - canto)
            canto[1] = face(0.0) + k * (h - tf / 2 / abs(d[0]))
        d = _uni(ponta - canto)
        n = np.array([-d[1], d[0]]) * k                      # da mesa da mísula, para longe da viga
        if abs(d[1]) > math.sin(math.radians(45.0)):
            raise LigacaoInvalida("a mesa da mísula passa de 45° com a perpendicular ao pilar: aumente o comprimento dela")
        meio, na_viga = canto + fim * (ponta - canto), np.array([fim * comp, face(fim * comp)])
        alma = [np.array([0.0, face(0.0)]), na_viga, meio - tf / 2 * n, canto - np.array([0.0, k * tf / 2 / abs(d[0])])]
        da_viga = _uni(np.array([comp, face(comp) - face(0.0)]))
        seno = abs(float(d[0] * da_viga[1] - d[1] * da_viga[0]))
        if seno > math.sin(math.radians(45.0)):
            raise LigacaoInvalida("a mesa da mísula passa de 45° com a viga: aumente o comprimento dela")
        if seno < 0.05:
            raise LigacaoInvalida("a mísula é comprida demais para a altura dela")
        tangente = abs(d[1] / d[0])
        em_bisel = v["misula_bisel"] and math.degrees(math.atan(tangente)) > 1.0
        L = float(np.linalg.norm(ponta - canto))
        de, ate = 0.0 if em_bisel else tf / 2 * tangente, L - tf / 2 * float(d @ da_viga) / seno
        for x, z in (canto - np.array([0.0, k * tf]), canto + np.array([0.0, k * tf])):
            if not any(-1e-4 <= float(q.local(e.p(x, 0.0, z))[0]) - q.s0 and float(q.local(e.p(x, 0.0, z))[0]) - q.s1 <= 1e-4 for q in obra.de[apoio]):
                raise LigacaoInvalida(f"o pilar acaba antes da mesa da mísula {'de cima' if k > 0 else 'de baixo'}")
        qual = "" if len(lados) == 1 or k < 0 else "2"
        ma, mm = f"MA1{qual}{s}", f"MM1{qual}{s}"
        contorno = [tuple(q) for q in (alma if k > 0 else alma[::-1])]
        f.chapa(ma, e.o, e.X, e.Z, contorno, tw, v["aco"])
        u = d[0] * e.X + d[1] * e.Z
        origem = e.p(*(canto[0], 0.0, canto[1]))
        chapa = [(de, -b / 2), (ate, -b / 2), (ate, b / 2), (de, b / 2)]
        biseis = []
        if em_bisel:
            # o lado do pilar é o último; o sinal é o da normal da chapa, u × v
            biseis = [(3, round(math.degrees(math.atan(float(e.X @ np.cross(u, e.Y)) / float(e.X @ u))), 6))]
        f.chapa(mm, origem, u, e.Y, chapa, tf, v["aco"], biseis=biseis)
        solda = {**v, "perna": v["perna_misula"]}
        f.soldar(f"SV{qual}{s}", viga, [ma, mm], solda, lados=ps.DOIS_LADOS)
        f.soldar(f"SM{qual}{s}", mm, [ma], solda, lados=ps.DOIS_LADOS)
        f.soldar(f"SP{qual}{s}", apoio, [ma, mm], solda, uniao=v["onde"], lados=ps.DOIS_LADOS)
        niveis["C" if k > 0 else "B"] = float(canto[1])
        z0, z1 = sorted((face(0.0), float(alma[3][1])))
        frente += [_retangulo(-tw / 2, tw / 2, z0, z1), _retangulo(-b / 2, b / 2, *sorted((float(alma[3][1]), face(0.0) + k * h)))]
    return niveis, frente


# --- a chapa simples ----------------------------------------------------------------------------------------------------
def _recortes_na_viga(e: _Encontro, p, w) -> tuple[float, float]:
    """mm a tirar em cima e embaixo da viga para passar as mesas da que apoia, de 5 em 5 mm, com a folga."""
    if w.forma in pf.FECHADAS:
        return 0.0, 0.0
    z0, z1 = _extensao(e.w, e, e.Z)
    tan, cos = _queda(e)
    z0, z1, tf = z0 + tan * p.b / 2, z1 - tan * p.b / 2, w.tf / cos          # onde a mesa do apoio inclinado entra mais na largura da viga
    meia = p.h / 2 / e.cos
    if e.mesas:                                              # a mesa que se abre alcança mais longe no fim do recorte
        fim = _extensao(e.w, e, e.X)[1] + FOLGA_DO_RECORTE
        fundo, alto = min(e.faces(x)[0] for x in (0.0, fim)), max(e.faces(x)[1] for x in (0.0, fim))
    else:
        anda = e.tan * max(0.0, _extensao(e.w, e, e.X)[1])                   # a viga inclinada sobe ou desce até passar as mesas do apoio
        alto, fundo = meia + max(anda, 0.0), -meia + min(anda, 0.0)
    cima = _acima(alto - (z1 - tf) + FOLGA_DO_RECORTE) if alto > z1 - tf - FOLGA_DO_RECORTE and fundo < z1 else 0.0
    baixo = _acima(z0 + tf - fundo + FOLGA_DO_RECORTE) if fundo < z0 + tf + FOLGA_DO_RECORTE and alto > z0 else 0.0
    if e.mesas:
        cima, baixo = (max(x, _acima(p.tf)) if x else 0.0 for x in (cima, baixo))
    if p.forma == "Ue":                                      # o enrijecedor sai inteiro com a mesa
        cima, baixo = (max(r, p.enrijecedor) if r else 0.0 for r in (cima, baixo))
    return cima, baixo


def _raio_do_recorte(v: dict, f: Feito, cortes, comprimento: float) -> float:
    """mm, do canto de dentro; o que não cabe entre a borda cortada da alma e a mesa se recusa."""
    if comprimento <= 0.5 or not any(q for q, _t in cortes):
        f.auto["recorte_raio"] = 0.0
        return 0.0
    f.auto["recorte_raio"] = cr.raio_que_cabe(cortes, comprimento)
    if v["recorte_raio"] is None:
        return f.auto["recorte_raio"]
    cabe = max(0.0, min(cr.limite(cortes), comprimento - cr.SOBRA_RETA))
    if v["recorte_raio"] > cabe + 1e-6:
        raise LigacaoInvalida(f"o raio de {v['recorte_raio']:.0f} mm não cabe no canto do recorte; o maior é {math.floor(cabe):.0f} mm")
    return v["recorte_raio"]


def _recortes(f: Feito, v: dict, e: _Encontro, p, w, aba: float, comeca: float) -> tuple[float, float, float, float]:
    """mm: o recorte de cima, o de baixo, até onde vão, da face do apoio, e o raio do canto. `aba`: o que as mesas do apoio avançam além dela;
    `comeca`: onde a viga começa."""
    cima, baixo = _recortes_na_viga(e, p, w) if aba and not e.em_pe else (0.0, 0.0)
    f.auto.update(recorte_cima=cima, recorte_baixo=baixo)
    cima = cima if v["recorte_cima"] is None else v["recorte_cima"]
    baixo = baixo if v["recorte_baixo"] is None else v["recorte_baixo"]
    if cima + baixo > p.h - 60:
        raise LigacaoInvalida("os recortes tiram quase toda a alma")
    f.auto["recorte_comprimento"] = aba + FOLGA_DO_RECORTE if cima or baixo else 0.0
    ate = f.auto["recorte_comprimento"] if v["recorte_comprimento"] is None else v["recorte_comprimento"]
    return cima, baixo, ate, _raio_do_recorte(v, f, ((cima, p.tf), (baixo, p.tf)), ate - comeca)


def _recortar(f: Feito, viga: str, e: _Encontro, comeca: float, cima: float, baixo: float, ate: float, raio: float) -> None:
    alta = pf.perfil(e.q.nome).h / 2                         # os níveis do recorte contam na maior altura do perfil; a mesa os leva à de cada seção
    for tira, v0, v1 in ((cima, alta - cima, alta), (baixo, -alta, -alta + baixo)):
        if tira and ate > comeca + 0.5:
            fim = _fim_na_altura(e, ate, cima if v0 > 0 else baixo, v0 > 0) if e.mesas else cr.fim_do_recorte(ate, e.tan, v0, v1)
            f.recortes.append((viga, _t(e.no_eixo(comeca)), _t(e.no_eixo(fim)), v0 / 1000, v1 / 1000, raio / 1000))


def _fim_na_altura(e: _Encontro, ate: float, tira: float, em_cima: bool) -> float:
    """`cr.fim_do_recorte` na altura variável: as quinas se contam da linha do meio, com a altura que a viga tem onde o recorte acaba, no esquadro da linha lançada (D-4372)."""
    fim = ate
    for _ in range(4):                                       # a altura muda com o fim, e o fim com a altura
        meia = float(np.diff(_faces_em(e.q, float(e.q.local(e.no_eixo(fim))[0])))[0]) * 500
        fim = cr.fim_do_recorte(ate, e.tan, *((meia - tira, meia) if em_cima else (-meia, -meia + tira)))
    return fim


def _linhas_na_alma(f: Feito, v: dict, meia: float, d: float, alto: float, fundo: float, nome: str, o_que: str,
                    k: float = 1.0, sobra: float = 0.0) -> tuple[list, float, float, float]:
    """(alturas dos furos de cima para baixo, meio, altura, borda) da peça parafusada na alma, na altura livre de `fundo` a `alto`.
    `meia`: do meio ao topo do perfil.

    `k`: na peça inclinada com a viga, as distâncias entre furos e a altura são na vertical; as bordas e o lugar na alma, perpendiculares à viga.
    `sobra`: o quanto a viga sobe ou desce da primeira à última coluna; as linhas de furos são horizontais, e a chapa inclinada cresce isso."""
    from estructo.aco.fabricacao import linhas_de_parafusos
    borda = v["borda"] if v["borda"] is not None else _borda(d)
    padrao = lm.passos(v["passos"], 1)[0] if v["passos"] and ";" not in v["passos"] and "*" not in v["passos"] else 75.0
    altura = v["altura"]
    if v["linhas"]:
        n = v["linhas"]
    elif ";" in v["passos"] or "*" in v["passos"]:
        n = next((i + 1 for i in range(1, 50) if _serve(v["passos"], i)), 2)
    else:
        n, cabem, b1 = linhas_de_parafusos(((altura - sobra) / k if altura else alto - fundo - sobra / k), padrao / k, borda, d)
        padrao = padrao if cabem == padrao / k else _abaixo(cabem * k)
        borda = b1 if v["borda"] is None else borda
        if not n:
            raise LigacaoInvalida(f"não cabe parafuso de {v['diametro']} na alma de {nome}")
    vaos = lm.passos(v["passos"], n - 1) if v["passos"] and n > 1 else [padrao] * (n - 1)
    if v["passos"] == "" and n > 1 and sum(vaos) + sobra + 2 * borda * k > (alto - fundo) * k + 0.5 and altura is None:
        vaos = [_abaixo(((alto - fundo - 2 * borda) * k - sobra) / (n - 1))] * (n - 1)
    if altura is None:
        altura = sum(vaos) + sobra + 2 * borda * k
    elif v["borda"] is None:
        borda = (altura - sobra - sum(vaos)) / 2 / k
    if altura > (alto - fundo) * k + 0.5:
        raise LigacaoInvalida(f"{o_que} de {altura:.0f} mm não cabe na altura livre da alma, de {(alto - fundo) * k:.0f} mm")
    meio = min(max(0.0, fundo * k + altura / 2), alto * k - altura / 2)
    f.auto["do_topo"] = meia - (meio + altura / 2) / k
    if v["do_topo"] is not None:
        meio = (meia - v["do_topo"]) * k - altura / 2
        if meio + altura / 2 > alto * k + 0.5 or meio - altura / 2 < fundo * k - 0.5:
            raise LigacaoInvalida(f"nesta posição {o_que} passa da parte reta da alma")
    zs = [meio + altura / 2 - borda * k - sum(vaos[:i]) for i in range(n)]
    f.auto.update(linhas=n, altura=altura, borda=borda)
    if n > 1:
        f.auto["passos"] = "; ".join(f"{x:.0f}" for x in vaos)
    return zs, meio, altura, borda


def _solda_na_parede(v: dict, f: Feito, w, t: float) -> dict:
    """No tubo, a perna que se deixa em branco é a que resiste à chapa: a NBR 16239, 6.1.5.6, não quer que a solda rompa antes dela (D-4392)."""
    from estructo.aco.materiais import aco as buscar_aco
    from estructo.aco.parede_do_tubo import perna_ductil
    if w.forma not in ("TR", "TC") or v["perna"] is not None or v.get("solda", ps.FILETE) != ps.FILETE:
        return v
    f.auto["perna"] = max(perna_ductil(t, buscar_aco(v["aco"]).fy, lg.fw_do_eletrodo(ps.ELETRODOS[0])), lg.perna_minima(min(t, w.tw)))
    return {**v, "perna": f.auto["perna"]}


def _simples(obra: _Obra, v: dict, f: Feito) -> None:
    viga, apoio = obra.x.pecas[:2]
    for i, e in enumerate(_encontros(obra, viga, apoio)):
        _uma_simples(obra, v, f, viga, apoio, e, _numero(i))


def _uma_simples(obra: _Obra, v: dict, f: Feito, viga: str, apoio: str, e: _Encontro, s: str) -> None:
    """A chapa simples de uma ponta. `s`: o que distingue as peças dela das outras pontas."""
    from estructo.geometria import ligacoes_reforcos as rf
    d, furo = _d(v)
    p, w = e.perfil(), pf.perfil(e.w.nome)
    if p.forma not in ("I", "T", "U", "Ue"):
        raise LigacaoInvalida(f"{obra.nome(viga)}: a chapa simples pede um perfil com alma (I, T, U ou Ue)")
    arco = obra.arcos.get(viga)
    if arco is not None and abs(float(np.cross(arco.x, arco.n) @ e.q.R[:, 1])) < 0.9998:
        raise LigacaoInvalida(f"{obra.nome(viga)}: a alma acompanha a curva, e a chapa simples pede alma plana. Use a chapa de topo (D-3506)")
    x1 = max(0.0, _extensao(e.w, e, e.X)[1])
    aba = x1 if x1 > 1.0 else 0.0
    # no pilar a viga para antes das mesas; na viga, as dela se recortam, menos com a chapa que vai de mesa a mesa (MET.38d)
    fora = aba if e.em_pe and not v["dentro"] or v["de_mesa_a_mesa"] else 0.0
    if e.em_pe and aba and v["dentro"] and p.b > np.ptp(_extensao(e.w, e, e.Y)) - 2 * (w.tf + _raio(e.w.nome)) + 0.5:
        raise LigacaoInvalida("a viga não cabe entre as mesas do pilar")
    cima, baixo, ate, raio = _recortes(f, v, e, p, w, 0.0 if v["de_mesa_a_mesa"] else aba, fora + v["folga"])
    if arco is not None and cima + baixo > 0:
        raise LigacaoInvalida(f"{obra.nome(viga)}: as mesas do apoio pedem recorte no perfil curvo, que ainda não existe (D-3506)")
    # as distâncias entre furos e a altura da chapa são na vertical; as bordas e o lugar na alma, perpendiculares à viga: `k` leva umas às outras
    sobe, k = (e.segue, 1.0 / e.cos) if v["inclinada"] else (0.0, 1.0)
    # no comprimento
    recuo = fora + v["folga"]
    bh, colunas = v["borda_h"] if v["borda_h"] is not None else _borda(d), v["colunas"]
    passo = v["passo_colunas"] or 75.0
    xs = [recuo + bh + j * passo for j in range(colunas)]
    largura = v["largura"] or xs[-1] + bh
    # linhas, na altura livre da alma
    kk = p.tf + _raio(e.q.nome)
    meia = (e.h if e.mesas and k == 1.0 else p.h) / 2    # na altura variável, medida na face, como na calculadora
    alto, fundo = meia - max(cima, kk), -meia + max(baixo, 0.0 if p.forma == "T" else kk)
    if e.mesas:                                          # a mais apertada na largura da chapa, contada da linha dos furos
        alto, fundo = alto + min(0.0, largura * (e.mesas[1] - e.segue)) / k, fundo + max(0.0, largura * (e.mesas[0] - e.segue)) / k
    zs, meio, altura, borda = _linhas_na_alma(f, v, meia, d, alto, fundo, obra.nome(viga), "a chapa", k, abs(sobe) * (xs[-1] - xs[0]))
    f.auto.update(borda_h=bh, passo_colunas=passo, largura=largura)
    if arco is not None and largura ** 2 / (2000.0 * arco.raio) > FLECHA_NA_CHAPA:
        raise LigacaoInvalida(f"{obra.nome(viga)}: o raio é pequeno demais para a chapa simples. Use a chapa de topo (D-3506)")
    contorno = [(x, z + x * sobe) for x, z in _retangulo(0.0, largura, meio - altura / 2, meio + altura / 2, v["chanfro"], (1, 2))]
    # as linhas são horizontais, como no Tekla: a borda de cima mede-se na coluna em que a da chapa está mais baixa (D-3822)
    acima = sobe * (xs[0] if sobe > 0 else xs[-1])
    furos = [(x, z + acima, furo) for x in xs for z in zs]
    desce = 0.0 if sobe else e.segue * (xs[0] + xs[-1]) / 2          # a chapa a prumo fica com os furos no meio da altura da viga
    if v["de_mesa_a_mesa"]:
        contorno = rf.de_mesa_a_mesa(v, e, w, aba, contorno, largura, meio, altura, desce)
    _conferir_furos(f, contorno, furos, d)
    if bh < lg.borda_minima(d) - 0.5:
        f.avisar(f"Furo a {bh:.0f} mm da ponta do perfil; a mínima da NBR 8800 é {lg.borda_minima(d):.0f} mm.")
    # as chapas encostam na alma; no perfil U, «de um lado» é pelas costas dele
    a, b = _alma(e.q)
    lados = {lm.UM_LADO: (1,), lm.OUTRO_LADO: (-1,), lm.DOIS_LADOS: (1, -1)}[v["lado"]]
    if p.forma not in ("I", "T"):
        lados = tuple(-x for x in lados)
    chapas, t = [], v["espessura"]
    for i, lado in enumerate(lados):
        y = b + t / 2 if lado > 0 else a - t / 2
        nome = f"CH{s}" if not i else f"CHB{s}"
        f.chapa(nome, e.p(0.0, y, desce), e.X, e.Z, contorno, t, v["aco"])
        chapas.append((nome, y, lado))
    f.soldar(f"S{s}", apoio, [c[0] for c in chapas], _solda_na_parede(v, f, w, t))
    rf.na_simples(obra, v, f, e, w, apoio, s, aba, [c[0] for c in chapas], meio, altura, desce)
    y, lado = max((c[1] for c in chapas)) if len(chapas) > 1 else chapas[0][1], 1 if len(chapas) > 1 else chapas[0][2]
    f.parafusar(f"PF{s}", [e.p(x, y + lado * t / 2, z + desce) for x, z, _o in furos], -lado * e.Y, v)
    f.cortar(viga, *e.corte(recuo), -e.X)
    _recortar(f, viga, e, recuo, cima, baixo, ate, raio)
    if f.vista is None:
        fim, h = largura + 60.0, meia
        perfil = [(recuo, -h + baixo), *([*cr.arco(ate, -h + baixo, 1, -1, raio), (ate, -h)] if baixo else []), (fim, -h), (fim, h),
                  *([(ate, h), *cr.arco(ate, h - cima, 1, 1, raio)[::-1]] if cima else []), (recuo, h - cima)]
        perfil = [(x, z * k + x * sobe) for x, z in perfil]
        z0, z1 = min(z for _x, z in perfil) - 30, max(z for _x, z in perfil) + 30
        f.vista = Vista(contorno, furos, [perfil, [(-40.0, z0), (0.0, z0), (0.0, z1), (-40.0, z1)]], "Chapa na alma, vista de lado", altura)


# --- as cantoneiras na alma -----------------------------------------------------------------------------------------------
def _perfil_das_cantoneiras(v: dict, p, d: float, na_viga: float, no_apoio: float) -> str:
    """A menor cantoneira em que os furos das duas abas têm a borda mínima, com 0,6 da espessura da alma e 1/4" pelo menos."""
    if v["perfil"] != lm.AUTOMATICO:
        return v["perfil"]
    aba, t = max(na_viga, no_apoio) + lg.borda_minima(d), max(0.6 * p.tw, 6.3)
    for nome in lm.CANTONEIRAS_DO_CATALOGO:
        q = pf.perfil(nome)
        if q.b >= aba - 0.05 and q.tw >= t:
            return nome
    raise LigacaoInvalida("nenhuma cantoneira do catálogo tem aba para estes furos: use um diâmetro menor")


def _cantoneiras(obra: _Obra, v: dict, f: Feito) -> None:
    """Uma ou duas cantoneiras de abas iguais, com uma aba na alma da viga e a outra no apoio, cada uma parafusada ou soldada (MET.28d)."""
    viga, apoio = obra.x.pecas[:2]
    d, furo = _d(v)
    na_viga, no_apoio = v["na_viga"] == lm.PARAFUSADA, v["no_apoio"] == lm.PARAFUSADA
    for k, e in enumerate(_encontros(obra, viga, apoio)):
        s, p, w = _numero(k), e.perfil(), pf.perfil(e.w.nome)
        if p.forma not in ("I", "U", "Ue"):
            raise LigacaoInvalida(f"{obra.nome(viga)}: as cantoneiras pedem um perfil com alma (I, U ou Ue)")
        if w.forma == "TC":
            raise LigacaoInvalida("a aba da cantoneira pede uma face plana no apoio, e ele é um tubo redondo")
        a, b = _alma(e.q)
        aba_do_apoio = max(0.0, _extensao(e.w, e, e.X)[1])
        aba_do_apoio = aba_do_apoio if aba_do_apoio > 1.0 else 0.0
        arco = obra.arcos.get(viga)
        if arco is not None and abs(float(np.cross(arco.x, arco.n) @ e.q.R[:, 1])) < 0.9998:
            raise LigacaoInvalida(f"{obra.nome(viga)}: a alma acompanha a curva, e as cantoneiras pedem alma plana. Use a chapa de topo (D-3506)")
        cima, baixo, ate, raio = _recortes(f, v, e, p, w, aba_do_apoio, v["folga"])
        if arco is not None and cima + baixo > 0:
            raise LigacaoInvalida(f"{obra.nome(viga)}: as mesas do apoio pedem recorte no perfil curvo, que ainda não existe (D-3506)")
        # a altura livre: a da alma da viga e, na viga de apoio, também a da alma dela
        kk = p.tf + _raio(e.q.nome)
        meia_viga = (e.h if e.mesas else p.h) / 2            # na altura variável, medida na face, como na calculadora
        alto, fundo = meia_viga - max(cima, kk), -meia_viga + max(baixo, kk)
        if not e.em_pe and aba_do_apoio:
            z0, z1 = _extensao(e.w, e, e.Z)
            tan, cos = _queda(e)
            menos = (w.tf + _raio(e.w.nome)) / cos + tan * ((b - a) / 2 + 100.0)
            alto, fundo = min(alto, z1 - menos), max(fundo, z0 + menos)
        # os furos, da quina de cada aba
        x = v["furo_na_viga"] if v["furo_na_viga"] is not None else v["folga"] + _borda(d)
        padrao = 2 * _acima((b - a) / 2 + max(x, max(0.6 * p.tw, 6.35) + 1.67 * d + 1.0))
        entre = v["entre_colunas"] if v["entre_colunas"] is not None else padrao
        y = entre / 2 - (b - a) / 2
        nome = _perfil_das_cantoneiras(v, p, d, x if na_viga else 0.0, y if no_apoio else 0.0)
        c = pf.perfil(nome)
        f.auto.update(furo_na_viga=x, entre_colunas=entre)
        if arco is not None and c.b ** 2 / (2000.0 * arco.raio) > FLECHA_NA_CHAPA:
            raise LigacaoInvalida(f"{obra.nome(viga)}: o raio é pequeno demais para as cantoneiras. Use a chapa de topo (D-3506)")
        minima = lg.borda_minima(d)
        for usa, onde, q in ((na_viga, "na viga", x), (no_apoio, "no apoio", y)):
            if usa and (q > c.b - minima + 0.5 or q < c.tw + d / 2):
                raise LigacaoInvalida(f"o furo {onde}, a {q:.0f} mm da quina, não cabe na aba de {c.b:.0f} mm da cantoneira")
            if usa and q < c.tw + 1.25 * d:
                f.avisar(f"O furo {onde} fica a {q - c.tw:.0f} mm da outra aba: confira o aperto do parafuso.")
        if na_viga and x - v["folga"] < minima - 0.5:
            f.avisar(f"Furo a {x - v['folga']:.0f} mm da ponta do perfil; a mínima da NBR 8800 é {minima:.0f} mm.")
        # a cantoneira fica a prumo, na altura do eixo da viga na face do apoio: da quina à ponta da aba, a viga inclinada sobe ou desce
        de_baixo, de_cima = e.mesas or (e.tan, e.tan)
        fundo, alto = fundo + max(0.0, de_baixo) * c.b, alto - max(0.0, -de_cima) * c.b
        zs, meio, altura, _b = _linhas_na_alma(f, v, meia_viga, d, alto, fundo, obra.nome(viga), "a cantoneira")
        contorno = _retangulo(-3 * d, c.b, meio - altura / 2, meio + altura / 2)              # a quina não é borda
        for usa, q in ((na_viga, x), (no_apoio, y)):
            _conferir_furos(f, contorno, [(q, z, furo) for z in zs if usa], d)
        # o lugar no apoio
        lados = {lm.UM_LADO: (1,), lm.OUTRO_LADO: (-1,), lm.DOIS_LADOS: (1, -1)}[v["lado"]]
        if p.forma != "I":
            lados = tuple(-q for q in lados)
        y0, y1 = _extensao(e.w, e, e.Y)
        if e.em_pe and w.mesas and not aba_do_apoio:         # a mesa em que ela encosta, que pode ser a estreita
            fora = (y1 - y0 - pf.mesa_do_lado(w, float(e.X @ e.w.R[:, 2]))[0]) / 2
            y0, y1 = y0 + fora, y1 - fora
        larga = [q for lado in lados for q in ((b, b + c.b) if lado > 0 else (a - c.b, a))]
        if e.em_pe and aba_do_apoio:
            livre = y0 + w.tf + _raio(e.w.nome) - 0.5, y1 - w.tf - _raio(e.w.nome) + 0.5
            us = [q[0] for q in _secao_mm(e.q)]
            if min(*us, *larga) < livre[0] or max(*us, *larga) > livre[1]:
                raise LigacaoInvalida("a viga com as cantoneiras não cabe entre as mesas do pilar")
        elif e.em_pe and no_apoio and (max(b + y if q > 0 else 0.0 for q in lados) > y1 - minima + 0.5 or
                                       min(a - y if q < 0 else 0.0 for q in lados) < y0 + minima - 0.5):
            raise LigacaoInvalida("os furos no apoio ficam perto demais da borda da mesa: use um diâmetro menor ou aproxime as colunas")
        elif e.em_pe and w.forma == "I" and no_apoio and entre / 2 < w.tw / 2 + _raio(e.w.nome) + 0.9 * d:
            f.avisar("Os parafusos no pilar ficam em cima do raio da alma dele: afaste as colunas.")
        sobe = _acerto(obra, f, [e.p(c.tw, (b if q > 0 else a) + q * y, z) for q in lados for z in zs], e) if e.tan and no_apoio else 0.0
        meia, secao = c.b / 2, [(1000 * q, 1000 * r) for q, r in pf.contorno(c)]
        feitas = []
        for i, lado in enumerate(lados):
            face = b if lado > 0 else a
            chave = f"{'CL' if not i else 'CLB'}{s}"
            f.chapa(chave, e.p(meia, face + lado * meia, meio + sobe), e.X, lado * e.Y, secao, altura, v["aco"], perfil=nome)
            feitas.append((chave, face, lado))
        if na_viga:
            _c, face, lado = feitas[0]
            f.parafusar(f"PF{s}", [e.p(x, face + lado * c.tw, z + sobe) for z in zs], -lado * e.Y, v)
        else:
            f.soldar(f"S{s}", viga, [q[0] for q in feitas], v)
        if no_apoio:
            lugares = [e.p(c.tw, face + lado * y, z + sobe) for _c, face, lado in feitas for z in zs]
            f.parafusar(f"PA{s}", _a_furar(obra, f, lugares, e.X, _d(v)[1], True), -e.X, v)
            if w.forma == "TR":
                f.avisar("Parafuso em perfil fechado: confira o acesso para apertar a porca.")
        else:                                                # com a viga já soldada, a outra aba só se solda na montagem
            f.soldar(f"SA{s}", apoio, [q[0] for q in feitas], v, uniao=ps.FABRICA if na_viga else ps.OBRA, lados=v["lados_no_apoio"])
        recuo = v["folga"]
        f.cortar(viga, *e.corte(recuo), -e.X)
        _recortar(f, viga, e, recuo, cima, baixo, ate, raio)
        f.auto["perfil"] = nome
        if f.vista is None:
            fim, h = c.b + 60.0, meia_viga
            perfil = [(recuo, -h + baixo), *([*cr.arco(ate, -h + baixo, 1, -1, raio), (ate, -h)] if baixo else []), (fim, -h), (fim, h),
                      *([(ate, h), *cr.arco(ate, h - cima, 1, 1, raio)[::-1]] if cima else []), (recuo, h - cima)]
            aba = _retangulo(0.0, c.b, meio - altura / 2, meio + altura / 2)
            f.vista = Vista(aba, [(x, z, furo) for z in zs] if na_viga else [],
                            [perfil, [(c.tw, meio - altura / 2), (c.tw, meio + altura / 2)], [(-40.0, -h - 30), (0.0, -h - 30), (0.0, h + 30), (-40.0, h + 30)]],
                            f"{nome}, vista de lado")


def _serve(texto: str, vaos: int) -> bool:
    try:
        lm.passos(texto, vaos)
    except LigacaoInvalida:
        return False
    return True


# --- as emendas ---------------------------------------------------------------------------------------------------------
@dataclass
class _Emenda:
    """X segue a primeira peça para dentro da segunda; Y e Z, a largura e a altura dela. A origem fica no meio da emenda."""
    a: object
    b: object
    o: np.ndarray
    X: np.ndarray
    Y: np.ndarray
    Z: np.ndarray

    def p(self, x, y, z) -> np.ndarray:
        return self.o + (x * self.X + y * self.Y + z * self.Z) / 1000.0

    def retas(self, q) -> tuple[tuple[float, float], tuple[float, float]]:
        """((z da mesa de baixo, z da de cima) em mm na emenda, quanto cada uma sobe por metro na direção X) da peça `q`."""
        s = float(q.local(self.o)[0])
        passo = 0.5 * (q.s1 - q.s0)
        pares = []
        for k in (0, 1):
            p, r = (q.origem + x * q.R[:, 0] + _faces_em(q, x)[k] * q.R[:, 2] - self.o for x in (s, s + passo))
            pares.append((1000 * float(p @ self.Z), float((r - p) @ self.Z) / float((r - p) @ self.X)))
        (a, ta), (b, tb) = sorted(pares)
        return (a, b), (ta, tb)

    @property
    def variavel(self) -> bool:
        return bool(self.a.secao1 or self.b.secao1)


def _emendas(obra: _Obra, v: dict, f: Feito) -> list[_Emenda]:
    ids = obra.x.pecas
    if len(ids) == 1:
        saida = []
        for trechos, inicio, eixo in _linhas(obra, ids[0]):
            s = _posicao(obra, ids[0], v, f, trechos, inicio, eixo)
            perto = [q for q in trechos if (q.origem + q.s0 * eixo - inicio) @ eixo < s - 0.02 and (q.origem + q.s1 * eixo - inicio) @ eixo > s + 0.02]
            vizinhos = [q for q in trechos if any(abs((ponta - inicio) @ eixo - s) <= 0.02 for ponta, _fora in _pontas(q))]
            if not perto and len(vizinhos) != 2:
                raise LigacaoInvalida("a emenda cai fora da peça ou dentro de um apoio")
            a, b = (perto[0], perto[0]) if perto else sorted(vizinhos, key=lambda q: float((q.origem + (q.s0 + q.s1) / 2 * eixo) @ eixo))
            o = inicio + s * eixo
            if a.secao1:
                o = _meio_em(a, float(a.local(o)[0]))
            saida.append(_Emenda(a, b, o, eixo, a.R[:, 1], a.R[:, 2]))
        return saida
    saida = []
    pontas = [{}, {}]
    for i, dos in zip(ids, pontas):
        for q, p, n in obra.pontas(i):
            dos.setdefault(id(q), (q, []))[1].append((p, n))
    for a, da_a in pontas[0].values():
        for b, da_b in pontas[1].values():
            (longe, pa, fora, pb) = min(((float(np.linalg.norm(p - q)), p, n, q) for p, n in da_a for q, _m in da_b), key=lambda t: t[0])
            if longe > (0.10 if not (a.secao1 or b.secao1) else 0.10 + max(pf.perfil(q.nome).h for q in (a, b)) / 1000):
                continue
            eixo = b.R[:, 0]
            pa, pb = (_meio_em(q, float(q.local(p)[0])) for q, p in ((a, pa), (b, pb)))
            if float(np.linalg.norm(pb - pa)) > 0.10:         # as linhas lançadas podem se afastar mais, até a altura da peça; as pontas, não
                continue
            if abs(abs(float(fora @ eixo)) - 1.0) > 2e-4 or float(np.linalg.norm(np.cross(pb - pa, a.R[:, 0]))) > 0.01 \
                    or abs(abs(float(a.R[:, 1] @ b.R[:, 1])) - 1.0) > 1e-3:
                raise LigacaoInvalida("as duas peças da emenda não estão na mesma linha ou têm giros diferentes")
            saida.append(_Emenda(a, b, (pa + pb) / 2, fora, a.R[:, 1], a.R[:, 2]))
    if not saida:
        raise LigacaoInvalida(f"{obra.nome(ids[0])} e {obra.nome(ids[1])} não se encontram ponta com ponta")
    return saida


def _linhas(obra: _Obra, ident: str) -> list[tuple]:
    """[(prismas, começo da peça, eixo)]: os trechos alinhados de uma peça, uma linha por repetição do pavimento."""
    grupos: dict[tuple, list] = {}
    for q in obra.de[ident]:
        a = q.R[:, 0]
        o = q.origem - (q.origem @ a) * a
        grupos.setdefault((*np.round(a, 3).tolist(), *np.round(o, 2).tolist()), []).append(q)
    saida = []
    for qs in grupos.values():
        a = qs[0].R[:, 0]
        qs.sort(key=lambda q, a=a: float((q.origem + q.s0 * a) @ a))
        saida.append((qs, qs[0].origem + qs[0].s0 * a, a))
    return saida


def _posicao(obra: _Obra, ident: str, v: dict, f: Feito, trechos, inicio, eixo) -> float:
    """m, do começo da peça à emenda ou ao enrijecedor."""
    faixas = [(float((q.origem + q.s0 * eixo - inicio) @ eixo), float((q.origem + q.s1 * eixo - inicio) @ eixo)) for q in trechos]
    f.corre.append((trechos, inicio, eixo, max(b for _a, b in faixas)))
    if obra.tipo(ident) == ps.PILAR and len(faixas) > 1 and obra.x.tipo in lm.DE_EMENDA:
        meio = faixas[0][1] + 0.5                            # acima do primeiro piso, como no critério
    else:
        meio = sum(max(faixas, key=lambda t: t[1] - t[0])) / 2
    f.auto.setdefault("posicao", 1000 * meio)
    return meio if v["posicao"] is None else v["posicao"] / 1000.0


def _cortar_na_emenda(obra: _Obra, f: Feito, m: _Emenda, meia: float) -> None:
    ids = obra.x.pecas
    if len(ids) == 1:
        f.cortar(ids[0], m.p(-meia, 0, 0), m.p(meia, 0, 0), m.X)
    else:
        f.cortar(ids[0], m.p(-meia, 0, 0), m.p(1000 * PARA_FORA, 0, 0), m.X)
        f.cortar(ids[1], m.p(meia, 0, 0), m.p(-1000 * PARA_FORA, 0, 0), -m.X)


@dataclass
class _NaMesa:
    """O plano de fora de uma das mesas da emenda, que sobe `tan` por metro: x ao longo dela, y na largura e z para fora."""
    m: _Emenda
    lado: float                  # 1 a de cima, -1 a de baixo
    h: float                     # mm, do meio da altura à face, na emenda
    tan: float

    @property
    def X(self) -> np.ndarray:
        return _uni(self.m.X + self.tan * self.m.Z) if self.tan else self.m.X

    @property
    def Z(self) -> np.ndarray:
        return self.lado * (_uni(self.m.Z - self.tan * self.m.X) if self.tan else self.m.Z)

    def p(self, x, y, z) -> np.ndarray:
        return self.m.p(0, 0, self.lado * self.h) + (x * self.X + y * self.m.Y + z * self.Z) / 1000.0


def _emenda_de_topo(obra: _Obra, v: dict, f: Feito) -> None:
    ids, t = obra.x.pecas, v["espessura"]
    for k, m in enumerate(_emendas(obra, v, f)):
        s = _numero(k)
        maior, h, z = max((m.a, m.b), key=lambda q: pf.perfil(q.nome).h), 0.0, 0.0
        if m.variavel:                                       # AS.4j: a chapa cobre as duas vigas onde cada uma encosta nela
            faces = [[c + x * tan for c, tan in zip(*m.retas(q))] for q, x in ((m.a, -t), (m.b, t))]
            baixo, cima = min(c[0] for c in faces), max(c[1] for c in faces)
            h, z = cima - baixo, (baixo + cima) / 2
            maior = m.a if m.a.secao1 else m.b
        contorno, furos = _placa_de_topo(f, v, maior, altura=h)
        for nome, x in ((f"CH{s}", -t / 2), (f"CHB{s}", t / 2)):
            f.chapa(nome, m.p(x, 0, z), m.Y, m.Z, contorno, t, v["aco"])
        f.parafusar(f"PF{s}", [m.p(-t, y, z + c) for y, c, _o in furos], m.X, v)
        for nome, chapa, ident in ((f"S{s}", f"CH{s}", ids[0]), (f"SB{s}", f"CHB{s}", ids[-1])):
            f.soldar(nome, ident, [chapa], v)
        _cortar_na_emenda(obra, f, m, t)
        if f.vista is None:
            f.vista = Vista(contorno, furos, [[(1000 * a, 1000 * b) for a, b in pf.contorno(_com_altura(maior.nome, h))] if h else _secao_mm(maior)],
                            "Chapa de topo da emenda, de frente")


def _talas(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.aco.fabricacao import linhas_de_parafusos
    d, furo = _d(v)
    minima, folga, passo = lg.borda_minima(d), v["folga"], v["passo"]
    borda = v["borda"] if v["borda"] is not None else _borda(d)
    f.auto["borda"] = borda
    for k, m in enumerate(_emendas(obra, v, f)):
        s, p, p2 = _numero(k), pf.perfil(m.a.nome), pf.perfil(m.b.nome)
        if p.forma != "I" or p2.forma != "I":
            raise LigacaoInvalida("as talas pedem perfis I ou H; nos outros use a emenda com chapa de topo")
        mesas = estreita = ()
        if m.variavel:                                       # AS.4j: as medidas na emenda e, em cada mesa, a inclinação comum às duas peças
            ((a0, a1), ta), ((b0, b1), tb) = m.retas(m.a), m.retas(m.b)
            p, p2 = _com_altura(m.a.nome, a1 - a0), _com_altura(m.b.nome, b1 - b0)
            mesas, estreita = tuple(zip(ta, tb)), (ta, tb)
        if abs(p.h - p2.h) > 3.0 or abs(p.tw - p2.tw) > 3.0:
            raise LigacaoInvalida("os dois perfis têm alturas diferentes: use a emenda com chapa de topo")
        espessuras = [max(t for _b, t in ts) for ts in zip(pf.mesas_do_i(p), pf.mesas_do_i(p2))]
        r, b = max(_raio(m.a.nome), _raio(m.b.nome)), min(b for q in (p, p2) for b, _t in pf.mesas_do_i(q))

        def ao_longo(n):
            xs = [folga / 2 + borda + j * passo for j in range(n)]
            return [*(-x for x in reversed(xs)), *xs], xs[-1] + borda
        if v["talas"] != lm.SO_ALMA:
            t, h = v["t_mesa"], p.h / 2
            if any(abs(x - y) > QUEBRA_NA_TALA for x, y in mesas):
                raise LigacaoInvalida("a mesa muda de inclinação na emenda, e a tala teria de ser dobrada: use a emenda com chapa de topo")
            largura = v["largura"] or _abaixo(b)
            gabarito = v["gabarito"] or min(_abaixo(b - 2 * minima), 5.0 * round((b + p.tw) / 2 / 5.0))
            f.auto.update(largura=largura, gabarito=gabarito)
            if gabarito / 2 - 0.9 * d < p.tw / 2 + r:
                raise LigacaoInvalida(f"não cabem dois parafusos de {v['diametro']} na largura da mesa: use um diâmetro menor")
            if (b - gabarito) / 2 < minima - 0.5:
                f.avisar(f"Furo a {(b - gabarito) / 2:.0f} mm da borda da mesa; a mínima da NBR 8800 é {minima:.0f} mm.")
            xs, meia = ao_longo(v["na_mesa"])
            contorno = _retangulo(-meia, meia, -largura / 2, largura / 2)
            furos = [(x, y, furo) for x in xs for y in (-gabarito / 2, gabarito / 2)]
            _conferir_furos(f, contorno, furos, d)
            dentro = _abaixo((b - p.tw) / 2 - r, 1.0)
            for nome, lado, tf in zip("CB", (1.0, -1.0), espessuras):
                w = _NaMesa(m, lado, h, sum(mesas[lado > 0]) / 2 if mesas else 0.0)
                f.chapa(f"TM{nome}{s}", w.p(0, 0, t / 2), w.X, m.Y, contorno, t, v["aco"])
                if v["internas"]:
                    if dentro < 2 * minima - 0.5 or gabarito / 2 - minima < b / 2 - dentro - 0.5:
                        raise LigacaoInvalida("as talas por dentro não cabem entre a alma e a ponta da mesa")
                    for letra, y in (("1", 1.0), ("2", -1.0)):
                        ys = sorted((y * b / 2, y * (b / 2 - dentro)))
                        f.chapa(f"TI{nome}{letra}{s}", w.p(0, 0, -tf - t / 2), w.X, m.Y, _retangulo(-meia, meia, *ys), t, v["aco"])
                f.parafusar(f"PM{nome}{s}", [w.p(x, y, t) for x, y, _o in furos], -w.Z, v)
            if f.vista is None:
                f.vista = Vista(contorno, furos, [_retangulo(x0, x1, -b / 2, b / 2) for x0, x1 in ((-meia - 60, -folga / 2), (folga / 2, meia + 60))],
                                "Tala da mesa, vista de cima")
        if v["talas"] != lm.SO_MESAS:
            t, livre = v["t_alma"], p.h - 2 * max(p.tf, p2.tf) - 2 * r
            xs, meia = ao_longo(v["colunas"])
            if estreita:                                     # a tala fica no meio da altura, e a alma mais baixa é a de uma das pontas dela
                livre -= 2 * meia * max(0.0, *(k * lado * tan for (ba, ca), lado in zip(estreita, (-1, 1)) for k, tan in ((1, ba), (-1, ca))))
            n, vao, b1 = linhas_de_parafusos(v["altura"] or livre, passo, borda, d)
            n = v["linhas"] or n
            if not n:
                raise LigacaoInvalida(f"não cabe parafuso de {v['diametro']} na alma")
            vao = passo if v["linhas"] else vao
            if v["linhas"] and v["altura"] is None and n > 1 and (n - 1) * vao + 2 * borda > livre:
                vao, b1 = _abaixo((livre - 2 * borda) / (n - 1)), borda
            altura = v["altura"] or (n - 1) * vao + 2 * b1
            f.auto.update(linhas=n, altura=altura)
            if altura > livre + 0.5:
                raise LigacaoInvalida(f"a tala de {altura:.0f} mm não cabe na altura livre da alma, de {livre:.0f} mm")
            contorno = _retangulo(-meia, meia, -altura / 2, altura / 2)
            furos = [(x, (j - (n - 1) / 2) * vao, furo) for x in xs for j in range(n)]
            _conferir_furos(f, contorno, furos, d)
            y = max(p.tw, p2.tw) / 2 + t / 2
            for nome, lado in (("TA", 1.0), ("TB", -1.0)):
                f.chapa(f"{nome}{s}", m.p(0, lado * y, 0), m.X, m.Z, contorno, t, v["aco"])
            f.parafusar(f"PA{s}", [m.p(x, y + t / 2, z) for x, z, _o in furos], -m.Y, v)
            if f.vista is None or v["talas"] == lm.MESAS_E_ALMA and k == 0:
                f.vista = Vista(contorno, furos, [_retangulo(x0, x1, -p.h / 2, p.h / 2) for x0, x1 in ((-meia - 60, -folga / 2), (folga / 2, meia + 60))],
                                "Tala da alma, vista de lado")
        _cortar_na_emenda(obra, f, m, folga / 2)


# --- a placa de base ----------------------------------------------------------------------------------------------------
def _base(obra: _Obra, v: dict, f: Feito) -> None:
    ident = obra.x.pecas[0]
    pontas = sorted(obra.pontas(ident), key=lambda t: t[1][2])
    pes = [t for t in pontas if ident in obra.arcos and t[1][2] - pontas[0][1][2] < 0.001] or pontas[:1]          # o arco pleno tem dois pés
    if any(fora[2] > -0.9999 for _q, _pe, fora in pes):
        raise LigacaoInvalida(f"{obra.nome(ident)} não está a prumo" + (" no pé" if ident in obra.arcos else "")
                              + ": a placa de base pede um pilar vertical")
    for k, (q, pe, _fora) in enumerate(pes):
        _um_pe(ident, v, f, q, pe, _numero(k))


def _um_pe(ident: str, v: dict, f: Feito, q, pe, s: str) -> None:
    from shapely.geometry import Point, Polygon

    from estructo.geometria import ligacoes_reforcos as rf
    X, Y = q.R[:, 1], q.R[:, 2]
    Z = np.array([0.0, 0.0, 1.0])
    p, (d, padrao), do_pe = pf.perfil(q.nome), _d(v), _secao_mm(q)
    if p.alturas:                                            # AS.4e: a placa vê a seção do pé, com o meio no meio dela
        if np.linalg.norm(pe - _pontas(q)[1][0]) < 1e-9:
            do_pe = [(1000 * a, 1000 * b) for a, b in q.secao1]
        baixo, cima = min(b for _a, b in do_pe), max(b for _a, b in do_pe)
        p, pe, do_pe = replace(p, h=cima - baixo, alturas=()), pe + (baixo + cima) / 2000 * Y, [(a, b - (baixo + cima) / 2) for a, b in do_pe]
    borda = v["borda"] if v["borda"] is not None else max(50.0, _borda(d))
    furo = v["furo"] or padrao
    if furo < d:
        raise LigacaoInvalida("o furo da chapa é menor que o chumbador")
    nx, ny = v["na_largura"], v["no_comprimento"]
    # os chumbadores ficam fora das mesas; com mais de duas linhas (ou uma coluna só), vão até a altura do perfil
    f.auto.update(borda=borda, furo=padrao)
    meio_x = _acima(p.b / 2 + borda) if nx > 1 else 0.0
    meio_y = (_acima(p.h / 2 + borda) if nx == 1 else _acima((p.h / 2 if ny > 2 else p.h / 4))) if ny > 1 else 0.0
    alem_x, alem_y = rf.alem_do_perfil(v)                    # MET.38d
    if nx % 2 and (ny > 2 or p.forma not in ("U", "Ue")):               # o chumbador do meio cai no eixo do pilar: vai para fora da mesa
        meio_y = max(meio_y, _acima(p.h / 2 + borda)) if nx > 1 and ny > 1 else meio_y
    if alem_x and nx > 1:
        meio_x = max(meio_x, _acima(p.b / 2 + alem_x - borda))
    if alem_y and ny > 1:
        meio_y = max(meio_y, _acima(p.h / 2 + alem_y - borda))
    # 3 d entre centros, a preferida da NBR 8800, 6.3.9
    meio_x, meio_y = max(meio_x, _acima(1.5 * d * (nx - 1))), max(meio_y, _acima(1.5 * d * (ny - 1)))
    vao_x = v["passo_x"] or ((v["largura"] - 2 * borda) / (nx - 1) if v["largura"] and nx > 1 else 2 * meio_x / max(1, nx - 1))
    vao_y = v["passo_y"] or ((v["comprimento"] - 2 * borda) / (ny - 1) if v["comprimento"] and ny > 1 else 2 * meio_y / max(1, ny - 1))
    if min(vao_x, vao_y) < 0:
        raise LigacaoInvalida("a chapa é pequena para a distância do furo à borda")
    largura = v["largura"] or max(_acima(p.b + 20.0), (nx - 1) * vao_x + 2 * borda)
    comprimento = v["comprimento"] or max(2 * _acima((p.h / 2 + borda)) if nx > 1 else 0.0, (ny - 1) * vao_y + 2 * borda)
    if v["largura"] is None:                                 # a placa que sai do eixo cresce até conter o perfil
        largura = max(largura, 2 * _acima(p.b / 2 + alem_x), 2 * _acima(p.b / 2 + abs(v["desvio_x"]) + 15.0) if p.b / 2 + abs(v["desvio_x"]) > largura / 2 else 0.0)
    if v["comprimento"] is None:
        comprimento = max(comprimento, 2 * _acima(p.h / 2 + alem_y), 2 * _acima(p.h / 2 + abs(v["desvio_y"]) + 15.0) if p.h / 2 + abs(v["desvio_y"]) > comprimento / 2 else 0.0)
    f.auto.update(largura=largura, comprimento=comprimento)
    if nx > 1:
        f.auto["passo_x"] = vao_x
    if ny > 1:
        f.auto["passo_y"] = vao_y
    dx, dy = v["desvio_x"], v["desvio_y"]
    furos = [((i - (nx - 1) / 2) * vao_x, (j - (ny - 1) / 2) * vao_y, furo) for j in range(ny) for i in range(nx)
             if i in (0, nx - 1) or j in (0, ny - 1)]
    secao = Polygon([(a - dx, b - dy) for a, b in do_pe])                      # do centro da chapa; o tubo, cheio
    contorno = _retangulo(-largura / 2, largura / 2, -comprimento / 2, comprimento / 2, v["chanfro"])
    chapa = Polygon(contorno)
    if not chapa.contains(secao):
        raise LigacaoInvalida("o perfil passa da borda da placa de base")
    if any(secao.distance(Point(x, y)) < 0.9 * d for x, y, _o in furos):
        raise LigacaoInvalida("há chumbador em cima do perfil: aumente o espaçamento ou a chapa")
    _conferir_furos(f, contorno, furos, d)
    ocupado = rf.na_base(ident, v, f, q, pe, s, p, do_pe, largura, comprimento, furos, d)          # MET.38d
    do_graute = _furos_de_graute(v, chapa, secao.union(ocupado) if ocupado is not None else secao, furos)
    t, graute = v["espessura"], v["graute"]
    zb = graute + t / 2
    centro = pe + (dx * X + dy * Y + zb * Z) / 1000.0
    f.chapa(f"CH{s}", centro, X, Y, contorno, t, v["aco"], [*do_graute, *(furos if abs(furo - padrao) > 0.05 else ())])
    if not s:                                                # a placa antes das nervuras: é nela que ficam as alças
        f.chapas = {"CH": f.chapas["CH"], **f.chapas}
    f.soldar(f"S{s}", ident, [f"CH{s}"], v)
    tipo = v["chumbador"]
    fundo = {ps.PARABOLT: _acima(6 * d, 10.0), ps.QUIMICO: _acima(12 * d, 10.0)}.get(tipo, 50.0 * round(20 * d / 50.0))
    f.auto["embutimento"] = fundo
    classe = v["classe"] if v["classe"] != lm.AUTOMATICO else {ps.QUIMICO: "ASTM A193 B7", ps.PARABOLT: lm.DO_CATALOGO}.get(tipo, "ASTM A36")
    f.parafusar(f"CB{s}", [centro + (x * X + y * Y + t / 2 * Z) / 1000.0 for x, y, _o in furos], -Z, {**v, "classe": classe}, tipo=tipo,
                embutimento=float(v["embutimento"] or fundo), graute=float(graute))
    if v["embutimento"] is None:
        f.avisar("Embutimento de partida, sem verificação do concreto: confira na calculadora «Ligação metálica».")
    f.cortar(ident, pe + (graute + t) * Z / 1000.0, pe - PARA_FORA * Z, -Z)
    f.vista = Vista(contorno, [*furos, *do_graute], [list(secao.exterior.coords)[:-1]], "Placa de base, vista de cima")


def _furos_de_graute(v: dict, chapa, secao, furos) -> list:
    """No lugar mais folgado da chapa, longe do perfil, dos chumbadores e da borda, em posições simétricas."""
    from shapely.geometry import Point
    if v["furos_graute"] == lm.NENHUM:
        return []
    n, d = int(v["furos_graute"]), v["diametro_graute"]
    x1, y1 = chapa.bounds[2:]
    xs, ys = ([10.0 * k for k in range(int(m // 10) + 1)] for m in (x1, y1))
    if n == 4:
        jogos = [[(x, y), (-x, y), (-x, -y), (x, -y)] for x in xs[1:] for y in ys[1:]]
    else:
        jogos = [[(x, 0.0), (-x, 0.0)][:n] for x in xs[n - 1:]] + [[(0.0, y), (0.0, -y)][:n] for y in ys[1:]]

    def folga(jogo) -> float:
        return min(min(secao.distance(Point(p)), chapa.exterior.distance(Point(p)), *(math.dist(p, g[:2]) - g[2] / 2 for g in furos)) for p in jogo) \
            if all(chapa.contains(Point(p)) for p in jogo) else -1.0
    melhor = max(jogos, key=folga)
    if folga(melhor) < d / 2 + 8.0 or n > 1 and math.dist(melhor[0], melhor[1]) < d + 8.0:
        raise LigacaoInvalida("não há lugar na placa para os furos de graute: diminua o diâmetro ou aumente a chapa")
    return [(x, y, d) for x, y in melhor]


# --- a chapa de nó ------------------------------------------------------------------------------------------------------
NA_BASE = "chapa de base"        # o apoio que não é perfil
DA_BORDA_DA_BASE = 10.0          # mm, do pé da chapa de nó à borda da chapa de base


@dataclass
class _Apoio:
    """O perfil que recebe a chapa: o meio-plano além da face dele, no plano da chapa."""
    ident: str
    q: object
    G: np.ndarray                # para fora da face
    A: np.ndarray                # ao longo dele
    face: float                  # mm, de O à face, em G
    centro: float | None = None  # mm, de O ao centro da curva, em G; None no perfil reto
    mesas: tuple | None = None   # a chapa entra entre as mesas dele: (mm, de O à ponta delas, em G; onde a reta da alma começa e acaba, na normal da chapa)

    C: np.ndarray | None = None  # mm, o centro da curva no plano da chapa

    def ate(self, na_normal) -> float:
        """mm, em G: até onde chega a barra que ocupa `na_normal` = (de, a) na normal da chapa. A mais larga que o vão entre as mesas para na ponta delas (D-4461)."""
        return self.face if self.mesas is None or self.mesas[1] - 0.05 <= na_normal[0] and na_normal[1] <= self.mesas[2] + 0.05 else self.mesas[0]

    def fora_dele(self, b: _Barra, folga: float) -> float:
        """mm, da ponta do eixo de `b` até a seção dela ficar a `folga` da face curva."""
        C = self.C
        meio = float((C - b.E) @ b.W)                        # do lado de fora do arco, o ponto da ponta mais perto dele pode não ser um canto
        r, sinal = (self.centro - self.face - folga, -1.0) if self.centro > 0 else (self.face - self.centro + folga, 1.0)
        saida = []
        for w in (*b.ws, min(b.ws[1], max(b.ws[0], meio))):
            p = b.E + w * b.W - C
            corre = float(p @ b.D)
            if (dentro := corre * corre - float(p @ p) + r * r) < 0:
                raise LigacaoInvalida("o raio do perfil curvo é pequeno demais para esta chapa de nó")
            saida.append(-corre + sinal * math.sqrt(dentro))
        return max(saida)

    def na_face(self, x: float) -> float:
        """mm, em G, da face na posição `x` ao longo do perfil."""
        if self.centro is None:
            return self.face
        r = abs(self.centro - self.face)
        if abs(x) > 0.5 * r:
            raise LigacaoInvalida("o raio do perfil curvo é pequeno demais para esta chapa de nó")
        return self.centro - math.copysign(math.sqrt(r * r - x * x), self.centro)

    def sem_ele(self, casco):
        """AS.4r: a chapa sem o que cai no segundo perfil do canto, que é curvo: cortes retos por dentro da face no lado do centro, por fora no outro."""
        from shapely.geometry import Polygon
        no_centro, r = self.centro > self.face, abs(self.centro - self.face)
        meio = np.array(casco.centroid.coords[0]) - self.C
        a0 = math.atan2(meio[1], meio[0])
        vistos = [math.remainder(math.atan2(y - self.C[1], x - self.C[0]) - a0, 2 * math.pi) for x, y in casco.exterior.coords]
        lo, hi = min(vistos) - 0.02, max(vistos) + 0.02
        n = max(1, math.ceil((hi - lo) / (2 * math.acos(1 - FRESTA_NO_ARCO / r))))
        raio = r if no_centro else r / math.cos((hi - lo) / 2 / n)
        setor = Polygon([tuple(self.C), *((self.C[0] + raio * math.cos(a0 + a), self.C[1] + raio * math.sin(a0 + a)) for a in np.linspace(lo, hi, n + 1))])
        fica = casco.intersection(setor) if no_centro else casco.difference(setor)
        return max(getattr(fica, "geoms", [fica]), key=lambda g: g.area)

    def borda(self, casco) -> list[tuple[float, float]]:
        """AS.4q: a borda da chapa junto do perfil curvo, em cortes retos a até `FRESTA_NO_ARCO` da face e nunca dentro dela (D-3738)."""
        from shapely.geometry import LineString
        x0, _y0, x1, _y1 = casco.bounds
        encosta = casco.intersection(LineString([(x, self.na_face(x) + 0.2) for x in np.linspace(x0, x1, 65)]))
        if encosta.is_empty or encosta.length < 20.0:
            raise LigacaoInvalida("a chapa não encosta no perfil curvo")
        x0, _y0, x1, _y1 = encosta.bounds
        r = abs(self.centro - self.face)
        a0, a1 = math.asin(x0 / r), math.asin(x1 / r)
        n = max(1, math.ceil((a1 - a0) / (2 * math.acos(1 - FRESTA_NO_ARCO / r)) - 1e-9))
        por_fora = 1.0 if self.centro > 0 else 1 / math.cos((a1 - a0) / 2 / n)         # do lado de dentro, cordas; do de fora, tangentes
        sinal = math.copysign(r * por_fora, self.centro)
        p = [(r * por_fora * math.sin(a), self.centro - sinal * math.cos(a)) for a in np.linspace(a0, a1, n + 1)]
        for ponta, vizinho in ((0, 1), (-1, -2)):                                      # segue reta para fora da chapa
            (xa, ya), (xb, yb) = p[ponta], p[vizinho]
            p[ponta] = (xa + 5.0 * (xa - xb), ya + 5.0 * (ya - yb))
        return p


@dataclass
class _Barra:
    ident: str
    q: object
    ponta: int
    E: np.ndarray                # mm, da ponta do eixo, em (x, y) do plano
    D: np.ndarray                # da ponta para dentro da barra, no plano
    W: np.ndarray
    ws: tuple[float, float]      # mm, a seção na direção W
    contato: tuple[float, float]
    lado: int                    # 1 na frente da chapa, -1 atrás, 0 no eixo dela: o tubo e os dois perfis pelas costas
    desvio: float                # mm, na normal
    largura: float
    desce: float = 0.0           # mm, na direção W: leva o centro de gravidade à linha lançada
    quina: int = 0               # da cantoneira, no sentido de W ou contra ele
    t: float = 0.0
    tubo: object = None          # `ligacoes_tubos.Tubo`: o parafusado, em que `ws` e `contato` são os da chapa que entra nele (MET.38f)
    redonda: object = None       # MET.39b: `ligacao_contravento.PontaDaRedonda`, a chapa de ponta que encosta no lugar da barra; no cabo, `cabos.Olhal`


def _face_do_apoio(q, O, G, N, w0: float) -> float:
    """mm, de O até onde a chapa toca o perfil: a última saída da reta que passa em O (deslocada w0 na normal) no sentido G. Negativo no lado
    aberto do perfil U: a chapa entra entre as mesas até a face de dentro da alma."""
    from shapely.geometry import LineString
    p = q.local(O + w0 / 1000.0 * N)[1:]
    g = np.array([G @ q.R[:, 1], G @ q.R[:, 2]])
    corte = q.poligono.intersection(LineString([p, p + 2.0 * g]))
    if corte.is_empty:
        corte = q.poligono.intersection(LineString([p - 2.0 * g, p]))
    ts = [float((np.array(c) - p) @ g) / float(g @ g) for parte in getattr(corte, "geoms", [corte]) if not parte.is_empty for c in parte.coords]
    if not ts:
        raise LigacaoInvalida("a chapa não toca o perfil que a recebe: diminua o deslocamento")
    return 1000.0 * max(ts)


def _mesas_em_volta(q, O, G, N) -> tuple | None:
    """`_Apoio.mesas` do perfil I que recebe a chapa na alma."""
    p = pf.perfil(q.nome)
    if p.forma != "I" or abs(float(q.R[:, 1] @ G)) < 0.9998:
        return None
    para_g, para_n = (math.copysign(1.0, float(q.R[:, k] @ e)) for k, e in ((1, G), (2, N)))
    zs, (mesa_de_cima, mesa_de_baixo) = [z for _u, z in _secao_mm(q)], pf.mesas_do_i(p)
    reta = sorted(1000 * float((q.origem - O) @ N) + para_n * z for z in (min(zs) + mesa_de_baixo[1] + _raio(q.nome), max(zs) - mesa_de_cima[1] - _raio(q.nome)))
    return 1000 * float((q.origem - O) @ G) + max(para_g * u for u, _z in _secao_mm(q)), *reta


def _dupla(q) -> bool:
    return pf.perfil(q.nome).forma in pf.DE_COSTAS


def _do_par(q) -> tuple[str, str]:
    return pf.DO_PAR[pf.perfil(q.nome).forma]


def _na_dupla(obra: _Obra, i: str, N, v: dict) -> tuple[np.ndarray, tuple[float, float]]:
    """A chapa cabe entre as costas dos dois perfis? Devolve o eixo da altura deles e de onde a onde nele (mm, do centro) as costas são planas."""
    q = obra.de[i][-1]                                       # a da direita, com as costas viradas para o meio
    folga = pf.perfil(q.nome).folga
    if abs(float(q.R[:, 1] @ N)) < 0.9998:
        raise LigacaoInvalida(f"{obra.nome(i)}: gire o perfil para as costas {_do_par(q)[1]} ficarem na chapa")
    if abs(v["espessura"] - folga) > 0.05:
        raise LigacaoInvalida(f"{obra.nome(i)}: o afastamento {_do_par(q)[1]} é de {folga:g} mm, e a chapa fica nele: use a chapa de {folga:g} mm ou troque o perfil "
                              "pelo da outra chapa".replace(".", ","))
    costas, n = min(u for u, _z in q.secao), len(q.secao)
    zs = [z for j, (u, z) in enumerate(q.secao) if abs(u - costas) < 5e-5 and (abs(q.secao[j - 1][0] - costas) < 5e-5 or abs(q.secao[(j + 1) % n][0] - costas) < 5e-5)]
    return q.R[:, 2], (1000 * min(zs), 1000 * max(zs))


def _barras_do_no(obra: _Obra) -> list[str]:
    """As que se prendem na chapa. O perfil I curvo não tem face plana para isso: o canto dele com o apoio é que recebe a chapa (D-4060)."""
    return [i for i in obra.x.pecas[1:] if obra.tipo(i) == ps.BARRA and not (i in obra.arcos and pf.perfil(obra.de[i][0].nome).forma == "I")]


def _no(obra: _Obra, v: dict, f: Feito) -> None:
    curvas = [i for i in _barras_do_no(obra) if i in obra.arcos]
    if not curvas:
        return _montar_o_no(obra, v, f, {})
    # a tangente se lê no meio do trecho em que a barra cobre a chapa, que só se sabe depois de montar uma vez
    antes, inteiras = Feito(), dict(obra.de)
    _montar_o_no(obra, v, antes, dict.fromkeys(curvas, MEIO_DA_PONTA))
    obra.de.update(inteiras)
    cobre = v["cobre"] or antes.auto.get("cobre", 0.0)
    comecos = {i: a for i, a, _b, _n in antes.cortes}
    _montar_o_no(obra, v, f, {i: min(math.dist(comecos[i], p) for _q, p, _n in obra.pontas(i)) + cobre / 2000 for i in curvas})


def _montar_o_no(obra: _Obra, v: dict, f: Feito, tangentes: dict[str, float]) -> None:
    """`tangentes`: a barra curva → a quantos metros da ponta ler a direção dela."""
    ids = obra.x.pecas
    principal = ids[0]
    if principal in (*obra.x.trocadas, *obra.x.viradas):         # D-4245: a frente da chapa sai do sentido da peça, que o espelho manteve
        v = {**v, "desvio": -v["desvio"], "lado": {lm.FRENTE: lm.ATRAS, lm.ATRAS: lm.FRENTE}.get(v["lado"], v["lado"])}
    barras = _barras_do_no(obra)
    outros = [i for i in ids[1:] if i not in barras]
    if not barras:
        i = next((i for i in outros if i in obra.arcos), None)
        raise LigacaoInvalida("a chapa de nó pede pelo menos uma barra além do perfil que a recebe" if i is None else
                              f"{obra.nome(i)} é um perfil I: prenda a ponta dele com a chapa de topo e use a chapa de nó no canto, com a diagonal")
    from estructo.geometria import no_do_banzo_u, no_que_quebra
    if not outros and not obra.arcos and no_do_banzo_u.montar(obra, v, f, principal, barras):          # MET.37e, MET.37f
        return
    if (outra := no_que_quebra.a_outra_metade(obra, principal, barras)) is not None:
        no_que_quebra.gerar(obra, v, f, principal, outra, barras, outros)
        return
    arco = obra.arcos.get(principal)
    if arco is not None:
        if _dupla(obra.de[principal][0]):
            raise LigacaoInvalida(f"{obra.nome(principal)} é um perfil curvo de duas peças: ele ainda não recebe a chapa de nó (D-3738)")
        obra.no_ponto(principal, _onde_chegam(arco, [[p for _q, p, _n in obra.pontas(i)] for i in barras]))
    pontas, nos = [], []
    for i in barras:
        candidatas = [(min(_da_reta(w, p) for w in obra.de[principal]), k, q, p, -n) for k, (q, p, n) in enumerate(obra.pontas(i)[:2])]
        longe, k, q, p, dentro = min(candidatas, key=lambda c: c[0])
        nos.append(p)
        w = min(obra.de[principal], key=lambda x: _da_reta(x, p))
        if longe > 0.25 + max(pf.perfil(w.nome).h, pf.perfil(w.nome).b) / 2000:
            raise LigacaoInvalida(f"{obra.nome(i)} não chega a {obra.nome(principal)}")
        if i in obra.arcos:
            q = na_ponta(obra.todas[i][1], obra.de[i][0], k, tangentes[i])
            p, n = _pontas(q)[k]
            dentro = -n
        pontas.append((i, q, k, p, dentro, w))
    w = pontas[0][5]
    a = w.R[:, 0]
    m = pontas[0][4] - (pontas[0][4] @ a) * a
    if np.linalg.norm(m) < 0.15:
        raise LigacaoInvalida(f"{obra.nome(barras[0])} corre ao longo de {obra.nome(principal)}")
    M = _uni(m)
    N = _uni(np.cross(a, M))
    if arco is not None and abs(float(N @ np.array(arco.fora))) <= TOMBADA:      # deitada: o plano médio das barras, seja qual for a ordem delas (D-4061)
        ns = [np.cross(a, _uni(d - (d @ a) * a)) for _i, _q, _k, _p, d, _w in pontas if np.linalg.norm(d - (d @ a) * a) > 0.15]
        N = _uni(np.sum([math.copysign(1.0, float(n @ N)) * _uni(n) for n in ns], axis=0))
        M = math.copysign(1.0, float(np.cross(N, a) @ M)) * np.cross(N, a)
    if any(abs(float(d @ N)) > FORA_DO_PLANO for _i, _q, _k, _p, d, _w in pontas):
        raise LigacaoInvalida("as barras e o perfil não estão no mesmo plano: faça uma chapa de nó para cada plano")
    if any(abs(float((p - w.origem) @ N)) > 0.10 for _i, _q, _k, p, _d, _w in pontas):
        raise LigacaoInvalida("as barras chegam fora do eixo do perfil que recebe a chapa")
    tomba = 1.0 if arco is None else abs(float(N @ np.array(arco.fora)))
    if TOMBADA < tomba < 0.9998:
        raise LigacaoInvalida(f"as barras não chegam a {obra.nome(principal)} nem no plano da curva dele nem de lado: esta chapa de nó ainda não existe (D-4061)")
    no_plano = arco is not None and tomba > TOMBADA
    if any(abs(float(N @ np.array(obra.arcos[i].fora))) < 0.9998 for i in ids[1:] if i in obra.arcos):
        raise LigacaoInvalida("a chapa de nó fica no plano da curva do perfil que chega a ela")
    if pf.perfil(w.nome).forma != "TC" and any(i in obra.arcos for i in ids[1:]) and max(abs(float(w.R[:, k] @ N)) for k in (1, 2)) < 0.9998:
        raise LigacaoInvalida(f"{obra.nome(principal)} está girado em relação ao plano da chapa: gire o perfil")
    if arco is not None and not no_plano:
        pontas = [(i, _assentada(obra, i, q, N), *resto) for i, q, *resto in pontas]
    centro = w.origem if arco is not None else w.origem + float(np.mean([(p - w.origem) @ a for p in nos])) * a
    # o montante que nasce no pilar onde o perfil curvo chega: a chapa fica acima do topo dele
    chao = None
    if arco is None and abs(float(a[2])) > EM_PE and any(i in obra.arcos for i in ids[1:]):
        sobe = _para_cima(w)
        chao = sobe, 1000 * min(float((p - centro) @ sobe) for p, _n in _pontas(w)) + v["folga"]
    elif arco is None and acaba_no_banzo(obra.e, obra.todas, principal, w, ids[1:], centro):
        chao = _para_cima(w), SEM_CHAO                       # o banzo reto (D-4461): a chapa não chega ao pé do montante, e quem passa da ponta de baixo é recusado como antes
    # as barras do mesmo lado de todos os perfis dividem uma chapa
    grupos: dict[tuple, list] = {}
    dos_outros = []
    for i in outros:
        if i in obra.arcos:                                  # o canto dele com o apoio, na tangente perto da ponta
            k = min((0, 1), key=lambda k: math.dist(obra.pontas(i)[k][1], centro))
            if math.dist(obra.pontas(i)[k][1], centro) > ALEM:
                raise LigacaoInvalida(f"a ponta de {obra.nome(i)} não chega a este nó")
            obra.de[i] = [na_ponta(obra.todas[i][1], obra.de[i][0], k, MEIO_DA_PONTA)]
        q = min(obra.de[i], key=lambda x: _da_reta(x, centro))
        if abs(float(q.R[:, 0] @ N)) > 0.05:
            raise LigacaoInvalida(f"{obra.nome(i)} não está no plano da chapa")
        if _dupla(q):
            raise LigacaoInvalida(f"{obra.nome(i)} é {_do_par(q)[0]}: só o primeiro perfil que recebe a chapa pode ser")
        dos_outros.append((i, _uni(np.cross(N, q.R[:, 0]))))
    for b in pontas:
        grupos.setdefault((float(b[4] @ M) > 0, *(float(b[4] @ g) > 0 for _i, g in dos_outros)), []).append(b)
    if _dupla(w) and len({sinais[0] for sinais in grupos}) > 1:
        raise LigacaoInvalida(f"as barras chegam dos dois lados de {obra.nome(principal)}, e a chapa entre os dois perfis dele seria a mesma: isso ainda não é tratado")
    for k, (sinais, minhas) in enumerate(grupos.items()):
        Gs = [M if sinais[0] else -M]
        apoios = [_Apoio(principal, w, Gs[0], a, _borda_da_dupla(obra, principal, w, centro, Gs[0], N, v) if _dupla(w) else
                         _face_do_apoio(w, centro, Gs[0], N, v["desvio"]), 1000 * float((np.array(arco.centro) - centro) @ Gs[0]) if no_plano else None,
                         _mesas_em_volta(w, centro, Gs[0], N))]
        for (i, g), sim in zip(dos_outros, sinais[1:]):
            g = g if sim else -g
            # o trecho da viga que sai para o lado destas barras
            qs = [q for q in obra.de[i] if abs(float(((q.origem - centro) @ g))) < 1.0 and max(float((p - centro) @ Gs[0]) for p, _n in _pontas(q)) > 0.10]
            if qs:
                q = min(qs, key=lambda x: _da_reta(x, centro))
                apoios.append(_Apoio(i, q, g, _uni(q.R[:, 0]), _face_do_apoio(q, _pe(q, centro), g, N, v["desvio"]) + 1000 * float((_pe(q, centro) - centro) @ g),
                                     1000 * float((np.array(obra.arcos[i].centro) - centro) @ g) if i in obra.arcos else None))
        if obra.base is not None:
            apoios.append(_Apoio(NA_BASE, None, np.array((0.0, 0.0, 1.0)), Gs[0], 1000.0 * (obra.base.topo - float(centro[2]))))
        _uma_chapa_de_no(obra, v, f, _numero(k), centro, a, Gs[0], N, apoios, minhas, chao)
    if arco is not None and not no_plano:
        _conferir_de_lado(obra, f, principal, centro, a, arco.raio)
    if chao is not None:
        _crescer(obra, f, principal, w, centro, [obra.de[i][0] for i in outros if i in obra.arcos])


def _assentada(obra: _Obra, i: str, q, N):
    """D-4062: a chapa do contraventamento está na tangente do nó dela, e a barra reta de um nó ao outro fica um pouco girada para as duas. A aba que
    se afasta pouco da chapa assenta nela com o aperto. Devolve o perfil girado, em torno do meio da aba, até ela ficar na chapa."""
    if pf.perfil(q.nome).forma in pf.FECHADAS:
        return q                                             # o rasgo do tubo se corta no plano da chapa
    n = np.array([q.R[:, 1] @ N, q.R[:, 2] @ N])
    faces = []
    for a, b in zip(q.secao, np.roll(np.array(q.secao), -1, 0)):
        e = np.array(b) - a
        if (l := float(np.linalg.norm(e))) > CONTATO_MINIMO / 1000 and abs(sobe := float(e @ n) / l) < 0.17:
            faces.append((round(l, 6), sobe, (np.array(a) + b) / 2, e / l))
    if not faces:
        return q
    l, sobe, meio, e = max(faces, key=lambda c: c[:2])
    if 1000 * l / 2 * abs(sobe) > TORCE:
        raise LigacaoInvalida(f"{obra.nome(i)} fica girada {math.degrees(math.asin(abs(sobe))):.1f}° para a chapa deste nó: use mais painéis no "
                              "contraventamento ou gire o perfil (D-4062)".replace(".", ","))
    giro = -math.asin(sobe) * math.copysign(1.0, float(np.array([-e[1], e[0]]) @ n))
    c, s = math.cos(giro), math.sin(giro)
    R = np.column_stack([q.R[:, 0], c * q.R[:, 1] + s * q.R[:, 2], c * q.R[:, 2] - s * q.R[:, 1]])
    return replace(q, R=R, origem=q.origem + (q.R[:, 1:] - R[:, 1:]) @ meio)


def _para_cima(w) -> np.ndarray:
    return w.R[:, 0] if w.R[2, 0] > 0 else -w.R[:, 0]


def _alto(q, O, sobe) -> float:
    """mm, de O até a borda de cima do perfil `q` onde o eixo dele cruza a reta a prumo de O. No perfil curvo é a tangente, que passa por cima da curva."""
    x = q.R[:, 0]
    y = _uni(sobe - float(sobe @ x) * x)
    ao_lado = _uni(x - float(x @ sobe) * sobe)
    eixo = q.origem - float((q.origem - O) @ ao_lado) / float(x @ ao_lado) * x
    meia = max(abs(float(u * (q.R[:, 1] @ y) + z * (q.R[:, 2] @ y))) for u, z in q.secao)
    return 1000 * (float((eixo - O) @ sobe) + meia / math.sqrt(1 - float(x @ sobe) ** 2))


def segue_no_topo(edificio, todas, principal: str, w) -> str:
    """O id da barra, do pilar ou do outro lance do mesmo pilar que continua o perfil `w` do topo dele para cima, vazio sem nenhum."""
    sobe = _para_cima(w)
    ponta = max((p for p, _n in _pontas(w)), key=lambda p: float(p @ sobe))
    perto = [i for i, (t, o) in todas.items() if t == ps.PILAR and math.hypot(o.x - ponta[0], o.y - ponta[1]) < ALEM]
    for i, qs in (_inteiras(edificio, perto) if perto else {}).items():
        for q in qs:
            pe = min((p for p, _n in _pontas(q)), key=lambda p: float(p @ sobe))
            if abs(float((pe - ponta) @ sobe)) < 0.05 and abs(float(q.R[:, 0] @ sobe)) > 0.95:
                return i
    return next((i for i, (t, o) in todas.items() if i != principal and t == ps.BARRA for p, n in ((o.inicio, o.fim), (o.fim, o.inicio))
                 if math.dist(p, ponta) < 0.05 and float((np.array(n) - p) @ sobe) > 0.95 * math.dist(p, n)), "")


def acaba_no_banzo(edificio, todas, principal: str, w, ids, no) -> bool:
    """D-4461: o montante ou o pilar em perfil I tem o topo no nó em que chega a ponta de um banzo reto, e nada segue para cima: ele sobe até cobrir a chapa."""
    topo = max((p for p, _n in _pontas(w)), key=lambda p: p[2])
    return (abs(float(w.R[2, 0])) > EM_PE and pf.perfil(w.nome).forma == "I" and math.dist(topo, no) < ALEM and
            any(todas[i][0] == ps.BARRA and todas[i][1].funcao.startswith("Banzo") for i in ids) and not segue_no_topo(edificio, todas, principal, w))


def _esticar(obra: _Obra, viga: str, apoio: str) -> list[tuple]:
    """AS.4r: o montante ou o pilar que acaba no eixo do banzo curvo entra na ligação dele mais alto, e depois fica no que ela pede (`_crescer`).
    Devolve [(o esticado, como era)]."""
    saida = []
    obra.de[apoio] = list(obra.de[apoio])                    # a lista lida é de todas as ligações (`muitas`)
    for k, w in enumerate(obra.de[apoio]):
        topo = max((p for p, _n in _pontas(w)), key=lambda p: p[2])
        if abs(float(w.R[2, 0])) > EM_PE and any(math.dist(topo, p) < ALEM for _q, p, _n in obra.pontas(viga)) and not segue_no_topo(obra.e, obra.todas, apoio, w):
            obra.de[apoio][k] = replace(w, s1=w.s1 + ALEM) if w.R[2, 0] > 0 else replace(w, s0=w.s0 - ALEM)
            saida.append((obra.de[apoio][k], w))
    return saida


def _crescer(obra: _Obra, f: Feito, principal: str, w, O, perfis=()) -> None:
    """AS.4r: o montante ou o pilar que acaba no eixo do banzo curvo sobe até cobrir as chapas da ligação e os `perfis` que se prendem nele."""
    from estructo.geometria.solidos_metalicos import ESTICA
    sobe = _para_cima(w)
    fim = max(1000 * float((p - O) @ sobe) for p, _n in _pontas(w))
    precisa = max([1000 * float((np.array(c.ponto(x, y, 0.0)) - O) @ sobe) for c in f.chapas.values() for x, y in c.contorno] + [_alto(q, O, sobe) for q in perfis])
    precisa = fim + _acima(precisa + SOBRA_NO_TOPO - fim)
    if precisa <= fim:
        return
    if segue := segue_no_topo(obra.e, obra.todas, principal, w):
        if segue == principal:                               # o lance de cima do mesmo pilar já está atrás da chapa
            return
        raise LigacaoInvalida(f"{obra.nome(principal)} acaba neste nó e {obra.nome(segue)} segue para cima: escolha {obra.nome(segue)} no lugar dele")
    if precisa - fim > 1000 * ESTICA:
        raise LigacaoInvalida(f"a chapa passa demais do topo de {obra.nome(principal)}")
    f.cortar(principal, O + precisa / 1000 * sobe, O + (precisa / 1000 + PARA_FORA) * sobe, sobe)


def _conferir_de_lado(obra: _Obra, f: Feito, principal: str, O, a, raio: float) -> None:
    """AS.4r: a chapa do contraventamento é plana, no plano que tangencia a curva no nó, e o perfil se afasta dela d²/2R a d do nó."""
    d = max(abs(float((np.array(c.ponto(x, y, 0.0)) - O) @ a)) for c in f.chapas.values() for x, y in c.contorno)
    if 1000 * d * d / 2 / raio > FLECHA_NA_CHAPA:
        raise LigacaoInvalida(f"nesta chapa {obra.nome(principal)} se afasta mais de {FLECHA_NA_CHAPA:.0f} mm do plano dela, pela curva: diminua a chapa (D-4061)")


def _onde_chegam(arco, pontas) -> np.ndarray:
    """O encontro das barras no perfil curvo. `pontas`: as duas de cada barra; a que tem as duas nele, como um tirante, vale pela mais perto das outras."""
    def longe(p) -> float:
        return math.dist(p, arco.em(arco.abscissa(p)))
    perto = [[p for p in ps_ if longe(p) < min(map(longe, ps_)) + 0.001] for ps_ in pontas]
    certas = [ps_[0] for ps_ in perto if len(ps_) == 1] or [perto[0][0]]
    meio = np.mean(certas, axis=0)
    return np.mean([min(ps_, key=lambda p: math.dist(p, meio)) for ps_ in perto], axis=0)


def _borda_da_dupla(obra: _Obra, i: str, w, O, G, N, v: dict) -> float:
    """mm, de O até a borda do banzo de dois perfis, do lado das barras."""
    if abs(v["desvio"]) > 0.05:
        raise LigacaoInvalida(f"a chapa fica entre os dois perfis de {obra.nome(i)}: deixe zero em «Deslocar a chapa»")
    altura, _costas = _na_dupla(obra, i, N, v)
    return 1000 * float((_pe(w, O) - O) @ G) + pf.perfil(w.nome).h / 2 * abs(float(altura @ G))


def _no_banzo_duplo(obra: _Obra, v: dict, f: Feito, s: str, O, X, Y, N, ap, borda: float, d_furo, n_das_barras) -> tuple[list, list]:
    """A parte da chapa que fica entre os dois perfis do banzo, que passa inteiro, e os parafusos dele: (cantos, furos), em mm do plano da chapa."""
    altura, costas = _na_dupla(obra, ap.ident, N, v)
    sinal, meio = (1.0 if altura @ Y > 0 else -1.0), 1000 * float((_pe(ap.q, O) - O) @ Y)
    costas, quina = sorted(meio + sinal * c for c in costas), meio + sinal * pf.perfil(ap.q.nome).h / 2
    if v["prender"] == lm.SOLDADA:
        l = (v["pe"] or max(100.0, _acima(3 * (costas[1] - costas[0])))) / 2
        return [np.array([k * l, y]) for k in (-1, 1) for y in (costas[0], ap.face)], []
    f.auto["n_banzo"] = 4 if v["prender"] == lm.NO_BANZO_DUPLO else max(2, math.ceil(1.5 * max(n_das_barras)))
    n, d = v["n_banzo"] or f.auto["n_banzo"], d_furo[0]
    g, centro = v["gabarito_banzo"], sum(costas) / 2
    if pf.perfil(ap.q.nome).forma == "2UC":                  # como na barra em U: a distância entre as duas filas, ou uma só no meio
        filas = [centro - g / 2, centro + g / 2] if g else [centro]
        f.auto["gabarito_banzo"] = filas[-1] - filas[0]
    else:
        filas = [centro if g is None else quina - sinal * g]
        f.auto["gabarito_banzo"] = abs(quina - filas[0])
    na_borda = min(filas[0] - costas[0], costas[1] - filas[-1])
    if na_borda <= 0:
        raise LigacaoInvalida(f"a linha dos furos cai fora de {obra.nome(ap.ident)}")
    if na_borda < lg.borda_minima(d) - 0.5:
        f.avisar(f"{obra.nome(ap.ident)}: furo a {na_borda:.0f} mm da borda da barra; a mínima da NBR 8800 é {lg.borda_minima(d):.0f} mm.")
    xs = [(j - (n - 1) / 2) * v["passo"] for j in range(n)]
    lo, hi = _de_ponta_a_ponta(obra, ap.ident, O, X)
    if xs[0] - lo < lg.borda_minima(d) - 0.5 or hi - xs[-1] < lg.borda_minima(d) - 0.5:
        raise LigacaoInvalida(f"os {n} parafusos no banzo passam da ponta de {obra.nome(ap.ident)}, ou ficam perto demais dela")
    f.parafusar(f"PB{s}", [O + (x * X + y * Y + v["espessura"] / 2 * N) / 1000.0 for x in xs for y in filas], -N, v)
    fundo = max(min(costas[0], quina), filas[0] - borda)
    return [np.array([x, y]) for x in (xs[0] - borda, xs[-1] + borda) for y in (fundo, ap.face)], [(x, y, d_furo[1]) for x in xs for y in filas]


def _de_ponta_a_ponta(obra: _Obra, i: str, O, d) -> tuple[float, float]:
    """mm, de O às duas pontas do perfil inteiro, na direção `d` dele."""
    s = [1000 * float((p - O) @ d) for q in obra.de[i] if abs(float(q.R[:, 0] @ d)) > 0.999 for p, _n in _pontas(q)]
    return min(s), max(s)


def _pe(q, p) -> np.ndarray:
    a = q.R[:, 0]
    return q.origem + float((p - q.origem) @ a) * a


def _da_reta(q, p) -> float:
    """m, da ponta ao eixo do perfil, contando o que ela passa das pontas dele."""
    s, u, v = q.local(p)
    return math.hypot(u, v, max(0.0, q.s0 - s, s - q.s1))


def _na_chapa(b: _Barra, n: int, passo: float, cobre: float, filas: list, borda: float) -> PontaNaChapa:
    """`filas`: onde passam as dos furos, na direção W; vazio na soldada. Os `n` furos são os de cada uma."""
    comeca, w = (b.t + borda, sum(filas) / len(filas)) if filas else (b.t, 0.0)
    return PontaNaChapa(b.ident, b.ponta, tuple(b.E), tuple(b.D), tuple(b.E + comeca * b.D + w * b.W),
                        (n - 1) * passo if filas else cobre, b.largura, *((n, borda) if filas else (0, 0.0)))


def _do_cg(q, w) -> float:
    """mm, do eixo lançado ao centro de gravidade do perfil, na direção `w`."""
    from estructo.aco.secoes import secao
    p, s = pf.perfil(q.nome), secao(q.nome)
    return float((1000 * s.xg - p.b / 2) * (q.R[:, 1] @ w) + (1000 * s.yg - p.h / 2) * (q.R[:, 2] @ w))


def _quina(q, w) -> int:
    """Para que lado de `w` fica a quina da cantoneira vista de frente para a chapa."""
    na_largura, na_altura = float(q.R[:, 1] @ w), float(q.R[:, 2] @ w)
    if _dupla(q):                                            # as mesas da dupla ficam em cima
        return 1 if na_altura > 0 else -1
    return -1 if (na_largura if abs(na_largura) > abs(na_altura) else na_altura) > 0 else 1


def _filas_de_furos(b: _Barra, gabarito: float | None) -> list[float]:
    """mm, na direção W: onde passa cada fila."""
    meio = sum(b.contato) / 2
    if gabarito is None:
        return [meio]
    if b.quina:
        w = (max(b.ws) if b.quina > 0 else min(b.ws)) - b.quina * gabarito
        filas = [w]
    else:
        filas = [meio - gabarito / 2, meio + gabarito / 2] if gabarito else [meio]
    if not b.contato[0] < filas[0] <= filas[-1] < b.contato[1]:
        raise LigacaoInvalida("a linha dos furos cai fora da barra")
    return filas


def _chapas_no_canto(obra: _Obra, apoios: list[str], plano, O, N) -> list:
    """O que a chapa de topo do banzo curvo ocupa no plano da chapa de nó: o canto dos dois perfis se recorta nela."""
    from shapely.geometry import MultiPoint
    if len(apoios) < 2 or apoios[1] not in obra.arcos:
        return []
    ids = {i for x in obra.e.ligacoes_metalicas if x.id != obra.x.id and x.tipo in lm.DE_PONTA and x.pecas[:2] == apoios[1::-1] for i in x.criadas.values()}
    saida = []
    for c in obra.e.chapas_metalicas:
        if c.id in ids and abs(float(np.array(c.normal) @ N)) < 0.01:
            pontos = [np.array(c.ponto(x, y, k * c.espessura / 2000)) for x, y in c.contorno for k in (-1, 1)]
            saida.append(MultiPoint([tuple(plano(p)) for p in pontos]).convex_hull.buffer(FOLGA_NO_CANTO, join_style=2))
    return saida


def _para_que_lado_cai(N, d) -> int:
    """1 ou -1, conforme a barra se inclina no plano da chapa: o mesmo nas duas pontas dela, e contrário nas duas de um X, que assim não se atravessam."""
    n = N if tuple(np.round(N, 6)) > (0.0, 0.0, 0.0) else -N
    e = np.cross(n, (0.0, 0.0, 1.0)) if abs(n[2]) < 0.9 else np.cross((0.0, 1.0, 0.0), n)
    return -1 if float(d @ e) * float(d @ np.cross(n, e)) < -1e-9 else 1


def _comeco_da_redonda(cobre: float) -> float:
    """mm, do começo da chapa de ponta ao rasgo em que a barra redonda entra: passa da chapa de nó."""
    from estructo.aco.ligacao_contravento import ENTRE
    return cobre + 1000 * ENTRE


def _chapa_de_ponta(f: Feito, chave: str, b: _Barra, origem, ao_longo, atraves, cobre: float, aco: str) -> None:
    """`origem`: onde ela começa, no eixo da barra. O rasgo fica aberto na ponta de lá, com a barra soldada nas duas bordas dele, na frente e atrás."""
    m, w = b.redonda.largura / 2, (pf.perfil(b.q.nome).b + FOLGA_DA_REDONDA) / 2
    rasgo = _comeco_da_redonda(cobre)
    fim = rasgo + b.redonda.solda_comprimento
    f.chapa(chave, origem, ao_longo, atraves, [(0.0, -m), (fim, -m), (fim, -w), (rasgo, -w), (rasgo, w), (fim, w), (fim, m), (0.0, m)], b.redonda.t, aco)


def _terminal_do_cabo(f: Feito, chave: str, qual: str, b: _Barra, origem, ao_longo, N, cobre: float, aco: str) -> float:
    """A chapa de olhal, de `origem` para fora da chapa de nó, e as peças compradas que o pino prende nela. Devolve onde o cabo sai do laço, em mm de `origem`."""
    q, atraves = b.redonda, np.cross(N, ao_longo)
    monta = cabos.na_ponta(pf.do_cabo(b.q.nome), cabos.fica_embaixo(float(ao_longo[2]), b.ponta))
    m, n, pino = q.largura / 2, q.nariz / 2, cobre + q.fora
    ombro = cobre + CANTO_DO_OLHAL
    f.chapa(chave, origem, ao_longo, atraves, [(0.0, -m), (ombro, -m), (ombro + m - n, -n), (pino + q.ponta, -n), (pino + q.ponta, n), (ombro + m - n, n), (ombro, m), (0.0, m)],
            q.t, aco, furos=[(pino, 0.0, monta.furo)])
    for nome, x, no_plano in monta.pecas:
        p = cabos.pecas()[nome]
        k = f"{p.prefixo}{qual}"
        f.chapa(k, origem + (pino + x) / 1000.0 * ao_longo, ao_longo, atraves if no_plano else N, p.contorno, p.grossura, p.aco)
        f.chapas[k].oblongos, f.chapas[k].esticador = [(x / 1000, y / 1000, *resto) for x, y, *resto in p.oblongos], nome
    return pino + monta.fim


def _das_minhas(obra, v, chave: str, rotulo: str, minimo: float, barras) -> list:
    """O valor de cada uma das `barras` desta chapa, dado na ordem das peças da ligação."""
    todas = _barras_do_no(obra)
    dados = lm.por_barra(v[chave], len(todas), rotulo, minimo)
    return [None if dados is None else dados[todas.index(b.ident)] for b in barras]


def _em_medidas(casco, meios, passo: float, barras=(), na_base=()):
    """MET.22b11: a chapa justa com os cantos de `passo` em `passo`, medidos do canto entre os dois perfis ou, com um perfil só, do pé dela. A exata, quando
    não há lugar para a redonda. `barras`: os cantos das partes soldadas ou parafusadas das barras, que ela cobre; `na_base`: (direção, mm) até onde vai o pé na chapa
    de base."""
    from shapely.geometry import MultiPoint, Point, Polygon
    (ap, g), *outros = meios
    quadro = np.array([g, [-g[1], g[0]]])                    # para fora do perfil e ao longo dele
    exata = np.array(casco.exterior.coords[:-1]) @ quadro.T
    pe = [y for x, y in exata if x < ap.face + 0.05]
    if len(pe) < 2 or any(abs(float(h @ g)) > 1e-3 for _ap, h in outros):
        return casco
    livres = {1, -1} - {int(math.copysign(1, -float(h @ quadro[1]))) for _ap, h in outros}            # a ponta do pé que não está no canto
    alto, baixo = max(pe), min(pe)
    sobra = _multiplo(alto - baixo, passo) - (alto - baixo)
    pontas = [(ap.face, alto + sobra / len(livres)) if 1 in livres else (ap.face, alto), (ap.face, baixo - sobra / len(livres)) if -1 in livres else (ap.face, baixo)]
    try:
        cantos = medidas_redondas.em_multiplos(MultiPoint([*map(tuple, exata), *pontas]).convex_hull.exterior.coords[:-1], passo)
    except ValueError:
        return casco
    for outro, h in outros:                                  # o canto que entraria no outro perfil fica na face dele
        lado = float(h @ quadro[1])
        cantos = [(x, max(y * lado, outro.face) * lado) for x, y in cantos]
    if na_base:                                              # além do último múltiplo antes do limite, a chapa sobe da base em chanfro
        (e, limite), (outro, h) = na_base, next(m for m in outros if m[0].ident == NA_BASE)
        ate = ap.face + passo * math.floor((limite - ap.face) / passo + 1e-3)
        rente = [(x, y) for x, y in cantos if abs(y * float(h @ quadro[1]) - outro.face) < 0.05]
        if float(np.dot(e, g)) > 0.999 and max(x for x, _y in rente) > ate + 0.05:
            cantos = [q for q in cantos if q not in rente or q[0] <= ate] + [(ate, rente[0][1])]
            lado, fica = float(h @ quadro[1]), MultiPoint(cantos).convex_hull.buffer(0.05)
            cantos += [(ap.face + _multiplo(x - ap.face, passo), (outro.face + passo * math.floor((y * lado - outro.face) / passo + 1e-3)) * lado)
                       for x, y in exata if y * lado > outro.face + passo and not fica.contains(Point(x, y))]        # a quina da barra que o chanfro cortaria
    nova = MultiPoint(cantos).convex_hull
    # o chanfro pode tirar até 1,5 dos 15 mm da margem da barra; mais do que isso, não
    cobre = Polygon(exata).intersection(MultiPoint([tuple(quadro @ q) for q in barras]).convex_hull) if barras else Polygon(exata)
    if nova.geom_type != "Polygon" or not nova.buffer(1.5).contains(cobre):
        return casco
    return Polygon([tuple(np.array(q) @ quadro) for q in nova.exterior.coords[:-1]])


def _rasgos_ate_a_chapa(f, casco, barras, O, X, Y, passo: float, alem: float = 0.0) -> None:
    """A chapa entra no tubo um pouco mais do que a solda pede, pelos cantos redondos ou por outra barra que a alonga: o rasgo da ponta vai, de `passo` em `passo`,
    até `alem` mm depois de onde ela chega."""
    from shapely.geometry import Polygon
    novos = {}
    for b in barras:
        c, w = b.E + b.t * b.D, max(abs(q) for q in b.ws)
        dentro = casco.intersection(Polygon([tuple(c + a * b.D + k * b.W) for a, k in ((0, -w), (1e3, -w), (1e3, w), (0, w))]))
        if not dentro.is_empty:
            ate = max(float((np.array(q) - c) @ b.D) for q in dentro.exterior.coords) + alem
            novos[b.ident] = (_multiplo(ate, passo) if passo else ate) / 1000, b.D[0] * X + b.D[1] * Y
    f.rasgos[:] = [(i, a, _t(np.array(a) + max(novos[i][0], math.dist(a, z)) * novos[i][1]) if i in novos else z, *resto) for i, a, z, *resto in f.rasgos]


def _multiplo(v: float, passo: float) -> float:
    return passo * math.ceil(v / passo - 1e-3)


def _lida_na_chapa(obra, v: dict, i: str, q, k: int, p, dentro, O, X, Y, N, desvio: float) -> _Barra:
    """A barra `i`, de ponta `k` em `p`, no plano da chapa de nó: X e Y a partir de O, em mm."""
    t, soldada = v["espessura"], v["prender"] != lm.PARAFUSADA
    plano, dirs = (lambda x: 1000 * np.array([(x - O) @ X, (x - O) @ Y])), (lambda g: np.array([g @ X, g @ Y]))
    forma = pf.perfil(q.nome).forma
    # faces iguais: o lado sai da direção no edifício, que é a mesma nas duas pontas da barra; o de `N` troca de um nó para o outro e a barra cruzaria a chapa
    # nas típicas (`nos_tipicos`) quem cuida das duas pontas é quem chama
    igual = 1 if obra.tipica or tuple(np.round(N, 6)) > (0.0, 0.0, 0.0) else -1
    D = _uni(dirs(dentro))
    W3 = _uni(np.cross(N, dentro))
    ns = [1000 * float(u * (q.R[:, 1] @ N) + z * (q.R[:, 2] @ N)) for u, z in q.secao]
    ws = [1000 * float(u * (q.R[:, 1] @ W3) + z * (q.R[:, 2] @ W3)) for u, z in q.secao]
    centro = 1000 * float((p - O) @ N)
    if forma == "R":
        if soldada:
            raise LigacaoInvalida(f"{obra.nome(i)} é {'cabo de aço: parafuse a chapa de olhal dele' if pf.do_cabo(q.nome) else 'barra redonda: parafuse a chapa de ponta dela'} na chapa de nó")
        # MET.39b (D-4303): quem encosta na chapa de nó é a chapa de ponta dela, com o eixo da barra no meio da espessura
        from estructo.aco.ligacao_contravento import ponta_do_flexivel
        ponta = ponta_do_flexivel(q.nome)
        meia = ponta.largura / 2
        lado = int(math.copysign(1.0, float(obra.lados[i] @ N))) if i in obra.lados else {lm.FRENTE: 1, lm.ATRAS: -1}.get(v["lado"], igual if obra.tipica else igual * _para_que_lado_cai(N, dentro))
        return _Barra(i, q, k, plano(p), D, dirs(W3), (-meia, meia), (-meia, meia), lado, desvio + lado * (t + ponta.t) / 2 - centro, ponta.largura, redonda=ponta)
    if forma in pf.FECHADAS:
        if not soldada:
            if forma not in ("TR", "TC"):
                raise LigacaoInvalida(f"{obra.nome(i)} é um caixão de dois perfis: solde-o na chapa")
            if i in obra.arcos:
                raise LigacaoInvalida(f"{obra.nome(i)} é tubo: solde na chapa, com o tubo rasgado; a chapa parafusada na ponta dele pede tubo reto (D-4060)")
            from estructo.geometria.ligacoes_tubos import Tubo
            face = int(math.copysign(1.0, float(obra.lados[i] @ N))) if i in obra.lados else {lm.FRENTE: 1, lm.ATRAS: -1}.get(v["lado"]) or igual
            tubo = Tubo.da_ponta(v, ws, face)
            bordas = tubo.bordas(v)
            return _Barra(i, q, k, plano(p), D, dirs(W3), bordas, bordas, 0, tubo.desvio(v, desvio) - centro, bordas[1] - bordas[0], tubo=tubo)
        return _Barra(i, q, k, plano(p), D, dirs(W3), (min(ws), max(ws)), (min(ws), max(ws)), 0, desvio - centro, max(ws) - min(ws))
    if forma in pf.DE_COSTAS:                            # a chapa entre os dois, com a mesma linha de furos nas costas deles
        altura, costas = _na_dupla(obra, i, N, v)
        desce, contato = -_do_cg(q, W3) if v["eixo"] == lm.PELO_CG else 0.0, sorted(c * float(altura @ W3) for c in costas)
        return _Barra(i, q, k, plano(p), D, dirs(W3), (min(ws) + desce, max(ws) + desce), (contato[0] + desce, contato[1] + desce), 0, desvio - centro,
                      contato[1] - contato[0], desce, _quina(q, W3) if forma == "2L" else 0)
    # a face plana de cada lado: o maior trecho reto do contorno no extremo da seção
    faces = {}
    for lado, extremo in ((1, min(ns)), (-1, max(ns))):
        trechos = [sorted((ws[j], ws[(j + 1) % len(ws)])) for j in range(len(ws))
                   if abs(ns[j] - extremo) < 0.05 and abs(ns[(j + 1) % len(ns)] - extremo) < 0.05]
        faces[lado] = max(trechos, key=lambda c: c[1] - c[0]) if trechos else (0.0, 0.0)
    larg = {x: faces[x][1] - faces[x][0] for x in (1, -1)}
    if i in obra.lados:
        lado = int(math.copysign(1.0, float(obra.lados[i] @ N)))
    else:
        lado = {lm.FRENTE: 1, lm.ATRAS: -1}.get(v["lado"]) or (igual if abs(larg[1] - larg[-1]) < 0.05 else max(larg, key=larg.get))
    contato = faces[lado]
    if contato[1] - contato[0] < CONTATO_MINIMO:
        raise LigacaoInvalida(f"{obra.nome(i)} não tem face plana para encostar na chapa " +
                              ("deste lado: mude a posição das barras" if v["lado"] != lm.AUTOMATICO else "nesta posição: gire o perfil"))
    no_extremo = min(ns) if lado > 0 else max(ns)
    desce = -_do_cg(q, W3) if v["eixo"] == lm.PELO_CG else 0.0
    return _Barra(i, q, k, plano(p), D, dirs(W3), (min(ws) + desce, max(ws) + desce), (contato[0] + desce, contato[1] + desce), lado,
                  desvio + lado * t / 2 - centro - no_extremo, contato[1] - contato[0], desce, _quina(q, W3) if forma == "L" else 0)


def _na_normal(b: _Barra, O, N) -> tuple[float, float]:
    """mm, de O: o que a barra ocupa na normal da chapa, já no lugar dela."""
    ns = [u * float(b.q.R[:, 1] @ N) + z * float(b.q.R[:, 2] @ N) for u, z in _secao_mm(b.q)]
    if _dupla(b.q):                                          # o prisma é o da direita: a outra peça é a imagem dele
        ns += [-n for n in ns]
    eixo = 1000 * float((b.q.origem - O) @ N) + b.desvio
    return eixo + min(ns), eixo + max(ns)


def _uma_chapa_de_no(obra, v, f: Feito, s: str, O, a, Y, N, apoios, pontas, chao=None) -> None:
    """`chao`: (para onde sobe o perfil que recebe a chapa, a cota em mm abaixo da qual nada desce)."""
    from shapely.geometry import MultiPoint, Polygon, box
    from shapely.affinity import affine_transform

    X, desvio = _uni(np.cross(Y, N)), v["desvio"]
    if X @ a < 0:                                            # a do outro lado do perfil: o deslocamento é para o mesmo lado das duas
        X, N, desvio = -X, -N, -desvio
    t, d_furo = v["espessura"], _d(v)
    d = d_furo[0]
    soldada, parafusa_o_banzo = v["prender"] != lm.PARAFUSADA, v["prender"] != lm.SOLDADA
    banzo = _dupla(apoios[0].q)

    def dirs(g) -> np.ndarray:
        return np.array([g @ X, g @ Y])

    def plano(x) -> np.ndarray:
        return 1000 * dirs(x - O)
    barras = [_lida_na_chapa(obra, v, i, q, k, p, dentro, O, X, Y, N, desvio) for i, q, k, p, dentro, _w in pontas]
    for ap in apoios:
        if ap.centro is not None:
            ap.C = plano(np.array(obra.arcos[ap.ident].centro))
    # o banzo duplo que chega ao montante como barra vai parafusado, e os tubos, soldados (D-4461)
    parafusadas = {b.ident for b in barras if not soldada or v["prender"] == lm.NO_BANZO_DUPLO and not banzo and _dupla(b.q)}
    if v["prender"] == lm.NO_BANZO_DUPLO and not banzo and not parafusadas:
        raise LigacaoInvalida(f"{obra.nome(apoios[0].ident)} não é de dois perfis: use «{lm.SOLDADA}» em «Barras na chapa»")
    soldadas = [b for b in barras if b.ident not in parafusadas]
    # até onde cada barra recua: a folga até os perfis e até as outras barras
    meios = [(ap, dirs(ap.G)) for ap in apoios]
    curvo2 = {id(ap) for ap in apoios[1:] if ap.centro is not None}
    alem = {id(ap): ENTRA_NA_CURVA if id(ap) in curvo2 else 0.0 for ap in apoios}      # o que passa da face do segundo perfil curvo se corta no fim
    na_normal = {b.ident: _na_normal(b, O, N) for b in barras}
    soldados = [q for q in meios if q[0].ident != NA_BASE or obra.base.solda]
    for b in barras:
        for ap, g in meios:
            sobe = float(b.D @ g)
            if sobe < 0.10:
                raise LigacaoInvalida(f"{obra.nome(b.ident)} corre quase paralela a {obra.nome(ap.ident)}")
            if ap.centro is not None:
                b.t = max(b.t, ap.fora_dele(b, v["folga"]))
                continue
            menor = min(w * float(b.W @ g) for w in b.ws)
            if ap.ident == NA_BASE:
                b.t = max(b.t, (ap.face + obra.base.folga - float(b.E @ g) - menor) / sobe)
                continue
            fora = ap.ate(na_normal[b.ident])
            if fora < 0:                                     # no lado aberto do U a barra para na ponta das mesas
                fora = max(1000 * float((ap.q.origem - O) @ ap.G + y * (ap.q.R[:, 1] @ ap.G) + z * (ap.q.R[:, 2] @ ap.G)) for y, z in ap.q.secao)
            b.t = max(b.t, (fora + v["folga"] - float(b.E @ g) - menor) / sobe)
        if chao is not None:
            g = dirs(chao[0])
            sobe, canto = float(b.D @ g), float(b.E @ g) + min(w * float(b.W @ g) for w in b.ws)
            if canto + b.t * sobe < chao[1]:
                if sobe < 0.10:
                    raise LigacaoInvalida(f"{obra.nome(b.ident)} chega baixo demais: não sobra {obra.nome(apoios[0].ident)} para a chapa")
                b.t = (chao[1] - canto) / sobe
    for i, b in enumerate(barras):
        for c in barras[i + 1:]:
            cos = float(b.D @ c.D)
            ang = math.acos(max(-1.0, min(1.0, cos)))
            if ang < ABERTURA_MINIMA:
                raise LigacaoInvalida(f"{obra.nome(b.ident)} e {obra.nome(c.ident)} chegam quase na mesma direção")
            if b.lado * c.lado == -1:
                continue                                     # uma na frente e a outra atrás da chapa
            hb, hc = (max(abs(w) for w in x.ws) for x in (b, c))
            sen = math.sin(ang)
            if sen > 0.05:
                b.t, c.t = max(b.t, (hc + v["folga"] + hb * cos) / sen), max(c.t, (hb + v["folga"] + hc * cos) / sen)
    borda = v["borda"] if v["borda"] is not None else _borda(d)
    f.auto["borda"] = borda
    recuos, quantos, gabaritos = (_das_minhas(obra, v, c, rotulo, minimo, barras) for c, rotulo, minimo in (
        ("recuos", "Do nó a cada barra", 0.0), ("quantidades", "Parafusos por fila", 1.0), ("gabaritos", "Linha dos furos", 0.0)))
    pontos, furos, retas, comecos, nas_pontas, tubos = [], [], [], [], [], []
    for b, recuo, n, gabarito in zip(barras, recuos, quantos, gabaritos):
        if n is not None and (n != int(n) or n > 30):
            raise LigacaoInvalida("parafusos por fila: use números inteiros até 30")
        n = v["quantidade"] if n is None else int(n)
        b.t = _acima(b.t) if recuo is None else recuo
        cobre = 2 * borda + (n - 1) * v["passo"]
        if b.ident not in parafusadas:
            f.auto["cobre"] = max(f.auto.get("cobre", 0.0), _acima(max(60.0, 1.5 * b.largura)))
            cobre = v["cobre"] or _acima(max(60.0, 1.5 * b.largura))
        cabo = pf.do_cabo(b.q.nome)
        na_ponta = _comeco_da_redonda(cobre) + b.redonda.solda_comprimento if b.redonda and not cabo else cobre
        if cabo:                                             # os terminais das duas pontas
            na_ponta += sum(cabos.na_ponta(cabo, baixo).fim for baixo in (True, False)) + 2 * b.redonda.fora + cobre + b.t
        if 1000 * (b.q.s1 - b.q.s0) < b.t + na_ponta + 20.0:
            raise LigacaoInvalida(f"{obra.nome(b.ident)} é {'curto demais para os terminais do cabo' if cabo else 'curta demais para esta chapa'}")
        rente = lg.borda_do_tubo(max([v["perna"] or 0.0, *lm.pernas_proprias(v).values()])) if soldada and pf.perfil(b.q.nome).forma in pf.FECHADAS else 0.0
        lo, hi = (b.ws[0] - rente, b.ws[1] + rente) if v["forma"] == lm.ENVOLVE else (b.contato[0] - v["margem"], b.contato[1] + v["margem"])
        cantos = [b.E + x * b.D + y * b.W for x in (b.t, b.t + cobre) for y in (lo, hi)]
        pontos += cantos
        retas.append([b.E + x * b.D + y * b.W for x, y in ((b.t, b.ws[0]), (b.t + cobre + 80, b.ws[0]), (b.t + cobre + 80, b.ws[1]), (b.t, b.ws[1]))])
        if recuo is not None:                                # dado na mão: a folga é de quem deu, mas nada bate
            minha = Polygon(retas[-1])
            for ap, g in meios:
                if (b.t < ap.fora_dele(b, 0.0) - 0.05) if ap.centro is not None else min(float(c @ g) for c in retas[-1]) < ap.ate(na_normal[b.ident]) - 0.05:
                    onde = "na placa de base" if ap.ident == NA_BASE else f"em {obra.nome(ap.ident)}"
                    raise LigacaoInvalida(f"{obra.nome(b.ident)} entra {onde}: aumente o recuo dela")
            for c, dela in zip(barras, retas[:-1]):
                if c.lado * b.lado != -1 and minha.intersection(Polygon(dela)).area > 0.5:
                    raise LigacaoInvalida(f"{obra.nome(b.ident)} bate em {obra.nome(c.ident)}: aumente o recuo delas")
        comecos.append(b.E + b.t * b.D)
        if v["forma"] != lm.ENVOLVE:
            for ap, g in soldados:                               # o pé da chapa na face de cada perfil
                pes = [np.array([c[0], ap.na_face(c[0])]) if ap is apoios[0] and ap.centro is not None else c + (ap.face - alem[id(ap)] - float(c @ g)) * g for c in cantos[:2]]
                if ap.ident == NA_BASE:                          # a chapa de nó não passa da borda da chapa de base
                    e = dirs(ap.A)
                    ate = obra.base.alcance(O, ap.A) - DA_BORDA_DA_BASE
                    pes = [q + (min(float(q @ e), ate) - float(q @ e)) * e for q in pes]
                pontos += pes
        filas = []
        if b.ident in parafusadas:
            filas = _filas_de_furos(b, gabarito)
            meus = [b.E + (b.t + borda + j * v["passo"]) * b.D + w * b.W for j in range(n) for w in filas]
            furos += [(float(x), float(y), d_furo[1]) for x, y in meus]
            na_barra = min(filas[0] - b.contato[0], b.contato[1] - filas[-1])
            if na_barra < lg.borda_minima(d) - 0.5:
                f.avisar(f"{obra.nome(b.ident)}: furo a {na_barra:.0f} mm da borda da barra; a mínima da NBR 8800 é {lg.borda_minima(d):.0f} mm.")
            face = b.lado or b.tubo is not None and b.tubo.face or 1          # entre os dois perfis, as cabeças ficam na frente
            cabeca = desvio + face * t / 2
            f.parafusar(f"PF{barras.index(b) + 1}{s}", [O + (x * X + y * Y + cabeca * N) / 1000.0 for x, y in meus], -face * N, v)
        nas_pontas.append(_na_chapa(b, n, v["passo"], cobre, filas, borda))
        comeca = b.t                                         # onde a barra é cortada
        dentro3 = b.D[0] * X + b.D[1] * Y
        ponta3 = b.q.origem + (b.q.s1 if b.ponta else b.q.s0) * b.q.R[:, 0]
        if cabo:                                             # MET.39c (D-4305)
            chave = f"CP{barras.index(b) + 1}{s}"
            nas_pontas[-1] = replace(nas_pontas[-1], chapa=chave, pino=cabos.na_ponta(cabo, cabos.fica_embaixo(float(dentro3[2]), b.ponta)).pino)
            comeca += _terminal_do_cabo(f, chave, f"{barras.index(b) + 1}{s}", b, ponta3 + (b.t * dentro3 + b.desvio * N) / 1000.0, dentro3, N, cobre, v["aco"])
        elif b.redonda:
            comeca += _comeco_da_redonda(cobre)
            chave = f"CP{barras.index(b) + 1}{s}"
            nas_pontas[-1] = replace(nas_pontas[-1], chapa=chave)
            _chapa_de_ponta(f, chave, b, ponta3 + (b.t * dentro3 + b.desvio * N) / 1000.0, dentro3, np.cross(N, dentro3), cobre, v["aco"])
            f.soldar(f"SR{barras.index(b) + 1}{s}", b.ident, [chave], {"perna": round(b.redonda.solda * math.sqrt(2), 2)}, lados=ps.DOIS_LADOS)
        if b.tubo is None:
            f.cortar(b.ident, ponta3 + comeca / 1000 * dentro3, ponta3 - PARA_FORA * dentro3, -dentro3)
        else:                                                # ele começa depois da chapa de nó, quando ela estiver pronta
            tubos.append((barras.index(b) + 1, b, n, filas, borda, cobre))
        f.desvios.append((b.ident, b.ponta, _t((b.desvio * N + b.desce * (b.W[0] * X + b.W[1] * Y)) / 1000.0)))
        if b.ident not in parafusadas and pf.perfil(b.q.nome).forma in ("TR", "TC"):          # o tubo abraça a chapa: as duas paredes se abrem até onde ela entra
            for w in b.ws:
                parede = ponta3 + b.t / 1000 * dentro3 + (b.desvio * N + w * (b.W[0] * X + b.W[1] * Y)) / 1000.0
                f.rasgar(b.ident, parede, parede + cobre / 1000 * dentro3, N, t)
    if banzo:
        entre = _no_banzo_duplo(obra, v, f, s, O, X, Y, N, apoios[0], borda, d_furo, [v["quantidade"] if n is None else int(n) for n in quantos])
        pontos += entre[0]
        furos += entre[1]
    if v["forma"] == lm.ENVOLVE:
        for ap, g in soldados[banzo:]:                               # o trecho soldado, no meio dos começos das barras
            ao_longo = np.array([-g[1], g[0]])
            s0 = float(np.mean([c @ ao_longo for c in comecos]))
            vistos = [float(c @ ao_longo) for c in pontos[:4 * len(barras)]]
            f.auto["pe"] = max(100.0, 10.0 * round(0.08 * (max(vistos) - min(vistos))))
            pe = v["pe"] or f.auto["pe"]
            for placa, para_cima in meios[len(soldados):]:   # D-4502: acima da placa de base em que ela não se solda
                k = float(ao_longo @ para_cima)
                if abs(k) > 0.5:                                 # no pilar; o trecho na viga do canto corre a prumo do outro
                    s0 = max(k * s0, placa.face + pe / 2) / k
            if len(soldados) == 1:
                s0 = medidas_redondas.arredondar(s0, v["medidas"] or 0.0)
            if len(soldados) == 1:                              # no canto de dois perfis, a face do outro corta o que sobra
                lo, hi = _de_ponta_a_ponta(obra, ap.ident, O, ao_longo[0] * X + ao_longo[1] * Y)
                if chao is not None:                         # para cima ele cresce, para baixo não
                    lo, hi = (-math.inf, hi) if float((ao_longo[0] * X + ao_longo[1] * Y) @ chao[0]) < 0 else (lo, math.inf)
                if s0 - pe / 2 < lo - 1.0 or s0 + pe / 2 > hi + 1.0:
                    raise LigacaoInvalida(f"a chapa de nó passa da ponta de {obra.nome(ap.ident)}")
            pontos += [(ap.face - alem[id(ap)]) * g + (s0 + k * pe / 2) * ao_longo if ap.centro is None or id(ap) in curvo2 else np.array([-s0 + k * pe / 2, ap.na_face(-s0 + k * pe / 2)])
                       for k in (-1, 1)]
            if id(ap) in curvo2:                             # o pé inteiro na face: só os pontos de dentro do perfil, depois do corte no arco, o deixavam mais curto (AS.4t)
                pontos += [ap.face * g + (s0 + k * pe / 2) * ao_longo for k in (-1, 1)]
    if len(soldados) > 1:                                    # o canto entre os dois perfis
        (p1, g1), (p2, g2) = soldados[:2]
        canto = np.linalg.solve(np.array([g1, g2]), np.array([p1.face, p2.face - alem[id(p2)]]))
        pontos.append(canto if p1.centro is None else np.array([canto[0], p1.na_face(canto[0])]))
    caixas = _chapas_no_canto(obra, [ap.ident for ap in apoios], plano, O, N)
    for caixa in caixas:                                     # a chapa segue pelo apoio até sair de trás da chapa de topo
        g = meios[1][1]
        x = max((c[0] for c in caixa.exterior.coords), key=lambda x: x * g[0])
        pontos.append(np.array([x + math.copysign(PE_NO_CANTO, g[0]), apoios[0].face]))
        lado = np.array([-g[1], g[0]]) * math.copysign(1.0, g[0])                       # AS.4s: e pelo banzo também, mesmo com a diagonal em pé
        y = max(c[1] for c in caixa.exterior.coords)
        pontos.append(canto + ((y - canto[1]) / lado[1] + PE_NO_CANTO) * lado)
    if apoios[0].centro is not None:                         # do lado de dentro do arco, a borda desce no meio até a face
        pes = [c[0] for c in pontos if abs(c[1] - apoios[0].na_face(c[0])) < 0.01]
        pontos += [np.array([x, apoios[0].na_face(x)]) for x in (np.linspace(min(pes), max(pes), 33) if pes else ())]
    casco = MultiPoint([tuple(p) for p in pontos]).convex_hull
    if v["forma"] == lm.ENVOLVE and v["medidas"] and len(soldados) == 1:
        g = meios[0][1]
        no_apoio = lambda q: (float(q[0] * g[0] + q[1] * g[1]), float(q[1] * g[0] - q[0] * g[1]))  # noqa: E731
        exata = Polygon([no_apoio(q) for q in casco.exterior.coords[:-1]])
        try:
            da_marca, dados = medidas_redondas.ler_cantos(v["cantos"])
            nelas = [no_apoio(q) for q in pontos[:4 * len(barras)]]
            # o detalhe vale para nós com até 1° de diferença: a aba parafusada pode passar um pouco da borda; o tubo precisa dela para o filete
            sobra = 1.0 if soldada else 1.0 + math.tan(math.radians(1.0)) * max(math.hypot(*q) for q in nelas)
            pronta = medidas_redondas.da_conta(dados if da_marca in ("", medidas_redondas.marca(v)) else [], nelas, exata, v["medidas"], sobra)
            cantos = pronta.exterior.coords[:-1] if pronta is not None else medidas_redondas.em_multiplos(exata.exterior.coords[:-1], v["medidas"])
        except ValueError as erro:
            raise LigacaoInvalida(f"cantos da chapa: {erro}") from None
        casco = Polygon([(a * g[0] - b * g[1], a * g[1] + b * g[0]) for a, b in cantos])
    if v["forma"] == lm.RETANGULAR:
        x0, _y0, x1, y1 = casco.bounds
        no_arco = apoios[0].centro is not None
        y0 = min(y for _x, y in entre[0]) if banzo else min(y for _x, y in pontos) if no_arco else apoios[0].face
        f.auto.update(largura=_acima(x1 - x0), altura=_acima(y1 - y0))
        largura, altura = v["largura"] or f.auto["largura"], v["altura"] or f.auto["altura"]
        if len(meios) > 1:
            x0 = x0 if meios[1][1][0] > 0 else x1 - largura
        else:
            x0 = (x0 + x1 - largura) / 2
        if no_arco:                                          # a chapa larga alcança o ponto da face mais longe das barras
            topo, y0 = y0 + altura, min(apoios[0].na_face(x) for x in (x0, x0 + largura, min(x0 + largura, max(x0, 0.0))))
            altura = topo - y0
        casco = box(x0, y0, x0 + largura, y0 + altura)
        if obra.base is not None and not casco.buffer(v["margem"] + 1.0).contains(MultiPoint([tuple(c) for c in pontos[:4 * len(barras)]])):
            f.avisar("Acima da placa de base, as medidas dadas não cobrem a ponta da barra: aumente a largura ou a altura da chapa de nó.")       # D-4502
    for ap, g in meios[banzo:]:                              # nada entra nos perfis, fora a chapa entre os dois perfis do banzo
        if id(ap) in curvo2:
            casco = ap.sem_ele(casco)
            continue
        if ap.centro is not None:
            perto = ap.borda(casco)
            casco = casco.intersection(Polygon([*perto, (perto[-1][0], 1e4), (perto[0][0], 1e4)]))
            continue
        fora = box(ap.face, -1e4, 1e4, 1e4)
        casco = casco.intersection(affine_transform(fora, [g[0], -g[1], g[1], g[0], 0.0, 0.0]))
    for caixa in caixas:
        casco = casco.difference(caixa)
        casco = max(getattr(casco, "geoms", [casco]), key=lambda x: x.area)
    if chao is not None:
        g = dirs(chao[0])
        casco = casco.intersection(affine_transform(box(chao[1], -1e4, 1e4, 1e4), [g[0], -g[1], g[1], g[0], 0.0, 0.0]))
    if casco.is_empty or casco.geom_type != "Polygon" or casco.area < 400.0:
        raise LigacaoInvalida("não sobra chapa entre os perfis e as barras")
    if v["forma"] == lm.JUSTA and v["medidas"] and not banzo and not caixas and not curvo2 and (chao is None or chao[1] == SEM_CHAO):      # o canto do banzo curvo não tem quadro reto
        casco = _em_medidas(casco, meios, v["medidas"], pontos[:4] if len(barras) == 1 else (),
                            next(((dirs(ap.A), obra.base.alcance(O, ap.A) - DA_BORDA_DA_BASE) for ap, _g in soldados if ap.ident == NA_BASE), ()))
        _rasgos_ate_a_chapa(f, casco, soldadas, O, X, Y, v["medidas"])
    elif v["forma"] != lm.JUSTA and soldada:                 # a mesma medida da calculadora (D-3520)
        _rasgos_ate_a_chapa(f, casco, soldadas, O, X, Y, v["medidas"], lg.ALEM_DO_RASGO)
    contorno = [(round(x, 2), round(y, 2)) for x, y in casco.simplify(0.05).exterior.coords[:-1]]
    if Polygon(contorno).exterior.is_ccw is False:
        contorno.reverse()
    _conferir_furos(f, contorno, furos, d)
    f.chapa(f"CH{s}", O + desvio / 1000.0 * N, X, Y, contorno, t, v["aco"])
    f.nos.append(ChapaDeNo(f"CH{s}", tuple((ap.ident, tuple(g), ap.face) for ap, g in soldados), tuple(nas_pontas),
                           next(((tuple(dirs(ap.A)), obra.base.alcance(O, ap.A) - DA_BORDA_DA_BASE) for ap, _g in soldados if ap.ident == NA_BASE), ())))
    if not (banzo and parafusa_o_banzo):
        f.soldar(f"S{s}", apoios[0].ident, [f"CH{s}"], v)
    if obra.base is not None and obra.base.chapa and obra.base.solda:            # a dos critérios já é do conjunto do pilar
        f.soldar(f"SP{s}", obra.base.chapa, [f"CH{s}"], v)
    for j, ap in enumerate([x for x in apoios[1:] if x.ident != NA_BASE], 2):                   # o segundo perfil vem solto da fábrica: solda de obra
        f.soldar(f"S{j}{s}", ap.ident, [f"CH{s}"], v, ps.OBRA)
    if soldadas:
        f.soldar(f"SB{s}", f"CH{s}", [b.ident for b in soldadas], v, v["onde"], ps.DOIS_LADOS)
    if tubos:
        from estructo.geometria.ligacoes_tubos import completar
        for tubo in tubos:
            completar(obra, v, f, s, *tubo, Polygon(contorno), (O, X, Y, N), desvio)
    if f.vista is None:
        x0, _y0, x1, _y1 = casco.bounds
        ap = apoios[0]
        perfil = _retangulo(x0 - 60, x1 + 60, ap.face - 50, ap.face) if ap.centro is None else [
            (float(x), ap.na_face(x) - fundo) for fundo, xs in ((0.0, np.linspace(x1 + 60, x0 - 60, 25)), (50.0, np.linspace(x0 - 60, x1 + 60, 25))) for x in xs]
        f.vista = Vista(contorno, furos, [perfil, *([tuple(map(float, p)) for p in r] for r in retas)], "Chapa de nó, de frente")


# --- enrijecedores ------------------------------------------------------------------------------------------------------
def _enrijecedores(obra: _Obra, v: dict, f: Feito) -> None:
    ident = obra.x.pecas[0]
    for k, (trechos, inicio, eixo) in enumerate(_linhas(obra, ident)):
        s0 = _posicao(obra, ident, v, f, trechos, inicio, eixo)
        if v["posicao"] is None:                             # o grupo fica no meio; a posição é sempre a do primeiro
            s0 -= (v["quantidade"] - 1) / 2 * v["passo"] / 1000.0
            if k == 0:
                f.auto["posicao"] = 1000 * s0
        feitas = []
        for j in range(v["quantidade"]):
            s = s0 + j * v["passo"] / 1000.0
            q = next((q for q in trechos if (q.origem + q.s0 * eixo - inicio) @ eixo - 1e-6 <= s <= (q.origem + q.s1 * eixo - inicio) @ eixo + 1e-6), None)
            if q is None:
                raise LigacaoInvalida("há enrijecedor fora da peça ou dentro de um apoio")
            p, meio = pf.perfil(q.nome), 0.0
            if p.forma not in ("I", "U"):
                raise LigacaoInvalida("o enrijecedor pede perfil I ou U")
            a, b = _alma(q)
            if q.secao1:                                     # MET.36d: a altura de mesa a mesa ali, na face da chapa em que ela é menor (D-3845)
                if abs(v["inclina_altura"]) + abs(v["inclina_largura"]) > 1e-9:
                    raise LigacaoInvalida("no perfil de altura variável o enrijecedor vai no esquadro da peça: zere a inclinação")
                q = _apoio_no_lugar(q, inicio + s * eixo, v["espessura"] / 2000.0)
                baixo, cima = _faces_em(q, 0.0)
                p, meio = _com_altura(q.nome, 1000 * (cima - baixo)), 500 * (cima + baixo)
            us = [u for u, _v in _secao_mm(q)]
            (_bs, ts), (_bi, ti) = pf.mesas_do_i(p)
            cabe, centro = p.h - ts - ti, meio + (ti - ts) / 2
            altura = v["altura"] or math.floor(cabe)
            if altura > cabe + 0.5:
                raise LigacaoInvalida(f"entre as mesas cabem {cabe:.0f} mm de enrijecedor")
            topo = centro + (altura / 2 if v["altura"] is None else cabe / 2)
            por_altura, por_largura = math.tan(v["inclina_altura"]), math.tan(v["inclina_largura"])      # MET.34: o plano s = s0 + y·tan + x·tan
            inclinado = abs(por_altura) + abs(por_largura) > 1e-9
            if inclinado:                                    # as faces da chapa param na mesa e na alma, e não o meio dela
                meia_t = v["espessura"] / 2 * math.hypot(1.0, por_altura, por_largura)
                tira_y, tira_x = (meia_t * abs(t) / (1.0 + t * t) for t in (por_altura, por_largura))
                topo, altura = topo - tira_y, altura - 2 * tira_y
            lados = {lm.DOIS_LADOS: (1, -1), lm.UM_LADO: (1,), lm.OUTRO_LADO: (-1,)}[v["lado"]] if p.forma == "I" else (1,)
            for lado in lados:
                aba = (max(us) - b) if lado > 0 else (a - min(us))
                if p.mesas:                                  # não passa da mesa mais estreita
                    aba = (min(larg for larg, _t in p.mesas) - p.tw) / 2
                largura = v["largura"] or math.floor(aba)
                f.auto.update(largura=float(math.floor(aba)), altura=float(math.floor(cabe)))
                chave = f"EN{j + 1}{'A' if lado > 0 else 'B'}{_numero(k)}"
                o = inicio + s * eixo + (b if lado > 0 else a) / 1000 * q.R[:, 1]
                contorno = _retangulo(0.0, largura, topo - altura, topo, v["chanfro"], (0, 3) if altura > cabe - 5.0 else (3,))
                if inclinado:
                    x0 = (b if lado > 0 else a) + lado * tira_x
                    contorno = [(max(x, tira_x) - tira_x, y) for x, y in contorno]
                    U = _uni(lado * (q.R[:, 1] + por_largura * eixo))
                    N = _uni(np.cross(q.R[:, 1] + por_largura * eixo, q.R[:, 2] + por_altura * eixo))
                    V = np.cross(N, U) * (1.0 if np.cross(N, U) @ q.R[:, 2] > 0 else -1.0)

                    def no_espaco(x, y, q=q, lado=lado, x0=x0):
                        return (lado * x + x0) * (q.R[:, 1] + por_largura * eixo) + y * (q.R[:, 2] + por_altura * eixo)
                    o = inicio + s * eixo + no_espaco(0.0, 0.0) / 1000
                    pts = [no_espaco(x, y) - no_espaco(0.0, 0.0) for x, y in contorno]
                    f.chapa(chave, o, U, V, [(float(d @ U), float(d @ V)) for d in pts], v["espessura"], v["aco"])
                else:
                    f.chapa(chave, o, lado * q.R[:, 1], q.R[:, 2], contorno, v["espessura"], v["aco"])
                feitas.append(chave)
                if f.vista is None:
                    f.vista = Vista([(x + b, y) for x, y in contorno], [], [_secao_mm(q)], "Enrijecedor, na seção do perfil")
        f.soldar(f"S{_numero(k)}", ident, feitas, v)


# --- suporte de terça (MET.9m) --------------------------------------------------------------------------------------------
PASSOU = 0.05                    # m entre os eixos da terça e de quem a recebe, além das duas meias alturas
NA_PONTA = 0.10                  # m: a terça que acaba a esta distância do suporte acaba nele
ENTRE_AS_DUAS = 5.0              # mm, do meio da chapa à ponta de cada uma das duas terças biapoiadas
MESMO_LADO = 0.99
ALEM_DA_PONTA = "A chapa cai além da ponta de"
DE_LADO = "a face de {} que olha para a parede não recebe a chapa: vire o perfil"


@dataclass
class _NoSuporte:
    """Uma terça num suporte, em mm a partir de `O`, com Y na altura dela e N para as costas da alma."""
    ident: str
    barra: object
    s: float                     # m, do início da terça ao suporte
    O: np.ndarray
    X: np.ndarray
    Y: np.ndarray
    N: np.ndarray
    perfis: list                 # os prismas que passam ali: dois no transpasse
    fora: float                  # a face de fora da alma, em N
    dentro: float                # a face do outro lado do pacote de almas
    fundo: float                 # da mesa de baixo, em Y

    @property
    def ponta(self) -> int | None:
        return 0 if self.s < NA_PONTA else 1 if self.barra.comprimento - self.s < NA_PONTA else None


def _cruza(p, x, q, a) -> tuple[float, float]:
    """(m ao longo de x, distância) do ponto da reta p + s·x mais perto da reta q + t·a."""
    w, c = np.asarray(p, float) - q, float(x @ a)
    s = (c * float(w @ a) - float(w @ x)) / (1.0 - c * c)
    d = w + s * x
    return s, float(np.linalg.norm(d - float(d @ a) * a))


def _quem_apoia(terca, prismas) -> tuple[float, object] | None:
    """(m do início da terça, o trecho do apoio) onde os dois se cruzam; None se não se cruzam."""
    p, L = np.array(terca.inicio, float), terca.comprimento
    x = (np.array(terca.fim, float) - p) / L
    achados = []
    for w in prismas:
        a = w.R[:, 0]
        if abs(float(x @ a)) > 0.87:
            continue
        s, longe = _cruza(p, x, w.origem, a)
        t = float((p + s * x - w.origem) @ a)
        if -NA_PONTA <= s <= L + NA_PONTA and w.s0 - NA_PONTA <= t <= w.s1 + NA_PONTA and longe <= PASSOU + (pf.perfil(w.nome).h + pf.perfil(terca.perfil).h) / 2000:
            achados.append((longe, s, w))
    return min(achados, key=lambda c: c[0])[1:] if achados else None


def _ler_no_suporte(nome: str, barra, da_terca, s: float) -> _NoSuporte:
    from estructo.modelo import barras_metalicas as bm
    X, largura, Y = (np.array(e, float) for e in bm.eixos_locais(barra.inicio, barra.fim, barra.angulo))
    Y = -Y if Y[2] < 0 else Y                                   # girada 180° para virar a alma, ela continua em cima de quem a recebe
    dentro_dela = min(max(s, 1e-6), barra.comprimento - 1e-6)
    perfis = [q for q in da_terca if -1e-6 <= dentro_dela - float((q.origem - np.array(barra.inicio)) @ X) <= q.s1 + 1e-6]
    if not perfis:
        raise LigacaoInvalida(f"{nome} não chega ao suporte")
    O = perfis[0].origem + (np.array(barra.inicio, float) + s * X - perfis[0].origem) @ X * X               # no eixo do perfil, na posição dele
    if barra.funcao == bm.LONGARINA:                            # a altura vai do pilar para fora da parede
        sai = float((O - np.array(barra.inicio)) @ Y)
        if abs(sai) < 0.01:
            raise LigacaoInvalida(f"{nome} está no eixo do pilar: ponha as longarinas por fora dos pilares no fechamento")
        Y = -Y if sai < 0 else Y
    a0, a1 = _alma(perfis[0])
    us = [u for u, _v in _secao_mm(perfis[0])]
    sinal = -1.0 if a0 - min(us) < max(us) - a1 + 0.01 else 1.0  # as costas do U; no tubo, o mesmo lado do U sem virar
    N = sinal * largura
    faces = [(1000 * float((q.origem - O) @ N) + sinal * a) for q in perfis for a in _alma(q)]
    return _NoSuporte("", barra, s, O, X, Y, N, perfis, max(faces), min(faces), min(v for q in perfis for _u, v in _secao_mm(q)))


def _topo_do_apoio(w, p, Y) -> float | None:
    """mm, de p à última saída do apoio na direção Y; None quando a reta não passa por ele."""
    from shapely.geometry import LineString
    q, g = w.local(p)[1:], np.array([Y @ w.R[:, 1], Y @ w.R[:, 2]])
    # a chapa do pilar I de lado sai da borda das mesas, e não da alma
    corte = (w.poligono.envelope if abs(float(w.R[2, 0])) > 0.7 and pf.perfil(w.nome).forma == "I" else w.poligono).intersection(LineString([q - g, q + g]))
    ts = [float((np.array(c) - q) @ g) / float(g @ g) for parte in getattr(corte, "geoms", [corte]) if not parte.is_empty for c in parte.coords]
    return 1000.0 * max(ts) if ts else None


def _em_baixo_da_terca(t: _NoSuporte, w) -> float:
    """mm: o alto do apoio embaixo da terça, o maior entre o eixo dela e as bordas da mesa que ficam sobre ele."""
    if abs(float(t.Y @ w.R[:, 0])) > 0.7:
        raise LigacaoInvalida("o suporte vai em cima de uma viga ou de um banzo, com a alma da terça de pé sobre ele")
    largura = t.perfis[0].R[:, 1]
    us = [1000 * float((q.origem - t.O) @ largura) + u for q in t.perfis for u, _v in _secao_mm(q)]
    achados = []
    for u in (0.0, min(us), max(us)):
        p = t.O + u / 1000.0 * largura
        topo = _topo_do_apoio(w, p, t.Y)
        if topo is not None and (u == 0.0 or w.s0 <= w.local(p + topo / 1000.0 * t.Y)[0] <= w.s1):
            achados.append(topo)
    if not achados:
        raise LigacaoInvalida("a terça não passa por cima de quem a recebe")
    return max(achados)


def _sobe(obra: _Obra, t: _NoSuporte) -> float:
    """mm que a terça sobe do eixo para passar por cima de todos os apoios em que tem suporte: ela continua reta."""
    saida = 0.0
    for m in (*(m for m in obra.e.ligacoes_metalicas if m.id != obra.x.id), obra.x):
        apoio, tercas = lm.no_suporte(m)
        if t.ident not in tercas or apoio not in obra.todas:
            continue
        try:
            achado = _quem_apoia(t.barra, _inteiras(obra.e, [apoio])[apoio])
            if achado is None:
                continue
            aqui = _ler_no_suporte(t.barra.nome, t.barra, obra.de[t.ident], achado[0])
            aqui.ident = t.ident
            v = lm.conferir(m.tipo, m.parametros)               # a de perfil I encosta na viga ou no calço
            saida = max(saida, _em_baixo_da_terca(aqui, achado[1]) + float(v["folga"] if m.tipo != lm.SOBRE else v["espessura"] or 0.0) - aqui.fundo)
        except LigacaoInvalida:
            continue                                         # o motivo sai quando se refaz aquele suporte
    return round(saida, 3)


def _mesa_do_apoio(obra, apoio: str, w, Y, da_longarina: bool) -> tuple[float, object]:
    """(m, a largura da face que recebe a chapa; o vão entre as mesas do pilar de lado). No pilar e no montante, a face que olha para fora da parede."""
    from estructo.aco import chapa_entre_mesas as em
    from estructo.aco import suporte_terca as st
    if not da_longarina:
        return st.mesa_do_apoio(w.nome, float(getattr(obra.todas[apoio][1], "angulo", 0.0))), None
    if abs(float(Y @ w.R[:, 0])) > 0.7:
        raise LigacaoInvalida("a longarina se apoia na face de um pilar ou montante, e não na ponta dele")
    giro = math.atan2(float(Y @ w.R[:, 1]), float(Y @ w.R[:, 2]))
    mesa, entre = st.mesa_do_apoio(w.nome, giro), None
    if pf.perfil(w.nome).forma in ("I", "U", "Ue") and not mesa:
        entre = em.do_perfil(w.nome) if abs(math.sin(giro)) > 0.99 else None
        if entre is None:
            raise LigacaoInvalida(DE_LADO.format(obra.nome(apoio)))
    return mesa, entre


def _suporte(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.aco import dobrados as do
    from estructo.aco import parafusos_transpasse as pt
    from estructo.aco import suporte_terca as st
    from estructo.aco.secoes import secao
    apoio, *ids = obra.x.pecas
    da_longarina = obra.x.tipo == lm.SUPORTE_DA_LONGARINA

    def diz(texto: str) -> str:
        return lm.na_parede(texto) if da_longarina else texto
    if len(ids) > 2:
        raise LigacaoInvalida(diz("o suporte recebe uma terça ou as pontas de duas"))
    tercas = []
    for i in ids:
        if obra.tipo(i) != ps.BARRA or pf.perfil(obra.todas[i][1].perfil).familia not in pf.NA_CHAPA_DO_SUPORTE:
            em_i = not da_longarina and obra.tipo(i) == ps.BARRA and pf.perfil(obra.todas[i][1].perfil).forma == "I"
            raise LigacaoInvalida(diz(f"{obra.nome(i)} não é terça de perfil dobrado U ou Ue nem de tubo quadrado ou retangular" +
                                      (": a de perfil I se apoia pela mesa de baixo, em «Viga sobre o apoio»" if em_i else "")))
        if (obra.todas[i][1].funcao == "Longarina") != da_longarina:
            raise LigacaoInvalida(f"use o suporte de {'terça' if da_longarina else 'longarina'} para {obra.nome(i)}")
        achado = _quem_apoia(obra.todas[i][1], obra.de[apoio])
        if achado is None:
            raise LigacaoInvalida(f"{obra.nome(i)} não se apoia em {obra.nome(apoio)}")
        t = _ler_no_suporte(obra.nome(i), obra.todas[i][1], obra.de[i], achado[0])
        t.ident = i
        tercas.append((t, achado[1]))
    (a, w), b = tercas[0], tercas[-1][0]
    if len(tercas) == 2:
        if a.ponta is None or b.ponta is None or math.dist(a.O, b.O) > NA_PONTA:
            raise LigacaoInvalida(diz("duas terças só dividem o suporte em que as duas acabam"))
        if abs(float(a.X @ b.X)) < MESMO_LADO or min(float(a.Y @ b.Y), float(a.N @ b.N)) < MESMO_LADO:
            raise LigacaoInvalida(diz("as duas terças do suporte têm de estar alinhadas, com as costas da alma para o mesmo lado"))
    O, X, Y, N = a.O, a.X, a.Y, a.N
    d, furo = _d(v)
    pontas = []                                                 # (terça, para que lado ela sai da chapa, quanto sobe, a conta do suporte)
    for t, _w in tercas:
        lado = 0.0 if len(tercas) == 1 else math.copysign(1.0, float((1 if t.ponta == 0 else -1) * (t.X @ X)))
        conta = st.Ponta(tuple(secao(q.nome) for q in t.perfis), d / 1000.0, v["classe"], v["quantidade"], (v["passo"] or 0.0) / 1000.0,
                         lado * (v["borda"] + ENTRE_AS_DUAS) / 1000.0, v["borda"] / 1000.0)
        if v["nervura"] == lm.NERVURA_CENTRAL and len(tercas) == 1:
            t_ = v["espessura"]
            f.auto["gabarito"] = 1000 * st.colunas_automaticas(d / 1000.0, v["t_nervura"] / 1000.0, (v["perna"] or max(5.0, lg.perna_minima(t_))) / 1000.0)
            conta = replace(conta, entre_colunas=(v["gabarito"] or f.auto["gabarito"]) / 1000.0)
        pontas.append((t, lado, _sobe(obra, t), conta))
    if len(tercas) == 2 and pontas[0][1] == pontas[1][1]:
        raise LigacaoInvalida(diz("as duas terças saem para o mesmo lado do suporte"))
    # a chapa: do alto do apoio para cima, encostada nas costas da alma
    face = max(1000 * float((t.O - O) @ N) + t.fora for t, *_r in pontas)
    if len(tercas) == 2 and abs(sum(k * (1000 * float((t.O - O) @ N) + t.fora) for k, (t, *_r) in zip((1, -1), pontas))) > 0.5:
        f.avisar(diz("As almas das duas terças não estão no mesmo plano: a mais recuada pede calço na chapa."))
    t_ = v["espessura"]
    meios = [O + (face + t_ / 2) / 1000.0 * N]
    formas = {(pf.perfil(q.nome).forma, pf.perfil(q.nome).b) for t, *_r in pontas for q in t.perfis}
    tubo = any(c.tubo for *_r, c in pontas)
    if tubo:                                                    # a segunda chapa, do outro lado do tubo (D-4072)
        if any(t.barra.transpasses for t, *_r in pontas):
            raise LigacaoInvalida("a terça de tubo não leva transpasse: tire-o ou use perfil U ou Ue")
        if len(formas) > 1:
            raise LigacaoInvalida(diz("as duas terças do suporte têm de ser de tubo da mesma largura, para as duas chapas encostarem nelas"))
        if v["nervura"] in lm.NERVURAS:
            raise LigacaoInvalida(diz("a terça de tubo leva duas chapas, uma de cada lado, sem nervura: use a chapa mais grossa"))
        meios.append(O + (min(1000 * float((t.O - O) @ N) + t.dentro for t, *_r in pontas) - t_ / 2) / 1000.0 * N)
    pes = [_topo_do_apoio(w, q, Y) for q in meios]
    if None in pes:
        raise LigacaoInvalida(f"a chapa não toca {obra.nome(apoio)}")
    meio, pe = meios[0], min(pes)
    fora = 2 * d, float(lg.borda_minima(d))
    furos = []
    for t, _lado, sobe, conta in pontas:
        alto = 1000 * float((t.O - O) @ Y) + sobe
        furos += [(1000 * x, alto + (k - (conta.parafusos - 1) / 2) * 1000 * conta.passo, furo) for x in conta.colunas for k in range(conta.parafusos)]
    mesa, entre = _mesa_do_apoio(obra, apoio, w, Y, da_longarina)
    f.auto.update(passo=1000 * pontas[0][3].passo, largura=1000 * st.largura_automatica([c for *_r, c in pontas], mesa),
                  altura=_acima(max(y for _x, y, _d0 in furos) + max(fora) - pe - 1e-3))
    f.auto["perna"] = max(5.0, lg.perna_minima(t_))              # a do cálculo do suporte
    largura, altura = v["largura"] or f.auto["largura"], v["altura"] or f.auto["altura"]
    contornos = [_retangulo(-largura / 2, largura / 2, q, pe + altura) for q in pes]
    _conferir_furos(f, contornos[pes.index(max(pes))], furos, d)
    if entre is not None:
        from estructo.aco import chapa_entre_mesas as em
        contornos = [em.contorno(entre, largura, q, pe + altura) for q in pes]
        if v["nervura"] in lm.NERVURAS:
            raise LigacaoInvalida(f"{obra.nome(apoio)} está de lado para a parede, e a nervura não tem onde se apoiar: use a chapa mais grossa")
    for k, (q, contorno) in enumerate(zip(meios, contornos, strict=True)):
        f.chapa(f"CH{_numero(k)}", q, X, Y, contorno, t_, v["aco"])
        f.soldar(f"S{_numero(k)}", apoio, [f"CH{_numero(k)}"], {**v, "perna": v["perna"] or f.auto["perna"]})
    if not all(w.s0 - 1e-3 <= w.local(q + p / 1000.0 * Y)[0] <= w.s1 + 1e-3 for q, p in zip(meios, pes, strict=True)):
        f.avisar(f"{ALEM_DA_PONTA} {obra.nome(apoio)}: prolongue-a" + (" ou afaste a terça da ponta." if tubo and not da_longarina else "." if tubo else f" ou vire a alma da {'longarina' if da_longarina else 'terça'} para o outro lado."))
    nervuras = []
    if v["nervura"] in lm.NERVURAS:
        nervuras = _nervuras(obra, v, f, w, O + (face + t_) / 1000.0 * N, (X, Y, N), largura, altura, pe + altura, furos,
                             len(tercas) == 1 and v["nervura"] == lm.COM_NERVURA)
    for x in (-largura / 2, largura / 2):
        na_borda = _topo_do_apoio(w, meio + x / 1000.0 * X, Y)
        if na_borda is None or abs(na_borda - pes[0]) > 3.0:
            f.avisar(f"A chapa de {largura:.0f} mm passa da mesa de {obra.nome(apoio)}, e a solda não pega na largura toda.")
            break
    for k, (t, _lado, sobe, conta) in enumerate(pontas):
        s = _numero(k)
        folga = sobe + t.fundo - _em_baixo_da_terca(t, w)
        if folga > v["folga"] + 1.0:
            f.avisar(f"{t.barra.nome} fica a {folga:.0f} mm de {obra.nome(apoio)}, mais que a folga de {v['folga']:.0f} mm: outro apoio dela é mais alto.")

        def na_alma(x, zs, t=t, sobe=sobe):
            return [t.O + (((t.dentro + t.fora) / 2 if tubo else t.dentro) * N + x * t.X + (sobe + z) * Y) / 1000.0 for z in zs]
        lugares = []
        for c in conta.colunas:
            x = 1000 * c * float(np.sign(X @ t.X)) - 1000 * float((t.O - O) @ t.X)
            lugares += na_alma(x, [y - 1000 * float((t.O - O) @ Y) - sobe for x0, y, _d0 in furos if abs(x0 - 1000 * c) < 1e-6])
        f.parafusar(f"PF{s}", lugares, N, v, atravessa=tubo)
        if sobe or da_longarina:                                # a longarina já está no lugar: o zero diz que a ponta dela está pronta
            f.desvios.append((t.ident, lm.INTEIRA, _t(sobe / 1000.0 * Y)))
        if t.ponta is not None:                                 # acaba na distância do furo à ponta ou, com a vizinha, junto dela
            passa = (t.s + t.barra.ponta_inicio if t.ponta == 0 else t.barra.comprimento - t.s + t.barra.ponta_fim) * 1000
            ate = v["borda"] + 500 * conta.entre_colunas if len(pontas) == 1 else -ENTRE_AS_DUAS
            avanca = ate - passa if len(pontas) == 2 else max(0.0, ate - passa)
            f.desvios.append((t.ident, t.ponta, _t(avanca / 1000.0 * (t.X if t.ponta else -t.X))))
        if "no_transpasse" in v and len(t.perfis) > 1 and (quem := next((c for c in t.barra.transpasses if abs(c[0] - t.s) < NA_PONTA), None)):
            n = v["no_transpasse"]
            passo = 1000 * pt.distancia_automatica(d / 1000.0, n, min(do.alma_plana(secao(q.nome)) for q in t.perfis)) if n > 1 else 0.0
            zs = [(j - (n - 1) / 2) * passo for j in range(n)]
            for chave, x in (("PA", -1000 * quem[1] + v["borda"]), ("PD", 1000 * quem[2] - v["borda"])):
                f.parafusar(chave, na_alma(x + 1000 * (quem[0] - t.s), zs), N, v)
    f.vista = Vista(contorno, furos, [_retangulo(-largura / 2 - 60, largura / 2 + 60, pe - 40, pe), *nervuras,
                                      *([(x, y + sobe) for x, y in _retangulo(*lados_, t.fundo, -t.fundo)] for t, lado, sobe, _c in pontas
                                        for lados_ in [(-largura / 2 - 60, largura / 2 + 60) if not lado else
                                                       tuple(sorted((lado * ENTRE_AS_DUAS, lado * (largura / 2 + 60))))])], "Chapa do suporte, vista de lado")


SOBRA_DO_CHANFRO = 10.0          # mm que ficam retos em cada lado da nervura


def _nervuras(obra: _Obra, v: dict, f: Feito, w, atras, eixos, largura: float, altura: float, topo: float, furos, duas: bool) -> list:
    """Do lado oposto ao da terça, da mesa ao alto da chapa: uma no meio, entre as duas terças ou as duas colunas de parafusos (D-4070), ou uma de cada lado deles (D-3327). `atras`: o ponto
    do eixo na face de trás da chapa; o pé acompanha a mesa, que na cumeeira desce. Devolve o contorno de cada uma na vista da chapa, em mm."""
    from estructo.aco import suporte_terca as st
    X, Y, N = eixos
    apoio, t, c = obra.x.pecas[0], v["t_nervura"], v["c_nervura"]
    mesa, _entre = _mesa_do_apoio(obra, apoio, w, Y, obra.x.tipo == lm.SUPORTE_DA_LONGARINA)
    fora = 1000 * st.lugar_das_nervuras(largura / 1000, mesa, t / 1000) if duas else 0.0
    porca = t / 2 + (v["perna"] or f.auto["perna"]) + _d(v)[0]
    if duas and fora <= 0 or any(abs(abs(x) - fora) < porca - 1e-3 for x, _y, _d0 in furos):
        raise LigacaoInvalida("a nervura não deixa lugar para a porca: alargue a chapa ou tire a nervura")
    cx, cy, canto = lm.chanfros_da_nervura(v)
    f.auto.update(chanfro_x=lm.chanfros_da_nervura({**v, "chanfro_x": None})[0], chanfro_y=cx)
    if (cx > 0) != (cy > 0):
        raise LigacaoInvalida("o chanfro no alto da nervura pede as duas medidas")
    chaves = []
    for k, x in enumerate((-fora, fora) if duas else (0.0,)):
        o = atras + x / 1000.0 * X
        pes = [_topo_do_apoio(w, o + s / 1000.0 * N, Y) for s in (0.0, c)]
        if None in pes:
            raise LigacaoInvalida(f"a nervura não toca {obra.nome(apoio)}")
        if not w.s0 - 1e-3 <= w.local(o + (c * N + pes[1] * Y) / 1000.0)[0] <= w.s1 + 1e-3:
            f.avisar(f"{ALEM_DA_PONTA} {obra.nome(apoio)} com a nervura: prolongue-a ou vire a alma da terça para o outro lado.")
        chaves.append(f"NE{_numero(k)}")
        if cx > c - SOBRA_DO_CHANFRO or canto > c - SOBRA_DO_CHANFRO or max(pes) + canto + cy > topo - SOBRA_DO_CHANFRO:
            raise LigacaoInvalida("o chanfro é maior que a nervura")
        no_pe = [(0.0, pes[0] + canto), (canto, pes[0] + canto / c * (pes[1] - pes[0]))] if canto else [(0.0, pes[0])]
        no_alto = [(c, topo - cy), (c - cx, topo)] if cx else [(c, topo)]
        f.chapa(chaves[-1], o, N, Y, [*no_pe, (c, pes[1]), *no_alto, (0.0, topo)], t, v["aco"])
    solda = {**v, "perna": v["perna"] or f.auto["perna"]}
    f.soldas["S"].secundarias.extend(chaves)
    f.soldar("SN", "CH", chaves, solda)
    return [_retangulo(x - t / 2, x + t / 2, topo - altura, topo) for x in ((-fora, fora) if duas else (0.0,))]


def _de_portico(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.ligacoes_portico import fazer
    fazer(obra, v, f)


def _montada(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.ligacao_montada import fazer
    fazer(obra, v, f)


def _reforco(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.reforco_da_alma import fazer
    fazer(obra, v, f)


def _no_encontro(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.recorte_no_encontro import recortar
    recortar(obra, v, f)


def _na_ponta(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.recorte_na_ponta import recortar
    recortar(obra, v, f)


def _abertura(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.abertura_na_alma import abrir
    abrir(obra, v, f)


def _cantoneira(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.cantoneira_nas_almas import fazer
    fazer(obra, v, f)


def _de_assento(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria import ligacoes_assento as la
    (la.em_assento if obra.x.tipo == lm.ASSENTO else la.por_cima)(obra, v, f)


def _nas_mesas(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.ligacoes_mesas import fazer
    fazer(obra, v, f)


def _de_contravento(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria import ligacoes_de_contravento as lc
    (lc.cruzar if obra.x.tipo == lm.CRUZAMENTO else lc.em_volta)(obra, v, f)


def _tampa(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.ligacoes_tampa import fazer
    fazer(obra, v, f)


def _duas_vigas(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.ligacoes_duas_vigas import fazer
    fazer(obra, v, f)


def _travejamento(obra: _Obra, v: dict, f: Feito) -> None:
    from estructo.geometria.travejamento import fazer
    fazer(obra, v, f)


_DO_TIPO = {lm.TRAVEJAMENTO: _travejamento, lm.TAMPA: _tampa, lm.DUAS: _duas_vigas, lm.MESAS: _nas_mesas, lm.CRUZAMENTO: _de_contravento, lm.EM_VOLTA: _de_contravento, lm.ASSENTO: _de_assento, lm.SOBRE: _de_assento, lm.BASE: _base, lm.TOPO: _topo, lm.VIGA_SOLDADA: _viga_soldada, lm.SIMPLES: _simples, lm.CANTONEIRAS: _cantoneiras, lm.CANTONEIRA: _cantoneira, lm.TALAS: _talas, lm.EMENDA_TOPO: _emenda_de_topo, lm.NO: _no,
            lm.ENRIJECEDORES: _enrijecedores, lm.JOELHO: _de_portico, lm.CUMEEIRA: _de_portico,
            lm.SUPORTE: _suporte, lm.SUPORTE_DA_LONGARINA: _suporte, lm.ENCONTRO: _no_encontro, lm.NA_PONTA: _na_ponta, lm.ABERTURA: _abertura, lm.REFORCO: _reforco,
            lm.MONTADA: _montada}


def gerar(edificio, x: lm.LigacaoMetalica, lados: dict | None = None, base: Base | None = None, ve_a_placa: bool = True) -> Feito:
    """Tudo o que a ligação cria; `LigacaoInvalida` com o motivo quando ela não cabe. `lados`: na chapa de nó, barra → direção, no edifício, do lado
    da chapa em que ela fica, no lugar do parâmetro; dado, mesmo vazio, a barra de faces iguais que ele não traz fica na frente.
    `base`: na chapa de nó no pé do pilar, a chapa de base em que ela também se solda ou que ela não atravessa. `ve_a_placa` falso: como se não houvesse nenhuma."""
    v = lm.conferir(x.tipo, x.parametros)
    minimas = 1 if x.tipo in (*lm.DE_UMA_PECA, *lm.DE_EMENDA, lm.TRAVEJAMENTO, lm.MONTADA) else 4 if x.tipo == lm.EM_VOLTA else 3 if x.tipo == lm.DUAS else 2
    if len(x.pecas) < minimas:
        raise LigacaoInvalida("escolha o apoio e as duas vigas, uma de cada lado dele" if x.tipo == lm.DUAS else
                              "escolha a viga ou a barra e o apoio dela" if x.tipo in (*lm.DE_PONTA, lm.SOBRE) else
                              "escolha a terça e a viga ou o banzo que a recebe" if x.tipo == lm.SUPORTE else
                              "escolha a longarina e o pilar ou montante que a recebe" if x.tipo == lm.SUPORTE_DA_LONGARINA else
                              "escolha a viga e o pilar" if x.tipo == lm.JOELHO else
                              "escolha o pilar e as vigas que chegam às mesas dele" if x.tipo == lm.REFORCO else "escolha as duas vigas da cumeeira" if x.tipo == lm.CUMEEIRA else
                              "escolha o pilar, as duas vigas e a barra horizontal" if x.tipo == lm.EM_VOLTA else
                              "escolha as duas barras que se cruzam" if x.tipo == lm.CRUZAMENTO else
                              "escolha as peças da ligação")
    nas_abas = x.tipo == lm.NO and v["no_banzo"] == lm.NAS_ABAS and "no_banzo" in lm.valendo(x.tipo, v)
    if x.tipo != lm.TRAVEJAMENTO and not nas_abas and any(b.id in x.pecas and pf.perfil(b.perfil).forma == "2LU" for b in edificio.barras_metalicas):
        raise LigacaoInvalida("as duas cantoneiras em U se soldam por dentro das mesas dos banzos, sem esta ligação: para usá-la, ponha uma cantoneira só")
    if x.tipo == lm.NO and ve_a_placa and base is None and lados is None:
        from estructo.aco import base_do_no as bn
        if (placa := bn.lancada(edificio, x.pecas[0])) is not None:
            return bn.na_lancada(edificio, x, placa)
    f = Feito()
    _ja_apoiada(edificio, x)
    obra = _Obra(edificio, x)
    obra.lados, obra.base, obra.tipica = lados or {}, base, lados is not None
    _DO_TIPO[x.tipo](obra, v, f)
    for w, antes in obra.esticados:
        for e in _encontros(obra, *x.pecas[:2]):
            if e.w is w:
                _crescer(obra, f, x.pecas[1], antes, _pe(w, e.o), [e.q])
    if x.tipo in _LEEM_O_EIXO["viradas"]:
        viradas = {i for i in x.viradas if i in obra.de and _igual_dos_dois_lados(obra.de[i][0], (1.0, 1.0, -1.0))}
        f.recortes = [(i, a, b, -v1, -v0, *raio) if i in viradas else (i, a, b, v0, v1, *raio) for i, a, b, v0, v1, *raio in f.recortes]
    if lm.PROPRIAS in lm.valendo(x.tipo, v):
        _com_a_perna_propria(x, lm.pernas_proprias(v), f)
    _no_que_a_tampa_tirou(edificio, x, f)
    if x.tipo == lm.BASE:                                    # MET.20z
        from estructo.geometria.ligacoes_reforcos import dar_lugar_ao_no
        dar_lugar_ao_no(edificio, x, f)
    from estructo.geometria.reforco_da_alma import apoiar_nas_chapas
    apoiar_nas_chapas(edificio, x, f)
    if x.tipo != lm.TAMPA:
        from estructo.geometria.ligacoes_tampa import sem_a_tampa
        sem_a_tampa(edificio, x, f)
    return f


def nome_na_ligacao(x: lm.LigacaoMetalica, chave: str) -> str:
    """P1, P2… no lugar do id de uma peça da ligação; o resto, a chave da macro. Assim a perna própria vale também na cópia e na escrava."""
    return f"P{x.pecas.index(chave) + 1}" if chave in x.pecas else chave


def _com_a_perna_propria(x: lm.LigacaoMetalica, pernas: dict, f: Feito) -> None:
    """MET.36d: a solda mudada sozinha no desenho. A que junta várias peças se divide quando só algumas têm perna própria."""
    for chave, s in list(f.soldas.items()):
        if s.tipo != ps.FILETE:
            continue
        grupos: dict[float, list[str]] = {}
        for i in s.secundarias:
            grupos.setdefault(pernas.get((nome_na_ligacao(x, s.principal), nome_na_ligacao(x, i)), s.perna), []).append(i)
        if list(grupos) == [s.perna]:
            continue
        # a que segue a ligação, ou a primeira, fica com a chave e o id de antes
        partes = sorted(grupos.items(), key=lambda t: t[0] != s.perna)
        for k, (perna, quais) in enumerate(partes):
            nova = chave if k == 0 else f"{chave}/{quais[0]}"
            f.soldas[nova] = replace(s, nome=nova, secundarias=quais, perna=perna, **({} if k == 0 else {"id": ps.SoldaMetalica().id}))


def _ja_apoiada(edificio, x: lm.LigacaoMetalica) -> None:
    """MET.14k3: a viga que passa por cima do apoio não se liga também à face dele."""
    def apoios(y) -> set:
        return {(i, y.pecas[1]) for i in (y.pecas[0], *y.pecas[2:3])} if y.tipo == lm.SOBRE else y.pontas
    meus = apoios(x)
    for y in edificio.ligacoes_metalicas if meus else ():
        if y.id != x.id and (y.tipo == lm.SOBRE) != (x.tipo == lm.SOBRE) and meus & apoios(y):
            raise LigacaoInvalida(f"a viga já tem {y.nome} neste apoio: apague-a antes")


def _no_que_a_tampa_tirou(edificio, x: lm.LigacaoMetalica, f: Feito) -> None:
    """MET.14k3: a «Viga sobre o apoio» baixa o pilar, e outra ligação dele não pode ficar no trecho que saiu."""
    objetos = None
    for y in edificio.ligacoes_metalicas:
        if y.id == x.id or lm.SOBRE not in (x.tipo, y.tipo) or not set(x.pecas) & set(y.pecas):
            continue
        for cima, outra, cortes in ((x, y, f.cortes), (y, x, y.cortes)):
            if cima.tipo != lm.SOBRE or cima.pecas[1] not in outra.pecas or not (tampas := [a[2] for i, a, _b, _n in cortes if i == cima.pecas[1]]):
                continue
            if outra is x:
                feitos, dela = f.objetos().values(), f.cortes
            else:
                objetos = objetos or {o.id: o for o in (*edificio.chapas_metalicas, *edificio.parafusos_metalicos)}
                feitos, dela = [objetos[i] for i in y.criadas.values() if i in objetos], y.cortes
            zs = [p[2] for o in feitos for p in (o.lugares if isinstance(o, ps.ParafusosMetalicos) else [o.origem] if isinstance(o, ps.ChapaMetalica) else ())]
            zs += [a[2] for i, a, _b, _n in dela if i != cima.pecas[1]]
            if any(z > max(tampas) for z in zs):
                raise LigacaoInvalida(f"o pilar acaba na tampa {'desta ligação' if cima is x else 'de ' + cima.nome}, e "
                                      f"{outra.nome if cima is x else 'esta ligação'} fica acima dela: apague-a ou ligue a peça à viga que passa")


# --- que ligações a escolha dá ------------------------------------------------------------------------------------------
def candidatas(edificio, tipo: str, ids, parametros: dict | None = None) -> list[lm.LigacaoMetalica]:
    """As ligações que as peças escolhidas permitem, em qualquer ordem de escolha: uma por pilar, por peça, por ponta em cada apoio ou uma chapa
    de nó para todas. A ponta que já tem ligação fica como está."""
    from estructo.modelo import conjuntos_metalicos as cj
    todas = ps.pecas(edificio)
    ids = [i for i in dict.fromkeys(ids) if i in todas and todas[i][0] != ps.CHAPA]
    v = {**lm.padroes(tipo), **(parametros or {})}
    nomes = lm.proximos_nomes(edificio, tipo)

    def nova(pecas) -> lm.LigacaoMetalica:
        return lm.LigacaoMetalica(next(nomes), tipo, list(pecas), dict(v))
    if not ids:
        return []
    if tipo in (lm.ENRIJECEDORES, lm.NA_PONTA, lm.ABERTURA, lm.TAMPA):
        return [nova([i]) for i in ids]
    if tipo == lm.TRAVEJAMENTO:
        from estructo.geometria.travejamento import candidatas as dos_duplos
        return dos_duplos(edificio, ids, nova)
    if tipo == lm.REFORCO:
        from estructo.geometria import reforco_da_alma as ra
        return [nova(p) for p in ra.candidatas(edificio, ids, v)]
    if tipo == lm.BASE:
        ja = {x.pecas[0] for x in edificio.ligacoes_metalicas if x.tipo == lm.BASE}
        return [nova([i]) for i in ids if i not in ja]
    if tipo in lm.DE_EMENDA:
        return [nova(ids[:2])] if len(ids) <= 2 else []
    if tipo == lm.ENCONTRO:
        from estructo.geometria.recorte_no_encontro import candidatas as dos_encontros
        return dos_encontros(edificio, ids, todas, nova, v)
    if tipo == lm.NO:
        if len(ids) < 2:
            return []
        # recebe a chapa o pilar; sem ele, a viga; entre barras, o banzo e depois a mais pesada
        from estructo.modelo.perfis_metalicos import catalogo
        banzos = {i for c in edificio.conjuntos_metalicos for k, i in c.barras.items() if c.tipo in (cj.TESOURA, cj.PILAR) and k.rpartition("|")[2][:1] == "B"}

        def ordem(i):
            t, o = todas[i]
            return {ps.PILAR: 0, ps.VIGA: 1}.get(t, 2), i not in banzos, -catalogo()[ps.perfis_da_peca(t, o)[0]].massa if t == ps.BARRA else 0.0
        ids = _no_apoio(todas, ids, ordem)
        if v["prender"] == lm.SOLDADA and v["forma"] == lm.JUSTA and v["no_banzo"] != lm.UMA_POR_PERFIL:             # MET.37e: na quebra do banzo em U e no apoio, a chapa se solda nos dois perfis
            from estructo.geometria.no_do_banzo_u import outro_perfil
            if outro := outro_perfil(edificio, todas, ids):
                ids = [*ids, outro]
        x = nova(ids)
        if any(getattr(todas[i][1], "flecha", 0.0) and pf.perfil(todas[i][1].perfil).forma in pf.FECHADAS for i in x.pecas[1:]):
            x.parametros["prender"] = lm.SOLDADA             # o tubo só se prende assim
        # entre os dois perfis só cabe a chapa deles
        folgas = {p.folga for i in x.pecas for n in ps.perfis_da_peca(*todas[i])[:1] if (p := catalogo().get(n)) is not None and p.forma in pf.DE_COSTAS}
        if len(folgas) == 1:
            x.parametros["espessura"] = folgas.pop()
        return [x]
    if tipo in lm.SUPORTES:
        return [nova(pecas) for pecas in _suportes_a_criar(edificio, todas, ids, tipo == lm.SUPORTE_DA_LONGARINA)]
    if tipo == lm.MONTADA:                                    # AS.3b
        from estructo.geometria.ligacao_montada import que_formam
        ja = [(set(x.pecas), x) for x in edificio.ligacoes_metalicas if len(x.pecas) > 1 or x.tipo == tipo]
        saida = []
        for pecas, extra in que_formam(edificio, ids, v):
            nova_ = {**v, **extra}
            if not any(p == set(pecas) and (len(pecas) > 1 or all(x.parametros.get(k) == nova_[k] for k in ("ponta", "posicao"))) for p, x in ja):
                saida.append(nova(pecas))
                saida[-1].parametros = nova_
        return saida
    if tipo in lm.DE_PORTICO:
        from estructo.geometria.ligacoes_portico import pares
        return [nova(p) for p in pares(edificio, tipo, ids)]
    if tipo == lm.SOBRE:
        from estructo.geometria.ligacoes_assento import pares as por_cima
        from estructo.geometria.terca_no_apoio import pares as das_tercas
        return [nova(p) for p in (*das_tercas(edificio, todas, ids), *por_cima(edificio, ids))]
    if tipo == lm.DUAS:
        from estructo.geometria.ligacoes_duas_vigas import trios
        return [nova(p) for p in trios(edificio, ids)]
    if tipo in lm.DEPOIS_DAS_PONTAS:
        from estructo.geometria import ligacoes_de_contravento as lc
        return [nova(p) for p in (lc.pares if tipo == lm.CRUZAMENTO else lc.quartetos)(edificio, ids)]
    # a ponta de cada viga ou barra em cada apoio escolhido
    from estructo.geometria.cantoneira_nas_almas import encontros as nas_almas
    ja = {p for x in edificio.ligacoes_metalicas for p in x.pontas}
    pares_, de_prumo = [], set()
    chega = nas_almas if tipo == lm.CANTONEIRA else _encontros
    with muitas(edificio, len(ids)):
        for i, perto in _vizinhas(ids):
            for j in perto:
                if i == j or todas[i][0] == ps.PILAR or (i, j) in ja or not _perto(todas[i], todas[j]):
                    continue
                try:
                    achados = chega(_Obra(edificio, lm.LigacaoMetalica(tipo=tipo, pecas=[i, j])), i, j)
                except LigacaoInvalida:
                    continue
                if achados:
                    pares_.append((i, j, any(e.em_pe for e in achados)))
                    de_prumo |= {j} if any(abs(e.w.R[2, 0]) > 0.7 for e in achados) else set()
    if tipo == lm.VIGA_SOLDADA and any(em_pe for *_, em_pe in pares_):       # o topo do pilar que passa perto da viga não é uma ponta dela
        pares_ = [x for x in pares_ if x[2]]
    de_lado = {(i, j) for i, j, em_pe in pares_ if em_pe}                      # nem nas outras ligações, se a viga chega à face desse pilar
    de_lado -= {(i, j) for i, j in de_lado if (j, i) in de_lado and j not in de_prumo}      # o topo do pilar a menos de 1 m da viga também «chega» a ela (MET.25r)
    pares_ = [x for x in pares_ if (x[1], x[0]) not in de_lado]
    return [nova([i, j]) for i, j, _ in pares_]


def _no_apoio(todas, ids, ordem) -> list:
    """As peças do nó, a que recebe a chapa na frente. No apoio da tesoura (AS.4r), o banzo curvo que acaba ali se prende no montante, que passa à frente
    do pilar em que ele nasce."""
    ids = sorted(ids, key=ordem)
    pontas = {i: (o.inicio, o.fim) for i in ids if todas[i][0] == ps.BARRA for o in (todas[i][1],)}
    curvos = [i for i in pontas if getattr(todas[i][1], "flecha", 0.0)]
    postes = {i for i in pontas if i not in curvos and pf.perfil(todas[i][1].perfil).forma in ("I", *pf.FECHADAS) and
              abs(pontas[i][0][2] - pontas[i][1][2]) > EM_PE * math.dist(*pontas[i])}
    poste = next((i for i in ids if i in postes and any(math.dist(p, q) < ALEM for p in pontas[i] for c in curvos for q in pontas[c])), None)
    if poste is None or ids[0] not in curvos and todas[ids[0]][0] != ps.PILAR:
        return ids
    return [poste, *(i for i in ids if i != poste and todas[i][0] != ps.PILAR)]


def _vizinhas(ids) -> list[tuple[str, list[str]]]:
    """MT.1: de cada peça, as que têm algum perfil ao alcance da ponta dela, na ordem dada; poucas peças ficam todas com todas."""
    lidas = getattr(_LIDAS, "por_id", None)
    if lidas is None:
        return [(i, ids) for i in ids]
    com = [i for i in ids if lidas.get(i)]                          # a que não tem perfil reto não dá ligação
    baixo, alto = (np.array([f([q.caixa[k] for q in lidas[i]], axis=0) for i in com]).reshape(-1, 3) for k, f in ((0, np.min), (1, np.max)))
    folga = ALEM + 0.01
    return [(i, [com[k] for k in np.flatnonzero(np.all((baixo[n] - folga <= alto) & (baixo <= alto[n] + folga), axis=1))]) for n, i in enumerate(com)]


def _perto(a, b) -> bool:
    """Em planta, as caixas das duas peças se aproximam."""
    def caixa(t, o):
        ps_ = [(o.x, o.y)] if t == ps.PILAR else o.pontos if t == ps.VIGA else [o.inicio[:2], o.fim[:2]]
        xs, ys = zip(*(p[:2] for p in ps_))
        sai = getattr(o, "flecha", 0.0) or 0.0                   # MET.34d: o perfil curvo sai da reta entre as pontas
        return min(xs) - sai, min(ys) - sai, max(xs) + sai, max(ys) + sai
    p, q = caixa(*a), caixa(*b)
    return all(p[k] - 1.0 <= q[k + 2] and q[k] - 1.0 <= p[k + 2] for k in (0, 1))


def _na_direcao(a, b) -> float:
    """O cosseno entre as duas barras: no canto, as longarinas das duas paredes chegam ao mesmo ponto."""
    return float((np.array(a.fim) - a.inicio) @ (np.array(b.fim) - b.inicio)) / (a.comprimento * b.comprimento)


def _suportes_a_criar(edificio, todas, ids, da_longarina: bool = False, em_i: bool = False) -> list[list[str]]:
    """[apoio, terça ou as duas que acabam ali] de cada cruzamento sem suporte, das terças escolhidas com os apoios escolhidos ou, sem nenhum, com
    todas as vigas e banzos. Os da longarina, nos pilares e montantes. `em_i`: das terças de perfil I, que se apoiam pela mesa de baixo (MET.9y)."""
    from estructo.modelo import barras_metalicas as bm
    funcao, recebem = ("Longarina", (bm.PILAR, bm.MONTANTE)) if da_longarina else ("Terça", ("Viga de cobertura", "Banzo"))

    def e_terca(b) -> bool:
        return b.perfil in pf.catalogo() and b.funcao == funcao and (pf.perfil(b.perfil).forma == "I" if em_i else pf.perfil(b.perfil).familia in pf.NA_CHAPA_DO_SUPORTE)
    barras = {b.id: b for b in edificio.barras_metalicas if b.perfil in pf.catalogo() and b.comprimento > NA_PONTA}
    escolhidas = [barras[i] for i in ids if i in barras and e_terca(barras[i])]
    apoios = [i for i in ids if i not in {b.id for b in escolhidas} and (da_longarina or todas[i][0] != ps.PILAR)]
    if not apoios:
        apoios = [i for i, b in barras.items() if b.funcao in recebem]
        apoios += [i for i, (tipo, v) in todas.items() if tipo == (ps.PILAR if da_longarina else ps.VIGA) and all(n in pf.catalogo() for n in ps.perfis_da_peca(tipo, v))]
    if not escolhidas or not apoios:
        return []
    feitos = [q for m in edificio.ligacoes_metalicas if (q := lm.no_suporte(m))[0]]
    trechos = _inteiras(edificio, dict.fromkeys([*apoios, *(apoio for apoio, _t in feitos)]))

    def ponto(b, s: float) -> np.ndarray:
        p = np.array(b.inicio, float)
        return p + s / b.comprimento * (np.array(b.fim, float) - p)
    ocupados = [(i, ponto(barras[i], c[0])) for apoio, dele in feitos for i in dele if i in barras and (c := _quem_apoia(barras[i], trechos[apoio]))]
    todos = [(i, w, w.origem + w.s0 * w.R[:, 0], w.origem + w.s1 * w.R[:, 0]) for i in apoios for w in trechos[i]]
    if not todos:
        return []
    menor, maior = (g([c[2] for c in todos], [c[3] for c in todos]) for g in (np.minimum, np.maximum))
    nos: list[tuple] = []                                       # (ponto, apoio, [terça], as pontas livres)
    for b in escolhidas:
        p, q = np.array(b.inicio, float), np.array(b.fim, float)
        perto = np.flatnonzero(np.all(menor <= np.maximum(p, q) + 1.0, axis=1) & np.all(maior >= np.minimum(p, q) - 1.0, axis=1))
        for k in sorted(perto, key=lambda k: (getattr(todas[todos[k][0]][1], "funcao", "") not in recebem, k)):
            i, w = todos[k][:2]
            if i == b.id or (c := _quem_apoia(b, [w])) is None or (abs(float(w.R[2, 0])) > 0.7) != da_longarina:
                continue
            o = ponto(b, c[0])
            if any(j == b.id and math.dist(o, x) < NA_PONTA for j, x in ocupados):
                continue
            ocupados.append((b.id, o))
            livre = min(c[0], b.comprimento - c[0]) < NA_PONTA
            par = next((n for n in nos if n[1] == i and n[3] and livre and len(n[2]) == 1 and math.dist(n[0], o) < NA_PONTA
                        and abs(_na_direcao(barras[n[2][0]], b)) > MESMO_LADO), None)
            if par is not None:
                par[2].append(b.id)
            else:
                nos.append((o, i, [b.id], livre))
    return [[apoio_da_chapa(edificio, i, tercas), *tercas] for _o, i, tercas, _livre in nos]


def apoio_da_chapa(edificio, apoio: str, tercas) -> str:
    """Na cumeeira e nas emendas, dos apoios que chegam ao nó, o que fica embaixo da chapa: ela sai do eixo da terça para as costas da alma."""
    barras = {b.id: b for b in edificio.barras_metalicas}
    b, w = barras.get(tercas[0]), barras.get(apoio)
    if b is None or w is None or (c := _quem_apoia(b, _inteiras(edificio, [apoio])[apoio])) is None:
        return apoio
    p = np.array(b.inicio, float)
    o = p + c[0] / b.comprimento * (np.array(b.fim, float) - p)
    outros = [x.id for x in barras.values() if x.id != apoio and x.funcao == w.funcao and min(math.dist(x.inicio, o), math.dist(x.fim, o)) < NA_PONTA]
    if not outros:
        return apoio
    try:
        t = _ler_no_suporte(b.nome, b, _inteiras(edificio, [b.id])[b.id], c[0])
    except LigacaoInvalida:
        return apoio
    pe = t.O + t.fora / 1000.0 * t.N
    trechos = _inteiras(edificio, [apoio, *outros])
    return next((i for i in (apoio, *outros) if any(q.s0 <= q.local(pe)[0] <= q.s1 for q in trechos[i])), apoio)


def suporte_no_lugar(edificio, apoio: str, tercas) -> lm.LigacaoMetalica | None:
    """A macro que já faz o suporte destas terças neste ponto delas, mesmo que na outra viga que chega ao mesmo nó."""
    feitos = [m for m in edificio.ligacoes_metalicas if set(tercas).intersection(lm.no_suporte(m)[1])]
    if not feitos:
        return None
    b = next(x for x in edificio.barras_metalicas if x.id == tercas[0])
    trechos = _inteiras(edificio, dict.fromkeys([apoio, *(lm.no_suporte(m)[0] for m in feitos)]))
    aqui = _quem_apoia(b, trechos[apoio])
    if aqui is None:
        return None
    return next((m for m in feitos if b.id in lm.no_suporte(m)[1] and (c := _quem_apoia(b, trechos[lm.no_suporte(m)[0]])) and abs(c[0] - aqui[0]) < NA_PONTA), None)
