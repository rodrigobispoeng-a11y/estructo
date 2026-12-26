"""MF.2: análise linear do modelo da calculadora de elementos finitos. Sem Qt.

K·u = F com barras de pórtico espacial com deformação por cortante (`barras_lote`) e cascas planas de quatro nós
(`cascas_lote`), as formulações padrão do SAP2000; o sistema é o do solver do Estructo (`analitico.solver.nucleo`). A
matriz é fatorada uma vez e cada caso de carga só faz a substituição; as combinações saem por superposição dos casos.

Convenções dos resultados:
- barras, nos eixos locais (x do início para o fim; z local para cima, ou para +X na barra vertical; y = z × x): N > 0
  é tração; My > 0 traciona a face −z (a de baixo, na viga); Vz = dMy/dx; Mz e Vy no outro plano, com a mesma regra;
- áreas, nos eixos 1 e 2 da área (`malha.eixos_da_area`): n > 0 tração, m > 0 traciona a face −3, σ = n/t ∓ 6·m/t²;
- reações: a força do apoio na estrutura, nos eixos globais.

Estado plano de deformação (`Modelo.deformacao_plana`): membrana com E′ = E/(1 − ν²) e ν′ = ν/(1 − ν) (Timoshenko e
Goodier, *Theory of Elasticity*, 3.ª ed., seção 16); a tensão fora do plano, ν·(σ1 + σ2), entra em von Mises.

D-2650: a barra que chega na parede no plano dela só passa parte do momento, pela rotação dos nós da membrana, em valor que
depende da malha (como no SAP2000); a análise avisa. Para engastar, prolongue a barra para dentro da área.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

from estructo.analitico.solver import nucleo as nu
from estructo.mef import barras_lote as bl
from estructo.mef import cascas_lote as cl
from estructo.mef import malha as mm
from estructo.mef import malha_solidos as ms
from estructo.mef import solidos_lote as sl
from estructo.mef.modelo import ATIVOS, CARGAS, ELS, ELU, ESPACIAL, GL, PLACA, PLANO, Hidrostatica, Modelo, ModeloInvalido

ESTACOES = 5                    # seções por trecho de barra nos diagramas
PASSOS_2A = 25                  # soluções por combinação na segunda ordem
NULO = 1e-10                    # autovalor do bloco de rotação do nó, sobre o maior, tomado como nulo
SUPERIOR, MEDIA, INFERIOR = "superior", "média", "inferior"
FACES = {SUPERIOR: 1.0, MEDIA: 0.0, INFERIOR: -1.0}         # superior = +3
ENVOLTORIA_ELU, ENVOLTORIA_ELS = "Envoltória ELU", "Envoltória ELS"
ESFORCOS_BARRA = ("N", "Vy", "Vz", "T", "My", "Mz")

# grandezas das áreas: nome → (rótulo, unidade interna, precisa da face)
GRANDEZAS = {
    "s1": ("Tensão S11 (eixo 1)", "kN/m²", True), "s2": ("Tensão S22 (eixo 2)", "kN/m²", True),
    "s12": ("Tensão S12 (cisalhamento)", "kN/m²", True), "smax": ("Tensão principal máxima", "kN/m²", True),
    "smin": ("Tensão principal mínima", "kN/m²", True), "vm": ("Tensão de von Mises", "kN/m²", True),
    "n1": ("Força N1", "kN/m", False), "n2": ("Força N2", "kN/m", False), "n12": ("Força N12", "kN/m", False),
    "m1": ("Momento M1", "kN·m/m", False), "m2": ("Momento M2", "kN·m/m", False),
    "m12": ("Momento M12", "kN·m/m", False), "q1": ("Cortante Q1", "kN/m", False), "q2": ("Cortante Q2", "kN/m", False),
    "solo": ("Pressão no apoio elástico", "kN/m²", False),
    "u": ("Deslocamento total", "m", False), "ux": ("Deslocamento UX", "m", False),
    "uy": ("Deslocamento UY", "m", False), "uz": ("Deslocamento UZ", "m", False),
}

# grandezas dos sólidos, nos eixos globais
_TENSOES_3D = {"sx": "SXX", "sy": "SYY", "sz": "SZZ", "txy": "SXY", "tyz": "SYZ", "tzx": "SZX"}
GRANDEZAS_SOLIDO = {
    **{k: (f"Tensão {n}", "kN/m²", False) for k, n in _TENSOES_3D.items()},
    "smax": ("Tensão principal máxima", "kN/m²", False), "smin": ("Tensão principal mínima", "kN/m²", False),
    "vm": ("Tensão de von Mises", "kN/m²", False), "solo": GRANDEZAS["solo"], **{k: GRANDEZAS[k] for k in ("u", "ux", "uy", "uz")},
}


@dataclass
class Solidos:
    """Resultado dos sólidos. Os nós de resultado são um por nó da malha e material: a média não atravessa a troca de material."""
    hexas: np.ndarray                                        # (k, 8) nos nós de resultado
    tensoes: np.ndarray                                      # (nós de resultado, 6, casos)
    centro: np.ndarray                                       # (k, 6, casos)
    solo: np.ndarray                                         # (nós da malha, casos), pressão no apoio elástico

    def corte(self, r: "Resultado", fica: np.ndarray) -> "Resultado":
        """O resultado só com os elementos `fica`, com a pele deles à vista."""
        k = np.flatnonzero(fica)
        g = replace(r.malha, hexas=r.malha.hexas[k], solido=r.malha.solido[k])
        p = ms.pele(g.hexas)                                # pela malha: a face entre dois materiais não está à vista
        return replace(r, malha=g, quads=ms.faces_dos_elementos(self.hexas[k])[p],
                       solidos=replace(self, hexas=self.hexas[k], centro=self.centro[k]))


@dataclass
class Resultado:
    modelo: Modelo
    malha: mm.MalhaGerada
    casos: list[str]
    u: np.ndarray                                            # (nós, 6, casos)
    reacoes: np.ndarray                                      # (nós, 6, casos): apoios e molas de ponto
    apoiados: np.ndarray                                     # nós com apoio ou mola
    # áreas: um nó «de resultado» por nó da malha e grupo (mesmo plano, espessura e material): a média não atravessa
    # quina nem troca de espessura
    no: np.ndarray                                           # (g,) nó da malha de cada nó de resultado
    quads: np.ndarray                                        # (m, 4) nos nós de resultado
    esf: np.ndarray                                          # (g, 8, casos), `cascas_lote.ESFORCOS`
    esf_centro: np.ndarray                                   # (m, 8, casos)
    t: np.ndarray                                            # (g,) espessura, m
    nu: np.ndarray                                           # (g,)
    kv: np.ndarray                                           # (g,) kN/m³
    normal: np.ndarray                                       # (g, 3)
    # barras: forças nas seções do trecho
    trecho_f: np.ndarray                                     # (trechos, 12, casos), forças locais nas pontas
    trecho_q: np.ndarray                                     # (trechos, 3, casos), carga local na ponta i, kN/m
    trecho_dq: np.ndarray                                    # (trechos, 3, casos), quanto ela varia até a ponta j
    eixos_barra: np.ndarray                                  # (trechos, 3, 3): x, y e z locais
    equilibrio: np.ndarray                                   # (6, casos): soma das cargas e das reações (deve ser 0)
    carga_total: np.ndarray                                  # (6, casos)
    avisos: list[str] = field(default_factory=list)
    proprias: list[str] = field(default_factory=list)        # combinações com solução própria (P-Δ), nas colunas depois dos casos
    amplificacao: dict[str, float] = field(default_factory=dict)       # maior deslocamento sobre o de primeira ordem
    solidos: Solidos | None = None                           # com eles, `no` e `quads` são os da pele

    @property
    def grandezas(self) -> dict:
        return GRANDEZAS if self.solidos is None else GRANDEZAS_SOLIDO

    # ------------------------------------------------------------------ escolha do caso ou da combinação
    def nomes(self) -> list[str]:
        cs = self.modelo.combinacoes
        env = [n for n, tipo in ((ENVOLTORIA_ELU, ELU), (ENVOLTORIA_ELS, ELS)) if sum(c.tipo == tipo for c in cs) > 1]
        return [*self.casos, *(c.nome for c in cs), *env]

    def envoltoria(self, nome: str) -> list[str]:
        """As combinações da envoltória, ou o próprio nome."""
        tipo = {ENVOLTORIA_ELU: ELU, ENVOLTORIA_ELS: ELS}.get(nome)
        return [c.nome for c in self.modelo.combinacoes if c.tipo == tipo] if tipo else [nome]

    def fatores(self, nome: str) -> np.ndarray:
        colunas = [*self.casos, *self.proprias]
        if nome in colunas:
            return np.array([float(c == nome) for c in colunas])
        for c in self.modelo.combinacoes:
            if c.nome == nome:
                if self.modelo.p_delta:
                    raise ModeloInvalido("com o P-Δ ligado, cada combinação tem a sua solução: calcule de novo")
                return np.array([c.fatores.get(k, 0.0) for k in self.casos])
        raise ModeloInvalido(f"não há resultado para «{nome}»")

    # ------------------------------------------------------------------ nós
    def deslocamentos(self, nome: str) -> np.ndarray:
        return self.u @ self.fatores(nome)

    def reacao(self, nome: str) -> np.ndarray:
        return self.reacoes @ self.fatores(nome)

    # ------------------------------------------------------------------ áreas
    def campo(self, grandeza: str, nome: str, face: str = SUPERIOR) -> np.ndarray:
        """Valor em cada nó de resultado. Na envoltória, o de maior módulo entre as combinações."""
        v = np.array([self._campo(grandeza, n, face) for n in self.envoltoria(nome)])
        return v[0] if len(v) == 1 else np.take_along_axis(v, np.abs(v).argmax(axis=0)[None], 0)[0]

    def _campo(self, grandeza: str, nome: str, face: str) -> np.ndarray:
        f = self.fatores(nome)
        if grandeza in ("u", "ux", "uy", "uz"):
            d = (self.u @ f)[self.no, :3]
            return np.linalg.norm(d, axis=1) if grandeza == "u" else d[:, "xyz".index(grandeza[1])]
        if self.solidos is not None:
            if grandeza == "solo":
                return (self.solidos.solo @ f)[self.no]
            t = self.solidos.tensoes @ f
            if grandeza in sl.TENSOES:
                return t[:, sl.TENSOES.index(grandeza)]
            if grandeza == "vm":
                x, y, z, xy, yz, zx = t.T
                return np.sqrt(((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) / 2 + 3 * (xy ** 2 + yz ** 2 + zx ** 2))
            return np.linalg.eigvalsh(_tensor(t))[:, 2 if grandeza == "smax" else 0]
        if grandeza == "solo":
            w = np.einsum("gi,gi->g", (self.u @ f)[self.no, :3], self.normal)
            return -self.kv * w * np.where(self.normal[:, 2] < -1e-9, -1.0, 1.0)
        e = self.esf @ f
        if grandeza in cl.ESFORCOS:
            return e[:, cl.ESFORCOS.index(grandeza)]
        return _tensao(grandeza, *_tensoes(e, self.t, FACES[face]), self.nu if self._plana() else None)

    def _plana(self) -> bool:
        return self.modelo.tipo == PLANO and self.modelo.deformacao_plana

    def principais(self, nome: str, face: str = SUPERIOR) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """No centro de cada elemento: (σ máx, σ mín, direção global da máxima, direção global da mínima)."""
        if self.solidos is not None:
            w, v = np.linalg.eigh(_tensor((self.solidos.centro @ self.fatores(nome))[ms.pele(self.malha.hexas) // 6]))
            return w[:, 2], w[:, 0], v[:, :, 2], v[:, :, 0]
        e = self.esf_centro @ self.fatores(nome)
        sx, sy, txy = _tensoes(e, self.t[self.quads[:, 0]], FACES[face])
        c, r = (sx + sy) / 2, np.hypot((sx - sy) / 2, txy)
        a = np.arctan2(2 * txy, sx - sy) / 2
        ex = np.array([self.malha.eixos[k] for k in self.malha.area]).reshape(-1, 3, 3)
        d1 = np.cos(a)[:, None] * ex[:, 0] + np.sin(a)[:, None] * ex[:, 1]
        d2 = -np.sin(a)[:, None] * ex[:, 0] + np.cos(a)[:, None] * ex[:, 1]
        return c + r, c - r, d1, d2

    # ------------------------------------------------------------------ barras
    def secoes(self, nome: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """Esforços em ESTACOES seções de cada trecho: (x (trechos, seções) em m do início do trecho, esforço → valores
        (2, trechos, seções), o mínimo e o máximo da envoltória; iguais num caso ou combinação)."""
        L = np.array([t.s1 - t.s0 for t in self.malha.trechos])
        x = L[:, None] * np.linspace(0.0, 1.0, ESTACOES)
        fat = np.column_stack([self.fatores(n) for n in self.envoltoria(nome)])
        f, q, dq = ((v @ fat)[:, :, None] for v in (self.trecho_f, self.trecho_q, self.trecho_dq))
        xx = x[:, :, None]
        Q = q * xx[:, None] + dq / L[:, None, None, None] * xx[:, None] ** 2 / 2       # resultante da carga até a seção
        v = {"N": -f[:, 0] - Q[:, 0], "Vy": f[:, 1] + Q[:, 1], "Vz": f[:, 2] + Q[:, 2], "T": -f[:, 3] + 0.0 * xx,
             **self._momentos(np.arange(len(L)), x, fat)}
        return x, {e: np.stack([y.min(axis=2), y.max(axis=2)]) for e, y in v.items()}

    def momentos_em(self, trechos: np.ndarray, x: np.ndarray, nome: str) -> dict[str, np.ndarray]:
        """My e Mz de um caso ou combinação em seções quaisquer: a `x` m do início de cada trecho (n,)."""
        v = self._momentos(np.asarray(trechos), np.asarray(x, float)[:, None], self.fatores(nome)[:, None])
        return {e: y[:, 0, 0] for e, y in v.items()}

    def _momentos(self, trechos: np.ndarray, x: np.ndarray, fat: np.ndarray) -> dict[str, np.ndarray]:
        """(n, seções, combinações). Em segunda ordem falta às forças das pontas o momento da normal, N·w, com w a flecha a partir da
        ponta i: de uma ponta à outra, ele sai do equilíbrio do trecho; em volta da corda, w'' = M/EI, com os momentos das pontas e a
        carga. É o diagrama do SAP2000."""
        L = np.array([self.malha.trechos[k].s1 - self.malha.trechos[k].s0 for k in trechos])[:, None, None]
        f, q, dq = ((v[trechos] @ fat)[:, :, None] for v in (self.trecho_f, self.trecho_q, self.trecho_dq))
        x = x[:, :, None]
        r = x / L
        propria = fat[len(self.casos):].any(axis=0)            # os casos isolados seguem em primeira ordem
        saida = {}
        for e, sinal, giro, a, inercia in (("My", 1.0, 4, 2, "iy"), ("Mz", -1.0, 5, 1, "iz")):
            qa, d = q[:, a], dq[:, a]
            m = sinal * f[:, giro] + f[:, a] * x + qa * x ** 2 / 2 + d / L * x ** 3 / 6
            if propria.any():
                mi, mj = sinal * f[:, giro], -sinal * f[:, 6 + giro]
                normal = (f[:, 6] - f[:, 0]) / 2
                corda = -r * (1 - r) / 6 * (mi * (2 - r) + mj * (1 + r)) * L ** 2
                carga = (qa / 24 * (r ** 4 - 2 * r ** 3 + r) + d / 360 * (3 * r ** 5 - 10 * r ** 3 + 7 * r)) * L ** 4
                fim = mj - mi - f[:, a] * L - qa * L ** 2 / 2 - d * L ** 2 / 6
                m = m + propria * (r * fim + normal * (corda + carga) / self._ei(trechos, inercia))
            saida[e] = m
        return saida

    def _ei(self, trechos: np.ndarray, inercia: str) -> np.ndarray:
        ei = {s.nome: self.modelo.material(s.material).e * 1000.0 * getattr(s.propriedades(), inercia) for s in self.modelo.secoes}
        barra = {b.id: ei[b.secao] for b in self.modelo.barras}
        return np.array([barra[self.malha.trechos[k].barra] for k in trechos])[:, None, None]

    def diagrama(self, barra: int, nome: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """(posições s em m, esforço → valores) ao longo da barra; na envoltória, (2, n): o mínimo e o máximo."""
        ks = [k for k, t in enumerate(self.malha.trechos) if t.barra == barra]
        x, v = self.secoes(nome)
        s = (np.array([self.malha.trechos[k].s0 for k in ks])[:, None] + x[ks]).ravel()
        um_so = len(self.envoltoria(nome)) == 1
        return s, {e: y[0, ks].ravel() if um_so else y[:, ks].reshape(2, -1) for e, y in v.items()}


def _tensor(t: np.ndarray) -> np.ndarray:
    x, y, z, xy, yz, zx = t.T
    return np.array([[x, xy, zx], [xy, y, yz], [zx, yz, z]]).transpose(2, 0, 1)


def _tensoes(e: np.ndarray, t: np.ndarray, face: float):
    n, m = e[:, 0:3] / t[:, None], 6.0 * e[:, 3:6] / t[:, None] ** 2
    s = n - face * m
    return s[:, 0], s[:, 1], s[:, 2]


def _tensao(grandeza: str, sx, sy, txy, nu_plana=None) -> np.ndarray:
    if grandeza == "s1":
        return sx
    if grandeza == "s2":
        return sy
    if grandeza == "s12":
        return txy
    if grandeza == "vm":
        sz = 0.0 if nu_plana is None else nu_plana * (sx + sy)
        return np.sqrt(((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2) / 2 + 3 * txy ** 2)
    c, r = (sx + sy) / 2, np.hypot((sx - sy) / 2, txy)
    return c + r if grandeza == "smax" else c - r


# ------------------------------------------------------------------------------------------------ montagem

@dataclass
class Montagem:
    """O sistema dos casos de carga, pronto para resolver: `kl` é a rigidez dos GL livres `il`, com os apoios elásticos e as molas que
    seguram as rotações sem rigidez."""
    m: Modelo
    g: mm.MalhaGerada
    casos: list[str]
    lote: cl.Lote | None
    eixos: np.ndarray | None
    grupo: np.ndarray | None
    barras: bl.LoteBarras | None
    pontas: np.ndarray
    K: sp.csr_matrix                                         # sem os apoios de ponto e de linha
    F: np.ndarray                                            # (6·nós, casos)
    trecho_q: np.ndarray
    trecho_dq: np.ndarray
    preso: np.ndarray
    mola: np.ndarray
    ativo: np.ndarray
    il: np.ndarray
    kl: sp.csr_matrix
    solidos: sl.LoteSolidos | None = None
    K_solo: sp.csr_matrix | None = None                      # apoio elástico nas faces dos sólidos, já dentro de K


def _espalhar(gl: np.ndarray, k: np.ndarray, n: int) -> sp.csr_matrix:
    """Soma as matrizes dos elementos (e, d, d) nos GL `gl` (e, d) de uma matriz (n, n)."""
    d = gl.shape[1]
    return sp.coo_matrix((k.ravel(), (np.repeat(gl, d, axis=1).ravel(), np.tile(gl, (1, d)).ravel())), shape=(n, n)).tocsr()


def montar(m: Modelo, malha: mm.MalhaGerada | None = None, ligadores=None) -> Montagem:
    """`ligadores` (de `ligadores.py`) entram com a rigidez inicial deles."""
    conferir(m)
    g = malha or mm.gerar(m)
    n, casos = len(g.nos), [c.nome for c in m.casos]
    col = {c: k for k, c in enumerate(casos)}
    ativo = np.tile(ATIVOS[m.tipo], (n, 1))
    if len(g.hexas):                                                      # nó só de sólidos não tem rotação
        gira = np.zeros(n, bool)
        gira[[k for t in g.trechos for k in (t.i, t.j)]] = True
        ativo[~gira, 3:] = False
        _momentos_sem_giro(m, g, gira)
    ativo = ativo.ravel()
    F = np.zeros((6 * n, len(casos)))
    lote, eixos, gama, grupo = _lote(m, g)
    barras = _barras(m, g)
    K = sp.csr_matrix((6 * n, 6 * n))
    if lote is not None:
        K = K + _espalhar(_gls(g.quads), _girar(lote.rigidez(), eixos), 6 * n)
    pontas = np.array([(t.i, t.j) for t in g.trechos], int).reshape(-1, 2)
    if barras is not None:
        K = K + _espalhar(_gls(pontas), _girar(barras.kc, barras.r), 6 * n)
    solidos, K_solo = _solidos(m, g), None
    if solidos is not None:
        K_solo = _apoio_elastico_das_faces(m, g)
        K = K + _espalhar(_gls3(g.hexas), solidos.rigidez(), 6 * n) + K_solo + _giro_das_barras_no_solido(g, solidos)
    if ligadores is not None:
        for lote_l in ligadores.lotes:
            K = K + _espalhar(lote_l.gl, lote_l.avaliar(np.zeros(6 * n), True)[1], 6 * n)
    trecho_q, trecho_dq = _cargas(m, g, col, F, lote, gama, barras, pontas)
    preso, mola = _apoios(m, g, n)
    preso &= ativo
    F[~ativo] = 0.0
    livre = ativo & ~preso
    _partes_soltas(m, g, K, preso, mola, ligadores)
    apoiada = _estabilizar_rotacoes((K + sp.diags(np.where(ativo, mola, 0.0))).tocsr(), livre, F, g)
    il = np.flatnonzero(livre)
    kl = apoiada[il][:, il]
    return Montagem(m, g, casos, lote, eixos, grupo, barras, pontas, K, F, trecho_q, trecho_dq, preso, mola, ativo, il,
                    ((kl + kl.T) / 2).tocsr(), solidos, K_solo)


def _momentos_sem_giro(m: Modelo, g: mm.MalhaGerada, gira: np.ndarray) -> None:
    """O nó só de sólidos não tem rotação: um momento ou uma mola de giro nele sumiriam sem aviso."""
    solto = {p for p, k in g.no_do_ponto.items() if not gira[k]}
    for c in m.cargas_ponto:
        if c.ponto in solto and any(c.f[3:]):
            raise ModeloInvalido(f"há um momento no ponto {c.ponto}, que só toca sólido e não tem rotação: use um binário de forças, ou ligue ali uma "
                                 "barra que entre no sólido")
    for p in m.pontos:
        if p.id in solto and any(p.molas[3:]):
            raise ModeloInvalido(f"há uma mola de giro no ponto {p.id}, que só toca sólido e não tem rotação")


def _solidos(m: Modelo, g: mm.MalhaGerada) -> sl.LoteSolidos | None:
    if not len(g.hexas):
        return None
    mat = {s.id: m.material(s.material) for s in m.solidos}
    return sl.LoteSolidos(g.nos[g.hexas], *(np.array([v(mat[k]) for k in g.solido.tolist()])
                                            for v in (lambda x: x.e * 1000.0, lambda x: x.nu)))


def _giro_das_barras_no_solido(g: mm.MalhaGerada, lote: sl.LoteSolidos) -> sp.csr_matrix:
    """D-2655: o nó do sólido não tem rotação. A da barra que chega nele prende-se ao giro médio do sólido, ω = ½·rot(u) no centro dos
    elementos do nó, com a rigidez G·V de cada um (a penalidade da rotação no plano de Hughes e Brezzi, 1989). O momento entra no
    sólido como binários na região desses elementos, em equilíbrio; giro de corpo rígido não gera esforço."""
    n = 6 * len(g.nos)
    nos = np.unique([k for t in g.trechos for k in (t.i, t.j)]).astype(int)
    e, canto = np.nonzero(np.isin(g.hexas, nos))
    if not len(e):
        return sp.csr_matrix((n, n))
    d = lote.derivadas_no_centro()[e]
    b = np.zeros((len(e), 3, 27))
    for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):                         # ω_i = ½·(∂u_k/∂x_j − ∂u_j/∂x_k)
        b[:, i, k:24:3], b[:, i, j:24:3], b[:, i, 24 + i] = d[:, j] / 2, -d[:, k] / 2, -1.0
    rigidez = (lote.e / (2 * (1 + lote.nu)) * lote.det.sum(axis=1))[e]
    gls = np.concatenate([_gls3(g.hexas[e]), 6 * g.hexas[e, canto][:, None] + np.arange(3, 6)], axis=1)
    return _espalhar(gls, b.transpose(0, 2, 1) @ b * rigidez[:, None, None], n)


def _gls3(nos: np.ndarray) -> np.ndarray:
    return (6 * nos[:, :, None] + np.arange(3)).reshape(len(nos), 3 * nos.shape[1])


def _pontos_da_face(x: np.ndarray):
    """Dos quadriláteros (n, 4, 3) no espaço, em cada ponto de Gauss: (N (4,), normal vezes o elemento de área (n, 3))."""
    for xi, eta in cl.GAUSS:
        n, d = cl._forma(xi, eta)
        a = np.einsum("ij,njk->nik", d, x)
        yield n, np.cross(a[:, 0], a[:, 1])


def _apoio_elastico_das_faces(m: Modelo, g: mm.MalhaGerada) -> sp.csr_matrix:
    """kv·∫N·n·nᵀ dA em cada nó das faces com mola, só na direção da normal: molas nos nós, como as do SAP2000 (D-2658)."""
    K = sp.csr_matrix((6 * len(g.nos),) * 2)
    for v in m.vinculos_face:
        if v.mola > 0:
            q = ms.quads_da_face(m, g, v.solido, v.face)
            k = np.zeros((len(q), 12, 12))
            for n, da in _pontos_da_face(g.nos[q]):
                area = np.linalg.norm(da, axis=1)[:, None]
                normal = da / area
                k += v.mola * np.einsum("ab,ni,nj->naibj", np.diag(n), normal, da).reshape(len(q), 12, 12)
            K = K + _espalhar(_gls3(q), k, K.shape[0])
    return K


def calcular(m: Modelo, malha: mm.MalhaGerada | None = None) -> Resultado:
    """Resolve todos os casos de carga e, com o P-Δ ligado, cada combinação. `ModeloInvalido` com o motivo quando o modelo não
    pode ser calculado."""
    s = montar(m, malha)
    g, n, F, il, barras = s.g, len(s.g.nos), s.F, s.il, s.barras
    u = np.zeros_like(F)
    try:
        for c in range(len(s.casos)):
            if np.any(F[il, c]):
                u[il, c] = nu._resolver_sistema(s.kl, F[il, c], "auto")[0]
        if len(il) and not np.any(F[il]):
            nu._resolver_sistema(s.kl, np.ones(len(il)), "auto")         # sem carga nenhuma: ao menos confere os apoios
    except nu.Mecanismo as erro:
        raise ModeloInvalido(_mecanismo(erro, s.kl, il, g)) from erro
    interna = s.K @ u
    trecho_f, q, dq = _forcas_trechos(barras, s.pontas, s.trecho_q, s.trecho_dq, u), s.trecho_q, s.trecho_dq
    proprias, amplificacao, u1 = [], {}, u
    if m.p_delta:
        for c in m.combinacoes:
            fat = np.array([c.fatores.get(k, 0.0) for k in s.casos])
            r = _segunda_ordem(s, c.nome, fat, u1 @ fat)
            proprias.append(c.nome)
            F, u, interna = (np.column_stack(par) for par in ((F, r.F), (u, r.u), (interna, r.interna)))
            trecho_f, q, dq = (np.concatenate(par, axis=2) for par in ((trecho_f, r.trecho_f), (q, r.q), (dq, r.dq)))
            amplificacao[c.nome] = _amplificacao(u1 @ fat, r.u)

    R = np.where(s.preso[:, None], interna - F, 0.0) - np.where(s.ativo, s.mola, 0.0)[:, None] * u
    apoiados = np.flatnonzero((s.preso | (s.mola > 0) & s.ativo).reshape(n, 6).any(axis=1))
    solo = _forca_do_solo(s.lote, g, s.eixos, u)
    if s.K_solo is not None:
        solo = solo + _resultante(-(s.K_solo @ u), g.nos)
    total, reacoes = _resultante(F, g.nos), _resultante(R, g.nos)
    equilibrio = total + reacoes + solo
    if proprias:                                                         # as cargas giram com a estrutura: só as forças
        equilibrio[3:, len(s.casos):] = 0.0
    return Resultado(m, g, s.casos, u.reshape(n, 6, -1), R.reshape(n, 6, -1), apoiados,
                     **_esforcos(s, u),
                     trecho_f=trecho_f, trecho_q=q, trecho_dq=dq,
                     eixos_barra=barras.r if barras is not None else np.zeros((0, 3, 3)),
                     equilibrio=equilibrio, carga_total=total, avisos=list(g.avisos) + cargas_fora_do_plano(m) + _barras_na_area(m, g)
                     + _barras_no_solido(g),
                     proprias=proprias, amplificacao=amplificacao)


# ------------------------------------------------------------------------------------------------ segunda ordem
@dataclass
class _Ordem2:
    u: np.ndarray
    F: np.ndarray
    interna: np.ndarray
    trecho_f: np.ndarray
    q: np.ndarray
    dq: np.ndarray


def _amplificacao(u1: np.ndarray, u2: np.ndarray) -> float:
    """O maior, entre X, Y e Z, dos deslocamentos máximos de segunda ordem sobre os de primeira: a flecha das vigas não esconde o
    deslocamento lateral. Fica de fora só a direção parada em primeira ordem (menos de 1/10 000 do
    maior deslocamento), em que a razão não tem sentido."""
    a, b = (np.abs(u).reshape(-1, 6)[:, :3].max(axis=0) for u in (u1, u2))
    conta = a > 1e-4 * b.max()
    return float((b[conta] / a[conta]).max()) if conta.any() else 1.0


def _segunda_ordem(s: Montagem, nome: str, fat: np.ndarray, u: np.ndarray) -> _Ordem2:
    """P-Δ e P-δ de uma combinação: (K + KG)·u = F, com KG da força normal das barras e das forças de membrana das áreas, refeita
    até o deslocamento parar (McGuire, Gallagher e Ziemian, 2.ª ed., cap. 9; Przemieniecki, 1968, cap. 15). Rotações pequenas. K + KG que
    deixa de ser positiva definida é carga acima da crítica."""
    n = 6 * len(s.g.nos)
    gls, il = _gls(s.pontas), s.il
    q, dq = (np.einsum("nic,c->ni", v, fat)[..., None] for v in (s.trecho_q, s.trecho_dq))
    F1, b = s.F @ fat, s.barras
    f_normal = _forcas_trechos(b, s.pontas, q, dq, u[:, None])
    f_base = _nas_pontas(b, b.engastamento(q, dq), gls, n) if b is not None else 0.0
    for _ in range(PASSOS_2A):
        KG, F, b2 = sp.csr_matrix((n, n)), F1, b
        if b is not None:
            b2 = b.com_normal((f_normal[:, 6, 0] - f_normal[:, 0, 0]) / 2)
            KG = KG + _espalhar(gls, _girar(b2.kc - b.kc, b.r), n)
            F = F1 + np.where(s.ativo, _nas_pontas(b, b2.engastamento(q, dq), gls, n) - f_base, 0.0)
        if s.lote is not None:
            ul = np.einsum("mij,mbj->mbi", s.eixos, u.reshape(-1, 6)[s.g.quads].reshape(-1, 8, 3)).reshape(-1, 24, 1)
            KG = KG + _geometrica_das_areas(s.lote, s.g.quads, s.lote.esforcos(ul)[:, :, :3, 0], n)
        if s.solidos is not None:
            t = s.solidos.tensoes(u[_gls3(s.g.hexas)][..., None])[..., 0]
            kg = s.solidos.geometrica(t)
            KG = KG + sum(_espalhar(6 * s.g.hexas + d, kg, n) for d in range(3))
        kl = (s.kl + KG[il][:, il]).tocsr()
        novo = np.zeros(n)
        try:
            if np.any(F[il]):
                novo[il] = nu._resolver_sistema(((kl + kl.T) / 2).tocsr(), F[il], "auto", positiva=True)[0]
        except (nu.Mecanismo, nu.ResiduoAlto) as erro:
            raise ModeloInvalido(f"a combinação «{nome}» passa da carga crítica: com os efeitos de segunda ordem, a estrutura perde a "
                                 "estabilidade. Aumente as seções, trave as peças comprimidas ou desligue o P-Δ") from erro
        mudou = np.abs(novo - u).max()
        u = novo
        f_normal = _forcas_trechos(b2, s.pontas, q, dq, u[:, None])
        if mudou <= 1e-6 * max(np.abs(u).max(), 1e-12):
            return _Ordem2(u, F, s.K @ u + KG @ u, f_normal, q, dq)
    raise ModeloInvalido(f"a segunda ordem da combinação «{nome}» não convergiu em {PASSOS_2A} passos: a carga está perto da crítica")


def _nas_pontas(b: bl.LoteBarras, f: np.ndarray, gls: np.ndarray, n: int) -> np.ndarray:
    """Forças locais nas pontas (trechos, 12, 1) somadas nos GL globais."""
    return np.bincount(gls.ravel(), np.einsum("nji,nbj->nbi", b.r, f[..., 0].reshape(len(f), 4, 3)).ravel(), n)


def _geometrica_das_areas(lote: cl.Lote, quads: np.ndarray, membrana: np.ndarray, n: int) -> sp.csr_matrix:
    """∫ ∇Nᵀ·[n]·∇N dA nas três translações, com as forças de membrana (m, 4 pontos de Gauss, n1 n2 n12)."""
    kg = np.zeros((len(quads), 4, 4))
    for k, (xi, eta) in enumerate(cl.GAUSS):
        J = lote._jac(xi, eta)
        d = np.linalg.solve(J, np.broadcast_to(cl._forma(xi, eta)[1], (len(quads), 2, 4)))
        n1, n2, n12 = membrana[:, k].T
        N = np.array([[n1, n12], [n12, n2]]).transpose(2, 0, 1)
        kg += (d.transpose(0, 2, 1) @ N @ d) * np.linalg.det(J)[:, None, None]
    return sum(_espalhar(6 * quads + d, kg, n) for d in range(3))


def _esforcos(s: Montagem, u: np.ndarray) -> dict:
    """Os campos de `Resultado` das áreas e dos sólidos."""
    d = _esforcos_areas(s.m, s.g, s.lote, s.eixos, u, s.grupo)
    if s.solidos is None:
        return d
    g, nc = s.g, u.shape[1]
    mat = {n: i for i, n in enumerate(dict.fromkeys(x.material for x in s.m.solidos))}
    de = {x.id: mat[x.material] for x in s.m.solidos}
    chave = g.hexas + len(g.nos) * np.array([de[k] for k in g.solido.tolist()])[:, None]
    unicos, inv = np.unique(chave, return_inverse=True)
    t = s.solidos.tensoes(u[_gls3(g.hexas)])
    cantos = np.einsum("ng,mgec->mnec", sl.EXTRAPOLAR, t).reshape(inv.size, -1)
    media = sp.coo_matrix((1.0 / np.bincount(inv.ravel())[inv.ravel()], (inv.ravel(), np.arange(inv.size))),
                          shape=(len(unicos), inv.size)).tocsr()
    hexas = inv.reshape(g.hexas.shape)
    solo = np.zeros((len(g.nos), nc))
    for v in s.m.vinculos_face:
        if v.mola > 0:
            q = ms.quads_da_face(s.m, g, v.solido, v.face)
            x = g.nos[q]
            n = np.cross(x[:, 1] - x[:, 0], x[:, 3] - x[:, 0])
            n /= np.linalg.norm(n, axis=1)[:, None]
            solo[q] = v.mola * np.einsum("ni,nkic->nkc", n, u.reshape(-1, 6, nc)[q][:, :, :3])
    d.update(no=unicos % len(g.nos), quads=ms.faces_dos_elementos(hexas)[ms.pele(g.hexas)],
             solidos=Solidos(hexas, (media @ cantos).reshape(len(unicos), 6, nc), t.mean(axis=1), solo))
    return d


def _barras_no_solido(g: mm.MalhaGerada) -> list[str]:
    dos_solidos = set(g.hexas.ravel().tolist())
    dentro = {t.barra for t in g.trechos if t.i in dos_solidos and t.j in dos_solidos}
    ids = dict.fromkeys(t.barra for t in g.trechos if t.barra not in dentro and (t.i in dos_solidos or t.j in dos_solidos))
    if not ids:
        return []
    return [f"Barra {', '.join(map(str, ids))}: termina na face do sólido e a ligação passa o momento só na região dos elementos em volta, "
            "conforme a malha. Para engastar, prolongue a barra para dentro do sólido."]


def cargas_fora_do_plano(m: Modelo) -> list[str]:
    """No 2D, a componente da carga numa direção que o modelo não tem não entra na conta. Acontece com um modelo 3D passado a 2D."""
    fora = {}
    for lista in ("cargas_ponto", "cargas_barra", "cargas_area", "cargas_linha"):
        for c in getattr(m, lista):
            v = c.f if lista == "cargas_ponto" else [abs(a) + abs(b) for a, b in zip(c.qa, c.qb)] if lista == "cargas_linha" else c.q
            for k, x in enumerate(v):
                if x and not ATIVOS[m.tipo][k]:
                    fora.setdefault(c.caso, set()).add(k)
    nomes = ("força em X", "força em Y", "força em Z", "momento em X", "momento em Y", "momento em Z")
    return [f"Caso {caso}: ficou de fora a {', '.join(nomes[k] for k in sorted(ks))} das cargas, que o modelo 2D não calcula. Use a análise 3D "
            "para ela entrar." for caso, ks in fora.items()]


def conferir(m: Modelo) -> None:
    """Os erros que dá para apontar antes de gerar a malha."""
    if not m.barras and not m.solidos and not any(not a.abertura for a in m.areas):
        raise ModeloInvalido("desenhe ao menos uma barra ou uma área")
    if m.solidos and m.tipo != ESPACIAL:
        raise ModeloInvalido("sólidos são do modelo 3D; troque o tipo de análise")
    if not m.casos:
        raise ModeloInvalido("crie ao menos um caso de carga")
    for x in m.materiais:
        if not (x.e > 0 and -1.0 < x.nu < 0.5 and x.gama >= 0):
            raise ModeloInvalido(f"material «{x.nome}»: E deve ser positivo e ν menor que 0,5")
    for x in m.espessuras:
        m.material(x.material)
        if not x.t > 0:
            raise ModeloInvalido(f"espessura «{x.nome}»: a espessura deve ser positiva")
    for x in m.secoes:
        m.material(x.material)
    for x in m.solidos:
        m.material(x.material)
    for v in m.vinculos_face:
        if v.mola < 0:
            raise ModeloInvalido(f"sólido {v.solido}: mola negativa")
    for a in m.areas:
        if a.mola < 0:
            raise ModeloInvalido(f"área {a.id}: mola negativa")
    for p in m.pontos:
        if any(k < 0 for k in p.molas):
            raise ModeloInvalido(f"ponto {p.id}: mola negativa")
    nomes = {c.nome for c in m.casos}
    if len(nomes) < len(m.casos):
        raise ModeloInvalido("há dois casos de carga com o mesmo nome")
    comb = [c.nome for c in m.combinacoes]
    if len(set(comb)) < len(comb) or nomes & set(comb):
        raise ModeloInvalido("cada combinação precisa de um nome próprio, diferente do nome dos casos")
    usados = {p for b in m.barras for p in (b.i, b.j)} | {p for a in m.areas for p in a.pontos}
    fora = {PLANO: ("y", "no plano X × Z", "Y"), PLACA: ("z", "de uma laje em planta", "Z")}.get(m.tipo)
    if fora and np.ptp([getattr(p, fora[0]) for p in m.pontos if p.id in usados]) > 1e-6:
        raise ModeloInvalido(f"a análise é {fora[1]}, mas há pontos da estrutura com {fora[2]} diferente; use a análise 3D")
    for lista in CARGAS:
        for c in getattr(m, lista):
            if c.caso not in nomes:
                raise ModeloInvalido(f"há carga no caso «{c.caso}», que não existe")
    for c in m.hidrostaticas:
        if not c.gama > 0:
            raise ModeloInvalido("pressão hidrostática: o peso específico deve ser positivo")
        if c.area and m.tipo == PLANO:
            raise ModeloInvalido("pressão hidrostática no plano X × Z: aplique na linha molhada, não na área")
        if c.a and m.tipo != PLANO:
            raise ModeloInvalido("pressão hidrostática em linha é só do modelo no plano X × Z; no 3D, aplique na área")


def _gls(nos: np.ndarray) -> np.ndarray:
    return (6 * nos[:, :, None] + np.arange(6)).reshape(len(nos), 6 * nos.shape[1])


def _girar(kl: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Tᵀ·k·T de cada elemento, com T = diag(R, …, R), R de 3 × 3."""
    t = np.zeros_like(kl)
    for b in range(0, kl.shape[1], 3):
        t[:, b:b + 3, b:b + 3] = r
    return t.transpose(0, 2, 1) @ kl @ t


def _lote(m: Modelo, g: mm.MalhaGerada):
    if not len(g.quads):
        return None, None, None, None
    ids, pos = np.unique(g.area, return_inverse=True)
    ids = ids.tolist()
    esp = [m.espessura(m.area(k).espessura) for k in ids]
    mat = [m.material(e.material) for e in esp]
    e = np.array([x.e * 1000.0 for x in mat])[pos]
    v = np.array([x.nu for x in mat])[pos]
    t = np.array([x.t for x in esp])[pos]
    kv = np.array([m.area(k).mola for k in ids])[pos]
    gama = np.array([x.gama for x in mat])[pos]
    r = np.array([g.eixos[k] for k in ids])[pos]
    xyz = g.nos[g.quads]
    xy = np.einsum("mij,mkj->mki", r[:, :2], xyz - xyz.mean(axis=1, keepdims=True))
    plana = m.tipo == PLANO and m.deformacao_plana
    lote = cl.Lote(xy, e, v, t, kv, e / (1 - v ** 2) if plana else e, v / (1 - v) if plana else v,
                   ~np.array([x.espessa for x in esp])[pos])
    return lote, r, gama, _grupos(m, g, ids, pos)


def _grupos(m: Modelo, g: mm.MalhaGerada, ids, pos) -> np.ndarray:
    """Número do grupo de média de cada elemento: mesmo plano e mesma espessura (que traz o material)."""
    chaves = []
    for k in ids:
        n = g.eixos[k][2]
        n = n * (1.0 if n[np.abs(n).argmax()] > 0 else -1.0)
        d = float(n @ g.nos[g.quads[np.flatnonzero(g.area == k)[0], 0]])
        chaves.append((tuple(np.round(n, 5)), round(d, 4), m.area(k).espessura))
    numero = {c: i for i, c in enumerate(dict.fromkeys(chaves))}
    return np.array([numero[c] for c in chaves])[pos]


def _barras(m: Modelo, g: mm.MalhaGerada) -> bl.LoteBarras | None:
    if not g.trechos:
        return None
    props = {}
    for s in m.secoes:
        p, mat = s.propriedades(), m.material(s.material)
        ay, az = s.areas_de_cortante() if m.cortante_barras else (0.0, 0.0)
        props[s.nome] = dict(e=mat.e * 1000.0, g=mat.g * 1000.0, a=p.area, ay=ay, az=az, iy=p.iy, iz=p.iz, j=p.j)
    barras = {b.id: b for b in m.barras}
    for b in m.barras:
        if b.secao not in props:
            raise ModeloInvalido(f"barra {b.id}: a seção «{b.secao}» não existe")
    fim = _fins(g)
    solto = np.zeros((len(g.trechos), 12), bool)
    for k, t in enumerate(g.trechos):
        b = barras[t.barra]
        if b.rotula_i and t.s0 < mm.TOL:
            # articulada nas duas pontas é biela: a torção também é liberada, para o nó de treliça não ficar com rigidez
            # só em torno do eixo de uma das barras
            solto[k, [3, 4, 5] if b.rotula_j else [4, 5]] = True
        if b.rotula_j and t.s1 > fim[b.id] - mm.TOL:
            solto[k, [10, 11]] = True
    pontas = np.array([(t.i, t.j) for t in g.trechos])
    lista = [props[barras[t.barra].secao] for t in g.trechos]
    return bl.LoteBarras(g.nos[pontas[:, 0]], g.nos[pontas[:, 1]],
                         {c: np.array([p[c] for p in lista]) for c in lista[0]}, solto)


def _fins(g: mm.MalhaGerada) -> dict[int, float]:
    f: dict[int, float] = {}
    for t in g.trechos:
        f[t.barra] = max(f.get(t.barra, 0.0), t.s1)
    return f


def _cargas(m: Modelo, g: mm.MalhaGerada, col, F, lote, gama, barras, pontas) -> tuple[np.ndarray, np.ndarray]:
    """Soma as cargas em F; devolve a carga distribuída local dos trechos de barra, na ponta i e a variação até a j."""
    def somar(nos, gl, c, v):
        np.add.at(F, (6 * np.asarray(nos).ravel() + gl, c), np.asarray(v, float).ravel())

    if lote is not None:
        w = lote.pesos()
        for c in m.casos:
            if c.peso_proprio:
                somar(g.quads, 2, col[c.nome], -w * (gama * lote.t * c.peso_proprio)[:, None])
        for q in m.cargas_area:
            k = g.area == q.area
            for d in range(3):
                if q.q[d]:
                    somar(g.quads[k], d, col[q.caso], w[k] * q.q[d])
        for q in m.hidrostaticas:
            if q.area and not q.solido:
                k = np.flatnonzero(g.area == q.area)
                f = _pressao_na_area(lote, g, k, q)
                for d in range(3):
                    somar(g.quads[k], d, col[q.caso], f * g.eixos[q.area][2][d])
    if len(g.hexas):
        peso = _solidos(m, g).pesos() * np.array([m.material(m.solido(k).material).gama for k in g.solido.tolist()])[:, None]
        for c in m.casos:
            if c.peso_proprio:
                somar(g.hexas, 2, col[c.nome], -peso * c.peso_proprio)
        for q in (*m.cargas_face, *(h for h in m.hidrostaticas if h.solido)):
            f = ms.quads_da_face(m, g, q.solido, q.face)
            if not len(f):
                raise ModeloInvalido(f"a carga na face «{ms.nome_da_face(m, q.solido, q.face)}» do sólido {q.solido} não tem onde agir: a face está "
                                     "toda encostada em outro sólido")
            x = g.nos[f]
            v = np.zeros((len(f), 4, 3))
            for n, da in _pontos_da_face(x):
                if isinstance(q, Hidrostatica):
                    t = -(q.pressao(x[:, :, 2] @ n) * (-1.0 if q.inverter else 1.0))[:, None] * da        # para dentro
                else:
                    t = np.linalg.norm(da, axis=1)[:, None] * np.array(q.q)
                v += n[None, :, None] * t[:, None]
            for d in range(3):
                somar(f, d, col[q.caso], v[:, :, d])
    for q in m.cargas_ponto:
        if q.ponto in g.no_do_ponto:
            for d in range(6):
                F[6 * g.no_do_ponto[q.ponto] + d, col[q.caso]] += q.f[d]
    q_global = np.zeros((len(pontas), 3, len(col)))
    dq_global = np.zeros_like(q_global)
    for q in m.cargas_linha:
        _carga_linha(g, f"a carga linear entre os pontos {q.a} e {q.b}", *(np.array(m.ponto(k).xyz) for k in (q.a, q.b)),
                     q.qa, q.qb, col[q.caso], pontas, q_global, dq_global, somar)
    for q in m.hidrostaticas:
        if q.a:
            _hidrostatica_na_linha(m, g, q, col[q.caso], pontas, q_global, dq_global, somar)
    peso = {s.nome: s.propriedades().area * m.material(s.material).gama for s in m.secoes}
    secao = {b.id: b.secao for b in m.barras}
    dono = np.array([t.barra for t in g.trechos], int)
    for c in m.casos:
        if c.peso_proprio and len(dono):
            q_global[:, 2, col[c.nome]] -= c.peso_proprio * np.array([peso[secao[b]] for b in dono])
    for q in m.cargas_barra:
        q_global[dono == q.barra, :, col[q.caso]] += q.q
    if barras is None:
        return q_global, dq_global
    q_local, dq_local = (np.einsum("nij,njc->nic", barras.r, x) for x in (q_global, dq_global))
    f = barras.engastamento(q_local, dq_local)
    fg = np.einsum("nji,nbjc->nbic", barras.r, f.reshape(len(f), 4, 3, -1)).reshape(f.shape)
    np.add.at(F, _gls(pontas), fg)
    return q_local, dq_local


def _pressao_na_area(lote, g: mm.MalhaGerada, k: np.ndarray, q) -> np.ndarray:
    """∫N·p dA nos nós dos elementos `k` (len(k), 4), no sentido do eixo 3. Com uma linha da malha no nível da água
    (`malha._niveis_na_area`), p é linear em cada elemento e a integração é exata."""
    z = g.nos[g.quads[k], 2]
    f = np.zeros((len(k), 4))
    for xi, eta in cl.GAUSS:
        n = cl._forma(xi, eta)[0]
        f += (q.pressao(z @ n) * np.linalg.det(lote._jac(xi, eta))[k])[:, None] * n
    return -f if q.inverter else f


def _hidrostatica_na_linha(m: Modelo, g: mm.MalhaGerada, q, c: int, *destino) -> None:
    a, b = (np.array(m.ponto(k).xyz) for k in (q.a, q.b))
    d = b - a
    comp = float(np.linalg.norm(d))
    onde = f"a pressão hidrostática entre os pontos {q.a} e {q.b}"
    if comp <= mm.TOL:
        raise ModeloInvalido(f"{onde} não tem comprimento")
    normal = np.array([d[2], 0.0, -d[0]]) / comp * q.largura * (-1.0 if q.inverter else 1.0)
    pts = [a, b]
    if min(a[2], b[2]) + mm.TOL < q.nivel < max(a[2], b[2]) - mm.TOL:
        pts.insert(1, a + (q.nivel - a[2]) / d[2] * d)
    for p, r in zip(pts, pts[1:]):
        qp, qr = (float(q.pressao(x[2])) * normal for x in (p, r))
        if np.any(qp) or np.any(qr):
            _carga_linha(g, onde, p, r, qp, qr, c, *destino)


def _carga_linha(g: mm.MalhaGerada, onde: str, a, b, qa, qb, c: int, pontas, q_global, dq_global, somar) -> None:
    """Carga linear entre dois pontos. No trecho em que há barra, ela é carga da barra; no resto, força consistente nos
    nós da borda ou linha da área. Trecho sem estrutura embaixo é erro do modelo, nunca carga perdida."""
    comp = float(np.linalg.norm(b - a))
    if comp <= mm.TOL:
        raise ModeloInvalido(f"{onde} não tem comprimento")
    nos = g.nos_no_segmento(a, b)
    s = np.linalg.norm(g.nos[nos] - a, axis=1)
    qa, qb = np.asarray(qa, float), np.asarray(qb, float)
    v = qa + s[:, None] / comp * (qb - qa)
    pos = np.full(len(g.nos), -1)
    pos[nos] = np.arange(len(nos))
    coberto = np.zeros(max(len(nos) - 1, 0), bool)
    for k in np.flatnonzero((pos[pontas] >= 0).all(axis=1)) if len(pontas) else ():
        i, j = pos[pontas[k]]
        if abs(i - j) == 1 and not coberto[min(i, j)]:
            coberto[min(i, j)] = True
            q_global[k, :, c] += v[i]
            dq_global[k, :, c] += v[j] - v[i]
    if len(g.arestas) and len(nos) > 1:
        n = len(g.nos)
        par = np.sort(np.column_stack([nos[:-1], nos[1:]]), axis=1) @ (n, 1)
        area = ~coberto & np.isin(par, g.arestas @ (n, 1))
        L = np.diff(s)[area, None]
        va, vb = v[:-1][area], v[1:][area]
        for d in range(3):                                   # consistente com a borda reta do elemento (∫N·q ds)
            somar(nos[:-1][area], d, c, (L * (2 * va + vb) / 6)[:, d])
            somar(nos[1:][area], d, c, (L * (va + 2 * vb) / 6)[:, d])
        coberto |= area
    if np.diff(s)[coberto].sum() < comp - 2 * mm.TOL:
        raise ModeloInvalido(f"{onde} passa por fora da estrutura (ou por uma abertura); termine-a na borda")


def _forcas_trechos(barras, pontas, q_local, dq_local, u) -> np.ndarray:
    if barras is None:
        return np.zeros((0, 12, u.shape[1]))
    ug = u[_gls(pontas)].reshape(len(pontas), 4, 3, -1)
    return barras.forcas(np.einsum("nij,nbjc->nbic", barras.r, ug).reshape(len(pontas), 12, -1), q_local,
                         dq_local)


def cargas_nodais(m: Modelo, g: mm.MalhaGerada, nome: str) -> np.ndarray:
    """Forças nodais (nós, 6) do caso ou combinação, sem a carga distribuída nas barras."""
    casos = [c.nome for c in m.casos]
    F = np.zeros((6 * len(g.nos), len(casos)))
    lote, _eixos, gama, _grupo = _lote(m, g)
    pontas = np.array([(t.i, t.j) for t in g.trechos], int).reshape(-1, 2)
    _cargas(m, g, {c: k for k, c in enumerate(casos)}, F, lote, gama, None, pontas)
    fat = {nome: 1.0} if nome in casos else next((c.fatores for c in m.combinacoes if c.nome == nome), None)
    if fat is None:
        raise ModeloInvalido(f"não há a combinação «{nome}»")
    return (F @ [fat.get(c, 0.0) for c in casos]).reshape(-1, 6) * np.array(ATIVOS[m.tipo])


def cargas_e_apoios(m: Modelo, g: mm.MalhaGerada, nome: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(forças nodais do caso ou combinação, GL presos, molas), cada um (nós, 6), do modelo só de áreas."""
    preso, mola = _apoios(m, g, len(g.nos))
    ativo = np.array(ATIVOS[m.tipo])
    return cargas_nodais(m, g, nome), preso.reshape(-1, 6) & ativo, mola.reshape(-1, 6) * ativo


def _apoios(m: Modelo, g: mm.MalhaGerada, n: int) -> tuple[np.ndarray, np.ndarray]:
    preso, mola = np.zeros((n, 6), bool), np.zeros((n, 6))
    for p in m.pontos:
        k = g.no_do_ponto.get(p.id)
        if k is not None:
            preso[k] |= p.vinculo
            mola[k] += p.molas
    for v in m.vinculos_linha:
        nos = g.nos_no_segmento(m.ponto(v.a).xyz, m.ponto(v.b).xyz)
        if not len(nos):
            raise ModeloInvalido(f"o apoio em linha entre os pontos {v.a} e {v.b} não toca nenhuma barra nem área")
        preso[nos] |= np.array(v.gl)
    for v in m.vinculos_face:
        q = ms.quads_da_face(m, g, v.solido, v.face)
        if not len(q):
            raise ModeloInvalido(f"o apoio na face «{ms.nome_da_face(m, v.solido, v.face)}» do sólido {v.solido} não tem onde agir: a face está "
                                 "toda encostada em outro sólido")
        preso[np.unique(q), :3] |= np.array(v.gl)
    return preso.ravel(), np.where(preso, 0.0, mola).ravel()


def _partes_soltas(m: Modelo, g: mm.MalhaGerada, K, preso, mola, ligadores=None) -> None:
    n = len(g.nos)
    ligados = [g.quads[:, [k, k + 1]] for k in range(3)] if len(g.quads) else []
    ligados += [g.hexas[:, [0, k]] for k in range(1, 8)] if len(g.hexas) else []
    if g.trechos:
        ligados.append(np.array([(t.i, t.j) for t in g.trechos]))
    if ligadores is not None:
        for nos in (lote.gl[:, ::6] // 6 for lote in ligadores.lotes):
            ligados.append(np.column_stack([np.repeat(nos[:, 0], nos.shape[1]), nos.ravel()]))
    ar = np.concatenate(ligados)
    nc, rot = connected_components(sp.coo_matrix((np.ones(len(ar)), (ar[:, 0], ar[:, 1])), shape=(n, n)), directed=False)
    apoiado = np.zeros(nc, bool)
    apoiado[rot[(preso | (mola > 0)).reshape(n, 6).any(axis=1)]] = True
    if ligadores is not None and ligadores.solo:
        apoiado[rot[ligadores.solo]] = True
    if len(g.quads):
        kv = np.array([m.area(k).mola > 0 for k in g.area])
        apoiado[rot[g.quads[kv].ravel()]] = True
    for v in m.vinculos_face:
        if v.mola > 0:
            apoiado[rot[ms.quads_da_face(m, g, v.solido, v.face).ravel()]] = True
    for c in np.flatnonzero(~apoiado):
        p = g.nos[np.flatnonzero(rot == c)[0]]
        raise ModeloInvalido("o modelo não tem nenhum apoio" if nc == 1 else
                             f"há uma parte da estrutura sem apoio, solta do resto, perto de {_onde(p)}")


def _estabilizar_rotacoes(K, livre: np.ndarray, F: np.ndarray, g: mm.MalhaGerada):
    """Nó em que só chegam pontas articuladas não tem rigidez de rotação numa ou mais direções. Direção em que o bloco
    3 × 3 da rotação é nulo não se liga a mais nada (K é semidefinida positiva): recebe uma mola que não muda o
    resultado. Momento aplicado nela é erro do modelo."""
    n = len(g.nos)
    rot = np.array([3, 4, 5])
    ind = 6 * np.arange(n)[:, None] + rot
    lv = livre[ind]
    blocos = np.zeros((n, 3, 3))
    for a in range(3):
        for b in range(3):
            blocos[:, a, b] = np.asarray(K[ind[:, a], ind[:, b]]).ravel()
    blocos *= lv[:, :, None] * lv[:, None, :]
    w, v = np.linalg.eigh(blocos)
    escala = max(float(w.max()), 1e-6)
    referencia = np.where(w[:, 2] > NULO * escala, w[:, 2], escala)
    lin, col, val = [], [], []
    for k, d in zip(*np.nonzero(w <= NULO * referencia[:, None])):
        vec = np.where(lv[k], v[k, :, d], 0.0)
        if np.linalg.norm(vec) < 1e-6:
            continue
        gls = ind[k]
        if np.abs(vec @ F[gls]).max() > 1e-9 * max(1.0, np.abs(F).max()):
            raise ModeloInvalido(f"há momento aplicado num nó em que todas as barras são articuladas, em {_onde(g.nos[k])}")
        lin.append(np.repeat(gls, 3))
        col.append(np.tile(gls, 3))
        val.append((escala * np.outer(vec, vec)).ravel())
    if not val:
        return K
    return K + sp.coo_matrix((np.concatenate(val), (np.concatenate(lin), np.concatenate(col))), shape=K.shape).tocsr()


def _onde(p) -> str:
    return "X = {}, Y = {}, Z = {} m".format(*(f"{v:.2f}".replace(".", ",") for v in p))


def _mecanismo(erro, kl, il, g: mm.MalhaGerada) -> str:
    gls = erro.gls or nu.gls_sem_rigidez(kl)
    if not gls:
        return ("a estrutura se move sem resistência (hipostática): confira os apoios, as articulações e se as peças se "
                "encostam nos pontos")
    todos = il[list(gls)]
    nomes = [GL[k] for k in sorted({int(x) % 6 for x in todos})]
    return (f"a estrutura se move sem resistência (hipostática) em {', '.join(nomes)}, a começar pelo nó em "
            f"{_onde(g.nos[int(todos[0]) // 6])}: confira os apoios e as articulações")


def _resultante(F: np.ndarray, nos: np.ndarray) -> np.ndarray:
    f = F.reshape(len(nos), 6, -1)
    mom = np.cross(nos[:, None, :], f[:, :3].transpose(0, 2, 1)).sum(axis=0).T
    return np.vstack([f[:, :3].sum(axis=0), f[:, 3:].sum(axis=0) + mom])


def _forca_do_solo(lote, g, eixos, u) -> np.ndarray:
    nc = u.shape[1]
    if lote is None or not np.any(lote.kv):
        return np.zeros((6, nc))
    f = np.zeros((len(g.nos) * 6, nc))
    un = np.einsum("mi,mnic->mnc", eixos[:, 2], u.reshape(-1, 6, nc)[g.quads][:, :, :3])
    p = -(lote.kv[:, None] * lote.pesos())[..., None] * un
    for d in range(3):
        np.add.at(f, 6 * g.quads + d, p * eixos[:, 2, d][:, None, None])
    return _resultante(f, g.nos)


def _esforcos_areas(m: Modelo, g: mm.MalhaGerada, lote, eixos, u, grupo) -> dict:
    nc = u.shape[1]
    if lote is None:
        z = np.zeros(0)
        return dict(no=np.zeros(0, int), quads=np.zeros((0, 4), int), esf=np.zeros((0, 8, nc)),
                    esf_centro=np.zeros((0, 8, nc)), t=z, nu=z, kv=z, normal=np.zeros((0, 3)))
    ug = u.reshape(-1, 6, nc)[g.quads].reshape(-1, 8, 3, nc)
    ul = np.einsum("mij,mbjc->mbic", eixos, ug).reshape(-1, 24, nc)
    gp = lote.esforcos(ul)
    chave = grupo[:, None] * len(g.nos) + g.quads
    unicos, primeiro, inv = np.unique(chave, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    quads = inv.reshape(-1, 4)
    media = sp.coo_matrix((1.0 / np.bincount(inv)[inv], (inv, np.arange(len(inv)))), shape=(len(unicos), len(inv))).tocsr()

    def nos_nos(v):
        return (media @ v.reshape(len(inv), -1)).reshape(len(unicos), v.shape[2], nc)

    cantos = np.einsum("ng,mgec->mnec", cl.EXTRAPOLAR, gp)
    esf = nos_nos(cantos)
    # como o SAP2000, de cada elemento; ou dos valores já médios nos nós, que acerta a borda apoiada (D-2652): na placa fina,
    # os momentos; na espessa, o cortante, que é uniforme no elemento e ganha a inclinação dos nós
    cort = lote.cortantes((esf[quads] if m.cortante_dos_medios else cantos)[:, :, 3:6], ul)
    if m.cortante_dos_medios and len(lote.espessas):
        no = nos_nos(np.repeat(cort.mean(axis=1, keepdims=True), 4, axis=1))[quads[lote.espessas]]
        cort[lote.espessas] += np.einsum("gn,mnec->mgec", np.array([cl._forma(*p)[0] for p in cl.GAUSS]), no - no.mean(axis=1, keepdims=True))
    el = primeiro // 4
    return dict(no=unicos % len(g.nos), quads=quads, esf=np.concatenate([esf, nos_nos(np.einsum("ng,mgec->mnec", cl.EXTRAPOLAR, cort))], axis=1),
                esf_centro=np.concatenate([gp.mean(axis=1), cort.mean(axis=1)], axis=1), t=lote.t[el], nu=lote.nu[el], kv=lote.kv[el], normal=eixos[el, 2])


def _barras_na_area(m: Modelo, g: mm.MalhaGerada) -> list[str]:
    """D-2650: barra rígida que chega num nó de área cujo plano contém a barra e não segue dentro dela."""
    if not len(g.quads) or not g.trechos:
        return []
    planos: dict[int, list[np.ndarray]] = {}
    for k in g.eixos:
        for no in np.unique(g.quads[g.area == k]):
            planos.setdefault(int(no), []).append(g.eixos[k][2])
    dentro = {t.barra for t in g.trechos if t.i in planos and t.j in planos}
    achadas = []
    for t in g.trechos:
        if t.barra in dentro:
            continue
        b = m.barra(t.barra)
        d = g.nos[t.j] - g.nos[t.i]
        d = d / np.linalg.norm(d)
        for no, rot in ((t.i, b.rotula_i and t.s0 < mm.TOL), (t.j, b.rotula_j)):
            if no in planos and not rot and all(abs(n @ d) < 1e-3 for n in planos[no]):
                achadas.append(t.barra)
    if not achadas:
        return []
    ids = ", ".join(str(b) for b in dict.fromkeys(achadas))
    return [f"Barra {ids}: chega na área no plano dela e a ligação passa só parte do momento, conforme a malha. Para "
            "engastar, prolongue a barra para dentro da área."]
