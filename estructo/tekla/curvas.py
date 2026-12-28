"""O perfil de aço curvo entre o Estructo e o Tekla (AS.4m, D-3732). Sem Qt.

No Tekla ele é um `PolyBeam` de três pontos, com o do meio como ponto de arco (`CHAMFER_ARC_POINT`). A posição da seção não se lê do sistema de
eixos dessa peça, que não foi medido: sai da caixa e do centro de gravidade do sólido, comparados com os da seção varrida no arco em cada um dos
quatro quartos de volta. O quarto 0 põe a altura do perfil para fora da curva; o 1, na normal do plano dela.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.modelo import arcos
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pm
from estructo.tekla import perfis as tp

PONTO_DE_ARCO = "CHAMFER_ARC_POINT"
NO_CIRCULO = 2.0          # mm: afastamento dos pontos da linha de centro ao arco que passa por três deles
FLECHA_MINIMA = 1.0       # mm
VOLTA = math.pi + 1e-6
EMPATE = 0.003            # m: diferença que não distingue dois giros
NO_LUGAR = 0.10           # m: do ponto de um arco ao círculo do outro, na mesma posição
JUNTOS = 0.50             # parte do menor que fica dentro do outro
ESQUADRO = 0.99999        # cosseno entre o corte e o esquadro do arco: daí para cima a ponta acaba no corte, sem plano
SOBRAS = (0.02, 0.01, 0.003)       # m: a peça passa do plano que a corta; as menores, quando com a primeira ela passaria de meia volta
PASSO = 0.001             # m, ao procurar onde a seção inteira passou do plano
RETA_NO_TEKLA = 2.0e-3    # rad entre as duas metades: abaixo disto o Tekla desenha a peça reta (XS_POLYBEAM_CURVATURE_TOLERANCE, 2e-6 = 1 − cos)
PASSOS = 720              # do arco ao medir a caixa


# --- o arco -------------------------------------------------------------------------------------------------------------
def por_tres_pontos(a, m, b) -> arcos.Arco | None:
    """O arco de `a` a `b` que passa por `m`; None se os três estão numa reta."""
    corda = math.dist(a, b)
    if corda < 1e-6:
        return None
    u = [(q - p) / corda for p, q in zip(a, b)]
    w = [q - p for p, q in zip(a, m)]
    s = sum(p * q for p, q in zip(u, w))
    v = [p - s * q for p, q in zip(w, u)]
    h = math.hypot(*v)
    if h < 1e-9 * corda:
        return None
    k = (s * s + h * h - s * corda) / (2 * h)                            # do meio da corda ao centro, para o lado de m
    return arcos.pela_flecha(a, b, tuple(c / h for c in v), k + math.hypot(corda / 2, k))


def pontos(arco: arcos.Arco) -> tuple:
    return tuple(arco.ponto(a) for a in (arco.a0, (arco.a0 + arco.a1) / 2, arco.a1))


def ao_contrario(arco: arcos.Arco) -> arcos.Arco:
    return replace(arco, x=tuple(-c for c in arco.x), a0=-arco.a1, a1=-arco.a0)


def no_mesmo_lugar(p, q) -> bool:
    """`p` e `q`: os três pontos de cada arco (m), num sentido ou no outro. No mesmo círculo, um dentro do outro pela metade do menor: as ligações
    cortam as pontas (AS.4u)."""
    a, b = por_tres_pontos(*p), por_tres_pontos(*q)
    if a is None or b is None or any(_do_circulo(x, c) > NO_LUGAR for x, tres in ((a, q), (b, p)) for c in tres):
        return False
    meio = _no_circulo(a, q[1])                                          # os ângulos de `q` a partir do meio dele, sem a quebra em ±π
    s = [meio + math.remainder(_no_circulo(a, q[k]) - meio, 2 * math.pi) for k in (0, 2)]
    juntos = max(min(a.a1, max(s) + v) - max(a.a0, min(s) + v) for v in (-2 * math.pi, 0.0, 2 * math.pi))
    return a.raio * juntos >= JUNTOS * min(a.comprimento, b.comprimento)


def no_outro_rumo(p, q) -> bool:
    """`p` e `q`: as pontas de duas linhas. Pela direção, que não muda quando a peça anda ao longo dela."""
    return sum((b - a) * (d - c) for a, b, c, d in zip(p[0], p[-1], q[0], q[-1])) < 0.0


def _no_circulo(arco: arcos.Arco, p) -> float:
    """O ângulo do ponto `p` no arco."""
    d = [u - v for u, v in zip(p, arco.centro)]
    return math.atan2(sum(u * v for u, v in zip(d, arco.x)), sum(u * v for u, v in zip(d, arco.n)))


def _do_circulo(arco: arcos.Arco, p) -> float:
    return math.dist(p, arco.ponto(_no_circulo(arco, p)))


def com_as_pontas(real, meus, tres) -> tuple:
    """AS.4u: os três pontos da barra inteira, a partir dos da peça lida, `tres`, que as ligações cortam. `real`: os da barra daqui; `meus`: os da peça
    como foi. Cada ponta anda, na curva lida, o que falta da peça à barra daqui."""
    def faltam(arco) -> list[float]:
        if arco is None:
            u = [(q - p) / math.dist(real[0], real[2]) for p, q in zip(real[0], real[2])]
            return [sum((q - p) * c for p, q, c in zip(real[k], meus[k], u)) * s for k, s in ((0, 1.0), (2, -1.0))]
        return [arco.raio * (_no_circulo(arco, meus[0]) - arco.a0), arco.raio * (arco.a1 - _no_circulo(arco, meus[2]))]
    faltam_0, faltam_1 = faltam(por_tres_pontos(*real))
    if max(abs(faltam_0), abs(faltam_1)) < 1e-5:
        return tuple(tres)
    if no_outro_rumo(meus, tres):                                        # a cantoneira de abas desiguais lançada no outro sentido
        faltam_0, faltam_1 = faltam_1, faltam_0
    arco = por_tres_pontos(*tres)
    if arco is not None:
        return pontos(replace(arco, a0=arco.a0 - faltam_0 / arco.raio, a1=arco.a1 + faltam_1 / arco.raio))
    u = [(q - p) / math.dist(tres[0], tres[2]) for p, q in zip(tres[0], tres[2])]
    a, b = (tuple(c + s * v for c, v in zip(q, u)) for q, s in ((tres[0], -faltam_0), (tres[2], faltam_1)))
    return a, tuple((i + j) / 2 for i, j in zip(a, b)), b


# --- a posição da seção -------------------------------------------------------------------------------------------------
def direcoes(arco: arcos.Arco) -> tuple:
    """A altura do perfil em cada quarto, na seção do ângulo zero."""
    n, f = arco.n, arco.fora
    return n, f, tuple(-c for c in n), tuple(-c for c in f)


def quarto_real(b: bm.BarraMetalica) -> int:
    arco = bm.arco(b)
    altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)[2]
    return max(range(4), key=lambda k: sum(p * q for p, q in zip(altura, direcoes(arco)[k])))


def distintos(p) -> int:
    """Quantos quartos de volta dão seções diferentes."""
    if p.forma == "TC":
        return 1
    if p.forma == "TR":
        return 1 if p.h == p.b else 2
    return 2 if p.forma == "I" else 4


def quarto(b: bm.BarraMetalica) -> int:
    """O de `quarto_real` a menos da simetria do perfil: o I de cabeça para baixo é o mesmo."""
    return quarto_real(b) % distintos(pm.perfil(b.perfil))


def no_outro_sentido(p, k: int) -> int | None:
    """O quarto da mesma seção no arco percorrido ao contrário; None na cantoneira de abas desiguais, que não tem."""
    if p.forma == "L":                                                   # simétrica na diagonal: as abas trocam de papel
        return (1, 0, 3, 2)[k] if p.h == p.b else None
    return (2 - k) % 4 % distintos(p)


def _momentos(c) -> np.ndarray:
    """Área, momentos estáticos e os de segunda ordem (x², xy) de um contorno anti-horário."""
    x, y = np.array(c).T
    i, j = np.roll(x, -1), np.roll(y, -1)
    v = x * j - i * y
    return np.array([v.sum() / 2, ((x + i) * v).sum() / 6, ((y + j) * v).sum() / 6, ((x * x + x * i + i * i) * v).sum() / 12,
                     ((x * j + 2 * x * y + 2 * i * j + i * y) * v).sum() / 24])


def solido(p, arco: arcos.Arco, k: int) -> tuple[list, list, list, float]:
    """(mínimo, máximo, centro de gravidade, volume) da seção varrida no arco com a altura no quarto `k`, em m."""
    n, f = np.array(arco.n), np.array(arco.fora)
    altura = np.array(direcoes(arco)[k])
    largura = np.cross(altura, arco.x)
    muda = np.array([[largura @ n, altura @ n], [largura @ f, altura @ f]])   # da seção para (raio, normal do plano)
    fora = np.array(pm.contorno(p)) @ muda.T + (arco.raio, 0.0)
    soma = sum(s * _momentos(np.array(c) @ muda.T + (arco.raio, 0.0)) for c, s in ((pm.contorno(p), 1), (pm.vazio(p), -1)) if c)
    soma = soma * math.copysign(1.0, soma[0])
    a = np.linspace(arco.a0, arco.a1, PASSOS + 1)[:, None]
    v = np.array(arco.centro) + (fora[:, 0] * np.sin(a))[..., None] * arco.x + (fora[:, 0] * np.cos(a))[..., None] * n + fora[:, 1][None, :, None] * f
    meio, alfa = (arco.a0 + arco.a1) / 2, arco.abertura / 2
    raio = soma[3] / soma[1] * math.sin(alfa) / alfa                     # ∫ρ² dA / ∫ρ dA, e a média da direção no arco
    g = np.array(arco.centro) + raio * (math.sin(meio) * np.array(arco.x) + math.cos(meio) * n) + soma[4] / soma[1] * f
    return v.min((0, 1)).tolist(), v.max((0, 1)).tolist(), g.tolist(), float(soma[1] * arco.abertura)


def _reconhecer(p, arco: arcos.Arco, d: dict) -> tuple[arcos.Arco, int, float]:
    """O sentido e o quarto cujo sólido mais se parece com o lido, e o quanto se afasta dele (m). A peça cortada no Tekla se mede pela caixa sem os
    cortes; o centro de gravidade, que os cortes mudam, só desempata, e antes dele vale o quarto em que ela foi enviada."""
    caixa, centro = np.array(d.get("bruto") or [d["minimo"], d["maximo"]], float) / 1000.0, np.array(d["centro"], float) / 1000.0
    cortada = bool(d.get("cortes"))
    base = str((d.get("base") or [""])[0]).split()
    enviado = None
    if cortada and base[:1] == ["C"]:
        enviado, de, ate = int(base[-1]) // 10, [float(v) / 1000.0 for v in base[1:4]], [float(v) / 1000.0 for v in base[7:10]]
        if no_outro_rumo((de, ate), pontos(arco)):                       # lançada de novo no outro sentido
            enviado = no_outro_sentido(p, enviado)
    lidos = []
    for ordem, sentido in enumerate((arco, ao_contrario(arco))):         # no outro sentido só a cantoneira de abas desiguais é outra
        for k in range(distintos(p)):
            a, b, g, _v = solido(p, sentido, k)
            na_caixa, no_centro = float(np.abs(np.array([a, b]) - caixa).max()), float(np.abs(np.array(g) - centro).max())
            afasta = na_caixa if cortada else max(na_caixa, no_centro)
            lidos.append((round(afasta / EMPATE), ordem, cortada and k != enviado, no_centro if cortada else 0.0, k, afasta, sentido))
    melhor = min(lidos, key=lambda q: q[:5])
    return melhor[6], melhor[4], melhor[5]


# --- a leitura ----------------------------------------------------------------------------------------------------------
def _arco_lido(d: dict) -> arcos.Arco | None:
    """O arco da peça de aço, em m; None na que não é curva numa curva só."""
    if d.get("classe") == "PolyBeam":
        c = d.get("contorno", ())
        if len(c) != 3 or c[1].get("chanfro") != PONTO_DE_ARCO:
            return None
        tres = [q["p"] for q in c]
    elif d.get("classe") == "Beam" and len(d.get("linha", ())) > 3:      # a viga com raio, do comando «Viga curva» do Tekla
        linha = d["linha"]
        tres = [linha[0], linha[len(linha) // 2], linha[-1]]
    else:
        return None
    arco = por_tres_pontos(*([v / 1000.0 for v in q] for q in tres))
    if arco is None or arco.raio * (1 - math.cos(arco.abertura / 2)) * 1000 < FLECHA_MINIMA:
        return None
    if d["classe"] == "Beam" and any(abs(math.dist(arco.centro, [v / 1000.0 for v in q]) - arco.raio) * 1000 > NO_CIRCULO for q in d["linha"]):
        return None
    return arco


def completar(d: dict, item: dict | None = None) -> dict:
    """A peça lida com `arco` (os três pontos, mm) e `quarto`, se é um perfil de aço curvo. `item`: o perfil no catálogo do Tekla."""
    tipo = str(d.get("tipo") or "")
    if d.get("arco") or d.get("classe") == "ContourPlate" or tp.eh_concreto(d) or tipo and not tipo.startswith("Barra"):
        return d
    arco = _arco_lido(d)
    if arco is None:
        return d
    nome, _igual = tp.perfil_do_estructo(d, item)
    k, afasta = 0, 0.0
    if nome and d.get("centro"):
        arco, k, afasta = _reconhecer(pm.perfil(nome), arco, d)
    return {**d, "arco": [[round(1000 * c, 3) + 0.0 for c in q] for q in pontos(arco)], "quarto": k, "afasta": round(1000 * afasta, 1)}


# --- a barra ------------------------------------------------------------------------------------------------------------
def por_no_arco(b: bm.BarraMetalica, arco: arcos.Arco, k: int) -> None:
    """Põe a linha, a curva e o giro da barra `b` para o eixo do perfil ficar em `arco`, com a altura no quarto `k` e a posição que ela já tem em
    relação à linha (o contrário de `barras_metalicas.arco_montado`)."""
    altura = direcoes(arco)[k]
    onde = pontos(arco)

    def por(a0: float, a1: float, raio: float) -> None:
        meio = (a0 + a1) / 2
        do_perfil = replace(arco, raio=raio)
        # já arredondadas: na barra a prumo, um ruído em planta daria outro quadro à seção
        b.inicio, b.fim = (tuple(round(c, 6) + 0.0 for c in do_perfil.ponto(a)) for a in (a0, a1))
        b.flecha = raio * (1 - math.cos((a1 - a0) / 2))
        b.angulo = round(bm.giro_para(b.inicio, b.fim, arco.girar(altura, meio)), 9) + 0.0     # já arredondado: a 45° ele escolhe o quadro
        direita, cima, _q = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
        lados = {bm.ACIMA: cima, bm.ABAIXO: [-c for c in cima], bm.DIREITA: direita, bm.ESQUERDA: [-c for c in direita]}
        b.curva_para = max(lados, key=lambda q: round(sum(i * j for i, j in zip(lados[q], arco.girar(arco.n, meio))), 6))
    por(arco.a0, arco.a1, arco.raio)
    for _ in range(3):                                                   # as pontas giram a corda, e perto de 45° o quadro da posição muda com ela
        _na_posicao(b, arco, por)
        if all(math.dist(p, q) < 1e-4 for p, q in zip(pontos(bm.arco_montado(b)), onde)):
            return
    for campo, valor in bm.POSICAO.items():                              # sem quadro que sirva, a linha passa a ser o eixo do perfil
        setattr(b, campo, valor)
    _na_posicao(b, arco, por)


def _na_posicao(b: bm.BarraMetalica, arco: arcos.Arco, por) -> None:
    u, v = bm.deslocamento_na_secao(b)
    raio = arco.raio - {bm.ACIMA: v, bm.ABAIXO: -v, bm.DIREITA: u, bm.ESQUERDA: -u}[b.curva_para]
    por(arco.a0 + b.ponta_inicio / raio, arco.a1 - b.ponta_fim / raio, raio)
    direita, cima, _q = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
    lado = [u * c for c in direita] if b.curva_para in (bm.ACIMA, bm.ABAIXO) else [v * c for c in cima]
    b.inicio, b.fim = (tuple(round(p - c, 6) + 0.0 for p, c in zip(q, lado)) for q in (b.inicio, b.fim))
    b.flecha = round(b.flecha, 6)


def cortada(b: bm.BarraMetalica, x=None) -> tuple[arcos.Arco, tuple] | None:
    """AS.4u: (o arco da peça que vai, os planos que a cortam: ponto e normal para o lado do que sai, em m), com o que as ligações `x` cortam. Na ponta
    no esquadro o arco acaba no corte; na outra ele segue até a seção inteira passar do plano. None quando o plano não corta só a ponta."""
    from estructo.geometria.solidos_metalicos import arco_cortado
    arco, normais = arco_cortado(b, x)
    altura = np.array(direcoes(arco)[quarto_real(b)])
    secao = np.array(pm.contorno(pm.perfil(b.perfil))) @ np.array([np.cross(altura, arco.x), altura])
    eixo, meio = np.array(arco.x), np.array(arco.n)
    no_eixo, no_meio = secao @ eixo, secao @ meio
    de_lado, no_meio = np.array(arco.centro) + secao - np.outer(no_eixo, eixo) - np.outer(no_meio, meio), arco.raio + no_meio

    def passa(plano, angulos) -> np.ndarray:
        """m, de cada quina da seção em cada ângulo ao plano; positivo no que sai."""
        sen, cos = np.sin(angulos)[:, None], np.cos(angulos)[:, None]
        v = de_lado + (no_eixo * cos + no_meio * sen)[..., None] * eixo + (no_meio * cos - no_eixo * sen)[..., None] * meio
        return (v - plano[0]) @ np.array(plano[1])
    pontas, dentro, planos = [[arco.a0] * len(SOBRAS), [arco.a1] * len(SOBRAS)], [arco.a0, arco.a1], [None, None]
    passos = np.arange(0.0, math.pi / 2, PASSO / arco.raio)
    for k, (a, normal) in enumerate(zip((arco.a0, arco.a1), normais)):
        fora = 2 * k - 1
        if normal is None or sum(p * q for p, q in zip(normal, arco.girar(arco.x, a))) > ESQUADRO:
            continue
        planos[k] = arco.ponto(a), tuple(fora * c for c in normal)
        saiu = passa(planos[k], a + fora * passos).min(axis=1)
        ficou = np.flatnonzero(passa(planos[k], a - fora * passos).max(axis=1) <= 0.0)
        if saiu.max() < SOBRAS[0] or not len(ficou):
            return None
        pontas[k], dentro[k] = [a + fora * passos[np.argmax(saiu >= s)] for s in SOBRAS], a - fora * passos[ficou[0]]
    # a peça de mais de meia volta não volta do Tekla
    pontas = next((q for q in zip(*pontas) if q[1] - q[0] <= max(VOLTA, arco.abertura)), None)
    if pontas is None:
        return None
    for k in (0, 1):                                                     # o plano não pode tirar nada do resto da peça, o que o outro não tira
        resto = np.linspace(dentro[k], pontas[1 - k], PASSOS)
        if planos[k] and np.any((passa(planos[k], resto) > 1e-6) & (passa(planos[1 - k], resto) <= 0.0 if planos[1 - k] else True)):
            return None
    return replace(arco, a0=pontas[0], a1=pontas[1]), tuple(q for q in planos if q)


def para_o_tekla(b: bm.BarraMetalica, arco: arcos.Arco | None = None) -> dict:
    """Os dados da peça curva além do perfil e do material: os três pontos, a seção na ponta e o sólido que ela deve ter lá antes dos planos que a
    cortam, em mm. `arco`: o de `cortada`."""
    arco, k = arco or bm.arco_montado(b), quarto_real(b)
    minimo, maximo, centro, volume = solido(pm.perfil(b.perfil), arco, k)

    def mm(q):
        return [round(1000 * c, 3) + 0.0 for c in q]
    tres = [mm(q) for q in pontos(arco)]
    return {"classe": "PolyBeam", "contorno": tres, "arco": tres, "quarto": quarto(b), "tangente": [round(c, 9) + 0.0 for c in arco.girar(arco.x, arco.a0)],
            "altura": [round(c, 9) + 0.0 for c in arco.girar(direcoes(arco)[k], arco.a0)], "caixa": [mm(minimo), mm(maximo)], "centro": mm(centro),
            "volume": round(volume * 1e9)}


def vai_reta(arco: arcos.Arco) -> bool:
    """O perfil recuado nas pontas até sobrar menos de 1 mm de flecha."""
    return arco.raio * (1 - math.cos(arco.abertura / 2)) * 1000 < FLECHA_MINIMA


def reta_no_tekla(arco: arcos.Arco) -> bool:
    return arco.abertura / 2 < RETA_NO_TEKLA
