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


# --- DT.5c: o típico preenchido com os dados da viga e do furo lançado (hipótese D-1381) ----------------------------
# O mesmo desenho do típico aprovado (DT.5/DT.5b), em verdadeira grandeza da viga: b, h, c, o furo (Ø ou L × hf) na
# altura em que foi lançado, ℓb e as bitolas das peças do reforço calculadas pela armação da viga (`armacao.FuroArmado`,
# V.6c4b2/D-416) sem a numeração das posições (cartão de 08/12/2026: furos iguais de vigas diferentes num típico só), e
# as cotas com os números no lugar das letras. A distância do furo à face do apoio entra em verdadeira grandeza até 3h;
# além disso o desenho para em 2h e só o número da cota diz a distância (fora de escala, como nos típicos). Sem `viga` (o padrão) é o típico genérico, idêntico ao aprovado.


@dataclass(frozen=True)
class Pecas:
    """Uma posição do reforço no típico preenchido: marca (vazia desde o cartão de 08/12/2026), quantidade, bitola (mm), comprimento (cm) e,
    nos estribos, as medidas externas da forma (cm) e os ramos."""
    marca: str
    qtd: int
    phi: float
    comprimento: int = 0
    b: float = 0.0
    h: float = 0.0
    ramos: int = 2


@dataclass(frozen=True)
class Medidas:
    """Tudo o que o desenho do típico usa. O padrão é o típico genérico do aprovado (letras nas cotas e nas chamadas);
    com `viga` preenchida é o detalhe do furo daquela viga (números)."""
    v: Variante = CIRCULAR
    b: float = B
    h: float = H
    c: float = C
    topo: float | None = None            # cm, do topo da viga ao topo do furo; None = furo no meio da altura
    dist_apoio: float | None = None      # cm, da face do apoio à borda do furo; None = «2h (MÍN.)»
    apoio: str = ""                      # nome do apoio da cota (pilar), no preenchido
    lb_sup: float = LB
    lb_inf: float = LB
    n1_sup: Pecas | None = None
    n1_inf: Pecas | None = None
    n2: Pecas | None = None              # estribo de suspensão (qtd = total, dos dois lados)
    faixa: float = 0.0                   # cm, faixa dos estribos de suspensão de cada lado do furo
    n3: Pecas | None = None              # estribos curtos acima do furo
    n4: Pecas | None = None              # abaixo
    viga: str = ""
    furo: str = ""
    dispensa: bool | None = None         # 13.2.5.1: dispensa a verificação da seção com o furo
    iguais: tuple = ()                   # outros furos iguais no mesmo detalhe: ((viga, furo), ...)

    # --- geometria -----------------------------------------------------------------------------------------------
    @property
    def preenchido(self) -> bool:
        return bool(self.viga)

    @property
    def y_furo(self) -> float:
        return self.h / 2 if self.topo is None else self.h - self.topo - self.v.altura / 2

    @property
    def borda_desenho(self) -> float:
        """x da borda esquerda do furo no desenho (face do apoio em x = 0)."""
        if self.dist_apoio is None or self.dist_apoio > 3 * self.h + 1e-9:
            return 2 * self.h
        return max(self.dist_apoio, 0.0)

    @property
    def x_furo(self) -> float:
        return self.borda_desenho + self.v.comprimento / 2

    @property
    def fim_viga(self) -> float:
        return max(FIM_VIGA, self.x_furo + self.v.comprimento / 2 + max(self.lb_sup, self.lb_inf) + 25.0)

    @property
    def x_corte(self) -> float:
        return self.fim_viga + (X_CORTE - FIM_VIGA)

    @property
    def y_topo(self) -> float:
        return self.h + (Y_TOPO - H) + (10.0 * MM if self.cadeia_sup else 0.0)

    def xs_curtos(self, papel: str) -> list:
        """N3/N4 na elevação: no genérico, os da variante; no preenchido, n = a quantidade da peça, a L/n, o 1º a meio
        passo (como os estribos dos banzos na elevação da viga)."""
        if not self.preenchido:
            x0 = self.x_furo - self.v.comprimento / 2
            return [x0 + x - self.v.x_furo + self.v.comprimento / 2 for x in self.v.xs_curtos()]
        p = self.n3 if papel == "sup" else self.n4
        if p is None:
            return []
        x0, n = self.x_furo - self.v.comprimento / 2, p.qtd
        return [x0 + self.v.comprimento * (i + 0.5) / n for i in range(n)]

    def xs_suspensao(self) -> list:
        """Distâncias dos estribos de suspensão à borda do furo: no genérico 1 a 2 cm; no preenchido a regra do detalhe
        da viga (`viga_desenho._xs_suspensao`, V5: o 1º a 2 cm, os outros a cada 5 cm sem passar da faixa)."""
        if not self.preenchido:
            return [AFAST_ESTRIBO]
        if self.n2 is None:
            return []
        n = max(1, self.n2.qtd // 2 // max(1, self.n2.ramos // 2))
        passo = min(5.0, max(0.0, self.faixa - 2.0) / max(1, n - 1)) if n > 1 else 0.0
        return [AFAST_ESTRIBO + i * passo for i in range(n)]

    @property
    def cadeia_sup(self) -> bool:
        """ℓb diferente em cima (má aderência, 9.3.1): a cadeia da barra de cima também, acima da face de cima."""
        return (self.preenchido and self.n1_sup is not None and self.n1_inf is not None
                and abs(self.lb_sup - self.lb_inf) > 1e-6)

    def n_corte(self, papel: str) -> int:
        p = self.n1_sup if papel == "sup" else self.n1_inf
        return 2 if not self.preenchido else (p.qtd if p is not None else 0)

    # --- textos --------------------------------------------------------------------------------------------------
    def titulo(self) -> str:
        if not self.preenchido:
            return self.v.titulo
        nomes = " = ".join(f"{v} {f}" for v, f in ((self.viga, self.furo), *self.iguais))
        return f"DET. REFORÇO DE FURO {nomes} ({_cm(self.b)}/{_cm(self.h)})"

    def rotulo_comp(self) -> str:
        if not self.preenchido:
            return self.v.rotulo_comp
        return ("Ø" if not self.v.retangular else "") + _cm(self.v.comprimento)

    def rotulo_alt(self) -> str:
        if not self.preenchido:
            return self.v.rotulo_alt
        return ("Ø" if not self.v.retangular else "") + _cm(self.v.altura)

    def rotulo_furo(self) -> str:
        if not self.preenchido:
            return self.v.furo
        if self.v.retangular:
            return f"FURO {self.furo} {_cm(self.v.comprimento)} x {_cm(self.v.altura)}"
        return f"FURO {self.furo} Ø{_cm(self.v.comprimento)}"

    def rotulo_dist(self) -> str:
        if not self.preenchido or self.dist_apoio is None:
            return "2h (MÍN.)"
        return _cm1(self.dist_apoio) + (" (MÍN.)" if self.iguais else "")

    def chamada_n1(self, papel: str) -> str | None:
        if not self.preenchido:
            return f"2 N1 ø8 C={self.v.rotulo_comp}+2lb"
        p = self.n1_sup if papel == "sup" else self.n1_inf
        return None if p is None else f"{p.qtd} ø{_bit(p.phi)} C={p.comprimento}"

    def chamada_n2(self) -> str | None:
        if not self.preenchido:
            return "1+1 N2 ESTRIBO DE SUSPENSÃO\n(IGUAL AO DA VIGA)"
        p = self.n2
        if p is None:
            return None
        lado = p.qtd // 2
        q = f"2x{lado // 2}+2x{lado // 2}" if p.ramos > 2 else f"{lado}+{lado}"
        return f"{q} ø{_bit(p.phi)} C={p.comprimento}\n(ESTRIBO DE SUSPENSÃO)"

    def chamada_n1_corte(self) -> str | None:
        if not self.preenchido:
            return "2+2 N1"
        s, i = self.n1_sup, self.n1_inf
        if s is None and i is None:
            return None
        if s is None or i is None:
            p = s or i
            return f"{p.qtd} ø{_bit(p.phi)}"
        if abs(s.phi - i.phi) < 1e-9:
            return f"{s.qtd}+{i.qtd} ø{_bit(s.phi)}"
        return f"{s.qtd} ø{_bit(s.phi)} + {i.qtd} ø{_bit(i.phi)}"

    def notas(self) -> tuple:
        if not self.preenchido:
            return self.v.notas
        if self.dispensa is None:
            verif = "4. VERIFICAÇÃO DO FURO (ITEM 13.2.5.1) CONFORME A MEMÓRIA DE CÁLCULO DA VIGA."
            verif2 = ()
        elif self.dispensa:
            verif = ("4. O FURO ATENDE ÀS CONDIÇÕES DE DISPENSA DO ITEM 13.2.5.1 (NBR 6118:2023, COM A EMENDA "
                     "1:2026):")
            verif2 = ("   REFORÇO CONSTRUTIVO.",)
        else:
            verif = ("4. O FURO NÃO ATENDE ÀS CONDIÇÕES DE DISPENSA DO ITEM 13.2.5.1 (NBR 6118:2023, COM A EMENDA "
                     "1:2026):")
            verif2 = ("   REFORÇO CALCULADO PELO MODELO DE DOIS BANZOS (ITEM 21.3), VER A MEMÓRIA DE CÁLCULO.",)
        return (
            "NOTAS:",
            self.v.notas[1],
            self.v.notas[2],
            self.v.notas[3],
            "2. NUMERAÇÃO DAS POSIÇÕES NO Det. DO FURO DA PRANCHA DE CADA VIGA; ARMADURAS DA",
            "   VIGA CONFORME O DETALHAMENTO DELA (NÃO REPRESENTADAS).",
            "3. ANCORAGEM DAS BARRAS ACIMA E ABAIXO DO FURO ALÉM DE CADA BORDA (ITEM 9.4.2.5).",
            verif, *verif2,
            "5. MEDIDAS EM cm.",
        )


def _cm(v: float) -> str:
    """cm inteiros, para cima (como as cotas do detalhe da viga, `viga_desenho._cm`)."""
    return f"{math.ceil(v - 1e-6):d}" if abs(v - round(v)) > 1e-6 else f"{round(v):d}"


def _cm1(v: float) -> str:
    """Distância ao apoio com uma casa, como a do Det. Fk («286.6»); inteira sem a casa."""
    return f"{round(v):d}" if abs(v - round(v)) < 0.05 else f"{v:.1f}"


def _bit(phi_mm: float) -> str:
    from estructo.desenho.ferros import texto_bitola
    return texto_bitola(phi_mm)


GENERICO = {v.nome: Medidas(v) for v in VARIANTES}


def _m(v: Variante, m: Medidas | None) -> Medidas:
    return m if m is not None else GENERICO.get(v.nome) or Medidas(v)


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


FOLGA_TEXTO_MM = 1.0           # texto de cota até o tique (a folga do teste de sobreposição dos típicos é 0,8 mm)


def _cota(msp, a, b, lado, texto: str, afastamento_mm: float, origem_mm: float = 1.0, fora: str = "b",
          omitir_curta: bool = False, empurrar: bool = False) -> None:
    """Cota no estilo da planta de fôrmas (`estilos_cota.FORMA`: tique de 1,5 mm, texto de 2 mm a 1 mm da linha),
    em traços na camada das cotas, como as cotas dos típicos do escritório. DT.5c (o preenchido, com números): o texto
    que não cabe entre os tiques vai para além da ponta `fora`; no meio de uma cadeia (`omitir_curta`), sai (a medida
    já está na chamada do furo)."""
    from estructo.desenho import estilos_cota as ec
    c = ec.em_tracos(a, b, lado, texto, MM, estilo=ec.FORMA, afastamento=afastamento_mm * MM,
                     origem=origem_mm * MM, fora=fora)
    for p, q in c.linhas:
        msp.add_line(p, q, dxfattribs={"layer": L_COTA})
    ins, curta = c.insercao, c.fora
    L = math.dist(a, b)
    if omitir_curta and not curta and c.largura + 2 * FOLGA_TEXTO_MM * MM > L:
        curta = True              # cabe pelo estilo, mas encosta nos tiques (a folga dos típicos, DT.2d)
    elif empurrar and not c.fora and c.largura + 2 * FOLGA_TEXTO_MM * MM > L:
        # DT.5c: o número que encosta nos tiques vai para além da ponta `fora`, como a cota curta do estilo
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        k = (L / 2 + ec.FORMA.alem_mm * MM + (ec.FORMA.afastamento_texto_mm + FOLGA_TEXTO_MM) * MM
             + c.largura / 2) * (
            -1.0 if fora == "a" else 1.0)
        ins = (ins[0] + ux * k, ins[1] + uy * k)
    if not (omitir_curta and curta):
        _texto(msp, c.texto, ins, ec.FORMA.texto_mm, L_COTA, c.angulo)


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


def _cortes(m: Medidas) -> tuple:
    """(início, fim, letra em cima) dos dois símbolos do corte A-A."""
    cima = (15.5, 18.5) if m.cadeia_sup else (2.0, 5.0)      # acima da cadeia de cima e da cota ao apoio
    return ((m.h + cima[0] * MM, m.h + cima[1] * MM, True), (-7.5 * MM, -10.5 * MM, False))


_CORTES = _cortes(Medidas())


def _barras_cortadas(v: Variante = CIRCULAR, m: Medidas | None = None) -> list:
    """As barras N1 no corte, cheias de preto (como as barras em corte dos detalhes de vigas): polígono de 24 lados
    sobre o círculo (pontos em cm do desenho)."""
    from estructo.modelo.elementos import DesenhoPlanta
    saida = []
    for xc, yc in _centros_n1(v, m):
        pts = [((xc + R_BARRA * math.cos(2 * math.pi * k / 24)) / 100.0,
                (yc + R_BARRA * math.sin(2 * math.pi * k / 24)) / 100.0) for k in range(24)]
        saida.append(DesenhoPlanta(tipo="Hachura", pontos=pts, padrao_hachura="Sólida", opacidade=1.0,
                                   cor="#000000"))
    return saida


def _xs_na_camada(e0: float, e1: float, n: int) -> list:
    """n barras na largura útil, a 1ª e a última tangentes aos ramos do estribo, as outras por igual."""
    if n <= 0:
        return []
    a, b = e0 + TOQUE, e1 - TOQUE
    if n == 1:
        return [(a + b) / 2]
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def _centros_n1(v: Variante = CIRCULAR, m: Medidas | None = None) -> list:
    m = _m(v, m)
    r = m.v.altura / 2
    e0, e1 = m.x_corte + m.c, m.x_corte + m.b - m.c
    saida = []
    for papel, y in (("sup", m.y_furo + r + AFAST_BARRA), ("inf", m.y_furo - r - AFAST_BARRA)):
        saida += [(x, y) for x in _xs_na_camada(e0, e1, m.n_corte(papel))]
    return saida


def _letras_do_corte(v: Variante = CIRCULAR, m: Medidas | None = None) -> list:
    """A letra do corte junto de cada símbolo, acima do de cima e abaixo do de baixo (pontos em cm do desenho)."""
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.desenho.fonte_romans import largura_do_texto
    m = _m(v, m)
    saida = []
    for _y0, y, cima in _cortes(m):
        w = largura_do_texto("A", T_NOME) * MM
        yt = y + 1.5 * MM if cima else y - 1.5 * MM - T_NOME * MM
        # DT.5c: no preenchido, à direita do traço do corte (o furo estreito põe a chamada da cota ao apoio, na borda
        # esquerda dele, a menos de meia letra do traço)
        xt = m.x_furo + 0.5 * MM if m.preenchido else m.x_furo - w / 2
        saida.append(DesenhoPlanta(tipo="Texto", pontos=[(xt / 100.0, yt / 100.0)], texto="A",
                                   altura_texto=T_NOME, estilo="planta"))
    return saida


def _croquis(msp, altura: float, v: Variante = CIRCULAR, m: Medidas | None = None) -> None:
    """Croquis dos estribos curtos N3 e N4 abaixo do corte (como os do Manual, fig. 3.12, e do V5): a forma em
    verdadeira grandeza com o gancho no canto de cima à esquerda, «b-2c» em cima, «a-c» ao lado e a chamada à direita
    (texto solto, como nos croquis dos típicos do escritório). No preenchido, as medidas e a chamada da peça da viga."""
    from estructo.desenho.fonte_romans import largura_do_texto
    m = _m(v, m)
    topo = -30.0
    q = "n" if m.v.retangular else "1"                # n = ⌊L/15⌋ + 1 (nota 6 do retangular)
    if m.preenchido:
        itens = [(p, lado) for p, lado in ((m.n3, "ACIMA"), (m.n4, "ABAIXO")) if p is not None]
        formas = [(f"{p.qtd} ø{_bit(p.phi)} C={p.comprimento}", lado, p.b, p.h, _cm(p.b), _cm(p.h))
                  for p, lado in itens]
    else:
        w0 = m.b - 2 * m.c
        formas = [(f"{q} N3 ø6.3", "ACIMA", w0, altura, "b-2c", "a-c"),
                  (f"{q} N4 ø6.3", "ABAIXO", w0, altura, "b-2c", "a-c")]
    y_cima = topo
    for nome, lado, w, alt, tw, th in formas:
        x0 = m.x_corte                             # um embaixo do outro (lado a lado, a importação juntaria
        y0 = y_cima - alt                          # as palavras de mesma linha de base num texto só)
        topo_i = y0 + alt
        msp.add_lwpolyline([(x0, y0), (x0 + w, y0), (x0 + w, topo_i), (x0, topo_i)], close=True,
                           dxfattribs={"layer": L_FERRO})
        g = 0.8 * MM                                   # gancho a 45° no canto de cima à esquerda
        msp.add_line((x0, topo_i - g), (x0 + g, topo_i - 2 * g), dxfattribs={"layer": L_FERRO})
        msp.add_line((x0 + g, topo_i), (x0 + 2 * g, topo_i - g), dxfattribs={"layer": L_FERRO})
        _texto(msp, tw, (x0 + w / 2 - largura_do_texto(tw, T_TEXTO) * MM / 2, topo_i + 1.0 * MM), T_TEXTO, L_COTA)
        _texto(msp, th, (x0 - 1.0 * MM, y0 + alt / 2 - largura_do_texto(th, T_TEXTO) * MM / 2), T_TEXTO, L_COTA,
               90.0)
        _texto(msp, nome, (x0 + w + 2.0 * MM, y0 + alt / 2 + 0.3 * MM), T_TEXTO, L_TEXTO)
        _texto(msp, f"({lado} DO FURO)", (x0 + w + 2.0 * MM, y0 + alt / 2 - T_TEXTO * MM - 0.6 * MM), T_TEXTO,
               L_TEXTO)
        y_cima = y0 - 8.0 * MM


def desenhar_dxf(v: Variante = CIRCULAR, m: Medidas | None = None):
    """O detalhe em DXF (cm, 1:25), nas camadas da planta de fôrmas."""
    import ezdxf
    m = _m(v, m)
    v = m.v
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 5                    # cm
    msp = doc.modelspace()
    h, c, fim = m.h, m.c, m.fim_viga
    # --- ELEVAÇÃO ---------------------------------------------------------------------------------------------------
    yp0, yp1 = -25.0, m.y_topo
    msp.add_line((-PILAR, yp0), (-PILAR, yp1), dxfattribs={"layer": L_PILAR})
    msp.add_line((0.0, yp0), (0.0, 0.0), dxfattribs={"layer": L_PILAR})
    msp.add_line((0.0, h), (0.0, yp1), dxfattribs={"layer": L_PILAR})
    _quebra_h(msp, yp0, -PILAR, 0.0, L_PILAR)
    _quebra_h(msp, yp1, -PILAR, 0.0, L_PILAR)
    msp.add_line((0.0, 0.0), (fim, 0.0), dxfattribs={"layer": L_VIGA})
    msp.add_line((0.0, h), (fim, h), dxfattribs={"layer": L_VIGA})
    _quebra(msp, fim, 0.0, h, L_VIGA)
    xf0, xf1 = m.x_furo - v.comprimento / 2, m.x_furo + v.comprimento / 2
    yf0, yf1 = m.y_furo - v.altura / 2, m.y_furo + v.altura / 2
    _furo(msp, xf0, yf0, xf1, yf1, not v.retangular)
    # N1: barras de reforço acima e abaixo do furo, lb além de cada borda
    ys_n1 = (yf1 + AFAST_BARRA, yf0 - AFAST_BARRA)
    tem_n1 = (not m.preenchido or m.n1_sup is not None, not m.preenchido or m.n1_inf is not None)
    for y, lb, tem in zip(ys_n1, (m.lb_sup, m.lb_inf), tem_n1):
        if tem:
            msp.add_line((xf0 - lb, y), (xf1 + lb, y), dxfattribs={"layer": L_FERRO})
    # N2: estribos de suspensão de cada lado, junto do furo; N3/N4: estribos curtos acima e abaixo do furo
    for dx in m.xs_suspensao():
        for x in (xf0 - dx, xf1 + dx):
            msp.add_line((x, c), (x, h - c), dxfattribs={"layer": L_FERRO})
    y_n3 = (ys_n1[0] - TOQUE, h - c)
    y_n4 = (c, ys_n1[1] + TOQUE)
    pares = ([(x, y) for x in m.xs_curtos("sup") for y in (y_n3, y_n4)] if not m.preenchido else
             [(x, y) for papel, y in (("sup", y_n3), ("inf", y_n4)) for x in m.xs_curtos(papel)])
    for x, (y0, y1) in pares:
        msp.add_line((x, y0), (x, y1), dxfattribs={"layer": L_FERRO})
    # cotas: até a face do apoio (em cima) e a cadeia lb | Ø | lb das barras N1 (embaixo)
    _cota(msp, (0.0, h), (xf0, h), (0.0, 1.0), m.rotulo_dist(), afastamento_mm=13.0)
    lb_cadeia = m.lb_inf if tem_n1[1] else m.lb_sup
    xs = (xf0 - lb_cadeia, xf0, xf1, xf1 + lb_cadeia)
    rotulo_lb = "lb" if not m.preenchido else _cm(lb_cadeia)
    for k, ((a, b), txt) in enumerate(zip(zip(xs, xs[1:]), (rotulo_lb, m.rotulo_comp(), rotulo_lb))):
        _cota(msp, (a, ys_n1[1]), (b, ys_n1[1]), (0.0, -1.0), txt,
              afastamento_mm=(ys_n1[1] - 0.0) / MM + 4.0, origem_mm=(ys_n1[1] - 0.0) / MM + 1.0,
              fora="a" if k == 0 else "b", omitir_curta=m.preenchido and k == 1, empurrar=m.preenchido)
    if m.cadeia_sup:
        xs = (xf0 - m.lb_sup, xf0, xf1, xf1 + m.lb_sup)
        for k, ((a, b), txt) in enumerate(zip(zip(xs, xs[1:]), (_cm(m.lb_sup), m.rotulo_comp(), _cm(m.lb_sup)))):
            _cota(msp, (a, ys_n1[0]), (b, ys_n1[0]), (0.0, 1.0), txt,
                  afastamento_mm=(h - ys_n1[0]) / MM + 5.0, origem_mm=(h - ys_n1[0]) / MM + 1.0,
                  fora="a" if k == 0 else "b", omitir_curta=k == 1, empurrar=True)
    # corte A-A pelo meio do furo, olhando para a direita
    for y_ini, y_fim, _cima in _cortes(m):
        _corte_simbolo(msp, m.x_furo, y_ini, y_fim)
    _texto(msp, "ELEVAÇÃO", (0.0, m.y_topo + 4.0 * MM), T_NOME, L_TEXTO)
    if m.preenchido and m.apoio:
        _texto(msp, m.apoio, (-PILAR, -25.0 - 2.0 * MM - T_NOME * MM), T_NOME, L_TEXTO)
    # --- CORTE A-A --------------------------------------------------------------------------------------------------
    x0, x1 = m.x_corte, m.x_corte + m.b
    msp.add_line((x0, 0.0), (x1, 0.0), dxfattribs={"layer": L_VIGA})
    msp.add_line((x0, h), (x1, h), dxfattribs={"layer": L_VIGA})
    for x in (x0, x1):                             # faces laterais interrompidas pelo furo (atravessa a largura)
        msp.add_line((x, 0.0), (x, yf0), dxfattribs={"layer": L_VIGA})
        msp.add_line((x, yf1), (x, h), dxfattribs={"layer": L_VIGA})
    _furo(msp, x0, yf0, x1, yf1, False)
    e0, e1 = x0 + c, x1 - c
    for papel, (y0, y1) in (("sup", y_n3), ("inf", y_n4)):
        if not m.preenchido or (m.n3 if papel == "sup" else m.n4) is not None:
            msp.add_lwpolyline([(e0, y0), (e1, y0), (e1, y1), (e0, y1)], close=True, dxfattribs={"layer": L_FERRO})
    for x, y in _centros_n1(v, m):
        msp.add_circle((x, y), R_BARRA, dxfattribs={"layer": L_FERRO_CORTADO})
    # cotas: a | Ø | a e h à esquerda, b embaixo
    ys = (0.0, yf0, yf1, h)
    rot = ("a", m.rotulo_alt(), "a") if not m.preenchido else (_cm1(yf0), m.rotulo_alt(), _cm1(h - yf1))
    for k, ((a, b), txt) in enumerate(zip(zip(ys, ys[1:]), rot)):
        _cota(msp, (x0, a), (x0, b), (-1.0, 0.0), txt, afastamento_mm=5.0, fora="a" if k == 0 else "b",
              omitir_curta=m.preenchido and k == 1, empurrar=m.preenchido)
    _cota(msp, (x0, 0.0), (x0, h), (-1.0, 0.0), "h" if not m.preenchido else _cm(h), afastamento_mm=10.0)
    _cota(msp, (x0, 0.0), (x1, 0.0), (0.0, -1.0), "b" if not m.preenchido else _cm(m.b), afastamento_mm=5.0)
    from estructo.desenho.fonte_romans import largura_do_texto
    w = largura_do_texto("CORTE A-A", T_NOME) * MM
    _texto(msp, "CORTE A-A", ((x0 + x1) / 2 - w / 2, m.y_topo + 4.0 * MM), T_NOME, L_TEXTO)
    _croquis(msp, y_n3[1] - y_n3[0], v, m)
    # --- título e notas ---------------------------------------------------------------------------------------------
    _texto(msp, m.titulo(), (-PILAR, m.y_topo + 12.0 * MM), T_TITULO, L_TITULO)
    y = -25.0 - 12.0 * MM
    for linha in m.notas():
        _texto(msp, linha, (-PILAR, y), T_TEXTO, L_TEXTO)
        y -= 1.7 * T_TEXTO * MM
    return doc


def _chamadas(v: Variante = CIRCULAR, m: Medidas | None = None) -> list:
    """As chamadas nativas (pontos em cm do desenho; [ponta, *dobras, quebra], como `chamadas_tipicos`)."""
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo.desenho import padrao_tipicos as pt
    m = _m(v, m)
    v = m.v
    h = m.h
    r = v.altura / 2
    xf0, xf1 = m.x_furo - v.comprimento / 2, m.x_furo + v.comprimento / 2
    y_sup, y_inf = m.y_furo + r + AFAST_BARRA, m.y_furo - r - AFAST_BARRA
    sus = m.xs_suspensao()
    x_n2 = xf1 + (sus[0] if sus else AFAST_ESTRIBO)
    e1 = m.x_corte + m.b - m.c
    lado = m.fim_viga + 6.0
    # a chamada do furo sai para cima à esquerda; com a cadeia de cima (ℓb diferente), para baixo, sob a de baixo
    sob = -1.0 if m.cadeia_sup else 1.0
    y_cf = -8.0 * MM if m.cadeia_sup else h + 8.0
    if v.retangular:                               # no X, a 1/4 do canto de cima (ou de baixo) à esquerda
        ponta_furo = (xf0 + v.comprimento / 4, m.y_furo + sob * r / 2)
    else:                                          # no círculo, a 135° (ou 225°)
        ponta_furo = (m.x_furo - r * math.sqrt(0.5), m.y_furo + sob * r * math.sqrt(0.5))
    itens = (
        # (texto, ponta, dobras, quebra)
        (m.chamada_n1("sup"), (xf1 + m.lb_sup - 6.0, y_sup), [(lado - 8.0, h + 12.0)], (lado, h + 12.0)),
        (m.chamada_n1("inf"), (xf1 + m.lb_inf - 6.0, y_inf), [(lado - 8.0, -12.0)], (lado, -12.0)),
        (m.chamada_n2() if sus else None, (x_n2, h - 12.0),
         [(x_n2 + 25.0, h + 30.0)], (lado, h + 30.0)),
        (m.rotulo_furo(), ponta_furo,
         [(xf0 - 18.0, y_cf)], (xf0 - 24.0, y_cf)),
        ("N3" if not m.preenchido else (f"ESTRIBO ø{_bit(m.n3.phi)}" if m.n3 else None), (e1, h - 12.0), [],
         (e1 + 14.0, h - 12.0)),
        ("N4" if not m.preenchido else (f"ESTRIBO ø{_bit(m.n4.phi)}" if m.n4 else None), (e1, 12.0), [],
         (e1 + 14.0, 12.0)),
        (m.chamada_n1_corte(), (e1 - TOQUE + R_BARRA, m.y_furo + r + AFAST_BARRA), [(e1 + 8.0, m.y_furo + 2.0)],
         (e1 + 14.0, m.y_furo + 2.0)),
    )
    saida = []
    for texto, ponta, dobras, quebra in itens:
        if not texto:
            continue
        pts = [ponta, *dobras, quebra]
        saida.append(DesenhoPlanta(tipo="Chamada", pontos=[(x / 100.0, y / 100.0) for x, y in pts], texto=texto,
                                   altura_texto=T_TEXTO, terminacao="Seta aberta", estilo="tag",
                                   alinhamento="esquerda" if "\n" in texto else "",
                                   tamanho_seta=pt.SETA_CHAMADA_TIPICOS_MM))
    return saida


def detalhe(v: Variante = CIRCULAR, m: Medidas | None = None) -> dt.DetalheTipico:
    """O detalhe típico pronto para a biblioteca: o DXF lido pela mesma importação dos típicos do escritório
    (`importar_dxf_detalhe.importar(..., padrao_forma=True)`), mais as chamadas nativas, afastadas dos textos. Com
    `m` preenchido (DT.5c), o detalhe do furo daquela viga."""
    from estructo.desenho import importar_dxf_detalhe as imp
    from estructo.desenho import padrao_tipicos as pt
    from estructo.desenho import tipico_parametrico as tp
    from estructo.desenho.chamadas_tipicos import afastar
    m = _m(v, m)
    v = m.v
    nome = v.nome if not m.preenchido else f"{v.nome} {m.viga} {m.furo}"
    det, _rel = imp.importar(desenhar_dxf(v, m), nome, CATEGORIA, escala=ESCALA, unidade="cm", no_canto=False,
                             padrao_forma=True, chamadas=False, juntar=not m.preenchido)
    nivel_letra = pt.CAMADAS_FORMA[L_TIT_CORTE]
    nivel_barra = int(L_FERRO_CORTADO)
    for obj, nivel in [*((c, pt.NIVEL_TEXTO) for c in _chamadas(v, m)),
                       *((t, nivel_letra) for t in _letras_do_corte(v, m)),
                       *((b, nivel_barra) for b in _barras_cortadas(v, m))]:
        det.anotacoes.append(obj)
        det.nivel_objetos.append(nivel)
    usados = {n for n, _ in det.niveis}
    det.niveis = sorted([*det.niveis, *([n, pt.nome_do_nivel(n)] for n in {pt.NIVEL_TEXTO, nivel_letra} - usados)])
    xs = [x for p in det.primitivas for x, _y in p.pontos]
    ys = [y for p in det.primitivas for _x, y in p.pontos]
    tp.transladar(det, -min(xs), -min(ys))
    afastar(det)
    det.descricao = v.descricao if not m.preenchido else (
        f"Típico de furo preenchido pela viga {m.viga}, furo {m.furo} (DT.5c, D-1381)")
    erros = dt.validar_detalhe(det)
    if erros:
        raise ValueError("; ".join(erros))
    return det


def distancia_ao_apoio(apoios, s: float, largura_cm: float) -> tuple[float | None, str]:
    """(cm, nome) da face do pilar até a borda esquerda do furo, como o Det. Fk da prancha da viga
    (`viga_desenho.detalhe_furo`, V5 do escritório: «P27 286.6»): o pilar à esquerda mais próximo (face de saída); sem
    pilar à esquerda, o mais próximo à direita (face de entrada até a borda direita). Sem pilar: (None, «»)."""
    pilares = [ap for ap in apoios if str(getattr(ap, "tipo", "")).lower() == "pilar"]
    if not pilares:
        return None, ""
    esq, dir_ = s - largura_cm / 200.0, s + largura_cm / 200.0
    antes = [ap for ap in pilares if ap.s1 <= esq + 1e-9]
    if antes:
        ap = max(antes, key=lambda q: q.s1)
        return (esq - ap.s1) * 100.0, ap.nome
    depois = [ap for ap in pilares if ap.s0 >= dir_ - 1e-9]
    if not depois:
        return None, ""
    ap = min(depois, key=lambda q: q.s0)
    return (ap.s0 - dir_) * 100.0, ap.nome


def medidas_do_furo(res, arm, fa) -> Medidas:
    """As medidas do típico para o furo `fa` (`armacao.FuroArmado`) da viga dimensionada `res` (`ResultadoViga`) e
    armada `arm` (`ArmacaoViga`): b e h da seção no furo, o cobrimento, o furo como lançado (Ø ou L × hf e a altura),
    a face de apoio mais próxima, ℓb e as peças do reforço sem a numeração (cartão de 08/12/2026). Sem Qt."""
    ent = res.entrada
    bw, h = (x * 100.0 for x in ent.secao(fa.s))
    c = res.parametros.cobrimento * 100.0
    v = RETANGULAR if not fa.circular else CIRCULAR
    v = Variante(v.nome, v.titulo, v.descricao, v.notas, v.retangular, fa.largura,
                 fa.largura if fa.circular else fa.altura, v.rotulo_comp, v.rotulo_alt, v.furo)

    def pecas(p) -> Pecas | None:
        if p is None:
            return None
        # cartão do Eng. Rodrigo (08/12/2026): furos iguais de vigas diferentes num típico só, SEM o número da
        # posição (cada viga remete ao Det. Fk dela, com a numeração dela)
        return Pecas("", p.qtd, p.phi, p.comprimento, p.b, p.h, getattr(p, "ramos", 2))
    sup, inf = fa.peca("sup", "barra"), fa.peca("inf", "barra")
    dist, apoio = distancia_ao_apoio(ent.apoios, fa.s, fa.largura)
    verif = next((x for x in getattr(res, "furos", ()) or () if x.furo.nome == fa.nome), None)
    return Medidas(v=v, b=bw, h=h, c=c, topo=fa.topo, dist_apoio=dist, apoio=apoio,
                   lb_sup=sup.ancoragem if sup is not None else LB, lb_inf=inf.ancoragem if inf is not None else LB,
                   n1_sup=pecas(sup), n1_inf=pecas(inf), n2=pecas(fa.peca("suspensao", "estribo")), faixa=fa.faixa,
                   n3=pecas(fa.peca("sup", "estribo")), n4=pecas(fa.peca("inf", "estribo")),
                   viga=ent.nome, furo=fa.nome, dispensa=None if verif is None else verif.dispensa)


def assinatura(m: Medidas) -> tuple:
    """O que faz dois furos terem o mesmo típico preenchido (sem os nomes da viga, do furo e do apoio): furos iguais
    do pavimento, também de vigas diferentes (as peças sem a numeração, cartão de 08/12/2026), saem num detalhe só
    («V5 F8 = V7 F2»)."""
    import dataclasses
    fora = ("viga", "furo", "apoio", "v", "dist_apoio", "iguais", "dispensa")
    return tuple((f.name, getattr(m, f.name)) for f in dataclasses.fields(m) if f.name not in fora) + (
        m.v.retangular, round(m.v.comprimento, 2), round(m.v.altura, 2), m.dispensa)


def agrupar(medidas) -> list[Medidas]:
    """Furos iguais (`assinatura`: mesma seção, furo, altura, ℓb e peças; de qualquer viga do pavimento) num típico só, o primeiro com os outros em `iguais` e a menor distância ao apoio
    («(MÍN.)» na cota). Mantém a ordem de chegada."""
    import dataclasses
    grupos: dict = {}
    for m in medidas:
        grupos.setdefault(assinatura(m), []).append(m)
    saida = []
    for ms in grupos.values():
        m0 = ms[0]
        if len(ms) > 1:
            dists = [m.dist_apoio for m in ms if m.dist_apoio is not None]
            m0 = dataclasses.replace(m0, iguais=tuple((m.viga, m.furo) for m in ms[1:]), apoio="",
                                     dist_apoio=min(dists) if dists else None)
        saida.append(m0)
    return saida
