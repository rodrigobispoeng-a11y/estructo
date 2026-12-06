"""LP.6b: elevação dos cabos e cortes das ancoragens das lajes protendidas na prancha. Sem Qt.

Composição (exemplo `REF-TQS/DXF EXEMPLOS/L_3_9_Elevacao_de_cabos_de_protencao.DXF` do TQS, fora do repositório; o
inventário dos textos está em `privado/dxf-exemplos-tqs-inventario.txt`):
- título «<pavimento> - Elevação dos cabos (cm)» com 4 mm (regra de 27/11/2026) e as escalas logo abaixo; horizontal
  1:50 e vertical 1:20 (escalas distorcidas, como o «ESC H= 1:50 / ESC V= 1:20» do TQS; a vertical é critério);
- um desenho por grupo de cabos iguais (`lajes.elevacao_cabos.grupos`), rotulado «F3 (4X)» (o feixe com o número da
  RPU e a quantidade);
- a laje sob o cabo (fundo, topo pela espessura de cada trecho, faces nas pontas), os apoios atravessados (vigas e
  pilares) pendurados no fundo com linha de interrupção e o nome embaixo;
- o cabo no nível dos ferros (camada FERRO), com a placa na ponta e a cunha do lado de fora na ativa;
- nos pontos notáveis (pontas, fim dos trechos retos, pontos altos e baixos; HIPÓTESE D-1235): um ponto no cabo, a
  reta pontilhada vertical até o topo da laje e a altura do eixo do cabo acima do fundo, vertical, numa fila acima da
  laje (como as ordenadas verticais do TQS); embaixo, a cadeia das distâncias entre os pontos (cm, estilo DETALHE);
- à direita, os cortes das ancoragens em 1:10 (`lajes.elevacao_cabos.ancoragens_para_corte`): a borda da laje
  cortada ao longo do cabo, com a ancoragem ativa no nicho (cunha, placa e trombeta) ou a passiva embutida, a cordoalha
  e as cotas da espessura e da altura do eixo do cabo. Medidas da ancoragem monocordoalha: HIPÓTESE D-1235 (placa
  13 × 5,7 cm deitada, como as do catálogo do TQS; a conferir com o fornecedor do escritório).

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
N_LAJE, N_CABO, N_COTAS, N_HACHURA, N_PILAR, N_TEXTOS = 231, 232, 233, 234, 235, 236
NIVEIS_ELEVACAO = ((N_LAJE, "Protensão: elevação, contorno da laje e dos apoios"),
                   (N_CABO, "Protensão: armadura ativa (elevação e ancoragens)"),
                   (N_COTAS, "Protensão: elevação, alturas e distâncias"),
                   (N_HACHURA, "Hachura do concreto"),
                   (N_PILAR, "Pilares na elevação dos cabos"),
                   (N_TEXTOS, "Protensão: textos da elevação"))
ESCALA_V = 20                  # escala vertical da elevação (critério «lajes_prot_escala_v_elevacao»)
ESCALA_CORTE = 10              # escala dos cortes das ancoragens
TITULO = "Elevação dos cabos (cm)"
ROTULO_MM = ld.NOME_MM         # «F3 (4X)», como o NOMEPIL do TQS (15 cm a 1:50 = 3 mm)
TEXTO_MM = 2.0                 # alturas, distâncias e nomes dos apoios (o PILNASC do TQS: 10 a 1:50 = 2 mm)
AFASTA_MM = 1.5                # texto à linha (regra de 22/11/2026)
APOIO_MM = 5.0                 # quanto o apoio desce abaixo do fundo da laje
CADEIA_MM = 15.0               # do fundo da laje à linha da cadeia de distâncias (abaixo do nome do apoio)
ORIGEM_CADEIA_MM = 11.5        # as chamadas da cadeia começam abaixo do nome do apoio
FILA_MM = 3.0                  # do topo mais alto da laje à base da fila das alturas
ESPACO_GRUPOS_MM = 14.0        # entre a cadeia de um grupo e o rótulo do seguinte
PLACA_MM = 3.0                 # placa da ancoragem na elevação (altura no papel)
CUNHA_MM = 1.5
RAIO_PONTO_MM = 0.4
TRACO_MM, VAZIO_MM = 0.5, 1.0
AFASTA_CORTES_MM = 25.0        # da elevação mais larga aos cortes
ESPACO_CORTES_MM = 18.0
TRECHO_CORTE_CM = 60.0         # cm da laje mostrados no corte, da face para dentro
# ancoragem monocordoalha (cm; HIPÓTESE D-1235): placa deitada 13 × 5,7 com 2,5 de espessura; nicho de 7 cm na ativa
# (cunha e ponta da cordoalha dentro dele); a passiva embutida com a placa a 5 cm da face
PLACA_ALTURA, PLACA_ESPESSURA = 5.7, 2.5
NICHO_PROFUNDIDADE, NICHO_FACE = 7.0, 9.0
TROMBETA_COMPRIMENTO, TROMBETA_BOCA, TROMBETA_FIM = 6.0, 3.6, 1.6
CUNHA_COMPRIMENTO, CUNHA_BOCA, CUNHA_FIM = 2.5, 2.8, 1.6
PASSIVA_RECUO = 5.0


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


# --- elevação de um grupo ----------------------------------------------------------------------------------------------
def _elevacao(objetos, g: el.GrupoDeCabos, x0: float, y_topo: float, mm: float, kv: float) -> float:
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
        objetos.append(_linha(N_LAJE, (X(s_ini), yb), (X(s_fim), yb)))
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
    for tipo, p, sentido in ((g.ancoragem_inicio, pts[0], -1.0), (g.ancoragem_fim, pts[-1], 1.0)):
        if tipo not in ("Ativa", "Passiva"):
            continue
        meia = PLACA_MM / 2.0 * mm
        objetos.append(_linha(N_CABO, (p[0], p[1] - meia), (p[0], p[1] + meia)))
        if tipo == "Ativa":                                  # a cunha do lado de fora
            c = CUNHA_MM * mm
            objetos.append(_linha(N_CABO, (p[0], p[1] - meia * 0.5), (p[0] + sentido * c, p[1]),
                                  (p[0], p[1] + meia * 0.5)))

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
    return yc - (est.DETALHE.texto_mm + 2.0) * mm


# --- corte de uma ancoragem ------------------------------------------------------------------------------------------
def _corte(objetos, an: el.AncoragemNoCorte, canto: tuple, mm: float, escala_doc: int, titulo: str) -> tuple:
    """O corte da borda da laje ao longo do cabo em 1:10, face à direita. `canto` = canto de cima à esquerda do título.
    Devolve (largura, altura) usadas (m do documento)."""
    ka = escala_doc / ESCALA_CORTE                         # cm reais → m do documento: cm/100 × ka
    W, h, a = TRECHO_CORTE_CM, an.espessura, an.altura
    x0, y_tit = canto
    objetos.append(ld._texto(ld.N_TITULO, titulo, (x0, y_tit - TITULO_DETALHE_MM * mm), TITULO_DETALHE_MM))
    objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA 1:{ESCALA_CORTE})",
                             (x0, y_tit - (TITULO_DETALHE_MM + 1.2 * ld.ESCALA_MM) * mm - ld.ESCALA_MM * mm),
                             ld.ESCALA_MM))
    y0 = y_tit - (TITULO_DETALHE_MM + 2.4 * ld.ESCALA_MM + 8.0) * mm - h / 100.0 * ka

    def P(u, y):                                            # u da face para dentro, y do fundo
        return (x0 + (W - u) / 100.0 * ka, y0 + y / 100.0 * ka)

    ativa = an.tipo == "Ativa"
    # contorno: topo, face (com o nicho na ativa) e fundo; interrupção à esquerda
    zz = _interrupcao(P(W, 0), P(W, h), mm)
    if ativa:
        n0, n1 = max(a - NICHO_FACE / 2, 0.5), min(a + NICHO_FACE / 2, h - 0.5)
        p0, p1 = a - PLACA_ALTURA / 2, a + PLACA_ALTURA / 2
        face = [P(0, h), P(0, n1), P(NICHO_PROFUNDIDADE, min(p1, h - 0.5)), P(NICHO_PROFUNDIDADE, max(p0, 0.5)),
                P(0, n0), P(0, 0)]
    else:
        face = [P(0, h), P(0, 0)]
    contorno = [P(W, h)] + face + [P(W, 0)]
    objetos.append(_linha(N_LAJE, *contorno))
    objetos.append(_linha(N_LAJE, *zz))
    objetos.append(dd.ObjetoDesenho(nivel=N_HACHURA, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[tuple(p) for p in contorno + list(reversed(zz))[1:-1]], padrao_hachura="Sólida")))
    # ancoragem
    u_placa = NICHO_PROFUNDIDADE if ativa else PASSIVA_RECUO
    up = u_placa + PLACA_ESPESSURA
    objetos.append(_linha(N_CABO, P(u_placa, a - PLACA_ALTURA / 2), P(up, a - PLACA_ALTURA / 2),
                          P(up, a + PLACA_ALTURA / 2), P(u_placa, a + PLACA_ALTURA / 2), fechada=True))
    ut = up + TROMBETA_COMPRIMENTO                          # trombeta (corpo da ancoragem) para dentro
    objetos.append(_linha(N_CABO, P(up, a + TROMBETA_BOCA / 2), P(ut, a + TROMBETA_FIM / 2)))
    objetos.append(_linha(N_CABO, P(up, a - TROMBETA_BOCA / 2), P(ut, a - TROMBETA_FIM / 2)))
    uc = u_placa - CUNHA_COMPRIMENTO                        # cunha do lado da face
    objetos.append(_linha(N_CABO, P(u_placa, a + CUNHA_BOCA / 2), P(uc, a + CUNHA_FIM / 2), P(uc, a - CUNHA_FIM / 2),
                          P(u_placa, a - CUNHA_BOCA / 2), fechada=True))
    u_ponta = uc - 1.5                                      # sobra da cordoalha depois da cunha (cortada)
    objetos.append(_linha(N_CABO, P(u_ponta, a), P(W, a)))
    # cotas: espessura e altura do eixo do cabo à direita da face, profundidade do nicho em cima (ativa)
    direita = (1.0, 0.0)
    _cota(objetos, P(0, 0), P(0, h), direita, cc.texto_da_altura(h), mm, afastamento=10.0 * mm, origem=1.0 * mm)
    _cota(objetos, P(0, 0), P(0, a), direita, cc.texto_da_altura(a), mm, afastamento=5.0 * mm, origem=1.0 * mm,
          fora="a")
    if ativa:
        _cota(objetos, P(NICHO_PROFUNDIDADE, h), P(0, h), (0.0, 1.0), cc.texto_da_altura(NICHO_PROFUNDIDADE), mm,
              afastamento=4.0 * mm, origem=1.0 * mm)
    notas = [f"{an.placas} placa{'s' if an.placas != 1 else ''} (uma por cordoalha)"]
    if ativa:
        notas.append("Nicho preenchido com graute depois da protensão")
    y_nota = y0 - 8.0 * mm
    for nota in notas:
        y_nota -= TEXTO_MM * mm
        objetos.append(ld._texto(N_TEXTOS, nota, (x0, y_nota), TEXTO_MM))
        y_nota -= AFASTA_MM * mm
    largura = (W / 100.0 * ka) + 16.0 * mm
    return largura, y_tit - y_nota


def titulo_do_corte(an: el.AncoragemNoCorte, repetido: bool) -> str:
    """«Ancoragem ativa»; com mais de um corte do mesmo tipo, a espessura e a altura do cabo distinguem os títulos."""
    base = f"Ancoragem {an.tipo.lower()}"
    if not repetido:
        return base
    return f"{base} - h={cc.texto_da_altura(an.espessura)}, cabo a {cc.texto_da_altura(an.altura)}"


# --- documento -------------------------------------------------------------------------------------------------------
def documento(edificio, pavimento, escala: int = ld.E, escala_v: int = ESCALA_V,
              cortes: bool = True) -> dd.DocumentoDesenho | None:
    """A elevação dos cabos do pavimento (um desenho por grupo de cabos iguais) e, à direita, os cortes das
    ancoragens. None sem cabos com perfil gravado."""
    mm = escala / 1000.0
    kv = escala / float(escala_v)
    gs = el.grupos(edificio, pavimento)
    if not gs:
        return None
    objetos: list = []
    nome = f"{pavimento.nome} - {TITULO}"
    objetos.append(ld._texto(ld.N_TITULO, nome, (0.0, -TITULO_DETALHE_MM * mm), TITULO_DETALHE_MM))
    objetos.append(ld._texto(ld.N_ESCALA, f"(ESCALA H 1:{escala}, V 1:{escala_v})",
                             (0.0, -(TITULO_DETALHE_MM + 1.2 * ld.ESCALA_MM) * mm - ld.ESCALA_MM * mm), ld.ESCALA_MM))
    y = -(TITULO_DETALHE_MM + 2.4 * ld.ESCALA_MM + ld.ESPACO_TITULO_MM) * mm
    x_max = 0.0
    for g in gs:
        y = _elevacao(objetos, g, 0.0, y, mm, kv) - ESPACO_GRUPOS_MM * mm
        x_max = max(x_max, g.comprimento)
    feitos = []
    if cortes:
        ans = el.ancoragens_para_corte(edificio, pavimento)
        tipos = [a.tipo for a in ans]
        xc, yc = x_max + AFASTA_CORTES_MM * mm, 0.0
        for an in ans:
            _w, hgt = _corte(objetos, an, (xc, yc), mm, escala, titulo_do_corte(an, tipos.count(an.tipo) > 1))
            yc -= hgt + ESPACO_CORTES_MM * mm
            feitos.append(an)
    doc = dd.DocumentoDesenho(tipo=TIPO_DOCUMENTO, nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in ld.NIVEIS]
                              + [dd.NivelDesenho(n, t) for n, t in NIVEIS_ELEVACAO], objetos=objetos)
    doc.aplicacao = {"tipo": TIPO, "escala": escala, "escala_v": escala_v, "objetos": [o.id for o in doc.objetos],
                     "grupos": [{"nome": g.nome, "quantidade": g.quantidade, "cabos": g.cabos} for g in gs],
                     "cortes": [{"tipo": a.tipo, "espessura": a.espessura, "altura": a.altura} for a in feitos]}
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
        doc = documento(edificio, pav, escala, escala_v)
        if doc is not None:
            docs.append(doc)
    return docs, avisos
