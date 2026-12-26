"""T.5: leitor de armadura do DXF de elemento do TQS, a reserva para o elemento sem DWG nativo. Sem Qt.

Fase T (PLANEJAMENTO 13.8, ROADMAP T.5). A fonte principal da armadura importada é o DWG nativo do TQS com o «Ferro
Inteligente» (`dwg_ferros`, T.5N). Este leitor é a reserva: o elemento cujo DWG não veio (projeto recebido só em DXF,
prancha exportada) é lido do DXF, que só tem desenho: textos soltos e linhas. Só leitura; o arquivo nunca é gravado.

O que se lê (formato visto nos DXFs de exemplo do TQS e nas pranchas do escritório, `docs/inventario/TQS-DXF-FERROS.md`):
- chamada da barra: TEXTs separados na mesma linha de base, ``quantidade N<marca> ø <bitola> [C/<esp>] C=<comp>``
  (``%%c`` é o ø do CAD); a etiqueta curta da faixa (``9 N2 C/11``) só confirma a quantidade e o espaçamento;
- barra rebatida: polilinha ou LINEs encadeadas perto da chamada, com a medida de cada trecho escrita ao lado; a barra
  é a da chamada quando cada trecho tem a sua medida (na mesma razão medida/comprimento, a escala do desenho) e a soma
  das medidas dá o ``C=`` (± 1 cm por trecho, o arredondamento do TQS);
- título do elemento (``S1``, ``V3``, ``P39 Lances 1 - 5``, ``B10=B4=B21``): camada de título (TITULOS do escritório,
  nível 222 do TQS) ou, sem ela, o maior texto com nome de elemento; cada entidade é do título mais próximo acima e à
  esquerda dela (o TQS monta a prancha em células com o título no canto de cima, à esquerda);
- tabela de ferros desenhada na prancha (AÇO POS BIT QUANT COMPRIMENTO UNIT TOTAL), que é a conferência (T.6): a
  posição lida que não bate com a tabela fica com confiança baixa.

Perfis de camada (`PERFIS`): o desenho de elemento exportado pelo TQS (níveis 200 a 255; textos no nível 1 com o
nome ``VIGAS``) e a prancha do escritório (camadas do ``LAYERST.DAT`` de armaduras). O leitor não depende do nome
da camada para achar a barra (a camada da barra varia com a exportação: ``17`` na prancha 003 do edifício de
conferência); a camada só serve para tirar da busca as cotas, os textos e as hachuras e para levar o desenho de
reserva às camadas do Estructo (T.8).

Unidades: as medidas lidas estão em cm (as do TQS). A escala do desenho sai das barras ligadas (cm por unidade do
arquivo: 25 na prancha a 1:25 desenhada em cm de papel; 1 no desenho de elemento em cm reais).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

# --- perfis de camada ------------------------------------------------------------------------------------------------
# Camadas que nunca são barra (cotas, chamadas, títulos, hachuras, linhas de chamada), por perfil. Nomes em maiúsculas.
PERFIS: dict[str, dict] = {
    "escritorio": {"nao_barra": {"TEXTARM", "LINHACOTA", "INDICACAO", "TITULOS", "TITCORTE", "HACHURA", "LINHAS",
                                 "BLOCOEPS"},
                   "titulos": {"TITULOS"}},
    "tqs": {"nao_barra": {"VIGAS", "COTAS", "221", "216", "210", "211", "214", "222", "226", "254", "253", "225",
                          "212", "213", "202", "DIRLAJE", "PILVAR", "0"},
            "titulos": {"222"}},
}
# o nível do Estructo de cada camada da reserva como desenho (T.8; `docs/desenho/PADRAO-DESENHO-ARMACAO.md` 3.2):
# barra no lugar 239, barra rebatida 220, chamada 1, cota 221, cota auxiliar 216, contorno 253, título 222, corte 226,
# hachura do corte 224, projeção 210, direção da laje 248
NIVEL_DA_CAMADA = {"FERRO": 239, "FERROLONG": 220, "TEXTARM": 1, "VIGAS": 1, "TITULOS": 222, "TITCORTE": 226,
                   "LINHACOTA": 221, "COTAS": 221, "INDICACAO": 216, "HACHURA": 224, "LINHAS": 210, "BLOCOEPS": 253,
                   "PILVAR": 253, "DIRLAJE": 248}
NIVEL_BARRA, NIVEL_CHAMADA, NIVEL_TITULO, NIVEL_CONTORNO = 220, 1, 222, 253

TOLERANCIA_C_CM = 1.0               # por trecho: o TQS arredonda cada medida e o C= ao cm
_TOL_ANGULO = 1.0                   # graus: textos da mesma chamada têm a mesma rotação
_NOME_ELEMENTO = re.compile(r"^(?:[A-Z]{1,6}\d+[A-Z]?)(?:\s*[=+/]\s*[A-Z]{1,6}\d+[A-Z]?)*")


# --- dados lidos -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class TextoDXF:
    x: float
    y: float
    altura: float
    angulo: float                   # graus
    texto: str
    camada: str = ""
    indice: int = -1                # ordem no arquivo (para não usar o mesmo texto duas vezes)

    @property
    def limpo(self) -> str:
        return self.texto.strip()


@dataclass(frozen=True)
class SegmentoDXF:
    x1: float
    y1: float
    x2: float
    y2: float
    camada: str = ""
    grupo: int = -1                 # a polilinha de origem (-1: LINE solta)

    @property
    def comprimento(self) -> float:
        return math.hypot(self.x2 - self.x1, self.y2 - self.y1)

    @property
    def meio(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)


@dataclass
class DesenhoDXF:
    textos: list[TextoDXF] = field(default_factory=list)
    segmentos: list[SegmentoDXF] = field(default_factory=list)
    arquivo: str = ""
    ltscale: float = 1.0
    entidades: list = field(default_factory=list)          # (entidade do ezdxf, ponto de referência), para o T.8
    perfil: str = "escritorio"
    documento: object = None                                # o documento do ezdxf (T.8: desenho de reserva)


@dataclass(frozen=True)
class Chamada:
    marca: int
    quantidade: int | None
    bitola: float | None            # mm
    espacamento: float | None       # cm
    comprimento: float | None       # cm (None: «C=VAR» ou sem C=)
    x: float
    y: float
    altura: float
    angulo: float
    textos: tuple[int, ...] = ()    # índices dos textos usados
    variavel: bool = False

    @property
    def completa(self) -> bool:
        return self.quantidade is not None and self.bitola is not None and (self.comprimento is not None
                                                                              or self.variavel)


@dataclass
class PosicaoLida:
    """Uma posição (N) do elemento lida do DXF, com o grau de confiança (alta, média, baixa)."""
    marca: int
    quantidade: int | None
    bitola: float | None
    comprimento: float | None
    espacamento: float | None = None
    trechos: list[float] = field(default_factory=list)       # medidas da barra rebatida, na ordem do desenho (cm)
    reto: float | None = None
    dobra_inicio: float = 0.0
    dobra_fim: float = 0.0
    direcao: str = ""               # "x" ou "y": o reto paralelo a x ou a y do desenho
    superior: bool | None = None    # dobras para baixo da chamada (barra de cima); None sem barra ligada
    escala: float | None = None     # cm por unidade do arquivo, da barra ligada
    aco: str = ""                   # da tabela do DXF
    confianca: str = "baixa"
    pendencias: list[str] = field(default_factory=list)
    variavel: bool = False

    def para_dict(self) -> dict:
        return {"n": self.marca, "qtd": self.quantidade, "phi": self.bitola, "c": self.comprimento,
                "esp": self.espacamento, "trechos": list(self.trechos), "reto": self.reto,
                "dobra_ini": self.dobra_inicio, "dobra_fim": self.dobra_fim, "direcao": self.direcao,
                "superior": self.superior, "aco": self.aco, "confianca": self.confianca,
                "pendencias": list(self.pendencias), "variavel": self.variavel}


@dataclass(frozen=True)
class LinhaTabelaDXF:
    aco: str
    pos: int
    bitola: float
    quantidade: int
    unitario: int
    total: int


@dataclass
class RegiaoElemento:
    titulo: str                     # como escrito («B10=B4=B21», «P39 Lances 1 - 5»)
    nomes: tuple[str, ...]          # os elementos do título (B10, B4, B21)
    x: float
    y: float
    altura: float
    textos: list[TextoDXF] = field(default_factory=list)
    segmentos: list[SegmentoDXF] = field(default_factory=list)
    escala_texto: int | None = None  # «(ESCALA 1:25)»


@dataclass
class LeituraElemento:
    """O que o DXF dá de um elemento: as posições, a tabela da prancha e a conferência entre elas."""
    nome: str
    titulo: str
    arquivo: str
    posicoes: list[PosicaoLida]
    tabela: list[LinhaTabelaDXF] | None
    pendencias: list[str]
    escala: float | None            # cm por unidade do arquivo
    escala_desenho: int             # N de 1:N
    caixa: tuple[float, float, float, float] | None = None   # do elemento no arquivo (unidades do arquivo)
    camadas_barras: tuple[str, ...] = ()                       # as camadas onde as barras ligadas estão
    iguais: int = 1                 # elementos que o título da tabela soma («B9=B20»: 2)

    @property
    def conferido(self) -> bool:
        """Toda posição confere com a tabela do DXF (quantidade, ø e C) e a tabela não tem posição a mais, sem
        pendência. A barra pode não estar ligada (estribo: o C= tem os ganchos e não é a soma das medidas)."""
        return (self.tabela is not None and bool(self.posicoes) and not self.pendencias
                and all(p.confianca in ("alta", "média") for p in self.posicoes))

    @property
    def barras_ligadas(self) -> bool:
        """Conferido e com a barra rebatida de toda posição ligada à chamada (confiança alta em todas)."""
        return self.conferido and all(p.confianca == "alta" for p in self.posicoes)


class ErroDXFTQS(ValueError):
    """Arquivo que não é um DXF legível."""


# --- leitura do arquivo ----------------------------------------------------------------------------------------------
def _ponto(v) -> tuple[float, float]:
    return (float(v[0]), float(v[1]))


def _explodir(espaco):
    for e in espaco:
        if e.dxftype() == "INSERT":
            try:
                yield from _explodir(list(e.virtual_entities()))
            except Exception:                              # bloco que o ezdxf não explode: fica de fora
                continue
        else:
            yield e


def ler_dxf(origem) -> DesenhoDXF:
    """Textos e segmentos do espaço do modelo (blocos explodidos). `origem`: caminho ou documento do ezdxf."""
    import ezdxf
    try:
        doc = origem if hasattr(origem, "modelspace") else ezdxf.readfile(str(Path(origem)))
    except (OSError, ezdxf.DXFError) as erro:
        raise ErroDXFTQS(f"DXF ilegível: {erro}") from erro
    des = DesenhoDXF(arquivo=Path(origem).name if not hasattr(origem, "modelspace") else "",
                     ltscale=float(doc.header.get("$LTSCALE", 1.0) or 1.0), documento=doc)
    grupo = 0
    for e in _explodir(doc.modelspace()):
        t = e.dxftype()
        camada = str(e.dxf.get("layer", "0"))
        if t == "TEXT":
            p = _ponto(e.dxf.insert)
            des.textos.append(TextoDXF(p[0], p[1], float(e.dxf.height), float(e.dxf.get("rotation", 0.0)) % 360.0,
                                       e.dxf.text, camada, len(des.textos)))
            des.entidades.append((e, p))
        elif t == "MTEXT":
            p = _ponto(e.dxf.insert)
            ang = math.degrees(math.atan2(*reversed(_ponto(e.dxf.get("text_direction", (1, 0, 0)))))) \
                if e.dxf.hasattr("text_direction") else float(e.dxf.get("rotation", 0.0))
            for k, linha in enumerate(e.plain_text().split("\n")):
                h = float(e.dxf.char_height)
                des.textos.append(TextoDXF(p[0], p[1] - 1.6 * h * k, h, ang % 360.0, linha, camada, len(des.textos)))
            des.entidades.append((e, p))
        elif t == "LINE":
            a, b = _ponto(e.dxf.start), _ponto(e.dxf.end)
            des.segmentos.append(SegmentoDXF(a[0], a[1], b[0], b[1], camada))
            des.entidades.append((e, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
        elif t in ("LWPOLYLINE", "POLYLINE"):
            if t == "POLYLINE" and not e.is_2d_polyline:
                continue
            pts = [_ponto(p) for p in (e.vertices_in_wcs() if t == "LWPOLYLINE" else e.points_in_wcs())]
            fechada = bool(e.closed if t == "LWPOLYLINE" else e.is_closed)
            if fechada and len(pts) > 2:
                pts.append(pts[0])
            for a, b in zip(pts, pts[1:]):
                if a != b:
                    des.segmentos.append(SegmentoDXF(a[0], a[1], b[0], b[1], camada, grupo))
            grupo += 1
            if pts:
                des.entidades.append((e, pts[0]))
        elif t in ("CIRCLE", "ARC"):
            des.entidades.append((e, _ponto(e.dxf.center)))
        elif t in ("SOLID", "TRACE", "HATCH", "DIMENSION", "ELLIPSE", "SPLINE"):
            try:
                ref = _ponto(e.dxf.get("insert") or e.dxf.get("vtx0") or e.dxf.get("defpoint") or (0, 0))
            except Exception:
                continue
            des.entidades.append((e, ref))
    camadas = {s.camada.upper() for s in des.segmentos} | {t.camada.upper() for t in des.textos}
    des.perfil = "tqs" if ({"VIGAS", "COTAS"} & camadas and not {"TEXTARM", "TITULOS"} & camadas) else "escritorio"
    return des


# --- chamadas --------------------------------------------------------------------------------------------------------
_RE_MARCA = re.compile(r"^N(\d+)$", re.IGNORECASE)
_RE_QTD = re.compile(r"^(\d+)(?:\s*[xX]\s*(\d+))?$")
_RE_BITOLA = re.compile(r"^(?:%%[cC]|[øØφΦ])\s*(\d+(?:[.,]\d+)?)$")
_RE_ESP = re.compile(r"^[cC]\s*/\s*(\d+(?:[.,]\d+)?)$")
_RE_COMP = re.compile(r"^C\s*=\s*(\d+(?:[.,]\d+)?|VAR\S*)$", re.IGNORECASE)


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _fichas(texto: str) -> list[str]:
    """O texto em fichas: «9 N1 %%c 10 C/11 C=138» → [9, N1, %%c 10, C/11, C=138] (o ø junta o número)."""
    partes = texto.replace("%%C", "%%c").split()
    saida: list[str] = []
    for p in partes:
        if saida and re.fullmatch(r"(?:%%c|[øØφΦ])", saida[-1]) and re.fullmatch(r"\d+(?:[.,]\d+)?", p):
            saida[-1] = f"{saida[-1]} {p}"
        elif saida and re.fullmatch(r"C\s*=?", saida[-1], re.IGNORECASE) and re.fullmatch(r"=?\s*\S+", p):
            saida[-1] = f"{saida[-1]}{p}"
        else:
            saida.append(p)
    return saida


def _local(t: TextoDXF) -> tuple[float, float]:
    a = math.radians(t.angulo)
    return (t.x * math.cos(a) + t.y * math.sin(a), -t.x * math.sin(a) + t.y * math.cos(a))


def _mesmo_angulo(a: float, b: float) -> bool:
    d = abs((a - b + 180.0) % 360.0 - 180.0)
    return d <= _TOL_ANGULO


def linhas_de_texto(textos: list[TextoDXF]) -> list[list[TextoDXF]]:
    """Os textos agrupados em linhas: mesma rotação, mesma linha de base (± 0,35 h) e vizinhos ao longo dela (o vão
    até o começo do próximo não passa de 2,5 h além da largura estimada do anterior, 0,9 h por caractere)."""
    restantes = sorted((t for t in textos if t.limpo), key=lambda t: (round(t.angulo), _local(t)[1], _local(t)[0]))
    linhas: list[list[TextoDXF]] = []
    usados: set[int] = set()
    for t in restantes:
        if t.indice in usados:
            continue
        _u0, v0 = _local(t)
        mesmos = [s for s in restantes if s.indice not in usados and _mesmo_angulo(s.angulo, t.angulo)
                  and abs(_local(s)[1] - v0) <= 0.35 * max(t.altura, s.altura)]
        mesmos.sort(key=lambda s: _local(s)[0])
        # parte em trechos contíguos e pega o que contém t
        trechos: list[list[TextoDXF]] = [[]]
        for s in mesmos:
            if trechos[-1]:
                ant = trechos[-1][-1]
                fim_ant = _local(ant)[0] + 0.9 * ant.altura * len(ant.texto.rstrip())
                if _local(s)[0] - fim_ant > 2.5 * max(ant.altura, s.altura):
                    trechos.append([])
            trechos[-1].append(s)
        for tr in trechos:
            if any(s.indice == t.indice for s in tr):
                linhas.append(tr)
                usados |= {s.indice for s in tr}
                break
    return linhas


def chamadas(textos: list[TextoDXF]) -> list[Chamada]:
    """As chamadas das barras (com «N<marca>»), na ordem do desenho. O «C=» que o TQS põe na linha de baixo ou de cima
    quando a chamada não cabe numa linha (V133 da prancha 028 do escritório: «2 N1 ø10» e, logo abaixo, «C=510») entra
    na chamada sem C= mais próxima, até 2 alturas de distância."""
    linhas = linhas_de_texto(textos)
    saida = _chamadas_das_linhas(linhas)
    soltos = [ln[0] for ln in linhas if len(ln) == 1 and _RE_COMP.match(ln[0].limpo)]
    usados: set[int] = set()
    for k, ch in enumerate(saida):
        if ch.comprimento is not None or ch.variavel:
            continue
        perto = [t for t in soltos if t.indice not in usados and _mesmo_angulo(t.angulo, ch.angulo)
                 and 0.3 * ch.altura < abs(_local(t)[1] - _local_xy(ch.x, ch.y, ch.angulo)[1]) <= 2.0 * ch.altura
                 and abs(_local(t)[0] - _local_xy(ch.x, ch.y, ch.angulo)[0]) <= 8.0 * ch.altura]
        if not perto:
            continue
        t = min(perto, key=lambda t: math.hypot(t.x - ch.x, t.y - ch.y))
        usados.add(t.indice)
        m = _RE_COMP.match(t.limpo)
        var = m.group(1).upper().startswith("VAR")
        saida[k] = Chamada(ch.marca, ch.quantidade, ch.bitola, ch.espacamento, None if var else _num(m.group(1)),
                           ch.x, ch.y, ch.altura, ch.angulo, (*ch.textos, t.indice), var)
    return saida


def _local_xy(x: float, y: float, angulo: float) -> tuple[float, float]:
    a = math.radians(angulo)
    return (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))


def _chamadas_das_linhas(linhas: list[list[TextoDXF]]) -> list[Chamada]:
    saida: list[Chamada] = []
    for linha in linhas:
        fichas: list[tuple[str, TextoDXF]] = []
        juntos: dict[int, list[int]] = {}          # ficha → índices dos outros textos juntados nela
        for t in linha:
            for f in _fichas(t.texto):
                # o ø e o número (ou o «C=» e o valor) em TEXTs separados: a mesma ficha
                if (fichas and re.fullmatch(r"(?:%%c|[øØφΦ])", fichas[-1][0], re.IGNORECASE)
                        and re.fullmatch(r"\d+(?:[.,]\d+)?", f)):
                    fichas[-1] = (f"{fichas[-1][0]} {f}", fichas[-1][1])
                    juntos.setdefault(len(fichas) - 1, []).append(t.indice)
                    continue
                if fichas and re.fullmatch(r"C\s*=?", fichas[-1][0], re.IGNORECASE) and re.fullmatch(r"=?\s*\S+", f):
                    fichas[-1] = (f"{fichas[-1][0]}{f}", fichas[-1][1])
                    juntos.setdefault(len(fichas) - 1, []).append(t.indice)
                    continue
                fichas.append((f, t))
        for k, (f, t) in enumerate(fichas):
            m = _RE_MARCA.match(f)
            if not m:
                continue
            qtd = None
            usados = [t.indice]
            if k > 0 and _RE_QTD.match(fichas[k - 1][0]):
                mq = _RE_QTD.match(fichas[k - 1][0])
                qtd = int(mq.group(1)) * (int(mq.group(2)) if mq.group(2) else 1)
                usados.append(fichas[k - 1][1].indice)
            bit = esp = comp = None
            var = False
            for j, (g, tg) in enumerate(fichas[k + 1:], start=k + 1):
                if _RE_MARCA.match(g) or (_RE_QTD.match(g) and bit is not None):
                    break
                if (mb := _RE_BITOLA.match(g)) and bit is None:
                    bit = _num(mb.group(1))
                elif (me := _RE_ESP.match(g)) and esp is None:
                    esp = _num(me.group(1))
                elif (mc := _RE_COMP.match(g)) and comp is None and not var:
                    if mc.group(1).upper().startswith("VAR"):
                        var = True
                    else:
                        comp = _num(mc.group(1))
                elif _RE_QTD.match(g):
                    break                                  # o número seguinte é de outra chamada
                else:
                    continue
                usados += [tg.indice, *juntos.get(j, ())]
            saida.append(Chamada(int(m.group(1)), qtd, bit, esp, comp, t.x, t.y, t.altura, t.angulo,
                                 tuple(dict.fromkeys(usados)), var))
    return saida


# --- tabela de ferros desenhada ----------------------------------------------------------------------------------------
_RE_ACO = re.compile(r"^\d\d[A-Z]$")


def tabelas(textos: list[TextoDXF]) -> tuple[dict[str, list[LinhaTabelaDXF]], list[tuple[float, float, float, float]]]:
    """A tabela de ferros desenhada ({título do elemento: linhas}) e as caixas das tabelas (para tirá-las da leitura
    das chamadas). Cabeçalho: AÇO POS BIT QUANT na mesma linha; corpo até o RESUMO DE AÇO ou o fim das linhas."""
    cabecalhos = [t for t in textos if t.limpo.upper() in ("POS", "POS.")]
    saida: dict[str, list[LinhaTabelaDXF]] = {}
    caixas = []
    for c in cabecalhos:
        linha = [t for t in textos if abs(t.y - c.y) <= 0.5 * c.altura and abs(t.x - c.x) <= 40 * c.altura]
        rotulos = {t.limpo.upper() for t in linha}
        if not ({"BIT", "BIT."} & rotulos and {"QUANT", "QUANT."} & rotulos):
            continue
        x0 = min(t.x for t in linha) - 8 * c.altura              # o título do elemento fica à esquerda do AÇO
        x1 = max(t.x for t in linha) + 8 * c.altura
        fim = [t.y for t in textos if t.limpo.upper().startswith("RESUMO") and x0 <= t.x <= x1 and t.y < c.y]
        y_fim = max(fim) if fim else -math.inf
        corpo = [t for t in textos if x0 <= t.x <= x1 and y_fim < t.y < c.y - 0.5 * c.altura and t.limpo]
        corpo.sort(key=lambda t: (-t.y, t.x))
        filas: list[list[TextoDXF]] = []
        for t in corpo:
            if filas and abs(filas[-1][0].y - t.y) <= 0.4 * t.altura:
                filas[-1].append(t)
            else:
                filas.append([t])
        atual = None
        for fila in filas:
            fila.sort(key=lambda t: t.x)
            vals = [t.limpo for t in fila]
            if len(vals) == 1 and _NOME_ELEMENTO.match(vals[0]) and not _RE_ACO.match(vals[0]):
                atual = vals[0]
                saida.setdefault(atual, [])
                continue
            if len(vals) == 6 and _RE_ACO.match(vals[0]) and atual is not None:
                try:
                    saida[atual].append(LinhaTabelaDXF(vals[0], int(vals[1]), _num(vals[2]), int(vals[3]),
                                                       int(_num(vals[4])), int(_num(vals[5]))))
                except ValueError:
                    continue
        if saida:
            caixas.append((x0, (y_fim if math.isfinite(y_fim) else min(t.y for t in corpo) if corpo else c.y)
                           - 2 * c.altura, x1, c.y + 2 * c.altura))
    # caixas de tabelas sem linhas reconhecidas também saem da leitura (cabeçalho achado)
    return saida, caixas


def _na_caixa(x: float, y: float, caixas) -> bool:
    return any(a <= x <= c and b <= y <= d for a, b, c, d in caixas)


# --- elementos (títulos e regiões) ------------------------------------------------------------------------------------
def nomes_do_titulo(titulo: str) -> tuple[str, ...]:
    """«B10=B4=B21» → (B10, B4, B21); «P39 Lances 1 - 5» → (P39,); «B8+B9» → (B8, B9)."""
    m = _NOME_ELEMENTO.match(titulo.strip().upper())
    if not m:
        return ()
    return tuple(n for n in re.split(r"\s*[=+/]\s*", m.group(0)) if n)


def _titulos(des: DesenhoDXF, caixas) -> list[TextoDXF]:
    camadas = PERFIS[des.perfil]["titulos"]
    tit = [t for t in des.textos if t.camada.upper() in camadas and nomes_do_titulo(t.limpo)
           and not _na_caixa(t.x, t.y, caixas)]
    if tit:
        return tit
    # sem camada de título: o maior texto com nome de elemento (desenho de um elemento só)
    cands = [t for t in des.textos if nomes_do_titulo(t.limpo) and not _RE_MARCA.match(t.limpo)
             and not _na_caixa(t.x, t.y, caixas)]
    if not cands:
        return []
    h = max(t.altura for t in cands)
    return [t for t in cands if t.altura >= 0.999 * h][:1]


def _dono(x: float, y: float, titulos: list[TextoDXF]) -> int | None:
    """O título mais próximo acima e à esquerda do ponto (ou um pouco à direita, até 3 alturas do título: a cota da
    altura da sapata começa antes do título na prancha do escritório)."""
    melhor, dmin = None, math.inf
    for k, t in enumerate(titulos):
        if y > t.y + 2.0 * t.altura or x < t.x - 3.0 * t.altura:
            continue
        dx = max(0.0, t.x - x) * 3.0 + max(0.0, x - t.x)
        d = math.hypot(dx, t.y - y)
        if d < dmin:
            melhor, dmin = k, d
    return melhor


def regioes(des: DesenhoDXF) -> tuple[list[RegiaoElemento], dict[str, list[LinhaTabelaDXF]]]:
    """As regiões dos elementos (uma por título) com os textos e segmentos delas, e a tabela de ferros do DXF."""
    tabela, caixas = tabelas(des.textos)
    tit = _titulos(des, caixas)
    regs = [RegiaoElemento(t.limpo, nomes_do_titulo(t.limpo), t.x, t.y, t.altura) for t in tit]
    ids_tit = {t.indice for t in tit}
    for t in des.textos:
        if t.indice in ids_tit or _na_caixa(t.x, t.y, caixas):
            continue
        k = _dono(t.x, t.y, tit)
        if k is not None:
            regs[k].textos.append(t)
            if (m := re.search(r"ESCALA\s*1\s*:\s*(\d+)", t.limpo, re.IGNORECASE)):
                regs[k].escala_texto = int(m.group(1))
    for s in des.segmentos:
        mx, my = s.meio
        if _na_caixa(mx, my, caixas):
            continue
        k = _dono(mx, my, tit)
        if k is not None:
            regs[k].segmentos.append(s)
    return regs, tabela


# --- barras rebatidas ------------------------------------------------------------------------------------------------
def _cadeias(segmentos: list[SegmentoDXF], tol: float) -> list[list[tuple[tuple[float, float], tuple[float, float]]]]:
    """Os segmentos encadeados pelas pontas (tolerância `tol`), parando nos nós com mais de dois segmentos. Cada
    cadeia é a lista de trechos (ponto inicial, ponto final) na ordem do caminho."""
    def chave(p):
        return (round(p[0] / tol), round(p[1] / tol))
    adj: dict[tuple, list[int]] = {}
    pts = [((s.x1, s.y1), (s.x2, s.y2)) for s in segmentos]
    for i, (a, b) in enumerate(pts):
        adj.setdefault(chave(a), []).append(i)
        adj.setdefault(chave(b), []).append(i)
    usados: set[int] = set()
    saida = []

    def andar(i, p_ini):
        caminho = []
        atual, ponta = i, p_ini
        while True:
            usados.add(atual)
            a, b = pts[atual]
            ini, fim = (a, b) if chave(a) == chave(ponta) else (b, a)
            caminho.append((ini, fim))
            viz = [j for j in adj.get(chave(fim), []) if j != atual]
            if len(viz) != 1 or viz[0] in usados or len(adj.get(chave(fim), [])) > 2:
                return caminho
            atual, ponta = viz[0], fim
    # começa pelas pontas livres (grau 1), depois o que sobrou (ciclos)
    for i, (a, b) in enumerate(pts):
        if i in usados:
            continue
        if len(adj[chave(a)]) == 1:
            saida.append(andar(i, a))
        elif len(adj[chave(b)]) == 1:
            saida.append(andar(i, b))
    for i, (a, _b) in enumerate(pts):
        if i not in usados:
            saida.append(andar(i, a))
    # trechos colineares seguidos viram um só (a linha da barra partida em duas no DXF)
    juntas = []
    for c in saida:
        nova = [c[0]]
        for ini, fim in c[1:]:
            a0, a1 = nova[-1]
            v1 = (a1[0] - a0[0], a1[1] - a0[1])
            v2 = (fim[0] - ini[0], fim[1] - ini[1])
            cruz = v1[0] * v2[1] - v1[1] * v2[0]
            if abs(cruz) <= 1e-6 * max(1e-12, math.hypot(*v1) * math.hypot(*v2)) and v1[0] * v2[0] + v1[1] * v2[1] > 0:
                nova[-1] = (a0, fim)
            else:
                nova.append((ini, fim))
        juntas.append(nova)
    return juntas


def _numeros(textos: list[TextoDXF], excluir: set[int]) -> list[TextoDXF]:
    return [t for t in textos if t.indice not in excluir and re.fullmatch(r"\d+(?:[.,]\d+)?", t.limpo)]


def _dist_ponto_cadeia(px, py, cadeia) -> float:
    d = math.inf
    for (a, b) in cadeia:
        vx, vy = b[0] - a[0], b[1] - a[1]
        L2 = vx * vx + vy * vy
        u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - a[0]) * vx + (py - a[1]) * vy) / L2))
        d = min(d, math.hypot(px - a[0] - u * vx, py - a[1] - u * vy))
    return d


def _medidas(cadeia, numeros: list[TextoDXF], h: float) -> list[TextoDXF] | None:
    """O número escrito ao lado de cada trecho (o mais perto do meio, a até 3 h), ou None se falta algum."""
    saida = []
    for (a, b) in cadeia:
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        perto = sorted(numeros, key=lambda t: math.hypot(t.x - mx, t.y - my))
        achado = None
        for t in perto[:3]:
            # o texto fica ao lado do trecho: a distância ao meio dele, descontado o próprio texto
            if math.hypot(t.x - mx, t.y - my) <= 3.0 * h + 0.5 * t.altura * len(t.limpo):
                achado = t
                break
        if achado is None:
            return None
        saida.append(achado)
    return saida


def ligar_barra(ch: Chamada, cadeias, numeros: list[TextoDXF], alcance: float):
    """A barra rebatida da chamada: (cadeia, medidas, escala) ou None. A cadeia mais próxima da chamada (até
    `alcance`) em que cada trecho tem a sua medida escrita, na mesma razão medida/comprimento (escala do desenho), e a
    soma das medidas dá o C= (± 1 cm por trecho)."""
    if ch.comprimento is None:
        return None
    cands = []
    for c in cadeias:
        d = _dist_ponto_cadeia(ch.x, ch.y, c)
        if d > alcance:
            continue
        meds = _medidas(c, numeros, ch.altura)
        if meds is None or len({m.indice for m in meds}) != len(meds):
            continue
        valores = [_num(m.limpo) for m in meds]
        comps = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in c]
        if min(comps) <= 0:
            continue
        s = sum(valores) / sum(comps)
        if any(abs(v - s * L) > TOLERANCIA_C_CM + 0.03 * v for v, L in zip(valores, comps)):
            continue
        if abs(sum(valores) - ch.comprimento) > TOLERANCIA_C_CM * len(valores):
            continue
        cands.append((d, c, meds, s))
    if not cands:
        return None
    d, c, meds, s = min(cands, key=lambda x: x[0])
    return c, meds, s


def _forma(ch: Chamada, cadeia, valores: list[float]):
    """(reto, dobra do início, dobra do fim, direção do reto, barra de cima) da barra rebatida."""
    k = max(range(len(valores)), key=lambda i: valores[i])
    (a, b) = cadeia[k]
    direcao = "x" if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else "y"
    antes, depois = valores[:k], valores[k + 1:]
    up = (-math.sin(math.radians(ch.angulo)), math.cos(math.radians(ch.angulo)))
    lados = []
    if k > 0:
        (p, q) = cadeia[k - 1]
        lados.append((p[0] - q[0], p[1] - q[1]))                    # do reto para a ponta da dobra
    if k < len(cadeia) - 1:
        (p, q) = cadeia[k + 1]
        lados.append((q[0] - p[0], q[1] - p[1]))
    superior = None
    if lados:
        sinal = sum(v[0] * up[0] + v[1] * up[1] for v in lados)
        superior = sinal < 0                                            # dobras para baixo: barra de cima
    return valores[k], sum(antes), sum(depois), direcao, superior


# --- leitura de um elemento ------------------------------------------------------------------------------------------
def _juntar(chs: list[Chamada]) -> tuple[dict[int, Chamada], list[str]]:
    """Uma chamada por marca: a mais completa; quantidades, bitolas ou C diferentes na mesma marca viram pendência."""
    por: dict[int, list[Chamada]] = {}
    for c in chs:
        por.setdefault(c.marca, []).append(c)
    saida, pend = {}, []
    for n, lista in sorted(por.items()):
        lista.sort(key=lambda c: (c.completa, c.comprimento is not None, c.bitola is not None), reverse=True)
        completas = [c for c in lista if c.completa]
        mesmas = {(c.bitola, c.comprimento, c.variavel) for c in completas}
        if len(completas) > 1 and len(mesmas) == 1:
            # a mesma posição chamada em várias faixas (estribos de cada trecho da viga: «11 N3 ø5 C=127» e «8 N3 ø5
            # C=127» = 19 na tabela): a quantidade é a soma das chamadas completas
            c0 = completas[0]
            saida[n] = Chamada(n, sum(c.quantidade for c in completas), c0.bitola, c0.espacamento, c0.comprimento,
                               c0.x, c0.y, c0.altura, c0.angulo, tuple(i for c in completas for i in c.textos),
                               c0.variavel)
            lista = completas
        else:
            saida[n] = lista[0]
        for campo, rot in (("quantidade", "quantidades"), ("bitola", "bitolas"), ("comprimento", "comprimentos")):
            if campo == "quantidade" and len(completas) > 1 and len(mesmas) == 1:
                continue
            vals = {getattr(c, campo) for c in lista if getattr(c, campo) is not None}
            if len(vals) > 1:
                pend.append(f"N{n}: {rot} diferentes nas chamadas ({', '.join(f'{v:g}' for v in sorted(vals))})")
    return saida, pend


def ler_regiao(reg: RegiaoElemento, tabela_dxf: dict[str, list[LinhaTabelaDXF]], perfil: str = "escritorio",
               arquivo: str = "", nome: str | None = None) -> LeituraElemento:
    nome = nome or (reg.nomes[0] if reg.nomes else reg.titulo)
    chs = chamadas(reg.textos)
    usados = {i for c in chs for i in c.textos}
    numeros = _numeros(reg.textos, usados)
    nao_barra = PERFIS[perfil]["nao_barra"]
    segs = [s for s in reg.segmentos if s.camada.upper() not in nao_barra and s.comprimento > 0]
    h = min((c.altura for c in chs), default=reg.altura)
    # as cadeias por camada (a barra é desenhada numa camada só); a camada de cada cadeia vai para o desenho (T.8)
    cadeias, camada_da_cadeia = [], {}
    for cam in sorted({s.camada for s in segs}):
        for c in _cadeias([s for s in segs if s.camada == cam], tol=max(1e-6, 0.02 * h)):
            camada_da_cadeia[id(c)] = cam
            cadeias.append(c)
    camadas_barras: set[str] = set()
    por_marca, pend = _juntar(chs)
    linhas_tab, iguais = None, 1
    for chave, linhas in tabela_dxf.items():
        if nome in nomes_do_titulo(chave) or chave.strip().upper() == reg.titulo.strip().upper():
            linhas_tab = linhas
            # a tabela do grupo de iguais soma os elementos: «B3=B17+BE54=B19+BE57=B21+BE48+BE58» são 4 blocos
            # (cada «=» separa um; «+» junta os nomes de um bloco só) e o N1 de 30 barras sai com 120 na tabela
            # (prancha 005 do escritório; o mesmo em BE2=…=BE50, 6 × 7 = 42)
            iguais = max(1, len([g for g in chave.split("=") if g.strip()]))
            break
    posicoes: list[PosicaoLida] = []
    escalas = []
    for n, ch in por_marca.items():
        p = PosicaoLida(n, ch.quantidade, ch.bitola, ch.comprimento, ch.espacamento, variavel=ch.variavel)
        lig = ligar_barra(ch, cadeias, numeros, alcance=12.0 * ch.altura)
        if lig is not None:
            cadeia, meds, s = lig
            valores = [_num(m.limpo) for m in meds]
            p.trechos = valores
            p.reto, p.dobra_inicio, p.dobra_fim, p.direcao, p.superior = _forma(ch, cadeia, valores)
            p.escala = s
            escalas.append(s)
            camadas_barras.add(camada_da_cadeia.get(id(cadeia), ""))
        posicoes.append(p)
    escala = sorted(escalas)[len(escalas) // 2] if escalas else None
    # barra reta sem medida escrita (um trecho só): pela escala das outras barras do elemento
    if escala:
        for p in posicoes:
            ch = por_marca[p.marca]
            if p.reto is not None or ch.comprimento is None:
                continue
            for c in cadeias:
                if len(c) != 1 or _dist_ponto_cadeia(ch.x, ch.y, c) > 6.0 * ch.altura:
                    continue
                (a, b) = c[0]
                L = math.hypot(b[0] - a[0], b[1] - a[1]) * escala
                if abs(L - ch.comprimento) <= TOLERANCIA_C_CM + 0.01 * L:
                    p.reto, p.trechos = ch.comprimento, [ch.comprimento]
                    p.direcao = "x" if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else "y"
                    p.escala = escala
                    camadas_barras.add(camada_da_cadeia.get(id(c), ""))
                    break
    # confiança e conferência com a tabela desenhada
    tab = {t.pos: t for t in (linhas_tab or [])}
    for p in posicoes:
        t = tab.get(p.marca)
        if t is not None:
            p.aco = t.aco
        if not por_marca[p.marca].completa:
            p.pendencias.append(f"N{p.marca}: chamada incompleta (quantidade, bitola ou C= não lidos)")
        if t is not None:
            if p.quantidade is not None and p.quantidade * iguais != t.quantidade:
                vezes = f" × {iguais} iguais" if iguais > 1 else ""
                p.pendencias.append(f"N{p.marca}: {p.quantidade} barras na chamada{vezes} × {t.quantidade} na tabela")
            if p.bitola is not None and abs(p.bitola - t.bitola) > 1e-6:
                p.pendencias.append(f"N{p.marca}: ø{p.bitola:g} na chamada × ø{t.bitola:g} na tabela")
            if p.comprimento is not None and abs(p.comprimento - t.unitario) > TOLERANCIA_C_CM:
                p.pendencias.append(f"N{p.marca}: C={p.comprimento:g} na chamada × C={t.unitario} na tabela")
        elif linhas_tab is not None:
            p.pendencias.append(f"N{p.marca}: não está na tabela de ferros do DXF")
        if p.pendencias:
            p.confianca = "baixa"
        elif p.reto is not None and (linhas_tab is not None):
            p.confianca = "alta"
        else:
            p.confianca = "média"
    if linhas_tab is not None:
        faltam = sorted(set(tab) - set(por_marca))
        pend += [f"N{n}: está na tabela de ferros do DXF e nenhuma chamada foi lida" for n in faltam]
    else:
        pend.append("sem tabela de ferros no DXF para conferir as posições")
    pend += [x for p in posicoes for x in p.pendencias]
    escala_desenho = reg.escala_texto or (round(escala) if escala and escala > 1.5 else 50)
    pts = [(t.x, t.y) for t in reg.textos] + [(s.x1, s.y1) for s in reg.segmentos] + [(s.x2, s.y2)
                                                                                      for s in reg.segmentos]
    pts.append((reg.x, reg.y + reg.altura))
    caixa = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    return LeituraElemento(nome, reg.titulo, arquivo, posicoes, linhas_tab, list(dict.fromkeys(pend)), escala,
                           escala_desenho, caixa, tuple(sorted(c for c in camadas_barras if c)), iguais)


def ler_elementos(origem) -> tuple[DesenhoDXF, list[LeituraElemento], list[RegiaoElemento]]:
    """Todos os elementos do DXF: (desenho, uma leitura por nome de elemento, regiões)."""
    des = ler_dxf(origem)
    regs, tabela_dxf = regioes(des)
    saida = []
    for r in regs:
        for nome in (r.nomes or (r.titulo,)):
            saida.append(ler_regiao(r, tabela_dxf, des.perfil, des.arquivo, nome))
    return des, saida, regs
