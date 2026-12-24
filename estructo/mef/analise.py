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

from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

from estructo.analitico.solver import nucleo as nu
from estructo.mef import barras_lote as bl
from estructo.mef import cascas_lote as cl
from estructo.mef import malha as mm
from estructo.mef.modelo import ATIVOS, CARGAS, ELS, ELU, GL, PLACA, PLANO, Modelo, ModeloInvalido

ESTACOES = 5                    # seções por trecho de barra nos diagramas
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
        if nome in self.casos:
            return np.array([float(c == nome) for c in self.casos])
        for c in self.modelo.combinacoes:
            if c.nome == nome:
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
        k = dq / L[:, None, None, None]
        Q = q * xx[:, None] + k * xx[:, None] ** 2 / 2       # resultante da carga até a seção e o momento dela
        M = q * xx[:, None] ** 2 / 2 + k * xx[:, None] ** 3 / 6
        v = {"N": -f[:, 0] - Q[:, 0], "Vy": f[:, 1] + Q[:, 1], "Vz": f[:, 2] + Q[:, 2], "T": -f[:, 3] + 0.0 * xx,
             "My": f[:, 4] + f[:, 2] * xx + M[:, 2], "Mz": -f[:, 5] + f[:, 1] * xx + M[:, 1]}
        return x, {e: np.stack([y.min(axis=2), y.max(axis=2)]) for e, y in v.items()}

    def diagrama(self, barra: int, nome: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
        """(posições s em m, esforço → valores) ao longo da barra; na envoltória, (2, n): o mínimo e o máximo."""
        ks = [k for k, t in enumerate(self.malha.trechos) if t.barra == barra]
        x, v = self.secoes(nome)
        s = (np.array([self.malha.trechos[k].s0 for k in ks])[:, None] + x[ks]).ravel()
        um_so = len(self.envoltoria(nome)) == 1
        return s, {e: y[0, ks].ravel() if um_so else y[:, ks].reshape(2, -1) for e, y in v.items()}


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

def calcular(m: Modelo, malha: mm.MalhaGerada | None = None) -> Resultado:
    """Resolve todos os casos de carga. `ModeloInvalido` com o motivo quando o modelo não pode ser calculado."""
    conferir(m)
    g = malha or mm.gerar(m)
    avisos = list(g.avisos)
    n, casos = len(g.nos), [c.nome for c in m.casos]
    col = {c: k for k, c in enumerate(casos)}
    ativo = np.tile(ATIVOS[m.tipo], n)
    F = np.zeros((6 * n, len(casos)))

    lote, eixos, gama, grupo = _lote(m, g)
    barras = _barras(m, g)
    lin, colu, val = [], [], []

    def espalhar(gl, k):
        lin.append(np.repeat(gl, gl.shape[1], axis=1).ravel())
        colu.append(np.tile(gl, (1, gl.shape[1])).ravel())
        val.append(k.ravel())

    if lote is not None:
        espalhar(_gls(g.quads), _girar(lote.rigidez(), eixos))
    pontas = np.array([(t.i, t.j) for t in g.trechos], int).reshape(-1, 2)
    if barras is not None:
        espalhar(_gls(pontas), _girar(barras.kc, barras.r))
    if not val:
        raise ModeloInvalido("desenhe ao menos uma barra ou uma área")
    K = sp.coo_matrix((np.concatenate(val), (np.concatenate(lin), np.concatenate(colu))), shape=(6 * n, 6 * n)).tocsr()

    trecho_q, trecho_dq = _cargas(m, g, col, F, lote, gama, barras, pontas)
    preso, mola = _apoios(m, g, n)
    preso &= ativo
    K_apoiada = K + sp.diags(np.where(ativo, mola, 0.0))
    F[~ativo] = 0.0
    livre = ativo & ~preso
    _partes_soltas(m, g, K, preso, mola)
    K_apoiada = _estabilizar_rotacoes(K_apoiada.tocsr(), livre, F, g)

    u = np.zeros_like(F)
    il = np.flatnonzero(livre)
    kl = K_apoiada[il][:, il]
    kl = ((kl + kl.T) / 2).tocsr()
    try:
        for c in range(len(casos)):
            if np.any(F[il, c]):
                u[il, c] = nu._resolver_sistema(kl, F[il, c], "auto")[0]
        if len(il) and not np.any(F[il]):
            nu._resolver_sistema(kl, np.ones(len(il)), "auto")           # sem carga nenhuma: ao menos confere os apoios
    except nu.Mecanismo as erro:
        raise ModeloInvalido(_mecanismo(erro, kl, il, g)) from erro

    desbalanco = K @ u - F
    R = np.where(preso[:, None], desbalanco, 0.0) - np.where(ativo, mola, 0.0)[:, None] * u
    apoiados = np.flatnonzero((preso | (mola > 0) & ativo).reshape(n, 6).any(axis=1))
    solo = _forca_do_solo(lote, g, eixos, u)
    total, reacoes = _resultante(F, g.nos), _resultante(R, g.nos)
    return Resultado(m, g, casos, u.reshape(n, 6, -1), R.reshape(n, 6, -1), apoiados,
                     **_esforcos_areas(m, g, lote, eixos, u, grupo),
                     trecho_f=_forcas_trechos(barras, pontas, trecho_q, trecho_dq, u),
                     trecho_q=trecho_q, trecho_dq=trecho_dq,
                     eixos_barra=barras.r if barras is not None else np.zeros((0, 3, 3)),
                     equilibrio=total + reacoes + solo, carga_total=total, avisos=avisos + _barras_na_area(m, g))


def conferir(m: Modelo) -> None:
    """Os erros que dá para apontar antes de gerar a malha."""
    if not m.barras and not any(not a.abertura for a in m.areas):
        raise ModeloInvalido("desenhe ao menos uma barra ou uma área")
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
        if not c.area and m.tipo != PLANO:
            raise ModeloInvalido("pressão hidrostática em linha é só do modelo no plano X × Z; no 3D, aplique na área")


def _gls(nos: np.ndarray) -> np.ndarray:
    return (6 * nos[:, :, None] + np.arange(6)).reshape(len(nos), -1)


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
            if q.area:
                k = np.flatnonzero(g.area == q.area)
                f = _pressao_na_area(lote, g, k, q)
                for d in range(3):
                    somar(g.quads[k], d, col[q.caso], f * g.eixos[q.area][2][d])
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
    if len(g.quads) and len(nos) > 1:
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
    return preso.ravel(), np.where(preso, 0.0, mola).ravel()


def _partes_soltas(m: Modelo, g: mm.MalhaGerada, K, preso, mola) -> None:
    n = len(g.nos)
    ligados = [g.quads[:, [k, k + 1]] for k in range(3)] if len(g.quads) else []
    if g.trechos:
        ligados.append(np.array([(t.i, t.j) for t in g.trechos]))
    ar = np.concatenate(ligados)
    nc, rot = connected_components(sp.coo_matrix((np.ones(len(ar)), (ar[:, 0], ar[:, 1])), shape=(n, n)), directed=False)
    apoiado = np.zeros(nc, bool)
    apoiado[rot[(preso | (mola > 0)).reshape(n, 6).any(axis=1)]] = True
    if len(g.quads):
        kv = np.array([m.area(k).mola > 0 for k in g.area])
        apoiado[rot[g.quads[kv].ravel()]] = True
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
    for xi, eta in cl.GAUSS:
        n = cl._forma(xi, eta)[0]
        p = -lote.kv[:, None] * np.einsum("n,mnc->mc", n, un) * np.linalg.det(lote._jac(xi, eta))[:, None]
        for d in range(3):
            np.add.at(f, 6 * g.quads + d, n[None, :, None] * p[:, None, :] * eixos[:, 2, d][:, None, None])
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
    # como o SAP2000, dos momentos de cada elemento; ou dos momentos já médios nos nós, que acerta a borda apoiada (D-2652)
    cort = lote.cortantes((esf[quads] if m.cortante_dos_medios else cantos)[:, :, 3:6])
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
