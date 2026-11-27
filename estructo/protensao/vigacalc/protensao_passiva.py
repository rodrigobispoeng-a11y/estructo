"""Detalhamento da armadura passiva da viga protendida pelo motor (etapa 4 do plano de
docs/protensao/DIMENSIONAMENTO.md; pedido do Rodrigo em 05/11/2026, com o desenho no padrão do
TQS e a decalagem do diagrama).

A envoltória vem de ``protensao_calculo.Dimensionamento``: a armadura do ELU com a ativa não
aderente (17.2.2), a mínima e a do ato (17.2.4.3.2), em cm² ao longo da viga, embaixo e em cima.
O diagrama é **decalado** de aℓ (17.4.2.2 c, da cortante com a protensão) para os dois lados
(18.3.2.3.1): em cada seção vale o maior As entre x − aℓ e x + aℓ. As barras:

- positivos de cada vão: n = ⌈As,máx/AØ⌉ ≥ 2; ⌈n/3⌉ ≥ 2 vão até os apoios (18.3.2.4 a), com
  gancho calculado nos apoios extremos (18.3.2.4.1) e 10Ø além da face nos internos; as outras
  cobrem o trecho em que o diagrama decalado passa da capacidade das corridas, mais lb para cada
  lado (18.3.2.3.1);
- negativos: cada trecho contíguo do diagrama decalado de cima vira um grupo; mais de duas
  barras, metade longa (o trecho todo + lb) e metade curta (onde passa da capacidade da longa,
  + lb); gancho nas pontas da viga;
- porta-estribos corridos onde não há negativo, com traspasse lb;
- estribos de cada tramo pela maior Asw/s da cortante (Modelo I, dois ramos), espaçamentos de
  18.3.3.2; armadura de pele com h > 60 cm (17.3.5.2.3).

O resultado é um ``armacao.Armacao`` (o mesmo modelo do concreto armado), desenhado no padrão TQS
por ``detalhe_tqs``. x em cm a partir da face externa do primeiro apoio. Sem Streamlit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from estructo.concreto import ancoragem as anc
from estructo.vigas import detalhamento as dt
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

from . import armacao as am
from . import esforcos as ef
from . import protensao_calculo as pc


@dataclass
class OpcoesPassiva:
    c: float = 2.5                  # cm, cobrimento nominal até o estribo
    phi: float = 12.5               # mm, barras longitudinais
    phi_porta: float = 10.0         # mm
    phit: float = 6.3               # mm, estribo mínimo
    brita: float = 19.0             # mm
    aco: str = "CA-50"


@dataclass
class Passiva:
    arm: am.Armacao
    x: np.ndarray                   # cm, no desenho
    as_inf: np.ndarray              # cm², envoltória
    as_sup: np.ndarray
    dec_inf: np.ndarray             # cm², diagrama decalado de aℓ
    dec_sup: np.ndarray
    cap_inf: np.ndarray             # cm², barras colocadas em cada seção
    cap_sup: np.ndarray
    al: list[float]                 # cm, decalagem de cada tramo

    @property
    def cobre(self) -> bool:
        """As barras cobrem o diagrama decalado em toda a viga."""
        return bool(np.all(self.cap_inf >= self.dec_inf - 1e-6)
                    and np.all(self.cap_sup >= self.dec_sup - 1e-6))


def decalar(x: np.ndarray, a: np.ndarray, al: np.ndarray) -> np.ndarray:
    """Diagrama decalado (18.3.2.3.1): em cada seção, o maior valor entre x − aℓ e x + aℓ (o
    diagrama deslocado de aℓ para os dois lados, no sentido desfavorável)."""
    out = np.empty(len(x))
    for i, xi in enumerate(x):
        sel = np.abs(x - xi) <= al[i] + 1e-9
        out[i] = float(np.max(a[sel]))
    return out


def _regioes(x: np.ndarray, a: np.ndarray, tol: float = 1e-6) -> list[tuple[int, int]]:
    """Índices (i0, i1) dos trechos contíguos com a > tol."""
    out, i0 = [], None
    for i, v in enumerate(a):
        if v > tol and i0 is None:
            i0 = i
        elif v <= tol and i0 is not None:
            out.append((i0, i - 1))
            i0 = None
    if i0 is not None:
        out.append((i0, len(a) - 1))
    return out


def _intervalo(x, a, i0, i1, lim) -> tuple[float, float] | None:
    sel = [i for i in range(i0, i1 + 1) if a[i] > lim + 1e-9]
    if not sel:
        return None
    return float(x[min(sel)]), float(x[max(sel)])


def detalhar(r: pc.Dimensionamento, nome: str, apoios: list[tuple[str, float]],
             op: OpcoesPassiva = OpcoesPassiva(), fck: float | None = None) -> Passiva:
    """A passiva de ``r`` em barras. apoios: (nome, largura em cm) de cada nó do modelo."""
    m = r.cg.modelo
    n = m.n
    sec = r.sp.sec
    bw, h, c = sec.bw, sec.h, op.c
    fck = fck if fck is not None else 30.0
    conc = fx.concreto(fck)
    aco = fx.aco(pm.ACOS.get(op.aco, 500.0))
    eta1 = anc.ETA1.get(op.aco, 2.25)
    t = [0.0 if not m.apoiado(j) else float(apoios[j][1]) for j in range(n + 1)]
    nomes = [apoios[j][0] for j in range(n + 1)]
    t0 = t[0]
    total = t0 / 2.0 + m.nos[-1] * 100.0 + t[-1] / 2.0

    def X(xm):
        return t0 / 2.0 + np.asarray(xm) * 100.0

    xs = X(r.x)
    face_e = [float(X(m.nos[j])) - t[j] / 2.0 for j in range(n + 1)]
    face_d = [float(X(m.nos[j])) + t[j] / 2.0 for j in range(n + 1)]
    cort = r.cortante
    al_tr = list(cort.al) if cort is not None else [h - r.par.dl] * n
    al_x = np.array([al_tr[min(m.tramo_de(float(xm)), n - 1)] for xm in r.x])
    a_inf, a_sup = np.asarray(r.as_inf, float), np.asarray(r.as_sup, float)
    dec_inf, dec_sup = decalar(xs, a_inf, al_x), decalar(xs, a_sup, al_x)

    posicoes: list[am.Posicao] = []
    ancoragens: list[am.Ancoragem] = []
    avisos: list[str] = []
    comprimentos: list[tuple[str, str, str]] = []
    a1 = pm.area_barra(op.phi)

    def fbd_(phi, topo):
        y = h - c - phi / 20.0 if topo else c + phi / 20.0
        boa = am.boa_aderencia(y, h)
        return boa, am.fbd(conc.fctm, pm.PADRAO.gama_c, eta1, boa, phi)

    def barra(face, qtd, phi, xa, xb, ge, gd, desc):
        xa, xb = max(xa, c), min(xb, total - c)
        if xb - xa < 1.0 or qtd <= 0:
            return None
        p = am.Posicao(0, face, qtd, phi, round(xb - xa, 1), ge, gd, desc, round(xa, 1))
        posicoes.append(p)
        return p

    def ponta(xp):
        return xp <= c + 1e-6 or xp >= total - c - 1e-6

    # ---- positivos de cada vão
    boa_i, fbd_i = fbd_(op.phi, False)
    lb_i = am.lb_basico(op.phi, fbd_i, aco.fyd)
    cortes_x = []
    for k in range(n):
        sel = np.nonzero((xs >= face_d[k] - 1e-6) & (xs <= face_e[k + 1] + 1e-6))[0]
        if m.balanco(k) or len(sel) == 0 or float(np.max(dec_inf[sel])) <= 1e-6:
            xa = c if k == 0 else face_e[k] - op.phi_porta
            xb = total if k == n - 1 else face_d[k + 1] + op.phi_porta
            pm_ = am.perna_minima(op.phi_porta, op.aco)
            barra(am.INFERIOR, 2, op.phi_porta, xa, xb, pm_ if ponta(xa) or xa <= c else 0,
                  pm_ if xb >= total - c else 0, f"porta-estribos inferior do tramo {k + 1}")
            continue
        amax = float(np.max(dec_inf[sel]))
        nb = max(2, math.ceil(amax / a1 - 1e-9))
        n_corr = min(nb, max(2, math.ceil(nb / 3 - 1e-9)))
        ganchos, pontas = [], []
        for j, lado in ((k, 0), (k + 1, 1)):
            if j in (0, n) and m.apoiado(j):
                vsd = float(cort.vsd[0 if lado == 0 else -1]) if cort is not None else 0.0
                d = h - r.par.dl
                as_calc = al_tr[k] / d * vsd / aco.fyd           # 18.3.2.4 b
                an = am.ancoragem(f"{n_corr} Ø{bitola(op.phi)} (inferior) em {nomes[j]}",
                                  op.phi, boa_i, fbd_i, aco.fyd, as_calc, n_corr * a1,
                                  t[j] - c, h - 2 * c, op.aco)
                ancoragens.append(an)
                if not an.ok:
                    avisos.append(f"Ancoragem de {an.rotulo} insuficiente: lb,nec = "
                                  f"{an.lb_nec:.1f} cm.")
                ganchos.append(min(an.perna, h - 2 * c))
                pontas.append(c if lado == 0 else total - c)
            elif j in (0, n):                                   # ponta livre
                ganchos.append(am.perna_minima(op.phi, op.aco))
                pontas.append(c if lado == 0 else total - c)
            else:                       # apoio interno: 10Ø além do eixo (as dos dois vãos se
                ganchos.append(0.0)     # cruzam sobre o apoio, sem lacuna no diagrama)
                xn = float(X(m.nos[j]))
                pontas.append(xn - op.phi if lado == 0 else xn + op.phi)
        barra(am.INFERIOR, n_corr, op.phi, pontas[0], pontas[1], ganchos[0], ganchos[1],
              f"positivo do tramo {k + 1} (até os apoios)")
        if nb > n_corr:
            iv = _intervalo(xs, dec_inf, sel[0], sel[-1], n_corr * a1)
            if iv:
                pa, pb = max(iv[0] - lb_i, pontas[0]), min(iv[1] + lb_i, pontas[1])
                barra(am.INFERIOR, nb - n_corr, op.phi, pa, pb, 0.0, 0.0,
                      f"positivo do tramo {k + 1} (cortado)")
                comprimentos.append((f"{nb - n_corr} Ø{bitola(op.phi)} inferior, tramo {k + 1}",
                                     f"{pa:.0f} a {pb:.0f} cm",
                                     f"diagrama decalado (aℓ = {al_tr[k]:.1f} cm) > "
                                     f"{n_corr * a1:.2f} cm² de {iv[0]:.0f} a {iv[1]:.0f} cm; "
                                     f"+ lb = {lb_i:.1f} cm"))
        cortes_x.append(float(xs[sel[int(np.argmax(np.asarray(r.md[0])[sel]))]]))

    # ---- negativos: trechos contíguos do diagrama decalado de cima
    boa_s, fbd_s = fbd_(op.phi, True)
    lb_s = am.lb_basico(op.phi, fbd_s, aco.fyd)
    longos = []
    for i0, i1 in _regioes(xs, dec_sup):
        amax = float(np.max(dec_sup[i0:i1 + 1]))
        nb = max(2, math.ceil(amax / a1 - 1e-9))
        grupos = [(nb, 0.0)] if nb <= 2 else [(math.ceil(nb / 2), 0.0)]
        if nb > 2:
            grupos.append((nb - grupos[0][0], grupos[0][0] * a1))
        for qtd, cap in grupos:
            iv = _intervalo(xs, dec_sup, i0, i1, cap)
            if iv is None:
                continue
            pa, pb = iv[0] - lb_s, iv[1] + lb_s
            ge = am.perna_minima(op.phi, op.aco) if pa <= c + 1e-6 else 0.0
            gd = am.perna_minima(op.phi, op.aco) if pb >= total - c - 1e-6 else 0.0
            rot = "longo" if cap == 0.0 else "curto"
            p = barra(am.SUPERIOR, qtd, op.phi, pa, pb, ge, gd,
                      f"negativo de {iv[0]:.0f} a {iv[1]:.0f} cm ({rot})")
            if p is not None and cap == 0.0 and qtd >= 2:
                longos.append((p.x0, p.x1))
            comprimentos.append((f"{qtd} Ø{bitola(op.phi)} superior ({rot})",
                                 f"{max(pa, c):.0f} a {min(pb, total - c):.0f} cm",
                                 f"diagrama decalado > {cap:.2f} cm² de {iv[0]:.0f} a "
                                 f"{iv[1]:.0f} cm; + lb = {lb_s:.1f} cm"))
        j = min(range(n + 1), key=lambda jj: abs(float(X(m.nos[jj])) - xs[(i0 + i1) // 2]))
        if 0 < j < n:
            cortes_x.append(face_e[j])

    # ---- porta-estribos em cima fora dos negativos longos, com traspasse lb
    pm_p = am.perna_minima(op.phi_porta, op.aco)
    lap = am.lb_basico(op.phi_porta, fbd_(op.phi_porta, True)[1], aco.fyd)
    lacunas, xa = [], c
    for x0, x1 in sorted(longos):
        if x0 > xa + 1e-6:
            lacunas.append((xa, x0))
        xa = max(xa, x1)
    if xa < total - c - 1e-6:
        lacunas.append((xa, total - c))
    for y0, y1 in lacunas:
        pa = y0 if y0 <= c + 1e-6 else y0 - lap
        pb = y1 if y1 >= total - c - 1e-6 else y1 + lap
        barra(am.SUPERIOR, 2, op.phi_porta, pa, pb, pm_p if ponta(pa) else 0.0,
              pm_p if ponta(pb) else 0.0, "porta-estribos")

    # ---- estribos de cada tramo pela cortante
    estribos = []
    for k in range(n):
        x0 = c if (k == 0 and not m.apoiado(0)) else face_d[k]
        x1 = total - c if (k == n - 1 and not m.apoiado(n)) else face_e[k + 1]
        trecho = x1 - x0
        if cort is not None:
            sel = (r.x >= m.nos[k] - 1e-9) & (r.x <= m.nos[k + 1] + 1e-9)
            asw = float(np.max(cort.asw[sel]))                 # cm²/m, dois ramos
            vmax = float(np.max(cort.vsd[sel]))
            d = cort.d
            smax = min(0.6 * d, 30.0) if vmax <= 0.67 * cort.vrd2 else min(0.3 * d, 20.0)
        else:
            asw, smax = 0.0, 20.0
        for phit in [p for p in pm.BITOLAS_MM if p >= op.phit][:4]:
            s = 2 * pm.area_barra(phit) / (asw / 100.0) if asw > 0 else smax
            s = math.floor(min(s, smax) * 2.0 + 1e-9) / 2.0
            if s >= 10.0 or phit >= 10.0:
                break
        estribos.append(am.Estribo(0, max(1, math.ceil(trecho / s - 1e-9)), phit, 2, s,
                                   bw - 2 * c, h - 2 * c, am.gancho_estribo(phit), trecho, x0))

    # ---- pele (17.3.5.2.3)
    pele = dt.armadura_pele(bw, h)
    arr = None
    if pele is not None:
        arr = dt.armar_pele(pele, 8.0, bw, c, op.phit, c + 2.0, h - c - 2.0)
        barra(am.PELE, 2 * arr.n_face, arr.phi, c, total - c, 0.0, 0.0,
              "armadura de pele (as duas faces)")

    posicoes[:] = _juntar_iguais(posicoes)
    v_ns = SimpleNamespace(c=c, phit=op.phit, bw=bw, h=h, brita=op.brita)
    cortes = []
    for x in sorted(set(round(v, 1) for v in cortes_x)):
        cortes.append(am.Corte("", x))
    for i, q in enumerate(cortes):
        q.rotulo = chr(ord("A") + i)
        q.barras = _secao_no_corte(posicoes, q.x, v_ns, arr)
    lista = [am.Apoio(nomes[j], face_e[j], t[j]) for j in range(n + 1) if m.apoiado(j)]
    l0s = [face_e[k + 1] - face_d[k] for k in range(n)]
    arm = am.Armacao(nome, bw, h, c, lista, total, l0s, posicoes, estribos, ancoragens, avisos,
                     cortes, comprimentos, m.ext[0] == ef.LIVRE, m.ext[1] == ef.LIVRE)
    arm.numerar()
    arm.origens = [(m.nos[k], float(X(m.nos[k]))) for k in range(n)]

    cap_i = _capacidade(arm, am.INFERIOR, xs)
    cap_s = _capacidade(arm, am.SUPERIOR, xs)
    p = Passiva(arm, xs, a_inf, a_sup, dec_inf, dec_sup, cap_i, cap_s, al_tr)
    if not p.cobre:
        arm.avisos.append("As barras não cobrem todo o diagrama decalado: confira a bitola.")
    return p


# `_juntar_iguais` e `_secao_no_corte` vieram de `viga.py` do VigaCalc sem mudança (24/11/2026): eram as únicas
# funções de lá que a passiva usava; o resto do `viga.py` (a página de cálculo do app) é o motor das vigas, que no
# Estructo é `estructo/vigas/` (motor único, revisão de otimização item 4).

def _juntar_iguais(posicoes: list[am.Posicao]) -> list[am.Posicao]:
    """Barras da mesma face, bitola e forma no mesmo trecho (os negativos de dois apoios
    próximos, por exemplo) viram uma posição só, com as quantidades somadas."""
    saida: list[am.Posicao] = []
    for p in posicoes:
        chave = (p.face, p.phi, round(p.x0, 1), round(p.reto, 1), p.gancho_e, p.gancho_d)
        igual = next((q for q in saida if (q.face, q.phi, round(q.x0, 1), round(q.reto, 1),
                                           q.gancho_e, q.gancho_d) == chave), None)
        if igual is None or p.face == am.PELE:
            saida.append(p)
        else:
            igual.qtd += p.qtd
            igual.descricao += f" + {p.descricao}"
    return saida


def _secao_no_corte(posicoes: list[am.Posicao], x: float, v: SimpleNamespace,
                    pele: dt.Pele | None) -> list[tuple[float, float, float, bool]]:
    """Barras que o corte em x atravessa, tiradas das posições da elevação: em cada face, as
    mais grossas na primeira camada (nos cantos do estribo) e o que não cabe nas seguintes,
    com os espaçamentos livres mínimos do 18.3.2.2. (x, prof a partir do topo, Ø, pele)."""
    interno = v.c + v.phit / 10.0
    livre = v.bw - 2.0 * interno
    barras: list[tuple[float, float, float, bool]] = []
    for face in (am.SUPERIOR, am.INFERIOR):
        phis = sorted((p.phi for p in posicoes if p.face == face
                       and p.x0 - 1e-6 <= x <= p.x1 + 1e-6 for _ in range(p.qtd)),
                      reverse=True)
        if not phis:
            continue
        ah, av = dt.espacamentos(phis[0], v.brita)
        camadas: list[list[float]] = []
        for phi in phis:
            atual = camadas[-1] if camadas else None
            if atual is not None and sum(atual) / 10.0 + phi / 10.0 + len(atual) * ah \
                    <= livre + 1e-9:
                atual.append(phi)
            else:
                camadas.append([phi])
        if len(camadas) > 1 and len(camadas[-1]) == 1 and len(camadas[-2]) > 2:
            camadas[-1].insert(0, camadas[-2].pop())      # nenhuma camada com uma barra só
        prof = interno
        for i, cam in enumerate(camadas):
            d_max = max(cam) / 10.0
            prof += (d_max / 2.0) if i == 0 else (av + d_max / 2.0)
            # as duas mais grossas nos cantos, as outras entre elas
            ordem = [cam[0], *cam[2:], cam[1]] if len(cam) > 1 else cam
            folga = (livre - sum(ordem) / 10.0) / (len(ordem) - 1) if len(ordem) > 1 else 0.0
            xb = interno
            for phi in ordem:
                y = prof if face == am.SUPERIOR else v.h - prof
                barras.append((xb + phi / 20.0, y, phi, False))
                xb += phi / 10.0 + folga
            prof += d_max / 2.0
    if pele is not None and any(p.face == am.PELE and p.x0 - 1e-6 <= x <= p.x1 + 1e-6
                                for p in posicoes):
        barras += [(b.x, b.prof, b.phi, True) for b in pele.barras]
    return barras


def _capacidade(arm: am.Armacao, face: str, xs: np.ndarray) -> np.ndarray:
    """Área das barras da face presentes em cada seção (o "degrau" da cobertura). O lb já
    entra no corte das barras, então aqui é a área geométrica das barras na seção."""
    cap = np.zeros(len(xs))
    for p in arm.posicoes:
        if p.face != face:
            continue
        dentro = (xs >= p.x0 - 1e-6) & (xs <= p.x1 + 1e-6)
        cap += np.where(dentro, p.qtd * pm.area_barra(p.phi), 0.0)
    return cap


def bitola(phi: float) -> str:
    return f"{phi:g}".replace(".", ",")
