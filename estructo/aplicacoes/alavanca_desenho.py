"""P.6a4d2b: documento de desenho da viga alavanca com a sapata de divisa, no arranjo do SapataCalc
(`sapcalc/desenho_alavanca`, repositório da família, só leitura: o arranjo foi reescrito sobre o documento do editor,
como em `sapata_desenho`). Sem Qt.

Blocos, de cima para baixo: planta de forma (divisa hachurada, sapatas, pilares, viga, cotas e as faixas da armadura
da sapata de divisa) com o CORTE B-B da sapata de divisa à direita (pelo P1, perfil, viga em seção, barras) e os croquis
da principal e da distribuição embaixo dele; o corte longitudinal da viga (barras, estribos, cotas das zonas de
estribos e das marcas dos cortes) com os croquis das barras longitudinais alinhados com a viga; à direita, o CORTE
A-A da viga além da sapata com os croquis do estribo e do grampo; embaixo, a sapata do P2 (`sapata_desenho`), quando
dada; tabela de ferros e resumo de aço consolidados e notas.

Hipótese D-156 (como a aplicação põe a viga alavanca no editor):
- um documento só, numa escala só (1:25 por padrão; o SapataCalc desenha a planta a 1:50, a viga e a sapata a 1:25 e o
  corte A-A a 1:20, cada um num desenho próprio);
- as posições da sapata do P2 continuam a numeração da viga (N9, N10...), para a tabela consolidada ter uma marca por
  posição no documento (o SapataCalc reinicia em N1 no grupo S2), e os cortes dela são o C-C e o D-D (os da viga são
  A-A e B-B); o pilar da sapata do P2 tem de ser o P2 da viga (nome e lados), ou o documento é recusado;
- cada posição é um `Ferro` (D-153): longitudinais com a quantidade, principal e distribuição da sapata de divisa com
  a faixa na planta, estribo e grampo com a quantidade; o resto é desenho da aplicação, refeito a cada mudança.
Coordenadas em m: x ao longo da viga a partir da divisa, y transversal com a viga no eixo.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import copy
import math
from functools import wraps

from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import pilar_de_aco_desenho as pda
from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import (N_BARRA, N_BARRA_CORTE, N_BARRA_SUP, N_CORTE, N_COTA,
                                                N_FERRO, N_FORMA, N_MAGRO, N_NOTAS, N_PILAR, N_SECAO, N_TABELA,
                                                N_TITULO, NIVEIS, TEXTO_MM, TITULO_MM, VAO, quebrar)
from estructo.colisao import chumbadores
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho import tipos_ferro as tf
from estructo.desenho.ferros import texto_bitola
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.elementos import DesenhoPlanta

ESCALA_PADRAO = 25
ESCALAS_ACEITAS = (None, 25, 50)
MAGRO_PADRAO = sd.MAGRO_PADRAO
MAGRO_MAX = sd.MAGRO_MAX
# seção da viga como no detalhe de vigas (pedido do Eng. Rodrigo, 21/11/2026: «idêntica à de vigas, incluindo o
# estilo das linhas de chamada»): os mesmos níveis e nomes de `viga_desenho` (camada, cor e tipo de linha vêm do nome)
N_PONTOS, N_CHAMADA_SECAO, N_HACHURA_SECAO, N_TEXTOS_ARMACAO = 232, 236, 237, 229
NIVEIS_VIGA = ((N_PONTOS, "Barras cortadas no corte"),
               (N_CHAMADA_SECAO, "Indicação da cota da ponta (tracejada TQS)"),
               (N_HACHURA_SECAO, "Hachura do concreto"), (N_TEXTOS_ARMACAO, "Textos de armação"))
R_PONTO_MM, PENA_MM = 0.5, 0.35          # viga_desenho: barra cheia de 1 mm, tangente por dentro da pena do estribo
ROT_DX_MM, ROT_BASE_MM, T_ROT_MM = 3.6, 0.9, 1.8   # viga_desenho ROT_CORTE_DX/BASE e T_ROT_CORTE (cm → mm de papel)


# ---------------------------------------------------------------- utilitários


def _do_conjunto_p(fn):
    """O que a função desenha na folha (1º argumento) é do conjunto da posição `p` (2º argumento, «N1»): o ferro como
    conjunto (pedido do Eng. Rodrigo de 23/11/2026)."""
    @wraps(fn)
    def g(f, p, *r, **k):
        with f.no_conjunto(getattr(p, "nome", None)):
            return fn(f, p, *r, **k)
    return g


def _ret(f, nivel, x0, y0, x1, y1, hachura=False):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if hachura:                          # por baixo do contorno (pedido de 20/11/2026)
        sd.hachura_pilar(f, pts)
    f.prim(nivel, "Polilinha", pts, fechada=True)


def _cota(f, p1, p2, lado, afastamento, texto):
    """Cota alinhada com texto livre (zonas de estribos, "z = 400")."""
    meio = ((p1[0] + p2[0]) / 2 + lado[0] * afastamento, (p1[1] + p2[1]) / 2 + lado[1] * afastamento)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, anotacao=DesenhoPlanta(
        tipo="Cota alinhada", pontos=sd._cota_legivel([tuple(p1), tuple(p2), meio]), texto=texto,
        altura_texto=TEXTO_MM)))


def _largura(f, texto, altura_mm=TEXTO_MM) -> float:
    from estructo.desenho.fonte_romans import largura_do_texto
    return largura_do_texto(texto, altura_mm * f.mm)            # a Romans de verdade (16/11/2026)


def _chamada(f, ponto, alvo, texto):
    """Ponto cheio na barra, linha até `alvo` e o texto sobre um traço, para o lado do alvo (SapataCalc _chamada)."""
    t = f.t
    w = _largura(f, texto)
    dx = 1.0 if alvo[0] >= ponto[0] else -1.0
    f.prim(N_COTA, "Círculo", [ponto], raio=0.15 * t)
    f.prim(N_COTA, "Polilinha", [ponto, alvo, (alvo[0] + dx * w, alvo[1])])
    f.texto(N_COTA, texto, (alvo[0] + dx * w / 2, alvo[1] + 0.3 * t + TEXTO_MM * f.mm / 2))


def _contorno_sob_pilares(f, pontos, vaos):
    """Contorno fechado desenhado aberto: `pontos` começa e termina no lado do topo (o último ponto liga ao primeiro
    por um segmento horizontal), e esse segmento sai sem os trechos `vaos` (u0, u1) em que os pilares nascem."""
    f.prim(N_SECAO, "Polilinha", list(pontos))
    (xa, z), (xb, _z) = pontos[-1], pontos[0]
    lo, hi = min(xa, xb), max(xa, xb)
    cortes = sorted((max(lo, u0), min(hi, u1)) for u0, u1 in vaos if min(hi, u1) > max(lo, u0))
    x = lo
    for u0, u1 in cortes:
        if u0 > x + 1e-9:
            f.prim(N_SECAO, "Linha", [(x, z), (u0, z)])
        x = max(x, u1)
    if hi > x + 1e-9:
        f.prim(N_SECAO, "Linha", [(x, z), (hi, z)])


def _toco(f, u0, u1, base, altura, nome):
    """Toco de pilar com a linha de interrupção e o nome (SapataCalc _toco)."""
    t, topo, m = f.t, base + altura, u1 - u0
    f.prim(sd.N_PILAR_CORTE, "Linha", [(u0, base), (u0, topo)])
    f.prim(sd.N_PILAR_CORTE, "Linha", [(u1, base), (u1, topo)])
    f.prim(sd.N_PILAR_CORTE, "Polilinha", [(u0 - 0.15 * m, topo), (u0 + 0.4 * m, topo), (u0 + 0.47 * m, topo + 0.6 * t),
                                  (u0 + 0.53 * m, topo - 0.6 * t), (u0 + 0.6 * m, topo), (u1 + 0.15 * m, topo)])
    if nome:
        f.texto(N_PILAR, nome, (u1 + 0.4 * t, base + 0.55 * altura), alinhar="esquerda")


def _altura_do_toco(d: av.AlavancaDados, minimo: float, t: float) -> float:
    """m: com placa de base, a linha de interrupção passa acima dos chumbadores."""
    return max(minimo, pda.ponta_dos_chumbadores([q for p in (d.p1, d.p2) for q in d.do_pilar(p)[1]], 0.0, t))


def _pilar_no_corte(f, d: av.AlavancaDados, pilar: av.Pilar, eixo: str, altura: float) -> None:
    """O pilar em cima da viga: o toco do de concreto, ou o perfil em vista e a placa de base do metálico (MET.20p)."""
    contornos, placas = d.do_pilar(pilar)
    if not contornos:
        u, m = (d.x_p1 if pilar is d.p1 else d.x_p2, pilar.bx / 2) if eixo == "x" else (0.0, pilar.by / 2)
        _toco(f, u - m, u + m, d.hv, altura, pilar.id)
        return
    pe = pda.pe_do_perfil(placas, d.hv)
    faixas = pda.no_corte(f, sd.N_PILAR_CORTE, contornos, eixo, pe, d.hv + altura, 0.6 * f.t)
    pda.placas_no_corte(f, sd.N_PILAR_CORTE, placas, eixo, d.hv)
    f.texto(N_PILAR, pilar.id, (max(b for _a, b in faixas) + 0.4 * f.t, d.hv + altura - 1.2 * f.t), alinhar="esquerda")


def _vaos_dos_pilares(d: av.AlavancaDados, eixo: str) -> list[tuple[float, float]]:
    """Onde o topo da viga não tem linha, porque o pilar de concreto nasce ali. O metálico assenta em cima."""
    if eixo == "y":
        return [] if d.p1.id in d.perfis else [(-d.p1.by / 2, d.p1.by / 2)]
    return [(x - p.bx / 2, x + p.bx / 2) for p, x in ((d.p1, d.x_p1), (d.p2, d.x_p2)) if p.id not in d.perfis]


def _magro(f, u0, u1, e):
    if e > 1e-9:
        _ret(f, N_MAGRO, u0, -e, u1, 0.0)
        sd.hachura_magro(f, u0, -e, u1, 0.0)


def _marca_corte(f, x, y0, y1, letra, compativel=True):
    t, L = f.t, 1.6 * f.t
    if not compativel:                   # símbolo do BE25, como nos blocos e nas sapatas (21/11/2026); olha para −x
        sd.simbolo_corte(f, (x, y1), (0.0, 1.0), (-1.0, 0.0), letra)
        sd.simbolo_corte(f, (x, y0), (0.0, -1.0), (-1.0, 0.0), letra)
        return
    for ya, yb in ((y1, y1 + L), (y0 - L, y0)):
        f.prim(N_CORTE, "Linha", [(x, ya), (x, yb)])
        ye = yb if yb > y1 else ya
        f.prim(N_CORTE, "Linha", [(x, ye), (x + 0.8 * t, ye)])
        f.texto(N_CORTE, letra, (x + 1.6 * t, ye), altura_mm=TITULO_MM)


def _titulo_bloco(f, objetos, nome):
    x0, y0, x1, _ = f.caixa(objetos)
    f.texto(N_CORTE, nome, ((x0 + x1) / 2, y0 - 2.5 * f.t), altura_mm=TITULO_MM)


def _novos(f, n0):
    return f.objetos[n0:]


def _por_em(f, n0, x, y_topo, alinhar="esquerda"):
    """Leva os objetos criados desde n0 para ficarem com o topo em y_topo e a borda esquerda (ou o centro) em x."""
    novos = f.objetos[n0:]
    cx = f.caixa(novos)
    dx = x - (cx[0] if alinhar == "esquerda" else (cx[0] + cx[2]) / 2)
    sd._mover_croqui(novos, dx, y_topo - cx[3])


# ---------------------------------------------------------------- croquis (ferros)


@_do_conjunto_p
def _ferro(f, p: av.PosicaoAlavanca, aco, pontos, faixa=None, **kw):
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
        pontos=pontos, bitola=p.phi, aco=aco, marca=int(p.nome[1:]), faixa=faixa,
        quantidade=1 if faixa is not None else p.quantidade, ponta_faixa="seta", **kw)))  # 21/11/2026: seta aberta


@_do_conjunto_p
def _croqui_barra(f, p: av.PosicaoAlavanca, aco, faixa=None):
    """Barra reta, em U (pernas para cima) ou em U invertido (topo: pernas para baixo), a reta começando em x = 0, com
    as medidas dos trechos (externas, como `sapata_desenho._u_local`)."""
    t, r = f.t, p.phi / 2000
    if len(p.segmentos) == 1:
        R = p.segmentos[0] / 100
        _ferro(f, p, aco, [(0.0, 0.0), (R, 0.0)], faixa, tipo="reto")
        f.texto(N_COTA, str(p.segmentos[0]), (R / 2, -1.0 * t))
        return
    a, w, b = p.segmentos
    A, R, B = a / 100, w / 100, b / 100
    s = -1.0 if p.tipo == "topo" else 1.0
    _ferro(f, p, aco, [(r, s * A), (r, s * r), (R - r, s * r), (R - r, s * B)], faixa)
    f.texto(N_COTA, str(w), (R / 2, s * 1.2 * t))
    f.texto(N_COTA, str(a), (-0.9 * t, s * A / 2))
    f.texto(N_COTA, str(b), (R + 0.9 * t, s * B / 2))


@_do_conjunto_p
def _croqui_estribo(f, p: av.PosicaoAlavanca, aco, compativel: bool = True):
    """Estribo b × h externos com os ganchos a 135° (`tipos_ferro`, como `sapata_desenho._croqui_estribo`) ou o grampo
    em pé com os ganchos para a esquerda. Fora do modo SapataCalc, o estribo sai exatamente na forma do estribo de viga
    e sem a linha dos ganchos (pedidos do Eng. Rodrigo, 20/11/2026, os mesmos do croqui da sapata)."""
    t = f.t
    if p.tipo == "estribo" and not compativel:
        b, h = p.segmentos
        B, H = b / 100, h / 100
        barra = tf.estribo_retangular(B, H, p.phi, aco, 135)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=list(barra.pontos), bitola=p.phi, aco=aco, uso="estribo", fechada=barra.fechada, pino=barra.pino,
            marca=int(p.nome[1:]), quantidade=p.quantidade, tipo="estribo", ganchos_no_eixo=True,
            pontas_gancho=[1, 1], chamada=[B / 2, -0.8 * t], forma_desenhada=False)))
        wg = min(B, 0.4)
        g = min(0.35 * wg, 0.14)       # `viga_desenho._pontos_forma`
        f.prim(N_FERRO, "Polilinha",
               [(g, H), (0.0, H), (0.0, 0.0), (B, 0.0), (B, H), (0.065 * wg, H + 0.35 * wg), (-0.06 * wg, H + 0.02)])
        f.texto(N_COTA, str(h), (-0.9 * t, H / 2), angulo=math.pi / 2)
        xa, ya, xb, yb = B, H, 0.065 * wg, H + 0.35 * wg
        ang = math.atan2(ya - yb, xa - xb)
        f.texto(N_COTA, str(b), ((xa + xb) / 2 - 1.1 * t * math.sin(ang), (ya + yb) / 2 + 1.1 * t * math.cos(ang)),
                angulo=ang)
        return
    if p.tipo == "estribo":
        b, h = p.segmentos
        barra = tf.estribo_retangular(b / 100, h / 100, p.phi, aco, 135)
        pontos, kw = list(barra.pontos), dict(fechada=barra.fechada, tipo="estribo")
        f.texto(N_COTA, str(h), (-1.0 * t - _largura(f, str(h)) / 2, h / 200))
        f.texto(N_COTA, str(b), (b / 200, h / 100 + 1.2 * t))
        y_gancho = -2.6 * t
        xc = b / 200
    else:
        h = p.segmentos[0]
        barra = tf.grampo(h / 100, p.phi, aco, 135)
        pontos = [(-y, x) for x, y in barra.pontos]          # em pé, ganchos para a esquerda
        kw = dict(tipo="grampo")
        f.texto(N_COTA, str(h), (1.0 * t + _largura(f, str(h)) / 2, h / 200))
        y_gancho, xc = -2.6 * t, 0.0
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
        pontos=pontos, bitola=p.phi, aco=aco, uso="estribo", pino=barra.pino, marca=int(p.nome[1:]),
        quantidade=p.quantidade, ganchos_no_eixo=True, pontas_gancho=[1, 1], **kw)))
    if compativel:
        f.texto(N_COTA, f"ganchos 135° de {p.gancho} cm", (xc, y_gancho))


# ---------------------------------------------------------------- níveis das barras na viga


def niveis(d: av.AlavancaDados, por_tipo: dict, geo: av.Geometria | None = None) -> dict:
    """m (z do fundo da viga): topo e fundo numa camada, com as posições u das barras (do eixo); pele e costura nas
    faces (SapataCalc _niveis: pele igualmente espaçada entre as barras longitudinais, costura nos meios dos vãos da
    pele, de cima para baixo). Com `geo` (D-383), o estribo de baixo e o fundo sobem o apoio na malha das sapatas, e
    `ponta` diz onde começam o fundo, a pele e a costura."""
    geo = geo or av.Geometria(0.0, d.cobrimento * 100, 0.0, False)
    c, pl, pt, hv, bw = d.cobrimento, d.phi_l / 1000, d.phi_t / 1000, d.hv, d.bw
    ap = geo.apoio / 100
    larg = bw - 2 * (c + pt) - pl

    def camada(n, z):
        return [(z, [-larg / 2 + j * larg / (n - 1) for j in range(n)] if n > 1 else [0.0])] if n else []
    base = c + ap + pt + pl
    altura = hv - c - pt - pl - base
    pele = []
    if "pele" in por_tipo:
        n = por_tipo["pele"].quantidade // 2
        pele = [base + (k + 1) * altura / (n + 1) for k in range(n)]
    cost = []
    if "costura" in por_tipo:
        nf = por_tipo["costura"].quantidade // 2
        fi_c = por_tipo["costura"].phi
        meios = sorted((base + (k + 0.5) * altura / (len(pele) + 1) for k in range(len(pele) + 1)), reverse=True)
        if pele and nf <= len(meios) and not d.compativel_sapatacalc:
            # distribuída por igual na altura e simétrica (Eng. Rodrigo, 21/11/2026: no SapataCalc ela se concentrava
            # nos vãos de cima); acima da ponta da perna do fundo, com a folga vertical (`av.zmin_costura`). O
            # `av.detalhar` já troca por menos barras de bitola maior quando a simétrica cai no gancho; se ainda não
            # couber, vai por igual só nos vãos livres
            pf = por_tipo.get("fundo")
            perna = max(pf.segmentos[0], pf.segmentos[-1]) / 100 if pf is not None and len(pf.segmentos) >= 3 else 0.0
            zmin = av.zmin_costura(base, d.phi_l, perna, fi_c) if perna else -math.inf
            cost = av.costura_nos_vaos(base, altura, len(pele), nf, zmin) or []
            if not cost:
                livres = [m for m in meios if m >= zmin] or meios
                g = len(livres)
                if nf <= g:
                    cost = sorted({livres[min(g - 1, round((i + 0.5) * g / nf - 0.5))] for i in range(nf)})
                else:
                    cost = sorted(meios[int(i * len(meios) / nf)] for i in range(nf))
        elif pele and nf <= len(meios):
            passo = len(meios) / nf
            cost = sorted(meios[int(i * passo)] for i in range(nf))
        else:
            cost = [base + (k + 1) * altura / (nf + 1) for k in range(nf)]
    fi = por_tipo["costura"].phi if "costura" in por_tipo else (por_tipo["pele"].phi if "pele" in por_tipo else 0.0)
    return dict(topo=camada(d.n_topo, hv - c - pt - pl / 2), fundo=camada(d.n_fundo, c + ap + pt + pl / 2), pele=pele,
                costura=cost, u_face=bw / 2 - c - pt - fi / 2000, apoio=ap, ponta=geo.ponta / 100,
                dentro=geo.dentro / 100)


def _ponto_cheio(f, centro):
    """Barra cortada como na seção da viga: círculo cheio de 1 mm de papel (viga_desenho, R_PONTO)."""
    r = R_PONTO_MM * f.mm
    f.prim(N_PONTOS, "Círculo", [centro], raio=r)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_PONTOS, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[(centro[0] + r * math.cos(math.radians(a)), centro[1] + r * math.sin(math.radians(a)))
                                for a in range(0, 360, 45)], padrao_hachura="Sólida")))


def _secao_viga(f, d, por_tipo, nv, ramos, costura):
    """Seção bw × hv (u = 0 no eixo, z do fundo): estribo, barras e pele (e costura). Devolve os centros desenhados
    {"topo": [(u, z)], "fundo": [...], "pele": [...], "costura": [...]} para as chamadas.

    Fora do modo SapataCalc, idêntica à seção do detalhe de vigas (pedido do Eng. Rodrigo, 21/11/2026; viga_desenho.
    corte): estribo com os cantos no raio de dobra real e sem os traços do gancho (pino NBR 6118:2023 Tabela 9.2:
    D = 3·Øt até 10 mm, 5·Øt acima; raio no eixo = D/2 + Øt/2), 4 ramos em dois estribos entrelaçados (D-406), barras
    em círculo cheio de 1 mm e as das quinas tangentes por dentro da linha do estribo."""
    t, c, b2, hv = f.t, d.cobrimento, d.bw / 2, d.hv
    pe = por_tipo.get("estribo")
    out = {"topo": [], "fundo": [], "pele": [], "costura": []}
    if d.compativel_sapatacalc:
        f.conjunto = pe.nome if pe else ""
        if pe:
            o = c + pe.phi / 2000
            ob = o + nv.get("apoio", 0.0)                      # D-383: o ramo de baixo apoiado na malha das sapatas
            f.prim(N_BARRA, "Polilinha", [(-b2 + o, ob), (b2 - o, ob), (b2 - o, hv - o), (-b2 + o, hv - o)],
                   fechada=True)
            k = min(pe.gancho / 100, 0.4 * d.bw) / math.sqrt(2)
            f.prim(N_BARRA, "Linha", [(-b2 + o, hv - o), (-b2 + o + k, hv - o - k)])
            f.prim(N_BARRA, "Linha", [(-b2 + o + 0.25 * k, hv - o), (-b2 + o + 1.25 * k, hv - o - k)])
            larg = d.bw - 2 * o
            for j in range(1, ramos - 1):
                u = -larg / 2 + j * larg / (ramos - 1)
                f.prim(N_BARRA, "Linha", [(u, ob), (u, hv - o)])
        for chave in ("topo", "fundo"):
            p = por_tipo.get(chave)
            if p:
                f.conjunto = p.nome
                for z, us in nv[chave]:
                    for u in us:
                        f.prim(N_BARRA_CORTE, "Círculo", [(u, z)], raio=max(p.phi / 2000, 0.13 * t))
                        out[chave].append((u, z))
        for chave in (("pele", "costura") if costura else ("pele",)):
            p = por_tipo.get(chave)
            if p:
                f.conjunto = p.nome
                for z in nv[chave]:
                    for s in (-1, 1):
                        f.prim(N_BARRA_CORTE, "Círculo", [(s * nv["u_face"], z)], raio=max(p.phi / 2000, 0.1 * t))
                        out[chave].append((s * nv["u_face"], z))
        f.conjunto = ""
        return out
    from estructo.aplicacoes.viga_desenho import _retangulo_arredondado
    phi_t = pe.phi if pe else d.phi_t
    o = c + phi_t / 2000
    e0, e1 = -b2 + o, b2 - o
    ze0, ze1 = o + nv.get("apoio", 0.0), hv - o
    f.conjunto = pe.nome if pe else ""
    if pe:
        rc = ((3.0 if phi_t <= 10.0 + 1e-9 else 5.0) * phi_t / 2 + phi_t / 2) / 1000
        k = max(1, ramos // 2)
        passo = (e1 - e0) / (2 * k - 1)
        for i in range(k):                     # k estribos entrelaçados, ramos igualmente espaçados (D-406)
            xa, xb = (e0, e1) if k == 1 else (e0 + i * passo, e0 + (i + k) * passo)
            # no layer FERRO (cor 160) como os ferros dos outros cortes da fundação (pedido do Eng. Rodrigo, 21/11/2026)
            f.prim(N_BARRA, "Polilinha", _retangulo_arredondado(xa, ze0, xb, ze1, rc), fechada=True)
    rr = (PENA_MM / 2 + R_PONTO_MM) * f.mm     # centro da barra da quina: meia pena + o raio do ponto
    for chave, zq in (("topo", ze1 - rr), ("fundo", ze0 + rr)):
        if por_tipo.get(chave):
            f.conjunto = por_tipo[chave].nome
            for _z, us in nv[chave]:
                lo, hi = min(us), max(us)
                for u in us:
                    uq = e0 + rr if abs(u - lo) < 1e-9 and len(us) > 1 else e1 - rr if abs(u - hi) < 1e-9 else u
                    if len(us) == 1:
                        uq = u
                    _ponto_cheio(f, (uq, zq))
                    out[chave].append((uq, zq))
    for chave in (("pele", "costura") if costura else ("pele",)):
        if por_tipo.get(chave):
            f.conjunto = por_tipo[chave].nome
            for z in nv[chave]:
                for uq in (e0 + rr, e1 - rr):
                    _ponto_cheio(f, (uq, z))
                    out[chave].append((uq, z))
    f.conjunto = ""
    return out


def _chamadas_secao_viga(f, d, por_tipo, pontos, x_face):
    """Chamadas como no corte de vigas (viga_desenho.corte): «3 ø 16» à direita da seção, base 0,9 mm abaixo do centro
    da barra, linha tracejada (ESTILO_TQS_0002, INDICACAO) do centro da barra da direita até 0,9 mm antes do texto;
    a pele «Nx2 ø 10» com as linhas das barras da face direita convergindo num ponto antes do texto."""
    mm = f.mm
    xr = x_face + ROT_DX_MM * mm
    altura = T_ROT_MM

    def texto(s, base):
        # uma palavra por TEXT, como no corte de vigas (pilar_detalhe.palavras): «3» e «ø 16»; avanço = h por letra
        # mais um espaço de h
        x = xr
        for w in s.split("|"):
            f.objetos.append(dd.ObjetoDesenho(nivel=N_TEXTOS_ARMACAO, anotacao=DesenhoPlanta(
                tipo="Texto", pontos=[(x, base)], texto=w, altura_texto=altura, angulo=0.0, fonte="Romans")))
            x += altura * mm * (len(w) + 1)
    pele = por_tipo.get("pele")
    if pele and pontos["pele"]:
        f.conjunto = pele.nome
        dir_ = sorted((p for p in pontos["pele"] if p[0] > 0), key=lambda p: p[1])
        ym = (dir_[0][1] + dir_[-1][1]) / 2
        for u, z in dir_:
            f.prim(N_CHAMADA_SECAO, "Linha", [(u, z), (xr - 1.1 * mm, ym)])
        texto(f"{len(dir_)}x2|ø {texto_bitola(pele.phi)}", ym - ROT_BASE_MM * mm)
    for chave in ("topo", "fundo"):
        p = por_tipo.get(chave)
        if p and pontos[chave]:
            f.conjunto = p.nome
            u, z = max(pontos[chave])
            f.prim(N_CHAMADA_SECAO, "Linha", [(u, z), (xr - ROT_BASE_MM * mm, z)])
            texto(f"{len(pontos[chave])}|ø {texto_bitola(p.phi)}", z - ROT_BASE_MM * mm)
    f.conjunto = ""


# ---------------------------------------------------------------- blocos


def _planta(f, d: av.AlavancaDados, d2: sp.SapataDados | None, por_tipo: dict, aco: str) -> dict:
    """Planta de forma e as faixas da sapata de divisa; devolve {nome da posição: faixa}."""
    t, c = f.t, d.cobrimento
    a1 = d.A1 / 2
    ym = max(a1, d2.L / 2 if d2 else 0.0)
    _ret(f, N_FORMA, 0.0, -a1, d.B1, a1)
    if d2 is not None:
        _ret(f, N_FORMA, d.x_p2 - d2.B / 2, -d2.L / 2, d.x_p2 + d2.B / 2, d2.L / 2)
    for y in (-d.bw / 2, d.bw / 2):
        f.prim(N_FORMA, "Linha", [(0.0, y), (d.xend, y)])
    f.prim(N_FORMA, "Linha", [(d.xend, -d.bw / 2), (d.xend, d.bw / 2)])
    for p, x in ((d.p1, d.x_p1), (d.p2, d.x_p2)):
        contornos, placas = d.do_pilar(p)
        if contornos:
            pda.placas_na_planta(f, N_PILAR, placas)
            pda.na_planta(f, N_PILAR, contornos)
        else:
            _ret(f, N_PILAR, x - p.bx / 2, -p.by / 2, x + p.bx / 2, p.by / 2, hachura=True)
    # divisa hachurada do lado de fora
    y0, y1, a = -ym - 3 * t, ym + 3 * t, 0.8 * t
    f.prim(N_FORMA, "Linha", [(0.0, y0), (0.0, y1)])
    y = y0
    while y + a <= y1 + 1e-9:
        f.prim(N_FORMA, "Linha", [(0.0, y + a), (-a, y)])
        y += a
    f.texto(N_FORMA, "DIVISA", (-a - 0.8 * t, ym - 2 * t), angulo=math.pi / 2)
    # nomes
    f.texto(N_PILAR, d.p1.id, (d.f + d.p1.bx + 0.4 * t, max(d.p1.by, d.bw) / 2 + 0.9 * t), alinhar="esquerda")
    f.texto(N_PILAR, d.p2.id, (d.x_p2 + d.p2.bx / 2 + 0.4 * t, max(d.p2.by, d.bw) / 2 + 0.9 * t), alinhar="esquerda")
    ys1 = -(a1 + d.bw / 2) / 2
    f.texto(N_FORMA, "S1", (d.B1 / 2, ys1 + 0.8 * t), altura_mm=TITULO_MM)
    hs = f"h={sd.texto_cm(d.h1)}" + (f"/{sd.texto_cm(d.h0)}" if d.inclinada else "")
    f.texto(N_FORMA, hs, (d.B1 / 2, ys1 - 0.8 * t))
    if d2 is not None:
        f.texto(N_FORMA, d2.nome, (d.x_p2, -(d2.L / 2 + d.bw / 2) / 2), altura_mm=TITULO_MM)
    fim_vao = d.x_p2 - d2.B / 2 if d2 is not None else d.x_p2 - d.p2.bx / 2
    f.texto(N_FORMA, f"{d.nome} {sd.texto_cm(d.bw)}×{sd.texto_cm(d.hv)}", ((d.B1 + fim_vao) / 2,
                                                                            d.bw / 2 + 1.0 * t))
    # cotas: em cima a posição do P1, B1 e o vão (sem o z entre eixos, pedido de 15/11/2026); à esquerda A1 (além da divisa); bw no vão
    topo = (0.0, 1.0)
    af = (ym - a1) + 2.5 * t
    xs = [0.0] + ([d.f] if d.f > 1e-6 else []) + [d.f + d.p1.bx]
    for u, v in zip(xs, xs[1:]):
        f.cota((u, a1), (v, a1), topo, af, v - u)
    pts = [0.0, d.B1, fim_vao] + ([d.x_p2 + d2.B / 2] if d2 is not None else [d.xend])
    for u, v in zip(pts, pts[1:]):
        f.cota((u, a1), (v, a1), topo, af + 2.4 * t, v - u)
    f.cota((0.0, -a1), (0.0, a1), (-1.0, 0.0), 4.5 * t, d.A1)
    xb = d.B1 + 0.25 * (fim_vao - d.B1)
    f.cota((xb, -d.bw / 2), (xb, d.bw / 2), (-1.0, 0.0), 0.0, d.bw)
    # armadura da sapata de divisa: barra representativa, linha até a faixa e a faixa (SapataCalc, sapata_desenho)
    faixas = {}
    pp = por_tipo.get("principal")
    if pp:
        f.conjunto = pp.nome                     # a barra, a linha e o ponto da faixa (23/11/2026)
        xs = [x / 100 for x in pp.coordenadas]
        ocupa = (d.f - 0.01, d.f + d.p1.bx + 0.01)
        livres = [x for x in xs if not ocupa[0] < x < ocupa[1]] or xs
        xr = min(livres, key=lambda x: abs(x - 0.75 * d.B1))
        meia = pp.segmentos[1] / 200
        f.prim(N_BARRA, "Linha", [(xr, -meia), (xr, meia)])
        ye = -a1 - 2.0 * t
        f.prim(N_COTA, "Linha", [(xr, -meia), (xr, ye - 0.4 * t)])
        f.prim(N_COTA, "Círculo", [(xr, ye)], raio=0.15 * t)
        faixas[pp.nome] = [(xs[0], ye), (xs[-1], ye), pp.espacamento / 100, pp.quantidade]
    pdist = por_tipo.get("distribuicao")
    if pdist:
        f.conjunto = pdist.nome
        ys = [y / 100 for y in pdist.coordenadas]
        livres = [y for y in ys if abs(y) > d.bw / 2 + 0.01] or ys
        yr = min(livres, key=lambda y: abs(y + 0.5 * a1))
        x0, x1 = c, c + pdist.segmentos[0] / 100
        f.prim(N_BARRA, "Linha", [(x0, yr), (x1, yr)])
        xe = -3.5 * t
        f.prim(N_COTA, "Linha", [(x0, yr), (xe - 0.4 * t, yr)])
        f.prim(N_COTA, "Círculo", [(xe, yr)], raio=0.15 * t)
        faixas[pdist.nome] = [(xe, ys[0]), (xe, ys[-1]), pdist.espacamento / 100, pdist.quantidade]
    f.conjunto = ""
    return faixas


def _corte_b(f, d: av.AlavancaDados, por_tipo: dict, nv: dict, magro: float) -> None:
    """CORTE B-B da sapata de divisa pelo P1 (u = y, z do fundo), como o SapataCalc desenho_sapata1."""
    t, c = f.t, d.cobrimento
    a2, b2, hb, h1, hv = d.A1 / 2, d.bw / 2, (d.h0 if d.inclinada else d.h1), d.h1, d.hv
    perfil = [(-a2, 0.0), (a2, 0.0), (a2, hb), (b2, h1), (b2, hv), (-b2, hv), (-b2, h1), (-a2, hb)]
    if d.compativel_sapatacalc:
        f.prim(N_SECAO, "Polilinha", perfil, fechada=True)
        if hv > h1 + 1e-6:
            f.prim(N_SECAO, "Linha", [(-b2, h1), (b2, h1)])
    else:
        # peça monolítica (sapata, viga e pilar): sem linha entre a viga e a sapata nem sob o pilar
        _contorno_sob_pilares(f, perfil[5:] + perfil[:5], _vaos_dos_pilares(d, "y"))
    _magro(f, -a2, a2, magro)
    _pilar_no_corte(f, d, d.p1, "y", _altura_do_toco(d, max(0.6 * hv, 6 * t), t))
    pp, pdist = por_tipo.get("principal"), por_tipo.get("distribuicao")
    zd = c
    if pp:
        f.conjunto = pp.nome
        z0 = c + pp.phi / 2000
        # pernas na altura da borda (inclinada: h0 − 2c), como o croqui
        f.prim(N_BARRA, "Polilinha", [(-a2 + c, c + pp.segmentos[0] / 100), (-a2 + c, z0), (a2 - c, z0),
                                      (a2 - c, c + pp.segmentos[2] / 100)])
        zd = c + pp.phi / 1000
    if pdist:
        f.conjunto = pdist.nome
        zc = zd + pdist.phi / 2000
        r = max(pdist.phi / 2000, 0.13 * t)
        if pp and not d.compativel_sapatacalc:
            zc = max(zc, z0 + r + 0.12 * t)      # tangente por cima da principal, sem sobrepor a linha dela (21/11/2026)
        # fora do modo SapataCalc, as barras das pontas não sobrepõem as pernas da principal (21/11/2026)
        lim = a2 - c - r - 0.12 * t if pp and not d.compativel_sapatacalc else None
        for u in pdist.coordenadas:
            uc = u / 100 if lim is None else max(-lim, min(lim, u / 100))
            f.prim(N_BARRA_CORTE, "Círculo", [(uc, zc)], raio=r)
        pe = por_tipo.get("estribo")
        if pe and not d.compativel_sapatacalc:
            # o ramo de baixo do estribo da viga (e o fundo dela) passa tangente por cima do círculo da distribuição,
            # que no papel é maior que o ø (pedido do Eng. Rodrigo, 21/11/2026: círculo sem sobrepor linha de ferro)
            dz = max(0.0, zc + r + 0.12 * t - (c + pe.phi / 2000 + nv.get("apoio", 0.0)))
            if dz > 1e-9:
                nv = dict(nv, apoio=nv.get("apoio", 0.0) + dz, fundo=[(z + dz, us) for z, us in nv["fundo"]])
    f.conjunto = ""
    _secao_viga(f, d, por_tipo, nv, d.estribos_sapata.ramos, True)
    f.cota((-a2, 0.0), (a2, 0.0), (0.0, -1.0), magro + 4.5 * t, d.A1)
    for u, v in zip([-a2, -b2, b2], [-b2, b2, a2]):
        f.cota((u, 0.0), (v, 0.0), (0.0, -1.0), magro + 2.0 * t, v - u)
    zs = ([-magro] if magro > 1e-9 else []) + [0.0, hb]
    for u, v in zip(zs, zs[1:]):
        f.cota((-a2, u), (-a2, v), (-1.0, 0.0), 2.5 * t, v - u)
    f.cota((a2, 0.0), (a2, h1), (1.0, 0.0), 2.5 * t, h1)
    if hv > h1 + 1e-6:
        f.cota((a2, 0.0), (a2, hv), (1.0, 0.0), 5.0 * t, hv)


def _corte_longitudinal(f, d, d2, por_tipo, nv, magro) -> dict:
    """Viga de 0 a xend com o fundo na base das sapatas (SapataCalc desenho_viga). Devolve o x das marcas."""
    t, c, hv, xend = f.t, d.cobrimento, d.hv, d.xend
    x2a = d.x_p2 - d2.B / 2 if d2 is not None else None
    x2b = d.x_p2 + d2.B / 2 if d2 is not None else xend
    h2 = d2.h if d2 is not None else 0.0
    if d2 is not None and x2b > xend + 1e-6:
        contorno = [(0.0, 0.0), (x2b, 0.0), (x2b, h2), (xend, h2), (xend, hv), (0.0, hv)]
    else:
        contorno = [(0.0, 0.0), (xend, 0.0), (xend, hv), (0.0, hv)]
    if d.compativel_sapatacalc:
        f.prim(N_SECAO, "Polilinha", contorno, fechada=True)
    else:       # sem linha sob os pilares (peça monolítica): o contorno começa no topo da viga, em x = 0
        _contorno_sob_pilares(f, contorno[-1:] + contorno[:-1], _vaos_dos_pilares(d, "x"))
    # faces das sapatas dentro da viga: no modo SapataCalc, ocultas; fora dele, sem linha (viga e sapatas são uma peça
    # só, e o corte de peça monolítica não tem linha de junta — regras de desenho técnico, Eng. Rodrigo, 20/11/2026)
    if d.compativel_sapatacalc:
        f.prim(N_BARRA_SUP, "Linha", [(d.B1, 0.0), (d.B1, min(d.h1, hv))])        # face da sapata 1, oculta
        if x2a is not None:
            f.prim(N_BARRA_SUP, "Linha", [(x2a, 0.0), (x2a, min(h2, hv))])
    _magro(f, 0.0, max(x2b, xend), magro)
    toco = _altura_do_toco(d, max(0.5 * hv, 6 * t), t)
    for p in (d.p1, d.p2):
        _pilar_no_corte(f, d, p, "x", toco)
    placas = [q for p in (d.p1, d.p2) for q in d.do_pilar(p)[1]]
    pda.chamar_placas(f, N_COTA, placas, "x", hv, t, chumbadores.na_viga_alavanca(d, d2))
    p = por_tipo.get("topo")
    if p and nv["topo"]:
        f.conjunto = p.nome                      # cada barra no corte com o conjunto dela (23/11/2026)
        z = nv["topo"][0][0]
        f.prim(N_BARRA_SUP, "Polilinha", [(c, hv - c - p.segmentos[0] / 100), (c, z), (xend - c, z),
                                          (xend - c, hv - c - p.segmentos[2] / 100)])
    xp = nv.get("ponta", c)                                    # D-383: por dentro das pernas do topo
    zb = c + nv.get("apoio", 0.0)
    p = por_tipo.get("fundo")
    if p and nv["fundo"]:
        f.conjunto = p.nome
        z, o = nv["fundo"][0][0], (0.4 * t if xp <= c + 1e-9 else 0.0)
        z0 = c if xp <= c + 1e-9 else z - p.phi / 2000            # D-383: a perna conta da face de baixo da barra
        f.prim(N_BARRA, "Polilinha", [(xp + o, z0 + p.segmentos[0] / 100), (xp + o, z), (xend - xp - o, z),
                                      (xend - xp - o, z0 + p.segmentos[2] / 100)])
    if "pele" in por_tipo:
        f.conjunto = por_tipo["pele"].nome
        for z in nv["pele"]:
            f.prim(N_BARRA, "Linha", [(xp, z), (xend - xp, z)])
    pc = por_tipo.get("costura")
    if pc:
        f.conjunto = pc.nome
        for z in nv["costura"]:
            f.prim(N_BARRA, "Linha", [(xp, z), (xp + pc.segmentos[0] / 100, z)])
    pe = por_tipo["estribo"]
    f.conjunto = pe.nome
    for x in pe.coordenadas:
        f.prim(N_BARRA, "Linha", [(x / 100, zb), (x / 100, hv - c)])
    # marcas N das longitudinais entre dois estribos do trecho além da sapata
    xs = sorted(x / 100 for x in pe.coordenadas)
    fim = x2a if x2a is not None else d.x_p2 - d.p2.bx / 2
    meios = [(a + b) / 2 for a, b in zip(xs, xs[1:]) if a >= d.B1 - 1e-6 and b <= fim + 1e-6] or [(d.B1 + fim) / 2]
    k = len(meios) // 2
    f.conjunto = ""
    for tipo, z, dz in (("topo", (nv["topo"] or [(0, 0)])[0][0], -1.0), ("fundo", (nv["fundo"] or [(0, 0)])[0][0], 1.0),
                        ("pele", nv["pele"][len(nv["pele"]) // 2] if nv["pele"] else 0.0, 1.0)):
        if tipo in por_tipo and (nv.get(tipo) if tipo != "pele" else nv["pele"]):
            with f.no_conjunto(por_tipo[tipo].nome):
                f.texto(N_COTA, por_tipo[tipo].nome, (meios[k], z + dz * 0.9 * t))
    if pc and nv["costura"]:
        with f.no_conjunto(pc.nome):
            f.texto(N_COTA, pc.nome, ((d.f + d.p1.bx + d.B1) / 2, nv["costura"][0] + 0.9 * t))
    xa = meios[max(k - 1, 0)] if len(meios) > 1 else meios[0]
    _marca_corte(f, xa, -magro, hv, "A", d.compativel_sapatacalc)
    _marca_corte(f, d.x_p1, -magro, hv + toco + 0.8 * t, "B", d.compativel_sapatacalc)
    # cotas: z em cima; embaixo as zonas de estribos, depois B1/vão e o total; alturas à direita
    _cota(f, (d.x_p1, hv + toco), (d.x_p2, hv + toco), (0.0, 1.0), 4.5 * t, f"z = {sd.texto_cm(d.z)}")
    af = magro + 4.0 * t
    for n, s, x0, x1 in pe.zonas:
        x0, x1 = x0 / 100, x1 / 100
        if x1 - x0 < 1e-6:
            x0, x1 = x0 - s / 200, x0 + s / 200
        with f.no_conjunto(pe.nome):             # as zonas de estribos («12 N5 C/15») são do estribo
            _cota(f, (x0, 0.0), (x1, 0.0), (0.0, -1.0), af, f"{n} {pe.nome} C/{int(math.floor(s + 1e-6))}")
    af += 2.6 * t
    pts = [0.0, d.B1, xend] + ([x2b] if x2b > xend + 1e-6 else [])
    for u, v in zip(pts, pts[1:]):
        f.cota((u, 0.0), (v, 0.0), (0.0, -1.0), af, v - u)
    xr = max(x2b, xend)
    if d2 is not None:
        f.cota((xr, 0.0), (xr, h2), (1.0, 0.0), 2.0 * t, h2)
    f.cota((xend, 0.0), (xend, hv), (1.0, 0.0), (xr - xend) + 4.5 * t, hv)
    if magro > 1e-9:
        f.cota((xr, -magro), (xr, 0.0), (1.0, 0.0), 2.0 * t, magro)
    return {"A": xa, "B": d.x_p1}


def _corte_a(f, d, por_tipo, nv):
    """CORTE A-A da viga além da sapata (u = 0 no eixo), com as chamadas à direita (SapataCalc desenho_secao; fora do
    modo SapataCalc, como o corte de vigas: hachura do concreto e chamadas tracejadas)."""
    t, b2, hv = f.t, d.bw / 2, d.hv
    ramos = d.estribos_vao.ramos
    if not d.compativel_sapatacalc:
        pts = [(-b2, 0.0), (b2, 0.0), (b2, hv), (-b2, hv)]
        f.objetos.append(dd.ObjetoDesenho(nivel=N_HACHURA_SECAO, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=pts, padrao_hachura="Sólida")))      # por baixo do contorno
        _ret(f, N_SECAO, -b2, 0.0, b2, hv)
        _chamadas_secao_viga(f, d, por_tipo, _secao_viga(f, d, por_tipo, nv, ramos, False), b2)
        f.cota((-b2, 0.0), (b2, 0.0), (0.0, -1.0), 3.0 * t, d.bw)
        f.cota((-b2, 0.0), (-b2, hv), (-1.0, 0.0), 2.0 * t, hv)
        return
    _ret(f, N_SECAO, -b2, 0.0, b2, hv)
    _secao_viga(f, d, por_tipo, nv, ramos, False)
    f.cota((-b2, 0.0), (b2, 0.0), (0.0, -1.0), 3.0 * t, d.bw)
    f.cota((-b2, 0.0), (-b2, hv), (-1.0, 0.0), 2.0 * t, hv)


# ---------------------------------------------------------------- documento


def _sapata2(d2: sp.SapataDados, primeira: int) -> sp.ArmacaoSapata:
    """A sapata do P2 detalhada, com as posições a partir de N`primeira` (D-156)."""
    arm = sp.detalhar(d2)
    for p in list(arm.posicoes) + list(arm.estribos):
        p.nome = f"N{int(p.nome[1:]) + primeira - 1}"
    return arm


def _pilar_da_sapata2(d: av.AlavancaDados, d2: sp.SapataDados) -> str | None:
    """Revisão do P.6a4d2b: o P2 é um só na prancha; a sapata do P2 tem de ter um pilar só, com o nome e os lados do
    P2 da viga (bx na direção da viga, x da sapata), no centro da sapata."""
    if len(d2.pilares) != 1:
        return f"a sapata {d2.nome} tem de ter um pilar só, o {d.p2.id}"
    nome, contorno = d2.pilares[0]
    xs, ys = zip(*contorno)
    if nome != d.p2.id or abs(max(xs) - min(xs) - d.p2.bx) > 1e-6 or abs(max(ys) - min(ys) - d.p2.by) > 1e-6:
        return (f"o pilar da sapata {d2.nome} ({nome}, {sd.texto_cm(max(xs) - min(xs))} × "
                f"{sd.texto_cm(max(ys) - min(ys))}) não é o {d.p2.id} da viga ({sd.texto_cm(d.p2.bx)} × "
                f"{sd.texto_cm(d.p2.by)})")
    if abs(max(xs) + min(xs)) > 1e-6 or abs(max(ys) + min(ys)) > 1e-6:
        # a planta e o corte longitudinal põem a sapata do P2 centrada no P2 (SapataCalc): pilar excêntrico recusado
        return f"o {d.p2.id} tem de ficar no centro da sapata {d2.nome} (a viga alavanca supõe a sapata centrada)"
    return None


def notas(d: av.AlavancaDados, avisos: list, magro: float) -> list[str]:
    de_concreto = [p.id for p in (d.p1, d.p2) if p.id not in d.perfis]
    lin = [f"Cobrimento c = {sp.br_num(d.cobrimento * 100, 1)} cm. Medidas em cm.",
           f"Aço CA-{d.aco.rstrip('AB')}" + (f"; concreto fck = {sp.br_num(d.fck, 0)} MPa." if d.fck else "."),
           f"Viga com o fundo na base da sapata de divisa e altura constante hv = {sd.texto_cm(d.hv)} cm.",
           "Estribos: ganchos a 135° com ponta reta 5φt ≥ 5 cm (NBR 6118:2023, 9.4.6.1)."]
    if de_concreto:
        lin.append(f"Arranques dos pilares {de_concreto[0]} e {de_concreto[1]} não detalhados." if len(de_concreto) == 2 else
                   f"Arranques do pilar {de_concreto[0]} não detalhados.")
    if magro > 1e-9:
        lin.append(f"Lastro de concreto magro com {sp.br_num(magro * 100, 1)} cm.")
    return lin + list(avisos)


def documento(d: av.AlavancaDados, d2: sp.SapataDados | None = None, escala: int | None = None,
              magro: float = MAGRO_PADRAO) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" da viga alavanca com a sapata de divisa e, com `d2`, a sapata do P2."""
    posicoes, avisos = av.detalhar(d, d2)
    geo = av.geometria(d, d2)
    if d2 is not None and d.x_p2 - d2.B / 2 <= d.B1 + 1e-9:
        raise ValueError(f"a sapata {d2.nome} invade a sapata de divisa (x = {sd.texto_cm(d.x_p2 - d2.B / 2)} cm)")
    if d2 is not None:
        erro = _pilar_da_sapata2(d, d2)
        if erro:
            raise ValueError(erro)
    escala_pedida = escala
    escala = escala or ESCALA_PADRAO
    magro = max(0.0, float(magro or 0.0))
    por_tipo = {p.tipo: p for p in posicoes}
    nv = niveis(d, por_tipo, geo)
    f = sd._Folha(escala)
    t, vao = f.t, VAO * f.t

    faixas = _planta(f, d, d2, por_tipo, d.aco)
    planta = f.caixa()

    # CORTE B-B à direita da planta e, abaixo dele, os croquis da sapata de divisa
    n0 = len(f.objetos)
    _corte_b(f, d, por_tipo, nv, magro)
    _por_em(f, n0, planta[2] + vao, planta[3])
    _titulo_bloco(f, _novos(f, n0), "CORTE B-B")
    xb = (f.caixa(_novos(f, n0))[0] + f.caixa(_novos(f, n0))[2]) / 2
    for tipo in ("principal", "distribuicao"):
        p = por_tipo.get(tipo)
        if p:
            fundo = f.caixa(_novos(f, n0))[1]
            n1 = len(f.objetos)
            _croqui_barra(f, p, d.aco, faixas[p.nome])
            _por_em(f, n1, xb, fundo - vao, "centro")
    linha1 = f.caixa()

    # corte longitudinal abaixo e croquis das longitudinais alinhados com a viga (x = c)
    n_long = len(f.objetos)
    _corte_longitudinal(f, d, d2, por_tipo, nv, magro)
    cx = f.caixa(_novos(f, n_long))
    sd._transladar(_novos(f, n_long), 0.0, linha1[1] - vao - cx[3])
    _titulo_bloco(f, _novos(f, n_long), "CORTE LONGITUDINAL")
    for tipo in ("topo", "fundo", "pele", "costura"):
        p = por_tipo.get(tipo)
        if p:
            fundo = f.caixa(_novos(f, n_long))[1]
            n1 = len(f.objetos)
            _croqui_barra(f, p, d.aco)
            novos = _novos(f, n1)
            cx = f.caixa(novos)
            ferro_x0 = min(x for o in novos if o.ferro for x, _ in o.ferro.pontos)
            sd._mover_croqui(novos, d.cobrimento - ferro_x0, fundo - vao - cx[3])
    longo = f.caixa(_novos(f, n_long))

    # CORTE A-A à direita do longitudinal, com os croquis do estribo e do grampo
    n_a = len(f.objetos)
    _corte_a(f, d, por_tipo, nv)
    _por_em(f, n_a, longo[2] + vao, longo[3])
    _titulo_bloco(f, _novos(f, n_a), "CORTE A-A")
    xe = f.caixa(_novos(f, n_a))[2] + vao
    topo_a = f.caixa(_novos(f, n_a))[3]
    for tipo in ("estribo", "grampo"):
        p = por_tipo.get(tipo)
        if p:
            n1 = len(f.objetos)
            _croqui_estribo(f, p, d.aco, d.compativel_sapatacalc)
            _por_em(f, n1, xe, topo_a)
            xe = f.caixa(_novos(f, n1))[2] + vao
    baixo = f.caixa()[1]

    # sapata do P2 embaixo, sem as tabelas e as notas dela (a tabela é a consolidada)
    if d2 is not None:
        arm2 = _sapata2(d2, len(posicoes) + 1)
        avisos = avisos + [f"{d2.nome}: {a}" for a in arm2.avisos]
        doc2 = sd.documento(arm2, escala, magro, letras=("C", "D"))
        objs = [o for o in doc2.objetos if o.nivel not in (N_TABELA, N_NOTAS)]
        cx = f.caixa(objs)
        dx, dy = planta[0] - cx[0], baixo - 2 * vao - cx[3]
        sd._mover_croqui(objs, dx, dy)
        for o in objs:                      # a faixa anda com a sapata inteira (ficava na planta da S1)
            if o.ferro is not None and o.ferro.faixa is not None:
                fx = list(o.ferro.faixa)
                fx[0], fx[1] = (fx[0][0] + dx, fx[0][1] + dy), (fx[1][0] + dx, fx[1][1] + dy)
                o.ferro.faixa = fx
        f.objetos.extend(objs)

    # tabela e resumo consolidados à direita, abaixo da linha da planta; notas embaixo
    xt = f.caixa()[2] + vao
    yt = linha1[1] - vao
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, yt), elemento=d.nome, perdas=0.0,
                            formato=sd.FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=d.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS + NIVEIS_VIGA],
                              objetos=f.objetos)
    cx = rf.caixa_do_objeto(tabela, doc, escala)
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, cx[1] - 2.5 * t), elemento=d.nome, perdas=0.0,
                            formato=sd.FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    for i, linha in enumerate(["NOTAS:"] + [l for n in notas(d, avisos, magro) for l in quebrar(n)]):
        f.texto(N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")

    y1 = f.caixa()[3]
    # pedido do Eng. Rodrigo (21/11/2026): título afastado da cota de cima, «(ESCALA 1:25)» numa linha própria e sem
    # negrito (TEXTARM, como o da sapata); os pilares seguem no título
    y1 += 1.2 * t
    f.texto(N_CORTE, f"(ESCALA 1:{escala})", (planta[0], y1 + 1.5 * t), alinhar="esquerda")
    f.texto(N_CORTE, f"{d.p1.id}/{d.p2.id}", (planta[0], y1 + 3.3 * t), alinhar="esquerda")
    f.texto(N_TITULO, f"VIGA ALAVANCA {d.nome.upper()} + SAPATA DE DIVISA",
            (planta[0], y1 + 5.1 * t + (TITULO_DETALHE_MM - TEXTO_MM) * f.mm),
            altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")    # título de 4 mm de todo detalhe (27/11/2026)
    doc.aplicacao = {"tipo": "alavanca", "dados": av.para_dict(d), "sapata2": sp.para_dict(d2) if d2 else None,
                     "magro": magro, "escala": escala_pedida, "formato": sd.FORMATO, "objetos": [o.id for o in doc.objetos]}
    return doc


def validar_aplicacao(app: dict) -> list[str]:
    """Erros dos dados gravados num documento de viga alavanca (como `sapata_desenho.validar_aplicacao`)."""
    if not isinstance(app, dict) or app.get("tipo") != "alavanca":
        return ["o desenho não é de viga alavanca"]
    erros = []
    try:
        av.de_dict(app.get("dados"))
    except (ValueError, TypeError) as erro:
        erros.append(f"dados da viga alavanca: {erro}")
    if app.get("sapata2") is not None:
        try:
            sp.de_dict(app["sapata2"])
        except (ValueError, TypeError) as erro:
            erros.append(f"dados da sapata do P2: {erro}")
    magro = app.get("magro", MAGRO_PADRAO)
    if not (isinstance(magro, (int, float)) and not isinstance(magro, bool) and math.isfinite(magro)
            and 0 <= magro <= MAGRO_MAX):
        erros.append(f"lastro de concreto magro deve ser número de 0 a {MAGRO_MAX * 100:g} cm")
    if app.get("escala") not in ESCALAS_ACEITAS:
        erros.append("escala da viga alavanca deve ser automática, 1:25 ou 1:50")
    return erros


def novo(d: av.AlavancaDados, d2: sp.SapataDados | None = None, escala: int | None = None,
         magro: float = MAGRO_PADRAO) -> dd.DocumentoDesenho:
    return documento(d, d2, escala, magro)


def refazer(doc: dd.DocumentoDesenho, d: av.AlavancaDados, d2: sp.SapataDados | None = None,
            escala: int | None = None, magro: float = MAGRO_PADRAO):
    """Comando com desfazer (como `sapata_desenho.refazer`): troca os objetos gerados pelos dos dados novos; o que foi
    desenhado à mão fica."""
    from estructo.desenho import comandos_documento as cd
    try:
        novo_doc = novo(d, d2, escala, magro)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    gerados = set(doc.aplicacao.get("objetos", [])) if doc.aplicacao.get("tipo") == "alavanca" else set()
    apagados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id in gerados)
    restam = len(doc.objetos) - len(apagados)
    criados = tuple(cd.EntradaDocumento(o.id, restam + i, o) for i, o in enumerate(novo_doc.objetos))
    numeros = {n.numero for n in doc.niveis}
    niveis_ = copy.deepcopy(doc.niveis) + [n for n in novo_doc.niveis if n.numero not in numeros]
    props = (("niveis", copy.deepcopy(doc.niveis), niveis_), ("escala", doc.escala, novo_doc.escala),
             ("aplicacao", copy.deepcopy(doc.aplicacao), novo_doc.aplicacao))
    return cd.DiferencaDocumento(f"Viga alavanca {d.nome}", doc.id, criados=criados, apagados=apagados,
                                 propriedades=props)
