"""LP.6b: elevação dos cabos e cortes das ancoragens das lajes protendidas na prancha. Sem Qt.

Composição (exemplo `REF-TQS/DXF EXEMPLOS/L_3_9_Elevacao_de_cabos_de_protencao.DXF` do TQS, fora do repositório; o
inventário dos textos está em `privado/dxf-exemplos-tqs-inventario.txt`):
- título «<pavimento> - Elevação dos cabos (cm)» com 4 mm (regra de 27/11/2026) e as escalas logo abaixo; horizontal
  1:50 e vertical 1:20 (escalas distorcidas, como o «ESC H= 1:50 / ESC V= 1:20» do TQS; a vertical é critério);
- um desenho por grupo de cabos iguais (`lajes.elevacao_cabos.grupos`), rotulado «F3 (4X)» (o feixe com o número da
  RPU e a quantidade);
- a laje sob o cabo (fundo, topo pela espessura de cada trecho, faces nas pontas), os apoios atravessados (vigas e
  pilares) pendurados no fundo com linha de interrupção e o nome embaixo; o fundo da laje não passa sobre o apoio;
- o cabo no nível dos ferros (camada FERRO), com as ancoragens pelos blocos PROT-ANC-ATIVA/PASSIVA do escritório, os
  mesmos da calculadora de vigas protendidas;
- nos pontos notáveis (pontas, fim dos trechos retos, pontos altos e baixos; HIPÓTESE D-1235): um ponto no cabo, a
  reta pontilhada vertical até o topo da laje e a altura do eixo do cabo acima do fundo, vertical, numa fila acima da
  laje (como as ordenadas verticais do TQS); embaixo, a cadeia das distâncias entre os pontos (cm, estilo DETALHE);
- à direita, um «Det. Fretagem» por combinação de ancoragem (`lajes.elevacao_cabos.ancoragens_para_corte`): o MESMO
  detalhe da calculadora de vigas protendidas (`protensao.desenho.detalhe_da_fretagem`: blocos de ancoragem, grampo U e
  transversais pelo motor de fendilhamento `protensao.fretagem`, cotas e croquis), em 1:10, para uma placa da laje,
  com as quantidades de todas as placas iguais (pedido do Eng. Rodrigo, 06/12/2026; hipóteses na D-1235).

Coordenadas do documento: m de papel × E/1000 por mm, como as plantas (E = 50).
"""
from __future__ import annotations

import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.desenho import documento as dd
from estructo.desenho import estilos_cota as est
from estructo.desenho.cotas import largura_do_texto_mm
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.lajes import cotas_cabos as cc
from estructo.lajes import elevacao_cabos as el
from estructo.modelo.elementos import DesenhoPlanta

TIPO = "elevacao_cabos_laje"
TIPO_DOCUMENTO = "armadura_laje"
# os nomes decidem a camada do escritório (`saida_folha.categoria_do_nivel`): «armadura» = FERRO, «pilar» = PILAR,
# «hachura do concreto» = a hachura clara das seções; o resto em TEXTARM
# o documento usa os níveis do detalhe da viga (`viga_desenho.NIVEIS`, os do «Det. Fretagem») e os da protensão (243
# cordoalhas, 245 ancoragens); os da elevação ficam nos números livres
N_LAJE, N_CABO, N_COTAS, N_PILAR, N_TEXTOS, N_ESCALA = 226, 227, 228, 231, 249, 225  # 251 é a tarja «FORA DO PROJETO»
N_TITULO = 222                 # «Título» do detalhe da viga
NIVEIS_ELEVACAO = ((N_LAJE, "Protensão: elevação, contorno da laje e dos apoios"),
                   (N_CABO, "Protensão: armadura ativa (elevação e ancoragens)"),
                   (N_COTAS, "Protensão: elevação, alturas e distâncias"),
                   (N_PILAR, "Pilares na elevação dos cabos"),
                   (N_TEXTOS, "Protensão: textos da elevação"),
                   (N_ESCALA, "Escala do título"))
ESCALA_V = 20                  # escala vertical da elevação (critério «lajes_prot_escala_v_elevacao»)
ESCALA_CORTE = 15              # vistas frontais e «Det. Fretagem» (Eng. Rodrigo, 06/12/2026: «diminua um pouco a escala», era 1:10)
TITULO = "Elevação dos cabos (cm)"
ROTULO_MM = ld.NOME_MM         # «F3 (4X)», como o NOMEPIL do TQS (15 cm a 1:50 = 3 mm)
TEXTO_MM = 2.0                 # alturas, distâncias e nomes dos apoios (o PILNASC do TQS: 10 a 1:50 = 2 mm)
AFASTA_MM = 1.5                # texto à linha (regra de 22/11/2026)
APOIO_MM = 5.0                 # quanto o apoio desce abaixo do fundo da laje
CADEIA_MM = 15.0               # do fundo da laje à linha da cadeia de distâncias (abaixo do nome do apoio)
ORIGEM_CADEIA_MM = 11.5        # as chamadas da cadeia começam abaixo do nome do apoio
FILA_MM = 3.0                  # do topo mais alto da laje à base da fila das alturas
ESPACO_GRUPOS_MM = 14.0        # entre a cadeia de um grupo e o rótulo do seguinte
RAIO_PONTO_MM = 0.4
TRACO_MM, VAZIO_MM = 0.5, 1.0
AFASTA_CORTES_MM = 25.0        # da elevação mais larga aos cortes
ESPACO_CORTES_MM = 18.0
TRECHO_CORTE_CM = 60.0         # cm da laje mostrados no corte, da face para dentro


def _linha(nivel, *pts, fechada=False):
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Polilinha", [tuple(p) for p in pts], fechada=fechada))


def _circulo(nivel, c, r):
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Círculo", [tuple(c)], raio=r))


def _pontilhado(objetos, nivel, a, b, mm):
    for t1, t2 in cc.pontilhado(a, b, TRACO_MM * mm, VAZIO_MM * mm):
        objetos.append(_linha(nivel, t1, t2))


def _interrupcao(a, b, mm):
    """Linha de interrupção (zigue-zague no meio) de a até b."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(ux, uy)
    if L < 1e-12:
        return [a, b]
    ux, uy = ux / L, uy / L
    nx, ny = -uy, ux
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    d, z = 0.8 * mm, 1.2 * mm
    return [a, (m[0] - ux * d, m[1] - uy * d), (m[0] - ux * d / 2 + nx * z, m[1] - uy * d / 2 + ny * z),
            (m[0] + ux * d / 2 - nx * z, m[1] + uy * d / 2 - ny * z), (m[0] + ux * d, m[1] + uy * d), b]


def _cota(objetos, a, b, lado, texto, mm, afastamento, origem=None, fora="b"):
    c = est.em_tracos(a, b, lado, texto, mm, afastamento=afastamento, origem=origem, fora=fora)
    for ln in c.linhas:
        objetos.append(_linha(N_COTAS, *ln))
    objetos.append(ld._texto(N_COTAS, c.texto, c.insercao, est.DETALHE.texto_mm, math.radians(c.angulo)))
    return c


def _trechos_livres(s0: float, s1: float, ocupados) -> list[tuple[float, float]]:
    """[s0, s1] menos os intervalos ocupados (os apoios)."""
    livres = [(s0, s1)]
    for a, b in sorted(ocupados):
        novos = []
        for x0, x1 in livres:
            if b <= x0 + 1e-9 or a >= x1 - 1e-9:
                novos.append((x0, x1))
                continue
            if a > x0 + 1e-9:
                novos.append((x0, a))
            if b < x1 - 1e-9:
                novos.append((b, x1))
        livres = novos
    return livres


# --- elevação de um grupo ----------------------------------------------------------------------------------------------
def _elevacao(objetos, g: el.GrupoDeCabos, x0: float, y_topo: float, mm: float, kv: float,
              ponta: float = 0.90) -> float:
    """Desenha o grupo com o rótulo começando em (x0, y_topo) para baixo; devolve o y mais baixo usado."""
    hmax = max((h for _a, _b, h in g.espessuras), default=max((h for _s, h in g.perfil), default=10.0))
    y_rot = y_topo - ROTULO_MM * mm
    objetos.append(ld._texto(N_TEXTOS, g.rotulo, (x0, y_rot), ROTULO_MM))
    largura_alturas = max((largura_do_texto_mm(cc.texto_da_altura(p.altura), TEXTO_MM, romans=True)
                           for p in g.notaveis), default=4.0)
    y_fila = y_rot - AFASTA_MM * mm                         # topo da fila das alturas (texto vertical)
    # a fila fica acima da laje e do cabo (cabo fora da laje é erro de lançamento, mas não pode cobrir os textos)
    h_banda = max(hmax, max((h for _s, h in g.perfil), default=0.0))
    yb = y_fila - (largura_alturas + FILA_MM) * mm - h_banda / 100.0 * kv    # fundo da laje

    def X(s):
        return x0 + s

    def Y(h_cm):
        return yb + h_cm / 100.0 * kv

    # laje: fundo, topo por trecho, degraus e faces nas pontas
    if g.espessuras:
        s_ini, s_fim = g.espessuras[0][0], g.espessuras[-1][1]
        # o fundo da laje NÃO passa sobre os apoios (Eng. Rodrigo, 06/12/2026, como na elevação da RPU): a face do
        # apoio continua a linha da laje
        for a0, a1 in _trechos_livres(s_ini, s_fim, [(ap.s0, ap.s1) for ap in g.apoios]):
            objetos.append(_linha(N_LAJE, (X(a0), yb), (X(a1), yb)))
        anterior = None
        for s0, s1, h in g.espessuras:
            objetos.append(_linha(N_LAJE, (X(s0), Y(h)), (X(s1), Y(h))))
            if anterior is not None and abs(anterior[0] - s0) < 1e-6 and abs(anterior[1] - h) > 1e-6:
                objetos.append(_linha(N_LAJE, (X(s0), Y(anterior[1])), (X(s0), Y(h))))
            elif anterior is not None:                          # trecho sem laje entre os dois: faces
                objetos.append(_linha(N_LAJE, (X(anterior[0]), yb), (X(anterior[0]), Y(anterior[1]))))
                objetos.append(_linha(N_LAJE, (X(s0), yb), (X(s0), Y(h))))
            anterior = (s1, h)
        objetos.append(_linha(N_LAJE, (X(s_ini), yb), (X(s_ini), Y(g.espessuras[0][2]))))
        objetos.append(_linha(N_LAJE, (X(s_fim), yb), (X(s_fim), Y(g.espessuras[-1][2]))))

    # apoios pendurados no fundo, com linha de interrupção e o nome embaixo (como a elevação de vigas)
    y_ap = yb - APOIO_MM * mm
    for ap in g.apoios:
        a0, a1 = max(ap.s0, 0.0), min(ap.s1, g.comprimento)
        if a1 - a0 < 1e-6:
            continue
        nivel = N_PILAR if ap.tipo == "Pilar" else N_LAJE
        objetos.append(_linha(nivel, (X(a0), yb), (X(a0), y_ap)))
        objetos.append(_linha(nivel, (X(a1), yb), (X(a1), y_ap)))
        objetos.append(_linha(nivel, *_interrupcao((X(a0) - 1.0 * mm, y_ap), (X(a1) + 1.0 * mm, y_ap), mm)))
        w = largura_do_texto_mm(ap.nome, TEXTO_MM, romans=True) * mm
        objetos.append(ld._texto(N_TEXTOS, ap.nome, ((X(a0) + X(a1)) / 2 - w / 2,
                                                     y_ap - (2.0 + TEXTO_MM) * mm), TEXTO_MM))

    # cabo e ancoragens
    pts = [(X(s), Y(h)) for s, h in g.perfil]
    objetos.append(_linha(N_CABO, *pts))
    # as ancoragens com os blocos PROT-ANC-ATIVA/PASSIVA do escritório, os mesmos da elevação dos cabos da calculadora
    # de vigas protendidas (Eng. Rodrigo, 06/12/2026), na escala distorcida da elevação (u da face para dentro)
    from estructo.protensao import desenho as pdz
    for tipo, p, sentido in ((g.ancoragem_inicio, pts[0], 1.0), (g.ancoragem_fim, pts[-1], -1.0)):
        if tipo not in ("Ativa", "Passiva"):
            continue
        for forma, bloco in pdz._bloco_ancoragem("A" if tipo == "Ativa" else "P"):
            q = [(p[0] + sentido * u / 100.0, p[1] + y / 100.0 * kv) for u, y in bloco]
            objetos.append(_linha(N_CABO, *q))
        if tipo == "Ativa" and ponta > 0:
            # a ponta do cabo para fora da ativa, para o macaco (Eng. Rodrigo, 06/12/2026: «mostre o trecho do cabo
            # ativo de 90 cm»; critério «protensao_ponta_protensao», como a elevação dos cabos da calculadora)
            objetos.append(_linha(N_CABO, p, (p[0] - sentido * ponta, p[1])))

    # pontos notáveis: ponto, pontilhado vertical até o topo, altura vertical na fila acima da laje
    for p in g.notaveis:
        x = X(p.s)
        topo = next((Y(h) for s0, s1, h in g.espessuras if s0 - 1e-6 <= p.s <= s1 + 1e-6), Y(hmax))
        objetos.append(_circulo(N_COTAS, (x, Y(p.altura)), RAIO_PONTO_MM * mm))
        _pontilhado(objetos, N_COTAS, (x, yb), (x, topo), mm)
        t = cc.texto_da_altura(p.altura)
        w = largura_do_texto_mm(t, TEXTO_MM, romans=True) * mm
        # texto a 90°: a base é vertical e o corpo fica à esquerda dela; centrado na reta pontilhada
        objetos.append(ld._texto(N_COTAS, t, (x + TEXTO_MM / 2.0 * mm, y_fila - w), TEXTO_MM, math.pi / 2.0))

    # cadeia das distâncias entre os pontos notáveis
    yc = yb - CADEIA_MM * mm
    for a, b in zip(g.notaveis, g.notaveis[1:]):
        d = 100.0 * (b.s - a.s)
        if d < 1e-6:
            continue
        _cota(objetos, (X(a.s), yb), (X(b.s), yb), (0.0, -1.0), cc.texto_da_altura(d), mm,
              afastamento=CADEIA_MM * mm, origem=ORIGEM_CADEIA_MM * mm)
    # a ponta de 90 cm da ativa entra na cadeia, por fora da face
    for tipo, s_face, sentido in ((g.ancoragem_inicio, 0.0, 1.0), (g.ancoragem_fim, g.comprimento, -1.0)):
        if tipo == "Ativa" and ponta > 0:
            a, b = sorted((X(s_face - sentido * ponta), X(s_face)))
            _cota(objetos, (a, yb), (b, yb), (0.0, -1.0), cc.texto_da_altura(100.0 * ponta), mm,
                  afastamento=CADEIA_MM * mm, origem=ORIGEM_CADEIA_MM * mm)
    return yc - (est.DETALHE.texto_mm + 2.0) * mm


# --- ancoragens: vista frontal e o «Det. Fretagem» da calculadora de vigas protendidas -------------------------------
MARGEM_FRETAGEM_CM = 20.0      # cm de laje de cada lado do feixe cobertos pelas transversais (HIPÓTESE D-1235)


def zs_das_placas(an: el.AncoragemNoCorte) -> tuple[list[float], float]:
    """z (cm) das placas do feixe na faixa do cabo: em pé, lado a lado numa linha, centradas, a 8 cm entre eixos."""
    n = max(1, int(an.cordoalhas))
    w = max(an.faixa, (n - 1) * el.SEPARACAO_PLACAS_CM + 2 * MARGEM_FRETAGEM_CM)
    return [round(w / 2 + (i - (n - 1) / 2) * el.SEPARACAO_PLACAS_CM, 2) for i in range(n)], w


def modelo_da_ponta(an: el.AncoragemNoCorte, trecho: float = TRECHO_CORTE_CM, bw: float | None = None) -> dict:
    """O `modelo_3d` (cm) de uma ponta de cabo para o motor da fretagem das vigas (`protensao.fretagem`): a faixa da
    laje do cabo junto da borda, com as placas do feixe EM PÉ, lado a lado numa linha (Eng. Rodrigo, 06/12/2026), na
    altura do cabo, e as cordoalhas retas para dentro (o trecho reto da ancoragem). `bw`: a largura da faixa (padrão:
    a distância entre cabos; o prisma horizontal); as placas ficam no meio dela."""
    tipo = "A" if an.tipo == "Ativa" else "P"
    zs, w = zs_das_placas(an)
    if bw is not None:
        zs = [z - w / 2 + bw / 2 for z in zs]
        w = bw
    xs = [x * 2.5 for x in range(int(trecho / 2.5) + 1)] + [1000.0]
    return {"L": 1000.0, "bw": w, "h": an.espessura,
            "ancoragens": [{"x": 0.0, "s": 0.0, "z": z, "y": an.altura, "tipo": tipo, "deitada": False} for z in zs],
            "cordoalhas": [{"pontos": [(x, an.altura, z) for x in xs], "tipo_ini": tipo, "tipo_fim": ""} for z in zs]}


def _caixa(objetos) -> tuple:
    """Caixa (m) dos objetos, com a largura dos textos (Romans), para os detalhes vizinhos não encostarem nos títulos."""
    caixas = [c for c in (dd.caixa_objeto(o) for o in objetos) if c is not None]
    for o in objetos:
        t = o.anotacao
        if t is not None and t.texto and abs(t.angulo or 0.0) < 1e-6:
            x, y = t.pontos[0]
            caixas.append((x, y, x + largura_do_texto_mm(t.texto, t.altura_texto, romans=True) * ld.E / 1000.0, y))
    return (min(c[0] for c in caixas), min(c[1] for c in caixas), max(c[2] for c in caixas),
            max(c[3] for c in caixas))


def _corte(doc, an: el.AncoragemNoCorte, canto: tuple, titulo: str, fret: dict) -> tuple:
    """O «Det. Fretagem» da calculadora de vigas protendidas (`protensao.desenho.detalhe_da_fretagem`, pedido do Eng.
    Rodrigo de 06/12/2026: os mesmos blocos de ancoragem PROT-ANC-ATIVA/PASSIVA e o mesmo detalhe de fretagem) para um
    feixe: contorno com a hachura do concreto, a ancoragem, a cordoalha, o U e as transversais pela geometria do
    detalhe genérico do escritório (`fretagem.geometria`: um U entre as placas e um de cada lado), o fendilhamento de
    cada placa (Leonhardt, 21.2.3, D-536) com o prisma até os cabos vizinhos, conferido (`fretagem.verificar`), as cotas
    e os croquis com as quantidades de todas as pontas iguais. As transversais cobrem o feixe e 20 cm de cada lado
    (HIPÓTESE D-1235). Devolve (dados do detalhe, caixa (x0, y0, x1, y1))."""
    from estructo.protensao import desenho as pdz
    from estructo.protensao import fretagem as fr
    m = modelo_da_ponta(an)
    n = max(1, int(an.cordoalhas))
    m_geo = modelo_da_ponta(an, bw=(n - 1) * el.SEPARACAO_PLACAS_CM + 2 * MARGEM_FRETAGEM_CM)
    phi = float(fret.get("phi", fr.PHI_PADRAO))
    geo = fr.geometria(m_geo, fret["cobrimento"], 0.0, phi, phi_inf=fret["phi_passiva"], phi_sup=fret["phi_passiva"])
    dim = fr.dimensionar(m, frac_fptk=fret.get("frac_fptk", 0.70), phi=phi, gama_p=fret.get("gama_p", fr.GAMA_P),
                         min_grampos=int(fret.get("minimo", fr.MIN_GRAMPOS)))
    marcas = [o.ferro.marca for o in doc.objetos if o.ferro is not None]
    mu = (max(marcas) if marcas else 0) + 1
    mt = mu + 1
    n0 = len(doc.objetos)
    doc.objetos += pdz.detalhe_da_fretagem(m_geo, geo, mu, mt, canto, ESCALA_CORTE, titulo=titulo,
                                           nota=NOTA_FRETAGEM_LAJE, multiplicador=an.quantidade,
                                           altura_titulo=TITULO_DETALHE_MM / 10.0)
    # o título alinhado à esquerda do detalhe, com as cotas da altura do U (Eng. Rodrigo, 06/12/2026: «desloque um pouco
    # para a esquerda»)
    novos = doc.objetos[n0:]
    tit = [o for o in novos if o.anotacao is not None and o.anotacao.texto
           and abs(o.anotacao.altura_texto - TITULO_DETALHE_MM) < 1e-6]
    resto = _caixa([o for o in novos if o not in tit])
    for o in tit:
        o.anotacao.pontos = [(resto[0], o.anotacao.pontos[0][1])]
    info = {"tipo": an.tipo, "espessura": an.espessura, "altura": an.altura, "cordoalhas": an.cordoalhas,
            "quantidade": an.quantidade, "faixa": an.faixa, "marcas": [mu, mt], "avisos": fr.verificar(dim, geo),
            "grampos": len(geo["grampos"]) * an.quantidade, "transversais": len(geo["transversais"]) * an.quantidade,
            "tbd": [round(d.direcoes[0].tbd, 2) for d in dim]}
    return info, _caixa(doc.objetos[n0:])


NOTA_FRETAGEM_LAJE = ("(um U entre as placas e um de cada lado;", "transversais em cada ponta de cabo)")


def _placa_frontal() -> list:
    """As linhas do bloco PROT-PLACA-FRONTAL do escritório (a placa vista de frente, a mesma da vista frontal da
    calculadora de vigas protendidas, `protensao_dxf._corte`), em cm reais a partir do centro, em pé: ("linha", pts) ou
    ("circulo", centro, raio). O bloco é desenhado em 2x."""
    if not _FRONTAL:
        import os
        from estructo.protensao.vigacalc import protensao_dxf as px
        doc = px._fonte(str(px.BLOCOS), os.path.getmtime(px.BLOCOS))[0]
        for e in doc.blocks[px.FRONTAL]:
            t = e.dxftype()
            if t == "LINE":
                _FRONTAL.append(("linha", [(e.dxf.start.x / 2, e.dxf.start.y / 2), (e.dxf.end.x / 2, e.dxf.end.y / 2)]))
            elif t == "LWPOLYLINE":
                pts = [(x / 2, y / 2) for x, y in e.get_points("xy")]
                if e.closed:
                    pts.append(pts[0])
                _FRONTAL.append(("linha", pts))
            elif t == "CIRCLE":
                _FRONTAL.append(("circulo", (e.dxf.center.x / 2, e.dxf.center.y / 2), e.dxf.radius / 2))
            elif t == "ARC":
                c, r = e.dxf.center, e.dxf.radius
                a0, a1 = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
                if a1 <= a0:
                    a1 += 2 * math.pi
                pts = [((c.x + r * math.cos(a0 + (a1 - a0) * i / 6)) / 2, (c.y + r * math.sin(a0 + (a1 - a0) * i / 6)) / 2)
                       for i in range(7)]
                _FRONTAL.append(("linha", pts))
    return _FRONTAL


_FRONTAL: list = []


def titulo_da_frontal(an: el.AncoragemNoCorte) -> str:
    n = int(an.cordoalhas)
    # em duas linhas, como o «Det. Fretagem» (Eng. Rodrigo, 06/12/2026: «Vista frontal / 1 cordoalha»)
    return f"Vista frontal\n{n} cordoalha" + ("s" if n > 1 else "")


def vista_frontal(doc, an: el.AncoragemNoCorte, tipos: list[str], canto: tuple, subtitulo: str) -> tuple:
    """A vista frontal das ancoragens de um feixe (pedido do Eng. Rodrigo de 06/12/2026), no estilo da «ANC. ATIVA/ ANC.
    PASSIVA» da calculadora de vigas protendidas: o trecho da borda da laje com o feixe e 20 cm de cada lado (quebras
    dos lados, a laje continua), as placas em pé lado a lado numa linha (bloco PROT-PLACA-FRONTAL), as distâncias entre
    as placas e até as quebras embaixo, com o trecho total na 2ª linha, e as alturas (fundo ao cabo, cabo
    ao topo e a espessura) à direita. Escala dos cortes (1:10). Devolve (dados, caixa)."""
    from estructo.aplicacoes import pilar_detalhe as pdl
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.protensao import desenho as pdz
    E, S = ld.E, ESCALA_CORTE
    d = pdl._Det(E, S, pdl.ESTILOS[pdl.MODELO_LANCE])
    k = 1.0 / S
    # só o feixe e 20 cm de cada lado, com as quebras (Eng. Rodrigo, 06/12/2026: «diminua o trecho da ancoragem com
    # uma cordoalha»): a faixa inteira até o cabo vizinho deixava a vista de 1 cordoalha comprida demais
    n = max(1, int(an.cordoalhas))
    W = (n - 1) * el.SEPARACAO_PLACAS_CM + 2 * MARGEM_FRETAGEM_CM
    zs = [round(W / 2 + (i - (n - 1) / 2) * el.SEPARACAO_PLACAS_CM, 2) for i in range(n)]
    h, a = an.espessura, an.altura
    x0 = canto[0] * 100.0 / E
    y_tit = canto[1] * 100.0 / E
    alt = TITULO_DETALHE_MM / 10.0
    linhas = titulo_da_frontal(an).split("\n")
    for i, linha in enumerate(linhas):
        d.texto(vd.N_TEXTOS, linha, (x0, y_tit - i * 1.5 * alt), alt)
    y_sub = y_tit - (len(linhas) - 1) * 1.5 * alt - 0.25 - pdl.T
    d.texto(vd.N_TEXTOS_ARMACAO, subtitulo, (x0, y_sub), pdl.T)
    y0 = y_sub - 0.6 - h * k

    def P(z, y):
        return (x0 + z * k, y0 + y * k)
    # contorno: topo e fundo; as bordas laterais em quebra (a laje continua para os lados)
    d.linha(vd.N_TEXTOS, P(0, h), P(W, h))
    d.linha(vd.N_TEXTOS, P(0, 0), P(W, 0))
    for z in (0.0, W):
        d.poli(vd.N_TEXTOS, [P(z, h), P(z, h * 0.6), P(z - 1.5, h * 0.55), P(z + 1.5, h * 0.45), P(z, h * 0.4),
                             P(z, 0)])
    for z in zs:
        for item in _placa_frontal():
            if item[0] == "circulo":
                (cx, cy), r = item[1], item[2]
                d.circulo(245, P(z + cx, a + cy), r * k)
            else:
                d.poli(245, [P(z + u, a + v) for u, v in item[1]])
    # cotas no estilo do «Det. Fretagem» (`pilar_detalhe._Det.cota`)
    baixo, direita = (0.0, -1.0), (1.0, 0.0)
    marcas = [0.0, *zs, W]
    trechos = [(p, q) for p, q in zip(marcas, marcas[1:]) if q - p > 1e-6]
    for i, (p, q) in enumerate(trechos):
        d.cota(P(p, 0), P(q, 0), baixo, cc.texto_da_altura(q - p), fora="b" if i < len(trechos) - 1 else "a",
               nivel=pdz.N_COTAS_DETALHE)
    d2 = (0.0, -pdz.SEGUNDA_LINHA)
    d.cota(_som(P(0, 0), d2), _som(P(W, 0), d2), baixo, cc.texto_da_altura(W), nivel=pdz.N_COTAS_DETALHE)
    if a > 1e-6:
        d.cota(P(W, 0), P(W, a), direita, cc.texto_da_altura(a), fora="a", nivel=pdz.N_COTAS_DETALHE)
    if h - a > 1e-6:
        d.cota(P(W, a), P(W, h), direita, cc.texto_da_altura(h - a), nivel=pdz.N_COTAS_DETALHE)
    d3 = (pdz.SEGUNDA_LINHA, 0.0)
    d.cota(_som(P(W, 0), d3), _som(P(W, h), d3), direita, cc.texto_da_altura(h), nivel=pdz.N_COTAS_DETALHE)
    n0 = len(doc.objetos)
    doc.objetos += d.objetos
    from estructo.protensao.vigacalc import protensao_detalhe as pdv
    meia = pdv.PLACA_ALTURA / 2.0
    avisos = []
    if a - meia < 0.0 or a + meia > h:
        avisos.append(f"Placa de ancoragem em pé ({pdv.PLACA_ALTURA:g} cm) não cabe na laje de "
                      f"{cc.texto_da_altura(h)} cm com o cabo a {cc.texto_da_altura(a)} cm do fundo "
                      f"(feixe de {an.cordoalhas}): rever a espessura na borda ou a altura do cabo na ponta.")
    info = {"cordoalhas": an.cordoalhas, "tipos": tipos, "espessura": h, "altura": a, "faixa": W, "placas": zs,
            "avisos": avisos}
    return info, _caixa(doc.objetos[n0:])


def _som(p, q):
    return (p[0] + q[0], p[1] + q[1])


def niveis_do_documento() -> list:
    """Níveis da viga (o «Det. Fretagem»), cordoalhas e ancoragens da protensão e os da elevação, sem repetir número."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.protensao import desenho as pdz
    vistos, saida = set(), []
    for n, t in (*vd.NIVEIS, pdz.NIVEIS_CABOS["PROT-CABOS"], pdz.NIVEIS_CABOS["PROT-ANCORAGENS"],
                 (pdz.N_COTAS_DETALHE, pdz.NOME_COTAS_DETALHE), *NIVEIS_ELEVACAO):
        if n not in vistos:
            vistos.add(n)
            saida.append(dd.NivelDesenho(n, t))
    return saida


FRETAGEM_PADRAO = {"phi": 10.0, "gama_p": 1.2, "minimo": 2, "frac_fptk": 0.70, "cobrimento": 3.0, "phi_passiva": 10.0}


def titulo_do_corte(an: el.AncoragemNoCorte, repetido: bool) -> str:
    """«Det. Fretagem» / «ativa» em duas linhas, como o da calculadora (o feixe está no título da vista frontal da linha); com mais de um
    caso do mesmo feixe, a espessura e a altura do cabo distinguem."""
    base = f"Det. Fretagem\n{an.tipo.lower()}"     # em duas linhas (Eng. Rodrigo, 06/12/2026)
    if not repetido:
        return base
    return f"{base}, h={cc.texto_da_altura(an.espessura)}, cabo a {cc.texto_da_altura(an.altura)}"


def casos_por_feixe(ans: list[el.AncoragemNoCorte]) -> list[list[el.AncoragemNoCorte]]:
    """As ancoragens agrupadas por feixe (espessura, altura do cabo e cordoalhas): uma vista frontal por grupo, com os
    «Det. Fretagem» dos tipos dele ao lado. Ordem: cordoalhas, espessura, altura; ativa antes da passiva."""
    grupos: dict[tuple, list] = {}
    for an in ans:
        grupos.setdefault((an.cordoalhas, an.espessura, an.altura), []).append(an)
    return [sorted(v, key=lambda a: a.tipo != "Ativa") for _k, v in sorted(grupos.items())]


def subtitulo_da_frontal(grupo: list[el.AncoragemNoCorte], repetido: bool) -> str:
    tipos = [a.tipo.lower() for a in grupo]
    texto = "(ancoragem " + " e ".join(tipos) + ")"
    if repetido:
        an = grupo[0]
        texto = texto[:-1] + f", h={cc.texto_da_altura(an.espessura)}, cabo a {cc.texto_da_altura(an.altura)})"
    return texto


# --- documento -------------------------------------------------------------------------------------------------------
def documento(edificio, pavimento, escala: int = ld.E, escala_v: int = ESCALA_V,
              cortes: bool = True, fretagem: dict | None = None,
              ponta: float = 0.90, passo_cotas: float | None = None,
              ponta_cotas: float | None = None) -> dd.DocumentoDesenho | None:
    """A elevação dos cabos do pavimento (um desenho por grupo de cabos iguais) e, à direita, os cortes das
    ancoragens (o «Det. Fretagem» da calculadora de vigas protendidas). `fretagem`: {"phi", "gama_p", "minimo",
    "frac_fptk", "cobrimento" (cm, até a face da passiva), "phi_passiva" (mm)}, dos critérios. None sem cabos com
    perfil gravado."""
    mm = escala / 1000.0
    kv = escala / float(escala_v)
    gs = el.grupos(edificio, pavimento, passo=passo_cotas, ponta=ponta_cotas)
    if not gs:
        return None
    objetos: list = []
    nome = f"{pavimento.nome} - {TITULO}"
    objetos.append(ld._texto(N_TITULO, nome, (0.0, -TITULO_DETALHE_MM * mm), TITULO_DETALHE_MM))
    objetos.append(ld._texto(N_ESCALA, f"(ESCALA H 1:{escala}, V 1:{escala_v})",
                             (0.0, -(TITULO_DETALHE_MM + 1.2 * ld.ESCALA_MM) * mm - ld.ESCALA_MM * mm), ld.ESCALA_MM))
    y = -(TITULO_DETALHE_MM + 2.4 * ld.ESCALA_MM + ld.ESPACO_TITULO_MM) * mm
    x_max = 0.0
    for g in gs:
        y = _elevacao(objetos, g, 0.0, y, mm, kv, ponta) - ESPACO_GRUPOS_MM * mm
        x_max = max(x_max, g.comprimento + (ponta if g.ancoragem_fim == "Ativa" else 0.0))
    doc = dd.DocumentoDesenho(tipo=TIPO_DOCUMENTO, nome=nome, escala=escala,
                              niveis=niveis_do_documento(), objetos=objetos)
    feitos, frontais = [], []
    if cortes:
        fret = {**FRETAGEM_PADRAO, **(fretagem or {})}
        grupos = casos_por_feixe(el.ancoragens_para_corte(edificio, pavimento))
        ns = [g[0].cordoalhas for g in grupos]
        xc, yc = x_max + AFASTA_CORTES_MM * mm, 0.0
        # detalhes organizados em colunas fixas (Eng. Rodrigo, 06/12/2026: «mantenha os detalhes organizados»): vistas
        # frontais numa coluna, «Det. Fretagem» da ativa noutra e o da passiva noutra, medidas num rascunho antes
        rasc = dd.DocumentoDesenho(tipo=TIPO_DOCUMENTO, nome="", escala=escala, niveis=[], objetos=[])
        esq = {"F": 0.0, "Ativa": 0.0, "Passiva": 0.0}
        dir_ = dict(esq)
        for g in grupos:
            rep = ns.count(g[0].cordoalhas) > 1
            pecas = [("F", vista_frontal(rasc, g[0], [], (0.0, 0.0), subtitulo_da_frontal(g, rep))[1])]
            pecas += [(an.tipo, _corte(rasc, an, (0.0, 0.0), titulo_do_corte(an, rep), fret)[1]) for an in g]
            for col, cx in pecas:
                esq[col], dir_[col] = max(esq[col], -cx[0]), max(dir_[col], cx[2])
        gap = ESPACO_CORTES_MM * mm
        x_col = {"F": xc}
        x_col["Ativa"] = x_col["F"] + dir_["F"] + gap + esq["Ativa"]
        tem_ativa = any(an.tipo == "Ativa" for g in grupos for an in g)
        x_col["Passiva"] = (x_col["Ativa"] + dir_["Ativa"] + gap if tem_ativa else x_col["F"] + dir_["F"] + gap) \
            + esq["Passiva"]
        for g in grupos:
            rep = ns.count(g[0].cordoalhas) > 1
            info, caixa = vista_frontal(doc, g[0], [a.tipo for a in g], (x_col["F"], yc), subtitulo_da_frontal(g, rep))
            frontais.append(info)
            y_min = caixa[1]
            for an in g:
                info, cx = _corte(doc, an, (x_col[an.tipo], yc), titulo_do_corte(an, rep), fret)
                feitos.append(info)
                y_min = min(y_min, cx[1])
            yc = y_min - gap
    from estructo.desenho.ferro_desenho import FORMATO_TQS
    # os ferros da fretagem como no detalhe da viga protendida (formato TQS: as chamadas são as do próprio detalhe)
    doc.aplicacao = {"tipo": TIPO, "formato": FORMATO_TQS, "escala": escala, "escala_v": escala_v, "objetos": [o.id for o in doc.objetos],
                     "grupos": [{"nome": g.nome, "quantidade": g.quantidade, "cabos": g.cabos} for g in gs],
                     "cortes": feitos, "frontais": frontais}
    doc.pavimento_id = pavimento.id
    return doc


def colisoes(doc, folga_mm: float = 0.3) -> list[tuple[str, str]]:
    """Conferência «sem sobreposições» dos textos da elevação (alturas, distâncias, rótulos, nomes dos apoios): pares de
    textos que se tocam e textos sobre o cabo."""
    from estructo.aplicacoes import cabos_laje_desenho as cld
    mm = doc.escala / 1000.0
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto
              and o.nivel in (N_COTAS, N_TEXTOS)]
    rets = [(t.texto, cld._retangulo(t.pontos[0], largura_do_texto_mm(t.texto, t.altura_texto, romans=True) * mm,
                                     t.altura_texto * mm, math.degrees(t.angulo))) for t in textos]
    cabos = []
    for o in doc.objetos:
        if o.nivel == N_CABO and o.primitiva is not None and len(o.primitiva.pontos) >= 2:
            cabos += list(zip(o.primitiva.pontos, o.primitiva.pontos[1:]))
    saida = []
    f = folga_mm * mm
    for i, (t1, r1) in enumerate(rets):
        for t2, r2 in rets[i + 1:]:
            if cld._retangulos_se_tocam(r1, r2, f):
                saida.append((t1, t2))
        if any(cld._segmento_no_retangulo(a, b, r1, f) for a, b in cabos):
            saida.append((t1, "cabo"))
    return saida


def documentos(projeto, edificio, pavimentos=None) -> tuple[list, list[str]]:
    """A elevação dos cabos de cada pavimento com cabos em planta e perfil gravado."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    docs, avisos = [], []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not getattr(pav, "cabos_laje", None) or (pavimentos is not None and pav.id not in pavimentos):
            continue

        def v(chave, pav=pav):
            return cr.valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, pavimento=pav.id).valor
        escala = int(str(v("lajes_escala_planta")).split(":")[1])
        escala_v = int(str(v("lajes_prot_escala_v_elevacao")).split(":")[1])
        # fretagem pelos critérios da protensão (os mesmos da calculadora de vigas protendidas) e a passiva da laje: as
        # pernas do U por dentro da passiva inferior e superior (centro a «c Pass.» da face, bitola da passiva)
        phi_p = float(v("lajes_prot_bitola_passiva"))
        fret = {"phi": float(v("protensao_fretagem_phi")), "gama_p": float(v("protensao_fretagem_gama_p")),
                "minimo": int(round(float(v("protensao_fretagem_min")))), "frac_fptk": float(v("protensao_frac_fptk")),
                "cobrimento": float(v("lajes_prot_c_passiva_inf")) - phi_p / 20.0, "phi_passiva": phi_p}
        doc = documento(edificio, pav, escala, escala_v, fretagem=fret, ponta=float(v("protensao_ponta_protensao")),
                       passo_cotas=float(v("lajes_prot_passo_cotas_cabo")) / 100.0,
                       ponta_cotas=float(v("lajes_prot_ponta_cotas_cabo")) / 100.0)
        if doc is not None:
            docs.append(doc)
            for info in doc.aplicacao["frontais"] + doc.aplicacao["cortes"]:
                avisos += [f"{pav.nome}: {t}" for t in info["avisos"] if f"{pav.nome}: {t}" not in avisos]
    return docs, avisos
