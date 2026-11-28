"""PS.5d: plantas de armação do fundo da piscina, detalhado como laje (pedido do Eng. Rodrigo, 28/11/2026 15h48
Cuiabá: «A laje de fundo é detalhada como laje»). Sem Qt.

O fundo segue as regras da planta de lajes maciças (`laje_desenho`, arranjo do TQS L_3_14/L_3_15):

- uma planta por face: «Armadura positiva» (malha inferior, a do solo) e «Armadura negativa» (malha superior, a da
  água), documentos «armadura_laje» que vão para a pasta Lajes;
- a forma ao fundo: o contorno do fundo e as paredes da piscina em planta (como as vigas da planta de lajes), com o
  título «PA1.1 20/145» (espessura/altura, cm) do lado de fora; o nome do fundo e a espessura «LF1 h=25» no centro;
- uma barra representativa por direção, na posição real, com as dobras do U rebatidas na planta (positiva: U para cima
  na barra horizontal e para a esquerda na vertical; negativa ao contrário);
- a faixa de distribuição cruzando a barra, de borda a borda menos o cobrimento (a mesma largura que conta as barras
  em `piscinas.armacao`), com a seta aberta e a largura «(L)»; a chamada «28 N1 ø16 C/17.5 C=462» ao longo da barra;
- sem tabela, resumo ou notas no detalhe (a tabela sai na prancha, como a de lajes).

As marcas são as da piscina (`piscinas.armacao`): o N1 dos cortes é o N1 das plantas. Coordenadas: as do modelo (m).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes.laje_desenho import (
    ESCALA_MM,
    ESPACO_TITULO_MM,
    N_ESCALA,
    N_FERRO,
    N_FORMA,
    N_NOME,
    N_ROTULO,
    N_TITULO,
    NOME_MM,
    ROTULO_MM,
    TITULO_MM,
)
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd
from estructo.desenho.cotas import largura_do_texto_mm
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.piscinas import armacao as ar

ESCALA_PADRAO = 50
ESCALAS_ACEITAS = (20, 25, 50, 75, 100)
FACES = (("inferior", "Armadura positiva"), ("superior", "Armadura negativa"))
NIVEIS = ((N_FORMA, "Paredes e contorno do fundo"), (N_FERRO, "Armaduras"), (N_NOME, "Nome do fundo"),
          (N_TITULO, "Título"), (N_ESCALA, "Escala do título"), (N_ROTULO, "Títulos das paredes"))
ACOS = {"CA-50": "50A", "CA-60": "60A"}
# onde a barra representativa e a faixa ficam no fundo (fração do vão), como as duas direções da planta de lajes:
# a barra em x a 30 % da altura e a faixa dela a 20 % do trecho reto; a barra em y a 70 % da largura, a faixa a 80 %
POS_BARRA = {"a": 0.30, "b": 0.70}
POS_FAIXA = {"a": 0.20, "b": 0.80}
AFASTA_ROTULO_MM = 1.5          # papel livre entre o contorno do fundo e o título da parede


def _espacamento(tr: ar.Trecho) -> float:
    return float(tr.barra.split("c/")[1]) / 100.0


def _ferro(arm: ar.ArmacaoPiscina, pos: ar.PosicaoPiscina, tr: ar.Trecho, caixa: tuple) -> Ferro:
    """A barra representativa do trecho (face e direção do fundo) com as dobras rebatidas e a faixa cruzando."""
    x0, y0, x1, y1 = caixa
    cs = arm.cobrimento_solo
    dobra = pos.pernas[0] / 100.0
    positiva = tr.rotulo == "inferior"
    if tr.direcao == "a":                                  # paralela a x
        y = y0 + POS_BARRA["a"] * (y1 - y0)
        xa, xb = x0 + cs, x1 - cs
        sg = 1.0 if positiva else -1.0
        pts = [(xa, y + sg * dobra), (xa, y), (xb, y), (xb, y + sg * dobra)]
        u = xa + POS_FAIXA["a"] * (xb - xa)
        ini, fim = (u, y0 + cs), (u, y1 - cs)
    else:                                                  # paralela a y
        x = x0 + POS_BARRA["b"] * (x1 - x0)
        ya, yb = y0 + cs, y1 - cs
        sg = -1.0 if positiva else 1.0
        pts = [(x + sg * dobra, ya), (x, ya), (x, yb), (x + sg * dobra, yb)]
        u = ya + POS_FAIXA["b"] * (yb - ya)
        ini, fim = (x0 + cs, u), (x1 - cs, u)
    return Ferro(pontos=pts, bitola=pos.diametro, aco=ACOS.get(arm.aco, "50A"), marca=int(pos.nome[1:]),
                 faixa=[ini, fim, _espacamento(tr), tr.quantidade], tipo="generico", comprimento_cm=pos.comprimento,
                 arcos=None if pos.diametro >= ld.BITOLA_COM_ARCO else [])


def _texto(nivel, texto, ponto, altura_mm, angulo=0.0):
    return ld._texto(nivel, texto, ponto, altura_mm, angulo)


def _forma(objetos: list, calc, lj, mm: float) -> None:
    """O contorno do fundo e as paredes em planta, com os títulos delas do lado de fora da piscina."""
    objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva(
        "Polilinha", [tuple(p) for p in lj.contorno], fechada=True)))
    cx = sum(p[0] for p in lj.contorno) / len(lj.contorno)
    cy = sum(p[1] for p in lj.contorno) / len(lj.contorno)
    x0, y0, x1, y1 = ar._caixa(lj.contorno)
    for p in calc.entrada.paredes:
        (xa, ya), (xb, yb) = p.p0, p.p1
        L = ((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5
        if L < 1e-9:
            continue
        ux, uy = (xb - xa) / L, (yb - ya) / L
        nx, ny = -uy, ux
        e = p.espessura / 2
        # só as paredes em volta deste fundo (com prainha, as do outro fundo ficam na planta dele)
        # (a linha média corre ao longo do fundo, com a face encostada nele ou dentro; a parede só encostada pela
        # ponta, como a do outro fundo na mesma linha, fica de fora)
        if abs(ux) >= abs(uy):
            ao_longo = min(max(xa, xb), x1) - max(min(xa, xb), x0)
            perto = y0 - e - 1e-6 <= ya <= y1 + e + 1e-6
        else:
            ao_longo = min(max(ya, yb), y1) - max(min(ya, yb), y0)
            perto = x0 - e - 1e-6 <= xa <= x1 + e + 1e-6
        if ao_longo <= e + 1e-3 or not perto:
            continue
        # de face externa a face externa nos cantos (a parede do canto cobre a ponta da outra)
        a = (xa - ux * e, ya - uy * e)
        b = (xb + ux * e, yb + uy * e)
        objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Polilinha", [
            (a[0] + nx * e, a[1] + ny * e), (b[0] + nx * e, b[1] + ny * e),
            (b[0] - nx * e, b[1] - ny * e), (a[0] - nx * e, a[1] - ny * e)], fechada=True)))
        # título «PA1.1 20/145» do lado de fora da piscina, além do contorno do fundo (o texto não passa sobre as linhas
        # da forma, regra de desenho técnico), paralelo à parede e lido da esquerda para a direita ou de baixo
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        lp = ar._laje_da_parede(calc.entrada, p)          # a laje em que a parede nasce (prainha: a mais baixa)
        altura = round((p.z_topo - (lp.z_topo - lp.espessura)) * 100)
        rot = f"{p.nome} {round(p.espessura * 100):d}/{altura:d}"
        w = largura_do_texto_mm(rot, ROTULO_MM) * mm
        folga = AFASTA_ROTULO_MM * mm
        if abs(ux) >= abs(uy):                           # horizontal: acima da de cima, abaixo da de baixo
            if my >= cy:
                y = max(y1, my + e) + folga
            else:
                y = min(y0, my - e) - folga - ROTULO_MM * mm
            objetos.append(_texto(N_ROTULO, rot, (mx - w / 2, y), ROTULO_MM))
        else:                                            # vertical: girado 90°, à direita da da direita e à esquerda
            if mx >= cx:
                x = max(x1, mx + e) + folga + ROTULO_MM * mm
            else:
                x = min(x0, mx - e) - folga
            objetos.append(_texto(N_ROTULO, rot, (x, my - w / 2), ROTULO_MM, angulo=math.pi / 2))


def documento(calc, face: str, escala: int = ESCALA_PADRAO, arm: ar.ArmacaoPiscina | None = None,
              laje: str | None = None) -> dd.DocumentoDesenho | None:
    """A planta `face` ("inferior" = positiva, "superior" = negativa) do fundo `laje` da piscina (nome; None = o
    primeiro apoiado no solo); None sem barras na face. Com prainha ou desnível, cada laje do fundo tem as suas."""
    if escala not in ESCALAS_ACEITAS:
        raise ValueError("escala da planta do fundo deve ser 1:20, 1:25, 1:50, 1:75 ou 1:100")
    arm = arm or ar.armar(calc)
    mm = escala / 1000.0
    lj = next(lj for lj in calc.entrada.lajes if lj.apoiada_no_solo and laje in (None, lj.nome))
    caixa = ar._caixa(lj.contorno)
    trechos = [(pos, tr) for pos in arm.posicoes if pos.parte == "fundo" for tr in pos.trechos
               if tr.superficie == lj.nome and tr.rotulo == face]
    if not trechos:
        return None
    objetos: list = []
    _forma(objetos, calc, lj, mm)
    x0, y0, x1, y1 = caixa
    nome_laje = lj.nome
    larg = largura_do_texto_mm(nome_laje, NOME_MM) * mm
    base = ((x0 + x1) / 2 - larg / 2, (y0 + y1) / 2)
    objetos.append(_texto(N_NOME, nome_laje, base, NOME_MM))
    objetos.append(_texto(N_NOME, f"h={round(lj.espessura * 100):d}", (base[0], base[1] - 1.6 * NOME_MM * mm),
                          ld.DIM_MM))
    for pos, tr in sorted(trechos, key=lambda q: q[1].direcao):
        objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(arm, pos, tr, caixa)))
    ferros = [o.ferro for o in objetos if o.ferro is not None]
    ld._centrar_chamadas_longas(ferros, mm)
    ld._afastar_textos_das_faixas(ferros, mm)
    ld._afastar_chamadas_das_barras(ferros, mm)
    rotulo = dict(FACES)[face]
    nome = f"{calc.nome} {lj.nome} - {rotulo}"
    # título e escala acima de tudo o que está desenhado, com ESPACO_TITULO_MM livres (como a planta de lajes)
    y_topo = y1
    for o in objetos:
        if o.primitiva is not None:
            y_topo = max([y_topo] + [p[1] for p in o.primitiva.pontos])
        elif o.anotacao is not None:
            y_topo = max(y_topo, o.anotacao.pontos[0][1] + o.anotacao.altura_texto * mm
                         + (largura_do_texto_mm(o.anotacao.texto, o.anotacao.altura_texto) * mm
                            if abs(o.anotacao.angulo) > 1e-9 else 0.0))
        elif o.ferro is not None:
            r = fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE)
            y_topo = max([y_topo] + [p[1] for pr in list(r.eixo) + list(r.faixa) for p in pr.pontos]
                         + [t.pontos[0][1] + t.altura_texto * mm for t in r.textos])
    esquerda = min(min(p[0] for p in pr.pontos) for o in objetos if (pr := o.primitiva) is not None)
    base_escala = y_topo + ESPACO_TITULO_MM * mm
    objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{escala})", (esquerda, base_escala), ESCALA_MM))
    objetos.append(_texto(N_TITULO, f"PISCINA {nome}", (esquerda, base_escala + 2.2 * ESCALA_MM * mm), TITULO_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=objetos)
    doc.aplicacao = {"tipo": "piscina", "piscina": calc.nome, "fundo": lj.nome, "formato": fd.FORMATO_LAJE,
                     "escala": escala, "face": face, "objetos": [o.id for o in doc.objetos]}
    return doc


def documentos(calc, escala: int = ESCALA_PADRAO) -> list[dd.DocumentoDesenho]:
    """As plantas positiva e negativa de cada laje do fundo (positiva primeiro, como no TQS), na ordem das lajes."""
    arm = ar.armar(calc)
    return [d for lj in calc.entrada.lajes if lj.apoiada_no_solo for face, _ in FACES
            if (d := documento(calc, face, escala, arm, lj.nome)) is not None]
