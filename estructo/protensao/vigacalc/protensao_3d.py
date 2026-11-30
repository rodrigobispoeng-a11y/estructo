"""Modelo 3D da viga protendida: concreto, armadura passiva do TQS, cordoalhas e ancoragens, com
volumetria e posição reais (pedido do Rodrigo em 02/11/2026). Fonte única da vista 3D (three.js)
e do IFC (protensao_ifc.py). Sem Streamlit.

Sistema de coordenadas (cm): x ao longo da viga a partir da face externa do primeiro apoio,
y para cima a partir do fundo da viga, z na largura a partir da face lateral esquerda (0 a bw),
o mesmo do corte do TQS (SecaoPassiva) e das placas (Arranjo.placas).

Fontes da geometria:
- concreto: bw x h x L da armadura passiva; pilares (apoios) até o pé desenhado no gabarito do
  TQS, com a largura da viga na direção z (o TQS não dá a outra dimensão: DUVIDAS D60);
- barras longitudinais: polilinhas da elevação do TQS (camada 239) no nível de cada grupo de
  barras do corte (z e diâmetro do corte), dobras arredondadas com o diâmetro interno mínimo da
  NBR 6118:2023, 9.4.2.3, tabela 9.1 (CA-50, Ø < 20 mm: 5Ø);
- estribos: contorno do corte do TQS no eixo do estribo, nas posições das distribuições da
  elevação (camada 221), dobras com o diâmetro interno da NBR 6118:2023, 9.4.6.1 (Ø ≤ 10: 3Ø),
  fechados por dois ganchos a 135° no canto superior esquerdo com ponta reta de 5Ø (mín. 5 cm,
  mesmo item). As duas pontas passam lado a lado no canto do gancho: o estribo avança pouco mais de 1Ø
  em x do começo ao fim (como a barra dobrada real), sem uma ponta atravessar a outra (Rodrigo,
  03/11/2026). As barras longitudinais de canto ficam encostadas na face interna da dobra.
- cordoalhas: camadas do detalhamento (protensao_detalhe), com a abertura em planta da placa até
  o feixe entre o fim do trecho reto e o encontro com o cabo médio;
- ancoragens: perfil dos blocos PROT-ANC-ATIVA / PROT-ANC-PASSIVA (cm, da face para dentro) e a
  placa de 56 x 130 mm (D50), em pé ou deitada como o arranjo.
"""

from __future__ import annotations

import math

from . import protensao_detalhe as pd

D_CORDOALHA_ACO = 1.27      # cordoalha CP190 RB Ø 12,7 mm (cm)
D_CAPA = 1.5                # cordoalha engraxada com a capa de PEAD (cm), como no desenho
PE_PILAR = 40.0             # se o gabarito não trouxer o pé do pilar (cm abaixo do fundo)

# perfil das ancoragens, dos blocos do DXF (cm; u = distância da face para dentro da viga):
# (parte, u0, u1, raio0, raio1). A placa é o retângulo PLACA_LARGURA x PLACA_ALTURA em u 5,31 a
# 5,62; o corpo fundido vai do cabeçote à placa (seção retangular crescente).
PERFIL_ANCORAGEM = {
    "A": [("nicho", 0.03, 3.25, 2.44, 1.13), ("cunha", 2.2, 3.76, 0.75, 0.62),
          ("cabecote", 3.25, 3.76, 1.39, 1.39), ("luva", 5.62, 5.92, 1.5, 1.5),
          ("vedacao", 5.92, 7.12, 1.13, 1.13), ("tubo", 7.12, pd.TUBO, 0.75, 0.75)],
    "P": [("cunha", 2.2, 3.76, 0.75, 0.62), ("cabecote", 3.25, 3.76, 1.39, 1.39),
          ("luva", 5.62, 5.93, 1.5, 1.5), ("vedacao", 5.93, 7.12, 1.13, 1.13),
          ("tubo", 7.12, pd.TUBO, 0.75, 0.75)],
}
CORPO = (3.64, 5.31)        # u do corpo fundido (do cabeçote até a placa)
PLACA = (5.31, 5.62)        # u da placa de apoio
PEITO_CORPO = 4.8           # meia altura do corpo junto à placa no desenho do bloco (cm)


# --------------------------------------------------------------------------------------------
# geometria auxiliar
# --------------------------------------------------------------------------------------------

def _sub(a, b):
    return tuple(p - q for p, q in zip(a, b))


def _norma(v) -> float:
    return math.sqrt(sum(c * c for c in v))


def arredondar(pontos: list[tuple], raio: float, passos: int = 6) -> list[tuple]:
    """Polilinha com os cantos trocados por arcos de raio ``raio`` (no eixo da barra), tangentes
    aos dois trechos. O arco recua no máximo metade de cada trecho vizinho."""
    if len(pontos) < 3 or raio <= 0:
        return list(pontos)
    out = [pontos[0]]
    for a, b, c in zip(pontos, pontos[1:], pontos[2:]):
        u, v = _sub(a, b), _sub(c, b)
        lu, lv = _norma(u), _norma(v)
        if lu < 1e-9 or lv < 1e-9:
            continue
        u = tuple(x / lu for x in u)
        v = tuple(x / lv for x in v)
        cos = max(-1.0, min(1.0, sum(p * q for p, q in zip(u, v))))
        ang = math.acos(cos)                   # ângulo entre os trechos no vértice
        if ang > math.pi - 1e-6:               # em linha reta
            out.append(b)
            continue
        t = raio / math.tan(ang / 2)           # recuo do vértice até a tangência
        t = min(t, lu / 2, lv / 2)
        r = t * math.tan(ang / 2)
        p1 = tuple(bb + uu * t for bb, uu in zip(b, u))
        p2 = tuple(bb + vv * t for bb, vv in zip(b, v))
        bis = tuple(uu + vv for uu, vv in zip(u, v))
        lb = _norma(bis)
        centro = tuple(bb + x / lb * r / math.sin(ang / 2) for bb, x in zip(b, bis))
        e1, e2 = _sub(p1, centro), _sub(p2, centro)
        varre = math.pi - ang
        for k in range(passos + 1):
            s = k / passos
            # interpolação esférica entre e1 e e2 (mesmo raio)
            w1 = math.sin((1 - s) * varre) / math.sin(varre)
            w2 = math.sin(s * varre) / math.sin(varre)
            out.append(tuple(cc + w1 * x1 + w2 * x2 for cc, x1, x2 in zip(centro, e1, e2)))
    out.append(pontos[-1])
    return out


def comprimento(pontos) -> float:
    return sum(_norma(_sub(b, a)) for a, b in zip(pontos, pontos[1:]))


def _suave(s: float) -> float:
    s = min(1.0, max(0.0, s))
    return s * s * (3 - 2 * s)


# --------------------------------------------------------------------------------------------
# concreto
# --------------------------------------------------------------------------------------------

def _pe_pilar(viga, xa: float, w: float) -> float:
    ys = [min(a[1], b[1]) for a, b in viga.gabarito
          if abs(a[0] - b[0]) < 1e-6 and (abs(a[0] - xa) < 0.5 or abs(a[0] - xa - w) < 0.5)]
    return min(ys) if ys and min(ys) < -1 else -PE_PILAR


def concreto(viga, L: float, h: float, bw: float) -> list[dict]:
    """Caixas de concreto: a viga e os pilares de apoio (x0, x1, y0, y1, z0, z1)."""
    out = [{"tipo": "viga", "caixa": [0.0, L, 0.0, h, 0.0, bw]}]
    for xa, w in viga.apoios:
        out.append({"tipo": "pilar", "caixa": [xa, xa + w, _pe_pilar(viga, xa, w), 0.0, 0.0, bw]})
    return out


# --------------------------------------------------------------------------------------------
# armadura passiva
# --------------------------------------------------------------------------------------------

def _niveis(barras) -> dict[float, list[tuple[float, float]]]:
    """Barras do corte agrupadas por altura: y -> [(z, diâmetro em cm)]."""
    niveis: dict[float, list[tuple[float, float]]] = {}
    for z, y, d in barras:
        chave = next((k for k in niveis if abs(k - y) < 0.5), round(float(y), 3))
        niveis.setdefault(chave, []).append((float(z), float(d)))
    return niveis


PASSO_ARCO = math.radians(15)     # discretização das dobras


def ponta_gancho(d: float) -> float:
    """Ponta reta do gancho de estribo a 135° (NBR 6118:2023, 9.4.6.1): 5Ø, mínimo 5 cm."""
    return max(5 * d, 5.0)


def _arco(o, r, a0, a1):
    n = max(2, math.ceil(abs(a1 - a0) / PASSO_ARCO))
    return [(o[0] + r * math.cos(a0 + (a1 - a0) * k / n), o[1] + r * math.sin(a0 + (a1 - a0) * k / n))
            for k in range(n + 1)]


def estribo_135(x: float, zlim: tuple[float, float], ylim: tuple[float, float], d: float) -> list[tuple]:
    """Eixo de um estribo retangular real (pontos (x, y, z)): contorno ``zlim`` x ``ylim`` no eixo
    da barra, dobras com raio 2Ø no eixo (diâmetro interno 3Ø, NBR 6118:2023, 9.4.6.1) e
    fechamento no canto superior esquerdo com dois ganchos a 135° de ponta reta 5Ø >= 5 cm
    (mesmo item), as duas pontas apontando para dentro do núcleo a 45°.

    Percurso (no plano z, y; ângulos a partir do centro O da dobra): ponta 1 -> dobra do canto
    superior esquerdo de 225° a 90° (135°) -> lado de cima -> canto superior direito -> lado
    direito -> canto inferior direito -> fundo -> canto inferior esquerdo -> lado esquerdo ->
    dobra do canto superior esquerdo de 180° a 45° (135°) -> ponta 2. As duas dobras do canto do
    gancho ocupam o mesmo arco de 90° a 180°: o estribo avança em x linearmente com o
    comprimento, de x - Ø/2 a x + Ø/2, e as duas passadas ficam lado a lado (encostadas)."""
    z0, z1 = zlim
    y0, y1 = ylim
    r = 2 * d
    lt = ponta_gancho(d)
    rad = math.radians
    o_se, o_sd = (z0 + r, y1 - r), (z1 - r, y1 - r)
    o_id, o_ie = (z1 - r, y0 + r), (z0 + r, y0 + r)
    s2 = math.sqrt(0.5)
    ini = (o_se[0] + r * math.cos(rad(225)), o_se[1] + r * math.sin(rad(225)))
    fim = (o_se[0] + r * math.cos(rad(45)), o_se[1] + r * math.sin(rad(45)))
    pts2 = [(ini[0] + lt * s2, ini[1] - lt * s2)]                    # ponta 1 (para dentro)
    pts2 += _arco(o_se, r, rad(225), rad(90))
    pts2 += _arco(o_sd, r, rad(90), rad(0))
    pts2 += _arco(o_id, r, rad(0), rad(-90))
    pts2 += _arco(o_ie, r, rad(-90), rad(-180))
    pts2 += _arco(o_se, r, rad(180), rad(45))
    pts2.append((fim[0] + lt * s2, fim[1] - lt * s2))                # ponta 2 (para dentro)
    limpo = [pts2[0]]
    for p in pts2[1:]:
        if math.dist(p, limpo[-1]) > 1e-9:
            limpo.append(p)
    acum = [0.0]
    for a, b in zip(limpo, limpo[1:]):
        acum.append(acum[-1] + math.dist(a, b))
    tot = acum[-1]
    # avanço em x para as duas passadas no canto do gancho (mesmo ângulo, distância de percurso
    # tot - 2 lt - pi r entre elas) ficarem a 1Ø uma da outra
    avanco = d * tot / (tot - 2 * lt - math.pi * r)
    return [(x - avanco / 2 + avanco * s / tot, y, z) for (z, y), s in zip(limpo, acum)]


def _encosta_nos_cantos(secao, viga) -> list[tuple[float, float, float]]:
    """Barras do corte (z, y, Ø) com as de canto levadas para dentro da dobra do estribo: o TQS
    as desenha encostadas nos dois lados retos (canto vivo), mas com a dobra de diâmetro interno
    3Ø a barra fica encostada no arco (sem atravessar o estribo). Usa o maior estribo."""
    barras = [(float(z), float(y), float(d)) for z, y, d in secao.barras]
    if not secao.estribos or not viga.estribos:
        return barras
    c = secao.estribos[0]
    if len({(round(float(z), 3), round(float(y), 3)) for z, y in c}) != 4:
        return barras
    de = max(e.diametro for e in viga.estribos) / 10
    z0, z1 = min(p[0] for p in c) + de / 2, max(p[0] for p in c) - de / 2
    y0, y1 = min(p[1] for p in c) + de / 2, max(p[1] for p in c) - de / 2
    r = 2 * de
    out = []
    for z, y, d in barras:
        oz = z0 + r if z < z0 + r else z1 - r if z > z1 - r else None
        oy = y0 + r if y < y0 + r else y1 - r if y > y1 - r else None
        if oz is not None and oy is not None:
            lim = r - de / 2 - d / 2                   # centro da barra até O, encostada no arco
            dz, dy = z - oz, y - oy
            dist = math.hypot(dz, dy)
            if dist > lim > 0:
                z, y = oz + dz / dist * lim, oy + dy / dist * lim
        out.append((z, y, d))
    return out


def passiva(viga) -> list[dict]:
    """Barras longitudinais e estribos em 3D: [{tipo, nome, d (cm), pontos [(x, y, z)]}]."""
    sec = viga.secao
    if sec is None:
        return []
    barras = []
    niveis = _niveis(_encosta_nos_cantos(sec, viga))
    usados = set()
    for f in viga.ferros:
        nivel = min(niveis, key=lambda k: abs(k - f.nivel), default=None)
        if nivel is None or abs(nivel - f.nivel) > 3.0:
            continue
        usados.add(nivel)
        dy = nivel - f.nivel                 # a elevação do TQS é esquemática na altura
        for z, d in niveis[nivel]:
            pts = [(x, y + dy, z) for x, y in f.pontos]
            # NBR 6118:2023, tabela 9.1: diâmetro interno 5Ø (CA-50, Ø < 20 mm); no eixo, 3Ø
            barras.append({"tipo": "longitudinal", "d": d, "pontos": arredondar(pts, 3 * d)})
    # nível do corte sem barra na elevação: corrida de face a face, com 2,5 cm de cobrimento
    # na ponta (hipótese marcada; o TQS sempre desenhou as barras nos exemplos)
    for nivel, lista in niveis.items():
        if nivel in usados:
            continue
        for z, d in lista:
            barras.append({"tipo": "longitudinal", "d": d, "hipotese": True,
                           "pontos": [(2.5, nivel, z), (viga.comprimento - 2.5, nivel, z)]})
    # estribos: contorno do corte do TQS (face externa do estribo) levado ao eixo do estribo
    if sec.estribos and viga.estribos:
        contorno = sec.estribos[0]
        zs = [p[0] for p in contorno]
        ys = [p[1] for p in contorno]
        zc, yc = (min(zs) + max(zs)) / 2, (min(ys) + max(ys)) / 2
        retangular = len({(round(float(z), 3), round(float(y), 3)) for z, y in contorno}) == 4
        feitos: list[float] = []
        for dist in viga.estribos:
            d = dist.diametro / 10
            for x in dist.posicoes():
                if any(abs(x - xf) < 1.0 for xf in feitos):     # traço comum a dois trechos
                    continue
                feitos.append(x)
                if retangular:
                    pts = estribo_135(x, (min(zs) + d / 2, max(zs) - d / 2),
                                      (min(ys) + d / 2, max(ys) - d / 2), d)
                    barras.append({"tipo": "estribo", "nome": dist.nome, "d": d, "pontos": pts})
                    continue
                # contorno qualquer (não retangular): fechado, cantos arredondados
                pts = [(x, y + math.copysign(d / 2, yc - y), z + math.copysign(d / 2, zc - z))
                       for z, y in contorno]
                if pts[0] != pts[-1]:
                    pts.append(pts[0])
                pts = pts[:-1] + [pts[0], pts[1]]
                # NBR 6118:2023, 9.4.6.1: estribo Ø ≤ 10 mm, diâmetro interno 3Ø; no eixo, 2Ø
                arr = arredondar(pts, 2 * d)[1:-1]
                barras.append({"tipo": "estribo", "nome": dist.nome, "d": d,
                               "pontos": arr + [arr[0]]})
    return barras


# --------------------------------------------------------------------------------------------
# cordoalhas
# --------------------------------------------------------------------------------------------

def _placas_da_camada(arr: pd.Arranjo, i: int) -> list[tuple[float, float]]:
    cams = arr.camadas
    o = cams[min(i, len(cams) - 1)]
    return sorted((z, oo) for z, oo in arr.placas if abs(oo - o) < 0.01)


def _ordena(itens):
    return sorted(range(len(itens)), key=lambda k: (round(itens[k][0], 1), -itens[k][1]))


def cordoalhas(det: pd.DetalheCabos, tipo_ini: list[str], tipo_fim: list[str],
               passo: float = 5.0) -> list[dict]:
    """Cada cordoalha: pontos (x, y, z) da ponta inicial à final, a placa de cada ponta e o tipo
    de ancoragem. Na ponta ativa a cordoalha sai PONTA_ATIVA além da face (para o macaco)."""
    L = det.comprimento
    # identidade das cordoalhas: camada i, j-ésima placa da camada (em z) nas duas pontas
    fios = []
    for i, cam in enumerate(det.camadas):
        pi, pf = _placas_da_camada(det.arranjo_inicio, i), _placas_da_camada(det.arranjo_fim, i)
        for j in range(cam.cordoalhas):
            fios.append({"camada": i, "ini": pi[min(j, len(pi) - 1)],
                         "fim": pf[min(j, len(pf) - 1)]})
    # posição no feixe: pares por ordem (z, depois de cima para baixo), como em secao_em
    xm_i = (det.desvio_inicio + (L - det.desvio_fim)) / 2
    for ponta, xs in (("ini", min(xm_i, L / 2 - 1)), ("fim", max(xm_i, L / 2 + 1))):
        slots = pd.secao_em(det, xs)
        o = det.camadas[0].ordenada(xs)
        ordem_f = _ordena([f[ponta] for f in fios])
        ordem_s = _ordena(slots)
        for kf, ks in zip(ordem_f, ordem_s):
            z, y = slots[ks]
            fios[kf]["feixe_" + ponta] = (z, y - o)
    xi_reto, xf_reto = pd.TUBO + pd.RETO, L - pd.TUBO - pd.RETO

    def peso(x: float) -> float:
        """0 nas placas e no trecho reto, 1 no feixe (depois do encontro com o cabo médio)."""
        a = _suave((x - xi_reto) / max(det.desvio_inicio - xi_reto, 1e-6))
        b = _suave((xf_reto - x) / max(xf_reto - (L - det.desvio_fim), 1e-6))
        return min(a, b)

    ti = tipo_ini or [det.ancoragem_inicio]
    tf = tipo_fim or [det.ancoragem_fim]
    out = []
    for f in fios:
        cam = det.camadas[f["camada"]]
        t_ini = ti[min(f["camada"], len(ti) - 1)]
        t_fim = tf[min(f["camada"], len(tf) - 1)]
        x0 = -pd.PONTA_ATIVA if t_ini == "A" else (PERFIL_ANCORAGEM["P"][0][1] if t_ini else 0.0)
        x1 = L + pd.PONTA_ATIVA if t_fim == "A" else (L - PERFIL_ANCORAGEM["P"][0][1] if t_fim else L)
        xs = sorted({x0, 0.0, pd.TUBO, xi_reto, L - pd.TUBO, xf_reto, L, x1,
                     *[k * passo for k in range(int(L // passo) + 1)],
                     *[p[0] for p in cam.pontos]})
        xs = [x for x in xs if x0 - 1e-9 <= x <= x1 + 1e-9]
        pts = []
        for x in xs:
            w = peso(x)
            # feixe da metade inicial ou final; muda suave em 1 m no meio se forem diferentes
            s = _suave((x - (L / 2 - 50)) / 100)
            fz = f["feixe_ini"][0] * (1 - s) + f["feixe_fim"][0] * s
            fdy = f["feixe_ini"][1] * (1 - s) + f["feixe_fim"][1] * s
            pz, _ = f["ini"] if x < L / 2 else f["fim"]
            y = cam.ordenada(min(max(x, pd.TUBO), L - pd.TUBO)) + fdy * w
            pts.append((round(x, 3), round(y, 3), round(pz + (fz - pz) * w, 3)))
        out.append({"camada": f["camada"], "pontos": pts, "ini": f["ini"], "fim": f["fim"],
                    "tipo_ini": t_ini, "tipo_fim": t_fim})
    return out


# --------------------------------------------------------------------------------------------
# ancoragens
# --------------------------------------------------------------------------------------------

def ancoragens(det: pd.DetalheCabos, cabos: list[dict]) -> list[dict]:
    """Uma ancoragem por cordoalha e ponta com placa: face (x), sentido para dentro (s), centro
    (z, y) da placa, tipo e orientação."""
    out = []
    for c in cabos:
        for ponta, x, s, arr in (("ini", 0.0, 1, det.arranjo_inicio),
                                 ("fim", det.comprimento, -1, det.arranjo_fim)):
            tipo = c["tipo_" + ponta]
            if tipo not in ("A", "P"):
                continue
            z, y = c[ponta]
            out.append({"ponta": ponta, "x": x, "s": s, "z": z, "y": y, "tipo": tipo,
                        "deitada": arr.deitada})
    return out


# --------------------------------------------------------------------------------------------
# peças da ancoragem (pedido do Rodrigo em 03/11/2026: modelagem realista pelas imagens de
# referência: placa StranTite IC-5/IC-7, cunhas, cap, tubo de transição e pocket former)
# --------------------------------------------------------------------------------------------
# Coordenadas locais (cm): u ao longo do cabo, da face da viga para dentro; a na direção maior
# da placa (13 cm), b na menor (5,6 cm). Posições em u do bloco do escritório (PERFIL_ANCORAGEM,
# PLACA, CORPO); cunha de 33 mm (DET.02 da prancha 006).
# Tipos de peça: "ext_ab" (contorno em (a, b) extrudado em u, com furos), "ext_au" (contorno em
# (a, u) extrudado em b) e "rev" (perfil (r, u) girado em volta do eixo do cabo, de ang0 a ang1).

RAIO_CANTO_PLACA = 0.6
FURO_PREGO = (5.5, 0.3)        # furos de pregar na fôrma: a = ±5,5 cm, raio 3 mm (IC-5/IC-7)
FURO_CENTRAL = 0.75            # passagem da cordoalha na placa
CUNHA = (2.2, 5.5)             # u da cunha: 33 mm (DET.02); começa no bloco (2,2)
BORDA_CUNHA = 0.64             # furo da cunha (cordoalha de 12,7 mm, raio 0,635)
FOLGA_CUNHAS = 0.12            # vão entre as duas metades da cunha (cm, no arco)
TUBO_TRANSICAO = (0.95, 0.80)  # raio externo e interno do tubo (a capa de 15 mm entra nele)
PAREDE_POCKET = 0.15


def _circulo(ca, cb, r, n=24):
    return [(ca + r * math.cos(2 * math.pi * k / n), cb + r * math.sin(2 * math.pi * k / n))
            for k in range(n)]


def _retangulo_arredondado(la, lb, r, n=6):
    """Contorno (a, b) centrado, la x lb, cantos de raio r (anti-horário)."""
    pts = []
    for ca, cb, a0 in ((la / 2 - r, lb / 2 - r, 0), (-la / 2 + r, lb / 2 - r, 90),
                       (-la / 2 + r, -lb / 2 + r, 180), (la / 2 - r, -lb / 2 + r, 270)):
        for k in range(n + 1):
            t = math.radians(a0 + 90 * k / n)
            pts.append((ca + r * math.cos(t), cb + r * math.sin(t)))
    return pts


def _raio_bore(u: float) -> float:
    """Furo cônico do cabeçote, onde a cunha assenta: 1,0 em u = 3,25 a 0,75 em u = 5,31."""
    return 1.0 - 0.25 * (u - 3.25) / (5.31 - 3.25)


def pecas_ancoragem(tipo: str) -> list[dict]:
    """Peças de uma ancoragem monocordoalha (ativa "A" ou passiva "P") em coordenadas locais."""
    la, lb = pd.PLACA_ALTURA, pd.PLACA_LARGURA
    p0, p1 = PLACA
    pecas = []
    # placa de apoio: retângulo de cantos arredondados, furo central e dois furos de prego
    pecas.append({"parte": "placa", "mat": "ferro", "tipo": "ext_ab", "u0": p0, "u1": p1,
                  "contorno": _retangulo_arredondado(la, lb, RAIO_CANTO_PLACA),
                  "furos": [_circulo(0, 0, FURO_CENTRAL)]
                  + [_circulo(s * FURO_PREGO[0], 0, FURO_PREGO[1], 12) for s in (-1, 1)]})
    # aba de borda (enrijecedor do contorno), do lado do nicho
    pecas.append({"parte": "aba", "mat": "ferro", "tipo": "ext_ab", "u0": p0 - 0.4, "u1": p0,
                  "contorno": _retangulo_arredondado(la, lb, RAIO_CANTO_PLACA),
                  "furos": [list(reversed(_retangulo_arredondado(la - 0.6, lb - 0.6,
                                                                 RAIO_CANTO_PLACA - 0.3)))]})
    # nervuras: triângulos no plano (a, u), do cabeçote até perto dos furos de prego
    for s in (-1, 1):
        tri = [(s * 1.2, p0), (s * 4.9, p0), (s * 1.2, CORPO[0])]
        if s < 0:
            tri.reverse()
        pecas.append({"parte": "nervura", "mat": "ferro", "tipo": "ext_au", "b0": -0.25, "b1": 0.25,
                      "contorno": tri})
    # cabeçote: tronco de cone com furo cônico (assento da cunha)
    us = [3.25 + (p0 - 3.25) * k / 6 for k in range(7)]
    fora = [(1.39 + (1.75 - 1.39) * (u - 3.25) / (p0 - 3.25), u) for u in us]
    dentro = [(_raio_bore(u), u) for u in reversed(us)]
    pecas.append({"parte": "cabecote", "mat": "ferro", "tipo": "rev", "perfil": fora + dentro,
                  "ang0": 0.0, "ang1": 2 * math.pi})
    # cunhas: duas metades cônicas (bipartidas), furo de 12,8 mm
    c0, c1 = CUNHA
    us = [c0 + (c1 - c0) * k / 6 for k in range(7)]
    perfil = [(_raio_bore(u), u) for u in us] + [(BORDA_CUNHA, c1), (BORDA_CUNHA, c0)]
    for k in range(2):
        g = FOLGA_CUNHAS / 2 / 0.9
        pecas.append({"parte": "cunha", "mat": "cunha", "tipo": "rev", "perfil": perfil,
                      "ang0": k * math.pi + g, "ang1": (k + 1) * math.pi - g})
    # atrás da placa: cap (anel amarelo), vedação e tubo de transição sobre a capa
    re, ri = TUBO_TRANSICAO
    for parte, mat, u0, u1, r in (("cap", "cap", p1, 5.92, 1.5), ("vedacao", "tubo", 5.92, 7.12, 1.13),
                                  ("tubo", "tubo", 7.12, pd.TUBO, re)):
        pecas.append({"parte": parte, "mat": mat, "tipo": "rev",
                      "perfil": [(r, u0), (r, u1), (ri, u1), (ri, u0)],
                      "ang0": 0.0, "ang1": 2 * math.pi})
    if tipo == "A":
        # pocket former (fôrma plástica do nicho), casca cônica da face até o cabeçote
        n0, n1, r0, r1 = 0.03, 3.25, 2.44, 1.13
        us = [n0 + (n1 - n0) * k / 6 for k in range(7)]
        fora = [(r0 + (r1 - r0) * (u - n0) / (n1 - n0), u) for u in us]
        dentro = [(r - PAREDE_POCKET, u) for r, u in reversed(fora)]
        pecas.append({"parte": "pocket", "mat": "pocket", "tipo": "rev", "perfil": fora + dentro,
                      "ang0": 0.0, "ang1": 2 * math.pi})
    return pecas


def dimensoes_placa(deitada: bool) -> tuple[float, float]:
    """(largura em z, altura em y) da placa (D50/D53)."""
    return ((pd.PLACA_ALTURA, pd.PLACA_LARGURA) if deitada
            else (pd.PLACA_LARGURA, pd.PLACA_ALTURA))


# --------------------------------------------------------------------------------------------
# modelo completo
# --------------------------------------------------------------------------------------------

def modelo(det: pd.DetalheCabos, viga, tipo_ini: list[str] | None = None,
           tipo_fim: list[str] | None = None) -> dict:
    """Tudo o que a vista 3D e o IFC precisam, em cm (JSON simples)."""
    cabos = cordoalhas(det, tipo_ini or [], tipo_fim or [])
    return {
        "nome": viga.nome, "L": det.comprimento, "h": det.h, "bw": det.bw,
        "concreto": concreto(viga, det.comprimento, det.h, det.bw),
        "passiva": passiva(viga),
        "cordoalhas": [{"pontos": c["pontos"], "d": D_CORDOALHA_ACO, "capa": D_CAPA,
                        "tipo_ini": c["tipo_ini"], "tipo_fim": c["tipo_fim"]} for c in cabos],
        "ancoragens": ancoragens(det, cabos),
        "pecas_ancoragem": {k: pecas_ancoragem(k) for k in ("A", "P")},
        "placa_dim": {"em_pe": list(dimensoes_placa(False)), "deitada": list(dimensoes_placa(True))},
    }
