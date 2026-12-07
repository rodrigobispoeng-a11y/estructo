"""LP.7a: a protensão das lajes na punção do pilar (NBR 6118:2023, 19.5.3.2, 19.5.4, 19.5.5 e 20.3.2.6). Sem Qt.

Lê os cabos em planta do pavimento (`Pavimento.cabos_laje`, LP.5) e dá ao motor do CalcPunc (`calcpunc.calculo`, que já
tem σcp,x, σcp,y e Σ Pk,inf·sen α) o que a laje protendida põe no pilar. Hipóteses na D-1236 (as conservadoras):

1. Força do cabo (D-1271): P∞ no ponto do cabo mais perto do pilar = P(t = 0) ali, depois do atrito e da acomodação
   (pelas alturas gravadas no cabo), × (1 − perda estimada da RPU, as diferidas; padrão 15 %), como a listagem de
   perdas do TQS; P0 = a força gravada no cabo pelo «Gerar todos» ou, sem ela, a da RPU (`elevacao_rpu.forca_por_cabo`);
   cabo avulso (sem RPU) com a perda padrão de 15 %.
2. Direção do cabo no pilar (x ou y do sistema do pilar): a da tangente do cabo no ponto mais perto do pilar.
3. σcp,i = NSd,i/Ac,i (19.5.3.2) com NSd = 0,9·ΣP∞ (γp favorável, 11.7.1) dos cabos na direção i que atravessam a
   seção do contorno C′: os que passam a até 2d do pilar. Ac,i = h·bi, bi = a dimensão do pilar perpendicular a i mais
   2d de cada lado com laje (a mesma largura do CalcPunc, D57). A norma pede a distribuição real da protensão na seção
   da laje «como um todo»: com cabos concentrados em faixa, a compressão se espalha pela largura da RPU; adota-se o
   MENOR entre esse σcp local e o da RPU espalhada (Σ P∞ de todos os cabos da RPU / largura da RPU / h). Abaixo de
   1 MPa numa direção o motor despreza σcp (19.5.3.2).
4. τPd (19.5.5): Σ Pk,inf·sen α dos cabos que passam a menos de d/2 da face do pilar, em cada ponto onde o cabo cruza
   o contorno C′ (a 2d das faces): α = inclinação do cabo ali, pela altura do eixo gravada no cabo
   (`CaboLaje.alturas`, LP.5b). O cabo que desce ao se afastar do pilar alivia (+); o que sobe agrava (−, a soma entra
   com sinal). O motor usa a mesma soma nos contornos além de C′ (C″): o cabo parabólico fica mais inclinado longe
   do pilar, então a inclinação em C′ é a menor, a favor da segurança. Pk,inf sem γp, como a fórmula da norma.
5. Colapso progressivo (19.5.4 com 20.3.2.6): os cabos que passam POR DENTRO do pilar entram como parte da armadura
   contra o colapso só com pelo menos dois cabos em cada direção; cada cabo cruza duas faces (uma na borda), com
   Ap·fpyd/fyd de área equivalente, fpyd = 0,9·fptk/1,15 (NBR 7483 e 8.4.5). Sem somar com as barras: a armadura
   contra o colapso só é dispensada quando os cabos SOZINHOS dão a As,ccp necessária.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.geometria import poligonos as pg
from estructo.puncao.calcpunc import parametros as pm

GAMA_P_FAVORAVEL = 0.9          # 11.7.1: protensão favorável no ELU
PERDA_PADRAO = 0.15             # cabo avulso: a perda estimada padrão da RPU (TQS)
PASSO = 0.01                    # m, varredura do cabo perto do pilar atrás dos cruzamentos com o contorno C′
DELTA_INCLINACAO = 0.05         # m, meio intervalo da diferença central da inclinação
CABOS_MIN_COLAPSO = 2           # 20.3.2.6: no mínimo dois cabos em cada direção dentro do pilar

Ponto = tuple[float, float]


@dataclass
class CaboNoPilar:
    nome: str
    direcao: str                 # "x" ou "y" do sistema do pilar
    p_inf: float                 # kN por cabo (feixe), P∞
    cordoalhas: int
    area_cordoalha: float        # cm²
    fptk: float                  # MPa
    distancia: float             # m, do eixo do cabo ao pilar (0 = atravessa o pilar)
    rpu_id: str = ""
    cruzamentos: list[tuple[float, float]] = field(default_factory=list)   # (α em graus com sinal, P·sen α kN)

    @property
    def p_sen(self) -> float:
        return sum(c[1] for c in self.cruzamentos)


@dataclass
class ProtensaoNoPilar:
    """O que a protensão dá ao pilar. `cabos_motor` é o dicionário por direção do motor (`calc.Laje.cabos`, D57)."""
    d: float                                 # cm
    h: float                                 # cm
    cabos: list[CaboNoPilar] = field(default_factory=list)
    sigma_cp: dict[str, float] = field(default_factory=dict)          # MPa, adotado
    sigma_local: dict[str, float] = field(default_factory=dict)       # MPa, na largura do C′
    sigma_rpu: dict[str, float | None] = field(default_factory=dict)  # MPa, RPU espalhada (None = só avulsos)
    largura: dict[str, float] = field(default_factory=dict)           # cm, bi do C′
    p_sen: float = 0.0                       # kN, Σ Pk,inf·sen α (19.5.5)
    faces: dict[str, int] = field(default_factory=dict)              # faces com laje cruzadas por direção
    avisos: list[str] = field(default_factory=list)

    @property
    def tem_cabos(self) -> bool:
        return bool(self.cabos)

    def dentro(self, direcao: str) -> list[CaboNoPilar]:
        """Os cabos da direção que passam por dentro do pilar."""
        return [c for c in self.cabos if c.direcao == direcao and c.distancia <= 1e-9]

    def as_equivalente(self, fyd: float, faces: dict[str, int]) -> float | None:
        """cm²: a área de barras equivalente aos cabos que passam dentro do pilar (20.3.2.6), Σ Ap·fpyd/fyd por face
        cruzada; None quando alguma direção tem menos de dois cabos dentro do pilar. `faces` = faces com laje
        cruzadas por um cabo da direção (2, ou 1 na borda)."""
        total = 0.0
        for direcao in ("x", "y"):
            dentro = self.dentro(direcao)
            if len(dentro) < CABOS_MIN_COLAPSO:
                return None
            for c in dentro:
                fpyd = 0.9 * c.fptk / 1.15                                    # MPa (NBR 7483: fpyk = 0,9·fptk)
                total += faces.get(direcao, 2) * c.cordoalhas * c.area_cordoalha * fpyd / fyd
        return total

    def cabos_motor(self, h: float) -> dict:
        saida = {}
        for direcao in ("x", "y"):
            cs = [c for c in self.cabos if c.direcao == direcao and c.distancia <= 2.0 * self.d / 100.0 + 1e-9]
            if not cs:
                continue
            b = self.largura.get(direcao)
            p = sum(c.p_inf for c in cs) / len(cs)
            saida[direcao] = {"n": len(cs), "p": p, "b": b, "area": h * b if b else None,
                              "calculado": self.sigma_cp.get(direcao, 0.0)}
        return saida


# --- geometria -----------------------------------------------------------------------------------------------------
def distancia_ao_poligono(p: Ponto, poligono) -> float:
    """m: 0 dentro ou na borda do polígono; fora, a menor distância às arestas."""
    if pg.ponto_no_poligono(p, poligono) != pg.FORA:
        return 0.0
    n = len(poligono)
    return min(pg.distancia_ponto_segmento(p, poligono[i], poligono[(i + 1) % n]) for i in range(n))


def distancia_segmento_poligono(a: Ponto, b: Ponto, poligono) -> float:
    """m: menor distância entre o segmento ab e o polígono (0 quando se tocam ou o segmento entra nele)."""
    n = len(poligono)
    arestas = [(poligono[i], poligono[(i + 1) % n]) for i in range(n)]
    if pg.ponto_no_poligono(a, poligono) != pg.FORA or any(pg.segmentos_se_tocam(a, b, p, q) for p, q in arestas):
        return 0.0
    return min([pg.distancia_ponto_segmento(a, p, q) for p, q in arestas]
               + [pg.distancia_ponto_segmento(b, p, q) for p, q in arestas]
               + [pg.distancia_ponto_segmento(v, a, b) for v in poligono])


def _comprimento(pontos) -> float:
    return sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))


def _ponto_em(pontos, s: float) -> Ponto:
    falta = max(s, 0.0)
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if L >= falta and L > 0:
            t = falta / L
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        falta -= L
    return tuple(pontos[-1])


def _altura(cabo, s: float, comprimento: float) -> float | None:
    from estructo.lajes.edicao_cabos import altura_em
    return altura_em(cabo, min(max(s / comprimento, 0.0), 1.0)) if comprimento > 0 else None


def _girar(p, ang: float, c):
    co, si = math.cos(ang), math.sin(ang)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * co - y * si, c[1] + x * si + y * co)


# --- força ---------------------------------------------------------------------------------------------------------
def _ancoragem_do_cabo(cabo) -> str:
    ini = str(getattr(cabo, "ancoragem_inicio", "Ativa")).startswith("Ativa")
    fim = str(getattr(cabo, "ancoragem_fim", "Passiva")).startswith("Ativa")
    return "Duplamente ativa" if ini and fim else "Ativa à direita" if fim else "Ativa à esquerda"


def s_mais_perto(pontos, alvo: Ponto) -> float:
    """m ao longo da linha do cabo até o ponto dela mais perto de `alvo`."""
    melhor, s_melhor, s0 = math.inf, 0.0, 0.0
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        t = 0.0 if L <= 0 else max(0.0, min(1.0, ((alvo[0] - a[0]) * (b[0] - a[0]) + (alvo[1] - a[1]) * (b[1] - a[1]))
                                             / (L * L)))
        q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        d = math.dist(q, alvo)
        if d < melhor:
            melhor, s_melhor = d, s0 + t * L
        s0 += L
    return s_melhor


def forca_infinita(cabo, rpu, s: float | None = None, perdas: tuple[float, float, float, float] | None = None) -> float:
    """kN por cabo, P∞ no ponto `s` (m ao longo do cabo; hipótese 1 da D-1236 revista na D-1271): P0 gravado no cabo
    pelo «Gerar todos» (ou o da RPU, `elevacao_rpu.forca_por_cabo`), menos o atrito e a acomodação até `s`
    (`elevacao_rpu.forca_imediata`, pelas alturas gravadas no cabo), menos a perda estimada da RPU sobre o que sobra
    (diferidas, como a listagem de perdas do TQS). Sem `s` ou sem alturas: P0·(1 − perda), sem as imediatas.
    `perdas` = (μ, k, acomodação mm, Ep MPa), os critérios «lajes_prot_*» (padrão: os do TQS)."""
    import numpy as np

    from estructo.lajes import elevacao_rpu as el
    from estructo.lajes.edicao_cabos import altura_em
    p0 = float(getattr(cabo, "forca_p0", 0.0) or 0.0)
    if rpu is not None and p0 <= 0.0:
        p0 = el.forca_por_cabo(rpu)[0]
    perda = float(rpu.perda_estimada) if rpu is not None else PERDA_PADRAO
    L = _comprimento(cabo.pontos) if len(getattr(cabo, "pontos", []) or []) >= 2 else 0.0
    if s is None or not getattr(cabo, "alturas", None) or L <= 0.0 or p0 <= 0.0:
        return p0 * (1.0 - perda)
    n = max(20, math.ceil(L / 0.10))
    xs = [L * i / n for i in range(n + 1)]
    zs = [altura_em(cabo, x / L) for x in xs]
    area_c, _ = _cordoalha(cabo)
    _, p_t0, _, _ = el.forca_imediata(xs, zs, p0, _ancoragem_do_cabo(cabo),
                                      max(1, int(cabo.cordoalhas)) * area_c / 1e4, *(perdas or (None,) * 4))
    return float(np.interp(min(max(s, 0.0), L), xs, p_t0)) * (1.0 - perda)


def _cordoalha(cabo) -> tuple[float, float]:
    from estructo.lajes import elevacao_rpu as el
    from estructo.protensao import vpro
    return vpro.CORDOALHAS[el._cordoalha_da_bitola(float(cabo.bitola))]


# --- o pilar -------------------------------------------------------------------------------------------------------
def cruzamentos_com_contorno(pontos, poligono, raio: float) -> list[tuple[float, int]]:
    """(s em m, +1 saindo / −1 entrando) onde a linha do cabo cruza o contorno a `raio` do polígono. Varre só os
    trechos do cabo que chegam perto do contorno."""
    saida = []
    s0 = 0.0
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if L > 0 and distancia_segmento_poligono(a, b, poligono) <= raio + PASSO:
            saida += _cruzamentos_no_trecho(pontos, poligono, raio, s0, s0 + L)
        s0 += L
    return saida


def _cruzamentos_no_trecho(pontos, poligono, raio: float, s_ini: float, s_fim: float) -> list[tuple[float, int]]:
    n = max(2, math.ceil((s_fim - s_ini) / PASSO))
    ss = [s_ini + (s_fim - s_ini) * i / n for i in range(n + 1)]
    f = [distancia_ao_poligono(_ponto_em(pontos, s), poligono) - raio for s in ss]
    saida = []
    for i in range(n):
        if (f[i] < 0.0) != (f[i + 1] < 0.0):
            a, b = ss[i], ss[i + 1]
            fa = f[i]
            for _ in range(30):                               # bisseção: a distância não é linear perto dos cantos
                m = (a + b) / 2.0
                fm = distancia_ao_poligono(_ponto_em(pontos, m), poligono) - raio
                if (fm < 0.0) == (fa < 0.0):
                    a, fa = m, fm
                else:
                    b = m
            saida.append(((a + b) / 2.0, 1 if f[i] < 0.0 else -1))
    return saida


def inclinacao(cabo, pontos, s: float, sentido: int, comprimento: float) -> float | None:
    """Graus, com sinal: positivo quando o cabo DESCE ao se afastar do pilar (alivia, 19.5.5). Diferença central das
    alturas gravadas no cabo (cm) em ±DELTA_INCLINACAO; None sem alturas."""
    a = _altura(cabo, s - DELTA_INCLINACAO, comprimento)
    b = _altura(cabo, s + DELTA_INCLINACAO, comprimento)
    if a is None or b is None:
        return None
    dz = (b - a) / 100.0                                       # m
    ds = min(s + DELTA_INCLINACAO, comprimento) - max(s - DELTA_INCLINACAO, 0.0)
    if ds <= 0:
        return None
    return -sentido * math.degrees(math.atan2(dz, ds))


def protensao_no_pilar(pavimento, poligono, d_cm: float, h_cm: float, livres=frozenset(), angulo: float = 0.0,
                       centro: Ponto = (0.0, 0.0),
                       perdas: tuple[float, float, float, float] | None = None) -> ProtensaoNoPilar | None:
    """A protensão que chega ao pilar (polígono global, m) pela D-1236; None quando nenhum cabo passa a até 2d dele.
    Pilar girado: o sistema do pilar é o global girado de `angulo` em torno de `centro` (D-492)."""
    cabos = list(getattr(pavimento, "cabos_laje", []) or [])
    if not cabos:
        return None
    rpus = {r.id: r for r in getattr(pavimento, "rpus", []) or []}
    girar = (lambda q: _girar(q, -angulo, centro)) if angulo else (lambda q: tuple(q))
    poli = [girar(q) for q in poligono]
    d = d_cm / 100.0
    xs, ys = [q[0] for q in poli], [q[1] for q in poli]
    larguras = {"x": 100.0 * (max(ys) - min(ys)) + sum(2.0 * d_cm for lado in (pm.INFERIOR, pm.SUPERIOR)
                                                        if lado not in livres),
                "y": 100.0 * (max(xs) - min(xs)) + sum(2.0 * d_cm for lado in (pm.ESQUERDA, pm.DIREITA)
                                                        if lado not in livres)}
    faces = {"x": sum(1 for lado in (pm.ESQUERDA, pm.DIREITA) if lado not in livres),
             "y": sum(1 for lado in (pm.INFERIOR, pm.SUPERIOR) if lado not in livres)}
    res = ProtensaoNoPilar(d_cm, h_cm, largura=larguras)
    sem_alturas = []
    for cabo in cabos:
        if len(cabo.pontos) < 2:
            continue
        pts = [girar(q) for q in cabo.pontos]
        L = _comprimento(pts)
        cx, cy = [q[0] for q in pts], [q[1] for q in pts]
        if (min(cx) > max(xs) + 2.0 * d or max(cx) < min(xs) - 2.0 * d or min(cy) > max(ys) + 2.0 * d
                or max(cy) < min(ys) - 2.0 * d):
            continue
        dmin, i_min = min((distancia_segmento_poligono(a, b, poli), i) for i, (a, b) in enumerate(zip(pts, pts[1:])))
        if dmin > 2.0 * d + 1e-9:
            continue
        a, b = pts[i_min], pts[i_min + 1]
        t = ((b[0] - a[0]), (b[1] - a[1]))
        direcao = "x" if abs(t[0]) >= abs(t[1]) else "y"
        rpu = rpus.get(cabo.rpu_id)
        area_c, fptk = _cordoalha(cabo)
        centro_pilar = (sum(xs) / len(xs), sum(ys) / len(ys))
        cp = CaboNoPilar(cabo.nome, direcao, forca_infinita(cabo, rpu, s_mais_perto(pts, centro_pilar), perdas),
                         max(1, int(cabo.cordoalhas)), area_c, fptk,
                         0.0 if dmin <= 1e-6 else dmin, cabo.rpu_id if rpu is not None else "")
        if cp.distancia < d / 2.0:
            if not cabo.alturas:
                sem_alturas.append(cabo.nome)
            else:
                for s, sentido in cruzamentos_com_contorno(pts, poli, 2.0 * d):
                    alfa = inclinacao(cabo, pts, s, sentido, L)
                    if alfa is not None:
                        cp.cruzamentos.append((alfa, cp.p_inf * math.sin(math.radians(alfa))))
        res.cabos.append(cp)
    if not res.cabos:
        return None
    for direcao in ("x", "y"):
        cs = [c for c in res.cabos if c.direcao == direcao]
        b = larguras[direcao]
        local = 10.0 * GAMA_P_FAVORAVEL * sum(c.p_inf for c in cs) / (h_cm * b) if cs and b > 0 else 0.0
        res.sigma_local[direcao] = local
        ids = sorted({c.rpu_id for c in cs if c.rpu_id})
        if ids:
            # a RPU espalhada: todos os cabos dela, na largura dela (kN/m ÷ m = kN/m² → MPa ÷ 1000)
            espalhado = 0.0
            for i in ids:
                r = rpus[i]
                todos = [c for c in cabos if c.rpu_id == i]
                c_pil = (sum(xs) / len(xs), sum(ys) / len(ys))
                espalhado += GAMA_P_FAVORAVEL * sum(
                    forca_infinita(c, r, s_mais_perto([girar(q) for q in c.pontos], c_pil), perdas) for c in todos) / max(r.largura, 1e-9) \
                    / (h_cm / 100.0) / 1000.0
            avulsos = [c for c in cs if not c.rpu_id]
            espalhado += 10.0 * GAMA_P_FAVORAVEL * sum(c.p_inf for c in avulsos) / (h_cm * b) if avulsos else 0.0
            res.sigma_rpu[direcao] = espalhado
            res.sigma_cp[direcao] = min(local, espalhado)
        else:
            res.sigma_rpu[direcao] = None
            res.sigma_cp[direcao] = local
    res.p_sen = sum(c.p_sen for c in res.cabos)
    if sem_alturas:
        res.avisos.append("cabos sem a altura do eixo gravada (gere os cabos pela elevação da RPU): "
                          + ", ".join(sorted(set(sem_alturas))) + " sem τPd (19.5.5, D-1236)")
    res.faces = faces
    return res


def texto(pr: ProtensaoNoPilar, nome: str) -> str:
    """Aviso da punção com o que a protensão deu ao pilar."""
    def br(v: float, casas: int = 2) -> str:
        return f"{v:.{casas}f}".replace(".", ",")
    partes = []
    for direcao in ("x", "y"):
        cs = [c for c in pr.cabos if c.direcao == direcao]
        if not cs:
            partes.append(f"σcp,{direcao} = 0 (nenhum cabo)")
            continue
        rpu = pr.sigma_rpu.get(direcao)
        partes.append(f"σcp,{direcao} = {br(pr.sigma_cp[direcao])} MPa ({len(cs)} cabo(s) a até 2d; local "
                      f"{br(pr.sigma_local[direcao])}" + (f", RPU espalhada {br(rpu)}" if rpu is not None else "")
                      + ")")
    n_pd = sum(1 for c in pr.cabos if c.cruzamentos)
    partes.append(f"Σ Pk,inf·sen α = {br(pr.p_sen)} kN ({n_pd} cabo(s) a menos de d/2 da face, 19.5.5)")
    return f"{nome}: laje protendida (19.5.3.2, D-1236): " + "; ".join(partes)
