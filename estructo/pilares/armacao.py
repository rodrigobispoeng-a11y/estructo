"""U.13a: armação do pilar ao longo dos lances (longitudinais com traspasse, arranque e estribos), no modelo das pranchas
de pilares do escritório (enviada pelo Eng. Rodrigo em 15/11/2026; guardada só na pasta privada do projeto). Sem Qt.

Regras (cada uma com a origem):
- todas as barras do lance são emendadas na mesma seção (no pé do lance de cima), como na prancha-modelo. A 9.5.2.1
  só aceita isso com barras permanentemente comprimidas: é a HIPÓTESE do lance com `tracionadas=False` (padrão; o
  U.13b informa o lance com tração em alguma combinação). Emenda com barras tracionadas (no lance de baixo ou no de
  cima: CONSERVADOR): traspasse da 9.5.2.2 com α0t = 2,0 (mais de 50 % emendadas na mesma seção, Tabela 9.4; 100 % na
  mesma seção só com carga estática, Tabela 9.3, hipótese da D-309), distância livre entre as barras emendadas ≤ 4φ.
  Barras de φ > 32 mm não se emendam por traspasse (9.5.2.1): recusadas (`ArmacaoNaoCoberta`);
- longitudinais de um lance que tem lance em cima: C = altura do lance (piso a piso) + traspasse no lance de cima,
  com a maior das bitolas que se emendam (CONSERVADOR; a regra do escritório já não deixa a de cima ser maior). Barra comprimida
  (9.5.2.3): ℓ0c = ℓb,nec (9.4.2.5, As,calc/As,ef = 1 e α = 1: CONSERVADOR, sem a redução pela armadura de sobra) ≥
  máx(0,6·ℓb; 15φ; 200 mm); tracionada (9.5.2.2): ℓ0t = 2,0·ℓb,nec ≥ máx(0,3·2,0·ℓb; 15φ; 200 mm). O comprimento
  adotado é o maior entre esse e n·φ do critério do escritório (padrão n = 40, o da prancha-modelo: barras φ10 com
  40 cm de traspasse), arredondado para cima de 5 em 5 cm (D-309);
- estribos na emenda (9.5.2.4.1 e 9.5.2.4.2, 100 % das barras emendadas na mesma seção): os ramos dos estribos no
  traspasse resistem à força de uma barra emendada (Ast·fywd ≥ Aφ·fyd), metade em cada terço extremo; conta 1 ramo
  por estribo, o único ao lado da emenda de canto e paralelo ao plano dela (CONSERVADOR, D-310); o espaçamento no
  traspasse cai para s,emenda = mín(s; (ℓ0/3)/⌈n,ramos/2⌉), e entram 2 estribos a mais por emenda, um 4φ além de
  cada extremidade;
- longitudinais do último lance: C = altura do lance + prolongamento acima do último nível (dado obrigatório; a
  prancha-modelo mostra o último lance com a armadura passando do nível do topo). Prolongamento menor que ℓb,nec da
  barra fica como pendência da armação: a ancoragem no topo não está verificada (CONTRA A SEGURANÇA até a D-309);
- arranque (quando a fundação informa o embutimento), como na prancha-modelo (P39: N1 C = 215 = 20 + 35 + 120 + 40,
  D-311): as barras do primeiro lance descem na fundação com gancho de 90° no pé, C = gancho (padrão 20 cm, critério
  do escritório) + embutimento + altura do lance + traspasse no lance de cima; sem emenda no pé do primeiro lance (a
  ancoragem dentro da fundação é verificada pela frente de blocos e sapatas, D-204);
- estribos de cada lance: n = ⌈(altura + prolongamento, no último)/s⌉ fora da emenda (a prancha-modelo: 315/12 → 27); medidas
  externas b − 2c e h − 2c; comprimento pelo ferro inteligente da Fase P (`tipos_ferro.estribo_retangular`, ganchos de
  135° da 9.4.6.1, D-145).
- grampos (18.2.4, U.13e1, com o arranjo (nx, ny) do lance): as barras fora da proteção do estribo (20φt do canto,
  `transversal.barras_sem_protecao`, leitura CONSERVADORA da D-238) ganham um grampo que atravessa a seção, em cada
  camada de estribo (inclusive as do traspasse), ganchos de 135°; sem o arranjo, com mais de 4 barras, fica pendência;
- numeração: N1 o arranque, depois os estribos e os grampos de cada lance (um N por medida e bitola), depois as
  longitudinais de baixo para cima;
  posições iguais (mesmo tipo, bitola, comprimento e medidas) ficam com o mesmo N e somam as quantidades.

- seção que diminui no lance de cima (U.13e2a, D-312, sem engarrafamento, CONSERVADOR): as barras de baixo param no
  topo a menos do cobrimento (arredondado para baixo); as de cima descem como esperas o traspasse abaixo do fim
  real delas (traspasse + a folga até o nível, em cm inteiros para cima), com o traspasse acrescido da distância entre os eixos das barras
  emendadas no pior caso (alinhamento por um canto, √(Δb² + Δh²)) quando ela passa de 4φ, por analogia com a 9.5.2.2;
  o adensamento da 9.5.2.4 vai para o topo do lance de baixo.
- seção que aumenta no lance de cima (U.13e3a, D-313, sem engarrafamento, CONSERVADOR): a emenda fica no pé do lance
  de cima, como na seção igual; as barras de baixo cabem na seção de cima e sobem o traspasse, acrescido da mesma
  distância √(Δb² + Δh²) quando passa de 4φ; as de cima nascem no nível e se ancoram de cima para baixo pelo traspasse.
  Seção que aumenta numa direção e diminui na outra fica recusada.
- engarrafamento na seção que diminui (U.13e3b, opção `engarrafamento_inclinacao`, desligada por padrão; D-312): a
  NBR 6118 não trata; adotada por analogia a ACI 318-19, 10.7.4: inclinação do trecho dobrado ≤ 1:6, sem dobrar
  quando alguma face recua 75 mm ou mais (esperas, como acima), e estribos a até 150 mm da dobra resistindo a 1,5 × a
  componente horizontal da força no trecho inclinado. A barra dobrada termina dentro do estribo do lance de cima,
  encostada ao lado da barra de cima ao longo da face, a (φ1 + φ2)/2 entre eixos (U.13e3b2d, HIPÓTESE de geometria;
  a versão do U.13e3b2a, na diagonal entre os eixos, ficava fora da gaiola de cima, D-388). Desvio no pior caso
  (alinhamento por um canto, A = maior e B = menor de Δb e Δh): e = √((A + (φ1 + φ2)/2)² + (B + δ)²), a barra
  seguindo a face paralela à direção de A (a que dá o desvio maior, CONSERVADOR), com δ = máx(0, (φ1 − φ2)/2) para a
  barra de baixo mais grossa não passar do estribo; no circular, ao lado da de cima no círculo das barras de cima
  (raio r; com δ, no raio r − δ), e = √(ΔD² + ((φ1 + φ2)/2)²·(1 + ΔD/r)) com δ = 0. Trecho inclinado na altura Lv =
  e / inclinação (cm inteiros, para cima), terminando no nível; força na barra As·fyd e todas as barras desviadas
  pela componente A + (φ1 + φ2)/2 em cada direção (no circular, e inteiro; CONSERVADOR); o trecho do pé do lance de cima fica como
  na seção igual (traspasse sem a distância, barras encostadas). Estribos que faltam na dobra (os de 2 ramos em cada
  direção, contando ⌊30/s⌋ na faixa de ±15 cm) entram a mais no lance de baixo. Só a dobra de baixo é verificada:
  com as barras comprimidas é ela que empurra para fora; a de cima fica no nível, travada pela laje (HIPÓTESE).

- seção circular (U.13e3c1, `forma="circular"`, b = h = D): estribo circular fechado, com as pontas sobrepostas
  15 cm e terminadas em ganchos de 135° (a NBR 6118 não trata o fechamento: ACI 318-19 25.7.2.4.1 por analogia;
  ganchos da 9.4.6.1, D-314), C = π·(D − 2c − φt) + 15 + os dois ganchos; sem grampos (barras no perímetro de um
  círculo ficam presas pelo estribo circular: ACI 318-19 25.7.2.3 por analogia, D-314). A mudança de seção entre lances
  usa o pior caso, os dois círculos tangentes num ponto: a barra do lado oposto anda ΔD (CONSERVADOR; centrados seria
  ΔD/2); a forma não pode mudar entre lances.

- bitola de canto diferente (U.13e3d, D-315, CONSERVADOR): uma posição para os cantos e outra para as intermediárias,
  com o mesmo comprimento; emenda, adensamento e ancoragem no topo pela maior bitola.

- pilar em L e em U (U.13e3e1, D-316, CONSERVADOR): um estribo fechado por retângulo da seção composta
  (`LanceArmacao.caixas`, os da torção do U.10b2f) em todas as camadas; grampos pela 18.2.4 em cada retângulo, com as
  barras dos cantos dos estribos e as do cruzamento de ramos de estribos diferentes (o canto reentrante) travadas
  (`grampos_por_caixa`); seção igual em todos os lances.
Unidades: m nas cotas e medidas de entrada, cm inteiros nos comprimentos de corte, mm nas bitolas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from itertools import pairwise

from estructo.concreto import ancoragem as anc
from estructo.tqs import so_tqs

TRASPASSE_N_PHI = 40          # critério do escritório (prancha-modelo de 15/11/2026; D-309)
TRASPASSE_MAIS_ESTRIBOS = "Mais estribos no traspasse"   # 9.5.2.4: faixa própria no traspasse (D-356)
TRASPASSE_CONSTANTE = "Faixa constante no lance"         # pedido de 15/11/2026: faixa única (D-356)
ARREDONDAMENTO_CM = 5
ALFA_0T = 2.0                 # Tabela 9.4: mais de 50 % das barras emendadas na mesma seção
RAMOS_POR_ESTRIBO = 1         # 9.5.2.4.1: ramo ao lado da emenda de canto, paralelo ao plano dela (CONSERVADOR, D-310)
PHI_MAX_TRASPASSE = 32.0      # mm, 9.5.2.1: acima disso, sem emenda por traspasse
SOBREPOSICAO_ESTRIBO_CIRCULAR_CM = 15.0   # ACI 318-19 25.7.2.4.1 por analogia (a NBR 6118 não trata; D-314)
FORMAS = ("retangular", "circular", "L", "U", "T")
# seção que muda entre lances (fatia 5 de pilares; Eng. Rodrigo, 20/11/2026: três opções, critério
# `pilares_variacao_secao`)
VARIACAO_ESPERAS = "Todas morrem; as de cima descem como esperas"
VARIACAO_SEGUEM = "Seguem as que cabem; as demais morrem"
VARIACAO_CHUMBADORES = "Chumbadores"
VARIACOES = (VARIACAO_ESPERAS, VARIACAO_SEGUEM, VARIACAO_CHUMBADORES)
# fatia 6 (Eng. Rodrigo, 20/11/2026, exemplo «2x8 N3 ø 8 C/20 C=231»): estribo do pilar-parede retangular
ESTRIBO_PAREDE_ABERTO = "Aberto: 2 estribos em U"
ESTRIBO_PAREDE_FECHADO = "Fechado"
ESTRIBOS_PAREDE = (ESTRIBO_PAREDE_ABERTO, ESTRIBO_PAREDE_FECHADO)
# grampos (Eng. Rodrigo, 20/11/2026, D-425): envolvendo o estribo, a 18.2.4 (barras até 20φt de uma travada ficam
# sem grampo); sem envolver o estribo, um grampo em toda barra que não é de canto
GRAMPO_ENVOLVE = "Envolvendo o estribo: pela 18.2.4 (20φt)"
GRAMPO_TODAS = "Sem envolver o estribo: em toda barra"
GRAMPOS = (GRAMPO_ENVOLVE, GRAMPO_TODAS)
RECUO_ENGARRAFAMENTO_ESCRITORIO_CM = 5.0    # Eng. Rodrigo, 20/11/2026: engarrafa até 5 cm de redução
INCLINACAO_ENGARRAFAMENTO_MAX = 1.0 / 6.0   # ACI 318-19, 10.7.4 (a NBR 6118 não trata; D-312)
INCLINACAO_ENGARRAFAMENTO_ESCRITORIO = 1.0 / 5.0   # P1 Lance 5 do escritório: 5 cm em 25 cm (Eng. Rodrigo, 20/11/2026)
RECUO_MAX_ENGARRAFAMENTO_CM = 7.5           # ACI 318-19, 10.7.4: face que recua 75 mm ou mais não engarrafa
FATOR_FORCA_DOBRA = 1.5                     # ACI 318-19, 10.7.4: estribos na dobra para 1,5 × a componente horizontal
FAIXA_DOBRA_CM = 15.0                       # ACI 318-19, 10.7.4: estribos a até 150 mm da dobra
AFASTAMENTO_ALTERNADA_CM = 20  # FR.2b: procedimento França 9300, emenda alternada de 40φ + 20 cm (D-1160)
GANCHO_ARRANQUE_CM = 20       # gancho de 90° no pé do arranque, critério do escritório (prancha-modelo; D-311)
# junção do arranque com o primeiro lance (U.13e3f, D-317): como o critério "Juntar armadura do arranque e primeiro
# lance" do TQS-Pilar (docs.tqs.com.br id=564442381, 8.1), que junta a partir de uma bitola mínima e até um pé-direito
# máximo; o escritório junta sempre (prancha-modelo, D-311)
ARRANQUE_SEMPRE_JUNTO = "Sempre junto ao primeiro lance"
ARRANQUE_SEPARADO = "Sempre separado"
ARRANQUE_PELOS_LIMITES = "Pela bitola e pelo pé-direito"
JUNTAR_ARRANQUE_OPCOES = (ARRANQUE_SEMPRE_JUNTO, ARRANQUE_SEPARADO, ARRANQUE_PELOS_LIMITES)
# padrões do escritório (Eng. Rodrigo, 19/11/2026, D-421): qualquer bitola e pé-direito do primeiro lance até 2,00 m;
# antes, φ16 (a doc do TQS diz que a junção é adequada a partir de φ16) e 6,00 m (D-317)
JUNTAR_ARRANQUE_BITOLA_MIN_MM = 5.0
JUNTAR_ARRANQUE_PE_DIREITO_MAX = 2.0     # m


def juntar_arranque(criterio: str, bitola_mm: float, pe_direito: float, *,
                    bitola_min_mm: float = JUNTAR_ARRANQUE_BITOLA_MIN_MM,
                    pe_direito_max: float = JUNTAR_ARRANQUE_PE_DIREITO_MAX) -> bool:
    """U.13e3f (D-317): o arranque sai junto com as barras do primeiro lance? Pelos limites: bitola ≥ a mínima e
    pé-direito do primeiro lance ≤ o máximo, como o TQS-Pilar."""
    if criterio == ARRANQUE_SEMPRE_JUNTO:
        return True
    if criterio == ARRANQUE_SEPARADO:
        return False
    if criterio == ARRANQUE_PELOS_LIMITES:
        return bitola_mm >= bitola_min_mm - 1e-9 and pe_direito <= pe_direito_max + 1e-9
    raise ValueError(f"junção do arranque: {criterio!r}")
FYWD_MAX = 435.0              # MPa, 17.4.2.2: limite da tensão no estribo


@dataclass(frozen=True)
class Engarrafamento:
    """Barras do lance de baixo dobradas para entrar na seção menor do lance `nivel` (U.13e3b): desvio e altura do
    trecho inclinado (cm, terminando no nível), os estribos a mais na dobra e as camadas de estribo do lance de baixo
    na faixa do trecho inclinado (U.13e3b2b): os grampos dessas camadas ficam (18.2.4), com a medida da seção de baixo
    (a maior), e devem acompanhar as barras dobradas; a armação informa a contagem para a colocação 3D pô-los na
    posição das barras (U.13e3b2c, ainda aberto)."""
    nivel: str
    desvio_cm: float
    altura_cm: int
    estribos_extra: int
    camadas_na_rampa: int = 0


class ArmacaoNaoCoberta(ValueError):
    """Caso de armação que o U.13 ainda não cobre (seção que aumenta numa direção e diminui na outra, outras formas)."""


@dataclass(frozen=True)
class LanceArmacao:
    """Um lance do pilar, de baixo para cima: nível do topo, cotas (m), seção b × h (m), barras e estribo.
    `tracionadas`: as barras do lance têm tração em alguma combinação (traspasse da 9.5.2.2). `aco_estribo`: o do
    estribo deste lance (None = o de `armar_pilar`)."""
    nivel: str
    cota_base: float
    cota_topo: float
    b: float
    h: float
    n_barras: int
    bitola_mm: float
    estribo_mm: float
    s_estribo: float          # m
    tracionadas: bool = False
    aco_estribo: str | None = None
    arranjo: tuple | None = None   # (nx, ny) barras por face paralela a x e a y, cantos incluídos; None = não informado
    forma: str = "retangular"      # ou "circular" (b = h = D)
    bitola_canto_mm: float | None = None   # as 4 de canto com outra bitola (U.13e3d); None = todas `bitola_mm`
    # L e U (U.13e3e1): retângulos da seção composta, (x0, y0, x1, y1) com a origem no canto de baixo à esquerda da
    # caixa b × h, um estribo fechado por retângulo; e o eixo (x, y) de cada barra no mesmo referencial (m)
    caixas: tuple = ()
    barras_xy: tuple = ()
    # canto de baixo à esquerda da seção (m) num referencial comum aos lances do pilar (fatia 5 de pilares,
    # 20/11/2026): a redução, o aumento, a rotação (b e h trocados) e o deslocamento da seção entre lances
    origem: tuple = (0.0, 0.0)
    # «Adicionar grampo» do editor (Eng. Rodrigo, 22/11/2026): o id do lance no modelo, grampo em toda barra que não é
    # de canto e os grampos pedidos à mão, (("x" | "y", k), ...) com k a abscissa (em pé) ou a ordenada (deitado) da
    # barra intermediária, de 1 a nx − 2 ou ny − 2 (`indices_de_grampos`)
    lance_id: str = field(default="", compare=False)    # pilares iguais (P1=P2) continuam iguais
    grampos_todas: bool = False
    grampos_extra: tuple = ()
    # T.7j: os grampos lidos do desenho do TQS, na notação de `grampos_extra`; com eles, os que a 18.2.4 pediria não entram
    grampos_lidos: tuple | None = None
    # estribos internos escolhidos pelas barras no editor, como o «Inserir estribo fechado» do TQS V26 (28/11/2026):
    # (("fechado", i0, j0, i1, j1), ...) com i ao longo de b e j ao longo de h, de 0 a nx − 1 e ny − 1; o estribo
    # envolve as barras de i0..i1 × j0..j1
    estribos_extra: tuple = ()
    # D-1360 (EO.5): (nº do lance do edifício na base, nº no topo), como o TQS numera («P101 Lances 3 - 4»: o lance 3
    # vai do Superior ao Hall e o 4 do Hall à Cobertura; o lance contínuo pelo Hall sem travamento leva os dois);
    # () = sem a numeração do edifício (título pela ordem no pilar, como antes)
    numeros: tuple = field(default=(), compare=False)
    # T.7f: a seção em L, U, T ou poligonal lida do desenho do TQS, em m, com a origem no canto de baixo à esquerda da caixa:
    # o contorno, o contorno de cada estribo (número da posição, pontos) e as pontas de cada grampo (número, xa, ya, xb, yb).
    # Com ela o detalhe não calcula o lugar de nada; `caixas` são os contornos dos estribos mais o cobrimento
    contorno: tuple = ()
    estribos_xy: tuple = ()
    grampos_xy: tuple = ()

    def __post_init__(self) -> None:
        # do JSON as listas voltam como listas: tuplas, para comparar e para o hash
        object.__setattr__(self, "numeros", tuple(self.numeros))
        object.__setattr__(self, "grampos_extra", tuple(tuple(p) for p in self.grampos_extra))
        object.__setattr__(self, "contorno", tuple(tuple(p) for p in self.contorno))
        object.__setattr__(self, "estribos_xy", tuple((n, tuple(tuple(p) for p in pts)) for n, pts in self.estribos_xy))
        object.__setattr__(self, "grampos_xy", tuple(tuple(g) for g in self.grampos_xy))
        if self.grampos_lidos is not None:
            object.__setattr__(self, "grampos_lidos", tuple(tuple(p) for p in self.grampos_lidos))
        object.__setattr__(self, "estribos_extra", tuple(tuple(p) for p in self.estribos_extra))

    @property
    def altura(self) -> float:
        return self.cota_topo - self.cota_base

    @property
    def mista(self) -> bool:
        return self.bitola_canto_mm is not None and abs(self.bitola_canto_mm - self.bitola_mm) > 1e-9

    @property
    def bitola_dos_cantos_mm(self) -> float:
        return self.bitola_canto_mm if self.mista else self.bitola_mm

    @property
    def bitola_max_mm(self) -> float:
        return max(self.bitola_mm, self.bitola_canto_mm) if self.mista else self.bitola_mm

    @property
    def barras_por_bitola(self) -> list:
        """[(bitola mm, quantidade)]: as 4 de canto primeiro quando a bitola delas é outra (U.13e3d)."""
        if not self.mista:
            return [(self.bitola_mm, self.n_barras)]
        return [(self.bitola_canto_mm, 4), (self.bitola_mm, self.n_barras - 4)]


@dataclass
class PosicaoPilar:
    numero: int
    tipo: str                 # "arranque", "longitudinal", "chumbador", "estribo" ou "grampo"
    bitola_mm: float
    comprimento_cm: int
    quantidade: int
    lances: list = field(default_factory=list)   # níveis do topo dos lances em que aparece
    medidas_cm: tuple = ()    # estribo: (largura, altura) externas, circular: (diâmetro,); grampo: (largura,);
    #                           chumbador: (abaixo do nível, acima do nível)
    espacamento_cm: float | None = None
    quantidades: list = field(default_factory=list)   # quantidade em cada um dos `lances`, na mesma ordem
    # barras do lance que não têm barra no mesmo alinhamento no lance de cima (o de cima tem menos barras): morrem no
    # nível de cima menos o cobrimento, numa posição própria (modelo do TQS enviado pelo Eng. Rodrigo, 19/11/2026)
    morre: bool = False
    # fatia 5 (P1 Lance 5 do escritório): as barras da face que recua, dobradas para dentro da seção de cima (◇);
    # medidas_cm = (altura vencida pela dobra, desvio, traspasse acima do nível)
    engarrafa: bool = False
    # fatia 6 (pilar-parede, exemplo do escritório «2x8 N3»): 2 estribos abertos em U por camada; medidas_cm = (costas,
    # perna); a quantidade conta as peças (2 por camada)
    aberto: bool = False
    # grampo sem envolver o estribo, em toda barra que não é de canto (critério `pilares_grampos`, D-425)
    em_toda_barra: bool = False
    # FR.2b (emenda alternada, D-1160): o grupo das barras que emendam mais acima (zigue-zague no contorno,
    # `grupo_alternado`); medidas_cm = (quanto o pé da barra fica acima do nível da base do lance, cm)
    alternada: bool = False
    # FR.2c2 (fundação com mais de 2 m, D-1162): o grupo do arranque que entra só máx(40φ; ℓb,nec) na fundação, reto,
    # sem chegar ao fundo; medidas_cm = (quanto entra abaixo do nível, cm)
    curto: bool = False
    # T.7c: os lances em que a barra só passa, sem nascer de novo (o lance do TQS cobre mais de um do Estructo); vazio = a
    # regra da quantidade (`pilar_detalhe._barras_do_lance`)
    passa: tuple = ()


@dataclass(frozen=True)
class TiranteArmacao:
    """Fatia 7 (tirante, `pilares.tirante`): embutimento na viga sustentada (m, altura dela menos o cobrimento; None
    = sem viga embaixo) e as pernas horizontais das dobras no pé (boa aderência) e no topo da viga de cima (má
    aderência), em cm."""
    embutimento_pe: float | None
    gancho_pe_cm: int
    gancho_topo_cm: int
    alfa_0t: float = ALFA_0T     # critério `pilares_tirante_alfa_0t` (D-426): o traspasse «majorado»


@dataclass(frozen=True)
class EmendaPilar:
    """Traspasse das barras do lance `nivel` com as do lance de baixo: comprimento, bitola emendada e os estribos dele
    (9.5.2.4). No pé do lance; na seção que diminui (`no_lance_de_baixo`), no topo do lance de baixo, com as esperas
    descendo `descida_cm` abaixo do nível (traspasse + cobrimento)."""
    nivel: str
    bitola_mm: float
    comprimento_cm: int
    tracionadas: bool
    ramos_necessarios: int
    s_emenda_cm: float
    estribos: int             # no trecho do traspasse, mais os 2 a 4φ além das extremidades; 0 = faixa constante (D-356)
    no_lance_de_baixo: bool = False   # seção que diminui (U.13e2a): esperas do lance no topo do lance de baixo
    descida_cm: float = 0.0
    # FR.2b (procedimento França 9300, D-1160): emenda alternada; metade das barras emenda `alternada_cm` acima da outra
    # metade (ℓ0 + afastamento); 0 = todas na mesma seção
    alternada_cm: int = 0


@dataclass(frozen=True)
class ArmacaoPilar:
    posicoes: tuple
    traspasses_cm: dict       # (bitola mm, tracionadas) → traspasse adotado (cm)
    emendas: tuple = ()
    pendencias: tuple = ()
    embutimento_arranque: float | None = None   # m, None = sem arranque
    gancho_arranque_cm: int = 0
    engarrafamentos: tuple = ()
    # estribos do primeiro lance ao longo do arranque, dentro da fundação (já somados na quantidade do estribo do
    # primeiro lance): ⌊embutimento / s⌋, como o P26 do modelo DET-PILARES (66 cm a c/12 → 5; D-420)
    estribos_fundacao: int = 0
    # fatia 7 (tirante): perna horizontal da dobra no topo da viga de cima (cm; 0 = sem dobra) e se é tirante
    gancho_topo_cm: int = 0
    tirante: bool = False
    # armação importada do TQS: os grampos também seguem dentro da fundação («3 N3 N4» do P1 do Mod-Padrão)
    grampos_fundacao: bool = False
    # armação importada do TQS (T.7b): as posições ficam com os números do desenho dele, também no pilar de um lance só
    numeracao_fixa: bool = False
    # FR.2a (procedimento França 9300): acréscimo nas barras do 1º lance sobre sapata (D-1063) e quanto as barras do
    # último lance sobem acima do nível do fundo do reservatório (D-1069), cm; 0 = regra desligada
    acrescimo_sapata_cm: int = 0
    topo_reservatorio_cm: int = 0
    # FR.2c2 (D-1162): quanto o grupo curto do arranque entra na fundação alta (cm); 0 = todas até o fundo
    arranque_curto_cm: int = 0

    def da_posicao(self, numero: int) -> PosicaoPilar:
        return next(p for p in self.posicoes if p.numero == numero)


def barras_que_morrem(lances, i: int) -> int:
    """Quantas barras do lance i morrem no topo dele: as que sobram quando o lance de cima tem menos barras (o
    traspasse se faz barra a barra no mesmo alinhamento; regra do Eng. Rodrigo de 19/11/2026: barra sem barra acima no
    mesmo alinhamento morre). Só no lance de bitola única, com a mesma forma (retangular ou circular, fatia 4 de
    pilares) em cima e embaixo; 0 no último lance."""
    if i + 1 >= len(lances):
        return 0
    la, cima = lances[i], lances[i + 1]
    if la.forma not in ("retangular", "circular") or cima.forma != la.forma or getattr(la, "mista", False):
        return 0
    return max(0, la.n_barras - cima.n_barras)


def eixos_das_barras(la: LanceArmacao, cobrimento: float) -> list[tuple[float, float]]:
    """Eixos (m) das barras do lance retangular com arranjo, no referencial comum (`origem`), na ordem do
    `ArranjoRetangular` (cantos primeiro)."""
    from estructo.pilares.arranjos import ArranjoRetangular
    nx, ny = la.arranjo
    arr = ArranjoRetangular(nx, ny, la.bitola_mm, la.bitola_canto_mm if la.mista else None)
    ox, oy = la.origem
    return [(ox + la.b / 2.0 + bb.x, oy + la.h / 2.0 + bb.y)
            for bb in arr.barras(la.b, la.h, cobrimento=cobrimento, estribo_mm=la.estribo_mm)]


def variacao_de_secao(baixo: LanceArmacao, cima: LanceArmacao) -> bool:
    """A seção retangular muda do lance `baixo` para o de cima (dimensões, rotação ou posição)."""
    return (abs(baixo.b - cima.b) > 1e-6 or abs(baixo.h - cima.h) > 1e-6
            or math.dist(baixo.origem, cima.origem) > 1e-6)


def pares_na_variacao(baixo: LanceArmacao, cima: LanceArmacao, cobrimento: float) -> list[tuple[int, int, float]]:
    """Seção que muda entre lances, modelo do escritório (P45 da prancha 011; fatia 5 de pilares, 20/11/2026): as
    barras de baixo que caem dentro do estribo de cima (entre os eixos das barras de canto de cima, tolerância de
    1 mm) continuam e fazem o traspasse no pé do lance de cima com uma barra de cima (pares um a um, os mais próximos
    primeiro); as demais morrem no nível (regra das barras sem par acima, Eng. Rodrigo, 19/11/2026). Devolve (índice
    em baixo, índice em cima, distância entre eixos em m), na ordem das barras de baixo."""
    eb, ec = eixos_das_barras(baixo, cobrimento), eixos_das_barras(cima, cobrimento)
    x0, x1 = min(x for x, _ in ec) - 1e-3, max(x for x, _ in ec) + 1e-3
    y0, y1 = min(y for _, y in ec) - 1e-3, max(y for _, y in ec) + 1e-3
    dentro = [k for k, (x, y) in enumerate(eb) if x0 <= x <= x1 and y0 <= y <= y1]
    candidatos = sorted((math.dist(eb[k], q), k, j) for k in dentro for j, q in enumerate(ec))
    usados_k, usados_j, pares = set(), set(), []
    for dd, k, j in candidatos:
        if k not in usados_k and j not in usados_j:
            usados_k.add(k)
            usados_j.add(j)
            pares.append((k, j, dd))
    return sorted(pares)


def estribos_na_fundacao(embutimento: float, s_cm: float) -> int:
    """D-420: estribos ao longo do arranque dentro da fundação, ⌊embutimento / s⌋ (cm), como o P26 do modelo
    DET-PILARES do escritório (embutimento 66 cm, c/12 → 5 estribos)."""
    return math.floor(math.ceil(embutimento * 100.0 - 1e-6) / s_cm + 1e-9)


def _para_cima(v_cm: float, passo: int = ARREDONDAMENTO_CM) -> int:
    return int(math.ceil(v_cm / passo - 1e-9) * passo)


FCK_TRASPASSE_ESCRITORIO = 30.0   # MPa: a tabela «Transpasse» do escritório vale «para fck ≥ 30 MPa» (D-422)


def traspasse_do_escritorio_cm(bitola_mm: float, n_phi: int = TRASPASSE_N_PHI) -> int:
    """cm: tabela «Transpasse (para fck ≥ 30 MPa)» do escritório (Eng. Rodrigo, 19/11/2026; D-422): n·φ de 5 em 5 cm
    para cima (40φ: φ12,5 ≥ 50, φ16 ≥ 65, φ20 ≥ 80, φ25 ≥ 100)."""
    return _para_cima(n_phi * bitola_mm / 10.0)


def traspasse_compressao_cm(fck: float, bitola_mm: float, aco: str = "CA-50", *, n_phi: int = TRASPASSE_N_PHI,
                            gama_c: float = anc.GAMA_C, gama_s: float = anc.GAMA_S) -> int:
    """cm: máx(ℓ0c da 9.5.2.3 com ℓb,nec da 9.4.2.5 (As,calc/As,ef = 1, α = 1); n·φ), de 5 em 5 cm para cima. Boa
    aderência: barra vertical (9.3.1, a)."""
    lb = anc.lb(fck, bitola_mm, aco, True, gama_c, gama_s)
    lb_nec = anc.lb_nec(fck, bitola_mm, 1.0, 1.0, aco, True, gama_c, gama_s)
    l0c = max(lb_nec, 0.6 * lb, 15.0 * bitola_mm, 200.0)
    return _para_cima(max(l0c, n_phi * bitola_mm) / 10.0)


def traspasse_tracao_cm(fck: float, bitola_mm: float, aco: str = "CA-50", *, n_phi: int = TRASPASSE_N_PHI,
                        alfa_0t: float = ALFA_0T, gama_c: float = anc.GAMA_C, gama_s: float = anc.GAMA_S,
                        boa_aderencia: bool = True) -> int:
    """cm: máx(ℓ0t da 9.5.2.2.1 = α0t·ℓb,nec ≥ máx(0,3·α0t·ℓb; 15φ; 200 mm); n·φ), de 5 em 5 cm para cima.
    `boa_aderencia` (9.3.1): a barra do pilar é vertical (boa); o editor de armaduras passa a região da barra."""
    lb = anc.lb(fck, bitola_mm, aco, boa_aderencia, gama_c, gama_s)
    lb_nec = anc.lb_nec(fck, bitola_mm, 1.0, 1.0, aco, boa_aderencia, gama_c, gama_s)
    l0t = max(alfa_0t * lb_nec, 0.3 * alfa_0t * lb, 15.0 * bitola_mm, 200.0)
    return _para_cima(max(l0t, n_phi * bitola_mm) / 10.0)


def ramos_na_emenda(bitola_mm: float, estribo_mm: float, aco: str = "CA-50", aco_estribo: str = "CA-60",
                    gama_s: float = anc.GAMA_S) -> int:
    """9.5.2.4.1: ramos de estribo que resistem à força de uma barra emendada, Aφ·fyd ≤ n·At·fywd (fywd ≤ 435 MPa)."""
    fyd = anc.FYK[aco] / gama_s
    fywd = min(anc.FYK[aco_estribo] / gama_s, FYWD_MAX)
    return math.ceil((bitola_mm ** 2 * fyd) / (estribo_mm ** 2 * fywd) - 1e-9)


def _comprimento_estribo_cm(largura: float, altura: float, bitola_mm: float, aco_ferro: str) -> int:
    from estructo.desenho import barra as br
    from estructo.desenho import tipos_ferro as tf
    return math.ceil(br.comprimento(tf.estribo_retangular(largura, altura, bitola_mm, aco_ferro)) * 100.0 - 1e-6)


def _comprimento_estribo_circular_cm(diametro_externo: float, bitola_mm: float, aco_ferro: str) -> int:
    """Estribo circular de diâmetro externo `diametro_externo` (m): círculo no eixo π·(D − φt), pontas sobrepostas
    `SOBREPOSICAO_ESTRIBO_CIRCULAR_CM` e um gancho de 135° em cada ponta, com o mesmo comprimento que os ganchos do
    grampo (9.4.6.1; o que o grampo tem a mais que o trecho reto no eixo, inclusive os 2,41 cm da convenção de
    medidas externas do grampo: cerca de 2,4 cm a mais no estribo medido no eixo, a favor da segurança)."""
    from estructo.desenho import barra as br
    from estructo.desenho import tipos_ferro as tf
    ref = 0.20
    ganchos = br.comprimento(tf.grampo(ref, bitola_mm, aco_ferro, 135)) - (ref - bitola_mm / 1000.0)
    eixo = math.pi * (diametro_externo - bitola_mm / 1000.0)
    return math.ceil((eixo + ganchos) * 100.0 + SOBREPOSICAO_ESTRIBO_CIRCULAR_CM - 1e-6)


def _comprimento_grampo_cm(largura: float, bitola_mm: float, aco_ferro: str) -> int:
    from estructo.desenho import barra as br
    from estructo.desenho import tipos_ferro as tf
    return math.ceil(br.comprimento(tf.grampo(largura, bitola_mm, aco_ferro, 135)) * 100.0 - 1e-6)


def medidas_estribo_extra(la: LanceArmacao, cobrimento: float, extra) -> tuple[float, float]:
    """Medidas externas (m) do estribo interno que envolve as barras i0..i1 × j0..j1 do lance retangular: a distância
    entre os eixos das barras extremas mais uma bitola (as barras encostam por dentro) e duas bitolas do estribo,
    como o estribo principal (b − 2c quando envolve a face toda; o TQS V26 dá 24 × 15 no P1 20 × 50 de 6 ø 10 com
    estribo ø 5 envolvendo as barras do meio e da direita: 21,5 + 1 + 1 = 23,5 ≈ 24)."""
    _tipo, i0, j0, i1, j1 = extra
    nx, ny = la.arranjo
    if not (0 <= i0 < i1 <= nx - 1 and 0 <= j0 < j1 <= ny - 1):
        raise ValueError(f"estribo interno fora do arranjo {nx} × {ny}: {extra}")
    phi, phi_c, phi_t = la.bitola_mm / 1000.0, la.bitola_dos_cantos_mm / 1000.0, la.estribo_mm / 1000.0
    d = cobrimento + phi_t + phi_c / 2.0          # eixo das barras de canto (`ArranjoRetangular`)
    xs = [d + i * (la.b - 2.0 * d) / (nx - 1) for i in range(nx)]
    ys = [d + j * (la.h - 2.0 * d) / (ny - 1) for j in range(ny)]
    larg, alt = la.b - 2.0 * cobrimento, la.h - 2.0 * cobrimento
    w = min(larg, xs[i1] - xs[i0] + max(phi, phi_c) + 2.0 * phi_t)
    z = min(alt, ys[j1] - ys[j0] + max(phi, phi_c) + 2.0 * phi_t)
    return w, z


def eh_parede_retangular(la: LanceArmacao) -> bool:
    """Pilar-parede retangular (14.4.2.4): a maior dimensão da seção maior que 5 vezes a menor."""
    return la.forma == "retangular" and max(la.b, la.h) > 5.0 * min(la.b, la.h) + 1e-9


def _comprimento_estribo_aberto_cm(costas: float, perna: float, bitola_mm: float, aco_ferro: str) -> int:
    """Estribo aberto em U do pilar-parede (fatia 6, exemplo do escritório): as costas ao longo da face comprida e as
    duas pernas na face curta, cada uma com o gancho do grampo na ponta, em volta da barra do canto oposto. C = costas
    + perna + o grampo de largura `perna` (que traz a outra perna e os dois ganchos)."""
    from estructo.desenho import barra as br
    from estructo.desenho import tipos_ferro as tf
    return math.ceil((br.comprimento(tf.grampo(perna, bitola_mm, aco_ferro, 135)) + costas + perna) * 100.0 - 1e-6)


def grampos_em_toda_barra(la: LanceArmacao, cobrimento: float) -> list[float]:
    """Grampo sem envolver o estribo (critério `pilares_grampos`, Eng. Rodrigo 20/11/2026, D-425; exemplo «12x8 N4» com
    14 × 2 barras): um grampo em cada barra que não é de canto, atravessando a seção, sem contar com a contenção dos
    20φt da 18.2.4 (que vale só para o grampo que envolve o estribo)."""
    nx, ny = la.arranjo
    inclinados = []
    if any(len(p) == 5 for p in la.grampos_extra):
        from estructo.pilares.arranjos import ArranjoRetangular
        barras = ArranjoRetangular(nx, ny, la.bitola_mm, la.bitola_canto_mm if la.mista else None).barras(
            la.b, la.h, cobrimento=cobrimento, estribo_mm=la.estribo_mm)
        ax, ay = max(abs(bb.x) for bb in barras), max(abs(bb.y) for bb in barras)
        xs = sorted({round(bb.x, 6) for bb in barras if abs(abs(bb.y) - ay) < 1e-6})
        ys = sorted({round(bb.y, 6) for bb in barras if abs(abs(bb.x) - ax) < 1e-6})
        inclinados = [m for _a, _b, m in grampos_inclinados(la, xs, ys)]
    return [la.h - 2.0 * cobrimento] * max(0, nx - 2) + [la.b - 2.0 * cobrimento] * max(0, ny - 2) + inclinados


def grampos_informados(la: LanceArmacao) -> tuple:
    """Os grampos do lance que não vêm do cálculo: os lidos do TQS e os do editor."""
    return (*(la.grampos_lidos or ()), *la.grampos_extra)


def indices_de_grampos(la: LanceArmacao, em_pe: set, deitados: set) -> tuple[set, set]:
    """Os grampos do cálculo (índices k das abscissas `em_pe` e das ordenadas `deitados`, 1 a nx − 2 e 1 a ny − 2) com
    os do editor (`grampos_todas`, `grampos_extra`): (em pé, deitados), sem repetir. Com `grampos_lidos`, os do cálculo não
    entram."""
    nx, ny = la.arranjo
    em_pe, deitados = (set(), set()) if la.grampos_lidos is not None else (set(em_pe), set(deitados))
    if la.grampos_todas:
        em_pe |= set(range(1, nx - 1))
        deitados |= set(range(1, ny - 1))
    for par in grampos_informados(la):
        if len(par) != 2:
            continue                       # inclinado («d», `grampos_inclinados`)
        eixo, k = par[0], int(par[1])
        if eixo == "x" and 1 <= k <= nx - 2:
            em_pe.add(k)
        elif eixo == "y" and 1 <= k <= ny - 2:
            deitados.add(k)
    return em_pe, deitados


def grampos_por_camada(la: LanceArmacao, cobrimento: float) -> list[float]:
    """Medida externa (m) de cada grampo de uma camada de estribos do lance pela 18.2.4 (U.13e1): as barras sem a
    proteção do estribo (`transversal.barras_sem_protecao`, 20φt do canto) ganham um grampo que atravessa a seção e
    envolve a barra da face oposta (o arranjo é simétrico): um por abscissa nas faces paralelas a x (em pé, medida
    h − 2c) e um por ordenada nas faces paralelas a y (deitado, b − 2c)."""
    from estructo.pilares.arranjos import ArranjoRetangular
    from estructo.pilares.transversal import barras_sem_protecao
    nx, ny = la.arranjo
    arr = ArranjoRetangular(nx, ny, la.bitola_mm, la.bitola_canto_mm if la.mista else None)
    if arr.n_barras != la.n_barras:
        raise ValueError(f"o arranjo ({nx}, {ny}) não dá as {la.n_barras} barras do lance {la.nivel}")
    barras = arr.barras(la.b, la.h, cobrimento=cobrimento, estribo_mm=la.estribo_mm)
    sem = barras_sem_protecao(barras, phi_t_mm=la.estribo_mm)
    ax, ay = max(abs(bb.x) for bb in barras), max(abs(bb.y) for bb in barras)
    em_pe = {round(barras[i].x, 6) for i in sem if abs(abs(barras[i].y) - ay) < 1e-6 and abs(abs(barras[i].x) - ax) > 1e-6}
    deitados = {round(barras[i].y, 6) for i in sem if abs(abs(barras[i].x) - ax) < 1e-6
                and abs(abs(barras[i].y) - ay) > 1e-6}
    # em índices (a k-ésima abscissa ou ordenada das barras) para juntar os grampos do editor
    xs = sorted({round(bb.x, 6) for bb in barras if abs(abs(bb.y) - ay) < 1e-6})
    ys = sorted({round(bb.y, 6) for bb in barras if abs(abs(bb.x) - ax) < 1e-6})
    em_pe, deitados = indices_de_grampos(la, {xs.index(x) for x in em_pe}, {ys.index(y) for y in deitados})
    inclinados = [m for _a, _b, m in grampos_inclinados(la, xs, ys)]
    return [la.h - 2.0 * cobrimento] * len(em_pe) + [la.b - 2.0 * cobrimento] * len(deitados) + inclinados


def grampos_inclinados(la: LanceArmacao, xs, ys) -> list[tuple]:
    """Os grampos inclinados do editor (Eng. Rodrigo, 22/11/2026): («d», ix_a, iy_a, ix_b, iy_b), as duas barras pelos
    índices da abscissa (`xs`, a das faces de cima e de baixo, cantos nas pontas) e da ordenada (`ys`); [(a, b, medida
    externa m)]. Medida como a do grampo reto, h − 2c = distância entre os eixos + φ + 2φt (o grampo envolve as barras
    e o estribo): distância + φ + 2φt, arredondada ao cm de cima (HIPÓTESE, D-513)."""
    out = []
    for par in grampos_informados(la):
        if len(par) != 5 or par[0] != "d":
            continue
        ia, ja, ib, jb = (int(k) for k in par[1:])
        if not all(0 <= i < len(xs) for i in (ia, ib)) or not all(0 <= j < len(ys) for j in (ja, jb)):
            continue
        a, b = (xs[ia], ys[ja]), (xs[ib], ys[jb])
        if math.dist(a, b) < 1e-6:
            continue
        medida = math.dist(a, b) + la.bitola_mm / 1000.0 + 2.0 * la.estribo_mm / 1000.0
        out.append((a, b, math.ceil(medida * 100.0 - 1e-6) / 100.0))          # cm inteiro, para cima
    return out


def grampos_por_caixa(la: LanceArmacao, cobrimento: float) -> list[float]:
    """Medida externa (m) de cada grampo de uma camada da L ou da U (`grampos_das_caixas`)."""
    return [m for _k, _o, _u, m in grampos_das_caixas(la, cobrimento)]


def grampos_das_caixas(la: LanceArmacao, cobrimento: float) -> list[tuple]:
    """L e U (U.13e3e1, D-316, CONSERVADOR): medida externa (m) de cada grampo de uma camada. Cada retângulo da seção
    composta tem o seu estribo; o eixo das barras dele fica a d = c + φt + φ/2 das faces do retângulo. Ficam travadas
    (como as de canto) as barras nos cantos de algum estribo e as que estão no cruzamento de um ramo horizontal com
    um vertical de estribos diferentes (a barra do canto reentrante). Nas faces de cada estribo, as demais seguem a
    18.2.4 como no retangular (`transversal.barras_sem_protecao`: até 20φt de uma barra travada, no máximo duas
    nesse trecho); cada barra sem proteção ganha um grampo que atravessa o retângulo (em pé nas faces paralelas a x,
    medida altura − 2c; deitado nas paralelas a y, largura − 2c), um por abscissa ou ordenada em cada retângulo.
    Devolve (índice do retângulo, "h" em pé na abscissa u ou "v" deitado na ordenada u, u em m, medida em m)."""
    tol = 1e-6
    d = cobrimento + la.estribo_mm / 1000.0 + la.bitola_mm / 2000.0
    lim = 20.0 * la.estribo_mm / 1000.0
    rets = [(x0 + d, y0 + d, x1 - d, y1 - d) for x0, y0, x1, y1 in la.caixas]

    def faces(r):
        x0, y0, x1, y1 = r
        return (("h", y0, x0, x1), ("h", y1, x0, x1), ("v", x0, y0, y1), ("v", x1, y0, y1))

    def ao_longo(p, f):
        return p[0] if f[0] == "h" else p[1]

    def em(p, f):
        fixo = p[1] if f[0] == "h" else p[0]
        return abs(fixo - f[1]) <= tol and f[2] - tol <= ao_longo(p, f) <= f[3] + tol

    barras = [tuple(p) for p in la.barras_xy]
    todas = [f for r in rets for f in faces(r)]
    for p in barras:
        if not any(em(p, f) for f in todas):
            raise ValueError(f"barra em ({p[0]:.3f}; {p[1]:.3f}) fora dos estribos do lance {la.nivel}")
    travadas = [p for p in barras if any(em(p, f) for f in todas if f[0] == "h")
                and any(em(p, f) for f in todas if f[0] == "v")]
    medidas = []
    for k, ((x0, y0, x1, y1), r) in enumerate(zip(la.caixas, rets, strict=True)):
        sem = set()
        for f in faces(r):
            na_face = [p for p in barras if em(p, f)]
            ancoras = [f[2], f[3]] + [ao_longo(p, f) for p in travadas if em(p, f)]
            meio = [p for p in na_face if all(abs(ao_longo(p, f) - a) > tol for a in ancoras)]
            for p in meio:
                u = ao_longo(p, f)
                protegida = any(abs(u - a) <= lim + tol and
                                len([q for q in meio if abs(ao_longo(q, f) - a) <= lim + tol]) <= 2 for a in ancoras)
                if not protegida:
                    sem.add((f[0], round(u, 6)))
        for o, u in sorted(sem):
            medidas.append((k, o, u, (y1 - y0 if o == "h" else x1 - x0) - 2.0 * cobrimento))
    return medidas


def afastamento_emenda_alternada_cm(l0_cm: int) -> int:
    """Afastamento (cm) entre o fim de uma emenda e o começo da alternada: máx(20 cm do procedimento França 9300;
    0,2·ℓ0), de 5 em 5 cm para cima (NBR 6118:2023, 9.5.2.1: extremidades a menos de 0,2·ℓ0 = mesma seção)."""
    return max(AFASTAMENTO_ALTERNADA_CM, _para_cima(0.2 * l0_cm))


def grupo_alternado(pontos) -> set:
    """Índices das barras do grupo que emenda mais acima (FR.2b): em volta do contorno, uma sim, uma não (zigue-zague),
    pela ordem do ângulo em torno do centro das barras; a primeira (menor ângulo a partir de −x) fica no grupo de baixo."""
    pts = list(pontos)
    if len(pts) < 2:
        return set()
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    ordem = sorted(range(len(pts)), key=lambda k: (round(math.atan2(pts[k][1] - cy, pts[k][0] - cx), 9), k))
    return {k for r, k in enumerate(ordem) if r % 2}


def entrada_curta_cm(fck: float, bitola_mm: float, aco: str = "CA-50", n_phi: int = TRASPASSE_N_PHI) -> int:
    """FR.2c2 (procedimento França 9300, D-1162): quanto o grupo curto do arranque entra na fundação alta, cm: n·φ do
    escritório (40φ), nunca menos que ℓb,nec da barra reta comprimida (NBR 6118:2023, 9.4.2.5, As,calc/As,ef = 1 e
    α = 1, boa aderência; reta, sem gancho), de 5 em 5 cm para cima."""
    return _para_cima(max(n_phi * bitola_mm / 10.0, anc.lb_nec(fck, bitola_mm, 1.0, 1.0, aco, True) / 10.0))


def barras_curtas(la: LanceArmacao) -> int:
    """FR.2c2 (D-1162, HIPÓTESE): quantas barras do arranque entram só a entrada curta na fundação alta. Retangular: os
    4 cantos sempre até o fundo (apoiam a gaiola) e as intermediárias alternadas, uma até o fundo e a seguinte curta,
    ⌊(n − 4)/2⌋; circular: alternadas, ⌊n/2⌋. Pelo menos metade das barras chega ao fundo. L, U e T: todas até o fundo
    (a colocação dessas seções ainda não é feita)."""
    if la.forma == "circular":
        return la.n_barras // 2
    if la.forma == "retangular" and la.n_barras > 4:
        return (la.n_barras - 4) // 2
    return 0


def grupo_curto(pontos, cantos=()) -> set:
    """Índices das barras do grupo curto (FR.2c2, `barras_curtas`): as que não são de canto, pela ordem do ângulo em
    torno do centro das barras (como o `grupo_alternado`), uma sim, uma não, a primeira até o fundo."""
    pts = list(pontos)
    fora = set(cantos)
    if not pts:
        return set()
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    ordem = sorted((k for k in range(len(pts)) if k not in fora),
                   key=lambda k: (round(math.atan2(pts[k][1] - cy, pts[k][0] - cx), 9), k))
    return {k for r, k in enumerate(ordem) if r % 2}


def folga_na_emenda(la: LanceArmacao, cobrimento: float, phi_mm: float) -> float | None:
    """Folga livre (m) entre os pares de barras emendadas lado a lado (o par ocupa 2φ), na face de barras mais juntas:
    espaçamento entre eixos − 2φ. None sem o arranjo (não verificável)."""
    if la.forma != "retangular" or la.arranjo is None:
        return None
    nx, ny = la.arranjo
    util = 2.0 * (cobrimento + la.estribo_mm / 1000.0) + la.bitola_mm / 1000.0
    eixos = [(lado - util) / (n - 1) for lado, n in ((la.b, nx), (la.h, ny)) if n > 1]
    return min(eixos) - 2.0 * phi_mm / 1000.0 if eixos else None


def armar_pilar(lances, *, fck: float, cobrimento: float, prolongamento_topo: float, aco: str = "CA-50",
                aco_estribo: str = "CA-60", embutimento_arranque: float | None = None,
                gancho_arranque_cm: int = GANCHO_ARRANQUE_CM, n_phi: int = TRASPASSE_N_PHI,
                engarrafamento_inclinacao: float = 0.0, estribos_traspasse: str = TRASPASSE_MAIS_ESTRIBOS,
                arranque_junto: bool = True, estribos_fundacao: bool = False,
                traspasse_escritorio: bool = False, fim_no_topo: bool = False,
                variacao_secao: str = VARIACAO_ESPERAS,
                estribo_parede: str = ESTRIBO_PAREDE_FECHADO, grampos: str = GRAMPO_ENVOLVE,
                tirante: TiranteArmacao | None = None, acrescimo_sapata_cm: int = 0,
                topo_reservatorio_cm: int = 0,
                emenda_alternada: tuple | None = None, traspasse_2lb: bool = False,
                arranque_curto_cm: int = 0) -> ArmacaoPilar:
    """Posições do pilar a partir dos `lances` (de baixo para cima, `LanceArmacao`). `prolongamento_topo` (m,
    obrigatório): armadura e estribos passam do nível do último lance. `embutimento_arranque` (m): as barras do
    primeiro lance entram na fundação com o gancho `gancho_arranque_cm` no pé (o arranque, N1); None = sem arranque.
    `engarrafamento_inclinacao` (horizontal / vertical, até 1/6): na seção que diminui, dobra as barras de baixo em vez
    de descer esperas, quando cabe (U.13e3b); 0 = nunca (padrão). `estribos_traspasse` (critério
    `pilares_estribos_traspasse`, D-356): `TRASPASSE_MAIS_ESTRIBOS` reduz o espaçamento só no traspasse e põe os 2 a
    mais (9.5.2.4); `TRASPASSE_CONSTANTE` mantém o espaçamento do lance numa faixa só, sem adensamento nem os 2 a
    mais (decisão do Eng. Rodrigo, D-356: a 9.5.2.4 não é conferida neste modo). `arranque_junto` (U.13e3f, D-317,
    `juntar_arranque`): False = arranque curto (gancho + embutimento + traspasse no pé do primeiro lance), com as
    barras do primeiro lance começando no nível de baixo e a emenda no pé dele, como a dos outros lances.
    `estribos_fundacao` (D-420, modelo DET-PILARES): estribos do primeiro lance também ao longo do arranque, dentro da
    fundação (`estribos_na_fundacao`), somados na quantidade do estribo do primeiro lance. `traspasse_escritorio`
    (D-422, tabela «Transpasse» do escritório): com fck ≥ 30 MPa, todo traspasse = n·φ (40φ: φ12,5 50, φ16 65, φ20 80,
    φ25 100 cm), tracionada ou não, em vez do ℓ0t/ℓ0c da 9.5.2.2/9.5.2.3; com fck < 30 fica o da norma.
    `fim_no_topo` (D-309, Eng. Rodrigo, 19/11/2026): sem lance acima, as barras do último lance morrem no nível de cima
    menos o cobrimento (7.4.7), de cm inteiros para baixo; `prolongamento_topo` não entra e a ancoragem no topo não
    vira pendência (a barra termina dentro da viga ou laje de cima).
    `variacao_secao` (fatia 5 de pilares; Eng. Rodrigo, 20/11/2026), na seção retangular que muda entre lances
    (redução, aumento, rotação ou deslocamento, pela `origem` de cada lance):
    - `VARIACAO_ESPERAS`: a regra da D-312/D-313 acima (todas as de baixo morrem; as de cima descem como esperas);
    - `VARIACAO_SEGUEM` (modelo P45 da prancha 011): redução de até 5 cm em todas as faces engarrafa (inclinação
      `engarrafamento_inclinacao`, ou 1:6 se 0); acima disso, as barras de baixo dentro do estribo de cima continuam
      e emendam no pé do lance de cima (`pares_na_variacao`), com o traspasse de 40φ, sem somar a distância entre as
      barras emendadas (P45: 335 + 50 = 385; D-424 item 2); as de fora morrem no nível menos o
      cobrimento; as de cima nascem no nível;
    - `VARIACAO_CHUMBADORES`: até 5 cm engarrafa como acima; redução maior que 5 cm em alguma face: todas as de
      baixo morrem e uma barra adicional (chumbador, «chumbador») por barra de cima, da bitola dela, entra o
      traspasse no lance de baixo e sobe o traspasse no de cima (HIPÓTESE, D-424: ancoragem abaixo pelo traspasse).
    Rotação (a seção aumenta numa direção e diminui na outra; Eng. Rodrigo, 20/11/2026): em qualquer opção, todas as
    de baixo morrem e entram os chumbadores. Lance de bitola de canto diferente fica na regra das esperas.
    `estribo_parede` (fatia 6, critério `pilares_estribo_parede`): no pilar-parede retangular (`eh_parede_retangular`)
    com arranjo, `ESTRIBO_PAREDE_ABERTO` troca o estribo fechado por 2 estribos abertos em U por camada (as costas na
    face comprida, as pernas na curta com o gancho em volta da barra do canto oposto; D-425).
    `grampos` (critério `pilares_grampos`, D-425): `GRAMPO_ENVOLVE` pela 18.2.4 (20φt); `GRAMPO_TODAS` em toda barra
    que não é de canto (`grampos_em_toda_barra`).
    `tirante` (fatia 7, `pilares.tirante`; D-426): as barras descem até o fundo da viga sustentada (o arranque, com
    o embutimento e a dobra do pé do tirante, subindo junto com o primeiro lance: sem emenda no pé), sobem até o topo
    da viga de cima menos o cobrimento e dobram nele com a perna `gancho_topo_cm`; todos os lances tracionados, com o
    traspasse da 9.5.2.2 (nunca os 40φ do escritório) e os estribos de costura da 9.5.2.4; sem estribos do pilar
    dentro das vigas.
    `acrescimo_sapata_cm` (FR.2a, procedimento França 9300, critério `pilares_acrescimo_sapata`, D-1063): pilar que
    nasce em sapata; as barras do 1º lance (o arranque, quando junto) ficam com esse tanto a mais, para a cota da
    sapata poder descer na obra sem perder o aço comprado (o excesso sobe no traspasse com o 2º lance).
    `topo_reservatorio_cm` (FR.2a, procedimento França 9300, critério `pilares_traspasse_reservatorio`, D-1069): pilar
    que morre no fundo do reservatório; as barras do último lance sobem esse tanto acima do nível (para dentro das
    paredes da caixa), no lugar do `fim_no_topo` e do `prolongamento_topo`, e a faixa de estribos termina no nível.
    Menor que ℓb,nec da barra: pendência (ancoragem nas paredes não verificada, 9.4.2.5).
    `emenda_alternada` (FR.2b, procedimento França 9300, critério `pilares_emenda_alternada`, D-1160): (pé-direito
    mínimo em m, folga mínima em m, taxa máxima); None = nunca. A emenda no pé do lance i (seção igual, mesmo número de
    barras, bitola única, sem tirante) alterna quando o lance i tem pé-direito ≥ o mínimo, ou a folga entre os pares
    emendados (`folga_na_emenda`) é menor que a mínima, ou a taxa na emenda (As de baixo + As de cima)/Ac passa da
    máxima. Metade das barras (`grupo_alternado`) emenda D = ℓ0 + g acima (g = `afastamento_emenda_alternada_cm`):
    as de baixo sobem D a mais, as de cima nascem D acima do nível. Com «Mais estribos no traspasse», a faixa adensada
    cobre ℓ0 + D. Não cabe no lance (D + ℓ0 ≥ altura): fica na mesma seção, com pendência.
    `traspasse_2lb` (FR.2c1, procedimento França 9300, critério `pilares_traspasse_balanco`, D-1161): pilar em
    balanço, travado numa só direção, de tração e compressão ou de compatibilização; todas as emendas com o traspasse
    de 2·ℓb (o da 9.5.2.2 com α0t = 2: ℓ0t = 2·ℓb,nec), como se as barras fossem tracionadas, nunca os n·φ do
    escritório (D-422).
    `arranque_curto_cm` (FR.2c2, procedimento França 9300, critério `pilares_arranque_bloco_alto`, D-1162): fundação
    mais alta que o limite do critério `pilares_arranque_bloco_alto_altura` (padrão 2,00 m); `barras_curtas` do arranque entram só esse tanto abaixo do nível (retas, sem gancho;
    `entrada_curta_cm`) e as demais vão até o fundo com o gancho. 0 = todas até o fundo. Não vale no tirante, no
    primeiro lance com tração (inclusive o 2·ℓb da FR.2c1), com a emenda alternada no pé do 2º lance e o arranque
    junto, nem quando a entrada curta não é menor que o embutimento.
    """
    if arranque_curto_cm < 0:
        raise ValueError("entrada curta do arranque negativa")
    if acrescimo_sapata_cm < 0 or topo_reservatorio_cm < 0:
        raise ValueError("acréscimo da sapata ou traspasse no reservatório negativo")
    if tirante is not None:
        topo_reservatorio_cm = 0                  # o tirante dobra no topo da viga de cima (fatia 7)
    reservatorio = topo_reservatorio_cm > 0
    if reservatorio:
        fim_no_topo, prolongamento_topo = False, topo_reservatorio_cm / 100.0
    if traspasse_2lb and tirante is None:          # FR.2c1, D-1161: 2·ℓb (9.5.2.2, α0t = 2) em todas as emendas
        lances = [replace(la, tracionadas=True) for la in lances]
        traspasse_escritorio = False
    if tirante is not None:
        lances = [replace(la, tracionadas=True) for la in lances]
        embutimento_arranque = tirante.embutimento_pe
        gancho_arranque_cm = tirante.gancho_pe_cm if tirante.embutimento_pe is not None else 0
        arranque_junto, estribos_fundacao, fim_no_topo = True, False, True
        traspasse_escritorio, estribos_traspasse = False, TRASPASSE_MAIS_ESTRIBOS
    gancho_topo = tirante.gancho_topo_cm if tirante is not None else 0
    if grampos not in GRAMPOS:
        raise ValueError(f"grampos: {grampos!r}")
    if estribo_parede not in ESTRIBOS_PAREDE:
        raise ValueError(f"estribo do pilar-parede: {estribo_parede!r}")
    abertos: set = set()      # níveis dos lances com os 2 estribos em U
    if estribos_traspasse not in (TRASPASSE_MAIS_ESTRIBOS, TRASPASSE_CONSTANTE):
        raise ValueError(f"estribos no traspasse: {estribos_traspasse!r}")
    lances = list(lances)
    if not lances:
        raise ValueError("pilar sem lances")
    if prolongamento_topo < 0.0:
        raise ValueError("prolongamento no topo negativo")
    if not 0.0 <= engarrafamento_inclinacao <= INCLINACAO_ENGARRAFAMENTO_MAX + 1e-12:
        raise ValueError("inclinação do engarrafamento fora de 0 a 1:6 (ACI 318-19, 10.7.4)")

    if variacao_secao not in VARIACOES:
        raise ValueError(f"variação de seção: {variacao_secao!r}")

    def _rotacao(a, b) -> bool:
        """Seção que aumenta numa direção e diminui na outra (rotação; Eng. Rodrigo, 20/11/2026: em qualquer opção,
        todas as de baixo morrem e os chumbadores são as esperas das de cima)."""
        db, dh = b.b - a.b, b.h - a.h
        return (db > 1e-6 and dh < -1e-6) or (db < -1e-6 and dh > 1e-6)

    def _escritorio(a, b) -> bool:
        return ((variacao_secao != VARIACAO_ESPERAS or _rotacao(a, b)) and a.forma == b.forma == "retangular"
                and a.arranjo is not None and b.arranjo is not None and not a.mista and not b.mista
                and variacao_de_secao(a, b))

    def _recuos(a, b) -> tuple[float, ...]:
        """Quanto cada face da seção de cima recua em relação à de baixo (cm; negativo: avança)."""
        (xa, ya), (xb, yb) = a.origem, b.origem
        return tuple(v * 100.0 for v in (xb - xa, (xa + a.b) - (xb + b.b), yb - ya, (ya + a.h) - (yb + b.h)))

    def _engarrafa_escritorio(a, b) -> bool:
        r = _recuos(a, b)
        return min(r) >= -1e-6 and max(r) > 1e-6 and max(r) <= RECUO_ENGARRAFAMENTO_ESCRITORIO_CM + 1e-6
    for la in lances:
        if la.forma not in FORMAS:
            raise ArmacaoNaoCoberta(f"lance {la.nivel}: forma {la.forma} (U.13e3)")
        if la.forma == "circular" and abs(la.b - la.h) > 1e-9:
            raise ValueError(f"lance circular {la.nivel} com b ≠ h")
        if la.mista and (la.forma == "circular" or la.n_barras <= 4):
            raise ValueError(f"lance {la.nivel}: bitola de canto só no retangular com barras intermediárias")
        if la.mista and la.bitola_canto_mm < la.bitola_mm:
            raise ValueError(f"lance {la.nivel}: bitola de canto menor que a das intermediárias (D-315)")
        if la.forma in ("L", "U", "T") and (la.mista or not la.caixas or len(la.barras_xy) != la.n_barras):
            raise ValueError(f"lance {la.nivel} em {la.forma}: informe os retângulos e as {la.n_barras} barras, "
                             "com bitola única")
    for a, b in pairwise(lances):
        if a.forma != b.forma:
            raise ArmacaoNaoCoberta(f"forma muda entre os lances {a.nivel} e {b.nivel}")
        if a.forma in ("L", "U", "T") and (abs(a.b - b.b) > 1e-6 or abs(a.h - b.h) > 1e-6 or a.caixas != b.caixas):
            raise ArmacaoNaoCoberta(f"seção em {a.forma} que muda entre os lances {a.nivel} e {b.nivel} (U.13e3e)")
        if abs(a.cota_topo - b.cota_base) > 1e-6:
            raise ValueError(f"lances {a.nivel} e {b.nivel} não se encontram")
        db, dh = b.b - a.b, b.h - a.h
        if _escritorio(a, b):
            continue                       # rotação e redução numa direção: modelo do escritório (fatia 5)
        if (db > 1e-6 and dh < -1e-6) or (db < -1e-6 and dh > 1e-6):
            raise ArmacaoNaoCoberta(f"seção que aumenta numa direção e diminui na outra entre {a.nivel} e {b.nivel}")
    # seção que muda no lance i (D-312, D-313, sem engarrafamento): distância entre os eixos das barras emendadas no
    # pior caso, os dois lances alinhados por um canto: a barra do canto oposto anda Δb e Δh (cm)
    # (circular: os dois círculos tangentes num ponto, a barra do lado oposto anda ΔD, D-314)
    dist = {i: (abs(lances[i - 1].b - lances[i].b) if lances[i].forma == "circular"
                else math.hypot(lances[i - 1].b - lances[i].b, lances[i - 1].h - lances[i].h)) * 100.0
            for i in range(1, len(lances))
            if abs(lances[i - 1].b - lances[i].b) > 1e-6 or abs(lances[i - 1].h - lances[i].h) > 1e-6}
    # seção que diminui (D-312): esperas do lance de cima descem no lance de baixo. Na que aumenta (D-313,
    # CONSERVADOR) a emenda fica no pé do lance de cima, como na seção igual: as barras de baixo cabem na seção de cima
    # e sobem o traspasse; as de cima nascem no nível, por fora delas, e se ancoram de cima para baixo pelo traspasse
    reduz = {i: d for i, d in dist.items()
             if lances[i - 1].b - lances[i].b > 1e-6 or lances[i - 1].h - lances[i].h > 1e-6}
    # modelo do escritório (fatia 5): as de baixo dentro do estribo de cima emendam no pé do lance de cima, as de fora
    # morrem; a distância do traspasse é a maior entre as barras emendadas (cm)
    variacao, chumba = {}, {}       # chumba: transição → quantidade de chumbadores

    def _aplicar_escritorio(i: int) -> None:
        a, b = lances[i - 1], lances[i]
        if _rotacao(a, b):
            # rotação (PE44): todas as de baixo morrem e um chumbador por barra de cima, em qualquer opção
            chumba[i] = b.n_barras
            reduz.pop(i, None)
            dist.pop(i, None)
            return
        pares = pares_na_variacao(a, b, cobrimento)
        if pares:
            variacao[i] = pares
            # traspasse só 40φ, sem somar a distância entre as barras emendadas (P45: 335 + 50 = 385; Eng. Rodrigo,
            # 20/11/2026, D-424 item 2)
            dist.pop(i, None)
            reduz.pop(i, None)
        if (variacao_secao == VARIACAO_CHUMBADORES and max(_recuos(a, b)) > RECUO_ENGARRAFAMENTO_ESCRITORIO_CM + 1e-6
                and b.n_barras > len(pares)):
            # redução maior que 5 cm (P5 Lance 5 do escritório): as que cabem seguem, as outras morrem e as barras de
            # cima sem par nascem em chumbadores
            chumba[i] = b.n_barras - len(pares)
            reduz.pop(i, None)
            if not pares:
                dist.pop(i, None)

    for i in range(1, len(lances)):
        if _escritorio(lances[i - 1], lances[i]):
            if _engarrafa_escritorio(lances[i - 1], lances[i]) and i in reduz:
                continue                       # até 5 cm: engarrafa (abaixo); se não couber, volta para cá
            _aplicar_escritorio(i)
    # engarrafamento (U.13e3b): na seção que diminui com todas as faces recuando menos de 75 mm (no pior caso, o
    # recuo inteiro numa face), as barras de baixo dobram e a emenda fica no pé do lance de cima, sem a distância
    engarrafa = {}
    inclinacoes = {}
    retas = {}             # escritório: as de baixo dentro do estribo de cima, que não dobram (pares_na_variacao)
    for i in reduz:
        if _escritorio(lances[i - 1], lances[i]):
            if _engarrafa_escritorio(lances[i - 1], lances[i]):
                inclinacoes[i] = INCLINACAO_ENGARRAFAMENTO_ESCRITORIO      # «mantenha 1:5» (D-424)
        elif engarrafamento_inclinacao > 0.0:
            inclinacoes[i] = engarrafamento_inclinacao
    if inclinacoes:
        for i, e in reduz.items():
            if i not in inclinacoes:
                continue
            recuo = max(lances[i - 1].b - lances[i].b, lances[i - 1].h - lances[i].h) * 100.0
            if _escritorio(lances[i - 1], lances[i]):
                recuo = max(_recuos(lances[i - 1], lances[i]))   # escritório: o recuo de cada face (D-424)
            # a barra dobrada termina dentro do estribo de cima, ao lado da barra de cima ao longo da face, a
            # (φ1 + φ2)/2 entre eixos (U.13e3b2d, D-312, D-388)
            # bitola de canto (U.13e3d): as do canto oposto são as que andam A e B, então valem as dos cantos
            p1, p2 = lances[i - 1].bitola_dos_cantos_mm, lances[i].bitola_dos_cantos_mm
            encosto = (p1 + p2) / 20.0
            # barra de baixo mais grossa: o eixo dela fica (φ1 − φ2)/2 mais para dentro que o das de cima, para não
            # passar do estribo (revisão do U.13e3b2d)
            dentro = max(0.0, (p1 - p2) / 20.0)
            if recuo < RECUO_MAX_ENGARRAFAMENTO_CM - 1e-9:
                if lances[i].forma == "circular":
                    r = (lances[i].b / 2.0 - cobrimento - lances[i].estribo_mm / 1000.0
                         - lances[i].bitola_mm / 2000.0) * 100.0      # raio do círculo das barras de cima (cm)
                    # fim no raio r' = r − dentro, a enc da barra de cima; a de baixo a R = r + ΔD do centro, no
                    # mesmo raio da de cima: lei dos cossenos nos dois triângulos com vértice no centro
                    r1, r0 = r - dentro, r + e
                    cos_t = (r * r + r1 * r1 - encosto * encosto) / (2.0 * r * r1)
                    d = math.sqrt(r0 * r0 + r1 * r1 - 2.0 * r0 * r1 * cos_t)
                    comp = d
                elif _escritorio(lances[i - 1], lances[i]):
                    # modelo do escritório (P1 Lance 5, Eng. Rodrigo 20/11/2026): só a fiada da face que recua
                    # dobra, com o desvio do recuo da face (5 cm em 25 cm, trecho de 26); a disposição lado a lado no
                    # traspasse (e > 3 cm) é a do DET. A, detalhe típico da prancha (D-424)
                    rc = _recuos(lances[i - 1], lances[i])
                    d = comp = max(rc)
                    retas[i] = pares_na_variacao(lances[i - 1], lances[i], cobrimento)
                else:
                    a_, b_ = sorted((abs(lances[i - 1].b - lances[i].b) * 100.0,
                                     abs(lances[i - 1].h - lances[i].h) * 100.0), reverse=True)
                    d, comp = math.hypot(a_ + encosto, b_ + dentro), a_ + encosto
                engarrafa[i] = (d, math.ceil(d / inclinacoes[i] - 1e-6), comp)
    aco_ferro = {"CA-50": "50A", "CA-60": "60A"}
    trasp: dict = {}

    def t(phi, tracionadas):
        if (phi, tracionadas) not in trasp:
            if traspasse_escritorio and fck >= FCK_TRASPASSE_ESCRITORIO - 1e-9:
                trasp[phi, tracionadas] = traspasse_do_escritorio_cm(phi, n_phi)          # D-422
            else:
                if tracionadas and tirante is not None:          # fatia 7: α0t do critério (D-426)
                    trasp[phi, tracionadas] = traspasse_tracao_cm(fck, phi, aco, n_phi=n_phi, alfa_0t=tirante.alfa_0t)
                else:
                    f = traspasse_tracao_cm if tracionadas else traspasse_compressao_cm
                    trasp[phi, tracionadas] = f(fck, phi, aco, n_phi=n_phi)
        return trasp[phi, tracionadas]

    # emenda no pé de cada lance de cima: entre a barra do lance de baixo e a do lance; bitola = a maior das duas e
    # tracionada se qualquer dos dois lances tiver tração (CONSERVADOR)
    de_baixo = {}
    for i in range(1, len(lances)):
        a, b = lances[i - 1], lances[i]
        # bitola mista (U.13e3d): todas as barras com o traspasse e o adensamento da maior (CONSERVADOR, D-315)
        de_baixo[i] = (max(a.bitola_max_mm, b.bitola_max_mm), a.tracionadas or b.tracionadas)
    separado = embutimento_arranque is not None and not arranque_junto
    if separado:
        # arranque separado (U.13e3f): emenda no pé do primeiro lance com as barras dele (mesma bitola e tração)
        de_baixo[0] = (lances[0].bitola_max_mm, lances[0].tracionadas)
    for phi, _ in de_baixo.values():
        if phi > PHI_MAX_TRASPASSE:
            raise ArmacaoNaoCoberta(f"barra φ{phi:g} > 32 mm não se emenda por traspasse (9.5.2.1)")
    emendas, pendencias = [], []
    alterna: dict = {}          # FR.2b: emenda no pé do lance i → D (cm)
    for i, pares in sorted(variacao.items()):
        sem = lances[i].n_barras - len(pares)
        if sem and i not in chumba:
            # D-424: barra de cima sem barra de baixo para emendar (rotação ou aumento da seção); o modelo P45 não
            # mostra o caso: a ancoragem dela abaixo do nível (espera ou no elemento de apoio) não é verificada
            pendencias.append(f"{sem} barra(s) do lance {lances[i].nivel} sem barra do lance {lances[i - 1].nivel} "
                              "para emendar: ancoragem abaixo do nível não verificada (D-424)")
    brutas = []               # (tipo, bitola, C, quantidade, nível, medidas, espaçamento)

    def l0(i: int) -> int:
        """Traspasse da emenda no pé do lance i; na seção que muda, mais a distância entre as barras quando ela passa
        de 4φ (9.5.2.2 por analogia, CONSERVADOR, D-312 e D-313), de 5 em 5 cm."""
        phi, trac = de_baixo[i]
        v = t(phi, trac)
        if i in dist and dist[i] > 4.0 * phi / 10.0 + 1e-9:
            v = _para_cima(v + dist[i])
        return v

    def comprimento_longitudinal(i: int, dobra: bool = True) -> int:
        la = lances[i]
        ultimo = i == len(lances) - 1
        altura_cm = la.altura * 100.0 + (prolongamento_topo * 100.0 if ultimo and not fim_no_topo else 0.0)
        if ultimo and fim_no_topo:
            # D-309: morre no nível de cima menos o cobrimento, de cm inteiros para baixo; no tirante, mais a dobra
            return math.floor(altura_cm - cobrimento * 100.0 + 1e-6) + (descida(i) if i in reduz else 0) + gancho_topo \
                + (acrescimo_sapata_cm if i == 0 else 0)
        if i + 1 in engarrafa and dobra:  # o trecho inclinado é mais comprido que a altura que ele vence
            e, lv, _ = engarrafa[i + 1]
            altura_cm += math.hypot(lv, e) - lv
        if not ultimo and i + 1 in reduz:
            # para no topo a menos do cobrimento (7.4.7), arredondando para baixo para não comer o cobrimento
            return math.floor(altura_cm - cobrimento * 100.0 + 1e-6) + (descida(i) if i in reduz else 0) + \
                (acrescimo_sapata_cm if i == 0 else 0)
        # FR.2a (D-1063): o acréscimo da sapata nas barras do 1º lance
        return math.ceil(altura_cm + (descida(i) if i in reduz else 0.0) - 1e-6) + (0 if ultimo else l0(i + 1)) + \
            (acrescimo_sapata_cm if i == 0 else 0)

    def folga_topo(i: int) -> float:
        """Distância do fim das barras do lance i, que param a menos do cobrimento com o comprimento arredondado para
        baixo, até o nível do topo (cm; com a descida inteira, o fim fica em base + ⌊altura − c⌋)."""
        altura_cm = lances[i].altura * 100.0
        return altura_cm - math.floor(altura_cm - cobrimento * 100.0 + 1e-6)

    def descida(i: int) -> int:
        """Quanto as esperas do lance i descem abaixo do nível na seção que diminui: o traspasse inteiro abaixo do fim
        real das barras de baixo (cm inteiros, para cima)."""
        return math.ceil(l0(i) + folga_topo(i - 1) - 1e-6)

    def grupos_do_lance(i: int, phi: float, q: int) -> list[tuple]:
        """[(comprimento, quantidade, medidas, marca)] das `q` barras φ do lance i, a partir do nível da base: as que
        seguem, as que dobram, as da emenda alternada e as que morrem no topo do lance."""
        la, grupos = lances[i], []
        n_morre = barras_que_morrem(lances, i) if not (i + 1 in reduz or i + 1 in engarrafa) else 0
        if i + 1 in variacao:
            n_morre = la.n_barras - len(variacao[i + 1])
        elif i + 1 in chumba:
            n_morre = la.n_barras        # rotação ou chumbadores sem par nenhum: todas morrem
        # morrem no nível de cima menos o cobrimento (modelo do TQS, Eng. Rodrigo 19/11/2026; 7.4.7)
        # e, no 1º lance, o acréscimo da sapata (FR.2a, D-1063)
        c_morre = math.floor(la.altura * 100.0 - cobrimento * 100.0 + 1e-6) + (acrescimo_sapata_cm if i == 0 else 0)
        if i + 1 in engarrafa and i + 1 in retas and phi == la.bitola_mm:
            # escritório (P1 Lance 5): as de dentro seguem retas (○), as da face que recua dobram (◇), as que sobram
            # sem barra em cima morrem (●)
            n_reto = len(retas[i + 1])
            n_dobra = min(la.n_barras, lances[i + 1].n_barras) - n_reto
            n_morre = la.n_barras - n_reto - n_dobra
            e, lv, _ = engarrafa[i + 1]
            if n_reto:
                grupos.append((comprimento_longitudinal(i, dobra=False), n_reto, (), None))
            if n_dobra:
                grupos.append((comprimento_longitudinal(i), n_dobra, (lv, round(e, 1), l0(i + 1)), "engarrafa"))
            if n_morre:
                grupos.append((c_morre, n_morre, (), "morre"))
            return grupos
        if phi != la.bitola_mm:
            n_morre = 0
        q -= n_morre            # o lance de cima tem menos barras: só as que têm par em cima continuam
        if q > 0 and (i in alterna or i + 1 in alterna):
            # FR.2b (D-1160): o grupo alternado começa D(pé) acima do nível e termina D(topo) mais acima
            c_a = comprimento_longitudinal(i)
            q_b = q // 2
            grupos.append((c_a, q - q_b, (), None))
            grupos.append((c_a - alterna.get(i, 0) + alterna.get(i + 1, 0), q_b, (alterna.get(i, 0),), "alternada"))
        elif q > 0:
            grupos.append((comprimento_longitudinal(i), q, (), None))
        if n_morre:                     # logo depois das que continuam (N seguinte, como no modelo)
            grupos.append((c_morre, n_morre, (), "morre"))
        return grupos

    # o trecho inclinado tem que caber no lance de baixo, acima da emenda do pé dele; senão, esperas (D-312). De baixo
    # para cima: a emenda do pé do lance de baixo já é a final (no pé dele, se a dele foi engarrafada ou se não há
    # redução; com esperas, no lance de baixo dele, e não ocupa este)
    for i in sorted(engarrafa):
        pe = l0(i - 1) if i - 1 in de_baixo and i - 1 not in reduz else 0
        if engarrafa[i][1] + pe > lances[i - 1].altura * 100.0 - 1e-6:
            del engarrafa[i]
        else:
            del reduz[i], dist[i]
    for i in sorted(reduz):               # opções 2 e 3: o que não engarrafou segue a regra delas
        if _escritorio(lances[i - 1], lances[i]):
            _aplicar_escritorio(i)
    engarrafamentos = []
    if emenda_alternada is not None and tirante is None:
        pd_min, folga_min, taxa_max = emenda_alternada
        for i in range(1, len(lances)):
            a, b = lances[i - 1], lances[i]
            if (i in reduz or i in engarrafa or i in variacao or i in chumba or i in dist or a.mista or b.mista
                    or a.n_barras != b.n_barras or a.n_barras < 4 or b.forma not in ("retangular", "circular")
                    or a.forma != b.forma):
                continue
            phi = de_baixo[i][0]
            folga = folga_na_emenda(b, cobrimento, phi)
            area = lambda la: sum(q * math.pi * (f / 2000.0) ** 2 for f, q in la.barras_por_bitola)  # noqa: E731
            taxa = (area(a) + area(b)) / (b.b * b.h if b.forma == "retangular" else math.pi * b.b ** 2 / 4.0)
            if not (b.altura >= pd_min - 1e-9 or (folga is not None and folga < folga_min - 1e-9)
                    or taxa > taxa_max + 1e-12):
                continue
            lj = l0(i)
            d = lj + afastamento_emenda_alternada_cm(lj)
            if d + lj >= b.altura * 100.0 - 1e-6:
                pendencias.append(f"emenda alternada no pé do lance {b.nivel} não cabe no lance (ℓ0 = {lj} cm, "
                                  f"deslocamento {d} cm): todas as barras emendadas na mesma seção (D-1160)")
                continue
            alterna[i] = d

    curtas = 0
    if embutimento_arranque is not None and arranque_curto_cm > 0 and tirante is None and not lances[0].tracionadas \
            and arranque_curto_cm < embutimento_arranque * 100.0 - 1e-6:
        # FR.2c2 (D-1162): fundação alta, parte das barras entra só a entrada curta
        curtas = barras_curtas(lances[0])
        if curtas and not separado and 1 in alterna:
            pendencias.append("fundação com mais de 2 m: todas as barras do arranque vão até o fundo, porque a emenda "
                              "do 2º lance é alternada e o arranque sai junto com o 1º lance (D-1162)")
            curtas = 0
        elif curtas and not separado and len(grupos_do_lance(0, lances[0].bitola_mm, lances[0].n_barras)) > 1:
            pendencias.append("fundação com mais de 2 m: todas as barras do arranque vão até o fundo, porque parte das "
                              "barras do 1º lance morre ou dobra no topo dele e o arranque sai junto (D-1162)")
            curtas = 0
    if embutimento_arranque is not None:
        p0 = lances[0]
        resto_arr = l0(0) if separado else comprimento_longitudinal(0)
        c = gancho_arranque_cm + math.ceil(embutimento_arranque * 100.0 - 1e-6) + resto_arr
        for phi, q in p0.barras_por_bitola:
            if curtas and abs(phi - p0.bitola_mm) < 1e-9:
                # FR.2c2 (D-1162): as intermediárias alternadas entram só a entrada curta, retas (N logo depois do N1)
                brutas.append(("arranque", phi, c, q - curtas, p0.nivel, (), None))
                brutas.append(("arranque", phi, arranque_curto_cm + resto_arr, curtas, p0.nivel,
                               (int(arranque_curto_cm),), "curto"))
                continue
            if not separado:
                # junto (D-317): os mesmos grupos das barras do lance (as que seguem, dobram, morrem ou emendam mais
                # acima), cada um com o embutimento e o gancho no pé
                brutas += [("arranque", phi, c - resto_arr + cg, qg, p0.nivel, med, marca)
                           for cg, qg, med, marca in grupos_do_lance(0, phi, q)]
                continue
            brutas.append(("arranque", phi, c, q, p0.nivel, (), None))
    for i, la in enumerate(lances):
        ultimo = i == len(lances) - 1
        # FR.2a (D-1069): no fundo do reservatório a faixa de estribos termina no nível
        altura_cm = la.altura * 100.0 + (prolongamento_topo * 100.0 if ultimo and not fim_no_topo and not reservatorio
                                         else 0.0)
        larg, alt = la.b - 2.0 * cobrimento, la.h - 2.0 * cobrimento
        aco_t = la.aco_estribo or aco_estribo
        if la.forma == "circular":
            estribos = [(_comprimento_estribo_circular_cm(larg, la.estribo_mm, aco_ferro[aco_t]),
                         (round(larg * 100.0, 1),))]
        elif la.forma in ("L", "U", "T"):           # um estribo fechado por retângulo da seção composta (U.13e3e1, D-316)
            estribos = []
            for x0, y0, x1, y1 in la.caixas:
                w, z = x1 - x0 - 2.0 * cobrimento, y1 - y0 - 2.0 * cobrimento
                estribos.append((_comprimento_estribo_cm(w, z, la.estribo_mm, aco_ferro[aco_t]),
                                 (round(w * 100.0, 1), round(z * 100.0, 1))))
        elif estribo_parede == ESTRIBO_PAREDE_ABERTO and eh_parede_retangular(la) and la.arranjo is not None:
            # 2 estribos em U por camada (fatia 6): medidas (costas, perna), costas na face comprida
            costas, perna = max(larg, alt), min(larg, alt)
            estribos = [(_comprimento_estribo_aberto_cm(costas, perna, la.estribo_mm, aco_ferro[aco_t]),
                         (round(costas * 100.0, 1), round(perna * 100.0, 1)))]
            abertos.add(la.nivel)
        else:
            estribos = [(_comprimento_estribo_cm(larg, alt, la.estribo_mm, aco_ferro[aco_t]),
                         (round(larg * 100.0, 1), round(alt * 100.0, 1)))]
            # os estribos internos do editor (TQS V26, 28/11/2026): uma posição por medida, na mesma camada
            for extra in (la.estribos_extra if la.arranjo is not None else ()):
                w, z = medidas_estribo_extra(la, cobrimento, extra)
                estribos.append((_comprimento_estribo_cm(w, z, la.estribo_mm, aco_ferro[aco_t]),
                                 (round(w * 100.0, 1), round(z * 100.0, 1))))
        s_cm = la.s_estribo * 100.0
        # emendas neste lance: a do pé (seção igual) e a do topo (esperas do lance de cima, seção que diminui)
        aqui = [j for j in (i, i + 1) if j in de_baixo and ((j == i) != (j in reduz))]
        n_est, resto = 0, altura_cm
        for j in aqui:
            phi_e, trac_e = de_baixo[j]
            lj = l0(j)
            zona = lj + alterna.get(j, 0)          # FR.2b: a faixa da emenda cobre as duas emendas
            resto -= zona + (folga_topo(i) if j != i else 0.0)
            if resto <= 0.0:
                if so_tqs.ativo():             # T.7c: a partida só dá os lances; os estribos que valem são os do TQS
                    resto = 0.0
                    break
                raise ArmacaoNaoCoberta(f"traspasse de {lj} cm maior que o lance {la.nivel}")
            ramos = ramos_na_emenda(phi_e, la.estribo_mm, aco, aco_t)
            por_terco = math.ceil(ramos / (2 * RAMOS_POR_ESTRIBO) - 1e-9)    # estribos em cada terço extremo
            s_e = min(s_cm, lj / 3.0 / por_terco)
            n_emenda = math.ceil(zona / s_e - 1e-9) + 2                       # + 2 a 4φ além das extremidades
            n_est += n_emenda
            emendas.append(EmendaPilar(lances[j].nivel, phi_e, lj, trac_e, ramos, round(s_e, 1), n_emenda,
                                       j != i, descida(j) if j != i else 0.0, alterna.get(j, 0)))
        if estribos_traspasse == TRASPASSE_CONSTANTE and aqui:
            # faixa única no lance com o espaçamento do próprio lance, sem o adensamento do traspasse e sem os 2
            # estribos além das pontas: decisão do Eng. Rodrigo na D-356 (15/11/2026 13h42 Cuiabá); a 9.5.2.4 não é
            # conferida neste modo (quem quer a conferência usa «Mais estribos no traspasse»)
            n_est = math.ceil(altura_cm / s_cm - 1e-9)
            emendas[-len(aqui):] = [replace(e, s_emenda_cm=s_cm, estribos=0) for e in emendas[-len(aqui):]]
        else:
            n_est += math.ceil(resto / s_cm - 1e-9)
        if i + 1 in engarrafa:
            # estribos na dobra de baixo (ACI 318-19, 10.7.4): 1,5 × a componente horizontal da força As·fyd de todas
            # as barras, em cada direção (desvio Δb ou Δh no trecho inclinado), com 2 ramos por estribo
            e, lv, comp = engarrafa[i + 1]
            inclinado = math.hypot(lv, e)
            f_todas = sum(q * math.pi * (phi / 20.0) ** 2 for phi, q in la.barras_por_bitola) \
                * anc.FYK[aco] / anc.GAMA_S / 10.0                                         # kN, todas as barras
            if i + 1 in retas:          # escritório: só as da face que recua dobram e empurram o estribo
                f_todas *= 1.0 - len(retas[i + 1]) / la.n_barras
            a_t = math.pi * (la.estribo_mm / 20.0) ** 2
            f_est = 2.0 * a_t * min(anc.FYK[aco_t] / anc.GAMA_S, FYWD_MAX) / 10.0          # kN por estribo
            h_dir = FATOR_FORCA_DOBRA * f_todas * comp / inclinado     # comp: desvio na direção
            n_nec = math.ceil(h_dir / f_est - 1e-9)
            extra = max(0, n_nec - math.floor(2.0 * FAIXA_DOBRA_CM / s_cm + 1e-9))
            if i + 1 in retas:
                # escritório: o desvio fica dentro da região da viga, que absorve o empuxo da dobra (Eng. Rodrigo,
                # 20/11/2026; D-424): sem estribos a mais no pilar
                extra = 0
            n_est += extra
            # camadas na faixa do trecho inclinado (de cima para baixo, a cada s, mais as a mais da dobra, CONSERVADOR):
            # ⌊Lv/s⌋ + 1 + extra, sem contar com o afastamento da camada de cima até o topo
            na_rampa = math.floor(lv / s_cm + 1e-9) + 1 + extra
            engarrafamentos.append(Engarrafamento(lances[i + 1].nivel, round(e, 2), lv, extra, na_rampa))
        n_fund = 0
        if i == 0 and embutimento_arranque is not None and estribos_fundacao:
            # D-420: estribos do lance ao longo do arranque dentro da fundação, no espaçamento do lance (modelo P26)
            n_fund = estribos_na_fundacao(embutimento_arranque, s_cm)
        por_camada = 2 if la.nivel in abertos else 1
        for ce, medidas in estribos:
            brutas.append(("estribo", la.estribo_mm, ce, por_camada * (n_est + n_fund), la.nivel, medidas,
                           round(s_cm, 1)))
        if la.forma == "circular":
            pass                                  # sem grampos no estribo circular (D-314)
        elif la.forma in ("L", "U", "T"):
            camada = grampos_por_caixa(la, cobrimento)
            for m in sorted(set(camada)):
                brutas.append(("grampo", la.estribo_mm, _comprimento_grampo_cm(m, la.estribo_mm, aco_ferro[aco_t]),
                               camada.count(m) * n_est, la.nivel, (round(m * 100.0, 1),), round(s_cm, 1)))
        elif la.arranjo is None and la.n_barras > 4:
            pendencias.append(f"grampos do lance {la.nivel} não verificados (18.2.4): arranjo das barras não informado")
        elif la.arranjo is not None:
            camada = (grampos_em_toda_barra(la, cobrimento) if grampos == GRAMPO_TODAS
                      else grampos_por_camada(la, cobrimento))
            for m in sorted(set(camada)):
                n_g = camada.count(m)
                brutas.append(("grampo", la.estribo_mm, _comprimento_grampo_cm(m, la.estribo_mm, aco_ferro[aco_t]),
                               n_g * n_est, la.nivel, (round(m * 100.0, 1),), round(s_cm, 1)))
    for i, la in enumerate(lances):
        # com o arranque junto, as barras do primeiro lance são o próprio arranque (acima)
        proprias = i > 0 or embutimento_arranque is None or separado
        for phi, q in la.barras_por_bitola if proprias else ():
            brutas += [("longitudinal", phi, cg, qg, la.nivel, med, marca)
                       for cg, qg, med, marca in grupos_do_lance(i, phi, q)]
        if i + 1 in chumba:
            # chumbadores (fatia 5; PE44 e P5 do escritório, Eng. Rodrigo 20/11/2026): um por barra de cima sem par,
            # da bitola dela, 40φ abaixo do nível (arredondado de 5 em 5 cm, regra do escritório, D-424) e subindo o
            # traspasse da emenda com a barra de cima (P5: φ25 com 100 abaixo e 100 acima, C=200)
            cima = lances[i + 1]
            phi_c = cima.bitola_max_mm
            abaixo = _para_cima(40.0 * phi_c / 10.0)   # 40φ, de 5 em 5 cm (Eng. Rodrigo, 20/11/2026, D-424)
            acima = l0(i + 1)
            brutas.append(("chumbador", phi_c, abaixo + acima, chumba[i + 1], la.nivel, (abaixo, acima), None))
    topo = lances[-1]
    lb_nec_cm = anc.lb_nec(fck, topo.bitola_max_mm, 1.0, 1.0, aco, True) / 10.0
    if reservatorio and topo_reservatorio_cm < lb_nec_cm - 1e-6:
        pendencias.append(f"ancoragem do último lance ({topo.nivel}) nas paredes do reservatório não verificada: "
                          f"{topo_reservatorio_cm} cm acima do nível < ℓb,nec = {lb_nec_cm:.0f} cm (9.4.2.5; D-1069)")
    elif not reservatorio and not fim_no_topo and prolongamento_topo * 100.0 < lb_nec_cm - 1e-6:
        pendencias.append(f"ancoragem do último lance ({topo.nivel}) no topo não verificada: prolongamento de "
                          f"{prolongamento_topo * 100.0:.0f} cm < ℓb,nec = {lb_nec_cm:.0f} cm (9.4.2.5; D-309)")
    posicoes: list[PosicaoPilar] = []
    for tipo, phi, c, q, nivel, med, s in brutas:
        morre, dobra, alt, curto = s == "morre", s == "engarrafa", s == "alternada", s == "curto"
        if morre or dobra or alt or curto:
            s = None
        aberto = tipo == "estribo" and nivel in abertos
        todas = tipo == "grampo" and grampos == GRAMPO_TODAS
        igual = next((p for p in posicoes if (p.tipo, p.bitola_mm, p.comprimento_cm, p.medidas_cm, p.espacamento_cm,
                                              p.morre, p.engarrafa, p.aberto, p.em_toda_barra, p.alternada, p.curto)
                      == (tipo, phi, c, med, s, morre, dobra, aberto, todas, alt, curto)), None)
        if igual is not None:
            igual.quantidade += q
            if nivel in igual.lances:          # dois retângulos iguais no mesmo lance (abas da U, U.13e3e2)
                igual.quantidades[igual.lances.index(nivel)] += q
            else:
                igual.lances.append(nivel)
                igual.quantidades.append(q)
            continue
        posicoes.append(PosicaoPilar(len(posicoes) + 1, tipo, phi, c, q, [nivel], med, s, [q], morre, dobra, aberto,
                                     todas, alt, curto))
    n_fund = 0
    if embutimento_arranque is not None and estribos_fundacao:
        n_fund = estribos_na_fundacao(embutimento_arranque, lances[0].s_estribo * 100.0)
    if tirante is not None and tirante.embutimento_pe is None:
        pendencias.append("tirante sem viga sustentada embaixo: as barras começam no nível da base, sem a dobra no "
                          "fundo da viga (ancoragem do pé não verificada; D-426)")
    return ArmacaoPilar(tuple(posicoes), dict(trasp), tuple(emendas), tuple(pendencias), embutimento_arranque,
                        gancho_arranque_cm if embutimento_arranque is not None else 0, tuple(engarrafamentos),
                        n_fund, gancho_topo, tirante is not None,
                        acrescimo_sapata_cm=int(acrescimo_sapata_cm), topo_reservatorio_cm=int(topo_reservatorio_cm),
                        arranque_curto_cm=int(arranque_curto_cm) if curtas else 0)
