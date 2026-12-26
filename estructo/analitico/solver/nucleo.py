"""S.2a: núcleo do solver linear de barras espaciais pela rigidez direta (ADR-0009). Sem Qt; numpy e scipy (BSD).

- Elemento de pórtico espacial de Euler-Bernoulli com 12 GL, sem deformação por cortante (D-181): matriz de rigidez de
  McGuire, Gallagher & Ziemian, *Matrix Structural Analysis*, 2.ª ed., cap. 4.
- Eixos locais (ADR-0009, seção D): x de i para j no trecho deformável; z = v_ref projetado no plano normal a x
  (Gram–Schmidt); y = z × x. Iy em torno do y local, Iz em torno do z local (`geometria.secoes`).
- Offsets rígidos (MODELO-ANALITICO 5): o trecho deformável vai de (nó i + offset i) a (nó j + offset j); cinemática de
  corpo rígido u_ponta = u_nó + θ × o.
- Liberações (GL locais das pontas) por condensação estática da matriz do elemento (MGZ, cap. 7).
- Carga distribuída uniforme no trecho deformável, vetor global em kN/m (contrato.CargaBarra), pelas forças de
  engastamento perfeito: Pq·L/2 nas forças e q·L²/12 nos momentos (tabela clássica de engastamento perfeito).
- Carga concentrada (S.3a: força e momento, vetores globais, a uma distância a do início do trecho deformável): forças
  nodais equivalentes pelo trabalho virtual com as funções de forma do elemento (lineares no axial e na torção,
  cúbicas de Hermite na flexão), exatas para o elemento de Euler-Bernoulli (MGZ, 2.ª ed., cap. 4; Przemieniecki,
  *Theory of Matrix Structural Analysis*, 1968, 11.2).
- Ligações rígidas mestre–escravo (S.2b2: elo rígido e diafragma, MODELO-ANALITICO 5 e 6.2): os GL escolhidos do
  escravo seguem o corpo rígido do mestre, u_e = u_m + θ_m × d (d = x_e − x_m), só com os GL do mestre da mesma lista
  (no diafragma, UX, UY e RZ: não vincula a flexão vertical). Eliminação por transformação, u = T·u_r, K_r = Tᵀ·K·T,
  F_r = Tᵀ·F (McGuire, Gallagher & Ziemian, 2.ª ed., cap. 9, "constraints"; Cook et al., *Concepts and Applications of
  Finite Element Analysis*, 4.ª ed., 9.2), sem barra de penalidade.
- Solução (ADR-0009): Cholesky em banda (LAPACK pbtrf) após Cuthill-McKee reverso; SuperLU como alternativa. Matriz
  singular ou não positiva: `Mecanismo` (sem resultado, PLANEJAMENTO: zero resultado com mecanismo).
- S.7b0 (ADR-0012): cascas planas de 4 nós (`casca.Casca`) entram na mesma montagem, com a pressão como carga nodal
  equivalente; os esforços por metro saem em `Resultado.cascas`.
- VI.1 (ADR-0016): superelementos (`superelemento.condensar`, condensação estática de Guyan) entram na montagem com a
  rigidez e as cargas condensadas nos nós de ligação.
- S.10 (D-292, D-365): modos de vibração pelo problema de autovalores generalizado K·φ = ω²·M·φ (Clough e Penzien,
  *Dynamics of Structures*, 2.ª ed., cap. 11 e 12). Massa tirada do peso das cargas do problema, m = |Fz|/g (só a
  componente vertical global; g = 9,80665 m/s², `unidades.G_PADRAO`), igual nas três translações: carga distribuída
  uniforme como massa por metro com a matriz consistente das funções de forma do elemento, M = ∫ m·Nᵀ·N dx
  (Przemieniecki, 1968, 11.3; Gauss de 4 pontos, exata para o produto de cúbicas); carga concentrada na barra como
  massa no ponto, m·N(a)ᵀ·N(a) (a carga uniforme parcial chega como 3 forças nos pontos de Gauss, `snapshot._gauss`,
  e vira 3 massas no ponto: a massa total é exata e a matriz difere da consistente em até 1,5 % nos termos); carga
  nodal como massa concentrada no nó. Sem inércia de rotação nem de torção (hipótese, D-365). GL liberados condensados pela mesma
  transformação estática da rigidez (redução de Guyan; Cook et al., 4.ª ed., 11.6).
Unidades do ADR-0001: kN, m, rad, t (= kN·s²/m), s.
"""
from __future__ import annotations

import array
import contextlib
import hashlib
import math
import pickle
import threading
from dataclasses import dataclass, field

import numpy as np
import scipy.linalg as sla
import scipy.sparse as sp
import scipy.sparse.linalg as spl
from scipy.sparse.csgraph import reverse_cuthill_mckee

from estructo.analitico.solver import casca as _casca
from estructo.unidades import G_PADRAO

SEM = (False,) * 6
METODOS = ("auto", "banda", "superlu")
MEMORIA_BANDA = 2.0e9        # bytes; acima disso o "auto" usa a SuperLU (hardware de referência de 16 GB, ADR-0009)
# ADR-0009 (SuperLU «quando a banda ficar larga demais»): medido no processamento global do edifício-modelo (22/11/2026),
# grelha do Tipo com 4.572 GL: Cholesky em banda (RCM) 2,3 s, SuperLU (MMD) 0,034 s, mesma solução (3e-11 relativo).
# A grelha é uma malha 2D: a banda depois do RCM cresce com a raiz do número de nós e o custo n·b² da banda passa o da
# LU esparsa já com poucas centenas de GL. Acima desta meia banda o "auto" usa a SuperLU.
BANDA_LARGA = 64
RESIDUO_RELATIVO = 1e-6      # resíduo escalado ‖D^-½(K·x − f)‖ / ‖D^-½f‖ acima disso: mecanismo (D-1443)
PASSOS_REFINO = 3            # D-2606: correções da solução com o resíduo exato antes de acusar o mecanismo
PIVO_RELATIVO = 1e-10        # pivô / diagonal original abaixo disso: GL sem rigidez própria (mecanismo)


LIMITE_MODOS = 3000          # GL livres; acima disso o mecanismo é acusado sem a localização (autovalor denso, O(n³))
PARTICIPACAO = 0.1           # componente do modo nulo (escalado) acima desta fração do maior: GL do mecanismo
MASSA_RELATIVA = 1e-12      # μ = 1/ω² abaixo disso vezes o maior: modo de GL sem massa (descartado)


class Mecanismo(Exception):
    """Sistema singular: estrutura hipostática ou parte solta. K.2e4: `gls` são os GL globais (6·nó + componente, na
    numeração do `Problema`) que participam do mecanismo, quando foi possível localizar (`gls_sem_rigidez`)."""

    def __init__(self, mensagem: str = "", gls: tuple[int, ...] = ()) -> None:
        super().__init__(mensagem)
        self.gls = tuple(gls)


@dataclass
class Elemento:
    i: int                                     # nó i (índice)
    j: int                                     # nó j
    e: float                                   # kN/m²
    g: float                                   # kN/m²
    a: float                                   # m²
    iy: float                                  # m⁴, em torno do y local
    iz: float                                  # m⁴, em torno do z local
    jt: float                                  # m⁴, torção
    v_ref: tuple[float, float, float] = (0.0, 0.0, 1.0)
    lib_i: tuple[bool, ...] = SEM              # GL locais liberados na ponta i
    lib_j: tuple[bool, ...] = SEM
    offset_i: tuple[float, float, float] = (0.0, 0.0, 0.0)   # m, global
    offset_j: tuple[float, float, float] = (0.0, 0.0, 0.0)
    q: tuple[float, float, float] = (0.0, 0.0, 0.0)          # kN/m, global, no trecho deformável
    # cargas concentradas: (a em m a partir do início do trecho deformável, força global kN, momento global kN·m)
    pontuais: tuple[tuple[float, tuple[float, float, float], tuple[float, float, float]], ...] = ()
    # S.11e (ADR-0015): força normal da barra para a matriz geométrica P-Δ (kN, tração positiva); 0 = linear
    n_geo: float = 0.0
    # S.11e3f (D-1053): matriz geométrica consistente (com os termos de giro) no lugar da «corda»
    kg_consistente: bool = False
    # LP.4: momento interno constante (global, kN·m) da barra engastada nas pontas: curvatura livre imposta
    # (`contrato.EngastamentoBarra`); forças de engastamento c e −c nas pontas, sem cortante
    engaste: tuple[float, float, float] = (0.0, 0.0, 0.0)
    # LP.4c: o momento na ponta j quando a curvatura livre varia LINEAR ao longo da barra (P·e linear entre os nós,
    # como o «ENGAST» do TQS: My nas pontas e o cortante Fz = −(My_i + My_j)/L); None = constante (`engaste`)
    engaste_j: tuple[float, float, float] | None = None
    # TR.1: deformação livre imposta (`contrato.DeformacaoImposta`): (ε0 axial, vetor global da curvatura livre em 1/m)
    imposta: tuple[float, tuple[float, float, float]] | None = None
    # D-2010 (VI.10d8h): mola de giro na flexão em torno do y local nas pontas (kN·m/rad; 0 = ligação rígida), em
    # série com a barra: o giro da ponta da barra é um GL interno, condensado como as liberações
    mola_giro: tuple[float, float] = (0.0, 0.0)
    # AT.1 (D-2290, articulação em trecho): molas em série em quaisquer GL locais das pontas, (GL 0..11, K), condensadas
    # como a `mola_giro`; no mesmo GL a mola daqui vale no lugar da `mola_giro`
    molas_ponta: tuple[tuple[int, float], ...] = ()


@dataclass
class Ligacao:
    mestre: int
    escravo: int
    gl: tuple[bool, ...] = (True,) * 6         # GL globais do escravo que seguem o mestre


@dataclass
class Problema:
    nos: list[tuple[float, float, float]]
    elementos: list[Elemento]
    restricoes: dict[int, tuple[bool, ...]] = field(default_factory=dict)   # GL globais presos
    cargas: dict[int, tuple[float, ...]] = field(default_factory=dict)      # (Fx, Fy, Fz, Mx, My, Mz)
    molas: dict[int, tuple[float, ...]] = field(default_factory=dict)       # rigidez por GL global
    gl_ativos: dict[int, tuple[bool, ...]] = field(default_factory=dict)    # GL inativos ficam presos, sem reação
    ligacoes: list[Ligacao] = field(default_factory=list)                   # mestre–escravo (elo, diafragma)
    # termos fora da diagonal da mola do nó (GL a, GL b, k), simétricos: mola de eixo inclinado (G7 em viga inclinada)
    molas_acopladas: dict[int, tuple[tuple[int, int, float], ...]] = field(default_factory=dict)
    cascas: list = field(default_factory=list)            # S.7b0: `casca.Casca` (ADR-0012)
    # VI.1 (ADR-0016): superelementos condensados (`superelemento.Montado`: nós globais, K e F nos 6 GL de cada nó)
    superelementos: list = field(default_factory=list)
    # SE.3f: (GL global, GL global, k), simétricos, entre nós diferentes: os pilares de uma sapata
    molas_entre_nos: tuple[tuple[int, int, float], ...] = ()


@dataclass
class Resultado:
    deslocamentos: list[tuple[float, ...]]     # por nó, 6 GL globais
    reacoes: list[tuple[float, ...]]           # por nó: apoios e molas (força que o apoio faz na estrutura)
    esforcos: list[tuple[float, ...]]          # por elemento: forças nas pontas do trecho deformável, eixos locais
    deslocamentos_locais: list[tuple[float, ...]]   # por elemento: 12 GL locais das pontas, com os liberados
    metodo: str
    cascas: list[dict] = field(default_factory=list)   # S.7b0: esforços por metro no centro, eixos locais (`casca`)


@dataclass
class Modos:
    frequencias: tuple[float, ...]             # Hz, crescentes
    formas: list[np.ndarray]                   # por modo, 6 GL globais por nó, normalizadas pela massa (φᵀ·M·φ = 1)
    massa: float                               # t, soma de |Fz|/g de todas as cargas, inclusive em nós presos
    metodo: str                                # "denso" ou "esparso"
    massas: np.ndarray | None = None           # DIN.1: massa de cada nó (t), só com `concentrada`


# RR.30 (16/12/2026): os índices dos dois planos de flexão, feitos uma vez (a grelha não linear das flechas remonta
# milhares de barras por iteração: 06-LAZER da OBRA-7, 157 mil `rigidez_local` e 314 mil `np.ix_`)
_IX_XY = np.ix_((1, 5, 7, 11), (1, 5, 7, 11))
_IX_XZ = np.ix_((2, 4, 8, 10), (2, 4, 8, 10))


def rigidez_local(el: Elemento, L: float) -> np.ndarray:
    """MGZ, 2.ª ed., cap. 4: barra de pórtico espacial sem cortante. Ordem: (ux, uy, uz, rx, ry, rz) em i e em j."""
    k = np.zeros((12, 12))
    for p, q, s in ((0, 6, el.e * el.a / L), (3, 9, el.g * el.jt / L)):
        k[p, p] = k[q, q] = s
        k[p, q] = k[q, p] = -s
    for ix, ei, sinal in ((_IX_XY, el.e * el.iz, 1.0), (_IX_XZ, el.e * el.iy, -1.0)):
        a, b = 12 * ei / L ** 3, 6 * ei / L ** 2 * sinal
        c = np.array([[a, b, -a, b], [b, 4 * ei / L, -b, 2 * ei / L], [-a, -b, a, -b], [b, 2 * ei / L, -b, 4 * ei / L]])
        k[ix] = c
    return k


def rigidez_geometrica(n: float, L: float, consistente: bool = False) -> np.ndarray:
    """ADR-0015: matriz geométrica da barra. N de tração positiva; compressão reduz a rigidez lateral.

    «Corda» (texto original do ADR-0015; no projeto, só com `p_delta_matriz_consistente` = 0): só o termo P-Δ (McGuire, Gallagher e Ziemian, Matrix Structural Analysis, 2.ª ed.,
    cap. 9, a parcela N/L): (N/L)·[[1, −1], [−1, 1]] nas translações transversais locais (uy e uz) das pontas.

    Consistente (S.11e3f, D-1053, padrão do critério, como o TQS): a matriz geométrica da barra com as funções de forma cúbicas (mesma referência,
    cap. 9; Przemieniecki, Theory of Matrix Structural Analysis, cap. 15), em cada plano de flexão, na ordem
    (u_i, θ_i, u_j, θ_j): (N/L)·[[6/5, L/10, −6/5, L/10], [L/10, 2L²/15, −L/10, −L²/30],
    [−6/5, −L/10, 6/5, −L/10], [L/10, −L²/30, −L/10, 2L²/15]]. No plano x-z o giro θy tem o sinal trocado em relação a
    duz/dx (mesma convenção de `rigidez_local`)."""
    kg = np.zeros((12, 12))
    s = n / L
    if not consistente:
        for a, b in ((1, 7), (2, 8)):
            kg[a, a] = kg[b, b] = s
            kg[a, b] = kg[b, a] = -s
        return kg
    base = s * np.array([[6 / 5, L / 10, -6 / 5, L / 10], [L / 10, 2 * L * L / 15, -L / 10, -L * L / 30],
                         [-6 / 5, -L / 10, 6 / 5, -L / 10], [L / 10, -L * L / 30, -L / 10, 2 * L * L / 15]])
    for u, r, sinal in ((1, 5, 1.0), (2, 4, -1.0)):
        sg = np.diag([1.0, sinal, 1.0, sinal])
        m = sg @ base @ sg
        idx = (u, r, u + 6, r + 6)
        for a in range(4):
            for b in range(4):
                kg[idx[a], idx[b]] += m[a, b]
    return kg


def eixos(xi, xj, v_ref) -> np.ndarray:
    """Linhas: x, y, z locais (ADR-0009, seção D)."""
    x = np.asarray(xj, float) - np.asarray(xi, float)
    comp = np.linalg.norm(x)
    if comp <= 1e-12:
        raise ValueError("barra de comprimento nulo")
    x /= comp
    v = np.asarray(v_ref, float)
    z = v - (v @ x) * x
    if np.linalg.norm(z) <= 1e-9 * max(np.linalg.norm(v), 1e-300):
        raise ValueError("v_ref paralelo ao eixo da barra")
    z /= np.linalg.norm(z)
    # y = z × x escrito à mão (o np.cross genérico custava ~1/10 da montagem da grelha; mesmo resultado)
    y = np.array([z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]])
    return np.vstack([x, y, z])


def _engastamento(qx, qy, qz, L) -> np.ndarray:
    """Forças nodais equivalentes da carga uniforme local (o negativo das forças de engastamento perfeito)."""
    return np.array([qx * L / 2, qy * L / 2, qz * L / 2, 0.0, -qz * L ** 2 / 12, qy * L ** 2 / 12,
                     qx * L / 2, qy * L / 2, qz * L / 2, 0.0, qz * L ** 2 / 12, -qy * L ** 2 / 12])


def _concentrada(a: float, f, m, L: float) -> np.ndarray:
    """Forças nodais equivalentes de força f = (fx, fy, fz) e momento m = (mx, my, mz) locais no ponto a: N(a)ᵀ·carga.
    Flexão em z com θy = −dw/dx e em y com θz = dv/dx (a convenção da rigidez local e de `_engastamento`)."""
    if not -1e-9 <= a <= L + 1e-9:
        raise ValueError(f"carga concentrada fora do trecho deformável (a = {a:g}, L = {L:g})")
    x = min(max(a, 0.0), L) / L
    h = (1 - 3 * x ** 2 + 2 * x ** 3, L * (x - 2 * x ** 2 + x ** 3), 3 * x ** 2 - 2 * x ** 3, L * (-x ** 2 + x ** 3))
    d = ((-6 * x + 6 * x ** 2) / L, 1 - 4 * x + 3 * x ** 2, (6 * x - 6 * x ** 2) / L, -2 * x + 3 * x ** 2)   # dH/dx
    fx, fy, fz = f
    mx, my, mz = m
    v = np.zeros(12)
    v[0], v[6] = fx * (1 - x), fx * x
    v[3], v[9] = mx * (1 - x), mx * x
    # flexão no plano x–y (v, θz): força fy e momento mz (trabalho mz·dv/dx)
    v[1], v[5], v[7], v[11] = (fy * h[k] + mz * d[k] for k in range(4))
    # flexão no plano x–z (w, −θy): força fz e momento my (trabalho my·θy = −my·dw/dx)
    v[2], v[8] = fz * h[0] - my * d[0], fz * h[2] - my * d[2]
    v[4], v[10] = -(fz * h[1] - my * d[1]), -(fz * h[3] - my * d[3])
    return v


def _antissimetrica(o) -> np.ndarray:
    ox, oy, oz = o
    return np.array([[0.0, -oz, oy], [oz, 0.0, -ox], [-oy, ox, 0.0]])


def _offset(oi, oj) -> np.ndarray:
    """Pontas do trecho deformável a partir dos nós (global): u_p = u_n + θ × o = u_n − S(o)·θ."""
    t = np.eye(12)
    t[0:3, 3:6] = -_antissimetrica(oi)
    t[6:9, 9:12] = -_antissimetrica(oj)
    return t


# L.6m2 (28/11/2026, desempenho da grelha não linear, cartão ao Eng. Rodrigo): na grelha de Branson só a inércia muda
# entre as iterações, mas o elemento com a inércia nova não acha o `_Dados` guardado (ES.5) e refazia também os eixos, a
# rotação e o offset, que não dependem da rigidez. Esses ficam guardados à parte, pelo conteúdo exato do que eles usam
# (nós, offsets, v_ref), com as mesmas contas de antes (mesmo resultado bit a bit). As matrizes guardadas são só lidas
# (nada nelas muda em lugar).
# A1 (revisão do código, 10/12/2026): as cargas nodais equivalentes saíram desta memória e da memória da rigidez
# (`_rigidez_do_elemento`): com a carga na chave, cada caso de carga refazia eixos, rotação e rigidez de todos os
# elementos, embora sejam os mesmos em todos os casos. As contas de cada parte são as mesmas de antes, na mesma ordem.
_MEMORIA_GEOMETRIA: dict = {}
MEMORIA_GEOMETRIA_MAX = 20000
# PG.29 (11/12/2026): o pórtico da OBRA-7 tem 96 mil barras; com o limite fixo de 20 mil, a memória da geometria e da
# rigidez recomeçava no meio de cada solução e nenhuma das ~13 soluções do pórtico (casos, VTN, enrijecido) achava
# nada guardado (16 s de montagem cada). O limite acompanha o maior problema montado: uma vez e meia os elementos dele.
_MAIOR_PROBLEMA = 0


# RR.21 (15/12/2026): na transferência ao pórtico cada grelha do edifício se resolve em vários passos (hiperestático,
# pilares em laje, giros da laje, transferência) com a mesma rigidez e outras cargas; com o limite do maior problema
# (uma grelha), as ~27 grelhas da OBRA-7 apagavam a memória da geometria e da rigidez umas das outras entre os passos
# (~40 s refazendo eixos e rigidez). `memorias_ampliadas` levanta o limite enquanto dura o bloco.
_AMPLIADO = 0


def _limite(base: int) -> int:
    return max(base, _MAIOR_PROBLEMA + _MAIOR_PROBLEMA // 2, _AMPLIADO)


@contextlib.contextmanager
def memorias_ampliadas(elementos: int):
    """RR.21: dentro do bloco, as memórias da geometria, da rigidez e dos eixos (`snapshot._eixos_locais`) guardam até
    uma vez e meia `elementos` (a soma dos elementos dos problemas que se repetem nele); ao sair, as que passaram do
    limite de fora se apagam (o que vem depois, o pórtico, não usa os elementos das grelhas). Só memória: as contas
    guardadas são as mesmas, pelo conteúdo exato."""
    global _AMPLIADO
    antes = _AMPLIADO
    _AMPLIADO = max(antes, elementos + elementos // 2)
    try:
        yield
    finally:
        _AMPLIADO = antes
        for memo, base in ((_MEMORIA_GEOMETRIA, MEMORIA_GEOMETRIA_MAX), (_MEMORIA_RIGIDEZ, MEMORIA_RIGIDEZ_MAX)):
            if len(memo) > _limite(base):
                memo.clear()
        from estructo.analitico.solver import snapshot as _ss
        if len(_ss._MEMORIA_EIXOS) > _limite(_ss.MEMORIA_EIXOS_MAX):
            _ss._MEMORIA_EIXOS.clear()


def soltar_memorias_grandes() -> None:
    """PG.29: depois do pórtico (`pilares_do_modelo.portico_resolvido`), as memórias voltam ao limite fixo: as matrizes
    das ~100 mil barras e as fatorações do pórtico (~1 GB e mais na OBRA-7) não ficam presas no processo principal
    (e nos processos de trabalho, que nascem dele) durante os pilares e as fundações. Só memória: nada muda nas contas."""
    global _MAIOR_PROBLEMA
    _MAIOR_PROBLEMA = 0
    for memo, base in ((_MEMORIA_GEOMETRIA, MEMORIA_GEOMETRIA_MAX), (_MEMORIA_RIGIDEZ, MEMORIA_RIGIDEZ_MAX),
                       (_MEMORIA_ELEMENTOS, MEMORIA_ELEMENTOS_MAX)):
        if len(memo) > base:
            memo.clear()
    with _TRAVA_FATORES:
        _MEMORIA_FATORES.clear()
    _PILHAS.__dict__.clear()                   # RR.32: as pilhas das últimas recuperações em lote (desta linha)


def _resumo(chave: bytes) -> bytes:
    """PG.57: a chave da memória em 32 bytes (BLAKE2b de 256 bits, como a dos fatores) no lugar dos ~450 do pickle."""
    return hashlib.blake2b(chave, digest_size=32).digest()


def _geometria(el: Elemento, nos):
    """(L, eixos locais 3 × 3, T nós → pontas, GL globais) do elemento, sem as cargas (`_cargas_locais`). PG.57: os
    índices de linha e coluna da montagem saem dos GL (`_indices_dos_elementos`) e da rotação 12 × 12 (quatro vezes a
    mesma 3 × 3) só fica a 3 × 3: ~3,5 KB a menos por barra guardada (pórtico da OBRA-7: mais de 100 mil barras)."""
    chave = _resumo(pickle.dumps((el.i, el.j, el.v_ref, el.offset_i, el.offset_j, tuple(nos[el.i]), tuple(nos[el.j])),
                                 protocol=pickle.HIGHEST_PROTOCOL))
    g = _MEMORIA_GEOMETRIA.get(chave)
    if g is not None:
        return g
    a = np.asarray(nos[el.i], float) + np.asarray(el.offset_i, float)
    b = np.asarray(nos[el.j], float) + np.asarray(el.offset_j, float)
    L = float(np.linalg.norm(b - a))
    r = eixos(a, b, el.v_ref)
    rot = np.zeros((12, 12))                    # kron(I4, r) sem o np.kron genérico (desempenho)
    for k0 in (0, 3, 6, 9):
        rot[k0:k0 + 3, k0:k0 + 3] = r
    t = rot @ _offset(el.offset_i, el.offset_j)       # nós (global) → pontas (local)
    gl = np.array([6 * el.i + n for n in range(6)] + [6 * el.j + n for n in range(6)], dtype=np.intp)
    r = np.ascontiguousarray(r, dtype=float)
    for m in (r, t, gl):
        m.setflags(write=False)
    g = (L, r, t, gl)
    if len(_MEMORIA_GEOMETRIA) >= _limite(MEMORIA_GEOMETRIA_MAX):
        _MEMORIA_GEOMETRIA.clear()
    _MEMORIA_GEOMETRIA[chave] = g
    return g


def _cargas_locais(el: Elemento, L: float, rot: np.ndarray) -> np.ndarray:
    """Cargas nodais equivalentes do elemento nos 12 GL locais das pontas (engastamento perfeito, concentradas e a
    curvatura livre do LP.4)."""
    r = np.ascontiguousarray(rot[0:3, 0:3])         # a mesma matriz dos eixos, contígua como a de `eixos`
    f = _engastamento(*(r @ np.asarray(el.q, float)), L)
    for a_p, f_p, m_p in el.pontuais:
        f = f + _concentrada(a_p, r @ np.asarray(f_p, float), r @ np.asarray(m_p, float), L)
    if any(el.engaste) or (el.engaste_j is not None and any(el.engaste_j)):
        # LP.4: engastada nas pontas, a barra com a curvatura livre tem momento interno c constante; as forças das
        # pontas (k·u − f com u = 0) dão M(0) = −Mi = c e M(L) = Mj = c: f soma c na ponta i e −c na j.
        # LP.4c: com c linear de ci a cj (o «ENGAST» do TQS), a barra engastada tem ainda o cortante d/L, d = cj − ci,
        # pelo equilíbrio dela (ΣM na ponta i: −ci + cj + L·ex × Fj = 0 ⇒ Fz,j = dy/L e Fy,j = −dz/L nas forças das
        # pontas; f é o negativo delas). Torção sem cortante que a equilibre: a média nas duas pontas.
        ci = r @ np.asarray(el.engaste, float)
        cj = ci if el.engaste_j is None else r @ np.asarray(el.engaste_j, float)
        if el.engaste_j is not None:
            ci, cj = ci.copy(), cj.copy()
            ci[0] = cj[0] = (ci[0] + cj[0]) / 2.0
        f = f.copy()
        f[3:6] += ci
        f[9:12] -= cj
        d = cj - ci
        if L > 0 and (abs(d[1]) > 0 or abs(d[2]) > 0):
            f[1] -= d[2] / L
            f[2] += d[1] / L
            f[7] += d[2] / L
            f[8] -= d[1] / L
    if el.imposta is not None:
        # TR.1: barra engastada nas pontas com ε0 e κ0 livres: N0 = −E·A·ε0 e M0 = −E·I·κ0 (G·J na torção), constantes;
        # as forças das pontas são (−N0, −M0) em i e (N0, M0) em j, e f é o negativo delas
        eps, curv = el.imposta
        k0 = r @ np.asarray(curv, float)
        s0 = -np.array([el.e * el.a * eps, el.g * el.jt * k0[0], el.e * el.iy * k0[1], el.e * el.iz * k0[2]])
        f = f.copy()
        f[[0, 3, 4, 5]] += s0
        f[[6, 9, 10, 11]] -= s0
    f.setflags(write=False)
    return f


_E_INTEIRA = np.arange(12)                    # os índices da barra sem GL liberado nem mola (só leitura)
_C_INTEIRA = np.flatnonzero(np.zeros(12, dtype=bool))
_M_INTEIRA = np.arange(12)
for _v in (_E_INTEIRA, _C_INTEIRA, _M_INTEIRA):
    _v.setflags(write=False)


def _indices_dos_elementos(gls: list) -> tuple[np.ndarray, np.ndarray]:
    """(linhas, colunas) na matriz global dos 144 termos de cada elemento, um elemento depois do outro: para cada um,
    `np.repeat(gl, 12)` e `np.tile(gl, 12)`."""
    g = np.array(gls, dtype=np.int32)             # o tipo dos índices da CSR da scipy abaixo de 2³¹
    return np.repeat(g, 12, axis=1).ravel(), np.tile(g, (1, 12)).ravel()


class _Rigidez:
    """Parte do elemento que não depende das cargas: geometria, k (com a geométrica do P-Δ), a condensação dos GL
    liberados e a rigidez nos GL dos nós (Tᵀ·kc·T). A mesma em todos os casos de carga do conjunto (A1).

    D-2010 (engaste parcial): com `mola_giro` (Ki, Kj) o giro θy da ponta da barra vira um GL interno (índice 12 ou 13
    da matriz estendida `kx`), ligado ao θy do nó pela mola K (k_nó,nó += K, k_int,int += K, k_nó,int −= K) e
    condensado com os GL liberados (Monforton e Wu, J. Struct. Div. ASCE 89 (ST6), 1963; McGuire, Gallagher e Ziemian,
    *Matrix Structural Analysis*, 2.ª ed., 13.3). `k` continua a da barra (12 × 12), para os esforços; `e` leva os 12
    GL da barra aos índices da estendida."""

    def __init__(self, el: Elemento, nos, geometria: tuple | None = None) -> None:
        """`geometria` (RR.35): a `_geometria(el, nos)` já feita (a do elemento trocado com os mesmos nós, eixo e
        offsets; a memória da geometria devolveria a mesma tupla)."""
        self.L, self.rot, self.t, self.gl = geometria or _geometria(el, nos)
        k = rigidez_local(el, self.L)
        if el.n_geo:
            k = k + rigidez_geometrica(el.n_geo, self.L, el.kg_consistente)
        lib = list(el.lib_i) + list(el.lib_j)
        self.k = k
        e = list(range(12))
        proprias = {r for r, _kr in (el.molas_ponta or ())}
        molas = [(r, kr) for r, kr in zip((4, 10), tuple(el.mola_giro or (0.0, 0.0)))
                 if kr and kr > 0.0 and not lib[r] and r not in proprias]
        molas += [(r, kr) for r, kr in (el.molas_ponta or ()) if kr and kr > 0.0 and not lib[r]]
        if molas:
            n = 12 + len(molas)
            kx = np.zeros((n, n))
            for extra, (r, _kr) in enumerate(molas):
                e[r] = 12 + extra
            kx[np.ix_(e, e)] = k
            libx = lib + [True] * len(molas)
            for extra, (r, kr) in enumerate(molas):
                q = 12 + extra
                kx[r, r] += kr
                kx[q, q] += kr
                kx[r, q] -= kr
                kx[q, r] -= kr
        else:
            kx, libx = k, lib
        self.kx = kx
        if not molas and not any(lib):          # PG.57: sem mola nem liberação, os mesmos índices para todas as barras
            self.e, self.c, self.m = _E_INTEIRA, _C_INTEIRA, _M_INTEIRA
        else:
            self.e = np.array(e)
            libx = np.array(libx, dtype=bool)
            self.c, self.m = np.flatnonzero(libx), np.flatnonzero(~libx)
        if len(self.c):
            kcc = kx[np.ix_(self.c, self.c)]
            try:
                self.kcc_inv = np.linalg.inv(kcc)
            except np.linalg.LinAlgError as erro:
                raise Mecanismo("liberações que deixam a barra solta") from erro
            kc = np.zeros((12, 12))
            self.kmc = kx[np.ix_(self.m, self.c)]
            kc[np.ix_(self.m, self.m)] = kx[np.ix_(self.m, self.m)] - self.kmc @ self.kcc_inv @ self.kmc.T
            self.kc = kc
        else:
            self.kc = k
        self.kg = self.t.T @ self.kc @ self.t

    def estender(self, v: np.ndarray) -> np.ndarray:
        """Vetor dos 12 GL da barra nos índices da matriz estendida (o θy da ponta com mola vai para o GL interno)."""
        if len(self.kx) == 12:
            return v
        x = np.zeros(len(self.kx))
        x[self.e] = v
        return x


class _Dados:
    """Matrizes de um elemento: k condensada, carga equivalente condensada e o que recupera os GL liberados."""

    def __init__(self, el: Elemento, nos, rigidez: _Rigidez | None = None, f: np.ndarray | None = None) -> None:
        """`f` (RR.35): as `_cargas_locais` do elemento já feitas (as do elemento trocado com as mesmas cargas e a
        mesma geometria: a conta não usa a rigidez)."""
        rg = rigidez if rigidez is not None else _Rigidez(el, nos)
        self.rigidez = rg
        self.L, self.rot, self.t, self.gl = rg.L, rg.rot, rg.t, rg.gl
        self.k, self.c, self.m, self.kc = rg.k, rg.c, rg.m, rg.kc
        if f is None:
            f = _cargas_locais(el, self.L, self.rot)
        self.f = f
        if len(self.c):
            self.kcc_inv = rg.kcc_inv
            fx = rg.estender(f)
            fc = np.zeros(12)
            fc[self.m] = fx[self.m] - rg.kmc @ self.kcc_inv @ fx[self.c]
            self.fc = fc
        else:
            self.fc = f

    def globais(self) -> tuple[np.ndarray, np.ndarray]:
        """(Tᵀ·kc·T, Tᵀ·fc): a rigidez e a carga do elemento nos GL dos nós, feitas uma vez (ES.4/ES.5, 28/11/2026:
        o elemento igual volta em cada iteração da grelha não linear; A1: a rigidez é a mesma em todos os casos)."""
        g = self.__dict__.get("_globais")
        if g is None:
            g = self._globais = (self.rigidez.kg, self.t.T @ self.fc)
        return g

    def locais(self, u_nos: np.ndarray) -> np.ndarray:
        """Deslocamentos locais das pontas da barra, com os GL liberados (e o giro atrás da mola, D-2010) recuperados
        da condensação."""
        u = self.t @ u_nos
        if len(self.c):
            rg = self.rigidez
            ux = rg.estender(u) if len(rg.kx) == 12 else np.concatenate([u, np.zeros(len(rg.kx) - 12)])
            # RR.30 (16/12/2026): kcm e a carga dos GL liberados, fixas no elemento, lidas uma vez (a grelha não linear
            # das flechas recupera todos os elementos em cada iteração: 06-LAZER da OBRA-7, 51 × 16 mil)
            fixos = self.__dict__.get("_fixos_locais")
            if fixos is None:
                fixos = self._fixos_locais = (rg.kx[np.ix_(self.c, self.m)], rg.estender(self.f)[self.c])
            kcm, fcl = fixos
            ux[self.c] = self.kcc_inv @ (fcl - kcm @ ux[self.m])
            u = ux[rg.e] if len(rg.kx) > 12 else ux
        return u


def massa_local(el: Elemento, d: _Dados) -> np.ndarray:
    """Matriz de massa 12 × 12 nos GL locais das pontas do trecho deformável, já condensada nos GL liberados (Guyan,
    com a mesma relação estática da rigidez): massa por metro |qz|/g com a matriz consistente e massas |fz|/g das cargas
    concentradas no ponto (ver o cabeçalho). D-2010: com mola de giro, a massa da barra vai aos GL da estendida."""
    L = d.L
    m = np.zeros((12, 12))
    mq = abs(float(el.q[2])) / G_PADRAO
    if mq:
        for s, w in zip(*_GAUSS4):
            n = _forma(L * (s + 1) / 2, L)
            m += mq * w * L / 2 * (n.T @ n)
    for a, f, _mm in el.pontuais:
        mp = abs(float(f[2])) / G_PADRAO
        if mp:
            n = _forma(a, L)
            m += mp * (n.T @ n)
    if len(d.c):
        rg = d.rigidez
        nx = len(rg.kx)
        if nx > 12:
            mx = np.zeros((nx, nx))
            mx[np.ix_(rg.e, rg.e)] = m
            m = mx
        tc = np.eye(nx)
        tc[d.c, :] = 0.0
        tc[np.ix_(d.c, d.m)] = -d.kcc_inv @ rg.kx[np.ix_(d.c, d.m)]
        m = (tc.T @ m @ tc)[:12, :12]
    return m


def _forma(a: float, L: float) -> np.ndarray:
    """N(a), 3 × 12: translações locais (u, v, w) no ponto a pelos GL locais das pontas; lineares no axial, cúbicas de
    Hermite na flexão, com as convenções de `rigidez_local` e `_concentrada` (θz = dv/dx, θy = −dw/dx)."""
    x = min(max(a, 0.0), L) / L
    h = (1 - 3 * x ** 2 + 2 * x ** 3, L * (x - 2 * x ** 2 + x ** 3), 3 * x ** 2 - 2 * x ** 3, L * (-x ** 2 + x ** 3))
    n = np.zeros((3, 12))
    n[0, 0], n[0, 6] = 1 - x, x
    n[1, 1], n[1, 5], n[1, 7], n[1, 11] = h
    n[2, 2], n[2, 4], n[2, 8], n[2, 10] = h[0], -h[1], h[2], -h[3]
    return n


_GAUSS4 = np.polynomial.legendre.leggauss(4)


# ES.5 (28/11/2026, otimização geral pedida pelo Eng. Rodrigo): as matrizes de cada elemento ficam guardadas pelo
# conteúdo exato do elemento e das coordenadas dos dois nós (bytes do pickle: o mesmo float bit a bit, com o sinal do
# zero; a força normal da matriz geométrica do P-Δ, S.11e, faz parte do conteúdo). Na grelha não linear de Branson
# (flecha de cada viga, ~22 iterações da grelha inteira) só ~12 de ~2 600 elementos mudam de uma iteração para a outra; os outros reaproveitam as matrizes, que são as mesmas contas. O
# `_Dados` não muda depois de criado (`locais` devolve vetor novo). Passou do limite, a memória recomeça.
_MEMORIA_ELEMENTOS: dict = {}
MEMORIA_ELEMENTOS_MAX = 6000


# A1 (revisão do código, 10/12/2026): a rigidez do elemento fica guardada à parte, pela chave sem as cargas, para os
# casos de carga do mesmo conjunto (mesma rigidez, cargas diferentes) não refazerem a matriz de cada elemento.
_MEMORIA_RIGIDEZ: dict = {}
MEMORIA_RIGIDEZ_MAX = 20000


def dados_trocando_rigidez(el: Elemento, antigo: Elemento, d: "_Dados", nos) -> "_Dados":
    """RR.35 (16/12/2026, desempenho das flechas): os `_Dados` de `el`, que troca `antigo` (de dados `d`) na mesma
    posição; com os mesmos nós, eixo, offsets e cargas (a grelha não linear só muda a inércia), a geometria e as
    cargas locais de `d` valem para `el` (as mesmas contas dariam as mesmas tuplas e vetores) e só a rigidez se refaz.
    Os mesmos `_Dados(el, nos, _Rigidez(el, nos))`, bit a bit."""
    if el.imposta is None and antigo.imposta is None and \
            (el.i, el.j, el.v_ref, el.offset_i, el.offset_j, el.q, el.pontuais, el.engaste, el.engaste_j) == \
            (antigo.i, antigo.j, antigo.v_ref, antigo.offset_i, antigo.offset_j, antigo.q, antigo.pontuais,
             antigo.engaste, antigo.engaste_j):
        rg = d.rigidez
        novo = _rigidez_so_iy(el, antigo, rg)
        if novo is None:
            novo = _Rigidez(el, nos, (rg.L, rg.rot, rg.t, rg.gl))
        return _Dados(el, nos, novo, d.f)
    return _Dados(el, nos, _Rigidez(el, nos))


def _bits(*v) -> bytes:
    return array.array("d", v).tobytes()


def _rigidez_so_iy(el: Elemento, antigo: Elemento, rg: _Rigidez) -> _Rigidez | None:
    """RR.40 (17/12/2026, flechas do processamento global): o `_Rigidez(el, nos, geometria)` do elemento que troca
    `antigo` (de rigidez `rg`) só na inércia Iy (a grelha não linear de Branson), sem GL liberado, mola ou P-Δ: k é a de
    `rg` com o bloco da flexão em XZ refeito (as outras entradas saem das mesmas contas com os mesmos números) e
    Tᵀ·k·T como em `_Rigidez`; os mesmos números, bit a bit. None fora desse caso (a conta inteira)."""
    if (len(rg.c) or rg.kx is not rg.k or el.n_geo or antigo.n_geo
            or (el.lib_i, el.lib_j, el.mola_giro, el.molas_ponta) != (antigo.lib_i, antigo.lib_j, antigo.mola_giro,
                                                                    antigo.molas_ponta)
            or _bits(el.e, el.a, el.g, el.jt, el.iz) != _bits(antigo.e, antigo.a, antigo.g, antigo.jt, antigo.iz)):
        return None
    novo = _Rigidez.__new__(_Rigidez)
    novo.L, novo.rot, novo.t, novo.gl = rg.L, rg.rot, rg.t, rg.gl
    novo.e, novo.c, novo.m = rg.e, rg.c, rg.m
    L = rg.L
    k = rg.k.copy()
    ei, sinal = el.e * el.iy, -1.0                       # o bloco XZ de `rigidez_local`, nas mesmas contas
    a, b = 12 * ei / L ** 3, 6 * ei / L ** 2 * sinal
    k[_IX_XZ] = np.array([[a, b, -a, b], [b, 4 * ei / L, -b, 2 * ei / L], [-a, -b, a, -b], [b, 2 * ei / L, -b, 4 * ei / L]])
    novo.k = novo.kx = novo.kc = k
    novo.kg = novo.t.T @ novo.kc @ novo.t
    return novo


def _chave_da_rigidez(el: Elemento, nos) -> bytes:
    chave = pickle.dumps((el.i, el.j, el.e, el.g, el.a, el.iy, el.iz, el.jt, el.v_ref, el.lib_i, el.lib_j, el.mola_giro, el.molas_ponta,
                          el.offset_i, el.offset_j, el.n_geo, el.kg_consistente, tuple(nos[el.i]), tuple(nos[el.j])),
                         protocol=pickle.HIGHEST_PROTOCOL)
    return _resumo(chave)


def _rigidez_do_elemento(el: Elemento, nos, chave: bytes | None = None) -> _Rigidez:
    chave = chave or _chave_da_rigidez(el, nos)
    rg = _MEMORIA_RIGIDEZ.get(chave)
    if rg is None:
        rg = _Rigidez(el, nos)
        _guardar(_MEMORIA_RIGIDEZ, _limite(MEMORIA_RIGIDEZ_MAX), chave, rg)
    return rg


def _guardar(memoria: dict, maximo: int, chave: bytes, valor) -> None:
    if len(memoria) >= maximo:
        memoria.clear()
    memoria[chave] = valor


def _especial(el: Elemento) -> bool:
    """O elemento com GL liberado, mola na ponta ou P-Δ, cuja rigidez as pilhas não fazem."""
    return bool(any(el.lib_i) or any(el.lib_j) or el.n_geo or any(el.mola_giro or ()) or el.molas_ponta)


class PilhasDeRigidez:
    """PG.60 (24/12/2026): o que `_Rigidez` dá de todos os elementos, em matrizes (uma linha por elemento): `L`, `rot`
    (3 × 3), `t`, `gl`, `k` e `kg`. As contas são as de `_geometria`, `rigidez_local` e `_Rigidez`, na mesma ordem, por
    coluna ou com o `np.matmul` das pilhas (o mesmo produto do BLAS para cada elemento): os mesmos números, bit a bit
    (teste da PG.60). `especiais`: {elemento: `_Rigidez`} dos que têm GL liberado, mola na ponta ou P-Δ, feitos um a
    um. No pórtico da OBRA-7 (190 mil elementos) um a um levava 15 s por conjunto de rigidez."""

    def __init__(self, elementos: list, nos) -> None:
        n = len(elementos)
        self.gl = np.empty((n, 12), dtype=np.intp)
        self.t, self.k, self.kg = np.empty((n, 12, 12)), np.empty((n, 12, 12)), np.empty((n, 12, 12))
        self.rot, self.L = np.empty((n, 3, 3)), []
        self.especiais: dict[int, _Rigidez] = {}
        pontos = np.array(nos, dtype=float).reshape(-1, 3)
        for a in range(0, n, LOTE_GRANDE):
            self._lote(elementos[a:a + LOTE_GRANDE], a, pontos)
        for m, el in enumerate(elementos):
            if _especial(el):
                rg = self.especiais[m] = _Rigidez(el, nos)
                self.k[m], self.kg[m] = rg.k, rg.kg

    def _lote(self, els: list, ini: int, pontos: np.ndarray) -> None:
        fim, n = ini + len(els), len(els)
        i, j = (np.array([getattr(el, c) for el in els], dtype=np.intp) for c in ("i", "j"))
        oi, oj, v = (np.array([getattr(el, c) for el in els], dtype=float) for c in ("offset_i", "offset_j", "v_ref"))

        def escalar(a, b):                           # a · b por linha, com o `ddot` do `@` de dois vetores
            return np.matmul(a[:, None, :], b[:, :, None])[:, 0, 0]
        # `_geometria` e `eixos`
        x = (pontos[j] + oj) - (pontos[i] + oi)
        comp = np.sqrt(escalar(x, x))
        if np.any(comp <= 1e-12):
            raise ValueError("barra de comprimento nulo")
        L = comp.tolist()
        x = x / comp[:, None]
        z = v - escalar(v, x)[:, None] * x
        nz = np.sqrt(escalar(z, z))
        if np.any(nz <= 1e-9 * np.maximum(np.sqrt(escalar(v, v)), 1e-300)):
            raise ValueError("v_ref paralelo ao eixo da barra")
        z = z / nz[:, None]
        r = self.rot[ini:fim]
        r[:, 0], r[:, 2] = x, z
        r[:, 1, 0] = z[:, 1] * x[:, 2] - z[:, 2] * x[:, 1]
        r[:, 1, 1] = z[:, 2] * x[:, 0] - z[:, 0] * x[:, 2]
        r[:, 1, 2] = z[:, 0] * x[:, 1] - z[:, 1] * x[:, 0]
        rot, des = np.zeros((n, 12, 12)), np.zeros((n, 12, 12))
        for c in (0, 3, 6, 9):
            rot[:, c:c + 3, c:c + 3] = r
        des[:, range(12), range(12)] = 1.0
        for c, o in ((0, oi), (6, oj)):              # −S(o) de `_offset`
            s = np.zeros((n, 3, 3))
            s[:, 0, 1], s[:, 0, 2], s[:, 1, 0] = -o[:, 2], o[:, 1], o[:, 2]
            s[:, 1, 2], s[:, 2, 0], s[:, 2, 1] = -o[:, 0], -o[:, 1], o[:, 0]
            des[:, c:c + 3, c + 3:c + 6] = -s
        t = self.t[ini:fim]
        np.matmul(rot, des, out=t)
        self.gl[ini:fim, :6] = 6 * i[:, None] + np.arange(6)
        self.gl[ini:fim, 6:] = 6 * j[:, None] + np.arange(6)
        # `rigidez_local`
        e, g, area, iy, iz, jt = (np.array([getattr(el, c) for el in els], dtype=float)
                                  for c in ("e", "g", "a", "iy", "iz", "jt"))
        L1, L2, L3 = np.array(L), np.array([v_ ** 2 for v_ in L]), np.array([v_ ** 3 for v_ in L])   # o `**` do Python
        k = self.k[ini:fim]
        k[:] = 0.0
        for p, q, s in ((0, 6, e * area / L1), (3, 9, g * jt / L1)):
            k[:, p, p] = k[:, q, q] = s
            k[:, p, q] = k[:, q, p] = -s
        for (w1, g1, w2, g2), ei, sinal in (((1, 5, 7, 11), e * iz, 1.0), ((2, 4, 8, 10), e * iy, -1.0)):
            a, b, c, d = 12 * ei / L3, 6 * ei / L2 * sinal, 4 * ei / L1, 2 * ei / L1
            for linha, valores in ((w1, (a, b, -a, b)), (g1, (b, c, -b, d)), (w2, (-a, -b, a, -b)), (g2, (b, d, -b, c))):
                for coluna, valor in zip((w1, g1, w2, g2), valores):
                    k[:, linha, coluna] = valor
        np.matmul(np.matmul(t.transpose(0, 2, 1), k), t, out=self.kg[ini:fim])
        self.L += L


def montar_e_reduzir(p: Problema, pilhas: PilhasDeRigidez) -> tuple:
    """PG.60: K montada e reduzida (`_rigidez` e `_reducao`, sem as cargas) de um problema só de barras, das `pilhas`:
    (molas, acoplados, presos, inativos, T, índices, Kr, livres). Solta `pilhas.kg`, que só serve aqui."""
    n = len(p.nos)
    global _MAIOR_PROBLEMA
    _MAIOR_PROBLEMA = max(_MAIOR_PROBLEMA, len(p.elementos))
    linhas, colunas, valores = [], [], []
    if len(pilhas.gl):
        lin, col = _indices_dos_elementos(pilhas.gl)
        linhas, colunas, valores = [lin], [col], [pilhas.kg.reshape(-1)]
        lin = col = None
    pilhas.kg = None
    mola, acop, K = _somar_molas(p, n, linhas, colunas, valores)
    preso, inativo, T, ind, Kr, livre = _reducao(p, n, K, np.zeros(6 * n), mola, acop)
    return mola, acop, preso, inativo, T, ind, Kr, livre


def _chave_do_elemento(el: Elemento, nos) -> bytes:
    return pickle.dumps((el.i, el.j, el.e, el.g, el.a, el.iy, el.iz, el.jt, el.v_ref, el.lib_i, el.lib_j, el.mola_giro, el.molas_ponta,
                         el.offset_i, el.offset_j, el.q, el.pontuais, el.n_geo, el.kg_consistente, el.engaste,
                         el.engaste_j, el.imposta, tuple(nos[el.i]),
                         tuple(nos[el.j])),
                        protocol=pickle.HIGHEST_PROTOCOL)


def _dados_do_elemento(el: Elemento, nos) -> _Dados:
    chave = _chave_do_elemento(el, nos)
    d = _MEMORIA_ELEMENTOS.get(chave)
    if d is None:
        d = _Dados(el, nos, _rigidez_do_elemento(el, nos))
        _guardar(_MEMORIA_ELEMENTOS, MEMORIA_ELEMENTOS_MAX, chave, d)
    return d


LOTE_MINIMO = 16                 # elementos novos: abaixo disso um a um


def _rigidez_em_lote(elementos: list, nos) -> list[_Rigidez]:
    """PG.80: o `_Rigidez` de cada elemento (nenhum `_especial`), das `PilhasDeRigidez`: os mesmos números, bit a bit. As
    matrizes são cópias, para uma barra guardada não segurar as pilhas de todas."""
    saida = []
    for a in range(0, len(elementos), LOTE_DOS_DADOS):
        ps = PilhasDeRigidez(elementos[a:a + LOTE_DOS_DADOS], nos)
        for m, L in enumerate(ps.L):
            rg = _Rigidez.__new__(_Rigidez)
            rg.L, rg.rot, rg.t, rg.gl = L, ps.rot[m].copy(), ps.t[m].copy(), ps.gl[m].copy()
            for v in (rg.rot, rg.t, rg.gl):
                v.setflags(write=False)
            rg.k = rg.kx = rg.kc = ps.k[m].copy()
            rg.e, rg.c, rg.m = _E_INTEIRA, _C_INTEIRA, _M_INTEIRA
            rg.kg = ps.kg[m].copy()
            saida.append(rg)
    return saida


LOTE_DOS_DADOS = 2000            # elementos por pilha: ~8 MB de cada vez


def _cargas_em_lote(elementos: list, rigidezes: list) -> list[_Dados]:
    """PG.80: o `_Dados` de cada elemento só com carga uniforme e sem GL liberado, com `_cargas_locais` e `globais` em
    pilhas: `np.matmul` faz para cada um o mesmo produto do `@` (conferido no teste), e `_engastamento` vai por coluna."""
    saida = []
    for a in range(0, len(elementos), LOTE_DOS_DADOS):
        els, rgs = elementos[a:a + LOTE_DOS_DADOS], rigidezes[a:a + LOTE_DOS_DADOS]
        q = np.matmul(np.stack([rg.rot for rg in rgs]), np.array([el.q for el in els], dtype=float)[:, :, None])[:, :, 0]
        L, L2 = np.array([rg.L for rg in rgs]), np.array([rg.L ** 2 for rg in rgs])          # o `**` do Python
        qx, qy, qz = q[:, 0], q[:, 1], q[:, 2]
        f = np.zeros((len(els), 12))
        f[:, 0] = f[:, 6] = qx * L / 2
        f[:, 1] = f[:, 7] = qy * L / 2
        f[:, 2] = f[:, 8] = qz * L / 2
        f[:, 4], f[:, 5] = -qz * L2 / 12, qy * L2 / 12
        f[:, 10], f[:, 11] = qz * L2 / 12, -qy * L2 / 12
        fg = np.matmul(np.stack([rg.t for rg in rgs]).transpose(0, 2, 1), f[:, :, None])[:, :, 0]
        for m, (el, rg) in enumerate(zip(els, rgs)):
            fm = f[m].copy()                          # cópias, como as da rigidez
            fm.setflags(write=False)
            d = _Dados(el, None, rg, fm)
            d._globais = (rg.kg, fg[m].copy())
            saida.append(d)
    return saida


def _montar(p: Problema, dados: list | None = None, guardada: "MontagemGuardada | None" = None):
    """Montagem comum ao `resolver` e aos `modos`: rigidez global, cargas, apoios, ligações e os GL livres.
    `guardada` (RR.34): a estrutura da montagem e da redução de quem resolve o mesmo problema várias vezes com só os
    valores de alguns elementos mudados; o resultado é o mesmo, bit a bit."""
    if guardada is not None:
        return guardada.montar(p, dados)
    n, dados, cascas, F, mola, acop, K = _rigidez(p, dados)
    _somar_cargas_nodais(p, F)
    preso, inativo, T, ind, Kr, livre = _reducao(p, n, K, F, mola, acop)
    Fr = T.T @ F
    return n, dados, cascas, F, mola, acop, preso, inativo, T, ind, Kr, Fr, livre


class MontagemGuardada:
    """RR.34 (16/12/2026, desempenho das flechas do processamento global): a grelha não linear das flechas
    (`snapshot.ResolucaoComTrocas`) monta e reduz a mesma rigidez dezenas de vezes por etapa, com só os valores dos
    elementos das barras fissuradas trocados; montar (laço por elemento, COO → CSR) e reduzir (transformação das
    ligações, Tᵀ·K·T e os GL livres) levavam ~25 % da flecha da maior planta da OBRA-7. Aqui o que só depende da
    estrutura (os índices) se faz uma vez:

    - os valores e as cargas dos elementos ficam em vetores contínuos, e a cada chamada só os dos `_Dados` trocados
      (por identidade) se regravam; a soma das cargas continua um `add.at` na mesma ordem (o mesmo F, bit a bit);
    - a conversão COO → CSR da scipy (`coo_tocsr`, ordenação dos índices por linha e soma dos repetidos, da esquerda
      para a direita) vira uma permutação guardada e a mesma soma, sequencial, com `add.at`;
    - com as mesmas ligações, apoios e GL ativos (os mesmos objetos), T, os GL presos e os livres se guardam; sem
      ligação rígida (T identidade) e com os mesmos zeros em K, Tᵀ·K·T e a matriz dos GL livres viram um índice
      guardado nos valores de K (o produto por 1,0 e a soma com zero não mudam os bits de um valor não nulo).

    Cada atalho é conferido, na primeira vez, contra a conta da scipy feita do jeito de sempre (os bits dos valores e
    os índices); se não sair igual, fica desligado e a conta é a de sempre. Mudou a estrutura (outros índices, outros
    zeros em K, outro objeto de ligações/apoios), refaz a parte que mudou."""

    def __init__(self) -> None:
        self._dados: list | None = None
        self._kv = self._fv = None                  # valores (144 por elemento) e cargas (12 por elemento)
        self._gls = self._lin = self._col = None    # índices dos elementos, contínuos
        self._csr = None                            # (índices dos elementos, nº de GL, resto dos índices, permutação)
        self._red = None                            # (chave, preso, inativo, T, ind, livre)
        self._mapa = None                           # (zeros de K, Kr: (mapa, indices, indptr), kl: (...), índices de K) ou False
        self.kl = None                              # a matriz dos GL livres da última `montar`

    # -- montagem --------------------------------------------------------------------------------------------------
    def _elementos(self, dados: list) -> bool:
        """Atualiza os vetores dos elementos; False se não dá para guardar (elemento com outro tamanho)."""
        antigos = self._dados
        if antigos is None or len(antigos) != len(dados):
            kgs, fgs = [], []
            for d in dados:
                kg, fg = d.globais()
                if kg.shape != (12, 12) or len(fg) != 12 or len(d.gl) != 12:
                    return False
                kgs.append(kg.ravel())
                fgs.append(fg)
            if not dados:
                return False
            self._kv = np.concatenate(kgs)
            self._fv = np.concatenate(fgs)
            self._gls = np.concatenate([d.gl for d in dados])
            self._lin, self._col = _indices_dos_elementos([d.gl for d in dados])
            self._dados = list(dados)
            return True
        for k, (d, a) in enumerate(zip(dados, antigos)):
            if d is a:
                continue
            kg, fg = d.globais()
            if kg.shape != (12, 12) or len(fg) != 12 or list(d.gl) != list(a.gl):
                self._dados = None
                return self._elementos(dados)
            self._kv[144 * k:144 * k + 144] = kg.ravel()
            self._fv[12 * k:12 * k + 12] = fg
            antigos[k] = d
        return True

    def _rigidez(self, p: Problema, dados: list | None):
        n = len(p.nos)
        if dados is None:
            dados = dados_dos_elementos(p)
        elif len(dados) != len(p.elementos):
            raise ValueError("um _Dados por elemento do problema")
        if not self._elementos(dados):
            return None
        global _MAIOR_PROBLEMA
        _MAIOR_PROBLEMA = max(_MAIOR_PROBLEMA, len(p.elementos))
        F = np.zeros(6 * n)
        np.add.at(F, self._gls, self._fv)
        # o resto como em `_rigidez`, na mesma ordem
        linhas, colunas, valores = [self._lin], [self._col], [self._kv]
        cascas = [_casca.local(c, p.nos) for c in p.cascas]
        for c in cascas:
            kg = c.t.T @ c.k @ c.t
            linhas.append(np.repeat(c.gl, 24))
            colunas.append(np.tile(c.gl, 24))
            valores.append(kg.ravel())
            np.add.at(F, c.gl, c.t.T @ c.f)
        for se in p.superelementos:
            gl = np.array([6 * no + k for no in se.nos for k in range(6)], dtype=int)
            linhas.append(np.repeat(gl, len(gl)))
            colunas.append(np.tile(gl, len(gl)))
            valores.append(np.asarray(se.k, float).ravel())
            np.add.at(F, gl, np.asarray(se.f, float))
        mola = np.zeros(6 * n)
        for no, ks in p.molas.items():
            mola[6 * no:6 * no + 6] += ks
        idx = np.arange(6 * n)
        linhas.append(idx)
        colunas.append(idx)
        valores.append(mola)
        acop = _acoplados(p)
        if acop:
            ga, gb, ka = (np.array(x) for x in zip(*acop))
            linhas += [ga, gb]
            colunas += [gb, ga]
            valores += [ka, ka]
        vals = np.concatenate(valores)
        K = self._csr_guardada(linhas, colunas, vals, 6 * n)
        return n, list(dados), cascas, F, mola, acop, K

    def _csr_guardada(self, linhas, colunas, vals, ngl: int):
        """A `coo_matrix(...).tocsr()` de `_rigidez`; com os mesmos índices, pela permutação guardada."""
        resto_l, resto_c = np.concatenate(linhas[1:]), np.concatenate(colunas[1:])
        c = self._csr
        mesmos = (c is not None and c[0] is self._lin and c[1] == ngl and np.array_equal(c[2], resto_l)
                  and np.array_equal(c[3], resto_c))
        if mesmos and c[4] is not None:
            perm, inicio, resto, seg, indices, indptr = c[4]
            dado = vals[perm]
            soma = dado[inicio]
            np.add.at(soma, seg, dado[resto])
            K = sp.csr_matrix((soma, indices.copy(), indptr.copy()), shape=(ngl, ngl))
            K.has_canonical_format = True
            return K
        lin, col = np.concatenate(linhas), np.concatenate(colunas)
        K = sp.coo_matrix((vals, (lin, col)), shape=(ngl, ngl)).tocsr()
        if mesmos:                              # conferido antes e diferente: a conta de sempre
            return K
        try:
            guardada = _permutacao_coo_csr(lin, col, ngl)
            perm, inicio, resto, seg, indices, indptr = guardada
            dado = vals[perm]
            soma = dado[inicio]
            np.add.at(soma, seg, dado[resto])
            ok = (np.array_equal(indices, K.indices) and np.array_equal(indptr, K.indptr)
                  and soma.view(np.int64).tobytes() == K.data.view(np.int64).tobytes())
        except Exception:                       # noqa: BLE001 (sem a função interna da scipy: a conta de sempre)
            ok = False
        self._csr = (self._lin, ngl, resto_l, resto_c, guardada if ok else None)
        return K

    # -- redução ---------------------------------------------------------------------------------------------------
    def montar(self, p: Problema, dados: list | None):
        r = self._rigidez(p, dados)
        if r is None:
            self.__init__()
            n, dados, cascas, F, mola, acop, K = _rigidez(p, dados)
            _somar_cargas_nodais(p, F)
            preso, inativo, T, ind, Kr, livre = _reducao(p, n, K, F, mola, acop)
            self.kl = Kr[livre][:, livre].tocsr() if livre.any() else None
            return n, dados, cascas, F, mola, acop, preso, inativo, T, ind, Kr, T.T @ F, livre
        n, dados, cascas, F, mola, acop, K = r
        _somar_cargas_nodais(p, F)
        chave = (n, p.nos, p.ligacoes, p.restricoes, p.gl_ativos, p.molas, p.molas_acopladas, p.molas_entre_nos)
        red = self._red
        if red is None or not all(_mesmo(a, b) for a, b in zip(red[0], chave)):
            preso, inativo = _inativos(p, n)
            _conferir_cargas(inativo, F)
            com_acop = np.zeros(6 * n, dtype=bool)
            for a, b, _k in acop:
                com_acop[[a, b]] = True
            if np.any((preso | inativo) & ((mola != 0.0) | com_acop)):
                raise ValueError("mola em grau de liberdade preso ou inativo")
            T, ind = _transformacao(p, n, inativo)
            if np.any(preso[~np.isin(np.arange(6 * n), ind)]):
                raise ValueError("apoio em grau de liberdade escravo de uma ligação rígida")
            livre = ~(preso[ind] | inativo[ind])
            self._red = red = (chave, preso, inativo, T, ind, livre)
            self._mapa = None
        else:
            _chave, preso, inativo, T, ind, livre = red
            _conferir_cargas(inativo, F)
        Kr, self.kl = self._reduzida(K, T, ind, livre, n)
        return n, dados, cascas, F, mola, acop, preso, inativo, T, ind, Kr, T.T @ F, livre

    def _reduzida(self, K, T, ind, livre, n: int):
        """(Kr, kl): Tᵀ·K·T e a dos GL livres, as mesmas de `_reducao` e de `Kr[livre][:, livre].tocsr()`."""
        mapa = self._mapa
        nulos = K.data == 0.0
        if mapa and len(mapa[0]) == len(nulos) and np.array_equal(mapa[0], nulos) \
                and np.array_equal(mapa[3], K.indices) and np.array_equal(mapa[4], K.indptr):
            (m_r, i_r, p_r), (m_l, i_l, p_l) = mapa[1], mapa[2]
            Kr = sp.csr_matrix((K.data[m_r], i_r, p_r), shape=(len(ind), len(ind)))
            kl = sp.csr_matrix((K.data[m_l], i_l, p_l), shape=(int(livre.sum()),) * 2) if livre.any() else None
            return Kr, kl
        Kr = (T.T @ K @ T).tocsr()
        kl = Kr[livre][:, livre].tocsr() if livre.any() else None
        if mapa is False or len(ind) != 6 * n or T.nnz != len(ind) or not livre.any():
            self._mapa = False
            return Kr, kl
        # T identidade (sem ligação rígida): os mesmos passos com marcas no lugar dos valores não nulos de K
        try:
            Km = K.copy()
            Km.data = np.where(nulos, 0.0, np.arange(1, len(nulos) + 1, dtype=float))
            Km.eliminate_zeros()
            Krm = (T.T @ Km @ T).tocsr()
            klm = Krm[livre][:, livre].tocsr()
            m_r = Krm.data.astype(np.int64) - 1
            m_l = klm.data.astype(np.int64) - 1
            ok = all(np.array_equal(a, b) for a, b in ((Krm.indices, Kr.indices), (Krm.indptr, Kr.indptr),
                                                       (klm.indices, kl.indices), (klm.indptr, kl.indptr)))
            ok = ok and K.data[m_r].view(np.int64).tobytes() == Kr.data.view(np.int64).tobytes() \
                and K.data[m_l].view(np.int64).tobytes() == kl.data.view(np.int64).tobytes()
        except Exception:                       # noqa: BLE001 (o atalho fica desligado; a conta é a de sempre)
            ok = False
        self._mapa = (nulos, (m_r, Kr.indices.copy(), Kr.indptr.copy()), (m_l, kl.indices.copy(), kl.indptr.copy()),
                      K.indices.copy(), K.indptr.copy()) if ok else False
        return Kr, kl


def _mesmo(a, b) -> bool:
    """O mesmo objeto ou igual (as etapas da grelha não linear trazem cópias iguais); comparação que não dá um bool
    (vetores da numpy dentro) conta como diferente."""
    if a is b:
        return True
    try:
        return type(a) is type(b) and bool(a == b)
    except (ValueError, TypeError):
        return False


def _permutacao_coo_csr(lin, col, ngl: int):
    """A ordem em que a `tocsr` da scipy põe os valores de uma COO (`coo_tocsr`, depois `csr_sort_indices`, que só
    compara os índices de coluna) e o que `csr_sum_duplicates` soma: (perm, início de cada grupo, os outros, o grupo
    de cada um, indices, indptr). Feita com marcas no lugar dos valores; quem usa confere contra a conta da scipy."""
    from scipy.sparse import _sparsetools
    nnz = len(lin)
    idx = np.int32 if max(nnz, ngl) < np.iinfo(np.int32).max else np.int64
    indptr = np.empty(ngl + 1, dtype=idx)
    indices = np.empty(nnz, dtype=idx)
    marcas = np.empty(nnz, dtype=float)
    _sparsetools.coo_tocsr(ngl, ngl, nnz, lin.astype(idx), col.astype(idx), np.arange(nnz, dtype=float), indptr,
                           indices, marcas)
    _sparsetools.csr_sort_indices(ngl, indptr, indices, marcas)
    perm = marcas.astype(np.int64)
    linha = np.repeat(np.arange(ngl), np.diff(indptr))
    novo = np.ones(nnz, dtype=bool)
    novo[1:] = (indices[1:] != indices[:-1]) | (linha[1:] != linha[:-1])
    inicio = np.flatnonzero(novo)
    grupo = np.cumsum(novo) - 1
    resto = np.flatnonzero(~novo)
    seg = grupo[resto]
    indices_f = indices[inicio]
    contagem = np.bincount(linha[inicio], minlength=ngl)
    indptr_f = np.zeros(ngl + 1, dtype=idx)
    np.cumsum(contagem, out=indptr_f[1:])
    return perm, inicio, resto, seg, indices_f.astype(idx), indptr_f


def _rigidez(p: Problema, dados: list | None = None):
    """A rigidez global (com as molas) e o vetor das cargas dos elementos, cascas e superelementos (sem as nodais).
    `dados` (FL.1): os `_Dados` dos elementos, um por elemento na ordem (`dados_dos_elementos`), já feitos por quem
    resolve o mesmo problema várias vezes trocando só alguns elementos."""
    n = len(p.nos)
    global _MAIOR_PROBLEMA
    _MAIOR_PROBLEMA = max(_MAIOR_PROBLEMA, len(p.elementos))
    if dados is None:
        dados = dados_dos_elementos(p)
    elif len(dados) != len(p.elementos):
        raise ValueError("um _Dados por elemento do problema")
    linhas, colunas, valores = [], [], []
    F = np.zeros(6 * n)
    gls, fgs = [], []
    for d in dados:
        kg, fg = d.globais()
        valores.append(kg.ravel())
        gls.append(d.gl)
        fgs.append(fg)
    if dados:
        lin, col = _indices_dos_elementos(gls)
        linhas.append(lin)
        colunas.append(col)
        # RR.32 (16/12/2026): um `add.at` só, com os GL e as cargas de todos os elementos em ordem: as mesmas somas, na
        # mesma ordem, que um `add.at` por elemento (o `add.at` soma índice por índice, sem buffer)
        np.add.at(F, np.concatenate(gls), np.concatenate(fgs))
    cascas = [_casca.local(c, p.nos) for c in p.cascas]
    for c in cascas:
        kg = c.t.T @ c.k @ c.t
        linhas.append(np.repeat(c.gl, 24).astype(np.int32))
        colunas.append(np.tile(c.gl, 24).astype(np.int32))
        valores.append(kg.ravel())
        np.add.at(F, c.gl, c.t.T @ c.f)
    for se in p.superelementos:               # VI.1 (ADR-0016): K e F condensados, somados como os de um elemento
        gl = np.array([6 * no + k for no in se.nos for k in range(6)], dtype=int)
        linhas.append(np.repeat(gl, len(gl)).astype(np.int32))
        colunas.append(np.tile(gl, len(gl)).astype(np.int32))
        valores.append(np.asarray(se.k, float).ravel())
        np.add.at(F, gl, np.asarray(se.f, float))
    mola, acop, K = _somar_molas(p, n, linhas, colunas, valores)
    return n, dados, cascas, F, mola, acop, K


def _acoplados(p: Problema) -> list[tuple[int, int, float]]:
    """Os termos das molas fora da diagonal, em GL globais."""
    return [(6 * no + a, 6 * no + b, k) for no, termos in p.molas_acopladas.items() for a, b, k in termos if a != b] + list(p.molas_entre_nos)


def _somar_molas(p: Problema, n: int, linhas: list, colunas: list, valores: list) -> tuple:
    """(molas por GL, termos acoplados, K): as molas dos nós depois das partes já nas listas (que se esvaziam) e a CSR."""
    mola = np.zeros(6 * n)
    for no, ks in p.molas.items():
        mola[6 * no:6 * no + 6] += ks
    idx = np.arange(6 * n, dtype=np.int32)
    linhas.append(idx)
    colunas.append(idx)
    valores.append(mola)
    acop = _acoplados(p)
    if acop:
        ga, gb, ka = (np.array(x) for x in zip(*acop))
        linhas += [ga.astype(np.int32), gb.astype(np.int32)]
        colunas += [gb.astype(np.int32), ga.astype(np.int32)]
        valores += [ka, ka]
    # PG.57: as partes saem antes da conversão, que ainda precisa de espaço para a CSR
    v, linhas, colunas = np.concatenate(valores), np.concatenate(linhas), np.concatenate(colunas)
    valores.clear()
    K = sp.coo_matrix((v, (linhas, colunas)), shape=(6 * n, 6 * n))
    del v, linhas, colunas
    K = K.tocsr()
    return mola, acop, K


def _somar_cargas_nodais(p: Problema, F) -> None:
    for no, f in p.cargas.items():
        F[6 * no:6 * no + 6] += f


def _inativos(p: Problema, n: int):
    preso = np.zeros(6 * n, dtype=bool)
    for no, r in p.restricoes.items():
        preso[6 * no:6 * no + 6] |= np.asarray(r, dtype=bool)
    inativo = np.zeros(6 * n, dtype=bool)
    for no, ativos in p.gl_ativos.items():
        inativo[6 * no:6 * no + 6] = ~np.asarray(ativos, dtype=bool)
    return preso, inativo


def _conferir_cargas(inativo, F) -> None:
    # ADR-0009, seção C: nada do problema é ignorado em silêncio
    if np.any(inativo & (F != 0.0)):
        raise ValueError("carga ou carga distribuída em grau de liberdade inativo")


def _reducao(p: Problema, n: int, K, F, mola, acop):
    """Apoios, GL inativos e ligações: a rigidez reduzida e os GL livres, com as conferências do problema."""
    preso, inativo = _inativos(p, n)
    _conferir_cargas(inativo, F)
    com_acop = np.zeros(6 * n, dtype=bool)
    for a, b, _k in acop:
        com_acop[[a, b]] = True
    if np.any((preso | inativo) & ((mola != 0.0) | com_acop)):
        raise ValueError("mola em grau de liberdade preso ou inativo")
    T, ind = _transformacao(p, n, inativo)
    if np.any(preso[~np.isin(np.arange(6 * n), ind)]):
        raise ValueError("apoio em grau de liberdade escravo de uma ligação rígida")
    Kr = (T.T @ K @ T).tocsr()
    livre = ~(preso[ind] | inativo[ind])
    return preso, inativo, T, ind, Kr, livre


def deslocamentos_varios(problemas, metodo: str = "auto") -> list:
    """RR.15: os deslocamentos globais (vetor 6n) de problemas que só diferem nas cargas NODAIS (mesmos nós,
    elementos, cascas, apoios, molas e ligações; quem chama garante), com a rigidez montada e reduzida uma vez. Cada
    vetor é o `u` do `resolver` do mesmo problema, conta por conta (mesma montagem, mesmo fator, mesma solução)."""
    if not problemas:
        return []
    if metodo not in METODOS:
        raise ValueError(f"método de solução desconhecido: {metodo!r} (use {', '.join(METODOS)})")
    p0 = problemas[0]
    n, _dados, _cascas, F0, mola, acop, K = _rigidez(p0)
    positiva = any(el.n_geo < 0.0 for el in p0.elementos)
    reduzido = None
    saidas = []
    for p in problemas:
        F = F0.copy()
        _somar_cargas_nodais(p, F)
        if reduzido is None:
            reduzido = _reducao(p0, n, K, F, mola, acop)
            preso, inativo, T, ind, Kr, livre = reduzido
            kl = Kr[livre][:, livre].tocsr() if livre.any() else None
        else:
            _conferir_cargas(inativo, F)
        Fr = T.T @ F
        ur = np.zeros(len(ind))
        if kl is not None:
            try:
                ur[livre], _usado = _resolver_sistema(kl, Fr[livre], metodo, positiva)
            except Mecanismo as erro:
                if not erro.gls:
                    erro.gls = tuple(int(ind[np.flatnonzero(livre)[k]]) for k in gls_sem_rigidez(kl))
                raise
        saidas.append(T @ ur)
    return saidas


def dados_dos_elementos(p: Problema) -> list:
    """Os `_Dados` de cada elemento do problema, na ordem. PG.80 (24/12/2026): os que não estão na memória saem em lote
    (a rigidez dos comuns e as cargas uniformes); os outros, um a um, como `_dados_do_elemento`."""
    nos = p.nos
    chaves = [_chave_do_elemento(el, nos) for el in p.elementos]
    dados = [_MEMORIA_ELEMENTOS.get(c) for c in chaves]
    novos: dict = {}                                    # chave → o primeiro elemento com ela
    for k, (c, d) in enumerate(zip(chaves, dados)):
        if d is None:
            novos.setdefault(c, k)
    if len(novos) < LOTE_MINIMO:
        return [d if d is not None else _dados_do_elemento(el, nos) for el, d in zip(p.elementos, dados)]
    els = {c: p.elementos[k] for c, k in novos.items()}
    da_rigidez = {c: _chave_da_rigidez(el, nos) for c, el in els.items()}
    rigidez = {cr: _MEMORIA_RIGIDEZ.get(cr) for cr in da_rigidez.values()}
    fazer = {da_rigidez[c]: el for c, el in els.items() if rigidez[da_rigidez[c]] is None and not _especial(el)}
    for cr, rg in zip(fazer, _rigidez_em_lote(list(fazer.values()), nos)):
        rigidez[cr] = rg
        _guardar(_MEMORIA_RIGIDEZ, _limite(MEMORIA_RIGIDEZ_MAX), cr, rg)
    feitos, uniformes = {}, []
    for c, el in els.items():
        rg = rigidez[da_rigidez[c]]
        if rg is None:
            rg = _rigidez_do_elemento(el, nos, da_rigidez[c])
        if (len(rg.c) or el.pontuais or any(el.engaste) or el.engaste_j is not None or el.imposta is not None):
            feitos[c] = _Dados(el, nos, rg)
        else:
            uniformes.append((c, el, rg))
    for (c, _el, _rg), d in zip(uniformes, _cargas_em_lote([u[1] for u in uniformes], [u[2] for u in uniformes])):
        feitos[c] = d
    for c in novos:
        _guardar(_MEMORIA_ELEMENTOS, MEMORIA_ELEMENTOS_MAX, c, feitos[c])
    return [d if d is not None else feitos[c] for c, d in zip(chaves, dados)]


def resolver(p: Problema, metodo: str = "auto", dados: list | None = None) -> Resultado:
    """`dados`: os de `dados_dos_elementos(p)`, quando quem chama já os tem (FL.1); o resultado é o mesmo."""
    return resolver_parcial(p, metodo, dados).resultado()


class Resolvido:
    """RR.33 (16/12/2026): o `resolver` antes de ler os nós: os esforços e deslocamentos locais por elemento já
    feitos (a grelha não linear só lê os esforços nas iterações que não são a última) e o resto (`resultado()`) feito
    só quando pedido, com as mesmas contas."""

    def __init__(self, n, u, reacoes, esforcos, locais, metodo, cascas) -> None:
        self.n, self.u, self.reacoes, self.esforcos, self.locais = n, u, reacoes, esforcos, locais
        self.metodo, self._cascas = metodo, cascas

    def resultado(self) -> Resultado:
        n, u, reacoes = self.n, self.u, self.reacoes
        esforcos = self.esforcos
        return Resultado([tuple(u[6 * k:6 * k + 6]) for k in range(n)],
                         [tuple(reacoes[6 * k:6 * k + 6]) for k in range(n)],
                         list(esforcos) if isinstance(esforcos, Esforcos) else esforcos,
                         _locais_prontos(self.locais), self.metodo,
                         [c.esforcos(c.t @ u[c.gl]) for c in self._cascas])


def solucao(kl, Kr, Fr, T, ind, livre, preso, inativo, mola, acop, metodo: str, positiva: bool) -> tuple:
    """(deslocamentos globais, reações, método usado) do sistema já montado e reduzido (`_reducao`; `kl` = os GL livres
    de `Kr`, None sem nenhum). PG.60: a parte do `resolver` que os casos do mesmo modelo repetem (`casos`)."""
    ur = np.zeros(len(ind))
    usado = metodo
    if kl is not None:
        try:
            ur[livre], usado = _resolver_sistema(kl, Fr[livre], metodo, positiva)
        except Mecanismo as erro:             # K.2e4: onde está o mecanismo, nos GL do problema
            if not erro.gls:
                erro.gls = tuple(int(ind[np.flatnonzero(livre)[k]]) for k in gls_sem_rigidez(kl))
            raise
    u = T @ ur
    reacoes = np.zeros(len(preso))
    no_apoio = preso[ind] & ~inativo[ind]          # GL inativo fica preso, sem reação (contrato do Problema)
    reacoes[ind[no_apoio]] = (Kr @ ur - Fr)[no_apoio]
    com_mola = (mola != 0.0) & ~preso & ~inativo
    reacoes[com_mola] = -(mola * u)[com_mola]     # molas: a força que a mola faz é −k·u
    for a, b, k in acop:                          # termos acoplados: −k·u do outro GL
        reacoes[a] -= k * u[b]
        reacoes[b] -= k * u[a]
    return u, reacoes, usado


def resolver_parcial(p: Problema, metodo: str = "auto", dados: list | None = None,
                     guardada: MontagemGuardada | None = None) -> Resolvido:
    """O `resolver` sem ler os nós (`Resolvido`; `resultado()` dá o `Resultado` do `resolver`, o mesmo).
    `guardada` (RR.34): a `MontagemGuardada` de quem resolve o mesmo problema várias vezes; o resultado é o mesmo."""
    if metodo not in METODOS:
        raise ValueError(f"método de solução desconhecido: {metodo!r} (use {', '.join(METODOS)})")
    n, dados, cascas, F, mola, acop, preso, inativo, T, ind, Kr, Fr, livre = _montar(p, dados, guardada)
    kl = None
    if livre.any():
        kl = guardada.kl if guardada is not None else Kr[livre][:, livre].tocsr()
    u, reacoes, usado = solucao(kl, Kr, Fr, T, ind, livre, preso, inativo, mola, acop, metodo,
                                any(el.n_geo < 0.0 for el in p.elementos))
    esforcos, locais = _esforcos_dos_elementos(dados, u)
    return Resolvido(n, u, reacoes, esforcos, locais, usado, cascas)


def _esforcos_dos_elementos(dados: list, u: np.ndarray) -> tuple[list, list]:
    """(esforços, deslocamentos locais) de cada elemento, tuplas de 12, na ordem de `dados`: `d.k @ ul − d.f` com
    `ul = d.locais(u[d.gl])`.

    RR.32 (16/12/2026, flechas do processamento global: a grelha não linear recupera os 16 mil elementos da 06-LAZER da
    OBRA-7 em cada iteração): os elementos sem GL liberado (`ul = t @ u_nós`, a grande maioria) vão em lote, com o
    `np.matmul` das pilhas de matrizes, que faz para cada elemento o mesmo produto matriz × vetor do `@` de um elemento
    (a mesma rotina do BLAS, os mesmos bits; conferido no teste da RR.32); os com liberação seguem um a um."""
    esforcos: list = [None] * len(dados)
    locais: list = [None] * len(dados)
    lote = []
    for k, d in enumerate(dados):
        if len(d.c):
            ul = d.locais(u[d.gl])
            locais[k] = tuple(ul)
            esforcos[k] = tuple(d.k @ ul - d.f)
        else:
            lote.append(k)
    if len(lote) > LOTE_GRANDE:
        # PG.57: no pórtico de um edifício grande as pilhas de todos os elementos ocupam ~2,6 KB cada (e as duas últimas
        # ficavam guardadas): em partes, sem guardar; o produto de cada elemento é o mesmo
        es, ul = np.empty((len(lote), 12)), np.empty((len(lote), 12))
        for a in range(0, len(lote), LOTE_GRANDE):
            ds = [dados[k] for k in lote[a:a + LOTE_GRANDE]]
            u_nos = u[np.array([d.gl for d in ds])]
            ul[a:a + len(ds)] = np.matmul(np.stack([d.t for d in ds]), u_nos[:, :, None])[:, :, 0]
            es[a:a + len(ds)] = np.matmul(np.stack([d.k for d in ds]), ul[a:a + len(ds), :, None])[:, :, 0] \
                - np.stack([d.f for d in ds])
        return Esforcos(esforcos, lote, es), (locais, lote, ul)
    if lote:
        t, kl, f, gl = _pilhas(dados, lote)
        u_nos = u[gl]
        ul = np.matmul(t, u_nos[:, :, None])[:, :, 0]
        es = np.matmul(kl, ul[:, :, None])[:, :, 0] - f
        # RR.36 (16/12/2026): os deslocamentos locais do lote viram tuplas só quando lidos (`_locais_prontos`); a
        # grelha não linear só os lê na iteração que fecha a etapa. RR.37: os esforços também (`Esforcos`): as
        # iterações leem só a ponta i das barras fissuráveis, direto da pilha
        return Esforcos(esforcos, lote, es), (locais, lote, ul)
    return esforcos, locais


class Esforcos:
    """RR.37 (16/12/2026, flechas do processamento global): os esforços por elemento de `_esforcos_dos_elementos`
    com os do lote ainda na pilha `es` (uma linha por elemento de `lote`): o elemento k é a tupla `tuple(es[linha])`
    (a mesma do laço), feita só quando lida; `componente` lê uma componente de vários elementos direto da pilha, com os
    mesmos números. `list(...)` dá a lista de tuplas de antes."""

    __slots__ = ("_lista", "_linha", "_es", "_fixos")

    def __init__(self, lista: list, lote: list, es: np.ndarray) -> None:
        self._lista, self._es = lista, es
        self._linha = np.full(len(lista), -1, dtype=np.intp)
        self._linha[lote] = np.arange(len(lote))
        self._fixos = self._linha < 0                     # fora do lote (já tuplas) ou trocados (`__setitem__`)

    def __len__(self) -> int:
        return len(self._lista)

    def __getitem__(self, k: int) -> tuple:
        v = self._lista[k]
        if v is None:
            v = self._lista[k] = tuple(self._es[self._linha[k]])
        return v

    def __iter__(self):
        return (self[k] for k in range(len(self._lista)))

    def __setitem__(self, k: int, valor: tuple) -> None:
        self._lista[k] = valor
        self._fixos[k] = True

    def __repr__(self) -> str:
        return repr(list(self))

    def componente(self, ks: np.ndarray, j: int) -> np.ndarray:
        """A componente j dos esforços dos elementos `ks` (os mesmos float64 de `self[k][j]`)."""
        saida = self._es[np.maximum(self._linha[ks], 0), j]
        for i in np.flatnonzero(self._fixos[ks]).tolist():
            saida[i] = self._lista[ks[i]][j]
        return saida


def _locais_prontos(locais) -> list:
    """A lista dos deslocamentos locais de `_esforcos_dos_elementos`, com as tuplas do lote feitas (as mesmas de
    `tuple(ul[i])`)."""
    if isinstance(locais, tuple):
        lista, lote, ul = locais
        for k, a in zip(lote, ul):
            lista[k] = tuple(a)
        return lista
    return locais


_PILHAS = threading.local()
LOTE_GRANDE = 30000              # elementos: acima da maior grelha não linear, que reaproveita as pilhas (RR.32)


def _pilhas(dados: list, lote: list) -> tuple:
    """As pilhas (t, k, f, GL) dos elementos `lote` de `dados`. RR.32: a grelha não linear chama o `resolver` com quase
    os mesmos `_Dados` a cada iteração (só os das barras com o fator mudado são outros; com momento imposto, AT.2c,
    alternam a 1.ª e a 2.ª passada, que diferem nas pontas rotuladas): as duas últimas pilhas de cada linha ficam
    guardadas e só as linhas dos `_Dados` trocados se copiam de novo (os mesmos valores do `np.stack`)."""
    guardadas = _PILHAS.__dict__.setdefault("ultimas", [])
    for pos, (lote_g, objs, t, kl, f, gl) in enumerate(guardadas):
        if lote_g != lote:
            continue
        trocar = [i for i, k in enumerate(lote) if dados[k] is not objs[i]]
        if len(trocar) > len(lote) // 2:
            break
        # as pilhas só vivem dentro de `_esforcos_dos_elementos` (nada as guarda): trocam no lugar
        for i in trocar:
            d, antigo = dados[lote[i]], objs[i]
            kl[i] = d.k
            # RR.40: o elemento trocado só na rigidez (`dados_trocando_rigidez`) tem os mesmos t, f e GL (os mesmos
            # objetos): só a linha da rigidez se copia
            if d.t is not antigo.t:
                t[i] = d.t
            if d.f is not antigo.f:
                f[i] = d.f
            if d.gl is not antigo.gl:
                gl[i] = d.gl
            objs[i] = d
        guardadas.append(guardadas.pop(pos))
        return t, kl, f, gl
    objs = [dados[k] for k in lote]
    pilhas = (np.stack([d.t for d in objs]), np.stack([d.k for d in objs]), np.stack([d.f for d in objs]),
              np.array([d.gl for d in objs]))
    guardadas[:] = [g for g in guardadas if g[0] != lote][-1:] + [(lote, objs) + pilhas]
    return pilhas


def modos(p: Problema, n_modos: int, denso_ate: int = LIMITE_MODOS, concentrada: bool = False) -> Modos:
    """S.10: os `n_modos` modos de menor frequência (ver o cabeçalho), com a massa das cargas do problema. Resolve
    M·φ = μ·K·φ (μ = 1/ω²; K positiva definida depois dos apoios, M só semidefinida porque rotações não têm massa):
    `scipy.linalg.eigh` denso até `denso_ate` GL livres, `scipy.sparse.linalg.eigsh` acima. Os modos de GL sem massa
    (μ = 0) ficam de fora, então podem vir menos modos que os pedidos. `Mecanismo` com estrutura hipostática.

    `concentrada` (DIN.1, modos do edifício): a massa fica nos nós, igual nas três translações, tirada da carga nodal
    equivalente −Fz/g com o sinal (`massas_nodais`). A reação da grelha que alivia um nó desconta, em vez de somar em módulo,
    e as cascas e os superelementos entram pela carga deles."""
    if p.cascas and not concentrada:
        raise ValueError("análise modal ainda sem massa de casca (S.10)")
    if n_modos < 1:
        raise ValueError("peça ao menos um modo")
    n, dados, _cascas, F, _mola, _acop, _preso, _inativo, T, ind, Kr, _Fr, livre = _montar(p)
    linhas, colunas, valores = [], [], []
    massa, massas = 0.0, None
    if concentrada:
        massas = massas_nodais(F)
        massa = float(massas.sum())
        linhas.append((6 * np.arange(n)[:, None] + np.arange(3)).ravel())
        colunas.append(linhas[0])
        valores.append(np.repeat(massas, 3))
    for el, d in () if concentrada else zip(p.elementos, dados):
        mg = d.t.T @ massa_local(el, d) @ d.t
        linhas.append(np.repeat(d.gl, 12))
        colunas.append(np.tile(d.gl, 12))
        valores.append(mg.ravel())
        massa += abs(float(el.q[2])) / G_PADRAO * d.L
        massa += sum(abs(float(f[2])) / G_PADRAO for _a, f, _m in el.pontuais)
    for no, f in () if concentrada else p.cargas.items():
        mn = abs(float(f[2])) / G_PADRAO
        if mn:
            idx = np.arange(6 * no, 6 * no + 3)
            linhas.append(idx)
            colunas.append(idx)
            valores.append(np.full(3, mn))
            massa += mn
    M = sp.coo_matrix((np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))),
                      shape=(6 * n, 6 * n)).tocsr()
    Mr = (T.T @ M @ T).tocsr()
    if not livre.any() or (concentrada and massa <= 0.0):
        return Modos((), [], massa, "denso", massas)
    kl = Kr[livre][:, livre].tocsr()
    ml = Mr[livre][:, livre].tocsr()
    try:
        _resolver_sistema(kl, np.zeros(kl.shape[0]), "auto")          # acusa o mecanismo como o `resolver`
    except Mecanismo as erro:
        if not erro.gls:
            erro.gls = tuple(int(ind[np.flatnonzero(livre)[k]]) for k in gls_sem_rigidez(kl))
        raise
    nl = kl.shape[0]
    k = min(n_modos, nl)
    if nl <= denso_ate or k >= nl - 1:
        mu, v = sla.eigh(ml.toarray(), kl.toarray())
        mu, v, metodo = mu[::-1][:k], v[:, ::-1][:, :k], "denso"
    else:
        mu, v = spl.eigsh(ml, k=k, M=kl, which="LA")
        ordem = np.argsort(mu)[::-1]
        mu, v, metodo = mu[ordem], v[:, ordem], "esparso"
    topo = float(mu[0]) if len(mu) else 0.0
    usar = [j for j in range(len(mu)) if mu[j] > MASSA_RELATIVA * topo and mu[j] > 0.0]
    freqs, formas = [], []
    for j in usar:
        w = 1.0 / math.sqrt(float(mu[j]))
        phi = v[:, j] / math.sqrt(float(v[:, j] @ (ml @ v[:, j])))         # φᵀ·M·φ = 1
        ur = np.zeros(len(ind))
        ur[livre] = phi
        freqs.append(w / (2 * math.pi))
        formas.append(T @ ur)
    return Modos(tuple(freqs), formas, massa, metodo, massas)


def massas_nodais(F: np.ndarray) -> np.ndarray:
    """Massa de cada nó (t) da carga vertical equivalente (kN, para baixo): −Fz/g. O nó que fica para cima não tem massa
    negativa: vale zero e os outros descem na mesma proporção, para o total continuar o peso sobre g."""
    m = -np.asarray(F, float).reshape(-1, 6)[:, 2] / G_PADRAO
    positiva = np.maximum(m, 0.0)
    total = positiva.sum()
    return positiva * (max(float(m.sum()), 0.0) / total) if total > 0.0 else positiva


def _transformacao(p: Problema, n: int, inativo: np.ndarray):
    """T (6n × m) e os GL independentes: cada GL escravo ativo vira combinação dos GL do mestre; mestre que é escravo
    de outra ligação se resolve por substituição. GL escravo de duas ligações ou ciclo: ValueError."""
    expr: dict[int, list[tuple[int, float]]] = {}
    for lg in p.ligacoes:
        d = np.asarray(p.nos[lg.escravo], float) - np.asarray(p.nos[lg.mestre], float)
        c = np.eye(6)
        c[0:3, 3:6] = -_antissimetrica(d)          # u_e = u_m + θ_m × d = u_m − S(d)·θ_m
        usa = np.asarray(lg.gl, dtype=bool)
        for k in np.flatnonzero(usa):
            s = 6 * lg.escravo + k
            termos = [(6 * lg.mestre + j, c[k, j]) for j in np.flatnonzero(usa) if c[k, j] != 0.0]
            # GL ativo ligado a GL inativo: a restrição ou a carga sumiria em silêncio (ADR-0009, seção C)
            if any(inativo[m] != inativo[s] for m, _c in termos):
                raise ValueError("ligação rígida entre grau de liberdade ativo e inativo")
            if inativo[s]:
                continue
            if s in expr:
                raise ValueError("grau de liberdade escravo de duas ligações rígidas")
            expr[s] = termos
    resolvido: dict[int, dict[int, float]] = {}

    def resolver_gl(s: int, caminho: frozenset) -> dict[int, float]:
        if s not in expr:
            return {s: 1.0}
        if s in resolvido:
            return resolvido[s]
        if s in caminho:
            raise ValueError("ligações rígidas em ciclo")
        soma: dict[int, float] = {}
        for j, cj in expr[s]:
            for i, ci in resolver_gl(j, caminho | {s}).items():
                soma[i] = soma.get(i, 0.0) + cj * ci
        resolvido[s] = soma
        return soma

    ind = np.array([g for g in range(6 * n) if g not in expr], dtype=int)
    coluna = {g: k for k, g in enumerate(ind)}
    linhas, colunas, valores = list(ind), list(range(len(ind))), [1.0] * len(ind)
    for s in expr:
        for i, c in resolver_gl(s, frozenset()).items():
            linhas.append(s)
            colunas.append(coluna[i])
            valores.append(c)
    T = sp.coo_matrix((valores, (linhas, colunas)), shape=(6 * n, len(ind))).tocsr()
    return T, ind


def gls_sem_rigidez(kl) -> tuple[int, ...]:
    """K.2e4: GL (índices de `kl`) que participam do mecanismo. Diagonal nula ou não finita: esses GL. Senão, os modos
    de energia nula da matriz escalada pela diagonal, D^(−1/2)·K·D^(−1/2) (escala de Jacobi, para misturar translação e
    rotação sem depender das unidades): autovalores até PIVO_RELATIVO vezes o maior (o mesmo limite dos pivôs); sem
    nenhum assim (mecanismo acusado pelo resíduo), o modo do menor autovalor. Em cada modo, os GL com componente de
    pelo menos PARTICIPACAO do maior. Acima de LIMITE_MODOS GL, vazio (sem localização). A localização pode ser
    parcial: com diagonal nula, só esses GL (outro mecanismo ao mesmo tempo aparece depois de corrigir este); GL de nó
    escravo de ligação rígida aparece no mestre (o escravo é eliminado na transformação)."""
    diag = kl.diagonal()
    ruins = np.flatnonzero(~np.isfinite(diag) | (diag <= 0.0))
    if ruins.size:
        return tuple(int(k) for k in ruins)
    if kl.shape[0] > LIMITE_MODOS:
        return ()
    d = 1.0 / np.sqrt(diag)
    s = kl.toarray() * d[:, None] * d[None, :]
    if not np.all(np.isfinite(s)):
        return ()
    w, v = np.linalg.eigh((s + s.T) / 2)
    nulos = np.flatnonzero(w <= PIVO_RELATIVO * max(abs(w[-1]), 1e-300))
    if not nulos.size:
        nulos = np.array([0])
    gls: set[int] = set()
    for m in nulos:
        modo = np.abs(v[:, m])
        gls.update(int(k) for k in np.flatnonzero(modo >= PARTICIPACAO * modo.max()))
    return tuple(sorted(gls))


# A1 (revisão do código, 10/12/2026): os casos de carga do mesmo conjunto têm a mesma matriz de rigidez; a fatoração
# fica guardada pela matriz exata (os bytes dos valores e dos índices, resumidos em BLAKE2b de 256 bits) e cada caso só
# faz a substituição. A fatoração é determinística: a mesma matriz dá o mesmo fator e a mesma solução, bit a bit.
# Só a matriz que passou nas conferências (pivôs, positiva) entra; o mecanismo não se guarda (refaz e sobe de novo).
_MEMORIA_FATORES: dict = {}
MEMORIA_FATORES_MAX = 2          # os casos de um conjunto vêm em sequência; 2 cobre a troca entre dois conjuntos
_TRAVA_FATORES = threading.Lock()
# GL a partir dos quais só um fator fica na memória (PG.57): no pórtico da OBRA-7 (645 mil GL) cada um ocupa ~1 GB, e
# os casos vêm agrupados pelo conjunto de rigidez (refazer um custa ~6 s)
FATOR_GRANDE = 200000


def esquecer_fatores() -> None:
    """PG.57: solta as fatorações guardadas, entre dois modelos com rigidez diferente (pórtico, enrijecido, VTN), em que
    a do anterior não serve mais. Só memória."""
    with _TRAVA_FATORES:
        _MEMORIA_FATORES.clear()


def _chave_fator(kl, metodo: str, positiva: bool) -> tuple:
    h = hashlib.blake2b(digest_size=32)
    for arr in (kl.data, kl.indices, kl.indptr):
        h.update(np.ascontiguousarray(arr).tobytes())
    return metodo, bool(positiva), kl.shape, str(kl.data.dtype), h.digest()


def _resolver_sistema(kl, f, metodo: str, positiva: bool = False):
    """`positiva` (S.11e, P-Δ com rigidez geométrica): exige também os pivôs da LU positivos. Com pivô na diagonal e a
    matriz simétrica, o número de pivôs negativos é o de autovalores negativos (lei da inércia de Sylvester): K + KG
    indefinida = instabilidade na 2ª ordem. O Cholesky em banda já recusa a matriz não positiva definida."""
    kl = kl.tocsr()
    chave = _chave_fator(kl, metodo, positiva)
    with _TRAVA_FATORES:
        fator = _MEMORIA_FATORES.get(chave)
    if fator is None:
        if kl.shape[0] >= FATOR_GRANDE:         # PG.57: só um fator grande por vez, e o velho sai antes do novo
            esquecer_fatores()
        fator = _fatorar(kl, metodo, positiva)
        with _TRAVA_FATORES:
            while len(_MEMORIA_FATORES) >= MEMORIA_FATORES_MAX:
                _MEMORIA_FATORES.pop(next(iter(_MEMORIA_FATORES)))
            _MEMORIA_FATORES[chave] = fator

    def substituir(b):
        if fator[0] == "superlu":
            return fator[1].solve(b)
        _tipo, cho, perm = fator
        y = sla.cho_solve_banded((cho, False), b[perm], check_finite=False)
        saida = np.empty_like(y)
        saida[perm] = y
        return saida

    x = substituir(f)
    try:
        _conferir(kl, x, f)
    except ResiduoAlto:
        x = _refinar(kl, x, f, substituir)          # D-2606
    return x, fator[0]


def _fatorar(kl, metodo: str, positiva: bool) -> tuple:
    """("banda", fator de Cholesky em banda, permutação RCM) ou ("superlu", LU), com as conferências da matriz."""
    if not np.all(np.isfinite(kl.data)):
        raise Mecanismo("rigidez não finita")
    diag = kl.diagonal()
    if np.any(diag <= 0.0):
        raise Mecanismo("grau de liberdade sem rigidez (estrutura hipostática ou parte solta)")
    if metodo in ("auto", "banda"):
        perm = reverse_cuthill_mckee(kl, symmetric_mode=True)
        kp = kl[perm][:, perm].tocoo()
        meia_banda = int(np.max(np.abs(kp.row - kp.col))) if kp.nnz else 0
        if metodo == "banda" or (meia_banda <= BANDA_LARGA and kl.shape[0] * (meia_banda + 1) * 8 <= MEMORIA_BANDA):
            sup = kp.row <= kp.col
            ab = np.zeros((meia_banda + 1, kl.shape[0]))
            ab[meia_banda + kp.row[sup] - kp.col[sup], kp.col[sup]] = kp.data[sup]
            try:
                fator = sla.cholesky_banded(ab, lower=False, check_finite=False)
            except sla.LinAlgError as erro:
                raise Mecanismo("matriz de rigidez não positiva definida (mecanismo)") from erro
            _conferir_pivos(fator[meia_banda] ** 2, diag[perm])
            fator.setflags(write=False)
            return "banda", fator, perm
    lu = _lu_simetrica(kl)
    pivos = pivos_da_lu(lu)
    if positiva and np.any(pivos <= 0.0):
        raise Mecanismo("matriz de rigidez com a geométrica não positiva definida (instabilidade na 2ª ordem)")
    _conferir_pivos(pivos, diag[np.argsort(lu.perm_c)])
    return "superlu", lu


def _lu_simetrica(kl):
    """SuperLU com pivô na diagonal (matriz simétrica positiva definida: sem troca de linhas), para que U_kk seja o
    pivô simétrico da coluna original argsort(perm_c)[k] (Pr·A·Pc = L·U, documentação da scipy)."""
    try:
        return spl.splu(kl.tocsc(), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0,
                        options={"SymmetricMode": True})
    except RuntimeError as erro:
        raise Mecanismo("matriz de rigidez singular (mecanismo)") from erro


def pivos_da_lu(lu) -> np.ndarray:
    """A diagonal de U. PG.67 (24/12/2026): `lu.U` copia L e U inteiras em duas matrizes esparsas que a `SuperLU` guarda
    enquanto viver (pórtico da OBRA-7: 0,5 GB a mais por fator, sem uso: a `solve` lê os fatores dela). As duas se
    esvaziam aqui; `lu.L` e `lu.U` deste fator não se leem mais."""
    pivos = lu.U.diagonal()
    for m in (lu.L, lu.U):
        m.data, m.indices, m.indptr = np.empty(0), np.empty(0, dtype=np.int32), np.zeros(m.shape[1] + 1, dtype=np.int32)
    return pivos


def _conferir_pivos(pivo, diag_original) -> None:
    """Mecanismo escondido por arredondamento: a rotação dos eixos mistura GL e a diagonal sai positiva mesmo com K
    singular. O pivô do fator (o quadrado do pivô de Cholesky; o pivô de U na LU) dividido pela diagonal original da
    mesma linha mede quanto da rigidez daquele GL sobra depois de tirar a dos outros; abaixo de PIVO_RELATIVO o GL não
    tem rigidez própria (hipótese do S.2a, registrada no PROGRESSO). Limite: a razão legítima cai na proporção do
    contraste de rigidez entre barras ligadas ao mesmo nó; acima de cerca de 10⁸ de contraste dá falso mecanismo
    (o offset é cinemático e não usa barra de penalidade; conferir de novo com o elo rígido do S.2b)."""
    razao = np.abs(pivo) / np.abs(diag_original)
    if np.any(~np.isfinite(razao)) or np.min(razao) < PIVO_RELATIVO:
        raise Mecanismo("pivô quase nulo na fatoração: grau de liberdade sem rigidez (mecanismo)")


class ResiduoAlto(Mecanismo):
    """O resíduo escalado passou de RESIDUO_RELATIVO (`_conferir`)."""


def _residuo_exato(kl, x, dx, f):
    """f − K·(x + dx) por linha, com o produto K·x sem arredondamento (separação de Dekker: a·b = p + e exatos) e a soma da
    linha arredondada uma vez só (`math.fsum`). Não usa `longdouble`, que no Windows tem as mesmas casas do `float`."""
    a, b = kl.data, x[kl.indices]
    p = a * b
    ca, cb = 134217729.0 * a, 134217729.0 * b                    # 2^27 + 1
    a1, b1 = ca - (ca - a), cb - (cb - b)
    a2, b2 = a - a1, b - b1
    e = ((a1 * b1 - p) + a1 * b2 + a2 * b1) + a2 * b2
    q = a * dx[kl.indices]
    p, e, q, ini = (-p).tolist(), (-e).tolist(), (-q).tolist(), kl.indptr.tolist()
    return np.array([math.fsum([fi, *p[i:j], *e[i:j], *q[i:j]]) for fi, i, j in zip(f.tolist(), ini, ini[1:])])


def _refinar(kl, x, f, substituir):
    """D-2606: resíduo acima do limite só pelo arredondamento da solução. Com barras muito rígidas, meia unidade da última
    casa de x já dá um resíduo de ε·K·x maior que 1e-6 da carga, mesmo com a solução certa. Refinamento iterativo com o mesmo
    fator (Higham, Accuracy and Stability of Numerical Algorithms, 2ª ed., cap. 12): a solução fica em duas partes, x + dx,
    e o resíduo é o exato delas. A medida e o limite são os da D-1443; se não fecha em PASSOS_REFINO, é o mecanismo de antes."""
    s = 1.0 / np.sqrt(np.abs(kl.diagonal()))
    escala = max(np.linalg.norm(s * f), 1e-300)
    dx = np.zeros_like(x)
    r = _residuo_exato(kl, x, dx, f)
    for _ in range(PASSOS_REFINO):
        dx = dx + substituir(r)
        novo = x + dx
        dx, x = dx - (novo - x), novo                             # |dx| < |x|: a sobra da soma é exata
        r = _residuo_exato(kl, x, dx, f)
        if np.all(np.isfinite(x)) and np.linalg.norm(s * r) <= RESIDUO_RELATIVO * escala:
            return x
    raise ResiduoAlto("resíduo alto: sistema quase singular (mecanismo)")


def _conferir(kl, x, f) -> None:
    """Resíduo relativo: solução sem sentido vira mecanismo, nunca resultado.

    D-1443 (10/12/2026, decisão do Eng. Rodrigo, cartão «resíduo escalado»): o resíduo é medido escalado pela diagonal,
    ‖D^-½·(K·x − f)‖ / ‖D^-½·f‖ com D = diag(K). No pórtico da OBRA-4 a diagonal vai de 3,6 a 1e12: o resíduo bruto era
    dominado pelos GL rígidos (arredondamento de ε·‖K‖·‖x‖) e ficava entre 3e-7 e 9,5e-7, passando ou falhando no limite
    de 1e-6 conforme a máquina; o escalado dá 1e-9. O mecanismo verdadeiro continua pego pelo pivô (`_conferir_pivos`)
    e pela solução não finita."""
    if not np.all(np.isfinite(x)):
        raise Mecanismo("solução não finita (mecanismo)")
    d = np.abs(kl.diagonal())
    s = np.zeros_like(d)
    np.divide(1.0, np.sqrt(d), out=s, where=d > 0.0)
    escala = max(np.linalg.norm(s * f), 1e-300)
    if np.linalg.norm(s * (kl @ x - f)) > RESIDUO_RELATIVO * escala:
        raise ResiduoAlto("resíduo alto: sistema quase singular (mecanismo)")
