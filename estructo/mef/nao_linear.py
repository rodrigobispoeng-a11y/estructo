"""MET.11: análise não linear do material na calculadora de elementos finitos. Sem Qt; numpy e scipy.

A carga da combinação sobe em passos até o valor de projeto, ou até a deformação plástica chegar ao limite. Cada passo é
equilibrado por Newton com a tangente consistente e busca linear (Crisfield, *Non-linear Finite Element Analysis of Solids and
Structures*, 1991, cap. 9). Deslocamentos pequenos. As parcelas não lineares têm `gl`, `avaliar(u, matriz)` e `aceitar()`: aqui a
casca elastoplástica; todo o resto do modelo (barras, molas, apoios, áreas sem aço dado) segue elástico.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from estructo.analitico.solver import nucleo as nu
from estructo.mef import analise as an
from estructo.mef import flambagem as fb
from estructo.mef import malha as mm
from estructo.mef import plasticidade as pl
from estructo.mef.frontal import Frentes
from estructo.mef.modelo import PLANO, Modelo, ModeloInvalido

LIMITE_PLASTICO = 0.05                      # deformação plástica equivalente (EN 1993-1-5, C.8)
LIMITE = "deformação plástica no limite"
SEM_EQUILIBRIO = "sem equilíbrio para mais carga"
TOL, ITERACOES, PASSOS, MENOR_PASSO = 1e-6, 16, 400, 1e-3
# Achar quais pontos de contato fecham pode levar mais iterações, e dividir a carga não ajuda: segue quem já chegou perto do equilíbrio
# e quem parte do zero, onde nada escoou ainda e a resposta só muda de escala com a carga.
ITERACOES_PERTO, PERTO = 40, 0.02
# Busca de cada passo: avaliações, sem montar a matriz, e a parcela de du·r com que ela se contenta.
BUSCAS, FOLGA_BUSCA = 12, 0.5
# Direção de Newton pelo gradiente conjugado: a folga dela e as iterações, que custam juntas menos que uma fatoração.
TOL_DIRECAO, GRADIENTES = 1e-3, 14


@dataclass
class Etapa:
    """Um estado em equilíbrio no caminho da carga."""
    fator: float
    u: np.ndarray                                            # (nós, 6)
    deformacao_plastica: np.ndarray                          # como em `Resultado`
    von_mises: np.ndarray
    ligadores: np.ndarray | None                             # (n, 3), kN
    reacoes: np.ndarray                                      # (nós, 6), kN e kN·m


@dataclass
class Resultado:
    modelo: Modelo
    malha: mm.MalhaGerada
    fator: float                                             # parte da carga da combinação que a estrutura leva (1 = toda)
    parada: str                                              # por que parou antes da carga pedida, ou vazio
    u: np.ndarray                                            # (nós, 6), m e rad
    reacoes: np.ndarray                                      # (nós, 6), kN e kN·m
    deformacao_plastica: np.ndarray                          # (m, 4 pontos de Gauss, 2): faces −3 e +3
    von_mises: np.ndarray                                    # (m, 4, 2), kN/m²
    historico: list[tuple[float, float, float]] = field(default_factory=list)      # (fator, maior deslocamento, maior εp)
    trajeto: list[Etapa] = field(default_factory=list)       # cada passo aceito, com as sondas antes do primeiro
    flambagem: list[tuple[float, np.ndarray]] = field(default_factory=list)        # (fator sobre a carga pedida, forma), do menor para o maior


class Sistema:
    """Os GL livres com a parcela linear fixa e as não lineares, somadas num padrão fixo de matriz (CSC). `em_frentes`: fatora por `frontal`, mais
    rápido na matriz simétrica (MT.1); onde ela não é definida positiva, segue a fatoração de sempre."""

    def __init__(self, s: an.Montagem, parcelas: list, f: np.ndarray, em_frentes: bool = False) -> None:
        self.s, self.parcelas, self.f, self.n = s, parcelas, f, len(f)
        self.zero = [p.avaliar(np.zeros(self.n), True)[1] for p in parcelas]
        inicial = sum((an._espalhar(p.gl, k, self.n) for p, k in zip(parcelas, self.zero) if getattr(p, "no_modelo", True)),
                      sp.csr_matrix((self.n, self.n)))
        self.lu, self.aproveitar = None, True                                   # a última fatoração da tangente e se vale tentar com ela
        self.resto = (s.K - inicial).tocsr()                                    # todos os GL, para as reações
        nl, nn = len(s.il), self.n // 6
        c, no = s.kl.tocoo(), s.il // 6
        pos = np.empty(nn, int)
        blocos = _dissecar(s.g.nos, sp.coo_matrix((np.ones(c.nnz), (no[c.row], no[c.col])), shape=(nn, nn)).tocsr())
        pos[np.concatenate(blocos)] = np.arange(nn)
        ordem = np.argsort(6 * pos[no] + s.il % 6)
        self.il = il = s.il[ordem]
        self.base = (s.kl[ordem][:, ordem] - inicial[il][:, il]).tocsr()                         # livres, com as molas dos apoios
        novo = np.full(self.n, -1)
        novo[il] = np.arange(nl)
        li = np.concatenate([np.repeat(novo[p.gl], p.gl.shape[1], axis=1).ravel() for p in parcelas])
        co = np.concatenate([np.tile(novo[p.gl], (1, p.gl.shape[1])).ravel() for p in parcelas])
        self.ok = np.flatnonzero((li >= 0) & (co >= 0) & np.concatenate([_podem(p).ravel() for p in parcelas]))
        b = self.base.tocoo()
        chave, self.pos = np.unique(np.concatenate([co[self.ok], b.col]).astype(np.int64) * nl
                                    + np.concatenate([li[self.ok], b.row]), return_inverse=True)
        self.ind, self.ptr, self.fixo = chave % nl, np.searchsorted(chave // nl, np.arange(nl + 1)), b.data
        self.frentes = Frentes(self.ind, self.ptr, np.searchsorted(pos[il // 6], np.cumsum([0, *map(len, blocos)]))) if em_frentes else None

    def avaliar(self, u: np.ndarray, matriz: bool = True):
        """(forças internas nos livres, tangente dos livres ou None)."""
        fi, ks = np.zeros(self.n), []
        for p in self.parcelas:
            f, k = p.avaliar(u, matriz)
            fi += np.bincount(p.gl.ravel(), f.ravel(), self.n)
            ks.append(k)
        self.interna = fi
        fl = fi[self.il] + self.base @ u[self.il]
        return fl, self.matriz(ks) if matriz else None

    def matriz(self, ks: list) -> sp.csc_matrix:
        v = np.concatenate([np.concatenate([k.ravel() for k in ks])[self.ok], self.fixo])
        return sp.csc_matrix((np.bincount(self.pos, v, len(self.ind)), self.ind, self.ptr))

    def direcao(self, K: sp.csc_matrix, r: np.ndarray) -> np.ndarray | None:
        """A direção de Newton. De uma iteração para outra poucos pontos mudam de estado: a última fatoração serve de precondicionador do
        gradiente conjugado (Saad, 2003, algoritmo 9.1), e só quando ele não basta a matriz é fatorada de novo."""
        if self.lu is not None and self.aproveitar:
            x, falta = np.zeros_like(r), r
            z = self.lu.solve(falta)
            p, rz, alvo = z, falta @ z, TOL_DIRECAO * np.linalg.norm(r)
            for _ in range(GRADIENTES):
                Kp = K @ p
                pKp = p @ Kp
                if not (rz > 0 and pKp > 0):                             # fora do caso definido positivo (ou não finito)
                    break
                x, falta = x + rz / pKp * p, falta - rz / pKp * Kp
                if np.linalg.norm(falta) <= alvo:
                    return x
                z = self.lu.solve(falta)
                rz, antes = falta @ z, rz
                p = z + rz / antes * p
        self.aproveitar = not (self.lu is not None and self.aproveitar)          # não bastou agora: a próxima fatora direto
        self.lu = self.frentes.fatorar(K.data) if self.frentes is not None else None
        if self.lu is None:
            self.lu = _fatorar(K)
        x = None if self.lu is None else self.lu.solve(r)
        return x if x is not None and np.isfinite(x).all() else None

    def equilibrar(self, u: np.ndarray, P: float, do_zero: bool = False) -> np.ndarray | None:
        """Os deslocamentos em equilíbrio com P·f, partindo de `u`, ou None. `do_zero`: nada foi aceito ainda."""
        alvo, il = P * self.f[self.il], self.il
        escala = np.linalg.norm(alvo)
        fi, K = self.avaliar(u)
        r = alvo - fi
        nr = np.linalg.norm(r)
        for volta in range(ITERACOES_PERTO):
            if volta >= ITERACOES and nr > PERTO * escala and not do_zero:
                return None
            if nr <= TOL * escala:
                return u if all(getattr(p, "convergiu", True) for p in self.parcelas) else None      # o equilíbrio interno também vale
            du = self.direcao(K, r)
            if du is None:
                return None
            giro = du @ r
            # busca pela energia (Crisfield, 9.2): g(a) = du·r(a) cai com `a`, e a energia é mínima em g = 0. O passo inteiro quase
            # sempre serve; quando o contato fecha ou abre no caminho, a raiz é procurada por falsa posição (Illinois).
            a, esq, dir_ = 1.0, (0.0, giro), None
            for _ in range(BUSCAS):
                ut = u.copy()
                ut[il] += a * du
                ft, Kt = self.avaliar(ut, a == 1.0)
                g = du @ (alvo - ft)
                if abs(g) <= FOLGA_BUSCA * abs(giro):
                    break
                if g > 0:
                    if dir_ is None:                                     # a energia ainda cai no passo inteiro: basta ele
                        break
                    if esq[0] > 0:
                        dir_ = dir_[0], dir_[1] / 2
                    esq = a, g
                else:
                    if dir_ is not None and esq[0] == 0.0:
                        esq = 0.0, esq[1] / 2
                    dir_ = a, g
                a = esq[0] + (dir_[0] - esq[0]) * esq[1] / (esq[1] - dir_[1])
            u, fi, K = ut, ft, Kt
            if K is None:
                fi, K = self.avaliar(u)
            r = alvo - fi
            nr = np.linalg.norm(r)
        return None

    def aceitar(self) -> None:
        for p in self.parcelas:
            p.aceitar()

    def deformacao(self) -> float:
        return max(p.deformacao() for p in self.parcelas)


def _podem(p) -> np.ndarray:
    """As posições da tangente da parcela que podem deixar de ser zero em algum estado (MT.1)."""
    return p.podem() if hasattr(p, "podem") else np.ones((*p.gl.shape, p.gl.shape[1]), bool)


def _fatorar(K):
    """LU na ordem dada (a da dissecção), com o pivô na diagonal; None se a matriz é singular."""
    try:
        return splu(K, permc_spec="NATURAL", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
    except RuntimeError:
        return None


def _dissecar(nos: np.ndarray, vizinhos: sp.csr_matrix, folha: int = 24) -> list[np.ndarray]:
    """Ordem dos nós por dissecção aninhada (George, 1973) pelas coordenadas: cada parte divide-se em duas por um separador, que vai
    para o fim, um bloco por folha e por separador. Com dezenas de nós por parafuso e o contato entre duas chapas, enche a fatoração quatro
    vezes menos que o grau mínimo."""
    marca = np.zeros(len(nos))
    saida, pilha = [], [(np.arange(len(nos)), False)]
    while pilha:                                                  # em ordem inversa: separador, uma metade, a outra
        k, pronto = pilha.pop()
        melhor = None
        if len(k) > folha and not pronto:
            for x in nos[k].T:
                for q in (0.35, 0.42, 0.5, 0.58, 0.65):
                    lado = x > np.quantile(x, q)
                    if not lado.any():
                        continue
                    marca[k[lado]] = 1.0
                    esq = k[~lado]
                    toca = vizinhos[esq] @ marca > 0
                    marca[k] = 0.0
                    custo = toca.sum() * (1 + abs(q - 0.5))
                    if melhor is None or custo < melhor[0]:
                        melhor = custo, esq[~toca], k[lado], esq[toca]
        if melhor is None or not len(melhor[1]):
            saida.append(k)
        else:
            pilha += [(melhor[1], False), (melhor[2], False), (melhor[3], True)]
    return saida[::-1]


def _cascas(s: an.Montagem, acos: dict[str, pl.AcoPlastico]) -> pl.CascaPlastica:
    m, g = s.m, s.g
    if s.lote is None:
        raise ModeloInvalido("a análise plástica precisa de áreas de aço")
    fy, h = np.zeros((2, len(g.quads)))
    for a in m.areas:
        if a.abertura:
            continue
        esp = m.espessura(a.espessura)
        aco, k = acos.get(esp.material), g.area == a.id
        if aco is None:
            continue
        if esp.espessa:
            raise ModeloInvalido(f"a espessura «{esp.nome}» é de placa espessa: a análise plástica usa a placa fina")
        e = m.material(esp.material).e
        if not (aco.fy > 0 and 0 < aco.et < e):
            raise ModeloInvalido(f"aço «{esp.material}»: o escoamento e a inclinação do patamar têm de ser positivos, e o patamar, menos inclinado que o módulo E")
        fy[k], h[k] = 1000.0 * aco.fy, 1000.0 * aco.et * e / (e - aco.et)
    quais = np.flatnonzero(fy > 0)
    if not len(quais):
        raise ModeloInvalido("nenhuma área é de um aço com escoamento dado")
    return pl.CascaPlastica(s.lote, s.eixos, g.quads, fy, h, quais)


def _fatores(m: Modelo, nome: str, casos: list[str]) -> np.ndarray:
    if nome in casos:
        return np.array([float(c == nome) for c in casos])
    for c in m.combinacoes:
        if c.nome == nome:
            return np.array([c.fatores.get(k, 0.0) for k in casos])
    raise ModeloInvalido(f"não há caso nem combinação «{nome}»")


def calcular(m: Modelo, nome: str, acos: dict[str, pl.AcoPlastico], limite: float = LIMITE_PLASTICO, ate: float = 1.0,
             malha: mm.MalhaGerada | None = None, avanco=None, ligadores=None,
             forcas: np.ndarray | None = None, precisao: float = 0.0, flambar: np.ndarray | None = None, modos: int = 5,
             sondas: tuple[float, ...] = ()) -> Resultado:
    """Leva a combinação (ou o caso) `nome` até `ate` vezes a carga dela. `acos`: nome do material → aço; material fora da lista
    segue elástico. `ligadores` unem as chapas de `malha` (parafusos, soldas e contato);
    `forcas` (6·nós,) somam-se às do caso; `precisao` é o menor passo da carga na procura do limite; com `flambar` (nós que
    não se movem na flambagem), saem os `modos` menores fatores críticos das chapas; `sondas` são frações
    de `ate` que entram no trajeto quando o primeiro passo passa por cima delas, sem mudar o caminho da análise. Para antes quando a deformação plástica chega a `limite` ou quando não há equilíbrio."""
    if m.p_delta:
        raise ModeloInvalido("a análise plástica é em deslocamentos pequenos: desligue o P-Δ")
    if m.tipo == PLANO and m.deformacao_plana:
        raise ModeloInvalido("a análise plástica é em estado plano de tensão: desligue a deformação plana")
    s = an.montar(m, malha, ligadores)
    f = s.F @ _fatores(m, nome, s.casos)
    if forcas is not None:
        f = f + np.where(s.ativo, forcas, 0.0)
    if not np.any(f[s.il]):
        raise ModeloInvalido(f"«{nome}» não tem carga")
    casca = _cascas(s, acos)
    sis = Sistema(s, [casca, *(ligadores.lotes if ligadores is not None else ())], f, em_frentes=True)
    u, du = np.zeros((2, len(f)))
    try:
        du[s.il] = nu._resolver_sistema(s.kl, f[s.il], "auto")[0]      # acusa o mecanismo
    except nu.Mecanismo as erro:
        raise ModeloInvalido(an._mecanismo(erro, s.kl, s.il, s.g)) from erro
    primeiro = casca.ate_escoar(du)
    P, passo, parada, ep, historico = 0.0, min(primeiro * (1 - 1e-9), ate), "", 0.0, [(0.0, 0.0, 0.0)]
    trajeto: list[Etapa] = []

    def etapa(x: float, ux: np.ndarray) -> Etapa:
        return Etapa(x, ux.reshape(-1, 6), *_nas_faces(s, casca), ligadores.forca_tentada() if ligadores is not None else None, _reacoes(s, sis, ux, x))
    menor = max(MENOR_PASSO * passo, precisao * ate)
    for _ in range(PASSOS):
        novo = min(P + passo, ate)
        ut = sis.equilibrar(u + du * (novo - P), novo, P == 0.0)
        if ut is None:
            passo /= 4
            if passo < menor:
                parada = SEM_EQUILIBRIO
                break
            continue
        e1 = sis.deformacao()
        if e1 > limite:                                      # volta e mira o limite
            passo = (novo - P) * min(0.9, max(0.1, 0.99 * (limite - ep) / (e1 - ep)))
            if ep >= 0.98 * limite or passo < menor:
                parada = LIMITE
                break
            continue
        if not trajeto:                                      # o estado ainda é o inicial: cada sonda parte dele e nada se aceita
            for x in (ate * k for k in sondas if ate * k < 0.99 * novo):
                us = sis.equilibrar(trajeto[-1].u.ravel() * (x / trajeto[-1].fator) if trajeto else ut * (x / novo), x)
                if us is not None:
                    trajeto.append(etapa(x, us))
            sis.equilibrar(ut, novo)                         # volta ao passo que se aceita
        trajeto.append(etapa(novo, ut))
        sis.aceitar()
        du = (ut - u) / (novo - P)
        u, P, ep = ut, novo, e1
        historico.append((P, float(np.abs(u.reshape(-1, 6)[:, :3]).max()), ep))
        if avanco:
            avanco(P)
        if P >= ate:
            break
        if len(historico) == 2:
            passo = 0.1 * P
        elif ep < 0.98 * limite:
            passo = 1.5 * (novo - historico[-2][0])
        else:
            parada = LIMITE
            break
    else:
        parada = SEM_EQUILIBRIO
    r = _resultado(m, s, sis, casca, u, P, parada, historico)
    r.trajeto = trajeto
    if flambar is not None and modos and P > 0:
        r.flambagem = [(P * a, forma) for a, forma in fb.fatores(s, casca, sis.parcelas[1:], flambar, modos)]
    return r


def _nas_faces(s, casca) -> tuple[np.ndarray, np.ndarray]:
    """(deformação plástica, von Mises) nas duas faces, da última avaliação."""
    est, _, tensao = casca.tentativa
    ep, vm = np.zeros((2, len(s.g.quads), 4, 2))
    ep[casca.quais], vm[casca.quais] = est.alfa[:, :, -2:], pl.von_mises(tensao)[:, :, -2:]
    return ep, vm


def _reacoes(s, sis, u, P) -> np.ndarray:
    """(nós, 6) com `P` vezes a carga; as forças internas são as da última avaliação, que tem de ser em `u`."""
    R = np.where(s.preso, sis.interna + sis.resto @ u - P * sis.f, 0.0) - np.where(s.ativo, s.mola, 0.0) * u
    return R.reshape(-1, 6)


def _resultado(m, s, sis, casca, u, P, parada, historico) -> Resultado:
    sis.avaliar(u, False)
    ep, vm = _nas_faces(s, casca)
    return Resultado(m, s.g, P, parada, u.reshape(-1, 6), _reacoes(s, sis, u, P), ep, vm, historico)
