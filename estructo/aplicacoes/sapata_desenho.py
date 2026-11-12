"""P.6a2a: documento de desenho da armadura da sapata, no arranjo do SapataCalc (docs/desenho/REFERENCIA-SAPATACALC.md
3 a 7; o código do app não foi copiado, o arranjo foi reescrito). Sem Qt.

Hipótese D-153 (como a aplicação põe a sapata no editor):
- cada posição (N1, N2...) é um `Ferro` só: o eixo é o croqui em U fora da planta, montado pelas medidas externas (a
  convenção "externas" da D-139 dá, no U, a soma dos trechos externos do SapataCalc: eixo + ø·tan 45° por dobra), e a
  faixa é a linha de distribuição da planta, com a quantidade e o espaçamento escrito do dimensionamento
  ([início, fim, s, n], `distribuicao.Faixa.quantidade_fixa`). Assim a tabela, o resumo e os textos saem dos ferros
  como em qualquer documento, e editar o ferro no editor muda a tabela;
- o resto é desenho refeito pela aplicação: forma, pilares, a barra representativa na planta com a linha até a faixa
  e o ponto, as medidas dos trechos no croqui, título, notas; as tabelas são os objetos da P.3g2, com perdas de 0 %
  (o SapataCalc não tem perdas; o campo continua no objeto);
- formato pelo padrão do Estructo (Romans, alturas do catálogo, ponto decimal nos textos de ferro); a opção "formato
  da família" (vírgula, φ, cabeçalho de 3 linhas) espera a resposta da D-149.

Coordenadas em m, origem no centro da base em planta, x para a direita e y para cima; `t` = 2 mm de papel (a unidade
do arranjo do SapataCalc), 0,05 m em 1:25 e 0,10 m em 1:50. Cortes A-A e B-B, cotas, marcas de corte e lastro de
concreto magro: P.6a2b.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import sapata as sp
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import FONTE_FERRO, Ferro
from estructo.modelo.elementos import DesenhoPlanta

# níveis do desenho de elemento, pelas categorias de PADRAO-DESENHO-ARMACAO 3.2 (números observados no TQS)
N_FORMA, N_PILAR, N_BARRA, N_BARRA_SUP = 253, 254, 239, 211
N_FERRO, N_COTA, N_TITULO, N_TABELA, N_NOTAS = 220, 221, 222, 219, 1
NIVEIS = ((N_FORMA, "Forma"), (N_PILAR, "Pilares"), (N_BARRA, "Barras na planta"),
          (N_BARRA_SUP, "Barras superiores na planta (ocultas)"), (N_FERRO, "Ferros"),
          (N_COTA, "Distribuição e cotas"), (N_TITULO, "Título"), (N_TABELA, "Tabela de ferros"), (N_NOTAS, "Notas"))
ESCALA_25_ATE = 2.0               # m: maior lado até 2,00 m em 1:25, acima em 1:50 (SapataCalc, pedido de 01/11/2026)
T_MM = 2.0                        # unidade do arranjo, mm de papel
TEXTO_MM = 2.0                    # corpo (PADRAO-DESENHO-ARMACAO 4.1)
TITULO_MM = 2.5
LARGURA_LETRA = 0.8               # largura média da letra Romans / altura, só para centrar e afastar textos
VAO = 4.0                         # t, entre blocos do arranjo
NOTA_MAX = 60                     # caracteres por linha das notas


def escala_padrao(d: sp.SapataDados) -> int:
    return 25 if max(d.B, d.L) <= ESCALA_25_ATE + 1e-9 else 50


def quebrar(texto: str, n: int = NOTA_MAX) -> list[str]:
    """Linhas de até n caracteres, quebrando entre palavras (uma palavra maior que n fica inteira)."""
    linhas, atual = [], ""
    for palavra in texto.split():
        if atual and len(atual) + 1 + len(palavra) > n:
            linhas.append(atual)
            atual = palavra
        else:
            atual = f"{atual} {palavra}" if atual else palavra
    return linhas + ([atual] if atual else [])


class _Folha:
    """Os objetos do documento em montagem e a caixa ocupada (m)."""

    def __init__(self, escala: int):
        self.escala = escala
        self.mm = escala / 1000.0
        self.t = T_MM * self.mm
        self.objetos: list = []

    def prim(self, nivel, tipo, pontos, fechada=False, raio=0.0):
        self.objetos.append(dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva(tipo, [tuple(p) for p in pontos],
                                                                              fechada=fechada, raio=raio)))

    def texto(self, nivel, texto, centro, altura_mm=TEXTO_MM, angulo=0.0, alinhar="centro"):
        """Texto pelo centro (ou pela esquerda, `alinhar="esquerda"`, no meio da altura); a anotação guarda o canto de
        baixo à esquerda, então a largura é estimada pela letra média."""
        w = len(texto) * LARGURA_LETRA * altura_mm * self.mm
        h = altura_mm * self.mm
        dx = -w / 2 if alinhar == "centro" else (-w if alinhar == "direita" else 0.0)
        c, s = math.cos(angulo), math.sin(angulo)
        x = centro[0] + c * dx - s * (-h / 2)
        y = centro[1] + s * dx + c * (-h / 2)
        self.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(
            tipo="Texto", pontos=[(x, y)], texto=texto, altura_texto=altura_mm, angulo=angulo, fonte=FONTE_FERRO)))

    def caixa(self, objetos=None) -> tuple:
        cxs = []
        for o in (self.objetos if objetos is None else objetos):
            if o.anotacao is not None and o.anotacao.tipo == "Texto":
                a = o.anotacao
                (x, y), w, h = a.pontos[0], len(a.texto) * LARGURA_LETRA * a.altura_texto * self.mm, \
                    a.altura_texto * self.mm
                c, s = math.cos(a.angulo), math.sin(a.angulo)
                pts = [(x + c * u - s * v, y + s * u + c * v) for u, v in ((0, 0), (w, 0), (w, h), (0, h))]
                cxs.append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts),
                            max(p[1] for p in pts)))
            elif o.ferro is not None:
                xs, ys = zip(*o.ferro.pontos)
                cxs.append((min(xs), min(ys), max(xs), max(ys)))
            else:
                c = dd.caixa_objeto(o)
                if c is not None:
                    cxs.append(c)
        return (min(c[0] for c in cxs), min(c[1] for c in cxs), max(c[2] for c in cxs), max(c[3] for c in cxs))


def _ponto(pos: sp.Posicao, a: float, d: float) -> tuple:
    """(ao longo da barra, ao longo da distribuição) → (x, y)."""
    return (a, d) if pos.direcao == "x" else (d, a)


def _faixas_pilares(d: sp.SapataDados, eixo_distribuicao: str) -> list:
    k = 0 if eixo_distribuicao == "x" else 1
    return [(min(q[k] for q in c) * 100, max(q[k] for q in c) * 100) for _, c in d.pilares]


def representativa(pos: sp.Posicao, d: sp.SapataDados) -> int:
    """Índice da barra desenhada na planta: a mais perto de meio balanço do lado negativo (positivo na malha superior),
    fora dos pilares com 1 cm de folga (SapataCalc)."""
    meia = (d.L if pos.direcao == "x" else d.B) * 50
    alvo = (-0.5 if pos.face == "inferior" else 0.5) * meia
    faixas = _faixas_pilares(d, "y" if pos.direcao == "x" else "x")
    ordem = sorted(range(len(pos.coordenadas)), key=lambda i: abs(pos.coordenadas[i] - alvo))
    return next((i for i in ordem if not any(a - 1.0 < pos.coordenadas[i] < b + 1.0 for a, b in faixas)), ordem[0])


def plataforma(d: sp.SapataDados) -> tuple:
    """(x0, x1, y0, y1) m: a base na retangular; na trapezoidal, a caixa dos pilares mais a folga, limitada à base."""
    bx, ly = d.B / 2, d.L / 2
    if d.h0 is None:
        return (-bx, bx, -ly, ly)
    if not d.pilares or d.folga is None:
        raise ValueError("sapata trapezoidal: informe os pilares e a folga da plataforma")
    pts = [q for _, c in d.pilares for q in c]
    g = d.folga
    return (max(min(q[0] for q in pts) - g, -bx), min(max(q[0] for q in pts) + g, bx),
            max(min(q[1] for q in pts) - g, -ly), min(max(q[1] for q in pts) + g, ly))


def _espacamento_escrito(pos: sp.Posicao) -> float:
    """m: o do rótulo do SapataCalc, para baixo em 0,5 cm."""
    return math.floor(2 * pos.espacamento + 1e-6) / 2 / 100


def _planta(f: _Folha, arm: sp.ArmacaoSapata) -> dict:
    """Forma, pilares e, por posição, a barra representativa e a linha até a faixa. Devolve a faixa de cada posição."""
    d, t = arm.dados, f.t
    bx, ly = d.B / 2, d.L / 2
    f.prim(N_FORMA, "Polilinha", [(-bx, -ly), (bx, -ly), (bx, ly), (-bx, ly)], fechada=True)
    if d.h0 is not None:
        x0, x1, y0, y1 = plataforma(d)
        f.prim(N_FORMA, "Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)
        for a, b in (((-bx, -ly), (x0, y0)), ((bx, -ly), (x1, y0)), ((bx, ly), (x1, y1)), ((-bx, ly), (x0, y1))):
            f.prim(N_FORMA, "Linha", [a, b])
    for nome, contorno in d.pilares:
        f.prim(N_PILAR, "Polilinha", contorno, fechada=True)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_PILAR, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[tuple(p) for p in contorno], padrao_hachura="Diagonal")))
        if len(d.pilares) > 1:
            xs, ys = zip(*contorno)
            f.texto(N_PILAR, nome, ((min(xs) + max(xs)) / 2, min(ys) - 1.0 * t))
    faixas, pilha = {}, {"x": 0, "y": 0}
    for pos in arm.posicoes:
        i = representativa(pos, d)
        dd_ = pos.coordenadas[i] / 100
        meia_reta = pos.reta / 200
        nivel = N_BARRA_SUP if pos.face == "superior" else N_BARRA
        f.prim(nivel, "Linha", [_ponto(pos, -meia_reta, dd_), _ponto(pos, meia_reta, dd_)])
        sg = 1.0 if pos.direcao == "x" else -1.0            # paralelas a x: à direita; paralelas a y: embaixo
        meia = bx if pos.direcao == "x" else ly
        e = sg * (meia + (2.0 + 2.8 * pilha[pos.direcao]) * t)
        pilha[pos.direcao] += 1
        f.prim(N_COTA, "Linha", [_ponto(pos, sg * meia_reta, dd_), _ponto(pos, e + sg * 0.4 * t, dd_)])
        f.prim(N_COTA, "Círculo", [_ponto(pos, e, dd_)], raio=0.15 * t)
        c0, c1 = min(pos.coordenadas) / 100, max(pos.coordenadas) / 100
        faixas[pos.nome] = [_ponto(pos, e, c0), _ponto(pos, e, c1), _espacamento_escrito(pos), pos.quantidade]
    return faixas


def _u_local(pos: sp.Posicao) -> list:
    """Eixo do U pelas medidas externas (m), base no 0 e pernas para cima (para baixo na malha superior)."""
    P, R, r = pos.perna / 100, pos.reta / 100, pos.phi / 2000
    s = 1.0 if pos.face == "inferior" else -1.0
    return [(r, s * P), (r, s * r), (R - r, s * r), (R - r, s * P)]


def _croqui(f: _Folha, pos: sp.Posicao, aco: str, faixa: list, origem: tuple, girado: bool) -> None:
    """O ferro da posição com o U em `origem` (canto da base) e as medidas dos trechos: a da reta por dentro do U, a de
    cada perna ao lado. Girado (paralelas a y): 90° no sentido anti-horário, pernas para a esquerda."""
    t = f.t
    s = 1.0 if pos.face == "inferior" else -1.0
    X, Y = origem

    def g(u, v):
        return (X - v, Y + u) if girado else (X + u, Y + v)

    ang = math.pi / 2 if girado else 0.0
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
        pontos=[g(u, v) for u, v in _u_local(pos)], bitola=pos.phi, aco=aco, marca=int(pos.nome[1:]),
        faixa=faixa, tipo="generico")))
    R, P = pos.reta / 100, pos.perna / 100
    f.texto(N_FERRO, str(pos.reta), g(R / 2, s * 1.2 * t), angulo=ang)
    for u in (-0.9 * t, R + 0.9 * t):
        f.texto(N_FERRO, str(pos.perna), g(u, s * P / 2), angulo=ang)


def _por_direcao(arm: sp.ArmacaoSapata, direcao: str) -> list:
    """Posições paralelas a `direcao`: a armadura superior antes da inferior (SapataCalc)."""
    return sorted([p for p in arm.posicoes if p.direcao == direcao], key=lambda p: p.face != "superior")


def notas(arm: sp.ArmacaoSapata) -> list[str]:
    d = arm.dados
    lin = [f"Cobrimento c = {sp.br_num(d.cobrimento * 100, 1)} cm. Medidas em cm.",
           f"Aço CA-{d.aco.rstrip('AB')}" + (f"; concreto fck = {sp.br_num(d.fck, 0)} MPa." if d.fck else "."),
           "Arranques dos pilares não detalhados."]
    return lin + list(arm.avisos)


def documento(arm: sp.ArmacaoSapata, escala: int | None = None) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" da sapata: planta com a barra representativa de cada posição e a faixa, croquis
    das posições paralelas a y à direita (girados) e das paralelas a x embaixo, tabela de ferros, resumo de aço sem
    perdas, notas e título em cima, à esquerda."""
    d = arm.dados
    escala = escala or escala_padrao(d)
    f = _Folha(escala)
    t = f.t
    faixas = _planta(f, arm)
    planta = f.caixa()
    # a caixa das faixas e dos textos delas: o texto da faixa fica de fora, a uma altura de texto da linha
    nx = sum(1 for p in arm.posicoes if p.direcao == "x")
    ny = sum(1 for p in arm.posicoes if p.direcao == "y")
    direita = max(planta[2], d.B / 2 + (2.0 + 2.8 * nx) * t)
    baixo = min(planta[1], -d.L / 2 - (2.0 + 2.8 * ny) * t)

    # croquis das paralelas a y, girados, à direita da planta
    x = direita + VAO * t
    for pos in _por_direcao(arm, "y"):
        P = pos.perna / 100
        R = pos.reta / 100
        s = 1.0 if pos.face == "inferior" else -1.0
        # girado: as pernas vão para −x (inferior); a base fica em X, a perna até X − P
        X = x + 2.0 * t + (P if s > 0 else 0.0)
        n0 = len(f.objetos)
        _croqui(f, pos, d.aco, faixas[pos.nome], (X, -R / 2), girado=True)
        x = f.caixa(f.objetos[n0:])[2] + VAO * t
    # croquis das paralelas a x embaixo, a superior primeiro
    y = baixo - VAO * t
    for pos in _por_direcao(arm, "x"):
        P = pos.perna / 100
        R = pos.reta / 100
        s = 1.0 if pos.face == "inferior" else -1.0
        Y = y - 2.0 * t - (P if s > 0 else 0.0)
        n0 = len(f.objetos)
        _croqui(f, pos, d.aco, faixas[pos.nome], (-R / 2, Y), girado=False)
        y = f.caixa(f.objetos[n0:])[1] - VAO * t

    # tabela e resumo à direita dos croquis de baixo, abaixo da planta; notas embaixo deles
    ocupado = f.caixa()
    xt = max(direita, f.caixa([o for o in f.objetos if o.ferro is not None and o.ferro.pontos[0][1] < baixo]
                              or f.objetos)[2]) + VAO * t
    yt = baixo - VAO * t
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, yt), elemento=d.nome, perdas=0.0)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=d.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    cx = rf.caixa_do_objeto(tabela, doc, escala)
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, cx[1] - 2.5 * t), elemento=d.nome, perdas=0.0)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    linhas = ["NOTAS:"] + [l for n in notas(arm) for l in quebrar(n)]
    for i, linha in enumerate(linhas):
        f.texto(N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")

    # título em cima, à esquerda
    x0, y1 = ocupado[0], max(ocupado[3], f.caixa()[3])
    f.texto(N_TITULO, f"(ESCALA 1:{escala})", (x0, y1 + 1.5 * t), alinhar="esquerda")
    f.texto(N_TITULO, f"SAPATA {d.nome.upper()}", (x0, y1 + 3.3 * t), altura_mm=TITULO_MM, alinhar="esquerda")
    return doc
