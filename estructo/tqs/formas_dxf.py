"""T.4a: a planta de fôrmas do modelo importado comparada com a fôrma do TQS (`<planta>\\FOR<nnnn>.DXF`). Sem Qt.

Camadas do DXF de fôrmas do TQS V22 (pelo `LAYERST.DAT` da planta; conferidas no FOR0004.DXF do edifício de
conferência, fora do repositório), em cm:
- contornos dos pilares: PILARES (passa), PILMOR (morre), PILNASC (nasce), em polilinha fechada ou círculo;
- nome e seção do pilar: NOMEPIL e DIMPIL (a seção logo abaixo do nome, «19/30»);
- nome e seção da viga: NOMEVIGA e DIMVIGA (uma seção por trecho, junto do eixo);
- T.4b: nome e espessura da laje: NOMELAJE e DIMLAJE («h=14» logo abaixo do nome; conferidas no FOR0014 do CalcPunc);
- T.4b: sapatas: SAPATAS (as quatro arestas da base e as quinas como polilinhas de 2 pontos, o colarinho como
  polilinha fechada de 5) e o título na camada «73» (nível do `LAYERST.DAT` da fôrma; FOR0002 do edifício de
  conferência);
- T.4c: eixos de locação: EIXOS (linha) e TITEIXOS (nome junto de uma ponta);
- T.4e: faces das vigas: VIGAS (polilinhas de 2 pontos, interrompidas nos pilares; FOR0014 do CalcPunc); bordas livres
  das lajes: 237; furos: BURACO. Cada linha de um lado precisa de linha paralela do outro a até a tolerância;
- T.4c: cotas: COTAS. Cada cota é escrita em ordem: linha de cota, chamadas, traços, o TEXT do valor (rotação = direção
  da medida) e dois LINE de comprimento zero, os pontos medidos. A cota só é usada se o valor escrito for a distância
  entre os dois pontos na direção do texto (até 0,5 mm: o TQS escreve com uma casa em cm); 39/39 no FOR0002.

A comparação usa as figuras da planta do Estructo (`planta.figuras_da_planta`), as mesmas da tela e do DXF de fôrmas.
Tolerância de posição PROVISÓRIA (D-798): 1 mm.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace
from pathlib import Path

CAMADA_DA_SITUACAO = {"passa": "PILARES", "morre": "PILMOR", "nasce": "PILNASC"}
CAMADAS_PILAR = tuple(CAMADA_DA_SITUACAO.values())
TOLERANCIA_M = 0.001            # D-798 (provisória): o modelo e o DXF saem do mesmo modelo do TQS
DISTANCIA_SECAO_PILAR = 0.50    # m: a seção (DIMPIL) logo abaixo do nome (18 cm no FOR0004)
FOLGA_ETIQUETA = 0.30           # m: etiqueta perto de um cruzamento pode ser da viga do lado
DISTANCIA_PAREAMENTO = 0.50     # m: centro de um contorno diferente que ainda é o do mesmo pilar
CM = 0.01
CAMADA_TITULO_SAPATA = "73"     # T.4b: o título da sapata na fôrma do TQS (FOR0002 do edifício de conferência)
DISTANCIA_TITULO_SAPATA = 1.0   # m: o título fica fora da base, junto de um canto (até 30 cm no FOR0002)
DISTANCIA_DESNIVEL_LAJE = 1.50    # m: o desnível («-17») abaixo do nome da laje (55 cm no FOR0004, 1,07 m no FOR0006)
DISTANCIA_DESNIVEL_AO_LADO = 0.80   # m: T.10f, «-100» na linha do nome, à direita (53 cm no FOR do ático da OBRA-3)
DISTANCIA_ESPESSURA_LAJE = 0.50   # m: «h=14» logo abaixo do nome da laje (20 cm no FOR0014)
TOLERANCIA_TEXTO_COTA = 0.0005  # m: o valor da cota escrito com uma casa em cm
TOLERANCIA_PARALELO = 1e-3      # seno do ângulo: face perpendicular à direção da cota
TOLERANCIA_PARALELO_COTA = 0.02  # T.10f: até ~1,1°, a face fora de esquadro também é ponto de cota (na posição dele)
SENO_MAXIMO_COBERTURA = 0.02    # T.4g: linha que cobre outra (o desvio de posição é conferido a `tol` no trecho comum)
CAMADAS_LINHAS = ("VIGAS", "237", "234", "BURACO")   # faces das vigas, bordas livres e furos (FOR0014 do CalcPunc)
# T.10f (OBRA-1 02-SUPERIOR, FOR0004.DWG): as bordas livres das lajes em balanço (L101, L102, L103, L111, L114) vêm
# no nível 234, não no 237; as coordenadas batem com as bordas do Estructo a menos de 0,1 mm
CAMADAS_BORDAS = ("237", "234")
# T.10f (OBRA-3 03-COBERTURA, FOR0005.DWG; Eng. Rodrigo 06/12/2026): a face da viga invertida rente ao fundo da laje sai
# tracejada no nível 201 (a de dentro da platibanda V301, y = 10,616 m)
CAMADA_FACES_OCULTAS = "201"
# T.10f (OBRA-2 02-COBERTURA, FOR0004.DWG): a face da V118 14/30 junto à L107 rebaixada 25 cm (o degrau entre o fundo da
# laje e o da viga) vem no nível 101, não na VIGAS; vale como referência das faces do Estructo (só num sentido)
CAMADA_DEGRAUS = "101"
# T.10f (OBRA-1 02-SUPERIOR, FOR0004.DWG, P18): a seção de cima do pilar que muda de seção na planta (o «PSU» do LDF) vem
# no nível 241 («VAZIOS» no LAYERST.DAT), e a parte do lance de baixo que morre (a seção de baixo menos a de cima) no
# PILMOR; a seção escrita é só a de cima, «14/30 (sup)»
CAMADA_SECAO_SUPERIOR = "241"
# T.10f (OBRA-2 02-COBERTURA, FOR0004.DXF): o DXF exportado pelo TQS dá nome ao nível pelo LAYERST.DAT da fôrma
# («VIGAINV,201,0,7»); o DWG nativo traz o número. Nome do DXF → nível usado aqui
NIVEIS_POR_NOME = {"VIGAINV": CAMADA_FACES_OCULTAS, "VAZIOS": CAMADA_SECAO_SUPERIOR}
# T.10n: o nível em que algumas fôrmas do TQS desenham os eixos de locação (OBRA-1 FOR0002.DWG: linhas no 105, círculos
# no 28, títulos no 29 TITEIXOS, nenhuma no 205 EIXOS). Só vale sem nenhuma linha EIXOS, e só a linha com um TITEIXOS a
# até `DISTANCIA_TITULO_EIXO` de uma das pontas.
CAMADAS_EIXO_ALTERNATIVAS = ("105",)
DISTANCIA_TITULO_EIXO = 1.0   # m
CAMADAS_TEXTO = ("NOMEPIL", "DIMPIL", "NOMEVIGA", "DIMVIGA", "NOMELAJE", "DIMLAJE", CAMADA_TITULO_SAPATA, "TITEIXOS")


Ponto = tuple[float, float]
Segmento = tuple[Ponto, Ponto]


@dataclass(frozen=True)
class CotaTQS:
    """Uma cota da fôrma do TQS: o valor escrito, a direção da medida (unitária) e os dois pontos medidos (m)."""
    texto: str
    valor: float                 # m, o que o texto diz
    direcao: Ponto
    a: Ponto
    b: Ponto
    posicao: Ponto               # onde está o texto
    linha: Ponto | None = None   # T.10: um ponto da linha de cota (o meio dela), m; None se não foi achada


@dataclass(frozen=True)
class FormasTQS:
    pilares: tuple[tuple[str, tuple[tuple[float, float], ...]], ...]      # (camada, contorno em m)
    circulos: tuple[tuple[str, tuple[float, float], float], ...]          # (camada, centro, raio), m
    textos: dict = field(default_factory=dict)                            # camada → [(texto, ponto em m)]
    sapatas: tuple[Segmento, ...] = ()                                    # T.4b: arestas da camada SAPATAS, m
    eixos: tuple[tuple[str, Segmento], ...] = ()                          # T.4c: (nome, linha), m
    cotas: tuple[CotaTQS, ...] = ()                                       # T.4c
    cotas_ilegiveis: tuple[str, ...] = ()                                 # T.4c: texto ≠ medida, ou sem os pontos
    insercoes: tuple[Ponto, ...] = ()                                     # T.4c: INSPIL (ponto de inserção), m
    linhas: tuple[Segmento, ...] = ()           # T.4c: faces das vigas (VIGAS), bordas (237) e furos (BURACO), m
    faces_vigas: tuple[Segmento, ...] = ()      # T.4e: só as faces das vigas (VIGAS), m
    bordas: tuple[Segmento, ...] = ()           # T.4e: só as bordas livres das lajes (237), m
    faces_ocultas: tuple[Segmento, ...] = ()    # T.10f: faces tracejadas das vigas invertidas (201), m
    degraus: tuple[Segmento, ...] = ()          # T.10f: degrau entre laje rebaixada e viga (101), m
    secoes_superiores: tuple[tuple[Ponto, ...], ...] = ()   # T.10f: seção de cima do pilar que muda de seção (241), m
    vazios: tuple[Segmento, ...] = ()           # D-1499: as linhas do X dos vazios (LINE no 241, «VAZIOS»), m


@dataclass(frozen=True)
class Diferenca:
    tipo: str               # "pilar", "viga", "laje", "sapata", "eixo" ou "cota"
    elemento: str           # nome
    mensagem: str
    posicao: Ponto | None = None   # m, onde olhar na planta (T.4d: o relatório leva até lá)
    elemento_id: str = ""          # T.4d: o elemento do Estructo (vazio se só o TQS o tem)


@dataclass
class ConferenciaForma:
    """T.4d: o que foi conferido numa planta (contagem por tipo) e as diferenças."""
    diferencas: list[Diferenca] = field(default_factory=list)
    conferidos: dict[str, int] = field(default_factory=dict)
    notas: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EntidadeForma:
    """Entidade da fôrma do TQS, igual para o DXF e para o DWG nativo (T.4g): camada pelo nome, coordenadas em cm."""
    camada: str
    tipo: str                                     # "LINE", "POLYLINE", "CIRCLE", "TEXT"
    pontos: tuple[tuple[float, float], ...] = ()  # LINE: início e fim; POLYLINE: vértices; CIRCLE/TEXT: centro/inserção
    fechada: bool = False
    raio: float = 0.0
    texto: str = ""                               # TEXT, já sem os códigos «%%c» (vira «Ø», como no Estructo)
    rotacao: float = 0.0                          # graus


def _entidades_dxf(caminho) -> list[EntidadeForma]:
    import ezdxf
    doc = ezdxf.readfile(str(caminho))
    saida = []
    for e in doc.modelspace():
        camada, tipo = e.dxf.layer.upper(), e.dxftype()
        if tipo == "LINE":
            saida.append(EntidadeForma(camada, tipo, ((e.dxf.start[0], e.dxf.start[1]), (e.dxf.end[0], e.dxf.end[1]))))
        elif tipo in ("POLYLINE", "LWPOLYLINE"):
            pts = e.points() if tipo == "LWPOLYLINE" else (v.dxf.location for v in e.vertices)
            saida.append(EntidadeForma(camada, "POLYLINE", tuple((q[0], q[1]) for q in pts), bool(e.is_closed)))
        elif tipo == "CIRCLE":
            c = e.dxf.center
            saida.append(EntidadeForma(camada, tipo, ((c[0], c[1]),), raio=e.dxf.radius))
        elif tipo in ("TEXT", "MTEXT"):
            p = e.dxf.insert
            saida.append(EntidadeForma(camada, "TEXT", ((p[0], p[1]),), texto=e.plain_text().strip(),
                                       rotacao=(e.dxf.rotation or 0.0) if tipo == "TEXT" else 0.0))
    return saida


def ler_formas(caminho: str | Path) -> FormasTQS:
    """A fôrma do TQS pelo `FOR<nnnn>.DXF` ou, T.4g, direto do `FOR<nnnn>.DWG` nativo do TQS (`formas_dwg`)."""
    if Path(caminho).suffix.upper() == ".DWG":
        from estructo.tqs.formas_dwg import entidades_dwg
        return formas_das_entidades(entidades_dwg(caminho))
    return formas_das_entidades(_entidades_dxf(caminho))


def formas_das_entidades(entidades) -> FormasTQS:
    pilares, circulos, textos, sapatas, linhas_eixo = [], [], {}, [], []
    cotas, ilegiveis, insercoes, outras, faces_v, bordas, ocultas, degraus = [], [], [], [], [], [], [], []
    cota_aberta, pontos_cota, tracos_cota = None, [], []
    superiores, eixo_alternativo, vazios = [], [], []

    def em_m(pts):
        return [(p[0] * CM, p[1] * CM) for p in pts]

    for e in entidades:
        camada, tipo = e.camada, e.tipo
        camada = NIVEIS_POR_NOME.get(camada, camada)
        if camada in CAMADAS_PILAR and tipo == "POLYLINE":
            pts = em_m(e.pontos)
            if len(pts) > 1 and math.dist(pts[0], pts[-1]) <= 1e-9:
                pts = pts[:-1]
            if len(pts) >= 3:
                pilares.append((camada, tuple(pts)))
        elif camada == CAMADA_SECAO_SUPERIOR and tipo == "POLYLINE":
            pts = em_m(e.pontos)
            if len(pts) > 1 and math.dist(pts[0], pts[-1]) <= 1e-9:
                pts = pts[:-1]
            if len(pts) >= 3:
                superiores.append(tuple(pts))
        elif camada == CAMADA_SECAO_SUPERIOR and tipo == "LINE":
            a, b = em_m(e.pontos)[:2]
            if math.dist(a, b) > 1e-9:
                vazios.append((a, b))
        elif camada in CAMADAS_PILAR and tipo == "CIRCLE":
            c = e.pontos[0]
            circulos.append((camada, (c[0] * CM, c[1] * CM), e.raio * CM))
        elif camada == "SAPATAS" and tipo in ("POLYLINE", "LINE"):
            pts = em_m(e.pontos)
            if tipo != "LINE" and e.fechada and len(pts) > 2:
                pts.append(pts[0])
            sapatas.extend((a, b) for a, b in itertools.pairwise(pts) if math.dist(a, b) > 1e-9)
        elif camada in CAMADAS_LINHAS and tipo in ("POLYLINE", "LINE"):
            pts = em_m(e.pontos)
            if tipo != "LINE" and e.fechada and len(pts) > 2:
                pts.append(pts[0])
            novas = [(a, b) for a, b in itertools.pairwise(pts) if math.dist(a, b) > 1e-9]
            outras.extend(novas)
            if camada == "VIGAS":
                faces_v.extend(novas)
            elif camada in CAMADAS_BORDAS:
                bordas.extend(novas)
        elif camada in (CAMADA_FACES_OCULTAS, CAMADA_DEGRAUS) and tipo in ("POLYLINE", "LINE"):
            pts = em_m(e.pontos)
            if tipo != "LINE" and e.fechada and len(pts) > 2:
                pts.append(pts[0])
            (ocultas if camada == CAMADA_FACES_OCULTAS else degraus).extend((a, b) for a, b in itertools.pairwise(pts) if math.dist(a, b) > 1e-9)
        elif camada == "INSPIL" and tipo == "LINE":
            insercoes.append(em_m(e.pontos[:1])[0])
        elif camada == "EIXOS" and tipo == "LINE":
            linhas_eixo.append(tuple(em_m(e.pontos[:2])))
        elif camada in CAMADAS_EIXO_ALTERNATIVAS and tipo == "LINE":
            eixo_alternativo.append(tuple(em_m(e.pontos[:2])))
        elif tipo == "COTA":                         # T.10: cotagem associativa do DWG nativo (`formas_dwg`)
            cota = _cota_do_dwg(e)
            if cota is None:
                ilegiveis.append("(DWG)")
            else:
                cotas.append(cota)
        elif camada == "COTAS" and tipo == "TEXT":
            if cota_aberta is not None:
                ilegiveis.append(cota_aberta.texto)
            cota_aberta, pontos_cota = e, []
        elif camada == "COTAS" and tipo == "LINE" and cota_aberta is not None \
                and math.dist(e.pontos[0], e.pontos[1]) <= 1e-9:
            pontos_cota.append(em_m(e.pontos[:1])[0])
            if len(pontos_cota) == 2:
                cota = _cota(cota_aberta, *pontos_cota, tracos_cota)
                if cota is None:
                    ilegiveis.append(cota_aberta.texto)
                else:
                    cotas.append(cota)
                cota_aberta, tracos_cota = None, []
        elif camada == "COTAS" and tipo == "LINE" and cota_aberta is None:
            tracos_cota.append(tuple(em_m(e.pontos[:2])))   # T.10: linha de cota, chamadas e tiques antes do TEXT
        if tipo == "TEXT" and camada in CAMADAS_TEXTO:
            textos.setdefault(camada, []).append((e.texto, em_m(e.pontos[:1])[0]))
    if cota_aberta is not None:
        ilegiveis.append(cota_aberta.texto)
    eixos = []

    def titulo(linha):                               # o nome é o TITEIXOS mais perto de uma das pontas
        perto = sorted((min(math.dist(q, linha[0]), math.dist(q, linha[1])), t)
                       for t, q in textos.get("TITEIXOS", []))
        return perto[0][1] if perto and perto[0][0] <= DISTANCIA_TITULO_EIXO else ""

    eixos = [(titulo(linha), linha) for linha in linhas_eixo]
    if not eixos:                 # T.10n (OBRA-1 FOR0002.DWG): eixos no nível 105; só a linha com título na ponta
        eixos = [(t, linha) for linha in eixo_alternativo if (t := titulo(linha)) and math.dist(*linha) > 1e-9]
    return FormasTQS(tuple(pilares), tuple(circulos), textos, tuple(sapatas), tuple(eixos), tuple(cotas),
                     tuple(ilegiveis), tuple(dict.fromkeys(insercoes)), tuple(outras), tuple(faces_v), tuple(bordas),
                     tuple(ocultas), tuple(degraus), tuple(superiores), tuple(vazios))


def texto_da_medida(medida_m: float) -> str:
    """O valor que o TQS escreve na cota da fôrma: cm com uma casa, sem o «.0» (FOR0004: «158.5», «19», «2501.9»)."""
    return f"{round(medida_m / CM, 1):.1f}".removesuffix(".0")


def _cota_do_dwg(e: EntidadeForma) -> CotaTQS | None:
    """T.10: a cota da cotagem associativa do DWG (`formas_dwg._cota_associativa`): pontos A, B, meio da linha de cota
    e texto, em cm; rotação = direção da medida. O texto é a medida (o bloco não guarda o valor escrito)."""
    a, b, meio, texto = ((q[0] * CM, q[1] * CM) for q in e.pontos)
    r = math.radians(e.rotacao)
    d = (math.cos(r), math.sin(r))
    medida = abs((b[0] - a[0]) * d[0] + (b[1] - a[1]) * d[1])
    if medida <= 1e-9:
        return None
    return CotaTQS(texto_da_medida(medida), round(medida / CM, 1) * CM, d, a, b, texto, meio)


def _linha_de_cota(tracos, d: Ponto, a: Ponto, b: Ponto) -> Ponto | None:
    """O meio da linha de cota entre os traços que vêm antes do TEXT no DXF: o traço paralelo à medida que cobre a
    projeção dos dois pontos medidos (as chamadas são perpendiculares e os tiques, curtos e oblíquos)."""
    ca, cb = sorted((a[0] * d[0] + a[1] * d[1], b[0] * d[0] + b[1] * d[1]))
    melhor = None
    for p, q in tracos:
        comp = math.dist(p, q)
        if comp <= 1e-9 or abs(((q[0] - p[0]) * d[1] - (q[1] - p[1]) * d[0]) / comp) > TOLERANCIA_PARALELO:
            continue
        cp, cq = sorted((p[0] * d[0] + p[1] * d[1], q[0] * d[0] + q[1] * d[1]))
        if cp <= ca + 1e-6 and cq >= cb - 1e-6 and (melhor is None or comp < melhor[0]):
            melhor = (comp, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
    return None if melhor is None else melhor[1]


def _cota(texto: EntidadeForma, a: Ponto, b: Ponto, tracos=()) -> CotaTQS | None:
    """A cota do TEXT e dos dois pontos medidos, se o valor escrito for a medida na direção do texto."""
    try:
        valor = float(texto.texto.strip().replace(",", ".")) * CM
    except ValueError:
        return None
    r = math.radians(texto.rotacao or 0.0)
    d = (math.cos(r), math.sin(r))
    medida = abs((b[0] - a[0]) * d[0] + (b[1] - a[1]) * d[1])
    if abs(medida - valor) > TOLERANCIA_TEXTO_COTA:
        return None
    p = texto.pontos[0]
    return CotaTQS(texto.texto.strip(), valor, d, a, b, (p[0] * CM, p[1] * CM), _linha_de_cota(tracos, d, a, b))


def _mesmo_contorno(a, b, tol: float) -> bool:
    return len(a) == len(b) and all(any(math.dist(p, q) <= tol for q in b) for p in a)


def _distancia_polilinha(p, pontos) -> float:
    from estructo.geometria import poligonos as pg
    if len(pontos) == 1:
        return math.dist(p, pontos[0])
    return min(pg.distancia_ponto_segmento(p, tuple(a), tuple(b)) for a, b in itertools.pairwise(pontos))


def _secoes_da_viga(viga) -> set[str]:
    from estructo.modelo.elementos import secoes_ao_longo
    return {f"{round(b * 100):g}/{round(h * 100):g}" for _s, b, h in secoes_ao_longo(viga)}


def _desnivel_cm(texto: str) -> int | None:
    """«-20» ou «30» (só o número, em cm) é o desnível do topo da viga na fôrma do TQS; «19/30» não é."""
    try:
        return int(texto)
    except ValueError:
        return None


def _desniveis_da_viga(viga) -> set[int]:
    """Desníveis da viga como a fôrma do TQS escreve (cm, positivo para cima): `dfs`, na rampa `dfs_fim` e o «dfs» de
    cada trecho de `secoes_trecho` (D-798)."""
    por_trecho = [t["dfs"] for t in (getattr(viga, "secoes_trecho", None) or []) if isinstance(t, dict) and "dfs" in t]
    return {round(-d * 100) for d in (viga.dfs, viga.dfs_fim, *por_trecho) if d is not None}


def _texto_desniveis(viga) -> str:
    return ", ".join(f"{d:g} cm" for d in sorted(_desniveis_da_viga(viga)))


def nomes_na_forma(planta_ldf) -> tuple[dict[str, str], set[str]]:
    """Pelo LDF da planta: o nome que a fôrma do TQS escreve em cada viga, pilar ou laje com título (`V901 'PAR1'` →
    «PAR1», as cortinas da OBRA-5; `P901 'PB1'`, `L8001 'E1'`) e as vigas fictícias (`FIC`), que a fôrma não
    nomeia. Os números do LDF têm prefixo por tipo (V, P, L), então um dicionário só serve aos três."""
    titulos = {v.nome: v.titulo for v in planta_ldf.vigas if v.titulo}
    titulos.update({x.nome: x.titulo for x in (*planta_ldf.pilares, *planta_ldf.lajes) if x.titulo})
    titulos.update(_nomes_compat(planta_ldf))
    return titulos, {v.nome for v in planta_ldf.vigas if v.ficticia}


def _nomes_compat(planta_ldf) -> dict[str, str]:
    """T.10f (OBRA-1 02-SUPERIOR, D-1211): o pilar de compatibilização com título numérico («P801 '0001' 28 NAS
    COMPAT») sai na fôrma do TQS como «PC» + o prefixo de numeração da planta + o número com dois dígitos («PC101»;
    a planta tem V101…V127 e P101). Sem título, o COMPAT fica com o número do LDF (OBRA-3 P108). Hipótese: prefixo =
    a centena mais comum dos números das vigas da planta (1 sem vigas numeradas); um só par de casos com fôrma."""
    import re
    from collections import Counter
    centenas = Counter(int(m.group(1)) // 100 for v in planta_ldf.vigas
                       for m in (re.fullmatch(r"V(\d+)", v.nome or ""),) if m and int(m.group(1)) >= 100)
    prefixo = centenas.most_common(1)[0][0] if centenas else 1
    saida = {}
    for x in planta_ldf.pilares:
        if "COMPAT" in (x.extras or "").split() and re.fullmatch(r"\d+", x.titulo or ""):
            saida[x.nome] = f"PC{prefixo}{int(x.titulo):02d}"
    return saida


def comparar(edificio, pavimento_id: str, formas: FormasTQS, tol: float = TOLERANCIA_M,
             titulos: dict[str, str] | None = None, ficticias: set[str] = frozenset()) -> list[Diferenca]:
    """As diferenças da planta do Estructo (ocorrência 1) com a fôrma do TQS (`conferir`). Vazio = as duas fôrmas
    conferem."""
    return conferir(edificio, pavimento_id, formas, tol, titulos, ficticias).diferencas


def conferir(edificio, pavimento_id: str, formas: FormasTQS, tol: float = TOLERANCIA_M,
             titulos: dict[str, str] | None = None, ficticias: set[str] = frozenset()) -> ConferenciaForma:
    """A planta do Estructo (ocorrência 1) × a fôrma do TQS: contorno e situação de cada pilar, nome e seção dos
    pilares, nome, seção e desnível das vigas (T.4a), nome e espessura das lajes, base, colarinho e nome das sapatas
    (T.4b), eixos e cotas (T.4c). `titulos` e `ficticias` vêm de `nomes_na_forma` (o Estructo guarda o número do
    LDF)."""
    from estructo import planta
    figs = [f for f in planta.figuras_da_planta(edificio, pavimento_id, "Nenhum") if f.camada == "ativo"]
    titulos = titulos or {}
    saida = _pilares_e_vigas(edificio, pavimento_id, figs, formas, tol, titulos, ficticias)
    conf = ConferenciaForma(saida)
    conf.conferidos["pilares"] = sum(f.tipo == "Pilar" for f in figs)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    conf.conferidos["vigas"] = sum(len(getattr(v, "pontos", []) or []) >= 2 for v in pav.vigas)
    conf.conferidos["faces de vigas"] = _faces_das_vigas(figs, formas, tol, titulos, saida)
    conf.conferidos["bordas de lajes"] = _bordas_das_lajes(figs, formas, tol, titulos, saida)
    conf.conferidos["lajes"] = _lajes(figs, formas, titulos, saida, edificio, pav)
    conf.conferidos["sapatas"] = _sapatas(pav, figs, formas, tol, saida)
    conf.conferidos["cotas"] = _cotas(edificio, pav, figs, formas, tol, saida, conf.notas)
    ids = {(titulos.get(f.nome, f.nome)): f.elemento_id for f in figs if f.nome}
    ids.update({f.nome: f.elemento_id for f in figs if f.nome})
    ids.update({titulos.get(v.nome, v.nome): v.id for v in pav.vigas})
    ids.update({v.nome: v.id for v in pav.vigas})
    conf.diferencas[:] = [replace(d, elemento_id=ids.get(d.elemento, "")) if d.elemento and d.tipo != "cota" else d
                          for d in conf.diferencas]
    if formas.cotas_ilegiveis:
        conf.notas.append(f"{len(formas.cotas_ilegiveis)} cota(s) da fôrma do TQS sem leitura segura (o valor escrito "
                          f"não é a medida entre os pontos): {', '.join(formas.cotas_ilegiveis[:10])}")
    return conf


def _pilares_e_vigas(edificio, pavimento_id, figs, formas: FormasTQS, tol, titulos, ficticias) -> list[Diferenca]:
    from estructo.geometria import poligonos as pg
    pilares = [f for f in figs if f.tipo == "Pilar"]
    saida: list[Diferenca] = []
    usados: set[int] = set()
    usados_c: set[int] = set()
    pendentes = []
    for f in pilares:
        contorno = tuple(tuple(q) for q in f.contornos[0])
        camada = CAMADA_DA_SITUACAO.get(f.situacao, "PILARES")
        achado = next((k for k, (_c, c) in enumerate(formas.pilares) if k not in usados
                       and _mesmo_contorno(contorno, c, tol)), None)
        if achado is None and f.contorno_abaixo and _variacao_de_secao(f, contorno, formas, usados, tol, saida):
            continue
        if achado is None and formas.circulos:
            cx, cy = pg.centroide(list(contorno))
            raio = math.sqrt(abs(pg.area_assinada(list(contorno))) / math.pi)
            k = next((k for k, (_c, c, r) in enumerate(formas.circulos) if k not in usados_c
                      and math.dist(c, (cx, cy)) <= tol and abs(r - raio) <= tol), None)
            if k is not None:
                usados_c.add(k)
                if formas.circulos[k][0] != camada:
                    saida.append(Diferenca("pilar", f.nome, f"{f.nome}: camada {formas.circulos[k][0]} no TQS × "
                                           f"{camada} no Estructo ({f.situacao})"))
                continue
        if achado is None:
            pendentes.append((f, contorno, camada))
            continue
        usados.add(achado)
        if formas.pilares[achado][0] != camada:
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: camada {formas.pilares[achado][0]} no TQS × {camada} "
                                   f"no Estructo ({f.situacao})"))
    # pilar sem contorno igual: o contorno livre mais próximo (mesmo número de vértices, centro a ≤ 0,50 m) é o dele,
    # deslocado ou com outra seção; uma diferença só, e o contorno do TQS conta como usado
    for f, contorno, camada in pendentes:
        cm = pg.centroide(list(contorno))
        livres = [(math.dist(cm, pg.centroide(list(c))), k) for k, (_c, c) in enumerate(formas.pilares)
                  if k not in usados and len(c) == len(contorno)]
        livres = [x for x in livres if x[0] <= DISTANCIA_PAREAMENTO]
        if livres:
            d, k = min(livres)
            usados.add(k)
            desvio = max(min(math.dist(p, q) for q in formas.pilares[k][1]) for p in contorno)
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: contorno do Estructo difere do da fôrma do TQS em até "
                                   f"{desvio * 100:.1f} cm (centro a {d * 100:.1f} cm; tolerância provisória "
                                   f"{tol * 1000:g} mm)"))
        else:
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: contorno do Estructo não está na fôrma do TQS "
                                   f"(tolerância provisória {tol * 1000:g} mm)"))
    for k, (camada, c) in enumerate(formas.pilares):
        if k not in usados:
            cx, cy = pg.centroide(list(c))
            saida.append(Diferenca("pilar", "", f"contorno de pilar ({camada}) na fôrma do TQS sem pilar no Estructo, "
                                   f"em ({cx:.2f}; {cy:.2f}) m"))
    for k, (camada, c, _r) in enumerate(formas.circulos):
        if k not in usados_c:
            saida.append(Diferenca("pilar", "", f"pilar circular ({camada}) na fôrma do TQS sem pilar no Estructo, "
                                   f"em ({c[0]:.2f}; {c[1]:.2f}) m"))
    # nomes e seções dos pilares
    nomes_tqs = formas.textos.get("NOMEPIL", [])
    dims = formas.textos.get("DIMPIL", [])
    por_nome = {titulos.get(f.nome, f.nome): f for f in pilares}
    for nome, p in nomes_tqs:
        f = por_nome.get(nome)
        if f is None:
            saida.append(Diferenca("pilar", nome, f"{nome}: pilar da fôrma do TQS que não está na planta do Estructo"))
            continue
        abaixo = [(math.dist(p, q), t) for t, q in dims if q[1] < p[1] and math.dist(p, q) <= DISTANCIA_SECAO_PILAR]
        if abaixo:
            dim = min(abaixo)[1]
            # T.10f (OBRA-1 P18): com variação de seção, o TQS escreve só a de cima, «14/30 (sup)»
            if dim.split()[0] not in {f.dimensao.split()[0], *(f.dimensao_superior or "").split()[:1]}:
                saida.append(Diferenca("pilar", nome, f"{nome}: seção {f.dimensao} no Estructo × {dim} no TQS"))
    for nome in sorted(set(por_nome) - {t for t, _p in nomes_tqs}):
        if nomes_tqs:
            saida.append(Diferenca("pilar", nome, f"{nome}: pilar sem nome na fôrma do TQS"))
    # vigas
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    vigas = [v for v in pav.vigas if len(getattr(v, "pontos", []) or []) >= 2]
    nomes_v = {t for t, _p in formas.textos.get("NOMEVIGA", [])}
    for nome in sorted(nomes_v - {titulos.get(v.nome, v.nome) for v in vigas}):
        saida.append(Diferenca("viga", nome, f"{nome}: viga da fôrma do TQS que não está na planta do Estructo"))
    if nomes_v:
        for v in sorted(vigas, key=lambda v: v.nome):
            if titulos.get(v.nome, v.nome) not in nomes_v and v.nome not in ficticias:
                saida.append(Diferenca("viga", v.nome, f"{v.nome}: viga sem nome na fôrma do TQS"))
    # etiquetas das vigas: a seção «b/h» e, logo abaixo, o desnível do topo em cm («-20» = 20 cm abaixo, «30» = 30 cm
    # acima; `Viga.dfs` positivo para baixo). A etiqueta é de uma das vigas mais próximas (perto de um cruzamento, a
    # do lado também conta: até `FOLGA_ETIQUETA` além da mais próxima)
    for texto, p in formas.textos.get("DIMVIGA", []):
        if not vigas:
            break
        sec = texto.split()[0] if texto.split() else texto
        dist = sorted((_distancia_polilinha(p, [tuple(q) for q in v.pontos]), k) for k, v in enumerate(vigas))
        perto = [vigas[k] for d, k in dist if d <= dist[0][0] + FOLGA_ETIQUETA]
        v = perto[0]
        desnivel = _desnivel_cm(sec)
        if desnivel is not None:
            if not any(desnivel in _desniveis_da_viga(w) for w in perto):
                saida.append(Diferenca("viga", v.nome, f"{v.nome}: desnível {_texto_desniveis(v)} no Estructo × "
                                       f"{sec} cm no TQS (etiqueta em ({p[0]:.2f}; {p[1]:.2f}) m)"))
            continue
        if not any(sec in _secoes_da_viga(w) for w in perto):
            secoes = _secoes_da_viga(v)
            saida.append(Diferenca("viga", v.nome, f"{v.nome}: seção {', '.join(sorted(secoes))} no Estructo × {sec} "
                                   f"no TQS (etiqueta em ({p[0]:.2f}; {p[1]:.2f}) m)"))
    return saida


def _variacao_de_secao(f, contorno, formas: FormasTQS, usados: set[int], tol, saida: list[Diferenca]) -> bool:
    """T.10f (OBRA-1 P18): o pilar que passa com variação de seção na planta é, na fôrma do TQS, a seção de cima no
    nível 241 e a parte da de baixo que morre (a de baixo menos a de cima) no PILMOR. True se a seção de cima está no
    241 (a parte que morre é conferida aqui: cada pedaço num PILMOR, senão uma diferença)."""
    import pyclipper
    from estructo.geometria.encontros import ESCALA
    if not any(_mesmo_contorno(contorno, c, tol) for c in formas.secoes_superiores):
        return False
    pc = pyclipper.Pyclipper()
    pc.AddPath([(round(x * ESCALA), round(y * ESCALA)) for x, y in f.contorno_abaixo], pyclipper.PT_SUBJECT, True)
    pc.AddPath([(round(x * ESCALA), round(y * ESCALA)) for x, y in contorno], pyclipper.PT_CLIP, True)
    for anel in pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO):
        parte = tuple((x / ESCALA, y / ESCALA) for x, y in anel)
        k = next((k for k, (cam, c) in enumerate(formas.pilares) if k not in usados and cam == "PILMOR"
                  and _mesmo_contorno(parte, c, tol)), None)
        if k is None:
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: a parte da seção de baixo que morre na planta não está "
                                   f"no PILMOR da fôrma do TQS (tolerância provisória {tol * 1000:g} mm)"))
        else:
            usados.add(k)
    return True


# --- T.4e: faces e pontas das vigas ----------------------------------------------------------------------------
def _arestas_da_figura(f) -> list[Segmento]:
    """As linhas que a planta do Estructo desenha para a viga: `arestas` (sem as do encontro com a viga de mesmo
    fundo, PLA-49) ou, sem elas, as arestas dos contornos."""
    if f.arestas is not None:
        return [(tuple(a), tuple(b)) for a, b in f.arestas if math.dist(a, b) > 1e-9]
    saida = []
    for c in f.contornos:
        pts = [tuple(q) for q in c]
        saida += [(a, b) for a, b in zip(pts, pts[1:] + pts[:1]) if math.dist(a, b) > 1e-9]
    return saida


def _trechos_descobertos(a: Ponto, b: Ponto, outras, tol: float) -> list[Segmento]:
    """Os trechos de `a`–`b` que nenhuma linha de `outras` cobre: linha quase paralela (seno até
    `SENO_MAXIMO_COBERTURA`) que, no trecho em que se projeta sobre `a`–`b`, fica a até `tol` da reta dele nas duas
    pontas desse trecho; vãos de até `tol` entre as cobertas contam como cobertos. T.4g (EST-ENC-CANTOS): a face de uma
    viga 2,7 cm fora de esquadro em 6,70 m (seno 0,004) cobre os 9,5 cm da ponta da outra viga a menos de 0,4 mm; o
    desvio conta no trecho comparado, não nas pontas distantes da linha inteira."""
    comp = math.dist(a, b)
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    cobertos = []
    for c, d in outras:
        lc = math.dist(c, d)
        if lc <= 1e-9 or abs(u[0] * (d[1] - c[1]) - u[1] * (d[0] - c[0])) / lc > SENO_MAXIMO_COBERTURA:
            continue
        (tc, oc), (td, od) = sorted((u[0] * (q[0] - a[0]) + u[1] * (q[1] - a[1]),
                                     u[0] * (q[1] - a[1]) - u[1] * (q[0] - a[0])) for q in (c, d))
        t0, t1 = max(tc, 0.0), min(td, comp)
        if td - tc <= 1e-12 or t1 < t0 - tol:
            continue

        def desvio(t):
            return abs(oc + (od - oc) * (min(max(t, tc), td) - tc) / (td - tc))
        if desvio(t0) > tol or desvio(t1) > tol:
            continue
        if td > -tol and tc < comp + tol:
            cobertos.append((t0, t1))
    vaos, fim = [], 0.0
    for t0, t1 in sorted(cobertos):
        if t0 - fim > tol:
            vaos.append((fim, t0))
        fim = max(fim, t1)
    if comp - fim > tol:
        vaos.append((fim, comp))
    return [((a[0] + u[0] * t0, a[1] + u[1] * t0), (a[0] + u[0] * t1, a[1] + u[1] * t1)) for t0, t1 in vaos]


def _no_pilar(p: Ponto, q: Ponto, pilares, tol: float) -> bool:
    """Trecho dentro de um contorno (pilar, viga) ou sobre a borda dele: a face de viga que o TQS desenha na camada
    do pilar, ou a borda da laje escondida pela viga."""
    from estructo.geometria import poligonos as pg
    m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    for c in pilares:
        if pg.ponto_no_poligono(m, c) != pg.FORA or _distancia_polilinha(m, list(c) + [c[0]]) <= tol:
            return True
    return False


def _faces_das_vigas(figs, formas: FormasTQS, tol, titulos, saida: list[Diferenca]) -> int:
    """T.4e: as linhas das vigas da planta do Estructo × a camada VIGAS da fôrma do TQS, nos dois sentidos. Cada trecho
    de mais de `tol` que só um dos dois desenha é uma diferença da viga mais próxima, com o comprimento: é assim que
    aparece a ponta da viga que termina antes ou depois da do TQS (a viga do LDF que para no eixo da viga do canto, e o
    TQS desenha até a face de fora dela). Trechos dentro ou sobre a face de um pilar não contam (o TQS desenha o
    pilar por cima). Fôrma sem a camada VIGAS: nada a conferir (0)."""
    vigas = [f for f in figs if f.tipo == "Viga"]
    tqs = list(formas.faces_vigas)
    if not vigas or not tqs:
        return 0
    # T.10f (OBRA-1 P18): a parte da seção de baixo que morre (PILMOR do TQS) também cobre a ponta da viga
    pilares = [tuple(tuple(q) for q in c) for f in figs if f.tipo == "Pilar"
               for c in (*f.contornos, *((f.contorno_abaixo,) if f.contorno_abaixo else ()))]
    nossas = [(f, s) for f in vigas for s in _arestas_da_figura(f)]
    linhas_est = [s for _f, s in nossas]

    def mais_perto(m):
        return min(vigas, key=lambda f: min(pg_dist(m, c) for c in f.contornos)).nome

    def pg_dist(m, c):
        return _distancia_polilinha(m, [tuple(q) for q in c] + [tuple(c[0])])

    def anotar(nome, p, q, so_no):
        comp = math.dist(p, q) * 100
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        outro = "TQS" if so_no == "Estructo" else "Estructo"
        nome_tela = titulos.get(nome, nome)
        saida.append(Diferenca("viga", nome_tela, f"{nome_tela}: {comp:.1f} cm de face da viga só no {so_no}, sem a "
                               f"linha no {outro} (de ({p[0]:.3f}; {p[1]:.3f}) a ({q[0]:.3f}; {q[1]:.3f}) m; "
                               f"tolerância provisória {tol * 1000:g} mm)", m))

    referencia = tqs + list(formas.degraus)      # a face junto à laje rebaixada vem no 101
    for f, (a, b) in nossas:
        for p, q in _trechos_descobertos(a, b, referencia, tol):
            if not _no_pilar(p, q, pilares, tol):
                anotar(f.nome, p, q, "Estructo")
    for a, b in tqs:
        for p, q in _trechos_descobertos(a, b, linhas_est, tol):
            if not _no_pilar(p, q, pilares, tol):
                anotar(mais_perto(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)), p, q, "TQS")
    # T.10f: as faces tracejadas (viga invertida rente ao fundo da laje) × o nível 201 do TQS, nos dois sentidos
    ocultas_est = [(f, (tuple(a), tuple(b))) for f in vigas for a, b in (f.arestas_ocultas or ())
                   if math.dist(a, b) > 1e-9]
    ocultas_tqs = list(formas.faces_ocultas)

    def anotar_oculta(nome, p, q, so_no):
        comp = math.dist(p, q) * 100
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        outro = "TQS" if so_no == "Estructo" else "Estructo"
        nome_tela = titulos.get(nome, nome)
        saida.append(Diferenca("viga", nome_tela, f"{nome_tela}: {comp:.1f} cm de face tracejada (viga invertida) só "
                               f"no {so_no}, sem a linha no {outro} (de ({p[0]:.3f}; {p[1]:.3f}) a ({q[0]:.3f}; "
                               f"{q[1]:.3f}) m; tolerância provisória {tol * 1000:g} mm)", m))

    for f, (a, b) in ocultas_est:
        for p, q in _trechos_descobertos(a, b, ocultas_tqs, tol):
            if not _no_pilar(p, q, pilares, tol):
                anotar_oculta(f.nome, p, q, "Estructo")
    for a, b in ocultas_tqs:
        for p, q in _trechos_descobertos(a, b, [s for _f, s in ocultas_est], tol):
            if not _no_pilar(p, q, pilares, tol):
                anotar_oculta(mais_perto(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)), p, q, "TQS")
    return len(vigas)


def _bordas_das_lajes(figs, formas: FormasTQS, tol, titulos, saida: list[Diferenca]) -> int:
    """T.4e: contorno das lajes. Só a borda livre aparece na fôrma (a que passa sob uma viga ou um pilar fica
    escondida, e a divisa entre duas lajes sem viga não é desenhada; cada trecho conta pelo ponto do meio): cada trecho
    do contorno da laje do Estructo fora das vigas e dos pilares tem de estar numa linha da camada 237 do TQS (ou numa face de viga, a laje que encosta na viga sem passar sob ela, ou no BURACO, o furo), e
    cada linha 237 do TQS, fora das vigas e dos pilares, num contorno de laje do Estructo. Fôrma sem nenhuma linha
    (VIGAS, 237, BURACO): nada a conferir (0)."""
    lajes = [f for f in figs if f.tipo == "Laje" and f.contornos and not f.sem_contorno]
    cobre = [tuple(tuple(q) for q in c) for f in figs if f.tipo in ("Pilar", "Viga")
             for c in (*f.contornos, *((f.contorno_abaixo,) if getattr(f, "contorno_abaixo", None) else ()))]
    nossas = []
    for f in lajes:
        for c in (*f.contornos, *f.furos):
            pts = [tuple(q) for q in c]
            nossas += [(f, (a, b)) for a, b in zip(pts, pts[1:] + pts[:1]) if math.dist(a, b) > 1e-9]
    referencia = list(formas.linhas)             # 237, faces das vigas e o BURACO (furo da laje)
    if not lajes or not referencia:
        return 0

    def anotar(f, p, q, so_no):
        comp = math.dist(p, q) * 100
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        outro = "TQS" if so_no == "Estructo" else "Estructo"
        nome = titulos.get(f.nome, f.nome) if f is not None else ""
        saida.append(Diferenca("laje", nome, f"{nome + ': ' if nome else ''}{comp:.1f} cm de borda livre de laje só no "
                               f"{so_no}, sem a linha no {outro} (de ({p[0]:.3f}; {p[1]:.3f}) a ({q[0]:.3f}; "
                               f"{q[1]:.3f}) m; tolerância provisória {tol * 1000:g} mm)", m))

    from estructo.geometria import poligonos as pg

    def divisa(f, p, q):
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        return any(g is not f and pg.ponto_no_poligono(m, c) == pg.BORDA for g in lajes for c in g.contornos)

    for f, (a, b) in nossas:
        for p, q in _trechos_descobertos(a, b, referencia, tol):
            if not _no_pilar(p, q, cobre, tol) and not divisa(f, p, q):
                anotar(f, p, q, "Estructo")
    linhas_est = [s for _f, s in nossas]
    for a, b in formas.bordas:
        for p, q in _trechos_descobertos(a, b, linhas_est, tol):
            if not _no_pilar(p, q, cobre, tol):
                m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                perto = min(lajes, key=lambda f: _distancia_polilinha(m, [tuple(x) for x in f.contornos[0]]
                                                                      + [tuple(f.contornos[0][0])]))
                anotar(perto, p, q, "TQS")
    return len(lajes)


# --- T.4b: lajes e sapatas -----------------------------------------------------------------------------------------
def _lajes(figs, formas: FormasTQS, titulos, saida: list[Diferenca], edificio=None, pav=None) -> int:
    """Nome e espessura de cada laje: o NOMELAJE do TQS é o título de uma laje do Estructo (pelo título do LDF), o
    «h=..» logo abaixo dele é a espessura dela, e o nome, se cair dentro de uma laje do Estructo, cai dentro dessa.
    Laje do Estructo sem nome na fôrma do TQS também é diferença (só se a fôrma tiver nomes de laje).
    Desnível do topo («-17» abaixo do nome = 17 cm abaixo; `Laje.rebaixo` positivo para baixo): cada DIMLAJE numérico
    é do nome mais próximo acima dele (até 30 cm para o lado e `DISTANCIA_DESNIVEL_LAJE` abaixo: no FOR0006 da OBRA-5 o «-127» da L402 está 1,07 m abaixo); laje rebaixada no Estructo sem número na fôrma também sai.
    Nome de escada lançada em qualquer planta do edifício não é diferença (a E1 do Térreo aparece também no Subsolo)."""
    from estructo.geometria import poligonos as pg
    lajes = [f for f in figs if f.tipo == "Laje"]
    por_nome = {titulos.get(f.nome, f.nome): f for f in lajes}
    nomes = formas.textos.get("NOMELAJE", [])
    dims = formas.textos.get("DIMLAJE", [])
    escadas = {x.nome for p in (edificio.pavimentos if edificio is not None else ()) for x in getattr(p, "escadas", [])}
    modelo = {titulos.get(x.nome, x.nome): x for x in (pav.lajes if pav is not None else ())}
    desniveis: dict[int, list[int]] = {}
    for t, q in dims:
        d = _desnivel_cm(t.replace(" ", ""))
        acima = [(p[1] - q[1], k) for k, (_n, p) in enumerate(nomes)
                 if d is not None and p[1] > q[1] and abs(p[0] - q[0]) <= 0.30 and p[1] - q[1] <= DISTANCIA_DESNIVEL_LAJE]
        # T.10f (OBRA-3 ático, L401 «-100»): o desnível também vem na mesma linha, à direita do nome
        ao_lado = [(q[0] - p[0], k) for k, (_n, p) in enumerate(nomes)
                   if d is not None and abs(p[1] - q[1]) <= 0.10 and 0.0 < q[0] - p[0] <= DISTANCIA_DESNIVEL_AO_LADO]
        if acima:
            desniveis.setdefault(min(acima)[1], []).append(d)
        elif ao_lado:
            desniveis.setdefault(min(ao_lado)[1], []).append(d)
    for k, (nome, p) in enumerate(nomes):
        f = por_nome.get(nome)
        if f is None and nome in escadas:
            continue
        laje = modelo.get(nome)
        if f is not None and laje is not None:
            no_modelo = round(-float(getattr(laje, "rebaixo", 0.0) or 0.0) * 100)
            no_tqs = desniveis.get(k, [])
            if any(d != no_modelo for d in no_tqs):
                saida.append(Diferenca("laje", nome, f"{nome}: desnível {no_modelo:g} cm no Estructo × "
                                       f"{', '.join(f'{d:g}' for d in no_tqs)} cm no TQS", p))
            elif not no_tqs and no_modelo != 0:
                saida.append(Diferenca("laje", nome, f"{nome}: desnível {no_modelo:g} cm no Estructo sem indicação "
                                       "na fôrma do TQS", p))
        if f is None:
            saida.append(Diferenca("laje", nome, f"{nome}: laje da fôrma do TQS que não está na planta do Estructo",
                                   p))
            continue
        onde = next((g for g in lajes if g.contornos and pg.ponto_no_poligono(p, g.contornos[0]) != pg.FORA
                     and not any(pg.ponto_no_poligono(p, furo) == pg.DENTRO for furo in g.furos)), None)
        if onde is not None and onde is not f:
            saida.append(Diferenca("laje", nome, f"{nome}: o nome da fôrma do TQS cai dentro da "
                                   f"{titulos.get(onde.nome, onde.nome)} do Estructo", p))
        abaixo = [(math.dist(p, q), t) for t, q in dims if q[1] < p[1] and math.dist(p, q) <= DISTANCIA_ESPESSURA_LAJE]
        if abaixo:
            dim = min(abaixo)[1]
            if dim.split()[0] != f.dimensao.split()[0]:
                saida.append(Diferenca("laje", nome, f"{nome}: espessura {f.dimensao} no Estructo × {dim} no TQS", p))
    if nomes:
        for nome in sorted(set(por_nome) - {t for t, _p in nomes}):
            f = por_nome[nome]
            saida.append(Diferenca("laje", nome, f"{nome}: laje sem nome na fôrma do TQS",
                                   f.posicao_rotulo if f.contornos else None))
    return len(lajes)


def _segmento_na_lista(a: Ponto, b: Ponto, lista, tol: float) -> bool:
    return any((math.dist(a, c) <= tol and math.dist(b, d) <= tol) or (math.dist(a, d) <= tol and math.dist(b, c) <= tol)
               for c, d in lista)


def _sapatas(pav, figs, formas: FormasTQS, tol, saida: list[Diferenca]) -> int:
    """Cada aresta da base (e, na sapata chanfrada, do colarinho e das quinas) da sapata do Estructo é uma linha da
    camada SAPATAS do TQS; o título da camada «73» mais perto da base é o da sapata. Arestas da camada SAPATAS que não
    são de nenhuma sapata do Estructo também são diferença (uma por grupo próximo)."""
    from estructo.geometria import poligonos as pg
    # T.10f (OBRA-2, 00-FUNDAÇÃO): o TQS desenha os blocos na mesma camada SAPATAS; sem eles, os 48 blocos saíam como
    # «linhas de sapata na fôrma do TQS sem sapata do Estructo»
    ids_sapatas = {s.id for s in getattr(pav, "sapatas", [])}
    # OBRA-1 (FOR0002): o bloco fora da camada SAPATAS (nenhuma linha nela) não se confere por ela
    ids = ids_sapatas | ({b.id for b in getattr(pav, "blocos", [])} if formas.sapatas else set())
    sapatas = [f for f in figs if f.elemento_id in ids]
    if not sapatas and not formas.sapatas:
        return 0
    usadas: set[int] = set()
    for f in sapatas:
        base = f.contornos[0]
        # no bloco, só o contorno (as arestas da figura são o símbolo das estacas, fora da camada SAPATAS)
        arestas = [(base[k], base[(k + 1) % len(base)]) for k in range(len(base))] + (
            list(f.arestas or ()) if f.elemento_id in ids_sapatas else [])
        faltam = [(a, b) for a, b in arestas if not _segmento_na_lista(a, b, formas.sapatas, tol)]
        for k, (c, d) in enumerate(formas.sapatas):
            if _segmento_na_lista(c, d, arestas, tol):
                usadas.add(k)
        if faltam:
            desvio = max(min(min(math.dist(a, c) + math.dist(b, d), math.dist(a, d) + math.dist(b, c)) / 2
                             for c, d in formas.sapatas) if formas.sapatas else math.inf for a, b in faltam)
            quanto = "" if math.isinf(desvio) else f" (a mais próxima a {desvio * 100:.1f} cm)"
            saida.append(Diferenca("sapata", f.nome, f"{f.nome}: {len(faltam)} de {len(arestas)} aresta(s) da sapata do "
                                   f"Estructo fora da fôrma do TQS{quanto}; tolerância provisória {tol * 1000:g} mm",
                                   pg.centroide(list(base))))
    sobra = [formas.sapatas[k] for k in range(len(formas.sapatas)) if k not in usadas]
    grupos: list[list[Segmento]] = []
    for seg in sobra:                                 # agrupa as sobras que se tocam (uma diferença por sapata)
        grupo = next((g for g in grupos if any(min(math.dist(p, q) for p in seg for q in s) <= 0.5 for s in g)), None)
        if grupo is None:
            grupos.append([seg])
        else:
            grupo.append(seg)
    com_diferenca = [f.contornos[0] for f in sapatas if any(d.tipo == "sapata" and d.elemento == f.nome
                                                             for d in saida)]
    for g in grupos:
        xs = [p[0] for s in g for p in s]
        ys = [p[1] for s in g for p in s]
        c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        if any(pg.ponto_no_poligono(c, base) != pg.FORA for base in com_diferenca):
            continue                                  # é a própria sapata deslocada, já contada nela
        saida.append(Diferenca("sapata", "", f"{len(g)} linha(s) de sapata na fôrma do TQS sem sapata do Estructo, em "
                               f"({c[0]:.2f}; {c[1]:.2f}) m", c))
    # títulos: o da camada «73» é o da sapata mais próxima (distância do texto à base)
    for nome, p in formas.textos.get(CAMADA_TITULO_SAPATA, []):
        if not sapatas:
            break
        d, f = min(((min(pg.distancia_ponto_segmento(p, a, b) for a, b in
                         zip(g.contornos[0], (*g.contornos[0][1:], g.contornos[0][0]))), g) for g in sapatas),
                   key=lambda x: x[0])
        dono = next((g for g in sapatas if g.nome == nome), None)
        if dono is not None and dono is not f and _titulo_da_sapata(p, dono, formas):
            continue
        if d > DISTANCIA_TITULO_SAPATA:
            saida.append(Diferenca("sapata", nome, f"{nome}: sapata da fôrma do TQS que não está na planta do Estructo",
                                   p))
        elif f.nome != nome:
            saida.append(Diferenca("sapata", f.nome, f"{f.nome}: título {nome} na fôrma do TQS", p))
    return len(sapatas)


def _titulo_da_sapata(p: Ponto, sapata, formas: FormasTQS) -> bool:
    """T.10f (OBRA-3 fundação, S11 e S14): o título da camada «73» que não fica junto da sua sapata (o «S11» 0,85 m
    acima dela, o «S14» entre a S11 e a S14) ainda é dela quando a sapata com esse nome está a até
    DISTANCIA_TITULO_SAPATA, ou quando a seção escrita logo abaixo do título (DIMPIL, «85/105») é a dela."""
    from estructo.geometria import poligonos as pg
    base = sapata.contornos[0]
    d = min(pg.distancia_ponto_segmento(p, a, b) for a, b in zip(base, (*base[1:], base[0])))
    if d <= DISTANCIA_TITULO_SAPATA:
        return True
    abaixo = [(math.dist(p, q), t) for t, q in formas.textos.get("DIMPIL", [])
              if q[1] < p[1] and math.dist(p, q) <= DISTANCIA_SECAO_PILAR]
    return bool(abaixo) and bool(sapata.dimensao) and min(abaixo)[1].split()[0] == sapata.dimensao.split()[0]


# --- T.4c: eixos e cotas -------------------------------------------------------------------------------------------
def _linhas_de_referencia(edificio, pav, figs) -> list[tuple[str, Segmento]]:
    """As linhas onde uma cota pode começar ou acabar: as arestas dos contornos (e dos furos) de todos os elementos
    da planta, as linhas desenhadas das sapatas e os eixos de locação visíveis na planta; e, como linha de
    comprimento zero, o ponto de inserção de cada pilar e a origem de cada sapata (a fôrma do TQS cota o centro do
    pilar ao eixo: FOR0002, «5» do eixo A ao P1)."""
    from estructo.modelo.elementos import eixo_visivel
    linhas = []
    for f in figs:
        rotulo = f"{f.tipo.lower()} {f.nome}".strip()
        for c in (*f.contornos, *f.furos):
            linhas += [(rotulo, (c[k], c[(k + 1) % len(c)])) for k in range(len(c))]
        if f.tipo in ("Bloco", "Viga") and f.arestas:     # T.10f: na viga, o degrau de altura no meio dela (V126)
            linhas += [(rotulo, tuple(a)) for a in f.arestas]
        if f.tipo in ("Pilar", "Bloco") and f.eixo:
            linhas.append((f"centro do {rotulo}", (tuple(f.eixo[0]), tuple(f.eixo[0]))))
        linhas += _tangentes(rotulo, f)
    linhas += _eixos_dos_blocos(pav)
    for x in getattr(edificio, "eixos", []) or []:
        if eixo_visivel(x, pav.id) and len(x.pontos) >= 2:
            linhas.append((f"eixo {x.nome}", (tuple(x.pontos[0]), tuple(x.pontos[-1]))))
    return linhas


VERTICES_CIRCULO = 12      # contorno com mais vértices que isto é o de um círculo (pilar, estaca broca)


def _tangentes(rotulo: str, f) -> list[tuple[str, Segmento]]:
    """D-1541 (10/12/2026, OBRA-1, Térreo): a fôrma do TQS cota o pilar circular (estaca broca P901 Ø25) pela tangente,
    a 12,5 cm do centro; o polígono do círculo no Estructo não tem a aresta reta ali e a cota ficava de fora. O
    quadrado circunscrito do contorno circular entra como referência (as quatro tangentes nas direções x e y)."""
    if f.tipo != "Pilar":
        return []
    saida = []
    for c in f.contornos:
        if len(c) <= VERTICES_CIRCULO:
            continue
        x0, x1 = min(q[0] for q in c), max(q[0] for q in c)
        y0, y1 = min(q[1] for q in c), max(q[1] for q in c)
        saida += [(f"tangente do {rotulo}", s) for s in (((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)),
                                                          ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)))]
    return saida


MARGEM_EIXO_BLOCO = 1.0   # m: D-1213 (hipótese) quanto o eixo do bloco passa do contorno


def _eixos_dos_blocos(pav) -> list[tuple[str, Segmento]]:
    """T.10n (OBRA-1 00-TOPO-FUND, FOR0002.DWG): o TQS desenha os dois eixos de cada bloco (nível 139, pela origem, nas
    direções do bloco) e a fôrma cota do eixo de locação até eles, num ponto qualquer da linha, não no centro. Cada
    eixo do bloco é referência: passa pela origem e vai `MARGEM_EIXO_BLOCO` além do contorno (D-1213, hipótese)."""
    from estructo.modelo import blocos as bl
    linhas = []
    for bloco in getattr(pav, "blocos", []) or []:
        try:
            local = [(float(x), float(y)) for x, y in bloco.contorno]
            if not local:
                continue
            xs, ys = [q[0] for q in local], [q[1] for q in local]
            m = MARGEM_EIXO_BLOCO
            for a, b in (((min(xs) - m, 0.0), (max(xs) + m, 0.0)), ((0.0, min(ys) - m), (0.0, max(ys) + m))):
                linhas.append((f"eixo do bloco {bloco.nome}",
                               (tuple(map(float, bl.para_planta(bloco, a))), tuple(map(float, bl.para_planta(bloco, b))))))
        except (TypeError, ValueError, AttributeError):
            continue
    return linhas


def _coordenadas(linhas, d: Ponto) -> list[tuple]:
    """As linhas perpendiculares à direção `d`: (coordenada ao longo de `d`, faixa lateral mín., máx., rótulo, e a
    reta: coordenada e posição lateral nas duas pontas). T.10f (OBRA-2 02-COBERTURA, V147 fora de esquadro 3 mm em
    2,44 m, igual no TQS e no Estructo): a face quase perpendicular (seno até `TOLERANCIA_PARALELO_COTA`) também vale, e
    a coordenada dela é tomada na posição lateral do ponto medido (`_referencia`), não numa ponta."""
    n = (-d[1], d[0])
    saida = []
    for rotulo, (a, b) in linhas:
        comp = math.dist(a, b)
        if comp > 1e-9 and abs(((b[0] - a[0]) * d[0] + (b[1] - a[1]) * d[1]) / comp) > TOLERANCIA_PARALELO_COTA:
            continue
        la, lb = a[0] * n[0] + a[1] * n[1], b[0] * n[0] + b[1] * n[1]
        ca, cb = a[0] * d[0] + a[1] * d[1], b[0] * d[0] + b[1] * d[1]
        saida.append((ca, min(la, lb), max(la, lb), rotulo, ca, cb, la, lb))
    return saida


def _coordenada_em(x, lat: float) -> float:
    """A coordenada da linha `x` (de `_coordenadas`) na posição lateral `lat` (a linha fora de esquadro)."""
    if len(x) < 8 or abs(x[7] - x[6]) < 1e-12:
        return x[0]
    f = min(1.0, max(0.0, (lat - x[6]) / (x[7] - x[6])))
    return x[4] + (x[5] - x[4]) * f


def _referencia(p: Ponto, d: Ponto, coords, tol: float):
    """A linha do Estructo onde o ponto medido da cota cai: uma face, eixo ou centro que passa pelo ponto (até `tol`
    nas duas direções; a chamada da cota nasce nela). A cota de corrente por fora da planta mede entre eixos, que
    atravessam a planta inteira e passam pelo ponto. Devolve (achou, coordenada da linha mais próxima, rótulo); só o
    alinhamento não basta (o P2 deslocado 2 cm cairia no centro da S7, logo abaixo)."""
    n = (-d[1], d[0])
    c, lat = p[0] * d[0] + p[1] * d[1], p[0] * n[0] + p[1] * n[1]
    if not coords:
        return False, None, ""
    passando = [x for x in coords if x[1] - tol <= lat <= x[2] + tol]
    perto = [x for x in passando if abs(_coordenada_em(x, lat) - c) <= tol]
    if perto:
        return True, _coordenada_em(perto[0], lat), perto[0][3]
    melhor = min(passando or coords, key=lambda x: (abs(_coordenada_em(x, lat) - c), x[3]))
    return False, _coordenada_em(melhor, lat), melhor[3]


def _linhas_do_tqs(formas: FormasTQS) -> list[tuple[str, Segmento]]:
    """As mesmas referências na própria fôrma do TQS (contornos e centros dos pilares, linhas das sapatas, eixos, faces
    das vigas, bordas livres e furos): a
    cota cujo ponto não cai em nenhuma delas mede algo que a fôrma não desenha (no FOR0002, três cotas medem de um
    ponto no eixo D a 3,5 cm do centro do P7, onde não há elemento), e não é conferível."""
    linhas = []
    for _c, cont in formas.pilares:
        linhas += [("pilar", (cont[k], cont[(k + 1) % len(cont)])) for k in range(len(cont))]
    linhas += [("centro de pilar", (q, q)) for q in formas.insercoes]
    linhas += [("pilar circular", (c, c)) for _c, c, _r in formas.circulos]
    linhas += [("sapata", seg) for seg in formas.sapatas]
    linhas += [("eixo", seg) for _n, seg in formas.eixos]
    linhas += [("viga ou laje", seg) for seg in formas.linhas]
    return linhas


def _cotas(edificio, pav, figs, formas: FormasTQS, tol, saida: list[Diferenca], notas: list[str]) -> int:
    """Cada cota do TQS (valor e dois pontos medidos) refeita no Estructo: os dois pontos precisam cair numa face de
    elemento ou num eixo do Estructo (até `tol` na direção da medida). Se o edifício do Estructo não tem eixos de
    locação (o LDF não os traz), valem os eixos da própria fôrma do TQS, e a nota diz quantas cotas dependem deles."""
    if not formas.cotas:
        return 0
    linhas = _linhas_de_referencia(edificio, pav, figs)
    sem_eixos = not any(r.startswith("eixo ") for r, _s in linhas)
    if sem_eixos and formas.eixos:
        linhas += [(f"eixo {nome} (do TQS)", seg) for nome, seg in formas.eixos]
    so_eixos_tqs = 0
    nao_conferiveis = []
    linhas_tqs = _linhas_do_tqs(formas)
    for cota in formas.cotas:
        coords = _coordenadas(linhas, cota.direcao)
        r = [_referencia(q, cota.direcao, coords, tol) for q in (cota.a, cota.b)]
        if all(ok for ok, _c, _r in r):
            if all(rot.endswith("(do TQS)") for _ok, _c, rot in r):
                so_eixos_tqs += 1
            continue
        coords_tqs = _coordenadas(linhas_tqs, cota.direcao)
        if not all(_referencia(q, cota.direcao, coords_tqs, tol)[0]
                   for q, (ok, _c, _r) in zip((cota.a, cota.b), r) if not ok):
            nao_conferiveis.append(cota)
            continue
        if any(c is None for _ok, c, _r in r):
            saida.append(Diferenca("cota", cota.texto, f"cota {cota.texto} do TQS sem face nem eixo do Estructo na "
                                   f"direção dela", cota.posicao))
            continue
        valor = abs(r[1][1] - r[0][1])
        soltos = [q for q, (ok, _c, _r) in zip((cota.a, cota.b), r) if not ok]
        onde = "; ".join(f"({q[0]:.2f}; {q[1]:.2f}) m" for q in soltos)
        saida.append(Diferenca("cota", cota.texto, f"cota {cota.texto} no TQS × {valor * 100:.1f} no Estructo (ponto "
                               f"medido sem face nem eixo do Estructo em {onde}; mais perto: "
                               f"{', '.join(rot for ok, _c, rot in r if not ok)})", cota.posicao))
    if nao_conferiveis:
        notas.append(f"{len(nao_conferiveis)} cota(s) da fôrma do TQS medem de um ponto sem elemento nem eixo na "
                     f"própria fôrma do TQS e não foram conferidas: "
                     + ", ".join(f"{c.texto} em ({c.posicao[0]:.2f}; {c.posicao[1]:.2f}) m" for c in nao_conferiveis))
    if sem_eixos and formas.eixos:
        notas.append(f"o edifício do Estructo não tem eixos de locação: as cotas foram conferidas também contra os "
                     f"{len(formas.eixos)} eixos da fôrma do TQS ({so_eixos_tqs} cota(s) só entre eixos do TQS, fora da contagem "
                     f"de conferidas)")
    return len(formas.cotas) - len(nao_conferiveis) - so_eixos_tqs


# --- T.4d: o edifício inteiro, pela pasta do TQS -------------------------------------------------------------------
@dataclass
class PlantaConferida:
    planta: str                          # nome da planta no TQS (= pavimento importado)
    pavimento_id: str
    arquivo: str = ""                    # o FOR<nnnn>.DXF lido ("" sem fôrma)
    conferencia: ConferenciaForma | None = None
    erro: str = ""


def arquivo_de_formas(pasta_planta: Path) -> tuple[Path | None, list[str]]:
    """O `FOR<nnnn>.DXF` da planta (o TQS grava um por planta, com o número dela). Com mais de um, o da planta: o
    número que tem os outros arquivos da planta (`FOR<nnnn>.GRE`, `.ESF`, `FOR<nnnn>M.*`...); empatados, o de número
    maior; com aviso. T.4g: sem DXF (o TQS com licença acadêmica não exporta), o `FOR<nnnn>.DWG` nativo do TQS.

    OBRA-3 R02 (09/12/2026, folha 010): a pasta 01-TERREO tinha, além da FOR0003.DWG da planta, uma FOR0004.DWG
    copiada da Superior; o «de número maior» trazia as cotas da Superior para o Térreo (59 de fora, as cadeias
    externas incompletas)."""
    import re
    arquivos = [f for f in pasta_planta.iterdir() if f.is_file()]
    for ext in ("DXF", "DWG"):
        achados = sorted(f for f in arquivos if re.fullmatch(rf"FOR\d+\.{ext}", f.name.upper()))
        if achados:
            def irmaos(f):
                raiz = f.stem.upper()
                return sum(1 for g in arquivos if g.stem.upper() in (raiz, raiz + "M") and g != f)
            escolhido = max(achados, key=lambda f: (irmaos(f), f.name.upper()))
            avisos = [f"{pasta_planta.name}: {len(achados)} fôrmas em {ext}; conferida a {escolhido.name}"] \
                if len(achados) > 1 else []
            return escolhido, avisos
    # D-1471 (10/12/2026, OBRA-1): o escritório renomeia a FOR<nnnn> da planta com o código da folha
    # («010-SCO-PLA-FOR-TER-R00.DXF»); sem FOR<nnnn>, a fôrma renomeada (não a de locação), da revisão mais alta
    for ext in ("DXF", "DWG"):
        achados = sorted(f for f in arquivos if f.suffix.upper() == f".{ext}"
                         and re.search(r"-PLA-FOR-(?!LOC)", f.name.upper()))
        if achados:
            escolhido = achados[-1]
            avisos = [f"{pasta_planta.name}: {len(achados)} fôrmas renomeadas em {ext}; conferida a {escolhido.name}"] \
                if len(achados) > 1 else []
            return escolhido, avisos
    return None, []


def conferir_edificio(edificio, pasta: str | Path) -> tuple[list[PlantaConferida], list[str]]:
    """Cada pavimento importado do TQS (nome = subpasta da planta) contra a fôrma em DXF da planta. Só lê a pasta do
    TQS. Planta sem `FOR<nnnn>.DXF` fica sem conferência (o TQS só grava o DXF quando a fôrma é exportada)."""
    from estructo.tqs.ldf import ler_ldf
    from estructo.unidades import KN_POR_TF
    raiz = Path(pasta)
    if not raiz.is_dir():
        raise ValueError(f"pasta não encontrada: {raiz}")
    subpastas = {d.name.upper(): d for d in raiz.iterdir() if d.is_dir()}
    saida, avisos = [], []
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        sub = subpastas.get(pav.nome.upper())
        if sub is None:
            continue
        item = PlantaConferida(pav.nome, pav.id)
        saida.append(item)
        arq, mais = arquivo_de_formas(sub)
        avisos += mais
        if arq is None:
            item.erro = "sem FOR<nnnn>.DXF nem FOR<nnnn>.DWG na pasta da planta"
            continue
        item.arquivo = arq.name
        titulos, ficticias = {}, set()
        ldf = next((f for f in sub.iterdir() if f.is_file() and f.name.upper() == f"{sub.name.upper()}.LDF"), None)
        try:
            if ldf is not None:
                titulos, ficticias = nomes_na_forma(ler_ldf(ldf.read_bytes(), KN_POR_TF, tolerante=True))
            item.conferencia = conferir(edificio, pav.id, ler_formas(arq), titulos=titulos, ficticias=ficticias)
            if arq.suffix.upper() == ".DWG":
                item.conferencia.notas.append(f"{arq.name}: fôrma lida do DWG do TQS; as cotas (cotagem associativa "
                                              "do TQS) não são lidas do DWG e ficam sem conferência")
        except (OSError, ValueError, ImportError) as erro:
            item.erro = f"{arq.name} não lido ({erro})"
        except Exception as erro:  # noqa: BLE001 - DXF corrompido do ezdxf: a planta fica sem conferência, as outras seguem
            item.erro = f"{arq.name} não lido ({type(erro).__name__}: {erro})"
    if not saida:
        avisos.append(f"{raiz}: nenhuma planta com o nome de um pavimento do edifício")
    return saida, avisos
