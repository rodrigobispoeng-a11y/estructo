"""T.12c (27/11/2026): leitores das listagens de RESULTADOS de pilares do TQS. Só leitura, sem Qt.

Três listagens de texto da pasta do edifício (a ponte Python do escritório não lê resultados):
- `PILAR\\SELEC.LST` (TQS-Pilar, «Seleção automática de bitolas»): por pilar e lance, a seção, o número de ferros e a
  bitola escolhidos, As, taxa, estribo e espaçamento, pilar-parede, fck, cobrimento, tensão, λ máximo, ν e o método
  da 2ª ordem; o lance não dimensionado vem com «*** AVISO *** LANCE SEM DIM».
- `PILAR\\LISPIL.LST` (TQS-Pilar, «Listagem dos resultados por pilar»): por lance, as bitolas que passam (a primeira é
  a escolhida), o ASnec de cada uma, o λ limite (LBDALM) e o λ, e o esforço de cálculo que selecionou a armadura
  (FNd em tf, Mxd e Myd em tf·cm, caso do pórtico e combinação); embaixo, os critérios do lance (cobrimento, fck, γs,
  γc, As máx e mín, γ dos efeitos). Nota A do TQS: esse esforço é o primeiro que pediu a armadura, não
  necessariamente o maior.
- `ESPACIAL\\CARPIL.LST` (Pórtico-TQS, «Relatório de esforços de pórtico em vigas e pilares»): caso 1 do pórtico
  (todas as cargas verticais permanentes e acidentais juntas, característico), por pilar e piso, My, Mz e N no início
  (topo) e no fim (base) de cada barra, em tf·m e tf; um piso pode ter mais de uma barra (nó intermediário). O início
  é o topo: o N cresce do início ao fim com o peso próprio do lance (no Mod-Padrão, P1 20 × 50 com 3,00 m:
  3,23 − 2,48 = 0,75 tf = 0,20·0,50·3,00·2,5).

Lances numerados de baixo para cima (L. 1 nasce na fundação), como no TQS. O cabeçalho do licenciado não é guardado.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ENCODING = "cp1252"


def ler_texto(caminho) -> str:
    return Path(caminho).read_bytes().decode(ENCODING, errors="replace")


def _f(t: str) -> float | None:
    try:
        return float(t.strip())
    except ValueError:
        return None


# --- SELEC.LST ---------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LanceSelec:
    numero: int
    titulo: str
    b_cm: float | None
    h_cm: float | None
    secao: str                       # «20 × 50» ou o nome da seção qualquer
    n_ferros: int | None
    bitola_mm: float | None
    as_cm2: float | None
    taxa_pct: float | None
    estribo_mm: float | None
    s_cm: float | None
    pilar_parede: str                # «S», «N» ou «S*»
    fck_mpa: float | None
    cobrimento_cm: float | None
    tensao_kgf_cm2: float | None
    lambda_max: float | None
    ni: float | None
    metodo: str                      # «ELOL KAPA», «ELZD N,M,1/r»...
    dimensionado: bool = True


_SELEC_PILAR = re.compile(r"^PILAR:\s*(\S+)")
_SELEC_LANCE = re.compile(r"^\s*(\d+)\s{2}(.{14})\s+(.+)$")
_SECAO_RET = re.compile(r"^([\d.]+)x\s*([\d.]+)\s+(.*)$")


def ler_selec(texto: str) -> dict[str, list[LanceSelec]]:
    """{pilar: [lances de baixo para cima]}."""
    saida: dict[str, list[LanceSelec]] = {}
    atual = None
    for linha in texto.splitlines():
        m = _SELEC_PILAR.match(linha)
        if m:
            atual = saida.setdefault(m.group(1), [])
            continue
        if atual is None:
            continue
        m = _SELEC_LANCE.match(linha)
        if not m or not m.group(1).isdigit():
            continue
        numero, titulo, resto = int(m.group(1)), m.group(2).strip(), m.group(3)
        r = _SECAO_RET.match(resto.strip())
        if r:
            b, h, resto = _f(r.group(1)), _f(r.group(2)), r.group(3)
            secao = f"{b:g} × {h:g}"
        elif resto.strip().startswith("'"):             # D-1882: seção com nome entre aspas («'013 '», com espaço)
            q = resto.strip()
            fim = q.find("'", 1)
            if fim < 0:
                continue
            b = h = None
            secao, resto = q[1:fim].strip(), q[fim + 1:]
        else:                                           # seção qualquer: o nome e a área
            partes = resto.split()
            if len(partes) < 2:
                continue
            b = h = None
            secao, resto = partes[0], " ".join(partes[1:])
        tk = resto.split()
        if "AVISO" in resto:                           # «-- -- N N*** AVISO *** LANCE SEM DIM N 25.0 2.5 138.0 79. ...»
            depois = resto.split("SEM DIM", 1)[1].split() if "SEM DIM" in resto else []
            vals = depois + [""] * 7
            atual.append(LanceSelec(numero, titulo, b, h, secao, None, None, None, None, None, None, vals[0],
                                    _f(vals[1]), _f(vals[2]), _f(vals[3]), _f(vals[4]), _f(vals[5]),
                                    " ".join(depois[6:]), dimensionado=False))
            continue
        # área NFer Bitola PDDx PDDy As Taxa Estr C/ PP fck Cobr T Lbd Ni 2OrdM...
        if len(tk) < 15:
            continue
        atual.append(LanceSelec(numero, titulo, b, h, secao, int(float(tk[1])), _f(tk[2]), _f(tk[5]), _f(tk[6]),
                                _f(tk[7]), _f(tk[8]), tk[9], _f(tk[10]), _f(tk[11]), _f(tk[12]), _f(tk[13]),
                                _f(tk[14]), " ".join(tk[15:])))
    for lances in saida.values():
        lances.sort(key=lambda la: la.numero)
    return saida


# --- LISPIL.LST --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class CriteriosLance:
    cobrimento_cm: float
    fck_mpa: float
    gama_s: float
    gama_c: float
    as_max_pct: float
    as_min_pct: float
    gama_n: tuple[float, ...] = ()   # GmapN GmapM GmavN Gmavm


@dataclass
class LanceLispil:
    numero: int
    b_cm: float | None = None
    h_cm: float | None = None
    bitolas: list[tuple[float, float, float | None]] = field(default_factory=list)   # (bitola, As, ASnec) em mm e cm²
    lambda_lim: float | None = None
    lambda_: float | None = None
    nd_tf: float | None = None
    mxd_tfcm: float | None = None
    myd_tfcm: float | None = None
    caso: int | None = None
    combinacao: int | None = None
    observacao: str = ""             # «EFEITOS LOCALIZADOS: ESF PÓRTICO ESPACIAL», «LANCE NAO DIMENSIONADO»...
    criterios: CriteriosLance | None = None
    as_nec_asfocs: dict[float, float] = field(default_factory=dict)   # D-1885: {bitola: As nec.} da ASFOCS, cm²
    # D-2453: (Nb, NbH, NbB) do arranjo escolhido (a linha do «L.»): Nb barras, NbH em cada face de lado H (cantos
    # incluídos) e NbB intermediárias em cada face de lado B; o «As nec.» do TQS é o desse arranjo
    arranjo: tuple[int, int, int] | None = None
    estribo_mm: float | None = None  # BITE da linha do «L.» (D-2453, rev. 26/12/2026)

    @property
    def dimensionado(self) -> bool:
        return bool(self.bitolas)

    @property
    def as_nec_cm2(self) -> float | None:
        """ASnec da bitola escolhida (a primeira); None no pilar-parede (o TQS não imprime)."""
        return self.bitolas[0][2] if self.bitolas else None


_LIS_PILAR = re.compile(r"^\s*PILAR:\s*(\S+)")
_LIS_CASO = re.compile(r"CASO P\S+\s*=\s*(\d+)\s*\(COMBINA\S+\s*=\s*(\d+)\)")


def _bitola_da_linha(campos: list[str]) -> tuple[float, float, float | None] | None:
    # BITL BITE Nb NbH NbB AS RO [ASnec]
    if len(campos) < 7:
        return None
    vals = [_f(c) for c in campos]
    if None in vals[:7]:
        return None
    return vals[0], vals[5], vals[7] if len(vals) > 7 else None


def ler_lispil(texto: str) -> dict[str, list[LanceLispil]]:
    """{pilar: [lances de baixo para cima]}."""
    saida: dict[str, list[LanceLispil]] = {}
    lances = None
    atual: LanceLispil | None = None
    esperar_criterios = False
    for linha in texto.splitlines():
        m = _LIS_PILAR.match(linha)
        if m:
            lances = saida.setdefault(m.group(1), [])
            atual = None
            continue
        if lances is None or not linha.startswith("|"):
            continue
        partes = linha.split("|")
        corpo = partes[1] if len(partes) > 1 else ""
        if corpo.startswith("L."):
            m2 = re.match(r"L\.\s*(\d+)\s*(.*)$", corpo)
            atual = LanceLispil(int(m2.group(1)))
            lances.append(atual)
            resto = m2.group(2)
            if "AVISO" in resto or "NAO DIMENS" in resto:
                atual.observacao = "lance não dimensionado"
                continue
            tk = resto.split()
            # B H ROS SEL BITL BITE Nb NbH NbB AS RO ASnec
            if len(tk) >= 11:
                atual.b_cm, atual.h_cm = _f(tk[0]), _f(tk[1])
                bt = _bitola_da_linha(tk[4:])
                if bt:
                    atual.bitolas.append(bt)
                    atual.estribo_mm = _f(tk[5])
                    nbs = [_f(x) for x in tk[6:9]]
                    if None not in nbs and all(float(x).is_integer() for x in nbs):
                        atual.arranjo = tuple(int(x) for x in nbs)
            meio = partes[2].split() if len(partes) > 2 else []
            if len(meio) >= 2:
                atual.lambda_lim, atual.lambda_ = _f(meio[0]), _f(meio[1])
            direita = partes[3] if len(partes) > 3 else ""
            nums = [_f(x) for x in direita.split()]
            if len(nums) == 3 and None not in nums:
                atual.nd_tf, atual.mxd_tfcm, atual.myd_tfcm = nums
            elif direita.strip():
                atual.observacao = direita.strip()
            continue
        if atual is None:
            continue
        mc = _LIS_CASO.search(linha)
        if mc:
            atual.caso, atual.combinacao = int(mc.group(1)), int(mc.group(2))
        if "Cobrimento[cm]" in corpo:
            esperar_criterios = True
            continue
        if esperar_criterios:
            esperar_criterios = False
            v = [_f(x) for x in corpo.split()]
            if len(v) >= 6 and None not in v[:6]:
                atual.criterios = CriteriosLance(*v[:6], tuple(x for x in v[6:] if x is not None))
            continue
        tk = corpo.split()
        if atual.bitolas and tk and len(tk) >= 7 and not corpo.lstrip().startswith(("VALORES", "TipoAço")):
            bt = _bitola_da_linha(tk)
            if bt:
                atual.bitolas.append(bt)
    for ls in saida.values():
        ls.sort(key=lambda la: la.numero)
    return saida


# --- ASFOCS.LST --------------------------------------------------------------------------------------------------------
# D-1885: `PILAR\\NNNN\\ASFOCS.LST` (TQS-Pilar, «Relat. de Dimensionamento de pilares»): por pilar e lance, cada bitola
# tentada com o As efetivo do arranjo e o «As nec.», o aço NECESSÁRIO calculado (contínuo); a bitola pode vir em mais
# de uma linha (alternativas de arranjo) e uma linha pode trazer observação à direita («* Bit 25.0 > 1/8 ...»).
_ASF_PILAR = re.compile(r"^\s*Pilar:\s*(\S+)")
_ASF_LANCE = re.compile(r"^\s+(?:\d+\s+)?(\d+)\s+(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)(?:\s+Se\S+:.*)?\s*$")   # VI.11g5: seção qualquer (L, U, T) traz «Seção: nome»
_ASF_BITOLA = re.compile(r"^\s{20,}(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)(?:\s|$)")


def ler_asfocs(texto: str) -> dict[str, dict[int, dict[float, float]]]:
    """{pilar: {lance: {bitola (mm): As nec. (cm²)}}}.
    VI.11d2b (D-2402, EST-OP-TRANS-5, P16 a P19 20 × 20 nascendo na laje): a mesma bitola com o MESMO As efetivo vem em
    duas linhas, a 1ª com o As,mín (0,4 %·400 = 1,6) e a 2ª com o necessário (4,7; a LISPIL dá ASnec 4,74 na mesma
    bitola); nos pilares comuns as duas são iguais. Mesmo arranjo: fica o MAIOR. Arranjos diferentes da mesma bitola
    (As efetivo diferente): o menor dos necessários de cada arranjo (D-1885)."""
    saida: dict[str, dict[int, dict[float, float]]] = {}
    lances = None
    atual: dict[float, float] | None = None
    arranjos: dict[float, dict[float, float]] = {}
    for linha in texto.splitlines():
        m = _ASF_PILAR.match(linha)
        if m:
            lances = saida.setdefault(m.group(1), {})
            atual = None
            continue
        if lances is None:
            continue
        m = _ASF_LANCE.match(linha)
        if m:
            atual = lances.setdefault(int(m.group(1)), {})
            arranjos = {}
            continue
        m = _ASF_BITOLA.match(linha)
        if m and atual is not None:
            bit, efet, nec = float(m.group(1)), float(m.group(2)), float(m.group(3))
            por_efet = arranjos.setdefault(bit, {})
            por_efet[efet] = max(nec, por_efet.get(efet, nec))
            atual[bit] = min(por_efet.values())
    return saida


# --- CARPIL.LST --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class BarraCarpil:
    piso: int
    barra: int
    caso: int
    my_ini: float                    # tf·m, sistema local do pórtico
    mz_ini: float
    n_ini: float                     # tf, compressão positiva (topo da barra)
    my_fim: float
    mz_fim: float
    n_fim: float                     # tf (base da barra)


@dataclass(frozen=True)
class PisoCarpil:
    """O lance do pilar no piso (uma ou mais barras): N no topo (início da barra de cima) e na base (fim da de baixo),
    o maior |My| e |Mz| das pontas; caso 1 (verticais), característico, tf e tf·m."""
    piso: int
    barras: tuple[BarraCarpil, ...]

    @property
    def n_topo(self) -> float:
        return min(self._com_peso(), key=lambda b: b.n_ini).n_ini

    def _com_peso(self) -> tuple[BarraCarpil, ...]:
        # a barra sem peso (N igual nas duas pontas) embaixo do lance 1 liga o pé do pilar ao apoio da fundação e
        # recebe as cargas do baldrame (Mod-Padrão: P1 33,77 → 36,78 tf); o lance em si são as barras com peso
        return tuple(b for b in self.barras if b.n_fim - b.n_ini > 1e-6) or self.barras

    @property
    def n_base(self) -> float:
        """N no pé do lance (fim da barra de baixo com peso próprio)."""
        return max(self._com_peso(), key=lambda b: b.n_fim).n_fim

    @property
    def n_apoio(self) -> float | None:
        """N abaixo da barra sem peso do lance 1 (no apoio da fundação), quando ela existe."""
        sem = [b for b in self.barras if b not in self._com_peso()]
        return max(b.n_fim for b in sem) if sem else None

    @property
    def my_max(self) -> float:
        return max(max(abs(b.my_ini), abs(b.my_fim)) for b in self.barras)

    @property
    def mz_max(self) -> float:
        return max(max(abs(b.mz_ini), abs(b.mz_fim)) for b in self.barras)


_CARPIL_PILAR = re.compile(r"^([A-Za-z][\w-]*)\s*$")


def ler_carpil(texto: str) -> dict[str, list[PisoCarpil]]:
    """{pilar: [pisos de baixo para cima]}; só o caso 1 (o único que a listagem traz)."""
    em_pilares = False
    saida: dict[str, dict[int, list[BarraCarpil]]] = {}
    atual = None
    for linha in texto.splitlines():
        if "Esfor" in linha and "pilares" in linha:
            em_pilares = True
            continue
        if not em_pilares:
            continue
        if linha.startswith("Somat"):
            break
        m = _CARPIL_PILAR.match(linha)
        if m and m.group(1) not in ("Pil", "Ini", "tfm"):
            atual = saida.setdefault(m.group(1), {})
            continue
        if atual is None:
            continue
        nums = linha.split()
        if len(nums) >= 11:
            vals = nums[-11:]
            try:
                piso, barra, caso = int(vals[0]), int(vals[1]), int(vals[2])
                v = [float(x) for x in vals[3:]]
            except ValueError:
                continue
            # colunas: My Mz N Desl (início), My Mz N Desl (fim)
            atual.setdefault(piso, []).append(BarraCarpil(piso, barra, caso, v[0], v[1], v[2], v[4], v[5], v[6]))
    return {p: [PisoCarpil(k, tuple(bs)) for k, bs in sorted(d.items())] for p, d in saida.items()}


# --- pasta do edifício -------------------------------------------------------------------------------------------------
def _filho(pasta, nome: str) -> Path | None:
    """Arquivo ou pasta pelo nome, sem diferenciar maiúsculas (o TQS grava em maiúsculas; a cópia pode vir diferente)."""
    p = Path(pasta)
    if not p.is_dir():
        return None
    alvo = nome.lower()
    return next((q for q in p.iterdir() if q.name.lower() == alvo), None)


def arquivo(pasta, *partes: str) -> Path | None:
    atual: Path | None = Path(pasta)
    for parte in partes:
        atual = _filho(atual, parte) if atual is not None else None
    return atual


def arquivos_dos_pilares(pasta, nome: str) -> list[Path]:
    """D-1885: a listagem `nome` na PILAR (a do último processamento) e nas subpastas numeradas de cada pilar
    (`PILAR\\0001`...), onde o TQS guarda a de cada pilar; a da raiz primeiro."""
    pil = arquivo(pasta, "PILAR")
    if pil is None or not pil.is_dir():
        return []
    saida = [q for q in (_filho(pil, nome),) if q is not None and q.is_file()]
    for sub in sorted(q for q in pil.iterdir() if q.is_dir() and q.name.isdigit()):
        q = _filho(sub, nome)
        if q is not None and q.is_file():
            saida.append(q)
    return saida


def tem_resultados_de_pilares(pasta) -> bool:
    return bool(pasta) and arquivo(pasta, "PILAR", "SELEC.LST") is not None


__all__ = [
    "BarraCarpil",
    "CriteriosLance",
    "LanceLispil",
    "LanceSelec",
    "PisoCarpil",
    "arquivo",
    "arquivos_dos_pilares",
    "ler_asfocs",
    "ler_carpil",
    "ler_lispil",
    "ler_selec",
    "ler_texto",
    "tem_resultados_de_pilares",
]
