"""Drenagem em 3D (item 3.4) — cálculo puro, sem Streamlit.

Sólidos (para a Vista 3D, o corte e, no item 5.4, o quantitativo) da drenagem de cada trecho,
posicionados na planta com o MESMO posicionamento dos sólidos de concreto
(murocalc/geometria3d.py: linha de referência por tipologia, normal para o aterro, meia-esquadria
nos cantos, corte reto nas pontas — D-22) e na MESMA convenção do corte 2D
(interface/figura_drenagem.py — D-14):

- dreno no tardoz: coluna de BRITA encostada na face do fuste do lado do aterro, da face superior
  da base (y = h) até y_dreno = min(h muro − folga, h solo), com a espessura informada;
- dreno de fundo: TUBO perfurado no pé do fuste, sobre a base, no centro de um bloco de BRITA de
  lado Ø + 2·brita; o tubo é um prisma de N_LADOS lados com o raio que dá a MESMA área do círculo
  (r_eq = r·√(2π / (N·sen(2π/N))) — área do polígono regular N/2·r²·sen(2π/N)), logo o volume do
  tubo e o da brita em volta não são sub/superestimados pela facetagem; a brita é a união das
  faixas (coluna e bloco) MENOS o tubo;
- filtro de AREIA (se ligado, e só com o dreno no tardoz): envolve a brita do lado do aterro e
  por cima, faixas (y0, min(y1 + A, max(h solo, y1)), w + A) da figura 2D, menos a brita;
- BARBACÃS: fiada nas posições de murocalc.drenagem.posicoes_barbacas, eixo perpendicular ao
  trecho atravessando o fuste da face livre (saindo PROTRUSAO = 0,05 m para fora) até a face do
  aterro, boca externa na cota murocalc.drenagem.cota_barbacas e CAIMENTO de 5 % para fora
  (convenção de desenho, D-25); prisma oblíquo de N_LADOS lados com o raio equivalente em área;
  volume = π r² × comprimento horizontal. O barbacã ATRAVESSA o fuste (é um furo): o volume do
  concreto não é descontado (a favor da segurança no quantitativo de concreto);
- IMPERMEABILIZAÇÃO: não é sólido — SUPERFÍCIE (quadriláteros planos) na face do fuste em contato
  com o solo (de h até min(h solo, h muro)) e no topo do talão (L-INT), com a área em m²; a vista
  a desenha 2 mm para o lado do solo (película) — D-25;
- MANTA GEOCOMPOSTA drenante (MacDrain 2L do detalhe típico; decisões do engenheiro em 2026-10-22,
  D-14/D-25; `drainage.geotextile` {enabled, weight_gm2, overlap, roll_width}): SUPERFÍCIE que
  ENVOLVE TODA A BRITA (coluna do dreno no tardoz e bloco do dreno de fundo) — e, com ela, o tubo,
  que fica DENTRO da envoltória da brita (detalhe típico do engenheiro: "a manta deve envolver o
  tubo PEAD junto com uma camada de brita 01 e 02"; NÃO há luva separada em volta do tubo) —,
  INCLUSIVE as faces apoiadas no concreto (fundo sobre
  a base e encosto na face do fuste) — `linha_manta` é o CONTORNO FECHADO da brita na seção (o
  mesmo do corte 2D e do detalhe). Cada segmento da linha é extrudado entre os planos
  das pontas (como a impermeabilização) — faixa plana com a área exata (trapézio; triângulo se a
  faixa some antes do plano). Hipótese CONSERVADORA nos cantos (não subestimar área, mesma lógica
  de D-25 item 3): TAMPA (seção da brita, sem descontar o tubo) em toda ponta da brita que não
  continua em brita — ponta da polilinha aberta e, no canto com aterros opostos, o plano bissetor
  do trecho cuja drenagem NÃO é prolongada; o trecho prolongado leva as faixas da brita até
  a face do fuste do vizinho (concreto: sem tampa), recortadas no topo da base do vizinho e
  fechadas por baixo; na ligação de canto da brita (mesmo lado, larguras diferentes) soma TODAS as
  faces da peça de ligação, inclusive o fundo (superestima as faces encostadas — a favor).
  Recorte do concreto de ligação (L-INT ao lado de L-EXT) NÃO aplicado à manta (superestima).
  TRANSPASSE (`area_transpasse`, regra no docstring dela): uma só envoltória fechada (a da
  brita) de perímetro P e comprimento médio L = área das faixas / P: o × ((⌈L/(W − o)⌉ + 1)·P + L).
  Resumo por trecho: `manta_m2_liquida` (superfícies), `manta_m2_transpasse`, `manta_m2` (total)
  e `manta_kg` = total × gramatura / 1000. Transpasse não informado (None): 0 e aviso.

Seção → planta: um ponto (x, y) da seção vai para P = Vi + t·d + (x − x_ref)·n, Z = cota + y,
e cada peça é extrudada e cortada nos vértices por geometria3d.extrudar (meia-esquadria). Como a
seção da drenagem é decomposta em polígonos CONVEXOS (faixas horizontais entre as mudanças de
largura e, no bloco do dreno de fundo, fatias em volta do tubo), os sólidos são convexos.

Cantos (D-25, mesma regra conservadora do concreto em D-22): quando as faixas da drenagem dos
trechos vizinhos não se encontram no plano bissetor (espessuras diferentes do lado de dentro do
canto), a faixa é prolongada até a do vizinho por geometria3d.ligacoes_canto (peça
'ligacao_brita_k' / 'ligacao_areia_k', tipo 'brita' / 'areia'), sem sobrepor a drenagem nem o
concreto do vizinho. O tubo não é ligado (a curva do tubo é detalhe de obra).
Com ATERROS EM LADOS OPOSTOS ou TIPOLOGIAS DIFERENTES (as drenagens não se encontram), hipótese
CONSERVADORA (quantitativo), `prolongamentos_canto`: cada peça da seção de drenagem (brita, areia
e o tubo) de cada trecho é extrudada ALÉM do plano bissetor até o plano da face do fuste do
vizinho que ela encontra (w_viz = w1 do fuste vizinho se r = d·n_viz > 0, senão w2 — a mesma
convenção de geometria3d.ligacoes_canto; essa face é também o fim da ligação de concreto de D-22),
com geometria3d.extrudar (plano inicial = bissetor, plano final = face do vizinho). Onde o plano
final fica atrás do bissetor (drenagem do lado de FORA do canto) o comprimento é nulo e a peça é
aparada. A seção é cortada na cota do topo da base do vizinho (não entra na base dele). Peças
'prolongamento_<tipo>_k', com o vértice; o tubo prolongado conta no comprimento do tubo. Aviso
mantido: o detalhe de obra do canto é do engenheiro.
Conflitos com o concreto de ligação do D-22 (L-INT ao lado de L-EXT): a ligação do fuste de um
trecho entra além do plano bissetor; a drenagem do vizinho é recortada pelo plano da face desse
fuste (semiespaço do lado onde a drenagem do vizinho corre; `recortar`, fecho convexo) — sem
sobreposição; a sobra recortada é só o volume que o concreto já ocupa.
Barbacã cuja boca (protrusão de 0,05 m) cairia dentro da drenagem prolongada do vizinho fica
rente à face livre (sem protrusão).
"""
import math

import numpy as np
from scipy.spatial import ConvexHull

from estructo.fundacoes.cortinas.motor import drenagem as DR
from estructo.fundacoes.cortinas.motor import geometria3d as G
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S

N_LADOS = 16           # lados do prisma que representa tubo e barbacãs
PROTRUSAO = 0.05       # m: barbacã sai da face livre (pingadeira) — desenho
CAIMENTO = 0.05        # m/m: caimento do barbacã para fora — desenho (D-25)
TIPOS = ('brita', 'areia', 'tubo', 'barbaca')
TOL = 1e-9


# ----------------------------------------------------------------------------- polígonos
def area(p):
    return S.area_assinada(p)


def convexo(p, tol=1e-12):
    """Polígono anti-horário convexo (todas as viradas à esquerda ou alinhadas)."""
    n = len(p)
    for k in range(n):
        a, b, c = p[k], p[(k + 1) % n], p[(k + 2) % n]
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) < -tol:
            return False
    return True


def _limpo(pts):
    out = []
    for p in pts:
        p = (float(p[0]), float(p[1]))
        if not out or abs(p[0] - out[-1][0]) > TOL or abs(p[1] - out[-1][1]) > TOL:
            out.append(p)
    while len(out) > 1 and abs(out[0][0] - out[-1][0]) <= TOL and abs(out[0][1] - out[-1][1]) <= TOL:
        out.pop()
    if len(out) < 3 or area(out) <= 1e-12:
        return None
    return out


def raio_equivalente(r, n=N_LADOS):
    """Raio do polígono regular de n lados com a área do círculo de raio r:
    n/2·R²·sen(2π/n) = π r²  →  R = r·√(2π / (n·sen(2π/n)))."""
    return r * math.sqrt(2 * math.pi / (n * math.sin(2 * math.pi / n)))


def circulo(cx, cy, r, n=N_LADOS):
    """Polígono regular anti-horário de área π r², com vértices no topo e no fundo (n par)."""
    R = raio_equivalente(r, n)
    return [(cx + R * math.cos(math.pi / 2 + 2 * math.pi * k / n),
             cy + R * math.sin(math.pi / 2 + 2 * math.pi * k / n)) for k in range(n)]


def _corte_x(poli, y):
    """(x_min, x_max) da interseção da reta horizontal y com o polígono convexo, ou None."""
    xs = []
    n = len(poli)
    for k in range(n):
        (x0, y0), (x1, y1) = poli[k], poli[(k + 1) % n]
        if abs(y1 - y0) < 1e-15:
            if abs(y - y0) <= 1e-12:
                xs += [x0, x1]
            continue
        s = (y - y0) / (y1 - y0)
        if -1e-12 <= s <= 1 + 1e-12:
            xs.append(x0 + s * (x1 - x0))
    return (min(xs), max(xs)) if xs else None


# ----------------------------------------------------------------------------- seção
def _xface(sec):
    hb, H = sec['base_height'], sec['wall_height']
    return lambda y: S.x_face_aterro(sec, min(max(y, hb), H))


def faixas_drenagem(segment):
    """Faixas (y0, y1, w) encostadas na face do fuste — a convenção da figura 2D
    (interface/figura_drenagem.py): {'brita': [...], 'areia': [...], 'tubo': (cx, cy, r) | None,
    'y_dreno', 'coluna'}."""
    sec, so, d = segment['section'], segment['soil'], segment['drainage']
    H, hb = sec['wall_height'], sec['base_height']
    hs = so['h_soil']
    bd, fd = d['back_drain'], d['bottom_drain']
    xf = _xface(sec)
    brita = []
    y_dreno = min(H - bd['top_gap'], hs)
    coluna = bd['enabled'] and y_dreno > hb + 1e-6
    if coluna:
        brita.append((hb, y_dreno, bd['thickness']))
    tubo = None
    if fd['enabled']:
        Dt, g = fd['pipe_diameter'], fd['gravel']
        Wk = Dt + 2 * g
        brita.append((hb, hb + Wk, Wk))
        tubo = (xf(hb) + g + Dt / 2, hb + g + Dt / 2, Dt / 2)
    areia = []
    if bd['enabled'] and bd['sand_filter'] and brita:
        A = bd['sand_thickness']
        areia = [(y0, min(y1 + A, max(hs, y1)), w + A) for y0, y1, w in brita]
    return dict(brita=brita, areia=areia, tubo=tubo, y_dreno=y_dreno, coluna=coluna)


def _perfil(faixas, extra_y=()):
    """Fatias [(ya, yb, w)] do perfil da união das faixas (largura máxima das que cobrem a fatia)."""
    ys = sorted({y for f in faixas for y in f[:2]} | set(extra_y))
    out = []
    for ya, yb in zip(ys[:-1], ys[1:]):
        if yb - ya <= TOL:
            continue
        ym = (ya + yb) / 2
        w = max([f[2] for f in faixas if f[0] - TOL <= ym <= f[1] + TOL] or [0.])
        out.append((ya, yb, w))
    return out


def _faixa(xf, ya, yb, w0, w1):
    """Quadrilátero entre as larguras w0 e w1 medidas a partir da face do fuste, de ya a yb."""
    return _limpo([(xf(ya) + w0, ya), (xf(ya) + w1, ya), (xf(yb) + w1, yb), (xf(yb) + w0, yb)])


def secao_drenagem(segment):
    """Polígonos CONVEXOS anti-horários da drenagem na seção (x, y):
    {'brita': [...], 'areia': [...], 'tubo': [polígono] ou [], 'perfil_brita', 'perfil_externo'}
    perfil_* = fatias (ya, yb, w) — o externo é a união de brita e areia (usado para descontar o
    solo na vista, murocalc/solo3d.py, e nas ligações de canto)."""
    sec = segment['section']
    xf = _xface(sec)
    f = faixas_drenagem(segment)
    tubo = circulo(*f['tubo']) if f['tubo'] else None
    ys_tubo = sorted({p[1] for p in tubo}) if tubo else []
    pb = _perfil(f['brita'], [y for y in ys_tubo] if tubo else ())
    externo = _perfil(f['brita'] + f['areia'])
    brita = []
    for ya, yb, w in pb:
        if w <= TOL:
            continue
        yt0, yt1 = (ys_tubo[0], ys_tubo[-1]) if tubo else (0., -1.)
        if tubo and ya >= yt0 - TOL and yb <= yt1 + TOL:
            # fatia com o tubo no meio: brita à esquerda e à direita do polígono do tubo
            a0, a1 = _corte_x(tubo, ya), _corte_x(tubo, yb)
            esq = _limpo([(xf(ya), ya), (a0[0], ya), (a1[0], yb), (xf(yb), yb)])
            dir_ = _limpo([(a0[1], ya), (xf(ya) + w, ya), (xf(yb) + w, yb), (a1[1], yb)])
            brita += [q for q in (esq, dir_) if q]
        else:
            q = _faixa(xf, ya, yb, 0., w)
            if q:
                brita.append(q)
    areia = []
    for ya, yb, w_ext in externo:
        ym = (ya + yb) / 2
        wb = max([b[2] for b in f['brita'] if b[0] - TOL <= ym <= b[1] + TOL] or [0.])
        wa = max([a[2] for a in f['areia'] if a[0] - TOL <= ym <= a[1] + TOL] or [0.])
        if wa > wb + TOL:
            q = _faixa(xf, ya, yb, wb, wa)
            if q:
                areia.append(q)
    return dict(brita=brita, areia=areia, tubo=[tubo] if tubo else [],
                perfil_brita=_perfil(f['brita']), perfil_externo=externo, faixas=f)


def faixas_ligacao(segment):
    """{nome: (w1, w2, z1, z2)} das camadas de drenagem (fatias de brita e de areia), para
    geometria3d.ligacoes_canto — mesmo formato de geometria3d._faixas (D-22)."""
    sec = segment['section']
    xf = _xface(sec)
    xr = G.linha_referencia(segment)
    z0 = float(segment['base_level'])
    f = faixas_drenagem(segment)
    out = {}
    for k, (ya, yb, w) in enumerate(_perfil(f['brita'])):
        if w > TOL:
            xs = (xf(ya), xf(yb), xf(ya) + w, xf(yb) + w)
            out[f'brita_{k + 1}'] = (min(xs) - xr, max(xs) - xr, z0 + ya, z0 + yb)
    k = 0
    for ya, yb, _ in _perfil(f['brita'] + f['areia']):
        ym = (ya + yb) / 2
        wb = max([b[2] for b in f['brita'] if b[0] - TOL <= ym <= b[1] + TOL] or [0.])
        wa = max([a[2] for a in f['areia'] if a[0] - TOL <= ym <= a[1] + TOL] or [0.])
        if wa > wb + TOL:
            k += 1
            xs = (xf(ya) + wb, xf(yb) + wb, xf(ya) + wa, xf(yb) + wa)
            out[f'areia_{k}'] = (min(xs) - xr, max(xs) - xr, z0 + ya, z0 + yb)
    return out


# ----------------------------------------------------------------------------- sólidos
def _prisma_entre(base0, base1):
    """Malha do prisma (convexo) entre dois polígonos congruentes paralelos [[X, Y, Z]]; as faces
    são orientadas para fora (inverte se o volume sair negativo)."""
    n = len(base0)
    vertices = [list(p) for p in base0] + [list(p) for p in base1]
    faces = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))]
    for k in range(n):
        k1 = (k + 1) % n
        faces.append([k, k1, n + k1, n + k])
    if G.volume_poliedro(vertices, faces) < 0:
        faces = [list(reversed(f)) for f in faces]
    return vertices, faces


def _dados_trecho(project, i):
    s = project['segments'][i]
    nv = len(project['alignment']['vertices'])
    dx, dy, L = G.direcao(project, i)
    d = (dx, dy)
    nrm = G.normal_aterro(d, s['fill_side'])
    (x0, y0), _ = P.extremidades_trecho(project, i)
    m0 = G.plano_canto(project, i)
    m1 = G.plano_canto(project, (i + 1) % nv)
    return s, d, nrm, (x0, y0), L, m0, m1


def _t_extremos(w, d, nrm, L, m0, m1):
    """(t0, t1) da reta a w da linha de referência entre os planos das pontas (geometria3d)."""
    def k(m):
        return (nrm[0] * m[0] + nrm[1] * m[1]) / (d[0] * m[0] + d[1] * m[1])
    return (-w * k(m0) if m0 is not None else 0.0), (L - w * k(m1) if m1 is not None else L)


def _barbacas(project, i, rentes=()):
    s, d, nrm, (x0, y0), L, _, _ = _dados_trecho(project, i)
    wh = s['drainage']['weep_holes']
    if not wh['enabled']:
        return []
    sec = s['section']
    xr = G.linha_referencia(s)
    z0 = float(s['base_level'])
    r = wh['diameter'] / 2
    yb = DR.cota_barbacas(s)
    w_out = sec['a'] - xr - PROTRUSAO                       # face livre − protrusão
    w_in = S.x_face_aterro(sec, min(max(yb, sec['base_height']), sec['wall_height'])) - xr
    sol = []
    for k, t in enumerate(DR.posicoes_barbacas(L, wh['spacing'])):
        circ = circulo(0., 0., r)
        w_ext = w_out + PROTRUSAO if k in rentes else w_out

        def anel(w, z):
            return [[x0 + (t + a) * d[0] + w * nrm[0], y0 + (t + a) * d[1] + w * nrm[1], z + b]
                    for a, b in circ]
        verts, faces = _prisma_entre(anel(w_ext, z0 + yb), anel(w_in, z0 + yb + CAIMENTO * (w_in - w_ext)))
        sol.append(dict(id=f'{s["name"]}/barbaca_{k + 1}', trecho=i, nome_trecho=s['name'],
                        peca='barbaca', tipo='barbaca', vertice=None, vertices=verts, faces=faces,
                        volume=G.volume_poliedro(verts, faces), t=t))
    return sol


def _impermeabilizacao(project, i):
    """Quadriláteros planos da impermeabilização (face do fuste do lado do solo e topo do talão),
    com área e normal para o lado do solo."""
    s, d, nrm, (x0, y0), L, m0, m1 = _dados_trecho(project, i)
    sec, so = s['section'], s['soil']
    if not s['drainage']['waterproofing'] or so['h_soil'] <= sec['base_height'] + TOL:
        return []
    hb, H = sec['base_height'], sec['wall_height']
    xr = G.linha_referencia(s)
    z0 = float(s['base_level'])
    y_imp = min(so['h_soil'], H)
    pts = [(S.x_face_aterro(sec, y_imp), y_imp), (S.x_face_aterro(sec, hb), hb)]
    if s['typology'] == 'L-INT' and sec['B'] > pts[-1][0] + TOL:
        pts.append((sec['B'], hb))
    out = []
    for k in range(len(pts) - 1):
        (xa, ya), (xb, yb) = pts[k], pts[k + 1]
        ln = math.hypot(xb - xa, yb - ya)
        ns = (-(yb - ya) / ln, (xb - xa) / ln)               # normal na seção, para o solo
        cantos = []
        for (x, y), fim in (((xa, ya), False), ((xb, yb), False), ((xb, yb), True), ((xa, ya), True)):
            w = x - xr
            t0, t1 = _t_extremos(w, d, nrm, L, m0, m1)
            t = t1 if fim else t0
            cantos.append([x0 + t * d[0] + w * nrm[0], y0 + t * d[1] + w * nrm[1], z0 + y])
        a0, a1 = _t_extremos(xa - xr, d, nrm, L, m0, m1)
        b0, b1 = _t_extremos(xb - xr, d, nrm, L, m0, m1)
        area_q = ln * ((a1 - a0) + (b1 - b0)) / 2            # trapézio (lados paralelos a d)
        out.append(dict(id=f'{s["name"]}/impermeabilizacao_{k + 1}', trecho=i, nome_trecho=s['name'],
                        tipo='impermeabilizacao', pontos=cantos, area=area_q,
                        normal=[ns[0] * nrm[0], ns[0] * nrm[1], ns[1]]))
    return out


# ----------------------------------------------------------------------------- manta geocomposta
def manta_ligada(segment):
    g = segment['drainage'].get('geotextile') or {}
    return bool(g.get('enabled'))


def linha_manta(segment):
    """Linha da manta na seção (x, y) — decisão do engenheiro em 2026-10-22: ENVOLTÓRIA COMPLETA da
    brita, CONTORNO FECHADO (primeiro ponto repetido no fim): fundo apoiado na base (ou no solo),
    face externa, degraus, topo e o encosto na face do fuste. Anti-horário (normal externa =
    (dy, −dx)). [] sem brita."""
    sec = segment['section']
    f = faixas_drenagem(segment)
    fat = [q for q in _perfil(f['brita']) if q[2] > TOL]
    if not fat:
        return []
    xf = _xface(sec)
    pts = []

    def add(p):
        if not pts or abs(p[0] - pts[-1][0]) > TOL or abs(p[1] - pts[-1][1]) > TOL:
            pts.append((float(p[0]), float(p[1])))
    ya0 = fat[0][0]
    add((xf(ya0), ya0))                          # pé da brita na face do fuste
    for ya, yb, w in fat:                        # fundo, faces externas e degraus
        add((xf(ya) + w, ya))
        add((xf(yb) + w, yb))
    ytop = fat[-1][1]
    add((xf(ytop), ytop))                        # topo
    for ya, _, _ in reversed(fat):               # encosto na face do fuste, descendo
        add((xf(ya), ya))
    if len(pts) < 3:
        return []
    if abs(pts[-1][0] - pts[0][0]) > TOL or abs(pts[-1][1] - pts[0][1]) > TOL:
        pts.append(pts[0])
    return pts


def perimetro(linha):
    return sum(math.dist(a, b) for a, b in zip(linha, linha[1:]))


def area_transpasse(L, P_, overlap, roll_width):
    """Área de transpasse (m²) de UMA envoltória fechada de perímetro P_ (m) e comprimento médio
    L (m) ao longo do trecho — regra da decisão do engenheiro de 2026-10-22 (D-25; a mais simples
    defensável e conservadora, não normativa): panos TRANSVERSAIS ao trecho, cortados do rolo no
    perímetro da envoltória, cada um cobrindo W − o ao longo do trecho (W = largura do rolo,
    o = transpasse):
      n_t = ⌈L / (W − o)⌉ + 1   emendas transversais de comprimento P_ (entre os panos e uma em
                                cada ponta: com a tampa ou com a manta do vizinho — no canto conta
                                nos dois trechos, a favor);
      área = o × (n_t × P_ + L)  (+ o fechamento longitudinal da envoltória sobre si mesma).
    overlap None (não informado) ou 0 → 0."""
    if not overlap or L <= TOL or P_ <= TOL:
        return 0.0
    n_t = math.ceil(L / (roll_width - overlap) - 1e-9) + 1
    return overlap * (n_t * P_ + L)


def _secao_brita_tampa(segment, y_min=None):
    """Polígonos (quadriláteros por fatia) da seção da brita, sem descontar o tubo (tampa)."""
    sec = segment['section']
    xf = _xface(sec)
    out = []
    for ya, yb, w in _perfil(faixas_drenagem(segment)['brita']):
        if y_min is not None:
            ya = max(ya, y_min)
        if w > TOL and yb > ya + TOL:
            q = _faixa(xf, ya, yb, 0., w)
            if q:
                out.append(q)
    return out


def _area_poligono_3d(pts):
    """Área (Newell) e normal unitária de um polígono plano em 3D."""
    v = np.asarray(pts, float)
    n = np.zeros(3)
    for k in range(len(v)):
        n += np.cross(v[k], v[(k + 1) % len(v)])
    a = float(np.linalg.norm(n))
    return a / 2, (n / a if a > 0 else n)


def _tira(A, B, tA, tB, origem, d, nrm, xr, z0):
    """Faixa plana da manta entre os pontos A e B da seção, de t0 a t1 em cada ponta (t ao longo
    de d, a partir de `origem`). Na faixa, t0 e t1 variam linearmente de A para B; a região é
    {t0(s) <= t <= t1(s)} — trapézio, ou triângulo se a faixa some no meio. Devolve (pontos 3D,
    área) ou None. Área = |AB| × área no plano (s, t)."""
    (xa, ya), (xb, yb) = A, B
    ln = math.hypot(xb - xa, yb - ya)
    la, lb = tA[1] - tA[0], tB[1] - tB[0]
    if ln <= TOL or (la <= TOL and lb <= TOL):
        return None
    if la >= -TOL and lb >= -TOL:
        st = [(0., tA[0]), (1., tB[0]), (1., tB[1]), (0., tA[1])]
    else:
        s0 = la / (la - lb)
        t_cruz = tA[0] + s0 * (tB[0] - tA[0])
        st = ([(0., tA[0]), (s0, t_cruz), (0., tA[1])] if la > 0 else
              [(s0, t_cruz), (1., tB[0]), (1., tB[1])])
    area_st = abs(area(st)) if len(st) >= 3 else 0.0
    if area_st * ln <= 1e-12:
        return None
    pts = []
    for s_, t in st:
        x, y = xa + s_ * (xb - xa), ya + s_ * (yb - ya)
        w = x - xr
        pts.append([origem[0] + t * d[0] + w * nrm[0], origem[1] + t * d[1] + w * nrm[1], z0 + y])
    return pts, area_st * ln


def _sup_manta(id_, i, s, pontos, area_, normal, parte):
    """parte: 'brita' (faixas da envoltória da brita), 'tampa' ou
    'ligacao' (faces da ligação de canto)."""
    return dict(id=id_, trecho=i, nome_trecho=s['name'], tipo='manta', parte=parte, pontos=pontos,
                area=area_, normal=[float(c) for c in normal])


def _faixas_manta(i, s, linha, origem, d, nrm, xr, z0, L, m0, m1, prefixo, parte='brita'):
    out = []
    for k in range(len(linha) - 1):
        A, B = linha[k], linha[k + 1]
        r = _tira(A, B, _t_extremos(A[0] - xr, d, nrm, L, m0, m1),
                  _t_extremos(B[0] - xr, d, nrm, L, m0, m1), origem, d, nrm, xr, z0)
        if r is None:
            continue
        ln = math.hypot(B[0] - A[0], B[1] - A[1])
        ns = ((B[1] - A[1]) / ln, -(B[0] - A[0]) / ln)          # normal externa à brita
        out.append(_sup_manta(f'{prefixo}manta_{k + 1}', i, s, r[0], r[1],
                              [ns[0] * nrm[0], ns[0] * nrm[1], ns[1]], parte))
    return out


def _tampas_manta(i, s, origem, d, nrm, xr, z0, L, m0, m1, fim, prefixo, normal):
    """Tampas da manta na ponta (fim=False: plano inicial; True: final) — seção da brita."""
    out = []
    for k, poli in enumerate(_secao_brita_tampa(s)):
        pts = []
        for x, y in poli:
            w = x - xr
            t = _t_extremos(w, d, nrm, L, m0, m1)[1 if fim else 0]
            pts.append([origem[0] + t * d[0] + w * nrm[0], origem[1] + t * d[1] + w * nrm[1], z0 + y])
        a, _ = _area_poligono_3d(pts)
        if a > 1e-12:
            out.append(_sup_manta(f'{prefixo}manta_tampa_{k + 1}', i, s, pts, a, normal, 'tampa'))
    return out


def _manta_trecho(project, i):
    """Faixas da manta do trecho (envoltória da brita, com o tubo dentro) entre os planos das pontas
    + tampas nas pontas da polilinha aberta (corte reto, m = None)."""
    s, d, nrm, origem, L, m0, m1 = _dados_trecho(project, i)
    if not manta_ligada(s):
        return []
    linha = linha_manta(s)
    if not linha:
        return []
    xr = G.linha_referencia(s)
    z0 = float(s['base_level'])
    pre = f'{s["name"]}/'
    out = _faixas_manta(i, s, linha, origem, d, nrm, xr, z0, L, m0, m1, pre)
    if m0 is None:
        out += _tampas_manta(i, s, origem, d, nrm, xr, z0, L, m0, m1, False, pre + 'inicio_',
                             [-d[0], -d[1], 0.])
    if m1 is None:
        out += _tampas_manta(i, s, origem, d, nrm, xr, z0, L, m0, m1, True, pre + 'fim_',
                             [d[0], d[1], 0.])
    return out


def _linha_acima(linha, y_min):
    """Parte com y >= y_min do contorno FECHADO `linha` (recorte de polígono por semiplano,
    Sutherland–Hodgman): o corte vira um trecho horizontal em y_min — a brita apoiada no topo da
    base do vizinho também é envolvida (envoltória completa). Devolve a linha fechada ou []."""
    pol = linha[:-1]
    out = []
    n = len(pol)
    for k in range(n):
        p, q = pol[k], pol[(k + 1) % n]
        fp, fq = p[1] - y_min, q[1] - y_min
        if fp >= -TOL:
            out.append(p)
        if (fp > TOL and fq < -TOL) or (fp < -TOL and fq > TOL):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), y_min))
    if len(out) < 3:
        return []
    return out + [out[0]]


def _manta_canto_opostos(project, k):
    """Canto com aterros opostos (mesma convenção de `prolongamentos_canto`): o trecho cuja
    drenagem é prolongada leva as faixas da manta (envoltória da brita) até a face
    do fuste do vizinho, recortadas no topo da base do vizinho (fechadas por baixo); o trecho cuja
    drenagem não é prolongada (faixas de área nula) ganha a TAMPA no plano bissetor."""
    m = G.plano_canto(project, k)
    if m is None:
        return []
    nseg = P.n_segments(project['alignment'])
    ia, ib = (k - 1) % nseg, k % nseg
    V = G._vertices(project)[k]
    segs = project['segments']
    out = []
    for idx, outro, sentido in ((ia, ib, 1.), (ib, ia, -1.)):
        s, so = segs[idx], segs[outro]
        if not manta_ligada(s):
            continue
        linha = linha_manta(s)
        if not linha:
            continue
        dx, dy, _ = G.direcao(project, idx)
        n = G.normal_aterro((dx, dy), s['fill_side'])
        d = (sentido * dx, sentido * dy)
        ox, oy, _ = G.direcao(project, outro)
        n_o = G.normal_aterro((ox, oy), so['fill_side'])
        r = d[0] * n_o[0] + d[1] * n_o[1]
        if abs(r) < 1e-9:
            continue
        w1, w2 = G._faixas(so)['fuste'][:2]
        L = (w1 if r > 0 else w2) / r
        xr = G.linha_referencia(s)
        z0 = float(s['base_level'])
        y_min = float(so['base_level']) + so['section']['base_height'] - z0
        pre = f'V{k}/{s["name"]}/prolongamento_'
        faixas = _faixas_manta(idx, s, _linha_acima(linha, y_min), V, d, n, xr, z0, L, m, n_o, pre)
        if sum(q['area'] for q in faixas) > 1e-9:
            out += faixas
        else:
            sg = 1. if (m[0] * d[0] + m[1] * d[1]) > 0 else -1.
            out += _tampas_manta(idx, s, V, d, n, xr, z0, L, m, n_o, False, f'V{k}/{s["name"]}/bissetor_',
                                 [sg * m[0], sg * m[1], 0.])
    return out


def _manta_ligacoes(project, ligacoes):
    """TODAS as faces das peças de LIGAÇÃO de brita (mesmo lado, larguras diferentes), inclusive o
    fundo (envoltória completa, decisão de 2026-10-22; superestima as faces encostadas — a favor)."""
    out = []
    for q in ligacoes:
        if q.get('tipo') != 'brita':
            continue
        s = project['segments'][q['trecho']]
        if not manta_ligada(s):
            continue
        v = q['vertices']
        for j, face in enumerate(q['faces']):
            pts = [list(map(float, v[c])) for c in face]
            a, nrm_ = _area_poligono_3d(pts)
            if a <= 1e-12:
                continue
            out.append(_sup_manta(f'V{q["vertice"]}/{s["name"]}/manta_{q["peca"]}_{j + 1}', q['trecho'],
                                  s, pts, a, nrm_, 'ligacao'))
    return out


def solidos_trecho(project, i):
    """Sólidos de brita, areia, tubo e barbacãs do trecho i (sem as ligações de canto)."""
    s, d, nrm, origem, L, m0, m1 = _dados_trecho(project, i)
    xr = G.linha_referencia(s)
    z0 = float(s['base_level'])
    sec = secao_drenagem(s)
    sol = []
    for tipo in ('brita', 'areia', 'tubo'):
        for k, poli in enumerate(sec[tipo]):
            verts, faces, _ = G.extrudar(poli, origem, d, nrm, xr, z0, L, m0, m1)
            if verts is None:
                continue
            sol.append(dict(id=f'{s["name"]}/{tipo}_{k + 1}', trecho=i, nome_trecho=s['name'],
                            peca=tipo, tipo=tipo, vertice=None, vertices=verts, faces=faces,
                            volume=G.volume_poliedro(verts, faces)))
    return sol + _barbacas(project, i)


def _concreto_faixas(segment):
    return G._faixas(segment)


def _dentro(sol, pts, tol=1e-7):
    """Pontos estritamente dentro do sólido convexo (faces orientadas para fora)."""
    v = np.asarray(sol['vertices'], float)
    pts = np.asarray(pts, float)
    ok = np.ones(len(pts), bool)
    for f in sol['faces']:
        a, b, c = v[f[0]], v[f[1]], v[f[2]]
        n = np.cross(b - a, c - a)
        nn = np.linalg.norm(n)
        if nn < 1e-15:
            continue
        ok &= (pts - a) @ (n / nn) < -tol
    return ok


def recortar(sol, ponto, normal, tol=1e-9):
    """Sólido CONVEXO recortado pelo semiespaço vertical (P − ponto)·normal >= 0 (normal
    horizontal, ponto em planta): vértices do lado mantido + interseções das arestas, fecho
    convexo (scipy.spatial.ConvexHull, faces triangulares orientadas para fora). Devolve o sólido
    novo, o mesmo (se nada é cortado) ou None (se tudo é cortado)."""
    v = np.asarray(sol['vertices'], float)
    f = (v[:, 0] - ponto[0]) * normal[0] + (v[:, 1] - ponto[1]) * normal[1]
    if f.min() >= -tol:
        return sol
    if f.max() <= tol:
        return None
    pts = [v[k] for k in range(len(v)) if f[k] >= -tol]
    vistos = set()
    for face in sol['faces']:
        for j in range(len(face)):
            a, b = face[j], face[(j + 1) % len(face)]
            e = (min(a, b), max(a, b))
            if e in vistos:
                continue
            vistos.add(e)
            if (f[a] > tol and f[b] < -tol) or (f[a] < -tol and f[b] > tol):
                s = f[a] / (f[a] - f[b])
                pts.append(v[a] + s * (v[b] - v[a]))
    pts = np.unique(np.round(np.asarray(pts), 12), axis=0)
    if len(pts) < 4:
        return None
    try:
        h = ConvexHull(pts)
    except Exception:                                   # degenerado (volume ~ 0)
        return None
    if h.volume <= 1e-12:
        return None
    usados = sorted(set(h.simplices.ravel()))
    novo = {k: j for j, k in enumerate(usados)}
    verts = [list(map(float, pts[k])) for k in usados]
    c = pts[usados].mean(axis=0)
    faces = []
    for s3 in h.simplices:
        a, b, cc = pts[s3[0]], pts[s3[1]], pts[s3[2]]
        tri = [novo[k] for k in s3]
        if np.cross(b - a, cc - a) @ (a - c) < 0:
            tri = tri[::-1]
        faces.append(tri)
    out = dict(sol, vertices=verts, faces=faces)
    out['volume'] = G.volume_poliedro(verts, faces)
    return out


def _acima(poli, y0):
    """Parte do polígono convexo com y >= y0 (Sutherland–Hodgman)."""
    out = []
    n = len(poli)
    for k in range(n):
        p, q = poli[k], poli[(k + 1) % n]
        fp, fq = p[1] - y0, q[1] - y0
        if fp >= -TOL:
            out.append(p)
        if (fp > TOL and fq < -TOL) or (fp < -TOL and fq > TOL):
            s = fp / (fp - fq)
            out.append((p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1])))
    return _limpo(out) if len(out) >= 3 else None


def prolongamentos_canto(project, k):
    """Sólidos de drenagem prolongados além do plano bissetor do vértice k até a face do fuste do
    vizinho (hipótese conservadora para aterros em lados opostos / tipologias diferentes — ver o
    cabeçalho e D-25)."""
    m = G.plano_canto(project, k)
    if m is None:
        return []
    nseg = P.n_segments(project['alignment'])
    ia, ib = (k - 1) % nseg, k % nseg
    V = G._vertices(project)[k]
    segs = project['segments']
    out = []
    for idx, outro, sentido in ((ia, ib, 1.), (ib, ia, -1.)):
        s, so = segs[idx], segs[outro]
        dx, dy, _ = G.direcao(project, idx)
        n = G.normal_aterro((dx, dy), s['fill_side'])
        d = (sentido * dx, sentido * dy)
        ox, oy, _ = G.direcao(project, outro)
        n_o = G.normal_aterro((ox, oy), so['fill_side'])
        r = d[0] * n_o[0] + d[1] * n_o[1]
        if abs(r) < 1e-9:
            continue
        w1, w2 = G._faixas(so)['fuste'][:2]
        L = (w1 if r > 0 else w2) / r                     # t (a partir de V) da face do vizinho
        xr = G.linha_referencia(s)
        z0 = float(s['base_level'])
        y_min = float(so['base_level']) + so['section']['base_height'] - z0
        sec = secao_drenagem(s)
        for tipo in ('brita', 'areia', 'tubo'):
            for j, poli in enumerate(sec[tipo]):
                if min(q[1] for q in poli) < y_min - TOL:
                    poli = _acima(poli, y_min)
                    if poli is None:
                        continue
                verts, faces, _ = G.extrudar(poli, V, d, n, xr, z0, L, m, n_o)
                if verts is None:
                    continue
                vol = G.volume_poliedro(verts, faces)
                if vol <= 1e-12:
                    continue
                q = dict(id=f'V{k}/{s["name"]}/prolongamento_{tipo}_{j + 1}', trecho=idx,
                         nome_trecho=s['name'], peca=f'prolongamento_{tipo}', tipo=tipo, vertice=k,
                         vertices=verts, faces=faces, volume=vol)
                if tipo == 'tubo':
                    # comprimento do eixo prolongado: t1 − t0 na reta do centro do tubo
                    cx = sum(p[0] for p in poli) / len(poli)
                    t0, t1 = _t_extremos(cx - xr, d, n, L, m, n_o)
                    q['comprimento'] = max(t1 - t0, 0.0)
                out.append(q)
    return out


def _resolver_conflitos(project, solidos):
    """(1) recorta a drenagem pelo concreto de ligação do fuste do vizinho (D-22) em cada canto;
    (2) barbacãs cuja boca cai na drenagem de OUTRO trecho ficam rentes à face livre."""
    nseg = P.n_segments(project['alignment'])
    V = G._vertices(project)
    for c in G.cantos(project):
        if c['tipo'] != 'meia-esquadria':
            continue
        k = c['vertice']
        for lig in G.ligacoes_canto(project, k):
            if lig['peca'] != 'ligacao_fuste':
                continue
            x = lig['trecho']
            y = c['trechos'][1] if x == c['trechos'][0] else c['trechos'][0]
            sx = project['segments'][x]
            dx, dy, _ = G.direcao(project, x)
            n = G.normal_aterro((dx, dy), sx['fill_side'])
            w1, w2 = G._faixas(sx)['fuste'][:2]
            novos = []
            for s in solidos:
                if s['trecho'] != y or s['vertice'] not in (None, k):
                    novos.append(s)
                    continue
                cen = np.asarray(s['vertices'], float).mean(axis=0)
                wc = (cen[0] - V[k][0]) * n[0] + (cen[1] - V[k][1]) * n[1]
                if wc >= w2:
                    ponto, nrm = (V[k][0] + w2 * n[0], V[k][1] + w2 * n[1]), n
                elif wc <= w1:
                    ponto, nrm = (V[k][0] + w1 * n[0], V[k][1] + w1 * n[1]), (-n[0], -n[1])
                else:
                    novos.append(s)
                    continue
                r = recortar(s, ponto, nrm)
                if r is not None:
                    novos.append(r)
            solidos = novos
    # barbacãs com a boca dentro da drenagem de outro trecho: rentes à face livre
    outros = [s for s in solidos if s['tipo'] != 'barbaca']
    rentes = {}
    for b in solidos:
        if b['tipo'] != 'barbaca':
            continue
        pts = np.asarray(b['vertices'], float)
        if any(_dentro(o, pts).any() for o in outros if o['trecho'] != b['trecho']):
            rentes.setdefault(b['trecho'], set()).add(int(b['id'].rsplit('_', 1)[1]) - 1)
    if rentes:
        solidos = [s for s in solidos if not (s['tipo'] == 'barbaca' and s['trecho'] in rentes)]
        for i, ks in rentes.items():
            solidos += _barbacas(project, i, ks)
    return solidos


def geometria_drenagem(project):
    """{'solidos': [...] (com 'tipo' em TIPOS), 'superficies': [...] (tipo 'impermeabilizacao'
    ou 'manta'), 'resumo': [{'nome', 'brita', 'areia', 'tubo', 'comprimento_tubo', 'barbacas',
    'impermeabilizacao', 'manta_m2_liquida', 'manta_m2_transpasse', 'manta_m2' (= líquida +
    transpasse), 'manta_kg' (do total)}] por trecho (m³, m, unidades, m², m², kg),
    'avisos': [...]}."""
    solidos, sup, avisos = [], [], []
    nseg = len(project['segments'])
    for i in range(nseg):
        solidos += solidos_trecho(project, i)
        sup += _impermeabilizacao(project, i)
        sup += _manta_trecho(project, i)
        s = project['segments'][i]
        if manta_ligada(s) and not linha_manta(s):
            avisos.append(f'{s["name"]}: manta geocomposta ligada, mas sem brita para envolver (dreno '
                          f'no tardoz e dreno de fundo desligados) — manta não quantificada.')
        elif manta_ligada(s) and s['drainage']['geotextile'].get('overlap') is None:
            avisos.append(f'{s["name"]}: transpasse da manta geocomposta não informado — área sem '
                          f'transpasse (informe o transpasse e a largura do rolo na página '
                          f'Drenagem; 0 = sem transpasse; D-25).')
    for c in G.cantos(project):
        if c['tipo'] != 'meia-esquadria':
            continue
        k = c['vertice']
        ia, ib = c['trechos']
        sa, sb = project['segments'][ia], project['segments'][ib]
        fa, fb = faixas_ligacao(sa), faixas_ligacao(sb)
        if c['lados_opostos']:
            if not fa and not fb:
                continue
            motivo = 'aterro em lados opostos'
            pro = prolongamentos_canto(project, k)
            solidos += pro
            sup += _manta_canto_opostos(project, k)
            v = f'{sum(q["volume"] for q in pro):.3f}'.replace('.', ',')
            avisos.append(f'V{k}: {motivo} entre {sa["name"]} e {sb["name"]} — as drenagens não se '
                          f'encontram; prolongada até a face do fuste vizinho ({v} m³, hipótese '
                          f'conservadora para o quantitativo); detalhe de obra a definir (D-25).')
            continue
        if not fa or not fb:
            continue
        lig = G.ligacoes_canto(project, k, faixas=faixas_ligacao, pecas=None,
                               bloqueios_extra=_concreto_faixas)
        for q in lig:
            q['tipo'] = 'brita' if 'brita' in q['peca'] else 'areia'
        solidos += lig
        sup += _manta_ligacoes(project, lig)
        if lig:
            v = f'{sum(q["volume"] for q in lig):.3f}'.replace('.', ',')
            avisos.append(f'V{k}: ligação da drenagem no canto entre {sa["name"]} e {sb["name"]} '
                          f'({v} m³ de brita/areia) incluída (hipótese conservadora, D-25).')
    solidos = _resolver_conflitos(project, solidos)
    resumo = []
    for i, s in enumerate(project['segments']):
        r = dict(nome=s['name'], brita=0.0, areia=0.0, tubo=0.0, comprimento_tubo=0.0, barbacas=0,
                 impermeabilizacao=sum(q['area'] for q in sup if q['trecho'] == i
                                       and q['tipo'] == 'impermeabilizacao'),
                 manta_m2_liquida=sum(q['area'] for q in sup if q['trecho'] == i
                                      and q['tipo'] == 'manta'))
        g = s['drainage'].get('geotextile') or {}
        # transpasse (D-25, decisão de 2026-10-22): por envoltória fechada (brita e tubo), com o
        # comprimento médio L = área das faixas / perímetro (inclui os prolongamentos de canto)
        transp = 0.0
        if g.get('enabled') and g.get('overlap'):
            linha = linha_manta(s)
            Pm = perimetro(linha) if linha else 0.0
            if Pm > TOL:
                Af = sum(q['area'] for q in sup if q['trecho'] == i and q['tipo'] == 'manta'
                         and q.get('parte') == 'brita')       # faixas (sem tampas nem ligações)
                transp += area_transpasse(Af / Pm, Pm, g['overlap'], g['roll_width'])
        r['manta_m2_transpasse'] = transp
        r['manta_m2'] = r['manta_m2_liquida'] + transp
        r['manta_kg'] = (r['manta_m2'] * g['weight_gm2'] / 1000.0
                         if g.get('enabled') and g.get('weight_gm2') else 0.0)
        for q in solidos:
            if q['trecho'] != i:
                continue
            if q['tipo'] == 'barbaca':
                r['barbacas'] += 1
            else:
                r[q['tipo']] += q['volume']
        f = faixas_drenagem(s)
        if f['tubo']:
            _, d, nrm, _, L, m0, m1 = _dados_trecho(project, i)
            w = f['tubo'][0] - G.linha_referencia(s)
            t0, t1 = _t_extremos(w, d, nrm, L, m0, m1)
            r['comprimento_tubo'] = t1 - t0
        r['comprimento_tubo'] += sum(q.get('comprimento', 0.0) for q in solidos
                                     if q['trecho'] == i and q['tipo'] == 'tubo')
        resumo.append(r)
    return dict(solidos=solidos, superficies=sup, resumo=resumo, avisos=avisos)
