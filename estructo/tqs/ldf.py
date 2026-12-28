"""K.7a: leitura do LDF do TQS (arquivo textual de descrição da planta de fôrmas, gravado pelo Modelador Estrutural
em cada pasta de planta). Sem Qt. Serve para montar no Estructo o edifício de validação (Mod-Padrão do TQS, pedido
do Eng. Rodrigo em 12/11/2026) com a geometria exata do TQS.

Formato lido nos LDF do Mod-Padrão (TQS V22), hipóteses na D-98:
- `$` abre comentário até o fim da linha (fora de aspas); o cabeçalho (pasta, edifício, licenciado) é todo comentário
  e nunca é guardado. Linha terminada em ` -` continua na de baixo. `DEFINE` e `PROJETO` são ignorados.
- Seções `GEOMETRIA`, `DIMENSOES` e `CARGAS CASO n`, cada uma até `FIM`; as demais (`CAD/VIGAS`, `CAD/LAJES`,
  `GRELHA`) e os blocos `BLOCO ... FBL` são pulados.
- GEOMETRIA: nó `n x, y` (cm); viga `nome ['título'] EIXO` e a sequência de nós, cada um com o sufixo do apoio
  (`P<pilar>`, `RV<n>` recebe a viga V<n>, `AV<n>` apoia na viga V<n>, `N` sem apoio); pilar `nome ['título'] nó`
  e a situação (`CON` continua, `MOR` morre, `NAS AP<apoio>` nasce, `FUNDACAO`); laje `nome ['título'] [opções]
  AREA a [INC e 7 números]` e os vértices (nó, `P<pilar>` vértice sobre o pilar, `LIV` bordo livre a partir dele, `DFS d`) até `ANG a`;
  `CAPITEL` (polígono) e `VNERV` (vazio da nervurada: centro, ângulo, ESX, ESY).
- DIMENSOES: viga `S<i> b/h [DFS d]` por trecho (DFS: desnível do topo do trecho, cm, positivo para baixo; T.4a) e
  `TOR`/`FLE` (divisores da inércia à torção e à flexão, D-1252); pilar `R b/h [ANG a] BASE u,v` (b ao longo do eixo local u; BASE = posição do nó
  medida do canto inferior esquerdo da seção, nos eixos do pilar; ângulo
  anti-horário em graus) ou `G` com o polígono e o BASE (o próprio nó) em coordenadas da planta; `HFUN`, `DFS`; laje `espessura [DFS d]
  [BALANCO]` ou `NERV CAPA HN ENCH LNX DNX LSX LNY DNY LSY` (nervura embaixo, vazio, nervura em cima; intereixo =
  vazio + média das nervuras, como o FABNER na D-96).
- CARGAS: `DIS q` (distribuída na viga, tf/m), `DIP n1 n2 q` (linear entre dois nós, tf/m), `ADI q` (por área na
  laje, tf/m²).
Comprimentos em cm no arquivo, guardados em m; cargas convertidas para kN pelo fator do caso (D-17).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

from estructo.modelo import perfis_metalicos as pf
from estructo.tqs import perfis_ldf, texto_de_bytes, validar_fator

CM = 0.01
PERFIL_SEM_CATALOGO = "W 310 × 38,7"      # MET.21d: no lugar do perfil de viga que o catálogo não tem, sempre com aviso
NUMERO = r"[-+]?\d+(?:\.\d+)?"   # no LDF a vírgula separa coordenadas: decimal só com ponto
_PAR = re.compile(rf"({NUMERO})\s*,\s*({NUMERO})")
_NO = re.compile(rf"^(\d+)\s+({NUMERO})\s*,\s*({NUMERO})$")
_TOKEN = re.compile(r"'[^']*'|\S+")
# código de vinculação do nó da viga no LDF: AR flexão, AZ flexão lateral, AX torção, FX translação; E/D (AT.2)
_COD_VINC = r"(?:A[RZX]|FX)[ED]"
_APOIO_VIGA = re.compile(r"(\d+)\s*(RV\S+|AV\S+|CV\S+|RP\S+|PF|P\S+|N|B)(?=\s|$)"
                         # T.4g: «B» = ponta livre do balanço no LDF da V26 (EST-ENC-T: «10B … 11 B»), lido como «N»
                         # T.1b: «PF b0 b1 b h ang» pilar fictício (5 números) e «DFS x» por nó (viga do patamar)
                         rf"((?:\s+{NUMERO}){{5}}(?=\s|$))?(?:\s+DFS\s+({NUMERO})(?=\s|$))?"
                         # VI.10d3b (OBRA-4, D-1264): «ARE ENG 0.50» / «ARD ENG 0.50» depois do apoio: vinculação da
                         # viga à esquerda/direita do nó (engaste parcial 0,50 no TQS); lida e guardada, não modelada.
                         # TR.3 (D-1430, OBRA-11 V901 e OBRA-13 V102): também «AZE»/«AZD» e vários grupos no mesmo nó
                         # («ARE ENG 0.90 AZE ENG 0.90», «ARE … AZE … ARD … AZD …»)
                         # AT.2 (rodadas EST-ART-… no TQS V26, «Articulação em trecho»): também «AXE»/«AXD» (torção) e
                         # «FXE»/«FXD» (translação = força normal), e o código sem «ENG f» (= articulado, fator 0):
                         # «1P1 ARD AZD ENG 1.00 AXD ENG 1.00 2P2», «… FXE 3P3»
                         rf"((?:\s+{_COD_VINC}(?:\s+(?!{_COD_VINC}(?:\s|$))[A-Z]{{3}}(?:\s+{NUMERO})?)?(?=\s|$))*)")
_VINCULO = re.compile(rf"({_COD_VINC})(?:\s+(?!{_COD_VINC}(?:\s|$))([A-Z]{{3}})(?:\s+({NUMERO}))?)?(?=\s|$)")
_INTEIRO = re.compile(r"^\d+$")
_NUM = re.compile(rf"^{NUMERO}$")


@dataclass(frozen=True)
class ApoioViga:
    no: int
    tipo: str          # "P", "RV", "AV", "N"; T.1: "CV" cruza a viga sem apoio, "RP" recebe o pilar que nasce nela;
    #                    T.1b: "PF" apoio em pilar fictício do TQS
    ref: str           # pilar ("P1") ou viga ("V7"); "" sem apoio
    dfs: float | None = None                 # m, T.1b: desnível do topo da viga no nó (positivo para baixo)
    ficticio: tuple[float, ...] = ()         # T.1b: os 5 números do PF (cm, como no LDF)
    # VI.10d3b (D-1264): vinculação do TQS no nó, («ARE»|«ARD», «ENG»|…, fator ou None); vazio = a do critério.
    # TR.3 (D-1430): o primeiro grupo; `vinculos` guarda todos («ARE», «AZE», «ARD», «AZD»), na ordem do LDF
    vinculo: tuple = ()
    vinculos: tuple = ()


@dataclass
class VigaLDF:
    nome: str
    titulo: str
    nos: list[ApoioViga]
    secoes: list[tuple[float, float]] = field(default_factory=list)    # m, (b, h) por trecho
    torcao: float | None = None                                         # «TOR»: divisor da inércia à torção
    flexao: float | None = None                                         # PB.8b: «FLE», divisor da inércia à flexão
    dfs_secoes: list[float | None] = field(default_factory=list)       # m, T.4a: «DFS d» depois de cada seção
    exc_secoes: list[float] = field(default_factory=list)              # m, T.10f: «EXC e» do trecho (+ à direita)
    # D-1622: inércia própria do trecho, «INE a b c d e [INF f] [CPT]» depois do «S<i> b/h» (dict de `inercia_trecho`;
    # None = a inércia geral da viga)
    inercia_secoes: list[dict | None] = field(default_factory=list)
    extras: str = ""
    ficticia: bool = False                                              # T.1b: «FIC» no eixo
    # D-1671 (OBRA-4, vigas VR da rampa): «PSUP» antes dos apoios e «PLA a b» no fim do eixo, da definição da viga
    # inclinada no Modelador (hipótese: posição do eixo de definição e plano); guardados como texto, não usados: a
    # inclinação vem do DFS de cada nó (T.1b). Vazio na viga comum
    inclinada: str = ""
    # MET.21d (D-3079): nome do perfil no catálogo do Estructo («SEC») e o material como o TQS o escreve («MAT»); "" = concreto
    perfil: str = ""
    material: str = ""
    perfil_tqs: str = ""                                                # o nome no TQS quando o catálogo não o tem


@dataclass
class PilarLDF:
    nome: str
    titulo: str
    no: int
    situacao: str                  # CON, MOR, NAS ...
    apoio: str = ""                # pilar ou bloco em que nasce
    fundacao: bool = False
    forma: str = ""                # "R" retangular, "C" circular (b = h = diâmetro), "G" poligonal
    b: float = 0.0                 # m
    h: float = 0.0                 # m
    angulo: float = 0.0            # graus
    base: tuple[float, float] = (0.0, 0.0)    # m; R: nó medido do canto da seção; G: o nó em coordenadas da planta
    poligono: list[tuple[float, float]] = field(default_factory=list)   # m, coordenadas da planta (forma G)
    altura_fundacao: float | None = None
    dfs: float | None = None
    extras: str = ""
    # D-1553: «DSC 1» nas dimensões (`shearWallDiscretization` da API, «inércia à torção laminar») e as faixas que o TQS
    # gravou em «LAMINAS <pilar> <n>», um retângulo fechado por faixa (m, o referencial do LDF: só a forma importa)
    laminas: list[list[tuple[float, float]]] = field(default_factory=list)
    # MET.21d (D-3079): como na viga; com o perfil reconhecido, a forma vira «R» com a caixa do perfil no lugar do contorno
    perfil: str = ""
    material: str = ""


@dataclass(frozen=True)
class VerticeLaje:
    no: int
    pilar: str = ""
    livre: bool = False
    dfs: float | None = None
    # T.10f (OBRA-2, 03-ÁTICO: «8 ENG 17 ENG 2 1»): borda engastada imposta no TQS, no lado que começa no vértice
    engaste: bool = False
    # D-1670 (OBRA-4, L603 do ROOFTOP «8 APO 9 20»): apoio articulado imposto à borda no Modelador («L1/L2 Vincular»);
    # na grelha as barras da laje que chegam à borda são articuladas nela, como nos .GRE do V26 (D-3170)
    articulado: bool = False


@dataclass(frozen=True)
class NervuraLDF:
    capa: float
    altura: float                  # HN, nervura abaixo da capa
    enchimento: float
    x: tuple[float, float, float]  # m: nervura embaixo, vazio, nervura em cima
    y: tuple[float, float, float]
    # T.1b (D-792): `TRELICADA '<catálogo>' '<bloco>' …` depois do NERV = laje treliçada do TQS (os números que seguem
    # os nomes ainda sem significado conhecido, não lidos)
    trelicada: tuple[str, str] | None = None
    # PB.8d (D-1255): os números da linha TRELICADA depois dos nomes («1 0.0 3 13 3 0», «3 10.0 …» nas obras reais),
    # devolvidos ao TQS como estavam (hipótese do montar: nervura transversal a cada n, largura dela, capa inferior,
    # vigota b × h, minipainel)
    trelicada_numeros: tuple[float, ...] = ()
    # VI.11z26 (D-2355): «INER a b V» da NERV, o 3º número = volume de um vazio (cm³) da tabela FABNER.DAT (Atex 610
    # N125 H25 C5: 50000, o último campo da tabela); aqui em m³, 0 sem o INER
    volume_vazio: float = 0.0
    # D-3894: os dois primeiros números do INER, a inércia da nervura com a capa pelas medidas X e Y (cm⁴ no LDF; aqui em m⁴)
    inercias: tuple[float, float] = (0.0, 0.0)

    def intereixo(self, direcao: str) -> float:
        inf, vazio, sup = self.x if direcao == "x" else self.y
        return vazio + (inf + sup) / 2


@dataclass
class LajeLDF:
    nome: str
    titulo: str
    opcoes: list[str]
    area: float                    # m²
    vertices: list[VerticeLaje]
    angulo: float = 0.0
    espessura: float = 0.0         # m (capa + nervura na nervurada)
    dfs: float = 0.0
    balanco: bool = False
    nervura: NervuraLDF | None = None
    extras: str = ""
    base_elastica: tuple[float, float, float] | None = None    # BE.1 (D-2090): «BEL k,kx,ky», kN/m por nó da malha

    @property
    def grelha(self) -> bool:
        return "GRE" in self.opcoes

    @property
    def patamar(self) -> bool:
        """D-4172: o patamar de escada, que o TQS não trata como laje em balanço."""
        return "PATAMAR" in self.opcoes

    @property
    def escada(self) -> bool:
        return "LANCE" in self.opcoes or "INC" in self.opcoes

    @property
    def degraus(self) -> tuple[float, float, int] | None:
        """Lance de escada: (piso m, espelho m, número de espelhos) dos três números depois de `LANCE` (no Mod-Padrão,
        `LANCE 25.00 17.50 8`, cm). Leitura por hipótese (K.9a3, D-112): 8 × 17,5 cm = 1,40 m bate com os nós do
        pórtico do TQS no patamar; None se os números faltam."""
        if "LANCE" not in self.opcoes:
            return None
        k = self.opcoes.index("LANCE")
        try:
            piso, espelho, n = self.opcoes[k + 1:k + 4]
            return float(piso) * CM, float(espelho) * CM, int(n)
        except ValueError:
            return None


@dataclass(frozen=True)
class CargaLDF:
    caso: int
    elemento: str
    tipo: str                      # DIS, DIP, ADI; T.1: CON (concentrada na viga), ARE (região da laje), PIL (no pilar)
    valor: float                   # kN/m, kN/m² ou kN (CON, PIL)
    nos: tuple[int, ...] | None = None                       # DIP: dois nós; CON: um
    regiao: tuple[tuple[float, float], ...] | None = None    # ARE: polígono (m)
    # PB.7b (rodada EST-PB7B, D-1176): FX, FY, MX, MY da concentrada (kN e kN·m), além do valor (FZ). No LDF do TQS V26
    # a CON vem como `L1 CON 23 1.00 FOR 0.20; 0.30; 0.50; 0.40;` e a do pilar como `P15 0.00 FX 0.00 FY 4.22 MX 0.00
    # MY 0.00` (tf, tf·m)
    horizontais: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


# T.1 (D-521): valor da carga como expressão do TQS: números, `*`, `/`, `+`, `-`, parênteses e nomes da tabela de
# cargas do edifício (TABCAR.DAT) entre aspas, seguidos ou não de PERM (só a parcela permanente) ou ACID (só a
# acidental); sem sufixo = permanente + acidental. Ex.: `'TJVAZ15' PERM * 3.00 * 0.30+'TJVAZ15' PERM * 3.00 * 0.04`.
_EXPR = re.compile(r"\s*(?:('[^']*')(?:\s+(PERM|ACID)\b)?|(\d*\.?\d+(?:[eE][-+]?\d+)?)|([-+*/()]))")


def valor_expressao(texto: str, tabela: dict[str, tuple[float, float]] | None = None) -> float:
    """Valor (na unidade do TQS, tf…) da expressão de carga; erro se ilegível ou com nome fora da tabela."""
    itens, pos, texto = [], 0, texto.strip()
    while pos < len(texto):
        m = _EXPR.match(texto, pos)
        if not m or m.end() == pos:
            raise ValueError(f"expressão de carga ilegível: {texto!r}")
        pos = m.end()
        if m.group(1):
            nome = m.group(1).strip("'").strip()
            if tabela is None or nome not in tabela:
                raise ValueError(f"carga '{nome}' fora da tabela de cargas do edifício")
            perm, acid = tabela[nome]
            itens.append({"PERM": perm, "ACID": acid}.get(m.group(2), perm + acid))
        elif m.group(3):
            itens.append(float(m.group(3)))
        else:
            itens.append(m.group(4))
    k = 0

    def fator():
        nonlocal k
        if k >= len(itens):
            raise ValueError(f"expressão de carga incompleta: {texto!r}")
        x = itens[k]
        k += 1
        if x == "-":
            return -fator()
        if x == "+":
            return fator()
        if x == "(":
            v = soma()
            if k >= len(itens) or itens[k] != ")":
                raise ValueError(f"parêntese sem fechar: {texto!r}")
            k += 1
            return v
        if isinstance(x, str):
            raise ValueError(f"expressão de carga ilegível: {texto!r}")
        return x

    def produto():
        nonlocal k
        v = fator()
        while k < len(itens) and itens[k] in ("*", "/"):
            op = itens[k]
            k += 1
            w = fator()
            v = v * w if op == "*" else v / w
        return v

    def soma():
        nonlocal k
        v = produto()
        while k < len(itens) and itens[k] in ("+", "-"):
            op = itens[k]
            k += 1
            w = produto()
            v = v + w if op == "+" else v - w
        return v

    v = soma()
    if k != len(itens):
        raise ValueError(f"expressão de carga ilegível: {texto!r}")
    return v


def chave_vazio(centro) -> str:
    """PB.8e (D-1256): chave do vazio (VNERV) pelo centro em m, em cm com 1 casa (o LDF grava 6 casas; as fôrmas ficam a
    dezenas de cm umas das outras), para achar na ida o ângulo lido do TQS."""
    return f"{float(centro[0]) / CM:.1f};{float(centro[1]) / CM:.1f}"


@dataclass(frozen=True)
class VazioNervura:
    centro: tuple[float, float]
    angulo: float
    dx: float
    dy: float


@dataclass(frozen=True)
class EmpuxoLDF:
    """PB.7 (D-1175): carga de empuxo do Modelador, lida na rodada EST-PB7:
    `EMPUXO x1,y1; x2,y2 PLTOPO 'planta' p_topo PLBASE 'planta' p_base` (cm e tf/m²), no caso EMPU; no arquivo vem
    em duas linhas, com o ` -` de continuação antes do PLTOPO."""
    caso: int
    pontos: tuple[tuple[float, float], tuple[float, float]]   # m
    topo: str
    base: str
    valor_topo: float                                        # kN/m²
    valor_base: float                                        # kN/m²


@dataclass
class PlantaLDF:
    nos: dict[int, tuple[float, float]] = field(default_factory=dict)
    vigas: list[VigaLDF] = field(default_factory=list)
    pilares: list[PilarLDF] = field(default_factory=list)
    lajes: list[LajeLDF] = field(default_factory=list)
    cargas: list[CargaLDF] = field(default_factory=list)
    empuxos: list[EmpuxoLDF] = field(default_factory=list)
    capiteis: list[list[tuple[float, float]]] = field(default_factory=list)
    # VI.11e (D-2460): «CAPITEL HC 26.0; x,y; ...», altura do capitel (m, total) na ordem de `capiteis`; None sem HC
    capiteis_h: list[float | None] = field(default_factory=list)
    # PB.5: «BURACO x,y; ...; NVD n», furo de laje (abertura) do Modelador, polígono fechado (o 1º ponto repetido)
    buracos: list[list[tuple[float, float]]] = field(default_factory=list)
    buracos_pelos_nos: list[bool] = field(default_factory=list)       # D-2934: um por buraco; True = «buraco fictício» (nós)
    vazios_nervura: list[VazioNervura] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    def contorno_pilar(self, pilar: PilarLDF) -> list[tuple[float, float]]:
        """Contorno da seção em planta (m), anti-horário a partir do canto inferior esquerdo nos eixos do pilar."""
        if pilar.forma == "G":
            return list(pilar.poligono)
        x0, y0 = self.nos[pilar.no]
        c, s = math.cos(math.radians(pilar.angulo)), math.sin(math.radians(pilar.angulo))

        def ponto(u, v):
            du, dv = u - pilar.base[0], v - pilar.base[1]
            return (x0 + c * du - s * dv, y0 + s * du + c * dv)

        if pilar.forma == "C":
            r = pilar.b / 2
            return [ponto(r * math.cos(2 * math.pi * k / 32), r * math.sin(2 * math.pi * k / 32))
                    for k in range(32)]
        return [ponto(0, 0), ponto(pilar.b, 0), ponto(pilar.b, pilar.h), ponto(0, pilar.h)]

    def contorno_laje(self, laje: LajeLDF) -> list[tuple[float, float]]:
        return [self.nos[v.no] for v in laje.vertices]


def inercia_trecho(texto: str) -> dict | None:
    """D-1622: «INE a b c d e [INF f] [CPT]» do trecho de viga (rodada EST-D1621-INE no TQS V26.8.42, 10/12/2026, pela
    `Beam.GetSegmentBeamInertia(ino)` do tqs-3.0.23): a = mesa colaborante máxima (cm, `maxEffectiveFlange`), b = divisor
    à torção (`torsionalMomentDivider`), c = divisor à flexão (`inertiaMomentDivider`, 0 = o dos critérios), d = mesa
    colaborante 1 sim / 2 não (`effectiveFlange`), e = divisor à torção 1 próprio / 2 dos critérios
    (`torsionalMomentMode`); «INF f» = mesa fixa (cm, `fixedEffectiveFlange`, só se ≠ 0); «CPT» = adaptação plástica à
    torção. Trecho com a inércia geral não escreve nada (None). Os números ficam em cm, como no TQS."""
    m = re.search(rf"(?<!\S)INE((?:\s+{NUMERO}){{5}})(?:\s+INF\s+({NUMERO}))?(\s+CPT(?!\S))?", texto)
    if not m:
        return None
    a, b, c, d, e = (float(x) for x in m.group(1).split())
    return {"mesa": int(d) == 1, "mesa_max": a, "mesa_fixa": float(m.group(2) or 0.0),
            "torcao_propria": int(e) == 1, "divisor_torcao": b, "divisor_flexao": c, "cpt": bool(m.group(3))}


def _sem_comentario(linha: str) -> str:
    dentro = False
    for i, ch in enumerate(linha):
        if ch == "'":
            dentro = not dentro
        elif ch == "$" and not dentro:
            return linha[:i]
    return linha


def _linhas_logicas(texto: str):
    """(número da primeira linha, texto) com as continuações ` -` juntadas e os comentários tirados."""
    atual, inicio = "", 0
    for n, bruta in enumerate(texto.split("\n"), start=1):
        linha = _sem_comentario(bruta).rstrip()
        if not atual:
            inicio = n
        if linha.endswith(" -") or linha == "-":
            atual += linha[:-1] + " "
            continue
        atual += linha
        if atual.strip():
            yield inicio, atual.strip()
        atual = ""
    if atual.strip():
        yield inicio, atual.strip()


def _nome_e_titulo(tokens):
    nome, resto = tokens[0], tokens[1:]
    if resto and resto[0].startswith("'"):
        return nome, resto[0].strip("'"), resto[1:]
    return nome, "", resto


def _num(n, texto):
    if not _NUM.match(texto):
        raise ValueError(f"linha {n}: número inválido {texto!r}")
    return float(texto)


def _palavra(n, texto, chave):
    # T.10l: o TQS V26 cola o número na chave quando ele ocupa o campo inteiro («ESX100.0000»)
    m = re.search(rf"(?<!\S){chave}\s*({NUMERO})", texto)
    return float(m.group(1)) if m else None


def _pares(texto):
    return [(float(a) * CM, float(b) * CM) for a, b in _PAR.findall(texto)]


class _Leitor:
    def __init__(self, fator, tabela=None):
        self.fator = fator
        self.tabela = tabela
        self.p = PlantaLDF()
        self.por_nome = {}
        self._ultimo_pilar = None
        self._laminas_faltam = 0

    def no(self, n, numero):
        if numero not in self.p.nos:
            raise ValueError(f"linha {n}: nó {numero} não definido")
        return numero

    # --- GEOMETRIA ---
    def geometria(self, n, linha):
        m = _NO.match(linha)
        if m:
            self.p.nos[int(m.group(1))] = (float(m.group(2)) * CM, float(m.group(3)) * CM)
            return
        tokens = _TOKEN.findall(linha)
        # T.10l (VI.10, OBRA-1): o TQS V26 cola a 1ª coordenada negativa no comando («VNERV-4833.941555, -249.569982»);
        # antes o comando não era reconhecido e, no VNERV, a treliçada ficava sem blocos e pesava como maciça (D-57)
        colado = re.fullmatch(r"(CAPITEL|BURACO|VNERV)[-+\d.,;]*", tokens[0])
        if colado:
            tokens[0] = colado.group(1)
        if tokens[0] == "CAPITEL":
            self.p.capiteis.append(_pares(linha))
            hc = re.search(r"\bHC\s+([-+\d.]+)", linha)
            self.p.capiteis_h.append(float(hc.group(1)) * CM if hc else None)
            return
        if tokens[0] == "BURACO":
            pts = _pares(linha.split("NVD")[0])   # T.10f: o «NVD n» não é vértice
            pelos_nos = not pts
            if not pts:
                # D-2051 (OBRA-7, «Buracos ficticios - laje dentro de laje»: «BURACO 5; 54; 55; 6; 5; NVD -1»): o
                # buraco pelos números dos nós da geometria, não por coordenadas. Era descartado (leitura tolerante) e a
                # laje cobria o poço do núcleo do P13
                nums = re.findall(r"(?<![\d.])(\d+)\s*;", linha.split("NVD")[0])
                if nums and all(int(k) in self.p.nos for k in nums):
                    pts = [self.p.nos[int(k)] for k in nums]
            if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-9:
                pts = pts[:-1]
            if len(pts) < 3:
                raise ValueError(f"linha {n}: BURACO com menos de 3 vértices")
            self.p.buracos.append(pts)
            self.p.buracos_pelos_nos.append(pelos_nos)
            return
        if tokens[0] == "VNERV":
            (centro,) = _pares(linha)[:1] or [None]
            if centro is None:
                raise ValueError(f"linha {n}: VNERV sem centro")
            self.p.vazios_nervura.append(VazioNervura(centro, _palavra(n, linha, "ANG") or 0.0,
                                                      (_palavra(n, linha, "ESX") or 0.0) * CM,
                                                      (_palavra(n, linha, "ESY") or 0.0) * CM))
            return
        nome, titulo, resto = _nome_e_titulo(tokens)
        if not resto:
            raise ValueError(f"linha {n}: elemento {nome} sem descrição")
        if resto[0] == "EIXO":
            self.viga(n, nome, titulo, linha.split("EIXO", 1)[1])
        elif _INTEIRO.match(resto[0]):
            self.pilar(n, nome, titulo, resto)
        elif "AREA" in resto:
            self.laje(n, nome, titulo, resto)
        else:
            self.p.avisos.append(f"linha {n}: {nome}: comando não lido ({' '.join(resto[:3])})")

    def viga(self, n, nome, titulo, texto):
        apoios = []
        # T.1b: «FIC a b» no começo do eixo (viga do patamar da OBRA-5, V904); os dois números não são lidos
        fic = re.match(rf"\s*FIC((?:\s+{NUMERO}){{2}})(?=\s)", texto)
        if fic:
            texto = texto[fic.end():]
        inclinada = []
        pos = re.match(r"\s*(P[A-Z]{3})(?=\s)", texto)      # D-1671: «PSUP» antes do primeiro apoio
        if pos:
            inclinada.append(pos.group(1))
            texto = texto[pos.end():]
        pla = re.search(r"\s+PLA\s+(\d+)\s+(\d+)\s*$", texto)  # D-1671: «PLA a b» no fim
        if pla:
            inclinada += [pla.group(1), pla.group(2)]
            texto = texto[:pla.start()]
        for m in _APOIO_VIGA.finditer(texto):
            suf = m.group(2)
            tipo = "N" if suf in ("N", "B") else next((k for k in ("RV", "AV", "CV", "RP", "PF") if suf.startswith(k)), "P")
            ref = "" if tipo in ("N", "PF") else (suf if tipo == "P" else ("P" if tipo == "RP" else "V") + suf[2:])
            if m.group(3) and tipo != "PF":
                raise ValueError(f"linha {n}: eixo da viga {nome} ilegível: {texto.strip()!r}")
            grupos = tuple((g[0], g[1], float(g[2]) if g[2] else None) for g in _VINCULO.findall(m.group(5) or ""))
            apoios.append(ApoioViga(self.no(n, int(m.group(1))), tipo, ref,
                                    dfs=float(m.group(4)) * CM if m.group(4) else None,
                                    ficticio=tuple(float(x) for x in m.group(3).split()) if m.group(3) else (),
                                    vinculo=grupos[0] if grupos else (), vinculos=grupos))
        if _APOIO_VIGA.sub("", texto).strip() or len(apoios) < 2:
            raise ValueError(f"linha {n}: eixo da viga {nome} ilegível: {texto.strip()!r}")
        self.registrar(n, nome, VigaLDF(nome, titulo, apoios, ficticia=bool(fic), inclinada=" ".join(inclinada)),
                       self.p.vigas)

    def pilar(self, n, nome, titulo, resto):
        no = self.no(n, int(resto[0]))
        situacao = resto[1] if len(resto) > 1 else ""
        apoio = next((t[1:] for t in resto[2:] if t.startswith("AP")), "")
        _, material, extras = perfis_ldf.secao_e_material(" ".join(resto[2:]))
        p = PilarLDF(nome, titulo, no, situacao, apoio, "FUNDACAO" in resto, extras=" ".join(extras.split()), material=material)
        self.registrar(n, nome, p, self.p.pilares)

    def laje(self, n, nome, titulo, resto):
        i = resto.index("AREA")
        area = _num(n, resto[i + 1]) * CM * CM
        opcoes, j = resto[:i], i + 2
        if j < len(resto) and resto[j] == "INC":
            # rampa da escada: 7 números depois de INC nos LDF do Mod-Padrão (D-98), guardados sem uso
            opcoes, j = opcoes + resto[j:j + 8], j + 8
        vertices, atual = [], None
        while j < len(resto) and resto[j] != "ANG":
            t = resto[j]
            if _INTEIRO.match(t):
                if atual:
                    vertices.append(VerticeLaje(**atual))
                atual = {"no": self.no(n, int(t))}
            elif atual is None:
                raise ValueError(f"linha {n}: laje {nome}: {t!r} antes do primeiro vértice")
            elif t == "LIV":
                atual["livre"] = True
            elif t == "ENG":
                atual["engaste"] = True
            elif t == "APO":
                atual["articulado"] = True
            elif t == "DFS":
                j += 1
                atual["dfs"] = _num(n, resto[j]) * CM
            elif t.startswith("P"):
                if not isinstance(self.por_nome.get(t), PilarLDF):
                    self.p.avisos.append(f"linha {n}: laje {nome}: vértice em {t}, que não é pilar da planta")
                atual["pilar"] = t
            else:
                raise ValueError(f"linha {n}: laje {nome}: vértice ilegível {t!r}")
            j += 1
        if atual:
            vertices.append(VerticeLaje(**atual))
        if len(vertices) < 3 or j >= len(resto) - 1:
            raise ValueError(f"linha {n}: laje {nome} sem contorno fechado por ANG")
        laje = LajeLDF(nome, titulo, opcoes, area, vertices, _num(n, resto[j + 1]),
                       extras=" ".join(resto[j + 2:]))
        self.registrar(n, nome, laje, self.p.lajes)

    def registrar(self, n, nome, obj, lista):
        if nome in self.por_nome:
            raise ValueError(f"linha {n}: {nome} definido duas vezes")
        self.por_nome[nome] = obj
        lista.append(obj)

    # --- DIMENSOES ---
    def dimensoes(self, n, linha):
        nome, texto = (linha.split(None, 1) + [""])[:2]
        # D-1553: «LAMINAS <pilar> <n>» depois das dimensões do pilar, e as n faixas, uma por linha («x,y; ...;»)
        if nome == "LAMINAS":
            numeros = texto.split()
            if self._ultimo_pilar is None or len(numeros) < 2:
                raise ValueError(f"linha {n}: LAMINAS sem pilar antes")
            self._laminas_faltam = int(float(numeros[1]))
            self._ultimo_pilar.laminas = []
            return
        if self._laminas_faltam and re.match(rf"\s*{NUMERO}\s*,", linha):
            pontos = _pares(linha)
            if len(pontos) >= 2 and math.dist(pontos[0], pontos[-1]) < 1e-9:
                pontos = pontos[:-1]
            self._ultimo_pilar.laminas.append(pontos)
            self._laminas_faltam -= 1
            return
        obj = self.por_nome.get(nome)
        if obj is None:
            raise ValueError(f"linha {n}: dimensões de {nome}, que não está na geometria")
        if isinstance(obj, VigaLDF):
            # T.4a: «S<i> b/h [DFS d]», o desnível do topo do trecho (cm, positivo para baixo), como na fôrma do TQS;
            # T.10f (OBRA-2 01-TÉRREO, V36 «S1 50.0/30.0 EXC -10.00»): «EXC e», a excentricidade do trecho em relação ao
            # eixo (cm, positiva à DIREITA do sentido da viga: conferido nas faces da FOR0003 da V36, V20 e V40)
            secao = rf"(?<!\S)S\d+\s+({NUMERO})/({NUMERO})((?:\s+(?:DFS|EXC)\s+{NUMERO}(?=\s|$))*)"
            achados = re.findall(secao, texto)
            obj.secoes = [(float(b) * CM, float(h) * CM) for b, h, _r in achados]
            self.perfil_da_viga(n, obj, texto)

            def _campo(resto, chave):
                m = re.search(rf"{chave}\s+({NUMERO})", resto)
                return float(m.group(1)) * CM if m else None
            obj.dfs_secoes = [_campo(r, "DFS") for _b, _h, r in achados]
            obj.exc_secoes = [_campo(r, "EXC") or 0.0 for _b, _h, r in achados]
            if not obj.secoes:
                raise ValueError(f"linha {n}: viga {nome} sem seção")
            # D-1622: o texto de cada trecho vai do «S<i>» ao seguinte; o último, até o fim (onde ficam TOR, FLE, VOL)
            inicios = [m.start() for m in re.finditer(r"(?<!\S)S\d+\s", texto)]
            obj.inercia_secoes = [inercia_trecho(texto[a:b]) for a, b in zip(inicios, inicios[1:] + [len(texto)])]
            texto = re.sub(rf"(?<!\S)INE(?:\s+{NUMERO}){{5}}(?:\s+INF\s+{NUMERO})?(?:\s+CPT(?!\S))?", "", texto)
            obj.torcao = _palavra(n, texto, "TOR")
            # PB.8b (D-1252): «FLE f» ao lado do «TOR t», os divisores da inércia (`BeamInertia.inertiaMomentDivider` e
            # `torsionalMomentDivider` do pacote da V26; hipótese: o LDF grava o divisor como está)
            obj.flexao = _palavra(n, texto, "FLE")
            obj.extras = re.sub(rf"{secao}|(?<!\S)(?:TOR|FLE)\s*{NUMERO}", "", perfis_ldf.secao_e_material(texto)[2]).strip()
        elif isinstance(obj, PilarLDF):
            self.dimensoes_pilar(n, obj, texto)
            self._ultimo_pilar, self._laminas_faltam = obj, 0
        else:
            self.dimensoes_laje(n, obj, texto)

    def perfil_da_viga(self, n, viga, texto):
        """MET.21d (D-3079): a viga de aço vem com a seção «0.0/0.0» e o nome do perfil."""
        nome, viga.material, _ = perfis_ldf.secao_e_material(texto)
        if not nome:
            return
        if outros := {x for x in re.findall(r"(?<!\S)SEC\s+'([^']*)'", texto) if x.strip() != nome}:
            self.p.avisos.append(f"linha {n}: viga {viga.nome}: perfis diferentes por trecho ({nome}, {', '.join(sorted(outros))}); "
                                 "fica o do primeiro trecho")
        if texto.count("SEC '") < len(viga.secoes):
            self.p.avisos.append(f"linha {n}: viga {viga.nome}: trechos de concreto e em perfil no TQS; entrou toda em {nome}. "
                                 "Divida a viga se a seção muda mesmo")
        viga.perfil = perfis_ldf.do_catalogo(nome)
        if not viga.perfil:
            viga.perfil, viga.perfil_tqs = PERFIL_SEM_CATALOGO, nome
            self.p.avisos.append(f"linha {n}: viga {viga.nome}: o perfil {nome} não está no catálogo; entrou como {viga.perfil}. "
                                 "Escolha o perfil certo antes de processar")
        q = pf.perfil(viga.perfil)
        viga.secoes = [(q.b / 1000, q.h / 1000)] * len(viga.secoes)

    def perfil_do_pilar(self, n, p, nome):
        """MET.21d (D-3079): o contorno do perfil vira a caixa dele com o ângulo; o não reconhecido segue como polígono."""
        no_catalogo = perfis_ldf.do_catalogo(nome)
        achado = perfis_ldf.posicao(no_catalogo, p.poligono) if no_catalogo and p.forma == "G" else None
        if achado is None:
            motivo = "não está no catálogo" if not no_catalogo else "tem no TQS um contorno diferente do catálogo"
            self.p.avisos.append(f"linha {n}: pilar {p.nome}: o perfil {nome} {motivo}; entrou como seção poligonal de concreto. "
                                 "Escolha o perfil certo antes de processar")
            return
        (cx, cy), p.angulo = perfis_ldf.no_ponto_do_pilar(no_catalogo, *achado), achado[1]
        q = pf.perfil(no_catalogo)
        p.perfil, p.forma, p.b, p.h = no_catalogo, "R", q.b / 1000, q.h / 1000
        x0, y0 = self.p.nos[p.no]
        c, s = math.cos(math.radians(p.angulo)), math.sin(math.radians(p.angulo))
        p.base = ((x0 - cx) * c + (y0 - cy) * s + p.b / 2, -(x0 - cx) * s + (y0 - cy) * c + p.h / 2)

    def dimensoes_pilar(self, n, p, texto):
        base = re.search(rf"(?<!\S)BASE\s+({NUMERO})\s*,\s*({NUMERO})", texto)
        if not base:
            raise ValueError(f"linha {n}: pilar {p.nome} sem BASE")
        p.base = (float(base.group(1)) * CM, float(base.group(2)) * CM)
        m = re.match(rf"R\s+({NUMERO})/({NUMERO})", texto)
        if m:
            p.forma, p.b, p.h = "R", float(m.group(1)) * CM, float(m.group(2)) * CM
            p.angulo = _palavra(n, texto[:base.start()], "ANG") or 0.0
        elif (c := re.match(rf"C\s+({NUMERO})(?=\s)", texto)):
            # T.1 (22/11/2026): circular, `C diâmetro BASE u,v`; BASE = nó medido do CENTRO da seção (conferido no
            # CARDWG2.LST de um edifício real: centro do polígono de 16 lados = nó − BASE, D-520)
            p.forma, p.b = "C", float(c.group(1)) * CM
            p.h = p.b
            p.angulo = _palavra(n, texto[:base.start()], "ANG") or 0.0
        elif texto.startswith("G "):
            p.forma, p.poligono = "G", _pares(texto[1:base.start()])
            if len(p.poligono) < 3:
                raise ValueError(f"linha {n}: pilar {p.nome} com polígono de menos de 3 vértices")
        else:
            raise ValueError(f"linha {n}: seção do pilar {p.nome} não lida ({texto[:20]!r})")
        nome, material, resto = perfis_ldf.secao_e_material(texto[base.end():])
        p.material = p.material or material
        if nome:
            self.perfil_do_pilar(n, p, nome)
        hfun, dfs = _palavra(n, resto, "HFUN"), _palavra(n, resto, "DFS")
        p.altura_fundacao = None if hfun is None else hfun * CM
        p.dfs = None if dfs is None else dfs * CM
        p.extras = (p.extras + " " + resto.strip()).strip()

    def dimensoes_laje(self, n, laje, texto):
        tokens = texto.split()
        dfs = _palavra(n, texto, "DFS")
        laje.dfs = (dfs or 0.0) * CM
        laje.balanco = "BALANCO" in tokens
        bel = re.search(rf"(?<!\S)BEL\s*({NUMERO})\s*,\s*({NUMERO})\s*,\s*({NUMERO})", texto)
        if bel:                           # BE.1 (D-2090): laje sobre base elástica, molas em tf/m por nó da malha
            laje.base_elastica = tuple(float(x) * self.fator for x in bel.groups())
        if tokens and tokens[0] == "NERV":
            v = {k: _palavra(n, texto, k) for k in ("CAPA", "HN", "ENCH", "LNX", "DNX", "LSX", "LNY", "DNY", "LSY")}
            faltam = [k for k, x in v.items() if x is None]
            if faltam:
                raise ValueError(f"linha {n}: nervurada {laje.nome} sem {', '.join(faltam)}")
            laje.nervura = NervuraLDF(v["CAPA"] * CM, v["HN"] * CM, v["ENCH"],
                                      tuple(v[k] * CM for k in ("LNX", "DNX", "LSX")),
                                      tuple(v[k] * CM for k in ("LNY", "DNY", "LSY")))
            laje.espessura = laje.nervura.capa + laje.nervura.altura
            iner = re.search(rf"(?<!\S)INER\s*({NUMERO})\s+({NUMERO})\s+({NUMERO})", texto)
            if iner:
                laje.nervura = replace(laje.nervura, volume_vazio=float(iner.group(3)) * CM ** 3,
                                       inercias=(float(iner.group(1)) * CM ** 4, float(iner.group(2)) * CM ** 4))
            m = re.search(r"TRELICADA\s+'([^']*)'\s+'([^']*)'((?:\s+-?\d+(?:\.\d*)?)*)", texto)
            if m:
                laje.nervura = replace(laje.nervura, trelicada=(m.group(1), m.group(2)),
                                       trelicada_numeros=tuple(float(x) for x in m.group(3).split()))
        else:
            laje.espessura = _num(n, tokens[0] if tokens else "") * CM
        laje.extras = texto

    # --- CARGAS ---
    def carga(self, n, caso, linha):
        tokens = linha.split()
        if len(tokens) < 2:
            raise ValueError(f"linha {n}: carga ilegível {linha!r}")
        nome, tipo = tokens[0], tokens[1]
        if nome == "EMPUXO":
            self.empuxo(n, caso, linha)
            return
        if nome not in self.por_nome:
            self.p.avisos.append(f"linha {n}: carga em {nome}, que não está na geometria")
        resto = linha.split(None, 2)[2] if len(tokens) > 2 else ""
        nos, regiao = None, None
        if tipo in ("DIS", "ADI"):
            expr = resto
        elif tipo in ("DIP", "CON"):
            k = 2 if tipo == "DIP" else 1
            if len(tokens) < 3 + k or not all(_INTEIRO.match(x) for x in tokens[2:2 + k]):
                raise ValueError(f"linha {n}: nós da carga {tipo} de {nome} ilegíveis")
            nos = tuple(self.no(n, int(x)) for x in tokens[2:2 + k])
            expr = linha.split(None, 2 + k)[2 + k]
        elif tipo == "ARE":
            m = re.search(r"(?:^|(?<=[\s;]))VAL\s+(.*)$", resto)
            regiao = tuple(_pares(resto[:m.start()] if m else resto))
            if not m or len(regiao) < 3:
                self.p.avisos.append(f"linha {n}: carga ARE de {nome} sem polígono ou sem VAL; não lida")
                return
            if regiao[0] == regiao[-1]:
                regiao = regiao[:-1]
            expr = m.group(1)
        elif isinstance(self.por_nome.get(nome), PilarLDF):
            tipo, expr = "PIL", linha.split(None, 1)[1]       # T.1: concentrada no pilar, `P12 0.98` (tf)
        else:
            self.p.avisos.append(f"linha {n}: carga {tipo} de {nome} não lida")
            return
        horizontais = (0.0, 0.0, 0.0, 0.0)
        if tipo in ("CON", "PIL"):
            expr, horizontais = _componentes(expr)
        try:
            valor = valor_expressao(expr, self.tabela)
        except (ValueError, ZeroDivisionError) as erro:
            self.p.avisos.append(f"linha {n}: carga {tipo} de {nome} não lida ({erro})")
            return
        self.p.cargas.append(CargaLDF(caso, nome, tipo, valor * self.fator, nos, regiao,
                                      tuple(h * self.fator for h in horizontais)))

    def empuxo(self, n, caso, linha):
        m = re.match(rf"EMPUXO\s+(.*?)\s+(?:-\s+)?PLTOPO\s+'([^']*)'\s+({NUMERO})\s+PLBASE\s+'([^']*)'\s+({NUMERO})\s*$",
                     linha)
        pontos = _pares(m.group(1)) if m else []
        if not m or len(pontos) != 2:
            self.p.avisos.append(f"linha {n}: carga de empuxo ilegível; não lida")
            return
        self.p.empuxos.append(EmpuxoLDF(caso, (tuple(pontos[0]), tuple(pontos[1])), m.group(2), m.group(4),
                                        float(m.group(3)) * self.fator, float(m.group(5)) * self.fator))


_FOR = re.compile(rf"(?<!\S)FOR\s+(.*)$")
_COMP = re.compile(rf"(?<!\S)(FX|FY|MX|MY)\s+({NUMERO})")


def _componentes(expr: str) -> tuple[str, tuple[float, float, float, float]]:
    """PB.7b (rodada EST-PB7B): a expressão do FZ e as componentes FX, FY, MX, MY da concentrada (unidade do LDF): a
    forma `fz FOR fx; fy; mx; my;` (CON) e a `fz FX fx FY fy MX mx MY my` (no pilar)."""
    m = _FOR.search(expr)
    if m:
        valores = [x.strip() for x in m.group(1).split(";")]
        nums = [float(x) if x else 0.0 for x in valores[:4]] + [0.0] * (4 - min(len(valores), 4))
        return expr[:m.start()], tuple(nums[:4])
    achados = list(_COMP.finditer(expr))
    if achados:
        comp = dict.fromkeys(("FX", "FY", "MX", "MY"), 0.0)
        for a in achados:
            comp[a.group(1)] = float(a.group(2))
        return expr[:achados[0].start()], tuple(comp.values())
    return expr, (0.0, 0.0, 0.0, 0.0)


def ler_ldf(conteudo: bytes | str, fator_tf_kn: float,
            tabela_cargas: dict[str, tuple[float, float]] | None = None, tolerante: bool = False) -> PlantaLDF:
    """Planta de fôrmas do LDF, em m e kN. `fator_tf_kn` é o do caso (D-17, 9,80665). `tabela_cargas`: nome →
    (permanente, acidental) da tabela de cargas do edifício (TABCAR.DAT), na unidade do TQS, para as cargas dadas
    por nome (T.1). `tolerante` (importação de edifício, T.1): a linha de elemento que não se consegue ler vira aviso
    (o elemento fica fora) em vez de erro; erros de estrutura do arquivo continuam erro."""
    leitor = _Leitor(validar_fator(fator_tf_kn), tabela_cargas)
    secao, caso, viu_geometria, em_bloco = None, 0, False, False
    for n, linha in _linhas_logicas(texto_de_bytes(conteudo)):
        palavra = linha.split()[0]
        if palavra in ("DEFINE", "PROJETO"):
            continue
        if secao is None:
            if palavra == "GEOMETRIA":
                secao, viu_geometria = "g", True
            elif palavra == "DIMENSOES":
                if not viu_geometria:
                    raise ValueError(f"linha {n}: DIMENSOES sem geometria antes")
                secao = "d"
            elif palavra == "CARGAS":
                m = re.match(r"CARGAS\s+CASO\s+(\d+)", linha)
                if not m:
                    raise ValueError(f"linha {n}: caso de carga ilegível {linha!r}")
                secao, caso = "c", int(m.group(1))
            else:
                secao = "outra"
            continue
        if palavra == "FIM" and not em_bloco:
            secao = None
            continue
        try:
            if secao == "g":
                if palavra == "BLOCO":
                    em_bloco = True
                elif palavra == "FBL":
                    em_bloco = False
                elif not em_bloco:
                    leitor.geometria(n, linha)
            elif secao == "d":
                leitor.dimensoes(n, linha)
            elif secao == "c":
                leitor.carga(n, caso, linha)
        except ValueError as erro:
            if not tolerante:
                raise
            leitor.p.avisos.append(f"{erro}; não importado")
    if not viu_geometria:
        raise ValueError("LDF sem geometria")
    if secao is not None:
        leitor.p.avisos.append("arquivo termina sem FIM na última seção (truncado?)")
    for pl in leitor.p.pilares:
        if not pl.forma:
            leitor.p.avisos.append(f"pilar {pl.nome} sem dimensões")
    for laje in leitor.p.lajes:
        if not laje.espessura:
            leitor.p.avisos.append(f"laje {laje.nome} sem dimensões")
    return leitor.p
