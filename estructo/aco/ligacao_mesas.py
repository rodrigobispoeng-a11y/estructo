"""MET.14i: ligação rígida com chapas de mesa e chapa simples na alma, a tampa do pilar com a chapa de cima por cima dela e a chapa de reforço da alma do
pilar. Sem Qt. Os eixos são os de `ligacao_tipos`; as posições dos furos e o comprimento das chapas contam da face do pilar (D-3352, D-3353)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import X, Y, Z

PARAFUSADAS, SOLDADAS, DIRETAS = "parafusadas", "soldadas", "diretas"
COMO = {PARAFUSADAS: "Chapas parafusadas nas mesas da viga", SOLDADAS: "Chapas soldadas nas mesas da viga", DIRETAS: "Mesas da viga soldadas no pilar"}
CHAPA_DE = {1: "Chapa de mesa superior", -1: "Chapa de mesa inferior"}
TAMPA, NERVURA, REFORCO = "Tampa do pilar", "Nervura da tampa", "Reforço do pilar"
COM_REFORCO = (lt.TOPO, lt.SOLDADA, lt.CHAPAS_DE_MESA)
ALEM_DA_MESA = 150.0                                        # mm, do reforço além das mesas da viga quando não há enrijecedores (AISC 341, E3.6e.3)
DEGRAU = 5.0                                                # mm, que sobram ao lado do pé do cordão


@dataclass
class Mesas:
    como: str = PARAFUSADAS
    largura_sup: float = 150.0                              # mm, das chapas de cima e de baixo
    largura_inf: float = 150.0
    comprimento: float = 250.0                              # da face do pilar ao fim da chapa soldada na viga
    solda: float = 6.0 / math.sqrt(2)                       # garganta do cordão entre a chapa e a mesa da viga
    tampa: float = 0.0                                      # espessura; 0 = o pilar segue. Com ela, a chapa de cima passa sobre a tampa e se parafusa nela
    balanco: float = 100.0                                  # da tampa além da mesa de trás do pilar
    nervura: float = 8.0                                    # espessura do triângulo embaixo do balanço; 0 = sem
    furos_tampa: lt.Furacao = field(default_factory=lt.Furacao)       # (x, y): x para dentro do pilar


def alturas(p: lt.Parametros) -> list[tuple[str, float]]:
    """m, o meio da chapa ou da mesa que chega ao pilar: a altura dos enrijecedores. Com a tampa, a de cima é ela."""
    if p.tipo == lt.ASSENTO:
        return lt.ligacao_assento().altura_do_enrijecedor(p)
    s = p.viga.na_face                                      # a mesa inclinada, onde o meio dela fura a face do pilar
    (_, ts), (_, ti) = lt._mesas(s)
    h, t = s.h / 2, p.t_tala / 1000
    if p.tipo != lt.CHAPAS_DE_MESA or p.mesas.como == DIRETAS:
        r = [("superior", h - ts / 2), ("inferior", -h + ti / 2)][:2 if ti else 1]          # o T só tem a de cima
    else:
        r = [("superior", h + t / 2), ("inferior", -h - t / 2)]
    return r[1:] if tem_tampa(p) else r


def tem_tampa(p: lt.Parametros) -> bool:
    return p.tipo == lt.CHAPAS_DE_MESA and p.mesas is not None and p.mesas.tampa > 0


def com_folga(p: lt.Parametros, folga: float) -> lt.Parametros:
    """`p` com outra folga entre a viga e o pilar: a chapa simples, as de mesa e os furos acompanham a ponta da viga."""
    dx, q = folga - p.folga, p.mesas
    anda = lambda f: replace(f, posicoes=[(x + dx, y) for x, y in f.posicoes])  # noqa: E731
    return replace(p, folga=folga, furos=anda(p.furos), furos_mesa=anda(p.furos_mesa), largura_chapa=p.largura_chapa + dx, mesas=replace(q, comprimento=q.comprimento + dx))


def folga_minima(p: lt.Parametros) -> float:
    """mm, para o cordão de dentro da chapa de mesa caber entre a viga e o pilar."""
    return 0.0 if p.mesas.como == DIRETAS else p.solda_mesa * math.sqrt(2) + 1


def fim_do_pilar(p: lt.Parametros) -> float:
    """m, a face de baixo da tampa, que fica rente ao topo da viga."""
    return p.viga.secao.h / 2 - p.mesas.tampa / 1000


# ------------------------------------------------------------------------------------------------ a ligação
def montar(p: lt.Parametros, g: Ligacao) -> None:
    q = p.mesas
    if q is None or q.como not in COMO:
        raise LigacaoInvalida("escolha como as mesas da viga se ligam ao pilar")
    if q.tampa > 0 and p.outra is not None:
        raise LigacaoInvalida("com a tampa no topo do pilar, a chapa de cima ocupa o lugar da viga do outro lado: tire uma das duas")
    face = lt._apoiar(p, g)
    lt._conferir_altura(p, "a chapa simples")
    pe = p.solda_mesa * math.sqrt(2)
    if p.folga < folga_minima(p) - 1e-6:
        raise LigacaoInvalida(f"a folga entre a viga e o pilar ({p.folga:.0f} mm) não deixa lugar para o cordão da chapa de mesa, de perna {pe:.0f} mm: aumente-a")
    lt._ponta_da_viga(p, g, face + (0.0 if q.como == DIRETAS else p.folga / 1000), face)
    lt._chapa_na_alma(p, g, face)
    if q.tampa > 0:
        _por_a_tampa(p, g, face)
    for k in (1, -1):
        if k > 0 and q.tampa > 0:
            continue
        if q.como == DIRETAS:
            mesa = "mesa superior" if k > 0 else "mesa inferior"
            g.soldas += [s for s in lt.soldas_de_topo(p, p.viga, face * X, lt._no_apoio(p), "") if s.nome.startswith(mesa)]
        else:
            _chapa_de_mesa(p, g, face, k)


def _largura(p: lt.Parametros, k: int) -> float:
    return (p.mesas.largura_sup if k > 0 else p.mesas.largura_inf) / 1000


def _chapa_de_mesa(p: lt.Parametros, g: Ligacao, face: float, k: int) -> None:
    """Da face do pilar por cima (ou por baixo) da mesa da viga, com filetes dos dois lados no pilar."""
    q, nome, larg, mesa = p.mesas, CHAPA_DE[k], _largura(p, k), f"{p.viga.nome} {'mesa superior' if k > 0 else 'mesa inferior'}"
    t, z0 = p.t_tala / 1000, k * (p.viga.secao.h / 2 + p.t_tala / 2000) * Z
    if q.como == PARAFUSADAS:
        if not p.furos_mesa.posicoes:
            raise LigacaoInvalida("as chapas de mesa não têm parafusos")
        comp = _alem_dos_furos(p.furos_mesa)
    else:
        comp = q.comprimento / 1000
    a = face * X + z0
    g.pecas.append(Peca(nome, [_retangulo(a, a + comp * X, larg)], t, p.aco_chapa))
    if q.como == PARAFUSADAS:                               # na solda sobreposta o programa de referência não conta o apoio de uma na outra (D-3352)
        g.contatos.append((mesa, nome))
    no_pilar = min(larg, lt._mesas(p.pilar.secao)[0][0]) / 2
    for lado, txt in ((k, "por fora"), (-k, "por dentro")):
        g.soldas.append(Solda(f"{nome}, no pilar, {txt}", nome, lt._no_apoio(p), a - no_pilar * Y, a + no_pilar * Y, lado * Z, p.solda_mesa, p.fw))
    if q.como == PARAFUSADAS:
        lt._parafusos(p.furos_mesa, g, face * X, X, Y, -k * Z, (nome, mesa), "M")
    else:
        _soldar_na_viga(p, g, k, face + p.folga / 1000, face + comp)


def _soldar_na_viga(p: lt.Parametros, g: Ligacao, k: int, x0: float, x1: float) -> None:
    """A chapa estreita leva filetes nas bordas dela, dos lados e na ponta; a mais larga que a mesa, nas bordas da mesa."""
    nome, larg, (bm, tm) = CHAPA_DE[k], _largura(p, k), lt._mesas(p.viga.secao)[0 if k > 0 else 1]
    mesa, sobra = f"{p.viga.nome} {'mesa superior' if k > 0 else 'mesa inferior'}", (p.mesas.solda * math.sqrt(2) + 1) / 1000
    if abs(larg - bm) / 2 < sobra - 1e-9:
        raise LigacaoInvalida(f"«{nome}» tem quase a largura da mesa da viga ({1000 * bm:.0f} mm) e não deixa lugar para o cordão: faça-a ao menos "
                              f"{math.ceil(2000 * sobra)} mm mais estreita ou mais larga")
    if x1 < x0 + 0.040:
        raise LigacaoInvalida(f"«{nome}» é curta demais para se soldar na mesa da viga: aumente o comprimento dela")
    z0, zm = k * (p.viga.secao.h / 2 + p.t_tala / 2000) * Z, k * (p.viga.secao.h / 2 - tm / 2) * Z
    estreita = larg < bm
    de, na, y, z = (nome, mesa, larg / 2, z0) if estreita else (mesa, nome, bm / 2, zm)
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        g.soldas.append(Solda(f"{nome}, na viga, {txt}", de, na, x0 * X + lado * y * Y + z, x1 * X + lado * y * Y + z, lado * Y, p.mesas.solda, p.fw))
    if estreita:
        g.soldas.append(Solda(f"{nome}, na viga, na ponta", nome, mesa, x1 * X - y * Y + z0, x1 * X + y * Y + z0, X, p.mesas.solda, p.fw))


def _por_a_tampa(p: lt.Parametros, g: Ligacao, face: float) -> None:
    """A tampa soldada em volta do topo do pilar, com o balanço e a nervura dele, e a chapa de cima, soldada na viga e parafusada na tampa."""
    q, s = p.mesas, p.pilar.secao
    t, fora, z = q.tampa / 1000, q.balanco / 1000, fim_do_pilar(p)
    b = max(x for x, _ in lt._mesas(s))
    meio = (z + t / 2) * Z
    if not q.furos_tampa.posicoes:
        raise LigacaoInvalida("a chapa de cima não tem parafusos na tampa do pilar")
    if (p.chapa_z + p.altura_chapa / 2) / 1000 + p.solda_alma * math.sqrt(2) / 1000 > z:
        raise LigacaoInvalida("a chapa simples bate na tampa do pilar: diminua a altura dela ou a espessura da tampa")
    g.pecas.append(Peca(TAMPA, [_retangulo((-s.h / 2 - fora) * X + meio, s.h / 2 * X + meio, b)], t, p.aco_chapa))
    # a tampa para rente à face em que a viga encosta: ali não há cordão por fora; nem atrás, quando não sobra tampa para ele
    sem = [lt.MESAS_DO_PILAR[0]] + [lt.MESAS_DO_PILAR[1]] * (q.balanco < p.solda_mesa * math.sqrt(2) + 1)
    g.soldas += [x for x in lt.soldas_de_topo(p, p.pilar, z * Z, TAMPA, "Tampa, ", X, lt.MESAS_DO_PILAR) if x.nome not in {f"Tampa, {m}, por fora" for m in sem}]
    if q.nervura > 0 and q.balanco < 50:
        raise LigacaoInvalida("o balanço da tampa é curto demais para a nervura: tire-a ou aumente o balanço para 50 mm ou mais")
    if q.nervura > 0:
        a, bico = -s.h / 2 * X + z * Z, 0.015
        g.pecas.append(Peca(NERVURA, [np.array([a, a - fora * X, a - fora * X - bico * Z, a - bico * X - fora * Z, a - fora * Z])], q.nervura / 1000, p.aco_chapa))
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            g.soldas += [Solda(f"{NERVURA}, na tampa, {txt}", NERVURA, TAMPA, a, a - fora * X, lado * Y, p.solda_alma, p.fw),
                         Solda(f"{NERVURA}, no pilar, {txt}", NERVURA, f"{p.pilar.nome} {lt.MESAS_DO_PILAR[1]}", a - fora * Z, a, lado * Y, p.solda_alma, p.fw)]
    nome, x1 = CHAPA_DE[1], face + q.comprimento / 1000
    x0 = face - _alem_dos_furos(q.furos_tampa)
    z0 = (p.viga.secao.h / 2 + p.t_tala / 2000) * Z
    g.pecas.append(Peca(nome, [_retangulo(x0 * X + z0, x1 * X + z0, _largura(p, 1))], p.t_tala / 1000, p.aco_chapa))
    g.contatos.append((TAMPA, nome))
    _soldar_na_viga(p, g, 1, face + (0.0 if q.como == DIRETAS else p.folga / 1000), x1)
    lt._parafusos(q.furos_tampa, g, face * X, -X, Y, -Z, (nome, TAMPA), "T")


def _alem_dos_furos(f: lt.Furacao) -> float:
    """m, até onde vai a chapa: 1,75·d além da última fila, de 5 em 5 mm."""
    return (max(x for x, _ in f.posicoes) + 5 * math.ceil(1.75 * f.d / 5 - 1e-9)) / 1000


def _retangulo(a: np.ndarray, b: np.ndarray, largura: float) -> np.ndarray:
    return lt._faixa(a - largura / 2 * Y, b - largura / 2 * Y, largura * Y)


# ------------------------------------------------------------------------------------------------ o reforço da alma do pilar
def reforcar(p: lt.Parametros, g: Ligacao) -> None:
    """Chapas deitadas na alma do pilar, na parte reta dela, soldadas em todo o contorno: uma em cada intervalo entre enrijecedores ou, sem eles, uma só que
    passa das mesas da viga."""
    if p.tipo not in COM_REFORCO or p.apoio != lt.MESA:
        raise LigacaoInvalida("a chapa de reforço da alma só se põe quando a viga chega à mesa do pilar")
    if p.reforco_pilar_lados not in (1, 2):
        raise LigacaoInvalida("o reforço da alma vai de um lado ou dos dois")
    alma, s = f"{p.pilar.nome} alma", p.pilar.secao
    if any(e.barra == p.pilar.nome for e in p.livres) or any(c.peca == alma for c in p.cortes):
        raise LigacaoInvalida("a alma do pilar com chapa de reforço não recebe cortes nem enrijecedores livres")
    pe = p.solda_alma * math.sqrt(2) / 1000
    baixo, cima = lt._reta(s)
    x0, x1 = baixo + pe, cima - pe
    k = 0
    for z0, z1 in _intervalos(p, g, pe):
        if z1 - z0 < 0.060:
            continue
        k += 1
        for lado, txt in ((1, "direito"), (-1, "esquerdo"))[:p.reforco_pilar_lados]:
            nome = f"{REFORCO} {txt}" + (f" {k}" if k > 1 else "")
            y = lado * (s.tw + p.reforco_pilar / 1000) / 2 * Y
            c = [x * X + z * Z + y for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
            g.pecas.append(Peca(nome, [np.array(c)], p.reforco_pilar / 1000, p.aco_chapa))
            g.contatos.append((alma, nome))
            for a, b, onde, v in zip(c, c[1:] + c[:1], ("embaixo", "junto da mesa ligada", "em cima", "junto da mesa de trás"), (-Z, X, Z, -X)):
                g.soldas.append(Solda(f"{nome}, {onde}", nome, alma, a, b, v, p.solda_alma, p.fw))
    if not k:
        raise LigacaoInvalida("não há lugar para a chapa de reforço entre os enrijecedores do pilar")


def _intervalos(p: lt.Parametros, g: Ligacao, pe: float) -> list[tuple[float, float]]:
    """m, (de baixo, de cima) de cada chapa de reforço, com lugar para o cordão dela e o do enrijecedor."""
    presos = sorted({(round(float(q.poligonos[0][0][2]), 6), q.t) for q in g.pecas if q.nome.startswith("Enrijecedor ") or q.nome == TAMPA})
    mesas = [z for _, z in alturas(p)]
    if p.outra is not None:
        o = replace(p.outra, tipo=p.tipo, pilar=p.pilar, apoio=p.apoio)
        mesas += [z + lt.altura_da_outra(p) for _, z in alturas(o)]
    ponta = min(float(q.poligonos[0][:, 2].min()) for q in g.pecas if q.barra == p.pilar.nome)
    topo = max(float(q.poligonos[0][:, 2].max()) for q in g.pecas if q.barra == p.pilar.nome)
    livre = lambda t: t / 2 + 2 * pe + DEGRAU / 1000  # noqa: E731
    limites = [(z - livre(t), z + livre(t)) for z, t in presos]
    fora = lt.ENTRE_ENRIJECEDORES / 1000
    if not presos or min(mesas) < presos[0][0] - fora:      # a mesa sem enrijecedor: a chapa passa dela
        limites.insert(0, (0.0, max(min(mesas) - ALEM_DA_MESA / 1000, ponta + 0.020)))
    if not presos or max(mesas) > presos[-1][0] + fora:
        limites.append((min(max(mesas) + ALEM_DA_MESA / 1000, topo - 0.020), 0.0))
    return [(a[1], b[0]) for a, b in zip(limites, limites[1:])]


# ------------------------------------------------------------------------------------------------ medidas de partida
def sugerir(viga: lt.Barra, pilar: lt.Barra, d_max: float = 22.2, como: str = PARAFUSADAS, tampa: bool = False) -> lt.Parametros:
    """Da emenda com talas saem os furos das mesas; da chapa simples, a alma. As chapas têm a força da mesa da viga por alvo, sem dispensar o cálculo."""
    raiz, c5 = math.sqrt(2), lambda v: 5.0 * math.ceil(v / 5 - 1e-9)
    p, talas = lt.sugerir(lt.CHAPA_SIMPLES, viga, pilar, d_max), lt.sugerir(lt.EMENDA_TALAS, viga, d_max=d_max)
    (b, tf), _ = ((1000 * x for x in m) for m in lt._mesas(viga.secao))
    bp, d = 1000 * lt._mesas(pilar.secao)[0][0], talas.furos_mesa.d
    p.tipo, q = lt.CHAPAS_DE_MESA, Mesas(como=como)
    p.t_tala = lt._chapa(tf)
    p.solda_mesa = max(5.0, float(round(0.7 * (tf if como == DIRETAS else p.t_tala)))) / raiz
    perna = float(max(3, min(8, math.floor(lig.perna_maxima_na_borda(min(p.t_tala, tf))))))
    q.solda = perna / raiz
    passo = 2 * (perna + 6)
    if como == PARAFUSADAS:
        nos_furos = 2 * (max(abs(y) for _, y in talas.furos_mesa.posicoes) + lig.borda_minima(d))        # mm, com a distância mínima à borda
        q.largura_sup = q.largura_inf = max(5.0 * math.floor(min(b, bp) / 5), float(math.ceil(nos_furos - 1e-9)))
    else:
        q.largura_sup, q.largura_inf = 5.0 * math.floor((b - passo) / 5), c5(b + passo)
    if tampa:
        q.largura_sup = 5.0 * math.floor((min(b, bp) - passo) / 5)
    folga = 10.0 if como == DIRETAS else max(10.0, c5(p.solda_mesa * raiz + 1))
    p.furos.posicoes, p.largura_chapa = [(x + folga - 10, z) for x, z in p.furos.posicoes], p.largura_chapa + folga - 10
    p.folga = folga
    borda, entre = c5(1.75 * d), c5(3 * d)
    ys = sorted({y for _, y in talas.furos_mesa.posicoes})
    p.furos_mesa = lt.Furacao(d, posicoes=[(folga + borda + k * entre, y) for k in range(3) for y in ys])
    # os cordões da chapa na viga, com metade da resistência extra do cordão de topo a favor da segurança: 0,6·fw·garganta/1,35 por milímetro
    forca, por_mm = b * tf * viga.aco.fy / 1.1, 0.6 * p.fw * q.solda / 1.35
    p.enrijecedores = lt._chapa(0.8 * tf)
    if tampa:
        _sugerir_a_tampa(p, q, d, borda, entre, b, passo)
    ponta = q.largura_sup if q.largura_sup < b and como != SOLDADAS else 0.0              # a chapa mais larga que a mesa não tem cordão na ponta
    q.comprimento = folga + 10.0 * math.ceil(max(b, (forca / por_mm - ponta) / 2 if como != PARAFUSADAS or tampa else 0) / 10)
    p.mesas = q
    return p


def _sugerir_a_tampa(p: lt.Parametros, q: Mesas, d: float, borda: float, entre: float, b: float, passo: float) -> None:
    s = p.pilar.secao
    q.tampa, q.balanco = lt._chapa(max(1000 * s.tf, p.t_tala)), 100.0
    q.nervura = lt._chapa(max(6.3, 1000 * s.tw))
    # os cordões do pilar na tampa pedem a perna mínima dela, e a chapa simples acaba antes: perde filas e, se não basta, a tampa afina
    p.solda_mesa = max(p.solda_mesa, lig.perna_minima(min(q.tampa, 1000 * s.tf)) / math.sqrt(2))
    p.solda_alma = max(p.solda_alma, lig.perna_minima(min(q.tampa, 1000 * s.tw)) / math.sqrt(2))
    cabe = lambda t: p.chapa_z + p.altura_chapa / 2 <= 500 * p.viga.secao.h - t - p.solda_alma * math.sqrt(2)  # noqa: E731
    while not cabe(q.tampa) and len(p.furos.posicoes) > 1:
        zs = sorted(z for _, z in p.furos.posicoes)
        passo_z = zs[1] - zs[0]
        p.furos.posicoes = [(p.furos.posicoes[0][0], z + passo_z / 2) for z in zs[:-1]]
        p.altura_chapa -= passo_z
    if not cabe(q.tampa):
        q.tampa = max((t for t in lt.CHAPAS_COMERCIAIS if t >= p.t_tala - 0.05 and cabe(t)), default=q.tampa)
    x = 5.0 * math.ceil((1000 * s.tf + 0.9 * d + 14) / 5)
    fim = 1000 * s.h - x
    xs = [x + k * entre for k in range(4) if x + k * entre <= fim + 1e-6]
    y = 5.0 * math.ceil((500 * s.tw + 1000 * s.raio + 0.9 * d + 4) / 5)
    y = max(y, 5.0 * round(0.275 * q.largura_sup / 5))
    precisa = 2 * (y + lig.borda_minima(d))
    if precisa > q.largura_sup:                             # mais estreita que a mesa da viga ou mais larga, com lugar para o cordão
        q.largura_sup = 10.0 * math.ceil(precisa / 10)
        if q.largura_sup > b - passo:
            q.largura_sup = max(q.largura_sup, 10.0 * math.ceil((b + passo) / 10))
    q.furos_tampa = lt.Furacao(d, posicoes=[(a, k * y) for a in xs for k in (-1, 1)])
