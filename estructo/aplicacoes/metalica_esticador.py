"""O desenho do esticador do tirante de barra redonda, montado, e a nota da rosca de cada pedaço da barra (MET.39b); e o das peças compradas do cabo de
aço, com a nota do comprimento de corte dele (MET.39c). Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aco.ligacao_contravento import CARGA_DO_ESTICADOR
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    CHAPAS,
    N_CHAPA,
    N_CHUMBADOR,
    N_COTA,
    N_EIXO,
    N_QUADRO,
    _dec,
    _documento,
    _Folha,
    _mm,
)
from estructo.modelo import cabos
from estructo.modelo import esticadores as es
from estructo.modelo import perfis_metalicos as pf

ESCALA = 5
FILA_MM = 7.0
FUNDO_DA_ROSCA = 0.42                    # do eixo à linha fina da rosca, em diâmetros
ALEM = 40.0                              # mm de barra mostrados depois da rosca
KN_POR_LBF = 4.4482216e-3


def esticador(o, c, marca: str, ordem: int, nome: str, cabecalho):
    """De frente, com as duas barras na posição de montagem: metade da abertura livre entre elas, para apertar e para soltar."""
    if c.esticador in cabos.pecas():
        return _do_cabo(o, c, marca, ordem, nome, cabecalho)
    q = es.ESTICADORES[c.esticador]
    f, oc = _Folha(o.escala(nome, 0) or ESCALA), mv.Ocupado()
    mm, meio, w, r = f.mm, q.comprimento / 2, q.largura / 2, q.janela / 2
    vao, d, canto = es.VAO / 2, q.d, q.largura / 6
    f.em(0.0, 0.0)
    f.anel(N_CHAPA, [(-meio, canto - w), (canto - meio, -w), (meio - canto, -w), (meio, canto - w), (meio, w - canto), (meio - canto, w), (canto - meio, w), (-meio, w - canto)])
    janela = es.ABERTURA / 2 - r
    volta = [(s * (janela + r * math.cos(a)), s * r * math.sin(a)) for s in (1.0, -1.0) for a in np.linspace(-math.pi / 2, math.pi / 2, 13)]
    f.anel(N_CHAPA, volta)
    na_borda = janela + math.sqrt(max(r * r - d * d / 4, 0.0))             # onde a barra entra na cabeça
    fim_da_rosca = vao + q.rosca
    fora = fim_da_rosca + ALEM
    for s in (-1.0, 1.0):
        for y in (-d / 2, d / 2):
            f.reta(N_CHUMBADOR, (s * vao, y), (s * na_borda, y))
            mv.reta_tracejada(f, N_CHUMBADOR, (s * na_borda, y), (s * meio, y), mv.TRACO_CURTO)
            f.reta(N_CHUMBADOR, (s * meio, y), (s * fora, y))
            fino = 2 * FUNDO_DA_ROSCA * y
            for a, b in ((vao, na_borda), (meio, fim_da_rosca)):
                f.reta(N_COTA, (s * a, fino), (s * b, fino))
        f.reta(N_CHUMBADOR, (s * vao, -d / 2), (s * vao, d / 2))
        f.reta(N_CHUMBADOR, (s * fim_da_rosca, -d / 2), (s * fim_da_rosca, d / 2))
        mv.reta_tracejada(f, N_CHUMBADOR, (s * fora, -0.9 * d), (s * fora, 0.9 * d), mv.TRACO_CURTO)
    mv.reta_tracejada(f, N_EIXO, (-fora - 4 * f.escala, 0.0), (fora + 4 * f.escala, 0.0), mv.EIXO_LONGO)
    baixo, alto = f.p((0.0, -w))[1], f.p((0.0, w))[1]

    def fila(xs, y: float, pe: float) -> None:
        nas = {f.p((x, 0.0))[0]: x for x in xs}
        mv.corrente(f, list(nas), y, pes=dict.fromkeys(nas, pe), oc=oc, medidas=nas)
    fila([-meio, -es.ABERTURA / 2, es.ABERTURA / 2, meio], baixo - FILA_MM * mm, baixo)
    fila([-meio, meio], baixo - 2 * FILA_MM * mm, baixo)
    fila([-fim_da_rosca, -vao, vao, fim_da_rosca], alto + FILA_MM * mm, f.p((0.0, d / 2))[1])
    y = alto + 2 * FILA_MM * mm
    for s, lado in ((-1.0, es.DIREITA), (1.0, es.ESQUERDA)):
        mv.chamada(f, [f"ROSCA {lado}", f"Ø {c.esticador} × {_mm(q.rosca)}"], f.p((s * (meio + fim_da_rosca) / 2, d / 2)), (f.p((s * fim_da_rosca, 0.0))[0], y + 3.0 * mm), s)
    x0, y0, _x1, y1 = f.caixa()
    notas = ["Comprar pronto, com uma rosca direita e outra esquerda e carga de trabalho de pelo menos "
             f"{_dec(CARGA_DO_ESTICADOR[q.d] * KN_POR_LBF, 1)} kN (fator 5 até a ruptura).", "Montar com o vão indicado entre as barras; travar com contraporca depois de esticar."]
    for k, t in enumerate(notas):
        f.texto(N_QUADRO, t, (x0, y0 - (4.0 + 3.6 * k) * mm), alinhar="esquerda")
    cabecalho(f, fb.Marca(marca, None, [None] * o.f.quantas[c]), f"Esticador Ø {c.esticador}", f"Aço {c.aco} / Esc.: 1:{f.escala} / {_dec(c.peso)} kg/pç", x0, y1 + 13.0 * mm)
    return _documento(f, nome, CHAPAS, 2000 + ordem, marca=marca, quantidade=o.f.quantas[c], peso=round(c.peso, 3), escala_gerada=f.escala)


def _do_cabo(o, c, marca: str, ordem: int, nome: str, cabecalho):
    """A peça comprada do terminal do cabo, no plano dela, com as medidas de montagem."""
    q, d = cabos.pecas()[c.esticador], cabos.da_peca(c.esticador)
    t = cabos.TERMINAIS[d]
    f, oc = _Folha(o.escala(nome, 0) or ESCALA), mv.Ocupado()
    f.em(0.0, 0.0)
    f.anel(N_CHAPA, list(q.contorno))
    for x, y, w, comprido, _giro in q.oblongos:
        r = w / 2
        f.anel(N_CHAPA, [(x + s * (comprido / 2 - r + r * math.cos(a)), y + s * r * math.sin(a)) for s in (1.0, -1.0) for a in np.linspace(-math.pi / 2, math.pi / 2, 13)])
    x0, x1 = min(p[0] for p in q.contorno), max(p[0] for p in q.contorno)
    y0 = min(p[1] for p in q.contorno)
    mv.reta_tracejada(f, N_EIXO, (x0 - 4 * f.escala, 0.0), (x1 + 4 * f.escala, 0.0), mv.EIXO_LONGO)
    n = cabos.medida(d)
    if q.prefixo == cabos.ESTICADOR:
        p = t.esticador
        filas = [(0.0, p.montado)]
        notas = [f"Comprar pronto, forjado, de garfo e olhal, com carga de trabalho de pelo menos {_dec(p.carga, 1)} kN (fator 5 até a ruptura).",
                 f"Montar com metade da abertura de {p.abertura:.0f} mm; travar com arame ou contraporca depois de esticar."]
    elif q.prefixo == cabos.MANILHA:
        p = t.manilha
        filas = [(0.0, p.fundo)]
        notas = [f"Comprar pronta, forjada, com pino, porca e contrapino, com carga de trabalho de pelo menos {_dec(p.carga, 1)} kN (fator 6 até a ruptura)."]
    else:
        p = t.laco
        filas = [(0.0, p.comprido, x1), (0.0, x1)]
        notas = [f"Sapatilho pesado e {p.grampos} grampos forjados para cabo de {n} mm, a distâncias iguais, com a base no ramo de carga e o U na ponta morta.",
                 f"Apertar com {_mm(p.torque)} N.m e reapertar depois da primeira carga. Gasta {cabos.cabo_no_laco(d):.0f} mm de cabo, já contados no peso."]
    mm, baixo = f.mm, f.p((0.0, y0))[1]
    for k, xs in enumerate(filas, 1):
        nas = {f.p((x, 0.0))[0]: x for x in xs}
        mv.corrente(f, list(nas), baixo - k * FILA_MM * mm, pes=dict.fromkeys(nas, baixo), oc=oc, medidas=nas)
    caixa = f.caixa()
    for k, texto in enumerate(notas):
        f.texto(N_QUADRO, texto, (caixa[0], caixa[1] - (4.0 + 3.6 * k) * mm), alinhar="esquerda")
    cabecalho(f, fb.Marca(marca, None, [None] * o.f.quantas[c]), q.nome, f"{c.aco} / Esc.: 1:{f.escala} / {_dec(c.peso)} kg/pç", caixa[0], caixa[3] + 13.0 * mm)
    return _documento(f, nome, CHAPAS, 2000 + ordem, marca=marca, quantidade=o.f.quantas[c], peso=round(c.peso, 3), escala_gerada=f.escala)


def nota_do_cabo(perfil: str, comprimento: float) -> str:
    """O corte do cabo: o trecho entre os laços, que a prancha mede, e o que cada laço gasta. Vazia nos outros perfis."""
    d = pf.do_cabo(perfil)
    if not d:
        return ""
    gasta = cabos.cabo_no_laco(d)
    return f"Cortar o cabo com {comprimento + 2 * gasta:.0f} mm: o trecho entre os laços e mais {gasta:.0f} mm em cada um. Conferir na obra antes de cortar."


def _meio(peca) -> np.ndarray:
    """mm, no edifício, do pedaço de barra."""
    if hasattr(peca, "partes") and hasattr(peca, "R"):
        pontos = np.vstack(peca.partes[0].faces)
        return (pontos.min(0) + pontos.max(0)) / 2
    return np.asarray(peca.ponto((peca.s0 + peca.s1) / 2, 0.0, 0.0), float)


def nota_da_rosca(o, marca: fb.Marca) -> str:
    """A rosca da ponta que entra no esticador: a direita no pedaço de baixo da barra, a esquerda no de cima. Vazia nas outras peças."""
    lados = set()
    for p in marca.pecas:
        if p.elemento_id in o.f.esticadas:
            centro, sobe, nome = o.f.esticadas[p.elemento_id]
            lados.add(es.rosca(_meio(p), centro, sobe))
    if not lados:
        return ""
    return f"Rosca {' e '.join(sorted(lados)).lower()} Ø {nome}, de {_mm(es.ESTICADORES[nome].rosca)} mm, na ponta que entra no esticador."
