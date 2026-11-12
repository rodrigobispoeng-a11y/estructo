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
- DIMENSOES: viga `S<i> b/h` por trecho e `TOR` (% da rigidez à torção); pilar `R b/h [ANG a] BASE u,v` (b ao longo
  do eixo local u; BASE = posição do nó medida do canto inferior esquerdo da seção, nos eixos do pilar; ângulo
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
from dataclasses import dataclass, field

from estructo.tqs import texto_de_bytes, validar_fator

CM = 0.01
NUMERO = r"[-+]?\d+(?:\.\d+)?"   # no LDF a vírgula separa coordenadas: decimal só com ponto
_PAR = re.compile(rf"({NUMERO})\s*,\s*({NUMERO})")
_NO = re.compile(rf"^(\d+)\s+({NUMERO})\s*,\s*({NUMERO})$")
_TOKEN = re.compile(r"'[^']*'|\S+")
_APOIO_VIGA = re.compile(r"(\d+)\s*(RV\S+|AV\S+|P\S+|N)(?=\s|$)")
_INTEIRO = re.compile(r"^\d+$")
_NUM = re.compile(rf"^{NUMERO}$")


@dataclass(frozen=True)
class ApoioViga:
    no: int
    tipo: str          # "P", "RV", "AV" ou "N"
    ref: str           # pilar ("P1") ou viga ("V7"); "" sem apoio


@dataclass
class VigaLDF:
    nome: str
    titulo: str
    nos: list[ApoioViga]
    secoes: list[tuple[float, float]] = field(default_factory=list)    # m, (b, h) por trecho
    torcao: float | None = None                                         # % da rigidez à torção
    extras: str = ""


@dataclass
class PilarLDF:
    nome: str
    titulo: str
    no: int
    situacao: str                  # CON, MOR, NAS ...
    apoio: str = ""                # pilar ou bloco em que nasce
    fundacao: bool = False
    forma: str = ""                # "R" retangular, "G" poligonal
    b: float = 0.0                 # m
    h: float = 0.0                 # m
    angulo: float = 0.0            # graus
    base: tuple[float, float] = (0.0, 0.0)    # m; R: nó medido do canto da seção; G: o nó em coordenadas da planta
    poligono: list[tuple[float, float]] = field(default_factory=list)   # m, coordenadas da planta (forma G)
    altura_fundacao: float | None = None
    dfs: float | None = None
    extras: str = ""


@dataclass(frozen=True)
class VerticeLaje:
    no: int
    pilar: str = ""
    livre: bool = False
    dfs: float | None = None


@dataclass(frozen=True)
class NervuraLDF:
    capa: float
    altura: float                  # HN, nervura abaixo da capa
    enchimento: float
    x: tuple[float, float, float]  # m: nervura embaixo, vazio, nervura em cima
    y: tuple[float, float, float]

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

    @property
    def grelha(self) -> bool:
        return "GRE" in self.opcoes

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
    tipo: str                      # DIS, DIP, ADI
    valor: float                   # kN/m ou kN/m²
    nos: tuple[int, int] | None = None


@dataclass(frozen=True)
class VazioNervura:
    centro: tuple[float, float]
    angulo: float
    dx: float
    dy: float


@dataclass
class PlantaLDF:
    nos: dict[int, tuple[float, float]] = field(default_factory=dict)
    vigas: list[VigaLDF] = field(default_factory=list)
    pilares: list[PilarLDF] = field(default_factory=list)
    lajes: list[LajeLDF] = field(default_factory=list)
    cargas: list[CargaLDF] = field(default_factory=list)
    capiteis: list[list[tuple[float, float]]] = field(default_factory=list)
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

        return [ponto(0, 0), ponto(pilar.b, 0), ponto(pilar.b, pilar.h), ponto(0, pilar.h)]

    def contorno_laje(self, laje: LajeLDF) -> list[tuple[float, float]]:
        return [self.nos[v.no] for v in laje.vertices]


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
    m = re.search(rf"(?<!\S){chave}\s+({NUMERO})", texto)
    return float(m.group(1)) if m else None


def _pares(texto):
    return [(float(a) * CM, float(b) * CM) for a, b in _PAR.findall(texto)]


class _Leitor:
    def __init__(self, fator):
        self.fator = fator
        self.p = PlantaLDF()
        self.por_nome = {}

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
        if tokens[0] == "CAPITEL":
            self.p.capiteis.append(_pares(linha))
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
        for m in _APOIO_VIGA.finditer(texto):
            suf = m.group(2)
            tipo = "N" if suf == "N" else ("RV" if suf.startswith("RV") else "AV" if suf.startswith("AV") else "P")
            ref = "" if tipo == "N" else (suf if tipo == "P" else "V" + suf[2:])
            apoios.append(ApoioViga(self.no(n, int(m.group(1))), tipo, ref))
        if _APOIO_VIGA.sub("", texto).strip() or len(apoios) < 2:
            raise ValueError(f"linha {n}: eixo da viga {nome} ilegível: {texto.strip()!r}")
        self.registrar(n, nome, VigaLDF(nome, titulo, apoios), self.p.vigas)

    def pilar(self, n, nome, titulo, resto):
        no = self.no(n, int(resto[0]))
        situacao = resto[1] if len(resto) > 1 else ""
        apoio = next((t[1:] for t in resto[2:] if t.startswith("AP")), "")
        p = PilarLDF(nome, titulo, no, situacao, apoio, "FUNDACAO" in resto, extras=" ".join(resto[2:]))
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
        obj = self.por_nome.get(nome)
        if obj is None:
            raise ValueError(f"linha {n}: dimensões de {nome}, que não está na geometria")
        if isinstance(obj, VigaLDF):
            obj.secoes = [(float(b) * CM, float(h) * CM)
                          for b, h in re.findall(rf"(?<!\S)S\d+\s+({NUMERO})/({NUMERO})", texto)]
            if not obj.secoes:
                raise ValueError(f"linha {n}: viga {nome} sem seção")
            obj.torcao = _palavra(n, texto, "TOR")
            obj.extras = re.sub(rf"(?<!\S)S\d+\s+{NUMERO}/{NUMERO}|(?<!\S)TOR\s+{NUMERO}", "", texto).strip()
        elif isinstance(obj, PilarLDF):
            self.dimensoes_pilar(n, obj, texto)
        else:
            self.dimensoes_laje(n, obj, texto)

    def dimensoes_pilar(self, n, p, texto):
        base = re.search(rf"(?<!\S)BASE\s+({NUMERO})\s*,\s*({NUMERO})", texto)
        if not base:
            raise ValueError(f"linha {n}: pilar {p.nome} sem BASE")
        p.base = (float(base.group(1)) * CM, float(base.group(2)) * CM)
        m = re.match(rf"R\s+({NUMERO})/({NUMERO})", texto)
        if m:
            p.forma, p.b, p.h = "R", float(m.group(1)) * CM, float(m.group(2)) * CM
            p.angulo = _palavra(n, texto[:base.start()], "ANG") or 0.0
        elif texto.startswith("G "):
            p.forma, p.poligono = "G", _pares(texto[1:base.start()])
            if len(p.poligono) < 3:
                raise ValueError(f"linha {n}: pilar {p.nome} com polígono de menos de 3 vértices")
        else:
            raise ValueError(f"linha {n}: seção do pilar {p.nome} não lida ({texto[:20]!r})")
        resto = texto[base.end():]
        hfun, dfs = _palavra(n, resto, "HFUN"), _palavra(n, resto, "DFS")
        p.altura_fundacao = None if hfun is None else hfun * CM
        p.dfs = None if dfs is None else dfs * CM
        p.extras = (p.extras + " " + resto.strip()).strip()

    def dimensoes_laje(self, n, laje, texto):
        tokens = texto.split()
        dfs = _palavra(n, texto, "DFS")
        laje.dfs = (dfs or 0.0) * CM
        laje.balanco = "BALANCO" in tokens
        if tokens and tokens[0] == "NERV":
            v = {k: _palavra(n, texto, k) for k in ("CAPA", "HN", "ENCH", "LNX", "DNX", "LSX", "LNY", "DNY", "LSY")}
            faltam = [k for k, x in v.items() if x is None]
            if faltam:
                raise ValueError(f"linha {n}: nervurada {laje.nome} sem {', '.join(faltam)}")
            laje.nervura = NervuraLDF(v["CAPA"] * CM, v["HN"] * CM, v["ENCH"],
                                      tuple(v[k] * CM for k in ("LNX", "DNX", "LSX")),
                                      tuple(v[k] * CM for k in ("LNY", "DNY", "LSY")))
            laje.espessura = laje.nervura.capa + laje.nervura.altura
        else:
            laje.espessura = _num(n, tokens[0] if tokens else "") * CM
        laje.extras = texto

    # --- CARGAS ---
    def carga(self, n, caso, linha):
        tokens = linha.split()
        if len(tokens) < 3:
            raise ValueError(f"linha {n}: carga ilegível {linha!r}")
        nome, tipo = tokens[0], tokens[1]
        if nome not in self.por_nome:
            self.p.avisos.append(f"linha {n}: carga em {nome}, que não está na geometria")
        if tipo in ("DIS", "ADI") and len(tokens) == 3:
            self.p.cargas.append(CargaLDF(caso, nome, tipo, _num(n, tokens[2]) * self.fator))
        elif tipo == "DIP" and len(tokens) == 5:
            if not (_INTEIRO.match(tokens[2]) and _INTEIRO.match(tokens[3])):
                raise ValueError(f"linha {n}: nós da carga DIP de {nome} ilegíveis")
            nos = (self.no(n, int(tokens[2])), self.no(n, int(tokens[3])))
            self.p.cargas.append(CargaLDF(caso, nome, tipo, _num(n, tokens[4]) * self.fator, nos))
        else:
            self.p.avisos.append(f"linha {n}: carga {tipo} de {nome} não lida")


def ler_ldf(conteudo: bytes | str, fator_tf_kn: float) -> PlantaLDF:
    """Planta de fôrmas do LDF, em m e kN. `fator_tf_kn` é o do caso (D-17, 9,80665)."""
    leitor = _Leitor(validar_fator(fator_tf_kn))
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
