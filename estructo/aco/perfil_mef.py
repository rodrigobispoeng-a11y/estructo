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

A dupla cantoneira e o caixão são dois perfis que só se tocam nas ligações; a terça contínua é a linha inteira, com os dois perfis no transpasse; e
a força que entra pela mesa num comprimento de apoio dobra e enruga a alma (MET.24c). Hipóteses e conferências nas D-3190 e D-3191. Eixos e unidades em `perfil_malha`; tensões do resultado em MPa.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import LinearOperator, eigsh, splu

from estructo.aco import barra_carregada as bc
from estructo.aco import caixao_dobrado as cx
from estructo.aco import dobrados as do
from estructo.aco import cantoneira_dupla as cd
from estructo.aco import ligacoes as lg
from estructo.aco import perfil_malha as pm
from estructo.aco import terca_continua as tc
from estructo.aco.barras import NaoPrevisto, Passo
from estructo.aco.materiais import GAMA_A1, NI, Aco, E
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.perfil_mef_processo import Ajudante
from estructo.aco.secoes import SecaoAco
from estructo.mef import analise as an
from estructo.mef import cascas_lote as cl
from estructo.mef import nao_linear as nl
from estructo.mef.corrotacional import CascaCorrotacional, compor
from estructo.processos_trabalho import um_fio_de_algebra

LOCAL, DISTORCIONAL, LATERAL, FLEXAO, TORCAO = "Local", "Distorcional", "Lateral com torção", "Flexão", "Flexo-torção"
COMPONENTE, ENRUGAMENTO = "De um perfil entre ligações", "Enrugamento da alma"
GLOBAIS = (LATERAL, FLEXAO, TORCAO)
MODOS = 6
DUAS_SIMETRIAS = ("I", "TQ", "TR", "TC", *do.CAIXAS)
RESIDUAL = 0.3                                              # tensão residual nas mesas do I sobre fy (NBR 8800, D.2)
TORTA, ONDULADA = 1 / 1000, 1 / 200                         # imperfeição da barra (× comprimento da onda) e da chapa (× largura)
PATAMAR = E / 1000                                          # inclinação do patamar de escoamento
PRECISAO = 0.004                                            # do colapso: parte da carga entre o último equilíbrio e a que já não se equilibra
MAIOR_FATOR = 3.0                                           # a subida da carga para aqui: folga de três vezes
ESCOOU, NAO_EQUILIBROU, FOLGA = "Deformação plástica no limite de 5 %", "Perda de estabilidade", "Folga maior que três vezes"
DESLOCOU = "Deslocamento de 1/25 do vão"
MAXIMO_DA_CONTINUA = range(6000, 15001, 1000)               # elementos: o menor que não alonga demais a malha
CHAPA_DE_LIGACAO = cd.CHAPA / 1000                                     # comprimento da chapa entre as duas cantoneiras (m)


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
    cordao: float = 0.05                                    # m, de cada cordão intermitente do caixão
    parafuso: float = 0.0                                   # mm, o de cada ligação da dupla cantoneira; 0: soldada, se houver `perna`
    classe: str = "ASTM A325"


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
    juntas: tuple[np.ndarray, ...] = field(default=(), repr=False)     # `forcas_na_junta` ou `forcas_nas_ligacoes` por vez a carga, com a barra torta para cada lado

    @property
    def aproveitamento(self) -> float:
        return 1 / self.fator if self.fator > 0 else math.inf


class _Conferida:
    conferencias: tuple[lg.Conferencia, ...]

    @property
    def pela_forca(self) -> float:
        """Sem as medidas construtivas, que não dependem da carga."""
        return max((c.aproveitamento for c in self.conferencias if c.unidade != "mm"), default=0.0)

    @property
    def aproveitamento(self) -> float:
        return max((c.aproveitamento for c in self.conferencias), default=0.0)


@dataclass(frozen=True)
class Ligacao(_Conferida):
    """A ligação mais carregada das que unem as duas cantoneiras no vão."""
    combinacao: str
    x: float
    forcas: cd.Forcas
    minima: bool = False                                    # a força ao longo é a da barra comprimida torta de lado, maior que a da malha
    conferencias: tuple[lg.Conferencia, ...] = ()


@dataclass(frozen=True)
class Solda(_Conferida):
    """O ponto mais carregado do cordão entre a alma e uma mesa, com as forças por metro de barra dos dois filetes juntos (kN/m), ou o de uma
    junta do caixão, por metro de cordão."""
    mesa: str
    combinacao: str
    x: float
    longitudinal: float
    transversal: float                                      # no plano da alma
    lateral: float                                          # fora do plano da alma
    momento: float                                          # kN·m/m, que dobra a alma
    conferencias: tuple[lg.Conferencia, ...] = ()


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
    ligacao: Ligacao | None = None                          # da dupla cantoneira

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
        return bool(com) and all(c.colapso.fator >= 1 for c in com) and all(s.aproveitamento <= 1 + 1e-9 for s in (*self.soldas, *((self.ligacao,) if self.ligacao else ())))


# ------------------------------------------------------------------------------------------------ modelo
@dataclass(frozen=True)
class Assento:
    """Onde a mesa assenta numa chapa. `k`: rigidez entre os deslocamentos verticais dos `nos`. `dobra`: da alma ao fim da dobra, com sinal (m)."""
    nos: np.ndarray
    k: np.ndarray
    lado: int                                               # 0: chapa embaixo da barra; 1: em cima
    e_apoio: bool
    dobra: np.ndarray


class Rolagem:
    """O ponto de contato do perfil dobrado, que anda para a alma quando a dobra gira e levanta a mesa da chapa: parcela não linear de
    `nao_linear.Sistema`.

    A dobra é um arco de círculo que rola na chapa plana. O ponto do contato fica sempre na vertical do centro do arco, que gira com o fim da
    dobra: com o giro θ, ele sobe r·(1 − cos θ) menos que o fim da dobra e anda r·sen θ para a alma. Se a dobra gira ao contrário, a mesa encosta
    na chapa e a força fica no fim da dobra, a favor da segurança. `f`: força da ação em cada nó, em kN, por vez a carga."""
    no_modelo = False

    def __init__(self, a: Assento, f: np.ndarray) -> None:
        self.a, self.f, self.fator = a, f, 0.0
        self.gl = np.concatenate([6 * a.nos + 2, 6 * a.nos + 3])[None]
        self.r, self.sobe = np.abs(a.dobra) * (1 if a.lado else -1), np.sign(a.dobra) * (-1 if a.lado else 1)

    def avaliar(self, u: np.ndarray, matriz: bool):
        """Só o que a rolagem muda: a parte linear já está na matriz da barra."""
        n, giro = len(self.a.nos), u[6 * self.a.nos + 3]
        rola = giro * self.sobe > 0
        anda = np.where(rola, self.r * (1 - np.cos(giro)), 0.0)                       # o contato menos o fim da dobra, na vertical
        braco = np.where(rola, self.r * np.sin(giro), 0.0)
        sobra = self.a.k @ anda
        forca = self.a.k @ u[6 * self.a.nos + 2] + sobra - self.fator * self.f
        f = np.concatenate([sobra, braco * forca])[None]
        if not matriz:
            return f, None
        k = np.zeros((2 * n, 2 * n))
        k[:n, n:] = self.a.k * braco
        k[n:, :n] = k[:n, n:].T
        k[n:, n:] = braco[:, None] * self.a.k * braco + np.diag(np.where(rola, self.r * np.cos(giro) * forca, 0.0))
        return f, k[None]


class Modelo:
    """A barra discretizada, com a rigidez elástica fatorada e as cargas unitárias de cada ação."""

    def __init__(self, d: bc.DadosBarra, op: Opcoes | None = None) -> None:
        self._geometria(d, op)
        self._montar()

    def _geometria(self, d: bc.DadosBarra, op: Opcoes | None) -> None:
        self.d, self.op = d, op or Opcoes()
        d.validar()
        self.secao, self.aco = bc.secao_da_barra(d.perfil, d.afastamento, d.solda_continua), buscar_aco(d.aco)
        self.contorno = pm.contorno(self.secao)
        self.terca = tc._terca(d, self.secao, self.aco) if d.esquema == bc.CONTINUA else None
        self.comprimento = d.comprimento
        self.apoios = self.terca.linha.apoios if self.terca else {bc.BIAPOIADA: (0.0, d.vao), bc.ENGASTE_APOIO: (d.vao,)}.get(d.esquema, ())
        self.travamentos = self.terca.travamentos if self.terca else tuple(d.lb * k for k in range(1, d.travamentos + 1))
        self.tem_p = any(c.p for c in (d.permanente, d.variavel, d.vento))
        m = self.malha = self._malhar()
        self.contorno = m.contorno
        self.solta = m.de_ligacao[m.tira]                                         # elementos que só ligam os dois perfis

    def _montar(self) -> None:
        d, m = self.d, self.malha
        n, nq = len(m.nos), len(m.quads)
        xyz = m.nos[m.quads]
        xy = np.einsum("mij,mkj->mki", m.eixos[:, :2], xyz - xyz.mean(axis=1, keepdims=True))
        e, v = np.full(nq, 1000.0 * E), np.full(nq, NI)
        if self.terca:                                                            # folga dos furos no transpasse
            meio = xyz[:, :, 0].mean(axis=1)
            for k in range(1, d.numero_vaos):
                a, b = self.terca.linha.transpasse(k)
                e[(meio > a) & (meio < b)] *= d.rigidez_transpasse
        self.lote = cl.Lote(xy, e, v, m.espessura, np.zeros(nq), e, v, np.ones(nq, bool))
        self.gl = (6 * m.quads[:, :, None] + np.arange(6)).reshape(nq, 24)
        self.ke = an._girar(self.lote.rigidez(), m.eixos)
        self.assentos = self._assentadas()
        self.extra = self._topo_rigido() + self._garfos() + self._lacos()
        for a in self.assentos:
            self.extra = self.extra + an._espalhar(6 * a.nos[None] + 2, a.k[None], 6 * n)
        self.K = an._espalhar(self.gl, self.ke, 6 * n) + self.extra
        self.livres = np.flatnonzero(~self._presos())
        self.kl = self.K[self.livres][:, self.livres].tocsr()
        self.kl = (self.kl + self.kl.T) / 2
        self.ordem = _Ordem(m.nos, self.kl, self.livres)
        self.lu = self.ordem.fatorar(self.kl) or _lu(self.kl)
        self.formas = None                                                        # os últimos modos, para procurar os da outra combinação perto
        self.acoes = self._acoes()

    def _malhar(self) -> pm.Malha:
        d, s, h = self.d, self.secao, self.secao.h
        marcas = [*self.apoios, *self.travamentos, *([d.posicao_p] if self.tem_p else ())]
        passo, finos, L = 1.25 * h / self.op.finura, [], self.comprimento
        if self.tem_p and d.apoio_p:
            a, b = d.posicao_p - d.apoio_p / 2, d.posicao_p + d.apoio_p / 2
            marcas += [a, b]
            finos.append((a - h, b + h, min(passo, d.apoio_p / 4)))
        if d.apoio and self.apoios:
            if s.forma in ("L", "T", "TC", "2L"):
                raise NaoPrevisto("cantoneira, T e tubo circular apoiados pela mesa: ligue a aba, a alma ou a parede no apoio")
            for x in self.apoios:
                marcas += [x - d.apoio / 2, x + d.apoio / 2]
                finos.append((x - d.apoio / 2 - h, x + d.apoio / 2 + h, min(passo, d.apoio / 4)))
        sobra = self._sobra()
        maximos = (pm.MAXIMO_ELEMENTOS,)
        if self.terca:
            maximos, linha = MAXIMO_DA_CONTINUA, self.terca.linha
            tr = [linha.transpasse(k) for k in range(1, d.numero_vaos)]
            marcas += [x for par in tr for x in par]
            finos += [(a - h / 2, b + h / 2, passo) for a, b in tr]
        finos = [(max(a, -sobra[0]), min(b, L + sobra[1]), q) for a, b, q in finos]
        for maximo in maximos:
            m = pm.gerar(self.contorno, L, marcas, self.op.finura, maximo, sobra, self._ligados(), tuple(finos))
            if not m.avisos:
                break
        if not self.terca:
            return m
        if m.avisos:                                                              # com a malha alongada a flambagem das chapas sairia alta
            raise NaoPrevisto("terça contínua comprida demais para esta malha: use menos vãos, que os do meio se repetem, ou uma malha mais aberta")
        ts = [p.tw for p in self.terca.perfis]
        return pm.sobrepor(m, [(-1.0 if k == 0 else linha.apoios[k], linha.apoios[k + 1] + (1.0 if k == len(ts) - 1 else 0.0), t) for k, t in enumerate(ts)],
                           [(a, b, ts[k], ts[k + 1]) for k, (a, b) in enumerate(tr) if b - a > 1e-6])

    def _sobra(self) -> tuple[float, float]:
        """Quanto a barra passa de cada ponta: meio comprimento de apoio, ou o que falta para a carga da ponta do balanço assentar inteira."""
        d, L = self.d, self.comprimento
        a, b = (d.apoio / 2 if x in self.apoios else 0.0 for x in (0.0, L))
        return a, max(b, d.posicao_p + d.apoio_p / 2 - L) if self.tem_p and d.esquema == bc.BALANCO else b

    def _ligados(self) -> tuple[tuple[float, float], ...] | None:
        """Onde os dois perfis estão ligados: chapas espaçadas na dupla cantoneira; cordões no caixão, contínuos numa altura junto das pontas e da carga
        concentrada. None: em toda a barra."""
        d, s, L = self.d, self.secao, self.comprimento
        acoes = (d.permanente, d.variavel, d.vento)
        comprimida, tracionada = any(c.n > 0 for c in acoes), any(c.n < 0 for c in acoes)
        if s.forma == "2L":
            n = bc.ligacoes_intermediarias(d, s, comprimida)
            c = min(CHAPA_DE_LIGACAO, L / (n + 1) / 2)
            return tuple((min(max(x - c / 2, 0.0), L - c), min(max(x + c / 2, c), L)) for x in np.linspace(0, L, n + 2).tolist())
        if s.forma not in do.CAIXAS or d.solda_continua:
            return None
        if self.op.cordao <= 0:
            raise ValueError("informe o comprimento do cordão de solda")
        self.entre_cordoes = d.espacamento_solda or math.floor(200 * bc.espacamento_da_solda(d, s, comprimida, tracionada) + 1e-6) / 200
        if (livre := self.entre_cordoes - self.op.cordao) < 1e-3:                  # de eixo a eixo
            return None
        antes, depois = self._sobra()
        cheios = [(-antes, s.h), (L - s.h, L + depois)]
        if self.tem_p:
            cheios.append((d.posicao_p - max(d.apoio_p, s.h) / 2, d.posicao_p + max(d.apoio_p, s.h) / 2))
        juntos: list[list[float]] = []
        for a, b in sorted((max(a, -antes), min(b, L + depois)) for a, b in cheios):
            if juntos and a <= juntos[-1][1] + self.op.cordao:
                juntos[-1][1] = max(b, juntos[-1][1])
            else:
                juntos.append([a, b])
        saida = [tuple(juntos[0])]
        for a, b in juntos[1:]:
            vazio = a - saida[-1][1]
            n = max(math.ceil((vazio - livre) / (livre + self.op.cordao) - 1e-9), 0)                 # cordões no meio
            folga, x = (vazio - n * self.op.cordao) / (n + 1), saida[-1][1]
            if folga < 1e-3:
                return None
            for _ in range(n):
                saida.append((x + folga, x + folga + self.op.cordao))
                x += folga + self.op.cordao
            saida.append((a, b))
        return tuple(saida)

    def _presos(self) -> np.ndarray:
        d, m, almas = self.d, self.malha, self.contorno.almas
        preso = np.zeros((len(m.nos), 6), bool)
        a, b = m.nos_da_secao(0), m.nos_da_secao(len(m.x) - 1)
        apoiadas = [m.nos_da_secao(m.secao(x)) for x in self.apoios]
        for nos in apoiadas:                                                      # garfo: a seção não se desloca nem gira no plano dela
            if d.apoio:                                                           # apoiada pela mesa: só as pontas da alma param de lado
                preso[nos[[k for par in almas for k in par]], 1] = True
            else:
                preso[nos, 3] = True                                              # o deslocamento fica nas molas de `_garfos`
        if d.esquema in (bc.BIAPOIADA, bc.CONTINUA):
            preso[apoiadas[0][almas[0][0]], 0] = True
        else:
            preso[a] = True
            if d.esquema == bc.BIENGASTADA:
                preso[b, 1:] = True                                                # livre só para encurtar, inteira: `_topo_rigido`
        travados = pm.nos_travados(self.contorno, self.op.travada)
        for x in self.travamentos:
            preso[m.nos_da_secao(m.secao(x))[travados], 1] = True
        if d.mesa_contida:
            for no in pm.nos_travados(self.contorno, pm.SO_EM_CIMA):
                preso[np.arange(len(m.x)) * m.ns + no, 1] = True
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
        pontas = () if self.d.apoio else [m.secao(x) for x in self.apoios]
        k = 1e3 * E * 1000 * m.area / m.larguras.min() / m.ns
        soma = sp.csr_matrix((n, n))
        for i in pontas:
            for eixo in (0, 1):
                a = m.sec[:, eixo] - m.sec[:, eixo].mean()
                g = 6 * m.nos_da_secao(i) + 1 + eixo
                soma = soma + an._espalhar(g[None], (k * (np.eye(m.ns) - np.outer(a, a) / (a @ a)))[None], n)
        return soma

    def _lugares_apoiados(self) -> list[tuple[float, float, int, bool]]:
        """(posição, comprimento, mesa: 0 embaixo, 1 em cima; se é apoio) de cada força que entra pela mesa."""
        d = self.d
        saida = [(x, d.apoio, 0, True) for x in self.apoios if d.apoio]
        if self.tem_p and d.apoio_p:
            saida.append((d.posicao_p, d.apoio_p, int(self.op.ponto_da_carga != pm.NA_MESA_DE_BAIXO), False))
        return saida

    @property
    def _na_alma(self) -> np.ndarray:
        """(ns,): os nós da seção que são da alma, ou do que faz as vezes dela na cantoneira e no tubo circular."""
        m = self.malha
        saida = np.zeros(m.ns, bool)
        saida[m.tiras[np.array([p.nome in ("Alma", "Aba vertical", "Parede") for p in self.contorno.chapas])[m.chapa]].ravel()] = True
        return saida

    def _assentadas(self) -> list[Assento]:
        """As ligações da barra com cada chapa em que ela assenta. A chapa não dobra: os nós sob ela ficam em linha reta ao longo da barra, com inclinação
        livre. No apoio, a média do deslocamento vertical no comprimento dele é zero: a reação sai uniforme e não engasta."""
        m, saida, forte = self.malha, [], 1e3 * E * 1000 * self.malha.t.max()
        for x, comprimento, lado, e_apoio in self._lugares_apoiados():
            secoes = np.flatnonzero(np.abs(m.x - x) <= comprimento / 2 + 1e-9)
            pares = np.array([(par[lado], alma[lado]) for par, alma in zip(self.contorno.assentos or self.contorno.almas, self.contorno.almas, strict=True)])
            nos = (secoes[:, None] * m.ns + pares[:, 0]).ravel()
            q = np.linalg.qr(np.column_stack([np.ones(len(secoes)), m.x[secoes] - x]))[0]
            k = 0.1 * forte * np.kron(np.eye(len(secoes)) - q @ q.T, np.eye(len(pares)))
            if e_apoio:
                pesos = np.repeat(m.tributaria(x - comprimento / 2, x + comprimento / 2)[secoes] / comprimento / len(pares), len(pares))
                k += forte * len(pesos) * np.outer(pesos, pesos)
            dobra = m.sec[pares[:, 0], 0] - m.sec[pares[:, 1], 0]                      # da alma ao fim da dobra
            saida.append(Assento(nos, k, lado, e_apoio, np.tile(dobra, len(secoes))))
        return saida

    def _lacos(self) -> sp.csr_matrix:
        """A solda de topo do caixão de dois U: os dois nós do mesmo lugar andam e giram juntos onde há cordão."""
        n = 6 * len(self.malha.nos)
        i, j, k = self._pares_unidos()
        if not len(i):
            return sp.csr_matrix((n, n))
        gi, gj = (6 * v[:, None] + np.arange(6) for v in (i, j))
        blocos = np.block([[np.diag(k), -np.diag(k)], [-np.diag(k), np.diag(k)]])
        return an._espalhar(np.hstack([gi, gj]), np.broadcast_to(blocos, (len(i), 12, 12)), n)

    def _pares_unidos(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(nós de um perfil, nós do outro, rigidez de cada grau): as juntas de `lacos`, uma depois da outra, nas seções com cordão."""
        m, t = self.malha, self.secao.tw
        com = np.flatnonzero(np.any([(m.x > a - 1e-9) & (m.x < b + 1e-9) for a, b in m.ligados], axis=0))
        i, j = (np.array([com * m.ns + par[k] for par in self.contorno.lacos], int).ravel() for k in (0, 1))
        return i, j, 1e3 * E * 1000 * t * np.repeat([1.0, t * t], 3)

    def _acoes(self) -> dict[str, np.ndarray]:
        """Os vetores de carga (6·nós,) de cada ação característica."""
        d, m, op, L = self.d, self.malha, self.op, self.comprimento
        s, k = math.sin(math.radians(d.inclinacao)), math.cos(math.radians(d.inclinacao))
        peso = np.zeros(m.ns)
        for (i, j), w in zip(m.tiras, m.areas):
            peso[[i, j]] += w / 2
        topo = peso / peso.sum()

        def vetor(q=(0.0, 0.0), p=(0.0, 0.0), n=0.0, trechos=((0.0, L),)) -> np.ndarray:
            f = np.zeros((len(m.x), m.ns, 6))
            if any(q):
                f[:, :, 1:3] += sum(m.tributaria(*t) for t in trechos)[:, None, None] * pm.carga_na_secao(m, op.ponto_da_carga, *q)
            if any(p):
                f[:, :, 1:3] += self._parcelas_de_p()[:, None, None] * pm.carga_na_secao(m, op.ponto_da_carga, *p, assentada=bool(d.apoio_p))
            if n:
                f[m.secao(0.0), :, 0] += n * topo
                f[m.secao(L), :, 0] -= n * topo
            return f.ravel()
        saida = {}
        for nome, c, gravidade in ((bc.G, d.permanente, True), (bc.Q, d.variavel, True), (bc.V, d.vento, False)):
            sen, cos = (s, k) if gravidade else (0.0, 1.0)
            saida[nome] = vetor((c.q * sen + c.qx, -c.q * cos), (c.p * sen, -c.p * cos), c.n)
        for nome, vaos in self.alternadas().items():
            c, a = d.variavel, self.apoios
            saida[nome] = vetor((c.q * s + c.qx, -c.q * k), trechos=[(a[i], a[i + 1]) for i in vaos])
        massa = bc.massa(self.secao) * m.tributaria()
        if self.terca:
            massa = sum(bc.massa(p) * m.tributaria(*self.terca.linha.perfil_do_vao(i)) for i, p in enumerate(self.terca.perfis))
        pp = np.zeros((len(m.x), m.ns, 6))
        pp[:, :, 1:3] = bc.GRAVIDADE * massa[:, None, None] * topo[:, None] * np.array([s, -k])
        saida[bc.PP] = pp.ravel()
        return saida

    def alternadas(self) -> dict[str, tuple[int, ...]]:
        d = self.d
        return tc.alternancias(d.numero_vaos) if self.terca and d.alternar and not d.variavel.nula else {}

    def combinacoes(self) -> list[dict[str, float]]:
        return tc._alternar(bc.combinacoes_ultimas(self.d), list(self.alternadas()))

    def _parcelas_de_p(self) -> np.ndarray:
        """A parte da concentrada em cada seção: uniforme no comprimento em que ela assenta ou, sem ele, em meia altura."""
        m, p, a = self.malha, self.d.posicao_p, self.d.apoio_p / 2
        saida = m.tributaria(p - a, p + a)
        if saida.sum() > 0:
            return saida / saida.sum()
        k = np.flatnonzero(np.abs(m.x - p) <= self.secao.h / 4 + 1e-9)
        k = k if len(k) else np.array([m.secao(p)])
        dx = m.x[k] - m.x[k].mean()                                               # partes iguais, corrigidas para a resultante cair em `p`
        saida[k] = 1 / len(k) + (dx * (p - m.x[k].mean()) / (dx @ dx) if len(k) > 1 else 0.0)
        return saida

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
        return np.where(self.solta, 0.0, np.max([_vm(c[:, :3] / t + k * 6 * c[:, 3:] / t ** 2) for k in (-1, 1)], axis=0) / 1000)

    # -------------------------------------------------------------------------------------------- flambagem
    def flambagem(self, e: np.ndarray, quantos: int = MODOS) -> tuple[Modo, ...]:
        """(K + λ·KG)·φ = 0, os menores λ > 0. Enquanto K + σ·KG é definida positiva, nenhum deles é menor que σ: com σ logo abaixo do primeiro, a
        iteração de Lanczos precisa de poucas voltas (Grimes, Lewis e Simon, 1994)."""
        k, n = self.kl, len(self.livres)
        kg = self._geometrica(e)
        sigma, lu = self._abaixo_do_critico(kg)
        if lu is None:
            return self._modos(kg, k, self.lu, quantos)
        nu, x = eigsh(k, k=quantos, M=kg, sigma=sigma, mode="buckling", which="LA", tol=1e-8, ncv=3 * quantos,
                      OPinv=LinearOperator((n, n), matvec=lu.solve), v0=np.random.default_rng(0).standard_normal(n))
        ordem = np.argsort(nu)
        self.formas = x
        return self._formas(1 / nu[ordem], x[:, ordem])

    def _abaixo_do_critico(self, kg: sp.csr_matrix):
        """(σ, fatoração de K − σ·kg) com σ entre a metade e o primeiro fator crítico, ou perto disso."""
        fatorar, s, bom, ruim = lambda s: self.ordem.fatorar(self.kl - s * kg), 1.0, None, None
        if self.formas is not None:                                               # o fator crítico com as formas da outra combinação: por cima
            x = self.formas
            mi = np.linalg.eigvals(np.linalg.solve(x.T @ (self.kl @ x), x.T @ (kg @ x))).real.max()
            if mi > 1e-9:
                s = 0.8 / mi
                if (lu := fatorar(s)) is not None:
                    return s, lu
                ruim = s
        for _ in range(12):
            s = s if bom is ruim is None else 2 * bom[0] if ruim is None else ruim / 2 if bom is None else (bom[0] + ruim) / 2
            if (lu := fatorar(s)) is None:
                ruim = s
            else:
                bom = s, lu
            if bom and ruim and bom[0] > 0.6 * ruim:
                break
        return bom or (0.0, None)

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
        kl = K[self.livres][:, self.livres]
        kl = (kl + kl.T) / 2
        return next((x for x in self._modos(self._geometrica(e), kl, _lu(kl), 2) if x.tipo in GLOBAIS), None)

    def _geometrica(self, e: np.ndarray) -> sp.csr_matrix:
        """A rigidez geométrica dos graus livres, com o sinal trocado."""
        kg = an._geometrica_das_areas(self.lote, self.malha.quads, e[:, :, :3], self.K.shape[0])
        return (-kg[self.livres][:, self.livres]).tocsr()

    def _modos(self, kg: sp.csr_matrix, k: sp.csr_matrix, lu, quantos: int) -> tuple[Modo, ...]:
        n = len(self.livres)
        mi, x = eigsh(kg, k=quantos, M=k, Minv=LinearOperator((n, n), matvec=lu.solve), which="LA", tol=1e-7,
                      v0=np.random.default_rng(0).standard_normal(n), ncv=max(4 * quantos, 24))
        return self._formas(mi, x)

    def _formas(self, mi: np.ndarray, x: np.ndarray) -> tuple[Modo, ...]:
        """Os modos de autovalores `mi` = 1/λ, do menor λ > 0 ao maior."""
        ordem = [j for j in np.argsort(-mi) if mi[j] > 1e-9]
        mi, x, i = mi[ordem], _repetivel(mi[ordem], x[:, ordem]), self.livres
        modos = []
        for j in range(len(mi)):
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
        paredes = self.contorno.paredes
        if lugares := self._lugares_apoiados():
            perto = np.any([np.abs(m.x - x) <= a / 2 + self.secao.h for x, a, *_ in lugares], axis=0)
            quanto = np.linalg.norm(resto, axis=2).max(axis=0)
            if (resto[perto] ** 2).sum() > 0.9 * (resto ** 2).sum() and quanto[self._na_alma].max() > 0.4 * quanto.max():
                return ENRUGAMENTO
        if self.contorno.partes:
            sobra, partes = 0.0, m.partes
            for parte in np.unique(partes):
                k = np.flatnonzero(partes == parte)
                B = A[np.column_stack([2 * k, 2 * k + 1]).ravel()]
                yk = d[:, k].reshape(len(m.x), -1).T
                sobra += ((yk - B @ np.linalg.lstsq(B, yk, rcond=None)[0]) ** 2).sum()
            if sobra < 0.15 * total:
                return COMPONENTE
        dobras = [k for k in range(len(self.contorno.xy)) if sum(k in (p.i, p.j) for p in paredes) > 1]
        return LOCAL if (d[:, dobras] ** 2).sum(axis=2).max() < 0.05 * (d ** 2).sum(axis=2).max() else DISTORCIONAL

    def _fletida(self) -> bool:
        return any(c.q or c.qx or c.p for c in (self.d.permanente, self.d.variavel, self.d.vento))

    # -------------------------------------------------------------------------------------------- colapso
    def gama(self, fatores: dict[str, float]) -> float:
        n = self.axial(fatores)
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

    def axial(self, fatores: dict[str, float]) -> float:
        """kN, compressão positiva."""
        return self.d.permanente.n * fatores.get(bc.G, 0) + self.d.variavel.n * fatores.get(bc.Q, 0) + self.d.vento.n * fatores.get(bc.V, 0)

    def lado_importa(self, forma: np.ndarray, fatores: dict[str, float]) -> bool:
        """Se a barra torta para um lado resiste diferente da torta para o outro. Não, quando a seção, a carga e o modo são simétricos."""
        s, d = self.secao.forma, self.d
        acoes = [(d.permanente, bc.G), (d.variavel, bc.Q), (d.vento, bc.V)]
        acoes = [c for c, a in acoes if fatores.get(a) and not c.nula]
        peso = bool(fatores.get(bc.PP))
        if s in DUAS_SIMETRIAS and not peso and not any(c.q or c.qx or c.p for c in acoes) and len(set(self.secao.mesas)) < 2:
            return False
        if s not in (*DUAS_SIMETRIAS, "T", "2L") or d.inclinacao or any(c.qx for c in acoes):
            return True
        anda = forma[:, 1:3].reshape(len(self.malha.x), -1, 2).mean(axis=1)
        return float((anda[:, 1] ** 2).sum()) > 0.02 * float((anda ** 2).sum())

    def imperfeicao(self, modos: tuple[Modo, ...], glob: Modo | None = None, lado: int = 1,
                    onda: int = 1) -> tuple[np.ndarray, tuple[str, ...]]:
        """(nós, 3), m: o primeiro modo global e o primeiro de chapa, com a amplitude de fabricação de cada um."""
        d0, notas = np.zeros((len(self.malha.nos), 3)), []
        n = "{:.1f}".format
        glob = glob or next((x for x in modos if x.tipo in GLOBAIS), None)
        chapa = self._modo_de_chapa(modos)
        if glob is not None and self.op.torta:
            meia = min(self.comprimento * (2 if self.d.esquema == bc.BALANCO else 1) / self._meias_ondas(glob.forma), 2 * self.maior_vao)
            d0 += lado * self.op.torta * meia * glob.forma[:, :3]
            notas.append(f"{glob.tipo}: {n(1000 * self.op.torta * meia)} mm".replace(".", ","))
        if chapa is not None:
            amp = self.op.ondulada * self.contorno.maior_chapa
            if chapa.tipo == COMPONENTE:                                          # cada perfil torto entre uma ligação e outra
                amp = self.op.torta * max(b - a for (_, a), (b, _) in zip(self.malha.ligados, self.malha.ligados[1:]))
            formas = [chapa] if chapa.tipo != ENRUGAMENTO else self._um_por_lugar(modos)
            d0 += onda * amp * sum(k.forma[:, :3] for k in formas)
            notas.append(f"{chapa.tipo}: {n(1000 * amp)} mm".replace(".", ","))
        return d0, tuple(notas)

    def _modo_de_chapa(self, modos: tuple[Modo, ...]) -> Modo | None:
        """O que ondula as chapas na imperfeição, se estiver perto do primeiro modo."""
        chapa = next((x for x in modos if x.tipo not in GLOBAIS), None)
        return chapa if chapa is not None and self.op.ondulada and chapa.fator < 4 * modos[0].fator else None

    def _um_por_lugar(self, modos: tuple[Modo, ...]) -> list[Modo]:
        """O primeiro modo de enrugamento de cada apoio e da carga: a alma nasce ondulada em todos."""
        lugares, achados = np.array([x for x, *_ in self._lugares_apoiados()]), {}
        for k in modos:
            if k.tipo == ENRUGAMENTO:
                onde = self.malha.nos[int(np.linalg.norm(k.forma[:, 1:3], axis=1).argmax()), 0]
                achados.setdefault(int(np.abs(lugares - onde).argmin()), k)
        return list(achados.values())

    @property
    def maior_vao(self) -> float:
        return max(self.terca.linha.vaos) if self.terca else self.d.vao

    def _meias_ondas(self, forma: np.ndarray) -> int:
        """Quantas vezes o deslocamento lateral do modo troca de lado, mais uma."""
        d = forma[:, 1:3].reshape(len(self.malha.x), -1)
        v = d[:, int(np.abs(d).max(axis=0).argmax())]
        s = np.sign(v[np.abs(v) > 0.05 * np.abs(v).max()])
        return 1 + int((np.diff(s) != 0).sum())

    def colapso(self, f: np.ndarray, modos: tuple[Modo, ...], primeiro: float, gama: float = GAMA_A1, maximo: float = MAIOR_FATOR,
                avanco: Callable[[float], None] | None = None, glob: Modo | None = None, lado: int = 1, onda: int = 1) -> Colapso:
        """Sobe a carga `f` até o último equilíbrio estável. `primeiro`: estimativa do fator, para o tamanho dos passos. `lado` e `onda`: os
        sinais da barra torta e da chapa ondulada."""
        maximo = maximo * gama
        m, nq = self.malha, len(self.malha.quads)
        d0, notas = self.imperfeicao(modos, glob, lado, onda)
        et = PATAMAR
        fy = np.where(self.solta, 1e3, 1.0) * 1000.0 * self.aco.fy                # as ligações ficam elásticas
        casca = CascaCorrotacional(self.lote, m.quads, fy, np.full(nq, 1000 * E * et / (E - et)), m.nos + d0, self.tensao_residual())
        k0 = casca.avaliar(np.zeros(len(f)), True)[1]
        K = an._espalhar(self.gl, k0, len(f)) + self.extra
        g = type("Nos", (), {"nos": m.nos})()
        sis = nl.Sistema(_Montagem(K, K[self.livres][:, self.livres].tocsr(), self.livres, g), [casca, *self._rolagens(f)], f, em_frentes=True)
        sis.livre = np.isin(np.arange(len(f)), self.livres)
        escala = np.linalg.norm(f[self.livres])
        u = _equilibrar(sis, np.zeros(len(f)), 0.0, escala)
        if u is None:
            raise ValueError("a tensão residual não se equilibrou na barra descarregada")
        casca.aceitar()
        P, caminho, hist, parada = 0.0, [(0.0, u)], [(0.0, 0.0)], NAO_EQUILIBROU
        # passado o joelho, a barra vira um arco e a carga ainda sobe um pouco com ela já inutilizada
        solto = self.maior_vao * (2 if self.d.esquema == bc.BALANCO else 1) / 25
        passo = inicial = 0.3 * min(primeiro, maximo)
        bom, falhou = casca.tentativa, None                                       # `falhou`: a menor carga sem equilíbrio até agora
        while True:
            if avanco:
                avanco(P)
            novo = min(P + passo, maximo)
            ut = _equilibrar(sis, _adiante(caminho, novo), novo, escala)
            longe = ut is not None and np.linalg.norm(ut.reshape(-1, 6)[:, :3], axis=1).max() > solto
            if ut is None or longe or casca.deformacao() > nl.LIMITE_PLASTICO:
                if novo - P <= max(PRECISAO * P, 1e-3 * inicial):
                    parada = NAO_EQUILIBROU if ut is None else DESLOCOU if longe else ESCOOU
                    break
                falhou, passo = novo, (novo - P) / 2
                continue
            casca.aceitar()
            bom = casca.tentativa
            u, P = ut, novo
            caminho = [*caminho[-2:], (P, u)]
            if falhou is not None and P < falhou:                                 # perto de onde parou, tenta lá de novo
                passo = (falhou - P) / (1 if falhou - P <= 2 * PRECISAO * P else 2)
            else:                                                                 # era só o passo grande demais: volta a crescer
                falhou, passo = None, min(2 * passo, inicial)
            hist.append((P, float(np.linalg.norm(u.reshape(-1, 6)[:, :3], axis=1).max())))
            if P >= maximo:
                parada = FOLGA
                break
        est, _, s = bom
        t = np.sqrt(np.maximum(s[..., 0] ** 2 - s[..., 0] * s[..., 1] + s[..., 1] ** 2 + 3 * s[..., 2] ** 2, 0.0))
        tensao = np.where(self.solta, 0.0, t[:, :, -2:].max(axis=(1, 2)) / 1000)
        juntas = ()
        if self.guarda_juntas and P > 0:
            q = casca.avaliar(u, False)[0]
            juntas = ((self.forcas_na_junta(u, q) if self.e_caixao else self.forcas_nas_ligacoes(u, q)) / P,)
        return Colapso(P / gama, gama, parada, u.reshape(-1, 6), tensao, est.alfa[:, :, -2:].max(axis=(1, 2)), tuple((a / gama, b) for a, b in hist), notas, juntas)

    def _rolagens(self, f: np.ndarray) -> list[Rolagem]:
        """Onde o perfil dobrado é empurrado contra a chapa. A força que puxa vem de uma fixação, e a carga no meio da mesa não chega à dobra."""
        saida, u = [], self.linear(f) if self.assentos else f
        for a in self.assentos:
            if not a.dobra.any() or not a.e_apoio and self.op.ponto_da_carga == pm.NO_MEIO_DA_MESA:
                continue
            gl = 6 * a.nos + 2
            na_barra = -(a.k @ u[gl]) if a.e_apoio else f[gl]
            if na_barra.sum() * (-1 if a.lado else 1) > 0:
                saida.append(Rolagem(a, np.zeros(len(gl)) if a.e_apoio else f[gl]))
        return saida

    def pior_colapso(self, fatores: dict[str, float], e: np.ndarray, modos: tuple[Modo, ...], primeiro: float,
                     avanco: Callable[[float], None] | None = None, ajudante: Ajudante | None = None) -> Colapso:
        """O colapso com a imperfeição mais desfavorável: a barra torta para um lado e para o outro ou, se eles são iguais, a chapa ondulada nos dois
        sentidos, que somam com a barra torta ou a aliviam. O segundo lado só sobe até onde o primeiro chegou. Com `ajudante`, os dois ao mesmo tempo."""
        f, gama, glob = self.carga(fatores), self.gama(fatores), self.modo_global(e, modos) if self.op.torta else None
        lado = glob is not None and self.lado_importa(glob.forma, fatores)
        if not lado and (glob is None or self._modo_de_chapa(modos) is None):
            return self.colapso(f, modos, primeiro, gama, avanco=avanco, glob=glob)
        outro = {"lado": -1} if lado else {"onda": -1}
        comum = {"f": f, "modos": modos, "primeiro": primeiro, "gama": gama, "glob": glob}
        if ajudante is not None and not self.guarda_juntas:                       # a força nas juntas sai na carga em que o outro lado para
            pior = ajudante.os_dois(self.colapso, comum, comum | outro, avanco)
            if pior is not None:
                return pior
        um = self.colapso(**comum, avanco=avanco)
        dois = self.colapso(**comum | outro | {"primeiro": min(primeiro, um.fator * gama)}, maximo=um.fator, avanco=avanco)
        return replace(um if dois.parada == FOLGA else dois, juntas=um.juntas + dois.juntas)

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

    @property
    def e_caixao(self) -> bool:
        return self.secao.forma in do.CAIXAS

    @property
    def confere_ligacoes(self) -> bool:
        return self.secao.forma == "2L" and (self.op.parafuso > 0 or self.op.perna > 0 and self.secao.folga > 0) and len(self.malha.ligados) > 2

    @property
    def guarda_juntas(self) -> bool:
        return self.e_caixao or self.confere_ligacoes

    def forcas_nas_ligacoes(self, u: np.ndarray, f: np.ndarray | None = None) -> np.ndarray:
        """(ligações do vão, 6): forças e momentos que passam pela chapa de cada ligação da dupla cantoneira, no meio dela e no plano da aba. As das
        pontas ficam fora: são as da chapa do nó. `f` como em `forcas_na_junta`; `u` são os deslocamentos em que essas forças estão."""
        m = self.malha
        x = m.nos + u.reshape(-1, 6)[:, :3] * (f is not None)
        chapa = np.flatnonzero(m.de_ligacao[m.tira])
        centro, saida = m.nos[m.quads[chapa], 0].mean(axis=1), []
        for a, b in m.ligados[1:-1]:
            e = chapa[(centro > a) & (centro < b)]
            fe = (np.einsum("mij,mj->mi", self.ke[e], u[self.gl[e]]) if f is None else f[e]).reshape(-1, 4, 6)[:, :2]        # do lado de y negativo
            onde = x[m.quads[e, :2]]
            q = fe[..., :3]
            momento = (fe[..., 3:] + np.cross(onde - onde.mean(axis=(0, 1)), q)).sum(axis=(0, 1))
            saida.append(np.concatenate([q.sum(axis=(0, 1)) * (1, -1, 1), momento]))
        return np.array(saida).reshape(-1, 6)

    def forca_minima_na_ligacao(self, fatores: dict[str, float]) -> float:
        """kN ao longo da barra. A malha só entorta a barra no modo que governa; se ela flamba no plano das abas verticais, as chapas quase não
        trabalham. A barra comprimida torta de lado de L/500 (EN 1993-1-1, 6.4.1) dá o cortante V = π·M/L, e cada chapa junta V·Q/I no espaçamento."""
        s, m = self.secao, self.malha
        n = self.axial(fatores)
        if n <= 0:
            return 0.0
        L = self.d.comprimentos_de_flambagem[1]
        critica = math.pi ** 2 * 1000 * E * s.iy / L ** 2
        cortante = math.pi / L * n * L / 500 / max(1 - n / critica, 0.1)
        a, y = m.larguras * m.t * ~m.de_ligacao, m.sec[m.tiras, 0].mean(axis=1)
        return cortante * float((a * y)[y > 0].sum()) / s.iy * self.comprimento / (len(m.ligados) - 1)

    def ligacao(self, nome: str, q: np.ndarray, fatores: dict[str, float]) -> Ligacao:
        """A mais carregada das ligações do vão."""
        s, op, menor = self.secao, self.op, self.forca_minima_na_ligacao(fatores)
        aba, t, folga = 1000 * s.h, 1000 * s.tw, 1000 * s.folga
        casos = []
        for (a, b), v in zip(self.malha.ligados[1:-1], q):
            f = cd.Forcas(*v.tolist())
            if minima := abs(f.longitudinal) < menor:                             # a chapa passa a força de uma aba para a outra: gira com ela
                f = replace(f, longitudinal=menor, mz=max(abs(f.mz), menor * (s.folga + s.tw) / 2))
            c = (cd.conferir_parafuso(f, op.parafuso, op.classe, aba, t, folga, self.aco, not self.d.aperto_normal) if op.parafuso else
                 cd.conferir_solda(f, op.perna, op.eletrodo, aba, t, folga, self.aco))
            casos.append(Ligacao(nome, (a + b) / 2, f, minima, c))
        return max(casos, key=lambda k: k.pela_forca)

    def forcas_na_junta(self, u: np.ndarray, f: np.ndarray | None = None) -> np.ndarray:
        """(2 juntas, seções, 4): o que um perfil do caixão passa ao outro em cada seção, ao longo da barra, na lateral e na vertical (kN), e o momento
        que dobra a junta (kN·m). A primeira junta é a de baixo. `f`: forças dos elementos (m, 24); None: as da análise linear."""
        m, c = self.malha, self.contorno
        saida = np.zeros((2, len(m.x), 4))
        if c.lacos:
            i, j, k = self._pares_unidos()
            v = u.reshape(-1, 6)
            for no, q in zip(i, (k * (v[j] - v[i]))[:, :4]):
                saida[[p[0] for p in c.lacos].index(no % m.ns), no // m.ns] += q
            return saida
        for junta, chapa in enumerate(k for k, p in enumerate(c.chapas) if p.ligacao):
            e = np.flatnonzero(m.chapa[m.tira] == chapa)
            fe = np.einsum("mij,mj->mi", self.ke[e], u[self.gl[e]]) if f is None else f[e]
            for ponta, sinal in ((0, 0.5), (1, 0.5), (2, -0.5), (3, -0.5)):       # o que passa: a parte igual dos dois lados é da própria solda
                np.add.at(saida[junta], m.quads[e, ponta] // m.ns, sinal * fe[:, 6 * ponta:6 * ponta + 4])
        return saida

    def soldas_do_caixao(self, nome: str, q: np.ndarray) -> list[Solda]:
        """O pior cordão de cada junta. Força do cordão intermitente repartida por igual no comprimento dele; no contínuo, seção por seção."""
        m, s, continua = self.malha, self.secao, len(self.malha.ligados) == 1
        if s.tw > cx.T_MAXIMA_DA_SOLDA:
            return []
        saida, meio = [], (m.x[1:] + m.x[:-1]) / 2
        com = np.any([(meio > a) & (meio < b) for a, b in m.ligados], axis=0)
        trechos = [((a + b) / 2, np.flatnonzero((m.x > a - 1e-9) & (m.x < b + 1e-9)), b - a) for a, b in m.ligados]
        d = np.diff(m.x) * com / 2
        trib = np.append(d, 0.0) + np.insert(d, 0, 0.0)
        cheio = 1.5 * self.op.cordao if not continua else 0.0                     # o trecho contínuo do apoio também vai seção por seção
        trechos = [t for t in trechos if t[2] <= cheio] + [(float(m.x[k]), np.array([k]), float(trib[k])) for x, ks, c in trechos if c > cheio for k in ks]
        for junta, titulo in ((1, "Junta de cima"), (0, "Junta de baixo")):
            casos = []
            for x, ks, c in trechos:
                fl, ft, fv, mo = (abs(float(v)) for v in q[junta, ks].sum(axis=0) / c)
                casos.append(Solda(titulo, nome, x, fl, fv, ft, mo, cx.conferir_solda(s.forma, 1000 * s.tw, 1000 * s.raio, self.aco, fl, ft, fv, mo,
                                                                                        lg.fw_do_eletrodo(self.op.eletrodo))))
            saida.append(max(casos, key=lambda k: k.pela_forca))
        return saida

    def soldas(self, nome: str, u: np.ndarray) -> list[Solda]:
        """O pior ponto de cada mesa. Filetes iguais dos dois lados da alma; o momento vira um binário entre eles."""
        op, s = self.op, self.secao
        if self.e_caixao:
            return self.soldas_do_caixao(nome, self.forcas_na_junta(u))
        if not (s.forma == "I" and s.soldado and op.perna > 0):
            return []
        a, fw, tw = op.perna / math.sqrt(2), lg.fw_do_eletrodo(op.eletrodo), 1000 * s.tw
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


def so_do_dobrado(d: bc.DadosBarra) -> bc.DadosBarra:
    """Os comprimentos de apoio da calculadora só valem no perfil dobrado: nos demais ela os ignora."""
    return d if do.e_dobrada(bc.secao_da_barra(d.perfil, d.afastamento, d.solda_continua)) else replace(d, apoio=0.0, apoio_p=0.0)


def malha_da_barra(d: bc.DadosBarra, op: Opcoes | None = None) -> pm.Malha:
    """A malha com que a barra seria calculada, sem calcular."""
    mod = Modelo.__new__(Modelo)
    mod._geometria(d, op)
    return mod.malha


@dataclass
class _Montagem:
    """O que `nao_linear.Sistema` lê da montagem."""
    K: sp.csr_matrix
    kl: sp.csr_matrix
    il: np.ndarray
    g: object


class _Ordem:
    """A ordem dos graus livres por dissecção e a fatoração de Cholesky em frentes de qualquer matriz com o padrão da rigidez."""

    def __init__(self, nos: np.ndarray, k: sp.csr_matrix, livres: np.ndarray) -> None:
        no, c, pos = livres // 6, k.tocoo(), np.empty(len(nos), int)
        blocos = nl._dissecar(nos, sp.coo_matrix((np.ones(c.nnz), (no[c.row], no[c.col])), shape=(len(nos),) * 2).tocsr())
        pos[np.concatenate(blocos)] = np.arange(len(nos))
        self.vai = np.argsort(6 * pos[no] + livres % 6)
        self.volta = np.argsort(self.vai)
        molde = sp.csr_matrix((np.ones(k.nnz), k.indices, k.indptr), k.shape)[self.vai][:, self.vai].tocsc()
        molde.sort_indices()
        self.molde = molde
        self.frentes = nl.Frentes(molde.indices, molde.indptr, np.searchsorted(pos[no[self.vai]], np.cumsum([0, *map(len, blocos)])))
        self.lugar = molde.indices + np.repeat(np.arange(len(livres)), np.diff(molde.indptr)) * len(livres)

    def fatorar(self, k: sp.csr_matrix) -> _Fator | None:
        """None: `k` não é definida positiva."""
        c = k[self.vai][:, self.vai].tocoo()
        v = np.bincount(np.searchsorted(self.lugar, c.row + c.col.astype(np.int64) * k.shape[0]), c.data, len(self.lugar))
        f = self.frentes.fatorar(v)
        return None if f is None else _Fator(f, self.vai, self.volta)


@dataclass(frozen=True)
class _Fator:
    f: object
    vai: np.ndarray
    volta: np.ndarray

    def solve(self, r: np.ndarray) -> np.ndarray:
        return self.f.solve(r[self.vai])[self.volta]


def _lu(k: sp.spmatrix):
    return splu(k.tocsc(), permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True})


def _repetivel(mi: np.ndarray, x: np.ndarray) -> np.ndarray:
    """O sinal de um autovetor, e a base dos que têm o mesmo autovalor, saem ao acaso do processador. Aqui ficam presos a direções fixas: a
    decomposição QR das projeções nelas, com a diagonal positiva, é a mesma para qualquer sinal ou base de partida."""
    x, inicio = x.copy(), 0
    fixas = np.random.default_rng(1).standard_normal(x.shape)
    for fim in range(1, len(mi) + 1):
        if fim < len(mi) and mi[fim - 1] - mi[fim] < 1e-5 * mi[fim - 1]:
            continue
        k = slice(inicio, fim)
        q, r = np.linalg.qr(x[:, k].T @ fixas[:, :fim - inicio])
        x[:, k] = x[:, k] @ (q * np.where(np.diag(r) < 0, -1.0, 1.0))
        inicio = fim
    return x


def _vm(s: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum(s[:, 0] ** 2 - s[:, 0] * s[:, 1] + s[:, 1] ** 2 + 3 * s[:, 2] ** 2, 0.0))


def _adiante(caminho: list[tuple[float, np.ndarray]], novo: float) -> np.ndarray:
    """Os deslocamentos esperados na carga `novo`: a parábola pelos últimos três equilíbrios, ou a reta por dois."""
    cargas = [p for p, _ in caminho]
    return sum(math.prod((novo - b) / (a - b) for b in cargas if b != a) * u for a, u in caminho)


def _equilibrar(sis: nl.Sistema, u: np.ndarray, P: float, escala: float) -> np.ndarray | None:
    """Newton até o equilíbrio com P·f. None: não achou, ou o equilíbrio é instável (pivô negativo na tangente)."""
    alvo, il = P * sis.f[sis.il], sis.il
    for p in sis.parcelas[1:]:
        p.fator = P
    fi, K = sis.avaliar(u)
    r = alvo - fi
    restos = []
    for volta in range(25):
        nr = np.linalg.norm(r)
        if nr <= 1e-4 * escala:
            lu = sis.frentes.fatorar(K.data)                                      # existe só com a tangente definida positiva
            if lu is not None:
                sis.lu, sis.aproveitar = lu, True                                 # serve também ao começo do próximo passo
            return u if lu is not None else None
        if not np.isfinite(nr) or volta > 1 and nr > 2 * max(restos[0], restos[1], escala) or volta > 8 and nr > 0.5 * restos[-2]:
            return None
        restos.append(nr)
        du = sis.direcao(K, r)
        if du is None:
            return None
        passo, antigo = np.zeros(len(u)), u
        passo[il] = du
        u = (u + passo).reshape(-1, 6)
        u[:, 3:] = compor(antigo.reshape(-1, 6)[:, 3:], passo.reshape(-1, 6)[:, 3:])
        u = np.where(sis.livre, u.ravel(), antigo)
        fi, K = sis.avaliar(u)
        r = alvo - fi
    return None


# ------------------------------------------------------------------------------------------------ tudo
def verificar(d: bc.DadosBarra, op: Opcoes | None = None, colapsos: int = 1, avanco: Callable[[str, float], None] | None = None,
              cancelar: Callable[[], bool] | None = None) -> ResultadoMEF:
    """Todas as combinações últimas na análise elástica e na flambagem; o colapso, nas `colapsos` mais desfavoráveis."""
    with um_fio_de_algebra(), Ajudante(d, op) as ajudante:                        # nestas matrizes, mais fios só se esperam (MET.24f)
        return _verificar(d, op, colapsos, avanco, cancelar, ajudante)


def _verificar(d, op, colapsos: int, avanco, cancelar, ajudante: Ajudante) -> ResultadoMEF:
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
    combos, soldas, ligacao = [], {}, None

    def ligar(nome: str, q: np.ndarray, c: dict[str, float]) -> None:
        nonlocal ligacao
        nova = mod.ligacao(nome, q, c)
        if ligacao is None or nova.pela_forca > ligacao.pela_forca:
            ligacao = nova

    def guardar(novas: list[Solda]) -> None:
        for s in novas:
            if s.mesa not in soldas or s.pela_forca > soldas[s.mesa].pela_forca:
                soldas[s.mesa] = s
    fatores = mod.combinacoes()
    if not fatores:
        raise ValueError("informe pelo menos uma carga")
    for k, c in enumerate(fatores):
        nome = bc.texto_da_combinacao(c)
        passo(f"Tensões e flambagem: {nome}", 0.1 + 0.4 * k / len(fatores))
        u = mod.linear(mod.carga(c))
        e = mod.esforcos(u)
        combos.append(Combinacao(nome, c, u.reshape(-1, 6), mod.von_mises(e), mod.flambagem(e)))
        guardar(mod.soldas(nome, u))
        if mod.confere_ligacoes:
            ligar(nome, mod.forcas_nas_ligacoes(u), c)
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
            f"Colapso: {c.nome}", base + 0.5 ** (k + 1) * 0.5 * min(p / alvo, 0.98)), ajudante=ajudante)
        for q in c.colapso.juntas:                                                # a barra torta também carrega a junta
            if mod.e_caixao:
                guardar(mod.soldas_do_caixao(c.nome, q))
            else:
                ligar(c.nome, q, c.fatores)
        r = c.colapso.fator * c.colapso.gama / estimado
        razao = r if razao is None else min(razao, r)
    return ResultadoMEF(d, mod.op, mod.secao, mod.aco, mod.malha, combos, list(soldas.values()), _avisos(mod), ligacao)


def _estimativa(c: Combinacao, fy: float) -> float:
    """Fator de colapso aproximado: escoamento e flambagem combinados (Rankine)."""
    escoa = fy / max(float(np.quantile(c.tensao, 0.995)), 1e-9) * 1.1
    return 1 / (1 / escoa + 1 / c.critico)


def _avisos(m: Modelo) -> list[str]:
    a = list(m.malha.avisos)
    if m.secao.forma in ("I", "T") and not m.secao.soldado:
        a.append("Perfil laminado sem os raios entre a alma e a mesa, a favor da segurança na torção.")
    d, s = m.d, m.secao
    virgula = lambda v, casas=2: f"{v:.{casas}f}".replace(".", ",")          # noqa: E731
    if s.forma == "2L":
        n = len(m.malha.ligados) - 2
        a.append(f"Cantoneiras ligadas nas pontas e em {n} {'ponto' if n == 1 else 'pontos'} do vão. As das pontas são as da chapa do nó: verifique-as na ligação.")
        if m.confere_ligacoes and m.op.parafuso and d.aperto_normal:
            a.append("Parafusos sem protensão: a folga dos furos não está no colapso, que fica um pouco alto. A conta da norma considera a folga.")
        if n and not m.confere_ligacoes:
            a.append("As ligações do vão não são verificadas" + (": sem chapa entre as cantoneiras não há onde soldar." if m.op.perna and not s.folga else "."))
    if m.e_caixao:
        if len(m.malha.ligados) > 1:
            a.append(f"Cordões de {1000 * m.op.cordao:.0f} mm a cada {1000 * m.entre_cordoes:.0f} mm no máximo, de eixo a eixo, e solda contínua em "
                     f"{1000 * s.h:.0f} mm junto das pontas e da carga concentrada.")
        if s.tw > cx.T_MAXIMA_DA_SOLDA:
            a.append("A solda do caixão não é verificada com chapa acima de 4,75 mm (NBR 14762, 10.2.1).")
    if m.terca:
        a.append(f"Linha inteira de {d.numero_vaos} vãos. No transpasse os dois perfis trabalham juntos; os parafusos são verificados na calculadora.")
    if m.tem_p and d.apoio_p:
        a.append(f"A carga concentrada assenta em {virgula(1000 * d.apoio_p, 0)} mm da mesa: o enrugamento da alma está no colapso.")
    if d.apoio and m.apoios:
        a.append(f"Barra apoiada em {virgula(1000 * d.apoio, 0)} mm da mesa de baixo, com a alma segura de lado nas duas pontas: o enrugamento no apoio está no colapso.")
    if m.op.ponto_da_carga == pm.NO_CENTRO:
        a.append(f"Carga {'distribuída ' if m.tem_p and d.apoio_p else ''}no centro de cisalhamento, como na conta pela norma. Se ela assenta na mesa de cima, escolha esse ponto: a barra resiste menos.")
    return a
