"""U.12f1: seção avulsa à flexão composta oblíqua (calculadora de seção, pedido do Eng. Rodrigo de 13/11/2026).

Sem Qt. Seção retangular (b em x, h em y) ou circular (diâmetro), centrada na origem, ou L, U e vazada na caixa b × h
com o centroide na origem (U.10b2c; barras por número pelo `arranjo_poligonal`, com a distância máxima entre eixos); barras por número (retangular:
nx por face em x e ny por face em y, como o arranjo do U.10b1; circular: n barras iguais num círculo) ou por tabela de
coordenadas (x, y em m; φ em mm). O ELU sai do núcleo de seção (`estructo.concreto.secao`), já validado (U.3 a U.6):
superfície, curvas e limites de N (17.2.2 e 17.2.5).

- Eixo das barras a c + φt + φ/2 da face (18.4.2.2; cobrimento 7.4.7.6).
- Circular: raio das barras R − c − φt − φ/2, a 1ª em ângulo 0 e as demais no sentido anti-horário; seis barras no
  mínimo (18.4.2.2).
Unidades: m, mm (bitolas), MPa, kN e kN·m; N > 0 compressão.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

FORMAS = ("retangular", "circular", "L", "U", "T", "vazada")
POLIGONAIS = ("L", "U", "T", "vazada")


@dataclass(frozen=True)
class DadosSecaoAvulsa:
    forma: str = "retangular"
    b: float = 0.20                 # m, retangular (em x)
    h: float = 0.50                 # m, retangular (em y)
    diametro: float = 0.40          # m, circular
    cobrimento: float = 0.03        # m
    estribo_mm: float = 5.0
    bitola_mm: float = 12.5
    nx: int = 2                     # retangular: barras por face em x (contando os cantos)
    ny: int = 3                     # retangular: barras por face em y
    n_barras: int = 6               # circular
    esp_x: float = 0.15             # m, L, U e vazada: espessura das pernas/paredes medida em x (perna ao longo de y)
    esp_y: float = 0.15             # m, L, U e vazada: espessura das pernas/paredes medida em y (perna ao longo de x)
    esp_x2: float = 0.0             # m, U: espessura da aba da direita (0 = esp_x; U.10b2k)
    h2: float = 0.0                 # m, U: altura da aba da direita, com a alma (0 = h; h é a da esquerda)
    espacamento_mm: float = 0.0     # L, U e vazada: eixos de barras vizinhas a até este valor; 0 = mín(2·bmín; 400)
    tabela: tuple | None = None     # ((x, y, φ mm), ...): substitui as barras por número
    fck: float = 30.0               # MPa
    gama_c: float = 1.4
    fyk: float = 500.0              # MPa
    gama_s: float = 1.15
    es: float = 210_000.0           # MPa (8.3.5)


@dataclass(frozen=True)
class ResumoSecao:
    area_concreto: float            # m²
    area_aco: float                 # m²
    taxa: float                     # As/Ac
    n_min: float                    # kN, tração uniforme (17.2.2)
    n_max: float                    # kN, compressão uniforme
    aproveitamento: float | None    # |M|/|MRd| no N da solicitação (D-224); None sem solicitação


def _dentro(d: DadosSecaoAvulsa, x: float, y: float, secao=None) -> bool:
    if d.forma == "circular":
        return math.hypot(x, y) < d.diametro / 2.0
    if d.forma in POLIGONAIS:
        return bool(secao.contem(x, y))
    return abs(x) < d.b / 2.0 and abs(y) < d.h / 2.0


def contorno_poligonal(d: DadosSecaoAvulsa) -> tuple[list, list]:
    """(contornos, furos) da L, da U ou da vazada na caixa b × h, com o centroide na origem (U.10b2c).
    L: perna ao longo de x embaixo (espessura esp_y) e perna ao longo de y à esquerda (espessura esp_x);
    U: alma embaixo (esp_y) e abas à esquerda (esp_x, altura h) e à direita (esp_x2, altura h2; 0 = as da esquerda),
    aberta para cima; a caixa tem a altura da aba maior;
    T (fatia 4 de pilares, 20/11/2026): mesa em cima ao longo de x (largura b, espessura esp_y) e alma centrada
    embaixo (espessura esp_x), altura total h;
    vazada: paredes de cima e de baixo com esp_y e dos lados com esp_x."""
    b, h, tx, ty = d.b, d.h, d.esp_x, d.esp_y
    if min(b, h, tx, ty) <= 0.0:
        raise ValueError("dimensões e espessuras devem ser positivas")
    if d.forma == "L":
        if tx >= b or ty >= h:
            raise ValueError("espessura da perna maior que a caixa")
        ext, furos = [(0, 0), (b, 0), (b, ty), (tx, ty), (tx, h), (0, h)], []
    elif d.forma == "U":
        tx2, h2 = d.esp_x2 or tx, d.h2 or h
        if tx + tx2 >= b or ty >= min(h, h2) or min(tx2, h2) <= 0.0:
            raise ValueError("espessura das abas ou da alma maior que a caixa")
        ext, furos = [(0, 0), (b, 0), (b, h2), (b - tx2, h2), (b - tx2, ty), (tx, ty), (tx, h), (0, h)], []
    elif d.forma == "T":
        if tx >= b or ty >= h:
            raise ValueError("espessura da alma ou da mesa maior que a caixa")
        xa = (b - tx) / 2.0
        ext, furos = [(xa, 0), (xa + tx, 0), (xa + tx, h - ty), (b, h - ty), (b, h), (0, h), (0, h - ty),
                      (xa, h - ty)], []
    else:
        if 2 * tx >= b or 2 * ty >= h:
            raise ValueError("paredes mais grossas que a caixa")
        ext, furos = [(0, 0), (b, 0), (b, h), (0, h)], [[(tx, ty), (b - tx, ty), (b - tx, h - ty), (tx, h - ty)]]
    from estructo.concreto.secao import Concreto, SecaoConcreto
    xc, yc = SecaoConcreto(Concreto(30.0), [ext], furos).centroide
    mover = lambda pts: [(x - xc, y - yc) for x, y in pts]          # noqa: E731
    return [mover(ext)], [mover(f) for f in furos]


def _barras_circulares(d: DadosSecaoAvulsa, aco):
    from estructo.concreto.secao import Barra
    if d.n_barras < 6:
        raise ValueError(f"seção circular com {d.n_barras} barras: no mínimo 6 barras (18.4.2.2)")
    r = d.diametro / 2.0 - d.cobrimento - d.estribo_mm / 1000.0 - d.bitola_mm / 2000.0
    if r <= 0.0:
        raise ValueError("a seção não comporta o cobrimento, o estribo e a barra")
    return [Barra(r * math.cos(2 * math.pi * k / d.n_barras), r * math.sin(2 * math.pi * k / d.n_barras),
                  d.bitola_mm, aco) for k in range(d.n_barras)]


def montar_secao(d: DadosSecaoAvulsa):
    """`SecaoConcreto` da seção avulsa (ValueError com o motivo quando os dados não fecham)."""
    from estructo.concreto.secao import Aco, Barra, Concreto, SecaoConcreto
    from estructo.pilares.arranjos import ArranjoRetangular
    if d.forma not in FORMAS:
        raise ValueError(f"forma de seção desconhecida: {d.forma!r} (use {' ou '.join(FORMAS)})")
    concreto = Concreto(d.fck, gama_c=d.gama_c)
    aco = Aco(fyk=d.fyk, gama_s=d.gama_s, es=d.es)
    poli = None
    if d.forma in POLIGONAIS:
        contornos, furos = contorno_poligonal(d)
        poli = SecaoConcreto(concreto, contornos, furos)
    if d.tabela is not None:
        barras = []
        for x, y, phi in d.tabela:
            if not _dentro(d, float(x), float(y), poli):
                raise ValueError(f"barra em ({x:.3f}; {y:.3f}) fora da seção".replace(".", ","))
            barras.append(Barra(float(x), float(y), float(phi), aco))
    elif d.forma == "circular":
        barras = _barras_circulares(d, aco)
    elif poli is not None:
        from estructo.pilares.arranjo_poligonal import (
            ArranjoPoligonal,
            com_encontros,
            intermediarias_para,
            menor_espessura,
            n_encontros,
        )
        s_alvo = d.espacamento_mm or min(2.0 * menor_espessura(poli) * 1000.0, 400.0)      # 18.4.2.2
        enc = com_encontros(poli)       # L, U: barra nos encontros dos estribos (Eng. Rodrigo, 20/11/2026)
        inter = intermediarias_para(poli, d.bitola_mm, s_alvo, cobrimento=d.cobrimento, estribo_mm=d.estribo_mm,
                                    encontros=enc)
        n_enc = n_encontros(poli, d.bitola_mm, cobrimento=d.cobrimento, estribo_mm=d.estribo_mm)
        barras = ArranjoPoligonal(d.bitola_mm, inter, s_alvo, n_enc).barras(poli, cobrimento=d.cobrimento,
                                                                           estribo_mm=d.estribo_mm, aco=aco)
    else:
        barras = ArranjoRetangular(d.nx, d.ny, d.bitola_mm).barras(d.b, d.h, cobrimento=d.cobrimento,
                                                                    estribo_mm=d.estribo_mm, aco=aco)
    if poli is not None:
        poli.barras = list(barras)
        return poli
    if d.forma == "circular":
        return SecaoConcreto.circular(concreto, d.diametro, barras)
    return SecaoConcreto.retangular(concreto, d.b, d.h, barras)


def resumo(secao, solicitacao: tuple[float, float, float] | None = None) -> ResumoSecao:
    """Áreas, taxa, limites de N e, com (N, Mx, My) dado, o aproveitamento com N constante (D-224)."""
    from estructo.concreto.secao.elu import aproveitamento_n_constante, limites_normal
    a_s = sum(b.area for b in secao.barras)
    n_min, n_max = limites_normal(secao)
    ap = None if solicitacao is None else aproveitamento_n_constante(secao, *solicitacao)
    return ResumoSecao(secao.area, a_s, a_s / secao.area, n_min, n_max, ap)


# --- U.12f2: diagrama N, M, 1/r (15.3.1, Figura 15.1) ------------------------------------------------------------
# direção na convenção da tela (contrato dos pilares): "x" = Mx > 0, que comprime o lado −y (β = −π/2 no núcleo,
# em que +Mx comprime o +y); "y" = My > 0, que comprime o lado +x (β = 0)
BETA_DA_DIRECAO = {"x": -math.pi / 2.0, "y": 0.0}


@dataclass(frozen=True)
class DiagramaNM1R:
    direcao: str
    n: float                        # kN, N de cálculo dado
    gama_f3: float
    curva_elu: tuple                # ((1/r em 1/m, M em kN·m), ...): diagrama de ELU (0,85·fcd), com N
    curva_2a: tuple                 # diagrama de 2ª ordem (1,10·fcd, D-223), com N/γf3
    m_rd: float                     # kN·m, momento resistente em N (fim da curva de ELU)
    rigidez: object | None          # momento_curvatura.RigidezSecante (ponto B em MRd/γf3), None se não alcança
    porque: str = ""                # motivo quando a rigidez secante não sai


def diagrama_nm1r(secao, n: float, direcao: str = "x", gama_f3: float = 1.1, n_pontos: int = 40) -> DiagramaNM1R:
    """Curvas M × 1/r com N dado (diagrama de ELU) e com N/γf3 (diagrama de 2ª ordem) e a rigidez secante
    (EI)sec = (MRd/γf3)/(1/r)B da Figura 15.1 (15.3.1), na direção dada. Momentos positivos na direção."""
    from dataclasses import replace

    from estructo.concreto.secao.materiais import DIAGRAMA_ELU, DIAGRAMA_SEGUNDA_ORDEM
    from estructo.concreto.secao.momento_curvatura import SemEquilibrio, curva_momento_curvatura, rigidez_secante
    if direcao not in BETA_DA_DIRECAO:
        raise ValueError(f"direção desconhecida: {direcao!r} (use x ou y)")
    beta = BETA_DA_DIRECAO[direcao]
    elu = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ELU, fluencia=0.0))
    seg = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_SEGUNDA_ORDEM))
    c_elu = tuple((p.curvatura, p.momento) for p in curva_momento_curvatura(elu, n, beta, n_pontos=n_pontos))
    c_2a = tuple((p.curvatura, p.momento) for p in curva_momento_curvatura(seg, n / gama_f3, beta,
                                                                         n_pontos=n_pontos))
    try:
        rig, porque = rigidez_secante(secao, n, beta, gama_f3), ""
    except (SemEquilibrio, ValueError) as e:
        rig, porque = None, str(e)
    m_rd = rig.m_rd if rig is not None else (c_elu[-1][1] if c_elu else 0.0)
    return DiagramaNM1R(direcao, n, gama_f3, c_elu, c_2a, m_rd, rig, porque)


# --- U.12f3: tensões em serviço no estádio II (17.3.3.2) ------------------------------------------------------------


def alfa_e_servico(fck: float, es: float = 210_000.0) -> float:
    """αe = Es/Ecs do estádio II (17.3.3.2), com Ecs da 8.2.8 (agregado padrão, granito) e Es da 8.3.5.

    Decisão do Eng. Rodrigo na D-291 (14/11/2026): αe = Es/Ecs no Estructo inteiro, como nas vigas, em vez de 15."""
    from estructo.normas.materiais_6118 import modulo_secante
    return es / modulo_secante(fck)


@dataclass(frozen=True)
class ResultadoServico:
    convergiu: bool
    plano: object                   # PlanoDeformacao (núcleo)
    secao: object                   # a seção no diagrama do estádio II (para desenhar as tensões)
    sigma_barras: tuple             # MPa por barra, na ordem da seção; + compressão, − tração
    sigma_c_max: float              # MPa, maior compressão no concreto (vértices)
    escoou: bool                    # alguma barra chegou a fyd: fora do regime elástico admitido no estádio II
    alfa_e: float = 0.0             # Es/Ec usado


def tensoes_servico(secao, n: float, mx: float, my: float, alfa_e: float | None = None) -> ResultadoServico:
    """Tensões nas barras e no concreto para (N, Mx, My) de serviço no núcleo (kN, kN·m): estádio II, concreto linear
    com Ec = Es/αe na compressão e sem tração, aço linear (17.3.3.2). Tensões em MPa. Sem `alfa_e`, αe = Es/Ecs
    (`alfa_e_servico`, D-291)."""
    from dataclasses import replace

    from estructo.concreto.secao.equilibrio import equilibrio
    from estructo.concreto.secao.materiais import DIAGRAMA_ESTADIO_II
    es = secao.barras[0].aco.es if secao.barras else 210_000.0          # MPa, 8.3.5 (seção sem barras)
    if alfa_e is None:
        alfa_e = alfa_e_servico(secao.concreto.fck, es)
    if alfa_e <= 0.0:
        raise ValueError("αe deve ser positivo")
    s2 = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ESTADIO_II, fluencia=0.0,
                                         modulo_linear=es / alfa_e))
    r = equilibrio(s2, n, mx, my)
    p = r.plano
    sig = tuple(float(b.aco.tensao(p.em(b.x, b.y))) / 1000.0 for b in s2.barras)
    ext = s2.extremos()
    eps_max = float(np.max(p.em(ext[:, 0], ext[:, 1])))
    escoou = any(abs(v) >= b.aco.fyd / 1000.0 - 1e-6 for v, b in zip(sig, s2.barras))
    return ResultadoServico(r.convergiu, p, s2, sig, float(s2.concreto.tensao(eps_max)) / 1000.0, escoou, alfa_e)
