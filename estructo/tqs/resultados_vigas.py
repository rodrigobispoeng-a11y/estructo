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
from datetime import date

from estructo.tqs import texto_de_bytes

PONTOS = 13                     # 0 a 12/12 do vão
_N = r"-?\d+(?:\.\d*)?|-?\.\d+"
_NUM = re.compile(_N)
_DEC = re.compile(r"-?\d+\.\d+")

# VGESFS. «1B», «3B»: vão em balanço (D-2989)
_VIGA_VG = re.compile(r"VIGA\s*[:=]\s*(\d+)\s*-\s*(\S+)")
_VAO_VG = re.compile(rf"^\s+(\d+)B?\s+({_N})\s+({_N})\s+({_N})(?:\s|$)")
_SERIE = re.compile(r"^\s*([QM])\s+M([NX])\.\s*VAO\s*=\s*(\d+)B?\s+(.*)$")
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
_VAO_RG = re.compile(rf"^Vao\s*=\s*(\d+)(B?)\s*/L\s*=\s*({_N})\s*/B\s*=\s*({_N})\s*/H\s*=\s*({_N})")
_M_BAL = re.compile(rf"M\[-\]\s*=\s*({_N})")          # D-2989: o bloco de flexão do balanço
_AS_BAL = re.compile(rf"(?<![A-Za-z])As\s*=\s*({_N})\s*\|?\s*-(S[RT]A[SD])-\s*\[\s*([^\]]*)\]")
_NOS = re.compile(r"N\S*s\s+(M\S*VEIS|FIXOS)", re.IGNORECASE)
_DELTA = re.compile(rf"DeltaE\s*=\s*({_N})\s+DeltaD\s*=\s*({_N})")
_M_SEC = re.compile(rf"M\.\[([-+])\]\s*(?:Max)?\s*=\s*({_N})")
_ABCIS = re.compile(rf"Abcis\.\s*=\s*({_N})")
_AS = re.compile(rf"(?<![A-Za-z])As\s*=\s*({_N})\s*-(S[RT]A[SD])-\s*\[\s*([^\]]*)\]")
_ASL = re.compile(rf"AsL\s*=\s*({_N})")
_XD = re.compile(rf"x/d\s*=\s*({_N})")
# D-2452: espaço livre entre as barras escolhidas (negativo = não cabem na largura; o TQS refaz o d pelo CG das camadas)
_ESP_BAR = re.compile(rf"Esp,bar\s*=\s*({_N})")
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
    esp_bar: float | None = None     # cm, «Esp,bar»: espaço entre as barras escolhidas; < 0 = não cabem (D-2452)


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
    balanco: bool = False            # «Vao= 3B»: só tem o negativo do apoio (D-2989)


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
    data: date | None = None         # do cabeçalho «Projeto: ... dd/mm/aa»
    # D-2120: preenchido por `comparar_vigas.ler_planta` quando o RELGER é mais antigo que a VGESFS (outra rodada)
    outra_rodada: str = ""


# Cabeçalho das listagens do TQS: «  T  Q  S   Projeto:   6   - 04-TIPO_02      11/11/26» (VGESFS, RELGER, V22–V26)
_DATA_CAB = re.compile(r"Projeto:.*?\b(\d{2})/(\d{2})/(\d{2}|\d{4})\s*$")


def data_da_listagem(conteudo: bytes | str) -> date | None:
    """D-2120: a data do cabeçalho da listagem (1ª linha com «Projeto:» e a data no fim), ou None."""
    for linha in texto_de_bytes(conteudo).split("\n")[:40]:
        if m := _DATA_CAB.search(linha.rstrip()):
            d, mes, a = (int(x) for x in m.groups())
            try:
                return date(a + 2000 if a < 100 else a, mes, d)
            except ValueError:
                return None
    return None


def _flexao(texto: str, positivo: bool) -> FlexaoTQS | None:
    mm = _M_SEC.search(texto)
    ma = _AS.search(texto)
    if mm is None and ma is None:
        return None
    m = _f(mm.group(2)) if mm else None
    if m is not None and mm.group(1) == "-":
        m = -abs(m)
    ml, mx, mab, me = _ASL.search(texto), _XD.search(texto), _ABCIS.search(texto), _ESP_BAR.search(texto)
    return FlexaoTQS(m, _f(ma.group(1)) if ma else None, ma.group(2) if ma else "",
                     re.sub(r"\s+", " ", ma.group(3)).strip() if ma else "", _f(ml.group(1)) if ml else None,
                     _f(mx.group(1)) if mx else None, _f(mab.group(1)) if (mab and positivo) else None,
                     _f(me.group(1)) if me else None)


def _flexao_do_balanco(texto: str) -> FlexaoTQS | None:
    """D-2989: o negativo do balanço, num bloco próprio («FLEXAO  | M[-]= 23.76 tf* m | As = 14.11 -SRAS- [3 B 25.0mm]»)."""
    mm, ma = _M_BAL.search(texto), _AS_BAL.search(texto)
    if mm is None and ma is None:
        return None
    ml, mx, me = _ASL.search(texto), _XD.search(texto), _ESP_BAR.search(texto)
    return FlexaoTQS(-abs(_f(mm.group(1))) if mm else None, _f(ma.group(1)) if ma else None, ma.group(2) if ma else "",
                     re.sub(r"\s+", " ", ma.group(3)).strip() if ma else "", _f(ml.group(1)) if ml else None,
                     _f(mx.group(1)) if mx else None, None, _f(me.group(1)) if me else None)


# ESTRIB.LST (CAD/Vigas, «Dimensionamento de vigas ao cisalhamento»): cabeçalho de cada viga, como no V22.13.2
# «       VIGA=   101 - V101        ...       -COBR.SUPER.DIFER.= 0.0 CM -COBR.= 2.0 CM»; o nome é o título do LDF
# («VIGA=   901 - VP201»), como no RELGER. Levantado nas obras reais em 07/12/2026 (D-1214).
_VIGA_ES = re.compile(rf"^\s*VIGA\s*=\s*(\d+)\s*-\s*(\S+).*?-COBR\.SUPER\.DIFER\.\s*=\s*({_N})\s*CM"
                      rf"\s*-COBR\.\s*=\s*({_N})\s*CM", re.IGNORECASE)


@dataclass(frozen=True)
class CobrimentoEstrib:
    numero: int
    nome: str
    cobrimento: float                # cm
    superior_adicional: float = 0.0  # cm, «COBR.SUPER.DIFER.» (o 2º número do «Cob/S» do RELGER)


def ler_estrib_cobrimentos(conteudo: bytes | str) -> dict[str, CobrimentoEstrib]:
    """Cobrimento de cada viga pelo `VIGAS/ESTRIB.LST` (por nome do TQS). O ESTRIB sai completo a cada
    processamento das vigas, enquanto o RELGER pode guardar só a última rodada do CAD/Vigas (D-1214)."""
    saida: dict[str, CobrimentoEstrib] = {}
    for linha in texto_de_bytes(conteudo).split("\n"):
        if m := _VIGA_ES.match(linha):
            saida[m.group(2)] = CobrimentoEstrib(int(m.group(1)), m.group(2), _f(m.group(4)), _f(m.group(3)))
    return saida


def ler_relger(conteudo: bytes | str) -> Relger:
    """Relatório geral de vigas: hipóteses do cabeçalho e, por viga e vão, flexão e cisalhamento."""
    r = Relger(data=data_da_listagem(conteudo))
    viga: VigaRelger | None = None
    vao: VaoRelger | None = None
    estado = ""
    colunas = ["", "", ""]

    def fechar_flexao():
        if vao is not None and vao.balanco and colunas[0]:
            negativo = _flexao_do_balanco(colunas[0])
            if "BAL.ESQ" in colunas[0]:                                  # o apoio fica na ponta de dentro
                vao.direita = negativo
            else:
                vao.esquerda = negativo
        elif vao is not None and any(colunas):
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
            vao = VaoRelger(int(m.group(1)), _f(m.group(3)), _f(m.group(4)), _f(m.group(5)), balanco=bool(m.group(2)))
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
        if vao.balanco and linha.startswith("FLEXAO"):
            estado = "flexao do balanço"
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
        elif estado == "flexao do balanço":
            colunas[0] += " " + linha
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


# --- TEV (transferência de esforços para as vigas) -----------------------------------------------------------------
# T.12b (27/11/2026). `<planta>\VIGAS\PRJ-<nnnn>.TEV` é o arquivo texto que o pórtico espacial ou a grelha grava para
# o TQS-Vigas (docs.tqs.com.br id 3759: «diagramas e reações de apoio da viga», ASCII livre; id 3665: TEV = envoltória
# dos verticais combinados com os horizontais, TEA = só os horizontais). O cabeçalho ($) lista os carregamentos que
# entram na envoltória e os casos multiplicados por GAMAZ; `DEFINE CVPORTICO` indica que os esforços vêm do pórtico
# espacial com a parcela vertical. É daqui que se sabe, sem perguntar ao usuário, se a envoltória das vigas tem vento.
# Conferido no Mod-Padrão (Tipo, V22.13.2): os valores do TEV são os mesmos da VGESFS; o vão k do TEV é o vão k−1 da
# VGESFS (o TEV reserva o 1º para o balanço da esquerda), por isso o casamento é feito pelos valores, não pelo número.
_CARREG_TEV = re.compile(r"^\$\s+(\d+)\s+(\S.*?)\s*$")
_GAMAZ_TEV = re.compile(r"^\$\s+(\d+)\s+(\d*\.\d+)\s*$")
_VIGA_TEV = re.compile(r"^(V\S*)\s*$")
_R_TEV = re.compile(r"^\s+(RMX|RMN)\s+(.*)$")
_VAO_TEV = re.compile(r"^\s+VAO\s+(\d+)\s*$")
_SERIE_TEV = re.compile(r"^\s+([MCN]M[XN])\s+(.*)$")
_VENTO = re.compile(r"VENT|DESAPR", re.IGNORECASE)


@dataclass(frozen=True)
class CarregamentoTEV:
    numero: int
    nome: str              # ELU1/PERMACID/PP+PERM+ACID ...

    @property
    def tem_horizontal(self) -> bool:
        return bool(_VENTO.search(self.nome))


@dataclass
class VaoTEV:
    numero: int            # numeração do TEV
    series: dict[str, tuple[float, ...]] = field(default_factory=dict)   # MMX, MMN, CMX, CMN, NMX, NMN; tf, tf·m


@dataclass
class VigaTEV:
    nome: str
    rmx: tuple[float, ...] = ()
    rmn: tuple[float, ...] = ()
    vaos: list[VaoTEV] = field(default_factory=list)


@dataclass
class Tev:
    portico: bool                                     # DEFINE CVPORTICO presente
    carregamentos: list[CarregamentoTEV] = field(default_factory=list)
    gamaz: dict[int, float] = field(default_factory=dict)
    vigas: dict[str, VigaTEV] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)

    @property
    def origem(self) -> str:
        return "pórtico espacial" if self.portico else "grelha"

    @property
    def tem_horizontal(self) -> bool:
        return any(c.tem_horizontal for c in self.carregamentos)

    @property
    def so_verticais(self) -> bool:
        return bool(self.carregamentos) and not self.tem_horizontal


def ler_tev(conteudo: bytes | str) -> Tev:
    """Lê o TEV. Linhas `$` são comentário (só os carregamentos e o GAMAZ são guardados; o licenciado, nunca);
    séries de 13 valores continuam na linha seguinte quando a linha termina em « -»."""
    tev = Tev(portico=False)
    secao = ""                    # "carreg", "gamaz"
    viga: VigaTEV | None = None
    vao: VaoTEV | None = None
    pendente: tuple[str, list[float]] | None = None   # série que continua na próxima linha

    def guardar(chave: str, vals: list[float]):
        if vao is None:
            return
        if len(vals) != PONTOS:
            tev.avisos.append(f"{viga.nome if viga else '?'}, vão {vao.numero} do TEV: {chave} com {len(vals)} valores")
        vao.series[chave] = tuple(vals)

    for linha in texto_de_bytes(conteudo).split("\n"):
        if pendente is not None:
            chave, vals = pendente
            corpo = linha.rstrip()
            continua = corpo.endswith(" -")
            vals += [_f(x) for x in _NUM.findall(corpo[:-2] if continua else corpo)]
            if continua:
                continue
            pendente = None
            guardar(chave, vals)
            continue
        if linha.startswith("$"):
            if "CARREG" in linha and "OBS" in linha:
                secao = "carreg"
            elif "GAMAZ" in linha:
                secao = "gamaz"
            elif secao == "carreg" and (m := _CARREG_TEV.match(linha)):
                tev.carregamentos.append(CarregamentoTEV(int(m.group(1)), m.group(2)))
            elif secao == "gamaz" and (m := _GAMAZ_TEV.match(linha)):
                tev.gamaz[int(m.group(1))] = _f(m.group(2))
            elif linha.strip() == "$" or "-----" in linha:
                secao = "" if secao == "gamaz" or tev.carregamentos else secao
            continue
        if linha.strip().upper() == "DEFINE CVPORTICO":
            tev.portico = True
            continue
        if (m := _VIGA_TEV.match(linha)):
            viga = VigaTEV(m.group(1))
            tev.vigas[viga.nome] = viga
            vao = None
            continue
        if viga is None:
            continue
        if (m := _R_TEV.match(linha)):
            vals = tuple(_f(x) for x in _NUM.findall(m.group(2)))
            if m.group(1) == "RMX":
                viga.rmx = vals
            else:
                viga.rmn = vals
        elif (m := _VAO_TEV.match(linha)):
            vao = VaoTEV(int(m.group(1)))
            viga.vaos.append(vao)
        elif (m := _SERIE_TEV.match(linha)):
            corpo = m.group(2).rstrip()
            continua = corpo.endswith(" -") or corpo == "-"
            vals = [_f(x) for x in _NUM.findall(corpo[:-1] if continua else corpo)]
            if continua:
                pendente = (m.group(1), vals)
            else:
                guardar(m.group(1), vals)
    if not tev.vigas:
        raise ValueError("TEV sem vigas reconhecidas (é o arquivo de transferência de esforços para vigas do TQS?)")
    return tev


def vao_tev_correspondente(tv: VigaTEV, vg: VaoEsforcosTQS, tol: float = 0.0015) -> VaoTEV | None:
    """O vão do TEV com a mesma envoltória de momento do vão da VGESFS (a numeração dos dois difere)."""
    for v in tv.vaos:
        mmx = v.series.get("MMX", ())
        if len(mmx) == len(vg.m_max) and mmx and all(abs(a - b) <= tol for a, b in zip(mmx, vg.m_max)):
            return v
    return None
