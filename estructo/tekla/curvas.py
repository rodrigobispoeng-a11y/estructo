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
NO_LUGAR = 0.10           # m: dois arcos na mesma posição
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
    """`p` e `q`: os três pontos de cada arco (m), num sentido ou no outro."""
    return any(all(math.dist(i, j) <= NO_LUGAR for i, j in zip(p, r)) for r in (q, tuple(reversed(q))))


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
        if math.dist(pontos(arco)[0], de) > math.dist(pontos(arco)[0], ate):       # lançada de novo no outro sentido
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
        b.inicio, b.fim = do_perfil.ponto(a0), do_perfil.ponto(a1)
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


def para_o_tekla(b: bm.BarraMetalica) -> dict:
    """Os dados da peça curva além do perfil e do material: os três pontos, a seção na ponta e o sólido que ela deve ter lá, em mm."""
    arco, k = bm.arco_montado(b), quarto_real(b)
    minimo, maximo, centro, volume = solido(pm.perfil(b.perfil), arco, k)

    def mm(q):
        return [round(1000 * c, 3) + 0.0 for c in q]
    tres = [mm(q) for q in pontos(arco)]
    return {"classe": "PolyBeam", "contorno": tres, "arco": tres, "quarto": quarto(b), "tangente": [round(c, 9) + 0.0 for c in arco.girar(arco.x, arco.a0)],
            "altura": [round(c, 9) + 0.0 for c in arco.girar(direcoes(arco)[k], arco.a0)], "caixa": [mm(minimo), mm(maximo)], "centro": mm(centro),
            "volume": round(volume * 1e9)}


def vai_reta(b: bm.BarraMetalica) -> bool:
    """O perfil recuado nas pontas até sobrar menos de 1 mm de flecha."""
    arco = bm.arco_montado(b)
    return arco.raio * (1 - math.cos(arco.abertura / 2)) * 1000 < FLECHA_MINIMA


def reta_no_tekla(b: bm.BarraMetalica) -> bool:
    return bm.arco_montado(b).abertura / 2 < RETA_NO_TEKLA
