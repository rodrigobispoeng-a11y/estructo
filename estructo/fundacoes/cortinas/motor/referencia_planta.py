"""Referência (máscara) da planta importada de DXF (item 8.34c) — funções puras, sem Streamlit.

Decisão do engenheiro (2026-10-28 02:09Z e 02:10Z, docs/DUVIDAS.md D-150): a Planta pode importar
um desenho de referência, SÓ em DXF (DWG fica de fora: sem conversor instalado), posicionado
automaticamente na origem, numa camada discreta, com ímã nos vértices (que pode ser desligado) para
desenhar o alinhamento por cima, e um botão para excluí-lo. A referência é só desenho: não entra no
cálculo, no DXF, no IFC, na memória nem no quantitativo; fica gravada no .json do projeto (campo
opcional `referencia_planta`, validado por `validar`).

Leitura (`ler_dxf`), com ezdxf (entrada NÃO confiável: nada é executado; parse defensivo):
- tamanho máximo de 20 MB; arquivo vazio, DWG renomeado para .dxf (assinatura "AC10xx" no início)
  e arquivo que não é DXF dão ValueError com mensagem clara (sem traceback); DXF ASCII pelo
  `ezdxf.recover` e DXF BINÁRIO pelo mesmo carregador de `ezdxf.readfile` (o recover só lê texto);
- só o espaço do modelo; entidades lidas: LINE, LWPOLYLINE (com bojo), POLYLINE 2D/3D (malhas
  não), ARC, CIRCLE, ELLIPSE (no modelo e a que um bloco com escala não uniforme produz) e INSERT
  (blocos explodidos, também aninhados e MINSERT). TEXT, MTEXT, HATCH, DIMENSION, SPLINE (não
  aproximada nesta versão) e o resto são ignorados (contados no relatório);
- limites cobrados ANTES de gerar: cópias de MINSERT (linhas × colunas) contra MAX_ENTIDADES antes
  de expandir; pontos de arcos, bojos e elipses (no máximo 128 por volta) contra MAX_BRUTO antes de
  calculá-los — um DXF de poucos KB não consegue gerar milhões de entidades ou pontos;
- camadas desligadas ou congeladas são ignoradas; entidade da camada 0 dentro de um bloco fica na
  camada do INSERT (regra do AutoCAD) e segue o estado dela; entidade invisível é ignorada;
- arcos e círculos viram cordas de flecha máxima s = 2 mm: passo angular Δ = 2·acos(1 − s/r)
  (flecha da corda, s = r·(1 − cos(Δ/2))), limitado a [360°/128; 45°], n = ⌈varredura/Δ⌉;
- unidade por $INSUNITS: 4 = mm, 5 = cm, 6 = m. Sem unidade (0) ou com outra unidade, adota m
  (hipótese, D-150) e a tela oferece um seletor para trocar (`trocar_unidade`, sem perder dado);
- posição: translada para que o canto inferior esquerdo do extents do que foi lido vá para
  (0; 0) — desenhos em UTM ficam perto da origem. As coordenadas ficam GRAVADAS nas unidades do
  arquivo (já transladadas, arredondadas a 0,001 unidade); `polilinhas_m` dá os metros;
- limite: no máximo MAX_VERTICES = 20 000 vértices depois de simplificar. Se o lido já cabe, só
  uma passada LINEAR tira os pontos exatamente colineares (`_colineares`). Se não cabe,
  Visvalingam-Whyatt (M. Visvalingam e J. D. Whyatt, The Cartographic Journal 30(1), 1993) com fila
  de prioridade, O(n log n) — revisão da rodada 2: o Douglas-Peucker anterior era O(n²) no pior
  caso (zigue-zague de 16 000 vértices em 11 s). O limiar de área efetiva é o menor que deixa no
  máximo 20 000 vértices; acima de (diagonal/1000)² (o desenho perderia forma demais) ou com mais de
  20 000 pontas de linha (que nunca saem), ValueError com a contagem e o que fazer.

Ímã (`ima`): o ponto gruda no vértice da referência mais próximo dentro da tolerância (pontas e
vértices têm prioridade) e, se `segmentos`, no ponto mais próximo de um segmento (pé da
perpendicular, projeção ortogonal com t limitado a [0; 1]). O navegador repete a mesma regra
(interface/editor_planta/editor.js, função imaReferencia) com a tolerância em pixels convertida em
metros; tests/test_referencia_planta.py confere as duas.
"""
from __future__ import annotations

import io
import math
import re

MAX_BYTES = 20 * 1024 * 1024        # 20 MB
MAX_VERTICES = 20_000               # depois de simplificar
MAX_BRUTO = 1_000_000               # pontos lidos antes de simplificar (proteção)
MAX_ENTIDADES = 200_000             # entidades visitadas, com as dos blocos explodidos (proteção)
MAX_PROFUNDIDADE = 16               # blocos aninhados
FLECHA = 0.002                      # m: flecha máxima das cordas de arcos e círculos
PASSO_MIN = 2 * math.pi / 128       # rad
PASSO_MAX = math.pi / 4             # rad
CASAS = 3                           # arredondamento das coordenadas gravadas (unidades do arquivo)
LIMITE_COORD = 1e9                  # coordenadas gravadas (já transladadas)
# coordenadas lidas do arquivo, antes da translação: UTM em mm passa de 1e9 (norte 7 400 000 m =
# 7,4e9 mm); 1e12 deixa folga com resolução de ~1e-4 unidade em float64
LIMITE_COORD_ARQUIVO = 1e12

UNIDADES = {"mm": 0.001, "cm": 0.01, "m": 1.0}
INSUNITS = {4: "mm", 5: "cm", 6: "m"}
NOMES_INSUNITS = {1: "polegadas", 2: "pés", 3: "milhas", 7: "km", 8: "micropolegadas", 9: "mils",
                  10: "jardas", 11: "angstroms", 12: "nanômetros", 13: "mícrons", 14: "decímetros",
                  15: "decâmetros", 16: "hectômetros", 17: "gigâmetros", 18: "unidades astronômicas",
                  19: "anos-luz", 20: "parsecs", 21: "pés (US)", 22: "polegadas (US)", 23: "jardas (US)",
                  24: "milhas (US)"}
LIDAS = ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "INSERT")


def _fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", " ")


# ----------------------------------------------------------------------------- arcos
def passo_arco(r_m: float) -> float:
    """Passo angular (rad) das cordas de um arco de raio r (m): Δ = 2·acos(1 − s/r), s = FLECHA,
    limitado a [PASSO_MIN; PASSO_MAX] (flecha ≥ raio: PASSO_MAX)."""
    if not r_m > FLECHA:
        return PASSO_MAX
    return min(PASSO_MAX, max(PASSO_MIN, 2. * math.acos(1. - FLECHA / r_m)))


def _arco(cx, cy, r, a0, varredura, fator, ctx=None):
    """Pontos de um arco anti-horário a partir do ângulo a0 (rad), varredura (rad) > 0. Com `ctx`, o
    orçamento de pontos é cobrado ANTES de gerar (no máximo 128 cordas por volta)."""
    n = max(1, math.ceil(varredura / passo_arco(r * fator) - 1e-9))
    if ctx is not None:
        ctx.reservar(n + 1)
    return [(cx + r * math.cos(a0 + varredura * k / n), cy + r * math.sin(a0 + varredura * k / n))
            for k in range(n + 1)]


def _bojo(p0, p1, bojo, fator, ctx=None):
    """Pontos do trecho de polilinha com bojo de p0 a p1 (inclui p0, sem p1). bulge = tan(θ/4)."""
    if not bojo or (p0[0] == p1[0] and p0[1] == p1[1]):
        return [p0]
    from ezdxf.math import bulge_to_arc
    c, a0, a1, r = bulge_to_arc(p0, p1, bojo)
    varredura = (a1 - a0) % (2 * math.pi) or 2 * math.pi
    pts = _arco(c[0], c[1], r, a0, varredura, fator, ctx)
    if math.hypot(pts[0][0] - p0[0], pts[0][1] - p0[1]) > math.hypot(pts[-1][0] - p0[0], pts[-1][1] - p0[1]):
        pts.reverse()                                   # bojo negativo: arco horário
    pts[0] = (p0[0], p0[1])
    return pts[:-1]


# ----------------------------------------------------------------------------- simplificação
def _colineares(pts):
    """Passada LINEAR: tira o vértice exatamente colinear com o último que ficou e o seguinte, entre
    os dois (sem volta). Sem perda de forma. Usada quando a contagem já cabe no limite."""
    if len(pts) <= 2:
        return list(pts)
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        (ax, ay), (bx, by), (cx, cy) = out[-1], pts[k], pts[k + 1]
        cruz = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        escala = max(abs(bx - ax), abs(by - ay), abs(cx - bx), abs(cy - by), 1e-300)
        if abs(cruz) <= 1e-12 * escala * escala and (bx - ax) * (cx - bx) + (by - ay) * (cy - by) > 0:
            continue
        out.append(pts[k])
    out.append(pts[-1])
    return out


def areas_efetivas(pts):
    """Visvalingam-Whyatt (M. Visvalingam e J. D. Whyatt, "Line generalisation by repeated
    elimination of points", The Cartographic Journal 30(1), 1993): área efetiva de cada vértice =
    área do triângulo com os vizinhos ATUAIS no momento em que ele sai; sai sempre o de menor área
    (fila de prioridade, O(n log n)); a área atribuída nunca é menor que a do vértice que saiu antes
    (monotonia do artigo, para o corte por limiar valer). Pontas: infinito. Desempate pelo índice."""
    import heapq
    n = len(pts)
    area = [math.inf] * n
    if n <= 2:
        return area
    ant = list(range(-1, n - 1))
    seg = list(range(1, n + 1))
    atual = [0.] * n
    saiu = [False] * n

    def tri(i):
        (ax, ay), (bx, by), (cx, cy) = pts[ant[i]], pts[i], pts[seg[i]]
        return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2.

    fila = []
    for i in range(1, n - 1):
        atual[i] = tri(i)
        fila.append((atual[i], i))
    heapq.heapify(fila)
    pop, push = heapq.heappop, heapq.heappush
    vmax = 0.
    while fila:
        a, i = pop(fila)
        if saiu[i] or a != atual[i]:
            continue                                   # entrada velha (vizinho mudou)
        if a > vmax:
            vmax = a
        area[i] = vmax
        saiu[i] = True
        p, q = ant[i], seg[i]
        seg[p], ant[q] = q, p
        for v in (p, q):
            if 0 < v < n - 1 and not saiu[v]:
                novo = tri(v)
                if novo != atual[v]:                   # área igual: a entrada na fila continua valendo
                    atual[v] = novo
                    push(fila, (novo, v))
    return area


def simplificar(pts, area_limite):
    """Visvalingam-Whyatt: ficam as pontas e os vértices de área efetiva MAIOR que `area_limite`
    (unidade dos pontos ao quadrado)."""
    a = areas_efetivas(list(pts))
    return [p for p, e in zip(pts, a) if e > area_limite]


# ----------------------------------------------------------------------------- leitura
def _erro_formato(dados: bytes, nome: str) -> str | None:
    cab = bytes(dados[:32])
    if re.match(rb"AC1\d{3}", cab) or re.match(rb"AC\d\.\d", cab):
        return (f"«{nome}» é um arquivo DWG (renomeado para .dxf), não DXF. Só DXF é aceito: no CAD, "
                "use \"Salvar como\" → DXF e importe o .dxf.")
    if cab.startswith(b"AutoCAD Binary DXF"):
        return None
    texto = cab.lstrip(b"\xef\xbb\xbf").lstrip()
    if not texto[:1].isdigit():
        return (f"«{nome}» não é um arquivo DXF (um DXF de texto começa com o código de grupo 0 / "
                "SECTION). Exporte o desenho como DXF no CAD.")
    return None


class _Ctx:
    def __init__(self, ocultas, fator, blocos=None):
        self.blocos = blocos           # doc.blocks (tamanho explodido de cada bloco, `_tamanho_bloco`)
        self.memo_blocos: dict[str, int] = {}
        self.ocultas = ocultas
        self.fator = fator
        self.polilinhas = []
        self.n_bruto = 0
        self.n_ent = 0
        self.lidas: dict[str, int] = {}
        self.ignoradas: dict[str, int] = {}
        self.camadas_ocultas = 0
        self.avisos: list[str] = []
        self.pendente = 0              # pontos gerados da entidade atual, ainda não guardados

    def _estouro(self):
        raise ValueError(f"O desenho tem mais de {_fmt_int(MAX_BRUTO)} pontos antes de simplificar: "
                         "limpe o DXF (apague as camadas e os detalhes que não servem de referência) "
                         "e importe de novo.")

    def reservar(self, n):
        """Cobra n pontos do orçamento ANTES de gerá-los (arcos, bojos, elipses): uma entidade não
        consegue gerar milhões de pontos antes de o limite valer."""
        self.pendente += n
        if self.n_bruto + self.pendente > MAX_BRUTO:
            self._estouro()

    def guardar(self, pts, tipo):
        self.pendente = 0
        if self.n_bruto + len(pts) > MAX_BRUTO:
            self._estouro()
        pts = [(float(p[0]), float(p[1])) for p in pts]
        if len(pts) < 2 or not all(math.isfinite(x) and math.isfinite(y) and abs(x) < LIMITE_COORD_ARQUIVO
                                   and abs(y) < LIMITE_COORD_ARQUIVO for x, y in pts):
            self.ignoradas[tipo + " (inválida)"] = self.ignoradas.get(tipo + " (inválida)", 0) + 1
            return
        self.n_bruto += len(pts)
        self.polilinhas.append(pts)
        self.lidas[tipo] = self.lidas.get(tipo, 0) + 1

    def aviso(self, texto):
        if texto not in self.avisos:
            self.avisos.append(texto)


def _wcs(ocs, pts, z):
    from ezdxf.math import Vec3
    if ocs.transform:
        return [tuple(ocs.to_wcs(Vec3(x, y, z)))[:2] for x, y in pts]
    return pts


def _polilinha_ocs(ctx, e, verts, fechada, z, tipo):
    """verts = [(x, y, bojo)] no OCS da entidade."""
    m = len(verts)
    if not any(b for _, _, b in verts[: m if fechada else m - 1]):
        # sem bojo (o caso comum): os próprios vértices, cobrados de uma vez
        ctx.reservar(m + 1)
        pts = [(x, y) for x, y, _ in verts]
        if fechada and pts:
            pts.append(pts[0])
        ctx.guardar(_wcs(e.ocs(), pts, z), tipo)
        return
    pts = []
    for k in range(m if fechada else m - 1):
        x0, y0, b = verts[k]
        x1, y1, _ = verts[(k + 1) % m]
        if not b:
            ctx.reservar(1)
        pts += _bojo((x0, y0), (x1, y1), b, ctx.fator, ctx)
    if verts:
        pts.append(pts[0] if fechada and pts else (verts[-1][0], verts[-1][1]))
    ctx.guardar(_wcs(e.ocs(), pts, z), tipo)


def _geometria(ctx, e, t):
    if t == "LINE":
        s, f = e.dxf.start, e.dxf.end
        ctx.guardar([(s.x, s.y), (f.x, f.y)], t)
    elif t == "LWPOLYLINE":
        try:                       # vértices empacotados (x, y, larg. inicial, larg. final, bojo): rápido
            v = e.lwpoints.values
            verts = list(zip(v[:, 0].tolist(), v[:, 1].tolist(), v[:, 4].tolist())) if len(v) else []
        except (AttributeError, IndexError, TypeError):
            verts = [(float(x), float(y), float(b)) for x, y, b in e.get_points("xyb")]
        if len(verts) >= 2:
            _polilinha_ocs(ctx, e, verts, bool(e.closed), float(e.dxf.get("elevation", 0.) or 0.), t)
    elif t == "POLYLINE":
        if e.is_2d_polyline:
            verts = [(float(v.dxf.location.x), float(v.dxf.location.y), float(v.dxf.get("bulge", 0.) or 0.))
                     for v in e.vertices]
            z = float(e.dxf.elevation.z) if e.dxf.hasattr("elevation") else 0.
            if len(verts) >= 2:
                _polilinha_ocs(ctx, e, verts, bool(e.is_closed), z, t)
        elif e.is_3d_polyline:
            pts = [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in e.vertices]
            if e.is_closed and pts:
                pts.append(pts[0])
            ctx.guardar(pts, t)
        else:
            ctx.ignoradas["POLYLINE (malha)"] = ctx.ignoradas.get("POLYLINE (malha)", 0) + 1
    elif t in ("ARC", "CIRCLE"):
        c, r = e.dxf.center, float(e.dxf.radius)
        if not r > 0:
            ctx.ignoradas[t + " (inválida)"] = ctx.ignoradas.get(t + " (inválida)", 0) + 1
            return
        if t == "CIRCLE":
            a0, varredura = 0., 2 * math.pi
        else:
            a0 = math.radians(float(e.dxf.start_angle))
            varredura = (math.radians(float(e.dxf.end_angle)) - a0) % (2 * math.pi) or 2 * math.pi
        pts = _arco(c.x, c.y, r, a0, varredura, ctx.fator, ctx)
        if t == "CIRCLE":
            pts[-1] = pts[0]
        ctx.guardar(_wcs(e.ocs(), pts, c.z), t)
    elif t == "ELLIPSE":
        # parâmetros em passos de passo_arco(semieixo maior) — no máximo 128 por volta, cobrados antes
        # (o flattening adaptativo do ezdxf gera pontos sem limite numa elipse enorme)
        el = e.construction_tool()
        a = float(el.major_axis.magnitude)
        if not (math.isfinite(a) and a > 0):
            ctx.ignoradas[t + " (inválida)"] = ctx.ignoradas.get(t + " (inválida)", 0) + 1
            return
        p0 = float(el.start_param)
        varredura = (float(el.end_param) - p0) % (2 * math.pi) or 2 * math.pi
        n = max(1, math.ceil(varredura / passo_arco(a * ctx.fator) - 1e-9))
        ctx.reservar(n + 1)
        pts = [(v.x, v.y) for v in el.vertices([p0 + varredura * k / n for k in range(n + 1)])]
        ctx.guardar(pts, t)


def _tamanho_bloco(ctx, nome, pilha=()):
    """Entidades visitadas ao explodir o bloco `nome` (filhos + filhos dos blocos inseridos × cópias),
    contadas nas DEFINIÇÕES (barato), com memória e limitadas a MAX_ENTIDADES + 1 (sem inteiro
    enorme). Referência circular conta 0 (é cortada na explosão). Conservador: conta também o que
    estiver em camada desligada."""
    chave = nome.upper()
    if chave in ctx.memo_blocos:
        return ctx.memo_blocos[chave]
    if ctx.blocos is None or chave in pilha or len(pilha) >= MAX_PROFUNDIDADE:
        return 0
    try:
        bloco = ctx.blocos.get(nome)
    except Exception:
        bloco = None
    total = 0
    if bloco is not None:
        for f in bloco:
            total += 1
            if f.dxftype() == "INSERT":
                c = max(1, int(f.dxf.get("row_count", 1) or 1)) * max(1, int(f.dxf.get("column_count", 1) or 1))
                total += c * _tamanho_bloco(ctx, str(f.dxf.get("name", "")), pilha + (chave,))
            if total > MAX_ENTIDADES:
                total = MAX_ENTIDADES + 1
                break
    ctx.memo_blocos[chave] = total
    return total


def _estouro_entidades():
    raise ValueError(f"O desenho tem mais de {_fmt_int(MAX_ENTIDADES)} entidades (com os blocos "
                     "explodidos e as cópias de MINSERT): limpe o DXF e importe de novo.")


def _percorrer(ctx, entidades, camada_pai, pilha):
    for e in entidades:
        ctx.n_ent += 1
        if ctx.n_ent > MAX_ENTIDADES:
            _estouro_entidades()
        t = e.dxftype()
        if t not in LIDAS:
            ctx.ignoradas[t] = ctx.ignoradas.get(t, 0) + 1
            continue
        camada = str(e.dxf.get("layer", "0") or "0")
        if camada == "0" and camada_pai is not None:
            camada = camada_pai
        if camada.upper() in ctx.ocultas:
            ctx.camadas_ocultas += 1
            continue
        if e.dxf.get("invisible", 0):
            continue
        if t != "INSERT":
            try:
                _geometria(ctx, e, t)
            except ValueError:
                raise
            except Exception:                         # entidade malformada: pula, com aviso
                ctx.ignoradas[t + " (inválida)"] = ctx.ignoradas.get(t + " (inválida)", 0) + 1
            continue
        nome_b = str(e.dxf.get("name", ""))
        if nome_b.upper() in pilha:
            ctx.aviso(f"Bloco «{nome_b}» insere a si mesmo, direta ou indiretamente (referência circular): "
                      "a inserção repetida foi ignorada.")
            continue
        if len(pilha) >= MAX_PROFUNDIDADE:
            ctx.aviso(f"Blocos aninhados com mais de {MAX_PROFUNDIDADE} níveis: os mais internos foram ignorados.")
            continue
        ctx.lidas["INSERT"] = ctx.lidas.get("INSERT", 0) + 1
        try:
            # MINSERT: as cópias (linhas × colunas, até ~32767²) contam no limite de entidades ANTES de
            # expandir; o gerador é percorrido sem lista
            copias = max(1, int(e.dxf.get("row_count", 1) or 1)) * max(1, int(e.dxf.get("column_count", 1) or 1))
            # entidades que a explosão vai visitar (cópias × tamanho explodido do bloco, contado só nas
            # definições, sem transformar nada): recusa já, sem explodir um leque de 10^9
            if ctx.n_ent + copias * (1 + _tamanho_bloco(ctx, nome_b, pilha)) > MAX_ENTIDADES:
                _estouro_entidades()
            insercoes = e.multi_insert() if copias > 1 else (e,)
            for ins in insercoes:
                ctx.n_ent += 1 if copias > 1 else 0
                if ctx.n_ent > MAX_ENTIDADES:
                    _estouro_entidades()
                pulados = []
                filhos = ins.virtual_entities(skipped_entity_callback=lambda ent, msg: pulados.append(ent))
                _percorrer(ctx, filhos, camada, pilha + (nome_b.upper(),))
                if pulados:
                    ctx.aviso("Parte de um bloco com escala não uniforme não pôde ser explodida e foi ignorada.")
        except ValueError:
            raise
        except Exception:
            ctx.aviso(f"Bloco «{nome_b}» não pôde ser explodido e foi ignorado.")


def ler_dxf(dados: bytes, nome: str = "", unidade: str | None = None) -> tuple[dict, dict]:
    """Lê um DXF (bytes) e devolve (referência, relatório). A referência é o que fica gravado no
    projeto (ver `validar`); o relatório traz contagens e avisos para a tela. ValueError com a
    mensagem para o usuário em qualquer problema de leitura. `unidade` força a unidade (mm, cm, m)."""
    nome = str(nome or "referência.dxf")[:255]
    if not isinstance(dados, (bytes, bytearray)):
        raise ValueError("Referência: conteúdo do arquivo inválido.")
    if not bytes(dados[:4096]).strip():
        raise ValueError(f"«{nome}» está vazio.")
    if len(dados) > MAX_BYTES:
        raise ValueError(f"«{nome}» tem {len(dados) / 2**20:.1f} MB; o limite da referência é 20 MB. "
                         "Limpe o desenho (camadas e detalhes que não servem de referência) e exporte de novo.")
    if (msg := _erro_formato(dados, nome)) is not None:
        raise ValueError(msg)
    if unidade is not None and unidade not in UNIDADES:
        raise ValueError("Referência: unidade deve ser mm, cm ou m.")
    try:
        if bytes(dados[:18]) == b"AutoCAD Binary DXF":
            # DXF binário: o recover do ezdxf só lê texto; mesmo caminho de ezdxf.readfile, da memória
            from ezdxf.document import Drawing
            from ezdxf.lldxf.tagger import binary_tags_loader
            doc = Drawing.load(binary_tags_loader(bytes(dados)))
            auditor = doc.audit()
        else:
            from ezdxf import recover
            doc, auditor = recover.read(io.BytesIO(bytes(dados)))
    except Exception as exc:                          # parse defensivo: nunca traceback na tela
        raise ValueError(f"«{nome}» não pôde ser lido como DXF ({type(exc).__name__}). O arquivo pode "
                         "estar corrompido ou não ser DXF; exporte de novo no CAD.") from None
    try:
        codigo = int(doc.header.get("$INSUNITS", 0) or 0)
    except (TypeError, ValueError):
        codigo = 0
    unidade_arquivo = INSUNITS.get(codigo)
    avisos = []
    if unidade_arquivo is None:
        if codigo:
            avisos.append(f"A unidade do arquivo ($INSUNITS = {codigo}, {NOMES_INSUNITS.get(codigo, 'desconhecida')}) "
                          "não é mm, cm nem m: adotado m. Confira e troque a unidade se preciso.")
        else:
            avisos.append("O arquivo não informa a unidade ($INSUNITS): adotado m. Confira e troque a "
                          "unidade se preciso.")
    uni = unidade or unidade_arquivo or "m"
    fator = UNIDADES[uni]
    try:
        ocultas = {str(lay.dxf.name).upper() for lay in doc.layers if lay.is_off() or lay.is_frozen()}
        ctx = _Ctx(ocultas, fator, doc.blocks)
        _percorrer(ctx, doc.modelspace(), None, ())
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"«{nome}» não pôde ser lido como DXF ({type(exc).__name__}). O arquivo pode "
                         "estar corrompido; exporte de novo no CAD.") from None
    if not ctx.polilinhas:
        raise ValueError(f"«{nome}»: nenhuma linha lida (LINE, LWPOLYLINE, POLYLINE, ARC, CIRCLE ou "
                         "blocos) nas camadas visíveis do espaço do modelo.")
    xs = [x for p in ctx.polilinhas for x, _ in p]
    ys = [y for p in ctx.polilinhas for _, y in p]
    x0, y0 = min(xs), min(ys)
    largura, altura = max(xs) - x0, max(ys) - y0
    del xs, ys
    # translação ao canto inferior esquerdo e arredondamento; pontos repetidos seguidos saem
    pls = []
    for p in ctx.polilinhas:
        q = []
        for x, y in p:
            r = (round(x - x0, CASAS) + 0., round(y - y0, CASAS) + 0.)
            if not q or q[-1] != r:
                q.append(r)
        if len(q) >= 2:
            pls.append(q)
    if not pls:
        raise ValueError(f"«{nome}»: as linhas lidas são menores que 0,001 unidade do desenho.")
    lidos = sum(len(p) for p in pls)
    area_lim = 0.
    if lidos <= MAX_VERTICES:
        # já cabe: só a passada linear dos colineares (nada de simplificação)
        pls = [_colineares(p) for p in pls]
    else:
        # Visvalingam-Whyatt O(n log n): corta pelo limiar de área que deixa no máximo MAX_VERTICES
        # vértices; limiar acima de (diagonal/1000)² = recusa (o desenho perderia forma demais)
        areas = [areas_efetivas(p) for p in pls]
        pontas = sum(1 for a in areas for e in a if e == math.inf)
        finitas = sorted((e for a in areas for e in a if e != math.inf), reverse=True)
        livres = MAX_VERTICES - pontas
        diag = math.hypot(largura, altura)
        teto = max(diag * 1e-3, 0.001 / fator) ** 2
        if livres < 0:
            area_lim = math.inf
        elif livres < len(finitas):
            area_lim = finitas[livres]                   # fica quem tem área MAIOR que este
        if area_lim > teto:
            raise ValueError(
                f"«{nome}» tem {_fmt_int(lidos)} vértices ({_fmt_int(pontas)} pontas de linha) e não cabe "
                f"no limite da referência, {_fmt_int(MAX_VERTICES)} vértices, sem simplificar além de "
                "1/1000 da diagonal do desenho. Limpe o desenho (desligue ou apague camadas de armadura, "
                "hachuras explodidas, cotas e detalhes) e importe de novo.")
        pls = [[c for c, e in zip(p, a) if e > area_lim] for p, a in zip(pls, areas)]
    polilinhas = [[v for xy in p for v in xy] for p in pls]
    n = sum(len(p) // 2 for p in polilinhas)
    if area_lim > 0:
        avisos.append(f"Simplificada (Visvalingam-Whyatt, área efetiva até {area_lim * fator ** 2:.3g} m²): "
                      f"{_fmt_int(lidos)} → {_fmt_int(n)} vértices.")
    if ctx.camadas_ocultas:
        avisos.append(f"{_fmt_int(ctx.camadas_ocultas)} entidade(s) em camadas desligadas ou congeladas ignoradas.")
    avisos += ctx.avisos
    if auditor is not None and getattr(auditor, "has_errors", False):
        avisos.append(f"O arquivo tinha {len(auditor.errors)} erro(s) de estrutura, corrigidos na leitura.")
    ref = dict(versao=1, nome=nome, unidade=uni, unidade_arquivo=unidade_arquivo,
               origem=[float(x0), float(y0)], polilinhas=polilinhas)
    info = dict(vertices=n, vertices_lidos=lidos, simplificada=area_lim > 0, area_limite=area_lim * fator ** 2,
                polilinhas=len(polilinhas), lidas=dict(ctx.lidas), ignoradas=dict(ctx.ignoradas),
                camadas_ocultas=ctx.camadas_ocultas, largura=largura * fator, altura=altura * fator,
                avisos=avisos)
    return ref, info


# ----------------------------------------------------------------------------- referência gravada
def validar(ref) -> dict:
    """Valida o campo `referencia_planta` do projeto e devolve uma cópia normalizada (floats).
    ValueError com a mensagem se inválido."""
    w = "referencia_planta: "
    if not isinstance(ref, dict):
        raise ValueError(w + "objeto obrigatório.")
    if ref.get("versao") != 1 or isinstance(ref.get("versao"), bool):
        raise ValueError(w + "versão não suportada (esperado versao = 1).")
    nome = ref.get("nome", "")
    if not isinstance(nome, str) or len(nome) > 255:
        raise ValueError(w + "nome deve ser um texto de até 255 caracteres.")
    uni = ref.get("unidade")
    if uni not in UNIDADES:
        raise ValueError(w + "unidade deve ser mm, cm ou m.")
    ua = ref.get("unidade_arquivo")
    if ua is not None and ua not in UNIDADES:
        raise ValueError(w + "unidade_arquivo deve ser mm, cm, m ou null.")

    def num(v, limite=LIMITE_COORD):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) \
                or abs(v) > limite:
            raise ValueError(w + f"coordenadas devem ser números finitos (até {limite:.0e}).")
        return float(v)
    origem = ref.get("origem")
    if not isinstance(origem, list) or len(origem) != 2:
        raise ValueError(w + "origem deve ser [x, y].")
    pls = ref.get("polilinhas")
    if not isinstance(pls, list):
        raise ValueError(w + "polilinhas deve ser uma lista.")
    total, out = 0, []
    for p in pls:
        if not isinstance(p, list) or len(p) < 4 or len(p) % 2:
            raise ValueError(w + "cada polilinha é uma lista de pares x, y (ao menos 2 pontos).")
        total += len(p) // 2
        if total > MAX_VERTICES:
            raise ValueError(w + f"mais de {_fmt_int(MAX_VERTICES)} vértices; o limite é {_fmt_int(MAX_VERTICES)}.")
        out.append([num(v) for v in p])
    return dict(versao=1, nome=nome, unidade=uni, unidade_arquivo=ua, origem=[num(origem[0], LIMITE_COORD_ARQUIVO), num(origem[1], LIMITE_COORD_ARQUIVO)],
                polilinhas=out)


def trocar_unidade(ref: dict, unidade: str) -> dict:
    """Mesma referência com outra unidade (as coordenadas gravadas, nas unidades do arquivo, não
    mudam — trocar e voltar não perde nada). Cópia rasa (as listas de pontos são compartilhadas)."""
    if unidade not in UNIDADES:
        raise ValueError("Referência: unidade deve ser mm, cm ou m.")
    return dict(ref, unidade=unidade)


def polilinhas_m(ref: dict) -> list[list[float]]:
    """Polilinhas em metros, listas planas [x0, y0, x1, y1, …]."""
    f = UNIDADES[ref["unidade"]]
    if f == 1.:
        return [list(p) for p in ref["polilinhas"]]
    return [[v * f for v in p] for p in ref["polilinhas"]]


def n_vertices(ref: dict) -> int:
    return sum(len(p) // 2 for p in ref["polilinhas"])


def extents_m(ref: dict) -> tuple[float, float]:
    """(largura, altura) da referência em m (o canto inferior esquerdo é (0; 0))."""
    f = UNIDADES[ref["unidade"]]
    xs = [v for p in ref["polilinhas"] for v in p[0::2]]
    ys = [v for p in ref["polilinhas"] for v in p[1::2]]
    return (max(xs) * f, max(ys) * f) if xs else (0., 0.)


# ----------------------------------------------------------------------------- ímã
def _ima_pl(x, y, pls, tol, segmentos):
    """Mesma regra de imaReferencia (editor.js): pls em m (listas planas)."""
    melhor, dmin = None, tol
    for p in pls:
        for k in range(0, len(p) - 1, 2):
            d = math.hypot(p[k] - x, p[k + 1] - y)
            if d <= dmin:
                dmin, melhor = d, (p[k], p[k + 1])
    if melhor is not None:
        return dict(x=melhor[0], y=melhor[1], tipo="vertice")
    if not segmentos:
        return None
    dmin = tol
    for p in pls:
        for k in range(0, len(p) - 3, 2):
            ax, ay, bx, by = p[k], p[k + 1], p[k + 2], p[k + 3]
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 <= 0:
                continue
            t = max(0., min(1., ((x - ax) * dx + (y - ay) * dy) / l2))
            qx, qy = ax + t * dx, ay + t * dy
            d = math.hypot(qx - x, qy - y)
            if d <= dmin:
                dmin, melhor = d, (qx, qy)
    return None if melhor is None else dict(x=melhor[0], y=melhor[1], tipo="segmento")


def ima(ponto, ref, tol: float, segmentos: bool = True):
    """Ponto (x, y) em m grudado na referência: {x, y, tipo: "vertice" | "segmento"} ou None se nada
    está a até `tol` m. Vértices (pontas e vértices das polilinhas) têm prioridade; com `segmentos`,
    o ponto mais próximo de um segmento (pé da perpendicular, t em [0; 1])."""
    if isinstance(ref, dict):
        pls = polilinhas_m(ref)
    else:
        pls = ref                                    # já em m (listas planas)
    return _ima_pl(float(ponto[0]), float(ponto[1]), pls, float(tol), bool(segmentos))
