"""T.12d (27/11/2026): leitores das listagens de RESULTADOS de fundações do TQS. Só leitura, sem Qt.

- `FUNDAC\\BLOCO.LST` (CAD/Fundações, «Dimensionamento de blocos»): por bloco, o nome, o tipo (Retang./Polign.), os
  carregamentos principais (caso de dimensionamento «Dim», de reação mínima «Rmin» e de tração na estaca «TEst», com
  Nk, Mxk, Myk em tf e tf·m), a geometria (estacas, φ, Xbl, Ybl, altura, em cm), as cargas do dimensionamento (FN,
  FEq, Fmx = FEq/estacas, Fmn em tf), as bielas e as armaduras (Prin.X/Y, Susp.X/Y, P.Estr, Laterl: As em cm² =
  n {φ C/ s}, (d) distribuída ou (c) concentrada). Método: bielas de Blévot (blocos rígidos).
- `ESPACIAL\\PORLID.TXT` (Pórtico-TQS, cargas na fundação, separado por tabulação, vírgula decimal): por elemento de
  fundação, os extremos (máx e mín de FX, FY, FZ, MX, MY, MZ) da envoltória «ELU2 · Pilares e fundações», cada um com
  os seis esforços concomitantes (Fz, Fx, Fy, Mx, My, Mz) em tf e tf·m. No Mod-Padrão, FZ máx de cada bloco é o Nk do
  caso «Dim» da BLOCO.LST (B1: 41,71 tf nas duas): o TQS passa à fundação as combinações sem majorar.

- `FUNDAC\\DIMSAP.LST` (CAD/Fundações, «Dimensionamento» de sapatas; D-1884): por sapata («Sapata: S1», ou «S1/S2/S6/S7»
  nas repetições), a tabela «Armaduras Calculadas [tf.m, cm2]» com uma linha por sentido (X, Y): Msd, Mdmin, As,calc,
  As,calc,corr, Area,sec, As,min,rho, As,min,crit e As,det («área de armadura utilizada para o detalhamento», a
  necessária antes da escolha das barras, cm² na largura toda). O sentido X é o das barras paralelas a X (a Area,sec
  do X é a da seção cortada na largura Ysap).

O cabeçalho do licenciado não é guardado.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from estructo.tqs.resultados_pilares import ler_texto  # noqa: F401  (mesma leitura cp1252)


@dataclass(frozen=True)
class CasoBloco:
    caso: int
    papel: str                       # «Dim», «Rmin», «TEst»
    nk_tf: float
    mxk_tfm: float
    myk_tfm: float


@dataclass(frozen=True)
class ArmaduraBloco:
    nome: str                        # «Prin.X», «Susp.Y», «P.Estr», «Laterl»
    as_cm2: float
    n: int
    bitola_mm: float
    s_cm: float
    distribuicao: str                # «d» distribuída, «c» concentrada

    @property
    def texto(self) -> str:
        b = f"{self.bitola_mm:g}".replace(".", ",")
        return f"{self.n} ø{b} c/{f'{self.s_cm:g}'.replace('.', ',')}"


@dataclass
class BlocoTQS:
    numero: int
    nome: str
    tipo: str
    casos: list[CasoBloco] = field(default_factory=list)
    estacas: int | None = None
    phi_estaca_cm: float | None = None
    xbl_cm: float | None = None
    ybl_cm: float | None = None
    altura_cm: float | None = None
    fn_tf: float | None = None
    feq_tf: float | None = None
    fmx_tf: float | None = None
    fmn_tf: float | None = None
    armaduras: list[ArmaduraBloco] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    ceb_fip: bool = False            # D-2444: 7 a 24 estacas pelo «MÉTODO CEB-FIP»; o Prin. é o total da direção


_BLOCO = re.compile(r"^BLOCO:\s*(\d+)\s*-\s*(\S+)\s+(\S+)")
_CASO = re.compile(r"^\|\s*(\d+)\((\w+)\s*\)\|\s*(-?[\d.]+)\|\s*(-?[\d.]+)\|\s*(-?[\d.]+)\|")
_ARM = re.compile(r"(Prin\.\s?[XY]?|Susp\.\s?[XY]?|P\.Estr|Laterl)\s*:\s*([\d.]+)\s*=\s*(\d+)\s*\{\s*([\d.]+)\s*C/\s*"
                  r"([\d.]+)\((\w)\)")


def _num(rotulo: str, linha: str) -> float | None:
    m = re.search(re.escape(rotulo) + r"\s*=\s*(-?[\d.]+)", linha)
    return float(m.group(1)) if m else None


def ler_bloco_lst(texto: str) -> dict[str, BlocoTQS]:
    saida: dict[str, BlocoTQS] = {}
    atual: BlocoTQS | None = None
    aviso: list[str] | None = None
    for linha in texto.splitlines():
        m = _BLOCO.match(linha)
        if m:
            atual = BlocoTQS(int(m.group(1)), m.group(2), m.group(3).rstrip("."))
            saida[atual.nome] = atual
            aviso = None
            continue
        if atual is None:
            continue
        mc = _CASO.match(linha)
        if mc:
            atual.casos.append(CasoBloco(int(mc.group(1)), mc.group(2), float(mc.group(3)), float(mc.group(4)),
                                         float(mc.group(5))))
            continue
        if "Estacas=" in linha:
            m2 = re.search(r"Estacas=\s*(\d+)\s+fi\s*=\s*([\d.]+)", linha)
            if m2:
                atual.estacas, atual.phi_estaca_cm = int(m2.group(1)), float(m2.group(2))
        for rot, attr in (("Xbl", "xbl_cm"), ("Ybl", "ybl_cm"), ("Alt", "altura_cm"), ("FN", "fn_tf"),
                          ("FEq", "feq_tf"), ("Fmx", "fmx_tf"), ("Fmn", "fmn_tf")):
            if getattr(atual, attr) is None:
                v = _num(rot, linha)
                if v is not None:
                    setattr(atual, attr, v)
        for a in _ARM.finditer(linha):
            atual.armaduras.append(ArmaduraBloco(a.group(1).replace(" ", ""), float(a.group(2)), int(a.group(3)),
                                                 float(a.group(4)), float(a.group(5)), a.group(6)))
        if "CEB-FIP]" in linha:
            atual.ceb_fip = True
        corpo = linha.strip("|").strip()
        if corpo.startswith("AVISO:"):
            aviso = [corpo]
            atual.avisos.append(corpo)
        elif aviso is not None and linha.startswith("|") and corpo and not set(corpo) <= set(".-"):
            atual.avisos[-1] += " " + corpo
        else:
            aviso = None
    return saida


@dataclass(frozen=True)
class CargaFundacao:
    """Extremos de FZ da envoltória ELU2 do TQS num elemento de fundação (tf), com os momentos concomitantes."""
    elemento: str
    fz_max: float
    fz_min: float
    concomitantes_max: tuple[float, ...]    # Fz Fx Fy Mx My Mz no FZ máx
    concomitantes_min: tuple[float, ...]


def _f(t: str) -> float:
    return float(t.strip().replace(",", "."))


def ler_porlid(texto: str) -> dict[str, CargaFundacao]:
    """{elemento: CargaFundacao}. Colunas em grupos de seis (Fz Fx Fy Mx My Mz) na ordem do cabeçalho; o FZ MAX e o
    FZ MIN são achados pelo cabeçalho, não pela posição."""
    linhas = [x for x in texto.splitlines() if x.strip()]
    if not linhas:
        return {}
    cab = [c.strip() for c in linhas[0].split("\t")[1:]]
    grupos = [i // 6 for i, c in enumerate(cab) if c and c != "-"]
    titulos = [c for c in cab if c and c != "-"]
    try:
        g_max = grupos[next(i for i, t in enumerate(titulos) if t.upper().startswith("FZ MAX"))]
        g_min = grupos[next(i for i, t in enumerate(titulos) if t.upper().startswith("FZ MIN"))]
    except StopIteration:
        raise ValueError("PORLID sem as colunas FZ MAX e FZ MIN") from None
    saida = {}
    for linha in linhas[2:]:
        partes = linha.split("\t")
        nome = partes[0].strip()
        vals = [p for p in partes[1:] if p.strip()]
        if not nome or len(vals) < 6 * (max(g_max, g_min) + 1):
            continue
        cmax = tuple(_f(v) for v in vals[6 * g_max:6 * g_max + 6])
        cmin = tuple(_f(v) for v in vals[6 * g_min:6 * g_min + 6])
        saida[nome] = CargaFundacao(nome, cmax[0], cmin[0], cmax, cmin)
    return saida


@dataclass(frozen=True)
class AcoSapata:
    """Uma linha da tabela «Armaduras Calculadas» da DIMSAP.LST (cm²; momentos em tf·m)."""
    sentido: str                     # «X» ou «Y»: barras paralelas a X / a Y
    msd_tfm: float
    as_calc: float
    as_calc_corr: float
    as_min_rho: float
    as_min_crit: float
    as_necessaria: float             # As,det da tabela calculada: a área que vai ao detalhamento
    md_min_tfm: float = 0.0          # Mdmin da seção; As,calc é a do maior entre Msd e Mdmin (D-2499)


@dataclass
class SapataTQS:
    nome: str                        # o rótulo da listagem («S1/S2/S6/S7» nas repetições)
    aco: dict[str, AcoSapata] = field(default_factory=dict)

    @property
    def nomes(self) -> tuple[str, ...]:
        return tuple(n for n in self.nome.split("/") if n)


_SAPATA = re.compile(r"^\s*Sapata:\s*(\S+)")
_ACO_SAP = re.compile(r"^\s*([XY])\s+" + r"\s+".join([r"(-?[\d.]+)"] * 8) + r"\s*$")


def ler_dimsap(texto: str) -> dict[str, SapataTQS]:
    """{nome: SapataTQS}; uma sapata repetida («S1/S2») entra com cada nome, os dois apontando o mesmo resultado."""
    saida: dict[str, SapataTQS] = {}
    atual: SapataTQS | None = None
    na_tabela = False
    for linha in texto.splitlines():
        m = _SAPATA.match(linha)
        if m:
            atual = SapataTQS(m.group(1))
            for n in atual.nomes:
                saida[n] = atual
            na_tabela = False
            continue
        if atual is None:
            continue
        if "Armaduras Calculadas" in linha:
            na_tabela = True
            continue
        if na_tabela:
            if "Armaduras Detalhadas" in linha or linha.startswith("---"):
                na_tabela = False
                continue
            ma = _ACO_SAP.match(linha)
            if ma:
                v = [float(ma.group(i)) for i in range(2, 10)]
                # colunas: Msd, Mdmin, As,calc, As,calc,corr, Area,sec, As,min,rho, As,min,crit, As,det
                atual.aco[ma.group(1)] = AcoSapata(ma.group(1), v[0], v[2], v[3], v[5], v[6], v[7], v[1])
    return saida


__all__ = ["AcoSapata", "ArmaduraBloco", "BlocoTQS", "CargaFundacao", "CasoBloco", "SapataTQS", "ler_bloco_lst",
           "ler_dimsap", "ler_porlid"]
