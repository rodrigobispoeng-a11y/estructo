"""RS.2: a folha de armação de cada parede do reservatório, no arranjo do programa de referência do escritório (pedido do
Eng. Rodrigo, 23/12/2026: «Adote o mesmo estilo de detalhamento»; D-2686). Sem Qt.

Uma folha por parede («PAR.2», 20/250):

- elevação em 1:50: o contorno, as células com as mísulas, as barras da viga-parede no topo e na base, as faixas das
  verticais (em cima), da mísula do fundo (embaixo) e das mísulas verticais (junto de cada parede transversal);
- embaixo dela, no alinhamento da barra, os croquis das horizontais; as pontas saem em perspectiva: para baixo e para a
  esquerda, a dobra vem para quem olha; para cima e para a direita, vai para trás;
- corte A-A em 1:25, com as barras cortadas em pontos, e à direita os croquis do laço, das verticais e dos arranques, cada
  um na altura da barra; a mísula do fundo, embaixo do corte;
- armação das mísulas verticais em planta, em 1:25, só nas paredes paralelas a x (as que contam essas barras).

Sem tabela na folha: a tabela de ferros sai na prancha, como nas plantas de lajes.
Folhas das paredes: coordenadas em m na escala 1:50; o que é 1:25 vai ampliado duas vezes (`AMPLIACAO`,
`Ferro.ampliacao`). As plantas de armadura do fundo e da tampa saem em 1:25.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import piscina_fundo_desenho as pf
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.piscina_desenho import ACOS, N_CORTE, NIVEIS
from estructo.aplicacoes.sapata_desenho import (
    N_BARRA,
    N_BARRA_CORTE,
    N_COTA,
    N_FERRO,
    N_SECAO,
    N_TITULO,
    TITULO_MM,
)
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.ferros import aco_da_bitola
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.piscinas import armacao_reservatorio as ar

ESCALA = 50
ESCALA_LAJES = 25              # plantas de armadura do fundo e da tampa (Eng. Rodrigo, 24/12/2026)
AMPLIACAO = 2.0                    # corte e mísulas em 1:25 dentro da folha em 1:50
FORMATO = fd.FORMATO_ESCRITORIO
AFASTA_MEDIDA = 1.05               # t: do eixo da barra ao centro do texto da medida
AFASTA_CORTADAS_MM = 14.0          # papel, da planta à 1.ª fileira das barras cortadas pela abertura (o título da parede cabe)
PASSO_CORTADAS_MM = 9.0            # e entre as fileiras
AFASTA_FAIXA = 0.45                # m: da borda da tampa à faixa das barras cortadas
AFASTA_DETALHE_MM = 6.0            # e da última fileira ao detalhe do reforço da abertura
ABAIXO_MM = 3.2                    # base da chamada embaixo da barra (1,2 mm livres + 2 mm de texto)


# ------------------------------------------------------------------------------------------------- peças do desenho


def _ferro(f: sd._Folha, arm: ar.ArmacaoParede, pos: ar.PosicaoParede, pts, trecho: int | None = None, *,
           grupos: int | None = None, quantidade: int | None = None, ampliacao: float = 1.0, chamada=None,
           acima: bool = False) -> None:
    """O ferro do croqui com a chamada «3x2 N1 ø 12,5 C/5 C=826», embaixo do trecho (à direita, no trecho em pé)."""
    grupos = pos.grupos if grupos is None else grupos
    quantidade = grupos * pos.por_grupo if quantidade is None else quantidade
    fracao = 0.5
    if chamada is None and trecho is not None:
        a, b = pts[trecho], pts[trecho + 1]
        if abs(a[0] - b[0]) < 1e-9:              # barra em pé menor que a chamada: o texto sobe a partir do pé dela
            texto = f"{grupos}x{quantidade // grupos} {pos.nome} ø {pos.diametro:g} C/{pos.espacamento * 100:g} " \
                    f"C={pos.comprimento}"
            fracao = max(0.5, (largura_do_texto(texto, sd.TEXTO_MM) / 2 + 1.0) * f.mm / math.dist(a, b))
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
        pontos=[tuple(p) for p in pts], bitola=pos.diametro,
        aco=aco_da_bitola(pos.diametro, ACOS[arm.aco]), marca=int(pos.nome[1:]),
        quantidade=quantidade, grupos=grupos, tipo="generico", comprimento_cm=pos.comprimento,
        espacamento_chamada=pos.espacamento, ampliacao=ampliacao, arcos=[],
        chamada=list(chamada) if chamada else None, chamada_uma_linha=chamada is not None,
        chamada_abaixo_mm=None if chamada else (-fd.AFASTAMENTO_TEXTO_MM if acima else ABAIXO_MM), chamada_trecho=trecho)))
    f.objetos[-1].ferro.chamada_fracao = fracao


def _medida(f: sd._Folha, a, b, valor: int, lado: float) -> None:
    """A medida do trecho ab, afastada para o `lado` (+1: à esquerda de quem vai de a a b)."""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    n = (-math.sin(ang) * lado, math.cos(ang) * lado)
    while ang > math.pi / 2 + 1e-9:
        ang -= math.pi
    while ang <= -math.pi / 2 + 1e-9:
        ang += math.pi
    d = AFASTA_MEDIDA * f.t
    f.texto(N_COTA, str(valor), ((a[0] + b[0]) / 2 + n[0] * d, (a[1] + b[1]) / 2 + n[1] * d), angulo=ang)


def _faixa(f: sd._Folha, p, q, texto: str) -> None:
    """Faixa de distribuição: a linha, as setas e o texto acima dela (à esquerda, na vertical)."""
    d = math.dist(p, q)
    u = ((q[0] - p[0]) / d, (q[1] - p[1]) / d)
    f.prim(N_COTA, "Linha", [p, q])
    for ponta, sg in ((p, -1.0), (q, 1.0)):
        for r in fd.seta_aberta(ponta, (u[0] * sg, u[1] * sg), f.mm):
            f.prim(N_COTA, "Linha", list(r))
    n = (-u[1], u[0])
    f.texto(N_COTA, texto, ((p[0] + q[0]) / 2 + n[0] * f.t, (p[1] + q[1]) / 2 + n[1] * f.t), angulo=math.atan2(u[1], u[0]))


def _leque(f: sd._Folha, alvos, vertice, texto: str) -> None:
    for a in alvos:
        f.prim(N_COTA, "Linha", [vertice, a])
    acima = vertice[1] >= max(a[1] for a in alvos)
    f.texto(N_COTA, texto, (vertice[0], vertice[1] + (0.9 if acima else -0.9) * f.t))


def _nomes(arm: ar.ArmacaoParede, *papeis) -> str:
    return " ".join(p.nome for papel in papeis for p in arm.posicoes if p.papel == papel)


# ------------------------------------------------------------------------------------------------- elevação


def contorno_da_celula(a: float, b: float, fundo: float, teto: float, m: float) -> list:
    """O vão entre duas paredes transversais, com os chanfros da mísula do fundo."""
    if m <= 0:
        return [(a, teto), (b, teto), (b, fundo), (a, fundo)]
    return [(a, teto), (b, teto), (b, fundo + m), (b - m, fundo), (a + m, fundo), (a, fundo + m)]


def _camadas(arm: ar.ArmacaoParede) -> tuple[list[float], list[float]]:
    """Cotas (m) das camadas da viga-parede: na base e no topo."""
    g, b, r = arm.geometria, arm.barras, arm.barras.viga / 2000.0
    c = arm.cobrimento
    return ([c + r + k * ar.PASSO_CAMADAS for k in range(b.camadas_base)],
            [g.H - c - r - k * ar.PASSO_CAMADAS for k in range(b.camadas_topo)])


def _elevacao(f: sd._Folha, arm: ar.ArmacaoParede) -> None:
    g, t, c = arm.geometria, f.t, arm.cobrimento
    f.prim(N_SECAO, "Polilinha", [(0, 0), (g.L, 0), (g.L, g.H), (0, g.H)], fechada=True)
    for a, b in g.vaos:
        f.prim(N_SECAO, "Polilinha", contorno_da_celula(a, b, g.fundo, g.teto, g.misula), fechada=True)
        if g.tampa > 0 and g.H - g.teto - g.tampa > 1e-3:
            f.prim(N_SECAO, "Linha", [(a, g.teto + g.tampa), (b, g.teto + g.tampa)])
    viga = arm.de("viga")
    base, topo = _camadas(arm)
    h = viga.pernas[0] / 100.0
    with f.no_conjunto(viga.nome):
        for zs, sg in ((base, 1.0), (topo, -1.0)):
            for z in zs:
                f.prim(N_BARRA, "Polilinha", [(c, z + sg * h), (c, z), (g.L - c, z), (g.L - c, z + sg * h)])
    y_faixa = g.H + 2.6 * t
    for a, b in g.vaos:
        _faixa(f, (a, y_faixa), (b, y_faixa), _nomes(arm, "laco", "vertical", "arranque"))
        for x in (a, b):
            f.prim(N_COTA, "Linha", [(x, g.H + 0.5 * t), (x, y_faixa + 0.6 * t)])
        if g.misula > 0:
            _faixa(f, (a, g.fundo + g.misula), (b, g.fundo + g.misula), _nomes(arm, "misula_fundo"))
    mv = arm.de("misula_vertical")
    if mv is not None:
        for e in g.encontros:
            n = len(g.cantos(e))
            if not n:
                continue
            x0, x1 = e.faces
            x = x0 - 1.8 * t if x0 > 1e-6 else x1 + 3.0 * t
            _faixa(f, (x, g.fundo), (x, g.teto), f"{f'{n}x' if n > 1 else ''}{mv.por_grupo} {mv.nome} "
                                                 f"C/{fd.numero_familia(mv.espacamento * 100)}")
    # nomes das paredes transversais e das lajes
    for e in g.encontros:
        x0, x1 = e.faces
        fora = x0 - 1.15 * t if x0 <= 1e-6 else x1 + 1.15 * t
        f.texto(N_COTA, e.nome, (fora, g.fundo + 0.55 * (g.teto - g.fundo)), altura_mm=TITULO_MM, angulo=math.pi / 2)
    a, b = g.vaos[0]
    if g.tampa > 0:
        f.texto(N_COTA, "LAJE TAMPA", (g.L / 2, y_faixa + 3.0 * t), altura_mm=TITULO_MM)
    f.texto(N_COTA, "LAJE FUNDO", (g.L / 2, -1.2 * t), altura_mm=TITULO_MM)
    xc = a + 0.18 * (b - a)
    sd.simbolo_corte(f, (xc, y_faixa + 2.6 * t), (0.0, 1.0), (-1.0, 0.0), "A")
    sd.simbolo_corte(f, (xc, -1.0 * t), (0.0, -1.0), (-1.0, 0.0), "A")
    # croquis embaixo, na abscissa da barra
    y = -8.5 * t
    esq, dir_ = c, g.L - c

    def viga_em(y, sg, camadas):
        pts = [(esq, y + sg * h), (esq, y), (dir_, y), (dir_, y + sg * h)]
        with f.no_conjunto(viga.nome):
            _ferro(f, arm, viga, pts, 1, grupos=camadas)
            _medida(f, pts[1], pts[2], viga.pernas[1], 1.0)
            _medida(f, pts[0], pts[1], viga.pernas[0], -sg)
            _medida(f, pts[2], pts[3], viga.pernas[2], -sg)
    viga_em(y, -1.0, arm.barras.camadas_topo)
    y -= h + 3.4 * t
    d = math.sqrt(0.5)
    for p in (q for q in arm.posicoes if q.papel == "horizontal"):
        sg = -1.0 if p.face == "externa" and g.contorno else 1.0
        r = p.pernas[0] / 100.0 * d
        y -= r if sg > 0 else 0.0
        pts = [(esq + sg * r, y + sg * r), (esq, y), (dir_, y), (dir_ + sg * r, y + sg * r)]
        with f.no_conjunto(p.nome):
            _ferro(f, arm, p, pts, 1)
            _medida(f, pts[1], pts[2], p.pernas[1], 1.0)
            for a_, b_, v in ((pts[0], pts[1], p.pernas[0]), (pts[2], pts[3], p.pernas[2])):
                _medida(f, *sorted((a_, b_)), v, 1.0)
        y -= (r if sg < 0 else 0.0) + 3.4 * t
    viga_em(y - h, 1.0, arm.barras.camadas_base)


# ------------------------------------------------------------------------------------------------- corte A-A


def _corte(f: sd._Folha, arm: ar.ArmacaoParede, x_folha: float) -> None:
    g, c, t = arm.geometria, arm.cobrimento, f.t
    k = AMPLIACAO
    laco = arm.de("laco")
    viga = arm.de("viga")
    X = c + laco.pernas[4] / 100.0 + 0.12                     # até onde vão as lajes no corte
    dois = not g.contorno
    x_esq = -(X - g.t) if dois else 0.0
    ox = x_folha + (4.0 * t if not dois else 0.0) - x_esq * k

    def P(x, z):
        return ox + k * x, k * z

    def poli(nivel, pts, fechada=False):
        f.prim(nivel, "Polilinha", [P(*p) for p in pts], fechada=fechada)

    def espelho(pts):
        return [(g.t - x, z) for x, z in pts]

    m, zt = g.misula, g.teto + g.tampa
    dentro = ([(X, g.teto), (g.t, g.teto)] if g.tampa > 0 else [(g.t, g.H)]) + [
        (g.t, g.fundo + m), (g.t + m, g.fundo), (X, g.fundo)]
    if dois:
        poli(N_SECAO, [(x_esq, 0), (X, 0)])
        poli(N_SECAO, dentro)
        poli(N_SECAO, espelho(dentro))
        poli(N_SECAO, [(x_esq, g.H), (X, g.H)] if g.tampa > 0 else [(0, g.H), (g.t, g.H)])
    else:
        poli(N_SECAO, dentro)
        fora = [(X, 0), (0, 0), (0, g.H), (g.t, g.H)]
        poli(N_SECAO, fora + ([(g.t, zt), (X, zt)] if g.tampa > 0 else []))
    # barras
    base, topo = _camadas(arm)
    pv = max(arm.barras.v_externa.diametro, arm.barras.v_interna.diametro) / 1000.0
    xb = (c + pv + arm.barras.viga / 2000.0, g.t - c - pv - arm.barras.viga / 2000.0)
    raio = max(k * arm.barras.viga / 2000.0, 0.13 * t)
    with f.no_conjunto(viga.nome):
        for z in base + topo:
            for x in xb:
                f.prim(N_BARRA_CORTE, "Círculo", [P(x, z)], raio=raio)
        _leque(f, [P(x, z) for z in topo for x in xb], (P(g.t / 2, 0)[0], k * g.H + 2.6 * t), viga.nome)
        _leque(f, [P(x, z) for z in base for x in xb], (P(g.t / 2, 0)[0], -2.6 * t), viga.nome)
    zh = {}
    for p in (q for q in arm.posicoes if q.papel == "horizontal"):
        zs = [base[-1] + p.espacamento * (1 + i) for i in range(p.por_grupo)]
        zh[p.nome] = zs
        faces = {"externa": xb[:1], "interna": xb[1:]}.get(p.face, xb)
        with f.no_conjunto(p.nome):
            for z in zs:
                for x in faces:
                    f.prim(N_BARRA_CORTE, "Círculo", [P(x, z)], raio=max(k * p.diametro / 2000.0, 0.13 * t))
    z0, z1 = min(min(v) for v in zh.values()), max(max(v) for v in zh.values())
    xch = P(0, 0)[0] - 1.6 * t if not dois else P(x_esq, 0)[0] - 1.0 * t
    f.prim(N_COTA, "Polilinha", [(P(xb[0], 0)[0], k * z0), (xch, k * z0), (xch, k * z1), (P(xb[0], 0)[0], k * z1)])
    zm = k * (z0 + z1) / 2
    f.prim(N_COTA, "Linha", [(xch, zm), (xch - 2.3 * t, zm)])
    nomes = [p.nome for p in arm.posicoes if p.papel == "horizontal"]
    for i, n in enumerate(nomes):
        f.texto(N_COTA, n, (xch - 1.35 * t, zm + (0.9 if i == 0 else -0.9) * t))
    verticais = [p for p in arm.posicoes if p.papel == "vertical"]
    for p in verticais:
        z_ini = g.H - c - p.pernas[0] / 100.0
        gancho = [(c, z_ini), (c, g.H - c), (g.t - c, g.H - c)]
        with f.no_conjunto(p.nome):
            if p.face in ("externa", ""):
                poli(N_BARRA, gancho)
            if p.face in ("interna", ""):
                poli(N_BARRA, espelho(gancho))
    arr = arm.de("arranque")
    if arr is not None:
        with f.no_conjunto(arr.nome):
            poli(N_BARRA, [(c, c + arr.pernas[0] / 100.0), (c, c), (g.t - c, c)])
    v5, h5 = laco.pernas[1] / 100.0, laco.pernas[4] / 100.0
    pts_laco = [(c, c + v5), (g.t - c, c + v5), (g.t - c, c), (c, c), (c, g.fundo - c), (c + h5, g.fundo - c), (c + h5, c)]
    with f.no_conjunto(laco.nome):
        poli(N_BARRA, pts_laco)
        if dois:
            poli(N_BARRA, espelho(pts_laco))
    mis = arm.de("misula_fundo")
    pts_mis = None
    if mis is not None:
        pts_mis = _pontos_da_misula(mis, g.t, g.fundo, g.misula, c)
        with f.no_conjunto(mis.nome):
            poli(N_BARRA, pts_mis)
            if dois:
                poli(N_BARRA, espelho(pts_mis))
    # croquis à direita, cada um na altura da barra
    x = P(X, 0)[0] + 4.0 * t

    def Q(x0, pts):
        """Pontos do corte (m reais) levados para a coluna que começa em x0."""
        u0 = min(p[0] for p in pts)
        return [(x0 + k * (px - u0), k * pz) for px, pz in pts]

    with f.no_conjunto(laco.nome):
        q = Q(x, pts_laco)
        _ferro(f, arm, laco, q, ampliacao=k, chamada=((min(p[0] for p in q) + max(p[0] for p in q)) / 2,
                                                      k * c - 2.2 * t))
        v = laco.pernas
        for i, lado in ((0, 1.0), (1, 1.0), (2, 1.0), (3, 1.0), (4, 1.0), (5, 1.0)):
            _medida(f, q[i], q[i + 1], v[i], lado)
    x += k * h5 + 3.4 * t
    for p in verticais:
        for vez, esp in enumerate((False, True) if p.face == "" else ((p.face == "interna"),)):
            z_ini = g.H - c - p.pernas[0] / 100.0
            r = p.pernas[1] / 100.0
            pts = [(0, z_ini), (0, g.H - c), (-r if esp else r, g.H - c)]
            q = [(x + (k * r if esp else 0.0) + k * a, k * z) for a, z in pts]
            with f.no_conjunto(p.nome):
                if vez == 0:
                    _ferro(f, arm, p, q, 0, ampliacao=k)
                else:
                    f.prim(N_FERRO, "Polilinha", q)
                _medida(f, q[0], q[1], p.pernas[0], 1.0)
                _medida(f, *sorted((q[1], q[2])), p.pernas[1], 1.0)
            x += k * r + 3.0 * t
    if arr is not None:
        r = arr.pernas[1] / 100.0
        q = [(x, k * (c + arr.pernas[0] / 100.0)), (x, k * c), (x + k * r, k * c)]
        with f.no_conjunto(arr.nome):
            _ferro(f, arm, arr, q, 0, ampliacao=k)
            _medida(f, q[1], q[0], arr.pernas[0], 1.0)
            _medida(f, q[1], q[2], arr.pernas[1], -1.0)
        x += k * r + 3.0 * t
    for papel, z_ini in (("canto", None), ("arranque_canto", 2 * c)):
        p = arm.de(papel)
        if p is None:
            continue
        z_a = g.H - c - p.pernas[0] / 100.0 if z_ini is None else z_ini
        q = [(x, k * z_a), (x, k * (z_a + p.pernas[0] / 100.0))]
        with f.no_conjunto(p.nome):
            _ferro(f, arm, p, q, 0, ampliacao=k)
            _medida(f, q[0], q[1], p.pernas[0], 1.0)
        x += 4.0 * t
    if mis is not None:
        dz = -7.0 * t - k * max(z for _x, z in pts_mis)
        q = [(P(a, 0)[0], k * z + dz) for a, z in pts_mis]
        with f.no_conjunto(mis.nome):
            _ferro(f, arm, mis, q, ampliacao=k, chamada=((q[0][0] + q[-1][0]) / 2, q[-1][1] - 2.0 * t))
            _medida(f, q[1], q[0], mis.pernas[0], 1.0)
            _medida(f, q[1], q[2], mis.pernas[1], -1.0)
            _medida(f, q[2], q[3], mis.pernas[2], -1.0)
    xt = P(x_esq, 0)[0]
    f.texto(N_CORTE, "CORTE A-A", (xt, k * g.H + 8.0 * t), altura_mm=sd.TITULO_CORTE_MM, alinhar="esquerda")
    f.texto(N_COTA, f"(ESCALA 1:{round(ESCALA / k)})", (xt, k * g.H + 6.2 * t), alinhar="esquerda")


def _pontos_da_misula(p: ar.PosicaoParede, t1: float, t2: float, misula: float, c: float) -> list:
    """A diagonal da mísula a partir do canto externo das duas peças (a em pé, de espessura t1, e a deitada, t2)."""
    a = ar.cateto(t1, t2, misula, c)
    e = p.pernas[0] / 100.0
    return [(c, c + a + e), (c, c + a), (c + a, c), (c + a + e, c)]


# ------------------------------------------------------------------------------------------------- mísulas verticais


def _misulas(f: sd._Folha, arm: ar.ArmacaoParede, x_folha: float) -> None:
    """Os encontros de paredes em planta. A parede detalhada na horizontal; as transversais, na vertical, para o lado das
    células (na parede de cima do reservatório a planta sai rebatida, como a de baixo)."""
    g, c, t = arm.geometria, arm.cobrimento, f.t
    mv = arm.de("misula_vertical")
    canto, arr = arm.de("canto"), arm.de("arranque_canto")
    if mv is None:
        return
    k, m = AMPLIACAO, g.misula
    alcance = c + ar.cateto(g.encontros[0].espessura, g.t, m, c) + mv.pernas[0] / 100.0 + 0.06   # da face externa
    dois_v = not g.contorno
    y0 = k * g.H * 0.45
    x = x_folha
    topo_folha = 0.0
    for e in g.encontros:
        cantos = g.cantos(e)
        if not cantos:
            continue
        if g.contorno and g.lado_agua < 0:
            cantos = [(su, 1) for su, _sv in cantos]
        w = e.espessura / 2
        temE, temD = any(su < 0 for su, _ in cantos), any(su > 0 for su, _ in cantos)
        aba = alcance - 2 * w - m                          # do fim da mísula ao fim do desenho da parede
        ue = -(alcance - w) if temE else -w
        ud = (alcance - w) if temD else w
        va, vb = g.t - alcance if dois_v else 0.0, alcance
        cx = x - k * ue

        def P(u, v, cx=cx):
            return cx + k * u, y0 + k * v

        def corner(su, sv, u, v, w=w):
            """(u, v) medidos do canto externo das duas peças, para dentro da célula (su, sv)."""
            return su * (u - w), (v if sv > 0 else g.t - v)
        # concreto
        for su, sv in cantos:
            pts = [corner(su, sv, 2 * w, alcance), corner(su, sv, 2 * w, g.t + m), corner(su, sv, 2 * w + m, g.t),
                   corner(su, sv, alcance, g.t)]
            f.prim(N_SECAO, "Polilinha", [P(*p) for p in pts])
        for su in (-1, 1):                                 # a face externa da transversal da ponta
            if not any(q[0] == su for q in cantos):
                f.prim(N_SECAO, "Linha", [P(su * w, va), P(su * w, vb)])
        if not dois_v:
            f.prim(N_SECAO, "Linha", [P(ue, 0), P(ud, 0)])
        # barras das duas peças, pelo eixo das faces
        for v in (c, g.t - c):
            f.prim(N_BARRA, "Linha", [P(ue + (0 if temE else c), v), P(ud - (0 if temD else c), v)])
        for u in (-w + c, w - c):
            f.prim(N_BARRA, "Linha", [P(u, va + (0 if dois_v else c)), P(u, vb)])
        r = max(k * canto.diametro / 2000.0, 0.13 * t)
        d = canto.diametro / 2000.0 + 0.003
        alvos = [(u, v) for u in (-w + c + d, w - c - d) for v in (c + d, g.t - c - d)]
        with f.no_conjunto(canto.nome, arr.nome):
            for a in alvos:
                f.prim(N_BARRA_CORTE, "Círculo", [P(*a)], raio=r)
            vert = (P(0, 0)[0], P(0, va)[1] - 1.8 * t)
            if not dois_v:
                _leque(f, [P(*a) for a in alvos], vert, f"{canto.nome} {arr.nome}")
            else:
                xl = P(ue, 0)[0] if temE else P(-w, 0)[0]
                f.texto(N_COTA, f"{canto.nome} {arr.nome}", (max(xl, P(-w, 0)[0] - 3.2 * t), P(0, va)[1] - 1.0 * t))
        # as diagonais e o croqui embaixo
        base = [_pontos_da_misula(mv, 2 * w, g.t, m, c)][0]
        dy = P(0, va)[1] - 5.0 * t
        with f.no_conjunto(mv.nome):
            for i, (su, sv) in enumerate(cantos):
                pts = [corner(su, sv, *p) for p in base]
                f.prim(N_BARRA, "Polilinha", [P(*p) for p in pts])
            for i, su in enumerate(sorted({q[0] for q in cantos}, reverse=True)):
                q = [P(*corner(su, 1, *p)) for p in base]
                q = [(px, py - y0 - k * max(p[1] for p in base) + dy) for px, py in q]
                if i == 0:
                    n = len(cantos)
                    _ferro(f, arm, mv, q, grupos=n, ampliacao=k,
                           chamada=((P(ue, 0)[0] + P(ud, 0)[0]) / 2, min(p[1] for p in q) - 2.0 * t))
                    _medida(f, q[1], q[0], mv.pernas[0], float(su))
                    _medida(f, q[1], q[2], mv.pernas[1], float(-su))
                    _medida(f, q[2], q[3], mv.pernas[2], float(-su))
                else:
                    f.prim(N_FERRO, "Polilinha", q)
        # nomes
        f.texto(N_COTA, e.nome, (P(-w, 0)[0] - 1.2 * t, P(0, vb)[1] - 1.8 * t),
                altura_mm=TITULO_MM, angulo=math.pi / 2)
        lado = 1.0 if temD else -1.0
        f.texto(N_COTA, g.nome, (P(lado * (w + m + aba * 0.55), 0)[0], P(0, 0)[1] - 1.0 * t), altura_mm=TITULO_MM)
        topo_folha = max(topo_folha, P(0, vb)[1])
        largura = max(k * (ud - ue), len("2x22 N10 ø 6,3 C/10 C=109") * sd.LARGURA_LETRA * sd.TEXTO_MM * f.mm)
        x += largura + 4.0 * t
    f.texto(N_CORTE, "ARMAÇÃO DAS MÍSULAS VERTICAIS", (x_folha, topo_folha + 5.0 * t), altura_mm=sd.TITULO_CORTE_MM,
            alinhar="esquerda")
    f.texto(N_COTA, f"(PLANTA, ESCALA 1:{round(ESCALA / k)})", (x_folha, topo_folha + 3.2 * t), alinhar="esquerda")


# ------------------------------------------------------------------------------------------------- documentos


def _caixa(f: sd._Folha) -> tuple:
    """A caixa de tudo, com os textos que os ferros desenham."""
    extras = [dd.ObjetoDesenho(nivel=N_COTA, anotacao=tx) for o in f.objetos if o.ferro is not None
              for tx in fd.representacao(o.ferro, f.escala, formato=FORMATO).textos]
    return f.caixa(list(f.objetos) + extras)


def _chaves_da_parede(arm: ar.ArmacaoParede) -> dict[str, list[str]]:
    """{marca: faces do dimensionamento} das horizontais e verticais: a bitola ou o espaçamento mudado no editor de armaduras
    volta ao reservatório por aqui (`barras_do_editor`)."""
    g, saida = arm.geometria, {}
    faces = {"externa": "externa", "interna": "interna"} if g.contorno else {"externa": "−", "interna": "+"}
    for p in arm.posicoes:
        d = {"horizontal": "a", "vertical": "b"}.get(p.papel)
        if d:
            saida[p.nome[1:]] = [f"{g.nome}|{d}|{faces[x]}" for x in ((p.face,) if p.face else ("externa", "interna"))]
    return saida


def barras_do_editor(antes: dd.DocumentoDesenho, objetos: list) -> dict[str, list[float]]:
    """As barras mudadas na edição do detalhe, {"PAR.1|a|externa": [ø mm, espaçamento m]}: a malha da parede, do fundo ou da
    tampa cuja bitola ou cujo espaçamento não é mais o do documento `antes`. Vazio quando a edição foi só de desenho."""
    ap = antes.aplicacao if isinstance(antes.aplicacao, dict) else {}
    mapa, laje = ap.get("barras", {}), ap.get("fundo", "")

    def lidas(objs) -> dict:
        saida: dict = {}
        for o in objs:
            r = o.ferro
            if r is None or str(r.marca) not in mapa:
                continue
            if laje:                                     # na planta, a mesma posição serve às duas direções e faces
                s = r.faixa[2] if r.faixa else None
                a, b = r.pontos[0], r.pontos[-1]
                sentido = "a" if abs(a[0] - b[0]) >= abs(a[1] - b[1]) else "b"
                chaves = [f"{laje}|{sentido}|{ap.get('face', '')}"]
            else:
                s, chaves = r.espacamento_chamada, mapa[str(r.marca)]
            for c in chaves if s else ():
                saida.setdefault(c, []).append((float(r.bitola), float(s)))
        return saida
    a, b = lidas(antes.objetos), lidas(objetos)
    return {c: list(novas[0]) for c in a if (novas := [x for x in b.get(c, []) if x not in a[c]])}


def documento_da_parede(arm: ar.ArmacaoParede, nome: str) -> dd.DocumentoDesenho:
    """A folha da parede do reservatório `nome`."""
    if arm.aco not in ACOS:
        raise ValueError(f"o desenho do reservatório não tem o aço {arm.aco}: use CA-50 ou CA-60")
    f = sd._Folha(ESCALA)
    g, t = arm.geometria, f.t
    _elevacao(f, arm)
    y = _caixa(f)[3] + 3.0 * t
    _corte(f, arm, _caixa(f)[2] + 4.0 * t)
    _misulas(f, arm, _caixa(f)[2] + 5.0 * t)
    f.texto(N_TITULO, g.nome, (0.0, y + 0.6 * t), altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    x = len(g.nome) * sd.LARGURA_LETRA * TITULO_DETALHE_MM * f.mm + 2.5 * t
    f.texto(N_COTA, f"{round(g.t * 100)}/{round(g.H * 100)}", (x, y + 0.2 * t), altura_mm=3.0, alinhar="esquerda")
    f.texto(N_COTA, f"RESERVATÓRIO {nome} (ESCALA 1:{ESCALA})", (0.0, y - 1.8 * t), alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="armadura_piscina", nome=f"{nome} {g.nome}", escala=ESCALA,
                              niveis=[dd.NivelDesenho(n, rot) for n, rot in NIVEIS], objetos=list(f.objetos))
    doc.aplicacao = {"tipo": "piscina", "piscina": nome, "parede": g.nome, "formato": FORMATO, "escala": ESCALA,
                     "barras": _chaves_da_parede(arm), "objetos": [o.id for o in doc.objetos]}
    return doc


def documentos_das_paredes(calc) -> list[dd.DocumentoDesenho]:
    return [documento_da_parede(a, calc.nome) for a in ar.armar_paredes(calc)]


def _linha(pts, nivel, fechada=False) -> dd.ObjetoDesenho:
    return dd.ObjetoDesenho(nivel=nivel, primitiva=Primitiva("Polilinha", [tuple(p) for p in pts], fechada=fechada))


def _contorno_da_abertura(x: float, y: float, lx: float, ly: float) -> list[dd.ObjetoDesenho]:
    """O contorno e o X da abertura."""
    c = [(x - lx / 2, y - ly / 2), (x + lx / 2, y - ly / 2), (x + lx / 2, y + ly / 2), (x - lx / 2, y + ly / 2)]
    return [_linha(c, pf.N_FORMA, True), _linha((c[0], c[2]), pf.N_FORMA), _linha((c[1], c[3]), pf.N_FORMA)]


def _reforco_da_face(arm: ar.ArmacaoLaje, reforcos: list, vezes: int) -> list[dd.ObjetoDesenho]:
    """O reforço de uma abertura numa face, com as chamadas fora de todas as barras. A chamada fica numa barra de cada
    posição; as outras saem só no traço. `vezes`: quantas aberturas têm este mesmo reforço."""
    objetos = []
    posicoes = {p.nome: p for p in arm.armacao.posicoes}
    todos = [q for o in reforcos for ln in o.linhas for q in ln]
    for rf in reforcos:
        p, n = posicoes[rf.posicao], len(rf.linhas)
        # a mesma barra nas duas direções: uma chamada só, com as barras dos quatro lados
        iguais = [o for o in reforcos if o.posicao == rf.posicao]
        if len(iguais) > 1 and rf.direcao == "b":
            objetos += [_linha(ln, pf.N_FERRO) for ln in rf.linhas]
            continue
        # a barra de fora do lado de baixo (direção x) ou da esquerda (y); a diagonal de cima à direita
        k = 0 if rf.direcao == "diagonal" else n // 2 - 1
        objetos += [_linha(ln, pf.N_FERRO) for i, ln in enumerate(rf.linhas) if i != k]
        i = 1 if rf.direcao == "a" else 0
        if rf.direcao == "diagonal":                     # a de cima à direita: para fora, na direção (1, 1)
            fora = max(0.0, max(sum(q) for q in todos) - sum(rf.linhas[k][0])) * math.sqrt(0.5)
            # cabe mais perto: no canto entre as barras de x e de y, onde a largura livre é o dobro da distância
            meio = [(rf.linhas[k][0][j] + rf.linhas[k][1][j]) / 2 for j in (0, 1)]
            fim = [max((ln[0][j] for o in reforcos if o.direcao == d for ln in o.linhas), default=meio[j])
                   for j, d in ((0, "b"), (1, "a"))]
            texto = f"{vezes}x{sum(len(o.linhas) for o in iguais)} {p.nome} ø {p.diametro:g} C={p.comprimento}"
            canto = max(fim[0] - meio[0], fim[1] - meio[1]) * math.sqrt(2.0)
            fora = min(fora, canto + (largura_do_texto(texto, sd.TEXTO_MM) / 2 + 2.0) * ESCALA_LAJES / 1000.0)
        else:
            fora = rf.linhas[k][0][i] - min(q[i] for q in todos)
        fora *= 1000.0 / ESCALA_LAJES
        f = Ferro(pontos=[tuple(q) for q in rf.linhas[k]], bitola=p.diametro,
                  aco=aco_da_bitola(p.diametro, ACOS[arm.armacao.aco]), marca=int(p.nome[1:]),
                  quantidade=vezes * sum(len(o.linhas) for o in iguais), grupos=vezes, tipo="generico",
                  comprimento_cm=p.comprimento, arcos=[],
                  chamada_abaixo_mm=fora + ABAIXO_MM if rf.direcao == "a" else -fora - fd.AFASTAMENTO_TEXTO_MM)
        objetos.append(dd.ObjetoDesenho(nivel=pf.N_FERRO, ferro=f))
    return objetos


def _objetos_da_abertura(arm: ar.ArmacaoLaje, face: str) -> list[dd.ObjetoDesenho]:
    """As aberturas na planta e, à direita dela, o detalhe do reforço de cada tipo de abertura (como o desenho de
    referência): aberturas com as mesmas barras saem num detalhe só, com o número de vezes na chamada."""
    aberturas = getattr(arm.laje, "aberturas", ())
    if not aberturas:
        return []
    objetos = [o for ab in aberturas for o in _contorno_da_abertura(*ab)]
    tipos: dict[tuple, list] = {}
    for ab in aberturas:
        do_furo = [r for r in arm.reforcos if (r.face, r.abertura) == (face, ab)]
        chave = (ab[2:], *((r.posicao, r.direcao, *(round(q[i] - ab[i], 2) for ln in r.linhas for q in ln for i in (0, 1)))
                           for r in do_furo))
        tipos.setdefault(chave, []).append((ab, do_furo))
    mm = ESCALA_LAJES / 1000.0
    _x0, _y0, x, topo = ar._caixa(arm.laje.contorno)
    fileiras = len(_fileiras_cortadas(arm, face, "b"))
    x += (AFASTA_CORTADAS_MM + fileiras * PASSO_CORTADAS_MM + AFASTA_DETALHE_MM) * mm
    for grupo in tipos.values():
        ab, do_furo = grupo[0]
        pts = [q for r in do_furo for ln in r.linhas for q in ln]
        if not pts:
            continue
        titulo = "DETALHE DE REFORÇO DA ABERTURA"
        dx, dy = x - min(q[0] for q in pts), topo - 8.0 * mm - max(q[1] for q in pts)
        movidos = [ar.ReforcoAbertura(r.posicao, r.face, r.direcao, r.abertura,
                                      [tuple((q[0] + dx, q[1] + dy) for q in ln) for ln in r.linhas]) for r in do_furo]
        objetos += _contorno_da_abertura(ab[0] + dx, ab[1] + dy, *ab[2:])
        objetos += _reforco_da_face(arm, movidos, len(grupo))
        objetos.append(pf._texto(pf.N_ROTULO, titulo, (x, topo), sd.TEXTO_MM * 1.25))
        x += max(max(q[0] for q in pts) - min(q[0] for q in pts) + 14.0 * mm,
                 largura_do_texto(titulo, sd.TEXTO_MM * 1.25) * mm + 4.0 * mm)
    return objetos


def _fileiras_cortadas(arm: ar.ArmacaoLaje, face: str, direcao: str) -> dict[tuple, list]:
    """{((início, fim, posição), ...) das barras de uma fileira: faixas}: aberturas alinhadas que cortam as mesmas barras no
    mesmo lugar saem numa fileira só."""
    por_faixa: dict[tuple, list] = {}
    for p in arm.armacao.posicoes:
        for t in p.trechos:
            if t.corte is not None and (t.direcao, t.rotulo) == (direcao, face):
                por_faixa.setdefault(t.corte[2:], []).append((*t.corte[:2], p.nome, t.quantidade, pf._espacamento(t)))
    fileiras: dict[tuple, list] = {}
    for faixa, partes in sorted(por_faixa.items()):
        fileiras.setdefault(tuple(sorted(partes)), []).append(faixa)
    return fileiras


def _objetos_cortados(arm: ar.ArmacaoLaje, face: str) -> list[dd.ObjetoDesenho]:
    """As barras que a abertura corta, fora da planta e na projeção delas: as paralelas a x embaixo, as paralelas a y à
    direita (como o desenho de referência). Uma linha para cada fileira de barras, com a faixa dela na planta."""
    f = sd._Folha(ESCALA_LAJES)
    x0, y0, x1, _y1 = ar._caixa(arm.laje.contorno)
    posicoes = {p.nome: p for p in arm.armacao.posicoes}
    objetos = []
    sg = 1.0 if face == "inferior" else -1.0                 # as dobras para dentro da laje, rebatidas
    for direcao in ("a", "b"):
        for k, (partes, faixas) in enumerate(_fileiras_cortadas(arm, face, direcao).items()):
            afasta = (AFASTA_CORTADAS_MM + k * PASSO_CORTADAS_MM) * f.mm
            for ini, fim, nome, quantidade, espacamento in partes:
                p = posicoes[nome]
                dobra = p.pernas[0] / 100.0 if len(p.pernas) > 1 else 0.0
                if direcao == "a":
                    y = y0 - afasta
                    pts = [(ini, y + sg * dobra), (ini, y), (fim, y), (fim, y + sg * dobra)]
                else:
                    x = x1 + afasta
                    pts = [(x - sg * dobra, ini), (x, ini), (x, fim), (x - sg * dobra, fim)]
                pts = pts if dobra else pts[1:3]
                objetos.append(dd.ObjetoDesenho(nivel=pf.N_FERRO, ferro=Ferro(
                    pontos=pts, bitola=p.diametro, aco=aco_da_bitola(p.diametro, ACOS[arm.armacao.aco]),
                    marca=int(nome[1:]), quantidade=quantidade * len(faixas), tipo="generico",
                    comprimento_cm=p.comprimento, espacamento_chamada=espacamento, arcos=[],
                    chamada_abaixo_mm=ABAIXO_MM if sg > 0 or not dobra else -fd.AFASTAMENTO_TEXTO_MM,
                    chamada_trecho=1 if dobra else 0)))
                if dobra:
                    _medida(f, pts[1], pts[2], p.pernas[1], sg)     # do lado das dobras; a chamada, do outro
                    _medida(f, pts[0], pts[1], p.pernas[0], -sg)
                    _medida(f, pts[2], pts[3], p.pernas[0], -sg)
            nomes = " ".join(dict.fromkeys(q[2] for q in partes))
            livre = (x0 if direcao == "a" else y0) + AFASTA_FAIXA
            for a, b in faixas:
                _faixa(f, *(((livre, a), (livre, b)) if direcao == "a" else ((a, livre), (b, livre))), nomes)
    for o in f.objetos:                              # nos níveis da planta de lajes
        o.nivel = pf.N_FERRO if o.anotacao is None else pf.N_ROTULO
    return [*objetos, *f.objetos]


def documentos_das_lajes(calc) -> list[dd.DocumentoDesenho]:
    """As plantas positiva e negativa do fundo e da tampa, como as de lajes maciças."""
    saida = []
    for arm in ar.armar_lajes(calc):
        folga = 0.18                                     # as barras paralelas à borda (3 a cada 5 cm)
        evitar = tuple((x - lx / 2 - folga, y - ly / 2 - folga, x + lx / 2 + folga, y + ly / 2 + folga)
                       for x, y, lx, ly in getattr(arm.laje, "aberturas", ()))
        for face, _rotulo in pf.FACES:
            doc = pf.documento(calc, face, ESCALA_LAJES, arm.armacao, arm.laje.nome, lj=arm.laje,
                               extras=[*_objetos_da_abertura(arm, face), *_objetos_cortados(arm, face)], evitar=evitar, tipo="RESERVATÓRIO")
            if doc is not None:
                doc.aplicacao["barras"] = {p.nome[1:]: [f"{t.superficie}|{t.direcao}|{t.rotulo}" for t in p.trechos]
                                           for p in arm.armacao.posicoes
                                           if all(t.superficie == arm.laje.nome for t in p.trechos)}
                saida.append(doc)
    return saida


def _calculo_da_peca(calc, superficie: str) -> dict[str, list[float]]:
    """{"direção|face": [Md, Nd] do pico no ELU, kN·m/m e kN/m}: muda quando o reservatório muda, e não quando só a barra é
    trocada. É por ele que a folha editada à mão ganha a marca de desatualizada (`detalhar.mesmo_calculo`)."""
    return {f"{a.direcao}|{a.rotulo}": [round(float(a.pico_elu.get(k, 0.0)), 1) + 0.0 for k in ("Md", "Nd")]
            for a in calc.dimensionamento.armaduras if a.superficie == superficie}


def documentos(calc) -> list[dd.DocumentoDesenho]:
    """Todo o detalhamento do reservatório: a fôrma, uma folha por parede e as plantas do fundo e da tampa. A memória de
    cálculo vai gravada na fôrma, que não tem barras a editar: o memorial a lê sem refazer a análise em cascas, e ela
    acompanha o cálculo mesmo com as folhas de armadura editadas."""
    from estructo.aplicacoes import reservatorio_forma_desenho as rf
    from estructo.piscinas import memoria_piscina as mpi
    paredes, lajes = documentos_das_paredes(calc), documentos_das_lajes(calc)
    for doc in (*paredes, *lajes):
        doc.aplicacao["calculo"] = _calculo_da_peca(calc, doc.aplicacao.get("parede") or doc.aplicacao.get("fundo", ""))
    forma = rf.documento(calc)
    forma.aplicacao["memoria"] = mpi.memoria(calc).para_dict()
    return [forma, *paredes, *lajes]
