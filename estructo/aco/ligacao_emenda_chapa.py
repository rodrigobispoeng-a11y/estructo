"""MET.14l2b: as emendas com uma chapa no meio, só o cálculo. Sem Qt.

A chapa divisória (componente 132 do Tekla) vai deitada entre as pontas de dois pilares de perfil I. A compressão passa por ela, de contato em contato; a tração e os momentos,
pelas talas de fora das mesas, e o cortante, também pelas quatro cantoneiras que prendem as almas nela (D-4275). O pilar se monta deitado, como em `ligacao_emendas`.
A emenda de duas cantoneiras (componente 152) tem a chapa entre as abas encostadas e, se preciso, outra por cima das abas livres. A quina fica em cima (D-4276)."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca
from estructo.aco.ligacao_tipos import X, Y, Z

L_MEIO = "l_meio"                                           # em `Emenda.barra`, à parte de `DA_CANTONEIRA` até a calculadora a oferecer (MET.14l2d)
DIVISORIA, NO_MEIO, NAS_LIVRES = "Chapa divisória", "Chapa no meio", "Chapa nas abas livres"
LADOS = ((1, "esq."), (-1, "dir."))
SECAO_LIQUIDA, CHAPA_TRACIONADA = "Seção líquida da barra", "Tração na chapa da emenda"
MENOR_DIVISORIA = 6.0                                       # mm
SOBRA = 1.0                                                 # mm, quanto a divisória pode ficar para dentro da face do pilar


# ------------------------------------------------------------------------------------------------ a chapa divisória
def conferir_divisoria(p: lt.Parametros, q: em.Emenda) -> None:
    if q.divisoria < MENOR_DIVISORIA:
        raise LigacaoInvalida(f"a chapa divisória tem de ter pelo menos {MENOR_DIVISORIA:.0f} mm")
    if not q.encostadas:
        raise LigacaoInvalida("com a chapa divisória as pontas dos pilares se encostam nela: marque «Pontas encostadas»")
    if q.mesas != em.FORA:
        raise LigacaoInvalida("a chapa divisória ocupa o lugar das talas de dentro das mesas: use só as de fora")
    if not q.alma or not p.furos.posicoes:
        raise LigacaoInvalida("a chapa divisória precisa das cantoneiras parafusadas nas almas, que a prendem")
    if p.largura_chapa <= 2 * p.t_chapa:
        raise LigacaoInvalida("a aba da cantoneira tem de ser maior que o dobro da espessura")


def por_a_divisoria(p: lt.Parametros, g: Ligacao, q: em.Emenda, lados) -> None:
    """A chapa, os contatos dela com as duas pontas e as cantoneiras das almas. `lados`: (sentido, barra, z do eixo)."""
    t, lx, ly = q.divisoria / 1000, p.placa_x / 1000, p.placa_y / 1000
    cima, baixo = max(b.secao.h / 2 + z for _, b, z in lados), max(b.secao.h / 2 - z for _, b, z in lados)
    meio, folga = (cima - baixo) / 2, 2 * SOBRA / 1000 + 1e-9
    if lx > cima + baixo + 1e-6:
        raise LigacaoInvalida(f"a chapa divisória, de {p.placa_x:.0f} mm, não cabe entre as talas das mesas, a {1000 * (cima + baixo):.0f} mm uma da outra")
    if lx < cima + baixo - folga or ly < max(m[0] for _, b, _ in lados for m in lt._mesas(b.secao)) - folga:
        raise LigacaoInvalida("a chapa divisória tem de cobrir as pontas dos dois pilares")
    g.pecas.append(Peca(DIVISORIA, [lt._faixa(np.array([0.0, -ly / 2, meio - lx / 2]), np.array([0.0, ly / 2, meio - lx / 2]), lx * Z)], t, p.aco_chapa))
    para = lambda x, y0, z0, y1, z1: (np.array([x, y0, z0]), np.array([x, y1, z1]))
    for s, b, z0 in lados:
        onde, dentro = "em cima" if s > 0 else "embaixo", []
        for k, nome in zip((1, -1), em.MESAS):
            fora, dela, larg, tf = em._mesa(b, z0, k)
            dentro.append(dela)
            z = k * (fora - tf / 2)
            g.encostos.append(lm.Encosto(f"Contato, {onde}, {nome}", f"{b.nome} {nome}", DIVISORIA, *para(s * t / 2, -larg / 2, z, larg / 2, z), tf, s * X))
        g.encostos.append(lm.Encosto(f"Contato, {onde}, alma", f"{b.nome} alma", DIVISORIA, *para(s * t / 2, 0.0, -dentro[1], 0.0, dentro[0]), b.secao.tw, s * X))
    _cantoneiras_da_alma(p, g, q, lados)


def _cantoneiras_da_alma(p: lt.Parametros, g: Ligacao, q: em.Emenda, lados) -> None:
    td, t, h, aba = q.divisoria / 1000, p.t_chapa / 1000, p.altura_chapa / 1000, p.largura_chapa / 1000
    zs = sorted({z for _, z in p.furos.posicoes})
    aperto = 0.75 * p.furos.d / 1000
    for s, b, z0 in lados:
        onde, tw = "em cima" if s > 0 else "embaixo", b.secao.tw
        de, ate = lt._reta(b.secao)
        if z0 + ate < h / 2 - 1e-9 or z0 + de > -h / 2 + 1e-9:
            raise LigacaoInvalida(f"a cantoneira da alma, de {p.altura_chapa:.0f} mm, não cabe na parte reta da alma do «{b.nome}»")
        if q.gabarito / 2000 + lig.borda_minima(p.furos.d) / 1000 > tw / 2 + aba + 5e-4:
            raise LigacaoInvalida(f"os furos da divisória, a {q.gabarito:.0f} mm um do outro, não cabem na aba da cantoneira")
        for k, lado in LADOS:
            canto = s * (td + t) / 2 * X + k * (tw + t) / 2 * Y - h / 2 * Z
            na_alma, nela = f"Aba na alma, {onde}, {lado}", f"Aba na divisória, {onde}, {lado}"
            livre = min(x for x, _ in p.furos.posicoes) / 1000 - aperto - t / 2, q.gabarito / 2000 - (tw + t) / 2 - aperto
            if min(livre) < 0:
                raise LigacaoInvalida("os parafusos ficam em cima da dobra da cantoneira da alma: afaste-os")
            g.pecas += [Peca(n, lt._faixas(canto, v, h * Z, x, aba - t / 2), t, p.aco_chapa, barra=f"Cantoneira {onde}, {lado}") for n, v, x in ((na_alma, s * X, livre[0]), (nela, k * Y, livre[1]))]
            g.contatos += [(f"{b.nome} alma", na_alma), (DIVISORIA, nela)]
        lt._parafusos(p.furos, g, s * td / 2 * X, s * X, Z, Y, (f"Aba na alma, {onde}, dir.", f"{b.nome} alma", f"Aba na alma, {onde}, esq."), "A")
    for k, lado in LADOS:
        f = replace(p.furos, posicoes=[(k * q.gabarito / 2, z) for z in zs])
        lt._parafusos(f, g, np.zeros(3), Y, Z, -X, (f"Aba na divisória, em cima, {lado}", DIVISORIA, f"Aba na divisória, embaixo, {lado}"), "D")


def sugerir_divisoria(p: lt.Parametros) -> None:
    """Acrescenta às medidas das talas (`ligacao_emendas`) as da chapa e das cantoneiras."""
    q, secoes, z0 = p.emenda, (p.viga.secao, p.pilar.secao), 1000 * em.desvio(p)
    h = [500 * s.h for s in secoes]
    p.placa_x = float(math.floor(max(h[0], h[1] + z0) + max(h[0], h[1] - z0) + 1e-6))           # em mm inteiros, para baixo: `SOBRA` deixa
    p.placa_y = float(math.floor(1000 * max(m[0] for s in secoes for m in lt._mesas(s)) + 1e-6))
    tw, larg = 1000 * max(s.tw for s in secoes), 1000 * min(m[0] for s in secoes for m in lt._mesas(s))
    reta = 2 * min(min(1000 * lt._reta(s)[1] + z, -1000 * lt._reta(s)[0] - z) for s, z in zip(secoes, (0.0, z0)))
    p.t_chapa = lt._chapa(max(0.6 * tw, 6.3))
    for d in (22.2, 19.05, 15.9, 12.7):
        if d > p.furos_mesa.d + 0.1 and d > 12.7:
            continue
        borda, entre = em.acima(1.75 * d), em.acima(3 * d)
        x = em.acima(max(borda, p.t_chapa + 1.67 * d + 1))  # a cabeça de um não bate na aba do outro
        q.gabarito = 2 * em.acima(tw / 2 + x)
        if q.gabarito + 2 * lig.borda_minima(d) <= larg and reta >= 2 * borda:
            break
    else:
        raise LigacaoInvalida("não cabem as cantoneiras das almas entre as mesas dos pilares: use as chapas de topo")
    n = max(1, min(4, int((reta - 2 * borda) // entre) + 1))
    p.altura_chapa = (n - 1) * entre + 2 * borda
    p.furos = lt.Furacao(d, posicoes=[(x, entre * (k - (n - 1) / 2)) for k in range(n)])
    p.furos_mesa = replace(p.furos_mesa, d=d)               # um parafuso só na emenda
    pede = max(x, q.gabarito / 2 - 1000 * min(s.tw for s in secoes) / 2) + lig.borda_minima(d)
    p.largura_chapa = next((a for a in lt.ABAS_COMERCIAIS if a >= pede), lt.ABAS_COMERCIAIS[-1])


# ------------------------------------------------------------------------------------------------ duas cantoneiras com chapa no meio
@dataclass
class SecoesLiquidas:
    """A ruptura à tração, que o limite de deformação da malha não cobre: a das duas cantoneiras (5.2.2 b) e a das chapas (6.5.3)."""
    barra: lt.Barra
    na_livre: bool
    paredes: tuple[str, ...] = ()

    def verificar(self, g: Ligacao, c: lm.ResultadoCaso) -> list[tuple[str, str, lig.Conferencia]]:
        b, s = self.barra, self.barra.secao
        n = next(float(x.esforcos[c.caso][0]) for x in g.extremos if x.barra == b.nome)
        if n <= 0:
            return []
        deste = [q for q in g.parafusos if q.centro[0] > 0]
        linhas = {nome: {} for nome in (NO_MEIO, NAS_LIVRES)}                                   # ao longo da barra → os x dos parafusos dela
        for q in deste:
            nome, onde = (NO_MEIO, 2) if NO_MEIO in q.pecas else (NAS_LIVRES, 1)
            linhas[nome].setdefault(round(1000 * float(q.centro[onde]), 1), []).append(1000 * float(q.centro[0]))
        furos = {nome: len(x) for nome, x in linhas.items()}                                    # todas as linhas na mesma seção, mesmo desencontradas
        fura = max(q.d + q.folga for q in deste) + cn.ALEM_DO_FURO
        # a força passa à barra pelo plano entre ela e a chapa: cada cantoneira é uma das duas barras fictícias de 5.2.5 c)
        lc, area = float(np.ptp(max(linhas[NO_MEIO].values(), key=len))), 2e6 * s.area
        ec, ligada = 1000 * s.xg, 2e6 * s.h * s.tw
        ct = 1.0 if self.na_livre else max(1 - ec / lc if lc > 0 else 0.0, ligada / area)
        liquida = area - (2 * furos[NO_MEIO] + furos[NAS_LIVRES]) * fura * 1000 * s.tw
        r = [("Perfis", f"{b.nome} aba na chapa, {lado}", lig.Conferencia(SECAO_LIQUIDA, "5.2.5", n, ct * liquida * b.aco.fu / cn.GAMA_A2 / 1e3, passos=(
            lig.Passo("An", liquida, "mm²"), lig.Passo("ec", ec, "mm"), lig.Passo("ℓc", lc, "mm"), lig.Passo("Ct", ct, "", "5.2.5"), lig.Passo("fu", b.aco.fu, "MPa"))))
             for _, lado in lt.COSTAS]
        for nome in (NO_MEIO, NAS_LIVRES):
            if nome == NAS_LIVRES and not self.na_livre:
                continue
            q = g.peca(nome)
            leva = abs(sum(float(c.parafusos[x.nome].no_furo[nome][0]) for x in deste if nome in x.pecas))
            t, larg = 1000 * q.t, 1000 * float(max(np.ptp(q.poligonos[0], axis=0)[1:]))
            bruta = larg * t
            ae = min((larg - furos[nome] * fura) * t, 0.85 * bruta)
            r.append(("Chapas", nome, lig.Conferencia(CHAPA_TRACIONADA, "6.5.3", leva, min(bruta * q.aco.fy / cn.GAMA_A1, ae * q.aco.fu / cn.GAMA_A2) / 1e3, passos=(
                lig.Passo("Ag", bruta, "mm²"), lig.Passo("Ae", ae, "mm²"), lig.Passo("fy", q.aco.fy, "MPa"), lig.Passo("fu", q.aco.fu, "MPa")))))
        return r

    def disposicoes(self, g: Ligacao) -> list:
        return []


def montar_duas(p: lt.Parametros, g: Ligacao, q: em.Emenda) -> None:
    """`furos` (x, da quina à linha) nas abas encostadas na chapa e `furos_mesa`, iguais, nas livres. A força é a das duas cantoneiras, no centro de gravidade do par."""
    b, s = p.viga, p.viga.secao
    la = replace(b, nome=f"{b.nome}{lt.OUTRO}")
    if not p.furos.posicoes:
        raise LigacaoInvalida("a chapa no meio das cantoneiras não tem parafusos")
    if not q.na_livre and len({x for x, _ in p.furos.posicoes}) < 2:
        raise LigacaoInvalida("a chapa no meio das cantoneiras pede pelo menos dois parafusos de cada lado: com um só ela gira")
    if p.folga < 1:
        raise LigacaoInvalida("deixe pelo menos 1 mm entre as pontas da cantoneira")
    if q.na_livre and not p.furos_mesa.posicoes:
        raise LigacaoInvalida("a chapa das abas livres não tem parafusos")
    if q.na_livre and q.sobe > 0:
        raise LigacaoInvalida("com a chapa nas abas livres, a do meio não pode passar da quina das cantoneiras")
    t, tl, h, meia = p.t_chapa / 1000, p.t_tala / 1000, p.altura_chapa / 1000, p.folga / 2000
    ate = lambda f: meia + (max(x for x, _ in f.posicoes) + em.acima(1.75 * f.d)) / 1000
    na_chapa, nas_livres = ate(p.furos), ate(p.furos_mesa) if q.na_livre else 0.0
    fim = max(na_chapa, nas_livres) + max(3.0 * s.h, 0.20)
    quina = s.yg                                            # z, com o eixo no centro de gravidade
    topo = quina + q.sobe / 1000
    g.pecas.append(Peca(NO_MEIO, [lt._faixa(np.array([-na_chapa, 0.0, topo - h]), np.array([na_chapa, 0.0, topo - h]), h * Z)], t, p.aco_chapa))
    if q.na_livre:
        meia_larg = t / 2 + s.b
        o = np.array([-nas_livres, -meia_larg, quina + tl / 2])
        g.pecas.append(Peca(NAS_LIVRES, [lt._faixa(o, o + 2 * nas_livres * X, 2 * meia_larg * Y)], tl, p.aco_chapa))
    for k, barra in ((1, b), (-1, la)):
        abas = lt._encostar(barra, g, k * meia * X, k * fim * X, Z, t, lt.COSTAS, chapa=NO_MEIO)
        lt._parafusos(p.furos, g, k * meia * X + quina * Z, k * X, -Z, Y, (abas[0], NO_MEIO, abas[1]), "M")
        if q.na_livre:
            for lado, txt in lt.COSTAS:
                livre = f"{barra.nome} aba livre, {txt}"
                g.contatos.append((NAS_LIVRES, livre))
                lt._parafusos(p.furos_mesa, g, k * meia * X + lado * t / 2 * Y + quina * Z, k * X, lado * Y, -Z, (NAS_LIVRES, livre), "L")
    casos = {c: (float(v[0]), 0.0, 0.0, 0.0, 0.0, 0.0) for c, v in p.casos.items()}
    g.extremos += [lm.Extremo(b.nome, fim * X, np.eye(3), False, np.zeros(3), casos, lt.FORA_DO_PLANO), lm.Extremo(la.nome, -fim * X, np.diag([-1.0, -1.0, 1.0]), True)]
    g.mede_rigidez = False
    g.da_norma.append(SecoesLiquidas(b, q.na_livre))


def sugerir_duas(p: lt.Parametros, d_max: float) -> lt.Parametros:
    """A chapa do meio centrada no eixo do par, para não fletir no vão entre as pontas, e com a área das duas cantoneiras. Com a das abas livres por cima, ela acaba na quina."""
    q, s = p.emenda, p.viga.secao
    aba, t = 1000 * min(s.h, s.b), 1000 * s.tw
    util = 5 * math.floor(aba / 5 + 1e-9) if q.na_livre else aba                            # onde acaba a chapa do meio
    for d in (22.2, 19.05, 15.9, 12.7):
        linha = 5 * round(max(0.55 * aba, t + 0.866 * d + 2) / 5 + 0.2)
        if (d == 12.7 or d <= min(d_max, aba / 4 + 0.1)) and linha + lig.borda_minima(d) <= util:
            break
    else:
        outra = "emende-as sem a chapa nas abas livres ou " if q.na_livre else ""
        raise LigacaoInvalida(f"a aba da {s.nome} é pequena demais para parafuso: {outra}{'emende-as ' if not outra else ''}com solda")
    borda, entre = em.acima(1.75 * d), em.acima(3 * d if not q.na_livre else 3.5 * d)
    xs = [borda + i * entre for i in range(2 if q.na_livre else 3)]
    p.folga = 10.0
    p.furos = lt.Furacao(d, posicoes=[(x, float(linha)) for x in xs])
    if q.na_livre:
        p.altura_chapa, q.sobe = 5.0 * math.floor(200 * s.h + 1e-9), 0.0
        p.t_chapa, p.t_tala = lt._chapa(2 * t), lt._chapa(t)
        p.furos_mesa = lt.Furacao(d, posicoes=[(x + 0.5 * entre, float(linha)) for x in xs])
    else:
        p.altura_chapa = 2.0 * em.acima(max(linha + borda, 1000 * s.h) - 1000 * s.yg)
        q.sobe = 5.0 * round((p.altura_chapa / 2 - 1000 * s.yg) / 5)
        p.t_chapa = lt._chapa(1e6 * 2 * s.area / p.altura_chapa)
    return p
