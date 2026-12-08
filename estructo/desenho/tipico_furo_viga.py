"""Detalhe típico «Reforço de furo em viga» (DT.5). Sem Qt.

Pedido do Eng. Rodrigo (cartão de 07/12/2026, thread «DET. TÍPICOS»): a biblioteca do escritório não tem detalhe de
furo em viga (o FOR-FURO-VIGA era a junta de dilatação, D-1315), então ele é DESENHADO aqui, no padrão dos típicos da
biblioteca (DT.1/DT.2): camadas e textos da planta de fôrmas (`padrao_tipicos`), cota de 2 mm com tique (o estilo
`estilos_cota.FORMA`), chamadas nativas com seta de 1,5 mm e nenhuma chamada sobre texto (`chamadas_tipicos.afastar`).

O desenho é do Estructo (não é material do escritório) e por isso fica no repositório; a biblioteca padrão, que fica
fora dele, recebe o detalhe por `tools/tipico_furo_viga.py`.

Conteúdo (hipótese D-1319):
- ELEVAÇÃO: o trecho da viga junto do apoio, entre o pilar e uma quebra, com o furo circular atravessando a largura
  (contorno com o X, como o furo da elevação das vigas, exemplo V5 do escritório), as barras de reforço acima e abaixo
  (N1), um estribo de suspensão de cada lado junto do furo (N2), um estribo curto acima (N3) e um abaixo (N4) do furo,
  a cota da distância mínima à face do apoio (2h) e a cadeia «lb | Ø | lb» das barras de reforço;
- CORTE A-A: a seção pelo meio do furo (furo atravessado com o X), os estribos N3 e N4 com as barras N1 nos cantos junto
  do furo e as cotas «a | Ø | a», h e b;
- NOTAS: as condições do item 13.2.5.1 da NBR 6118:2023 (com a Emenda 1:2026 na alínea b) para dispensar a verificação,
  escritas com as nossas palavras (nunca o texto da norma), e o 21.3 para o furo fora delas.
DT.5b (`RETANGULAR`, hipótese D-1380): o mesmo detalhe para furo retangular L × hf (exemplo: o F8 30 × 15 do V5 do
escritório), com o contorno com o X, a cadeia «lb | L | lb», «a | hf | a» no corte e n = ⌊L/15⌋ + 1 estribos curtos
acima e abaixo ao longo de L (como os estribos dos banzos do F8, D-416); notas próprias (limite de 12 × 12 cm e h/3).
Arranjo como a Figura 3.12 do Manual de Boas Práticas de Montagem de Armaduras (França e Associados / Gerdau, cap. 3,
«Reforço de furos», p. 48 e 49): barras acima e abaixo do furo, estribos junto do furo respeitando o cobrimento,
estribos curtos acima e abaixo.

Medidas do desenho (exemplo em verdadeira grandeza, 1:25, cm): viga 20 × 60, cobrimento 3, furo Ø 12 (o maior circular
de 12,5 cm que cabe em h/3 = 20 e é múltiplo de 1 cm, D-1319), barras de reforço a 2,5 cm do furo (como o V5) com 32
cm além de cada borda (40 φ de φ 8, comprimento de ancoragem básico conservador da 9.4.2.4 para C25 em boa aderência:
ℓb = φ fyd / (4 fbd) = 0,8 × 434,8 / (4 × 2,89) = 30,1 cm → 32). Os textos dizem Ø, lb, a e h, não os números: o típico
vale para qualquer viga que atenda às notas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.desenho import detalhes_tipicos as dt

NOME = "DET-REFORCO-FURO-VIGA"
CATEGORIA = "Vigas"
ESCALA = 25
DESCRICAO = ("Desenhado no Estructo (DT.5, D-1319): reforço de furo horizontal em viga, NBR 6118:2023 13.2.5.1 "
             "(Emenda 1:2026) e 21.3")

# --- medidas (cm) -----------------------------------------------------------------------------------------------------
B, H, C = 20.0, 60.0, 3.0           # viga e cobrimento
D = 12.0                            # diâmetro do furo
X_FURO = 2 * H + D / 2              # centro do furo: a borda a 2h da face do apoio (x = 0)
Y_FURO = H / 2
LB = 32.0                           # barra de reforço além de cada borda do furo (40 φ8, 9.4.2.4)
AFAST_BARRA = 2.5                   # barra de reforço até o furo (V5)
AFAST_ESTRIBO = 2.0                 # estribo de suspensão até o furo (V5: 2 cm)
FIM_VIGA = 245.0                    # quebra da viga à direita
PILAR = 20.0                        # largura do pilar na elevação
X_CORTE = 440.0                     # face esquerda da seção no corte A-A
PHI_BARRA = 0.8
R_BARRA = max(PHI_BARRA / 2, 0.5 * ESCALA / 10.0)   # barra em corte com 1 mm de papel no mínimo (como o V5)
TOQUE = R_BARRA + 0.3              # centro da barra até a linha do estribo (barra tangente ao estribo)
Y_TOPO = H + 40.0                   # quebra do pilar em cima (acima da cota 2h)

MM = ESCALA / 10.0                  # cm do desenho por mm de papel (1:25)
T_TITULO, T_NOME, T_TEXTO = 4.0, 3.2, 2.0      # mm de papel (`padrao_tipicos`)

# camadas do DXF (nomes da planta de fôrmas e números da legenda PADRÃO-PENAS, `padrao_tipicos`)
# o furo é aresta vista do concreto: camada do contorno (a FUROVIGA da legenda é o símbolo tracejado cinza da planta)
L_VIGA, L_PILAR, L_FURO, L_COTA = "VIGAS", "PILARES", "VIGAS", "COTAS"
L_FERRO, L_FERRO_CORTADO, L_TEXTO, L_TITULO = "FERRO", "224", "170", "TITULOS"
L_CORTE, L_TIT_CORTE = "LINCORTES", "TITCORTES"

NOTAS = (
    "NOTAS:",
    "1. FURO HORIZONTAL, NA DIREÇÃO DA LARGURA DA VIGA, DEIXADO COM TUBO-CAMISA",
    "   (PVC) FIXADO NA FÔRMA ANTES DA CONCRETAGEM. NÃO FURAR VIGA CONCRETADA",
    "   SEM CONSULTAR O PROJETISTA.",
    "2. DISPENSA DE VERIFICAÇÃO (NBR 6118:2023, ITEM 13.2.5.1, COM A EMENDA 1:2026)",
    "   SÓ QUANDO TODAS AS CONDIÇÕES FOREM ATENDIDAS:",
    "   a) FURO NA ZONA TRACIONADA, A 2h OU MAIS DA FACE DO APOIO;",
    "   b) Ø ATÉ 12,5 cm (CIRCULAR) OU 12 x 12 cm (RETANGULAR), E ATÉ h/3;",
    "   c) 2h OU MAIS ENTRE FACES DE FUROS DO MESMO TRAMO;",
    "   d) COBRIMENTO MANTIDO, SEM CORTAR NENHUMA ARMADURA DA VIGA.",
    "3. a = DISTÂNCIA DO FURO A CADA FACE DA VIGA: 5 cm OU MAIS E 2c OU MAIS",
    "   (c = COBRIMENTO DA FACE).",
    "4. FURO FORA DA NOTA 2: SÓ COM VERIFICAÇÃO E DETALHE DO PROJETISTA (ITEM 21.3).",
    "5. ARMADURAS DA VIGA CONFORME O DETALHAMENTO DELA (NÃO REPRESENTADAS).",
    "   N1 O MAIS PRÓXIMO POSSÍVEL DO FURO; N2 JUNTO DO FURO, RESPEITANDO O",
    "   COBRIMENTO; lb = COMPRIMENTO DE ANCORAGEM DE N1.",
    "6. MEDIDAS EM cm.",
)

# --- DT.5b: variante de furo RETANGULAR (hipótese D-1380) --------------------------------------------------------------
# Exemplo em verdadeira grandeza: o furo F8 do V5 do escritório (30 × 15, D-416) na mesma viga 20 × 60. Ele passa do
# limite de 12 × 12 da 13.2.5.1 b) (Emenda 1:2026): o desenho é o arranjo MÍNIMO e a nota 4 manda verificar (21.3),
# que é o caso comum dos furos retangulares de passagem de dutos. Estribos curtos acima (N3) e abaixo (N4) ao longo do
# comprimento L, n = ⌊L/15⌋ + 1 (espaçamento L/n < 15 cm; 3 no F8 do V5, 1 no furo circular), como os estribos dos
# banzos da D-416 (hipótese 2).
L_RET, HF_RET = 30.0, 15.0           # comprimento e altura do furo retangular (F8 do V5)
S_MAX_BANZO = 15.0                   # espaçamento máximo dos estribos curtos acima e abaixo do furo (D-416)
NOME_RET = "DET-REFORCO-FURO-RETANGULAR-VIGA"
DESCRICAO_RET = ("Desenhado no Estructo (DT.5b, D-1380): reforço de furo horizontal retangular em viga, NBR 6118:2023 "
                 "13.2.5.1 (Emenda 1:2026) e 21.3")


def n_estribos_curtos(comprimento: float) -> int:
    """Estribos curtos acima (N3) e abaixo (N4) do furo ao longo do comprimento dele: ⌊L/15⌋ + 1 (D-416, hipótese 2)."""
    return int(comprimento // S_MAX_BANZO) + 1


NOTAS_RET = (
    "NOTAS:",
    "1. FURO HORIZONTAL, NA DIREÇÃO DA LARGURA DA VIGA, DEIXADO COM CAIXA OU TUBO",
    "   FIXADO NA FÔRMA ANTES DA CONCRETAGEM. NÃO FURAR VIGA CONCRETADA SEM",
    "   CONSULTAR O PROJETISTA.",
    "2. DISPENSA DE VERIFICAÇÃO (NBR 6118:2023, ITEM 13.2.5.1, COM A EMENDA 1:2026)",
    "   SÓ QUANDO TODAS AS CONDIÇÕES FOREM ATENDIDAS:",
    "   a) FURO NA ZONA TRACIONADA, A 2h OU MAIS DA FACE DO APOIO;",
    "   b) L E hf ATÉ 12 cm E ATÉ h/3;",
    "   c) 2h OU MAIS ENTRE FACES DE FUROS DO MESMO TRAMO;",
    "   d) COBRIMENTO MANTIDO, SEM CORTAR NENHUMA ARMADURA DA VIGA.",
    "3. a = DISTÂNCIA DO FURO A CADA FACE DA VIGA: 5 cm OU MAIS E 2c OU MAIS",
    "   (c = COBRIMENTO DA FACE).",
    "4. FURO FORA DA NOTA 2 (COMO O DO DESENHO): SÓ COM VERIFICAÇÃO E DETALHE DO",
    "   PROJETISTA (ITEM 21.3); AS BARRAS E ESTRIBOS DESTE DETALHE SÃO O MÍNIMO.",
    "5. ARMADURAS DA VIGA CONFORME O DETALHAMENTO DELA (NÃO REPRESENTADAS).",
    "   N1 O MAIS PRÓXIMO POSSÍVEL DO FURO; N2 JUNTO DO FURO, RESPEITANDO O",
    "   COBRIMENTO; lb = COMPRIMENTO DE ANCORAGEM DE N1.",
    "6. N3 E N4 DISTRIBUÍDOS AO LONGO DE L: n = L/15 + 1, ARREDONDADO PARA BAIXO.",
    "7. L x hf = COMPRIMENTO x ALTURA DO FURO. MEDIDAS EM cm.",
)


@dataclass(frozen=True)
class Variante:
    """O que muda entre o furo circular (DT.5) e o retangular (DT.5b): o resto do desenho é o mesmo."""
    nome: str
    titulo: str
    descricao: str
    notas: tuple
    retangular: bool
    comprimento: float               # medida do furo ao longo da viga (Ø ou L)
    altura: float                    # medida do furo na altura da viga (Ø ou hf)
    rotulo_comp: str                 # texto da cota do comprimento («Ø» ou «L»)
    rotulo_alt: str                  # texto da cota da altura no corte («Ø» ou «hf»)
    furo: str                        # chamada do furo

    @property
    def x_furo(self) -> float:
        """Centro do furo: a borda esquerda a 2h da face do apoio (x = 0)."""
        return 2 * H + self.comprimento / 2

    @property
    def n_curtos(self) -> int:
        return n_estribos_curtos(self.comprimento) if self.retangular else 1

    def xs_curtos(self) -> list:
        """Os N3/N4 na elevação: no meio do furo circular; distribuídos por igual ao longo de L no retangular."""
        if not self.retangular:
            return [self.x_furo]
        x0, n = self.x_furo - self.comprimento / 2, self.n_curtos
        return [x0 + self.comprimento * (i + 0.5) / n for i in range(n)]


CIRCULAR = Variante(NOME, "DET. REFORÇO DE FURO EM VIGA", DESCRICAO, NOTAS, False, D, D, "Ø", "Ø", "FURO Ø")
RETANGULAR = Variante(NOME_RET, "DET. REFORÇO DE FURO RETANGULAR EM VIGA", DESCRICAO_RET, NOTAS_RET, True, L_RET,
                      HF_RET, "L", "hf", "FURO L x hf")
VARIANTES = (CIRCULAR, RETANGULAR)


def _quebra(msp, x: float, y0: float, y1: float, camada: str) -> None:
    """Linha de quebra vertical com o zigue-zague no meio (NBR 8403, linha de interrupção)."""
    ym, a = (y0 + y1) / 2, 0.8 * MM
    msp.add_lwpolyline([(x, y0 - 1.0 * MM), (x, ym - a), (x + a, ym - a / 2), (x - a, ym + a / 2), (x, ym + a),
                        (x, y1 + 1.0 * MM)], dxfattribs={"layer": camada})


def _quebra_h(msp, y: float, x0: float, x1: float, camada: str) -> None:
    xm, a = (x0 + x1) / 2, 0.8 * MM
    msp.add_lwpolyline([(x0 - 1.0 * MM, y), (xm - a, y), (xm - a / 2, y + a), (xm + a / 2, y - a), (xm + a, y),
                        (x1 + 1.0 * MM, y)], dxfattribs={"layer": camada})


def _furo(msp, x0: float, y0: float, x1: float, y1: float, circular: bool) -> None:
    """Contorno do furo com o X (o furo da elevação das vigas, `viga_desenho._furo_x`)."""
    if circular:
        xc, yc, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2
        msp.add_circle((xc, yc), r, dxfattribs={"layer": L_FURO})
        k = 0.7 * r
        msp.add_line((xc - k, yc + k), (xc + k, yc - k), dxfattribs={"layer": L_FURO})
        msp.add_line((xc - k, yc - k), (xc + k, yc + k), dxfattribs={"layer": L_FURO})
        return
    msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": L_FURO})
    msp.add_line((x0, y1), (x1, y0), dxfattribs={"layer": L_FURO})
    msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": L_FURO})


def _texto(msp, texto: str, p, altura_mm: float, camada: str, angulo: float = 0.0) -> None:
    msp.add_text(texto, height=altura_mm * MM, rotation=angulo,
                 dxfattribs={"layer": camada, "insert": p, "style": "STANDARD"})


def _cota(msp, a, b, lado, texto: str, afastamento_mm: float, origem_mm: float = 1.0) -> None:
    """Cota no estilo da planta de fôrmas (`estilos_cota.FORMA`: tique de 1,5 mm, texto de 2 mm a 1 mm da linha),
    em traços na camada das cotas, como as cotas dos típicos do escritório."""
    from estructo.desenho import estilos_cota as ec
    c = ec.em_tracos(a, b, lado, texto, MM, estilo=ec.FORMA, afastamento=afastamento_mm * MM,
                     origem=origem_mm * MM)
    for p, q in c.linhas:
        msp.add_line(p, q, dxfattribs={"layer": L_COTA})
    _texto(msp, c.texto, c.insercao, ec.FORMA.texto_mm, L_COTA, c.angulo)


def _corte_simbolo(msp, x: float, y_ini: float, y_fim: float) -> None:
    """Símbolo do corte (NBR 10067): traço grosso fora da peça, seta para o lado da vista e a letra."""
    msp.add_line((x, y_ini), (x, y_fim), dxfattribs={"layer": L_CORTE})
    y = y_fim
    s = 3.5 * MM
    msp.add_line((x, y), (x + s, y), dxfattribs={"layer": L_CORTE})
    a, m = 2.0 * MM, 0.6 * MM                      # seta cheia para o lado da vista
    msp.add_solid([(x + s, y), (x + s - a, y + m), (x + s - a, y - m)], dxfattribs={"layer": L_CORTE})
    # a letra entra depois da importação (`_letras_do_corte`): perto das linhas da cota, a leitura das chamadas do
    # DXF a tomaria por chamada


_CORTES = ((H + 2.0 * MM, H + 5.0 * MM, True), (-7.5 * MM, -10.5 * MM, False))   # (início, fim, letra em cima)


def _barras_cortadas(v: Variante = CIRCULAR) -> list:
    """As barras N1 no corte, cheias de preto (como as barras em corte dos detalhes de vigas): polígono de 24 lados
    sobre o círculo (pontos em cm do desenho)."""
    from estructo.modelo.elementos import DesenhoPlanta
    saida = []
    for xc, yc in _centros_n1(v):
        pts = [((xc + R_BARRA * math.cos(2 * math.pi * k / 24)) / 100.0,
                (yc + R_BARRA * math.sin(2 * math.pi * k / 24)) / 100.0) for k in range(24)]
        saida.append(DesenhoPlanta(tipo="Hachura", pontos=pts, padrao_hachura="Sólida", opacidade=1.0,
                                   cor="#000000"))
    return saida


def _centros_n1(v: Variante = CIRCULAR) -> list:
    r = v.altura / 2
    e0, e1 = X_CORTE + C, X_CORTE + B - C
    return [(x, y) for y in (Y_FURO + r + AFAST_BARRA, Y_FURO - r - AFAST_BARRA) for x in (e0 + TOQUE, e1 - TOQUE)]


def _letras_do_corte(v: Variante = CIRCULAR) -> list:
    """A letra do corte junto de cada símbolo, acima do de cima e abaixo do de baixo (pontos em cm do desenho)."""
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.desenho.fonte_romans import largura_do_texto
    saida = []
    for _y0, y, cima in _CORTES:
        w = largura_do_texto("A", T_NOME) * MM
        yt = y + 1.5 * MM if cima else y - 1.5 * MM - T_NOME * MM
        saida.append(DesenhoPlanta(tipo="Texto", pontos=[((v.x_furo - w / 2) / 100.0, yt / 100.0)], texto="A",
                                   altura_texto=T_NOME, estilo="planta"))
    return saida


def _croquis(msp, altura: float, v: Variante = CIRCULAR) -> None:
    """Croquis dos estribos curtos N3 e N4 abaixo do corte (como os do Manual, fig. 3.12, e do V5): a forma em
    verdadeira grandeza com o gancho no canto de cima à esquerda, «b-2c» em cima, «a-c» ao lado e a chamada à direita
    (texto solto, como nos croquis dos típicos do escritório)."""
    from estructo.desenho.fonte_romans import largura_do_texto
    w = B - 2 * C
    topo = -30.0
    q = "n" if v.retangular else "1"                # n = ⌊L/15⌋ + 1 (nota 6 do retangular)
    for i, (nome, lado) in enumerate(((f"{q} N3 ø6.3", "ACIMA"), (f"{q} N4 ø6.3", "ABAIXO"))):
        x0 = X_CORTE                               # um embaixo do outro (lado a lado, a importação juntaria
        y0 = topo - altura - i * (altura + 8.0 * MM)  # as palavras de mesma linha de base num texto só)
        topo_i = y0 + altura
        msp.add_lwpolyline([(x0, y0), (x0 + w, y0), (x0 + w, topo_i), (x0, topo_i)], close=True,
                           dxfattribs={"layer": L_FERRO})
        g = 0.8 * MM                                   # gancho a 45° no canto de cima à esquerda
        msp.add_line((x0, topo_i - g), (x0 + g, topo_i - 2 * g), dxfattribs={"layer": L_FERRO})
        msp.add_line((x0 + g, topo_i), (x0 + 2 * g, topo_i - g), dxfattribs={"layer": L_FERRO})
        t = "b-2c"
        _texto(msp, t, (x0 + w / 2 - largura_do_texto(t, T_TEXTO) * MM / 2, topo_i + 1.0 * MM), T_TEXTO, L_COTA)
        t = "a-c"
        _texto(msp, t, (x0 - 1.0 * MM, y0 + altura / 2 - largura_do_texto(t, T_TEXTO) * MM / 2), T_TEXTO, L_COTA,
               90.0)
        _texto(msp, nome, (x0 + w + 2.0 * MM, y0 + altura / 2 + 0.3 * MM), T_TEXTO, L_TEXTO)
        _texto(msp, f"({lado} DO FURO)", (x0 + w + 2.0 * MM, y0 + altura / 2 - T_TEXTO * MM - 0.6 * MM), T_TEXTO,
               L_TEXTO)


def desenhar_dxf(v: Variante = CIRCULAR):
    """O detalhe em DXF (cm, 1:25), nas camadas da planta de fôrmas."""
    import ezdxf
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 5                    # cm
    msp = doc.modelspace()
    # --- ELEVAÇÃO ---------------------------------------------------------------------------------------------------
    yp0, yp1 = -25.0, Y_TOPO
    msp.add_line((-PILAR, yp0), (-PILAR, yp1), dxfattribs={"layer": L_PILAR})
    msp.add_line((0.0, yp0), (0.0, 0.0), dxfattribs={"layer": L_PILAR})
    msp.add_line((0.0, H), (0.0, yp1), dxfattribs={"layer": L_PILAR})
    _quebra_h(msp, yp0, -PILAR, 0.0, L_PILAR)
    _quebra_h(msp, yp1, -PILAR, 0.0, L_PILAR)
    msp.add_line((0.0, 0.0), (FIM_VIGA, 0.0), dxfattribs={"layer": L_VIGA})
    msp.add_line((0.0, H), (FIM_VIGA, H), dxfattribs={"layer": L_VIGA})
    _quebra(msp, FIM_VIGA, 0.0, H, L_VIGA)
    xf0, xf1 = v.x_furo - v.comprimento / 2, v.x_furo + v.comprimento / 2
    yf0, yf1 = Y_FURO - v.altura / 2, Y_FURO + v.altura / 2
    _furo(msp, xf0, yf0, xf1, yf1, not v.retangular)
    # N1: barras de reforço acima e abaixo do furo, lb além de cada borda
    ys_n1 = (yf1 + AFAST_BARRA, yf0 - AFAST_BARRA)
    for y in ys_n1:
        msp.add_line((xf0 - LB, y), (xf1 + LB, y), dxfattribs={"layer": L_FERRO})
    # N2: estribo de suspensão de cada lado, junto do furo; N3/N4: estribos curtos acima e abaixo do furo
    for x in (xf0 - AFAST_ESTRIBO, xf1 + AFAST_ESTRIBO):
        msp.add_line((x, C), (x, H - C), dxfattribs={"layer": L_FERRO})
    y_n3 = (ys_n1[0] - TOQUE, H - C)
    y_n4 = (C, ys_n1[1] + TOQUE)
    for x in v.xs_curtos():
        for y0, y1 in (y_n3, y_n4):
            msp.add_line((x, y0), (x, y1), dxfattribs={"layer": L_FERRO})
    # cotas: 2h até a face do apoio (em cima) e a cadeia lb | Ø | lb das barras N1 (embaixo)
    _cota(msp, (0.0, H), (xf0, H), (0.0, 1.0), "2h (MÍN.)", afastamento_mm=13.0)
    xs = (xf0 - LB, xf0, xf1, xf1 + LB)
    for (a, b), txt in zip(zip(xs, xs[1:]), ("lb", v.rotulo_comp, "lb")):
        _cota(msp, (a, ys_n1[1]), (b, ys_n1[1]), (0.0, -1.0), txt,
              afastamento_mm=(ys_n1[1] - 0.0) / MM + 4.0, origem_mm=(ys_n1[1] - 0.0) / MM + 1.0)
    # corte A-A pelo meio do furo, olhando para a direita
    for y_ini, y_fim, _cima in _CORTES:
        _corte_simbolo(msp, v.x_furo, y_ini, y_fim)
    _texto(msp, "ELEVAÇÃO", (0.0, Y_TOPO + 4.0 * MM), T_NOME, L_TEXTO)
    # --- CORTE A-A --------------------------------------------------------------------------------------------------
    x0, x1 = X_CORTE, X_CORTE + B
    msp.add_line((x0, 0.0), (x1, 0.0), dxfattribs={"layer": L_VIGA})
    msp.add_line((x0, H), (x1, H), dxfattribs={"layer": L_VIGA})
    for x in (x0, x1):                             # faces laterais interrompidas pelo furo (atravessa a largura)
        msp.add_line((x, 0.0), (x, yf0), dxfattribs={"layer": L_VIGA})
        msp.add_line((x, yf1), (x, H), dxfattribs={"layer": L_VIGA})
    _furo(msp, x0, yf0, x1, yf1, False)
    e0, e1 = x0 + C, x1 - C
    for y0, y1 in (y_n3, y_n4):
        msp.add_lwpolyline([(e0, y0), (e1, y0), (e1, y1), (e0, y1)], close=True, dxfattribs={"layer": L_FERRO})
    for x, y in _centros_n1(v):
        msp.add_circle((x, y), R_BARRA, dxfattribs={"layer": L_FERRO_CORTADO})
    # cotas: a | Ø | a e h à esquerda, b embaixo
    ys = (0.0, yf0, yf1, H)
    for (a, b), txt in zip(zip(ys, ys[1:]), ("a", v.rotulo_alt, "a")):
        _cota(msp, (x0, a), (x0, b), (-1.0, 0.0), txt, afastamento_mm=5.0)
    _cota(msp, (x0, 0.0), (x0, H), (-1.0, 0.0), "h", afastamento_mm=10.0)
    _cota(msp, (x0, 0.0), (x1, 0.0), (0.0, -1.0), "b", afastamento_mm=5.0)
    from estructo.desenho.fonte_romans import largura_do_texto
    w = largura_do_texto("CORTE A-A", T_NOME) * MM
    _texto(msp, "CORTE A-A", ((x0 + x1) / 2 - w / 2, Y_TOPO + 4.0 * MM), T_NOME, L_TEXTO)
    _croquis(msp, y_n3[1] - y_n3[0], v)
    # --- título e notas ---------------------------------------------------------------------------------------------
    _texto(msp, v.titulo, (-PILAR, Y_TOPO + 12.0 * MM), T_TITULO, L_TITULO)
    y = -25.0 - 12.0 * MM
    for linha in v.notas:
        _texto(msp, linha, (-PILAR, y), T_TEXTO, L_TEXTO)
        y -= 1.7 * T_TEXTO * MM
    return doc


def _chamadas(v: Variante = CIRCULAR) -> list:
    """As chamadas nativas (pontos em cm do desenho; [ponta, *dobras, quebra], como `chamadas_tipicos`)."""
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.desenho import padrao_tipicos as pt
    r = v.altura / 2
    xf0, xf1 = v.x_furo - v.comprimento / 2, v.x_furo + v.comprimento / 2
    y_sup, y_inf = Y_FURO + r + AFAST_BARRA, Y_FURO - r - AFAST_BARRA
    x_n2 = xf1 + AFAST_ESTRIBO
    e1 = X_CORTE + B - C
    lado = FIM_VIGA + 6.0
    n1 = f"2 N1 ø8 C={v.rotulo_comp}+2lb"
    if v.retangular:                               # no X, a 1/4 do canto de cima à esquerda
        ponta_furo = (xf0 + v.comprimento / 4, Y_FURO + r / 2)
    else:                                          # no círculo, a 135°
        ponta_furo = (v.x_furo - r * math.sqrt(0.5), Y_FURO + r * math.sqrt(0.5))
    itens = (
        # (texto, ponta, dobras, quebra)
        (n1, (xf1 + LB - 6.0, y_sup), [(lado - 8.0, H + 12.0)], (lado, H + 12.0)),
        (n1, (xf1 + LB - 6.0, y_inf), [(lado - 8.0, -12.0)], (lado, -12.0)),
        ("1+1 N2 ESTRIBO DE SUSPENSÃO\n(IGUAL AO DA VIGA)", (x_n2, H - 12.0),
         [(x_n2 + 25.0, H + 30.0)], (lado, H + 30.0)),
        (v.furo, ponta_furo,
         [(xf0 - 18.0, H + 8.0)], (xf0 - 24.0, H + 8.0)),
        ("N3", (e1, H - 12.0), [], (e1 + 14.0, H - 12.0)),
        ("N4", (e1, 12.0), [], (e1 + 14.0, 12.0)),
        ("2+2 N1", (e1 - TOQUE + R_BARRA, Y_FURO + r + AFAST_BARRA), [(e1 + 8.0, Y_FURO + 2.0)], (e1 + 14.0, Y_FURO + 2.0)),
    )
    saida = []
    for texto, ponta, dobras, quebra in itens:
        pts = [ponta, *dobras, quebra]
        saida.append(DesenhoPlanta(tipo="Chamada", pontos=[(x / 100.0, y / 100.0) for x, y in pts], texto=texto,
                                   altura_texto=T_TEXTO, terminacao="Seta aberta", estilo="tag",
                                   alinhamento="esquerda" if "\n" in texto else "",
                                   tamanho_seta=pt.SETA_CHAMADA_TIPICOS_MM))
    return saida


def detalhe(v: Variante = CIRCULAR) -> dt.DetalheTipico:
    """O detalhe típico pronto para a biblioteca: o DXF lido pela mesma importação dos típicos do escritório
    (`importar_dxf_detalhe.importar(..., padrao_forma=True)`), mais as chamadas nativas, afastadas dos textos."""
    from estructo.desenho import importar_dxf_detalhe as imp
    from estructo.desenho import padrao_tipicos as pt
    from estructo.desenho import tipico_parametrico as tp
    from estructo.desenho.chamadas_tipicos import afastar
    det, _rel = imp.importar(desenhar_dxf(v), v.nome, CATEGORIA, escala=ESCALA, unidade="cm", no_canto=False,
                             padrao_forma=True, chamadas=False)
    nivel_letra = pt.CAMADAS_FORMA[L_TIT_CORTE]
    nivel_barra = int(L_FERRO_CORTADO)
    for obj, nivel in [*((c, pt.NIVEL_TEXTO) for c in _chamadas(v)), *((t, nivel_letra) for t in _letras_do_corte(v)),
                       *((b, nivel_barra) for b in _barras_cortadas(v))]:
        det.anotacoes.append(obj)
        det.nivel_objetos.append(nivel)
    usados = {n for n, _ in det.niveis}
    det.niveis = sorted([*det.niveis, *([n, pt.nome_do_nivel(n)] for n in {pt.NIVEL_TEXTO, nivel_letra} - usados)])
    xs = [x for p in det.primitivas for x, _y in p.pontos]
    ys = [y for p in det.primitivas for _x, y in p.pontos]
    tp.transladar(det, -min(xs), -min(ys))
    afastar(det)
    det.descricao = v.descricao
    erros = dt.validar_detalhe(det)
    if erros:
        raise ValueError("; ".join(erros))
    return det
