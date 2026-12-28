"""GR.1 (pedido do Eng. Rodrigo, 15/12/2026): o desenho da grelha do pavimento como o do TQS (GRE####.DWG). Sem Qt.

O TQS desenha a grelha de cada planta no «desenho de dados» do Grelha-TQS (GRE####.DWG, aberto pela «Entrada gráfica de
grelhas» do EAG): as barras são linhas em planta, cada barra de laje com o texto identificador dela, os pilares em
contorno, os apoios e as articulações em blocos. O formato foi medido no GRE0004.DWG do EST-EDIFÍCIO-EXEMPLO-3D (Tipo,
TQS V26, 15/12/2026), lido com `tqs.dwg_r10`, e conferido contra o FOR0004.GRE e o FOR0004M.GRE da mesma rodada; o
texto da barra segue a convenção do manual do Grelha-TQS (docs.tqs.com.br, «Convenções», id 3873, parafraseada):
``b/h[I divisor][c carga][a caso c carga]…[T divisor]``, b e h em m, cargas em tf/m, caso 1 sem o prefixo «a».

Níveis e cores (tabela de níveis do GRE0004.DWG; a cor é o índice ACI, o mesmo que o TQS grava no DXF):

==== ===================================================== ====
nível conteúdo                                              cor
==== ===================================================== ====
1     nós livres (X) e apoios elásticos das vigas ($APOELA)  1
2     barras rígidas das vigas; textos ENG; blocos ART       2
4–6   barras de vigas: 4 + (nº da seção − 2) mod 3           5, 3, 41
11    cargas distribuídas nas vigas («.19», «.19(2)»)        11
207   contorno dos pilares                                   1
233   barras de lajes e o texto delas                        4
236   apoios elásticos das lajes ($ELA e «ELA…»)             9
237   barras rígidas das lajes («S1M2»)                      2
238   trechos de 1 cm «I40» das lajes junto das vigas        1
84–86 laje inclinada (rampa): barras, rígidas, I40 (GR.9)   3, 82, 125
==== ===================================================== ====

Seções como no .GRE: 1 = rígida (material 2), 2 = flexível; as das vigas numeradas a partir de 3 na ordem do GREFOR
(vigas pelo número, cada uma do início ao fim; `_numerar_secoes_de_viga`). A viga muda de nível a cada seção (o TQS
alterna as cores nas vigas vizinhas). Alturas de texto do TQS, em m do desenho: 0,025 nas lajes, 0,05 nas cargas das vigas, 0,0083 no «S1M2», 0,013 no «ELA», 0,0075 no «ENG»; blocos na
escala 0,05. A letra do TQS é monoespaçada com a largura igual à altura (medido nos textos centrados das vigas).

Diferenças do Estructo, desenhadas como são (não se inventa o que o modelo não tem):
- a grelha do Estructo é a do Modelo IV dele (malha, vigas e molas próprias); o desenho mostra essa grelha com a
  convenção gráfica do TQS, não a do TQS;
- o trecho de 1 cm com «I40» que o TQS põe entre a laje e o eixo da viga (linha no nível 238, texto de h 0,000256 no 233)
  só aparece quando a grelha do Estructo tem o trecho plastificado curto (critério de plastificação); sem ele a laje
  chega ao eixo e nada se desenha (GR.2);
- textos de barra (laje, «S1M2») 0,1·h adiante da ponta e 0,1·h acima; «ENG» no sentido da barra, h adiante da ponta
  inicial ou terminando h antes da final, 0,25·h acima; o ART no nível da barra (GR.2, medido no GRE0004.DWG);
- a linha é a barra do desenho: as barras do Estructo seguidas, alinhadas e com o mesmo texto viram uma linha só, como
  no desenho do TQS (que é cortado nas interseções ao extrair);
- «ELA» com os números do Estructo (d e b do pilar fictício, altura do lance de baixo e os divisores G11), tirados
  dos coeficientes da mola (`medidas_g11`).
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo.analitico import contrato as ct

TF = 9.80665                       # kN por tf (D-17): as cargas do desenho em tf/m, como no .GRE
TIPO = "grelha_tqs"                # `DocumentoDesenho.aplicacao["tipo"]`: a cor da tela é a do nível (`cor_do_nivel`)
ESCALA = 50                        # 1:N do documento; os textos do TQS estão em m e viram mm de papel por ela

# nível → (nome, cor ACI), da tabela de níveis do GRE0004.DWG e do GRE0003.DWG (a mesma; = C:\TQSW\SUPORTE\FORMAS\
# PARGRE.COR). GR.3: o número é o NOME do nível na tabela; o GR.1 tinha lido o índice da entidade (74, 81, 84, 85, 86),
# que a partir do 21 não é o nível (74 → 207, 81 → 233, 84 → 236, 85 → 237, 86 → 238), e com ele as cores erradas
NIVEIS: dict[int, tuple[str, int]] = {
    1: ("Nós e apoios das vigas", 1),
    2: ("Barras rígidas e engastamentos", 2),
    4: ("Vigas (seções 5, 8, 11…)", 5),
    5: ("Vigas (seções 3, 6, 9…)", 3),
    6: ("Vigas (seções 4, 7, 10…)", 41),
    11: ("Cargas nas vigas", 11),
    12: ("Linhas de chamada das cargas", 12),
    207: ("Pilares", 1),
    233: ("Barras de lajes", 4),
    234: ("Cargas concentradas", 2),
    236: ("Apoios elásticos das lajes", 9),
    237: ("Barras rígidas das lajes", 2),
    238: ("Trechos plastificados das lajes (I40)", 1),
    240: ("Contorno livre das lajes (balanço)", 11),   # GR.8: «Nível de laje em balanço» do PARGRE, cor 11
    # GR.9/GR.10 (D-2343): laje inclinada (PARGRE.DAT: barras, rígidas e plastificadas da laje inclinada); cores do
    # PARGRE.COR (84 → 3, 85 → 82, 86 → 125), lidas só para leitura em 19/12/2026; a 3 do 84 também medida na tela (GR.6)
    84: ("Barras de lajes inclinadas", 3),
    85: ("Barras rígidas das lajes inclinadas", 82),
    86: ("Trechos plastificados das lajes inclinadas", 125),
}
# GR.7: lajes dos pisos auxiliares. Configuração do editor de grelhas do TQS (C:\TQSW\SUPORTE\FORMAS\PARGRE.DAT, lida
# só para leitura em 16/12/2026): as barras de laje do piso auxiliar k (1 a 11) vão ao nível 50 + k, as rígidas
# geradas ao 61 + k e as de plastificação ao 72 + k; cores de PARGRE.COR. Conferido nos GRE####.DWG do modelo-padrão
# (pisos 1 e 2: 51/52, 62/63, 73/74) e de duas obras reais (52 e 53). Os textos seguem nos níveis do piso 0.
PISOS_AUXILIARES = 11
_CORES_PISO = ((60, 70, 80, 90, 100, 110, 120, 121, 122, 123, 124),
               (50, 51, 52, 53, 54, 55, 40, 41, 42, 43, 44),
               (180, 190, 200, 210, 220, 221, 222, 223, 224, 225, 226))
for _k in range(1, PISOS_AUXILIARES + 1):
    NIVEIS[50 + _k] = (f"Barras de lajes do piso auxiliar {_k}", _CORES_PISO[0][_k - 1])
    NIVEIS[61 + _k] = (f"Barras rígidas das lajes do piso auxiliar {_k}", _CORES_PISO[1][_k - 1])
    NIVEIS[72 + _k] = (f"Trechos plastificados das lajes do piso auxiliar {_k}", _CORES_PISO[2][_k - 1])


def niveis_do_piso(piso_auxiliar: int) -> tuple[int, int, int]:
    """(barras, rígidas, plastificadas) das lajes do piso auxiliar (0: o piso do pavimento, 233/237/238)."""
    k = int(piso_auxiliar)
    if k <= 0:
        return 233, 237, 238
    k = min(k, PISOS_AUXILIARES)             # além do 11º o TQS não tem nível próprio: o último
    return 50 + k, 61 + k, 72 + k

N_APOIO, N_RIGIDA, N_CARGA_VIGA, N_PILAR, N_LAJE, N_ELA, N_RIGIDA_LAJE = 1, 2, 11, 207, 233, 236, 237
H_LAJE, H_CARGA_VIGA, H_RIGIDA_LAJE, H_ELA, H_ENG = 0.025, 0.05, 0.05 / 6, 0.0125, 0.0075  # m do desenho
AFASTA_ELA = 0.0125                # GR.11: o texto «ELA…» a .0125 à direita e abaixo do nó (GRE0003–GRE0006)
N_CHAMADA = 12                     # GR.3: linhas de chamada e setas das cargas de trecho (GRE0003.DWG)
N_CONCENTRADA = 234                # GR.3: o bloco $CE e o texto «CE…» das cargas concentradas (GRE0003.DWG)
H_CONCENTRADA = 0.025
ESCALA_CE = (0.05, 0.10)           # o $CE entra com escala (.05; .10): os círculos viram elipses
CE_TEXTO_ACIMA = 0.0125            # o texto «CE…» começa .0125 acima do ponto da carga
C_PILAR_A_DIREITA, C_PILAR_ACIMA, C_PILAR_PASSO = 0.1, 0.075, 0.0625    # GR.13: rótulo «C…» do pilar que nasce na viga
NIVEIS_INCLINADA = (84, 85, 86)    # GR.9: (barras, rígidas, plastificadas) da laje inclinada (rampa), D-2343
N_BALANCO = 240                    # GR.8: lados livres do contorno das lajes (`grelha.bordas_livres`)
N_LAJE_CURTA = 238                 # GR.2: o trecho de 1 cm «I40» da laje junto da viga (linha no 238, texto no 233)
H_LAJE_CURTA = 0.01 / 39           # 0,00025641: o texto do trecho de 1 cm, medido no GRE0004.DWG
COMPRIMENTO_CURTA = 0.02           # barra de laje plastificada até este comprimento vai no nível 238
AFASTA_TEXTO = 0.1                 # o texto de barra começa 0,1·h adiante da ponta e 0,1·h acima da linha (GRE0004)
ESCALA_BLOCO = 0.05
SECAO_RIGIDA, SECAO_FLEXIVEL, PRIMEIRA_SECAO_VIGA = 1, 2, 3


def cor_do_nivel(numero: int) -> int:
    """A cor ACI do nível no desenho da grelha (7, branco, fora da tabela): a do DXF, igual à do GRE####.DWG."""
    return NIVEIS.get(int(numero), ("", 7))[1]


# Cores na TELA (GR.6, D-2340): o editor gráfico de grelhas do TQS pinta cada nível pela cor dele (a da tabela do DWG,
# igual a C:\TQSW\SUPORTE\FORMAS\PARGRE.COR) numa paleta PRÓPRIA do TQS, que não é a ACI: a cor 5 sai (0, 128, 255),
# a 9 laranja, a 11 verde-escuro, a 12 azul (50, 50, 255), a 41 amarelo-claro. Medida nos pixels da tela do editor com
# o GRE0003.DWG do modelo-padrão (V26, notebook, 16/12/2026, só leitura): em cada nível, os pixels que só ele ocupa
# (sem outra entidade a 1 px) saem numa única cor, e níveis diferentes com a mesma cor de tabela saem iguais (1 nos
# nós e nos pilares; 2 nas cargas concentradas e nas barras rígidas das lajes; 3 nos níveis 5 e 84). As cores das
# tabelas que a medida não cobriu seguem a ACI (`esquema_plotagem.cor_aci`).
PALETA_TQS: dict[int, tuple[int, int, int]] = {
    1: (255, 0, 0),         # níveis 1 (nós) e 207 (pilares)
    2: (255, 255, 0),       # 234 (cargas concentradas, GR.5) e 237 (barras rígidas das lajes, GR.6)
    3: (0, 255, 0),         # 5 (vigas) e 84 (barras de laje)
    4: (0, 255, 255),       # 233 (barras de laje)
    5: (0, 128, 255),       # 4 (vigas)
    9: (255, 128, 64),      # 236 (apoios elásticos das lajes, $ELA)
    11: (0, 200, 0),        # 240 (contorno); 11 (cargas nas vigas), texto fino
    12: (50, 50, 255),      # 12 (linhas de chamada das cargas, GR.5)
    41: (255, 224, 128),    # 6 (vigas)
    60: (192, 255, 0),      # 51 (barras de laje)
    70: (128, 255, 0),      # 52 (barras de laje)
}


def cor_na_tela(numero: int) -> int:
    """A cor (índice da tabela do TQS) com que o nível aparece na tela: a do nível, a mesma do DWG e do DXF."""
    return cor_do_nivel(numero)


def rgb_na_tela(numero: int) -> tuple[int, int, int]:
    """O RGB do nível na tela (fundo preto), como no editor de grelhas do TQS: a paleta do TQS pela cor do nível."""
    cor = cor_do_nivel(numero)
    if cor in PALETA_TQS:
        return PALETA_TQS[cor]
    from estructo.desenho.esquema_plotagem import cor_aci
    h = cor_aci(cor, True)
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def nivel_da_secao(numero_secao: int) -> int:
    """O nível da viga pela seção, como o TQS: 4 + (seção − 2) mod 3 (seção 3 → 5, 4 → 6, 5 → 4)."""
    return 4 + (int(numero_secao) - 2) % 3


def numero(v: float, casas: int = 3) -> str:
    """O número como o TQS escreve no desenho: sem o zero antes da vírgula e sem zeros à direita («.35», «.096», «1.2»,
    «-.05»). Zero vira «0»."""
    s = f"{abs(v):.{casas}f}".rstrip("0").rstrip(".")
    if s in ("", "0"):
        return "0"
    if s.startswith("0."):
        s = s[1:]
    return ("-" if v < 0 else "") + s


def numero_carga(v: float) -> str:
    """O valor da carga da viga como o TQS escreve o rótulo: sempre duas casas, sem o zero antes da vírgula («.50(3)»,
    «.30», «1.95(3)» nos GRE0003–GRE0005 da obra-padrão; GR.12)."""
    s = f"{abs(v):.2f}"
    if s.startswith("0."):
        s = s[1:]
    return ("-" if v < 0 and s != ".00" else "") + s


def texto_da_barra(b: float, h: float, cargas: list[float], divisor_flexao: float = 1.0,
                   divisor_torcao: float = 100.0) -> str:
    """O identificador da barra de laje: «b/h[I d]c q1[a2c q2]…[T t]» (manual do Grelha-TQS, «Convenções»). `cargas`
    em tf/m, do caso 1 em diante (caso sem carga fica fora; o caso 1 sai mesmo zerado se houver outro). I só com divisor
    diferente de 1; T só diferente de 100 (o padrão do TQS)."""
    s = f"{numero(b, 2)}/{numero(h, 2)}"
    if abs(divisor_flexao - 1.0) > 1e-6:
        s += f"I{numero(divisor_flexao, 2)}"
    if any(abs(q) > 5e-4 for q in cargas):
        for k, q in enumerate(cargas, 1):
            if k > 1 and abs(q) <= 5e-4:
                continue
            s += ("c" if k == 1 else f"a{k}c") + numero(q)
    if abs(divisor_torcao - 100.0) > 1e-6:
        s += f"T{numero(divisor_torcao, 2)}"
    return s


def texto_ela(largura: float, extensao: float, altura: float, divisor_rotacao: float, divisor_z: float) -> str:
    """«ELA d/b/H/rot/z» do apoio elástico da laje no pilar (manual do Grelha-TQS: largura do apoio, extensão, altura do
    pilar para a mola, divisor das molas de rotação e divisor da mola em Z). No GRE0004 do TQS, «ELA.18/.35/2.88/2/4»
    com o pilar fictício d = 0,18 (ao longo da barra) e b = 0,35 (a largura tributária): `largura` é o d. GR.11: até
    três casas, como o TQS («ELA.225/.35/3/2/4», «ELA.195/.025/3/2/4» na obra-padrão)."""
    return "ELA" + "/".join(numero(v, 3) for v in (largura, extensao, altura, divisor_rotacao, divisor_z))


def _ela(d: "DesenhoGrelha", p, ang: float, texto: str) -> None:
    """O bloco $ELA no nó e o texto «ELA…» (h .0125) .0125 à direita e abaixo, medidos nos GRE0003–GRE0006 da
    obra-padrão (TQS V26): nó (.01; 4,2) → texto em (.0225; 4,1875)."""
    d.inserir("$ELA", p, ang)
    d.textos.append(Texto(N_ELA, (p[0] + AFASTA_ELA, p[1] - AFASTA_ELA), texto, H_ELA))


# --- blocos do GRE (geometria do bloco na escala 1, medida no GRE0004.DWG) -----------------------------------------
_RAIOS = [((0.0, 0.0), (0.35 * math.cos(k * math.pi / 4), 0.35 * math.sin(k * math.pi / 4))) for k in range(8)]
_SETAS = [((0, 0), (1, 0)), ((1, 0), (0.833, -0.083)), ((1, 0), (0.833, 0.083)),
          ((0, 0), (0, 1)), ((0, 1), (0.083, 0.833)), ((0, 1), (-0.083, 0.833))]
_QUADRADO = [((-0.5, -0.5), (0.5, -0.5)), ((0.5, -0.5), (0.5, 0.5)), ((0.5, 0.5), (-0.5, 0.5)),
             ((-0.5, 0.5), (-0.5, -0.5))]
# bloco → (linhas, círculos (raio), nível das entidades; None = o nível de quem insere)
BLOCOS: dict[str, tuple[list, list, int | None]] = {
    "X": (_RAIOS, [], N_APOIO),                                   # nó livre
    "R": (_RAIOS, [0.5], N_APOIO),                                # restrição em Z
    "E": (_RAIOS, [0.5, 0.7], N_APOIO),                           # restrição em X, Y e Z
    "$APOELA": (_RAIOS + _QUADRADO + _SETAS, [], N_APOIO),        # apoio elástico (viga no pilar)
    "$ELA": (_RAIOS + _QUADRADO + _SETAS, [], N_ELA),             # apoio elástico da laje no pilar
    "ART": ([((-0.5, 0.0), (0.5, 0.0))], [0.5], None),            # articulação: no nível da barra (GR.2)
    "$CE": ([], [0.1, 0.25, 0.5], N_CONCENTRADA),                 # carga concentrada (GR.3, GRE0003.DWG)
}


@dataclass
class Linha:
    nivel: int
    a: tuple[float, float]
    b: tuple[float, float]


@dataclass
class Circulo:
    nivel: int
    centro: tuple[float, float]
    raio: float


@dataclass
class Elipse:
    """Círculo de bloco inserido com escala diferente em x e em y (o $CE do TQS): semieixos `rx`, `ry` alinhados."""
    nivel: int
    centro: tuple[float, float]
    rx: float
    ry: float


@dataclass
class Texto:
    nivel: int
    p: tuple[float, float]
    texto: str
    altura: float                  # m do desenho
    angulo: float = 0.0            # rad


@dataclass
class DesenhoGrelha:
    """As entidades do desenho, em m da planta, nos níveis do TQS."""
    linhas: list = field(default_factory=list)
    circulos: list = field(default_factory=list)
    textos: list = field(default_factory=list)
    elipses: list = field(default_factory=list)

    def inserir(self, bloco: str, p, angulo: float = 0.0, nivel: int | None = None,
                escala: float | tuple[float, float] | None = None):
        linhas, circulos, nivel_bloco = BLOCOS[bloco]
        n = nivel_bloco if nivel_bloco is not None else nivel
        if escala is None:
            escala = ESCALA_CE if bloco == "$CE" else ESCALA_BLOCO
        ex, ey = escala if isinstance(escala, tuple) else (escala, escala)
        c, s = math.cos(angulo), math.sin(angulo)

        def tr(q):
            x, y = ex * q[0], ey * q[1]
            return (p[0] + x * c - y * s, p[1] + x * s + y * c)
        for a, b in linhas:
            self.linhas.append(Linha(n, tr(a), tr(b)))
        for r in circulos:
            if abs(ex - ey) < 1e-12:
                self.circulos.append(Circulo(n, tuple(p), ex * r))
            else:                                     # sem rotação nos blocos do TQS que usam escala desigual
                self.elipses.append(Elipse(n, tuple(p), ex * r, ey * r))

    def niveis_usados(self) -> list[int]:
        return sorted({e.nivel for e in self.linhas + self.circulos + self.textos + self.elipses})


# --- montagem -------------------------------------------------------------------------------------------------------
def _dims(secao: ct.SecaoAnalitica | None) -> dict:
    return dict(secao.dimensoes) if secao is not None else {}


def _modificador(barra: ct.BarraAnalitica) -> tuple[float, float, float, float]:
    """(fA, fIy, fIz, fJ) do conjunto da grelha (1 em tudo sem modificador)."""
    for _nome, f in barra.modificadores:
        return f
    return (1.0, 1.0, 1.0, 1.0)


def _divisor(f: float, padrao: float) -> float:
    return 1.0 / f if f > 1e-12 else padrao


def _cargas_por_barra(snap: ct.AnalysisSnapshot) -> dict[str, list[float]]:
    """tf/m (para baixo positivo) por barra: [caso 1 = soma de todos, depois um por caso do snapshot, na ordem], como os
    casos do .GRE do TQS (1 «Todas permanentes e acidentais», 2 «Peso Próprio», 3 «Cargas permanentes», 4 «Cargas
    acidentais»). Só a carga uniforme na barra inteira (a de um trecho tem rótulo e linhas de chamada: GR.3)."""
    ordem = [c.id for c in snap.casos]
    soma: dict[str, list[float]] = defaultdict(lambda: [0.0] * (len(ordem) + 1))
    for c in snap.cargas:
        if c.trecho is not None or c.caso not in ordem:
            continue
        q = -c.q[2] / TF
        lista = soma[c.barra_id]
        lista[0] += q
        lista[ordem.index(c.caso) + 1] += q
    return soma


def _chave_natural(nome: str) -> tuple:
    """«V2» antes de «V10», «V2-2» logo depois de «V2»: a ordem dos números das vigas no modelador."""
    return tuple((0, int(t), "") if t.isdigit() else (1, 0, t.lower()) for t in re.findall(r"\d+|\D+", nome or ""))


def _forma_no_gre(s: ct.SecaoAnalitica) -> tuple:
    """O que o .GRE grava da seção: na T, bw, h, a mesa inteira bf = bw + abas e hf (a maior das abas), sem o lado da
    aba (a V7 do edifício-exemplo, aba à esquerda, e a V4, aba à direita, ambas bf .5138, têm a seção 9 no FOR0004.GRE);
    nas outras, a forma e as medidas."""
    dims = dict(s.dimensoes)
    if s.forma == "T" and "bw" in dims and abs(s.area - dims["bw"] * dims.get("h", 0.0)) < 1e-9:
        # D-2326b: a T só da alma (mesa só na flexão) é retangular no .GRE
        return ("Retangular", (("b", round(dims["bw"], 4)), ("h", round(dims.get("h", 0.0), 4))))
    if s.forma == "T" and "bw" in dims:
        bf = dims["bw"] + dims.get("b_esq", 0.0) + dims.get("b_dir", 0.0) + dims.get("bf", 0.0)
        hf = max(dims.get("hf_esq", 0.0), dims.get("hf_dir", 0.0), dims.get("hf", 0.0))
        baixo = (round(dims["bw"] + dims["b_esq_inf"] + dims["b_dir_inf"], 4), round(dims["hf_inf"], 4)) if "hf_inf" in dims else ()   # D-3151
        return ("T", round(dims["bw"], 4), round(dims.get("h", 0.0), 4), round(bf, 4), round(hf, 4), *baixo)
    return (s.forma, tuple(sorted((k, round(v, 4)) for k, v in s.dimensoes)))


def _cargas_parciais(snap: ct.AnalysisSnapshot, nos: dict) -> dict[str, list]:
    """Cargas distribuídas em trecho de barra (`CargaBarra.trecho`), por barra: [((x0, y0), (x1, y1), [q do caso 1
    = soma, q de cada caso], fonte), …] em tf/m, os trechos iguais da mesma barra e da mesma fonte (o elemento que deu
    a carga) somados: o TQS grava uma FUZLL por fonte e não junta duas paredes seguidas (GRE0003, barra 7)."""
    ordem = [c.id for c in snap.casos]
    por_trecho: dict[tuple, list[float]] = {}
    for c in snap.cargas:
        if c.trecho is None or c.caso not in ordem:
            continue
        origem = getattr(c, "origem", ()) or ()
        fonte = origem[0].elemento_id if origem else ""
        lista = por_trecho.setdefault((c.barra_id, round(c.trecho[0], 4), round(c.trecho[1], 4), fonte),
                                      [0.0] * (len(ordem) + 1))
        q = -c.q[2] / TF
        lista[0] += q
        lista[ordem.index(c.caso) + 1] += q
    barras = {b.id: b for b in snap.barras}
    saida: dict[str, list] = defaultdict(list)
    for (bid, s0, s1, fonte), valores in por_trecho.items():
        b = barras.get(bid)
        if b is None:
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        L = math.dist(a, c) or 1.0
        u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        saida[bid].append(((a[0] + s0 * u[0], a[1] + s0 * u[1]), (a[0] + s1 * u[0], a[1] + s1 * u[1]),
                           [round(v, 3) for v in valores], fonte))
    return saida


def _juntar_trechos(trechos: list) -> list:
    """Trechos de carga parcial seguidos (a ponta de um é o começo do outro), alinhados, da mesma fonte e com os mesmos
    valores numa linha só, como a carga da parede ao longo das barras seguidas da viga (o «.17» do GRE0003 de −4,8 a
    −3,205 passa por várias barras). Devolve [(a, b, valores)]."""
    restantes = [(_legivel(a, b), (v, f)) for a, b, v, f in trechos]
    saida = []
    while restantes:
        (a, b), v = restantes.pop(0)
        mudou = True
        while mudou:
            mudou = False
            for k, ((c, d), w) in enumerate(restantes):
                if w != v:
                    continue
                if math.dist(b, c) < 1e-4 and abs((b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])) < 1e-6:
                    b = d
                elif math.dist(d, a) < 1e-4 and abs((b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])) < 1e-6:
                    a = c
                else:
                    continue
                restantes.pop(k)
                mudou = True
                break
        saida.append((a, b, v[0]))
    return saida


def _numerar_secoes_de_viga(snap: ct.AnalysisSnapshot, nomes_vigas: dict | None = None) -> dict[str, int]:
    """Número da seção do .GRE de cada barra de viga (id da barra → nº), a partir da 3, na ordem do TQS (GR.2).

    O GREFOR numera as seções ao gerar as barras: as vigas na ordem dos números delas (V1, V2, …) e cada viga do início
    para o fim; uma seção nova a cada combinação ainda não vista de forma, medidas e divisores de flexão e de torção.
    Medido no FOR0004.GRE do modelo-padrão (Cobertura, V26): as barras 1–12 (V1 a V4, horizontais de cima para baixo)
    levam as seções 3 e 4 (T de mesa .43 e .72, T100); a curva V5 a seção 5, que só muda de 3 no divisor da torção
    (6,67), e a ponta reta dela a 6. A cor da viga segue a seção (`nivel_da_secao`), por isso a ordem importa.
    `nomes_vigas`: id da viga → nome; sem ele, as vigas na ordem em que aparecem no snapshot."""
    secoes = {s.id: s for s in snap.secoes}
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    primeira = {}
    for k, b in enumerate(vigas):
        primeira.setdefault(b.origem[0].elemento_id if b.origem else b.id, k)

    def ordem(par):
        k, b = par
        o = b.origem[0] if b.origem else None
        viga = o.elemento_id if o is not None else b.id
        nome = (nomes_vigas or {}).get(viga)
        grupo = (0, _chave_natural(nome), 0) if nome else (1, (), primeira[viga])
        return (grupo, viga, o.intervalo[0] if o is not None and o.intervalo else 0.0, k)

    numeros: dict[tuple, int] = {}
    saida: dict[str, int] = {}
    for _k, b in sorted(enumerate(vigas), key=ordem):
        s = secoes.get(b.secao_id)
        forma = _forma_no_gre(s) if s is not None else (b.secao_id,)
        f = _modificador(b)
        chave = (forma, round(_divisor(f[1], 1.0), 3), round(_divisor(f[3], 100.0), 3))
        saida[b.id] = numeros.setdefault(chave, PRIMEIRA_SECAO_VIGA + len(numeros))
    return saida


def _cadeias(barras: list, nos: dict, chave, partir_nos_de_encontro: bool = False,
             partir_em: set | frozenset = frozenset()) -> list[list[tuple[str, str]]]:
    """Barras seguidas, alinhadas e com a mesma `chave(barra)` numa cadeia só: lista de (nó, nó) na ordem.
    `partir_nos_de_encontro` (GR.12, vigas): a cadeia também para no nó em que chega outra barra do conjunto (o
    encontro com outra viga), como o TQS, que desenha e rotula cada trecho da viga entre os encontros (GRE0005 da
    obra-padrão: a V1 em y = 0 em dois trechos, 5–7,5 e 7,5–10, onde a V9 chega)."""
    por_no: dict[str, list] = defaultdict(list)
    for b in barras:
        por_no[b.no_i].append(b)
        por_no[b.no_j].append(b)
    encontros = {no for no, lista in por_no.items() if len(lista) > 2} if partir_nos_de_encontro else set()
    encontros |= set(partir_em)

    def direcao(b, de):
        a, c = (b.no_i, b.no_j) if de == b.no_i else (b.no_j, b.no_i)
        (x0, y0), (x1, y1) = nos[a], nos[c]
        L = math.hypot(x1 - x0, y1 - y0) or 1.0
        return (x1 - x0) / L, (y1 - y0) / L

    def seguinte(b, no):
        """A barra que continua `b` além de `no`: mesma chave, alinhada e única."""
        if no in encontros:
            return None
        d = direcao(b, no)                         # de `no` para dentro de b
        k = chave(b)
        candidatas = [o for o in por_no[no] if o is not b and chave(o) == k
                      and abs(d[0] * direcao(o, no)[0] + d[1] * direcao(o, no)[1] + 1.0) < 1e-6]
        return candidatas[0] if len(candidatas) == 1 else None

    usadas: set[str] = set()
    saida = []
    for b in barras:
        if b.id in usadas:
            continue
        # anda para trás até a ponta da cadeia
        atual, no = b, b.no_i
        vistos = {b.id}
        while True:
            o = seguinte(atual, no)
            if o is None or o.id in vistos:
                break
            vistos.add(o.id)
            no = o.no_j if o.no_i == no else o.no_i
            atual = o
        cadeia = []
        inicio = no
        while atual is not None and atual.id not in usadas:
            usadas.add(atual.id)
            fim = atual.no_j if atual.no_i == inicio else atual.no_i
            cadeia.append((inicio, fim))
            o = seguinte(atual, fim)
            atual, inicio = o, fim
        saida.append(cadeia)
    return saida


def _legivel(a, b) -> tuple:
    """A linha no sentido de leitura do TQS: da esquerda para a direita e, na vertical, de baixo para cima."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx < -1e-9 or (abs(dx) <= 1e-9 and dy < 0):
        return b, a
    return a, b


def _texto_na_ponta(nivel, a, b, texto, altura) -> Texto:
    """Texto de barra no início da linha a→b, como no GRE0004.DWG: 0,1·h adiante e 0,1·h à esquerda do sentido (laje
    «.35/.12c…» na linha (.01; .35)→ em (.0125; .3525); «S1M2» de (.1; 4.9) para (.01; 4.9) em (.09917; 4.89917), a
    180°)."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    k = AFASTA_TEXTO * altura
    return Texto(nivel, (a[0] + k * (u[0] + n[0]), a[1] + k * (u[1] + n[1])), texto, altura, ang)


def _texto_eng(p_i, p_j, ponta: str, texto: str) -> Texto:
    """«ENG…» na ponta da barra, no sentido dela (nó inicial → final, como o TQS grava a barra): na inicial, h adiante;
    na final, terminando h antes; sempre 0,25·h à esquerda (GRE0004: barra (0; 0)→(4,4; 0), «ENG.90» em (.0075;
    .001875) e (4.3475; .001875); a da extensão, de (9,5; 12) para (9,5; 10,53), a 270° em (9.501875; 10.5825))."""
    ang = math.atan2(p_j[1] - p_i[1], p_j[0] - p_i[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    h = H_ENG
    if ponta == "i":
        base, k = p_i, h
    else:
        base, k = p_j, -(len(texto) * h + h)
    return Texto(N_RIGIDA, (base[0] + k * u[0] + 0.25 * h * n[0], base[1] + k * u[1] + 0.25 * h * n[1]), texto, h, ang)


def _texto_centrado(nivel, a, b, texto, altura, acima: float) -> Texto:
    """Texto no meio da linha, `acima` × altura afastado dela (à esquerda do sentido), letra monoespaçada do TQS."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    meia = len(texto) * altura / 2
    p = (meio[0] - meia * u[0] + acima * altura * n[0], meio[1] - meia * u[1] + acima * altura * n[1])
    return Texto(nivel, p, texto, altura, ang)


def _sobrepoe(t, c) -> bool:
    """O trecho t = (a, b) fica sobre a linha c = (c0, c1) (alinhado com ela) e as duas têm um pedaço em comum."""
    (a, b), (c0, c1) = t, c
    L = math.dist(c0, c1)
    if L < 1e-9:
        return False
    u = ((c1[0] - c0[0]) / L, (c1[1] - c0[1]) / L)
    for p in (a, b):
        if abs((p[0] - c0[0]) * u[1] - (p[1] - c0[1]) * u[0]) > 1e-4:
            return False
    s = sorted(((p[0] - c0[0]) * u[0] + (p[1] - c0[1]) * u[1]) for p in (a, b))
    return min(s[1], L) - max(s[0], 0.0) > 1e-4


def _rotulo_de_carga(d: DesenhoGrelha, a, b, texto: str, k: int, chamada: bool = False) -> None:
    """Rótulo de carga de viga na linha a→b (sentido de leitura), na posição k da pilha (GRE0003.DWG: base a .0125 +
    k·.0625 da linha com h .05). `chamada`: carga de um trecho, com as linhas de chamada no nível 12 da ponta do texto
    ao limite do trecho, na altura do meio do texto, e a seta no limite (barra 3: «.85» em (−6,785; 5,3875), linha de
    −6,785 a −7,245 em y 5,4125, seta para (−7,2283; 5,4042/5,4208); trecho mais curto que o texto, barra 16: as linhas
    vêm de fora e as setas voltam para o texto)."""
    h = H_CARGA_VIGA
    t = _texto_centrado(N_CARGA_VIGA, a, b, texto, h, 0.25 + 1.25 * k)
    d.textos.append(t)
    if not chamada:
        return
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    largura = len(texto) * h
    meio_h = h / 2
    ini = (t.p[0] + meio_h * n[0], t.p[1] + meio_h * n[1])                  # ponta de início do texto, no meio dele
    fim = (ini[0] + largura * u[0], ini[1] + largura * u[1])
    afasta = (0.25 + 1.25 * k) * h + meio_h
    for ponta_texto, limite in ((ini, a), (fim, b)):
        lim = (limite[0] + afasta * n[0], limite[1] + afasta * n[1])
        d.linhas.append(Linha(N_CHAMADA, ponta_texto, lim))
        dx, dy = ponta_texto[0] - lim[0], ponta_texto[1] - lim[1]
        L = math.hypot(dx, dy)
        v = (dx / L, dy / L) if L > 1e-9 else ((u[0], u[1]) if ponta_texto is ini else (-u[0], -u[1]))
        w = (-v[1], v[0])
        for sinal in (1, -1):
            d.linhas.append(Linha(N_CHAMADA, lim, (lim[0] + h / 3 * v[0] + sinal * h / 6 * w[0],
                                                   lim[1] + h / 3 * v[1] + sinal * h / 6 * w[1])))


MOTIVO_PILAR_NASCENDO = "pilar_nascendo"      # `pilares_nascendo.MOTIVO` (sem importar o módulo do cálculo)


def _do_pilar_nascendo(c: ct.CargaConcentrada, barras: dict) -> bool:
    """A carga do pilar que nasce em VIGA (`pilares_nascendo.carregar`): o TQS a desenha como rótulo «C…» de viga."""
    b = barras.get(c.barra_id)
    return b is not None and b.tipo == "grelha_viga" and any(o.motivo == MOTIVO_PILAR_NASCENDO for o in c.origem)


def _cargas_concentradas(snap: ct.AnalysisSnapshot, nos: dict, pilares_nascendo: bool = False) -> list:
    """[((x, y), [P do caso 1 = soma, P de cada caso])] em tf (para baixo positivo), uma entrada por ponto. O ponto é o
    da carga lançada: a posição na barra mais o braço do transporte que o gerador pôs como momento (r × F com F
    vertical: r = (−My/Fz; Mx/Fz)), como o TQS, que desenha o $CE no ponto original e não sobre a barra (GRE0003:
    barra 641 em y 4,55, símbolo em (−2,025; 4,498)). A carga repartida pelos nós do triângulo da laje fica em cada nó,
    com a parcela de cada um: é a carga do modelo. `pilares_nascendo` (GR.13): só as dos pilares que nascem em viga;
    sem ele, as outras."""
    ordem = [c.id for c in snap.casos]
    barras = {b.id: b for b in snap.barras}
    por_ponto: dict[tuple, list[float]] = {}
    for c in getattr(snap, "cargas_concentradas", ()) or ():
        fz = c.forca[2]
        if abs(fz) < 1e-9 or c.caso not in ordem or c.barra_id not in barras:
            continue
        if _do_pilar_nascendo(c, barras) != pilares_nascendo:
            continue
        b = barras[c.barra_id]
        a, e = nos[b.no_i], nos[b.no_j]
        L = math.dist(a, e) or 1.0
        x = a[0] + c.posicao * (e[0] - a[0]) / L - c.momento[1] / fz
        y = a[1] + c.posicao * (e[1] - a[1]) / L + c.momento[0] / fz
        lista = por_ponto.setdefault((round(x, 4), round(y, 4)), [0.0] * (len(ordem) + 1))
        p = -fz / TF
        lista[0] += p
        lista[ordem.index(c.caso) + 1] += p
    return [(xy, [round(v, 3) for v in valores]) for xy, valores in sorted(por_ponto.items())]


def montar(snap: ct.AnalysisSnapshot, pilares: list | None = None, apoios_laje: dict | None = None,
           nomes_vigas: dict | None = None, piso_auxiliar: int = 0,
           lajes_inclinadas: frozenset | set = frozenset()) -> DesenhoGrelha:
    """O desenho da grelha de um pavimento a partir do snapshot carregado (`grelha.carregada`). `pilares`: contornos
    [(x, y), …] dos pilares da planta (nível 207). `apoios_laje`: nó → (largura, extensão, altura) do apoio elástico
    G11, para o texto «ELA» (sem ele, só os divisores). `piso_auxiliar` (GR.7): as linhas das lajes do piso auxiliar k
    vão aos níveis dele (`niveis_do_piso`). `lajes_inclinadas` (GR.9, D-2343): ids das lajes de rampa, cujas barras,
    rígidas e trechos plastificados vão aos níveis da laje inclinada do TQS (84/85/86; `NIVEIS_INCLINADA`)."""
    d = DesenhoGrelha()
    n_laje, n_rigida_laje, n_laje_curta = niveis_do_piso(piso_auxiliar)
    nos = {n.id: (n.x, n.y) for n in snap.nos}
    secoes = {s.id: s for s in snap.secoes}
    cargas = _cargas_por_barra(snap)
    n_casos = len(snap.casos) + 1
    sem_carga = [0.0] * n_casos
    num_secao = _numerar_secoes_de_viga(snap, nomes_vigas)

    def q(b):
        return tuple(round(v, 3) for v in cargas.get(b.id, sem_carga))

    # pilares
    for poli in pilares or []:
        for i, a in enumerate(poli):
            d.linhas.append(Linha(N_PILAR, tuple(a), tuple(poli[(i + 1) % len(poli)])))

    lajes = [b for b in snap.barras if b.tipo == "grelha_laje"]
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    rigidas = [b for b in snap.barras if b.tipo == "elo_rigido"]
    tipos_no: dict[str, set] = defaultdict(set)
    for b in snap.barras:
        tipos_no[b.no_i].add(b.tipo)
        tipos_no[b.no_j].add(b.tipo)

    # lajes: uma linha por cadeia, com o texto na ponta de início
    def texto_laje(b):
        s = _dims(secoes.get(b.secao_id))
        f = _modificador(b)
        return texto_da_barra(b.largura_tributaria or s.get("b", 0.0), s.get("h", 0.0), list(q(b)),
                              _divisor(f[1], 1.0), _divisor(f[3], 100.0))
    textos_laje = {b.id: texto_laje(b) for b in lajes}
    por_id = {b.id: b for b in snap.barras}
    for cadeia in _cadeias(lajes, nos, lambda b: textos_laje[b.id]):
        a, b = _legivel(nos[cadeia[0][0]], nos[cadeia[-1][1]])
        primeira = _barra_entre(por_id, lajes, cadeia[0])
        # GR.2: o trecho plastificado curto junto da viga (o «I40» de 1 cm do TQS) vai no nível 238 e o texto dele, no 233,
        # quase invisível; só quando o modelo tem esse trecho (critério de plastificação), nunca desenhado à toa
        curta = len(cadeia) == 1 and math.dist(a, b) <= COMPRIMENTO_CURTA + 1e-9 and \
            _divisor(_modificador(primeira)[1], 1.0) > 1.0 + 1e-6
        if _da_inclinada(primeira, lajes_inclinadas):
            d.linhas.append(Linha(NIVEIS_INCLINADA[2] if curta else NIVEIS_INCLINADA[0], a, b))
        else:
            d.linhas.append(Linha(n_laje_curta if curta else n_laje, a, b))
        d.textos.append(_texto_na_ponta(N_LAJE, a, b, textos_laje[primeira.id], H_LAJE_CURTA if curta else H_LAJE))

    nivel_barra: dict[str, int] = {b.id: NIVEIS_INCLINADA[0] if _da_inclinada(b, lajes_inclinadas) else n_laje
                                   for b in lajes}
    nos_inclinada = {no for b in lajes if _da_inclinada(b, lajes_inclinadas) for no in (b.no_i, b.no_j)}
    # vigas: uma linha por cadeia de mesma seção e mesma carga, no nível da seção
    cadeias_viga = []
    # GR.12: também para nos nós de apoio e de barra rígida (a V5 da obra-padrão parte no P16 em x = 7,5, como o TQS)
    nos_de_apoio = {v.no for v in snap.vinculos} | {no for b in rigidas for no in (b.no_i, b.no_j)}
    # GR.13: e no nó do pilar que nasce na viga (a V5 da Transição da obra-padrão: «.30» de 7,5 a 10, como o TQS)
    pontos_nascendo = [xy for xy, _v in _cargas_concentradas(snap, nos, pilares_nascendo=True)]
    nos_de_apoio |= {n for n, p in nos.items() if any(math.dist(p, xy) <= 1e-3 for xy in pontos_nascendo)}
    for cadeia in _cadeias(vigas, nos, lambda b: (num_secao[b.id], q(b)), partir_nos_de_encontro=True,
                           partir_em=nos_de_apoio):
        a, b = _legivel(nos[cadeia[0][0]], nos[cadeia[-1][1]])
        primeira = _barra_entre(por_id, vigas, cadeia[0])
        d.linhas.append(Linha(nivel_da_secao(num_secao[primeira.id]), a, b))
        for par in cadeia:
            nivel_barra[_barra_entre(por_id, vigas, par).id] = nivel_da_secao(num_secao[primeira.id])
        cadeias_viga.append((a, b, q(primeira)))

    # GR.3: as cargas das vigas, medidas no GRE0003.DWG do modelo-padrão (Tipo, TQS V26; D-2341). Rótulo no nível 11,
    # h .05, só o valor («.85», «.17(2)»: caso 1 sem sufixo, os outros com «(n)»), centrado no trecho carregado, à
    # esquerda do sentido de leitura, a 0,25·h + 1,25·h·k da linha (k = a ordem do rótulo na viga: caso a caso, os
    # trechos parciais antes da carga da barra inteira). A carga da barra inteira é só o texto; a de um trecho
    # (parede num pedaço da viga) leva ainda, no nível 12, as linhas de chamada da ponta do texto até o limite do trecho,
    # na altura do meio do texto, com a seta no limite (traços de h/3 por ±h/6 voltando para o texto)
    parciais = _cargas_parciais(snap, nos)
    trechos = _juntar_trechos([t for b in vigas for t in parciais.get(b.id, [])])
    proximo = [0] * len(cadeias_viga)
    proximo_trecho = [0] * len(trechos)
    sobre = [[i for i, (c0, c1, _v) in enumerate(cadeias_viga) if _sobrepoe((a, b), (c0, c1))]
             for a, b, _v in trechos]
    for k in range(n_casos):
        sufixo = "" if k == 0 else f"({k + 1})"
        for t, (a, b, valores) in enumerate(trechos):
            if abs(valores[k]) <= 5e-4:
                continue
            slot = max([proximo[i] for i in sobre[t]] + [proximo_trecho[t]])
            _rotulo_de_carga(d, a, b, numero_carga(valores[k]) + sufixo, slot, chamada=True)
            proximo_trecho[t] = slot + 1
            for i in sobre[t]:
                proximo[i] = slot + 1
        for i, (a, b, valores) in enumerate(cadeias_viga):
            if abs(valores[k]) <= 5e-4:
                continue
            _rotulo_de_carga(d, a, b, numero_carga(valores[k]) + sufixo, proximo[i])
            proximo[i] += 1

    # GR.3: cargas concentradas (o «CE» do GRE0003.DWG): bloco $CE (3 círculos de raio .1/.25/.5 com escala (.05;
    # .10), elipses) no ponto da carga, nível 234, e o texto «CE.284» (caso 1) ou «a3CE.284» (caso 3) a 90°, h .025,
    # começando .0125 acima do ponto; um par por caso, todos no mesmo lugar, como o TQS
    for (x, y), valores in _cargas_concentradas(snap, nos):
        for k, v in enumerate(valores):
            if abs(v) <= 5e-4:
                continue
            d.inserir("$CE", (x, y))
            d.textos.append(Texto(N_CONCENTRADA, (x, y + CE_TEXTO_ACIMA), ("" if k == 0 else f"a{k + 1}") +
                                  "CE" + numero(v), H_CONCENTRADA, math.pi / 2))

    # GR.13: a carga do pilar que nasce em viga, como o «C34.50» do P16 na V5 da Transição da obra-padrão (GRE0003.DWG,
    # TQS V25): um rótulo por caso no nível 11, h .05, horizontal, «C» + duas casas («(n)» nos casos 2 em diante), em
    # (x + .1; y + .075) no caso 1 e (x + .1; y + .075 + .0625·n) no caso n (C22.82(2) em 5,2; C4.62(3) em 5,2625;
    # C6.92(4) em 5,325), com uma seta vertical no nível 12 em x, da altura do texto + .0625 até a altura do texto,
    # pontas de h para cima e h/6 para os lados. O caso 1 é a soma dos casos (o do TQS é a carga estimada antes do
    # pórtico, 34,50 contra 34,37 da soma: o cálculo do Estructo usa a soma, D-2335)
    for (x, y), valores in _cargas_concentradas(snap, nos, pilares_nascendo=True):
        d.inserir("X", (x, y))                    # o nó do pilar, como o «X» do TQS em (7,5; 5,0)
        for k, v in enumerate(valores):
            if abs(v) <= 5e-4:
                continue
            yk = y + C_PILAR_ACIMA + (C_PILAR_PASSO * (k + 1) if k > 0 else 0.0)
            d.textos.append(Texto(N_CARGA_VIGA, (x + C_PILAR_A_DIREITA, yk), "C" + numero_carga(v) +
                                  ("" if k == 0 else f"({k + 1})"), H_CARGA_VIGA, 0.0))
            d.linhas.append(Linha(N_CHAMADA, (x, yk + C_PILAR_PASSO), (x, yk)))
            for lado in (-1, 1):
                d.linhas.append(Linha(N_CHAMADA, (x, yk), (x + lado * H_CARGA_VIGA / 6, yk + H_CARGA_VIGA)))

    # pontas das vigas com engastamento parcial ou articulação: bloco ART 3 cm para dentro, no nível da barra, e o texto
    # ENG (fator de engastamento) no nível 2, no sentido da barra (GRE0004: ART da viga da seção 3 no nível 5)
    for b in vigas + lajes:
        pi, pj = nos[b.no_i], nos[b.no_j]
        for ponta, p0, p1 in (("i", pi, pj), ("j", pj, pi)):
            fat = _fator_ponta(b, ponta)
            if fat is None:
                continue
            L = math.dist(p0, p1) or 1.0
            u = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
            d.inserir("ART", (p0[0] + 0.03 * u[0], p0[1] + 0.03 * u[1]), math.atan2(pj[1] - pi[1], pj[0] - pi[0]),
                      nivel=nivel_barra.get(b.id, N_RIGIDA))
            if fat > 0:
                d.textos.append(_texto_eng(pi, pj, ponta, "ENG" + f"{fat:.2f}".lstrip("0")))   # «ENG.90»

    apoiados = {v.no for v in snap.vinculos}
    nos_de_rigida_laje = {no for b in rigidas for no in (b.no_i, b.no_j)}
    # barras rígidas: das vigas no nível 2; das lajes no 85, com «S1M2» (seção 1, material 2 do .GRE)
    for b in rigidas:
        p0, p1 = nos[b.no_i], nos[b.no_j]
        de_laje = ("grelha_viga" not in tipos_no[b.no_i] and "grelha_viga" not in tipos_no[b.no_j]) and \
            ("grelha_laje" in tipos_no[b.no_i] or "grelha_laje" in tipos_no[b.no_j])
        if de_laje:
            if b.no_i in apoiados and b.no_j not in apoiados:      # da ponta da laje para o apoio, como o TQS grava
                p0, p1 = p1, p0
            inclinada = b.no_i in nos_inclinada or b.no_j in nos_inclinada
            d.linhas.append(Linha(NIVEIS_INCLINADA[1] if inclinada else n_rigida_laje, p0, p1))
            d.textos.append(_texto_na_ponta(N_LAJE, p0, p1, "S1M2", H_RIGIDA_LAJE))      # GR.11: texto no 233
        else:
            d.linhas.append(Linha(N_RIGIDA, p0, p1))

    # apoios
    vinc_no = {}
    for v in snap.vinculos:
        vinc_no[v.no] = v
        p = nos.get(v.no)
        if p is None:
            continue
        motivo = v.origem[0].motivo if v.origem else ""
        if motivo in ("apoio_laje_grelha", "apoio_laje_fundacao"):
            ang = _angulo_saindo(v.no, snap.barras, nos)
            regra = v.mola_regra
            medidas = getattr(regra, "medidas_g11", ()) if regra is not None else ()
            if medidas and v.no not in nos_de_rigida_laje:
                # GR.11 (GRE0003–GRE0006 da obra-padrão, TQS V26): o TQS põe o nó do G11 no meio do pilar fictício,
                # d/2 para dentro da face, ligado ao nó da face por uma rígida «S1M2» (nível 237, texto no 233); aqui
                # a mola fica no nó da face com o braço d/2 nos coeficientes (o mesmo apoio), e o desenho mostra como o
                # TQS. Uma rígida e um ELA por mola (o canto reentrante tem duas, VI.11a2)
                inclinada = v.no in nos_inclinada
                for tx, ty, larg, ext, alt, rot, z in medidas:
                    dentro = (p[0] + ext / 2 * tx, p[1] + ext / 2 * ty)
                    d.linhas.append(Linha(NIVEIS_INCLINADA[1] if inclinada else n_rigida_laje, p, dentro))
                    d.textos.append(_texto_na_ponta(N_LAJE, p, dentro, "S1M2", H_RIGIDA_LAJE))
                    _ela(d, dentro, math.atan2(ty, tx), texto_ela(ext, larg, alt, rot, z))
                continue
            if medidas:
                _tx, _ty, larg, ext, alt, rot, z = medidas[0]
            else:
                rot, z = (regra.redmol, regra.redmol_z or 0.0) if regra is not None else (0.0, 0.0)
                larg, ext, alt = (apoios_laje or {}).get(v.no) or medidas_g11(regra, _largura_no(v.no, lajes))
            _ela(d, p, ang, texto_ela(ext, larg, alt, rot, z))
        elif v.mola_regra is not None or v.molas:
            d.inserir("$APOELA", p)
        elif all(v.restricoes[:3]):
            d.inserir("E", p)
        elif v.restricoes[2]:
            d.inserir("R", p)
    # nós livres nas pontas das barras rígidas das vigas (o «X» do TQS)
    for b in rigidas:
        for no in (b.no_i, b.no_j):
            if no not in vinc_no and "grelha_viga" in tipos_no[no]:
                d.inserir("X", nos[no])
                vinc_no[no] = None
    return d


def _da_inclinada(b: ct.BarraAnalitica, lajes_inclinadas) -> bool:
    """GR.9: a barra de laje nasceu de uma laje inclinada (a origem dela é a laje)."""
    return bool(lajes_inclinadas) and any(o.elemento_id in lajes_inclinadas for o in b.origem)


def lajes_inclinadas(edificio, pavimento_id: str, ocorrencia: int = 1) -> frozenset:
    """GR.9 (D-2343): as lajes de rampa da planta (contorno ao longo de duas ou mais vigas inclinadas com desnível, o
    critério da planta, `planta.laje_em_rampa`; as L «INC» do TQS entre as VR). O TQS desenha as barras delas nos
    níveis da laje inclinada (84/85/86); no Estructo a grelha leva a rampa plana (D-1673), só o nível muda."""
    from estructo import planta
    from estructo.modelo import pavimento_tipo as pt
    pav = next((p for p in getattr(edificio, "pavimentos", []) if p.id == pavimento_id), None)
    if pav is None:
        return frozenset()
    inclinadas = []
    for v in pav.vigas:
        if getattr(v, "dfs_fim", None) is not None:
            rv = pt.ler(v, pavimento_id, ocorrencia)
            inclinadas.append((tuple(map(tuple, rv.pontos)), rv.dfs, rv.dfs_fim))
    if not inclinadas:
        return frozenset()
    saida = set()
    for laje in pav.lajes:
        r = pt.ler(laje, pavimento_id, ocorrencia)
        if len(r.contorno) >= 3 and planta.laje_em_rampa([tuple(map(float, q)) for q in r.contorno], inclinadas):
            saida.add(laje.id)
    return frozenset(saida)


def _largura_no(no: str, lajes) -> float:
    """A largura tributária da barra de laje que chega ao nó (o b do pilar fictício do G11 na maciça, D-186)."""
    return next((b.largura_tributaria or 0.0 for b in lajes if no in (b.no_i, b.no_j)), 0.0)


def medidas_g11(regra: ct.MolaLigacao | None, largura: float) -> tuple[float, float, float]:
    """(largura b, extensão d, altura H) do pilar fictício do G11 tiradas dos coeficientes da mola (as fórmulas de
    `grelha._Gerador._coef_g11`, com E = 1): kz = b·d/(H·gz); na direção da barra kt = 4·m·d·b³/(12·H·grot) e, na outra,
    kn + kz·(d/2)² com kn = 4·m·b·d³/(12·H·grot); m = 2 com lance de cima, 1 sem. `largura` (a tributária da barra)
    escolhe m; quando não fecha com 1 nem 2 (nervurada: b é a alma), m = 2 e b sai do kt. (0, 0, 0) sem mola calculada."""
    if regra is None or not regra.coeficientes:
        return (0.0, 0.0, 0.0)
    k = {(a, b): v for a, b, v in regra.coeficientes}
    kz, rx, ry = k.get(("UZ", "UZ"), 0.0), k.get(("RX", "RX"), 0.0), k.get(("RY", "RY"), 0.0)
    grot, gz = regra.redmol or 1.0, regra.redmol_z or 1.0
    if kz <= 0:
        return (0.0, 0.0, 0.0)
    along_x = abs(k.get(("UZ", "RY"), 0.0)) > abs(k.get(("UZ", "RX"), 0.0))
    kt, outro = (rx, ry) if along_x else (ry, rx)
    a = gz / (3.0 * grot)                     # kt/kz = a·m·b²; (outro)/kz = d²·(a·m + 1/4)
    m = 2.0
    if largura > 0:
        m_lido = kt / kz / (a * largura ** 2)
        m = 1.0 if abs(m_lido - 1.0) < 0.05 else 2.0
        b = largura if min(abs(m_lido - 1.0), abs(m_lido - 2.0)) < 0.05 else math.sqrt(kt / kz / (a * m))
    else:
        b = math.sqrt(kt / kz / (a * m))
    d_ = math.sqrt(max(outro / kz / (a * m + 0.25), 0.0))
    h = b * d_ / (kz * gz)
    return (b, d_, h)


def _barra_entre(por_id: dict, barras: list, par: tuple[str, str]):
    a, b = par
    for x in barras:
        if {x.no_i, x.no_j} == {a, b}:
            return x
    raise KeyError(par)


def _fator_ponta(b: ct.BarraAnalitica, ponta: str) -> float | None:
    """Fator de engastamento da ponta (0 articulada … 1 engastada), ou None se a ponta é contínua: o momento imposto
    (AT.2c), a articulação do trecho (AT.1), a fixidez (D-2010) ou a liberação do giro."""
    for campo in ("momento_imposto", "articulacao", "fixidez"):
        v = getattr(b, f"{campo}_{ponta}")
        if v:
            return float(v[0])
    lib = b.liberacoes_i if ponta == "i" else b.liberacoes_j
    if len(lib) >= 5 and lib[4]:
        return 0.0
    return None


def _angulo_saindo(no: str, barras, nos) -> float:
    """O ângulo da barra de laje que chega ao nó, no sentido de quem sai dele para fora (o $ELA aponta para a laje)."""
    for b in barras:
        if b.tipo in ("grelha_laje", "elo_rigido") and no in (b.no_i, b.no_j):
            outro = b.no_j if b.no_i == no else b.no_i
            p0, p1 = nos[no], nos[outro]
            return math.atan2(p0[1] - p1[1], p0[0] - p1[0])
    return 0.0


def pilares_da_planta(edificio, pavimento_id: str, snap: ct.AnalysisSnapshot, ocorrencia: int = 1) -> list[list]:
    """Os contornos dos pilares em que a grelha apoia (os das origens dos apoios e das barras rígidas), no corte do
    topo do lance que chega à planta, como o gerador da grelha (`grelha._Gerador._ler_pilares`)."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo import pavimento_tipo as pt
    ids = {o.elemento_id for v in snap.vinculos for o in v.origem if o.papel == "apoio"}
    ids |= {o.elemento_id for b in snap.barras if b.tipo == "elo_rigido" for o in b.origem}
    barras = {b.id: b for b in snap.barras}
    # GR.13: o pilar que nasce numa viga da planta, pela seção do 1º lance (o P16 da Transição no GRE0003 do TQS)
    nascendo = {o.elemento_id for c in getattr(snap, "cargas_concentradas", ()) or () if _do_pilar_nascendo(c, barras)
                for o in c.origem}
    saida = []
    for pilar in getattr(edificio, "pilares", []):
        if pilar.id in nascendo:
            try:
                from estructo.analitico.pilares_nascendo import trechos_do_pilar
                t = trechos_do_pilar(edificio, pilar)[0]
                p = pt.ler(pilar, t.topo.pavimento_id, t.topo.indice)
                saida.append([tuple(map(float, q)) for q in contorno_do_pilar(p, p.lance(t.topo.pavimento_id))])
            except (AttributeError, ValueError, TypeError, IndexError):
                pass                          # sem lance legível: o desenho segue sem o contorno
            continue
        if pilar.id not in ids:
            continue
        try:
            p = pt.ler(pilar, pavimento_id, ocorrencia)
            lance = p.lance(pavimento_id)
            if lance is None:
                continue
            saida.append([tuple(map(float, q)) for q in contorno_do_pilar(p, lance, topo=True)])
        except (AttributeError, ValueError, TypeError):
            continue                          # pilar sem lance legível na planta: o desenho segue sem o contorno
    return saida


def com_pilares_nascendo(projeto, edificio, snap: ct.AnalysisSnapshot, pavimento_id: str, ocorrencia: int = 1,
                         grelha_do_global: ct.AnalysisSnapshot | None = None) -> ct.AnalysisSnapshot:
    """GR.13: a grelha do desenho com a carga dos pilares que nascem em viga na planta, a mesma das vigas: a da grelha
    do último processamento global (`grelha_do_global`, pela normal do pórtico, D-2335) ou, sem ela, a da descida das
    grelhas de cima (`vigas.processamento.grelha_carregada`, D-995). Só essas cargas entram (as outras são as da
    grelha carregada, como antes)."""
    from estructo.analitico import pilares_nascendo as pn
    if not pn.nascendo_na_planta(edificio, pavimento_id, ocorrencia, ("Viga",)) and \
            not pn.tirantes_na_planta(edificio, pavimento_id, ocorrencia):
        return snap
    fonte = grelha_do_global
    if fonte is None:
        from estructo.vigas import processamento as vp
        try:
            fonte = vp.grelha_carregada(projeto, edificio, pavimento_id, ocorrencia)
        except ValueError:
            return snap                               # grelha de cima que não monta: o desenho segue sem o rótulo
    barras = {b.id: b for b in snap.barras}
    novas = [c for c in fonte.cargas_concentradas if _do_pilar_nascendo(c, barras)]
    return replace(snap, cargas_concentradas=(*snap.cargas_concentradas, *novas)) if novas else snap


def desenho_do_pavimento(projeto, edificio, pavimento_id: str, ocorrencia: int = 1,
                         grelha_do_global: ct.AnalysisSnapshot | None = None) -> DesenhoGrelha:
    """O desenho da grelha do pavimento (a grelha carregada do Modelo IV, `grelha.carregada`, com a carga dos pilares
    que nascem em viga, GR.13)."""
    from estructo.analitico import grelha
    snap = grelha.carregada(projeto, edificio, pavimento_id, ocorrencia)
    snap = com_pilares_nascendo(projeto, edificio, snap, pavimento_id, ocorrencia, grelha_do_global)
    pav = next((p for p in getattr(edificio, "pavimentos", []) if p.id == pavimento_id), None)
    nomes = {v.id: v.nome for v in getattr(pav, "vigas", []) or []}
    rampas = lajes_inclinadas(edificio, pavimento_id, ocorrencia)          # GR.9: barras nos níveis 84/85/86
    d = montar(snap, pilares_da_planta(edificio, pavimento_id, snap, ocorrencia), nomes_vigas=nomes,
               lajes_inclinadas=rampas)
    # GR.7: como o GRE####.DWG do TQS, um desenho só com as grelhas dos pisos auxiliares da planta, cada laje nos
    # níveis do seu piso (`niveis_do_piso`); os pilares só uma vez
    try:
        niveis = grelha.niveis_da_planta(edificio, pavimento_id, ocorrencia)
    except (StopIteration, AttributeError, TypeError):
        niveis = [0]
    for k in (n for n in niveis if n > 0):
        juntar(d, montar(grelha.carregada(projeto, edificio, pavimento_id, ocorrencia, k), nomes_vigas=nomes,
                         piso_auxiliar=k, lajes_inclinadas=rampas))
    # GR.8: o contorno livre das lajes de cada piso (o que não corre sobre viga) no nível 240, como o TQS
    for k in niveis:
        for a, b in grelha.bordas_livres(projeto, edificio, pavimento_id, ocorrencia, k):
            d.linhas.append(Linha(N_BALANCO, a, b))
    return d


def juntar(d: DesenhoGrelha, outro: DesenhoGrelha) -> DesenhoGrelha:
    """Acrescenta a `d` as entidades de `outro` (GR.7: a grelha de um piso auxiliar no desenho do pavimento)."""
    d.linhas += outro.linhas
    d.circulos += outro.circulos
    d.textos += outro.textos
    d.elipses += outro.elipses
    return d


# --- saídas ---------------------------------------------------------------------------------------------------------
def para_documento(d: DesenhoGrelha, nome: str = "Desenho da grelha"):
    """O desenho como `DocumentoDesenho` (tipo «grelha_tqs», níveis do TQS travados: a tela só mostra) para a vista
    de desenho do Estructo; textos em mm de papel na escala 1:`ESCALA`."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    niveis = [dd.NivelDesenho(n, NIVEIS.get(n, (f"Nível {n}", 7))[0], True, True) for n in d.niveis_usados()]
    doc = dd.DocumentoDesenho(tipo=TIPO, nome=nome, escala=ESCALA, niveis=niveis, aplicacao={"tipo": TIPO})
    for ln in d.linhas:
        doc.objetos.append(dd.ObjetoDesenho(ln.nivel, dt.Primitiva("Linha", [tuple(ln.a), tuple(ln.b)])))
    for c in d.circulos:
        doc.objetos.append(dd.ObjetoDesenho(c.nivel, dt.Primitiva("Círculo", [tuple(c.centro)], raio=c.raio)))
    for e in d.elipses:
        pts = [(e.centro[0] + e.rx * math.cos(2 * math.pi * i / 32), e.centro[1] + e.ry * math.sin(2 * math.pi * i / 32))
               for i in range(33)]
        doc.objetos.append(dd.ObjetoDesenho(e.nivel, dt.Primitiva("Polilinha", pts)))
    for t in d.textos:
        doc.objetos.append(dd.ObjetoDesenho(t.nivel, anotacao=DesenhoPlanta(
            "Texto", pontos=[tuple(t.p)], texto=t.texto, altura_texto=t.altura * 1000.0 / ESCALA, angulo=t.angulo)))
    return doc


def gravar_dxf(d: DesenhoGrelha, caminho) -> None:
    """DXF como o que o TQS exporta do GRE####.DWG: camada = número do nível, cor da camada = a do nível, em m."""
    import ezdxf
    dxf = ezdxf.new("R2000")
    for n in d.niveis_usados():
        dxf.layers.add(str(n), color=cor_do_nivel(n))
    msp = dxf.modelspace()
    for ln in d.linhas:
        msp.add_line(ln.a, ln.b, dxfattribs={"layer": str(ln.nivel)})
    for c in d.circulos:
        msp.add_circle(c.centro, c.raio, dxfattribs={"layer": str(c.nivel)})
    for e in d.elipses:
        maior, razao = ((e.rx, 0.0), e.ry / e.rx) if e.rx >= e.ry else ((0.0, e.ry), e.rx / e.ry)
        msp.add_ellipse((*e.centro, 0.0), (*maior, 0.0), razao, dxfattribs={"layer": str(e.nivel)})
    for t in d.textos:
        msp.add_text(t.texto, dxfattribs={"layer": str(t.nivel), "height": t.altura, "insert": t.p,
                                          "rotation": math.degrees(t.angulo)})
    dxf.saveas(str(caminho))
