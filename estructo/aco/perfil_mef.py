"""MET.24: verificação da barra de aço por elementos finitos de casca. Sem Qt; numpy e scipy.

A barra é a mesma da calculadora «Perfil metálico» (`DadosBarra`: vão, apoios, travamentos, ações e combinações), modelada inteira em
chapas. Três análises, cada uma num passo:
1. elástica linear: tensões de von Mises e, no perfil soldado, a força que passa da alma para a mesa em cada ponto do cordão (NBR 8800:2024,
   5.4.5: o cisalhamento da flexão com as forças aplicadas na mesa);
2. flambagem elástica: quantas vezes a carga cabe antes de cada modo local, distorcional ou global. É a análise de estabilidade elástica
   que a NBR 8800 pede quando a carga atua acima do meio da altura (5.4.2.3) e a NBR 14762 no Anexo C;
3. colapso: a carga sobe até a barra não aguentar mais, com o aço elastoplástico, grandes deslocamentos, a barra torta de fábrica e a tensão
   residual (NBR 8800, 4.10.2.4). A carga de colapso, com o fy característico, divide-se por γa1 (nos dobrados comprimidos, pelo γ de
   1,20 da NBR 14762, 9.7). Atende quando sobra pelo menos uma vez a carga da combinação.

Hipóteses e conferências na D-3190. Eixos e unidades em `perfil_malha`; tensões do resultado em MPa.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import LinearOperator, eigsh, splu

from estructo.aco import barra_carregada as bc
from estructo.aco import dobrados as do
from estructo.aco import ligacoes as lg
from estructo.aco import perfil_malha as pm
from estructo.aco.barras import NaoPrevisto, Passo
from estructo.aco.materiais import GAMA_A1, NI, Aco, E
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import SecaoAco
from estructo.mef import analise as an
from estructo.mef import cascas_lote as cl
from estructo.mef import nao_linear as nl
from estructo.mef.corrotacional import CascaCorrotacional

LOCAL, DISTORCIONAL, LATERAL, FLEXAO, TORCAO = "Local", "Distorcional", "Lateral com torção", "Flexão", "Flexo-torção"
GLOBAIS = (LATERAL, FLEXAO, TORCAO)
MODOS = 6
DUAS_SIMETRIAS = ("I", "TQ", "TR", "TC")
RESIDUAL = 0.3                                              # tensão residual nas mesas do I sobre fy (NBR 8800, D.2)
TORTA, ONDULADA = 1 / 1000, 1 / 200                         # imperfeição da barra (× comprimento da onda) e da chapa (× largura)
PATAMAR = E / 1000                                          # inclinação do patamar de escoamento
MAIOR_FATOR = 3.0                                           # a subida da carga para aqui: folga de três vezes
ESCOOU, NAO_EQUILIBROU, FOLGA = "Deformação plástica no limite de 5 %", "Perda de estabilidade", "Folga maior que três vezes"
DESLOCOU = "Deslocamento de 1/25 do vão"


class Cancelado(Exception):
    pass


@dataclass(frozen=True)
class Opcoes:
    ponto_da_carga: str = pm.NO_CENTRO
    travada: str = pm.AS_DUAS_MESAS
    finura: float = 8.0
    torta: float = TORTA
    ondulada: float = ONDULADA
    residual: bool = True
    perna: float = 0.0                                      # mm, do filete entre a alma e as mesas (dos dois lados); 0: não verifica
    eletrodo: str = "E70"


@dataclass(frozen=True)
class Modo:
    fator: float                                            # × a combinação
    tipo: str
    forma: np.ndarray = field(repr=False)                   # (nós, 6), maior deslocamento 1


@dataclass(frozen=True)
class Colapso:
    fator: float                                            # × a combinação, já dividido por `gama`
    gama: float
    parada: str
    u: np.ndarray = field(repr=False)                       # (nós, 6), m, no último equilíbrio
    tensao: np.ndarray = field(repr=False)                  # (m,), MPa, a maior das duas faces
    plastica: np.ndarray = field(repr=False)                # (m,), deformação plástica
    historico: tuple[tuple[float, float], ...] = ()         # (fator já com γ, maior deslocamento em m)
    imperfeicao: tuple[str, ...] = ()

    @property
    def aproveitamento(self) -> float:
        return 1 / self.fator if self.fator > 0 else math.inf


@dataclass(frozen=True)
class Solda:
    """O ponto mais carregado do cordão entre a alma e uma mesa; forças por metro de barra, dos dois filetes juntos (kN/m)."""
    mesa: str
    combinacao: str
    x: float
    longitudinal: float
    transversal: float                                      # no plano da alma
    lateral: float                                          # fora do plano da alma
    momento: float                                          # kN·m/m, que dobra a alma
    conferencias: tuple[lg.Conferencia, ...] = ()

    @property
    def pela_forca(self) -> float:
        """Sem a perna mínima, que não depende da carga."""
        return max((c.aproveitamento for c in self.conferencias[:2]), default=0.0)

    @property
    def aproveitamento(self) -> float:
        return max((c.aproveitamento for c in self.conferencias), default=0.0)


@dataclass
class Combinacao:
    nome: str
    fatores: dict[str, float]
    u: np.ndarray                                           # (nós, 6), análise linear
    tensao: np.ndarray                                      # (m,), MPa
    modos: tuple[Modo, ...] = ()
    colapso: Colapso | None = None

    @property
    def critico(self) -> float:
        return self.modos[0].fator if self.modos else math.inf


@dataclass
class ResultadoMEF:
    dados: bc.DadosBarra
    opcoes: Opcoes
    secao: SecaoAco
    aco: Aco
    malha: pm.Malha
    combinacoes: list[Combinacao]
    soldas: list[Solda]
    avisos: list[str]

    @property
    def fy(self) -> float:
        return self.aco.fy / GAMA_A1

    @property
    def critica(self) -> Combinacao:
        """A de menor fator de colapso; sem ele, a de menor fator crítico."""
        com = [c for c in self.combinacoes if c.colapso]
        return min(com, key=lambda c: c.colapso.fator) if com else min(self.combinacoes, key=lambda c: c.critico)

    @property
    def ok(self) -> bool:
        com = [c for c in self.combinacoes if c.colapso]
        return bool(com) and all(c.colapso.fator >= 1 for c in com) and all(s.aproveitamento <= 1 + 1e-9 for s in self.soldas)


# ------------------------------------------------------------------------------------------------ modelo
class Modelo:
    """A barra discretizada, com a rigidez elástica fatorada e as cargas unitárias de cada ação."""

    def __init__(self, d: bc.DadosBarra, op: Opcoes | None = None) -> None:
        self.d, self.op = d, op or Opcoes()
        d.validar()
        if d.esquema == bc.CONTINUA:
            raise NaoPrevisto("a terça contínua com transpasse ainda não é verificada por elementos finitos")
        self.secao, self.aco = bc.secao_da_barra(d.perfil, d.afastamento, d.solda_continua), buscar_aco(d.aco)
        self.contorno = pm.contorno(self.secao)
        marcas = [d.lb * k for k in range(1, d.travamentos + 1)]
        if any(c.p for c in (d.permanente, d.variavel, d.vento)):
            marcas.append(d.posicao_p)
        self.malha = m = pm.gerar(self.contorno, d.vao, marcas, self.op.finura)
        n, nq = len(m.nos), len(m.quads)
        xyz = m.nos[m.quads]
        xy = np.einsum("mij,mkj->mki", m.eixos[:, :2], xyz - xyz.mean(axis=1, keepdims=True))
        e, v = np.full(nq, 1000.0 * E), np.full(nq, NI)
        self.lote = cl.Lote(xy, e, v, m.espessura, np.zeros(nq), e, v, np.ones(nq, bool))
        self.gl = (6 * m.quads[:, :, None] + np.arange(6)).reshape(nq, 24)
        self.ke = an._girar(self.lote.rigidez(), m.eixos)
        self.extra = self._topo_rigido() + self._garfos()
        self.K = an._espalhar(self.gl, self.ke, 6 * n) + self.extra
        self.livres = np.flatnonzero(~self._presos())
        kl = self.K[self.livres][:, self.livres].tocsc()
        self.lu = splu((kl + kl.T) / 2, permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        self.acoes = self._acoes()

    def _presos(self) -> np.ndarray:
        d, m = self.d, self.malha
        preso = np.zeros((len(m.nos), 6), bool)
        a, b = m.nos_da_secao(0), m.nos_da_secao(len(m.x) - 1)
        if d.esquema == bc.BIAPOIADA:                                              # garfo: a seção não se desloca nem gira no plano dela
            preso[a, 3] = preso[b, 3] = True                                       # o deslocamento fica nas molas de `_garfos`
            preso[a[self.contorno.almas[0][0]], 0] = True
        else:
            preso[a] = True
            if d.esquema == bc.BIENGASTADA:
                preso[b, 1:] = True                                                # livre só para encurtar, inteira: `_topo_rigido`
            elif d.esquema == bc.ENGASTE_APOIO:
                preso[b, 3] = True
        travados = pm.nos_travados(self.contorno, self.op.travada)
        for k in range(1, d.travamentos + 1):
            preso[m.nos_da_secao(m.secao(d.lb * k))[travados], 1] = True
        if d.mesa_contida:
            preso[np.arange(len(m.x)) * m.ns + self.contorno.almas[0][1], 1] = True
        return preso.ravel()

    def _topo_rigido(self) -> sp.csr_matrix:
        """Na biengastada, a ponta direita só encurta inteira: mola forte contra a diferença de cada nó para a média."""
        n, m = 6 * len(self.malha.nos), self.malha
        if self.d.esquema != bc.BIENGASTADA:
            return sp.csr_matrix((n, n))
        g = 6 * m.nos_da_secao(len(m.x) - 1)
        k = 1e3 * E * 1000 * m.area / m.larguras.min() / m.ns
        return an._espalhar(g[None], (k * (np.eye(m.ns) - 1 / m.ns))[None], n)

    def _garfos(self) -> sp.csr_matrix:
        """Na ponta apoiada, a seção não anda nem gira no plano dela, mas pode encolher por igual em cada direção. Com grandes deslocamentos a
        seção se inclina e a projeção dela encurta: presa nó a nó, o apoio viraria engaste (a largura das mesas daria o binário)."""
        m, n = self.malha, 6 * len(self.malha.nos)
        pontas = {bc.BIAPOIADA: (0, len(m.x) - 1), bc.ENGASTE_APOIO: (len(m.x) - 1,)}.get(self.d.esquema, ())
        k = 1e3 * E * 1000 * m.area / m.larguras.min() / m.ns
        soma = sp.csr_matrix((n, n))
        for i in pontas:
            for eixo in (0, 1):
                a = m.sec[:, eixo] - m.sec[:, eixo].mean()
                g = 6 * m.nos_da_secao(i) + 1 + eixo
                soma = soma + an._espalhar(g[None], (k * (np.eye(m.ns) - np.outer(a, a) / (a @ a)))[None], n)
        return soma

    def _acoes(self) -> dict[str, np.ndarray]:
        """Os vetores de carga (6·nós,) de cada ação característica."""
        d, m, op = self.d, self.malha, self.op
        s, k = math.sin(math.radians(d.inclinacao)), math.cos(math.radians(d.inclinacao))
        trib = m.tributaria()
        peso = np.zeros(m.ns)
        for (i, j), w in zip(m.tiras, m.larguras * m.t):
            peso[[i, j]] += w / 2
        topo = peso / peso.sum()

        def vetor(q=(0.0, 0.0), p=(0.0, 0.0), n=0.0) -> np.ndarray:
            f = np.zeros((len(m.x), m.ns, 6))
            if any(q):
                f[:, :, 1:3] += trib[:, None, None] * pm.carga_na_secao(m, op.ponto_da_carga, *q)
            if any(p):
                f[self._secoes_de_p(), :, 1:3] += self._parcelas_de_p()[:, None, None] * pm.carga_na_secao(m, op.ponto_da_carga, *p)
            if n:
                f[0, :, 0] += n * topo
                f[-1, :, 0] -= n * topo
            return f.ravel()
        saida = {}
        for nome, c, gravidade in ((bc.G, d.permanente, True), (bc.Q, d.variavel, True), (bc.V, d.vento, False)):
            sen, cos = (s, k) if gravidade else (0.0, 1.0)
            saida[nome] = vetor((c.q * sen + c.qx, -c.q * cos), (c.p * sen, -c.p * cos), c.n)
        pp = np.zeros((len(m.x), m.ns, 6))
        pp[:, :, 1:3] = bc.massa(self.secao) * bc.GRAVIDADE * trib[:, None, None] * topo[:, None] * np.array([s, -k])
        saida[bc.PP] = pp.ravel()
        return saida

    def _secoes_de_p(self) -> np.ndarray:
        """As seções em que a concentrada se espalha: as do comprimento em que ela assenta ou, sem ele, meia altura."""
        m, meio = self.malha, max(self.d.apoio_p, self.secao.h / 2) / 2
        k = np.flatnonzero(np.abs(m.x - self.d.posicao_p) <= meio + 1e-9)
        return k if len(k) else np.array([m.secao(self.d.posicao_p)])

    def _parcelas_de_p(self) -> np.ndarray:
        """Partes iguais, corrigidas para a resultante cair na posição pedida."""
        x = self.malha.x[self._secoes_de_p()]
        w = np.full(len(x), 1 / len(x))
        dx = x - x.mean()
        return w + (dx * (self.d.posicao_p - x.mean()) / (dx @ dx) if len(x) > 1 else 0.0)

    def carga(self, fatores: dict[str, float]) -> np.ndarray:
        return sum(v * self.acoes[a] for a, v in fatores.items())

    # -------------------------------------------------------------------------------------------- linear
    def linear(self, f: np.ndarray) -> np.ndarray:
        u = np.zeros(len(f))
        u[self.livres] = self.lu.solve(f[self.livres])
        return u

    def esforcos(self, u: np.ndarray) -> np.ndarray:
        """(m, 4 pontos de Gauss, 6): n1, n2, n12, m1, m2, m12 (kN/m e kN·m/m)."""
        ul = np.einsum("mij,mbj->mbi", self.malha.eixos, u[self.gl].reshape(-1, 8, 3)).reshape(-1, 24, 1)
        return self.lote.esforcos(ul)[..., 0]

    def von_mises(self, e: np.ndarray) -> np.ndarray:
        """(m,), MPa: no centro do elemento, a maior das duas faces."""
        t = self.malha.espessura[:, None]
        c = e.mean(axis=1)
        return np.max([_vm(c[:, :3] / t + k * 6 * c[:, 3:] / t ** 2) for k in (-1, 1)], axis=0) / 1000

    # -------------------------------------------------------------------------------------------- flambagem
    def flambagem(self, e: np.ndarray, quantos: int = MODOS) -> tuple[Modo, ...]:
        """(K + λ·KG)·φ = 0, os menores λ > 0."""
        return self._modos(e, self.K, self.lu, quantos)

    def modo_global(self, e: np.ndarray, modos: tuple[Modo, ...]) -> Modo | None:
        """O primeiro modo da barra inteira. Se os primeiros são todos das chapas, acha-o com a seção impedida de se deformar no plano dela."""
        achado = next((x for x in modos if x.tipo in GLOBAIS), None)
        if achado is not None or not modos:
            return achado
        m, n = self.malha, self.K.shape[0]
        r = m.sec - m.sec.mean(axis=0)
        A = np.zeros((2 * m.ns, 3))
        A[0::2, 0], A[1::2, 1], A[0::2, 2], A[1::2, 2] = 1.0, 1.0, -r[:, 1], r[:, 0]
        q = np.linalg.qr(A)[0]
        k = 10 * E * 1000 * m.area / m.larguras.min() / m.ns * (np.eye(2 * m.ns) - q @ q.T)
        gl = (6 * np.arange(len(m.nos)).reshape(len(m.x), m.ns, 1) + np.array([1, 2])).reshape(len(m.x), -1)
        K = self.K + an._espalhar(gl, np.broadcast_to(k, (len(m.x), *k.shape)), n)
        kl = K[self.livres][:, self.livres].tocsc()
        lu = splu((kl + kl.T) / 2, permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        return next((x for x in self._modos(e, K, lu, 2) if x.tipo in GLOBAIS), None)

    def _modos(self, e: np.ndarray, K: sp.spmatrix, lu, quantos: int) -> tuple[Modo, ...]:
        kg = an._geometrica_das_areas(self.lote, self.malha.quads, e[:, :, :3], self.K.shape[0])
        i = self.livres
        kg, n = (-kg[i][:, i]).tocsr(), len(i)
        k = K[i][:, i].tocsr()
        mi, x = eigsh(kg, k=quantos, M=k, Minv=LinearOperator((n, n), matvec=lu.solve), which="LA", tol=1e-7,
                      v0=np.random.default_rng(0).standard_normal(n), ncv=max(4 * quantos, 24))
        modos = []
        for j in np.argsort(-mi):
            if mi[j] <= 1e-9:
                continue
            forma = np.zeros(self.K.shape[0])
            forma[i] = x[:, j]
            forma = forma.reshape(-1, 6)
            forma = forma / np.linalg.norm(forma[:, :3], axis=1).max()
            modos.append(Modo(float(1 / mi[j]), self.tipo_do_modo(forma), forma))
        return tuple(modos)

    def tipo_do_modo(self, forma: np.ndarray) -> str:
        """Pelo quanto a seção se deforma: tira-se de cada seção o melhor movimento de corpo rígido. Sobra pouco: global. Sobra nas
        chapas, com os encontros delas parados: local. Os encontros andam: distorcional."""
        m = self.malha
        d = forma[:, 1:3].reshape(len(m.x), m.ns, 2)
        r = m.sec - pm.centroide(m)
        A = np.zeros((2 * m.ns, 3))
        A[0::2, 0], A[1::2, 1], A[0::2, 2], A[1::2, 2] = 1.0, 1.0, -r[:, 1], r[:, 0]
        y = d.reshape(len(m.x), -1)
        c = np.linalg.lstsq(A, y.T, rcond=None)[0]
        resto = (y - (A @ c).T).reshape(d.shape)
        total = (d ** 2).sum()
        if (resto ** 2).sum() < 0.15 * total:
            giro = c[2] * float(np.abs(r).max())
            anda, gira = (c[:2] ** 2).sum(), (giro ** 2).sum()
            if gira < 0.02 * (anda + gira):
                return FLEXAO
            return LATERAL if self._fletida() else TORCAO
        dobras = [k for k in range(len(self.contorno.xy)) if sum(k in (p.i, p.j) for p in self.contorno.chapas) > 1]
        return LOCAL if (d[:, dobras] ** 2).sum(axis=2).max() < 0.05 * (d ** 2).sum(axis=2).max() else DISTORCIONAL

    def _fletida(self) -> bool:
        return any(c.q or c.qx or c.p for c in (self.d.permanente, self.d.variavel, self.d.vento))

    # -------------------------------------------------------------------------------------------- colapso
    def gama(self, fatores: dict[str, float]) -> float:
        n = self.d.permanente.n * fatores.get(bc.G, 0) + self.d.variavel.n * fatores.get(bc.Q, 0) + self.d.vento.n * fatores.get(bc.V, 0)
        return do.GAMA_COMPRESSAO if do.e_dobrada(self.secao) and n > 1e-6 else GAMA_A1

    def tensao_residual(self) -> np.ndarray | None:
        """(m, 4), kN/m²: nas mesas do I, linear de −0,3·fy (compressão) nas pontas a +0,3·fy junto da alma; a alma equilibra."""
        if not self.op.residual or self.secao.forma != "I":
            return None
        m, fr = self.malha, RESIDUAL * self.aco.fy * 1000
        saida = np.zeros((len(m.quads), 4))
        for g, (_, eta) in enumerate(cl.GAUSS):
            y = np.abs((m.sec[m.tiras[:, 0], 0] * (1 - eta) + m.sec[m.tiras[:, 1], 0] * (1 + eta)) / 2)
            meia = np.array([max(abs(self.contorno.xy[p.i][0]), abs(self.contorno.xy[p.j][0])) for p in self.contorno.chapas])[m.chapa]
            mesa = meia > 0
            saida[:, g] = np.where(mesa, fr * (1 - 2 * y / np.where(mesa, meia, 1.0)), 0.0)[m.tira]
        return saida                                                              # em cada mesa a soma já é zero: a alma fica sem tensão

    def lado_importa(self, forma: np.ndarray, fatores: dict[str, float]) -> bool:
        """Se a barra torta para um lado resiste diferente da torta para o outro. Não, quando a seção, a carga e o modo são simétricos."""
        s, d = self.secao.forma, self.d
        acoes = [(d.permanente, bc.G), (d.variavel, bc.Q), (d.vento, bc.V)]
        acoes = [c for c, a in acoes if fatores.get(a) and not c.nula]
        peso = bool(fatores.get(bc.PP))
        if s in DUAS_SIMETRIAS and not peso and not any(c.q or c.qx or c.p for c in acoes) and len(set(self.secao.mesas)) < 2:
            return False
        if s not in (*DUAS_SIMETRIAS, "T") or d.inclinacao or any(c.qx for c in acoes):
            return True
        anda = forma[:, 1:3].reshape(len(self.malha.x), -1, 2).mean(axis=1)
        return float((anda[:, 1] ** 2).sum()) > 0.02 * float((anda ** 2).sum())

    def imperfeicao(self, modos: tuple[Modo, ...], glob: Modo | None = None, lado: int = 1) -> tuple[np.ndarray, tuple[str, ...]]:
        """(nós, 3), m: o primeiro modo global e o primeiro de chapa, com a amplitude de fabricação de cada um."""
        d0, notas = np.zeros((len(self.malha.nos), 3)), []
        n = "{:.1f}".format
        glob = glob or next((x for x in modos if x.tipo in GLOBAIS), None)
        chapa = next((x for x in modos if x.tipo not in GLOBAIS), None)
        if glob is not None and self.op.torta:
            onda = self.d.vao * (2 if self.d.esquema == bc.BALANCO else 1) / self._meias_ondas(glob.forma)
            d0 += lado * self.op.torta * onda * glob.forma[:, :3]
            notas.append(f"{glob.tipo}: {n(1000 * self.op.torta * onda)} mm".replace(".", ","))
        if chapa is not None and self.op.ondulada and chapa.fator < 4 * modos[0].fator:
            larg = max(math.dist(self.contorno.xy[p.i], self.contorno.xy[p.j]) for p in self.contorno.chapas)
            d0 += self.op.ondulada * larg * chapa.forma[:, :3]
            notas.append(f"{chapa.tipo}: {n(1000 * self.op.ondulada * larg)} mm".replace(".", ","))
        return d0, tuple(notas)

    def _meias_ondas(self, forma: np.ndarray) -> int:
        """Quantas vezes o deslocamento lateral do modo troca de lado, mais uma."""
        d = forma[:, 1:3].reshape(len(self.malha.x), -1)
        v = d[:, int(np.abs(d).max(axis=0).argmax())]
        s = np.sign(v[np.abs(v) > 0.05 * np.abs(v).max()])
        return 1 + int((np.diff(s) != 0).sum())

    def colapso(self, f: np.ndarray, modos: tuple[Modo, ...], primeiro: float, gama: float = GAMA_A1, maximo: float = MAIOR_FATOR,
                avanco: Callable[[float], None] | None = None, glob: Modo | None = None, lado: int = 1) -> Colapso:
        """Sobe a carga `f` até o último equilíbrio estável. `primeiro`: estimativa do fator, para o tamanho dos passos."""
        maximo = maximo * gama
        m, nq = self.malha, len(self.malha.quads)
        d0, notas = self.imperfeicao(modos, glob, lado)
        et = PATAMAR
        fy = np.full(nq, 1000.0 * self.aco.fy)
        casca = CascaCorrotacional(self.lote, m.quads, fy, np.full(nq, 1000 * E * et / (E - et)), m.nos + d0, self.tensao_residual())
        k0 = casca.avaliar(np.zeros(len(f)), True)[1]
        K = an._espalhar(self.gl, k0, len(f)) + self.extra
        g = type("Nos", (), {"nos": m.nos})()
        sis = nl.Sistema(_Montagem(K, K[self.livres][:, self.livres].tocsr(), self.livres, g), [casca], f)
        escala = np.linalg.norm(f[self.livres])
        u = _equilibrar(sis, np.zeros(len(f)), 0.0, escala)
        if u is None:
            raise ValueError("a tensão residual não se equilibrou na barra descarregada")
        casca.aceitar()
        P, du, hist, parada = 0.0, None, [(0.0, 0.0)], NAO_EQUILIBROU
        # passado o joelho, a barra vira um arco e a carga ainda sobe um pouco com ela já inutilizada
        solto = self.d.vao * (2 if self.d.esquema == bc.BALANCO else 1) / 25
        passo, menor = 0.3 * min(primeiro, maximo), 0.006 * min(primeiro, maximo)
        bom = casca.tentativa
        while True:
            if avanco:
                avanco(P)
            novo = min(P + passo, maximo)
            ut = _equilibrar(sis, u if du is None else u + du * (novo - P), novo, escala)
            longe = ut is not None and np.linalg.norm(ut.reshape(-1, 6)[:, :3], axis=1).max() > solto
            if ut is None or longe or casca.deformacao() > nl.LIMITE_PLASTICO:
                limite = NAO_EQUILIBROU if ut is None else DESLOCOU if longe else ESCOOU
                passo /= 3
                if passo < menor:
                    parada = limite
                    break
                continue
            if sis.voltas <= 3:                                                   # o caminho voltou a ser liso
                passo *= 2
            casca.aceitar()
            bom = casca.tentativa
            du, u, P = (ut - u) / (novo - P), ut, novo
            hist.append((P, float(np.linalg.norm(u.reshape(-1, 6)[:, :3], axis=1).max())))
            if P >= maximo:
                parada = FOLGA
                break
        est, _, s = bom
        t = np.sqrt(np.maximum(s[..., 0] ** 2 - s[..., 0] * s[..., 1] + s[..., 1] ** 2 + 3 * s[..., 2] ** 2, 0.0))
        return Colapso(P / gama, gama, parada, u.reshape(-1, 6), t[:, :, -2:].max(axis=(1, 2)) / 1000, est.alfa[:, :, -2:].max(axis=(1, 2)), tuple((a / gama, b) for a, b in hist), notas)

    def pior_colapso(self, fatores: dict[str, float], e: np.ndarray, modos: tuple[Modo, ...], primeiro: float,
                     avanco: Callable[[float], None] | None = None) -> Colapso:
        """O colapso com a barra torta para o lado mais desfavorável. O segundo lado só sobe até onde o primeiro chegou."""
        f, gama, glob = self.carga(fatores), self.gama(fatores), self.modo_global(e, modos) if self.op.torta else None
        um = self.colapso(f, modos, primeiro, gama, avanco=avanco, glob=glob)
        if glob is None or not self.lado_importa(glob.forma, fatores):
            return um
        outro = self.colapso(f, modos, min(primeiro, um.fator * gama), gama, um.fator, avanco, glob, -1)
        return um if outro.parada == FOLGA else outro

    # -------------------------------------------------------------------------------------------- solda entre a alma e as mesas
    def forcas_na_solda(self, u: np.ndarray) -> dict[str, np.ndarray]:
        """Por mesa, (seções, 4): forças por metro que a alma entrega à mesa ao longo da barra, na lateral e na vertical, e o momento que
        a dobra. São as forças dos elementos da alma nos nós do encontro, sem as pontas da barra."""
        m = self.malha
        alma = np.flatnonzero(np.array([p.nome == "Alma" for p in self.contorno.chapas])[m.chapa][m.tira])
        f = np.einsum("mij,mj->mi", self.ke[alma], u[self.gl[alma]])
        nos = np.zeros(len(u))
        np.add.at(nos, self.gl[alma], f)
        nos = nos.reshape(len(m.x), m.ns, 6)[:, :, [0, 1, 2, 3]] / m.tributaria()[:, None, None]
        baixo, cima = self.contorno.almas[0]
        return {"Mesa de cima": -nos[:, cima], "Mesa de baixo": -nos[:, baixo]}

    def soldas(self, nome: str, u: np.ndarray) -> list[Solda]:
        """O pior ponto de cada mesa. Filetes iguais dos dois lados da alma; o momento vira um binário entre eles."""
        op, s = self.op, self.secao
        if not (s.forma == "I" and s.soldado and op.perna > 0):
            return []
        a, fw, tw = op.perna / math.sqrt(2), lg.ELETRODOS[op.eletrodo], 1000 * s.tw
        x = self.malha.x
        saida = []
        for mesa, q in self.forcas_na_solda(u).items():
            pior, maior = None, -1.0
            for i in range(1, len(x) - 1):
                fl, ft, fv, mo = (abs(float(v)) for v in q[i])
                transversal = math.hypot(ft / 2, fv / 2 + 1000 * mo / tw)
                c = lg.filete(math.hypot(fl / 2, transversal), 1000.0, a, math.degrees(math.atan2(transversal, fl / 2)), fw)
                base = lg.Conferencia("Alma junto da solda", "6.5.5", math.hypot(fl, ft), 0.6 * self.aco.fy * tw / GAMA_A1, "kN/m", passos=(
                    Passo("tw", tw, "mm"), Passo("fy", self.aco.fy, "MPa"), Passo("γa1", GAMA_A1)))
                if (r := max(c.aproveitamento, base.aproveitamento)) > maior:
                    maior, pior = r, (c, base, i, (fl, fv, ft, mo))
            c, base, i, (fl, fv, ft, mo) = pior
            tf = dict(zip(("Mesa de cima", "Mesa de baixo"), (e for _, e in s.mesas or ((s.b, s.tf),) * 2)))[mesa] * 1000
            saida.append(Solda(mesa, nome, float(x[i]), fl, fv, ft, mo, (c, base, lg.conferir_perna(op.perna, min(tw, tf)))))
        return saida


@dataclass
class _Montagem:
    """O que `nao_linear.Sistema` lê da montagem."""
    K: sp.csr_matrix
    kl: sp.csr_matrix
    il: np.ndarray
    g: object


def _vm(s: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum(s[:, 0] ** 2 - s[:, 0] * s[:, 1] + s[:, 1] ** 2 + 3 * s[:, 2] ** 2, 0.0))


def _equilibrar(sis: nl.Sistema, u: np.ndarray, P: float, escala: float) -> np.ndarray | None:
    """Newton até o equilíbrio com P·f. None: não achou, ou o equilíbrio é instável (pivô negativo na tangente)."""
    alvo, il = P * sis.f[sis.il], sis.il
    fi, K = sis.avaliar(u)
    r = alvo - fi
    antes = np.inf
    for volta in range(25):
        sis.voltas = volta
        nr = np.linalg.norm(r)
        if nr <= 1e-4 * escala:
            lu = nl._fatorar(K)
            return u if lu is not None and (lu.U.diagonal() > 0).all() else None
        if not np.isfinite(nr) or volta > 8 and nr > 0.7 * antes:
            return None
        antes = nr
        du = sis.direcao(K, r)
        if du is None:
            return None
        u = u.copy()
        u[il] += du
        fi, K = sis.avaliar(u)
        r = alvo - fi
    return None


# ------------------------------------------------------------------------------------------------ tudo
def verificar(d: bc.DadosBarra, op: Opcoes | None = None, colapsos: int = 1, avanco: Callable[[str, float], None] | None = None,
              cancelar: Callable[[], bool] | None = None) -> ResultadoMEF:
    """Todas as combinações últimas na análise elástica e na flambagem; o colapso, nas `colapsos` mais desfavoráveis."""
    feito = 0.0

    def passo(texto: str, parte: float) -> None:
        nonlocal feito
        if cancelar is not None and cancelar():
            raise Cancelado
        if avanco is not None:
            feito = max(feito, parte)
            avanco(texto, feito)
    passo("Montando a malha", 0.02)
    mod = Modelo(d, op)
    combos, soldas = [], {}
    fatores = bc.combinacoes_ultimas(d)
    if not fatores:
        raise ValueError("informe pelo menos uma carga")
    for k, c in enumerate(fatores):
        nome = bc.texto_da_combinacao(c)
        passo(f"Tensões e flambagem: {nome}", 0.1 + 0.4 * k / len(fatores))
        u = mod.linear(mod.carga(c))
        e = mod.esforcos(u)
        combos.append(Combinacao(nome, c, u.reshape(-1, 6), mod.von_mises(e), mod.flambagem(e)))
        for s in mod.soldas(nome, u):
            if s.mesa not in soldas or s.pela_forca > soldas[s.mesa].pela_forca:
                soldas[s.mesa] = s
    fy = mod.aco.fy
    ordem = sorted(combos, key=lambda c: _estimativa(c, fy) / mod.gama(c.fatores))
    razao = None
    for k, c in enumerate(ordem):
        estimado = _estimativa(c, fy)
        # além das pedidas, as que podem não passar, pela razão entre o colapso calculado e o estimado
        if k >= colapsos and razao * estimado / mod.gama(c.fatores) > (1.15 if min(x.colapso.fator for x in ordem[:k] if x.colapso) >= 1 else 0):
            continue
        base = 0.5 + 0.5 * (1 - 0.5 ** k)
        alvo = min(estimado, MAIOR_FATOR)
        c.colapso = mod.pior_colapso(c.fatores, mod.esforcos(c.u.ravel()), c.modos, estimado, avanco=lambda p, c=c, k=k, base=base, alvo=alvo: passo(
            f"Colapso: {c.nome}", base + 0.5 ** (k + 1) * 0.5 * min(p / alvo, 0.98)))
        r = c.colapso.fator * c.colapso.gama / estimado
        razao = r if razao is None else min(razao, r)
    return ResultadoMEF(d, mod.op, mod.secao, mod.aco, mod.malha, combos, list(soldas.values()), _avisos(mod))


def _estimativa(c: Combinacao, fy: float) -> float:
    """Fator de colapso aproximado: escoamento e flambagem combinados (Rankine)."""
    escoa = fy / max(float(np.quantile(c.tensao, 0.995)), 1e-9) * 1.1
    return 1 / (1 / escoa + 1 / c.critico)


def _avisos(m: Modelo) -> list[str]:
    a = list(m.malha.avisos)
    if m.secao.forma == "I" and not m.secao.soldado:
        a.append("Perfil laminado sem os raios entre a alma e a mesa, a favor da segurança na torção.")
    if m.op.ponto_da_carga == pm.NO_CENTRO:
        a.append("Carga no centro de cisalhamento, como na conta pela norma. Se ela assenta na mesa de cima, escolha esse ponto: a barra resiste menos.")
    return a
