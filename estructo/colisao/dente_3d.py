"""PRE.12: as armaduras da extremidade calculada na calculadora «Dente Gerber» no visualizador «Ferros em 3D». Sem Qt.

Eixos (m): x da ponta para dentro da viga, y na largura (0 no meio) e z do fundo da viga para cima. As posições N1, N2... são as do detalhe
(`aplicacoes.dente_desenho.itens`)."""
from __future__ import annotations

from estructo.aplicacoes import dente_desenho as dt
from estructo.aplicacoes.viga_pre_moldada_desenho import lugares_dos_verticais
from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import hospedeiro as hp
from estructo.colisao import realista as rl
from estructo.geometria.poligonos import distancia_ponto_segmento
from estructo.vigas import ponta_pre_moldada as pt

COR_BARRAS = (0.55, 0.60, 0.66)
PASSO = 0.001                            # m entre o estribo da ponta e a dobra do laço
ALEM = 0.30                              # m de viga depois do fim das armaduras


def trecho(r) -> float:
    """m de viga mostrados."""
    return max(r.ponta.alcance, r.ponta.fim_dos_verticais) + ALEM


def concreto(r) -> hp.Prisma:
    d, L = r.dados, trecho(r)
    contorno = ((0.0, 0.0), (L, 0.0), (L, d.h), (0.0, d.h))
    if d.dente:
        c = d.dente[0]
        contorno = ((c, 0.0), (L, 0.0), (L, d.h), (0.0, d.h), (0.0, d.rebaixo), (c, d.rebaixo))
    return hp.Prisma(d.nome, contorno, d.b, origem=(0.0, d.b / 2, 0.0), eixo_v=(0.0, 0.0, 1.0), cobrimento=d.cobrimento, papel="viga")


def barras_de_baixo(r) -> list:
    """As da viga que chegam à ponta, só de vista."""
    d = r.dados
    n, phi = d.barras
    x0 = (d.dente[0] if d.dente else 0.0) + d.cobrimento
    m, z = d.b / 2 - d.cobrimento - (d.estribo_mm + phi / 2) / 1000.0, d.cobrimento + (d.estribo_mm + phi / 2) / 1000.0
    ys = [m * (2 * k / (n - 1) - 1) for k in range(n)] if n > 1 else [0.0]
    return [cn._solido(f"viga:{k}", "barras da viga", "viga", cn.tubo(b3.Barra3D(f"viga:{k}", ((x0, y, z), (trecho(r), y, z)), bitola=phi), lados=12),
                       COR_BARRAS, 0.55) for k, y in enumerate(ys)]


def _na_dobra(r, peca: str, m: float, z: float, phi: float, sobe: bool) -> float:
    """m que o laço entra para assentar na dobra dos estribos por onde passa, como a barra de canto (D-383). `sobe`: o de baixo do tirante
    também sobe o mesmo tanto."""
    d, maior = r.dados, 0.0
    for k in ("estribos", "suspensao"):
        x = r.pecas.get(k)
        if x is None or (k == "estribos" and peca == "adicionais"):
            continue
        lados = [((c.a[1], c.a[2]), (c.b[1], c.b[2]), c.raio + phi / 2000.0 + b3.ERRO_CORDA)
                 for c in b3.capsulas(_estribo(d, k, x.phi, 0.0), envolvente=False)]
        s = 0.0
        while s < 0.03 and any(distancia_ponto_segmento((m - s, z + (s if sobe else 0.0)), a, b) < livre - 1e-6 for a, b, livre in lados):
            s += 0.0002
        maior = max(maior, s)
    return maior


def _estribo(d, peca: str, phi: float, s: float) -> b3.Barra3D:
    """O estribo do dente (ou do apoio) ou da suspensão que começa a `s` m da ponta."""
    f, c = phi / 1000.0, d.cobrimento
    m, z0, z1 = d.b / 2 - c - f / 2, c + f / 2 + (d.rebaixo if peca == "estribos" else 0.0), d.h - c - f / 2
    return b3.Barra3D("", tuple((s + f / 2, y, z) for y, z in ((-m, z0), (m, z0), (m, z1), (-m, z1))), bitola=phi, aco="60A" if phi < 6.0 else "50A",
                      uso="estribo", fechada=True, papel="estribo")


def barras_dente(r) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos esperados do `concreto.dente_gerber.ResultadoDente`. Os estribos saem como se dobram: ganchos de 135°
    no canto e o lado que fecha defasado de uma bitola."""
    d, p = r.dados, r.ponta
    c = d.cobrimento
    marcas = {peca: (n, i) for n, i in dt.itens(r).items() for peca, _q in i.pecas}
    barras: list[b3.Barra3D] = []
    contagem: dict[int, int] = {}

    def nova(peca: str, pontos, **campos) -> str:
        n, item = marcas[peca]
        contagem[n] = contagem.get(n, 0) + 1
        barras.append(b3.Barra3D(f"N{n}#{contagem[n]}", tuple(pontos), bitola=item.phi, aco=item.aco, marca=n, elemento=d.nome, **campos))
        return barras[-1].id
    lacos, estribos = [], []
    for peca in ("costura", "tirante", "adicionais"):
        x = r.pecas.get(peca)
        if x is None:
            continue
        f = x.phi / 1000.0
        x0 = c + (d.dente[0] if d.dente and peca == "adicionais" else 0.0)
        a, m = x0 + f / 2, x.largura_cm / 200.0 - f / 2
        fim = x0 + x.perna_cm / 100.0
        for k, z in enumerate(x.y):
            de_baixo = peca == "tirante" and k == 0
            s = _na_dobra(r, peca, m, z, x.phi, de_baixo)
            z += s if de_baixo else 0.0
            # o laço estreito para a bitola abre com a dobra que cabe; o cálculo avisa
            lacos.append(nova(peca, ((fim, s - m, z), (a, s - m, z), (a, m - s, z), (fim, m - s, z)), papel="laco",
                              pino=min(pt.pino_do_laco(x), 0.98 * (2000.0 * (m - s) - x.phi))))
    na_ponta = c + r.pecas["costura"].phi / 1000.0 + PASSO         # os ganchos do primeiro descem por dentro do laço, sem cruzar a dobra dele
    for peca, xs in lugares_dos_verticais(p).items():
        xs = [max(s, na_ponta) for s in xs]
        estribos += [nova(peca, _estribo(d, peca, r.pecas[peca].phi, s).pontos, uso="estribo", fechada=True, papel="estribo") for s in xs]
    peca, contatos = [concreto(r)], {frozenset((a, b)) for a in lacos for b in estribos}
    return rl.da_peca(barras, peca, contatos), peca, contatos
