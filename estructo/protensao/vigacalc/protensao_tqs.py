"""Leitura dos arquivos de protensão exportados pelo TQS (detalhamento de vigas protendidas, passo 2).

Três arquivos, sempre no mesmo formato (docs/protensao/ESPECIFICACAO.md, seção 2):

- ``PRO####E.DXF``: elevação do cabo médio de cada cabo (C1, C2...), em cm e escala real, com o
  contorno da viga e dos pilares (camada 4), o perfil do cabo médio (POLYLINE na camada 6), as
  ordenadas a cada 100 cm medidas do fundo da viga (TEXT na camada 2), o título "C1 (2X)"
  (camada 9) e as ancoragens ativa ``_ANCAT`` e passiva ``_ANCPA`` (camada 6);
- ``PRO####T.DXF``: tabela de protensão (aço, cordoalhas por cabo, quantidade, comprimentos,
  ancoragens e alongamentos) e o resumo;
- ``<obra><viga>-ARM-PASSIVA-TQS.dxf``: armadura passiva de uma viga, que vai para a prancha sem
  alteração; daqui saem o nome da viga, a seção bw/h e os pilares.

Unidades: cm. A ordenada é sempre medida do fundo da viga, como no TQS. Nada aqui depende do
Streamlit.

As camadas do PRO####E podem vir com os números do TQS ou com os nomes do padrão do escritório
(D33), conforme a configuração de exportação do TQS; ``CAMADAS_CABO`` reconhece as duas.
"""

from __future__ import annotations

import hashlib
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import ezdxf
from estructo.desenho.caixa_ezdxf import bbox
from ezdxf.addons import Importer
from ezdxf.math import Matrix44

# "C1 (2X)" ou, com cabos iguais agrupados, "C1 - C2 (2X)" e "C4 - C5 - C6 (3X)"
TITULO_CABO = re.compile(r"^\s*(C\d+[A-Z]?(?:\s*-\s*C\d+[A-Z]?)*)\s*\((\d+)\s*X\)\s*$", re.I)
SECAO = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)\s*$")
CORDOALHAS = re.compile(r"^\s*(\d+)\s*%%c\s*(\d+(?:[.,]\d+)?)\s*$", re.I)
# D-1766 (OBRA-14, 10/12/2026): «ESC H 1:75» e «ESC V 1:50» na elevação dos cabos (um texto ou dois)
ESCALA_H = re.compile(r"ESC\w*\.?\s*H\w*\.?\s*[:=]?\s*1\s*[:/]\s*(\d+(?:[.,]\d+)?)", re.I)
ESCALA_V = re.compile(r"ESC\w*\.?\s*V\w*\.?\s*[:=]?\s*1\s*[:/]\s*(\d+(?:[.,]\d+)?)", re.I)


# Papel de cada camada do PRO####E: números do TQS e nomes do padrão do escritório (D33), como
# nos arquivos exportados em 12/11/2026 (PRO0004E com TEXTARM, FERRO, FERROLONG...).
CAMADAS_CABO = {
    "titulo": ("9", "LINHAS"),          # "C1 (2X)"
    "grupo": ("7", "TITULOS"),          # "ELEVAÇÃO DOS CABOS LONGITUDINAIS (cm)"
    "perfil": ("6", "FERRO"),           # cabo médio e blocos _ANCAT / _ANCPA
    "contorno": ("4", "FERROLONG"),     # viga e pilares
    "ordenada": ("2", "TEXTARM"),       # ordenadas do fundo da viga
}


# Papéis das camadas que o usuário pode escolher na tela (D74). "Automática" = None.
PAPEIS_CABO = {
    "perfil": "Elevação do cabo (cabo médio e ancoragens)",
    "contorno": "Gabarito da viga e pilares (no arquivo do cabo)",
    "titulo": "Títulos dos cabos \"C1 (2X)\"",
    "ordenada": "Ordenadas do cabo",
}
PAPEIS_PASSIVA = {
    "gabarito": "Gabarito da viga (elevação e cortes)",
    "barras": "Barras longitudinais dentro do gabarito",
    "titulo": "Título da viga (VP101...)",
}


def camadas_do_arquivo(caminho: str | Path) -> list[str]:
    """Camadas que têm alguma entidade no Model, na ordem alfabética (para escolher na tela)."""
    doc = ezdxf.readfile(str(caminho))
    return sorted({e.dxf.layer for e in doc.modelspace()}, key=str.upper)


def _tupla(v) -> tuple[str, ...]:
    if not v:
        return ()
    return tuple(c.upper() for c in ((v,) if isinstance(v, str) else v))


def _fechada(pl) -> bool:
    pts = _pontos(pl)
    return bool(getattr(pl, "closed", False) or getattr(pl, "is_closed", False)) or (
        len(pts) > 2 and abs(pts[0][0] - pts[-1][0]) < 1e-6 and abs(pts[0][1] - pts[-1][1]) < 1e-6)


def _mais_comum(camadas) -> tuple[str, ...]:
    cont: dict[str, int] = {}
    for c in camadas:
        cont[c.upper()] = cont.get(c.upper(), 0) + 1
    return (max(cont, key=cont.get),) if cont else ()


def detectar_camadas_cabo(msp) -> dict[str, tuple[str, ...]]:
    """Reconhece as camadas do PRO####E pelo que está desenhado, sem depender dos nomes (D74):
    títulos "C1 (2X)" pelo texto; elevação do cabo pela polilinha aberta, crescente em x, que
    liga as ancoragens _ANCAT/_ANCPA; gabarito pelas polilinhas fechadas; ordenadas pelos números
    girados 90°. Papel não reconhecido fica vazio (vale o padrão de ``CAMADAS_CABO``)."""
    textos = list(msp.query("TEXT"))
    det: dict[str, tuple[str, ...]] = {}
    det["titulo"] = tuple(sorted({e.dxf.layer.upper() for e in textos
                                  if TITULO_CABO.match(e.dxf.text)}))
    det["grupo"] = tuple(sorted({e.dxf.layer.upper() for e in textos
                                 if "CABOS" in e.dxf.text.upper()
                                 and "ELEVA" in e.dxf.text.upper()}))
    polis = list(msp.query("POLYLINE LWPOLYLINE"))
    ancs = [a for a in msp.query("INSERT") if a.dxf.name.upper() in ("_ANCAT", "_ANCPA")]

    def perfil_ok(pl) -> bool:
        pts = _pontos(pl)
        if _fechada(pl) or len(pts) < 3:
            return False
        xs = [x for x, _ in pts]
        cresce = all(b >= a - 1e-6 for a, b in zip(xs, xs[1:])) or all(
            b <= a + 1e-6 for a, b in zip(xs, xs[1:]))
        return cresce and abs(xs[-1] - xs[0]) >= 100.0

    perfis = [pl for pl in polis if perfil_ok(pl)]
    if ancs:   # o perfil passa pelas ancoragens (até 100 cm da ponta, na mesma altura)
        def liga(pl) -> bool:
            pts = _pontos(pl)
            return any(min(abs(a.dxf.insert.x - x) + abs(a.dxf.insert.y - y)
                           for x, y in (pts[0], pts[-1])) <= 100.0 for a in ancs)
        perfis = [pl for pl in perfis if liga(pl)] or perfis
    det["perfil"] = _mais_comum(pl.dxf.layer for pl in perfis)
    det["contorno"] = tuple(sorted({pl.dxf.layer.upper() for pl in polis if _fechada(pl)}
                                   - set(det["perfil"])))
    numeros = [e for e in textos if re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*", e.dxf.text)
               and abs(abs(float(e.dxf.get("rotation", 0.0))) % 180 - 90) < 1]
    det["ordenada"] = _mais_comum(e.dxf.layer for e in numeros)
    return det


def camadas_cabo(msp, escolhidas: dict | None = None) -> dict[str, tuple[str, ...]]:
    """Camada de cada papel: a escolhida na tela; senão a reconhecida no desenho; senão o padrão."""
    det = detectar_camadas_cabo(msp)
    escolhidas = escolhidas or {}
    return {k: _tupla(escolhidas.get(k)) or det.get(k) or _tupla(v)
            for k, v in CAMADAS_CABO.items()}


def _nomes(cam: tuple[str, ...]) -> str:
    return " ou ".join(cam) if cam else "(nenhuma)"


def nomes_cabos(nome: str) -> list[str]:
    """Cabos de um nome do TQS: "C1" → [C1]; "C1-C2" → [C1, C2]; "C4 A C6" → [C4, C5, C6]."""
    nome = nome.strip().upper()
    m = re.fullmatch(r"C(\d+)\s+A\s+C(\d+)", nome)
    if m:
        return [f"C{i}" for i in range(int(m.group(1)), int(m.group(2)) + 1)]
    return [n.strip() for n in nome.split("-") if n.strip()]


def _num(texto: str) -> float:
    return float(texto.strip().replace(",", "."))


def _textos(msp, camada: str | tuple[str, ...] | None = None):
    camadas = (camada,) if isinstance(camada, str) else camada
    for e in msp.query("TEXT"):
        if camadas is None or e.dxf.layer.upper() in camadas:
            yield e


def _pontos(pl) -> list[tuple[float, float]]:
    if pl.dxftype() == "LWPOLYLINE":
        return [(float(p[0]), float(p[1])) for p in pl.get_points()]
    return [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in pl.vertices]


# --------------------------------------------------------------------------------------------
# Cabo médio (PRO####E.DXF)
# --------------------------------------------------------------------------------------------

@dataclass
class CaboTQS:
    """Um cabo da elevação do TQS, em coordenadas da viga: x a partir da ponta inicial do cabo
    (cm) e ordenada a partir do fundo da viga (cm)."""

    nome: str                                   # "C1"
    quantidade: int                             # "(2X)": cabos iguais a este
    perfil: list[tuple[float, float]]           # cabo médio (x, ordenada)
    estacoes: list[tuple[float, float]]         # ordenadas escritas pelo TQS (x, ordenada)
    altura: float                               # h da viga (cm)
    contorno: list[list[tuple[float, float]]]   # viga e pilares, mesmas coordenadas
    ancoragem_inicio: str                       # "A" (ativa) ou "P" (passiva)
    ancoragem_fim: str
    grupo: str = ""                             # "LONGITUDINAIS" / "TRANSVERSAIS"

    @property
    def comprimento(self) -> float:
        return self.perfil[-1][0] - self.perfil[0][0]

    def ordenada(self, x: float) -> float:
        """Ordenada do cabo médio em x, por interpolação linear no perfil do TQS."""
        p = self.perfil
        if x <= p[0][0]:
            return p[0][1]
        for (xa, ya), (xb, yb) in zip(p, p[1:]):
            if xa <= x <= xb:
                return ya if xb == xa else ya + (yb - ya) * (x - xa) / (xb - xa)
        return p[-1][1]


def _exagero_vertical(msp, y_tit: float | None = None) -> float:
    """D-1766: quanto o desenho do cabo está esticado na vertical: ESC H / ESC V (1:75 na horizontal e 1:50 na
    vertical = 1,5; a elevação do Térreo do OBRA-14). Lê o texto de escala mais perto acima do título do cabo (ou o
    primeiro do desenho); sem escala escrita, ou com as duas iguais, 1."""
    achados = []
    for e in _textos(msp):
        t = e.dxf.text
        mh, mv = ESCALA_H.search(t), ESCALA_V.search(t)
        if mh or mv:
            achados.append((e.dxf.insert.y, e.dxf.insert.x, mh and _num(mh.group(1)), mv and _num(mv.group(1))))
    if not achados:
        return 1.0
    # H e V no mesmo texto ou em textos separados (no Térreo da OBRA-14, «ESC H= 1:75» e, 30 unidades abaixo,
    # «ESC V= 1:50»): cada H vai com o V mais perto na vertical, no mesmo texto ou abaixo dele
    hs = [(y, h) for y, _x, h, _v in achados if h]
    vs = [(y, v) for y, _x, _h, v in achados if v]
    pares = []
    for yh, h in hs:
        abaixo = [(yh - yv, v) for yv, v in vs if yv <= yh + 1e-6]
        if abaixo:
            pares.append((yh, h, min(abaixo)[1]))
    pares.sort(reverse=True)
    if not pares:
        return 1.0
    acima = [p for p in pares if y_tit is not None and p[0] >= y_tit]
    _y, h, v = min(acima) if acima else pares[0]
    return h / v if v > 0 else 1.0


def ler_cabos(caminho: str | Path, camadas: dict | None = None) -> list[CaboTQS]:
    """Lê todos os cabos de um PRO####E.DXF, na ordem em que aparecem (de cima para baixo).
    ``camadas``: papel → camada escolhida na tela (ver ``PAPEIS_CABO``); o que faltar é
    reconhecido no desenho (``detectar_camadas_cabo``)."""
    doc = ezdxf.readfile(str(caminho))
    msp = doc.modelspace()

    cam = camadas_cabo(msp, camadas)
    titulos = sorted(
        ((e.dxf.insert.y, "-".join(nomes_cabos(m.group(1))), int(m.group(2)))
         for e in _textos(msp, cam["titulo"]) if (m := TITULO_CABO.match(e.dxf.text))),
        reverse=True)
    grupos = sorted(((e.dxf.insert.y, e.dxf.text) for e in _textos(msp, cam["grupo"])),
                    reverse=True)
    if not titulos:
        raise ValueError("Nenhum título de cabo (\"C1 (2X)\") na camada "
                         f"{_nomes(cam['titulo'])} do arquivo.")

    polis = [e for e in msp.query("POLYLINE LWPOLYLINE")]
    ordenadas = [e for e in _textos(msp, cam["ordenada"])]
    ancoragens = [e for e in msp.query("INSERT") if e.dxf.name.upper() in ("_ANCAT", "_ANCPA")]

    cabos: list[CaboTQS] = []
    for i, (y_tit, nome, qtd) in enumerate(titulos):
        y_baixo = titulos[i + 1][0] if i + 1 < len(titulos) else float("-inf")

        def dentro(y: float) -> bool:
            return y_baixo < y < y_tit

        def meio(p) -> float:
            """Altura média da polilinha: o contorno pode começar na altura do título."""
            ys = [y for _, y in _pontos(p)]
            return (min(ys) + max(ys)) / 2

        perfis = [p for p in polis if p.dxf.layer.upper() in cam["perfil"] and dentro(meio(p))]
        if len(perfis) != 1:
            raise ValueError(f"{nome}: esperava um perfil de cabo na camada "
                             f"{_nomes(cam['perfil'])}, achei {len(perfis)}. Escolha a layer da "
                             "elevação do cabo em Arquivos do TQS › Layers.")
        perfil = _pontos(perfis[0])
        if perfil[0][0] > perfil[-1][0]:
            perfil.reverse()
        x0 = perfil[0][0]

        # ordenadas escritas: texto girado 90°, alinhado 5 cm à esquerda da estação; a estação é a
        # do vértice do perfil mais próximo de (x do texto + 5)
        est_txt = sorted(((e.dxf.insert.x, _num(e.dxf.text)) for e in ordenadas
                          if dentro(e.dxf.insert.y)), key=lambda t: t[0])
        if not est_txt:
            raise ValueError(f"{nome}: nenhuma ordenada (camada {_nomes(cam['ordenada'])}).")
        # passo das ordenadas escritas: 100 cm no TQS do exemplo, 50 cm em outras configurações
        difs = sorted(round(b[0] - a[0], -1) for a, b in zip(est_txt, est_txt[1:])
                      if b[0] - a[0] > 5)
        passo = max(difs, key=difs.count) if difs else 100.0
        # D-1766: ordenadas desenhadas × k quando a escala vertical é exagerada (ESC H 1:75, ESC V 1:50 → k = 1,5);
        # os textos das ordenadas já estão em cm reais
        k = _exagero_vertical(msp, y_tit)
        # referência do fundo da viga: a ordenada da primeira estação (na ponta inicial)
        y_fundo = perfil[0][1] - est_txt[0][1] * k

        contorno = [[(x - x0, (y - y_fundo) / k) for x, y in _pontos(p)]
                    for p in polis if p.dxf.layer.upper() in cam["contorno"] and dentro(meio(p))]
        # o topo da viga é a linha horizontal longa mais alta do contorno: os pilares podem subir
        # acima dela (exportação com as camadas do escritório), mas são estreitos
        longas = [a[1] for c in contorno for a, b in zip(c, c[1:])
                  if abs(a[1] - b[1]) < 0.01 and abs(a[0] - b[0]) >= 100.0]
        altura = round(max(longas) if longas else max(y for c in contorno for _, y in c), 1)

        prf = [(x - x0, (y - y_fundo) / k) for x, y in perfil]
        estacoes = []
        for xt, o in est_txt:
            xe = xt + 5.0 - x0
            # encaixa na estação inteira do passo ou na ponta, se estiver a até 1 cm
            for cand in (round(xe / passo) * passo, prf[-1][0]):
                if abs(xe - cand) <= 1.0:
                    xe = cand
                    break
            estacoes.append((round(xe, 1), o))

        anc = [(a.dxf.insert.x - x0, a.dxf.name.upper()) for a in ancoragens
               if dentro(a.dxf.insert.y)]
        comp = prf[-1][0]
        ini = fim = "P"
        for xa, nm in anc:
            tipo = "A" if nm == "_ANCAT" else "P"
            if xa < comp / 2:
                ini = tipo
            else:
                fim = tipo

        acima = [(yg, t) for yg, t in grupos if yg >= y_tit]
        grupo = ""
        if acima:   # título de grupo mais próximo acima: "ELEVAÇÃO DOS CABOS LONGITUDINAIS (cm)"
            palavras = min(acima)[1].replace("(cm)", "").split()
            grupo = palavras[-1].upper() if palavras else ""
        cabos.append(CaboTQS(nome, qtd, prf, estacoes, altura, contorno, ini, fim, grupo))
    return cabos


# --------------------------------------------------------------------------------------------
# Tabela de protensão (PRO####T.DXF)
# --------------------------------------------------------------------------------------------

@dataclass
class LinhaProtensao:
    cabo: str
    cordoalhas: int              # cordoalhas por cabo ("2 Ø 12.7")
    diametro: float              # mm
    quantidade: int              # Q: cabos iguais
    comp_unitario: float         # m
    comp_total: float            # m
    ativas: int
    passivas: int
    intermediarias: int
    along_ini: float             # mm
    along_fin: float             # mm

    @property
    def total_cordoalhas(self) -> int:
        return self.cordoalhas * self.quantidade


@dataclass
class TabelaProtensao:
    aco: str
    tipo: str
    linhas: list[LinhaProtensao] = field(default_factory=list)

    def cabo(self, nome: str) -> LinhaProtensao:
        """Linha de um cabo pelo nome da elevação: "C1", ou "C1-C2" para a linha "C1 A C2"."""
        alvo = nomes_cabos(nome)
        for ln in self.linhas:
            if nomes_cabos(ln.cabo) == alvo:
                return ln
        for ln in self.linhas:          # um cabo de um grupo da tabela ("C2" em "C1 A C2")
            grupo = nomes_cabos(ln.cabo)
            if set(alvo) <= set(grupo):
                return _parte_do_grupo(ln, nome, len(alvo) / len(grupo))
        raise KeyError(nome)


def _parte_do_grupo(ln: LinhaProtensao, nome: str, fracao: float) -> LinhaProtensao:
    """A parte de uma linha de grupo da tabela que cabe a `nome` (OBRA-14, 19/12/2026: «C8 A C10», 3 Ø 12.7, Q 9, 27
    ativas, são os cabos de três vigas, 3 cabos de 3 cordoalhas por viga; a V908 lia Q 9 e 27 placas, que não cabiam na
    face 50 × 30). Q, o comprimento total e as ancoragens são repartidos igualmente pelos cabos da linha; uma
    repartição que não dá inteiro devolve a linha do grupo (hipótese conservadora: o que o TQS escreveu)."""
    from dataclasses import replace
    if fracao >= 1.0:
        return ln
    q, at, pa, it = (ln.quantidade * fracao, ln.ativas * fracao, ln.passivas * fracao, ln.intermediarias * fracao)
    if any(abs(v - round(v)) > 1e-6 for v in (q, at, pa, it)):
        return ln
    return replace(ln, cabo=nome.strip().upper(), quantidade=round(q), comp_total=round(ln.comp_total * fracao, 2),
                   ativas=round(at), passivas=round(pa), intermediarias=round(it))


def ler_tabela(caminho: str | Path) -> TabelaProtensao:
    """Lê a tabela de protensão do PRO####T.DXF. As linhas são montadas pelos textos que dividem
    a mesma altura; as colunas, pela ordem da esquerda para a direita."""
    doc = ezdxf.readfile(str(caminho))
    msp = doc.modelspace()
    textos = [(round(e.dxf.insert.y, 2), e.dxf.insert.x, e.dxf.text) for e in _textos(msp)]

    aco = tipo = ""
    for i, (y, x, t) in enumerate(textos):
        if t.strip().upper().startswith("PROTENSÃO: AÇO") or t.strip().upper().startswith("PROTENSAO: ACO"):
            vizinhos = sorted((xx, tt) for yy, xx, tt in textos if yy == y and xx > x)
            aco = vizinhos[0][1].strip() if vizinhos else ""
        if "aderente" in t.lower():
            tipo = t.strip()

    por_linha: dict[float, list[tuple[float, str]]] = {}
    for y, x, t in textos:
        por_linha.setdefault(y, []).append((x, t))

    # colunas pelo cabeçalho: cada valor vai para o título de coluna mais próximo na horizontal
    # (a coluna I fica vazia quando não há ancoragem intermediária)
    nomes = {"CABO": "cabo", "%%C": "cord", "Q": "q", "UNITÁRIO": "unit", "UNITARIO": "unit",
             "TOTAL": "total", "A": "a", "P": "p", "I": "i", "INI": "ini", "FIN": "fin"}
    cab: dict[str, float] = {}
    for y, x, t in sorted(textos, reverse=True):
        chave = nomes.get(t.strip().upper())
        if chave and chave not in cab:
            cab[chave] = x
    if len(cab) < len(set(nomes.values())):
        raise ValueError("Cabeçalho da tabela de protensão incompleto.")

    tab = TabelaProtensao(aco, tipo)
    anterior: tuple[int, float] | None = None
    for y in sorted(por_linha, reverse=True):
        linha = sorted(por_linha[y])
        if not re.match(r"^C\d+", linha[0][1].strip(), re.I):
            continue
        cel: dict[str, str] = {}
        for x, t in linha:
            col = min(cab, key=lambda k: abs(cab[k] - x))
            cel[col] = t
        cord = cel.get("cord", "").strip()
        if cord == '"' and anterior:          # aspas: igual à linha de cima
            n, d = anterior
        else:
            m = CORDOALHAS.match(cord)
            if not m:
                raise ValueError(f"Cordoalhas não reconhecidas: {cord!r}")
            n, d = int(m.group(1)), _num(m.group(2))
        anterior = (n, d)

        def v(k: str) -> float:
            return _num(cel[k]) if k in cel else 0.0

        tab.linhas.append(LinhaProtensao(
            cel["cabo"].strip().upper(), n, d, int(v("q")), v("unit"), v("total"),
            int(v("a")), int(v("p")), int(v("i")), v("ini"), v("fin")))
    if not tab.linhas:
        raise ValueError("Nenhuma linha de cabo na tabela de protensão.")
    return tab


# --------------------------------------------------------------------------------------------
# Armadura passiva (<obra><viga>-ARM-PASSIVA-TQS.dxf)
# --------------------------------------------------------------------------------------------

@dataclass
class VigaPassivaTQS:
    """Viga da armadura passiva. O gabarito daqui é o formato real da viga (Rodrigo, 02/11/2026):
    o contorno que vem junto com o cabo médio no PRO####E nem sempre corresponde a ele."""

    nome: str            # "V503"
    bw: float            # cm
    h: float             # cm
    pilares: list[str]
    caminho: str
    comprimento: float = 0.0                                    # cm, de face externa a face externa
    gabarito: list[tuple[tuple[float, float], tuple[float, float]]] = field(default_factory=list)
    apoios: list[tuple[float, float]] = field(default_factory=list)   # (x inicial, largura) dos pilares
    origem: tuple[float, float] = (0.0, 0.0)   # face inicial e fundo da viga no DXF do TQS
    secao: "SecaoPassiva | None" = None        # ferros e estribo do corte do TQS
    ferros: list["FerroLongitudinal"] = field(default_factory=list)   # elevação, camada 239
    estribos: list["Distribuicao"] = field(default_factory=list)      # elevação, camada 221


@dataclass
class FerroLongitudinal:
    """Posição de barras longitudinais na elevação do TQS (camada 239, dentro da viga): a
    polilinha (x, y) em cm da viga, com as dobras nas pontas como o TQS desenhou."""

    pontos: list[tuple[float, float]]

    @property
    def nivel(self) -> float:
        """y do trecho horizontal mais longo (o corrido da barra)."""
        segs = [(abs(b[0] - a[0]), a[1]) for a, b in zip(self.pontos, self.pontos[1:])
                if abs(b[1] - a[1]) < 1e-6]
        return max(segs)[1] if segs else self.pontos[0][1]


@dataclass
class Distribuicao:
    """Um trecho de estribos da elevação do TQS (camada 221): do primeiro ao último estribo,
    quantidade, diâmetro (mm), espaçamento nominal (cm) e nome da posição."""

    x1: float
    x2: float
    n: int
    diametro: float
    espacamento: float = 0.0
    nome: str = ""

    def posicoes(self) -> list[float]:
        if self.n <= 1:
            return [self.x1]
        return [self.x1 + (self.x2 - self.x1) * i / (self.n - 1) for i in range(self.n)]


@dataclass
class SecaoPassiva:
    """Armadura passiva no corte transversal do TQS, em cm na seção da viga (z da face lateral
    esquerda, y do fundo): barras longitudinais (z, y, raio do símbolo) e estribos (polilinhas)."""

    barras: list[tuple[float, float, float]] = field(default_factory=list)
    estribos: list[list[tuple[float, float]]] = field(default_factory=list)


def _secao(msp, bw: float, h: float) -> SecaoPassiva | None:
    """Corte do TQS: forma na camada 240 (desenhada ampliada; a escala sai da altura h), barras
    nos blocos FERCOR da camada 244 e estribo nas polilinhas da camada 239 dentro da forma (as
    LINEs da 239 são ferros da elevação)."""
    formas = [e for e in msp.query("LWPOLYLINE") if e.dxf.layer == "240"]
    if not formas:
        return None
    pts = [tuple(p[:2]) for p in formas[0].get_points()]
    xmin, ymin = min(p[0] for p in pts), min(p[1] for p in pts)
    esc = (max(p[1] for p in pts) - ymin) / h
    if esc <= 0:
        return None
    # a alma: faces verticais que vão do fundo ao topo; a largura confere com bw
    xs_alma = [x for x in {p[0] for p in pts} if abs(x - xmin - bw * esc) < 0.5]
    dentro = lambda x, y: (xmin - 2 <= x <= xmin + bw * esc + 2 and ymin - 2 <= y <= ymin + h * esc + 2)
    sec = SecaoPassiva()
    for e in msp.query("INSERT"):
        if e.dxf.layer == "244" and e.dxf.name.upper() == "FERCOR":
            x, y = e.dxf.insert.x, e.dxf.insert.y
            if dentro(x, y):
                sec.barras.append((round((x - xmin) / esc, 3), round((y - ymin) / esc, 3),
                                   round(float(e.dxf.xscale) / esc, 3)))
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer == "239":
            q = [tuple(p[:2]) for p in e.get_points()]
            if q and all(dentro(x, y) for x, y in q):
                pol = []
                for x, y in q:                       # sem os vértices repetidos do TQS
                    p = (round((x - xmin) / esc, 3), round((y - ymin) / esc, 3))
                    if not pol or p != pol[-1]:
                        pol.append(p)
                sec.estribos.append(pol)
    if not xs_alma and not sec.barras:
        return None
    return sec


def _gabarito(msp, h: float, camada: str = "0"):
    """Gabarito da elevação: linhas da camada 0 e pilares _CORPIL. O topo da viga é a linha
    horizontal mais longa da camada 0 que tem outra a h abaixo (o fundo); x = 0 na face externa
    do primeiro apoio e y = 0 no fundo da viga."""
    linhas = [((float(e.dxf.start.x), float(e.dxf.start.y)), (float(e.dxf.end.x), float(e.dxf.end.y)))
              for e in msp.query("LINE") if e.dxf.layer.upper() == camada.upper()]
    horiz = [ln for ln in linhas if abs(ln[0][1] - ln[1][1]) < 1e-6]
    topo = None
    for a, b in sorted(horiz, key=lambda ln: -abs(ln[1][0] - ln[0][0])):
        y = a[1]
        if any(abs(c[1] - (y - h)) < 0.01 and abs(d[0] - c[0]) > h for c, d in horiz):
            topo = y
            break
    if topo is None:
        raise ValueError(f"Gabarito da viga (camada {camada}) não encontrado. Escolha a layer do "
                         "gabarito em Arquivos do TQS › Layers.")
    fundo = topo - h
    do_topo = [ln for ln in horiz if abs(ln[0][1] - topo) < 0.01]
    xmin = min(min(a[0], b[0]) for a, b in do_topo)
    xmax = max(max(a[0], b[0]) for a, b in do_topo)
    corpil = [e for e in msp.query("INSERT") if e.dxf.name.upper() == "_CORPIL"]
    pelas_linhas = [] if corpil else _pilares_pelas_linhas(linhas, xmin, xmax, fundo, topo)
    if pelas_linhas:
        # o pilar de extremidade pode subir acima do topo e passar da linha de topo: a viga vai
        # de face externa a face externa dos pilares
        xmin = min(xmin, pelas_linhas[0][0])
        xmax = max(xmax, pelas_linhas[-1][0] + pelas_linhas[-1][1])

    def na_elevacao(ln) -> bool:
        (xa, ya), (xb, yb) = ln
        return (xmin - 0.01 <= min(xa, xb) and max(xa, xb) <= xmax + 0.01
                and fundo - 3 * h <= min(ya, yb) and max(ya, yb) <= topo + 0.01)

    gab = [((xa - xmin, ya - fundo), (xb - xmin, yb - fundo))
           for (xa, ya), (xb, yb) in linhas if na_elevacao(((xa, ya), (xb, yb)))]
    apoios = sorted((float(e.dxf.insert.x) - xmin, float(e.dxf.xscale))
                    for e in corpil
                    if xmin - 0.01 <= e.dxf.insert.x <= xmax + 0.01
                    and fundo - 3 * h <= e.dxf.insert.y <= topo)
    if not apoios:
        apoios = [(round(x - xmin, 1), w) for x, w in pelas_linhas]
    return xmax - xmin, gab, apoios, (xmin, fundo)


def _pilares_pelas_linhas(linhas, xmin: float, xmax: float, fundo: float, topo: float,
                          saida: float = 25.0, largura: tuple[float, float] = (12.0, 200.0),
                          saida_baixo: float = 10.0):
    """Pilares sem o bloco _CORPIL (desenho explodido, padrão do escritório): pares de linhas
    verticais vizinhas que saem do gabarito pelo menos ``saida`` cm para cima do topo (símbolos
    de interrupção e pilares que nascem na viga saem menos) ou ``saida_baixo`` cm para baixo do
    fundo (o apoio da ponta da VP101 sai só 20 cm). Devolve (x absoluto da face esquerda,
    largura); o pilar de extremidade pode estar além da linha de topo."""
    faces = set()
    for (xa, ya), (xb, yb) in linhas:
        if abs(xa - xb) > 0.01 or not xmin - largura[1] <= xa <= xmax + largura[1]:
            continue
        if min(ya, yb) > topo + 0.5 or max(ya, yb) < fundo - 0.5:
            continue                                   # solta, sem tocar a viga
        lado = ("baixo" if min(ya, yb) < fundo - saida_baixo else
                "cima" if max(ya, yb) > topo + saida else "")
        if lado:
            faces.add((round(xa, 1), lado))
    achados = set()
    for lado in ("baixo", "cima"):                     # o pilar pode sair pelos dois lados
        xs, i = sorted(x for x, la in faces if la == lado), 0
        while i + 1 < len(xs):
            if largura[0] <= xs[i + 1] - xs[i] <= largura[1]:
                achados.add((xs[i], round(xs[i + 1] - xs[i], 1)))
                i += 2
            else:
                i += 1
    apoios = []
    for x, w in sorted(achados):                       # o mesmo pilar visto de cima e de baixo
        if not apoios or x >= apoios[-1][0] + apoios[-1][1] - 0.5:
            apoios.append((x, w))
    return apoios


def _ferros(msp, origem, comp: float, h: float, camada: str = "239") -> list[FerroLongitudinal]:
    """Barras longitudinais desenhadas dentro da viga na elevação (LINEs da camada 239), ligadas
    pelas pontas em polilinhas (barra reta ou com as dobras das pontas)."""
    x0, y0 = origem
    segs = []
    for e in msp.query("LINE"):
        if e.dxf.layer.upper() != camada.upper():
            continue
        a = (round(e.dxf.start.x - x0, 3), round(e.dxf.start.y - y0, 3))
        b = (round(e.dxf.end.x - x0, 3), round(e.dxf.end.y - y0, 3))
        if all(-1 <= p[0] <= comp + 1 and -1 <= p[1] <= h + 1 for p in (a, b)) and a != b:
            segs.append([a, b])
    perto = lambda p, q: abs(p[0] - q[0]) < 0.05 and abs(p[1] - q[1]) < 0.05

    def dobra(p, q, r) -> bool:
        """q é canto (as barras não continuam em linha reta por uma emenda desenhada)."""
        return abs((q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])) > 1e-6
    cadeias: list[list[tuple[float, float]]] = []
    while segs:
        c = segs.pop(0)
        mudou = True
        while mudou:
            mudou = False
            for s_ in list(segs):
                for a, b in (s_, s_[::-1]):
                    if perto(c[-1], a) and dobra(c[-2], c[-1], b):
                        c.append(b)
                    elif perto(c[0], b) and dobra(a, c[0], c[1]):
                        c.insert(0, a)
                    else:
                        continue
                    segs.remove(s_)
                    mudou = True
                    break
        cadeias.append(c)
    return [FerroLongitudinal(c) for c in cadeias]


def _distribuicoes(msp, origem) -> list[Distribuicao]:
    """Trechos de estribos da elevação (camada 221): linha horizontal com os traços do primeiro
    e do último estribo; textos logo abaixo (quantidade e diâmetro) e acima (posição e
    espaçamento). Cada texto vai para o trecho de centro mais perto, na mesma faixa de altura."""
    x0, y0 = origem
    linhas = [e for e in msp.query("LINE") if e.dxf.layer == "221"]
    horiz = [e for e in linhas if abs(e.dxf.start.y - e.dxf.end.y) < 1e-6
             and abs(e.dxf.start.x - e.dxf.end.x) > 1]
    verts = [e for e in linhas if abs(e.dxf.start.x - e.dxf.end.x) < 1e-6
             and abs(e.dxf.start.y - e.dxf.end.y) > 1]
    trechos = []
    for e in horiz:
        y = e.dxf.start.y
        xa, xb = sorted((e.dxf.start.x, e.dxf.end.x))
        ticks = sorted({round(v.dxf.start.x, 3) for v in verts if xa <= v.dxf.start.x <= xb
                        and min(v.dxf.start.y, v.dxf.end.y) <= y <= max(v.dxf.start.y, v.dxf.end.y)})
        if len(ticks) >= 2:
            trechos.append({"y": y, "x1": ticks[0], "x2": ticks[-1], "t": []})
    for t in msp.query("TEXT"):
        if t.dxf.layer != "221" or not t.dxf.text.strip():
            continue
        x, y = t.dxf.insert.x, t.dxf.insert.y
        cand = [d for d in trechos if -14 <= y - d["y"] <= 6]
        if cand:
            min(cand, key=lambda d: abs(x - (d["x1"] + d["x2"]) / 2))["t"].append(
                (x, t.dxf.text.strip()))
    out = []
    for d in trechos:
        n = diam = esp = 0
        nome = ""
        for _, txt in sorted(d["t"]):
            if re.fullmatch(r"\d+", txt) and not n:
                n = int(txt)
            elif txt.startswith("%%c") or txt.startswith("Ø"):
                diam = _num(txt.replace("%%c", "").replace("Ø", ""))
            elif txt.upper().startswith("C/"):
                esp = _num(txt[2:])
            elif re.fullmatch(r"N\d+", txt.upper()):
                nome = txt.upper()
        if n and diam:
            out.append(Distribuicao(round(d["x1"] - x0, 3), round(d["x2"] - x0, 3), n, diam,
                                    esp, nome))
    return sorted(out, key=lambda d: d.x1)


def ler_armadura_passiva(caminho: str | Path) -> VigaPassivaTQS:
    """A primeira viga de um DXF de armadura passiva (ver ``ler_vigas_passivas``)."""
    return ler_vigas_passivas(caminho)[0]


def ler_vigas_passivas(caminho: str | Path, camadas: dict | None = None) -> list[VigaPassivaTQS]:
    """Vigas de um DXF de armadura passiva: o arquivo do TQS com as camadas numeradas (uma viga)
    ou a prancha com as camadas do escritório (D33), que pode ter várias vigas. ``camadas``:
    papel → camada escolhida na tela (ver ``PAPEIS_PASSIVA``); o que faltar é reconhecido no
    desenho (``camadas_passiva``)."""
    doc = ezdxf.readfile(str(caminho))
    msp = doc.modelspace()
    escolhidas = {k: v for k, v in (camadas or {}).items() if v}
    if any(e.dxf.layer == "222" for e in msp.query("TEXT")) and not escolhidas.get("titulo"):
        return [_passiva_tqs(msp, str(caminho), escolhidas.get("gabarito") or "0",
                             escolhidas.get("barras") or "239")]
    return _vigas_escritorio(doc, Path(caminho), camadas_passiva(msp, escolhidas))


def _titulos_viga(msp, camada: str) -> list:
    return [e for e in _textos(msp, (camada.upper(),)) if TITULO_VIGA.match(e.dxf.text)]


def camadas_passiva(msp, escolhidas: dict | None = None) -> dict[str, str]:
    """Camadas da prancha de armadura passiva (D74): a escolhida na tela; senão o padrão do
    escritório (TITULOS, TEXTARM, FERROLONG) quando está no desenho; senão o reconhecido pelo
    desenho: título = maior texto "V..." ; gabarito = camada do texto "bw/h" ou a que tem as duas
    linhas horizontais mais longas (topo e fundo); barras = camada com mais linha horizontal
    dentro do gabarito, fora a do gabarito."""
    esc = {k: v.upper() for k, v in (escolhidas or {}).items() if v}
    textos = list(msp.query("TEXT"))
    cams = {e.dxf.layer.upper() for e in msp}
    out = {}
    if esc.get("titulo"):
        out["titulo"] = esc["titulo"]
    elif _titulos_viga(msp, "TITULOS"):
        out["titulo"] = "TITULOS"
    else:
        tit = [e for e in textos if TITULO_VIGA.fullmatch(e.dxf.text.strip().split(" ")[0])]
        out["titulo"] = (max(tit, key=lambda e: float(e.dxf.get("height", 0))).dxf.layer.upper()
                         if tit else "TITULOS")
    if esc.get("gabarito"):
        out["gabarito"] = esc["gabarito"]
    elif "TEXTARM" in cams and _horizontais(msp, "TEXTARM"):
        out["gabarito"] = "TEXTARM"
    else:
        sec = [e.dxf.layer.upper() for e in textos if SECAO.match(e.dxf.text)]
        if sec:
            out["gabarito"] = _mais_comum(sec)[0]
        else:
            def pontos(c):
                tot: dict[float, float] = {}
                for a, b in _horizontais(msp, c):
                    tot[round(a[1], 3)] = tot.get(round(a[1], 3), 0.0) + abs(b[0] - a[0])
                return sum(sorted(tot.values())[-2:])
            out["gabarito"] = max(cams, key=pontos) if cams else "TEXTARM"
    if esc.get("barras"):
        out["barras"] = esc["barras"]
    elif "FERROLONG" in cams:
        out["barras"] = "FERROLONG"
    else:
        # faixas da elevação: entre níveis vizinhos de linha longa do gabarito (topo e fundo, no
        # papel: a viga tem no máximo 4 unidades = 2 m de altura em 1:50); as barras são a
        # camada com mais linha horizontal dentro delas (as barras desenhadas fora do gabarito,
        # nos quadros e detalhes, ficam de fora)
        niveis: dict[float, float] = {}
        for a_, b_ in _horizontais(msp, out["gabarito"]):
            niveis[round(a_[1], 3)] = niveis.get(round(a_[1], 3), 0.0) + abs(b_[0] - a_[0])
        maior = max(niveis.values(), default=0.0)
        ys = sorted(y for y, v in niveis.items() if v >= 0.5 * maior)
        faixas = [(y0, y1) for y0, y1 in zip(ys, ys[1:]) if y1 - y0 <= 4.0]
        tot = {}
        for e in msp.query("LINE"):
            c = e.dxf.layer.upper()
            y = e.dxf.start.y
            if (c not in (out["gabarito"], out["titulo"]) and abs(y - e.dxf.end.y) < 1e-6
                    and any(y0 + 1e-3 < y < y1 - 1e-3 for y0, y1 in faixas)):
                tot[c] = tot.get(c, 0.0) + abs(e.dxf.end.x - e.dxf.start.x)
        out["barras"] = max(tot, key=tot.get) if tot else "FERROLONG"
    return out


def _passiva_tqs(msp, caminho: str, gabarito: str = "0", barras: str = "239") -> VigaPassivaTQS:
    """Identifica a viga de um DXF de armadura passiva do TQS: nome (camada 222), seção "bw/h",
    os pilares de apoio (textos P## da camada 0) e o gabarito da elevação."""
    nomes = [e.dxf.text.strip() for e in _textos(msp, "222")]
    if not nomes:
        raise ValueError("Título da viga (camada 222) não encontrado.")
    secoes = [m for e in _textos(msp, "0") if (m := SECAO.match(e.dxf.text))] or [
        m for e in _textos(msp, gabarito.upper()) if (m := SECAO.match(e.dxf.text))]
    if not secoes:
        raise ValueError("Seção bw/h não encontrada.")
    bw, h = _num(secoes[0].group(1)), _num(secoes[0].group(2))
    pilares = [e.dxf.text.strip() for e in _textos(msp, "0")
               if re.match(r"^P\d+[A-Z]?$", e.dxf.text.strip())]
    comp, gab, apoios, origem = _gabarito(msp, h, gabarito)
    return VigaPassivaTQS(nomes[0], bw, h, pilares, caminho, round(comp, 1), gab, apoios,
                          origem, _secao(msp, bw, h), _ferros(msp, origem, comp, h, barras),
                          _distribuicoes(msp, origem))


# --------------------------------------------------------------------------------------------
# Armadura passiva na prancha do escritório (camadas da D33, desenho em escala de papel)
# --------------------------------------------------------------------------------------------

# Prancha plotada pelo TQS com as camadas do escritório (052-02--VIG-006, 12/11/2026): unidades
# de papel (cm), elevação em 1:50 e cortes em 1:25 (D33), uma ou mais vigas por prancha, título
# na TITULOS, gabarito e textos na TEXTARM, barras dentro do gabarito na FERROLONG, estribos
# distribuídos na LINHACOTA (traços na INDICACAO) e barras dos cortes como círculos da INDICACAO.
ESCALA_ELEVACAO = 50.0
TITULO_VIGA = re.compile(r"^\s*(V[A-Z]*\d+[A-Z]?)\b", re.I)


def _caixa(e):
    try:
        c = bbox.extents([e], fast=True)
    except Exception:          # entidade sem geometria
        return None
    return (c.extmin.x, c.extmin.y, c.extmax.x, c.extmax.y) if c.has_data else None


def _horizontais(ents, camada: str):
    return [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) for e in ents
            if e.dxftype() == "LINE" and e.dxf.layer.upper() == camada
            and abs(e.dxf.start.y - e.dxf.end.y) < 1e-6 and abs(e.dxf.start.x - e.dxf.end.x) > 1e-6]


def _altura_elevacao(ents, x_lim: float, gab: str = "TEXTARM") -> float:
    """Distância entre o topo e o fundo da viga na elevação (unidades do papel): as duas alturas
    com mais linha horizontal do gabarito, mais próximas entre si."""
    tot: dict[float, float] = {}
    for a, b in _horizontais(ents, gab):
        if max(a[0], b[0]) < x_lim:
            tot[round(a[1], 3)] = tot.get(round(a[1], 3), 0.0) + abs(b[0] - a[0])
    if len(tot) < 2:
        raise ValueError(f"Gabarito da elevação (camada {gab}) não encontrado. Escolha a layer "
                         "do gabarito em Arquivos do TQS › Layers.")
    y1 = max(tot, key=tot.get)
    outras = [y for y in tot if y != y1 and tot[y] >= 0.5 * tot[y1]]
    if not outras:
        raise ValueError(f"Fundo da viga na elevação (camada {gab}) não encontrado.")
    return abs(min(outras, key=lambda y: abs(y - y1)) - y1)


def _vigas_escritorio(doc, caminho: Path, cam: dict | None = None) -> list[VigaPassivaTQS]:
    msp = doc.modelspace()
    cam = cam or camadas_passiva(msp)
    titulos = sorted(((e.dxf.insert.y, m.group(1).upper()) for e in _titulos_viga(msp, cam["titulo"])
                      if (m := TITULO_VIGA.match(e.dxf.text))), reverse=True)
    if not titulos:
        raise ValueError(f"Título da viga (camada {cam['titulo']}) não encontrado. Escolha a "
                         "layer do título em Arquivos do TQS › Layers.")
    g = cam["gabarito"]
    caixas = [(e, c) for e in msp if (c := _caixa(e))]
    vigas = []
    for i, (yt, nome) in enumerate(titulos):
        y_inf = titulos[i + 1][0] + 0.9 if i + 1 < len(titulos) else yt - 17.0
        faixa = [(e, c) for e, c in caixas if c[1] >= y_inf and c[3] <= yt + 1.0]
        cortes = sorted((e.dxf.insert.x, e.dxf.insert.y) for e, _ in faixa
                        if e.dxftype() == "TEXT" and e.dxf.layer.upper() in (g, "TITCORTE")
                        and e.dxf.text.strip().upper().startswith("CORTE"))
        x_corte = cortes[0][0] - 0.3 if cortes else float("inf")
        x_max = cortes[-1][0] + 3.5 if cortes else float("inf")
        ents = [e for e, c in faixa if c[2] <= x_max]
        vigas.append(_viga_escritorio(doc, caminho, nome, ents, x_corte, cortes, cam))
    return vigas


def _viga_escritorio(doc, caminho: Path, nome: str, ents, x_corte: float, cortes,
                     cam: dict | None = None):
    E = ESCALA_ELEVACAO
    cam = cam or {"titulo": "TITULOS", "gabarito": "TEXTARM", "barras": "FERROLONG"}
    G, F = cam["gabarito"], cam["barras"]
    elev = [e for e in ents if (c := _caixa(e)) and c[2] < x_corte]
    secoes = [m for e in elev if e.dxftype() == "TEXT" and e.dxf.layer.upper() == G
              and (m := SECAO.match(e.dxf.text))]
    h = _num(secoes[0].group(2)) if secoes else round(_altura_elevacao(elev, x_corte, G) * E, 1)

    # o primeiro corte: forma (alma pelas verticais mais longas), barras e estribo
    corte = None
    if cortes:
        xa = cortes[0][0] - 0.3
        xb = cortes[1][0] - 0.3 if len(cortes) > 1 else xa + 4.0
        yc = cortes[0][1]
        em = [e for e in ents if (c := _caixa(e)) and xa <= c[0] and c[2] <= xb and c[3] <= yc]
        forma = [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) for e in em
                 if e.dxftype() == "LINE" and e.dxf.layer.upper() == G]
        if forma:
            y0 = min(min(a[1], b[1]) for a, b in forma)
            y1 = max(max(a[1], b[1]) for a, b in forma)
            vert = sorted(((abs(b[1] - a[1]), a[0]) for a, b in forma if abs(a[0] - b[0]) < 1e-6),
                          reverse=True)
            xs = sorted({round(x, 4) for _, x in vert[:2]})
            if len(xs) == 2 and y1 > y0:
                corte = (xs[0], y0, xs[1], y1, em)
    bw = _num(secoes[0].group(1)) if secoes else (
        round((corte[2] - corte[0]) / (corte[3] - corte[1]) * h, 1) if corte else 0.0)
    if not bw:
        raise ValueError(f"{nome}: seção bw/h não encontrada no gabarito (camada {G}). Escolha a "
                         "layer do gabarito em Arquivos do TQS › Layers.")

    # desenho da viga em cm (escala real da elevação), com as camadas do escritório: é ele que vai
    # para a prancha da protensão, sem alteração
    vis = ezdxf.new("R2010")
    vis.header["$INSUNITS"] = 5
    imp = Importer(doc, vis)
    imp.import_entities(ents, vis.modelspace())
    imp.finalize()
    escala = Matrix44.scale(E, E, E)
    for e in vis.modelspace():
        try:
            e.transform(escala)
        except (NotImplementedError, AttributeError):
            pass
    marca = hashlib.sha1(f"{caminho.resolve()}|{caminho.stat().st_mtime}|{nome}".encode()).hexdigest()[:10]
    destino = Path(tempfile.gettempdir()) / "vigacalc-passiva" / f"{caminho.stem}-{nome}-{marca}.dxf"
    destino.parent.mkdir(parents=True, exist_ok=True)
    vis.saveas(destino)

    # cópia com as camadas do TQS para a leitura (mesmas regras do arquivo do TQS)
    tqs = ezdxf.new("R2010")
    m = tqs.modelspace()
    tqs.blocks.new("FERCOR")
    m.add_text(nome, dxfattribs={"layer": "222"})
    m.add_text(f"{bw:g}/{h:g}", dxfattribs={"layer": "0"})
    for e in elev:
        tipo, cam = e.dxftype(), e.dxf.layer.upper()
        if tipo == "TEXT" and cam == G and re.match(r"^P\d+[A-Z]?$", e.dxf.text.strip()):
            m.add_text(e.dxf.text.strip(), dxfattribs={"layer": "0", "insert": e.dxf.insert * E})
        segs = []
        if tipo == "LINE":
            segs = [(e.dxf.start, e.dxf.end)]
        elif tipo == "POLYLINE" and cam == G:
            pts = [v.dxf.location for v in e.vertices]
            segs = list(zip(pts, pts[1:]))
        elif tipo == "ARC" and cam == F:                  # dobra: a corda liga as retas
            segs = [(e.start_point, e.end_point)]
        destino_cam = {G: "0", F: "239"}.get(cam) or {"LINHACOTA": "221",
                                                      "INDICACAO": "221"}.get(cam)
        if destino_cam:
            for a, b in segs:
                if cam == "INDICACAO" and abs(a[0] - b[0]) > 1e-6:
                    continue                              # só os traços verticais das distribuições
                m.add_line((a[0] * E, a[1] * E), (b[0] * E, b[1] * E),
                           dxfattribs={"layer": destino_cam})
        if tipo == "TEXT" and cam == "LINHACOTA" and e.dxf.text.strip():
            m.add_text(e.dxf.text.strip(), dxfattribs={"layer": "221", "insert": e.dxf.insert * E})
    if corte:
        x0, y0, x1, y1, em = corte
        m.add_lwpolyline([(x * E, y * E) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))],
                         close=True, dxfattribs={"layer": "240"})
        for e in em:
            if e.dxftype() == "CIRCLE" and e.dxf.layer.upper() == "INDICACAO":
                cx, cy = e.dxf.center.x, e.dxf.center.y
                if x0 - 0.01 <= cx <= x1 + 0.01 and y0 - 0.01 <= cy <= y1 + 0.01:
                    m.add_blockref("FERCOR", (cx * E, cy * E), dxfattribs={
                        "layer": "244", "xscale": e.dxf.radius * E, "yscale": e.dxf.radius * E})
            elif e.dxftype() == "POLYLINE" and e.dxf.layer.upper() == F:
                m.add_lwpolyline([(v.dxf.location.x * E, v.dxf.location.y * E)
                                  for v in e.vertices], dxfattribs={"layer": "239"})
    v = _passiva_tqs(m, str(destino))
    return v


def perfil_na_viga(cabo: CaboTQS, viga: VigaPassivaTQS) -> list[tuple[float, float]]:
    """Cabo médio no gabarito real da viga: alinhado na ponta inicial (x = 0 nas duas) e cortado
    ou prolongado na horizontal até o comprimento da viga, como na prancha 006 (C3: 1149 cm no
    TQS, 1144 cm na viga). Hipótese a confirmar com o Rodrigo (ESPECIFICACAO.md, 2.2)."""
    L = viga.comprimento
    pts = [(x, y) for x, y in cabo.perfil if x < L]
    pts.append((L, cabo.ordenada(L)))
    return pts


# --------------------------------------------------------------------------------------------
# Cabo calculado no VigaCalc (página Protensão)
# --------------------------------------------------------------------------------------------

def cabo_calculado(c: dict) -> tuple[CaboTQS, VigaPassivaTQS]:
    """O cabo dimensionado na página Protensão como um cabo e uma viga "do TQS", para o mesmo
    detalhamento: o cabo médio (x da face inicial, ordenada do fundo, cm), o número de
    cordoalhas e um gabarito retangular bw × h × L com os pilares nos apoios. c: o dicionário
    gravado pela página (nome, bw, h, n, comprimento, perfil, nos, apoios, ativa, livres)."""
    L, h = float(c["comprimento"]), float(c["h"])
    gab = [((0.0, 0.0), (L, 0.0)), ((0.0, h), (L, h)), ((0.0, 0.0), (0.0, h)),
           ((L, 0.0), (L, h))]
    apoios, nomes = [], []
    for j, (xn, (nome, t)) in enumerate(zip(c["nos"], c["apoios"])):
        if (j == 0 and c["livres"][0]) or (j == len(c["nos"]) - 1 and c["livres"][1]):
            continue
        x0 = min(max(xn - t / 2.0, 0.0), L - t)
        apoios.append((x0, float(t)))
        nomes.append(nome)
        gab += [((x0, 0.0), (x0, -40.0)), ((x0 + t, 0.0), (x0 + t, -40.0))]
    perfil = [(float(x), float(y)) for x, y in c["perfil"]]
    est = [(x, y) for x, y in perfil if abs(x / 100.0 - round(x / 100.0)) < 1e-6]
    if est[-1] != perfil[-1]:
        est.append(perfil[-1])
    anc = {"ini": ("A", "P"), "fim": ("P", "A"), "ambas": ("A", "A")}[c["ativa"]]
    cabo = CaboTQS("C1", 1, perfil, est, h, [], anc[0], anc[1], "CALCULADO")
    cabo.cordoalhas = int(c["n"])
    arq = c.get("passiva_dxf")
    if arq and Path(arq).exists():
        # a passiva detalhada pelo motor, no padrão do DXF do TQS: o mesmo caminho da importada
        v = ler_armadura_passiva(arq)
        v.nome = c["nome"]
        return cabo, v
    return cabo, VigaPassivaTQS(c["nome"], float(c["bw"]), h, nomes, "", L, gab, apoios)
