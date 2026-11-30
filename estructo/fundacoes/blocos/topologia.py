"""Q.5g3 B5: otimização topológica do bloco sobre a malha do sólido (R5), só para comparar com a treliça (B3). Sem Qt;
kN, m, kPa.

Método SIMP (Bendsøe e Sigmund, *Topology Optimization: Theory, Methods and Applications*, Springer, 2003, 1.2):
- cada elemento do sólido tem densidade ρe ∈ [ρmin, 1]; o módulo é Ee = Emin + ρ̃e^p·(E0 − Emin), com p = 3 e
  Emin = 1e-9·E0 (Andreassen et al., «Efficient topology optimization in MATLAB using 88 lines of code», Struct.
  Multidisc. Optim. 43, 2011, eq. 1);
- objetivo: menor flexibilidade c = Fᵀ·u (rigidez máxima) com o volume de concreto limitado a uma fração f do bloco,
  Σ ve·ρ̃e ≤ f·V (ve: volume do elemento; a malha do sólido não é uniforme);
- sensibilidade ∂c/∂ρ̃e = −p·ρ̃e^(p−1)·(E0 − Emin)·ueᵀ·ke⁰·ue (ke⁰: rigidez do elemento com E = 1); a de volume é ve;
- filtro de densidade de raio r (Bruns e Tortorelli, 2001; Andreassen et al., 2011, eq. 8): ρ̃ = H·ρ / ΣH, com
  Hei = max(0, r − dist(e, i)), e a regra da cadeia nas sensibilidades;
- atualização pelo critério de otimalidade (OC, Bendsøe e Sigmund, 2003, 1.2.1) com passo 0,2 e o multiplicador do
  volume por bisseção.

Hipóteses (só comparação, não vão ao dimensionamento nem à memória):
- carga: os esforços dos pilares da combinação, sem o peso próprio (força de volume que dependeria da densidade);
- elementos com nó na seção do pilar ou no disco de uma estaca ficam cheios (ρ = 1, regiões de introdução de carga);
- ligações e molas das estacas iguais às do R5 (`solido.preparar`, D-438): só o concreto muda de rigidez.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import sparse

from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento

PENAL = 3.0
E_MIN = 1e-9
MOVE = 0.2
RHO_MIN = 1e-3


@dataclass
class ProblemaTopologia:
    """O sólido montado para a otimização: rigidez dos elementos com E = 1, ligações e molas fixas."""
    sistema: so.Sistema
    linhas: np.ndarray                 # COO da rigidez dos elementos (gl completos)
    colunas: np.ndarray
    valores: np.ndarray                # ke⁰ com E = 1
    dono: np.ndarray                   # elemento de cada entrada do COO
    gl: np.ndarray                     # (ne, 60) gl completos de cada elemento
    ke: list                           # ke⁰ de cada elemento (por grupo de tamanho, compartilhada)
    volumes: np.ndarray                # m³
    centros: np.ndarray                # (ne, 3)
    passivos: np.ndarray               # bool: elemento sempre cheio
    K_extra: object                    # molas horizontais das estacas (completa)
    K_molas: object                    # molas axiais e de rotação (reduzida)
    grupos: list = field(default_factory=list)     # (ke⁰, índices dos elementos) por tamanho de célula

    def matriz(self, rho_f: np.ndarray):
        """Rigidez reduzida com as densidades filtradas `rho_f`."""
        s = self.sistema
        e = E_MIN + rho_f ** PENAL * (1.0 - E_MIN)
        n = 3 * len(s.malha.nos)
        K = sparse.csr_matrix((self.valores * (s.modulo * e[self.dono]), (self.linhas, self.colunas)), shape=(n, n))
        return (s.T.T @ (K + self.K_extra) @ s.T + self.K_molas).tocsr()


def preparar(bloco: Bloco, passo: float | None = None) -> ProblemaTopologia:
    s = so.preparar(bloco, passo)
    m = s.malha
    ne = len(m.elementos)
    gl = (3 * m.elementos[:, :, None] + np.arange(3)).reshape(ne, 60)
    kes = []
    for e in range(ne):
        dx, dy, dz = m.tamanho(e)
        kes.append(so.rigidez_caixa(round(dx, 9), round(dy, 9), round(dz, 9), 1.0, s.nu))
    linhas = np.repeat(gl, 60, axis=1).ravel()
    colunas = np.tile(gl, (1, 60)).ravel()
    valores = np.concatenate([k.ravel() for k in kes])
    dono = np.repeat(np.arange(ne), 3600)
    volumes = np.array([np.prod(m.tamanho(e)) for e in range(ne)])
    centros = np.array([np.add(m.origem(e), np.multiply(m.tamanho(e), 0.5)) for e in range(ne)])
    escravos = np.zeros(len(m.nos), dtype=bool)
    escravos[list(s.donos)] = True
    passivos = escravos[m.elementos].any(axis=1)
    n = 3 * len(m.nos)
    K0 = sparse.csr_matrix((valores * s.modulo, (linhas, colunas)), shape=(n, n))
    K_extra = (s.K - K0).tocsr()
    K_extra.eliminate_zeros()
    K_molas = (s.Kr - s.T.T @ s.K @ s.T).tocsr()
    K_molas.data[np.abs(K_molas.data) < 1e-6 * s.modulo] = 0.0       # resto de arredondamento da subtração
    K_molas.eliminate_zeros()
    por_k: dict = {}
    for e, k in enumerate(kes):
        por_k.setdefault(id(k), (k, []))[1].append(e)
    grupos = [(k, np.array(es)) for k, es in por_k.values()]
    return ProblemaTopologia(s, linhas, colunas, valores, dono, gl, kes, volumes, centros, passivos, K_extra, K_molas,
                             grupos)


def filtro(centros: np.ndarray, raio: float):
    """H normalizado por linha (ρ̃ = H·ρ), Hei = max(0, r − dist) (Andreassen et al., 2011, eq. 8)."""
    from scipy.spatial import cKDTree
    arv = cKDTree(centros)
    D = arv.sparse_distance_matrix(arv, raio, output_type="coo_matrix")
    H = sparse.coo_matrix((raio - D.data, (D.row, D.col)), shape=(len(centros),) * 2).tolil()
    H.setdiag(raio)                         # a distância 0 do próprio elemento pode vir ou não na matriz esparsa
    H = H.tocsr()
    soma = np.asarray(H.sum(axis=1)).ravel()
    return sparse.diags(1.0 / soma) @ H


def cargas(p: ProblemaTopologia, carga: Carregamento) -> np.ndarray:
    """Vetor reduzido só com os esforços dos pilares (hipótese do cabeçalho: sem o peso próprio)."""
    from dataclasses import replace
    return so.forcas_reduzidas(p.sistema, replace(carga, com_peso_proprio=False))


def flexibilidade(p: ProblemaTopologia, rho_f: np.ndarray, F: np.ndarray):
    """(c, ∂c/∂ρ̃, u completo) com as densidades filtradas."""
    K = p.matriz(rho_f)
    ur = so.resolver(K, F)
    u = p.sistema.T @ ur
    ue = u[p.gl]                                                         # (ne, 60)
    ce = np.zeros(len(ue))
    for k, es in p.grupos:                                               # ueᵀ·ke⁰·ue por grupo de tamanho
        ce[es] = np.einsum("ei,ij,ej->e", ue[es], k, ue[es])
    ce *= p.sistema.modulo
    c = float(F @ ur)
    dc = -PENAL * rho_f ** (PENAL - 1) * (1.0 - E_MIN) * ce
    return c, dc, u


@dataclass
class ResultadoTopologia:
    bloco: Bloco
    malha: object
    densidade: np.ndarray            # ρ̃ final por elemento (filtrada)
    passivos: np.ndarray
    fracao: float
    historico: list = field(default_factory=list)     # flexibilidade c (kN·m) por iteração
    iteracoes: int = 0
    convergiu: bool = False
    avisos: list = field(default_factory=list)

    def cheios(self, limite: float = 0.5) -> np.ndarray:
        """Índices dos elementos com ρ̃ ≥ `limite` (o desenho da topologia)."""
        return np.flatnonzero(self.densidade >= limite)


def otimizar(bloco: Bloco, carga: Carregamento, fracao: float = 0.3, raio: float | None = None,
             passo: float | None = None, max_iter: int = 60, tol: float = 0.01,
             problema: ProblemaTopologia | None = None) -> ResultadoTopologia:
    """SIMP com filtro de densidade e OC (cabeçalho). Para quando a maior mudança de ρ numa iteração fica abaixo de
    `tol` ou em `max_iter`. `raio` padrão: 1,5 × o passo da malha."""
    if not 0.05 <= fracao <= 0.95:
        raise ValueError("fração de volume da otimização entre 0,05 e 0,95")
    p = problema or preparar(bloco, passo)
    raio = raio or 1.5 * (passo or so.passo_padrao(bloco))
    H = filtro(p.centros, raio)
    F = cargas(p, carga)
    if not np.any(F):
        raise ValueError("combinação sem esforços nos pilares: nada a otimizar")
    v = p.volumes
    ativo = ~p.passivos
    V_alvo = fracao * v.sum()
    v_passivo = float(v[p.passivos].sum())
    inicial = min(1.0, max(RHO_MIN, (V_alvo - v_passivo) / max(float(v[ativo].sum()), 1e-30)))
    rho = np.where(p.passivos, 1.0, inicial)          # começa uniforme, já no volume pedido
    hist, convergiu, it = [], False, 0
    avisos = ["B5 só para comparar: não dimensiona nem vai à memória (ADR-0010, D.1)",
              "carga só dos pilares, sem o peso próprio; regiões do pilar e das estacas cheias (hipótese, Q.5g3)"]
    if v_passivo > V_alvo:
        avisos.append("o volume das regiões cheias já passa da fração pedida: a otimização só pode esvaziar o resto")
    for it in range(1, max_iter + 1):
        rho_f = H @ rho
        rho_f[p.passivos] = 1.0
        c, dc, _u = flexibilidade(p, rho_f, F)
        hist.append(c)
        dc = H.T @ dc                                                    # regra da cadeia do filtro (H simétrico)
        dv = H.T @ v
        lo, hi = 0.0, 1e9 * max(1.0, float(np.max(-dc / dv)))
        novo = rho
        while (hi - lo) / max(hi + lo, 1e-30) > 1e-4:
            lam = 0.5 * (lo + hi)
            be = np.sqrt(np.maximum(-dc, 0.0) / (lam * dv))
            novo = np.clip(rho * be, np.maximum(RHO_MIN, rho - MOVE), np.minimum(1.0, rho + MOVE))
            novo[p.passivos] = 1.0
            vol = float(v @ np.where(p.passivos, 1.0, H @ novo))
            if vol > V_alvo:
                lo = lam
            else:
                hi = lam
        mudanca = float(np.max(np.abs(novo[ativo] - rho[ativo]))) if ativo.any() else 0.0
        rho = novo
        if mudanca < tol:
            convergiu = True
            break
    rho_f = H @ rho
    rho_f[p.passivos] = 1.0
    if not convergiu:
        avisos.append(f"otimização parou em {max_iter} iterações sem convergir (mudança de ρ ≥ {tol})")
    return ResultadoTopologia(bloco, p.sistema.malha, rho_f, p.passivos, fracao, hist, it, convergiu, avisos)


@dataclass(frozen=True)
class BarraNaTopologia:
    tipo: str
    nome: str                        # «nó–nó»
    forca: float                     # kN, tração > 0
    densidade: float                 # ρ̃ média dos elementos a até `raio` do eixo da barra (ponderada pelo volume)


def densidade_nas_barras(top: ResultadoTopologia, trelica, raio: float | None = None) -> list[BarraNaTopologia]:
    """Q.5g3b: para cada barra com força da treliça B3 (`bielas.ResultadoBT`), a densidade média da topologia ao
    longo do eixo dela: perto de 1, a barra passa por onde a otimização pôs material; perto de 0, por onde ela
    esvaziou. Só compara (não muda a treliça). `raio` padrão: o maior lado de célula da malha."""
    m = top.malha
    tam = np.array([m.tamanho(e) for e in range(len(m.elementos))])
    vol = tam.prod(axis=1)
    centros = np.array([m.origem(e) for e in range(len(m.elementos))]) + tam / 2
    raio = raio or float(tam.max())
    mod = trelica.modelo
    saida = []
    for r in trelica.barras:
        if abs(r.forca) < 1e-6 or not r.barra.ativa:
            continue
        a, b = np.asarray(mod.nos[r.barra.i].xyz, float), np.asarray(mod.nos[r.barra.j].xyz, float)
        ab = b - a
        t = np.clip(((centros - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        perto = np.linalg.norm(centros - (a + t[:, None] * ab), axis=1) <= raio
        if not perto.any():
            continue
        rho = float(vol[perto] @ top.densidade[perto] / vol[perto].sum())
        saida.append(BarraNaTopologia(r.barra.tipo, f"{mod.nos[r.barra.i].id}–{mod.nos[r.barra.j].id}", r.forca,
                                      rho))
    return saida
