"""V.1c2 / T.12a (pedido do Eng. Rodrigo em 26/11/2026, «ponte com o TQS para facilitar a análise dos resultados"):
leitura dos RESULTADOS de vigas que o TQS grava em texto na pasta `<planta>\\VIGAS` do edifício. Sem Qt.

A ponte Python do escritório (pacote `TQS` 3.0.23 rodando na V22 pelo EAGPPY) lê e grava o modelo e os desenhos e
dispara o processamento em lote (`TQSExec.TaskGlobalProc`), mas não lê resultados: eles estão nas listagens. Só se lê
texto; o cabeçalho com os dados do licenciado (linhas de cliente e endereço) nunca é guardado.

- `VGESFS.LST` (cálculo de esforços solicitantes em vigas): por viga, os vãos (comprimento entre eixos efetivos de
  apoio, largura, altura) e, por vão, a envoltória de esforço cortante e de momento fletor (mínimo e máximo) em 13
  pontos (0, 1/12, ..., 12/12 do vão); as reações de apoio (máxima e mínima) com o nome do apoio. Unidades tf e tf·m.
- `RELGER.LST` (relatório geral de vigas): o fck e o aço, a versão do TQS, o estado dos esforços («Característicos»)
  e, por vão, a flexão nas três seções (negativo à esquerda, positivo máximo com a abscissa, negativo à direita: M,
  As, regime SRAS/SRAD/STAS/STAD, barras escolhidas, x/d) e o cisalhamento por trecho (Vsd, VRd2, modelo I/II, ângulo
  da biela, Asw calculado, mínimo e com torção, estribo escolhido).

Hipótese do TQS confirmada no docs.tqs.com.br (ids 3148, 3156 e 3673, lidos em 27/11/2026): as vigas recebem a
envoltória das combinações ELU1 com os ponderadores divididos pelo «ponderador de referência» (1,4 por padrão) e o
dimensionamento multiplica por 1,4. Por isso a listagem chama os esforços de característicos; o Vsd do RELGER é
1,4 × o Vk da envoltória (conferido no Mod-Padrão: V1, vão 1, 1,981 × 1,4 = 2,77 ≈ 2,78 tf).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from estructo.tqs import texto_de_bytes

PONTOS = 13                     # 0 a 12/12 do vão
_N = r"-?\d+(?:\.\d*)?|-?\.\d+"
_NUM = re.compile(_N)
_DEC = re.compile(r"-?\d+\.\d+")

# VGESFS
_VIGA_VG = re.compile(r"VIGA\s*[:=]\s*(\d+)\s*-\s*(\S+)")
_VAO_VG = re.compile(rf"^\s+(\d+)\s+({_N})\s+({_N})\s+({_N})(?:\s|$)")
_SERIE = re.compile(r"^\s*([QM])\s+M([NX])\.\s*VAO\s*=\s*(\d+)\s+(.*)$")
_APOIO_VG = re.compile(rf"^\s*(\d+)\s+({_N})\s+({_N})\s+({_N})\s+({_N})\s+(\d+)\.\s+(\S+)")

# RELGER
_VERSAO = re.compile(r"\((V[\d.]+)\s*\)")
_FCK = re.compile(r"fck\s*=\s*([\d.]+)\s*kgf/cm2", re.IGNORECASE)
_ACO = re.compile(r"A[cç]o\s*:\s*(CA\s*\d+)", re.IGNORECASE)
_ESTADO = re.compile(r"Esfor\S*os\s+(Caracter\S*|de\s+c\S*lculo)", re.IGNORECASE)
_VIGA_RG = re.compile(r"^Viga\s*=\s*(\d+)\s+(\S+)\s+(.*)$")
_REPET = re.compile(r"Repet\s*=\s*(\d+)")
_COB = re.compile(rf"Cob/S\s*=\s*({_N})")
_RED_V = re.compile(r"Red V Ext\s*=\s*(\w+)")
_FAT_ALT = re.compile(rf"Fat\.Alt\s*=\s*({_N})")
_VAO_RG = re.compile(rf"^Vao\s*=\s*(\d+)\s*/L\s*=\s*({_N})\s*/B\s*=\s*({_N})\s*/H\s*=\s*({_N})")
_NOS = re.compile(r"N\S*s\s+(M\S*VEIS|FIXOS)", re.IGNORECASE)
_DELTA = re.compile(rf"DeltaE\s*=\s*({_N})\s+DeltaD\s*=\s*({_N})")
_M_SEC = re.compile(rf"M\.\[([-+])\]\s*(?:Max)?\s*=\s*({_N})")
_ABCIS = re.compile(rf"Abcis\.\s*=\s*({_N})")
_AS = re.compile(rf"(?<![A-Za-z])As\s*=\s*({_N})\s*-(S[RT]A[SD])-\s*\[\s*([^\]]*)\]")
_ASL = re.compile(rf"AsL\s*=\s*({_N})")
_XD = re.compile(rf"x/d\s*=\s*({_N})")
_CIS = re.compile(rf"({_N})\s*-\s*({_N})\s+({_N})\s+({_N})\s+(I{{1,2}}|\d)\s+({_N})\s+({_N})\s+({_N})\s+({_N})\s+({_N})"
                  rf"\s+({_N})\s+(\d+)\s+({_N})\s+({_N})\s*(.*)$")


def _f(t: str) -> float:
    return float(t)


# --- VGESFS ------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class VaoEsforcosTQS:
    """Um vão da VGESFS. Comprimento entre eixos efetivos de apoio (m); séries com os 13 pontos do vão, tf e tf·m."""
    numero: int
    comprimento: float
    b: float
    h: float
    q_min: tuple[float, ...] = ()
    q_max: tuple[float, ...] = ()
    m_min: tuple[float, ...] = ()
    m_max: tuple[float, ...] = ()

    @property
    def abscissas(self) -> tuple[float, ...]:
        """m, a partir do eixo efetivo do apoio da esquerda."""
        return tuple(self.comprimento * i / (PONTOS - 1) for i in range(PONTOS))


@dataclass(frozen=True)
class ReacaoTQS:
    numero: int
    maxima: float          # tf
    minima: float          # tf
    largura: float         # m, do apoio na direção da viga
    depev: float           # m, do eixo do pilar ao eixo efetivo de apoio
    nome: str              # P1, V3...


@dataclass
class VigaEsforcosTQS:
    numero: int
    nome: str
    vaos: list[VaoEsforcosTQS] = field(default_factory=list)
    reacoes: list[ReacaoTQS] = field(default_factory=list)

    def vao(self, n: int) -> VaoEsforcosTQS | None:
        return next((v for v in self.vaos if v.numero == n), None)


def ler_vgesfs(conteudo: bytes | str) -> tuple[dict[str, VigaEsforcosTQS], list[str]]:
    """Vigas da VGESFS por nome (V1, VE1...) e avisos. Linhas que não são dado (cabeçalho, títulos) são ignoradas."""
    vigas: dict[str, VigaEsforcosTQS] = {}
    avisos: list[str] = []
    atual: VigaEsforcosTQS | None = None
    estado = ""                          # "vaos", "series", "apoios"
    geo: dict[int, tuple[float, float, float]] = {}
    series: dict[tuple[int, str], tuple[float, ...]] = {}

    def fechar():
        if atual is None:
            return
        for n, (comp, b, h) in sorted(geo.items()):
            s = {k: series.get((n, k), ()) for k in ("QN", "QX", "MN", "MX")}
            for k, val in s.items():
                if len(val) != PONTOS:
                    avisos.append(f"{atual.nome}, vão {n}: série {k} com {len(val)} valores (esperados {PONTOS})")
            atual.vaos.append(VaoEsforcosTQS(n, comp, b, h, s["QN"], s["QX"], s["MN"], s["MX"]))
        vigas[atual.nome] = atual

    for linha in texto_de_bytes(conteudo).split("\n"):
        mv = _VIGA_VG.search(linha)
        if mv:
            fechar()
            atual = VigaEsforcosTQS(int(mv.group(1)), mv.group(2))
            geo, series, estado = {}, {}, ""
            continue
        if atual is None:
            continue
        if "VAO" in linha and "COMPRIM" in linha:
            estado = "vaos"
            continue
        if "R.APOIO" in linha:
            estado = "apoios"
            continue
        ms = _SERIE.match(linha)
        if ms:
            estado = "series"
            series[(int(ms.group(3)), ms.group(1) + ms.group(2))] = tuple(_f(x) for x in _DEC.findall(ms.group(4)))
            continue
        if estado == "vaos":
            mg = _VAO_VG.match(linha)
            if mg:
                geo[int(mg.group(1))] = (_f(mg.group(2)), _f(mg.group(3)), _f(mg.group(4)))
            elif linha.strip():
                estado = ""
        elif estado == "apoios":
            ma = _APOIO_VG.match(linha)
            if ma:
                atual.reacoes.append(ReacaoTQS(int(ma.group(1)), _f(ma.group(2)), _f(ma.group(3)), _f(ma.group(4)),
                                               _f(ma.group(5)), ma.group(7)))
            elif linha.strip():
                estado = ""
    fechar()
    if not vigas:
        raise ValueError("VGESFS sem vigas reconhecidas (é a listagem de esforços de vigas do TQS?)")
    return vigas, avisos


# --- RELGER ------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class FlexaoTQS:
    """Uma seção de flexão do RELGER. M em tf·m (com sinal: negativo traciona em cima), As e AsL em cm²."""
    m: float | None
    as_: float | None
    regime: str = ""                 # SRAS, SRAD, STAS, STAD
    barras: str = ""                 # «2 B 12.5mm» como o TQS imprime
    asl: float | None = None
    x_d: float | None = None
    abscissa: float | None = None    # cm, só no positivo


@dataclass(frozen=True)
class TrechoCisalhamentoTQS:
    xi: float                        # cm
    xf: float
    vsd: float                       # tf, de cálculo
    vrd2: float
    modelo: str                      # I ou II
    angulo: float                    # graus
    asw_c: float                     # cm²/m
    asw_min: float
    asw_ct: float                    # cisalhamento + torção
    bitola: float                    # mm
    espacamento: float               # cm
    ramos: int
    as_tirante: float
    as_suspensao: float
    mensagem: str = ""


@dataclass
class VaoRelger:
    numero: int
    comprimento: float               # m
    b: float
    h: float
    nos: str = ""                    # «móveis» ou «fixos»
    delta_e: float | None = None     # redistribuição (δ) no apoio da esquerda e da direita
    delta_d: float | None = None
    esquerda: FlexaoTQS | None = None
    vao: FlexaoTQS | None = None
    direita: FlexaoTQS | None = None
    cisalhamento: list[TrechoCisalhamentoTQS] = field(default_factory=list)


@dataclass
class VigaRelger:
    numero: int
    nome: str
    repeticoes: int | None = None
    cobrimento: float | None = None  # cm
    reducao_v_extremo: str = ""
    fator_alternancia: float | None = None
    vaos: list[VaoRelger] = field(default_factory=list)


@dataclass
class Relger:
    versao: str = ""
    fck_kgf_cm2: float | None = None # como o TQS imprime (250 = C25)
    aco: str = ""
    estado: str = ""                 # «característicos» ou «de cálculo»
    vigas: dict[str, VigaRelger] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)


def _flexao(texto: str, positivo: bool) -> FlexaoTQS | None:
    mm = _M_SEC.search(texto)
    ma = _AS.search(texto)
    if mm is None and ma is None:
        return None
    m = _f(mm.group(2)) if mm else None
    if m is not None and mm.group(1) == "-":
        m = -abs(m)
    ml, mx, mab = _ASL.search(texto), _XD.search(texto), _ABCIS.search(texto)
    return FlexaoTQS(m, _f(ma.group(1)) if ma else None, ma.group(2) if ma else "",
                     re.sub(r"\s+", " ", ma.group(3)).strip() if ma else "", _f(ml.group(1)) if ml else None,
                     _f(mx.group(1)) if mx else None, _f(mab.group(1)) if (mab and positivo) else None)


def ler_relger(conteudo: bytes | str) -> Relger:
    """Relatório geral de vigas: hipóteses do cabeçalho e, por viga e vão, flexão e cisalhamento."""
    r = Relger()
    viga: VigaRelger | None = None
    vao: VaoRelger | None = None
    estado = ""
    colunas = ["", "", ""]

    def fechar_flexao():
        if vao is not None and any(colunas):
            vao.esquerda = _flexao(colunas[0], False)
            vao.vao = _flexao(colunas[1], True)
            vao.direita = _flexao(colunas[2], False)
        colunas[:] = ["", "", ""]

    for linha in texto_de_bytes(conteudo).split("\n"):
        if not r.versao and (mv := _VERSAO.search(linha)) and "RELGER" in linha.replace(" ", ""):
            r.versao = mv.group(1)
        if r.fck_kgf_cm2 is None and (mf := _FCK.search(linha)):
            r.fck_kgf_cm2 = _f(mf.group(1))
            if ma := _ACO.search(linha):
                r.aco = ma.group(1).replace(" ", "-")
            if me := _ESTADO.search(linha):
                r.estado = "característicos" if me.group(1).lower().startswith("caracter") else "de cálculo"
            continue
        if m := _VIGA_RG.match(linha):
            fechar_flexao()
            viga = VigaRelger(int(m.group(1)), m.group(2))
            resto = m.group(3)
            if x := _REPET.search(resto):
                viga.repeticoes = int(x.group(1))
            if x := _COB.search(resto):
                viga.cobrimento = _f(x.group(1))
            if x := _RED_V.search(resto):
                viga.reducao_v_extremo = x.group(1)
            if x := _FAT_ALT.search(resto):
                viga.fator_alternancia = _f(x.group(1))
            r.vigas[viga.nome] = viga
            vao, estado = None, ""
            continue
        if viga is None:
            continue
        if m := _VAO_RG.match(linha):
            fechar_flexao()
            vao = VaoRelger(int(m.group(1)), _f(m.group(2)), _f(m.group(3)), _f(m.group(4)))
            viga.vaos.append(vao)
            estado = ""
            continue
        if vao is None:
            continue
        if not vao.nos and (m := _NOS.search(linha)):
            vao.nos = "móveis" if m.group(1).upper().startswith("M") else "fixos"
        if vao.delta_e is None and (m := _DELTA.search(linha)):
            vao.delta_e, vao.delta_d = _f(m.group(1)), _f(m.group(2))
        if linha.startswith("FLEXAO-"):
            estado = "flexao"
            continue
        if linha.startswith("CISALHAMENTO"):
            fechar_flexao()
            estado = "cis"
            continue
        if linha.startswith("REAC") or linha.startswith("==="):
            fechar_flexao()
            estado = ""
            continue
        if estado == "flexao" and "|" in linha:
            partes = linha.split("|")[1:4]
            for k, p in enumerate(partes):
                colunas[k] += " " + p
        elif estado == "cis":
            m = _CIS.search(linha)
            if m:
                g = m.groups()
                vao.cisalhamento.append(TrechoCisalhamentoTQS(
                    _f(g[0]), _f(g[1]), _f(g[2]), _f(g[3]), "II" if g[4] in ("2", "II") else "I", _f(g[5]),
                    _f(g[6]), _f(g[7]), _f(g[8]), _f(g[9]), _f(g[10]), int(g[11]), _f(g[12]), _f(g[13]),
                    g[14].strip()))
    fechar_flexao()
    if not r.vigas:
        raise ValueError("RELGER sem vigas reconhecidas (é o relatório geral de vigas do TQS?)")
    return r
