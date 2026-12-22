"""Método geral em flexão composta oblíqua (U.7c2; NBR 6118:2023, 15.8.3.2): barra biapoiada com a relação
momento-curvatura vetorial da seção (curvaturas nas duas direções a partir de (N, Mx, My)) e a não linearidade
geométrica nas duas direções.

Convenção do núcleo: plano ε = ε0 + φx·y + φy·x; Mx = ∫σ·y, My = ∫σ·x. Para cada direção, o deslocamento lateral
associado (v para Mx, w para My) segue a mesma regra da barra plana (`metodo_geral`): v'' = −φx, w'' = −φy, com
Mx(x) = M1x(x) + N·(v + v0) e My(x) = M1y(x) + N·(w + w0); imperfeição senoidal em cada direção. Curvatura linear por
elemento e Newton nos deslocamentos com a flexibilidade 2×2 da seção, ∂(φx, φy)/∂(Mx, My) a N constante.

Leis: `LeiElastica2D` (EIx, EIy desacoplados, para os oráculos) e `LeiSecao2D` (seção armada pelo equilíbrio do U.3,
diagrama de 2ª ordem e formulação de segurança da 15.3.1: N/γf3, M/γf3; D-223). A `LeiSecao2D` recusa o ponto em que
a seção passa dos limites de deformação da 17.2.2 (εcu, 10‰ e εc2 no pivô C): a curva vetorial termina lá.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.pilares.metodo_geral import _matrizes
from estructo.pilares.pilar_padrao import ForaDoDominio


class LeiElastica2D:
    """φx = Mx/EIx e φy = My/EIy (kN·m²)."""

    def __init__(self, eix: float, eiy: float):
        if eix <= 0.0 or eiy <= 0.0:
            raise ValueError("EI tem de ser positivo")
        self.eix, self.eiy = eix, eiy

    def curvatura(self, mx: float, my: float, inicial=None):
        return np.array([mx / self.eix, my / self.eiy]), np.diag([1.0 / self.eix, 1.0 / self.eiy]), None


class LeiSecao2D:
    """Curvaturas (φx, φy) da seção armada em N = n para (Mx, My), pelo equilíbrio do plano de deformação."""

    def __init__(self, secao, n: float, gama_f3: float = 1.1, fluencia_ef: float = 0.0, *, pico_1_10_fcd: bool = False):
        from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM

        # D-2021: `pico_1_10_fcd` = pico do diagrama da 2ª ordem em 1,10·ηc·fcd (Figura 15.1) em vez do da D-223
        self.seg = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM,
                                                   fluencia=fluencia_ef, pico_1_10_fcd=pico_1_10_fcd))
        self.n = n
        self.gama_f3 = gama_f3
        from estructo.concreto.secao.equilibrio import _rigidez_inicial
        self._k_reg = 1e-9 * _rigidez_inicial(self.seg)
        self._escala = None
        self._feitos: dict = {}

    def curvatura(self, mx: float, my: float, inicial=None):
        """PG.37 (11/12/2026): a mesma conta com os mesmos argumentos sai da memória da lei (os nós das pontas da barra
        repetem o mesmo ponto em cada iteração e em cada tentativa da busca linear; na carga nula todos os nós são o
        mesmo ponto). A chave leva o sinal dos zeros. A memória vive com a lei (uma barra)."""
        cs = math.copysign
        chave = (mx, cs(1.0, mx), my, cs(1.0, my)) + (
            () if inicial is None else (inicial.e0, cs(1.0, inicial.e0), inicial.phi_x, cs(1.0, inicial.phi_x),
                                        inicial.phi_y, cs(1.0, inicial.phi_y)))
        if chave in self._feitos:
            return self._feitos[chave]
        r = self._feitos[chave] = self._curvatura(mx, my, inicial)
        return r

    def __getstate__(self):                               # a lei do núcleo não vai para outro processo
        d = self.__dict__.copy()
        d.pop("_nucleo", None)
        return d

    def _lei_nucleo(self):
        """PG.47: a lei no núcleo compilado (`estructo_nucleo.LeiNucleo`), ou None (fica a conta em Python)."""
        rn = self.__dict__.get("_nucleo", ...)
        if rn is ...:
            rn = None
            from estructo.geometria import nucleo
            lacos = nucleo.lacos_lei()
            if lacos is not None:
                from estructo.concreto.secao.elu import EPS_SU
                from estructo.concreto.secao.equilibrio import _escala
                from estructo.concreto.secao.integracao import _geometria, _secao_nucleo
                from estructo.concreto.secao.momento_curvatura import _vertices
                rs = _secao_nucleo(self.seg, _geometria(self.seg))
                if rs is not None:
                    if self._escala is None:
                        self._escala = _escala(self.seg)
                    fn, fm = self._escala
                    w = np.array([1.0 / fn, 1.0 / fm, 1.0 / fm])
                    c = self.seg.concreto
                    rn = nucleo.modulo().LeiNucleo(
                        rs, float(self.n), float(self.gama_f3), w.tolist(), self._k_reg.ravel().tolist(),
                        _vertices(self.seg), ([float(b.x) for b in self.seg.barras], [float(b.y) for b in self.seg.barras]),
                        (float(c.eps_cu), float(c.eps_c2), float(EPS_SU)), *lacos)
                    # G1c: o resíduo e a tangente no plano de partida do `equilibrio` sem plano inicial (1e-4, 0, 0),
                    # como o `_newton` os calcula (núcleo, ou a referência em Python no plano uniforme)
                    from estructo.concreto.secao.integracao import (
                        PlanoDeformacao,
                        esforcos,
                    )
                    r0 = rs.esforcos(1e-4, 0.0, 0.0)
                    if r0 is None:
                        e = esforcos(self.seg, PlanoDeformacao(1e-4, 0.0, 0.0))
                        r0 = (e.n, e.mx, e.my, np.asarray(e.tangente).ravel().tolist())
                    rn.definir_partida([float(v) for v in r0[:3]], [float(v) for v in r0[3]])
            self.__dict__["_nucleo"] = rn
        return rn

    def _curvatura(self, mx: float, my: float, inicial):
        from estructo.concreto.secao.equilibrio import _escala, _newton, equilibrio
        from estructo.concreto.secao.integracao import PlanoDeformacao, esforcos
        from estructo.concreto.secao.momento_curvatura import _excesso

        g = self.gama_f3
        if inicial is not None:
            # PG.47 (12/12/2026): com o núcleo, a curvatura inteira sai dele (Newton, limites, inversa e autovalores
            # pelas mesmas rotinas do numpy); código 0 = caso que ele não cobre, segue a conta abaixo.
            rn = self._lei_nucleo()
            if rn is not None:
                cod, x, f = rn.curvatura(mx, my, [inicial.e0, inicial.phi_x, inicial.phi_y])
                if cod == 1:
                    return None
                if cod == 2:
                    plano = PlanoDeformacao(*np.array(x))
                    return np.array([plano.phi_x, plano.phi_y]), np.array(f).reshape(2, 2), plano
        alvo = np.array([self.n / g, mx / g, my / g])
        k = None
        if inicial is not None:
            # partida no plano vizinho já em equilíbrio: só Newton (rápido). Se não converge daí, o ponto é tratado
            # como sem equilíbrio (a busca linear reduz o passo; perto da ruína isso vira recusa, a favor da
            # segurança) — evita a continuação e a região de confiança do `equilibrio` a cada tentativa.
            if self._escala is None:                       # PG.37: a escala da seção uma vez por lei (o mesmo valor)
                self._escala = _escala(self.seg)
            fn, fm = self._escala
            # PG.37: a tangente no plano final vem do próprio Newton (a mesma `esforcos` no mesmo plano)
            x, ok, _, _, k = _newton(self.seg, alvo, np.array([inicial.e0, inicial.phi_x, inicial.phi_y]),
                                     np.array([1.0 / fn, 1.0 / fm, 1.0 / fm]), self._k_reg, 1e-11, 40, tangente=True)
            if not ok:
                return None
            plano = PlanoDeformacao(*x)
        else:
            r = equilibrio(self.seg, *alvo, tol=1e-11)
            if not r.convergiu:
                return None
            plano = r.plano
        if _excesso(self.seg, plano) > 1e-9:
            return None
        if k is None:
            k = esforcos(self.seg, plano).tangente
        try:
            flex = np.linalg.inv(k)[1:, 1:] / g
        except np.linalg.LinAlgError:
            return None
        # ramo descendente (o equilíbrio da seção pode cair nele perto do pico): sem equilíbrio estável no ponto
        if np.any(np.linalg.eigvalsh(0.5 * (flex + flex.T)) <= 0.0):
            return None
        return np.array([plano.phi_x, plano.phi_y]), flex, plano


@dataclass(frozen=True)
class ResultadoObliquo:
    x: np.ndarray
    v: np.ndarray            # m, deslocamento associado a Mx (direção y)
    w: np.ndarray            # m, deslocamento associado a My (direção x)
    mx: np.ndarray
    my: np.ndarray
    phi_x: np.ndarray
    phi_y: np.ndarray
    i_max: int               # nó de maior |M| (módulo do vetor)
    m_max: tuple[float, float]


class _BarraObliqua:
    def __init__(self, lei, n, comprimento, mx, my, imperf, n_elementos):
        if n_elementos < 2:
            raise ValueError("pelo menos 2 elementos")
        if comprimento <= 0.0:
            raise ValueError("comprimento tem de ser positivo")
        self.lei, self.n = lei, n
        ne = n_elementos
        self.x = np.linspace(0.0, comprimento, ne + 1)
        t = self.x / comprimento
        self.m1x = mx[0] + (mx[1] - mx[0]) * t
        self.m1y = my[0] + (my[1] - my[0]) * t
        s = np.sin(math.pi * t)
        self.v0, self.w0 = imperf[0] * s, imperf[1] * s
        a, b = _matrizes(ne, comprimento / ne)
        self.ni = ne - 1
        self.a = np.block([[a, np.zeros_like(a)], [np.zeros_like(a), a]])
        self.b = b
        self.planos = [None] * (ne + 1)

    def estado(self, z, f):
        ni = self.ni
        v = np.concatenate([[0.0], z[:ni], [0.0]])
        w = np.concatenate([[0.0], z[ni:], [0.0]])
        mx = f * self.m1x + f * self.n * (v + self.v0)
        my = f * self.m1y + f * self.n * (w + self.w0)
        nn = len(self.x)
        planos = self.planos
        feito = False
        if isinstance(planos, np.ndarray):
            # PG.48 (12/12/2026): todos os nós de uma vez no núcleo (a mesma `lei.curvatura` com a memória da lei);
            # os planos ficam numa matriz (nn, 3). Código 0 = um nó fora da cobertura: o laço abaixo refaz tudo.
            cod, _, fx_, fy_, fl, pl = self.lei._lei_nucleo().curvaturas(mx.tolist(), my.tolist(), planos.ravel().tolist())
            if cod == 1:
                return None
            if cod == 2:
                fx, fy = np.array(fx_), np.array(fy_)
                flex = np.array(fl).reshape(nn, 2, 2)
                planos = np.array(pl).reshape(nn, 3)
                feito = True
            else:
                from estructo.concreto.secao.integracao import PlanoDeformacao
                planos = [PlanoDeformacao(*p) for p in planos]
        if not feito:
            fx, fy = np.empty(nn), np.empty(nn)
            flex = np.empty((nn, 2, 2))
            planos = list(planos)
            for i in range(nn):
                r = self.lei.curvatura(float(mx[i]), float(my[i]), inicial=planos[i])
                if r is None:
                    return None
                (fx[i], fy[i]), flex[i], planos[i] = r
            nucleo = getattr(self.lei, "_lei_nucleo", None)
            if nucleo is not None and nucleo() is not None:
                planos = np.array([[p.e0, p.phi_x, p.phi_y] for p in planos])
        res = self.a @ z + np.concatenate([self.b @ fx, self.b @ fy])
        # ∂φ/∂z: φ_i depende de (Mx_i, My_i), e Mx_i = ... + f·N·v_i (só nós internos)
        fn = f * self.n
        jac = self.a.copy()
        bi = self.b[:, 1:-1]
        for p in range(2):              # bloco de linhas (v, w)
            for q in range(2):          # bloco de colunas (v, w)
                d = fn * flex[1:-1, p, q]
                jac[p * ni:(p + 1) * ni, q * ni:(q + 1) * ni] += bi * d[None, :]
        return (v, w, mx, my, fx, fy, planos), res, jac

    def resolver(self, f, z, tol, max_iter):
        e = self.estado(z, f)
        if e is None:
            return None
        dados, res, jac = e
        escala = max(float(np.max(np.abs(np.concatenate([self.b @ np.abs(dados[4]), self.b @ np.abs(dados[5])])))),
                     1e-300)
        for _ in range(max_iter):
            dados, res, jac = e
            if np.linalg.norm(res, np.inf) <= tol * escala:
                self.planos = dados[6]
                return z, e
            try:
                d = np.linalg.solve(jac, -res)
            except np.linalg.LinAlgError:
                return None
            passo, n0 = 1.0, np.linalg.norm(res)
            while passo > 1e-6:
                e2 = self.estado(z + passo * d, f)
                if e2 is not None and np.linalg.norm(e2[1]) < n0:
                    break
                passo *= 0.5
            else:
                return None
            z, e = z + passo * d, e2
        return None

    def sinal_inicial(self):
        e = self.estado(np.zeros(2 * self.ni), 0.0)
        if e is None:
            raise ForaDoDominio("a lei M-1/r não vale em M = 0")
        sinal = np.sign(np.linalg.det(e[2]))
        if sinal == 0.0:
            raise ValueError("tangente singular na carga nula")
        return sinal

    def resultado(self, e):
        (v, w, mx, my, fx, fy, _), _, _ = e
        i = int(np.argmax(np.hypot(mx, my)))
        return ResultadoObliquo(self.x, v, w, mx, my, fx, fy, i, (float(mx[i]), float(my[i])))


def _curvatura_py(lei, mx, my, ini):
    """`lei.curvatura` para o núcleo (nó que ele não cobre): None ou (ε0, φx, φy, flexibilidade 2×2 por linhas)."""
    from estructo.concreto.secao.integracao import PlanoDeformacao
    r = lei.curvatura(mx, my, inicial=None if ini is None else PlanoDeformacao(*ini))
    if r is None:
        return None
    _, f, p = r
    return (float(p.e0), float(p.phi_x), float(p.phi_y), float(f[0, 0]), float(f[0, 1]), float(f[1, 0]),
            float(f[1, 1]))


def _barra_no_nucleo(barra, passos, tol, max_iter):
    """G1c (12/12/2026): a continuação, o Newton e o estado da barra inteiros no núcleo (`BarraNucleo`), com os laços
    do numpy (matmul, solve, det, ddot) e a lei do núcleo; o mesmo resultado, bit a bit. None = fica no Python
    (lei sem núcleo, ou um caso que o núcleo devolve para a referência)."""
    nucleo_lei = getattr(barra.lei, "_lei_nucleo", None)
    rn = nucleo_lei() if nucleo_lei is not None else None
    if rn is None or not isinstance(barra.planos, list) or any(p is not None for p in barra.planos):
        return None
    from estructo.geometria import nucleo
    lacos = nucleo.lacos_barra()
    if lacos is None:
        return None
    lei = barra.lei
    bn = nucleo.modulo().BarraNucleo(
        rn, lambda mx, my, ini: _curvatura_py(lei, mx, my, ini), float(barra.n), barra.m1x.tolist(),
        barra.m1y.tolist(), barra.v0.tolist(), barra.w0.tolist(), barra.a.ravel().tolist(), barra.b.ravel().tolist(),
        lacos)
    cod, f, v, w, mx, my, fx, fy = bn.analisar(int(passos), float(tol), int(max_iter))
    if cod == 0:
        return None
    if cod == 3:
        raise ForaDoDominio("a lei M-1/r não vale em M = 0")
    if cod == 4:
        raise ValueError("tangente singular na carga nula")
    if cod == 1:
        raise ForaDoDominio(f"sem equilíbrio estável antes da carga dada (último fator estável do caminho "
                            f"{f:.3f}; inclui falta de convergência com o passo mínimo)")
    mx, my = np.array(mx), np.array(my)
    return barra.resultado(((np.array(v), np.array(w), mx, my, np.array(fx), np.array(fy), None), None, None))


def analisar_barra_obliqua(lei, *, n: float, comprimento: float, mx_base: float, mx_topo: float, my_base: float,
                           my_topo: float, imperfeicao_v: float = 0.0, imperfeicao_w: float = 0.0,
                           n_elementos: int = 32, passos: int = 10, tol: float = 1e-10, max_iter: int = 60
                           ) -> ResultadoObliquo:
    """Estado estável com a carga dada, por continuação desde a carga nula e com o sinal do determinante da tangente
    acompanhado (como `metodo_geral.analisar_barra`). Barra biapoiada de comprimento ℓe nas duas direções. Recusa
    (ForaDoDominio) a perda de estabilidade ou a falta de equilíbrio da seção antes do fator 1. A fluência entra
    pela `LeiSecao2D(fluencia_ef=...)` ou com o ecc somado ao M1 (D-229)."""
    if n <= 0.0:
        raise ForaDoDominio("o método geral do pilar exige N de compressão (N > 0)")
    if hasattr(lei, "n") and not math.isclose(lei.n, n, rel_tol=1e-9):
        raise ValueError("a lei M-1/r da seção foi montada para outro N")
    barra = _BarraObliqua(lei, n, comprimento, (mx_base, mx_topo), (my_base, my_topo),
                          (imperfeicao_v, imperfeicao_w), n_elementos)
    r = _barra_no_nucleo(barra, passos, tol, max_iter)
    if r is not None:
        return r
    sinal0 = barra.sinal_inicial()
    z = np.zeros(2 * barra.ni)
    e_ok = None
    f, df = 0.0, 1.0 / passos
    while f < 1.0 - 1e-12:
        f_novo = min(f + df, 1.0)
        r = barra.resolver(f_novo, z, tol, max_iter)
        if r is None or np.sign(np.linalg.det(r[1][2])) != sinal0:
            # antes de recusar, divide o passo (a falha pode ser só de convergência do Newton com partida quente)
            if df > 1.0 / (passos * 16):
                df *= 0.5
                continue
            raise ForaDoDominio(f"sem equilíbrio estável antes da carga dada (último fator estável do caminho "
                                f"{f:.3f}; inclui falta de convergência com o passo mínimo)")
        z, e_ok = r
        f = f_novo
    return barra.resultado(e_ok)
