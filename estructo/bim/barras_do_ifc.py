"""AS.2i e AS.2m: as treliças, as terças, as escadas e as outras peças que não são pilar nem viga, lidas do IFC de fabricação, como barras de aço do
modelo, uma por perfil. Sem Qt.

A peça do arquivo está onde a fábrica a põe: a cantoneira encosta no lado do banzo e para antes ou depois do eixo dele. A barra do modelo vai de nó
a nó. `ligar` leva cada ponta ao eixo da peça maior que a segura, e a posição do perfil (MET.32) guarda a distância entre a linha e o lugar real.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import combinations, pairwise, product

import numpy as np

from estructo.aco import biblioteca as bb
from estructo.bim import peso_das_chapas as pc
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

CATEGORIA = "Perfis do IFC"
CURTA = 2.0                      # a peça mais curta que tantas vezes a seção dela é ligação (suporte, chapa de topo em cantoneira), não barra
CHEIA = 0.7                      # do volume do perfil inteiro: a cortada no comprido, como a mísula do I, é reforço da viga
ALCANCE = 400.0                  # mm: da ponta do perfil ao eixo da peça em que ela se prende, na direção dela
FOLGA = 30.0                     # mm: chapa de nó ou solda entre os dois perfis, de lado
EMENDA = 150.0                   # mm: entre as pontas de duas peças na mesma reta
NO = 60.0                        # mm: dois encontros mais perto que isto são o mesmo nó (o pórtico não parte barra em pedaço menor que 5 cm)
NA_RETA = 15.0                   # mm: a ponta de duas peças que chegam ao mesmo nó, fora da reta de uma delas
TORTA = math.sin(math.radians(5.0))      # a linha da barra, em relação ao perfil dela, no máximo
DESVIO = 100.0                   # mm: idem, de uma ponta à outra
INCLINADO = math.sin(math.radians(10.0)), math.sin(math.radians(80.0))      # abaixo do primeiro o perfil está em nível; acima do segundo, em pé
SO_LIGACAO = 0.25                # do peso dos perfis soldados: as chapas acima disto não são só de ligação, e sim degrau ou piso
SOLTA = 1500.0                   # o custo de deixar uma ponta sem apoio, em mm
TENTATIVAS = 5
FLECHA = 5.0                     # mm: do arco à corda de cada trecho da peça curva
TERCA = "Terça"
_PAPEIS = ((r"purlin|ter[cç]a", TERCA), (r"diagonal", "Diagonal"), (r"montante|vertical|\bpost", "Montante"),
           (r"(fw|flange).*(lo|bottom)|banzo.*inf|bottom.*chord", "Banzo inferior"), (r"fw_up|banzo|chord", "Banzo"),
           (r"m[aã]o[ -]francesa", bm.MAO), (r"corrente", bm.CORRENTE), (r"contra\s?vent", "Contraventamento"), (r"longarina|\bgirt", bm.LONGARINA))


@dataclass
class BarraLida:
    """Um perfil: o lugar da peça dele no detalhamento e o eixo pelo meio da caixa da seção, nos eixos da peça (mm)."""
    lugar: pd.LugarDaPeca
    perfil: str
    marca: str
    funcao: str = bm.FUNCOES[0]
    eixo: list = field(default_factory=list)          # [(s, u, v), ...]: duas pontas ou, na curva, uma por trecho
    trechos: list = field(default_factory=list)       # [(direção da altura da seção, do meio da caixa ao centro da área)], idem
    cantos: bool = False                              # AS.2m: os pontos do meio são cantos soldados, e não os de um arco
    curta: bool = False                               # AS.2m: sozinha é ligação; só vale se continua outra igual
    chapas: list = field(default_factory=list)        # AS.2p: [`peso_das_chapas.ChapaLida`] da peça toda, na primeira barra dela, quando são mais que ligação


def funcao(nome: str) -> str:
    """O papel que o nome da peça no arquivo diz."""
    return next((f for r, f in _PAPEIS if re.search(r, nome, re.IGNORECASE)), bm.FUNCOES[0])


# --- os perfis que o catálogo não tem -------------------------------------------------------------------------------------
_FORMAS = (("L", bb.L_LAMINADO, "L"), ("UE", bb.UE_DOBRADO, "Ue"), ("CE", bb.UE_DOBRADO, "Ue"), ("U", bb.U_DOBRADO, "U"), ("MET", bb.TUBO_RETANGULAR, "TR"),
           ("TQ", bb.TUBO_RETANGULAR, "TQ"), ("TR", bb.TUBO_RETANGULAR, "TR"))
DOBRADO_MAXIMO = 8.0             # mm: o U sem nome de laminado até esta parede é dobrado


def _mm(v: float, casas: int = 0) -> str:
    return (f"{v:.{casas or 1}f}" if casas or abs(v - round(v)) > 0.05 else f"{v:.0f}").replace(".", ",")


@lru_cache(maxsize=None)
def perfil_do_nome(nome: str) -> bb.PerfilProprio | None:
    """O perfil que a designação diz por inteiro: «L 40x40x2,00mm», «Ue 400x75x25x4,75», «Met 40x40x1,5»; None se ela não basta."""
    if m := re.match(r'^Ø (?:(\d+) )?(\d+)(?:/(\d+))?"$|^Ø ([\d,]+) mm$', nome):      # AS.2y: a barra redonda que o catálogo não tem
        d = float(m[4].replace(",", ".")) if m[4] else 25.4 * (float(m[1] or 0) + float(m[2]) / float(m[3] or 1))
        return bb.PerfilProprio(nome, bb.BARRA_REDONDA, CATEGORIA, h=round(d, 2))
    texto = re.sub(r"(\(H\)|MM)$", "", nome.upper().replace(",", ".").replace("×", "X").replace(" ", ""))
    m = re.match(r"^([A-Z]+)([\d.]+(?:X[\d.]+)+)$", texto)
    forma = next((x for x in _FORMAS if m and x[0] == m[1]), None)
    if forma is None:
        return None
    try:
        n = [float(x) for x in m[2].split("X")]
    except ValueError:
        return None
    _sigla, tipo, letra = forma
    if letra == "TQ" and len(n) == 2:
        n = [n[0], n[0], n[1]]
    if len(n) != (4 if tipo == bb.UE_DOBRADO else 3):
        return None
    h, b, t = n[0], n[1], n[-1]
    dados = {"h": h, "b": b, "tw": t}
    if tipo == bb.L_LAMINADO:
        dados = {"b": b, "tw": t} if h == b else dados
    elif tipo == bb.UE_DOBRADO:
        dados["enrijecedor"] = n[2]
    elif tipo == bb.U_DOBRADO and t > DOBRADO_MAXIMO:
        return None
    if letra in ("TR", "TQ"):
        letra = "TQ" if h == b else "TR"
    medidas = [_mm(h), _mm(t, 2)] if letra == "TQ" else [*map(_mm, n[:-1]), _mm(t, 2)]
    d = bb.PerfilProprio(f"{letra} " + " × ".join(medidas), tipo, CATEGORIA, **dados)
    try:
        bb.perfil(d)
    except ValueError:
        return None
    return d


# --- do detalhe à barra -----------------------------------------------------------------------------------------------------
@dataclass
class _Linha:
    """A peça no edifício (mm): `real` é o eixo do perfil e `linha`, o que vai para o modelo."""
    lida: BarraLida
    real: np.ndarray                                  # (n, 3)
    trechos: list                                     # [(altura, do meio ao centro da área)] de cada trecho
    p: pf.Perfil
    linha: np.ndarray = None
    presa: list = field(default_factory=lambda: [None, None])          # o apoio de cada ponta
    par: int = -1                                     # a outra da dupla, já ligada

    primeiro: int = -1                                # o apoio que é o primeiro trecho dela

    @property
    def meia(self) -> float:
        return math.hypot(self.p.h, self.p.b) / 2

    def dobrar(self, i: int, ponto: np.ndarray) -> None:
        """Mais um ponto na linha, no trecho `i`; o perfil se parte no mesmo lugar."""
        self.linha = np.insert(self.linha, i + 1, ponto, axis=0)
        self.partir(i, ponto)

    def partir(self, i: int, ponto: np.ndarray) -> None:
        a, b = self.real[i], self.real[i + 1]
        u = b - a
        self.real = np.insert(self.real, i + 1, a + u * min(0.99, max(0.01, float((ponto - a) @ u / (u @ u)))), axis=0)
        self.trechos = [*self.trechos[:i + 1], *self.trechos[i:]]

    def inverter(self) -> None:
        self.real, self.trechos = self.real[::-1].copy(), self.trechos[::-1]

    def aparar(self, fim: int) -> None:
        """A curva que passa do apoio: saem os pontos dela que ficaram para lá dele, ou perto demais."""
        while len(self.linha) > 2 and not self.lida.cantos:      # no canto, `_cabe` já não deixa
            p, q, r = self.linha[::-1][:3] if fim else self.linha[:3]
            if np.linalg.norm(q - p) >= NO and (q - p) @ (r - q) > 0:
                return
            sai = -2 if fim else 1
            self.linha, self.real = np.delete(self.linha, sai, axis=0), np.delete(self.real, sai, axis=0)
            self.trechos = self.trechos[:-1] if fim else self.trechos[1:]

    @property
    def comprimento(self) -> float:
        return float(np.linalg.norm(np.diff(self.real, axis=0), axis=1).sum())


@dataclass
class _Apoio:
    """Um trecho reto que segura pontas: o pilar, a viga ou uma barra já ligada."""
    a: np.ndarray
    b: np.ndarray
    meia: float
    tipo: str
    dono: int = -1
    alto: float = 0.0                                 # meia altura da viga
    nos: list = field(default_factory=list)           # abscissas em que já chega alguma ponta


@dataclass(frozen=True)
class _Preso:
    tipo: str
    dono: int                                         # a barra que segura, ou -1
    emenda: bool


def _direcao(p: np.ndarray, fim: int) -> np.ndarray:
    """Para fora da peça, na ponta `fim` (0 ou 1)."""
    d = p[-1] - p[-2] if fim else p[0] - p[1]
    return d / np.linalg.norm(d)


def _cabe(eixo: np.ndarray, fim: int, q: np.ndarray) -> bool:
    """Se o trecho da ponta, com o canto dele parado, chega a `q` sem entortar demais. Em altura só conta o ângulo: o pé da escada está em cima da laje,
    que está em cima da viga (D-4167)."""
    p, u = eixo[-fim], _direcao(eixo, fim)
    n, ao_longo = float(np.linalg.norm(p - eixo[-2 if fim else 1])), float((q - p) @ u)
    fora = (q - p) - ao_longo * u
    return bool(n + ao_longo >= NO and np.linalg.norm(fora) <= TORTA * n and np.linalg.norm(fora[:2]) <= DESVIO)


class _Ligador:
    def __init__(self, edificio, linhas: list[_Linha]) -> None:
        self.linhas = linhas
        self.apoios: list[_Apoio] = []
        cotas = {p.id: p.cota * 1000.0 for p in edificio.pavimentos}
        for p in edificio.pilares:
            perfil = next((x.perfil for x in p.lances if x.perfil), "")
            if perfil and p.nasce_pavimento_id in cotas and p.morre_pavimento_id in cotas:
                q = pf.perfil(perfil)
                x, y = 1000 * p.x, 1000 * p.y
                self._apoio(_Apoio(np.array([x, y, cotas[p.nasce_pavimento_id]]), np.array([x, y, cotas[p.morre_pavimento_id]]), math.hypot(q.h, q.b) / 2, "pilar"))
        for pav in edificio.pavimentos:
            for v in pav.vigas:
                q = pf.perfil(v.perfil)
                topos = [1000 * (pav.cota - d) - q.h / 2 for d in (v.dfs, v.dfs if v.dfs_fim is None else v.dfs_fim)]
                pontos = [np.array([1000 * x, 1000 * y]) for x, y in v.pontos]
                s = np.concatenate([[0.0], np.cumsum([np.linalg.norm(b - a) for a, b in zip(pontos, pontos[1:])])])
                eixo = [np.array([*c, topos[0] + (topos[1] - topos[0]) * k / s[-1]]) for c, k in zip(pontos, s)]
                for a, b in zip(eixo, eixo[1:]):
                    self._apoio(_Apoio(a, b, math.hypot(q.h, q.b) / 2, "viga", alto=q.h / 2))

    def _apoio(self, a: _Apoio) -> None:
        if np.linalg.norm(a.b - a.a) > 1.0:
            self.apoios.append(a)

    # --- a ordem ------------------------------------------------------------------------------------------------------
    def ligar(self) -> None:
        """Da maior para a menor: a que chega vai ao eixo da que segura, que já está no lugar definitivo."""
        ordem = sorted(range(len(self.linhas)), key=lambda k: (-round(self.linhas[k].p.massa, 2), -round(self.linhas[k].comprimento), k))
        self._duplas(ordem)
        n = len(self.apoios) + sum(len(x.real) + 1 for x in self.linhas)            # com a folga das dobras; cresce se faltar
        self.A, self.B, self.meia = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros(n)
        for k, a in enumerate(self.apoios):
            self.A[k], self.B[k], self.meia[k] = a.a, a.b, a.meia
        self.pontas, self.soltas = np.zeros((2 * len(self.linhas), 3)), np.zeros(2 * len(self.linhas), bool)
        for k in ordem:
            x = self.linhas[k]
            if x.par >= 0:
                x.linha, x.presa = self.linhas[x.par].linha, self.linhas[x.par].presa
                for i, ponto in enumerate(x.linha[1:-1]):
                    x.partir(i, ponto)
                continue
            self._ligar(x)
            self._pegar_as_soltas(k, x)
            x.primeiro = len(self.apoios)
            for fim in (0, 1):
                self.pontas[2 * k + fim], self.soltas[2 * k + fim] = x.linha[-fim], x.presa[fim] is None
            for a, b in zip(x.linha, x.linha[1:]):
                m = len(self.apoios)
                if m == len(self.A):
                    self.A, self.B, self.meia = np.vstack([self.A, np.zeros_like(self.A)]), np.vstack([self.B, np.zeros_like(self.B)]), np.tile(self.meia, 2)
                self.apoios.append(_Apoio(a, b, x.meia, "barra", k))
                self.A[m], self.B[m], self.meia[m] = a, b, self.apoios[-1].meia

    def _duplas(self, ordem) -> None:
        """Os dois perfis iguais lado a lado, que trabalham juntos: uma linha só, no meio dos dois."""
        meios = np.array([(x.real[0] + x.real[-1]) / 2 for x in self.linhas]).reshape(-1, 3)
        if not len(meios):
            return
        from scipy.spatial import cKDTree
        arvore, usadas = cKDTree(meios), set()
        for k in ordem:
            x, melhor = self.linhas[k], None
            if k in usadas or len(x.real) > 2:
                continue
            for j in sorted(arvore.query_ball_point(meios[k], max(x.p.h, x.p.b) + 1.0)):
                y = self.linhas[j]
                if j == k or j in usadas or y.p.nome != x.p.nome or len(y.real) > 2:
                    continue
                outra = y.real if np.linalg.norm(y.real[0] - x.real[0]) < np.linalg.norm(y.real[1] - x.real[0]) else y.real[::-1]
                d0, d1, eixo = outra[0] - x.real[0], outra[1] - x.real[1], _direcao(x.real, 1)
                longe = float(np.linalg.norm(d0))
                if np.linalg.norm(d0 - d1) < 5.0 and abs(d0 @ eixo) < 5.0 and longe > 1.0 and (melhor is None or longe < melhor[0]):
                    melhor = longe, j, (x.real + outra) / 2
            if melhor is not None:
                usadas |= {k, melhor[1]}
                y = self.linhas[melhor[1]]
                if _direcao(y.real, 1) @ _direcao(x.real, 1) < 0:
                    y.inverter()
                x.linha, self.linhas[melhor[1]].par = melhor[2], k

    def _pegar_as_soltas(self, k: int, x: _Linha) -> None:
        """A peça que passa inteira pela ponta livre de uma maior, como o banzo do anel na ponta do balanço, ganha um nó ali."""
        a, b = x.linha.min(0) - ALCANCE, x.linha.max(0) + ALCANCE
        com_apoio: list[np.ndarray] = []                          # os pontos de `x` em que já chega uma maior
        for m in np.flatnonzero(self.soltas & (self.pontas >= a).all(1) & (self.pontas <= b).all(1)):
            j, fim = divmod(int(m), 2)
            y = self.linhas[j]
            p, d = y.linha[-fim], _direcao(y.linha, fim)
            melhor = None
            for i, (a0, a1) in enumerate(zip(x.linha, x.linha[1:])):
                q = self._encontro(_Apoio(a0, a1, x.meia, "barra", k), a0, a1 - a0, p, d, y.meia, y.comprimento)
                if q is None or q[3] is None or melhor is not None and q[0] >= melhor[0]:
                    continue
                ponta = i if q[3] == 0.0 else i + 1 if q[3] == float(np.linalg.norm(a1 - a0)) else None
                if ponta not in (0, len(x.linha) - 1):               # na ponta da peça inteira é ela que chega na outra
                    melhor = q[0], i, q[1], ponta
            if melhor is None:
                continue
            _custo, i, alvo, ponta = melhor
            novo = p + d * float((alvo - p) @ d)                      # a maior só cresce na reta dela, onde já chegam outras
            if np.linalg.norm(alvo - novo) > (DESVIO / 2 if ponta is None else NO) or np.linalg.norm(novo - y.linha[fim - 1]) < NO:
                continue
            if ponta is None:
                x.dobrar(i, novo)
            elif not any(np.linalg.norm(alvo - q) < 1.0 for q in com_apoio):
                x.linha[ponta] = novo
            elif np.linalg.norm(alvo - novo) < NA_RETA:
                novo = alvo
            else:
                continue
            com_apoio.append(novo)
            self._esticar(j, fim, novo)
            y.presa[fim] = _Preso("barra", k, False)
            self.soltas[m] = False

    def _esticar(self, j: int, fim: int, novo: np.ndarray) -> None:
        """Leva a ponta da peça ao ponto novo, com as que já se emendaram nela ali."""
        for m in np.flatnonzero(np.linalg.norm(self.pontas - self.linhas[j].linha[-fim], axis=1) < 1.0):
            k, f = divmod(int(m), 2)
            if self.linhas[k].primeiro >= 0:
                self._mover_ponta(k, f, novo)
                self.pontas[m] = novo

    def _mover_ponta(self, j: int, fim: int, novo: np.ndarray) -> None:
        y = self.linhas[j]
        m = y.primeiro + (len(y.linha) - 2 if fim else 0)
        apoio = self.apoios[m]
        if not fim:
            cresce = float((y.linha[0] - novo) @ (apoio.b - apoio.a) / np.linalg.norm(apoio.b - apoio.a))
            apoio.nos = [t + cresce for t in apoio.nos]
        y.linha[-fim] = novo                                 # a mesma lista da outra peça da dupla
        apoio.a, apoio.b = y.linha[len(y.linha) - 2 if fim else 0], y.linha[-1 if fim else 1]
        self.A[m], self.B[m] = apoio.a, apoio.b

    # --- uma peça -----------------------------------------------------------------------------------------------------
    def _ligar(self, x: _Linha) -> None:
        eixo = x.real if x.linha is None else x.linha
        linha = eixo.copy()
        achados = min(((self._custo(eixo, par, x.lida.cantos), k, par) for k, par in enumerate(product(*([*self._apoios_da_ponta(eixo, fim, x), None] for fim in (0, 1))))), key=lambda t: t[:2])[2]
        for fim, achado in enumerate(achados):
            if achado is not None:
                linha[-fim] = achado[1]
        for fim, achado in enumerate(achados):
            if achado is not None:
                _custo, _q, apoio, s, _antes = achado
                if s is not None and not any(abs(s - t) < 1.0 for t in apoio.nos):
                    apoio.nos.append(s)
        x.linha = linha
        for fim, achado in enumerate(achados):
            if achado is not None:
                x.aparar(fim)
        x.presa = [a and _Preso(a[2].tipo, a[2].dono, a[3] is None and a[2].tipo == "barra") for a in achados]

    @staticmethod
    def _custo(eixo, par, cantos: bool) -> float:
        """O par de apoios que menos afasta a linha do perfil; o que a entorta demais não serve, e a ponta solta é o último recurso. O ajuste ao nó
        vizinho, de até `NO`, só pesa no custo: o montante entre duas diagonais pode ir a um nó em cima e ao outro embaixo."""
        custo = sum(SOLTA if a is None else a[0] for a in par)
        if par == (None, None):
            return custo
        if len(eixo) > 2:
            return custo if not cantos or all(q is None or _cabe(eixo, k, q[4]) for k, q in enumerate(par)) else math.inf
        a, b = (eixo[-k] if q is None else q[1] for k, q in enumerate(par))
        u, n = _direcao(eixo, 1), float(np.linalg.norm(b - a))
        desvio = float(np.linalg.norm(np.cross(b - a, u)))
        c, d = (eixo[-k] if q is None else q[4] for k, q in enumerate(par))
        torto = float(np.linalg.norm(np.cross(d - c, u)))
        if n < 1000 * bm.COMPRIMENTO_MINIMO or (b - a) @ u <= 0 or torto > min(TORTA * n, DESVIO):
            return math.inf
        return custo + 2 * desvio

    def _apoios_da_ponta(self, eixo, fim: int, x: _Linha) -> list:
        """[(custo, ponto no eixo do apoio, apoio, abscissa)] das peças que podem segurar a ponta, da melhor para a pior."""
        n = len(self.apoios)
        if not n:
            return []
        p, d = eixo[-fim], _direcao(eixo, fim)
        meia, comprimento = x.meia, x.comprimento
        A, U = self.A[:n], self.B[:n] - self.A[:n]
        perto = np.flatnonzero((np.minimum(A, self.B[:n]) <= p + ALCANCE + self.meia[:n, None]).all(1) & (np.maximum(A, self.B[:n]) >= p - ALCANCE - self.meia[:n, None]).all(1))
        achados = [q for k in perto if (q := self._encontro(self.apoios[k], A[k], U[k], p, d, meia, comprimento)) is not None]
        return sorted(achados, key=lambda q: round(q[0], 3))[:TENTATIVAS]

    def _encontro(self, apoio: _Apoio, a, v, p, d, meia: float, comprimento: float):
        n = float(np.linalg.norm(v))
        u, w = v / n, a - p
        c = float(u @ d)
        if abs(c) > 0.98:                                    # na mesma reta: a emenda
            if apoio.tipo == "pilar":
                return None
            pontas = [(float(np.linalg.norm(q - p)), k) for k, q in enumerate((a, a + v))]
            longe, k = min(pontas)
            lado = w + k * v
            de_lado = float(np.linalg.norm(lado - (lado @ d) * d))
            return (longe + de_lado, a + k * v, apoio, None, a + k * v) if longe < EMENDA + de_lado and de_lado < FOLGA + abs(meia - apoio.meia) else None
        wd, wu = float(w @ d), float(w @ u)
        t = min(n, max(0.0, (c * wd - wu) / (1 - c * c)))
        s = float((a + u * t - p) @ d)
        if not -min(ALCANCE, 0.45 * comprimento) <= s <= ALCANCE:
            return None
        alvo = a + u * t
        falta = float(np.linalg.norm(alvo - (p + s * d)))
        if falta > apoio.meia + meia + FOLGA or s > apoio.meia + meia + EMENDA:
            return None
        custo = abs(s) + 2 * falta
        if apoio.tipo != "barra":                            # o pórtico já leva a ponta ao nó do pilar e da viga, com braço rígido
            q = np.array([*alvo[:2], min(max((p + s * d)[2], alvo[2] - apoio.alto), alvo[2] + apoio.alto) if apoio.tipo == "viga" else alvo[2]])
            return custo, q, apoio, None, q
        perto = min((*apoio.nos, 0.0, n), key=lambda x: abs(x - t))
        if abs(perto - t) <= NO:
            t = perto
        return custo, a + u * t, apoio, t, alvo


# --- a longarina soldada em pedaços ------------------------------------------------------------------------------------------
def _canto(x: _Linha, i: int, y: _Linha, j: int) -> np.ndarray | None:
    """Onde a ponta `i` (0 ou 1) de `x` se solda à ponta `j` de `y`, no encontro dos eixos, se um é inclinado e o outro está em nível; None se não é o caso."""
    p, q, u, v = x.real[-i], y.real[-j], _direcao(x.real, i), _direcao(y.real, j)
    nivel, inclinado = sorted((abs(u[2]), abs(v[2])))
    if nivel > INCLINADO[0] or not INCLINADO[0] < inclinado < INCLINADO[1]:
        return None
    w, c = q - p, float(u @ v)
    s, t = float(w @ u - c * (w @ v)) / (1 - c * c), float(c * (w @ u) - w @ v) / (1 - c * c)
    a, b = p + s * u, q + t * v
    return (a + b) / 2 if max(abs(s), abs(t)) < max(x.p.h, x.p.b) and np.linalg.norm(a - b) < FOLGA else None


def _seguro(canto: np.ndarray, direcoes, meia: float, apoios: list[_Apoio], outras: list[_Linha]) -> bool:
    """Se outro perfil, um pilar ou uma viga passa pelo canto, ou logo adiante dele na reta de um dos dois: aí cada um procura o seu apoio."""
    def ate(a, b) -> np.ndarray:
        return a + (b - a) * min(1.0, max(0.0, float((canto - a) @ (b - a) / ((b - a) @ (b - a))))) - canto
    if any(np.linalg.norm(ate(a, b)) < y.meia + meia + FOLGA for y in outras for a, b in pairwise(y.real)):
        return True
    for x in apoios:
        w = ate(x.a, x.b)
        if x.tipo == "viga" and abs(w[2]) < x.alto + meia + FOLGA:
            w[2] = 0.0                                       # o canto pode estar em cima dela
        if any(-x.meia <= (s := float(w @ d)) <= x.meia + meia + EMENDA and np.linalg.norm(w - s * d) < 2 * NA_RETA for d in direcoes):
            return True
    return False


def _emendadas(edificio, linhas: list[_Linha]) -> list[_Linha]:
    """D-4167: na peça de vários perfis, o pedaço inclinado e o em nível iguais, soldados ponta com ponta num canto que nada mais segura, são uma linha só, como
    a longarina da escada com o topo em nível: assim a ponta de um não procura apoio longe do outro. O perfil curto que sobra sozinho é ligação e sai."""
    por_peca: dict[int, list[_Linha]] = {}
    for x in linhas:
        por_peca.setdefault(id(x.lida.lugar), []).append(x)
    apoios, saida = _Ligador(edificio, []).apoios, []
    for g in por_peca.values():
        chegam: dict[tuple[int, int], list] = {}             # {(perfil, ponta): [((outro, ponta dele), canto)]}
        retos = [k for k, x in enumerate(g) if len(x.real) == 2]
        for a, b in combinations(retos, 2):
            for i, j in product((0, 1), repeat=2):
                x, y = g[a], g[b]
                if x.p.nome != y.p.nome or (canto := _canto(x, i, y, j)) is None:
                    continue
                outras = [z for z in linhas if z is not x and z is not y and not z.lida.curta and (z.lida.lugar is x.lida.lugar or z.p.massa >= x.p.massa)]
                if not _seguro(canto, (_direcao(x.real, i), _direcao(y.real, j)), x.meia, apoios, outras):
                    chegam.setdefault((a, i), []).append(((b, j), canto))
                    chegam.setdefault((b, j), []).append(((a, i), canto))
        juntas = {p: xs[0] for p, xs in chegam.items() if len(xs) == 1 and len(chegam[xs[0][0]]) == 1}
        feitas: set[int] = set()
        for k, i in product(range(len(g)), (0, 1)):
            if k in feitas or (k, i) in juntas:
                continue
            corrente, cantos = [(k, i)], []                  # [(perfil, ponta por que se entra nele)], da ponta livre em diante
            while (seguinte := juntas.get((corrente[-1][0], 1 - corrente[-1][1]))) is not None:
                corrente.append(seguinte[0])
                cantos.append(seguinte[1])
            feitas |= {n for n, _i in corrente}
            x = g[min(feitas & {n for n, _i in corrente})]
            if cantos:
                (a, i), (b, j) = corrente[0], corrente[-1]
                x = _Linha(replace(x.lida, cantos=True, curta=False), np.array([g[a].real[-i], *cantos, g[b].real[-(1 - j)]]), [g[n].trechos[0] for n, _i in corrente], x.p)
                x.lida.curta = x.comprimento < CURTA * max(x.p.h, x.p.b)
            if not x.lida.curta:
                saida.append(x)
        saida += [x for k, x in enumerate(g) if k not in feitas and not x.lida.curta]        # o quadro fechado: cada lado é uma barra
    return saida


def _posicao(b: bm.BarraMetalica, real: np.ndarray) -> None:
    """A distância da linha da barra ao perfil, no meio dele, e o que as pontas passam ou recuam."""
    a, c = np.array(b.inicio), np.array(b.fim)
    x = (c - a) / np.linalg.norm(c - a)
    direita, cima, _q = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
    d = (real[0] + real[-1]) / 2 - (a + c) / 2
    b.desloc_lateral, b.desloc_altura = (round(float(d @ e), 4) + 0.0 for e in (np.array(direita), np.array(cima)))
    b.ponta_inicio, b.ponta_fim = (round(float(k), 4) + 0.0 for k in ((a - real[0]) @ x, (real[-1] - c) @ x))


def _firmes(linhas: list[_Linha]) -> set[int]:
    """As peças que algum caminho leva a um pilar ou a uma viga. O grupo que não chega a nenhum deixaria o pórtico solto no ar."""
    vizinhas: dict[int, set[int]] = {k: set() for k in range(len(linhas))}
    fila = []
    for k, x in enumerate(linhas):
        donos = [a.dono for a in x.presa if a is not None] + ([x.par] if x.par >= 0 else [])
        if any(a is not None and a.tipo != "barra" for a in x.presa):
            fila.append(k)
        for j in donos:
            if j >= 0:
                vizinhas[k].add(j)
                vizinhas[j].add(k)
    firmes = set(fila)
    while fila:
        novos = vizinhas[fila.pop()] - firmes
        firmes |= novos
        fila += novos
    return firmes


def _giro(inicio, fim, p: pf.Perfil, alto, fora) -> tuple[float, float]:
    """(o quanto o centro da área fica longe do do arquivo, em m; o giro em rad) com a altura da seção na direção do arquivo e a alma do U ou o canto
    da cantoneira no lado em que estão."""
    c = np.array(pf.contorno(p))
    q = np.roll(c, -1, 0)
    cruz = c[:, 0] * q[:, 1] - q[:, 0] * c[:, 1]
    centro = ((c + q) * cruz[:, None]).sum(0) / (3 * cruz.sum())
    base = bm.giro_para(inicio, fim, alto)

    def erro(k: int) -> float:
        _x, largura, altura = (np.array(e) for e in bm.eixos_locais(inicio, fim, base + k * math.pi / 2))
        return float(np.linalg.norm(centro[0] * largura + centro[1] * altura - fora / 1000.0))
    melhor = min(range(4) if abs(p.h - p.b) < 1.0 else (0, 2), key=lambda k: (round(erro(k), 4), k))
    return erro(melhor), round(math.remainder(base + melhor * math.pi / 2, 2 * math.pi), 6) + 0.0


def _barras(x: _Linha) -> list[bm.BarraMetalica]:
    """A peça reta é uma barra; a curva, uma por trecho, engastadas entre si."""
    saida, linha = [], x.linha / 1000.0
    for k, (a, b) in enumerate(zip(linha, linha[1:])):
        inicio, fim = (tuple((np.round(p, 4) + 0.0).tolist()) for p in (a, b))
        real, livres = x.real[k:k + 2] / 1000.0, (False, False)
        if x.lida.funcao == TERCA and all(x.presa):          # apoiada nas duas pontas; na emenda ela segue inteira
            livres = k == 0 and not x.presa[0].emenda, k == len(linha) - 2 and not x.presa[1].emenda
        (longe, giro), (ao_contrario, outro) = _giro(inicio, fim, x.p, *x.trechos[k]), _giro(fim, inicio, x.p, *x.trechos[k])
        if ao_contrario < longe - 0.001:                     # a cantoneira de abas desiguais espelhada só cabe dando a barra da outra ponta
            inicio, fim, real, livres, giro = fim, inicio, real[::-1], livres[::-1], outro
        barra = bm.BarraMetalica(inicio=inicio, fim=fim, perfil=x.p.nome, funcao=x.lida.funcao, angulo=giro, articulada_inicio=livres[0], articulada_fim=livres[1])
        _posicao(barra, real)
        saida.append(barra)
    return saida


def criar(edificio, lidas: list[BarraLida]) -> list[str]:
    """Põe no edifício as barras das peças lidas, ligadas aos pilares e às vigas que já estão nele. Devolve os avisos."""
    from estructo.bim.leitura_aco_ifc import _natural
    linhas = []
    for x in sorted(lidas, key=lambda x: (_natural(x.marca), x.lugar.origem)):
        R, T = x.lugar.R, np.array(x.lugar.origem, float)
        linhas.append(_Linha(x, np.array(x.eixo, float) @ R.T + T, [tuple(R @ np.array(v, float) for v in t) for t in x.trechos], pf.perfil(x.perfil)))
    linhas = _emendadas(edificio, linhas)
    if not linhas:
        return []
    for x in linhas:                                         # o ruído do arquivo não muda o sentido de uma revisão para a outra
        if tuple(np.round((x.real[-1] - x.real[0]) / x.comprimento, 3) + 0.0) < (0.0, 0.0, 0.0):
            x.inverter()
    _Ligador(edificio, linhas).ligar()
    firmes, n = _firmes(linhas), 0
    das_pecas: dict[int, list] = {}                          # {peça: [(barra ou None, pontas do perfil em m)]}
    for k, x in enumerate(linhas):
        dela = das_pecas.setdefault(id(x.lida.lugar), [])
        if k not in firmes:
            dela += [(None, np.array(t) / 1000.0) for t in pairwise(x.real)]
            continue
        barras = _barras(x)
        dela += zip(barras, (np.array(t) / 1000.0 for t in pairwise(x.real)))
        for b in barras:
            n += 1
            b.nome = f"{bm.PREFIXO}{n}"
        edificio.barras_metalicas += barras
        lugar = x.lida.lugar                                 # a peça de vários perfis tem as barras de todos eles
        lugar.elemento_id, *outros = (*lugar.elementos, *(b.id for b in barras))
        lugar.outros = tuple(outros)
    fora = len({id(x.lida.lugar) for k, x in enumerate(linhas) if k not in firmes})
    avisos = [f"{fora} peça(s) não se ligam a nenhum pilar nem viga do arquivo; ficam no 3D e fora da análise."] if fora else []
    if no_ar := _pes_no_ar([x for k, x in enumerate(linhas) if k in firmes]):
        avisos.append("o arquivo não traz o que segura o pé destas peças, que fica solto no pórtico; se ele se apoia no chão, lance um nó com apoio: "
                      + _ate_doze(no_ar) + ".")
    sem_barra = 0.0
    for x in lidas:
        if x.chapas and x.lugar.elemento_id:
            R, T = x.lugar.R, np.array(x.lugar.origem, float)
            sem_barra += pc.lancar([(c.kn, (R @ np.array(c.centro) + T) / 1000.0, (np.array(c.apoios) @ R.T + T) / 1000.0, np.array(c.cobre) / 1000.0) for c in x.chapas], das_pecas[id(x.lugar)])
    if sem_barra:
        avisos.append(f"{sem_barra / pc.KN_POR_KG:.0f} kg de chapas soldadas estão em perfis que não se ligam à estrutura e não entraram como carga.")
    return avisos


def _ate_doze(nomes: list[str]) -> str:
    return ", ".join(nomes[:12]) + (f" e mais {len(nomes) - 12}" if len(nomes) > 12 else "")


def _pes_no_ar(linhas: list[_Linha]) -> list[str]:
    """As marcas das peças de vários perfis em que uma linha desce até o fundo da peça e acaba ali sem apoio: a escada que nasce no chão (D-4167)."""
    from estructo.bim.leitura_aco_ifc import _natural
    por_peca: dict[int, list[_Linha]] = {}
    for x in linhas:
        por_peca.setdefault(id(x.lida.lugar), []).append(x)
    saida = set()
    for xs in por_peca.values():
        fundo = min(float(x.linha[:, 2].min()) for x in xs)
        for x in xs if len(xs) > 1 else ():
            for fim in (0, 1):
                if x.presa[fim] is None and x.linha[-fim][2] < fundo + DESVIO and (x.lida.cantos or _direcao(x.linha, fim)[2] < -0.3):
                    saida.add(x.lida.marca)
    return sorted(saida, key=_natural)
