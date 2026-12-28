"""MET.14l: as emendas de pilar, com talas parafusadas ou com chapas de topo, e a emenda de cantoneira. Sem Qt.

O pilar se monta deitado, com o eixo em X e a mesa da direita em +Z, e depois se levanta: o de cima, que traz os esforços, é `Parametros.viga`, e o de baixo, preso,
`Parametros.pilar`. Na emenda de pontas encostadas a compressão passa de uma ponta à outra (NBR 8800:2024, 6.1.6), e só a compressão: tração e cortante são das talas (D-4270).
O calço que iguala dois pilares de alturas diferentes não leva força: reduz a dos parafusos que o atravessam (6.5.7.2, D-4271).
Na cantoneira, `viga` é a barra e o outro lado é igual a ela (D-4272)."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_viga_u_e_tubo as ut
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca
from estructo.aco.ligacao_tipos import X, Y, Z

TALAS, CHAPAS = "talas", "chapas"
COMO = {TALAS: "Talas parafusadas nas mesas e na alma", CHAPAS: "Chapas de topo soldadas nas pontas"}
FORA, DENTRO, DUPLAS = "fora", "dentro", "duplas"
NAS_MESAS = {FORA: "Por fora das mesas", DENTRO: "Por dentro, duas em cada mesa", DUPLAS: "Por fora e por dentro"}
EIXO, DIREITA, ESQUERDA = "eixo", "direita", "esquerda"
ALINHADOS = {EIXO: "Pelo eixo", DIREITA: "Pela face da direita", ESQUERDA: "Pela face da esquerda"}
L_FORA, L_DENTRO, L_CHAPAS, L_DUPLA, TRASPASSE = "l_fora", "l_dentro", "l_chapas", "l_dupla", "traspasse"
DA_CANTONEIRA = {L_FORA: "Cantoneira por fora", L_DENTRO: "Cantoneira por dentro", L_CHAPAS: "Uma chapa em cada aba, por fora", L_DUPLA: "Cantoneira por dentro e chapas por fora",
                 TRASPASSE: "Traspasse, uma barra por dentro da outra"}
FRESTA = 0.0006                                             # m, entre as pontas encostadas: só para a malha não juntar as duas
MESAS = lt.MESAS_NA_BASE
CHAPA_DE_CIMA, CHAPA_DE_BAIXO, COBREJUNTA = "Chapa de topo, em cima", "Chapa de topo, embaixo", "Cobrejunta"
LEVANTA = np.array([Z, -Y, X])                              # as linhas: onde ficam o eixo, a largura e a altura da seção do pilar depois de em pé
CALCO_MINIMO = 0.0005                                       # m: até aí as chapas se dão como encostadas
ENTRE_ABAS = 5.0                                            # mm, do canto da aba à chapa plana, por causa da concordância


@dataclass
class Emenda:
    """mm. Com talas, `t_tala` é a espessura das de fora das mesas, `t_chapa` a das da alma com `altura_chapa`, `furos_mesa` (x da emenda, y) e `furos` (x, z). Com chapas de
    topo, `t_chapa` é a de cada uma, nas medidas `placa_x`, na direção da alma, e `placa_y`, e `furos` são (y, z). Na cantoneira, `furos` (x, da quina à linha dos furos) na aba
    da altura e `furos_mesa` na outra; `t_chapa` é a da cobrejunta."""
    como: str = TALAS
    mesas: str = FORA
    t_dentro: float = 9.5                                   # das talas de dentro das mesas
    encostadas: bool = True                                 # as pontas cortadas em serra, uma sobre a outra; senão ficam a `folga`
    alinhado: str = EIXO                                    # os pilares de alturas diferentes
    alma: bool = True                                       # as talas da alma, uma de cada lado
    barra: str = L_FORA                                     # como se emenda a cantoneira
    # a viga caixão ou tubo retangular, em `ligacao_emenda_tubo` (MET.14l2)
    etapa: str = "pronta"                                   # a solda de topo na obra: já feita, ou na montagem, só com as orelhas
    faces: int = 2                                          # quantas levam orelha: 2, opostas, ou 4
    nas_mesas: bool = True                                  # com duas, as da direita e da esquerda; senão, as outras
    recuo: float = 25.0                                     # da ponta do tubo à orelha e da face dele às chapas de montagem, para soldar em volta
    # as com chapa no meio, em `ligacao_emenda_chapa` (MET.14l2b)
    divisoria: float = 0.0                                  # espessura da chapa deitada entre as pontas dos pilares; 0 = sem
    gabarito: float = 130.0                                 # entre as duas colunas de furos dela, nas cantoneiras das almas
    na_livre: bool = False                                  # nas duas cantoneiras, a chapa por cima das abas livres
    sobe: float = 0.0                                       # quanto a chapa do meio passa da quina das cantoneiras


def _do(p: lt.Parametros) -> Emenda:
    if p.emenda is None or p.emenda.como not in {**COMO, **do_tubo().COMO} or p.emenda.mesas not in NAS_MESAS or p.emenda.alinhado not in ALINHADOS or p.emenda.barra not in {**DA_CANTONEIRA, com_chapa_no_meio().L_MEIO: ""}:
        raise LigacaoInvalida("escolha como se faz a emenda")
    return p.emenda


def do_tubo():
    from estructo.aco import ligacao_emenda_tubo as modulo  # tarde: ele importa este
    return modulo


def com_chapa_no_meio():
    from estructo.aco import ligacao_emenda_chapa as modulo  # tarde: ele importa este
    return modulo


def de_cantoneira(g: Ligacao) -> bool:
    """Se a ligação montada é a emenda de duas cantoneiras em linha."""
    return len(g.extremos) == 2 and all(any(p.nome == f"{e.barra} aba da altura" for p in g.pecas) and abs(e.eixos[0][0]) > 0.99 for e in g.extremos)


def desvio(p: lt.Parametros) -> float:
    """m, do eixo do pilar de cima ao do de baixo, para a mesa da direita."""
    d = (p.viga.secao.h - p.pilar.secao.h) / 2
    return {EIXO: 0.0, DIREITA: d, ESQUERDA: -d}[p.emenda.alinhado]


# ------------------------------------------------------------------------------------------------ pilar
def montar_pilar(p: lt.Parametros, g: Ligacao) -> None:
    q = _do(p)
    if p.viga.nome == p.pilar.nome:
        raise LigacaoInvalida("os dois pilares da emenda têm o mesmo nome")
    if q.divisoria and (q.como != TALAS or do_tubo().e_tubo(p.viga)):
        raise LigacaoInvalida("a chapa divisória é da emenda de perfis I com talas nas mesas")
    if any(map(do_tubo().e_tubo, (p.viga, p.pilar))):
        if not all(map(do_tubo().e_tubo, (p.viga, p.pilar))):
            raise LigacaoInvalida("a emenda é entre dois perfis I ou entre dois tubos retangulares")
        do_tubo().montar(p, g, q)
    else:
        for b in (p.viga, p.pilar):
            if b.secao.forma != "I":
                raise LigacaoInvalida(f"a emenda de pilar é entre perfis I ou H, e «{b.nome}» não é um deles")
        if q.como not in COMO:
            raise LigacaoInvalida("as chapas nas quatro faces e a solda com orelhas são da emenda de tubo retangular")
        (_com_talas if q.como == TALAS else com_chapas)(p, g, q)
    if any(sum(c.peca.t for c in g.calcos_de(b)) > lig.CALCO_MAXIMO / 1000 + 1e-9 for b in g.parafusos):
        raise LigacaoInvalida(f"os pilares têm alturas diferentes demais para talas: os calços passariam de {lig.CALCO_MAXIMO:.0f} mm. Use as chapas de topo")
    from estructo.aco import ligacao_contravento
    ligacao_contravento.girar(g, LEVANTA)


def _dois_pilares(p: lt.Parametros, g: Ligacao, ponta: float, alcance: float) -> None:
    """O de cima, para +X, com os esforços no meio da emenda, e o de baixo, preso. `ponta`: do meio da emenda à ponta de cada um; `alcance`: até onde vão as chapas."""
    for b, k, z in ((p.viga, 1, 0.0), (p.pilar, -1, desvio(p))):
        fim = max(ponta + 1.1 * b.secao.h, ponta + 0.25, alcance + 0.5 * b.secao.h)
        if do_tubo().e_tubo(b):
            g.pecas += [replace(q, poligonos=[c + z * Z for c in q.poligonos]) for q in ut.tubo(b, k * ponta, k * fim)]
        else:
            g.pecas += lt.perfil_i(b, k * ponta * X + z * Z, k * fim * X + z * Z, Y, Z, MESAS)
        g.extremos.append(lm.Extremo(b.nome, k * fim * X + z * Z, np.array([k * X, k * Y, Z]), k < 0, *((np.zeros(3), {c: tuple(v[:6]) for c, v in p.casos.items()}) if k > 0 else ())))


def _mesa(b: lt.Barra, z0: float, k: int) -> tuple[float, float, float, float]:
    """m: (face de fora, face de dentro, largura, espessura) da mesa do lado `k`, com as faces contadas para fora do meio do pilar de cima."""
    larg, t = lt._mesas(b.secao)[0 if k > 0 else 1]
    fora = b.secao.h / 2 + k * z0
    return fora, fora - t, larg, t


def _calcar(g: Ligacao, p: lt.Parametros, chapa: str, peca: str, contorno: np.ndarray, t: float) -> None:
    """O calço entre a chapa da emenda e a peça que ficou mais para trás; até meio milímetro não há calço."""
    if t > CALCO_MINIMO:
        g.calcos.append(lm.Calco(Peca(f"Calço, {chapa[:1].lower()}{chapa[1:]}", [contorno], t, p.aco_chapa), (chapa, peca)))


def _com_talas(p: lt.Parametros, g: Ligacao, q: Emenda) -> None:
    if not p.furos_mesa.posicoes:
        raise LigacaoInvalida("a emenda do pilar não tem parafusos nas mesas")
    if q.divisoria:
        com_chapa_no_meio().conferir_divisoria(p, q)
    ponta = q.divisoria / 2000 if q.divisoria else FRESTA / 2 if q.encostadas else p.folga / 2000
    if not q.encostadas and p.folga < 1:
        raise LigacaoInvalida("a folga entre as pontas tem de ser de pelo menos 1 mm; se elas se encostam, marque «Pontas encostadas»")
    comeco = 0.0 if q.encostadas and not q.divisoria else ponta                 # as posições dos furos contam daqui
    ate = lambda f: comeco + (max(x for x, _ in f.posicoes) + acima(1.75 * f.d)) / 1000
    lados = ((1, p.viga, 0.0), (-1, p.pilar, desvio(p)))
    na_alma = q.alma and p.furos.posicoes
    _dois_pilares(p, g, ponta, max(ate(p.furos_mesa), ate(p.furos) if na_alma else 0.0))
    alma = max(b.secao.tw / 2 + lt._ate_a_parte_reta(b.secao) for _, b, _ in lados)
    comp = ate(p.furos_mesa)
    for k, nome in zip((1, -1), MESAS):
        lado = nome.removeprefix("mesa ")
        medidas = [_mesa(b, z0, k) for _, b, z0 in lados]
        larg = min(m[2] for m in medidas)
        fora, dentro = max(m[0] for m in medidas), min(m[1] for m in medidas)
        if min(m[0] for m in medidas) - max(m[1] for m in medidas) < 0 and q.mesas == DUPLAS:
            raise LigacaoInvalida(f"as mesas da {lado} não ficam uma na frente da outra: com talas dos dois lados, use pilares da mesma família ou as chapas de topo")
        chapas = []                                         # (nome, z do plano médio, y de um lado, y do outro, espessura, por fora?)
        if q.mesas != DENTRO:
            t = p.t_tala / 1000
            chapas.append((f"Tala de fora, {lado}", fora + t / 2, -larg / 2, larg / 2, t, True))
        if q.mesas != FORA:
            t = q.t_dentro / 1000
            if larg / 2 - alma < 0.025:
                raise LigacaoInvalida("não cabem talas por dentro das mesas: elas são estreitas demais")
            chapas += [(f"Tala de dentro, {lado}, {onde}", dentro - t / 2, *y, t, False) for onde, y in (("esq.", (alma, larg / 2)), ("dir.", (-larg / 2, -alma)))]
        for tala, z, y0, y1, t, por_fora in chapas:
            g.pecas.append(Peca(tala, [lt._faixa(np.array([-comp, y0, k * z]), np.array([comp, y0, k * z]), (y1 - y0) * Y)], t, p.aco_chapa))
            for (sentido, b, _), m in zip(lados, medidas):
                peca, falta = f"{b.nome} {nome}", fora - m[0] if por_fora else m[1] - dentro
                g.contatos.append((tala, peca))
                meio = m[0] + falta / 2 if por_fora else m[1] - falta / 2
                _calcar(g, p, tala, peca, lt._faixa(np.array([sentido * ponta, y0, k * meio]), np.array([sentido * comp, y0, k * meio]), (y1 - y0) * Y), falta)
        for sentido, b, _ in lados:
            for y_k, onde in ((1, "esq."), (-1, "dir.")):
                pecas = [f"Tala de fora, {lado}"] * (q.mesas != DENTRO) + [f"{b.nome} {nome}"] + [f"Tala de dentro, {lado}, {onde}"] * (q.mesas != FORA)
                f = replace(p.furos_mesa, posicoes=[(x, y) for x, y in p.furos_mesa.posicoes if y * y_k > 0 or y == 0 and y_k > 0])
                lt._parafusos(f, g, sentido * comeco * X + k * dentro * Z, sentido * X, Y, -k * Z, tuple(pecas), "M")
    if q.divisoria:
        com_chapa_no_meio().por_a_divisoria(p, g, q, lados)
        return
    if na_alma:
        _talas_da_alma(p, g, lados, ponta, comeco, ate(p.furos))
    if q.encostadas:
        _encostar(p, g, lados)


def _talas_da_alma(p: lt.Parametros, g: Ligacao, lados, ponta: float, comeco: float, comp: float) -> None:
    t, h, alma = p.t_chapa / 1000, p.altura_chapa / 1000, max(b.secao.tw for _, b, _ in lados)
    for _, b, z0 in lados:
        baixo, cima = lt._reta(b.secao)
        if z0 + cima < h / 2 - 1e-9 or z0 + baixo > -h / 2 + 1e-9:
            raise LigacaoInvalida(f"a tala da alma, de {p.altura_chapa:.0f} mm, não cabe na parte reta da alma do «{b.nome}»")
    nomes = [(k, f"Tala da alma, {onde}") for k, onde in ((-1, "dir."), (1, "esq."))]
    for k, tala in nomes:
        faixa = lambda x0, x1, y: lt._faixa(np.array([x0, y, -h / 2]), np.array([x1, y, -h / 2]), h * Z)
        g.pecas.append(Peca(tala, [faixa(-comp, comp, k * (alma + t) / 2)], t, p.aco_chapa))
        for sentido, b, _ in lados:
            falta = (alma - b.secao.tw) / 2
            g.contatos.append((tala, f"{b.nome} alma"))
            _calcar(g, p, tala, f"{b.nome} alma", faixa(sentido * ponta, sentido * comp, k * (alma - falta) / 2), falta)
    for sentido, b, _ in lados:
        lt._parafusos(p.furos, g, sentido * comeco * X, sentido * X, Z, Y, (nomes[0][1], f"{b.nome} alma", nomes[1][1]), "A")


def _encostar(p: lt.Parametros, g: Ligacao, lados) -> None:
    """Onde uma ponta assenta na outra: em cada mesa e na alma, na parte da espessura que é comum às duas."""
    (_, a, za), (_, b, zb) = lados
    para = lambda y0, z0, y1, z1: (np.array([0.0, y0, z0]), np.array([0.0, y1, z1]))
    dentro = []
    for k, nome in zip((1, -1), MESAS):
        (fa, ia, la, ta), (fb, ib, lb, tb) = _mesa(a, za, k), _mesa(b, zb, k)
        comum = min(fa, fb) - max(ia, ib)
        dentro.append(min(ia, ib) if comum <= 0 else max(ia, ib))
        if comum < min(ta, tb) / 2:
            raise LigacaoInvalida(f"as pontas não se encostam na {nome}: as mesas dos dois pilares ficam desencontradas. Use as chapas de topo ou deixe folga entre as pontas")
        z, larg = k * (max(ia, ib) + comum / 2), min(la, lb) / 2
        g.encostos.append(lm.Encosto(f"Contato, {nome}", f"{a.nome} {nome}", f"{b.nome} {nome}", *para(-larg, z, larg, z), comum, X))
    g.encostos.append(lm.Encosto("Contato, alma", f"{a.nome} alma", f"{b.nome} alma", *para(0.0, -dentro[1], 0.0, dentro[0]), min(a.secao.tw, b.secao.tw), X))


def com_chapas(p: lt.Parametros, g: Ligacao, q: Emenda) -> None:
    t, lx, ly, pe = p.t_chapa / 1000, p.placa_x / 1000, p.placa_y / 1000, p.solda_mesa * math.sqrt(2) / 1000
    if not p.furos.posicoes:
        raise LigacaoInvalida("as chapas de topo não têm parafusos")
    _dois_pilares(p, g, t, 0.0)
    meio = (max(b.secao.h / 2 + z for b, z in ((p.viga, 0.0), (p.pilar, desvio(p)))) - max(b.secao.h / 2 - z for b, z in ((p.viga, 0.0), (p.pilar, desvio(p))))) / 2
    for b, z0, k, nome in ((p.viga, 0.0, 1, CHAPA_DE_CIMA), (p.pilar, desvio(p), -1, CHAPA_DE_BAIXO)):
        if abs(z0 - meio) + b.secao.h / 2 + pe > lx / 2 + 1e-9 or max(m[0] for m in lt._mesas(b.secao)) > ly + 1e-9:
            raise LigacaoInvalida(f"a chapa de topo é menor que o «{b.nome}» com a solda")
        g.pecas.append(Peca(nome, [lt._faixa(np.array([k * t / 2, -ly / 2, meio - lx / 2]), np.array([k * t / 2, ly / 2, meio - lx / 2]), lx * Z)], t, p.aco_chapa))
        prefixo = "Em cima: " if k > 0 else "Embaixo: "
        g.soldas += ([replace(s, nome=prefixo + s.nome) for s in ut.soldas(p, b, k * t * X + z0 * Z, nome)] if do_tubo().e_tubo(b) else
                     lt.soldas_de_topo(p, b, k * t * X + z0 * Z, nome, prefixo, mesas=MESAS))
    g.contatos.append((CHAPA_DE_CIMA, CHAPA_DE_BAIXO))
    lt._parafusos(p.furos, g, meio * Z, Y, Z, -X, (CHAPA_DE_CIMA, CHAPA_DE_BAIXO))


# ------------------------------------------------------------------------------------------------ cantoneira
def montar_cantoneira(p: lt.Parametros, g: Ligacao) -> None:
    """A barra de um lado, com a força no centro de gravidade, e do outro lado a mesma barra, presa. A quina fica embaixo, no lado −Y."""
    q, b, s = _do(p), p.viga, p.viga.secao
    if s.forma != "L":
        raise LigacaoInvalida(f"a barra «{b.nome}» tem de ser uma cantoneira")
    if q.barra == com_chapa_no_meio().L_MEIO:
        com_chapa_no_meio().montar_duas(p, g, q)
        return
    if not p.furos.posicoes or not p.furos_mesa.posicoes:
        raise LigacaoInvalida("a emenda da cantoneira tem de ter parafusos nas duas abas: a força corre nas duas")
    la, t, passa = f"{b.nome}{lt.OUTRO}", s.tw, q.barra == TRASPASSE
    fim = max(x for f in (p.furos, p.furos_mesa) for x, _ in f.posicoes) / 1000
    borda = acima(1.75 * max(p.furos.d, p.furos_mesa.d)) / 1000
    meia, livre = p.folga / 2000, max(3.0 * s.h, 0.20)
    if not passa and p.folga < 1:
        raise LigacaoInvalida("deixe pelo menos 1 mm entre as pontas da cantoneira")
    alcance = fim + borda if passa else meia + fim + borda
    # as abas pelo plano médio, da quina para fora; `d` leva a peça para dentro (+) ou para fora (−) do canto da barra
    quina = np.array([0.0, t / 2 - s.xg, t / 2 - s.yg])

    def canto(nome: str, barra: str, x0: float, x1: float, d: float, esp: float, hz: float, by: float, aco, grupo: str) -> tuple[str, str]:
        o = quina + d * (Y + Z)
        nomes = f"{nome} aba da altura", f"{nome} aba da largura"
        g.pecas += [Peca(n, [lt._faixa(o + x0 * X, o + x1 * X, v)], esp, aco, grupo, barra) for n, v in zip(nomes, (hz * Z, by * Y))]
        return nomes
    daqui = canto(b.nome, b.nome, 0.0 if passa else meia, alcance + livre, 0.0, t, s.h - t / 2, s.b - t / 2, b.aco, lm.PERFIL)
    d_la = t if passa else 0.0
    de_la = canto(la, la, -livre, alcance, d_la, t, s.h - t / 2, s.b - t / 2, b.aco, lm.PERFIL) if passa else canto(la, la, -(alcance + livre), -meia, 0.0, t, s.h - t / 2, s.b - t / 2, b.aco, lm.PERFIL)
    tc = p.t_chapa / 1000
    por_dentro = por_fora = None
    if passa:
        g.contatos += list(zip(daqui, de_la))
    else:
        if q.barra in (L_DENTRO, L_DUPLA):                  # as abas dela acabam na borda das da barra
            d = (t + tc) / 2
            por_dentro = canto(COBREJUNTA, COBREJUNTA, -alcance, alcance, d, tc, s.h - t / 2 - d, s.b - t / 2 - d, p.aco_chapa, lm.CHAPA)
        if q.barra == L_FORA:
            d = -(t + tc) / 2
            por_fora = canto(COBREJUNTA, COBREJUNTA, -alcance, alcance, d, tc, s.h - t / 2 - d, s.b - t / 2 - d, p.aco_chapa, lm.CHAPA)
        elif q.barra in (L_CHAPAS, L_DUPLA):
            por_fora = "Chapa na aba da altura", "Chapa na aba da largura"
            recua = ENTRE_ABAS / 1000 - t / 2               # do canto de fora da aba
            for nome, u, v, aba in ((por_fora[0], Y, Z, s.h), (por_fora[1], Z, Y, s.b)):
                o = quina - (t + tc) / 2 * u + recua * v
                g.pecas.append(Peca(nome, [lt._faixa(o - alcance * X, o + alcance * X, 5 * math.floor((1000 * aba - ENTRE_ABAS) / 5 + 1e-9) / 1000 * v)], tc, p.aco_chapa))
        for chapas in (por_dentro, por_fora):
            if chapas:
                g.contatos += [(c, a) for barra in (daqui, de_la) for c, a in zip(chapas, barra)]
    for i, (f, u, v, prefixo) in enumerate(((p.furos, Y, Z, "H"), (p.furos_mesa, Z, Y, "B"))):
        o = quina - t / 2 * v                               # as posições contam da quina de fora
        for sentido, barra in ((1, daqui),) if passa else ((1, daqui), (-1, de_la)):
            pecas = [barra[i], de_la[i]] if passa else [*([por_fora[i]] if por_fora else []), barra[i], *([por_dentro[i]] if por_dentro else [])]
            lt._parafusos(f, g, o + (0.0 if passa else sentido * meia) * X, sentido * X, v, u, tuple(pecas), prefixo)
    no_cg = d_la * (Y + Z)
    x1, x0 = alcance + livre, -livre if passa else -(alcance + livre)
    casos = {c: (float(v[0]), 0.0, 0.0, 0.0, 0.0, 0.0) for c, v in p.casos.items()}
    g.extremos += [lm.Extremo(b.nome, x1 * X, np.eye(3), False, np.zeros(3), casos), lm.Extremo(la, x0 * X + no_cg, np.diag([-1.0, -1.0, 1.0]), True)]
    g.mede_rigidez = False


# ------------------------------------------------------------------------------------------------ medidas usuais
def acima(v: float) -> float:
    return 5.0 * math.ceil(v / 5 - 1e-9)


def sugerir(tipo: str, viga: lt.Barra, pilar: lt.Barra | None, modelo: Emenda | None = None, d_max: float = 22.2) -> lt.Parametros:
    """Do `modelo` valem as escolhas. As medidas são as usuais; quem decide é o cálculo."""
    p = lt.Parametros(tipo=tipo, viga=viga, pilar=pilar if tipo == lt.EMENDA_PILAR else None, emenda=replace(modelo or Emenda()))
    if tipo == lt.EMENDA_L:
        return _sugerir_cantoneira(p, d_max)
    if p.emenda.como != TALAS or do_tubo().e_tubo(viga):
        p.emenda.divisoria = 0.0
    if do_tubo().e_tubo(viga) and do_tubo().e_tubo(pilar):
        return do_tubo().sugerir(p, d_max)
    return (_sugerir_talas if p.emenda.como == TALAS else _sugerir_chapas)(p, d_max)


def _bitola(larg: float, alma: float, d_max: float, h: float, dentro: bool) -> tuple[float, float]:
    """(diâmetro, meia distância entre colunas) em mm: o maior que cabe na mesa de `larg`, livre da alma até `alma`; `dentro`: também numa tala entre a alma e a borda."""
    for d in (22.2, 19.05, 15.9, 12.7):
        borda = lig.borda_minima(d)
        de, ate = alma + max(0.9 * d + 4, borda if dentro else 0.0), larg / 2 - borda
        if d <= min(d_max, 15.9 if h < 230 else 19.05 if h < 450 else 22.2) and de <= ate:
            break
    y = min(max(2.5 * round(0.55 * larg / 5), 2.5 * math.ceil(de / 2.5)), max(2.5 * math.floor(ate / 2.5), 0.0))
    return d, y


def _sugerir_talas(p: lt.Parametros, d_max: float) -> lt.Parametros:
    q, secoes = p.emenda, (p.viga.secao, p.pilar.secao)
    larg = 1000 * min(m[0] for s in secoes for m in lt._mesas(s))
    tf = 1000 * max(m[1] for m in lt._mesas(p.viga.secao))
    alma = 1000 * max(s.tw / 2 + lt._ate_a_parte_reta(s) for s in secoes)
    h = 1000 * min(s.h for s in secoes)
    d, y = _bitola(larg, alma, d_max, h, q.mesas != FORA)
    borda, entre = acima(1.75 * d), acima(3 * d)
    p.folga = 0.0 if q.encostadas else 10.0
    p.t_tala, q.t_dentro = lt._chapa(max(tf if q.mesas == FORA else 0.6 * tf, 8.0)), lt._chapa(max(0.6 * tf if q.mesas == DUPLAS else 1.2 * tf, 8.0))
    p.furos_mesa = lt.Furacao(d, posicoes=[(borda + i * entre, k * y) for i in range(2 if q.encostadas else 3) for k in (-1, 1)])
    # a alma: a parte reta comum aos dois
    z0 = 1000 * desvio(p)
    (a0, a1), (b0, b1) = ([1000 * z for z in lt._reta(s)] for s in secoes)
    reta = 2 * min(a1, -a0, b1 + z0, -b0 - z0)
    if q.divisoria:
        com_chapa_no_meio().sugerir_divisoria(p)
        return p
    if q.mesas != FORA:                                     # as porcas da alma também ficam livres da tala de dentro
        perto = min(1000 * (s.h / 2 - max(m[1] for m in lt._mesas(s))) - abs(z) for s, z in zip(secoes, (0.0, z0))) - q.t_dentro - 0.9 * d - 3
        reta = min(reta, 2 * (perto + borda))
    n = max(1, min(4, int((reta - 2 * borda) // entre) + 1))
    p.altura_chapa, p.t_chapa = (n - 1) * entre + 2 * borda, lt._chapa(max(600 * p.viga.secao.tw, 6.3))
    p.furos = lt.Furacao(d, posicoes=[(borda, entre * (k - (n - 1) / 2)) for k in range(n)])
    return p


def _sugerir_chapas(p: lt.Parametros, d_max: float) -> lt.Parametros:
    secoes = p.viga.secao, p.pilar.secao
    z0 = desvio(p)
    cima, baixo = max(secoes[0].h / 2, secoes[1].h / 2 + z0), max(secoes[0].h / 2, secoes[1].h / 2 - z0)
    H, larg = 1000 * (cima + baixo), 1000 * max(m[0] for s in secoes for m in lt._mesas(s))
    alma = 1000 * max(s.tw / 2 + lt._ate_a_parte_reta(s) for s in secoes)
    d, y = _bitola(larg, alma, d_max, 1000 * min(s.h for s in secoes), False)
    borda = acima(1.75 * d)
    p.solda_mesa, p.solda_alma = max(lt._perna_da_mesa(s) for s in secoes) / math.sqrt(2), max(5.0, round(700 * max(s.tw for s in secoes))) / math.sqrt(2)
    p.t_chapa = max(lt._chapa(0.8 * d), 16.0)
    fila = acima(H / 2 + math.sqrt(2) * p.solda_mesa + 0.9 * d + 2)
    p.placa_x, p.placa_y = 2 * (fila + borda), acima(larg)
    p.furos = lt.Furacao(d, posicoes=[(k * y, z) for z in (-fila, fila) for k in (-1, 1)])
    return p


def _sugerir_cantoneira(p: lt.Parametros, d_max: float) -> lt.Parametros:
    q, s = p.emenda, p.viga.secao
    if s.forma != "L":
        raise LigacaoInvalida(f"a barra «{p.viga.nome}» tem de ser uma cantoneira")
    if q.barra == com_chapa_no_meio().L_MEIO:
        return com_chapa_no_meio().sugerir_duas(p, d_max)
    aba, t = 1000 * min(s.h, s.b), 1000 * s.tw
    p.t_chapa = lt._chapa(t if q.barra != L_DUPLA else 0.6 * t)
    dentro = {L_DENTRO: p.t_chapa, L_DUPLA: p.t_chapa, TRASPASSE: t}.get(q.barra, 0.0)
    util = ENTRE_ABAS + 5 * math.floor((aba - ENTRE_ABAS) / 5 + 1e-9) if q.barra in (L_CHAPAS, L_DUPLA) else aba        # onde acaba a chapa da aba
    for d in (22.2, 19.05, 15.9, 12.7):
        linha = 5 * round(max(0.55 * aba, t + dentro + 0.866 * d + 2) / 5 + 0.2)
        if (d == 12.7 or d <= min(d_max, aba / 4 + 0.1)) and linha + lig.borda_minima(d) <= util:
            break
    else:
        raise LigacaoInvalida(f"a aba da {s.nome} é pequena demais para parafuso: emende-a com solda")
    borda, entre = acima(1.75 * d), acima(3.5 * d)        # entre os de uma aba tem de caber a cabeça do da outra
    xs = [borda + i * entre for i in range(2)]
    p.folga = 0.0 if q.barra == TRASPASSE else 5.0
    p.furos = lt.Furacao(d, posicoes=[(x, float(linha)) for x in xs])
    p.furos_mesa = lt.Furacao(d, posicoes=[(x + 0.5 * entre, float(linha)) for x in xs])                # desencontrados, para as chaves entrarem nas duas abas
    return p
