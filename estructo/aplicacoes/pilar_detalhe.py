"""Detalhamento do pilar no modelo definitivo do escritório (DXF «DET-PILARES» enviado pelo Eng. Rodrigo em 15/11/2026
15h41 Cuiabá, guardado só na pasta privada do projeto, nunca no repositório). Sem Qt.

Pedido: «siga estritamente as regras de detalhamento deste modelo para pilares (com lance isolado) e com prumada inteira
(deixe como critério a escolha dos dois modelos) [...] inclusive as layers, cores do DXF, formato do estribo, estilo de
cota da faixa de estribos, posição da quebra de linha do texto, hachuras, tamanho de texto, símbolos dos ferros»; e «a
seção do pilar retangular sempre aparece com a maior dimensão na horizontal, com o estribo abaixo ou na lateral (deixe
a posição do estribo configurável)».

As medidas abaixo são as do modelo, em cm de papel (o DXF do modelo está em cm de papel), na notação `docs/desenho/
MODELO-DETALHE-PILARES.md`. O documento fica na escala da elevação E (o modelo usa 1:50 no lance isolado e 1:35 na
prumada); a seção e os croquis, na escala S (1:25), entram com as medidas multiplicadas por E/S. Coordenadas em m: x da
coluna do pilar (0 no canto esquerdo da seção), y na cota do edifício (a elevação).

Camadas (pelos nomes dos níveis, `saida_folha.categoria_do_nivel`): barras e croquis em FERRO (160), estribo e grampos
na seção em FERROLONG (4), barras cortadas e símbolos em LINHACOTA (3), hachura em SOLID na HACHURA (9), contorno,
cotas, faixa e textos em TEXTARM (50), níveis, moldura e o contorno tracejado da seção do lance de cima em INDICACAO
(1), título em TITULOS (124).
"""
from __future__ import annotations

from estructo.desenho import estilos_cota as ec
from estructo.desenho.titulos import TITULO_DETALHE_MM
import math
from contextlib import contextmanager
from functools import wraps
from dataclasses import dataclass, replace
from itertools import pairwise

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro
from estructo.desenho.ferros import BITOLAS, texto_bitola
from estructo.modelo.elementos import DesenhoPlanta
from estructo.pilares import armacao as ar
from estructo.tqs import so_tqs

MODELO_LANCE = "Lance isolado"
MODELO_PRUMADA = "Prumada inteira"
MODELOS = (MODELO_LANCE, MODELO_PRUMADA)
ESTRIBO_ABAIXO = "Abaixo da seção"
ESTRIBO_AO_LADO = "Ao lado da seção"
POSICOES_ESTRIBO = (ESTRIBO_ABAIXO, ESTRIBO_AO_LADO)

N_FERRO, N_TEXTOS, N_TITULO, N_BARRA_CORTE = 220, 221, 222, 224
N_INDICACAO, N_PILAR, N_NA_SECAO, N_SECAO_ACIMA = 227, 228, 230, 231
# 16/11/2026: as medidas e as chamadas do estribo e dos grampos desenhados à parte, num nível próprio (na tela saem
# amarelas, como os textos dos ferros; no DXF do escritório a categoria é a mesma dos textos, camada TEXTARM)
N_TEXTOS_ARMACAO = 229
NIVEIS = ((N_FERRO, "Armaduras"), (N_TEXTOS, "Cotas e textos"), (N_TITULO, "Título"),
          (N_BARRA_CORTE, "Barras cortadas"), (N_INDICACAO, "Indicação dos níveis e moldura"),
          (N_PILAR, "Pilar (seção)"), (N_NA_SECAO, "Estribos e grampos na seção"),
          (N_SECAO_ACIMA, "Indicação da seção do lance de cima (tracejada TQS)"),
          (N_TEXTOS_ARMACAO, "Textos de armação"))
ACO_FERRO = {"CA-50": "50A", "CA-60": "60A"}

# ------------------------------------------------------------------------------------------- medidas do modelo (cm)
T = 0.2                      # altura dos textos do detalhe; o avanço de cada palavra é T × (letras + 1)
T_TITULO = TITULO_DETALHE_MM / 10.0     # cm; ponto único `desenho.titulos` (4 mm)
COMPOSTAS = ("L", "U", "T", "poligonal")     # seções de vários estribos; a «poligonal» só lida do desenho do TQS (T.7f)
FOLGA_BARRA_LIDA = 0.006     # m: barra do desenho do TQS a até 6 mm do eixo junto do estribo é barra encostada nele
R_BARRA = 0.05               # barra cortada: círculo de 1 mm de diâmetro, qualquer bitola
# cota: o estilo dos detalhes (`estilos_cota.DETALHE`, mm de papel → cm): linha de cota a 0,3, chamada a 0,2 do objeto,
# passa 0,18, tique 45° de 0,15 e a base do texto a 0,1 da linha (1 mm, regra de 22-23/11/2026; o modelo tinha 0,06)
COTA_AFAST, COTA_GAP, COTA_ALEM, TIQUE = (ec.DETALHE.afastamento_linha_mm / 10, ec.DETALHE.afastamento_origem_mm / 10,
                                          ec.DETALHE.alem_mm / 10, ec.DETALHE.simbolo_mm / 10)
COTA_TEXTO = ec.DETALHE.afastamento_texto_mm / 10
LEGENDA_1, LEGENDA_PASSO = 0.58, 0.35   # base da 1ª chamada das longitudinais abaixo da seção e o passo entre elas
CROQUI_GAP = 0.25            # da base da última chamada da seção ao topo da medida do croqui
CHAMADA_CROQUI = 0.3         # base da chamada abaixo do croqui e o passo da segunda linha
CROQUI_RECUO = 0.05          # início da chamada do croqui depois do canto esquerdo
ANG_GANCHO = 120.0           # perna inclinada do gancho do estribo no croqui (graus)
PROJ_MAX = 0.4               # projeção horizontal máxima do trecho reto inclinado (P13)
MEDIDA_DIST = 0.1            # base da medida do lado comprido acima do croqui
MEDIDA_INCLINADA = 0.2       # centro da medida do lado curto, para fora da perna inclinada
GRAMPO_AFAST = 0.6           # croqui do grampo à direita da seção (lance isolado)
GRAMPO_CHAMADA, LINHA2 = 0.33, 0.3   # base da 1ª linha da chamada do grampo, depois do lado das pontas; 2ª linha
GRAMPO_CHAMADA_ABAIXO = 0.74 # início da chamada do grampo abaixo do pé dele
FUNDO_GRUPO = 0.4            # o grupo da seção vai até a base da última chamada menos isto (centragem no lance)
TOPO_GRUPO = 0.18            # na prumada, o grupo não passa do nível de cima menos isto
# textos afastados das linhas de ferro e da faixa (regra geral do Eng. Rodrigo, 22/11/2026, 20h57 Cuiabá): no mínimo
# 1 mm de papel livre entre a linha e as letras (o modelo P7 tinha 0,6 e 0,4 mm na faixa e 1 mm na barra)
CHAMADA_BARRA = 0.4          # base da chamada da barra em pé, à direita dela (letras de 0,2: 2 mm livres)
INICIO_CHAMADA_BARRA = 0.9   # a chamada da barra começa acima do nível de baixo
SIMBOLO = 0.2                # símbolo da barra: antes da chamada (elevação) ou da legenda (seção)
PASSO_BARRAS = 0.7           # barras de posições diferentes no mesmo lance
FAIXA_DEPOIS_BARRA = 1.2     # linha da faixa à direita da última barra
FAIXA_A, FAIXA_B = -0.12, 0.32   # bases das duas linhas do texto da faixa (uma de cada lado da linha): 1,2 mm livres
FAIXA_CENTRO = -0.08         # centro do texto da faixa abaixo do meio do lance
FOLGA_FAIXA_NIVEL = 0.1      # texto da faixa a 1 mm das linhas dos níveis
FAIXA_LINHA = FAIXA_B - FAIXA_A  # entre as linhas do texto da faixa (a 2ª linha da direita no lance curto)
COTA_BARRA = 0.45            # linha de cota do embutimento (e da espera) à esquerda da barra
RECUO_TITULO = 0.3           # título alinhado à esquerda, isto para dentro da moldura (23/11/2026)
FOLGA_TITULO = 0.4           # do topo das letras do título à linha de cima da moldura (23/11/2026)


@dataclass(frozen=True)
class Estilo:
    """O que muda entre os dois modelos (prumada = 1,25 × nas setas e 1,5 × nos níveis)."""
    pe_direito: float        # texto do pé-direito
    seta: float              # fator das setas (0,6 de comprimento, 0,24 × 0,08 de ponta, 0,7 do meio)
    nivel: float             # fator da marca do nível (0,8 de linha, triângulo de 0,3 × 0,2)
    nome_nivel: float        # texto do nome do nível
    nome_dy: float           # base do nome acima do nível
    nivel_a_seta: float      # começo da linha do nível à esquerda da seta do pé-direito
    faixa_a_borda: float     # fim da linha do nível (e da moldura) à direita da faixa
    escala_texto: float      # texto da escala: 0,2 = 2 mm impresso (Eng. Rodrigo, 19/11/2026)
    moldura_esq: float       # moldura à esquerda da seção


ESTILOS = {
    MODELO_LANCE: Estilo(pe_direito=0.2, seta=1.0, nivel=1.0, nome_nivel=0.2, nome_dy=0.26, nivel_a_seta=0.4,
                         faixa_a_borda=0.9, escala_texto=0.2, moldura_esq=0.68),
    MODELO_PRUMADA: Estilo(pe_direito=0.25, seta=1.25, nivel=1.5, nome_nivel=0.3, nome_dy=0.39, nivel_a_seta=0.7,
                           faixa_a_borda=1.0, escala_texto=0.2, moldura_esq=0.71),
}
PRUMADA_BARRA = 2.42         # barras à direita da seta do pé-direito (prumada)
PRUMADA_ALTERNA = 0.4        # barras de lances vizinhos (prumada)
PRUMADA_NIVEL = 3.98         # começo da linha do nível depois do canto esquerdo da seção (prumada)


def _vezes(grupos: int, quantidade: int) -> str:
    """«2x31» com dois grampos na seção; com um só, «31», como o TQS (P1 do Mod-Padrão, Eng. Rodrigo 24/11/2026)."""
    return f"{grupos}x{quantidade}" if grupos > 1 else str(quantidade)


def _q_grampo(p_g, la, grupos: int, q_est: int) -> int:
    """Grampos de cada um dos `grupos` no lance: os da posição no lance; na armação do TQS incluem os da fundação
    (P1 do Mod-Padrão: «31 N4» com 28 camadas no lance e 3 na fundação)."""
    try:
        q = p_g.quantidades[p_g.lances.index(la.nivel)]
    except (ValueError, IndexError):
        return q_est
    return q // grupos if grupos and q % grupos == 0 else q_est


def largura(texto: str, h: float = T) -> float:
    """Largura de um texto no modelo: h por letra menos 0,2 h (medido nas cotas: «30» 0,36; «120» 0,56)."""
    return h * (len(texto) - 0.2)


def avanco(texto: str, h: float = T) -> float:
    """Da palavra à seguinte, na chamada: h por letra mais um espaço de h («12 N1 ø 16»: 0,6, 0,6, 1,0)."""
    return h * (len(texto) + 1)


def comprimento_linha(palavras, h: float = T) -> float:
    return sum(avanco(p, h) for p in palavras) - h


# T.7l (Eng. Rodrigo, 01/01/2027): a seção igual de lances seguidos desenhada uma vez (critério `pilares_secoes_iguais`)
SECOES_EM_TODOS = "Repetir em todos os lances"
SECOES_GRANDES = "Agrupar quando não cabem na altura do lance"
SECOES_AGRUPADAS = "Agrupar sempre"
SECOES_IGUAIS = (SECOES_EM_TODOS, SECOES_GRANDES, SECOES_AGRUPADAS)
ETIQUETA_LANCES = 0.25      # altura do «Lances 3 - 6» acima da seção (cm de papel)


def gancho_cm(phi_t_mm: float) -> float:
    """Perna reta do gancho do estribo no desenho: max(7 cm, 10φ) (φ5 e φ6.3: 7; φ8: 8, no modelo)."""
    return max(7.0, phi_t_mm)


def raio_dobra_cm(phi_t_mm: float) -> float:
    """Raio das dobras do gancho no desenho: 2,5 φ (φ5: 1,25 cm; φ6.3: 1,575; φ8: 2, no modelo)."""
    return 2.5 * phi_t_mm / 10.0


# --------------------------------------------------------------------------------------------------------- desenho
class _Det:
    """Os objetos de um detalhe em montagem: o que se escreve em cm de papel vira m do documento."""

    def __init__(self, E: int, S: int, estilo: Estilo):
        self.E, self.S, self.estilo = E, S, estilo
        self.m = E / 100.0                     # m do documento por cm de papel
        self.objetos: list = []
        self.barras_secao: dict = {}           # id do símbolo da barra na seção → lance e índices (editor, 22/11)
        self.nascem_secao: list = []           # ids dos círculos ⌀ (barras do lance de cima): fora da verificação
        # o ferro como conjunto (pedido do Eng. Rodrigo, 23/11/2026): a chave («N1») que os objetos criados levam
        self.conjunto: str = ""
        self.lances: list[list[str]] = []      # ids das peças dos ferros de cada lance (T.7b)
        self.secoes_agrupadas: list = []       # [primeiro, último] lance (de `lances`) de cada seção que vale para vários (T.7l)
        self.barras_do_corte: dict = {}        # lance → {id do ferro: comprimento desenhado, m} das barras que o corte mostra (T.7g)

    def lance_pronto(self, n: int) -> None:
        """As peças desenhadas do objeto `n` em diante são de um lance: a posição que se repete nos lances tem a
        chamada de cada um, e a altura não diz de qual é (emenda alternada, lance curto)."""
        self.lances.append([o.id for o in self.objetos[n:] if o.conjunto or o.ferro is not None])

    def corte_pronto(self, la, barras) -> None:
        """T.7g: os ferros da elevação que somam as barras do corte do lance, para o editor avisar quando a quantidade muda e o
        corte não. Quando nenhuma soma fecha (barra que vem inteira do lance de baixo), o lance fica sem o vínculo."""
        lance = getattr(la, "lance_id", "") or la.nivel
        n = sum(v["lance"] == lance for v in self.barras_secao.values())
        com_id = [b for b in barras if b.ferro_id]
        for grupo in ([b for b in com_id if b.pos.tipo not in ("arranque", "chumbador")],
                      [b for b in com_id if b.pos.tipo != "chumbador"], com_id):
            if n and sum(b.q for b in grupo) == n:
                ys = {o.id: [p[1] for p in o.ferro.pontos] for o in self.objetos if o.ferro is not None}
                self.barras_do_corte[lance] = {b.ferro_id: max(ys[b.ferro_id]) - min(ys[b.ferro_id]) for b in grupo}
                return

    def p(self, v_cm: float) -> float:
        return v_cm * self.m

    def sec(self, v_m: float) -> float:
        """Medida real (m) na seção ou no croqui, em cm de papel."""
        return v_m * 100.0 / self.S

    def _add(self, nivel, primitiva=None, anotacao=None, ferro=None):
        self.objetos.append(dd.ObjetoDesenho(nivel=nivel, primitiva=primitiva, anotacao=anotacao, ferro=ferro,
                                             conjunto=self.conjunto))

    @contextmanager
    def no_conjunto(self, *chaves):
        """Os objetos criados dentro do bloco são do conjunto das posições dadas («N1», ou N1 e N4 juntas); sem
        chave (None, ""), soltos."""
        antes = self.conjunto
        from estructo.desenho.comandos_documento import chave_conjunto
        self.conjunto = chave_conjunto(*chaves)
        try:
            yield
        finally:
            self.conjunto = antes

    # tudo em cm de papel a partir daqui
    def linha(self, nivel, a, b):
        self._add(nivel, primitiva=Primitiva("Linha", [self.pt(a), self.pt(b)]))

    def poli(self, nivel, pontos, fechada=False):
        self._add(nivel, primitiva=Primitiva("Polilinha", [self.pt(q) for q in pontos], fechada=fechada))

    def circulo(self, nivel, c, r):
        self._add(nivel, primitiva=Primitiva("Círculo", [self.pt(c)], raio=self.p(r)))

    def arco(self, nivel, c, r, de_graus, ate_graus):
        varre = (ate_graus - de_graus) % 360.0 or 360.0
        self._add(nivel, primitiva=Primitiva("Arco", [self.pt(c)], raio=self.p(r), inicio=math.radians(de_graus),
                                             varredura=math.radians(varre)))

    def texto(self, nivel, texto, ins, h=T, graus=0.0):
        """TEXT pelo canto de baixo à esquerda (a inserção do modelo), na altura h (cm de papel)."""
        self._add(nivel, anotacao=DesenhoPlanta(tipo="Texto", pontos=[self.pt(ins)], texto=texto,
                                                altura_texto=h * 10.0, angulo=math.radians(graus),
                                                fonte="Romans"))

    def palavras(self, nivel, palavras, ins, h=T, graus=0.0):
        """Uma palavra por TEXT, como no modelo, avançando `avanco` na direção do texto."""
        c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
        x, y = ins
        for w in palavras:
            self.texto(nivel, w, (x, y), h, graus)
            a = avanco(w, h)
            x, y = x + c * a, y + s * a

    def pt(self, q):
        return (q[0] * self.m, q[1] * self.m)

    def ferro(self, ferro: Ferro):
        ferro.pontos = [self.pt(q) for q in ferro.pontos]
        if ferro.arcos:
            ferro.arcos = [[i, r * self.m] for i, r in ferro.arcos]
        self._add(N_FERRO, ferro=ferro)
        return ferro

    # ----------------------------------------------------------------------------------------------- peças do modelo
    def cota(self, a, b, lado, valor: str, fora: str = "b", nivel: int = N_TEXTOS, afastamento: float | None = None,
             origem: float | None = None, nivel_linha: int | None = None):
        """Cota do modelo entre a e b (cm de papel), do lado `lado` (normal unitária para fora), no estilo de cota dos
        detalhes (`desenho.estilos_cota.DETALHE`, o desta cota da seção, escolhido pelo Eng. Rodrigo em 06/12/2026 para
        todo detalhe): linhas de chamada a 0,2 do objeto passando 0,18 da linha de cota (a 0,3), linha passando 0,18
        das chamadas, tiques de 0,15 a 45° e o texto a 0,1 da linha, no meio, do lado de fora. Cota curta: o texto
        depois da ponta `fora` ("a" ou "b"). `nivel_linha`: nível só da linha de cota (a da ponta solta da viga fica
        tracejada, Eng. Rodrigo 06/12/2026)."""
        c = ec.em_tracos(a, b, lado, valor, 0.1, afastamento=afastamento, origem=origem, fora=fora)
        for i, (p, q) in enumerate(c.linhas):
            self.linha(nivel if i or nivel_linha is None else nivel_linha, p, q)
        self.texto(nivel, valor, c.insercao, c.altura, c.angulo)

    def simbolo(self, c, tipo: str):
        """Símbolo da barra (LINHACOTA), na convenção do escritório («Convenção armadura longitudinal», Eng. Rodrigo,
        19/11/2026): ○ continua, ● morre (termina no lance; círculo cheio de 9 cordas a 45°), ⌀ com seta nasce (o
        círculo cortado por uma diagonal a 45° que sai dele para cima à direita, com a ponta de seta) e ◇ engarrafa."""
        if tipo == "engarrafa":
            r = R_BARRA * 1.3
            pts = [(c[0], c[1] + r), (c[0] + r, c[1]), (c[0], c[1] - r), (c[0] - r, c[1]), (c[0], c[1] + r)]
            for a, b in zip(pts, pts[1:]):
                self.linha(N_BARRA_CORTE, a, b)
            return
        self.circulo(N_BARRA_CORTE, c, R_BARRA)
        if tipo == "nasce":
            self.nascem_secao.append(self.objetos[-1].id)
        if tipo == "cheia":
            for i in range(9):
                d = -0.04 + 0.01 * i
                meia = math.sqrt(max(R_BARRA ** 2 - d * d, 0.0))
                fx, fy = c[0] + d * math.sqrt(0.5), c[1] - d * math.sqrt(0.5)
                k = meia * math.sqrt(0.5)
                self.linha(N_BARRA_CORTE, (fx - k, fy - k), (fx + k, fy + k))
        elif tipo == "nasce":
            u = math.sqrt(0.5)
            a = (c[0] - R_BARRA * 1.2 * u, c[1] - R_BARRA * 1.2 * u)
            b = (c[0] + R_BARRA * 2.0 * u, c[1] + R_BARRA * 2.0 * u)
            self.linha(N_BARRA_CORTE, a, b)
            # ponta de seta: dois traços de 0,6 R a ±25° para trás da direção da diagonal (45°)
            for ang in (45.0 + 180.0 - 25.0, 45.0 + 180.0 + 25.0):
                t = math.radians(ang)
                self.linha(N_BARRA_CORTE, b, (b[0] + 0.6 * R_BARRA * math.cos(t), b[1] + 0.6 * R_BARRA * math.sin(t)))


# ----------------------------------------------------------------------------------------------------- geometria
def croqui_estribo(W: float, H: float, r: float, g: float, em_pe: bool = False):
    """Croqui do estribo (cm de papel, canto de baixo à esquerda na origem): pontos do eixo, vértices com arco e a perna
    inclinada (início, ângulo em graus). Deitado (lado comprido W na horizontal): ponta, V, BL, BR, TR, TL, fim; a perna
    inclinada sai de BL a 120° (ou menos, se o trecho reto dela passar de 0,4 de projeção horizontal, P13) com o
    comprimento do lado curto H até o vértice V, e a ponta sai de V a θ − 90° com g + r; o lado curto fecha em TL com
    arco e desce g + r. Arcos de raio r só em V e TL; os outros cantos vivos. Em pé (W na vertical): o espelho
    (u, v) → (H − v, W − u), como o N2 do P5."""
    reto = H - r
    th = ANG_GANCHO
    if reto * abs(math.cos(math.radians(th))) > PROJ_MAX:
        th = math.degrees(math.acos(-PROJ_MAX / reto))
    t = math.radians(th)
    V = (H * math.cos(t), H * math.sin(t))
    tp = t - math.pi / 2
    ponta = (V[0] + (g + r) * math.cos(tp), V[1] + (g + r) * math.sin(tp))
    pts = [ponta, V, (0.0, 0.0), (W, 0.0), (W, H), (0.0, H), (0.0, H - g - r)]
    perna = ((0.0, 0.0), th)
    if em_pe:
        esp = lambda q: (H - q[1], W - q[0])          # noqa: E731
        pts = [esp(q) for q in pts]
        # direção (cos θ, sin θ) espelhada: (−sin θ, −cos θ) → ângulo 270° − θ (150° no N2 do P5)
        perna = (esp(perna[0]), (270.0 - th) % 360.0)
    return pts, [[1, r], [5, r]], perna


def grampo_em_pe(x_cheio: float, y0: float, L: float, r: float, perna: float):
    """Grampo em pé (cm de papel): o lado inteiro em x_cheio (à esquerda), as pontas à direita voltando `perna`, de y0 a
    y0 + L (medida externa). Vértices dos cantos com arco r."""
    xr = x_cheio + 2 * r
    pts = [(xr, y0 + L - r - perna), (xr, y0 + L), (x_cheio, y0 + L), (x_cheio, y0), (xr, y0), (xr, y0 + r + perna)]
    return pts, [[1, r], [2, r], [3, r], [4, r]]


def grampo_deitado(x0: float, y_cheio: float, L: float, r: float, perna: float):
    """Grampo deitado: o lado inteiro embaixo (y_cheio), as pontas em cima voltando `perna` (o N3 do P5)."""
    yt = y_cheio + 2 * r
    pts = [(x0 + r + perna, yt), (x0, yt), (x0, y_cheio), (x0 + L, y_cheio), (x0 + L, yt), (x0 + L - r - perna, yt)]
    return pts, [[1, r], [2, r], [3, r], [4, r]]


def palavras_bitola(phi_mm: float) -> str:
    return f"ø {texto_bitola(phi_mm)}"


# ------------------------------------------------------------------------------------------------ dados do lance
@dataclass
class _Barra:
    """Uma posição longitudinal desenhada num lance: a posição, a quantidade, o símbolo («aberta», «cheia», «nasce»),
    o pé (m, cota do edifício) e, quando há, a cota à esquerda (embutimento ou descida da espera, m) e o gancho (cm)."""
    pos: object
    q: int
    simbolo: str
    pe: float
    cota_esq: float | None = None
    gancho_cm: int = 0
    nivel_cota: float | None = None    # a outra ponta da cota à esquerda (m)
    gancho_topo_cm: int = 0            # tirante (fatia 7): a dobra no topo da viga de cima
    ferro_id: str = ""                 # o objeto da barra no desenho (T.7g)
    tirante: bool = False              # tirante (fatia 7): as dobras longas afastam a faixa dos estribos
    traspasse_cm: int = 0              # tirante (fatia 7): o traspasse acima do nível de cima, cotado
    repete_pe: bool = False            # FR.2b: arranque do grupo alternado; gancho e embutimento já cotados no outro
    continua: bool = False             # a mesma barra do lance de baixo passando (T.10c2): só na seção, sem nova elevação
    afasta_cota: float = 0.0           # prumada: a cota à esquerda além da barra do lance de baixo (cm de papel)


def _n(*itens) -> list:
    """As chaves de conjunto («N1») das posições ou barras dadas (as sem número ficam de fora)."""
    chaves = []
    for it in itens:
        pos = getattr(it, "pos", it)
        num = getattr(pos, "numero", None)
        if num is not None and f"N{num}" not in chaves:
            chaves.append(f"N{num}")
    return chaves


def _do_conjunto(chaves):
    """Decorador: o que a função desenha no `_Det` (1º argumento) é do conjunto das chaves que `chaves` tira dos outros
    argumentos (o ferro como conjunto, pedido do Eng. Rodrigo de 23/11/2026)."""
    def deco(f):
        @wraps(f)
        def g(d, *a, **k):
            with d.no_conjunto(*chaves(*a, **k)):
                return f(d, *a, **k)
        return g
    return deco


def _folga_das_dobras(barras, E: int) -> float:
    """cm de papel a mais entre a última barra e a linha da faixa dos estribos para as dobras do tirante (fatia 7) não
    cruzarem a faixa nem chegarem à escala: só no tirante."""
    tir = [b for b in barras if b.tirante]
    if not tir:
        return 0.0
    g = max(max(b.gancho_cm, b.gancho_topo_cm) for b in tir)
    return max(0.0, g / E + 0.4 - FAIXA_DEPOIS_BARRA)


def _sem_par(baixo, cima, n: int) -> list[int]:
    """Índices das `n` barras de `baixo` sem par em `cima`: cada barra de cima fica com a de baixo mais próxima ainda
    livre (cantos primeiro, na ordem dada); sobram as que morrem. Simétrico quando os arranjos são simétricos."""
    livres = list(range(len(baixo)))
    for x, y in cima:
        if len(livres) <= n:
            break
        k = min(livres, key=lambda j: ((baixo[j][0] - x) ** 2 + (baixo[j][1] - y) ** 2, j))
        livres.remove(k)
    return livres[:n]


def _secao_deitada(la, arranjo):
    """(B, H, nx, ny, girada) da seção retangular com a maior dimensão na horizontal (pedido de 15/11/2026); a da peça
    pré-moldada fica como na planta e na fôrma ao lado (`como_na_planta`, PRE.16b)."""
    nx, ny = arranjo
    if not getattr(la, "como_na_planta", False) and la.h > la.b + 1e-12:
        return la.h, la.b, ny, nx, True
    return la.b, la.h, nx, ny, False


def _grampo_inclinado(d, a, b, r: float, perna: float, n: int = 10) -> None:
    """Grampo na seção ligando as barras a e b (cm de papel), como o em pé (perna longa por fora, ganchos voltando),
    girado na direção a → b."""
    L = math.dist(a, b)
    if L < 1e-9:
        return
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    nr = (t[1], -t[0])

    def p(u, w):
        return (a[0] + w * t[0] + u * nr[0], a[1] + w * t[1] + u * nr[1])
    pts = [p(r, L - perna), p(r, L)]
    pts += [p(r * math.cos(math.pi * k / n), L + r * math.sin(math.pi * k / n)) for k in range(1, n + 1)]
    pts += [p(-r, 0.0)]
    pts += [p(r * math.cos(math.pi + math.pi * k / n), r * math.sin(math.pi + math.pi * k / n)) for k in range(1, n + 1)]
    pts += [p(r, perna)]
    d.poli(N_NA_SECAO, pts)


def _indice_na_face(v: float, eixos) -> int:
    """O índice da abscissa (ou ordenada) `v` entre os eixos das barras (a mais perto); as barras do meio das faces
    perpendiculares ficam no cobrimento (`di`), perto do 0 ou do último."""
    return min(range(len(eixos)), key=lambda m: abs(eixos[m] - v))


def _pontos_barras(B, H, nx, ny, c, phi_t_mm, phi_mm, phi_c_mm, tangente: float | None = None):
    """Eixos das barras (m, canto de baixo à esquerda da seção na origem): os cantos com a bitola de canto, as do meio
    igualmente espaçadas entre os eixos dos cantos, encostadas no estribo (como o `ArranjoRetangular.barras`). Devolve
    (cantos, meios). `tangente` (m): no desenho, o símbolo da barra (círculo de raio fixo no papel) fica tangente por
    dentro à linha do estribo, desenhada no cobrimento: eixo a c + raio do símbolo da face (pedido do Eng. Rodrigo,
    19/11/2026, como nas vigas)."""
    d = c + phi_t_mm / 1000.0 + phi_c_mm / 2000.0
    di = c + phi_t_mm / 1000.0 + phi_mm / 2000.0
    if tangente is not None:
        d = di = c + tangente
    xs = [d + i * (B - 2 * d) / (nx - 1) for i in range(nx)]
    ys = [d + j * (H - 2 * d) / (ny - 1) for j in range(ny)]
    cantos = [(x, y) for y in (ys[0], ys[-1]) for x in (xs[0], xs[-1])]
    meios = [(x, y) for y in (di, H - di) for x in xs[1:-1]] + [(x, y) for x in (di, B - di) for y in ys[1:-1]]
    return cantos, meios, xs, ys


def _mover(objetos, dx: float, dy: float) -> None:
    """Translada (m) primitivas, anotações e ferros (sem a faixa, que é posta depois, na elevação)."""
    for o in objetos:
        if o.primitiva is not None:
            o.primitiva.pontos = [(px + dx, py + dy) for px, py in o.primitiva.pontos]
        elif o.anotacao is not None:
            o.anotacao.pontos = [(px + dx, py + dy) for px, py in o.anotacao.pontos]
        elif o.ferro is not None:
            o.ferro.pontos = [(px + dx, py + dy) for px, py in o.ferro.pontos]


def caixa_de(objetos, m: float):
    """Caixa (m) dos objetos com os textos pela altura e a largura do modelo (`largura`)."""
    xs, ys = [], []
    for o in objetos:
        if o.primitiva is not None:
            p = o.primitiva
            if p.tipo in ("Círculo", "Arco"):
                (cx, cy), r = p.pontos[0], p.raio
                xs += [cx - r, cx + r]
                ys += [cy - r, cy + r]
            else:
                xs += [q[0] for q in p.pontos]
                ys += [q[1] for q in p.pontos]
        elif o.ferro is not None:
            xs += [q[0] for q in o.ferro.pontos]
            ys += [q[1] for q in o.ferro.pontos]
        elif o.anotacao is not None and o.anotacao.tipo == "Texto":
            for q in cantos_do_texto(o.anotacao, m):
                xs.append(q[0])
                ys.append(q[1])
        elif o.anotacao is not None:
            xs += [q[0] for q in o.anotacao.pontos]
            ys += [q[1] for q in o.anotacao.pontos]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def cantos_do_texto(a, m: float) -> list:
    """Os 4 cantos (m) do retângulo do texto: da inserção, `largura` na direção dele e a altura para cima."""
    h = a.altura_texto / 10.0
    w = largura(a.texto, h)
    c, s = math.cos(a.angulo), math.sin(a.angulo)
    x, y = a.pontos[0]
    return [(x + (c * u - s * v) * m, y + (s * u + c * v) * m) for u, v in ((0, 0), (w, 0), (w, h), (0, h))]


# --------------------------------------------------------------------------------------------- seção e croquis (S)
def _aco_do_grampo(p_g, aco_t: str) -> str:
    """O aço do grampo: o do estribo do lance, menos quando a bitola só existe no outro (grampo ø5 com estribo ø6,3)."""
    a = ACO_FERRO[aco_t]
    return a if p_g.bitola_mm in BITOLAS[a] else next((x for x in BITOLAS if p_g.bitola_mm in BITOLAS[x]), a)


def croqui_grampo_em_pe(d: "_Det", x_g: float, yc: float, p_g, grupos: int, q: int, aco_f: str, s_txt: str, r: float, perna: float):
    """O croqui do grampo em pé com o lado inteiro em `x_g`, centrado em `yc` (cm de papel), a medida à esquerda e a chamada em duas
    linhas à direita. Devolve (ferro, abscissa do croqui seguinte). `q`: grampos de cada um dos `grupos` no lance."""
    Lg = d.sec(p_g.medidas_cm[0] / 100.0)
    gp, ga = grampo_em_pe(x_g, yc - Lg / 2, Lg, r, perna)
    fg = _ferro_do_grampo(d, p_g, grupos, aco_f, gp, ga)
    txt = f"{p_g.medidas_cm[0]:g}"
    d.texto(N_TEXTOS_ARMACAO, txt, (x_g - 0.1, yc - largura(txt) / 2), T, 90.0)
    xa = x_g + 2 * r + GRAMPO_CHAMADA
    y0 = yc - Lg / 2 - GRAMPO_CHAMADA_ABAIXO
    d.palavras(N_TEXTOS_ARMACAO, [_vezes(grupos, q), f"N{p_g.numero}", palavras_bitola(p_g.bitola_mm)], (xa, y0), T, 90.0)
    d.palavras(N_TEXTOS_ARMACAO, [f"C/{s_txt}", f"C={p_g.comprimento_cm}"], (xa + LINHA2, y0), T, 90.0)
    return fg, xa + LINHA2 + GRAMPO_AFAST


def croqui_grampo_deitado(d: "_Det", x0: float, y_leg: float, p_g, grupos: int, q: int, aco_f: str, s_txt: str, r: float, perna: float):
    """O croqui do grampo deitado a partir de `x0`, abaixo do texto de base `y_leg` (cm de papel): a medida em cima e a chamada
    embaixo. Devolve (ferro, base da última chamada)."""
    Lg = d.sec(p_g.medidas_cm[0] / 100.0)
    y_top = y_leg - CROQUI_GAP - T - MEDIDA_DIST
    y_ch_g = y_top - 2 * r
    gp, ga = grampo_deitado(x0, y_ch_g, Lg, r, perna)
    fg = _ferro_do_grampo(d, p_g, grupos, aco_f, gp, ga)
    txt = f"{p_g.medidas_cm[0]:g}"
    d.texto(N_TEXTOS_ARMACAO, txt, (x0 + Lg / 2 - largura(txt) / 2, y_top + MEDIDA_DIST))
    l1 = [_vezes(grupos, q), f"N{p_g.numero}", palavras_bitola(p_g.bitola_mm)]
    l2 = [f"C/{s_txt}", f"C={p_g.comprimento_cm}"]
    y_leg = y_ch_g - CHAMADA_CROQUI
    if comprimento_linha(l1 + l2) <= Lg + 0.4:
        d.palavras(N_TEXTOS_ARMACAO, l1 + l2, (x0 + CROQUI_RECUO, y_leg))
    else:
        d.palavras(N_TEXTOS_ARMACAO, l1, (x0 + CROQUI_RECUO, y_leg))
        y_leg -= CHAMADA_CROQUI
        d.palavras(N_TEXTOS_ARMACAO, l2, (x0 + CROQUI_RECUO, y_leg))
    return fg, y_leg


def _ferro_do_grampo(d: "_Det", p_g, grupos: int, aco_f: str, pontos, arcos) -> Ferro:
    return d.ferro(Ferro(pontos=pontos, bitola=p_g.bitola_mm, aco=aco_f, uso="estribo", marca=p_g.numero, quantidade=grupos,
                         grupos=grupos, tipo="grampo", comprimento_cm=p_g.comprimento_cm, arcos=arcos, faixa_desenhada=False,
                         esquematico=True, ampliacao=d.E / d.S))


def _grupo_secao(E: int, S: int, estilo: Estilo, la, arranjo, barras_lance, esperas, p_est, q_est, grampos,
                 cobrimento: float, aco_t: str, modelo: str, posicao_estribo: str, la_cima, q_fund: int = 0,
                 uma_linha: bool = False):
    """Seção, legenda, croqui do estribo e croquis dos grampos de um lance, com a seção no canto (0, 0) (cm de papel).
    `barras_lance`: [_Barra] do lance (a primeira com a bitola de canto, se mista); `esperas`: [_Barra] que nascem no
    lance (as do lance de cima descendo, seção que diminui, ⊖). Devolve (_Det, info) com o topo do grupo (texto da
    cota), o fundo (base da última chamada − 0,4), a direita e os ferros do estribo e dos grampos (para a faixa).
    `q_fund`: estribos do arranque dentro da fundação (D-420), que entram na chamada do estribo (P26: «15 N3»)."""
    if la.forma == "circular":
        return _grupo_secao_circular(E, S, estilo, la, barras_lance, esperas, p_est, q_est, cobrimento, aco_t, la_cima,
                                     q_fund)
    if la.forma in COMPOSTAS:
        return _grupo_secao_composta(E, S, estilo, la, barras_lance, _estribos(p_est, q_est)[1], q_est, grampos,
                                     cobrimento, aco_t, modelo, q_fund)
    # os estribos internos escolhidos pelas barras (TQS V26, 28/11/2026) chegam junto com os grampos: (posição, quantos
    # na camada), separados aqui
    internos = [(p_i, q_i) for p_i, q_i in grampos if p_i.tipo == "estribo"]
    grampos = [x for x in grampos if x[0].tipo != "estribo"]
    d = _Det(E, S, estilo)
    B, H, nx, ny, girada = _secao_deitada(la, arranjo)
    Bp, Hp = d.sec(B), d.sec(H)
    c = cobrimento
    phi_c = la.bitola_canto_mm if getattr(la, "mista", False) else la.bitola_mm
    # hachura (SOLID na HACHURA), contorno (TEXTARM) e a seção do lance de cima tracejada (INDICACAO)
    contorno = [(0.0, 0.0), (Bp, 0.0), (Bp, Hp), (0.0, Hp)]
    d._add(N_PILAR, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[d.pt(q) for q in contorno], padrao_hachura="Sólida",
                                           cor="#C0C0C0", opacidade=1.0))
    # a seção de cima na posição dela (fatia 5 de pilares: `origem` de cada lance; P45 da prancha 011), no referencial
    # desenhado do lance (b e h trocados quando a seção está girada para ficar deitada)
    ux, uy = 0.0, 0.0
    if la_cima is not None and la_cima.forma == "retangular":
        Bc, Hc = (la_cima.h, la_cima.b) if girada else (la_cima.b, la_cima.h)
        Bc, Hc = d.sec(Bc), d.sec(Hc)
        dx = getattr(la_cima, "origem", (0.0, 0.0))[0] - getattr(la, "origem", (0.0, 0.0))[0]
        dy = getattr(la_cima, "origem", (0.0, 0.0))[1] - getattr(la, "origem", (0.0, 0.0))[1]
        ux, uy = (d.sec(dy), d.sec(dx)) if girada else (d.sec(dx), d.sec(dy))
    else:
        Bc, Hc = Bp, Hp
    # antes do contorno, como no modelo (o contorno do lance fica por cima onde coincidem); inteira, tracejada, também
    # fora da seção do lance (PE44 do escritório, rotação)
    d._add(N_SECAO_ACIMA, primitiva=Primitiva("Polilinha", [d.pt((ux + qx, uy + qy)) for qx, qy in
                                                         [(0.0, 0.0), (Bc, 0.0), (Bc, Hc), (0.0, Hc), (0.0, 0.0)]]))
    d.poli(N_PILAR, contorno + [contorno[0]])
    # cotas da seção: a maior em cima, a menor à esquerda, por fora da seção de cima; quando a seção de cima muda de
    # posição dentro da largura (ou da altura), a cota em cadeia da posição dela e a total por fora (PE44: «122» e
    # «48.6 30 43.4»)
    y_cot, x_cot = max(Hp, uy + Hc), min(0.0, ux)

    def cadeia(lo, hi, total):
        pts = sorted({0.0, total, *(min(max(v, 0.0), total) for v in (lo, hi))})
        return [v for k, v in enumerate(pts) if k == 0 or v - pts[k - 1] > 1e-6]

    def medida(v):
        return f"{round(v * S, 1):g}"
    cx_ = cadeia(ux, ux + Bc, Bp)
    if len(cx_) > 2:
        for n_, (a_, b_) in enumerate(pairwise(cx_)):
            # texto curto da 1ª parte para dentro: o canto de cima à esquerda é da cadeia vertical (P6, 60 → 50)
            d.cota((a_, y_cot), (b_, y_cot), (0.0, 1.0), medida(b_ - a_), "b")
        y_cot += COTA_AFAST + COTA_TEXTO + T
    d.cota((0.0, y_cot), (Bp, y_cot), (0.0, 1.0), f"{round(B * 100):d}")
    cy_ = cadeia(uy, uy + Hc, Hp)
    if len(cy_) > 2:
        for n_, (a_, b_) in enumerate(pairwise(cy_)):
            d.cota((x_cot, a_), (x_cot, b_), (-1.0, 0.0), medida(b_ - a_), "a" if n_ == 0 else "b")
        x_cot -= COTA_AFAST + COTA_TEXTO + T
    d.cota((x_cot, 0.0), (x_cot, Hp), (-1.0, 0.0), f"{round(H * 100):d}")
    # estribo na seção (FERROLONG): no cobrimento, os dois ganchos sobre os lados no canto de cima à esquerda
    r = d.sec(raio_dobra_cm(la.estribo_mm) / 100.0)
    g = d.sec(gancho_cm(la.estribo_mm) / 100.0)
    cp = d.sec(c)
    xl, xr, yb, yt = cp, Bp - cp, cp, Hp - cp
    aberto = getattr(p_est, "aberto", False)     # pilar-parede (fatia 6): 2 estribos em U, o contorno deles
    perna_g = d.sec(0.05)
    d.conjunto = "|".join(_n(p_est))           # o estribo na seção é do conjunto do estribo (23/11/2026)
    if aberto:
        for a_, b_ in pairwise([(xl, yb), (xr, yb), (xr, yt), (xl, yt), (xl, yb)]):
            d.linha(N_NA_SECAO, a_, b_)
    else:
        d.linha(N_NA_SECAO, (xl + r + g, yt), (xl + r, yt))
        d.arco(N_NA_SECAO, (xl + r, yt - r), r, 90.0, 180.0)
        d.linha(N_NA_SECAO, (xl, yt - r), (xl, yb))
        d.linha(N_NA_SECAO, (xl, yb), (xr, yb))
        d.linha(N_NA_SECAO, (xr, yb), (xr, yt))
        d.linha(N_NA_SECAO, (xr, yt), (xl + r, yt))
        d.arco(N_NA_SECAO, (xl + r, yt - r), r, 90.0, 180.0)
        d.linha(N_NA_SECAO, (xl, yt - r), (xl, yt - r - g))
    d.conjunto = ""
    # barras cortadas com o símbolo da posição
    tg = R_BARRA * S / 100.0                     # raio do símbolo (papel) em m da seção: tangente ao estribo
    cantos, meios, xs, ys = _pontos_barras(B, H, nx, ny, c, la.estribo_mm, la.bitola_mm, phi_c, tg)
    # estribos internos na seção (TQS V26, 28/11/2026): em volta das barras escolhidas, tangentes a elas como o
    # principal; o da posição de mesmas medidas (`armacao.medidas_estribo_extra`)
    for extra in (getattr(la, "estribos_extra", ()) if internos else ()):
        try:
            w_x, z_x = ar.medidas_estribo_extra(la, cobrimento, extra)
        except ValueError:
            continue
        p_i = next((p for p, _q in internos if tuple(p.medidas_cm) == (round(w_x * 100.0, 1), round(z_x * 100.0, 1))),
                   None)
        if p_i is None:
            continue
        _t, i0, j0, i1, j1 = extra
        if girada:
            i0, j0, i1, j1 = j0, i0, j1, i1
        d.conjunto = "|".join(_n(p_i))
        _estribo_na_secao(d, d.sec(xs[i0] - tg), d.sec(ys[j0] - tg), d.sec(xs[i1] + tg), d.sec(ys[j1] + tg), r, g)
        d.conjunto = ""
    # os chumbadores (fatia 5): na seção, ⌀ onde nascem e na legenda como barra que nasce (P5, Eng. Rodrigo 20/11)
    chumbadores = [b for b in barras_lance if b.pos.tipo == "chumbador"]
    n_chumb = sum(b.q for b in chumbadores)
    barras_lance = [b for b in barras_lance if b.pos.tipo != "chumbador"]
    if any(b.pos.tipo != "arranque" for b in barras_lance):
        # arranque separado: na seção do lance ficam só as barras dele (o arranque é a barra curta da fundação)
        # (T.7c: menos quando a seção só fecha com ele, a barra da fundação que passa do topo do lance)
        proprias = [b for b in barras_lance if b.pos.tipo != "arranque"]
        if sum(b.q for b in proprias) == la.n_barras or sum(b.q for b in barras_lance) != la.n_barras:
            barras_lance = proprias
    seguem = [b for b in barras_lance if not getattr(b.pos, "morre", False)] or barras_lance
    sb0 = seguem[0].simbolo
    sb1 = seguem[1].simbolo if len(seguem) > 1 and getattr(la, "mista", False) else sb0
    # barras que morrem (o lance de cima tem menos): as que ficam sem par no arranjo de cima (●)
    n_morre = sum(b.q for b in barras_lance if getattr(b.pos, "morre", False))
    n_dobra = sum(b.q for b in barras_lance if getattr(b.pos, "engarrafa", False))
    mortos, dobrados = set(), set()
    variou = ((n_morre or n_dobra or n_chumb) and la_cima is not None and la_cima.forma == la.forma == "retangular"
              and la_cima.arranjo is not None and la.arranjo is not None and ar.variacao_de_secao(la, la_cima))
    if variou:
        # seção que muda (fatia 5): morrem as que ficam fora do estribo de cima ou sem par (`pares_na_variacao`)
        reais = ar.eixos_das_barras(la, cobrimento)
        pares = ar.pares_na_variacao(la, la_cima, cobrimento)
        seguem_k = {k for k, _j, _d in pares} if n_morre < len(reais) else set()   # rotação: todas morrem
        ox, oy = getattr(la, "origem", (0.0, 0.0))
        fora = []
        for k, (u, v) in enumerate(cantos + meios):
            x, y = (v, u) if girada else (u, v)
            perto = min(range(len(reais)), key=lambda m: math.dist(reais[m], (ox + x, oy + y)))
            if perto not in seguem_k:
                fora.append(k)
        dobrados = set(fora[:n_dobra])          # engarrafamento (P1): as de fora dobram (◇); sobrando, morrem
        mortos = set(fora[n_dobra:])
        if n_chumb:
            # chumbadores (P5): nas posições das barras de cima sem par, com o símbolo de barra que nasce (convenção
            # do escritório, Eng. Rodrigo 20/11/2026; o vermelho do P5 era só indicação)
            com_par = {j for _k, j, _d in pares} if seguem_k else set()
            oxc, oyc = getattr(la_cima, "origem", (0.0, 0.0))
            for j, (X, Y) in enumerate(ar.eixos_das_barras(la_cima, cobrimento)):
                if j in com_par:
                    continue
                x, y = X - ox, Y - oy
                u, v = (y, x) if girada else (x, y)
                with d.no_conjunto(*_n(*chumbadores)):
                    d.simbolo((d.sec(u), d.sec(v)), "nasce")
    elif n_morre and la_cima is not None and la_cima.arranjo is not None:
        Bm, Hm = (la_cima.h, la_cima.b) if girada else (la_cima.b, la_cima.h)
        ax, ay = (la_cima.arranjo[1], la_cima.arranjo[0]) if girada else la_cima.arranjo
        c3, m3, _x3, _y3 = _pontos_barras(Bm, Hm, ax, ay, c, la_cima.estribo_mm, la_cima.bitola_mm,
                                           la_cima.bitola_mm, tg)
        mortos = set(_sem_par(cantos + meios, c3 + m3, n_morre))
    # eixos reais das barras (sem o ajuste do símbolo tangente), para o «Verificar seção» do editor (22/11/2026)
    reais_c, reais_m, _xr, _yr = _pontos_barras(B, H, nx, ny, c, la.estribo_mm, la.bitola_mm, phi_c)
    reais = reais_c + reais_m
    morrem = [b for b in barras_lance if getattr(b.pos, "morre", False)]
    dobram = [b for b in barras_lance if getattr(b.pos, "engarrafa", False)]
    seg1 = seguem[1] if len(seguem) > 1 and getattr(la, "mista", False) else seguem[0]
    for k, q in enumerate(cantos + meios):
        n0 = len(d.objetos)
        # a barra no corte é do conjunto da posição dela (23/11/2026)
        dono = morrem if k in mortos else dobram if k in dobrados else [seguem[0] if k < len(cantos) else seg1]
        with d.no_conjunto(*_n(*(dono or seguem[:1]))):
            d.simbolo((d.sec(q[0]), d.sec(q[1])), "cheia" if k in mortos else "engarrafa" if k in dobrados
                      else sb0 if k < len(cantos) else sb1)
        # a barra na seção para o «Adicionar grampo» do editor (22/11/2026): índices da abscissa e da ordenada no
        # desenho (cantos 0 e n − 1) e o lance
        d.barras_secao[d.objetos[n0].id] = {"lance": getattr(la, "lance_id", "") or la.nivel, "nivel": la.nivel,
                                            "i": _indice_na_face(q[0], xs), "j": _indice_na_face(q[1], ys),
                                            "nx": len(xs), "ny": len(ys), "girada": bool(girada),
                                            "base": la.cota_base, "topo": la.cota_topo,
                                            "x": reais[k][0] - B / 2, "y": reais[k][1] - H / 2,
                                            "dx": q[0] - B / 2, "dy": q[1] - H / 2,
                                            "phi": phi_c if k < len(cantos) else la.bitola_mm}
    if esperas and la_cima is not None and la_cima.arranjo is not None:
        Bc_m, Hc_m = (la_cima.h, la_cima.b) if girada else (la_cima.b, la_cima.h)
        acx, acy = (la_cima.arranjo[1], la_cima.arranjo[0]) if girada else la_cima.arranjo
        phi_cc = la_cima.bitola_canto_mm if getattr(la_cima, "mista", False) else la_cima.bitola_mm
        c2, m2, _x, _y = _pontos_barras(Bc_m, Hc_m, acx, acy, c, la_cima.estribo_mm, la_cima.bitola_mm, phi_cc, tg)
        with d.no_conjunto(*_n(*esperas)):
            for q in c2 + m2:
                d.simbolo((d.sec(q[0]), d.sec(q[1])), "nasce")
    # grampos na seção (FERROLONG): as barras sem a proteção do estribo (18.2.4)
    from types import SimpleNamespace as _B

    from estructo.pilares.transversal import barras_sem_protecao
    pontos = cantos + meios
    sem = barras_sem_protecao([_B(x=px, y=py) for px, py in pontos], phi_t_mm=la.estribo_mm)
    if any(getattr(p_g, "em_toda_barra", False) for p_g, _g in grampos):
        sem = range(len(pontos))      # grampo sem envolver o estribo: em toda barra que não é de canto (D-425)
    if la.grampos_lidos is not None:
        sem = ()                      # só os lidos do desenho do TQS, abaixo com os do editor (T.7j)
    if aberto:
        # os ganchos dos estribos em U em volta das barras dos cantos, as pontas voltando para dentro (como os grampos)
        d.conjunto = "|".join(_n(p_est))
        for qx, qy in cantos:
            x, y = d.sec(qx), d.sec(qy)
            dentro = r if x < Bp / 2 else -r
            if y > Hp / 2:
                d.arco(N_NA_SECAO, (x, y), r, 0.0, 180.0)
                d.linha(N_NA_SECAO, (x + dentro, y), (x + dentro, y - perna_g))
            else:
                d.arco(N_NA_SECAO, (x, y), r, 180.0, 360.0)
                d.linha(N_NA_SECAO, (x + dentro, y), (x + dentro, y + perna_g))
        d.conjunto = ""
    em_x = sorted({round(pontos[i][0], 9) for i in sem if xs[0] + 1e-9 < pontos[i][0] < xs[-1] - 1e-9})
    em_y = sorted({round(pontos[i][1], 9) for i in sem if ys[0] + 1e-9 < pontos[i][1] < ys[-1] - 1e-9})
    # os grampos do editor (Eng. Rodrigo, 22/11/2026), no referencial do lance: com a seção girada, o em pé do lance
    # fica deitado no desenho
    if getattr(la, "arranjo", None) is not None and (getattr(la, "grampos_todas", False)
                                                     or ar.grampos_informados(la)):
        k_pe, k_dei = ar.indices_de_grampos(la, set(), set())
        k_x, k_y = (k_dei, k_pe) if girada else (k_pe, k_dei)
        em_x = sorted({*em_x, *(round(xs[k], 9) for k in k_x if 0 < k < len(xs) - 1)})
        em_y = sorted({*em_y, *(round(ys[k], 9) for k in k_y if 0 < k < len(ys) - 1)})
    if grampos:
        d.conjunto = "|".join(_n(*(p_g for p_g, _g in grampos)))    # os grampos na seção (23/11/2026)
        for v in em_x:
            _grampo_na_secao(d, "h", d.sec(v), d.sec(ys[0]), d.sec(ys[-1]), r, perna_g)
        # grampos inclinados do editor (Eng. Rodrigo, 22/11/2026): o desenho do grampo em pé girado para ligar as duas
        # barras (índices no referencial do lance; com a seção girada, abscissa e ordenada trocam)
        for par in ar.grampos_informados(la):
            if len(par) != 5 or par[0] != "d":
                continue
            ia, ja, ib, jb = (int(k) for k in par[1:])
            if girada:
                ia, ja, ib, jb = ja, ia, jb, ib
            if not all(0 <= i < len(xs) for i in (ia, ib)) or not all(0 <= j < len(ys) for j in (ja, jb)):
                continue
            _grampo_inclinado(d, (d.sec(xs[ia]), d.sec(ys[ja])), (d.sec(xs[ib]), d.sec(ys[jb])), r, perna_g)
        for v in em_y:
            _grampo_na_secao(d, "v", d.sec(v), d.sec(xs[0]), d.sec(xs[-1]), r, perna_g)
        d.conjunto = ""
    # legenda das longitudinais embaixo da seção, sempre com o símbolo (Eng. Rodrigo, 19/11/2026: em todos os locais)
    legendas = list(barras_lance) + list(esperas) + [_Barra(b.pos, b.q, "nasce", b.pe) for b in chumbadores]
    com_simbolo = True   # símbolo em todos os locais (Eng. Rodrigo, 19/11/2026)
    y0_leg = min(0.0, uy)  # contorno de cima tracejado descendo abaixo da seção (rotação, PE44): a legenda abaixo dele
    y_leg = y0_leg - LEGENDA_1
    dir_leg = 0.0          # fim da legenda à direita: os croquis dos grampos ficam depois dela (P45 da prancha 011)
    for j, b in enumerate(legendas):
        y_leg = y0_leg - LEGENDA_1 - LEGENDA_PASSO * j
        x_txt = SIMBOLO
        pal = [str(b.q), f"N{b.pos.numero}", palavras_bitola(b.pos.bitola_mm)]
        with d.no_conjunto(*_n(b)):               # o símbolo e a legenda da posição (23/11/2026)
            if com_simbolo:
                d.simbolo((SIMBOLO, y_leg + 0.1), b.simbolo)
                x_txt += SIMBOLO
            d.palavras(N_TEXTOS, pal, (x_txt, y_leg))
        dir_leg = max(dir_leg, x_txt + comprimento_linha(pal))
    # croqui do estribo (FERRO): embaixo da seção, ou ao lado
    W, Hs = B - 2 * c, H - 2 * c
    Wp, Hsp = d.sec(W), d.sec(Hs)
    if aberto:
        return _croqui_aberto(d, {"Bp": Bp, "Hp": Hp, "cp": cp, "y_leg": y_leg, "dir_leg": dir_leg,
                                   "y_cot": y_cot},
                              la, p_est, q_est, q_fund, grampos, internos, girada, W, Hs, r, g, perna_g, aco_t,
                              modelo, posicao_estribo, E, S, uma_linha)
    # croquis dos grampos deitados na seção (Eng. Rodrigo, 22/11/2026): deitados também, na direção da seção, entre a
    # legenda e o croqui do estribo; a medida em cima e a chamada embaixo, como no estribo
    s_txt = texto_bitola(p_est.espacamento_cm) if p_est.espacamento_cm else texto_bitola(la.s_estribo * 100)
    deitados_g = [(p_g, gr) for p_g, gr in grampos
                  if abs(W - Hs) > 1e-6 and abs(p_g.medidas_cm[0] - round(W * 100.0, 1)) < 0.05]
    grampos = [x for x in grampos if all(x[0] is not y[0] for y in deitados_g)]
    ferros_grampo = []
    for p_g, grupos in deitados_g:
        d.conjunto = "|".join(_n(p_g))           # o croqui do grampo, a medida e a chamada (23/11/2026)
        fg, y_leg = croqui_grampo_deitado(d, cp, y_leg, p_g, grupos, _q_grampo(p_g, la, grupos, q_est), _aco_do_grampo(p_g, aco_t),
                                          s_txt, r, perna_g)
        ferros_grampo.append((fg, grupos))
        dir_leg = max(dir_leg, cp + d.sec(p_g.medidas_cm[0] / 100.0) + 2 * r)
    d.conjunto = "|".join(_n(p_est))             # o croqui do estribo, as medidas e a chamada (23/11/2026)
    pts, arcos, perna = croqui_estribo(Wp, Hsp, r, g)
    if posicao_estribo == ESTRIBO_AO_LADO:
        # à direita da seção, com o topo no da seção; a perna inclinada não encosta nela
        x_cq = Bp + 0.6 + max(0.0, -min(q[0] for q in pts)) + 0.3
        y_cq = Hp - Hsp
    else:
        x_cq = cp
        y_cq = y_leg - CROQUI_GAP - T - MEDIDA_DIST - Hsp
    pts = [(x_cq + q[0], y_cq + q[1]) for q in pts]
    fe = Ferro(pontos=pts, bitola=la.estribo_mm, aco=ACO_FERRO[aco_t], uso="estribo", marca=p_est.numero,
               quantidade=q_est + q_fund, tipo="estribo", comprimento_cm=p_est.comprimento_cm, arcos=arcos,
               esquematico=True, ampliacao=E / S)     # croqui na escala da seção: o C é o da armação, não o do eixo
    d.ferro(fe)
    # medidas: o lado comprido em cima, o curto ao longo da perna inclinada
    txt = f"{round(W * 100):d}"
    d.texto(N_TEXTOS_ARMACAO, txt, (x_cq + Wp / 2 - largura(txt) / 2, y_cq + Hsp + MEDIDA_DIST))
    (bx, by), th = perna
    th_r = math.radians(th)
    meio = (x_cq + bx + Hsp / 2 * math.cos(th_r), y_cq + by + Hsp / 2 * math.sin(th_r))
    fora = (math.cos(th_r + math.pi / 2), math.sin(th_r + math.pi / 2))
    centro = (meio[0] + fora[0] * MEDIDA_INCLINADA, meio[1] + fora[1] * MEDIDA_INCLINADA)
    txt = f"{round(Hs * 100):d}"
    ang = math.radians(th + 180.0)
    dt, up = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    w = largura(txt)
    d.texto(N_TEXTOS_ARMACAO, txt, (centro[0] - dt[0] * w / 2 - up[0] * T / 2, centro[1] - dt[1] * w / 2 - up[1] * T / 2),
            T, th + 180.0)
    # chamada do estribo: numa linha se cabe no croqui (lance isolado), senão em duas («q N ø» e «C/s C=»)
    s_txt = texto_bitola(p_est.espacamento_cm) if p_est.espacamento_cm else texto_bitola(la.s_estribo * 100)
    l1 = [str(q_est + q_fund), f"N{p_est.numero}", palavras_bitola(la.estribo_mm)]
    l2 = [f"C/{s_txt}", f"C={p_est.comprimento_cm}"]
    x_ch = x_cq + CROQUI_RECUO
    y_ch = y_cq - CHAMADA_CROQUI
    if (modelo == MODELO_LANCE or uma_linha) and comprimento_linha(l1 + l2) <= Wp + 0.2:
        d.palavras(N_TEXTOS_ARMACAO, l1 + l2, (x_ch, y_ch))
        y_fim = y_ch
    else:
        d.palavras(N_TEXTOS_ARMACAO, l1, (x_ch, y_ch))
        d.palavras(N_TEXTOS_ARMACAO, l2, (x_ch, y_ch - CHAMADA_CROQUI))
        y_fim = y_ch - CHAMADA_CROQUI
    ferros_internos, y_fim = _croquis_internos(d, la, internos, girada, q_est + q_fund, x_cq, y_fim, Wp, r, g, aco_t, modelo, s_txt)
    # croquis dos grampos: em pé, à direita da seção (ou do estribo ao lado), a chamada em duas linhas em pé ao lado
    if grampos:
        x_g = max(max(q[0] for q in pts) if posicao_estribo == ESTRIBO_AO_LADO else Bp, dir_leg) + GRAMPO_AFAST
        for p_g, grupos in grampos:
            d.conjunto = "|".join(_n(p_g))       # o croqui do grampo em pé e a chamada (23/11/2026)
            fg, x_g = croqui_grampo_em_pe(d, x_g, Hp / 2, p_g, grupos, _q_grampo(p_g, la, grupos, q_est), _aco_do_grampo(p_g, aco_t),
                                          s_txt, r, perna_g)
            ferros_grampo.append((fg, grupos))
    d.conjunto = ""
    caixa = caixa_de(d.objetos, d.m)
    info = {"chamada": y_fim, "topo": y_cot + COTA_AFAST + COTA_TEXTO + T, "fundo": min(y_fim, caixa[1] / d.m + 0.4) - FUNDO_GRUPO,
            "direita": caixa[2] / d.m, "esquerda": caixa[0] / d.m, "estribo": fe, "grampos": ferros_grampo,
            "internos": ferros_internos, "B": Bp, "H": Hp}
    return d, info


def u_aberto(W: float, H: float, r: float, perna: float):
    """Estribo aberto em U do pilar-parede (fatia 6, exemplo do escritório «2x8 N3»), aberto para cima (cm de papel,
    canto de baixo à esquerda na origem): as costas embaixo, as pernas subindo e um gancho em cada ponta, voltando para
    dentro e descendo `perna`. Os cantos de baixo vivos; os ganchos com arco r, como os dos grampos."""
    hk = 2 * r
    pts = [(hk, H - r - perna), (hk, H), (0.0, H), (0.0, 0.0), (W, 0.0), (W, H), (W - hk, H), (W - hk, H - r - perna)]
    return pts, [[1, r], [2, r], [5, r], [6, r]]


def _poli_com_arcos(pts, arcos, passos: int = 6) -> list:
    """Polilinha com os vértices de `arcos` arredondados (raio r; os dois lados retos do vértice), para desenhar a 2ª
    peça do croqui sem outro ferro (a tabela conta o ferro uma vez)."""
    raio = dict((i, r) for i, r in arcos)
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        if i not in raio:
            out.append(pts[i])
            continue
        r = raio[i]
        a, v, b = pts[i - 1], pts[i], pts[i + 1]
        ua = ((a[0] - v[0]) / math.dist(a, v), (a[1] - v[1]) / math.dist(a, v))
        ub = ((b[0] - v[0]) / math.dist(b, v), (b[1] - v[1]) / math.dist(b, v))
        p0, p1 = (v[0] + ua[0] * r, v[1] + ua[1] * r), (v[0] + ub[0] * r, v[1] + ub[1] * r)
        c = (v[0] + (ua[0] + ub[0]) * r, v[1] + (ua[1] + ub[1]) * r)     # centro (canto de 90°)
        a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
        a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [(c[0] + r * math.cos(a0 + da * k / passos), c[1] + r * math.sin(a0 + da * k / passos))
                for k in range(passos + 1)]
    out.append(pts[-1])
    return out


def _croquis_internos(d: "_Det", la, internos, girada: bool, camadas: int, x_cq: float, y_fim: float, Wp: float, r: float, g: float,
                      aco_t: str, modelo: str, s_txt: str) -> tuple[list, float]:
    """Os croquis dos estribos internos (TQS V26, 28/11/2026: «31 N5 ø 5 C/12 C=93»), embaixo do principal, na mesma forma.
    Devolve ([(ferro, quantos por camada)], a base da última chamada)."""
    ferros_internos = []
    for p_i, grupos in internos:
        d.conjunto = "|".join(_n(p_i))
        Wi, Hi = p_i.medidas_cm[0] / 100.0, p_i.medidas_cm[1] / 100.0
        if girada:
            Wi, Hi = Hi, Wi
        Wip, Hip = d.sec(Wi), d.sec(Hi)
        pts_i, arcos_i, perna_i = croqui_estribo(Wip, Hip, r, g)
        y_ci = y_fim - CROQUI_GAP - T - MEDIDA_DIST - Hip
        pts_i = [(x_cq + q[0], y_ci + q[1]) for q in pts_i]
        q_i = _q_grampo(p_i, la, grupos, camadas)
        fi = Ferro(pontos=pts_i, bitola=la.estribo_mm, aco=ACO_FERRO[aco_t], uso="estribo", marca=p_i.numero,
                   quantidade=q_i * grupos, grupos=grupos, tipo="estribo", comprimento_cm=p_i.comprimento_cm,
                   arcos=arcos_i, esquematico=True, ampliacao=d.E / d.S)
        d.ferro(fi)
        ferros_internos.append((fi, grupos))
        txt = f"{round(Wi * 100):d}"
        d.texto(N_TEXTOS_ARMACAO, txt, (x_cq + Wip / 2 - largura(txt) / 2, y_ci + Hip + MEDIDA_DIST))
        (bx, by), th = perna_i
        th_r = math.radians(th)
        meio = (x_cq + bx + Hip / 2 * math.cos(th_r), y_ci + by + Hip / 2 * math.sin(th_r))
        fora = (math.cos(th_r + math.pi / 2), math.sin(th_r + math.pi / 2))
        centro = (meio[0] + fora[0] * MEDIDA_INCLINADA, meio[1] + fora[1] * MEDIDA_INCLINADA)
        txt = f"{round(Hi * 100):d}"
        ang = math.radians(th + 180.0)
        dt, up = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
        w = largura(txt)
        d.texto(N_TEXTOS_ARMACAO, txt, (centro[0] - dt[0] * w / 2 - up[0] * T / 2,
                                        centro[1] - dt[1] * w / 2 - up[1] * T / 2), T, th + 180.0)
        l1 = [_vezes(grupos, q_i), f"N{p_i.numero}", palavras_bitola(la.estribo_mm)]
        l2 = [f"C/{s_txt}", f"C={p_i.comprimento_cm}"]
        y_ch = y_ci - CHAMADA_CROQUI
        if modelo == MODELO_LANCE and comprimento_linha(l1 + l2) <= max(Wip, Wp) + 0.2:
            d.palavras(N_TEXTOS_ARMACAO, l1 + l2, (x_cq + CROQUI_RECUO, y_ch))
            y_fim = y_ch
        else:
            d.palavras(N_TEXTOS_ARMACAO, l1, (x_cq + CROQUI_RECUO, y_ch))
            d.palavras(N_TEXTOS_ARMACAO, l2, (x_cq + CROQUI_RECUO, y_ch - CHAMADA_CROQUI))
            y_fim = y_ch - CHAMADA_CROQUI
        d.conjunto = ""
    return ferros_internos, y_fim


def _croqui_aberto(d: "_Det", sec: dict, la, p_est, q_est: int, q_fund: int, grampos, internos, girada: bool, W: float,
                   Hs: float, r: float, g: float, perna_g: float, aco_t: str, modelo: str, posicao_estribo: str, E: int, S: int,
                   uma_linha: bool = False):
    """Croqui dos 2 estribos em U do pilar-parede (fatia 6, exemplo do escritório): a peça de baixo (aberta para cima)
    e a de cima (aberta para baixo) deslocada para a direita e para cima, os ganchos de uma entre a perna da outra; a
    costa («164») em cima da de cima, a perna («24») à esquerda da de baixo e à direita da de cima; a chamada embaixo
    com «2x» (2 peças por camada: «2x8 N3 ø 8 C/20 C=231»). Depois, os croquis dos grampos como no retangular."""
    Bp, Hp, cp = sec["Bp"], sec["Hp"], sec["cp"]
    Wp, Hsp = d.sec(W), d.sec(Hs)
    pts_b, arcos = u_aberto(Wp, Hsp, r, perna_g)
    ox, oy = 2 * r + 0.12, 0.25 * Hsp
    pts_a = [(ox + x, oy + Hsp - y) for x, y in pts_b]
    if posicao_estribo == ESTRIBO_AO_LADO:
        x_cq, y_cq = Bp + 0.6 + 0.3 + T + 0.1, Hp - Hsp - oy
    else:
        x_cq, y_cq = cp + T + 0.1, sec["y_leg"] - CROQUI_GAP - T - MEDIDA_DIST - Hsp - oy
    pts_b = [(x_cq + x, y_cq + y) for x, y in pts_b]
    pts_a = [(x_cq + x, y_cq + y) for x, y in pts_a]
    n = q_est + q_fund
    d.conjunto = "|".join(_n(p_est))             # os 2 U, as medidas e a chamada (23/11/2026)
    fe = Ferro(pontos=pts_b, bitola=la.estribo_mm, aco=ACO_FERRO[aco_t], uso="estribo", marca=p_est.numero,
               quantidade=2 * n, grupos=2, tipo="estribo", comprimento_cm=p_est.comprimento_cm, arcos=arcos,
               esquematico=True, ampliacao=E / S)
    d.ferro(fe)
    d.poli(N_FERRO, _poli_com_arcos(pts_a, arcos))
    costas, perna = p_est.medidas_cm[:2]
    txt = f"{costas:g}"
    d.texto(N_TEXTOS_ARMACAO, txt, (x_cq + ox + Wp / 2 - largura(txt) / 2, y_cq + oy + Hsp + MEDIDA_DIST))
    txt = f"{perna:g}"
    d.texto(N_TEXTOS_ARMACAO, txt, (x_cq - 0.1, y_cq + Hsp / 2 - largura(txt) / 2), T, 90.0)
    d.texto(N_TEXTOS_ARMACAO, txt, (x_cq + ox + Wp + 0.1 + T, y_cq + oy + Hsp / 2 - largura(txt) / 2), T, 90.0)
    s_txt = texto_bitola(p_est.espacamento_cm) if p_est.espacamento_cm else texto_bitola(la.s_estribo * 100)
    l1 = [f"2x{n}", f"N{p_est.numero}", palavras_bitola(la.estribo_mm)]
    l2 = [f"C/{s_txt}", f"C={p_est.comprimento_cm}"]
    x_ch, y_ch = x_cq + CROQUI_RECUO, y_cq - CHAMADA_CROQUI
    if (modelo == MODELO_LANCE or uma_linha) and comprimento_linha(l1 + l2) <= Wp + 0.2:
        d.palavras(N_TEXTOS_ARMACAO, l1 + l2, (x_ch, y_ch))
        y_fim = y_ch
    else:
        d.palavras(N_TEXTOS_ARMACAO, l1, (x_ch, y_ch))
        d.palavras(N_TEXTOS_ARMACAO, l2, (x_ch, y_ch - CHAMADA_CROQUI))
        y_fim = y_ch - CHAMADA_CROQUI
    ferros_internos, y_fim = _croquis_internos(d, la, internos, girada, n, x_cq, y_fim, Wp, r, g, aco_t, modelo, s_txt)
    ferros_grampo = []
    if grampos:
        x_g = max(x_cq + ox + Wp + 0.1 + T if posicao_estribo == ESTRIBO_AO_LADO else Bp, sec["dir_leg"]) + GRAMPO_AFAST
        for p_g, grupos in grampos:
            d.conjunto = "|".join(_n(p_g))       # o croqui do grampo em pé e a chamada (23/11/2026)
            fg, x_g = croqui_grampo_em_pe(d, x_g, Hp / 2, p_g, grupos, _q_grampo(p_g, la, grupos, q_est), _aco_do_grampo(p_g, aco_t),
                                          s_txt, r, perna_g)
            ferros_grampo.append((fg, grupos))
    d.conjunto = ""
    caixa = caixa_de(d.objetos, d.m)
    info = {"chamada": y_fim, "topo": sec["y_cot"] + COTA_AFAST + COTA_TEXTO + T,
            "fundo": min(y_fim, caixa[1] / d.m + 0.4) - FUNDO_GRUPO, "direita": caixa[2] / d.m,
            "esquerda": caixa[0] / d.m, "estribo": fe, "grampos": ferros_grampo,
            "internos": ferros_internos, "B": Bp, "H": Hp, "pecas": 2}
    return d, info


# seção circular (fatia 4 de pilares, 20/11/2026), medida no P22 do DXF modelo do escritório (DET-PILARES, 15/11/2026):
# as pontas do estribo circular esquemático (graus, anti-horário a partir de +x), a legenda abaixo do círculo, o croqui
# abaixo da legenda e a chamada dele em duas linhas
ANG_INI_CIRCULAR, ANG_FIM_CIRCULAR = 5.7, 97.4
LEGENDA_CIRCULAR = 0.4       # base da 1ª chamada das longitudinais abaixo do círculo (P22: 1,0 abaixo do centro, R = 0,6)
CROQUI_CIRCULAR_GAP = 0.5    # da base da última chamada ao topo do croqui do estribo circular
CHAMADA_CIRCULAR = (0.237, 0.336)   # base da 1ª linha abaixo do croqui e o passo da 2ª
RECUO_CIRCULAR = (0.04, -0.072)     # início da 1ª e da 2ª linha depois do lado esquerdo do croqui


def estribo_circular(cx: float, cy: float, re: float, r: float, g: float, passos: int = 96) -> list:
    """Eixo do estribo circular esquemático (cm de papel), como o P22 do modelo: a perna reta da ponta inicial (g, por
    dentro, na direção da volta), a dobra em U de raio r até o círculo de raio re em `ANG_INI_CIRCULAR`, a volta inteira
    no sentido anti-horário até `ANG_FIM_CIRCULAR` (a sobreposição) e a dobra em U de volta para dentro com a perna reta
    g no sentido contrário. Só desenho: o comprimento é o da armação (U.13e3c1, D-314)."""
    a0, a1 = math.radians(ANG_INI_CIRCULAR), math.radians(360.0 + ANG_FIM_CIRCULAR)

    def no(raio, a):
        return (cx + raio * math.cos(a), cy + raio * math.sin(a))

    def u(a, de, ate, n=12):      # dobra em U: centro no raio re − r, no ângulo a
        c = no(re - r, a)
        return [(c[0] + r * math.cos(de + (ate - de) * k / n), c[1] + r * math.sin(de + (ate - de) * k / n))
                for k in range(n + 1)]
    A = no(re - 2 * r, a0)
    pts = [(A[0] - g * math.sin(a0), A[1] + g * math.cos(a0))]
    pts += u(a0, a0 + math.pi, a0 + 2 * math.pi)
    n = max(8, int(passos * (a1 - a0) / (2 * math.pi)))
    pts += [no(re, a0 + (a1 - a0) * k / n) for k in range(1, n + 1)]
    pts += u(a1, a1, a1 + math.pi)[1:]
    B = pts[-1]
    pts.append((B[0] + g * math.sin(a1), B[1] - g * math.cos(a1)))
    return pts


def _pontos_circulares(la, c: float, tg: float) -> list:
    """Eixos das barras (m, centro do círculo na origem): n barras iguais no círculo tangente por dentro ao estribo
    desenhado no cobrimento (raio D/2 − c − raio do símbolo, a regra da seção retangular), a primeira em +x (P22)."""
    rb = la.b / 2.0 - c - tg
    return [(rb * math.cos(2 * math.pi * i / la.n_barras), rb * math.sin(2 * math.pi * i / la.n_barras))
            for i in range(la.n_barras)]


def _grupo_secao_circular(E: int, S: int, estilo: Estilo, la, barras_lance, esperas, p_est, q_est, cobrimento: float,
                          aco_t: str, la_cima, q_fund: int = 0):
    """Seção circular no modelo do escritório (P22): o grupo com a caixa do círculo no canto (0, 0) (cm de papel) —
    hachura, a seção do lance de cima, o contorno, a cota do raio, o estribo no cobrimento, as barras com o símbolo, a
    legenda, o croqui do estribo abaixo e a chamada dele em duas linhas. Sem grampos (U.13e3c1, D-314). Mesmo `info`
    de `_grupo_secao`."""
    d = _Det(E, S, estilo)
    c = cobrimento
    R = la.b / 2.0
    Rp = d.sec(R)
    C = (Rp, Rp)
    circ = [(C[0] + Rp * math.cos(2 * math.pi * k / 72), C[1] + Rp * math.sin(2 * math.pi * k / 72)) for k in range(72)]
    d._add(N_PILAR, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[d.pt(q) for q in circ], padrao_hachura="Sólida",
                                           cor="#C0C0C0", opacidade=1.0))
    Rc = d.sec(la_cima.b / 2.0) if la_cima is not None and la_cima.forma == "circular" else Rp
    d.circulo(N_SECAO_ACIMA, C, Rc)
    d.circulo(N_PILAR, C, Rp)
    # cota do raio (P22): do centro à face, sobre o diâmetro horizontal. No P22 o texto fica dentro do círculo, sobre o
    # estribo e a perna do gancho; pela regra de nenhuma sobreposição (15/11/2026) ele vai para fora da face, acima da
    # linha, que se prolonga por baixo dele
    txt = f"{round(R * 100):d}"
    x_txt = C[0] + Rp + 0.05
    d.linha(N_TEXTOS, (C[0] - COTA_ALEM, C[1]), (max(C[0] + Rp + COTA_ALEM, x_txt + largura(txt) + 0.05), C[1]))
    t = TIQUE * math.sqrt(0.5) / 2
    for x in (C[0], C[0] + Rp):
        d.linha(N_TEXTOS, (x - t, C[1] - t), (x + t, C[1] + t))
    d.texto(N_TEXTOS, txt, (x_txt, C[1] + COTA_TEXTO))
    # estribo na seção, no cobrimento
    r = d.sec(raio_dobra_cm(la.estribo_mm) / 100.0)
    g = d.sec(gancho_cm(la.estribo_mm) / 100.0)
    re = Rp - d.sec(c)
    with d.no_conjunto(*_n(p_est)):
        d.poli(N_NA_SECAO, estribo_circular(C[0], C[1], re, r, g))
    # barras cortadas com o símbolo da posição; as sem par no lance de cima morrem (●)
    tg = R_BARRA * S / 100.0
    pontos = _pontos_circulares(la, c, tg)
    if any(b.pos.tipo != "arranque" for b in barras_lance):
        barras_lance = [b for b in barras_lance if b.pos.tipo != "arranque"]
    seguem = [b for b in barras_lance if not getattr(b.pos, "morre", False)] or barras_lance
    n_morre = sum(b.q for b in barras_lance if getattr(b.pos, "morre", False))
    cima = _pontos_circulares(la_cima, c, tg) if la_cima is not None and la_cima.forma == "circular" else []
    mortos = set(_sem_par(pontos, cima, n_morre)) if n_morre and cima else set()
    # eixos reais (raio D/2 − c − φt − φ/2) para o «Verificar seção» do editor (22/11/2026)
    rr = la.b / 2.0 - c - la.estribo_mm / 1000.0 - la.bitola_mm / 2000.0
    reais = [(rr * math.cos(2 * math.pi * i / la.n_barras), rr * math.sin(2 * math.pi * i / la.n_barras))
             for i in range(la.n_barras)]
    morrem = [b for b in barras_lance if getattr(b.pos, "morre", False)]
    for k, q in enumerate(pontos):
        n0 = len(d.objetos)
        with d.no_conjunto(*_n(*(morrem if k in mortos and morrem else seguem[:1]))):
            d.simbolo((C[0] + d.sec(q[0]), C[1] + d.sec(q[1])), "cheia" if k in mortos else seguem[0].simbolo)
        d.barras_secao[d.objetos[n0].id] = {"lance": getattr(la, "lance_id", "") or la.nivel, "nivel": la.nivel,
                                            "i": -1, "j": -1, "nx": 0, "ny": 0, "girada": False,
                                            "base": la.cota_base, "topo": la.cota_topo,
                                            "x": reais[k][0], "y": reais[k][1], "dx": q[0], "dy": q[1],
                                            "phi": la.bitola_mm}
    if esperas:
        with d.no_conjunto(*_n(*esperas)):
            for q in cima:
                d.simbolo((C[0] + d.sec(q[0]), C[1] + d.sec(q[1])), "nasce")
    # legenda das longitudinais, sempre com o símbolo
    legendas = list(barras_lance) + list(esperas)
    y_leg = -LEGENDA_CIRCULAR
    for j, b in enumerate(legendas):
        y_leg = -LEGENDA_CIRCULAR - LEGENDA_PASSO * j
        with d.no_conjunto(*_n(b)):
            d.simbolo((SIMBOLO, y_leg + 0.1), b.simbolo)
            d.palavras(N_TEXTOS, [str(b.q), f"N{b.pos.numero}", palavras_bitola(b.pos.bitola_mm)],
                       (2 * SIMBOLO, y_leg))
    # croqui do estribo abaixo da legenda, no prumo do círculo, na escala da seção
    yc = y_leg - CROQUI_CIRCULAR_GAP - re
    d.conjunto = "|".join(_n(p_est))             # o croqui do estribo e a chamada (23/11/2026)
    fe = Ferro(pontos=estribo_circular(C[0], yc, re, r, g), bitola=la.estribo_mm, aco=ACO_FERRO[aco_t], uso="estribo",
               marca=p_est.numero, quantidade=q_est + q_fund, tipo="estribo", comprimento_cm=p_est.comprimento_cm,
               arcos=[], esquematico=True, ampliacao=E / S)
    d.ferro(fe)
    s_txt = texto_bitola(p_est.espacamento_cm) if p_est.espacamento_cm else texto_bitola(la.s_estribo * 100)
    y_ch = yc - re - CHAMADA_CIRCULAR[0]
    d.palavras(N_TEXTOS_ARMACAO, [str(q_est + q_fund), f"N{p_est.numero}", palavras_bitola(la.estribo_mm)],
               (C[0] - re + RECUO_CIRCULAR[0], y_ch))
    y_fim = y_ch - CHAMADA_CIRCULAR[1]
    d.palavras(N_TEXTOS_ARMACAO, [f"C/{s_txt}", f"C={p_est.comprimento_cm}"], (C[0] - re + RECUO_CIRCULAR[1], y_fim))
    d.conjunto = ""
    caixa = caixa_de(d.objetos, d.m)
    info = {"chamada": y_fim, "topo": 2 * Rp, "fundo": min(y_fim, caixa[1] / d.m + 0.4) - FUNDO_GRUPO,
            "direita": caixa[2] / d.m, "esquerda": caixa[0] / d.m, "estribo": fe, "grampos": [], "B": 2 * Rp,
            "H": 2 * Rp}
    return d, info


def _estribos(p_est, q_est):
    """(primeiro estribo, [(posição, quantidade)] de todos): na L e na U `p_est` chega como a lista dos estribos do
    lance (um por retângulo, D-316); nas outras formas, a posição única."""
    if isinstance(p_est, list):
        return p_est[0][0], p_est
    return p_est, [(p_est, q_est)]


def _estribo_na_secao(d: _Det, xl: float, yb: float, xr: float, yt: float, r: float, g: float) -> None:
    """Estribo retangular na seção (cm de papel), no cobrimento, com os dois ganchos no canto de cima à esquerda."""
    d.linha(N_NA_SECAO, (xl + r + g, yt), (xl + r, yt))
    d.arco(N_NA_SECAO, (xl + r, yt - r), r, 90.0, 180.0)
    d.linha(N_NA_SECAO, (xl, yt - r), (xl, yb))
    d.linha(N_NA_SECAO, (xl, yb), (xr, yb))
    d.linha(N_NA_SECAO, (xr, yb), (xr, yt))
    d.linha(N_NA_SECAO, (xr, yt), (xl + r, yt))
    d.arco(N_NA_SECAO, (xl + r, yt - r), r, 90.0, 180.0)
    d.linha(N_NA_SECAO, (xl, yt - r), (xl, yt - r - g))


def _por_camada(la, p_e) -> int:
    """T.7f: quantas vezes o estribo da posição aparece na seção lida do desenho do TQS; 0 sem ela."""
    return sum(1 for n, _pts in la.estribos_xy if n == p_e.numero)


def _nos_eixos(pts, folga: float) -> bool:
    """O contorno de 4 pontos tem os lados paralelos aos eixos?"""
    return len(pts) == 4 and all(min(abs(a[0] - b[0]), abs(a[1] - b[1])) <= folga for a, b in zip(pts, [*pts[1:], pts[0]]))


def _outros(ests, la) -> list:
    """[(número, estribos por camada)] dos estribos depois do primeiro (L e U: a U tem dois iguais nas abas)."""
    q0 = ests[0][1]
    return [(p.numero, _por_camada(la, p) or max(1, round(q / q0))) for p, q in ests[1:]]


def _grampo_na_secao(d: _Det, o: str, u: float, a: float, b: float, r: float, perna: float) -> None:
    """Grampo na seção (cm de papel): «h» em pé na abscissa u, de a a b; «v» deitado na ordenada u, de a a b."""
    if o == "h":
        d.linha(N_NA_SECAO, (u + r, b - perna), (u + r, b))
        d.arco(N_NA_SECAO, (u, b), r, 0.0, 180.0)
        d.linha(N_NA_SECAO, (u - r, b), (u - r, a))
        d.arco(N_NA_SECAO, (u, a), r, 180.0, 360.0)
        d.linha(N_NA_SECAO, (u + r, a), (u + r, a + perna))
    else:
        d.linha(N_NA_SECAO, (a + perna, u + r), (a, u + r))
        d.arco(N_NA_SECAO, (a, u), r, 90.0, 270.0)
        d.linha(N_NA_SECAO, (a, u - r), (b, u - r))
        d.arco(N_NA_SECAO, (b, u), r, 270.0, 90.0)
        d.linha(N_NA_SECAO, (b, u + r), (b - perna, u + r))


def _grampo_entre(d: _Det, p, q, tg: float, r: float, perna: float) -> None:
    """T.7f: o grampo na seção entre as pontas `p` e `q` lidas do desenho do TQS (medida externa; cm de papel), do mesmo desenho
    de `_grampo_na_secao` nos eixos e girado no inclinado."""
    L = math.dist(p, q)
    if L <= 2 * tg:
        return
    u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
    a, b = tg, L - tg
    if abs(u[0]) * L < 0.02:
        y0 = min(p[1], q[1])
        _grampo_na_secao(d, "h", (p[0] + q[0]) / 2, y0 + a, y0 + b, r, perna)
        return
    if abs(u[1]) * L < 0.02:
        x0 = min(p[0], q[0])
        _grampo_na_secao(d, "v", (p[1] + q[1]) / 2, x0 + a, x0 + b, r, perna)
        return
    th = math.degrees(math.atan2(u[1], u[0]))

    def g(s, t):
        return p[0] + s * u[0] - t * u[1], p[1] + s * u[1] + t * u[0]
    d.linha(N_NA_SECAO, g(a + perna, r), g(a, r))
    d.arco(N_NA_SECAO, g(a, 0.0), r, th + 90.0, th + 270.0)
    d.linha(N_NA_SECAO, g(a, -r), g(b, -r))
    d.arco(N_NA_SECAO, g(b, 0.0), r, th + 270.0, th + 90.0)
    d.linha(N_NA_SECAO, g(b, r), g(b - perna, r))


def _medidas_croqui(d: _Det, pts_cq, perna, x_cq: float, y_cq: float, W: float, H: float, Wp: float, Hp: float,
                    em_pe: bool) -> None:
    """Medidas do croqui do estribo: o lado comprido em cima (deitado) ou à esquerda em pé (P5: «95» a 0,1 do lado),
    o curto ao longo da perna inclinada (P5: «14» girado de 330° no em pé)."""
    txt = f"{round(W * 100):d}"
    if em_pe:
        d.texto(N_TEXTOS_ARMACAO, txt, (x_cq - 0.1, y_cq + Wp / 2 - largura(txt) / 2), T, 90.0)
    else:
        d.texto(N_TEXTOS_ARMACAO, txt, (x_cq + Wp / 2 - largura(txt) / 2, y_cq + Hp + MEDIDA_DIST))
    (bx, by), th = perna
    th_r = math.radians(th)
    meio = (x_cq + bx + Hp / 2 * math.cos(th_r), y_cq + by + Hp / 2 * math.sin(th_r))
    s = -1.0 if em_pe else 1.0
    fora = (s * math.cos(th_r + math.pi / 2), s * math.sin(th_r + math.pi / 2))
    centro = (meio[0] + fora[0] * MEDIDA_INCLINADA, meio[1] + fora[1] * MEDIDA_INCLINADA)
    txt = f"{round(H * 100):d}"
    ang = math.radians(th + 180.0)
    dt, up = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    w = largura(txt)
    d.texto(N_TEXTOS_ARMACAO, txt, (centro[0] - dt[0] * w / 2 - up[0] * T / 2, centro[1] - dt[1] * w / 2 - up[1] * T / 2),
            T, th + 180.0)


def _grupo_secao_composta(E: int, S: int, estilo: Estilo, la, barras_lance, estribos, q_est: int, grampos,
                          cobrimento: float, aco_t: str, modelo: str, q_fund: int = 0):
    """Seção em L ou em U no modelo do escritório (P5 do DXF modelo, 15/11/2026), na orientação da planta, com a caixa
    envolvente no canto (0, 0) (cm de papel): hachura, a seção de cima (a mesma: a L e a U não mudam entre lances),
    o contorno, as cotas em cadeia em cima e à esquerda (entre os vértices), um estribo por retângulo (D-316) com os
    ganchos no canto de cima à esquerda, as barras com o símbolo (tangentes por dentro ao estribo), os grampos de cada
    retângulo, a legenda, os croquis dos estribos (o mais largo que alto deitado embaixo da legenda; o mais alto em
    pé à direita da seção, como o N2 do P5) e os dos grampos (os em pé na seção em pé à direita; os deitados embaixo).
    `estribos`: [(posição, quantidade no lance)]; `grampos`: [(posição, grampos por camada)]. Mesmo `info` de
    `_grupo_secao`, com «estribos» (os ferros dos outros estribos, para a faixa).
    T.7f: com a seção lida do desenho do TQS (`la.contorno`), o contorno, os estribos, as barras e os grampos ficam onde o
    desenho os põe; aí a seção pode ser um polígono qualquer, com lado, estribo e grampo inclinados."""
    from estructo.aplicacoes.pilar_desenho import contorno_das_caixas
    from estructo.pilares.armacao import grampos_das_caixas
    d = _Det(E, S, estilo)
    c = cobrimento
    cp = d.sec(c)
    Bp, Hp = d.sec(la.b), d.sec(la.h)
    lida = bool(la.contorno)
    contorno = [(d.sec(x), d.sec(y)) for x, y in (la.contorno if lida else contorno_das_caixas(la.caixas))]
    d._add(N_PILAR, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[d.pt(q) for q in contorno], padrao_hachura="Sólida",
                                           cor="#C0C0C0", opacidade=1.0))
    d._add(N_SECAO_ACIMA, primitiva=Primitiva("Polilinha", [d.pt(q) for q in contorno + [contorno[0]]]))
    d.poli(N_PILAR, contorno + [contorno[0]])
    # cotas em cadeia entre os vértices (P5: «19 81» em cima, «81 19» à esquerda); a chamada desce até o contorno
    xs = sorted({round(q[0], 9) for q in contorno})
    ys = sorted({round(q[1], 9) for q in contorno})
    lados = list(zip(contorno, contorno[1:] + contorno[:1]))

    def borda(v, k):          # o ponto mais alto (k = 0: na abscissa v) ou mais à esquerda (k = 1: na ordenada v)
        w = []
        for a, b in lados:
            if min(a[k], b[k]) - 1e-9 <= v <= max(a[k], b[k]) + 1e-9:
                vertice = [q[1 - k] for q in (a, b) if abs(q[k] - v) < 1e-9]
                w += vertice or [a[1 - k] + (b[1 - k] - a[1 - k]) * (v - a[k]) / (b[k] - a[k])]     # no meio do lado
        return max(w) if k == 0 else min(w)
    topo_em = {x: borda(x, 0) for x in xs}
    esq_em = {y: borda(y, 1) for y in ys}
    for a, b in zip(xs, xs[1:]):
        d.cota((a, Hp), (b, Hp), (0.0, 1.0), f"{round((b - a) * S):d}")
    for x in xs:
        if topo_em[x] < Hp - 1e-9:
            d.linha(N_TEXTOS, (x, topo_em[x] + COTA_GAP), (x, Hp + COTA_GAP))
    for a, b in zip(ys, ys[1:]):
        d.cota((0.0, a), (0.0, b), (-1.0, 0.0), f"{round((b - a) * S):d}")
    for y in ys:
        if esq_em[y] > 1e-9:
            d.linha(N_TEXTOS, (esq_em[y] - COTA_GAP, y), (-COTA_GAP, y))
    # um estribo por retângulo, no cobrimento
    r = d.sec(raio_dobra_cm(la.estribo_mm) / 100.0)
    g = d.sec(gancho_cm(la.estribo_mm) / 100.0)
    with d.no_conjunto(*_n(*(p_e for p_e, _q in estribos))):        # os estribos na seção (23/11/2026)
        if not lida:
            for x0, y0, x1, y1 in la.caixas:
                _estribo_na_secao(d, d.sec(x0) + cp, d.sec(y0) + cp, d.sec(x1) - cp, d.sec(y1) - cp, r, g)
    for n_e, pts_e in la.estribos_xy:
        with d.no_conjunto(f"N{n_e}"):
            pts_e = [(d.sec(x), d.sec(y)) for x, y in pts_e]
            xl, xr, yb, yt = (f(q[k] for q in pts_e) for k, f in ((0, min), (0, max), (1, min), (1, max)))
            if _nos_eixos(pts_e, d.sec(0.01)):
                _estribo_na_secao(d, xl, yb, xr, yt, r, g)
            else:
                d.poli(N_NA_SECAO, [*pts_e, pts_e[0]])
    # barras: as das faces dos estribos encostadas por dentro (regra de 19/11/2026), as outras onde a armação põe
    tg = R_BARRA * S / 100.0
    dax = c + la.estribo_mm / 1000.0 + la.bitola_mm / 2000.0

    def encosta(v, faces):
        for f, sinal in faces:
            if abs(v - (f + sinal * dax)) < (FOLGA_BARRA_LIDA if lida else 1e-6):
                return f + sinal * (c + tg)
        return v
    fx = [(x0, 1.0) for x0, _y0, _x1, _y1 in la.caixas] + [(x1, -1.0) for _x0, _y0, x1, _y1 in la.caixas]
    fy = [(y0, 1.0) for _x0, y0, _x1, _y1 in la.caixas] + [(y1, -1.0) for _x0, _y0, _x1, y1 in la.caixas]
    if any(b.pos.tipo != "arranque" for b in barras_lance):
        barras_lance = [b for b in barras_lance if b.pos.tipo != "arranque"]
    simb = barras_lance[0].simbolo
    with d.no_conjunto(*_n(barras_lance[0])):
        for px, py in la.barras_xy:
            if lida:                                    # só as faces dos estribos que contêm a barra
                dela = [q for q in la.caixas if q[0] <= px <= q[2] and q[1] <= py <= q[3]]
                fx, fy = ([(q[k], 1.0) for q in dela] + [(q[k + 2], -1.0) for q in dela] for k in (0, 1))
            d.simbolo((d.sec(encosta(px, fx)), d.sec(encosta(py, fy))), simb)
    # grampos de cada retângulo (18.2.4 por retângulo, D-316): de barra a barra encostada
    perna_g = d.sec(0.05)
    lista = grampos_das_caixas(la, c) if grampos and not lida else []
    d.conjunto = "|".join(_n(*(p_g for p_g, _g in grampos)))
    for k, o, u, _m in lista:
        x0, y0, x1, y1 = la.caixas[k]
        if o == "h":
            _grampo_na_secao(d, "h", d.sec(u), d.sec(y0 + c + tg), d.sec(y1 - c - tg), r, perna_g)
        else:
            _grampo_na_secao(d, "v", d.sec(u), d.sec(x0 + c + tg), d.sec(x1 - c - tg), r, perna_g)
    for n_g, xa, ya, xb, yb in la.grampos_xy:
        d.conjunto = f"N{n_g}"
        _grampo_entre(d, (d.sec(xa), d.sec(ya)), (d.sec(xb), d.sec(yb)), d.sec(tg), r, perna_g)
    d.conjunto = ""
    # legenda das longitudinais embaixo, sempre com o símbolo
    y_leg = -LEGENDA_1
    for j, b in enumerate(barras_lance):
        y_leg = -LEGENDA_1 - LEGENDA_PASSO * j
        with d.no_conjunto(*_n(b)):
            d.simbolo((SIMBOLO, y_leg + 0.1), b.simbolo)
            d.palavras(N_TEXTOS, [str(b.q), f"N{b.pos.numero}", palavras_bitola(b.pos.bitola_mm)],
                       (2 * SIMBOLO, y_leg))
    # croquis dos estribos
    ferros, y_baixo, x_dir = [], y_leg, Bp
    q0 = estribos[0][1]
    for p_e, q_e in estribos:
        k_e = _por_camada(la, p_e) or max(1, round(q_e / q0))           # estribos iguais por camada (as duas abas da U)
        d.conjunto = "|".join(_n(p_e))
        W, H = p_e.medidas_cm[0] / 100.0, p_e.medidas_cm[1] / 100.0
        if lida and abs(W - H) > 1e-3 and (dele := next((pts_e for n_e, pts_e in la.estribos_xy if n_e == p_e.numero), None)):
            vx, vy = (max(q[k] for q in dele) - min(q[k] for q in dele) for k in (0, 1))
            W, H = (max(W, H), min(W, H)) if vx >= vy else (min(W, H), max(W, H))      # a direção dele neste lance
        em_pe = H > W + 1e-9
        Lc, Cc = (H, W) if em_pe else (W, H)          # lado comprido e curto
        Lp, Cp = d.sec(Lc), d.sec(Cc)
        pts, arcos, perna = croqui_estribo(Lp, Cp, r, g, em_pe=em_pe)
        if em_pe:
            x_cq = x_dir + 0.6 + max(0.0, -min(q[0] for q in pts))
            y_cq = Hp - cp - Lp
        else:
            x_cq = cp
            y_cq = y_baixo - CROQUI_GAP - T - MEDIDA_DIST - Cp
        pts = [(x_cq + q[0], y_cq + q[1]) for q in pts]
        fe = Ferro(pontos=pts, bitola=la.estribo_mm, aco=ACO_FERRO[aco_t], uso="estribo", marca=p_e.numero,
                   quantidade=q_e, grupos=k_e, tipo="estribo", comprimento_cm=p_e.comprimento_cm, arcos=arcos,
                   esquematico=True, ampliacao=E / S)
        d.ferro(fe)
        ferros.append(fe)
        _medidas_croqui(d, pts, perna, x_cq, y_cq, Lc, Cc, Lp, Cp, em_pe)
        s_txt = texto_bitola(p_e.espacamento_cm) if p_e.espacamento_cm else texto_bitola(la.s_estribo * 100)
        l1 = [str(q_e), f"N{p_e.numero}", palavras_bitola(la.estribo_mm)]
        l2 = [f"C/{s_txt}", f"C={p_e.comprimento_cm}"]
        if em_pe:
            xa = max(q[0] for q in pts) + GRAMPO_CHAMADA
            y0 = y_cq - GRAMPO_CHAMADA_ABAIXO
            d.palavras(N_TEXTOS_ARMACAO, l1, (xa, y0), T, 90.0)
            d.palavras(N_TEXTOS_ARMACAO, l2, (xa + LINHA2, y0), T, 90.0)
            x_dir = xa + LINHA2 + T
        else:
            y_ch = y_cq - CHAMADA_CROQUI
            d.palavras(N_TEXTOS_ARMACAO, l1, (x_cq + CROQUI_RECUO, y_ch))
            d.palavras(N_TEXTOS_ARMACAO, l2, (x_cq + CROQUI_RECUO, y_ch - CHAMADA_CROQUI))
            y_baixo = y_ch - CHAMADA_CROQUI
    # croquis dos grampos: um só por posição, com todos os grampos da seção na chamada (Rodrigo, 20/11/2026: na L
    # são 2 grampos na seção e 31 ao longo do lance → «2x31»); deitado embaixo se houver grampo em perna em pé,
    # senão em pé à direita
    ferros_grampo = []
    for p_g, _grupos in grampos:
        s_txt = texto_bitola(p_g.espacamento_cm) if getattr(p_g, "espacamento_cm", None) else \
            texto_bitola(la.s_estribo * 100)
        Lg = d.sec(p_g.medidas_cm[0] / 100.0)
        da_pos = [oo for _k, oo, _u, m in lista if abs(m * 100 - p_g.medidas_cm[0]) < 0.6]
        da_pos += ["v" if abs(q[3] - q[1]) >= abs(q[4] - q[2]) else "h" for q in la.grampos_xy if q[0] == p_g.numero]
        n = _grupos if lida or so_tqs.ativo() else len(da_pos)      # T.7c: com a armadura do TQS, os grampos que ele pôs na camada
        if not n:
            continue
        d.conjunto = "|".join(_n(p_g))
        for o in ("v",) if "v" in da_pos else ("h",):
            l1 = [_vezes(n, _q_grampo(p_g, la, n, q_est)), f"N{p_g.numero}", palavras_bitola(p_g.bitola_mm)]
            l2 = [f"C/{s_txt}", f"C={p_g.comprimento_cm}"]
            txt = f"{p_g.medidas_cm[0]:g}"
            if o == "h":
                x_g = x_dir + GRAMPO_AFAST
                yc = Hp / 2
                gp, ga = grampo_em_pe(x_g, yc - Lg / 2, Lg, r, perna_g)
                d.texto(N_TEXTOS_ARMACAO, txt, (x_g - 0.1, yc - largura(txt) / 2), T, 90.0)
                xa = x_g + 2 * r + GRAMPO_CHAMADA
                y0 = yc - Lg / 2 - GRAMPO_CHAMADA_ABAIXO
                d.palavras(N_TEXTOS_ARMACAO, l1, (xa, y0), T, 90.0)
                d.palavras(N_TEXTOS_ARMACAO, l2, (xa + LINHA2, y0), T, 90.0)
                x_dir = xa + LINHA2 + T
            else:
                x0 = cp
                y_ch = y_baixo - CROQUI_GAP - T - MEDIDA_DIST - 2 * r
                gp, ga = grampo_deitado(x0, y_ch, Lg, r, perna_g)
                d.texto(N_TEXTOS_ARMACAO, txt, (x0 + Lg / 2 - largura(txt) / 2, y_ch + 2 * r + MEDIDA_DIST))
                y1 = y_ch - CHAMADA_CROQUI
                d.palavras(N_TEXTOS_ARMACAO, l1, (x0 + CROQUI_RECUO, y1))
                d.palavras(N_TEXTOS_ARMACAO, l2, (x0 + CROQUI_RECUO, y1 - CHAMADA_CROQUI))
                y_baixo = y1 - CHAMADA_CROQUI
            fg = Ferro(pontos=gp, bitola=p_g.bitola_mm, aco=ACO_FERRO[aco_t], uso="estribo", marca=p_g.numero,
                       quantidade=n, grupos=n, tipo="grampo", comprimento_cm=p_g.comprimento_cm, arcos=ga,
                       faixa_desenhada=False, esquematico=True, ampliacao=E / S)
            d.ferro(fg)
            ferros_grampo.append((fg, n))
    d.conjunto = ""
    caixa = caixa_de(d.objetos, d.m)
    info = {"chamada": y_baixo, "topo": Hp + COTA_AFAST + COTA_TEXTO + T,
            "fundo": min(y_baixo, caixa[1] / d.m + 0.4) - FUNDO_GRUPO, "direita": caixa[2] / d.m,
            "esquerda": caixa[0] / d.m, "estribo": ferros[0], "estribos": ferros[1:], "grampos": ferros_grampo,
            "B": Bp, "H": Hp, "pecas": _por_camada(la, estribos[0][0]) or 1}
    return d, info


# ------------------------------------------------------------------------------------------------ elevação (E)
def _nivel(d: _Det, nome: str, y: float, x_n: float, x_r: float) -> None:
    """Linha do nível (INDICACAO) de x_n a x_r, a marca (linha de 0,8 k e triângulo de 0,3 k × 0,2 k com o vértice
    no nível) e o nome à esquerda, alinhado pela direita no fim da marca."""
    e = d.estilo
    k = e.nivel
    d.poli(N_INDICACAO, [(x_r, y), (x_n, y)])
    d.poli(N_INDICACAO, [(x_n, y + 0.2 * k), (x_n + 0.8 * k, y + 0.2 * k), (x_n + 0.65 * k, y),
                         (x_n + 0.5 * k, y + 0.2 * k)])
    h = e.nome_nivel
    from estructo.aplicacoes.pilar_desenho import rotulo_do_nivel
    nome = rotulo_do_nivel(nome)          # critério `detalhamento_nome_nivel` (26/11/2026)
    d.texto(N_INDICACAO, nome, (x_n + 0.8 * k - h * len(nome), y + e.nome_dy), h)


FOLGA_PE_DIREITO_CURTO = 0.1      # cm de papel entre o nome do nível e o valor do lance curto (D-1543)


def _pe_direito(d: _Det, y0: float, y1: float, x_a: float, valor_cm: int) -> None:
    """Setas abertas (TEXTARM) a 0,7 k do meio, de 0,6 k, ponta de 0,24 k × 0,08 k, e o valor em pé no meio."""
    k = d.estilo.seta
    meio = (y0 + y1) / 2
    e = d.estilo
    # no lance baixo a seta encurta para não entrar no nome do nível de baixo nem passar do nível de cima (o modelo
    # deixa a seta do P26 atravessar «TOPO_FUN»; pedido de 15/11/2026 14h56: nenhuma sobreposição)
    limites = {1.0: y1 - 0.05, -1.0: y0 + e.nome_dy + e.nome_nivel + 0.1}
    for sinal in (1.0, -1.0):
        a, b = meio + sinal * 0.7 * k, meio + sinal * 1.3 * k
        b = min(b, limites[sinal]) if sinal > 0 else max(b, limites[sinal])
        if (b - a) * sinal < 0.3 * k:
            continue
        d.poli(N_TEXTOS, [(x_a, a), (x_a, b)])
        d.poli(N_TEXTOS, [(x_a - 0.08 * k, b - sinal * 0.24 * k), (x_a, b), (x_a + 0.08 * k, b - sinal * 0.24 * k)])
    txt = str(valor_cm)
    h = d.estilo.pe_direito
    w = largura(txt, h)
    # o valor acima do nome do nível de baixo, com 1 mm livre, quando cabe abaixo do nível de cima (lance curto, P1 do
    # OBRA-3: «100» sobre «TOPO-FUND»; Eng. Rodrigo 08/12/2026, «verifique a sobreposição de textos»)
    y_txt = max(meio - w / 2, limites[-1.0])
    x_txt = x_a + h / 2
    if y_txt + w > y1 - 0.1:
        # D-1543 (OBRA-2, 10/12/2026): o lance curto não cabe o valor acima do nome do nível de baixo; o valor vai à
        # direita do fim do nome (alinhado pela direita em x_a + nivel_a_seta - 0,4 k + 0,8 k), em pé no meio do lance,
        # em vez de cair sobre o nome («50» sobre «FUNDAÇÃO» nos pilares da OBRA-2; a entrega também sobrepõe)
        fim_do_nome = x_a - e.nivel_a_seta + 0.8 * e.nivel
        y_txt = meio - w / 2
        x_txt = max(x_txt, fim_do_nome + FOLGA_PE_DIREITO_CURTO + h)
    d.texto(N_TEXTOS, txt, (x_txt, y_txt), h, 90.0)


def _fora_do_nivel(palavras, inicio: float, nivel: float | None, folga: float = 0.05) -> float:
    """O início da chamada em pé deslocado o mínimo para a linha do nível cair num espaço entre palavras (ou fora da
    chamada), nunca sobre uma palavra (fatia 3 de pilares, 20/11/2026: «8 N1 ø 16 C=142» cruzava a Fundação)."""
    if nivel is None:
        return inicio
    trechos, y = [], 0.0
    for p in palavras:
        trechos.append((y, y + avanco(p) - T))
        y += avanco(p)
    if not any(a - folga < nivel - inicio < b + folga for a, b in trechos):
        return inicio
    # posições relativas aceitáveis do nível: centro de cada espaço entre palavras, e logo antes/depois da chamada
    alvos = [(b + a2) / 2 for (_a, b), (a2, _b) in zip(trechos, trechos[1:])]
    alvos += [trechos[0][0] - folga - 0.05, trechos[-1][1] + folga + 0.05]
    return min((nivel - r for r in alvos), key=lambda i: abs(i - inicio))


FOLGA_CHAMADA = 0.08          # da chamada em pé à linha do nível e à barra vizinha (cm de papel)


def _lugar_da_chamada(palavras, x: float, y0: float, y1: float, preferido: float, niveis, vizinhas):
    """[(palavras, x da linha, início em y)] da chamada da barra em pé longe das linhas dos `niveis` (y) e das barras
    `vizinhas` (x, y de baixo, y de cima), entre y0 e y1 (o comprimento da barra), o mais perto do `preferido`; numa linha
    só ou, se não cabe, com «C=» na segunda. None quando o preferido já está livre ou quando não há lugar: fica o de sempre
    (Eng. Rodrigo, 22/11/2026: textos afastados das linhas de ferro)."""
    def ocupado(xb, a, b):
        return [(v - FOLGA_CHAMADA, v + FOLGA_CHAMADA) for v in niveis if a - FOLGA_CHAMADA < v < b + FOLGA_CHAMADA] + [
            (va - FOLGA_CHAMADA, vb + FOLGA_CHAMADA) for xv, va, vb in vizinhas
            if xb - T - 0.03 < xv < xb + 0.03 and va < b + FOLGA_CHAMADA and vb > a - FOLGA_CHAMADA]

    def livre(linhas):
        return not any(ocupado(xb, a, a + comprimento_linha(p)) for p, xb, a in linhas)

    def linhas(partes, a):
        return [(p, x + CHAMADA_BARRA + k * LINHA2, a) for k, p in enumerate(partes)]
    if livre(linhas([palavras], preferido)):
        return None
    for partes in ([palavras], [palavras[:3], palavras[3:]]):
        alto = max(comprimento_linha(p) for p in partes)
        faixas = [q for k in range(len(partes)) for q in ocupado(x + CHAMADA_BARRA + k * LINHA2, y0, y1)]
        candidatos = [preferido, y0 + FOLGA_CHAMADA, y1 - FOLGA_CHAMADA - alto] + [b + 0.01 for _a, b in faixas] + [
            a - alto - 0.01 for a, _b in faixas]
        bons = [c for c in candidatos if y0 <= c and c + alto <= y1 and livre(linhas(partes, c))]
        if bons:
            return linhas(partes, min(bons, key=lambda c: abs(c - preferido)))
    # sem lugar inteiro: as linhas dos níveis caem nos espaços entre as palavras, nunca sobre uma delas
    vaos, y = [], 0.0
    for p in palavras[:-1]:
        y += avanco(p)
        vaos.append(y - T / 2)

    def entre_palavras(a):
        for p in palavras:
            if ocupado(x + CHAMADA_BARRA, a, a + avanco(p) - T):
                return False
            a += avanco(p)
        return True
    bons = [v - q for v in niveis for q in vaos if y0 <= v - q and v - q + comprimento_linha(palavras) <= y1
            and entre_palavras(v - q)]
    if not entre_palavras(preferido) and bons:
        return linhas([palavras], min(bons, key=lambda c: abs(c - preferido)))
    return None


@_do_conjunto(lambda b, *_a, **_k: _n(b))
def _barra_em_pe(d: _Det, b: _Barra, x: float, y_base: float, y_topo: float, aco: str, simbolo: bool,
                 x_detalhe: float | None = None, acima_a_esquerda: bool = False, niveis=(), vizinhas=()) -> float:
    """A barra em pé (FERRO) no x, do pé ao pé + C (o arranque com o gancho para a direita no pé), a chamada em pé à
    direita, o símbolo antes dela e as cotas à esquerda (embutimento ou descida). Devolve o topo da barra (cm)."""
    pe = b.pe
    engarrafada = getattr(b.pos, "engarrafa", False)
    if (b.gancho_cm or b.gancho_topo_cm) and not engarrafada:
        # arranque com a dobra no pé; no tirante (fatia 7, D-426), também a dobra no topo da viga de cima, para o
        # mesmo lado (figura de Sussekind)
        g, gt = b.gancho_cm / d.E, b.gancho_topo_cm / d.E
        reto = (b.pos.comprimento_cm - b.gancho_cm - b.gancho_topo_cm) / d.E
        topo = pe + reto
        pts = ([(x + g, pe)] if b.gancho_cm else []) + [(x, pe), (x, topo)] + ([(x + gt, topo)] if gt else [])
        # o texto de cada dobra centralizado nela (Eng. Rodrigo, 20/11/2026)
        if b.gancho_cm and not b.repete_pe:
            t_g = f"{b.gancho_cm}"
            d.texto(N_TEXTOS, t_g, (x + max(g / 2 - largura(t_g) / 2, 0.0), pe - 0.3))
        if b.gancho_topo_cm:
            # abaixo da perna, dentro da viga (acima dela passa a linha do nível)
            t_t = f"{b.gancho_topo_cm}"
            d.texto(N_TEXTOS, t_t, (x + max(gt / 2 - largura(t_t) / 2, 0.15), topo - 0.15 - T))
        txt = f"{b.pos.comprimento_cm - b.gancho_cm - b.gancho_topo_cm}"
        w = largura(txt)
        y_txt = (pe + topo) / 2 - w / 2
        if not b.gancho_cm:
            # tirante só com a dobra do topo: o reto perto da dobra, longe do pé-direito, que fica no meio do lance
            y_txt = topo - 0.8 - w
        if b.nivel_cota is not None and y_txt - 0.1 < b.nivel_cota < y_txt + w + 0.1:
            # arranque curto (separado): o texto não cruza a linha do nível; acima dele, se cabe na barra
            y_txt = b.nivel_cota + 0.1 if b.nivel_cota + 0.1 + w <= topo else b.nivel_cota - 0.1 - w
        d.texto(N_TEXTOS, txt, (x - 0.1, y_txt), T, 90.0)
    elif engarrafada:
        # engarrafada (fatia 5, P1 Lance 5 do escritório): reta até a dobra, o trecho inclinado terminando no nível
        # de cima (com o desvio em escala) e o traspasse acima; «26» na dobra e «98» no traspasse, à direita
        lv, e, acima = b.pos.medidas_cm
        incl = math.hypot(lv, e)
        y0 = y_topo - lv / d.E
        dx = max(e / d.E, 0.12)                   # o desvio real; no mínimo 1,2 mm para a dobra aparecer
        topo = y_topo + acima / d.E
        pts = [(x, pe), (x, y0), (x + dx, y_topo), (x + dx, topo)]
        if b.gancho_cm:                           # o arranque junto com o 1º lance: a dobra do pé, para a direita
            g, t_g = b.gancho_cm / d.E, f"{b.gancho_cm}"
            pts.insert(0, (x + g, pe))
            if not b.repete_pe:
                d.texto(N_TEXTOS, t_g, (x + max(g / 2 - largura(t_g) / 2, 0.0), pe - 0.3))
        t_incl, t_ac = f"{math.ceil(incl - 1e-6):d}", f"{round(acima):d}"   # para cima, como o «26» do P1
        # o traspasse acima: à direita (P1); na prumada, à esquerda, longe das barras do lance de cima
        x_ac = x + dx - 0.1 if acima_a_esquerda else x + dx + CHAMADA_BARRA
        d.texto(N_TEXTOS, t_ac, (x_ac, (y_topo + topo) / 2 - largura(t_ac) / 2), T, 90.0)
        # chamada do detalhe típico (o DET. A vai na prancha numa etapa futura, Eng. Rodrigo 20/11/2026): círculo
        # tracejado envolvendo a dobra, a medida do trecho inclinado dentro dele, abaixo da linha de chamada
        cx, cy = x + dx / 2, (y0 + y_topo) / 2
        rc = max(0.45, (y_topo - y0) / 2 + 0.12, largura(t_incl) + 0.3)
        x_det = x_detalhe if x_detalhe is not None else x + dx + rc + 0.9
        d.texto(N_TEXTOS, t_incl, (x + dx + 0.35, cy - 0.12 - largura(t_incl)), T, 90.0)   # dentro do círculo do DET. A
        d.circulo(N_SECAO_ACIMA, (cx, cy), rc)
        d.linha(N_TEXTOS, (cx + rc, cy), (x_det, cy))
        for k, txt in enumerate(('DETALHE "A"', "OBRIGATÓRIO")):
            d.texto(N_TEXTOS, txt, (x_det + T + 0.05 + k * (T + 0.08), cy - largura(txt)), T, 90.0)
    else:
        topo = pe + b.pos.comprimento_cm / d.E
        pts = [(x, pe), (x, topo)]
    d.ferro(Ferro(pontos=pts, bitola=b.pos.bitola_mm, aco=ACO_FERRO[aco], marca=b.pos.numero, quantidade=b.q,
                  tipo="reto" if len(pts) == 2 else "generico", comprimento_cm=b.pos.comprimento_cm, arcos=[]))
    b.ferro_id = d.objetos[-1].id
    if b.cota_esq is not None:
        lo, hi = sorted((pe, b.nivel_cota))
        _cota_vertical(d, x - b.afasta_cota, lo, hi, f"{round(b.cota_esq * 100):d}")
        if b.afasta_cota:
            # a linha de chamada do pé da barra (a ponta de cima) vai até perto dela, a 0,2 como as outras
            d.linha(N_TEXTOS, (x - b.afasta_cota - 0.2, hi), (x - 0.2, hi))
    if b.tirante and b.traspasse_cm:
        # tirante (Eng. Rodrigo, 20/11/2026): o traspasse cotado à direita da barra, do nível de cima ao fim dele, para
        # deixar explícito que ele é maior que o dos pilares (α0t do critério, D-426); à direita porque, na prumada, a
        # barra do lance de cima fica à esquerda
        _cota_vertical(d, x, y_topo, y_topo + b.traspasse_cm / d.E, f"{b.traspasse_cm:d}", lado=1.0)
    palavras = [str(b.q), f"N{b.pos.numero}", palavras_bitola(b.pos.bitola_mm), f"C={b.pos.comprimento_cm}"]
    L = comprimento_linha(palavras)

    def afastada(preferido):
        """A chamada noutro lugar da barra quando o de sempre encosta numa linha; False = o de sempre serve."""
        # o chumbador é mais curto que a chamada: ela pode descer inteira para baixo do nível, ao lado do pé dele
        desce = min(pe, b.nivel_cota - 2 * FOLGA_CHAMADA - L) if b.pos.tipo == "chumbador" else pe
        lugar = _lugar_da_chamada(palavras, x, desce, topo, preferido, niveis, vizinhas) if niveis else None
        for p_l, x_l, y_l in lugar or ():
            d.palavras(N_TEXTOS, p_l, (x_l, y_l), T, 90.0)
        if lugar and simbolo:
            d.simbolo((x + SIMBOLO, lugar[0][2] - SIMBOLO), b.simbolo)
        return bool(lugar)
    if b.pos.tipo == "chumbador":
        # chumbador (fatia 5, PE44 do escritório): a parte de cima também cotada à esquerda, a chamada centrada na
        # barra sem cruzar o nível, com o símbolo de barra que nasce (convenção do escritório, 20/11/2026)
        _cota_vertical(d, x - b.afasta_cota, b.nivel_cota, topo, f"{round(b.pos.medidas_cm[1]):d}")
        inicio = _fora_do_nivel(palavras, (pe + topo) / 2 - L / 2, b.nivel_cota)
        if afastada(inicio):
            return topo
        d.palavras(N_TEXTOS, palavras, (x + CHAMADA_BARRA, inicio), T, 90.0)
        if simbolo:
            d.simbolo((x + SIMBOLO, inicio - SIMBOLO), b.simbolo)
        return topo
    if (b.gancho_cm or getattr(b.pos, "curto", False)) and topo < y_topo - 1e-9 and not getattr(b.pos, "morre", False):
        # arranque separado (barra curta, D-421; FR.2c2, também o grupo curto da fundação alta, sem gancho): chamada centralizada na barra; se não cabe, «C=» na segunda linha,
        # também centralizada (pedido do Eng. Rodrigo, 19/11/2026 18h10 Cuiabá)
        meio = (pe + topo) / 2
        if L <= topo - pe - 0.2:
            inicio = _fora_do_nivel(palavras, meio - L / 2, b.nivel_cota)
            d.palavras(N_TEXTOS, palavras, (x + CHAMADA_BARRA, inicio), T, 90.0)
        else:
            l1, l2 = comprimento_linha(palavras[:3]), comprimento_linha(palavras[3:])
            inicio = _fora_do_nivel(palavras[:3], meio - l1 / 2, b.nivel_cota)
            d.palavras(N_TEXTOS, palavras[:3], (x + CHAMADA_BARRA, inicio), T, 90.0)
            d.palavras(N_TEXTOS, palavras[3:], (x + CHAMADA_BARRA + LINHA2,
                                               _fora_do_nivel(palavras[3:], meio - l2 / 2, b.nivel_cota)), T, 90.0)
        if simbolo:
            d.simbolo((x + SIMBOLO, inicio - SIMBOLO), b.simbolo)
        return topo
    inicio = y_base + INICIO_CHAMADA_BARRA
    if inicio + L > y_topo - 0.1:                 # lance baixo: desce até 0,3 acima do nível
        inicio = max(y_base + 0.3, y_topo - 0.1 - L)
    if afastada(inicio):
        return topo
    if inicio + L > y_topo - 0.1:                 # ainda não cabe: «C=» numa segunda linha ao lado, sem cruzar o nível
        d.palavras(N_TEXTOS, palavras[:3], (x + CHAMADA_BARRA, inicio), T, 90.0)
        d.palavras(N_TEXTOS, palavras[3:], (x + CHAMADA_BARRA + LINHA2, inicio), T, 90.0)
    else:
        d.palavras(N_TEXTOS, palavras, (x + CHAMADA_BARRA, inicio), T, 90.0)
    if simbolo:
        d.simbolo((x + SIMBOLO, inicio - SIMBOLO), b.simbolo)
    return topo


def _sobe_alternada(p) -> int:
    """cm que o pé da posição do grupo da emenda alternada fica acima do nível da base do lance (FR.2b, D-1160)."""
    return int(p.medidas_cm[0]) if getattr(p, "alternada", False) and p.medidas_cm else 0


def _sobe_no_reservatorio(arm, b, ultimo_lance: bool) -> bool:
    """A barra do último lance que sobe acima do fundo do reservatório (FR.2a, D-1069): leva a cota da subida."""
    return (ultimo_lance and arm is not None and int(getattr(arm, "topo_reservatorio_cm", 0) or 0) > 0
            and b.pos.tipo in ("arranque", "longitudinal") and not getattr(b.pos, "morre", False))


def _cota_vertical(d: _Det, x: float, y0: float, y1: float, valor: str, lado: float = -1.0) -> None:
    """Cota à esquerda da barra (embutimento, descida da espera; `lado` = 1: à direita, o traspasse do tirante): a
    linha a 0,45, as chamadas de 0,2 a 0,63, no estilo de cota dos detalhes (`estilos_cota.DETALHE`)."""
    d.cota((x, y0), (x, y1), (lado, 0.0), valor, afastamento=COTA_BARRA)


@_do_conjunto(lambda x_f, y0, y1, q, marca, phi_t, s_txt, grampos, outros=(), pecas=1:
              [f"N{marca}", *(f"N{m}" for m, _g in grampos), *(f"N{m}" for m, _k in outros)])
def _texto_faixa(d: _Det, x_f: float, y0: float, y1: float, q: int, marca: int, phi_t: float, s_txt: str,
                 grampos, outros=(), pecas: int = 1) -> None:
    """Texto da faixa em duas linhas centradas no meio do lance − 0,08, uma de cada lado da linha: à esquerda
    «Nk nXNg», à direita «q ø φ C/s» (P7: «N2 4XN3» / «17 ø 6.3 C/18»). `outros`: os outros estribos da camada (L e
    U, um por retângulo; P5: «N2 8XN3 N4»)."""
    linhas = _linhas_da_faixa(y0, y1, q, marca, phi_t, s_txt, grampos, outros, pecas)
    for palavras, dx, inicio in linhas:
        d.palavras(N_TEXTOS, palavras, (x_f + dx, inicio), T, 90.0)


def _linhas_da_faixa(y0: float, y1: float, q: int, marca: int, phi_t: float, s_txt: str, grampos, outros=(),
                     pecas: int = 1) -> list[tuple[list[str], float, float]]:
    """[(palavras, x da linha a partir da faixa, início em y)] do texto da faixa (`_texto_faixa`)."""
    a = [f"{pecas}XN{marca}" if pecas > 1 else f"N{marca}"] + [f"{g}XN{m}" if g > 1 else f"N{m}" for m, g in grampos] + [f"{k}XN{m}" if k > 1 else f"N{m}" for m, k in outros]
    b = [str(q), palavras_bitola(phi_t), f"C/{s_txt}"]
    centro = (y0 + y1) / 2 + FAIXA_CENTRO
    livre = y1 - y0 - 2 * FOLGA_FAIXA_NIVEL
    if y1 > y0 and max(comprimento_linha(a), comprimento_linha(b)) <= livre:
        # cabe entre os níveis: sem encostar neles (o centro −0,08 levava o pé do texto para o nível de baixo)
        L = max(comprimento_linha(a), comprimento_linha(b))
        centro = min(max(centro, y0 + FOLGA_FAIXA_NIVEL + L / 2), y1 - FOLGA_FAIXA_NIVEL - L / 2)
    linhas = [(a, FAIXA_A, centro - comprimento_linha(a) / 2)]
    if y1 > y0 and comprimento_linha(a) > livre >= max(comprimento_linha(p) for p in (a[1:], a[:1])) and len(a) > 1:
        # T.7c: «2XN19 12XN20» num lance de 1,00 m encostava nos dois níveis; o estribo numa linha e os grampos noutra
        linhas = [(p, FAIXA_A - k * FAIXA_LINHA, centro - comprimento_linha(p) / 2) for k, p in enumerate((a[1:], a[:1]))]
    if y1 > y0 and comprimento_linha(b) > livre and len(b) == 3:
        # lance curto (térreo de 1,00 m da OBRA-3, P1: «9 ø 5 C/12» com 2,0 no lance de 2,0 encostava nos dois níveis;
        # Eng. Rodrigo 08/12/2026, «verifique a sobreposição de textos»): «C/s» numa segunda linha à direita
        b1, b2 = b[:2], b[2:]
        if comprimento_linha(b1) <= livre:
            centro = min(max(centro, y0 + FOLGA_FAIXA_NIVEL + comprimento_linha(b1) / 2), y1 - FOLGA_FAIXA_NIVEL - comprimento_linha(b1) / 2)
        return linhas + [(b1, FAIXA_B, centro - comprimento_linha(b1) / 2),
                         (b2, FAIXA_B + FAIXA_LINHA, centro - comprimento_linha(b2) / 2)]
    return linhas + [(b, FAIXA_B, centro - comprimento_linha(b) / 2)]


def pe_do_texto_faixa(*args, **kwargs) -> float:
    """O y mais baixo do texto da faixa do lance (mesmos argumentos de `_linhas_da_faixa`)."""
    return min(inicio for _p, _dx, inicio in _linhas_da_faixa(*args, **kwargs))


# ------------------------------------------------------------------------------------------------ documentos
def _dobrada(p, q, pe: float, la, E: int, gancho_cm: int = 0):
    """A posição engarrafada (fatia 5, P1 Lance 5): ◇, com a cota à esquerda do trecho reto (do pé à dobra). O arranque
    junto com o 1º lance (`gancho_cm`) tem também a dobra no pé."""
    if not getattr(p, "engarrafa", False):
        return None
    lv, e, acima = p.medidas_cm
    reto = p.comprimento_cm - gancho_cm - acima - math.ceil(math.hypot(lv, e) - 1e-6)
    return _Barra(p, q, "engarrafa", pe, cota_esq=reto / 100.0, nivel_cota=la.cota_topo * 100.0 / E - lv / E,
                  gancho_cm=gancho_cm)


def _barras_do_lance(arm, lances, i: int, E: int, embutimento) -> tuple[list, list]:
    """(_Barra do lance i, esperas que nascem nele): pé em cm de papel. O símbolo: cheia quando a barra termina no
    lance (último lance, ou o de cima é menor e tem as próprias esperas), aberta quando continua."""
    from estructo.aplicacoes.pilar_desenho import _das_posicoes
    la = lances[i]
    emendas = {e.nivel: e for e in arm.emendas}
    cima = emendas.get(lances[i + 1].nivel) if i + 1 < len(lances) else None
    termina = i == len(lances) - 1 or (cima is not None and cima.no_lance_de_baixo)
    simb = "cheia" if termina else "aberta"
    arr = [(p, p.quantidades[0]) for p in arm.posicoes if p.tipo == "arranque"]
    base = la.cota_base * 100.0 / E
    saida = []
    if i == 0 and arr:
        # arranque separado (U.13e3f, padrão desde 19/11/2026): a barra curta da fundação e as barras do lance, que
        # começam no nível da base
        proprias = _das_posicoes(arm, "longitudinal", la.nivel)
        for p, q in arr:
            # separado, a barra curta faz traspasse com as barras do lance: continua (○, regra do Eng. Rodrigo de
            # 19/11/2026: morre só a barra sem outra no mesmo alinhamento acima); junto, segue a regra do lance
            # FR.2b e as que morrem ou dobram junto com o 1º lance: o pé igual ao do outro arranque, já cotado nele
            repete = getattr(p, "alternada", False) or (p is not arr[0][0] and (
                getattr(p, "morre", False) or getattr(p, "engarrafa", False)))
            if getattr(p, "curto", False) and p.medidas_cm:
                # FR.2c2 (D-1162): o grupo curto entra só a entrada curta na fundação alta, reto, cotado à esquerda
                entra = p.medidas_cm[0] / 100.0
                saida.append(_Barra(p, q, "aberta" if proprias else simb, base - entra * 100.0 / E, cota_esq=entra,
                                    nivel_cota=base))
                continue
            if getattr(p, "engarrafa", False):       # junto e dobrada no topo do lance: a cota é a do trecho reto
                saida.append(_dobrada(p, q, base - embutimento * 100.0 / E, la, E, arm.gancho_arranque_cm))
                saida[-1].repete_pe = repete
                continue
            simb_p = "aberta" if proprias else "cheia" if getattr(p, "morre", False) else simb
            saida.append(_Barra(p, q, simb_p, base - embutimento * 100.0 / E,
                                cota_esq=None if repete else embutimento, gancho_cm=arm.gancho_arranque_cm,
                                nivel_cota=None if repete else base, repete_pe=repete))
        for p, q in proprias:
            sobe = _sobe_alternada(p)
            saida.append(_dobrada(p, q, base, la, E) or _Barra(p, q, "cheia" if getattr(p, "morre", False) else simb,
                                                            base + sobe / E, cota_esq=sobe / 100.0 or None,
                                                            nivel_cota=base if sobe else None))
    else:
        e_pe = emendas.get(la.nivel)
        desce = e_pe.descida_cm / 100.0 if e_pe is not None and e_pe.no_lance_de_baixo else 0.0
        for p, q in _das_posicoes(arm, "longitudinal", la.nivel):
            sobe = _sobe_alternada(p)
            if sobe:
                # FR.2b (D-1160): o grupo da emenda alternada nasce acima do nível, cotado à esquerda
                saida.append(_Barra(p, q, simb, base + sobe / E, cota_esq=sobe / 100.0, nivel_cota=base))
            else:
                # a que não tem barra acima no mesmo alinhamento morre (●), regra do Eng. Rodrigo de 19/11/2026
                saida.append(_dobrada(p, q, base - desce * 100.0 / E, la, E)
                             or _Barra(p, q, "cheia" if getattr(p, "morre", False) else simb,
                                       base - desce * 100.0 / E, cota_esq=desce or None,
                                       nivel_cota=base if desce else None))
            passa = getattr(p, "passa", ())
            if la.nivel in passa if passa else (i and lances[i - 1].nivel in p.lances
                                                and p.quantidade < sum(p.quantidades or [0])):
                # OBRA-3 R02 P11/P14/P15/P22 (Eng. Rodrigo, 08/12/2026: «por que o último lance tem um comprimento
                # grande?»): a barra do TQS que sobe do lance de baixo (T.10c2: as mesmas barras nos dois lances, a
                # quantidade conta uma vez) já está desenhada lá com o comprimento inteiro; aqui ela só passa: entra
                # na seção, mas não nasce de novo. A posição repetida lance a lance (barra própria em cada um, a
                # quantidade é a soma) segue desenhada em cada lance
                saida[-1].continua = True
    # chumbadores (fatia 5, PE44 do escritório): cruzam o nível de cima, com a parte de baixo cotada à esquerda
    topo_l = la.cota_topo * 100.0 / E
    for p, q in _das_posicoes(arm, "chumbador", la.nivel):
        abaixo = p.medidas_cm[0]
        saida.append(_Barra(p, q, "nasce", topo_l - abaixo / E, cota_esq=abaixo / 100.0, nivel_cota=topo_l))
    if getattr(arm, "tirante", False):
        for b in saida:
            b.tirante = True
            if cima is not None and not cima.no_lance_de_baixo and not getattr(b.pos, "morre", False) \
                    and b.pos.tipo in ("arranque", "longitudinal"):
                b.traspasse_cm = cima.comprimento_cm
    if i == len(lances) - 1 and getattr(arm, "gancho_topo_cm", 0):
        # tirante (fatia 7): as barras que chegam ao topo dobram dentro da viga de cima
        for b in saida:
            if b.pos.tipo in ("arranque", "longitudinal") and not getattr(b.pos, "morre", False) \
                    and not (b.pos.tipo == "arranque" and _das_posicoes(arm, "longitudinal", la.nivel)):
                b.gancho_topo_cm = arm.gancho_topo_cm
    esperas = []
    if cima is not None and cima.no_lance_de_baixo:
        topo = la.cota_topo * 100.0 / E
        for p, q in _das_posicoes(arm, "longitudinal", lances[i + 1].nivel):
            esperas.append(_Barra(p, q, "nasce", topo - cima.descida_cm / E, cota_esq=cima.descida_cm / 100.0,
                                  nivel_cota=topo))
    return saida, esperas


def _com_niveis(docs, lances, nivel_base: str):
    """Os níveis do pilar (nome e cota, m) em cada documento, para o editor do ferro mostrar o piso de cima e o de
    baixo (pedido do Eng. Rodrigo, 22/11/2026)."""
    niveis = [{"nome": nivel_base, "cota": lances[0].cota_base}] + [{"nome": la.nivel, "cota": la.cota_topo}
                                                                     for la in lances]
    for doc in docs:
        if isinstance(doc.aplicacao, dict):
            doc.aplicacao["niveis"] = niveis
    return docs


def texto_lances(lances, a: int, b: int, *, deslocamento: int = 0, sempre_intervalo: bool = False) -> str:
    """«Lance k» ou «Lances i - j» dos lances[a:b] do pilar. Com a numeração do edifício nos lances (D-1360,
    `LanceArmacao.numeros`), os números do TQS: «P101 Lances 3 - 4» (nasce no Superior), «P1 Lances 1 - 4» (o lance
    contínuo pelo Hall leva o 3 e o 4), «P301 Lance 5»; sem ela, a ordem no pilar (a partir de `deslocamento`)."""
    ini, fim = getattr(lances[a], "numeros", ()), getattr(lances[b - 1], "numeros", ())
    if ini and fim:
        i, j = ini[0], fim[1]
        return f"Lance {i}" if i == j else f"Lances {i} - {j}"
    i, j = deslocamento + a + 1, deslocamento + b
    return f"Lance {i}" if i == j and not sempre_intervalo else f"Lances {i} - {j}"


def _lances_ap(lances) -> list[dict]:
    """Os lances desenhados no documento, para o editor navegar entre eles (pedido do Eng. Rodrigo, 24/11/2026): o id
    do lance (o mesmo das barras na seção), o nível do topo e as cotas (m), que são também a ordenada no desenho."""
    return [{"lance": getattr(la, "lance_id", "") or la.nivel, "nivel": la.nivel, "base": la.cota_base,
             "topo": la.cota_topo} for la in lances]


def _documento(nome, titulo, d: _Det, E, S, modelo, aplicacao) -> dd.DocumentoDesenho:
    doc = dd.DocumentoDesenho(tipo="armadura_pilar", nome=nome, escala=E,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=d.objetos)
    doc.aplicacao = {"tipo": aplicacao.pop("tipo", "pilar"), "formato": FORMATO_TQS, "escala": E, "escala_secao": S,
                     "modelo": modelo, "titulo": titulo, "objetos": [o.id for o in doc.objetos],
                     "barras_secao": dict(d.barras_secao), "nascem_secao": list(d.nascem_secao),
                     "barras_do_corte": {k: dict(v) for k, v in d.barras_do_corte.items()},
                     "pecas_dos_lances": [list(ids) for ids in d.lances],
                     **({"secoes_agrupadas": d.secoes_agrupadas} if d.secoes_agrupadas else {}), **aplicacao}
    return doc


def _faixa(d: _Det, info, x_f: float, y0: float, y1: float, s_m: float, q_est: int, fundacao=None,
           grampos_na_fundacao: bool = False) -> None:
    """Faixa do estribo e dos grampos no lance. `fundacao` = (fundo, q): os estribos do arranque dentro da fundação
    (D-420), na mesma faixa do estribo, que desce até o fundo; os grampos ficam só no lance, menos na armação do TQS
    (`grampos_na_fundacao`), que os põe também na fundação: a chamada já dizia «3 N3 N4» e o total do lance, mas a
    tabela de ferros contava só os do lance (T.7b, OBRA-3 P2 N4: 41 em vez de 43)."""
    fe = info["estribo"]
    y_e, q_e = (fundacao[0], q_est + fundacao[1]) if fundacao else (y0, q_est)
    fe.faixa = [(d.p(x_f), d.p(y_e)), (d.p(x_f), d.p(y1)), s_m, q_e]
    for fo in info.get("estribos", ()):         # L e U: os outros estribos da camada, na mesma faixa (sem a linha)
        fo.faixa = [(d.p(x_f), d.p(y_e)), (d.p(x_f), d.p(y1)), s_m, q_e]
        fo.faixa_desenhada = False
    for fi, _g in info.get("internos", ()):    # estribos internos (TQS V26, 28/11/2026): a faixa do principal
        fi.faixa = [(d.p(x_f), d.p(y_e)), (d.p(x_f), d.p(y1)), s_m, q_e]
        fi.faixa_desenhada = False
    for fg, _g in info["grampos"]:
        y_g, q_g = (y_e, q_e) if grampos_na_fundacao else (y0, q_est)
        fg.faixa = [(d.p(x_f), d.p(y_g)), (d.p(x_f), d.p(y1)), s_m, q_g]


def _grampos_de_topo(d: _Det, arm, la, x: float, yt: float) -> None:
    """Grampo de topo em U sobre as barras do último lance (armação importada do TQS, P1 N7 do Mod-Padrão): a perna em
    pé do nível para baixo, com a medida à esquerda, a largura a 45° no topo e a chamada em pé à direita, como no
    desenho do TQS («3 N7 ø 5 C/22.5 C=95»)."""
    if arm is None:
        return
    for p in arm.posicoes:
        if p.tipo != "grampo_topo" or la.nivel not in p.lances:
            continue
        with d.no_conjunto(*_n(p)):                  # a chamada e as medidas saem e mudam com o grampo (T.7b)
            perna, larg = p.medidas_cm
            q = p.quantidades[p.lances.index(la.nivel)]
            y1 = yt - 0.06
            y0 = y1 - perna / d.E
            w = larg / d.E / math.sqrt(2.0)
            d.ferro(Ferro(pontos=[(x, y0), (x, y1), (x + w, y1 + w)], bitola=p.bitola_mm, aco=ACO_FERRO["CA-60"]
                          if p.bitola_mm in (4.2, 5.0, 6.0) else ACO_FERRO["CA-50"], marca=p.numero, quantidade=q,
                          tipo="generico", comprimento_cm=p.comprimento_cm, arcos=[]))
            _cota_vertical(d, x, y0, y1, f"{perna:g}")
            d.texto(N_TEXTOS, f"{larg:g}", (x + w + 0.05, y1 + w + 0.03), T)    # acima da linha do nível
            palavras = [str(q), f"N{p.numero}", palavras_bitola(p.bitola_mm)]
            l2 = ([f"C/{texto_bitola(p.espacamento_cm)}"] if p.espacamento_cm else []) + [f"C={p.comprimento_cm}"]
            topo_txt = y1 - 0.15
            d.palavras(N_TEXTOS, palavras, (x + CHAMADA_BARRA, topo_txt - comprimento_linha(palavras)), T, 90.0)
            d.palavras(N_TEXTOS, l2, (x + CHAMADA_BARRA + LINHA2, topo_txt - comprimento_linha(l2)), T, 90.0)


def _faixa_da_fundacao(d: _Det, arm, p_est, la, x_f: float, yb: float, E: int, s_m: float, grampos=(),
                       pe_do_lance: float | None = None, outros=(), pecas: int = 1):
    """D-420 (modelo P26): o trecho da faixa abaixo do nível da base, com o texto «Nk» / «q ø φ C/s» dos estribos
    dentro da fundação. Devolve (fundo, q) para a `_faixa`, ou None sem arranque. `pe_do_lance`: o y mais baixo do
    texto da faixa do lance (D-1545: no lance curto ele desce abaixo do nível da base, e o da fundação fica abaixo
    dele com a folga dos níveis; OBRA-1 P1: «C/15» da fundação encostava no «4» do lance de 50 cm)."""
    q = arm.estribos_fundacao
    if not q or arm.embutimento_arranque is None:
        return None
    fundo = yb - arm.embutimento_arranque * 100.0 / E
    s_txt = texto_bitola(s_m * 100)
    # o texto inteiro abaixo do nível da base (embutimento curto: o texto passa do trecho e desce)
    L = max(comprimento_linha([f"N{p_est.numero}"]), comprimento_linha([str(q), palavras_bitola(la.estribo_mm),
                                                                       f"C/{s_txt}"]))
    marcas_g = [(p.numero, g) for p, g in grampos] if getattr(arm, "grampos_fundacao", False) else []
    if outros:                   # T.7f: os estribos das outras pernas entram na linha, que não pode tocar no nível
        L = max(L, comprimento_linha([f"{max(k, 10)}XN{m}" for m, k in [(p_est.numero, pecas), *marcas_g, *outros]]))
    topo = yb if pe_do_lance is None else min(yb, pe_do_lance)
    centro = min((fundo + yb) / 2 + FAIXA_CENTRO, topo - FOLGA_FAIXA_NIVEL - L / 2)
    _texto_faixa(d, x_f, centro - FAIXA_CENTRO, centro - FAIXA_CENTRO, q, p_est.numero, la.estribo_mm, s_txt, marcas_g,
                 outros=outros, pecas=pecas)
    return fundo, q


def _moldura(d: _Det, x0: float, x1: float, y0: float, y1: float) -> None:
    d.poli(N_INDICACAO, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])


def _x_titulo(w: float, esq: float, x_r: float) -> tuple[float, float]:
    """(x do título, esquerda da moldura): título alinhado à esquerda, `RECUO_TITULO` para dentro da moldura (pedido do
    Eng. Rodrigo, 23/11/2026); se não cabe, a moldura cresce para a esquerda."""
    esq = min(esq, x_r - w - 2 * RECUO_TITULO)
    return esq + RECUO_TITULO, esq


def documentos(nome: str, lances, arm, *, nivel_base: str, cobrimento: float, aco: str = "CA-50",
               aco_estribo: str = "CA-60", embutimento_arranque: float | None = None, arranjos=None,
               modelo: str = MODELO_PRUMADA, escala_secao: int = 25, escala_elevacao: int = 35,
               posicao_estribo: str = ESTRIBO_ABAIXO, vezes: int = 1,
               altura_max_cm: float | None = None, nome_nivel: str | None = None,
               secoes_iguais: str = SECOES_EM_TODOS) -> list[dd.DocumentoDesenho]:
    """Documentos «armadura_pilar» do pilar no modelo do escritório: um por lance (`MODELO_LANCE`, «P7 Lance 4») ou um
    com a prumada inteira (`MODELO_PRUMADA`, «P26 Lances 1 - 3»). Seção retangular, sem engarrafamento; os outros casos
    (L, U, circular, engarrafamento) ainda saem pelo desenho anterior (`pilar_desenho.documento`), um documento.
    `vezes`: pilares iguais; o «nX» vai à direita do título, já com o lugar reservado (sem cruzar nada).
    `altura_max_cm`: altura útil da folha (cm de papel); a prumada maior se divide em trechos de lances.
    `nome_nivel`: critério `detalhamento_nome_nivel` (o nome sem a numeração do TQS, padrão desde a EO.5; o completo; ou só
    as iniciais: FUN, TER, TIP1). `secoes_iguais`: critério `pilares_secoes_iguais`, só na prumada (T.7l)."""
    from estructo.aplicacoes import pilar_desenho as pdz
    marca = pdz.NOME_DO_NIVEL.set(nome_nivel or pdz.NOME_CURTO)
    try:
        return _documentos(nome, lances, arm, nivel_base=nivel_base, cobrimento=cobrimento, aco=aco,
                           aco_estribo=aco_estribo, embutimento_arranque=embutimento_arranque, arranjos=arranjos,
                           modelo=modelo, escala_secao=escala_secao, escala_elevacao=escala_elevacao,
                           posicao_estribo=posicao_estribo, vezes=vezes, altura_max_cm=altura_max_cm, secoes_iguais=secoes_iguais)
    finally:
        pdz.NOME_DO_NIVEL.reset(marca)


def _documentos(nome: str, lances, arm, *, nivel_base: str, cobrimento: float, aco: str, aco_estribo: str,
                embutimento_arranque: float | None, arranjos, modelo: str, escala_secao: int, escala_elevacao: int,
                posicao_estribo: str, vezes: int, altura_max_cm: float | None, secoes_iguais: str) -> list[dd.DocumentoDesenho]:
    from estructo.aplicacoes import pilar_desenho as pdz
    lances = list(lances)
    if modelo not in MODELOS:
        raise ValueError(f"modelo de detalhamento desconhecido: {modelo}")
    if posicao_estribo not in POSICOES_ESTRIBO:
        raise ValueError(f"posição do estribo desconhecida: {posicao_estribo}")
    if secoes_iguais not in SECOES_IGUAIS:
        raise ValueError(f"opção das seções iguais desconhecida: {secoes_iguais}")
    formas = {la.forma for la in lances}
    especial = len(formas) == 1 and formas <= {"circular", *COMPOSTAS}    # fatia 4 de pilares (20/11/2026)
    lidas = any(la.contorno for la in lances)     # T.7f: a seção do TQS muda de forma entre os lances (a L que vira retângulo)
    escritorio = any(getattr(p, "engarrafa", False) for p in arm.posicoes)   # fatia 5: engarrafamento do P1
    # T.7c: as barras do TQS já vêm com o traspasse dele na seção que diminui; o desenho anterior não conhece os 2
    # estribos em U por camada
    do_tqs = so_tqs.ativo() or any(getattr(p, "aberto", False) for p in arm.posicoes)
    if (formas != {"retangular"} and not especial and not lidas) or (arm.engarrafamentos and not escritorio and not do_tqs):
        return [pdz.documento(nome, lances, arm, nivel_base=nivel_base, cobrimento=cobrimento, aco=aco,
                              aco_estribo=aco_estribo, embutimento_arranque=embutimento_arranque, arranjos=arranjos)]
    if arranjos is None:
        arranjos = [la.arranjo or ((2, 2) if la.forma == "retangular" else (0, 0)) for la in lances]
    for la, arr in zip(lances, arranjos, strict=True):
        if especial or la.forma != "retangular":
            continue
        if arr is None:          # OBRA-9 P23 (11/12/2026): o lance sem arranjo não derruba o detalhe do edifício
            raise ValueError(f"o lance {la.nivel} não tem o arranjo das barras")
        nx, ny = arr
        if nx < 2 or ny < 2 or 2 * nx + 2 * (ny - 2) != la.n_barras:
            raise ValueError(f"o arranjo ({nx}, {ny}) não dá as {la.n_barras} barras do lance {la.nivel}")
    if len(lances) == 1:
        arm = numeracao_do_lance(arm)
    if embutimento_arranque is None:
        embutimento_arranque = arm.embutimento_arranque
    elif arm.embutimento_arranque is None or abs(embutimento_arranque - arm.embutimento_arranque) > 1e-9:
        raise ValueError("o embutimento do desenho difere do da armação")
    E, S = escala_elevacao, escala_secao
    estilo = ESTILOS[modelo]
    dados = pdz.dados_da_aplicacao(nome, lances, arm, arranjos, nivel_base=nivel_base, cobrimento=cobrimento, aco=aco,
                                   aco_estribo=aco_estribo, embutimento_arranque=embutimento_arranque)
    def parte(arm, i, la):
        estribos = pdz._das_posicoes(arm, "estribo", la.nivel)
        if not estribos:
            raise ValueError(f"sem posição estribo no lance {la.nivel}")
        estribos.sort(key=lambda pq: not getattr(pq[0], "aberto", False))    # os 2 U são o estribo da camada, com outro numerado antes
        p_est, q_est = estribos[0]
        if getattr(p_est, "aberto", False):
            q_est //= 2                         # pilar-parede (fatia 6): 2 estribos em U por camada
        if i == 0:
            q_est -= arm.estribos_fundacao      # D-420: os da fundação têm a faixa deles, abaixo do nível da base
        if q_est <= 0:
            # 07/12/2026 (emissão real, OBRA-4: «integer modulo by zero» nos grampos derrubava os pilares da obra toda):
            # sem estribo no lance, o pilar vira aviso no `detalhar_ou_avisar`, como o lance sem posição de estribo
            raise ValueError(f"sem estribo no lance {la.nivel} fora da fundação")
        if la.forma in COMPOSTAS:                    # um estribo por retângulo (D-316): todos vão para a seção
            # T.7c: a camada tem um estribo do retângulo que não se repete (a alma da U); o TQS pode numerar antes o das
            # duas abas (OBRA-7 P13: N3 2 × 19 e N4 19), e as camadas sairiam dobradas
            # T.7f: com a seção lida, as camadas são as do estribo repartidas pelas vezes dele na seção (a L de pernas iguais
            # com um número só tem dois por camada)
            p_est = sorted(estribos, key=lambda pq: (pq[1] / (n := _por_camada(la, pq[0]) or 1), n))   # com os da fundação incluídos
            q_est += p_est[0][1] // (_por_camada(la, p_est[0][0]) or 1) - estribos[0][1]
        grampos = []
        if la.forma == "retangular" and len(estribos) > 1:
            # estribos internos escolhidos pelas barras (TQS V26, 28/11/2026): vão à seção junto com os grampos, com
            # quantos há em cada camada (dois iguais: «2x»)
            camadas = estribos[0][1] // (2 if getattr(p_est, "aberto", False) else 1)
            grampos += [(p_x, max(1, round(q_x / camadas))) for p_x, q_x in estribos[1:]]
        for p_g in (p for p in arm.posicoes if p.tipo == "grampo" and la.nivel in p.lances):
            q_g = p_g.quantidades[p_g.lances.index(la.nivel)]
            if i == 0 and getattr(arm, "grampos_fundacao", False):
                q_g -= q_g // (q_est + arm.estribos_fundacao) * arm.estribos_fundacao   # TQS: também na fundação
            if q_g % q_est:
                raise ValueError(f"grampos do lance {la.nivel} fora das camadas de estribo")
            grampos.append((p_g, q_g // q_est))
        barras, esperas = _barras_do_lance(arm, lances, i, E, embutimento_arranque or 0.0)
        if not barras:
            raise ValueError(f"sem posição longitudinal no lance {la.nivel}")
        return la, p_est, q_est, grampos, barras, esperas if modelo == MODELO_LANCE else []
    if modelo == MODELO_LANCE:
        # D-418 (Eng. Rodrigo, 19/11/2026): detalhado por lance, cada lance tem a sua numeração (N1 em cada folha)
        partes = [parte(numeracao_do_lance(arm, la.nivel), i, la) for i, la in enumerate(lances)]
    else:
        partes = [parte(arm, i, la) for i, la in enumerate(lances)]
    if modelo == MODELO_LANCE:
        docs = []
        for i, (la, p_est, q_est, grampos, barras, esperas) in enumerate(partes):
            d = _lance_isolado(E, S, estilo, lances, i, arranjos[i], la, p_est, q_est, grampos, barras, esperas,
                               cobrimento, aco, la.aco_estribo or aco_estribo, posicao_estribo,
                               lances[i - 1].nivel if i else nivel_base, nome, vezes, arm)
            titulo = f"{nome} Lance {i + 1}"
            ap = {"dados": dados} if i == 0 else {"tipo": "pilar_lance", "pilar": nome}
            docs.append(_documento(f"{nome} Lance {i + 1}", titulo, d, E, S, modelo,
                                   {**ap, "lances": _lances_ap([la])}))
        return _com_niveis(docs, lances, nivel_base)

    def prumada(a, b):
        return _prumada(E, S, estilo, lances[a:b], arranjos[a:b], partes[a:b], cobrimento, aco, aco_estribo,
                        posicao_estribo, lances[a - 1].nivel if a else nivel_base, nome, vezes, a,
                        lances[b] if b < len(lances) else None, arm, secoes_iguais)

    def altura(d):
        cx = caixa_de(d.objetos, d.m)
        return (cx[3] - cx[1]) / d.m
    # a prumada que passa da altura útil da folha (`altura_max_cm`) se divide em trechos de lances consecutivos, o
    # maior que cabe em cada um («P1 Lances 1 - 4», «P1 Lances 5 - 8»), como os títulos do modelo
    trechos, a = [], 0
    while a < len(lances):
        b, d = a + 1, prumada(a, a + 1)
        # T.7c: o lance que o TQS não desenhou fica fora e parte a prumada («Lances 1 - 2», «Lances 4 - 9»)
        fim = next((k for k in range(b, len(lances)) if lances[k].cota_base > lances[k - 1].cota_topo + 0.01), len(lances))
        while altura_max_cm is not None and b < fim:
            d2 = prumada(a, b + 1)
            if altura(d2) > altura_max_cm:
                break
            b, d = b + 1, d2
        if altura_max_cm is None:
            b, d = fim, prumada(a, fim)
        trechos.append((a, b, d))
        a = b
    if len(trechos) == 1:
        # um lance só: «P1 Lance 1», como o título do modelo do lance isolado («P7 Lance 4»), não «Lances 1 - 1»
        t = f"{nome} {texto_lances(lances, 0, len(lances))}"
        return _com_niveis([_documento(nome, t, trechos[0][2], E, S, modelo,
                                       {"dados": dados, "lances": _lances_ap(lances)})], lances, nivel_base)
    docs = []
    for a, b, d in trechos:
        t = f"{nome} {texto_lances(lances, a, b, sempre_intervalo=True)}"
        ap = {"dados": dados} if a == 0 else {"tipo": "pilar_lance", "pilar": nome}
        docs.append(_documento(t, t, d, E, S, modelo, {**ap, "lances": _lances_ap(lances[a:b])}))
    return _com_niveis(docs, lances, nivel_base)


_ORDEM_DO_LANCE = {"arranque": 0, "longitudinal": 1, "chumbador": 1.5, "estribo": 2, "grampo": 3, "grampo_topo": 4}


def numeracao_do_lance(arm, nivel: str | None = None):
    """Numeração do detalhe de um lance, como no modelo DET-PILARES do escritório (P7 Lance 4: N1 as longitudinais,
    N2 o estribo, N3 o grampo; P13 Lance 4: N1 a N3 as longitudinais, N4 o estribo, N5 o grampo): primeiro o ferro
    longitudinal (o arranque, quando há, e as barras), depois os estribos e por fim os grampos, na ordem em que a
    armação os criou dentro de cada tipo. Na prumada de vários lances fica a numeração da armação, por pilar (P26: N1
    o arranque, depois os estribos e as longitudinais de baixo para cima; D-311). `nivel`: só as posições desse lance
    entram na numeração (D-418, Eng. Rodrigo 19/11/2026: detalhado por lance, cada lance tem a sua numeração); as
    outras ficam depois delas, só para as esperas desenhadas sem posição. A armação importada do TQS fica com os
    números do TQS (T.7b: o P301, de um lance, saía com o N1 e o N2 trocados em relação à tabela de ferros dele)."""
    from dataclasses import replace
    if getattr(arm, "numeracao_fixa", False):
        return arm

    def fora(p):
        return nivel is not None and nivel not in p.lances
    ordem = sorted(arm.posicoes, key=lambda p: (fora(p), _ORDEM_DO_LANCE.get(p.tipo, 9), p.numero))
    if [p.numero for p in ordem] == list(range(1, len(ordem) + 1)):
        return arm
    return replace(arm, posicoes=tuple(replace(p, numero=i + 1) for i, p in enumerate(ordem)))


def _anexar(d: _Det, g: _Det, dx: float, dy: float) -> None:
    _mover(g.objetos, d.p(dx), d.p(dy))
    d.objetos += g.objetos
    d.barras_secao.update(g.barras_secao)
    d.nascem_secao += g.nascem_secao


GAP_COTA_LONGA = 0.6     # prumada: espaço a mais à esquerda da barra engarrafada ou do chumbador (cota à esquerda)


def _cota_longa(b) -> bool:
    return b.cota_esq is not None and (getattr(b.pos, "engarrafa", False) or b.pos.tipo == "chumbador")


def _na_ordem(barras) -> list:
    """As barras que nascem no lance, da direita para a esquerda na prumada: a engarrafada e o chumbador (fatia 5) mais à
    direita, longe do pé-direito e do nome do nível."""
    return sorted((b for b in barras if not b.continua), key=lambda b: 0 if b.pos.tipo == "arranque" else 1 if (
        getattr(b.pos, "engarrafa", False) or b.pos.tipo == "chumbador") else 2)


def _sobe_com_cota(b) -> bool:
    return b.cota_esq is not None and getattr(b.pos, "alternada", False)


def _cotas_entre_as_barras(barras) -> float:
    """T.7c: quantos espaços de cota a mais a coluna do lance pede quando duas posições nascem acima do nível (OBRA-7 PE3: a
    cota de 48 do N7 passava pela chamada do N8, e a do N8 pelo nome do nível)."""
    ordem = _na_ordem(barras)
    if not any(_sobe_com_cota(b) for b in ordem[:-1]):
        return 0
    return sum(_cota_longa(b) or _sobe_com_cota(b) for b in ordem) + (0.5 if _sobe_com_cota(ordem[-1]) else 0)


def _x_barras(barras, x_ini: float) -> list[float]:
    """x das barras em pé: a primeira em x_ini (mais o espaço da cota à esquerda, se tem), as outras a 0,7 (idem)."""
    xs, x = [], x_ini
    for j, b in enumerate(barras):
        if b.cota_esq is not None:
            x += COTA_BARRA + COTA_ALEM + COTA_TEXTO + T
        xs.append(x)
        x += PASSO_BARRAS
    return xs


def _lance_isolado(E, S, estilo, lances, i, arranjo, la, p_est, q_est, grampos, barras, esperas, cobrimento, aco,
                   aco_t, posicao_estribo, nome_base, nome, vezes=1, arm=None) -> _Det:
    d = _Det(E, S, estilo)
    la_cima = lances[i + 1] if i + 1 < len(lances) else None
    q_fund = arm.estribos_fundacao if arm is not None and i == 0 else 0
    g, info = _grupo_secao(E, S, estilo, la, arranjo, barras, esperas, p_est, q_est, grampos, cobrimento, aco_t,
                           MODELO_LANCE, posicao_estribo, la_cima, q_fund)
    p_est, ests = _estribos(p_est, q_est)
    yb, yt = la.cota_base * 100.0 / E, la.cota_topo * 100.0 / E
    meio = (yb + yt) / 2
    x_a = info["direita"] + 0.4
    x_n = x_a - estilo.nivel_a_seta
    todas = list(barras) + list(esperas)
    xs = _x_barras(todas, x_a + 0.6)
    x_f = xs[-1] + FAIXA_DEPOIS_BARRA + (0.6 if any(getattr(b.pos, "engarrafa", False) for b in todas) else 0.0) \
        + _folga_das_dobras(todas, E)
    x_r = x_f + estilo.faixa_a_borda
    _nivel(d, nome_base, yb, x_n, x_r)
    _nivel(d, la.nivel, yt, x_n, x_r)
    dy = _dy_livre(d, g, meio - (info["topo"] + info["fundo"]) / 2)   # centrado; fora dos nomes dos níveis
    _anexar(d, g, 0.0, dy)
    _pe_direito(d, yb, yt, x_a, round(la.altura * 100))
    com_simbolo = True   # símbolo em todos os locais (Eng. Rodrigo, 19/11/2026)
    for b, x in zip(todas, xs):
        if b.simbolo == "nasce":       # a espera do lance de cima: só o desenho (o ferro é do lance de cima)
            _espera(d, b, x, yb, yt, com_simbolo)
        else:
            _barra_em_pe(d, b, x, yb, yt, aco, com_simbolo, x_detalhe=x_r + 0.25)
    d.corte_pronto(la, barras)
    _grampos_de_topo(d, arm, la, min(xs) - 1.0, yt)   # armação do TQS: à esquerda das barras, no topo
    s_m = (p_est.espacamento_cm or la.s_estribo * 100) / 100.0
    args_txt = (yb, yt, q_est, p_est.numero, la.estribo_mm, texto_bitola(s_m * 100),
                [(p.numero, gr) for p, gr in grampos], _outros(ests, la), info.get("pecas", 1))
    fund = _faixa_da_fundacao(d, arm, p_est, la, x_f, yb, E, s_m, grampos, pe_do_texto_faixa(*args_txt),
                                 *args_txt[7:]) \
        if arm is not None and i == 0 else None
    _faixa(d, info, x_f, yb, yt, s_m, q_est, fund, bool(getattr(arm, "grampos_fundacao", False)))
    _texto_faixa(d, x_f, *args_txt)
    # escalas, moldura e título
    cx = caixa_de(d.objetos, d.m)
    cx = [v / d.m for v in cx]
    esq = min(-estilo.moldura_esq, cx[0] - 0.12)
    # escalas na mesma posição da prumada (pedido do Eng. Rodrigo, 20/11/2026: «deve seguir o posicionamento e
    # tamanho já definidos nos outros pilares»): «1:S» no pé da moldura sob a seção, «1:E» em pé no canto de baixo
    # à direita, no fim do desenho
    fundo = min(cx[1] - 0.45, info["fundo"] + dy - 0.21 - 0.6)
    d.texto(N_TEXTOS, f"1:{S}", (1.57, fundo + 0.21), estilo.escala_texto)
    d.texto(N_TEXTOS, f"1:{E}", (x_r - 0.06, _y_escala_vertical(cx[1], yb, f"1:{E}", estilo)), estilo.escala_texto,
            90.0)
    topo = max(cx[3] + 0.12, info["topo"] + dy + 1.3)
    titulo = f"{nome} Lance {i + 1}"
    x_t, esq = _x_titulo(largura_titulo(titulo, vezes), esq, x_r)
    y_t = _titulo(d, titulo, vezes, x_t, topo - T_TITULO - FOLGA_TITULO)
    _moldura(d, esq, x_r, fundo, max(topo, y_t + T_TITULO + FOLGA_TITULO))
    return d


@_do_conjunto(lambda b, *_a, **_k: _n(b))
def _espera(d: _Det, b: _Barra, x: float, yb: float, yt: float, simbolo: bool) -> None:
    """Espera do lance de cima na seção que diminui (⊖): a barra (traço na camada do ferro, sem posição: o ferro é o do
    lance de cima), a descida cotada à esquerda e a chamada."""
    topo = b.pe + b.pos.comprimento_cm / d.E
    d.linha(N_FERRO, (x, b.pe), (x, topo))
    _cota_vertical(d, x, b.pe, b.nivel_cota, f"{round(b.cota_esq * 100):d}")
    palavras = [str(b.q), f"N{b.pos.numero}", palavras_bitola(b.pos.bitola_mm), f"C={b.pos.comprimento_cm}"]
    inicio = b.pe + INICIO_CHAMADA_BARRA
    L = comprimento_linha(palavras)
    if inicio < yt < inicio + L:                  # cruzaria o nível de cima: abaixo dele, ou acima se não cabe
        inicio = yt - 0.1 - L if yt - 0.1 - L >= b.pe + 0.3 else yt + 0.3
    d.palavras(N_TEXTOS, palavras, (x + CHAMADA_BARRA, inicio), T, 90.0)
    if simbolo:
        d.simbolo((x + SIMBOLO, inicio - SIMBOLO), b.simbolo)


def _prumada(E, S, estilo, lances, arranjos, partes, cobrimento, aco, aco_estribo, posicao_estribo, nivel_base,
             nome, vezes=1, ini=0, cima_do_ultimo=None, arm=None, secoes_iguais=SECOES_EM_TODOS) -> _Det:
    """A prumada dos `lances` (os de número ini + 1 a ini + len), com o lance de cima do último (`cima_do_ultimo`)
    para o contorno tracejado da seção dele."""
    d = _Det(E, S, estilo)
    trechos = [(i, i) for i in range(len(partes))]      # os lances de cada seção desenhada (T.7l)

    def secoes(posicao, uma_linha=False):
        grupos = []
        agrupa = len(trechos) < len(partes)
        for i, ult in trechos:
            la, p_est, q_est, grampos, barras, esperas = _parte_somada(partes[i:ult + 1])
            la_cima = lances[ult + 1] if ult + 1 < len(lances) else cima_do_ultimo
            q_fund = arm.estribos_fundacao if arm is not None and ini + i == 0 else 0
            g, info = _grupo_secao(E, S, estilo, la, arranjos[i], barras, esperas, p_est, q_est, grampos, cobrimento,
                                   la.aco_estribo or aco_estribo, MODELO_PRUMADA, posicao, la_cima, q_fund,
                                   uma_linha)
            if agrupa:
                g.texto(N_TEXTOS, texto_lances(lances, i, ult + 1, deslocamento=ini), (0.0, info["topo"] + 0.15), ETIQUETA_LANCES)
                info["topo"] += 0.15 + ETIQUETA_LANCES
            if ult > i:                       # vale para mais de um lance: o editor não a liga às barras de um só (T.7g, T.7i)
                g.barras_secao.clear()
            yb, yt = la.cota_base * 100.0 / E, lances[ult].cota_topo * 100.0 / E
            dy = (yb + yt) / 2 - (info["topo"] + info["fundo"]) / 2
            dy_max = yt - TOPO_GRUPO - info["topo"]
            grupos.append((g, info, min(dy, dy_max), dy_max))
        return grupos
    grupos = secoes(posicao_estribo)
    if secoes_iguais == SECOES_AGRUPADAS or secoes_iguais == SECOES_GRANDES and any(_secoes_sobrepostas(d, grupos)):
        trechos = _grupos_iguais([_armadura_do_lance(p, lances[i + 1] if i + 1 < len(lances) else cima_do_ultimo,
                                                     arm.estribos_fundacao if arm is not None and ini + i == 0 else 0)
                                  for i, p in enumerate(partes)])
        d.secoes_agrupadas = [list(t) for t in trechos if t[1] > t[0]]
        grupos = secoes(posicao_estribo)
    if posicao_estribo != ESTRIBO_AO_LADO and any(sobre := _secoes_sobrepostas(d, grupos)):
        # a seção com o estribo embaixo não cabe na altura do lance e cairia sobre a do vizinho: a chamada do estribo numa
        # linha só (OBRA-7 P10, lance de 1,00 m) e, se não basta, o estribo ao lado da seção, na prumada inteira (OBRA-4 P11,
        # 50 × 55 em lances de 3,06 m)
        for opcao in ((posicao_estribo, True), (ESTRIBO_AO_LADO, False)):
            outros = secoes(*opcao)
            if (n_outros := _secoes_sobrepostas(d, outros)) < sobre:
                grupos, sobre = outros, n_outros
            if not any(sobre):
                break
    n_col, larg_col = _colunas_das_secoes(d, grupos) if any(la.forma in COMPOSTAS for la in lances) else (1, 0.0)
    # em lances não agrupados a coluna segue o número do lance, para a folha seguinte continuar a alternância
    col = [((ini if len(trechos) == len(partes) else 0) + k) % n_col for k in range(len(grupos))]
    direita = max(info["direita"] + larg_col * col[i] for i, (_g, info, _dy, _m) in enumerate(grupos))
    if n_col > 1 or len(trechos) < len(partes):   # a seção da última coluna, ou a de vários lances, passa pelos níveis: fora dos
                                                  # nomes, que vão à esquerda
        from estructo.aplicacoes.pilar_desenho import rotulo_do_nivel
        nomes = [rotulo_do_nivel(n) for n in [nivel_base, *(la.nivel for la in lances)]]
        direita += max(0.0, estilo.nome_nivel * max(len(n) for n in nomes) - 0.8 * estilo.nivel)
    x_n = max(PRUMADA_NIVEL, direita + 0.3)
    x_a = x_n + estilo.nivel_a_seta
    # mais de 3 barras num lance (fatia 5: a reta, a que morre e a engarrafada ou o chumbador, além do arranque):
    # a coluna das barras anda para a direita, para a da esquerda não chegar ao pé-direito nem ao nome do nível
    n_max = max(len(p[4]) for p in partes)
    def afasta(i, p):
        """T.7c: no lance cujas barras ficam à esquerda das do vizinho, o chumbador anda mais um passo: a chamada dele, que cruza
        o nível, encostava na barra do lance de cima (OBRA-7 PE3 N6)."""
        if not (ini + i) % 2 or not any(b.pos.tipo == "chumbador" for b in p[4]):
            return 0.0
        # a espera do lance de cima que desce neste tem a cota à esquerda dela: mais um passo (OBRA-7 P10 N17 e a cota de 198)
        cima = partes[i + 1][4] if i + 1 < len(partes) else ()
        return PRUMADA_ALTERNA * (2.5 if any(b.cota_esq is not None and b.pe < (b.nivel_cota or b.pe) for b in cima) else 1)
    X_B = x_a + PRUMADA_BARRA + 0.8 * max(0, n_max - 3) + max(
        afasta(i, p) + (0.3 if len(p[4]) > 3 and afasta(i, p) else 0.0) for i, p in enumerate(partes)) + max(
        GAP_COTA_LONGA * max(1 if any(_cota_longa(b) or getattr(b.pos, "curto", False) for b in p[4]) else 0,
                             _cotas_entre_as_barras(p[4]))
        for p in partes)
    x_f = X_B + FAIXA_DEPOIS_BARRA + max(_folga_das_dobras(p[4], E) for p in partes)
    x_r = x_f + estilo.faixa_a_borda
    y0 = lances[0].cota_base * 100.0 / E
    _nivel(d, nivel_base, y0, x_n, x_r)
    for la in lances:
        _nivel(d, la.nivel, la.cota_topo * 100.0 / E, x_n, x_r)
    niveis_y = [y0] + [la.cota_topo * 100.0 / E for la in lances]
    colunas = []                                  # por lance, [(barra, x)] da direita para a esquerda
    for i, p in enumerate(partes):
        x, coluna = X_B - (PRUMADA_ALTERNA if (ini + i) % 2 else 0.0), []
        for j, b in enumerate(_na_ordem(p[4])):
            if j and (_cota_longa(coluna[-1][0]) or _sobe_com_cota(coluna[-1][0]) or getattr(b.pos, "curto", False)):
                # a cota do trecho reto da engarrafada / do chumbador, à esquerda dela; FR.2c2: a do embutimento do
                # arranque até o fundo, à esquerda dele, passaria pela chamada do grupo curto
                x -= GAP_COTA_LONGA
            if b.pos.tipo == "chumbador" and not any(c.pos.tipo == "chumbador" for c, _x in coluna):
                x -= afasta(i, p)
            coluna.append((b, x))
            x -= 0.8
        colunas.append(coluna)
    fundo_esq = math.inf
    dys = [0.0] * len(grupos)
    for k in range(n_col):
        dys[k::n_col] = _dys_de_cima_para_baixo(d, grupos[k::n_col])
    grupo_do_lance = {i: k for k, (a, b) in enumerate(trechos) for i in range(a, b + 1)}
    faixa_do_grupo = {}                           # T.7l: fundo da faixa, camadas e as da fundação dos lances já postos
    for i, (la, p_est, q_est, grampos, barras, _e) in enumerate(partes):
        p_est, ests = _estribos(p_est, q_est)
        n0 = len(d.objetos)
        k = grupo_do_lance[i]
        g, info, _dy, _dy_max = grupos[k]
        if i == trechos[k][0]:                    # a seção entra com o primeiro lance dela
            dy = dys[k]                           # centrado no lance; fora dos nomes e dos grupos vizinhos
            fundo_esq = min(fundo_esq, info["fundo"] + dy)
            _anexar(d, g, larg_col * col[k], dy)
        yb, yt = la.cota_base * 100.0 / E, la.cota_topo * 100.0 / E
        _pe_direito(d, yb, yt, x_a, round(la.altura * 100))
        xb = X_B - (PRUMADA_ALTERNA if (ini + i) % 2 else 0.0)
        com_simbolo = True   # símbolo em todos os locais (Eng. Rodrigo, 19/11/2026)
        for j, (b, x) in enumerate(colunas[i]):
            if b.cota_esq is not None and b.nivel_cota is not None and b.pe > b.nivel_cota and ini + i > 0 \
                    and not (ini + i) % 2:
                # o pé acima do nível (P22 N6, 88 cm): a barra do lance de baixo passa 0,4 à esquerda, sob a cota;
                # a cota vai além dela (Eng. Rodrigo, 08/12/2026: «verifique a sobreposição de textos»)
                b.afasta_cota = PRUMADA_ALTERNA
            _barra_em_pe(d, b, x, yb, yt, aco, com_simbolo, x_detalhe=x_r + 0.25, acima_a_esquerda=True,
                         niveis=niveis_y, vizinhas=[v for k, c in enumerate(colunas) if k != i for b2, x2 in c
                                                    for v in [(x2, b2.pe, b2.pe + b2.pos.comprimento_cm / E)]])
            if j == 0 and _sobe_no_reservatorio(arm, b, cima_do_ultimo is None and i == len(partes) - 1):
                # FR.2a (procedimento França 9300, D-1069): quanto a barra sobe acima do fundo do reservatório
                v = arm.topo_reservatorio_cm
                _cota_vertical(d, x, yt, yt + v / E, f"{v}")
        d.corte_pronto(la, barras)
        x = colunas[i][-1][1] - 0.8 if colunas[i] else xb
        _grampos_de_topo(d, arm, la, x - 0.2, yt)     # armação do TQS: à esquerda das barras, no topo
        s_m = (p_est.espacamento_cm or la.s_estribo * 100) / 100.0
        args_txt = (yb, yt, q_est, p_est.numero, la.estribo_mm, texto_bitola(s_m * 100),
                    [(p.numero, gr) for p, gr in grampos], _outros(ests, la), info.get("pecas", 1))
        fund = _faixa_da_fundacao(d, arm, p_est, la, x_f, yb, E, s_m, grampos, pe_do_texto_faixa(*args_txt),
                                 *args_txt[7:]) \
            if arm is not None and ini + i == 0 else None
        pe, soma, fund_g = faixa_do_grupo.get(k, (yb, 0, fund))
        faixa_do_grupo[k] = pe, soma + q_est, fund_g
        _faixa(d, info, x_f, pe, yt, s_m, soma + q_est, fund_g, bool(getattr(arm, "grampos_fundacao", False)))
        _texto_faixa(d, x_f, *args_txt)
        d.lance_pronto(n0)
    cx = [v / d.m for v in caixa_de(d.objetos, d.m)]
    esq = min(-estilo.moldura_esq, cx[0] - 0.12)
    fundo = min(cx[1] - 0.45, fundo_esq - 0.21 - 0.6)
    yt_ult = lances[-1].cota_topo * 100.0 / E
    y_tit = yt_ult + estilo.nome_dy + 0.41
    d.texto(N_TEXTOS, f"1:{S}", (1.57, fundo + 0.21), estilo.escala_texto)
    d.texto(N_TEXTOS, f"1:{E}", (x_r - 0.06, _y_escala_vertical(cx[1], y0, f"1:{E}", estilo)), estilo.escala_texto,
            90.0)
    titulo = f"{nome} " + texto_lances(lances, 0, len(lances), deslocamento=ini,
                                        sempre_intervalo=not (len(lances) == 1 and ini == 0 and cima_do_ultimo is None))
    x_t, esq = _x_titulo(largura_titulo(titulo, vezes), esq, x_r)
    y_tit = _titulo(d, titulo, vezes, x_t, y_tit)
    _moldura(d, esq, x_r, fundo, max(y_tit + T_TITULO + FOLGA_TITULO, cx[3] + 0.12))
    return d


# ------------------------------------------------------------------------------------------- conferência do desenho
def _separados(P, Q) -> bool:
    """Polígonos convexos (ou segmentos) separados por algum eixo (teorema do eixo separador)."""
    for poli in (P, Q):
        n = len(poli)
        for i in range(n if n > 2 else 1):
            a, b = poli[i], poli[(i + 1) % n]
            nx, ny = a[1] - b[1], b[0] - a[0]
            if abs(nx) + abs(ny) < 1e-15:
                continue
            pa = [nx * p[0] + ny * p[1] for p in P]
            qa = [nx * q[0] + ny * q[1] for q in Q]
            if max(pa) < min(qa) or max(qa) < min(pa):
                return True
    return False


def _encolhido(cantos, d):
    if d < 0.0:         # o vão pedido em volta do texto (`_dys_de_cima_para_baixo`): d nos quatro lados, também no texto comprido
        (ax, ay), (bx, by), _c, (ex, ey) = cantos
        lu, lv = math.hypot(bx - ax, by - ay) or 1.0, math.hypot(ex - ax, ey - ay) or 1.0
        u, v = (-d * (bx - ax) / lu, -d * (by - ay) / lu), (-d * (ex - ax) / lv, -d * (ey - ay) / lv)
        return [(x + i * u[0] + j * v[0], y + i * u[1] + j * v[1]) for (x, y), (i, j) in zip(cantos, ((-1, -1), (1, -1), (1, 1), (-1, 1)))]
    cx = sum(p[0] for p in cantos) / 4
    cy = sum(p[1] for p in cantos) / 4
    saida = []
    for x, y in cantos:
        vx, vy = x - cx, y - cy
        L = math.hypot(vx, vy) or 1.0
        saida.append((x - vx / L * d * math.sqrt(2), y - vy / L * d * math.sqrt(2)))
    return saida


def _caixa_pts(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _formas(objetos, escala: int, folga_cm: float = 0.02):
    """(textos [(texto, cantos, caixa)], linhas [(pontos, caixa)]) dos objetos, em m: os textos pelo retângulo do
    modelo (`largura` × altura) encolhido de `folga_cm`; as linhas: primitivas, eixos e faixas dos ferros e o contorno
    dos círculos (caixa). A hachura fica de fora."""
    from estructo.desenho.ferro_desenho import representacao
    m = escala / 100.0
    d = folga_cm * m
    textos, linhas = [], []

    def seg(pts):
        linhas.append((pts, _caixa_pts(pts)))

    def prim(p):
        if p.tipo == "Linha":
            seg(list(p.pontos))
        elif p.tipo == "Polilinha":
            pts = list(p.pontos) + ([p.pontos[0]] if p.fechada else [])
            for a, b in zip(pts, pts[1:]):
                seg([a, b])
        elif p.tipo in ("Círculo", "Arco"):
            (cx, cy), r = p.pontos[0], p.raio
            if p.tipo == "Círculo" and r > 0.2 * m:
                # círculo grande (chamada do detalhe da dobra, fatia 5): o contorno em 24 cordas, o texto pode ficar
                # dentro dele (P1 Lance 5 do escritório)
                pts = [(cx + r * math.cos(k * math.pi / 12), cy + r * math.sin(k * math.pi / 12)) for k in range(25)]
                for a, b in zip(pts, pts[1:]):
                    seg([a, b])
            else:
                seg([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)])
    for o in objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Hachura":
            continue
        if o.primitiva is not None:
            prim(o.primitiva)
        elif o.ferro is not None:
            rep = representacao(o.ferro, escala, FORMATO_TQS)
            for p in rep.eixo + rep.faixa:
                prim(p)
        elif o.anotacao is not None and o.anotacao.tipo == "Texto":
            c = _encolhido(cantos_do_texto(o.anotacao, m), d)
            textos.append((o.anotacao.texto, c, _caixa_pts(c)))
    return textos, linhas


def _toca(a, b) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def _caixa_de(F):
    """A caixa (x0, y0, x1, y1) de todos os textos e linhas de F; None sem nenhum."""
    cs = [c for _t, _p, c in F[0]] + [c for _s, c in F[1]]
    if not cs:
        return None
    return min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs)


def _colide(A, B) -> bool:
    """Algum texto de A sobre um texto ou uma linha de B, ou algum texto de B sobre uma linha de A."""
    # IU.F20 (06/12/2026): só contam os itens de um lado que tocam a caixa do outro (todo par que se toca está nas
    # duas caixas: a mesma resposta, sem comparar todos com todos; o arranjo dos textos dos pilares testa ~160
    # posições por grupo)
    ca, cb = _caixa_de(A), _caixa_de(B)
    if ca is None or cb is None or not _toca(ca, cb):
        return False
    A = ([x for x in A[0] if _toca(x[2], cb)], [x for x in A[1] if _toca(x[1], cb)])
    B = ([x for x in B[0] if _toca(x[2], ca)], [x for x in B[1] if _toca(x[1], ca)])
    for _t, p, cp in A[0]:
        for _u, q, cq in B[0]:
            if _toca(cp, cq) and not _separados(p, q):
                return True
        for s, cs in B[1]:
            if _toca(cp, cs) and not _separados(p, s):
                return True
    for _t, p, cp in B[0]:
        for s, cs in A[1]:
            if _toca(cp, cs) and not _separados(p, s):
                return True
    return False


def _transladar(F, dx: float, dy: float):
    def c(b):
        return b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy
    return ([(t, [(x + dx, y + dy) for x, y in p], c(b)) for t, p, b in F[0]],
            [([(x + dx, y + dy) for x, y in s], c(b)) for s, b in F[1]])


def _dy_livre(d: _Det, g: _Det, dy0: float, dy_max: float = math.inf, passo: float = 0.05,
              alcance: float = 4.0) -> float:
    """O deslocamento vertical (cm) do grupo `g` mais perto de `dy0` (até `dy_max`) em que nada dele cruza o que já está
    em `d` (nomes e linhas dos níveis, os grupos já postos); sem nenhum livre no alcance, `dy0`."""
    Fd = _formas(d.objetos, d.E)
    Fg = _formas(g.objetos, d.E)
    n = int(alcance / passo)
    for k in range(n + 1):
        for dy in ((dy0,) if k == 0 else (dy0 + k * passo, dy0 - k * passo)):
            if dy > dy_max + 1e-9:
                continue
            if not _colide(_transladar(Fg, 0.0, d.p(dy)), Fd):
                return dy
    return min(dy0, dy_max)


def _dys_de_cima_para_baixo(d: _Det, grupos, passo: float = 0.05, alcance: float = 4.0) -> list[float]:
    """O deslocamento vertical (cm) de cada grupo da seção (`grupos`: (g, info, dy0, dy_max)), postos de cima para
    baixo: o grupo do lance de cima, que não sobe além do topo (`dy_max`), fica no lugar dele e o de baixo desce até
    não cruzar nada (`_dy_livre`). OBRA-3 R02 P21/P22 (Eng. Rodrigo, 08/12/2026: «verifique a sobreposição de
    textos»): postos de baixo para cima, o grupo da Cobertura de 1,00 m não tinha para onde ir (o do Hall embaixo, o
    topo em cima) e ficava sobre ele. Sem colisão o resultado é o mesmo (cada grupo no centro do lance)."""
    Fd = _formas(d.objetos, d.E)
    dys = [0.0] * len(grupos)
    for i in reversed(range(len(grupos))):
        g, _info, dy0, dy_max = grupos[i]
        # o grupo com os textos 1 mm maiores (folga negativa): entre um grupo e outro fica pelo menos esse vão (P21:
        # «C/12 C=87» do croqui encostava no «30» da seção de baixo)
        Fg = _formas(g.objetos, d.E, folga_cm=-0.1)
        dy = min(dy0, dy_max)
        for k in range(int(alcance / passo) + 1):
            achou = False
            for c in ((dy0,) if k == 0 else (dy0 + k * passo, dy0 - k * passo)):
                if c > dy_max + 1e-9:
                    continue
                if not _colide(_transladar(Fg, 0.0, d.p(c)), Fd):
                    dy, achou = c, True
                    break
            if achou:
                break
        dys[i] = dy
        Fm = _transladar(_formas(g.objetos, d.E), 0.0, d.p(dy))
        Fd = (Fd[0] + Fm[0], Fd[1] + Fm[1])
    return dys


def _secoes_sobrepostas(d: _Det, grupos) -> tuple[int, int]:
    """(quantos grupos da seção ficam sobre o do lance vizinho, mesmo depois de deslocados (`_dys_de_cima_para_baixo`);
    quantos ficam a menos de 0,5 mm dele)."""
    vazio = _Det(d.E, d.S, d.estilo)
    dys = _dys_de_cima_para_baixo(vazio, grupos)

    def quantos(folga):
        F = [_transladar(_formas(g.objetos, d.E, folga), 0.0, d.p(dy)) for (g, *_r), dy in zip(grupos, dys)]
        return sum(_colide(a, b) for a, b in pairwise(F))
    return quantos(0.02), quantos(-0.05)


def _igual_sem_o_nivel(la):
    """O lance sem o nível, para comparar a seção: as peças lidas do desenho em ordem e ao milímetro (o TQS as grava em outra
    ordem de um lance para o outro)."""
    def mm(v):
        return round(v, 3) + 0.0 if isinstance(v, float) else tuple(mm(x) for x in v) if isinstance(v, tuple) else v
    return replace(la, nivel="", cota_base=0.0, cota_topo=0.0, contorno=mm(la.contorno),
                   **{c: tuple(sorted(mm(tuple(tuple(p) for p in getattr(la, c))))) for c in ("caixas", "barras_xy", "estribos_xy", "grampos_xy")})


def _armadura_do_lance(parte, la_cima, na_fundacao: int) -> tuple:
    """O que precisa coincidir para a seção de dois lances ser uma só. A armadura inteira (Eng. Rodrigo, 01/01/2027: «só deve ser possível
    se as armaduras forem iguais em todos os lances a serem igualados»): barras, estribos e grampos, com o número, a bitola, a
    quantidade e o espaçamento. E a seção, com a de cima tracejada na retangular."""
    la, p_est, q_est, grampos, barras, esperas = parte
    _p, ests = _estribos(p_est, q_est)
    cima = None
    if la.forma in ("retangular", "circular") and la_cima is not None \
            and (la_cima.forma, la_cima.b, la_cima.h, la_cima.origem) != (la.forma, la.b, la.h, la.origem):
        cima = (la_cima.forma, la_cima.b, la_cima.h, la_cima.origem)
    return (_igual_sem_o_nivel(la), [(p.numero, q, p.espacamento_cm) for p, q in ests], q_est, na_fundacao,
            [(p.numero, g, p.quantidades[p.lances.index(la.nivel)]) for p, g in grampos],
            [(b.pos.numero, b.q, b.pos.bitola_mm, b.simbolo, b.continua) for b in (*barras, *esperas)], cima)


def _grupos_iguais(chaves) -> list[tuple[int, int]]:
    """Os trechos (primeiro, último) de chaves seguidas iguais."""
    trechos: list[tuple[int, int]] = []
    for i, c in enumerate(chaves):
        if trechos and chaves[i - 1] == c:
            trechos[-1] = (trechos[-1][0], i)
        else:
            trechos.append((i, i))
    return trechos


def _parte_somada(partes) -> tuple:
    """Uma parte só para os lances iguais de um grupo: a do primeiro, com os estribos e os grampos de todos somados."""
    la, p_est, q_est, grampos, barras, esperas = partes[0]
    if len(partes) == 1:
        return partes[0]
    if isinstance(p_est, list):
        p_est = [(p, sum(x[1][k][1] for x in partes)) for k, (p, _q) in enumerate(p_est)]

    def somada(p):
        niveis = [x[0].nivel for x in partes]
        return replace(p, lances=[la.nivel], quantidades=[sum(q for nv, q in zip(p.lances, p.quantidades) if nv in niveis)])
    return la, p_est, sum(x[2] for x in partes), [(somada(p), g) for p, g in grampos], barras, esperas


def _colunas_das_secoes(d: _Det, grupos) -> tuple[int, float]:
    """(quantas colunas de seções, a largura de cada uma em cm de papel). T.7f: a L, a U e o T ficam na posição da planta, e a
    seção alta passa da altura do lance (OBRA-4 P8, 233 cm em 1:25, lance de 180 em 1:35): sobre a do vizinho, as seções dos
    lances seguidos vão alternadas em duas ou três colunas."""
    if len(grupos) < 2 or not any(_secoes_sobrepostas(d, grupos)):
        return 1, 0.0
    n = next((n for n in (2, 3) if not any(any(_secoes_sobrepostas(d, grupos[k::n])) for k in range(n))), 3)
    return n, max(info["direita"] for _g, info, _dy, _m in grupos) - min(info["esquerda"] for _g, info, _dy, _m in grupos) + 0.5


def _titulo(d: _Det, titulo: str, vezes: int, x: float, y: float, passo: float = 0.1) -> float:
    """Título (TITULOS) e, nos pilares iguais, o «nX» à direita (INDICACAO, como `marcar_multiplicador`), na primeira
    base a partir de `y` em que não cruzam nada do detalhe. Devolve a base usada."""
    Fd = _formas(d.objetos, d.E)
    while True:
        t = _Det(d.E, d.S, d.estilo)
        t.texto(N_TITULO, titulo, (x, y), T_TITULO)
        if vezes > 1:
            t.texto(N_INDICACAO, f"{vezes}X", (x + avanco(titulo, T_TITULO), y), T_TITULO)
        if not _colide(_formas(t.objetos, d.E), Fd):
            d.objetos += t.objetos
            return y
        y += passo


def largura_titulo(titulo: str, vezes: int) -> float:
    return largura(titulo, T_TITULO) + (avanco(titulo, T_TITULO) - largura(titulo, T_TITULO)
                                        + largura(f"{vezes}X", T_TITULO) if vezes > 1 else 0.0)


def _y_escala_vertical(fundo: float, y_base: float, texto: str, estilo) -> float:
    """Pé do «1:E» em pé no canto de baixo à direita: no fundo do desenho; quando o desenho termina na linha do nível
    da base (sem arranque nem fundação abaixo, P6 Lance 8), logo acima dela, para não cruzar a linha."""
    w = largura(texto, estilo.escala_texto)
    if fundo < y_base - 0.06 - w - 0.05:
        return fundo
    return y_base + 0.08


def sobreposicoes(doc, folga_cm: float = 0.02) -> list[str]:
    """Textos que se sobrepõem a outro texto ou a uma linha do desenho («não pode haver sobreposições de textos e de
    detalhes», Eng. Rodrigo, 15/11/2026 14h56 Cuiabá), pelas formas de `_formas`."""
    m = doc.escala / 100.0
    textos, linhas = _formas(doc.objetos, doc.escala, folga_cm)
    erros = []
    for i, (t1, p1, c1) in enumerate(textos):
        for t2, p2, c2 in textos[i + 1:]:
            if _toca(c1, c2) and not _separados(p1, p2):
                erros.append(f"texto «{t1}» sobre o texto «{t2}»")
        for seg, cs in linhas:
            if _toca(c1, cs) and not _separados(p1, seg):
                erros.append(f"texto «{t1}» sobre uma linha em ({seg[0][0] / m:.2f}, {seg[0][1] / m:.2f}) cm")
    return erros
