"""W.8 (fatia 1, 23/11/2026): a protensão na tela «Diagramas da viga». Sem Qt.

Pedido do Eng. Rodrigo (23/11/2026): a tela aprovada em 18/11 fica como está e, na viga protendida, ganha a elevação do
cabo médio no mesmo x dos diagramas; o cabo se edita ali (um ponto puxado para cima ou para baixo, ou um trecho reto), a
protensão se recalcula (VigaCalc: perdas, hiperestático, tensões, passiva) e os diagramas da protensão se refazem; em
qualquer x, a verificação da seção transversal.

Fontes: o resultado do VigaCalc (`protensao_calculo.Dimensionamento`): cabo médio `y` (cm do fundo), momento da
protensão `m1 + m_hip` com P∞ (kN·m), tensões nas fibras por combinação (ato, qp, freq, rara; MPa, tração positiva:
máximas e mínimas entre q máximo e mínimo) e os limites do nível de protensão (NBR 6118:2023, 17.2.4.3.2 no ato e
Tabela 13.4 em serviço), passiva necessária (ELU 17.2.2 e mínima 17.3.5.2.1) e Md.

Unidades: s em m ao longo do eixo da viga (o dos diagramas), y e h em cm, momentos em kN·m, tensões em MPa.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

COMBOS = ("ato", "qp", "freq", "rara")
ROTULO_COMBO = {"ato": "Ato", "qp": "Quase permanente", "freq": "Frequente", "rara": "Rara"}


@dataclass
class ProtensaoNosDiagramas:
    s: tuple[float, ...]                       # m, estações (eixo da viga)
    y: tuple[float, ...]                       # cm, cabo médio
    h: float                                   # cm
    yb: float                                  # cm, centro de gravidade da seção (do fundo)
    mp: tuple[float, ...]                      # kN·m, momento da protensão (P∞: isostático + hiperestático)
    tensoes: dict[str, tuple]                  # combo → (σinf máx, σsup máx, σinf mín, σsup mín), MPa
    limites: dict[str, tuple]                  # combo → (tração inf, tração sup, compressão, critério)
    n: int
    s_origem: float                            # m: x do VigaCalc = s − s_origem
    limites_cabo: tuple[float, float]          # cm, faixa permitida do cabo médio (a_inf, h − a_sup)
    edicoes: list = field(default_factory=list)
    ok_servico: bool = True
    ok_ato: bool = True
    hip: tuple = ((), ())                      # MPa: (σinf, σsup) do momento hiperestático (P∞)

    def x(self, s: float) -> float:
        return float(s) - self.s_origem

    def y_em(self, s: float) -> float:
        return float(np.interp(s, self.s, self.y))


def tensoes_hiperestatico(m_hip, w_inf: float, w_sup: float) -> tuple[tuple, tuple]:
    """Tensões do momento hiperestático nas fibras (MPa, tração positiva; M positivo traciona embaixo): σ = M/W,
    resistência dos materiais (NBR 6118:2023, 17.2.4.3.2, verificação de tensões no estádio I). M em kN·m, W em cm³:
    σ (MPa) = M · 100 / W · 10."""
    m = np.asarray(m_hip, float)
    return tuple(float(v) for v in m * 1000.0 / w_inf), tuple(float(v) for v in -m * 1000.0 / w_sup)


def montar(prot, edicoes=()) -> ProtensaoNosDiagramas:
    r = prot.dimensionamento
    s = tuple(float(v) for v in prot.s(r.x))
    ten = {c: tuple(tuple(float(v) for v in a) for a in r.tensoes[c]) for c in COMBOS if c in r.tensoes}
    lim = {c: tuple(r.limites[c]) for c in COMBOS if c in r.limites}
    return ProtensaoNosDiagramas(s, tuple(float(v) for v in r.y), float(prot.secao.h), float(r.sp.yb),
                                 tuple(float(v) for v in r.m_protensao()), ten, lim, int(r.n), float(prot.s_origem),
                                 (float(r.par.a_inf), float(prot.secao.h - r.par.a_sup)),
                                 [list(e) for e in edicoes], bool(r.ok_servico), bool(r.ok_ato),
                                 tensoes_hiperestatico(r.m_hip, float(r.sp.w_inf), float(r.sp.w_sup)))


def _em(r, arr, x):
    return float(np.interp(x, r.x, np.asarray(arr, float)))


def secao_em(prot, s: float) -> list[tuple[str, str, bool | None]]:
    """Verificação da seção transversal em `s` (m ao longo da viga): (grandeza, valor, atende ou None) — posição do cabo,
    excentricidade, P∞, momento da protensão e, por combinação, as tensões nas fibras contra os limites; a passiva
    necessária e o Md."""
    r = prot.dimensionamento
    x = float(s) - prot.s_origem
    x = min(max(x, float(r.x[0])), float(r.x[-1]))
    y = _em(r, r.y, x)
    e = (r.sp.yb - y)
    P = _em(r, r.p_total(), x)
    out = [("x no modelo", f"{x:.2f} m", None), ("Cabo médio (do fundo)", f"{y:.1f} cm", None),
           ("Excentricidade (CG − cabo)", f"{e:.1f} cm", None), ("Cordoalhas", f"{int(r.n)}", None),
           ("P∞", f"{P:.0f} kN", None), ("Momento da protensão (P∞)", f"{_em(r, r.m_protensao(), x):.1f} kN·m", None)]
    for c in COMBOS:
        if c not in r.tensoes:
            continue
        si, ss, ci, cs = (_em(r, a, x) for a in r.tensoes[c])
        lt_i, lt_s, lc, crit = r.limites[c]
        for fibra, t, comp, lt in (("inf", si, ci, lt_i), ("sup", ss, cs, lt_s)):
            ok = comp >= lc - 1e-6 and (lt is None or t <= lt + 1e-6)
            limite = f"lim. {('—' if lt is None else f'{lt:+.2f}')} / {lc:+.2f}"
            out.append((f"σ {fibra} ({ROTULO_COMBO[c]})", f"{comp:+.2f} a {t:+.2f} MPa ({limite}; {crit})", ok))
    mh = _em(r, r.m_hip, x)
    out.append(("σ hiperestático (inf / sup)", f"{mh * 1000.0 / r.sp.w_inf:+.2f} / {-mh * 1000.0 / r.sp.w_sup:+.2f} MPa",
                None))
    out.append(("As passiva embaixo", f"{_em(r, r.as_inf, x):.2f} cm²", None))
    out.append(("As passiva em cima", f"{_em(r, r.as_sup, x):.2f} cm²", None))
    md_max, md_min = (_em(r, a, x) for a in r.md)
    out.append(("Md (máx / mín)", f"{md_max:.1f} / {md_min:.1f} kN·m", None))
    return out


def recalcular(vp, edificio, pavimento, viga, edicoes) -> object:
    """A protensão da viga com o cabo médio editado (`Tracado.edicoes`): mesmo modelo, cargas e parâmetros; devolve a
    `ProtensaoDaViga` nova (não grava nada)."""
    from estructo.protensao import processamento as pp
    esf_n = getattr(vp.protensao, "esforco_natureza", None)
    if esf_n is None:
        raise ValueError(f"{vp.nome}: sem as cargas por natureza da grelha")
    novo = pp.mais_exigente([(k, pp.dimensionar(vp.entrada, natureza, edificio, pavimento, viga, parametros=vp.protensao.parametros,
                                                edicoes=tuple(tuple(e) for e in edicoes), secao=vp.protensao.secao,
                                                elu=getattr(vp.protensao, "elu", None), moveis=getattr(vp.protensao, "moveis", ())))
                             for k, natureza in getattr(vp.protensao, "ocorrencias", ()) or ((1, esf_n),)], vp.entrada)
    novo.natureza_elu = getattr(vp.protensao, "natureza_elu", None)
    return novo
