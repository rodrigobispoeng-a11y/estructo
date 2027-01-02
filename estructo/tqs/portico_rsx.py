"""Placar VI.10 (11/12/2026): esforços dos pilares no pórtico espacial do TQS (``ESPACIAL\\FOR<nnnn>.RSX``) no caso
«- VTN», comparados com o pórtico do Estructo. Sem Qt.

Regra de comparação do projeto (10/12/2026, lição da T.10r8c, HANDOFF «Lições aprendidas»): o pórtico do Estructo se
compara com os casos «- VTN» do pórtico do TQS. Com o VTN ligado, os casos verticais principais do TQS (1 a 4) têm a
inércia das vigas de transição × MULETR e a área dos pilares × MULETR; os casos «… - VTN» (5 a 8) têm a transição com a
inércia normal e a área dos pilares × MULAXI, que é o VTN do Estructo (`portico.vtn`; VI.11d, D-2237: antes o
principal elástico, com a área × MULETR). A comparação pela CARPIL (caso 1, T.12c) dava
falsas diferenças na OBRA-10, na OBRA-9 e no VI.5. Sem VTN no edifício, o caso 1 já é o elástico e entra no lugar.

Fontes (só leitura; binário só onde o texto não cobre, conferido contra o texto, decisão do Eng. Rodrigo em
22/11/2026):
- ``FOR<nnnn>.POR`` (texto): ``NOS`` (x, y, z em m), ``BARRAS`` (id, nó inicial, nó final…) e ``CASO`` (o título na
  linha seguinte), na ordem em que o RSX grava os casos (os casos simples e depois as combinações);
- ``FOR<nnnn>_BAR.LST`` (texto): o tipo de cada barra («P» pilar, «G» viga), linha «barra tipo …»;
- ``FOR<nnnn>.RSX`` (binário, mesmo arranjo do RSX da grelha, ``docs/inventario/TQS-GRELHA-RSX.md``): cabeçalho de 15
  inteiros; por caso, os nós (6 doubles: UX UY UZ RX RY RZ), as barras (12 doubles: N Vy Vz T My Mz no nó inicial e no
  final, eixos locais) e os apoios (6 doubles). Formato conferido no HANDOFF (CT-D4 A2, 05/12; OBRA-10 P302–P307,
  10/12: Mz das pontas do caso 5 × Estructo a 0,96–1,07).

Equivalência (o que se compara com o quê), por lance de pilar:
- o lance do Estructo (`comparar_pilares.normais_verticais`: PP + Permanente + Variável, característico) e as barras de
  pilar do TQS na mesma prumada (distância em planta até metade da maior dimensão do pilar, no mínimo 10 cm) dentro das
  cotas do lance;
- N no pé e no topo, em módulo (o sinal do TQS segue o eixo local da barra), TOLERANCIAS v1 item 8 (2 %, piso 1 % do
  maior N do edifício);
- momentos pelo valor, como a T.12c (D-655 item 3): o maior |M| das pontas de um eixo com o maior do Estructo e o do
  outro eixo com o menor, item 8 (piso 1 % do maior |M| do edifício no TQS). Pilar com mais de uma prumada no TQS
  (pilar-parede em lâminas) soma o N e deixa os momentos de fora (o transporte entre as prumadas não está no RSX).

Unidades do POR (``GERAIS … TF M``): tf, tf·m, m; tf → kN pelo fator do caso (D-17).
"""
from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

from estructo.tqs import texto_de_bytes, validar_fator
from estructo.tqs.comparar_vigas import INFO, SEM_PAR, ComparacaoViga, Hipotese, Linha, avaliar, limite
from estructo.unidades import KN_POR_TF

TOL_ESFORCO = (0.02, 0.01, 0.0)       # TOLERANCIAS v1, item 8
GRUPO = "Esforços verticais (VTN)"
_TAM_CABECALHO = 60
_TAM_NO, _TAM_BARRA, _TAM_APOIO = 48, 96, 48
TOL_PRUMADA_MIN = 0.10               # m
TOL_COTA = 0.05                      # m: barra do TQS dentro do lance com esta folga nas pontas


class ErroPortico(ValueError):
    """Arquivo do pórtico do TQS que este leitor não reconhece."""


@dataclass(frozen=True)
class PorticoTQS:
    nos: dict[int, tuple[float, float, float]]
    barras: dict[int, tuple[int, int]]
    titulos: tuple[str, ...]                   # CASO 1, 2, … na ordem do .POR
    tipos: dict[int, str] = field(default_factory=dict)   # «P»/«G» do _BAR.LST (vazio: pelas barras verticais)


def ler_por(conteudo: bytes | str) -> PorticoTQS:
    """NOS, BARRAS e os títulos dos CASOs do ``FOR<nnnn>.POR``."""
    linhas = texto_de_bytes(conteudo).split("\n")
    nos: dict[int, tuple[float, float, float]] = {}
    barras: dict[int, tuple[int, int]] = {}
    titulos: list[str] = []
    k = 0
    while k < len(linhas):
        partes = linhas[k].split()
        chave = partes[0] if partes and not linhas[k][:1].isspace() else ""
        if chave in ("NOS", "BARRAS") and len(partes) > 1:
            n = int(partes[1])
            alvo = nos if chave == "NOS" else barras
            k += 1
            while len(alvo) < n and k < len(linhas):
                p = linhas[k].split()
                k += 1
                if not p or not re.fullmatch(r"\d+", p[0]) or (chave == "BARRAS" and len(p) == 1):
                    continue                     # V26: a barra de faixa traz uma linha a mais, só com um número
                try:
                    if chave == "NOS":
                        nos[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
                    else:
                        barras[int(p[0])] = (int(p[1]), int(p[2]))
                except (IndexError, ValueError) as ex:
                    raise ErroPortico(f"linha {k} de {chave} ilegível: {linhas[k - 1]!r}") from ex
            continue
        if chave == "CASO":
            prox = linhas[k + 1] if k + 1 < len(linhas) else ""
            titulos.append(re.sub(r"^\s*\d+\s+", "", prox).strip())
        k += 1
    if not nos or not barras:
        raise ErroPortico("o .POR não tem NOS e BARRAS")
    return PorticoTQS(nos, barras, tuple(titulos))


def ler_tipos(conteudo: bytes | str) -> dict[int, str]:
    """{barra: «P» ou «G»} do ``FOR<nnnn>_BAR.LST`` (as primeiras linhas são as quantidades)."""
    tipos = {}
    for ln in texto_de_bytes(conteudo).split("\n"):
        p = ln.split()
        if len(p) >= 2 and p[0].isdigit() and p[1] in ("P", "G"):
            tipos[int(p[0])] = p[1]
    return tipos


def ler_rsx(origem: str | Path | bytes, n_barras: int) -> list[tuple[tuple[float, ...], ...]]:
    """[caso][barra − 1] = (N, Vy, Vz, T, My, Mz no nó inicial, os mesmos no final), em tf e tf·m."""
    d = origem if isinstance(origem, bytes) else Path(origem).read_bytes()
    if len(d) < _TAM_CABECALHO:
        raise ErroPortico("RSX menor que o cabeçalho de 60 bytes")
    h = struct.unpack_from("<15i", d, 0)
    nn, nb, na = h[1], h[2], h[4]
    if h[6] != _TAM_CABECALHO or h[7:10] != (_TAM_NO, _TAM_BARRA, _TAM_APOIO):
        raise ErroPortico(f"cabeçalho de RSX de pórtico inesperado: {h}")
    if nb != n_barras:
        raise ErroPortico(f"o RSX tem {nb} barras e o .POR {n_barras}")
    tn, tb, ta = nn * _TAM_NO, nb * _TAM_BARRA, na * _TAM_APOIO
    if h[11:14] != (tn, tb, ta):
        raise ErroPortico(f"tamanhos dos blocos não batem com as quantidades: {h}")
    bloco = tn + tb + ta
    corpo = len(d) - _TAM_CABECALHO
    if bloco == 0 or corpo % bloco:
        raise ErroPortico("RSX truncado")
    casos = []
    for c in range(corpo // bloco):
        o = _TAM_CABECALHO + c * bloco + tn
        casos.append(tuple(struct.iter_unpack("<12d", d[o:o + tb])))
    return casos


def caso_vertical(titulos) -> tuple[int, str, bool] | None:
    """(índice 0-based, título, é VTN) do caso de todas as verticais: «Todas permanentes e acidentais … - VTN» quando
    existe; senão o caso «Todas permanentes e acidentais» (edifício sem VTN). None se não houver."""
    todos = [(i, t) for i, t in enumerate(titulos) if t.lower().startswith("todas permanentes e acidentais")]
    vtn = [(i, t) for i, t in todos if re.search(r"-\s*VTN\s*$", t, re.I)]
    if vtn:
        return vtn[0][0], vtn[0][1], True
    return (todos[0][0], todos[0][1], False) if todos else None


@dataclass(frozen=True)
class TrechoTQS:
    """Uma barra de pilar do TQS, de baixo para cima: N e momentos (tf, tf·m) no pé e no topo."""
    barra: int
    x: float
    y: float
    z_base: float
    z_topo: float
    n_base: float
    n_topo: float
    my: tuple[float, float]                    # (pé, topo)
    mz: tuple[float, float]


def trechos_de_pilar(por: PorticoTQS, esforcos) -> list[TrechoTQS]:
    """As barras de pilar (tipo «P»; sem _BAR.LST, as verticais) com os esforços do caso, ponta de baixo primeiro."""
    saida = []
    for b, (ni, nj) in por.barras.items():
        a, c = por.nos.get(ni), por.nos.get(nj)
        if a is None or c is None:
            continue
        vertical = math.hypot(c[0] - a[0], c[1] - a[1]) < 1e-3 and abs(c[2] - a[2]) > 1e-3
        if (por.tipos.get(b) != "P") if por.tipos else not vertical:
            continue
        if not vertical:
            continue                                        # pilar inclinado: fora desta comparação
        e = esforcos[b - 1]
        i, j = e[:6], e[6:]
        lo, hi = (i, j) if a[2] < c[2] else (j, i)
        saida.append(TrechoTQS(b, a[0], a[1], min(a[2], c[2]), max(a[2], c[2]), abs(lo[0]), abs(hi[0]),
                               (abs(lo[4]), abs(hi[4])), (abs(lo[5]), abs(hi[5]))))
    return saida


@dataclass(frozen=True)
class LanceXY:
    """Um lance de pilar do Estructo com a posição da prumada (m) e os esforços das verticais (kN, kN·m)."""
    pilar: str
    numero: int
    x: float
    y: float
    cota_base: float
    cota_topo: float
    n_base: float
    n_topo: float
    m_maior: float
    m_menor: float
    dimensao: float = 0.0                      # m, maior dimensão da seção


def lances_xy(portico, nomes: dict[str, str], dimensoes: dict[str, float] | None = None) -> list[LanceXY]:
    """Os lances do pórtico do Estructo (`ProcessamentoPilares.portico`) com a prumada pelo nó do pé da 1ª barra."""
    from estructo.analitico.combinacoes import _barras_de_pilar
    from estructo.tqs.comparar_pilares import normais_verticais
    snap = portico[0]
    barras = _barras_de_pilar(snap)
    saida = []
    for pid, ls in normais_verticais(portico, vtn=True).items():      # VI.11d (D-2237): o VTN com o VTN
        for k, n in enumerate(ls, start=1):
            bs = barras.get((pid, n.lance_id))
            if not bs:
                continue
            xs = [snap.no(b.no_i) for b in bs]
            x, y = sum(p.x for p in xs) / len(xs), sum(p.y for p in xs) / len(xs)
            saida.append(LanceXY(nomes.get(pid, pid), k, x, y, n.cota_base, n.cota_topo, n.n_base, n.n_topo,
                                 n.m_maior, n.m_menor, (dimensoes or {}).get(pid, 0.0)))
    return saida


def _prumadas(trechos: list[TrechoTQS], lance: LanceXY) -> dict[tuple[float, float], list[TrechoTQS]]:
    raio = max(TOL_PRUMADA_MIN, 0.5 * lance.dimensao)
    grupos: dict[tuple[float, float], list[TrechoTQS]] = {}
    for t in trechos:
        if math.hypot(t.x - lance.x, t.y - lance.y) > raio:
            continue
        if t.z_base < lance.cota_base - TOL_COTA or t.z_topo > lance.cota_topo + TOL_COTA:
            continue
        grupos.setdefault((round(t.x, 3), round(t.y, 3)), []).append(t)
    for g in grupos.values():
        g.sort(key=lambda t: t.z_base)
    return grupos


def comparar(trechos: list[TrechoTQS], lances: list[LanceXY], titulo_caso: str, vtn: bool,
             fator: float = KN_POR_TF, folgas: dict | None = None) -> list[ComparacaoViga]:
    """Uma comparação por pilar do Estructo, uma linha por grandeza e lance. `folgas` (D-2353): {(pilar, lance):
    (folga do |M| maior, do |M| menor)} em kN·m, a diferença do próprio TQS entre o caso «Todas» e a soma dos casos."""
    k = validar_fator(fator)
    max_n = max((max(t.n_base, t.n_topo) for t in trechos), default=0.0) * k
    max_m = max((max(*t.my, *t.mz) for t in trechos), default=0.0) * k
    por_pilar: dict[str, ComparacaoViga] = {}
    for la in sorted(lances, key=lambda la: (la.pilar, la.numero)):
        comp = por_pilar.get(la.pilar)
        if comp is None:
            comp = por_pilar[la.pilar] = ComparacaoViga(la.pilar)
            comp.hipoteses = [
                Hipotese("Caso do TQS", titulo_caso, "PP + Permanente + Variável (pórtico principal)", igual=True),
                Hipotese("VTN", "sim" if vtn else "não (sem VTN no edifício, caso 1)", "transição com inércia normal",
                         igual=True)]
        grupos = _prumadas(trechos, la)

        def lin(grandeza, t, e, max_grupo, sit=None, crit="", folga=0.0):
            if sit is None:
                sit = avaliar(e, t, TOL_ESFORCO, max_grupo, folga)
                crit = f"item 8 (±{limite(t, TOL_ESFORCO, max_grupo, folga):.1f})".replace(".", ",")
                if folga:
                    crit += f", com a folga do TQS {folga:.2f} (D-2353)".replace(".", ",")
            comp.linhas.append(Linha(la.pilar, la.numero, GRUPO, grandeza, "kN" if grandeza.startswith("N")
                                     else "kN·m", t, e, "", "", sit, crit, folga))

        if not grupos:
            lin("N no pé", None, la.n_base, max_n, SEM_PAR, "sem barra de pilar do TQS na prumada e nas cotas do lance")
            continue
        n_base = sum(g[0].n_base for g in grupos.values()) * k
        n_topo = sum(g[-1].n_topo for g in grupos.values()) * k
        lin("N no pé", n_base, abs(la.n_base), max_n)
        lin("N no topo", n_topo, abs(la.n_topo), max_n)
        if len(grupos) > 1:
            lin("|M| maior das pontas", None, la.m_maior, max_m, INFO,
                f"{len(grupos)} prumadas no TQS (lâminas): N somado, momentos sem transporte")
            continue
        g = next(iter(grupos.values()))
        my = max(max(t.my) for t in g) * k
        mz = max(max(t.mz) for t in g) * k
        f_maior, f_menor = (folgas or {}).get((la.pilar, la.numero), (0.0, 0.0))
        lin("|M| maior das pontas", max(my, mz), la.m_maior, max_m, folga=f_maior)
        lin("|M| menor das pontas", min(my, mz), la.m_menor, max_m, folga=f_menor)
    return list(por_pilar.values())


def casos_das_partes(titulos, vtn: bool) -> tuple[int, int, int] | None:
    """Índices (0-based) de PP, permanentes e acidentais (com «- VTN» ou sem), as partes do caso «Todas»."""
    nomes = ("peso próprio", "cargas permanentes", "cargas acidentais")
    saida = []
    for nome in nomes:
        i = next((k for k, t in enumerate(titulos) if t.lower().startswith(nome)
                  and bool(re.search(r"-\s*VTN\s*$", t, re.I)) == vtn), None)
        if i is None:
            return None
        saida.append(i)
    return tuple(saida)


def _soma_dos_casos(casos, indices):
    """O esforço das barras somado (com sinal) nos casos dados, barra a barra."""
    return [tuple(sum(c[b][j] for c in (casos[i] for i in indices)) for j in range(len(casos[indices[0]][b])))
            for b in range(len(casos[indices[0]]))]


def folgas_caso_todas(por: PorticoTQS, casos, i_todas: int, vtn: bool, lances: list[LanceXY],
                      fator: float = KN_POR_TF) -> dict[tuple[str, int], tuple[float, float]]:
    """D-2353 (decidida pelo Eng. Rodrigo em 16/12/2026): o caso «Todas permanentes e acidentais» do FOR*.RSX (o da
    CARPIL; com «- VTN», o do VTN) não é a soma dos casos de PP, permanentes e acidentais, porque o TQS grava as cargas
    de cada caso com 3 casas em tf/m (FOR*M.GRE). Por lance, a folga de cada |M| (maior e menor, pareados pelo valor,
    como a comparação) é |M(caso «Todas») − M(soma dos casos)| do próprio TQS, em kN·m. Lance com mais de uma prumada
    no TQS (lâminas): sem folga."""
    partes = casos_das_partes(por.titulos, vtn)
    if partes is None or max(partes) >= len(casos) or i_todas >= len(casos):
        return {}
    k = validar_fator(fator)
    t_todas = trechos_de_pilar(por, casos[i_todas])
    t_soma = trechos_de_pilar(por, _soma_dos_casos(casos, partes))
    saida = {}
    for la in lances:
        g1, gs = _prumadas(t_todas, la), _prumadas(t_soma, la)
        if len(g1) != 1 or len(gs) != 1:
            continue
        m1, ms = [], []
        for g, m in ((next(iter(g1.values())), m1), (next(iter(gs.values())), ms)):
            my = max(max(t.my) for t in g) * k
            mz = max(max(t.mz) for t in g) * k
            m += [max(my, mz), min(my, mz)]
        saida[(la.pilar, la.numero)] = (abs(m1[0] - ms[0]), abs(m1[1] - ms[1]))
    return saida


def arquivos(pasta) -> tuple[Path, Path, Path | None] | None:
    """(POR, RSX, _BAR.LST) do primeiro pórtico de ESPACIAL que tem os dois."""
    from estructo.tqs import resultados_pilares as rp
    esp = rp.arquivo(pasta, "ESPACIAL")
    if not esp:
        return None
    por = {p.stem.upper(): p for p in esp.iterdir() if re.fullmatch(r"FOR\d+\.POR", p.name.upper())}
    rsx = {p.stem.upper(): p for p in esp.iterdir() if re.fullmatch(r"FOR\d+\.RSX", p.name.upper())}
    bar = {p.stem.upper()[:-4]: p for p in esp.iterdir() if re.fullmatch(r"FOR\d+_BAR\.LST", p.name.upper())}
    for nome in sorted(set(por) & set(rsx)):
        return por[nome], rsx[nome], bar.get(nome)
    return None


def comparar_pasta(pasta, lances: list[LanceXY]) -> tuple[list[ComparacaoViga], list[str]]:
    """Lê o pórtico do TQS da pasta e compara com os lances do Estructo."""
    arqs = arquivos(pasta)
    if arqs is None:
        return [], ["Pórtico (VTN): a pasta não tem ESPACIAL\\FORnnnn.POR e .RSX"]
    f_por, f_rsx, f_bar = arqs
    por = ler_por(f_por.read_bytes())
    if f_bar is not None:
        por = PorticoTQS(por.nos, por.barras, por.titulos, ler_tipos(f_bar.read_bytes()))
    casos = ler_rsx(f_rsx, len(por.barras))
    escolhido = caso_vertical(por.titulos)
    if escolhido is None or escolhido[0] >= len(casos):
        return [], [f"Pórtico (VTN): sem o caso «Todas permanentes e acidentais» em {f_por.name}"]
    i, titulo, vtn = escolhido
    avisos = [] if vtn else [f"Pórtico (VTN): {f_por.name} sem casos VTN; comparado com o caso {i + 1} ({titulo})"]
    folgas = folgas_caso_todas(por, casos, i, vtn, lances)                       # D-2353
    return comparar(trechos_de_pilar(por, casos[i]), lances, f"caso {i + 1}: {titulo}", vtn, folgas=folgas), avisos


def folgas_da_pasta(pasta, lances: list[LanceXY]) -> dict[tuple[str, int], tuple[float, float]]:
    """D-2353: as folgas do caso «Todas» SEM VTN (o caso 1, o da CARPIL) × a soma de PP, permanentes e acidentais, por
    (pilar, lance contado de baixo), para a comparação dos pilares com a CARPIL. {} sem pórtico ou sem os casos."""
    arqs = arquivos(pasta)
    if arqs is None:
        return {}
    f_por, f_rsx, f_bar = arqs
    por = ler_por(f_por.read_bytes())
    if f_bar is not None:
        por = PorticoTQS(por.nos, por.barras, por.titulos, ler_tipos(f_bar.read_bytes()))
    casos = ler_rsx(f_rsx, len(por.barras))
    todos = [i for i, t in enumerate(por.titulos) if t.lower().startswith("todas permanentes e acidentais")
             and not re.search(r"-\s*VTN\s*$", t, re.I)]
    return folgas_caso_todas(por, casos, todos[0], False, lances) if todos else {}
