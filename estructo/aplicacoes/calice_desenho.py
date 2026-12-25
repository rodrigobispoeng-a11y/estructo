"""PRE.14 (D-2973): o detalhe do cálice de fundação, no arranjo da referência comercial: a fôrma (planta e cortes A-A e B-B), a
armadura (planta, corte e as formas das barras) e a tabela de ferros.

Unidades: m na entrada, cm de papel no desenho (`pilar_detalhe._Det`). As posições (`itens`) servem ao desenho, ao 3D e ao consumo.
Eixos: x e y do pilar, com a origem no eixo dele; z para cima, 0 no fundo do bloco ou da sapata."""
from __future__ import annotations

import math

from estructo.aplicacoes import pilar_detalhe as pd
from estructo.aplicacoes import viga_desenho as vd
from estructo.aplicacoes.consolo_desenho import PASSO, Item, _cm, _Folha, _tabela
from estructo.concreto import ancoragem as anc
from estructo.concreto import calice as ca
from estructo.desenho import documento as dd
from estructo.desenho.ferros import texto_bitola

ESCALA = 25
GANCHOS = {6.3: 16, 8.0: 18, 10.0: 23, 12.5: 29, 16.0: 37}      # cm, os dois ganchos do laço fechado
ABA = 0.30                                   # m da fundação mostrados além do colarinho
NOTAS_INTERFACE = {ca.LISA: "INTERFACE LISA", ca.RUGOSA: "INTERFACE RUGOSA: 3 mm A CADA 3 cm, NO FURO E NO PILAR",
                   ca.CHAVES: "CHAVES DE CISALHAMENTO: 1 cm A CADA 5 cm, NO FURO E NO PILAR"}


# ------------------------------------------------------------------------------------------------- geometria das barras
def largura_do_laco(d) -> float:
    """m, por fora: o laço que corre na parede."""
    return d.hc - d.cobrimento - d.cobrimento_int


def perna_do_grampo(r) -> float:
    """m, do topo do colarinho para baixo: passa da base do pilar a ancoragem reta, no máximo até a dobra da barra de canto."""
    d = r.dados
    return min(d.colarinho + d.altura - d.cobrimento - d.cobrimento_fundo - r.phi_canto / 1000.0 * 1.15 - 0.003, d.lemb - d.cobrimento + anc.lb(d.fck, r.phi_parede) / 1000.0)


def suspensao_abaixo(r) -> float:
    """m, do fundo do furo ao eixo da base da suspensão: a dobra contorna o canto do furo com o cobrimento."""
    from estructo.desenho.barra import pino_minimo
    d, f = r.dados, r.phi_susp / 1000.0
    minimo = d.cobrimento_int + f / 2
    raio = pino_minimo(r.phi_susp, "50A", "longitudinal") / 2000.0 + f / 2
    lado = raio - (d.cobrimento_int + max(r.phi_h, r.phi_h2) / 1000.0 + f / 2)       # da perna ao centro da dobra
    livre = (raio - minimo) ** 2 - max(lado, 0.0) ** 2
    return max(minimo, raio - math.sqrt(max(livre, 0.0)))


def suspensao(r, direcao: str) -> tuple[float, float]:
    """(base, perna) por fora do laço da suspensão (m)."""
    d = r.dados
    base = d.interno(direcao) + 2 * (d.cobrimento_int + (max(r.phi_h, r.phi_h2) + r.phi_susp) / 1000.0)
    abaixo = suspensao_abaixo(r) - r.phi_susp / 2000.0                               # até a face de cima da base
    perna = max(d.lemb / 2, anc.lb(d.fck, r.phi_susp) / 1000.0) + d.folga + abaixo
    return base, min(perna, d.furo + abaixo - d.cobrimento)


def _por_direcao(peca: str, phi: float, formas) -> list[Item]:
    """`formas`: (quantidade, comprimento, medidas) de cada direção; iguais viram uma posição."""
    grupos: dict[tuple, int] = {}
    for n, comp, medidas in formas:
        grupos[(comp, medidas)] = grupos.get((comp, medidas), 0) + n
    return [Item(peca, phi, n, comp, medidas) for (comp, medidas), n in grupos.items()]


def itens(r) -> list[Item]:
    """As posições: laços do terço de cima, laços do resto, cantos, grampos das paredes e suspensão."""
    d, larg = r.dados, _cm(largura_do_laco(r.dados))
    lista = []
    for peca, phi, n in (("principal", r.phi_h, r.n_h), ("secundaria", r.phi_h2, r.n_h2)):
        formas = []
        for direcao in (ca.X, ca.Y):
            comp = _cm(d.ext(direcao) - 2 * d.cobrimento)
            formas.append((2 * n, 2 * (comp + larg) + GANCHOS[phi], (comp, larg)))
        lista += _por_direcao(peca, phi, formas)
    reto, pe = _cm(d.colarinho + d.altura - d.cobrimento - d.cobrimento_fundo), _cm(r.pe_canto)
    lista.append(Item("canto", r.phi_canto, 4 * ca.BARRAS_NO_CANTO, reto + pe, (reto, pe)))
    topo, perna = _cm(largura_do_laco(d) - 2 * max(r.phi_h, r.phi_h2) / 1000.0), _cm(perna_do_grampo(r))
    lista.append(Item("grampo", r.phi_parede, 2 * sum(r.n_parede), topo + 2 * perna, (topo, perna)))
    if r.n_susp:
        formas = []
        for direcao in (ca.X, ca.Y):
            base, perna = (_cm(v) for v in suspensao(r, direcao))
            formas.append((r.n_susp, base + 2 * perna, (base, perna)))
        lista += _por_direcao("suspensao", r.phi_susp, formas)
    return lista


def abscissas_dos_grampos(r, direcao: str) -> tuple[float, ...]:
    """Dos grampos na parede que corre em `direcao`, medidas do eixo (m)."""
    n, vao = r.n_parede[0 if direcao == ca.X else 1], r.dados.interno(direcao)
    return tuple(vao * ((k + 0.5) / n - 0.5) for k in range(n))


def abscissas_da_suspensao(r, direcao: str) -> tuple[float, ...]:
    """Dos laços da suspensão que correm em `direcao`, na largura do pilar, entre os grampos da parede em que sobem (m)."""
    outra = ca.Y if direcao == ca.X else ca.X
    livre = r.dados.interno(outra) / 2 - 0.05
    b = min(r.dados.lados(outra)[0] / 2 - 0.05, livre)
    grampos, afasta = abscissas_dos_grampos(r, outra), (r.phi_parede + r.phi_susp) / 2000.0 * 1.15 + 0.022
    saida = []
    for k in range(r.n_susp):
        alvo = -b + 2 * b * k / (r.n_susp - 1)
        opcoes = (alvo + s * i * 0.002 for i in range(60) for s in (-1, 1))
        saida.append(next((x for x in opcoes if abs(x) <= livre and all(abs(x - g) >= afasta for g in grampos)
                           and all(abs(x - o) >= afasta for o in saida)), alvo))
    return tuple(saida)


def recuo_do_canto(phi_laco: float, phi: float) -> float:
    """m, do eixo de cada ramo do laço ao eixo da barra encostada na dobra dele, nas duas direções."""
    from estructo.desenho.barra import pino_minimo
    raio = (pino_minimo(phi_laco, "50A", "estribo") + phi_laco) / 2000.0
    soma = (phi_laco + phi) / 2000.0
    return max(soma, raio - max(raio - soma, 0.0) / math.sqrt(2.0)) + 0.001


def centros_do_canto(r, direcao: str) -> tuple[float, float]:
    """As duas distâncias (m) do eixo do pilar às barras de canto na `direcao`: a de dentro e a de fora."""
    d = r.dados
    phi = max(r.phi_h, r.phi_h2)
    folga = phi / 2000.0 + recuo_do_canto(phi, r.phi_canto)
    return d.interno(direcao) / 2 + d.cobrimento_int + folga, d.ext(direcao) / 2 - d.cobrimento - folga


def pe_para_dentro(r) -> bool:
    """A dobra das barras de canto vira para baixo do furo quando não cabe para fora, na base pouco maior que o colarinho."""
    d = r.dados
    return any(0 < d.borda(q, s) < centros_do_canto(r, q)[1] + r.pe_canto + d.cobrimento for q in (ca.X, ca.Y) for s in (-1, 1))


# ------------------------------------------------------------------------------------------------------------- desenho
def documento(r, vezes: int = 1) -> dd.DocumentoDesenho:
    """O desenho do cálice calculado (`concreto.calice.ResultadoCalice`). `vezes`: cálices iguais, que a tabela de ferros soma."""
    f = _Folha(ESCALA, ESCALA, pd.ESTILOS[pd.MODELO_LANCE])
    d = r.dados
    pos = list(enumerate(itens(r), 1))
    lx, ly = f.sec(d.ext_x + 2 * ABA), f.sec(d.ext_y + 2 * ABA)
    alt = f.sec(d.colarinho + d.altura)
    vao = 2.6                                # cm de papel entre as vistas: cota de um lado e do outro
    # fôrma: planta, corte A-A (em x) e corte B-B (em y), com o topo alinhado
    topo = 0.0
    x_a, x_b = lx + vao, lx + vao + lx + vao
    linha = max(ly, alt)
    _rotulo(f, "Planta de fôrma", 0.0, topo)
    _planta(f, r, (0.0, topo - ly), forma=True)
    _rotulo(f, "Corte A-A", x_a, topo)
    _corte(f, r, ca.X, (x_a, topo - alt), forma=True)
    _rotulo(f, "Corte B-B", x_b, topo)
    _corte(f, r, ca.Y, (x_b, topo - alt), forma=True)
    _notas(f, r, x_b + ly + vao, topo + 0.5)
    # armadura
    topo2 = topo - linha - 3.6
    _rotulo(f, "Planta de armadura", 0.0, topo2)
    _planta(f, r, (0.0, topo2 - ly), forma=False, pos=pos)
    _rotulo(f, "Corte A-A", x_a, topo2)
    _corte(f, r, ca.X, (x_a, topo2 - alt), forma=False, pos=pos)
    fim = _formas(f, pos, x_b, topo2 + 0.75, max(ly, alt, 7.0))
    _tabela(f, d.nome if vezes == 1 else f"{d.nome} (x{vezes})", pos, (max(fim, x_b + ly) + 1.2, topo2 + 0.75), vezes)
    f.texto(vd.N_TITULO, f"CÁLICE {d.nome}", (0.0, topo + 2.0), vd.T_TITULO)
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome=d.nome, escala=ESCALA,
                              niveis=[dd.NivelDesenho(n, t) for n, t in vd.NIVEIS], objetos=f.objetos)
    doc.aplicacao = {"tipo": "armadura_viga", "formato": vd.FORMATO_TQS, "escala": ESCALA}
    return doc


def _rotulo(f: _Folha, nome: str, x: float, topo: float) -> None:
    f.texto(vd.N_TEXTOS, nome, (x, topo + 1.25), vd.T_CORTE)
    f.texto(vd.N_TEXTOS, f"Esc. 1:{ESCALA}", (x, topo + 0.85), pd.T)


def _ret(a, b) -> list:
    return [a, (b[0], a[1]), b, (a[0], b[1])]


def _ruptura(f: _Folha, a, b) -> None:
    """A linha de ruptura entre `a` e `b` (na vertical ou na horizontal)."""
    comp = math.dist(a, b)
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    n = (-u[1], u[0])

    def q(t, s):
        return a[0] + u[0] * t + n[0] * s, a[1] + u[1] * t + n[1] * s
    m = comp / 2
    f.poli(vd.N_TEXTOS, [q(0, 0), q(m - 0.15, 0), q(m - 0.06, 0.15), q(m + 0.06, -0.15), q(m + 0.15, 0), q(comp, 0)])


def _borda(d, direcao: str, sentido: int) -> tuple[float, bool]:
    """(m do eixo do pilar à borda desenhada da fundação, se é a borda dela)."""
    borda, limite = d.borda(direcao, sentido), d.ext(direcao) / 2 + ABA
    return (borda, True) if 0 < borda <= limite + 1e-9 else (limite, False)


def _planta(f: _Folha, r, base, forma: bool, pos=()) -> None:
    d = r.dados
    cx, cy = base[0] + f.sec(d.ext_x / 2 + ABA), base[1] + f.sec(d.ext_y / 2 + ABA)

    def P(x, y):
        return cx + f.sec(x), cy + f.sec(y)
    (x0, f0), (x1, f1), (y0, f2), (y1, f3) = (_borda(d, q, s) for q in (ca.X, ca.Y) for s in (-1, 1))
    for a, b, real in ((P(-x0, -y0), P(-x0, y1), f0), (P(x1, -y0), P(x1, y1), f1), (P(-x0, -y0), P(x1, -y0), f2), (P(-x0, y1), P(x1, y1), f3)):
        f.linha(vd.N_TEXTOS, a, b) if real else _ruptura(f, a, b)
    ex, ey, ix, iy = d.ext_x / 2, d.ext_y / 2, d.furo_x / 2, d.furo_y / 2
    if d.colarinho > 0:
        f.poli(vd.N_TEXTOS, _ret(P(-ex, -ey), P(ex, ey)), fechada=True)
        paredes_x, paredes_y = [-ex, -ix, ix, ex], [-ey, -iy, iy, ey]
    else:                                    # todo embutido: a parede é só a faixa armada em volta do furo
        paredes_x, paredes_y = [-ix, ix], [-iy, iy]
    f.poli(vd.N_TEXTOS, _ret(P(-ix, -iy), P(ix, iy)), fechada=True)
    if forma:
        cantos = _ret(P(-d.hx / 2, -d.hy / 2), P(d.hx / 2, d.hy / 2))
        for a, b in zip(cantos, cantos[1:] + cantos[:1]):
            f.tracos(vd.N_TEXTOS, a, b)
        f.ao_centro(vd.N_TEXTOS, "PILAR", P(0, -0.02))
        _cadeia(f, paredes_x, lambda v: P(v, -ey - ABA), (0.0, -1.0), 0.6)
        _cadeia(f, paredes_y, lambda v: P(-ex - ABA, v), (-1.0, 0.0), 0.6)
        if d.colarinho > 0:
            _cadeia(f, [-ex, ex], lambda v: P(v, -ey - ABA), (0.0, -1.0), 1.15)
            _cadeia(f, [-ey, ey], lambda v: P(-ex - ABA, v), (-1.0, 0.0), 1.15)
        # as marcas dos cortes na aba da fundação, longe das cotas
        f.marca_deitada(P(-ex, 0)[0] - 0.08, cy, "A", False)
        f.marca_deitada(P(ex, 0)[0] + 0.08, cy, "A", True)
        f.marca_do_corte(cx, P(0, ey)[1] + 0.08, "B", True)
        f.marca_do_corte(cx, P(0, -ey)[1] - 0.08, "B", False)
        return
    # os laços das quatro paredes, as barras de canto e os grampos
    c, ci = d.cobrimento, d.cobrimento_int
    primeiro = {}
    for n, i in pos:
        primeiro.setdefault((i.peca, i.medidas), n)

    def do_laco(direcao: str) -> str:
        return f"N{primeiro[('principal', (_cm(d.ext(direcao) - 2 * c), _cm(largura_do_laco(d))))]}"
    for s in (-1, 1):
        with f.no_conjunto(do_laco(ca.X)):
            f.poli(vd.N_NA_SECAO, _ret(P(-ex + c, s * (iy + ci)), P(ex - c, s * (ey - c))), fechada=True)
        with f.no_conjunto(do_laco(ca.Y)):
            f.poli(vd.N_NA_SECAO, _ret(P(s * (ix + ci), -ey + c), P(s * (ex - c), ey - c)), fechada=True)
    marca = {i.peca: n for n, i in reversed(pos)}
    with f.no_conjunto(f"N{marca['canto']}"):
        for x in centros_do_canto(r, ca.X):
            for y in centros_do_canto(r, ca.Y):
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        _ponto(f, P(sx * x, sy * y))
    phi = max(r.phi_h, r.phi_h2) / 1000.0
    with f.no_conjunto(f"N{marca['grampo']}"):
        for s in (-1, 1):
            for x in abscissas_dos_grampos(r, ca.X):
                f.linha(vd.N_ELEVACAO, P(x, s * (iy + ci + phi)), P(x, s * (ey - c - phi)))
            for y in abscissas_dos_grampos(r, ca.Y):
                f.linha(vd.N_ELEVACAO, P(s * (ix + ci + phi), y), P(s * (ex - c - phi), y))
    if r.n_susp:
        with f.no_conjunto(*(f"N{n}" for n, i in pos if i.peca == "suspensao")):
            bx2, by2 = suspensao(r, ca.X)[0] / 2, suspensao(r, ca.Y)[0] / 2
            for y in abscissas_da_suspensao(r, ca.X):
                f.tracos(vd.N_ELEVACAO, P(-bx2, y), P(bx2, y))
            for x in abscissas_da_suspensao(r, ca.Y):
                f.tracos(vd.N_ELEVACAO, P(x, -by2), P(x, by2))
    # chamadas à direita, sobre a aba da fundação
    x_txt = P(ex, 0)[0] + 0.45
    chamadas = [(do_laco(ca.X), P(ex - 0.04 - c, ey - c)), (f"N{marca['canto']}", P(centros_do_canto(r, ca.X)[1], centros_do_canto(r, ca.Y)[0])),
                (f"N{marca['grampo']}", P(ex - c - phi, abscissas_dos_grampos(r, ca.Y)[-1]))]
    if do_laco(ca.Y) != do_laco(ca.X):
        chamadas.append((do_laco(ca.Y), P(ex - c, 0.0)))
    if r.n_susp:
        chamadas.append((f"N{marca['suspensao']}", P(ix * 0.9, abscissas_da_suspensao(r, ca.X)[0])))
    _chamar(f, chamadas, x_txt)


def _chamar(f: _Folha, chamadas, x_txt: float) -> None:
    """Uma chamada por posição, de cima para baixo, sem encavalar."""
    y_txt = math.inf
    for nome, q in sorted(chamadas, key=lambda x: -x[1][1]):
        y_txt = min(y_txt - 0.36, q[1])
        with f.no_conjunto(nome):
            f.linha(vd.N_CHAMADAS_CORTE, q, (x_txt - 0.08, y_txt))
            f.texto(vd.N_TEXTOS_ARMACAO, nome, (x_txt, y_txt - pd.T / 2), pd.T)


def _ponto(f: _Folha, q) -> None:
    f.circulo(vd.N_PONTOS, q, vd.R_PONTO)
    f.cheia([(q[0] + vd.R_PONTO * math.cos(math.radians(a)), q[1] + vd.R_PONTO * math.sin(math.radians(a)))
             for a in range(0, 360, 30)], vd.N_PONTOS)


def _cadeia(f: _Folha, marcos, ponto, lado, afastamento: float) -> None:
    for k, (u, v) in enumerate(zip(marcos, marcos[1:])):
        if v - u > 1e-6:
            f.cota_em(ponto(u), ponto(v), lado, texto_bitola(round(100 * (v - u), 1)), afastamento, "a" if k == 0 else "b")


def _corte(f: _Folha, r, direcao: str, base, forma: bool, pos=()) -> None:
    """O corte pelo eixo do pilar no plano da `direcao`; `base` é o canto de baixo à esquerda."""
    d = r.dados
    e, i = d.ext(direcao) / 2, d.interno(direcao) / 2
    (esq, corta_e), (borda, corta_d) = (_borda(d, direcao, s) for s in (-1, 1))
    cx = base[0] + f.sec(d.ext(direcao) / 2 + ABA)

    def P(x, z):
        return cx + f.sec(x), base[1] + f.sec(z)
    h, topo = d.altura, d.altura + d.colarinho
    fundo = d.fundo
    def meio(s: int, fim: float) -> list:            # do fundo do furo à borda; chanfrada: a rampa a partir do topo plano
        hb, plano = d.topo_da_base(direcao, s * fim), d.plano(direcao, s)
        quebra = [(plano, h)] if hb < h and e < plano < fim else []
        return [P(s * x, z) for x, z in ((i, fundo), (i, topo), (e, topo), (e, h), *quebra, (fim, hb))]
    perfil = meio(-1, esq)[::-1] + meio(1, borda)
    f.poli(vd.N_TEXTOS, perfil)
    f.linha(vd.N_TEXTOS, P(-esq, 0), P(borda, 0))
    for x, real in ((-esq, corta_e), (borda, corta_d)):
        a, b = P(x, 0), P(x, d.topo_da_base(direcao, x))
        f.linha(vd.N_TEXTOS, a, b) if real else _ruptura(f, a, b)
    if forma:
        hp = d.lados(direcao)[0] / 2
        acima = topo + 0.12
        for a, b in ((P(-hp, acima), P(-hp, fundo + d.folga)), (P(-hp, fundo + d.folga), P(hp, fundo + d.folga)),
                     (P(hp, fundo + d.folga), P(hp, acima))):
            f.tracos(vd.N_TEXTOS, a, b)
        f.ao_centro(vd.N_TEXTOS, "PILAR", P(0, (fundo + topo) / 2))
        _cadeia(f, [0.0, fundo, fundo + d.folga, topo], lambda z: P(borda, z), (1.0, 0.0), 0.6)
        if d.colarinho > 0:
            _cadeia(f, [0.0, h, topo], lambda z: P(-esq, z), (-1.0, 0.0), 0.6)
        else:
            _cadeia(f, [0.0, h], lambda z: P(-esq, z), (-1.0, 0.0), 0.6)
        _cadeia(f, [-i, -hp, hp, i], lambda x: P(x, 0), (0.0, -1.0), 0.6)
        _cadeia(f, [-e, -i, i, e] if d.colarinho > 0 else [-i, i], lambda x: P(x, 0), (0.0, -1.0), 1.15)
        return
    outra = ca.Y if direcao == ca.X else ca.X
    c = d.cobrimento
    marca = {it.peca: n for n, it in reversed(pos)}
    por_medida = {(it.peca, it.medidas[0]): n for n, it in pos}
    comp, comp_y = _cm(d.ext(direcao) - 2 * c), _cm(d.ext(outra) - 2 * c)
    chamadas = []
    # laços: a parede cortada mostra os dois ramos em ponto; a de trás, o ramo inteiro
    for peca, niveis in zip(("principal", "secundaria"), r.niveis):
        with f.no_conjunto(f"N{por_medida[(peca, comp)]}"):
            for z in niveis:
                f.linha(vd.N_ELEVACAO, P(-e + c, topo - z), P(e - c, topo - z))
        with f.no_conjunto(f"N{por_medida[(peca, comp_y)]}"):
            for z in niveis:
                for s in (-1, 1):
                    for x in (i + d.cobrimento_int, e - c):
                        _ponto(f, P(s * x, topo - z))
        chamadas.append((f"N{por_medida[(peca, comp)]}", P(e - c, topo - niveis[0])))
    dentro, fora = centros_do_canto(r, direcao)
    ponta = fora - r.pe_canto if pe_para_dentro(r) else min(fora + r.pe_canto, min(esq, borda) - 0.03)
    with f.no_conjunto(f"N{marca['canto']}"):
        for s in (-1, 1):
            f.poli(vd.N_ELEVACAO, [P(s * fora, topo - c), P(s * fora, d.cobrimento_fundo), P(s * ponta, d.cobrimento_fundo)])
            f.linha(vd.N_ELEVACAO, P(s * dentro, topo - c), P(s * dentro, d.cobrimento_fundo))
    chamadas.append((f"N{marca['canto']}", P(fora, max(d.cobrimento_fundo + 0.10, h - 0.12))))
    perna, phi = perna_do_grampo(r), max(r.phi_h, r.phi_h2) / 1000.0
    x1, x2 = i + d.cobrimento_int + phi, e - c - phi
    with f.no_conjunto(f"N{marca['grampo']}"):
        for s in (-1, 1):
            f.poli(vd.N_ELEVACAO, [P(s * x1, topo - c - perna), P(s * x1, topo - c), P(s * x2, topo - c), P(s * x2, topo - c - perna)])
    chamadas.append((f"N{marca['grampo']}", P(x2, topo - c - 0.01)))
    if r.n_susp:
        base_s, perna_s = suspensao(r, direcao)
        z0 = fundo - suspensao_abaixo(r)
        with f.no_conjunto(f"N{por_medida[('suspensao', _cm(base_s))]}"):
            f.poli(vd.N_ELEVACAO, [P(-base_s / 2, z0 + perna_s), P(-base_s / 2, z0), P(base_s / 2, z0), P(base_s / 2, z0 + perna_s)])
        outra_base, _p = suspensao(r, outra)
        with f.no_conjunto(f"N{por_medida[('suspensao', _cm(outra_base))]}"):
            for x in abscissas_da_suspensao(r, outra):
                _ponto(f, P(x, z0 - r.phi_susp / 1000.0))
        chamadas.append((f"N{por_medida[('suspensao', _cm(base_s))]}", P(base_s / 2 - 0.03, z0)))
    _chamar(f, chamadas, P(borda, 0)[0] + 0.45)
    # à esquerda, os níveis de laços do terço de cima e do resto
    cima, resto = r.niveis
    q = -esq
    for a, b, n, s in ((0.0, d.lemb / 3, r.n_h, r.s_h), (d.lemb / 3, d.furo, r.n_h2, r.s_h2)):
        f.cota_em(P(q, topo - b), P(q, topo - a), (-1.0, 0.0), f"{n} c/{_cm(s)}", 0.6)


def _formas(f: _Folha, pos, x: float, topo: float, altura: float) -> float:
    """As formas das barras em colunas de cerca de `altura`, com a chamada embaixo de cada uma; devolve o fim da última."""
    y, fim = topo, x
    for n, i in pos:
        a, b = (f.sec(v / 100.0) for v in i.medidas)
        alto = a if i.peca == "grampo" and i.medidas[0] > i.medidas[1] else b
        if y < topo and y - alto < topo - altura:
            x, y = fim + 0.6, topo
        with f.no_conjunto(f"N{n}"):
            if i.peca in ("principal", "secundaria"):
                f.poli(vd.N_ELEVACAO, _ret((x, y - b), (x + a, y)), fechada=True)
                f.linha(vd.N_ELEVACAO, (x, y - 0.12), (x + 0.22, y - 0.30))
                f.linha(vd.N_ELEVACAO, (x + 0.12, y), (x + 0.30, y - 0.22))
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[0]), (x + a / 2, y - b + 0.08))
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[1]), (x + a + 0.26, y - b / 2 - 0.08), graus=90.0)
                largo, alto = a, b
            elif i.peca == "canto":                  # deitada: a barra é alta e a coluna é estreita
                f.poli(vd.N_ELEVACAO, [(x, y), (x + a, y), (x + a, y - b)])
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[0]), (x + a / 2, y - 0.26))
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[1]), (x + a + 0.26, y - b / 2), graus=90.0)
                largo, alto = a, b
            elif i.peca == "grampo":
                f.poli(vd.N_ELEVACAO, [(x + b, y), (x, y), (x, y - a), (x + b, y - a)])
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[1]), (x + b / 2, y - a + 0.06))
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[0]), (x + 0.24, y - a / 2), graus=90.0)
                largo, alto = b, a
            else:
                f.poli(vd.N_ELEVACAO, [(x, y), (x, y - b), (x + a, y - b), (x + a, y)])
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[0]), (x + a / 2, y - b + 0.08))
                f.ao_centro(vd.N_TEXTOS_ARMACAO, str(i.medidas[1]), (x + a + 0.26, y - b / 2), graus=90.0)
                largo, alto = a, b
        y = f.chamadas([(n, i)], x, y - alto - 0.36) - 0.45
        fim = max(fim, x + largo + 0.3, x + 3.2)
    return fim


def volume_do_enchimento(d) -> float:
    """m³ entre o furo e o pilar."""
    return d.furo_x * d.furo_y * d.furo - d.hx * d.hy * d.lemb


def _notas(f: _Folha, r, x: float, y: float) -> None:
    d = r.dados
    linhas = [NOTAS_INTERFACE[d.interface], f"EMBUTIMENTO DO PILAR: {texto_bitola(round(100 * d.lemb, 1))} cm",
              f"ENCHIMENTO: fck {d.fck:.0f} MPa OU MAIS, {volume_do_enchimento(d):.3f} m³".replace(".", ",", 1),
              f"COBRIMENTO: {texto_bitola(round(100 * d.cobrimento, 1))} cm POR FORA E {texto_bitola(round(100 * d.cobrimento_int, 1))} cm NO FURO",
              "ARMADURA DO BLOCO OU DA SAPATA: VER O DETALHE DA FUNDAÇÃO"]
    f.texto(vd.N_TEXTOS, "Notas", (x, y), vd.T_CORTE)
    for k, t in enumerate(linhas):
        f.texto(vd.N_TEXTOS, t, (x, y - 0.55 - PASSO * k), pd.T)
