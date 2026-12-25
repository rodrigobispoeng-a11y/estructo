"""K.9d3: armaduras das escadas especiais (`analise`), pela NBR 6118:2023. Sem Qt. Hipóteses na D-2726.

Escadas em laje (Helicoidal, Em L, Em U), com largura b ≥ 5·h:
- combinações: ELU γg·G + 1,4·(qualquer conjunto das partes da acidental), γg = 1,4 ou 1,0 (NBR 8681, 5.1.3.1; NBR 6118, 11.7.1);
  ELS frequente (ψ1, fissuras) e quase permanente (ψ2, flecha);
- totais das seções dos lances: flexão composta oblíqua (N, M ± |T|/2, M lateral) com as barras reais
  (`concreto.secao.elu`). A metade da torção de uma laje vem do momento volvente (T/2b por metro) e entra na flexão pelas
  regras de Wood e Armer; a outra metade é o cortante junto das bordas;
- por metro, nas duas direções e nas duas faces, em faixas de projeto de largura 2·h: m* = ± m + |m12| e n* = n + |n12| (Wood e
  Armer), flexo-tração com a compressão desprezada (`piscinas.dimensionamento.as_flexo_tracao`). A faixa tira o pico do
  canto, que cresce sem limite com a malha: 2·h é o menor valor de Pacoste, Plos e Johansson (KTH, 2012, seção 4.2);
- a malha uniforme de cada direção atende às faixas do miolo; junto das bordas, barras a mais nos 2·h da borda;
- malha de h/2 (até 2.500 elementos): com a da tela, de 15 cm, as faixas dos cantos saem até 13 % menores;
- cortante sem estribos (19.4.1), à distância d das ligações (seção crítica de Pacoste e outros, 3.2), nas mesmas faixas, com o desconto da tração média da seção (NSd/Ac); fissuras (17.3.3.2);
- armadura de cima dos lances (D-2728): com `passo` 2, uma barra sim, outra não corre o lance inteiro; as outras e as barras a mais das
  bordas param onde a malha que corre basta (faixas, seção inteira, cortante e fissuras), mais aℓ = 1,5·d (19.4.1) e ℓb;
- flecha: a elástica da análise × Ecs·Ic/(EI)eq (Branson, 17.3.2.1.1, com a normal) × (1 + αf) (17.3.2.1.2); acima do limite, a rigidez
  equivalente é a de cada trecho (D-3007).

Escadas com viga (Balanço, Viga central): o degrau, balanço de largura p, com γn (13.2.4.1) e a carga de 2,5 kN no canto da
ponta; a viga, com N, M, M lateral, V e T, e os 2,5 kN em cada degrau.

Unidades: m, kN, kN·m; fck e tensões em MPa; armaduras em cm² ou cm²/m; bitolas em mm.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.concreto import ancoragem
from estructo.concreto.secao import elu
from estructo.concreto.secao.geometria import Barra as BarraSecao
from estructo.concreto.secao.geometria import SecaoConcreto
from estructo.concreto.secao.materiais import Aco, Concreto
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import vista as vi
from estructo.fundacoes.muros.motor import dimensionamento as dmu
from estructo.normas import materiais_6118 as mat
from estructo.piscinas import dimensionamento as pdim
from estructo.vigas import cortante as vc
from estructo.vigas import detalhamento as vdet
from estructo.vigas import els
from estructo.vigas import flexao as vf
from estructo.vigas import torcao as vt
from estructo.vigas.parametros import area_barra, rho_min_tabela

GAMA_F = 1.4                     # NBR 6118:2023, 11.7.1
BITOLAS_LONG = (8.0, 10.0, 12.5, 16.0, 20.0)
BITOLAS_TRANSV = (6.3, 8.0, 10.0, 12.5)
BITOLAS_VIGA = (10.0, 12.5, 16.0, 20.0, 25.0)
S_MIN, PASSO = 0.10, 0.025       # m
BORDA_MAX = 4                    # barras a mais por borda e face
S_ESTRIBO_VIGA = 7.0             # cm, o menor espaçamento dos estribos da viga
ELEMENTOS_ALVO = 2500
S_MIN_FINAS = 0.075              # m, com a bitola limitada pela ancoragem (K.9d5)
LOTE_DE_PONTOS = 8               # pontos conferidos entre uma envoltória e a seguinte
S_CORRIDAS = 0.33                # m, entre as barras de cima que correm (20.1, fora dos maiores momentos), e até 2·h
ECONOMIA_MIN = 0.10              # do aço de cima do lance, para valer a pena cortar
ES = 210000.0                    # MPa (8.3.5)


@dataclass(frozen=True)
class Parametros:
    cobrimento: float = 0.025        # m, da laje e dos degraus (Tabela 7.2, CAA II)
    cobrimento_viga: float = 0.030   # m
    fyk: float = 500.0
    psi1: float = 0.6                # Tabela 11.2, locais com concentração de pessoas (como a escada lisa)
    psi2: float = 0.4
    wk_limite: float = 0.3           # mm (Tabela 13.4, CAA II)
    t0: float = 1.0                  # meses, início da carga de longa duração
    limite_flecha: int = 250         # Tabela 13.3
    estribo_viga: float = 6.3
    bitola_max: float = 0.0          # mm, das barras em malha dos lances e do patamar; 0 = sem limite (K.9d5)

    def validar(self) -> None:
        for nome in ("cobrimento", "cobrimento_viga", "fyk", "wk_limite", "t0", "limite_flecha"):
            if not (math.isfinite(getattr(self, nome)) and getattr(self, nome) > 0):
                raise an.ErroEscada(f"{nome}: precisa ser maior que zero")
        if not 0 <= self.psi2 <= self.psi1 <= 1:
            raise an.ErroEscada("ψ1 e ψ2: entre 0 e 1, com ψ2 ≤ ψ1")


@dataclass
class Malha:
    """As barras de uma direção numa face de um trecho."""
    trecho: str
    direcao: int                 # 1: na subida; 2: transversal
    face: str                    # "inferior" ou "superior"
    bitola: float                # mm
    espacamento: float           # m
    as_miolo: float              # cm²/m, necessária nas faixas do miolo
    as_bordas: tuple[float, float]   # cm²/m, nas faixas das duas bordas
    as_minima: float             # cm²/m
    extras: tuple[int, int] = (0, 0)   # barras a mais em cada borda
    bitola_extra: float = 0.0
    wk: float = 0.0              # mm
    passo: int = 1               # entre os cortes corre uma barra a cada `passo`, sem as barras a mais
    corte: tuple[float, float] | None = None   # começo e fim do trecho só com as que correm, em fração do comprimento do lance
    as_corrida: float = 0.0      # cm²/m, a maior necessária entre os cortes

    @property
    def area(self) -> float:
        return area_barra(self.bitola) / self.espacamento

    @property
    def area_corrida(self) -> float:
        """cm²/m entre os cortes."""
        return self.area / self.passo

    def area_em(self, x: float) -> float:
        return self.area_corrida if self.corte and self.corte[0] <= x <= self.corte[1] else self.area

    def area_na_borda(self, k: int, faixa: float) -> float:
        return self.area + (self.extras[k] * area_barra(self.bitola_extra) / faixa if self.extras[k] else 0.0)


@dataclass
class Cortante:
    trecho: str
    direcao: int
    vsd: float                   # kN/m
    vrd1: float

    @property
    def aproveitamento(self) -> float:
        return self.vsd / self.vrd1 if self.vrd1 > 0 else math.inf


@dataclass
class Flecha:
    nome: str
    imediata: float              # m, elástica com a rigidez equivalente
    total: float                 # m, com a fluência
    limite: float
    fator_rigidez: float         # Ecs·Ic/(EI)eq
    alfa_f: float

    @property
    def ok(self) -> bool:
        return self.total <= self.limite + 1e-9


@dataclass
class Degrau:
    gama_n: float
    md: float                    # kN·m, negativo na raiz, no degrau
    vd: float                    # kN
    td: float                    # kN·m, a carga de 2,5 kN no canto da ponta
    as_nec: float                # cm², em cima, no degrau
    n: int
    bitola: float                # barras de cima
    n_inf: int
    bitola_inf: float
    bitola_estribo: float
    espacamento_estribo: float   # m
    vrd1: float
    wk: float


@dataclass
class Viga:
    n_inf: int
    bitola_inf: float
    n_sup: int
    bitola_sup: float
    n_lat: int                   # por face lateral
    bitola_lat: float
    estribos: vt.Estribos
    asl_torcao: float            # cm², total
    aproveitamento: float        # flexão composta oblíqua
    interacao: float             # bielas, 17.7.2.2
    wk: float = 0.0              # mm
    extremos: dict = field(default_factory=dict)


@dataclass
class Resultado:
    escada: an.EscadaEspecial
    parametros: Parametros
    malhas: list[Malha] = field(default_factory=list)
    cortantes: list[Cortante] = field(default_factory=list)
    flechas: list[Flecha] = field(default_factory=list)
    aproveitamento: dict[str, float] = field(default_factory=dict)   # por lance, flexão composta oblíqua
    faixa: float = 0.0           # m, largura da faixa de projeto e da zona das barras de borda, nos lances (`faixa_de`)
    degrau: Degrau | None = None
    viga: Viga | None = None
    avisos: list[str] = field(default_factory=list)
    recusas: list[str] = field(default_factory=list)
    necessarias: dict = field(default_factory=dict)      # (lance, face) → cm²/m da pior faixa de cada fila, do pé ao topo (K.9d5)

    @property
    def ok(self) -> bool:
        return not self.recusas

    def faixa_de(self, trecho: str) -> float:
        """m: 2·h do trecho."""
        return 2 * self.escada.espessura_de(trecho)

    def malha(self, trecho: str, direcao: int, face: str) -> Malha:
        return next(x for x in self.malhas if (x.trecho, x.direcao, x.face) == (trecho, direcao, face))


# --------------------------------------------------------------------------------------------------------- combinações
def combinacoes(partes, tipo: str = "ELU", psi: float = 1.0) -> list[dict[str, float]]:
    """ELU: γg ∈ {1,4; 1,0} com qualquer conjunto das partes carregado (1,4). Serviço: G + ψ·(qualquer conjunto)."""
    gq = GAMA_F if tipo == "ELU" else psi
    saida = []
    for gg in (GAMA_F, 1.0) if tipo == "ELU" else (1.0,):
        for liga in itertools.product((0.0, gq), repeat=len(partes)):
            saida.append({"G": gg} | dict(zip(partes, liga)))
    return saida


def _matriz(combs, casos) -> np.ndarray:
    return np.array([[c.get(k, 0.0) for k in casos] for c in combs])


# ------------------------------------------------------------------------------------------------- faixas de projeto
def _tamanhos(m: an.Malha, filas) -> tuple[np.ndarray, np.ndarray]:
    """Lados (na subida, na transversal) de cada elemento da grade do trecho, em m."""
    x = np.array(m.nos, float)[np.array(m.cascas)[np.array(filas)]]
    l1 = np.linalg.norm((x[..., 1, :] + x[..., 2, :] - x[..., 0, :] - x[..., 3, :]) / 2, axis=-1)
    l2 = np.linalg.norm((x[..., 2, :] + x[..., 3, :] - x[..., 0, :] - x[..., 1, :]) / 2, axis=-1)
    return l1, l2


def media_na_faixa(v: np.ndarray, lados: np.ndarray, faixa: float) -> np.ndarray:
    """Médias de `v` (..., n) em faixas de elementos vizinhos no último eixo, pesadas pelos `lados` (n): cada faixa começa
    num elemento e vai até somar a largura `faixa` (ou tudo, se o trecho é mais estreito). Primeira e última são as das bordas."""
    n = len(lados)
    fim = np.concatenate([[0.0], np.cumsum(lados)])
    pares = []
    for i in range(n):
        j = next((j for j in range(i + 1, n + 1) if fim[j] - fim[i] >= faixa - 1e-6), None)
        if j is None:
            break
        pares.append((i, j))
    ultimo = max((i for i in range(n) if fim[n] - fim[i] >= faixa - 1e-6), default=0)
    if not pares or pares[-1] != (ultimo, n):              # a borda do fim também tem a faixa dela
        pares.append((ultimo, n))
    return np.stack([(v[..., i:j] * lados[i:j]).sum(axis=-1) / lados[i:j].sum() for i, j in pares], axis=-1)


@dataclass
class _Faixas:
    """Esforços de cálculo (kN·m/m, kN/m) por combinação nas faixas de uma direção: [combinação, posição, faixa]."""
    m: dict                      # face → m*
    n: np.ndarray
    v: np.ndarray
    n_media: np.ndarray          # [combinação, posição, 1]: NSd da linha inteira ÷ largura dela, sem o volvente


def _longe_das_ligacoes(m: an.Malha, filas, direcao: int, d: float, nas_duas: bool) -> list:
    """As filas (ou, na direção 2, as colunas) de elementos com o centro a pelo menos `d` das pontas do trecho. Na direção 2
    só o patamar do L tem ligação na ponta (`nas_duas`); as outras bordas são livres e ficam."""
    if direcao == 2 and not nas_duas:
        return filas
    lados = _tamanhos(m, filas)[direcao - 1].mean(axis=2 - direcao)
    centros = np.cumsum(lados) - lados / 2
    k = np.flatnonzero((centros >= d - 1e-6) & (lados.sum() - centros >= d - 1e-6))
    if not len(k):                                         # trecho curto: a fila do meio
        k = np.array([len(lados) // 2])
    return np.array(filas)[k].tolist() if direcao == 1 else np.array(filas)[:, k].tolist()


def _faixas(m: an.Malha, filas, el: np.ndarray, direcao: int, largura: float) -> _Faixas:
    """`el`: combinações × elementos × 8. As barras da direção 1 repartem-se na largura do lance; as da 2, na subida."""
    g = el[:, np.array(filas)]                             # comb × i × j × 8
    i_n, i_m, i_q = (0, 3, 6) if direcao == 1 else (1, 4, 7)
    l1, l2 = _tamanhos(m, filas)
    mom, vol, nor, q = g[..., i_m], np.abs(g[..., 5]), g[..., i_n] + np.abs(g[..., 2]), g[..., i_q]
    campos = [mom + vol, -mom + vol, nor, q]
    if direcao == 1:
        lados = l2.mean(axis=0)
    else:
        campos, lados = [c.swapaxes(1, 2) for c in campos], l1.mean(axis=1)
    inf, sup, n, v = (media_na_faixa(c, lados, largura) for c in campos)
    normal = g[..., i_n] if direcao == 1 else g[..., i_n].swapaxes(1, 2)
    return _Faixas({"inferior": inf, "superior": sup}, n, np.abs(v), (normal @ lados / lados.sum())[..., None])


def _pontos(f: _Faixas, face: str, faixas) -> list[tuple]:
    """A frente (m*, n*) das faixas pedidas, em todas as combinações e posições."""
    a, b = f.m[face][..., faixas].ravel(), f.n[..., faixas].ravel()
    k = (a > 0) | (b > 0)
    return pdim.pareto(list(zip(np.maximum(a[k], 0.0).tolist(), np.maximum(b[k], 0.0).tolist())))


def _as(pontos, h: float, d: float, fck: float, fyk: float) -> float:
    """cm²/m; infinito se o concreto não resiste."""
    pior = 0.0
    for m, n in pontos:
        a = pdim.as_flexo_tracao(m, n, 1.0, h, d, fck, fyk, 1.4, 1.15)
        pior = max(pior, math.inf if a is None else 1e4 * a)
    return pior


def _uniformes(as_nec: float, h: float, bitolas, s_max: float, s_min: float = S_MIN):
    """(bitola, espaçamento) que atendem `as_nec`, da menor área para a maior."""
    s_ = np.arange(s_min, s_max + 1e-9, PASSO)
    op = [(fi, round(float(s), 4)) for fi in bitolas if fi <= 1000 * h / 8 + 1e-9 for s in s_
          if area_barra(fi) / s >= as_nec - 1e-9]
    return sorted(op, key=lambda x: (area_barra(x[0]) / x[1], -x[1]))


def _extras(falta: float, faixa: float, bitola: float, h: float, maxima: float = math.inf) -> tuple[int, float] | None:
    """(número, bitola) das barras a mais numa borda para `falta` cm²/m nos `faixa` m dela; a menor área."""
    if falta <= 1e-9:
        return 0, bitola
    op = [(n * area_barra(fi), n, fi) for fi in BITOLAS_LONG if bitola <= fi <= min(1000 * h / 8, maxima) + 1e-9
          for n in range(1, BORDA_MAX + 1) if n * area_barra(fi) >= falta * faixa - 1e-9]
    return min(op)[1:] if op else None


def _wk(pontos, h, d, bitola, area, fck, fyk) -> float:
    b = pdim.Barra(bitola, area_barra(bitola) / area)
    return max((pdim.wk_face(m, n, h, d, b, fck, fyk) for m, n in pontos), default=0.0)


# ------------------------------------------------------------------------------------------ flexão composta oblíqua
def posicoes_das_barras(largura: float, espacamento: float, recuo: float) -> list[float]:
    """Abscissas das barras de um lance, do meio para os lados, com vãos de no máximo `espacamento`."""
    util = largura - 2 * recuo
    n = max(1, math.ceil(util / espacamento - 1e-6))
    return [-util / 2 + util * i / n for i in range(n + 1)]


def corridas(xs: list[float], passo: int) -> list[bool]:
    """Quais barras da malha correm o lance inteiro: uma a cada `passo` e sempre as duas dos cantos dos estribos."""
    return [i % passo == 0 or i == len(xs) - 1 for i in range(len(xs))]


def secao_do_lance(e: an.EscadaEspecial, par: Parametros, inf: Malha, sup: Malha, transversal: float,
                   entre_cortes: bool = False) -> SecaoConcreto:
    """`entre_cortes`: em cima, só as barras que correm."""
    aco, barras, b = Aco(par.fyk), [], e.largura_de(inf.trecho)
    for x, sinal in ((inf, -1), (sup, 1)):
        malha = posicoes_das_barras(b, x.espacamento, par.cobrimento + (transversal + x.bitola / 2) / 1000)
        mais = _abscissas_extras(e, par, x, transversal)
        if entre_cortes and x is sup:
            malha, mais = [a for a, corre in zip(malha, corridas(malha, x.passo)) if corre], []
        for fi, xs in ((x.bitola, malha), (x.bitola_extra, mais)):
            y = e.espessura / 2 - par.cobrimento - transversal / 1000 - fi / 2000
            barras += [BarraSecao(a, sinal * y, fi, aco) for a in xs]
    return SecaoConcreto.retangular(Concreto(e.fck), b, e.espessura, barras)


def barras_da_malha(comprimento: float, x: Malha, recuo: float, zona: float) -> tuple[list[float], list[float]]:
    """(barras da malha, barras a mais) ao longo de `comprimento`, do meio para os lados. As barras a mais ficam nos vãos da malha que
    cabem na `zona` de cada borda, repartidas por igual entre eles."""
    xs = posicoes_das_barras(comprimento, x.espacamento, recuo)
    vaos = [(p, q) for p, q in itertools.pairwise(xs) if q + comprimento / 2 <= zona + 1e-6] or [(xs[0], xs[1])]

    def borda(n: int) -> list[float]:
        por_vao = [n // len(vaos) + (k < n % len(vaos)) for k in range(len(vaos))]
        return [p + (q - p) * (i + 1) / (k + 1) for (p, q), k in zip(vaos, por_vao) for i in range(k)]
    return xs, borda(x.extras[0]) + [-v for v in reversed(borda(x.extras[1]))]


def _abscissas_extras(e, par, x: Malha, transversal: float) -> list[float]:
    """Nos 2·h de cada borda do lance."""
    return barras_da_malha(e.largura_de(x.trecho), x, par.cobrimento + (transversal + x.bitola / 2) / 1000, 2 * e.espessura)[1]


def cabem(comprimento: float, x: Malha, zona: float) -> bool:
    """Vão livre entre as barras da malha e as barras a mais (18.3.2.2, brita 1). O recuo de 4 cm é aproximado:
    muda o vão em poucos milímetros."""
    if not any(x.extras):
        return True
    xs, mais = barras_da_malha(comprimento, x, 0.04, zona)
    todas = sorted([(v, x.bitola) for v in xs] + [(v, x.bitola_extra) for v in mais])
    return all(b - a - (fa + fb) / 2000 >= max(0.020, max(fa, fb) / 1000, 1.2 * 0.019) - 1e-9
               for (a, fa), (b, fb) in itertools.pairwise(todas))


def aproveitamento_da_secao(secao: SecaoConcreto, pontos) -> float:
    """O maior |M|/|MRd| dos (N > 0 tração, M > 0 traciona embaixo, M lateral)."""
    return max((elu.aproveitamento_n_constante(secao, -n, m, ml) for n, m, ml in pontos), default=0.0)


def _resiste(secao: SecaoConcreto, pontos: list) -> bool:
    """Todos os pontos dentro da superfície resistente. O que reprova vai para a frente da lista: é o que reprova a próxima.
    A região resistente é convexa: cada ponto conferido dá um ponto da superfície, e o que cai dentro da envoltória dos já
    achados passa sem conta nova (K.9d5)."""
    from scipy.spatial import ConvexHull, QhullError
    p = np.array(pontos, float).reshape(-1, 3)
    escala = np.maximum(np.abs(p).max(axis=0, initial=0.0), 1e-9)
    falta, resistentes = list(range(len(p))), []
    if len(p) > LOTE_DE_PONTOS:                            # a normal sozinha, nos dois extremos: a envoltória parte do eixo
        for n in (p[:, 0].min(), p[:, 0].max()):
            for m, ml in ((1e-3, 0.0), (-1e-3, 0.0), (0.0, 1e-3)):
                uso = elu.aproveitamento_n_constante(secao, -n, m, ml)
                if 0.0 < uso <= 1.0:
                    resistentes += [(n, m, ml), (n, m / uso, ml / uso)]
    while falta:
        k = min(LOTE_DE_PONTOS, len(falta))
        for i in falta[:k]:
            n, m, ml = pontos[i]
            uso = elu.aproveitamento_n_constante(secao, -n, m, ml)
            if uso > 1.0:
                pontos.insert(0, pontos.pop(i))
                return False
            f = 1.0 / uso if uso > 1e-6 else 1.0
            resistentes.append((n, m * f, ml * f))
        falta = falta[k:]
        if not falta:
            break
        try:
            eq = ConvexHull(np.array(resistentes) / escala).equations
        except (QhullError, ValueError):                   # ainda num plano ou poucos
            continue
        dentro = (p[falta] / escala @ eq[:, :3].T + eq[:, 3] <= -1e-6).all(axis=1)
        falta = [i for i, ok in zip(falta, dentro) if not ok]
        falta.sort(key=lambda i: -np.abs(p[i] / escala).max())          # os mais afastados abrem mais a envoltória
    return True


def _casco(pontos: np.ndarray) -> np.ndarray:
    """Os vértices da envoltória convexa: a região resistente é convexa, então bastam eles."""
    from scipy.spatial import ConvexHull, QhullError
    p = np.unique(np.round(pontos, 6), axis=0)
    try:
        return p[ConvexHull(p).vertices]
    except (QhullError, ValueError):                       # pontos num plano ou poucos: todos
        return p


def _totais(m: an.Malha, casos: dict, nomes, trecho: str) -> np.ndarray:
    """casos × seções × (N, M, M lateral, T, V)."""
    n = len(m.faixas[m.nomes.index(trecho)])
    return np.array([[[s[g] for g in ("n", "m", "m_lat", "t", "v")] for i in range(n + 1)
                      for s in (an.esforcos_na_secao(m, casos[c], trecho, i),)] for c in nomes])


def pontos_dos_totais(tot: np.ndarray, fatores: np.ndarray) -> np.ndarray:
    """(N, M ± |T|/2, M lateral) em todas as seções e combinações."""
    s = np.tensordot(fatores, tot, axes=1).reshape(-1, 5)
    return np.vstack([np.c_[s[:, 0], s[:, 1] + k * np.abs(s[:, 3]) / 2, s[:, 2]] for k in (-1, 1)])


# ------------------------------------------------------------------------------------- corte das barras de cima (D-2728)
def comprimento_alem_do_corte(e: an.EscadaEspecial, par: Parametros, fi: float, transversal: float) -> float:
    """m, aℓ + ℓb: a decalagem 1,5·d das lajes sem estribos (19.4.1 e 18.3.2.3.1) e a ancoragem inteira, como nas vigas."""
    d = e.espessura - par.cobrimento - (transversal + fi / 2) / 1000
    return 1.5 * d + math.ceil(ancoragem.lb(max(15.0, e.fck), fi, "CA-50") / 10 - 1e-6) / 100 / (0.7 if e.espessura > 0.30 else 1.0)


def _maior_vao(passa) -> tuple[int, int] | None:
    """[começo, fim) da maior sequência de verdadeiros."""
    pares, ini = [], None
    for i, ok in enumerate([*passa, False]):
        if ok and ini is None:
            ini = i
        elif not ok and ini is not None:
            pares.append((ini, i))
            ini = None
    return max(pares, key=lambda q: q[1] - q[0], default=None)


def _da_fila(f: _Faixas, i: int, face: str = "superior") -> list[tuple]:
    return _pontos(_Faixas({face: f.m[face][:, i]}, f.n[:, i], None, None), face, slice(None))


def as_no_apoio(r: Resultado, trecho: str, face: str, no_topo: bool, dentro: float) -> float:
    """cm²/m que a barra longitudinal precisa ancorar no apoio do lance: a da flexo-tração das filas até a face (`dentro`: fração
    do lance dentro do apoio) e, embaixo, mais a da cortante, aℓ/d·VSd com aℓ = 1,5·d (18.3.2.4 b e 19.4.1), e pelo menos 1/3 da do
    vão (18.3.2.4 c)."""
    nec = r.necessarias[trecho, face]
    n = 1 + math.ceil(dentro * len(nec) - 1e-9)
    pior = max(nec[-n:] if no_topo else nec[:n])
    if face == "superior":
        return pior
    v = next(c.vsd for c in r.cortantes if (c.trecho, c.direcao) == (trecho, 1))
    return max(pior + 1.5 * v / (r.parametros.fyk / 10 / 1.15), max(nec) / 3)


def necessarias_por_fila(e, par, m, trecho: str, bitola: float, transversal: float, el_elu, face: str = "superior") -> list[float]:
    """cm²/m na `face`, a da pior faixa de cada fila de elementos do lance."""
    f = _faixas(m, m.faixas[m.nomes.index(trecho)], el_elu, 1, 2 * e.espessura)
    d = e.espessura - par.cobrimento - (transversal + bitola / 2) / 1000
    return [_as(_da_fila(f, i, face), e.espessura, d, e.fck, par.fyk) for i in range(f.n.shape[1])]


def _nas_ligacoes(sup: Malha, passa: list[bool]) -> list[bool]:
    """Nas duas pontas do lance o espaçamento é o da região dos maiores momentos, até 20 cm (20.1): se as que correm ficam mais
    longe que isso, a primeira e a última fila pedem as barras curtas."""
    if sup.passo * sup.espacamento > 0.20 + 1e-9:
        passa[0] = passa[-1] = False
    return passa


def corte_de_cima(e, par, m: an.Malha, trecho: str, inf: Malha, sup: Malha, transversal: float, el_elu, el_freq,
                  secoes: list, necessarias=None) -> tuple[float, float] | None:
    """O maior trecho do lance em que bastam as barras de cima que correm (`sup.passo`, sem as barras a mais), em fração do
    comprimento: a necessária de todas as faixas, as fissuras, a cortante sem estribos (com a As que sobra) e a seção
    inteira; `secoes`: os (N, M, M lateral) de cada seção entre as filas; `necessarias`: `necessarias_por_fila`, se já feita.
    None: em nenhum."""
    filas = m.faixas[m.nomes.index(trecho)]
    h, n, faixa, area = e.espessura, len(filas), 2 * e.espessura, sup.area_corrida
    d = h - par.cobrimento - (transversal + sup.bitola / 2) / 1000
    f_freq = _faixas(m, filas, el_freq, 1, faixa)
    nec = necessarias or necessarias_por_fila(e, par, m, trecho, sup.bitola, transversal, el_elu)
    passa = [nec[i] <= area + 1e-9 and _wk(_da_fila(f_freq, i), h, d, sup.bitola, area, e.fck, par.fyk) <= par.wk_limite + 1e-9
             for i in range(n)]
    d_v = h - par.cobrimento - (transversal + max(inf.bitola, sup.bitola) / 2) / 1000
    longe = _longe_das_ligacoes(m, filas, 1, d_v, False)
    uso = _uso_do_cortante(e, m, longe, el_elu, 1, faixa, d_v, np.full(len(longe), min(inf.area, area)), h)[0].max(axis=(0, 2))
    ordem = {fila[0]: i for i, fila in enumerate(filas)}
    for fila, u in zip(longe, uso):
        passa[ordem[fila[0]]] &= bool(u <= 1 + 1e-9)
    vao = _maior_vao(_nas_ligacoes(sup, passa))
    if vao is None:
        return None
    passa = [ok and vao[0] <= i < vao[1] for i, ok in enumerate(passa)]
    # a seção i fica entre as filas i − 1 e i; na do corte as barras cortadas ainda valem, na da ponta do lance sem elas, não
    secao = secao_do_lance(e, par, inf, sup, transversal, True)
    quais = range(vao[0] + (vao[0] > 0), vao[1] + (vao[1] == n))
    juntas = len(quais) and _resiste(secao, list(_casco(np.vstack([secoes[i] for i in quais]))))      # de uma vez: quase sempre passam
    for i in () if juntas else quais:
        if not _resiste(secao, list(secoes[i])):
            passa[max(i - 1, 0)] = passa[min(i, n - 1)] = False
    vao = _maior_vao(passa)
    if vao is None:
        return None
    fim = np.concatenate([[0.0], np.cumsum(_tamanhos(m, filas)[0].mean(axis=1))])
    return float(fim[vao[0]] / fim[-1]), float(fim[vao[1]] / fim[-1])


def aco_de_cima(e, par, x: Malha, comprimento: float, transversal: float) -> float:
    """cm³ das barras de cima de um lance de `comprimento` m, no meio da largura, com ℓb em cada ponta que ancora."""
    malha, mais = barras_da_malha(e.largura_de(x.trecho), x, par.cobrimento + (transversal + x.bitola / 2) / 1000, 2 * e.espessura)
    total = 0.0
    for fi, n, corre in ((x.bitola, sum(corridas(malha, x.passo)), True), (x.bitola, len(malha) - sum(corridas(malha, x.passo)), False),
                         (x.bitola_extra, len(mais), False)):
        if not n:
            continue
        alem = comprimento_alem_do_corte(e, par, fi, transversal)
        lb = alem - 1.5 * (e.espessura - par.cobrimento - (transversal + fi / 2) / 1000)
        if corre or x.corte is None:
            c = comprimento + 2 * lb
        else:
            c = sum(v * comprimento + alem + lb for v in (x.corte[0], 1 - x.corte[1]) if v > 1e-9)
        total += 100 * n * c * area_barra(fi)
    return total


def _curtas_cabem(e, par, x: Malha, comprimento: float, transversal: float) -> bool:
    """As barras das duas pontas não se encontram no meio."""
    return all(sum(v * comprimento + comprimento_alem_do_corte(e, par, fi, transversal) for v in (x.corte[0], 1 - x.corte[1]) if v > 1e-9)
               < comprimento for fi in {x.bitola, x.bitola_extra if any(x.extras) else x.bitola})


def cortar_em_cima(e, par, m, trecho: str, inf: Malha, sup: Malha, opcoes, transversal: float, el_elu, el_freq, secoes,
                   fila) -> Malha:
    """`sup` ou, com pelo menos `ECONOMIA_MIN` a menos de aço em cima, a malha de `opcoes` com o corte que menos gasta. `fila`: os
    pontos da seção inteira, que cada malha nova tem de resistir."""
    h = e.espessura
    comp = float(_tamanhos(m, m.faixas[m.nomes.index(trecho)])[0].mean(axis=1).sum())
    melhor, menor = sup, (1 - ECONOMIA_MIN) * aco_de_cima(e, par, sup, comp, transversal)
    candidatas, nec = [], {}
    for x in (sup, *(o for o in opcoes if o is not sup)):
        for passo in (2, 1):
            y = replace(x, passo=passo, corte=(0.0, 1.0))
            if passo == 1 and not any(x.extras) or y.area_corrida < x.as_minima - 1e-9 \
                    or passo > 1 and passo * x.espacamento > min(S_CORRIDAS, 2 * h) + 1e-9:
                continue
            if x.bitola not in nec:
                nec[x.bitola] = necessarias_por_fila(e, par, m, trecho, x.bitola, transversal, el_elu)
            vao = _maior_vao(_nas_ligacoes(y, [a <= y.area_corrida + 1e-9 for a in nec[x.bitola]]))
            if vao is None:
                continue
            y.corte = vao[0] / len(nec[x.bitola]), vao[1] / len(nec[x.bitola])                    # o melhor possível: só as faixas
            candidatas.append((aco_de_cima(e, par, y, comp, transversal), len(candidatas), x is sup, y))
    for piso, _k, propria, y in sorted(candidatas, key=lambda c: c[:2]):
        if piso >= menor:
            break
        y.corte = corte_de_cima(e, par, m, trecho, inf, y, transversal, el_elu, el_freq, secoes, nec[y.bitola])
        if y.corte is None or not _curtas_cabem(e, par, y, comp, transversal):
            continue
        gasto = aco_de_cima(e, par, y, comp, transversal)
        if gasto < menor and (propria or _resiste(secao_do_lance(e, par, inf, y, transversal), fila)):
            melhor, menor = y, gasto
    if melhor.corte:                                       # a maior abertura também conta entre os cortes
        filas = m.faixas[m.nomes.index(trecho)]
        f = _faixas(m, filas, el_freq, 1, 2 * h)
        d = h - par.cobrimento - (transversal + melhor.bitola / 2) / 1000
        meio = [i for i, c in enumerate(_centros(m, filas, filas)) if melhor.corte[0] <= c <= melhor.corte[1]]
        melhor.wk = max(melhor.wk, *(_wk(_da_fila(f, i), h, d, melhor.bitola, melhor.area_corrida, e.fck, par.fyk) for i in meio))
        melhor.as_corrida = max(nec[melhor.bitola][i] for i in meio)
    return melhor


# ------------------------------------------------------------------------------------------------- escadas em laje
def _limite_s(h: float) -> float:
    return min(0.20, 2 * h)


def _dimensionar_laje(e: an.EscadaEspecial, par: Parametros, m: an.Malha, casos: dict, partes: list[str]) -> Resultado:
    fck = e.fck
    nomes = ["G", *partes]
    r = Resultado(e, par, faixa=2 * e.espessura)
    elem = np.array([casos[c].elementos for c in nomes])
    f_elu, f_freq = (_matriz(combinacoes(partes, *a), nomes) for a in (("ELU",), ("ELS", par.psi1)))
    el_elu, el_freq = (np.tensordot(f, elem, axes=1) for f in (f_elu, f_freq))
    # em L, as barras do 2º lance entram por baixo no patamar e as da direção 1 dele assentam sobre elas: o patamar vai por último (D-2803)
    for trecho, filas in sorted(zip(m.nomes, m.faixas), key=lambda x: e.tipo == "Em L" and x[0] == "Patamar"):
        lance, h, faixa = trecho in an.SECIONAVEIS, e.espessura_de(trecho), r.faixa_de(trecho)
        minima = 100 * rho_min_tabela(fck) * 100 * h                       # cm²/m (Tabela 17.3)
        embaixo = max((max(x.bitola, x.bitola_extra if any(x.extras) else 0.0) for x in r.malhas if x.trecho == "Lance 2" and x.direcao == 1),
                      default=0.0) if e.tipo == "Em L" and trecho == "Patamar" else 0.0
        fa = {d: (_faixas(m, filas, el_elu, d, faixa), _faixas(m, filas, el_freq, d, faixa)) for d in (1, 2)}
        l1, l2 = _tamanhos(m, filas)
        comprimentos = {1: float(l2.mean(axis=0).sum()), 2: float(l1.mean(axis=1).sum())}    # em que as barras de cada direção se repartem
        pontos, secoes = None, []
        if lance:
            tot = _totais(m, casos, nomes, trecho)
            pontos = _casco(pontos_dos_totais(tot, f_elu))
            secoes = [_casco(pontos_dos_totais(tot[:, i:i + 1], f_elu)) for i in range(tot.shape[1])]

        feitos: dict = {}                                  # entre as voltas do laço abaixo

        def cortar(inf, sup, opcoes, transversal, fila, trecho=trecho, secoes=secoes, feitos=feitos):
            chave = trecho, transversal, inf.bitola, inf.espacamento, inf.extras, inf.bitola_extra
            if chave not in feitos:
                feitos[chave] = cortar_em_cima(e, par, m, trecho, inf, sup, opcoes, transversal, el_elu, el_freq, secoes, fila)
            return feitos[chave]
        fi1, fi2 = 10.0, 8.0
        for volta in range(12):                            # a altura útil de cada direção depende da bitola da outra
            longs = _escolher(e, par, r, trecho, 1, fa[1], fi2, minima, BITOLAS_LONG, _limite_s(h), pontos, comprimentos[1],
                              cortar if lance else None, embaixo)
            if longs is None:
                return r
            principal = max(x.area for x in longs)
            sec = max(0.2 * principal, 0.9, 0.5 * minima) if lance else minima             # Tabela 19.1, armadura secundária
            trans = _escolher(e, par, r, trecho, 2, fa[2], max(x.bitola for x in longs) if not lance else 0.0, sec,
                              BITOLAS_TRANSV if lance else BITOLAS_LONG, _limite_s(h), None, comprimentos[2])
            if trans is None:
                return r
            novo = max(x.bitola for x in longs), max(x.bitola for x in trans)
            fi1 = novo[0]
            if novo[1] == fi2 or (novo[1] < fi2 and volta > 4):                            # d de menos: a favor da segurança
                break
            fi2 = novo[1] if volta <= 4 else max(fi2, novo[1])                             # sem alternar entre duas bitolas
        r.malhas += longs + trans
        if lance:
            for x in longs:
                r.necessarias[trecho, x.face] = necessarias_por_fila(e, par, m, trecho, x.bitola, fi2, el_elu, x.face)
            r.aproveitamento[trecho] = aproveitamento_da_secao(secao_do_lance(e, par, *longs, fi2), pontos)
            if longs[1].corte:
                n, (a, b) = len(secoes) - 1, longs[1].corte
                # nos cortes as barras cortadas ainda valem; nas pontas do lance sem elas, não
                meio = [p for i, ps in enumerate(secoes) if a + 1e-6 < i / n < b - 1e-6 or i == 0 and a < 1e-6 or i == n and b > 1 - 1e-6 for p in ps]
                r.aproveitamento[trecho] = max(r.aproveitamento[trecho],
                                               aproveitamento_da_secao(secao_do_lance(e, par, *longs, fi2, True), _casco(np.array(meio))))
        for d, par_malhas in ((1, longs), (2, trans)):
            r.cortantes.append(_cortante(e, par, m, filas, el_elu, trecho, d, faixa, par_malhas, fi1, max(fi2, embaixo) if d == 1 else fi2))
    for lista in (r.malhas, r.cortantes):
        lista.sort(key=lambda x: m.nomes.index(x.trecho))
    for c in r.cortantes:
        if c.aproveitamento > 1 + 1e-9:
            r.recusas.append(f"{c.trecho}: força cortante na direção {c.direcao} acima da resistente sem estribos (19.4.1), "
                             "aumente a espessura")
    flecha = _flecha_da_laje(e, par, m, casos, partes, r)
    if not flecha.ok and any(x.corte for x in r.malhas):   # o corte nunca é o motivo da recusa
        r.malhas = [replace(x, passo=1, corte=None) for x in r.malhas]
        flecha = _flecha_da_laje(e, par, m, casos, partes, r)
    r.flechas.append(flecha)
    return r


def _escolher(e, par, r: Resultado, trecho: str, direcao: int, faixas, fi_fora: float, minima: float, bitolas, s_max: float,
              pontos, comprimento: float, cortar=None, embaixo: float = 0.0) -> list[Malha] | None:
    """[inferior, superior] de menor área que atende as faixas do miolo e das bordas, as fissuras e, com `pontos`, a seção
    inteira. As barras transversais dos lances são estribos fechados: as duas faces iguais. `embaixo`: mm, bitola de outras barras por
    fora das da face inferior. None: recusa registrada."""
    h, fck, fyk, zona = e.espessura_de(trecho), e.fck, par.fyk, r.faixa_de(trecho)
    maxima, s_min = par.bitola_max or math.inf, S_MIN_FINAS if par.bitola_max else S_MIN
    bitolas = [fi for fi in bitolas if fi <= maxima] or list(bitolas[:1])
    f_elu, f_freq = faixas
    nf = f_elu.n.shape[-1]
    lance = trecho in an.SECIONAVEIS
    estribo = lance and direcao == 2
    miolo = slice(1, nf - 1) if nf > 2 else slice(0, 0)
    grupos = {face: [[_pontos(f, face, g) for g in (miolo, slice(0, 1), slice(nf - 1, nf))] for f in (f_elu, f_freq)]
              for face in ("inferior", "superior")}
    if lance or estribo:                                   # as duas bordas (e as duas pontas) iguais
        for g in grupos.values():
            for f in g:
                f[1] = f[2] = pdim.pareto(f[1] + f[2])

    def opcoes(faces, bits):
        saida = []
        for fi in bits:
            d = h - par.cobrimento - (max(fi_fora, embaixo if faces == ("inferior",) else 0.0) + fi / 2) / 1000
            nec = [max(_as(grupos[x][0][k], h, d, fck, fyk) for x in faces) for k in range(3)]
            if d <= h / 2 or not all(map(math.isfinite, nec)):
                continue
            for _fi, s in _uniformes(max(nec[0], minima), h, (fi,), s_max, s_min):
                area = area_barra(fi) / s
                ex = [_extras(nec[k] - area, zona, fi, h, maxima) for k in (1, 2)]
                if None in ex:
                    continue
                fe = max(x[1] for x in ex)
                ex = [_extras(nec[k] - area, zona, fe, h, maxima) for k in (1, 2)]
                x = Malha(trecho, direcao, faces[0], fi, s, nec[0], (nec[1], nec[2]), minima, (ex[0][0], ex[1][0]), fe)
                if not cabem(comprimento, x, zona) or estribo and any(x.extras):      # estribos com um espaçamento só
                    continue
                x.wk = max(_wk(grupos[y][1][k], h, d, max(fi, fe if k else fi),
                               x.area if k == 0 else x.area_na_borda(k - 1, zona), fck, fyk) for y in faces for k in range(3))
                if x.wk <= par.wk_limite + 1e-9:
                    saida.append(x)
        return sorted(saida, key=_custo)

    largura = e.largura_de(trecho)

    def _custo(x: Malha) -> float:
        return x.area * largura + sum(x.extras) * area_barra(x.bitola_extra)
    if estribo:
        op = opcoes(("inferior", "superior"), bitolas)
        if op:
            x = op[0]
            return [x, Malha(**{**x.__dict__, "face": "superior"})]
    else:
        inf, sup = opcoes(("inferior",), bitolas), opcoes(("superior",), bitolas)
        if inf and sup:
            if pontos is None:
                return [inf[0], sup[0]]
            fila = [tuple(p) for p in pontos]
            for a, b in _pares(e, inf, sup, _custo, maxima):
                if _resiste(secao_do_lance(e, par, a, b, fi_fora), fila):
                    return [a, cortar(a, b, sup, fi_fora, fila) if cortar else b]
    r.recusas.append(f"{trecho}: nenhuma armadura até ø{bitolas[-1]:g} c/{100 * s_min:g} na direção {direcao} atende; aumente a espessura")
    return None


def _pares(e, inf, sup, custo, maxima=math.inf):
    """Pares (inferior, superior) por área crescente; além do pedido pelas faixas, com barras a mais nas quatro quinas."""
    def com_mais(op):
        return [Malha(**{**x.__dict__, "extras": (n, n), "bitola_extra": fe}) for x in op[:12] for n in range(max(x.extras), BORDA_MAX + 1)
                for fe in ({x.bitola_extra} if n == max(x.extras) else
                           {f for f in BITOLAS_LONG if x.bitola_extra <= f <= min(1000 * e.espessura / 8, maxima)})]
    pares = [(a, b) for a in com_mais(inf) for b in com_mais(sup) if a.extras == b.extras or min(a.extras + b.extras) == 0]
    return sorted((p for p in pares if all(cabem(e.largura_de(x.trecho), x, 2 * e.espessura) for x in p)), key=lambda p: (round(custo(p[0]) + custo(p[1]), 6), p[0].bitola, p[1].bitola))[:400]


def _cortante(e, par, m, filas, el, trecho: str, direcao: int, largura: float, malhas, fi1: float, fi2: float) -> Cortante:
    """A pior faixa de |q| contra VRd1 com a menor das duas faces e σcp = −NSd/Ac na tração (19.4.1), NSd da linha inteira: a
    flexão no plano da laje traciona uma borda e comprime a outra, sem mudar NSd. A compressão não conta."""
    h = e.espessura_de(trecho)
    lance = trecho in an.SECIONAVEIS
    fora = fi2 if direcao == 1 else (0.0 if lance else fi1)
    d = h - par.cobrimento - (fora + max(x.bitola for x in malhas) / 2) / 1000
    longe = _longe_das_ligacoes(m, filas, direcao, d, e.tipo == "Em L" and trecho == "Patamar")
    inf, sup = malhas
    areas = [min(inf.area, sup.area_em(x)) for x in _centros(m, filas, longe)] if direcao == 1 else [min(inf.area, sup.area)] * len(longe[0])
    razao, vsd, vrd = _uso_do_cortante(e, m, longe, el, direcao, largura, d, areas, h)
    k = np.unravel_index(int(np.argmax(razao)), razao.shape)
    return Cortante(trecho, direcao, float(vsd[k]), float(vrd[k]))


def _centros(m: an.Malha, filas, quais) -> list[float]:
    """O centro de cada fila de `quais`, em fração do comprimento do trecho."""
    lados = _tamanhos(m, filas)[0].mean(axis=1)
    centro = {fila[0]: c for fila, c in zip(filas, (np.cumsum(lados) - lados / 2) / lados.sum())}
    return [float(centro[fila[0]]) for fila in quais]


def _uso_do_cortante(e, m, filas, el, direcao: int, largura: float, d: float, areas, h: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(uso, |q|, VRd1) [combinação, posição, faixa], com σcp = −NSd/Ac na tração; `areas`: cm²/m em cada posição."""
    f = _faixas(m, filas, el, direcao, largura)
    base = {a: dmu.vrd1_laje(d, a / 1e4, e.fck, 1.4)["VRd1"] for a in set(map(float, areas))}
    v = np.array([base[float(a)] for a in areas])[None, :, None] - 0.15 * np.broadcast_to(np.maximum(f.n_media, 0.0), f.v.shape) / h * d
    return np.where(v > 0, f.v / np.maximum(v, 1e-9), np.inf), f.v, v


# ------------------------------------------------------------------------------------------------------------ flecha
def fator_de_rigidez(m: float, n: float, b: float, h: float, d: float, as_cm2: float, fck: float) -> float:
    """Ecs·Ic/(EI)eq (17.3.2.1.1) da seção b × h com M (kN·m) e tração N (kN); a normal muda o momento de fissuração:
    Mr = (1,5·fctm − N/Ac)·W."""
    fctm = mat.resistencia_tracao_media(fck, "NBR 6118:2023") * 1000
    ic = b * h ** 3 / 12
    mr = max(0.0, 1.5 * fctm - n / (b * h)) * b * h * h / 6
    if abs(m) <= mr:
        return 1.0
    ecs = mat.modulo_secante(fck)
    e2 = els.estadio2(vf.secao(100 * b, 100 * h), True, ES / ecs, as_cm2, 100 * d)
    return ic * 1e8 / els.rigidez_equivalente(1.0, ic * 1e8, e2.i, mr, abs(m))


def _alfa_f(par: Parametros) -> float:
    return 2.0 - els.xi(par.t0)                            # sem As', a favor da segurança (17.3.2.1.2)


def comprimento_em_planta(e: an.EscadaEspecial) -> float:
    """O eixo da escada em planta, de apoio a apoio."""
    return e.planta_1 + e.planta_2 + {"Em L": (e.largura + e.b2) / 2,
                                      "Em U": e.patamar + (e.largura + e.b2) / 2 + e.vao_central}.get(e.tipo, 0.0)


def vao_da_flecha(e: an.EscadaEspecial) -> float:
    """O vão do limite da flecha. Com a borda de fora do patamar apoiada são dois, do lance até ela: o maior."""
    if not e.patamar_apoiado:
        return comprimento_em_planta(e)
    return max(e.planta_1, e.planta_2) + (e.patamar if e.tipo == "Em U" else max(e.largura, e.b2))


def _flecha_da_laje(e, par, m, casos, partes, r: Resultado) -> Flecha:
    """A pior flecha elástica das combinações quase permanentes × o fator da seção mais fissurada, usado na escada toda. Se ela passa do
    limite, a análise é refeita com cada trecho (lance ou patamar) na rigidez equivalente da seção mais fissurada dele (D-3007)."""
    nomes = ["G", *partes]
    f = _matriz(combinacoes(partes, "ELS", par.psi2), nomes)
    uz = np.tensordot(f, np.array([casos[c].deslocamentos[:, 2] for c in nomes]), axes=1)
    el = np.tensordot(f, np.array([casos[c].elementos for c in nomes]), axes=1)
    fatores = dict.fromkeys(m.nomes, 1.0)
    for trecho, filas in zip(m.nomes, m.faixas):
        h, fator = e.espessura_de(trecho), 1.0
        for direcao in (1, 2):
            fx = _faixas(m, filas, el, direcao, r.faixa_de(trecho))
            for face in ("inferior", "superior"):
                x = r.malha(trecho, direcao, face)
                fora = r.malha(trecho, 2, face).bitola if direcao == 1 else 0.0
                d = h - par.cobrimento - (max(10.0, fora) + x.bitola / 2) / 1000
                grupos = [(x.area, np.arange(fx.n.shape[1]))]
                if x.corte:
                    corre = np.array([x.corte[0] <= c <= x.corte[1] for c in _centros(m, filas, filas)])
                    grupos = [(x.area, np.flatnonzero(~corre)), (x.area_corrida, np.flatnonzero(corre))]
                for area, k in grupos:
                    parte = _Faixas({face: fx.m[face][:, k]}, fx.n[:, k], None, None)
                    fator = max([fator, *(fator_de_rigidez(a, b, 1.0, h, d, area, e.fck) for a, b in _pontos(parte, face, slice(None)))])
        fatores[trecho] = fator
    elastica, fator, af = float(max(0.0, -uz.min())), max(fatores.values()), _alfa_f(par)
    limite = vao_da_flecha(e) / par.limite_flecha
    if elastica * fator * (1 + af) > limite + 1e-9 and min(fatores.values()) < fator:
        _m, reduzidos = an.analisar(e, m, casos=nomes, reducao=fatores)
        uz = np.tensordot(f, np.array([reduzidos[c].deslocamentos[:, 2] for c in nomes]), axes=1)
        fator = float(max(0.0, -uz.min())) / elastica
    ai = elastica * fator
    return Flecha("Escada", ai, ai * (1 + af), limite, fator, af)


# ------------------------------------------------------------------------------------------------- escadas com viga
def vao_do_degrau(e: an.EscadaEspecial) -> float:
    return e.largura if e.tipo == "Balanço" else (e.largura - e.viga_b) / 2


def _degrau(e: an.EscadaEspecial, par: Parametros, r: Resultado) -> Degrau | None:
    """Balanço de largura p e vão l da face da viga: G + a distribuída ou G + 2,5 kN no canto da ponta (NBR 6120, nota t)."""
    p, l, h, fck, fyk = e.piso, vao_do_degrau(e), e.espessura, e.fck, par.fyk
    g, q, pk = (an.GAMA * h + e.revestimento) * p, e.acidental * p, vi.CARGA_NO_DEGRAU
    gn = dmu.gamma_n_balanco(h)
    if h < 0.10 - 1e-9:
        r.recusas.append("Degrau em balanço com menos de 10 cm de espessura (13.2.4.1)")
        return None
    mk = (g * l * l / 2, q * l * l / 2, pk * l)
    md = gn * GAMA_F * (mk[0] + max(mk[1], mk[2]))
    vd = gn * GAMA_F * (g * l + max(q * l, pk))
    td = gn * GAMA_F * pk * p / 2
    minima = rho_min_tabela(fck) * 1e4 * p * h
    conc = vf.concreto(fck)
    taxa = vc.taxa_minima(conc, fyk) * 100 * p             # cm²/cm nos dois ramos: p < 5·d, então vale a mínima de viga (17.4.1.1.1)
    for fe, fi in itertools.product((5.0, 6.3, 8.0), (8.0, 10.0, 12.5, 16.0)):
        dl = par.cobrimento + (fe + fi / 2) / 1000
        if fi > 1000 * h / 8 + 1e-9 or h <= 2 * dl or p <= 2 * dl:
            continue
        d = h - dl
        tor = vt.dimensionar(100 * p, 100 * h, conc, 100 * td, 45.0, 100 * dl)
        s = min(0.20, math.floor(area_barra(fe) / max(tor.a90, taxa / 2) / 2.5 + 1e-9) * 0.025)
        a = pdim.as_flexo_tracao(md / p, 0.0, 1.0, h, d, fck, fyk, 1.4, 1.15)
        if a is None or s < 0.075 - 1e-9:
            continue
        asl = tor.asl_adotada * tor.parede.lado_b
        nec = max(1e4 * a * p + asl, minima)
        util = p - 2 * dl
        n = max(2, math.ceil(nec / area_barra(fi) - 1e-9), 1 + math.ceil(util / _limite_s(h) - 1e-6))
        if util / (n - 1) < fi / 1000 + 0.025:
            continue
        m1 = mk[0] + par.psi1 * max(mk[1], mk[2])
        wk = _wk([(m1 / p, 0.0)], h, d, fi, n * area_barra(fi) / p, fck, fyk)
        if wk > par.wk_limite:
            continue
        vrd1 = dmu.vrd1_laje(d, n * area_barra(fi) / 1e4, fck, 1.4, bw=p)["VRd1"]
        if vd > vrd1:
            r.recusas.append("Degrau: força cortante acima da resistente sem estribos (19.4.1), aumente a espessura")
        if tor.interacao > 1:
            r.recusas.append("Degrau: torção da carga na ponta acima da resistente, aumente a espessura")
        inf_nec = max(asl, 0.2 * nec)
        return Degrau(gn, md, vd, td, nec, n, fi, max(2, math.ceil(inf_nec / area_barra(6.3))), 6.3, fe, round(s, 3), vrd1, wk)
    r.recusas.append("Degrau: nenhuma armadura atende na raiz, aumente a espessura")
    return None


def ligacao_do_degrau(e: an.EscadaEspecial, par: Parametros) -> tuple[int, float, float] | None:
    """Viga central: (número, bitola, área calculada ÷ efetiva) dos U que prendem cada degrau à viga (hipóteses da D-2722), por ramo:
    - tombamento em torno do eixo da viga, com a acidental de um lado ou os 2,5 kN na ponta, sem descontar as permanentes;
    - deslizamento na junta inclinada, V = P·sen α, com μ = 0,6 (EN 1992-1-1, 6.2.5) e só a armadura;
    - mínimo de máx(0,2·fctm/fywk·b; 1,5 cm²/m) no comprimento da junta (17.4.1.1.1 e 18.3.7)."""
    b, bv, p, h = e.largura, e.viga_b, e.piso, e.espelho
    u, fyd = math.hypot(p, h) / p, min(par.fyk, 500.0) / 11.5                 # kN/cm²
    md = GAMA_F * max(e.acidental * p * (b / 2) * (b / 4), vi.CARGA_NO_DEGRAU * b / 2)
    peso = an.GAMA * (e.espessura * b * p + bv * h * p / 2) + e.revestimento * b * p
    vd = GAMA_F * (peso + max(e.acidental * b * p, vi.CARGA_NO_DEGRAU)) * (h / p) / u
    taxa = max(0.2 * vf.concreto(e.fck).fctm / min(par.fyk, 500.0) * bv * 1e4, 1.5)           # cm²/m
    for fi, n in itertools.product((6.3, 8.0, 10.0), (2, 3)):
        z = 0.9 * (bv - par.cobrimento_viga - fi / 2000)
        calc = md / z / fyd + vd / (0.6 * fyd) / 2
        if n * area_barra(fi) >= max(calc, taxa * p * u / 2) - 1e-9:
            return n, fi, calc / (n * area_barra(fi))
    return None


def casos_da_carga_no_degrau(e: an.EscadaEspecial, m: an.Malha) -> list[list[dict[str, float]]]:
    """Esforços da viga (`vista.esforcos_da_viga`) com 2,5 kN na ponta de cada degrau, um de cada vez. O degrau só leva a carga
    à viga: a força e o momento dela no nó do degrau."""
    from estructo.analitico.solver import nucleo as nu
    braco = e.viga_b / 2 + vao_do_degrau(e)
    mod, saida = an.modulo(e), []
    base = an._problema(e, m, "Q")
    ids = {no: i for i, no in enumerate(m.viga)}
    barras = an._barras(e, m, an.CASO_UM_LADO, mod)
    for b in barras:
        b.i, b.j, b.q = ids[b.i], ids[b.j], (0.0, 0.0, 0.0)
    for k in range(1, len(m.viga) - 1):
        p = nu.Problema([m.nos[i] for i in m.viga], barras,
                        restricoes={ids[no]: x for no, x in base.restricoes.items() if no in ids},
                        cargas={k: (0.0, 0.0, -vi.CARGA_NO_DEGRAU, vi.CARGA_NO_DEGRAU * braco, 0.0, 0.0)})     # à direita: y = −braço
        u = nu.resolver(p)
        saida.append(vi.esforcos_da_viga(m, an.ResultadoCaso(np.zeros((0, 6)), np.zeros((0, 8)), {}, 0.0,
                                                               [np.array(x) for x in u.esforcos])))
    return saida


def esforcos_de_projeto_da_viga(e, m, casos, gamas=(GAMA_F, 1.0), gama_q: float = GAMA_F) -> list[dict[str, float]]:
    """Todas as seções da viga em todas as combinações (ELU por padrão): G com a acidental cheia, de um lado (viga central) e
    2,5 kN em cada degrau."""
    vigas = {c: vi.esforcos_da_viga(m, r) for c, r in casos.items()}
    variaveis = [vigas[c] for c in vigas if c != "G"] + casos_da_carga_no_degrau(e, m)
    return [{k: gg * a[k] + gama_q * b[k] for k in a} for gg in gamas for v in variaveis for a, b in zip(vigas["G"], v)]


def _barras_da_viga(e, par, op, fe) -> list[tuple[float, float, float]]:
    """(x, y, bitola) de (n_inf, ø_inf, n_sup, ø_sup, n_lat, ø_lat)."""
    n1, f1, n2, f2, n3, f3 = op
    c = par.cobrimento_viga + fe / 1000
    saida = []
    for n, fi, sinal in ((n1, f1, -1), (n2, f2, 1)):
        x = e.viga_b / 2 - c - fi / 2000
        saida += [(-x + 2 * x * i / (n - 1), sinal * (e.viga_h / 2 - c - fi / 2000), fi) for i in range(n)]
    y = e.viga_h / 2 - c - max(f1, f2) / 2000
    saida += [(lado * (e.viga_b / 2 - c - f3 / 2000), -y + 2 * y * (i + 1) / (n3 + 1), f3) for i in range(n3) for lado in (-1, 1)]
    return saida


def _wk_da_viga(e, par, op, fe: float, fatia: float, freq) -> float:
    """O maior wk das duas faces na combinação frequente, com N e sem a parte da armadura que a torção leva."""
    n1, f1, n2, f2 = op[:4]
    b, h, pior = e.viga_b, e.viga_h, 0.0
    for n, fi, sinal in ((n1, f1, 1), (n2, f2, -1)):
        d = h - par.cobrimento_viga - (fe + fi / 2) / 1000
        pontos = pdim.pareto([(max(0.0, sinal * p["m"]) / b, max(0.0, p["n"]) / b) for p in freq])
        pior = max(pior, _wk(pontos, h, d, fi, n * (area_barra(fi) - fatia) / b, e.fck, par.fyk))
    return pior


def _viga(e, par, m, casos, r: Resultado) -> Viga | None:
    """A torção leva Asl/ue por comprimento do contorno (17.5.1.6 b): sai da área das barras antes da flexão composta."""
    pts = esforcos_de_projeto_da_viga(e, m, casos)
    b, h = 100 * e.viga_b, 100 * e.viga_h
    conc = vf.concreto(e.fck)
    mx = {k: max(abs(p[k]) for p in pts) for k in pts[0]}
    try:
        for fe in (x for x in (6.3, 8.0, 10.0) if x >= min(par.estribo_viga, 10.0) - 1e-9):
            c1 = 100 * par.cobrimento_viga + fe / 10 + 0.8
            cort = vc.dimensionar(b, h - c1, conc, mx["v"])
            lat = vc.dimensionar(h, b - c1, conc, mx["v_lat"])
            tor = vt.dimensionar(b, h, conc, 100 * mx["t"], 45.0, c1, cortante=cort) if mx["t"] > 1e-6 else None
            interacao = (tor.interacao if tor else mx["v"] / cort.vrd2) + mx["v_lat"] / lat.vrd2
            est = vt.estribos(cort, tor, fe, 2, 100 * par.cobrimento_viga)
            ramo_h = (tor.a90 if tor else 0.0) + lat.asw_calc / 2                       # os ramos deitados, com V lateral
            serve = area_barra(fe) / est.s >= ramo_h
            if interacao > 1:                              # estribo mais grosso só encolhe a seção vazada
                r.recusas.append("Viga: bielas comprimidas acima do limite (17.7.2.2), aumente a seção")
                return None
            if est.s >= S_ESTRIBO_VIGA and serve:
                break
        else:
            r.recusas.append(f"Viga: estribos ø10 a menos de {S_ESTRIBO_VIGA:g} cm, aumente a seção")
            return None
    except vf.ErroEntrada as erro:
        r.recusas.append(f"Viga: {erro}")
        return None
    asl_u = tor.asl_adotada if tor else 0.0                # cm²/cm do contorno
    perimetro = tor.parede.ue if tor else 0.0
    fila = [tuple(p) for p in _casco(np.array([[p["n"], p["m"], p["m_lat"]] for p in pts]))]
    minima = rho_min_tabela(e.fck) * b * h
    n_lat = max(0, math.ceil((h - 2 * c1) / 20.0 - 1e-6) - 1) if tor or h > 60 else 0    # torção: barras a cada 20 cm no máximo
    pele = vdet.armadura_pele(b, h) or 0.0
    freq = esforcos_de_projeto_da_viga(e, m, casos, (1.0,), par.psi1)
    op = []
    for n1, n2 in itertools.product(range(2, 7), repeat=2):
        for f1, f2 in itertools.product(BITOLAS_VIGA, repeat=2):
            livre = [(b - 2 * (100 * par.cobrimento_viga + est.phi / 10) - n * f / 10) / (n - 1) for n, f in ((n1, f1), (n2, f2))]
            if any(x < max(2.0, f / 10, 1.2 * 1.9) for x, f in zip(livre, (f1, f2))):            # 18.3.2.2, brita 1
                continue
            if min(n1 * area_barra(f1), n2 * area_barra(f2)) < minima or abs(BITOLAS_VIGA.index(f1) - BITOLAS_VIGA.index(f2)) > 2:
                continue
            for f3 in ((8.0, 10.0, 12.5, 16.0) if n_lat else (0.0,)):
                if n_lat and n_lat * area_barra(f3) < pele:
                    continue
                a = n1 * area_barra(f1) + n2 * area_barra(f2) + (2 * n_lat * area_barra(f3) if n_lat else 0.0)
                if a > 0.04 * b * h:                       # 17.3.5.2.4
                    continue
                op.append((round(a, 4), n1 + n2, (n1, f1, n2, f2, n_lat, f3)))
    for _a, _n, x in sorted(op):
        barras = _barras_da_viga(e, par, x, est.phi)
        fatia = asl_u * perimetro / len(barras)
        sobra = [area_barra(f) - fatia for _x, _y, f in barras]
        if min(sobra) <= 0.10:
            continue
        sec = SecaoConcreto.retangular(Concreto(e.fck), e.viga_b, e.viga_h, [
            BarraSecao(px, py, 20 * math.sqrt(a / math.pi), Aco(par.fyk)) for (px, py, _f), a in zip(barras, sobra)])
        if _resiste(sec, fila):
            wk = _wk_da_viga(e, par, x, est.phi, fatia, freq)
            if wk <= par.wk_limite + 1e-9:
                return Viga(*x[:4], n_lat, x[5], est, asl_u * perimetro, aproveitamento_da_secao(sec, fila), interacao, wk, mx)
    r.recusas.append("Viga: nenhuma armadura longitudinal atende, aumente a seção")
    return None


def _flechas_com_viga(e, par, m, casos, r: Resultado) -> list[Flecha]:
    """Na combinação quase permanente: a viga (flexão, com Branson na seção mais carregada) e a ponta do degrau do meio em relação à
    viga: o giro dela (torção fissurada: 15 % de GJ, acima do torçor de fissuração) e a flecha do degrau, com a acidental ou os
    2,5 kN."""
    af = _alfa_f(par)
    c = an.combinar(casos, {"G": 1.0, "Q": par.psi2})
    v = vi.esforcos_da_viga(m, c)
    mm, nn = max(abs(x["m"]) for x in v), max(0.0, max(x["n"] for x in v))
    vg = r.viga
    dv = e.viga_h - par.cobrimento_viga - (vg.estribos.phi + vg.bitola_inf / 2) / 1000
    kv = fator_de_rigidez(mm, nn, e.viga_b, e.viga_h, dv, min(vg.n_inf * area_barra(vg.bitola_inf), vg.n_sup * area_barra(vg.bitola_sup)),
                          e.fck)
    u = c.deslocamentos
    k = min(m.viga, key=lambda no: u[no, 2])
    viga = max(0.0, -float(u[k, 2])) * kv
    vao = comprimento_em_planta(e)
    saida = [Flecha("Viga", viga, viga * (1 + af), vao / par.limite_flecha, kv, af)]
    l = vao_do_degrau(e)
    braco = l + e.viga_b / 2
    a, per = e.viga_b * e.viga_h, 2 * (e.viga_b + e.viga_h)
    he = a / per
    tr = 2 * (e.viga_b - he) * (e.viga_h - he) * he * 0.7 * 1000 * mat.resistencia_tracao_media(e.fck, "NBR 6118:2023")
    um_lado = an.combinar(casos, {"G": 1.0, an.CASO_UM_LADO: par.psi2}) if an.CASO_UM_LADO in casos else c
    t = max(abs(x["t"]) for x in vi.esforcos_da_viga(m, um_lado))
    kt = 1.0 if t <= tr else 1 / 0.15
    rara = an.combinar(casos, {"G": 1.0, an.CASO_UM_LADO if an.CASO_UM_LADO in casos else "Q": 1.0})
    fissura_na_rara = t <= tr < max(abs(x["t"]) for x in vi.esforcos_da_viga(m, rara))
    giro = float(max(abs(um_lado.deslocamentos[no, 3]) for no in m.viga)) * braco * kt
    dg = r.degrau
    p = e.piso
    g, q = (an.GAMA * e.espessura + e.revestimento) * p, e.acidental * p
    mg, mq, mp = g * l * l / 2, par.psi2 * q * l * l / 2, par.psi2 * vi.CARGA_NO_DEGRAU * l
    msd = mg + max(mq, mp)
    dd = e.espessura - par.cobrimento - (dg.bitola_estribo + dg.bitola / 2) / 1000
    kd = fator_de_rigidez(msd, 0.0, p, e.espessura, dd, dg.n * area_barra(dg.bitola), e.fck)
    deg = max(mg / 4 + mq / 4, mg / 4 + mp / 3) * l * l / (an.modulo(e) * p * e.espessura ** 3 / 12) * kd   # M·l²/4EI e P·l³/3EI
    ponta = giro + deg                                     # em relação à viga
    if fissura_na_rara:
        cm = f"{100 * (giro / 0.15 + deg) * (1 + af):.1f} cm (limite {200 * l / par.limite_flecha:.1f} cm)".replace(".", ",")
        r.avisos.append("A torção da viga passa da de fissuração com a acidental inteira. Se a viga já tiver fissurado, a flecha total da "
                        f"ponta do degrau chega a {cm}; a verificada usa a viga sem fissura de torção")
    saida.append(Flecha("Ponta do degrau", ponta, ponta * (1 + af), 2 * l / par.limite_flecha, max(kd, kt), af))
    return saida


# --------------------------------------------------------------------------------------------------------------- entrada
def dimensionar(e: an.EscadaEspecial, par: Parametros | None = None, malha: an.Malha | None = None) -> Resultado:
    par = par or Parametros()
    par.validar()
    an.validar(e)
    if min(e.espessura, e.espessura_de("Patamar")) <= 2 * par.cobrimento + 0.02:
        raise an.ErroEscada("espessura: pequena para o cobrimento das duas faces")
    if malha is None:
        com_viga = e.tipo in an.COM_VIGA
        malha = an.gerar_malha(e, an.tamanho_da_malha(e) if com_viga else an.tamanho_da_malha(e, e.espessura / 2, ELEMENTOS_ALVO))
    m = malha
    if e.tipo in an.COM_VIGA:
        _m, casos = an.analisar(e, m)
        r = Resultado(e, par)
        if e.viga_b <= 2 * par.cobrimento_viga + 0.04:
            raise an.ErroEscada("viga: estreita para o cobrimento")
        r.degrau, r.viga = _degrau(e, par, r), _viga(e, par, m, casos, r)
        if r.degrau and r.viga:
            r.flechas = _flechas_com_viga(e, par, m, casos, r)
    else:
        if min(e.largura, e.b2) < 5 * e.espessura:
            raise an.ErroEscada("largura menor que 5 vezes a espessura: a escada deixa de ser laje (19.4.1) e pede estribos de viga")
        partes = list(an.partes_da_acidental(e, m))
        _m, casos = an.analisar(e, m, casos=("G", *partes))
        r = _dimensionar_laje(e, par, m, casos, partes)
        if e.tipo in ("Em L", "Em U") and "Apoiado" in (e.apoio_pe, e.apoio_topo) or e.patamar_apoiado:
            r.avisos.append("Escada com ponta ou patamar apoiado: os momentos transversais e os cortantes por metro não têm "
                            "confirmação externa (D-2725); confira as armaduras transversais")
        if max(x.mean() for f in m.faixas for x in _tamanhos(m, f)) > 0.75 * e.espessura:
            r.avisos.append("Escada grande: a malha passou de 3/4 da espessura e os esforços junto dos cantos saem menores que os reais")
    for f in r.flechas:
        if not f.ok:
            r.recusas.append(f"{f.nome}: flecha de {100 * f.total:.2f} cm acima do limite de {100 * f.limite:.2f} cm".replace(".", ","))
    return r
