"""LP.10: lajes protendidas PavPlus (lisa nervurada protendida com cubetas) no editor de lajes protendidas. Sem Qt.

A PavPlus é uma laje nervurada bidirecional (cubetas de 61 × 61 cm do fabricante Impacto) com faixas maciças em volta e
ao longo dos pilares, protendida com monocordoalhas engraxadas: cabos CONCENTRADOS nas faixas maciças dos pilares
numa direção e DISTRIBUÍDOS na outra, com os distribuídos passando DENTRO das nervuras, entre as cubetas (todas as
nervuras ou uma sim, outra não). Referências, parafraseadas:
- Manual de Boas Práticas do Sistema PavPlus (Impacto Protensão, 15/06/2021), itens 4.4 a 4.6 e 5.4 (pasta privada
  REF-LAJES, fora do repositório): cabos distribuídos nas nervuras, a cada uma ou a cada duas, com até 2 ou 3
  cordoalhas por nervura; cabos concentrados na faixa do pilar mais 3,5h de cada lado; RPU da faixa concentrada com
  essa largura no máximo e RPU distribuída entre os pontos médios dos apoios.
- NBR 6118:2023, 20.3.2.2: os cabos dispostos em faixa externa de apoio ficam dentro da largura do pilar (tomada
  transversalmente à faixa) mais 3,5 vezes a espessura da laje de cada lado.
- TQS, Editor de lajes protendidas, «RPU e RTE» (docs.tqs.com.br id 3228): a consistência acusa a RPU fora da
  direção das nervuras quando a laje é nervurada, e nenhuma RPU se detalha com dado inconsistente.

O que este módulo faz:
- `fora_da_direcao`: trecho da RPU fora da direção das nervuras atravessando cubeta (erro, bloqueia o detalhamento;
  na região maciça da nervurada a RPU oblíqua passa, como o TQS fez na OBRA-4, D-1273);
- `posicoes_dos_cabos`: no «Gerar todos», o cabo cuja linha passaria sobre uma cubeta vai para o eixo de uma nervura
  da faixa (atribuição em ordem, de menor deslocamento somado); o cabo na região maciça fica onde está. O TQS NÃO faz
  isso (espaça largura ÷ n, 43 de 91 cabos sobre cubeta num pavimento da OBRA-4); o projetista acerta à mão (no outro
  pavimento da obra, 30 de 32 no eixo da nervura). O Estructo segue o manual e a prática do escritório (D-1273);
- `faixa_de_apoio`: RPU concentrada (faixa sem cubetas que atravessa pilar) mais larga que o pilar + 3,5h de cada lado;
- `cabos_sobre_cubetas`: cabo (editado à mão ou avulso) que passa sobre uma cubeta abaixo da capa.
Hipóteses (D-1273): tolerância de 1° na direção; a cubeta pela largura de BAIXO do vazio (a maior, conservador); a
RPU concentrada é a que não tem cubeta sob a faixa; o cabo sem alturas gravadas é tratado como dentro da cubeta.
Unidades: m e graus.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Sequence

from estructo.geometria import poligonos as pg
from estructo.modelo import protensao_lajes as pl

Ponto = tuple[float, float]
Caixa = tuple[float, float, float, float]

TOL_DIRECAO = 1.0                 # graus: trecho da RPU paralelo à nervura (HIPÓTESE D-1273; a OBRA-4 não mede)
FAIXA_DE_APOIO_H = 3.5            # NBR 6118:2023, 20.3.2.2: 3,5 vezes a espessura da laje de cada lado do pilar
CORDOALHAS_POR_NERVURA = 3        # Manual PavPlus (Impacto, 2021), 5.4: até 3 cordoalhas por nervura
FRACAO_PROTENDIDA = 0.5           # da área da laje sob as RPUs (HIPÓTESE D-2919)
PASSO_AMOSTRA = 0.25              # m, amostragem da linha da RPU para achar as lajes sob ela


# --- lajes nervuradas e direção das nervuras ---------------------------------------------------------------------------
def nervuradas(pavimento) -> list:
    """Lajes nervuradas do pavimento com cubetas (vazios) lançadas."""
    return [la for la in getattr(pavimento, "lajes", []) or []
            if getattr(la, "nervura", None) is not None and getattr(la.nervura, "vazios", None)]


def direcoes_das_nervuras(laje) -> list[float]:
    """Direções (graus, 0 a 180) em que correm as nervuras da laje: a do x da fôrma (ângulo da fôrma) e, na
    bidirecional com intereixo em y, a perpendicular."""
    from estructo.modelo.formas_nervura import tem_nervura
    n = laje.nervura
    saida = [float(n.angulo) % 180.0]
    if tem_nervura(n.forma, "y"):
        saida.append((float(n.angulo) + 90.0) % 180.0)
    return saida


def direcao_da_rpu(rpu) -> float:
    """Direção da RPU (graus, 0 a 180) pela corda do início ao fim da linha (os desvios em planta não contam)."""
    (x1, y1), (x2, y2) = rpu.pontos[0], rpu.pontos[-1]
    return math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180.0


def _diferenca_angular(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _amostras(pontos: Sequence[Ponto], passo: float = PASSO_AMOSTRA) -> list[Ponto]:
    saida: list[Ponto] = []
    for a, b in zip(pontos, pontos[1:]):
        n = max(1, math.ceil(math.dist(a, b) / passo))
        saida += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return saida + [tuple(pontos[-1])]


def lajes_sob_a_rpu(pavimento, rpu, lajes: Sequence | None = None) -> list:
    """As lajes (das dadas, ou todas as nervuradas do pavimento) que a linha da RPU atravessa."""
    if len(rpu.pontos) < 2:
        return []
    amostras = _amostras(rpu.pontos)
    saida = []
    for la in (nervuradas(pavimento) if lajes is None else lajes):
        c = list(getattr(la, "contorno", []) or [])
        if len(c) >= 3 and any(pg.ponto_no_poligono(p, c) == pg.DENTRO for p in amostras):
            saida.append(la)
    return saida


def fracao_sob_rpus(pavimento, laje) -> float:
    """D-2919: parte da área da `laje` (já lida na ocorrência) coberta pelas faixas das RPUs do pavimento, 0 a 1. Acima de
    `FRACAO_PROTENDIDA` a laje é protendida (nas obras, 97 a 99 %); a laje comum ao lado de uma protendida ou de uma viga-faixa protendida
    só tem a ponta ou a borda sob elas (até 21 %)."""
    faixas = [c for r in getattr(pavimento, "rpus", None) or () if len(c := pl.contorno(r)) >= 3]
    if not faixas or len(laje.contorno) < 3:
        return 0.0
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    area = Polygon(laje.contorno).buffer(0)
    if area.area <= 0:
        return 0.0
    return area.intersection(unary_union([Polygon(c).buffer(0) for c in faixas])).area / area.area


def fora_da_direcao(pavimento, rpu, tol: float = TOL_DIRECAO) -> list:
    """Lajes nervuradas sob a RPU com um trecho do eixo dela fora da direção das nervuras PASSANDO SOBRE CUBETA
    (consistência do TQS, id 3228). Conferido na OBRA-4 (D-1273): o TQS detalhou RPUs oblíquas (até 13,4°) quando o
    trecho oblíquo corre só na região maciça da laje nervurada (borda inclinada, faixa sem cubetas), com o eixo sem
    atravessar cubeta; nenhuma RPU oblíqua sobre a nervurada foi detalhada. Por isso a regra olha cada trecho do eixo
    (desvios em planta incluídos) e só acusa o oblíquo que atravessa cubeta (largura de baixo, a maior: conservador)."""
    if len(rpu.pontos) < 2:
        return []
    trechos = [(tuple(a), tuple(b)) for a, b in zip(rpu.pontos, rpu.pontos[1:]) if math.dist(a, b) > 1e-9]
    saida = []
    for la in lajes_sob_a_rpu(pavimento, rpu):
        direcoes = direcoes_das_nervuras(la)
        caixas = _caixas_para_direcao(la)
        for a, b in trechos:
            ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
            if all(_diferenca_angular(ang, d) > tol for d in direcoes) and \
                    any(_segmento_corta_caixa(a, b, c) for c in caixas):
                saida.append(la)
                break
    return saida


def _caixas_para_direcao(laje) -> list[Caixa]:
    """As cubetas da laje; na fôrma unidirecional sem medida do vazio na outra direção (caixa de espessura nula), o
    vazio é uma faixa contínua: a caixa ganha o intereixo inteiro nessa direção."""
    meio = float(getattr(laje.nervura.forma, "intereixo_x", 0.0) or 0.0) / 2.0
    saida = []
    for x0, y0, x1, y1 in cubetas([laje]):
        if x1 - x0 < 1e-9:
            x0, x1 = x0 - meio, x1 + meio
        if y1 - y0 < 1e-9:
            y0, y1 = y0 - meio, y1 + meio
        saida.append((x0, y0, x1, y1))
    return saida


# --- cubetas e eixos das nervuras -------------------------------------------------------------------------------------
def cubetas(lajes: Sequence) -> list[Caixa]:
    """Planta de cada cubeta (x0, y0, x1, y1) pela largura de baixo do vazio (`nervurada.caixas_das_cubetas`)."""
    from estructo.lajes import nervurada as nv
    saida: list[Caixa] = []
    for la in lajes:
        saida += nv.caixas_das_cubetas(la.nervura)
    return saida


def _segmento_corta_caixa(a: Ponto, b: Ponto, caixa: Caixa, folga: float = 1e-6) -> tuple[float, float] | None:
    """Trecho (t0, t1) do segmento a–b (t de 0 a 1) no INTERIOR da caixa (recuada de `folga`), ou None (recorte de
    Liang–Barsky)."""
    x0, y0, x1, y1 = caixa[0] + folga, caixa[1] + folga, caixa[2] - folga, caixa[3] - folga
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-15:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (t0, t1) if t1 - t0 > 1e-9 else None


def passa_sobre_cubeta(linha: Sequence[Ponto], caixas: Sequence[Caixa]) -> bool:
    return any(_segmento_corta_caixa(a, b, c) for a, b in zip(linha, linha[1:]) for c in caixas)


def _eixo_da_planta(rpu) -> str | None:
    """'x' ou 'y' quando a RPU corre ao longo de um eixo da planta (a regra das nervuradas só trata fôrma a 0° ou
    90°); None nas outras direções."""
    ang = direcao_da_rpu(rpu)
    if _diferenca_angular(ang, 0.0) <= TOL_DIRECAO:
        return "x"
    if _diferenca_angular(ang, 90.0) <= TOL_DIRECAO:
        return "y"
    return None


def eixos_na_faixa(rpu, lajes: Sequence) -> list[float]:
    """Afastamentos laterais (m, positivos para a esquerda da linha, como `protensao_lajes.posicoes_dos_cabos`) dos
    eixos das nervuras paralelas à RPU que ficam dentro da faixa dela, em ordem crescente. Eixo da nervura = centro da
    cubeta ± meio intereixo (`nervurada.eixos_das_nervuras`); medido no primeiro trecho da linha."""
    from estructo.lajes import nervurada as nv
    eixo = _eixo_da_planta(rpu)
    if eixo is None or len(rpu.pontos) < 2:
        return []
    (x0, y0), p1 = rpu.pontos[0], rpu.pontos[1]
    nx, ny = pl._normal_esquerda(rpu.pontos[0], p1)
    esq, dir_ = pl.deslocamentos_laterais(rpu)
    saida: list[float] = []
    for la in lajes:
        n = la.nervura
        if round(float(n.angulo) / 90.0) * 90.0 != round(float(n.angulo), 6):
            continue                                       # fôrma girada fora de 0°/90°: sem eixos
        fa = nv.direcao_da_forma(n, eixo)
        intereixo = float(getattr(n.forma, f"intereixo_{fa}"))
        if intereixo <= 0:
            continue
        for c in nv.eixos_das_nervuras(n, eixo, intereixo):
            d = ny * (c - y0) if eixo == "x" else nx * (c - x0)
            if dir_ - 1e-9 <= d <= esq + 1e-9 and all(abs(d - e) > 1e-3 for e in saida):
                saida.append(d)
    return sorted(saida)


def _atribuicao_em_ordem(pos: Sequence[float], eixos: Sequence[float]) -> list[int]:
    """Índices dos eixos para as posições (as duas em ordem crescente), um eixo por posição, mantendo a ordem, com a
    menor soma dos deslocamentos |p − e| (programação dinâmica). Requer len(eixos) ≥ len(pos)."""
    k, r = len(pos), len(eixos)
    inf = float("inf")
    custo = [[inf] * (r + 1) for _ in range(k + 1)]
    escolha = [[False] * (r + 1) for _ in range(k + 1)]
    for j in range(r + 1):
        custo[0][j] = 0.0
    for i in range(1, k + 1):
        for j in range(i, r + 1):
            pula = custo[i][j - 1]
            usa = custo[i - 1][j - 1] + abs(pos[i - 1] - eixos[j - 1])
            if usa <= pula + 1e-12:
                custo[i][j], escolha[i][j] = usa, True
            else:
                custo[i][j] = pula
    saida, i, j = [], k, r
    while i > 0:
        if escolha[i][j]:
            saida.append(j - 1)
            i -= 1
        j -= 1
    return list(reversed(saida))


@dataclass
class PosicoesPavPlus:
    """Afastamentos dos cabos da RPU (m, como `protensao_lajes.posicoes_dos_cabos`), quais foram para uma nervura e
    os avisos."""
    posicoes: list[float] = field(default_factory=list)
    nas_nervuras: list[int] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def posicoes_dos_cabos(pavimento, rpu, numero_cabos: int | None = None, central: dict | None = None) -> PosicoesPavPlus:
    """Posições dos cabos da RPU com a regra da PavPlus: o cabo do espaçamento uniforme (`protensao_lajes`) cuja
    linha passa sobre uma cubeta vai para o eixo de uma nervura da faixa; os demais (na região maciça) ficam.
    Critérios: `cabos_nas_nervuras` («Sim»/«Não») e `cordoalhas_por_nervura`."""
    c = central or {}
    uniforme = pl.posicoes_dos_cabos(rpu, numero_cabos)
    res = PosicoesPavPlus(list(uniforme))
    if not uniforme or str(c.get("cabos_nas_nervuras", "Sim")) != "Sim":
        return res
    lajes = lajes_sob_a_rpu(pavimento, rpu)
    if not lajes or fora_da_direcao(pavimento, rpu):
        return res
    caixas = cubetas(lajes)
    precisam = [i for i, d in enumerate(uniforme) if passa_sobre_cubeta(pl.polilinha_deslocada(rpu.pontos, d), caixas)]
    if not precisam:
        return res
    eixos = eixos_na_faixa(rpu, lajes)
    # nervura já ocupada por cabo que ficou (região maciça cruzando a linha da nervura) não recebe outro
    livres = [e for e in eixos if all(abs(e - uniforme[i]) > 1e-3 for i in range(len(uniforme)) if i not in precisam)]
    if len(livres) < len(precisam):
        res.avisos.append(f"{rpu.nome}: {len(precisam)} cabo(s) sobre cubetas e só {len(livres)} nervura(s) na faixa; "
                          "aumente as cordoalhas por cabo ou a largura da RPU (cabos fora das nervuras)")
        return res
    idx = _atribuicao_em_ordem([uniforme[i] for i in precisam], livres)
    for i, j in zip(precisam, idx):
        res.posicoes[i] = round(livres[j], 6)
    res.nas_nervuras = list(precisam)
    maximo = int(float(c.get("cordoalhas_por_nervura", CORDOALHAS_POR_NERVURA)))
    if int(rpu.cordoalhas_por_cabo) > maximo:
        res.avisos.append(f"{rpu.nome}: {rpu.cordoalhas_por_cabo} cordoalhas por cabo numa nervura (máximo "
                          f"{maximo} pelo critério)")
    return res


# --- 20.3.2.2: faixa externa de apoio ---------------------------------------------------------------------------------
def _pilares(edificio, pavimento) -> list[tuple[str, list[list[Ponto]]]]:
    from estructo import planta
    return [(f.titulo or f.nome, [list(c) for c in f.contornos if len(c) >= 3])
            for f in planta.figuras_da_planta(edificio, pavimento.id) if f.camada == "ativo" and f.tipo == "Pilar"]


def faixa_de_apoio(edificio, pavimento, rpu) -> list[str]:
    """RPU concentrada (sem cubeta sob a faixa) que atravessa pilar: os cabos têm que ficar dentro da largura do pilar
    (transversal à RPU) mais 3,5h de cada lado (NBR 6118:2023, 20.3.2.2). Devolve as mensagens de aviso. Com o número
    de cabos conhecido (dados ou último detalhamento), vale a posição dos cabos; sem ele, a faixa inteira."""
    if len(rpu.pontos) < 2 or rpu.largura <= 0:
        return []
    faixa = pl.contorno(rpu)
    todas = [la for la in getattr(pavimento, "lajes", []) or [] if len(getattr(la, "contorno", []) or []) >= 3]
    sob = lajes_sob_a_rpu(pavimento, rpu, todas)
    if not sob or not any(getattr(la, "nervura", None) is not None for la in sob):
        return []                                          # a regra é da PavPlus: só com laje nervurada sob a RPU
    caixas = cubetas(nervuradas(pavimento))
    if any(pg.se_sobrepoem(faixa, [(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])]) for c in caixas):
        return []                                          # RPU distribuída (há cubeta na faixa)
    h = max(float(la.espessura) for la in sob)
    n = int(rpu.numero_cabos or (rpu.detalhe or {}).get("n", 0) or 0)
    lados = pl.posicoes_dos_cabos(rpu, n) if n > 0 else list(pl.deslocamentos_laterais(rpu))
    lo, hi = min(lados), max(lados)
    nx, ny = pl._normal_esquerda(rpu.pontos[0], rpu.pontos[1])
    x0, y0 = rpu.pontos[0]
    saida = []
    for nome, contornos in _pilares(edificio, pavimento):
        if not any(pg.se_sobrepoem(faixa, c) for c in contornos):
            continue
        t = [nx * (p[0] - x0) + ny * (p[1] - y0) for c in contornos for p in c]
        a, b = min(t) - FAIXA_DE_APOIO_H * h, max(t) + FAIXA_DE_APOIO_H * h
        if lo < a - 1e-3 or hi > b + 1e-3:
            largura = max(t) - min(t)
            saida.append(f"{rpu.nome}: cabos fora da faixa de apoio do pilar {nome} ({largura * 100:.0f} cm + 3,5h = "
                         f"{FAIXA_DE_APOIO_H * h * 100:.0f} cm de cada lado; NBR 6118, 20.3.2.2)")
    return saida


# --- cabos sobre cubetas ----------------------------------------------------------------------------------------------
def cabos_sobre_cubetas(pavimento) -> list[tuple[str, str]]:
    """(id, mensagem) dos cabos do pavimento que passam sobre uma cubeta abaixo da capa: no trecho dentro da cubeta, o
    eixo do cabo menos o raio com a capa fica abaixo do topo da cubeta (altura da fôrma). Sem as alturas gravadas pelo
    «Gerar todos», o cabo é tratado como baixo (HIPÓTESE conservadora, D-1273)."""
    from estructo.lajes import edicao_cabos as ec
    lajes = nervuradas(pavimento)
    if not lajes:
        return []
    caixas = [(c, la) for la in lajes for c in cubetas([la])]
    saida = []
    for cabo in getattr(pavimento, "cabos_laje", []) or []:
        pts = [tuple(p) for p in cabo.pontos]
        total = pl.comprimento_do_cabo(cabo)
        if len(pts) < 2 or total <= 0:
            continue
        r = ec.raio_com_capa_cm(cabo)
        s0, achou = 0.0, None
        for a, b in zip(pts, pts[1:]):
            L = math.dist(a, b)
            for caixa, la in caixas:
                tt = _segmento_corta_caixa(a, b, caixa)
                if tt is None:
                    continue
                topo = float(la.nervura.forma.altura) * 100.0
                for t in (tt[0], (tt[0] + tt[1]) / 2.0, tt[1]):
                    h = ec.altura_em(cabo, (s0 + t * L) / total)
                    if h is None or h - r < topo - 1e-6:
                        achou = (la.nome, h)
                        break
                if achou:
                    break
            if achou:
                break
            s0 += L
        if achou:
            nome, h = achou
            alt = "sem altura gravada" if h is None else f"eixo a {h:.1f} cm do fundo"
            saida.append((cabo.id, f"{cabo.nome}: passa sobre cubeta da laje {nome} ({alt}); leve o cabo para a "
                                   "nervura"))
    return saida


# --- consistência -----------------------------------------------------------------------------------------------------
def consistencia(pavimento, edificio=None) -> list[tuple[str, str, str]]:
    """Itens da PavPlus na consistência do editor: RPU fora da direção das nervuras (erro, como o TQS); cabos sobre
    cubetas e, com o edifício, a faixa externa de apoio 20.3.2.2 (avisos)."""
    from estructo.modelo import AVISO, ERRO
    saida: list[tuple[str, str, str]] = []
    if not nervuradas(pavimento):
        return saida
    for r in getattr(pavimento, "rpus", []) or []:
        if len(r.pontos) < 2:
            continue
        fora = fora_da_direcao(pavimento, r)
        if fora:
            saida.append((ERRO, r.id, f"{r.nome}: fora da direção das nervuras da laje "
                                      f"{', '.join(la.nome for la in fora)}"))
        elif edificio is not None:
            saida += [(AVISO, r.id, m) for m in faixa_de_apoio(edificio, pavimento, r)]
    saida += [(AVISO, i, m) for i, m in cabos_sobre_cubetas(pavimento)]
    return saida


def posicoes_aceitas(pavimento, rpu, numero_cabos: int) -> list[list[float]]:
    """As listas de afastamentos que a consistência dos cabos aceita como «gerados»: a uniforme e a da PavPlus."""
    uniforme = pl.posicoes_dos_cabos(rpu, numero_cabos)
    pav = posicoes_dos_cabos(pavimento, rpu, numero_cabos).posicoes
    return [uniforme] if pav == uniforme else [uniforme, pav]
