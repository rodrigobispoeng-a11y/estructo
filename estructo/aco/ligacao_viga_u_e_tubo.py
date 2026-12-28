"""MET.28m: a ponta da viga em perfil U ou em tubo na chapa de topo e na viga soldada de `ligacao_tipos`: paredes, cordões e furação usual (D-4370). Sem Qt.
Os eixos são os de lá: a viga chega pelo lado +X, com o meio da altura em Z = 0 e o meio da largura em Y = 0. Parâmetros em mm, geometria em m."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Ligacao, LigacaoInvalida, Peca, Solda
from estructo.aco.ligacao_tipos import X, Y, Z, Barra, Furacao, Parametros
from estructo.aco.secoes import SecaoAco

TIPOS_DA_VIGA = {"U": (lt.CHAPA_SIMPLES, lt.TOPO, lt.SOLDADA), "TR": (lt.TOPO, lt.SOLDADA), "TC": (lt.TOPO, lt.SOLDADA)}         # do que a calculadora sugere primeiro
DE_VIGA = {"U": "em perfil U", "TR": "em tubo retangular", "TC": "em tubo redondo"}
DIAMETROS = 22.2, 19.05, 15.9, 12.7


def _acima(x: float) -> float:
    return 5.0 * math.ceil(x / 5 - 1e-9)


def conferir(p: Parametros) -> None:
    """Recusa o que o perfil U e o tubo não aceitam, com o motivo."""
    if p.tipo == lt.EMENDA_PILAR:                           # `ligacao_emenda_tubo`
        return
    vigas = [v for v in (p.viga, p.outra and p.outra.viga) if v is not None and v.secao.forma in TIPOS_DA_VIGA]
    for v in vigas:
        servem = TIPOS_DA_VIGA[v.secao.forma]
        if p.tipo not in servem:
            nomes = [f"«{lt.TIPOS[t]}»" for t in servem]
            raise LigacaoInvalida(f"a viga {DE_VIGA[v.secao.forma]} só se liga com {', '.join(nomes[:-1])} ou {nomes[-1]}")
    # as duas U com as costas do mesmo lado têm a alma no mesmo plano, e os furos coincidem (D-4422)
    if p.outra is not None and p.tipo == lt.TOPO and p.apoio != lt.MESA and any(v.secao.forma == "U" for v in vigas) and not (p.outra_espelhada and [v.secao.forma for v in vigas] == ["U", "U"]):
        raise LigacaoInvalida("com vigas dos dois lados da alma, os furos centrados na alma do perfil U não coincidem com os da outra: use a chapa simples")
    if p.tipo == lt.SOLDADA and p.apoio == lt.MESA and any(v.secao.forma in lt.TUBOS and _passa_da_mesa(p, v.secao) for v in vigas):
        raise LigacaoInvalida("o tubo é mais largo que a mesa do pilar em que se solda: use um pilar de mesa mais larga")
    for q in (p, p.outra):
        if q is not None and q.viga is not None and q.viga.secao.forma in lt.TUBOS and p.apoio == lt.VIGA and (q.recorte_cima > 0 or q.recorte_baixo > 0):
            raise LigacaoInvalida("o tubo não se recorta: tire o recorte e mude o desnível para ele passar entre as mesas da viga de apoio")


def _passa_da_mesa(p: Parametros, s: SecaoAco) -> bool:
    return s.b > lt._mesas(p.pilar.secao)[0][0] + 1e-6


# --- as paredes ----------------------------------------------------------------------------------------------------------
def cantos(s: SecaoAco) -> list[tuple[float, float]]:
    """(y, z), m, das quinas do tubo no plano médio das paredes. O redondo vira faces iguais de mesma área que ele, com uma deitada em cima e outra embaixo."""
    if s.forma == "TR":
        y, z = (s.b - s.tw) / 2, (s.h - s.tw) / 2
        return [(-y, z), (y, z), (y, -z), (-y, -z)]
    n = lt.FACES_DO_TUBO
    raio = math.pi * (s.h - s.tw) / (2 * n * math.sin(math.pi / n))
    return [(raio * math.sin((2 * k - 1) * math.pi / n), raio * math.cos((2 * k - 1) * math.pi / n)) for k in range(n)]


def _paredes(s: SecaoAco) -> list[tuple[str, tuple[float, float], tuple[float, float]]]:
    q = cantos(s)
    nomes = ("mesa superior", "alma, dir.", "mesa inferior", "alma, esq.") if s.forma == "TR" else [f"face {k + 1}" for k in range(len(q))]
    return list(zip(nomes, q, q[1:] + q[:1]))


def tubo(b: Barra, x0: float, x1: float) -> list[Peca]:
    """O tubo de `x0` a `x1`, em paredes planas."""
    return [Peca(f"{b.nome} {nome}", [np.array([(x0, *q0), (x1, *q0), (x1, *q1), (x0, *q1)])], b.secao.tw, b.aco, lm.PERFIL, b.nome) for nome, q0, q1 in _paredes(b.secao)]


# --- os cordões ----------------------------------------------------------------------------------------------------------
def soldas(p: Parametros, b: Barra, ponta: np.ndarray, na: str) -> list[Solda]:
    return (_soldas_do_u if b.secao.forma == "U" else _soldas_do_tubo)(p, b, ponta, na)


def _soldas_do_tubo(p: Parametros, b: Barra, ponta: np.ndarray, na: str) -> list[Solda]:
    """Um filete por parede, só por fora: por dentro não há acesso."""
    r = []
    for nome, q0, q1 in _paredes(b.secao):
        a, c = (ponta + q[0] * Y + q[1] * Z for q in (q0, q1))
        fora = (a + c) / 2 - ponta
        lado = fora - (fora @ (c - a)) / ((c - a) @ (c - a)) * (c - a)
        r.append(Solda(f"{nome}, por fora", f"{b.nome} {nome}", na, a, c, lado / np.linalg.norm(lado), p.solda_alma if nome.startswith("alma") else p.solda_mesa, p.fw))
    return r


def _soldas_do_u(p: Parametros, b: Barra, ponta: np.ndarray, na: str) -> list[Solda]:
    """Por fora e por dentro das mesas, e dos dois lados da alma; nas costas ela é reta até as quinas. No recorte, como em `soldas_de_topo`."""
    s, r, (sem_cima, sem_baixo) = b.secao, [], lt._recortada(p)
    canto, eixo = lt._ate_a_parte_reta(s), ponta + lt.y_da_alma(s) * Y
    larga, meia = s.b - s.tw / 2, (s.h - s.tf) / 2
    faixas = {-1: [-meia, meia], 1: [-(s.h / 2 - s.tf - canto), s.h / 2 - s.tf - canto]}
    inf, sup = (z - float(ponta @ Z) for z in lt._altura_da_chapa(p))
    for lado in faixas:
        if sem_baixo:
            faixas[lado][0] = max(-s.h / 2 + p.recorte_baixo / 1000, inf)
        if sem_cima:
            faixas[lado][1] = min(s.h / 2 - p.recorte_cima / 1000, sup)
    for nome, k, tirada in (("mesa superior", 1, sem_cima), ("mesa inferior", -1, sem_baixo)):
        if tirada:
            continue
        c = eixo + k * meia * Z
        r += [Solda(f"{nome}, {onde}", f"{b.nome} {nome}", na, c + y0 * Y, c + larga * Y, q * k * Z, p.solda_mesa, p.fw)
              for onde, y0, q in (("por fora", 0.0, 1), ("por dentro", s.tw / 2 + canto, -1))]
    return r + [Solda(f"alma, {'nas costas' if lado < 0 else 'por dentro'}", f"{b.nome} alma", na, eixo + de * Z, eixo + ate * Z, lado * Y, p.solda_alma, p.fw)
                for lado, (de, ate) in faixas.items()]


# --- os parafusos --------------------------------------------------------------------------------------------------------
def conferir_furos(p: Parametros) -> None:
    """No tubo, o parafuso dentro dele não se aperta; no U, cada coluna se confere na mesa do pilar, porque os furos se centram na alma do U, e não na do pilar."""
    s, d = p.viga.secao, p.furos.d
    if s.forma in lt.TUBOS:
        dentro = (lambda y, z: math.hypot(y, z) < 500 * s.h) if s.forma == "TC" else (lambda y, z: abs(y) < 500 * s.b and abs(z) < 500 * s.h)  # noqa: E731
        if any(dentro(y, z) for y, z in p.furos.posicoes):
            raise LigacaoInvalida("há parafuso dentro do tubo, sem acesso para apertar: ponha as filas acima e abaixo dele ou as colunas dos lados")
        fora = (lambda y, z: math.hypot(y, z) - 500 * s.h) if s.forma == "TC" else (  # noqa: E731
            lambda y, z: math.hypot(max(0.0, abs(y) - 500 * s.b), max(0.0, abs(z) - 500 * s.h)))
        if (livre := min(fora(y, z) for y, z in p.furos.posicoes)) < (pede := _perna(p) + 0.866 * d) - 0.05:
            raise LigacaoInvalida(f"a porca cai em cima da solda do tubo: o centro do parafuso está a {livre:.0f} mm dele e pede {math.ceil(pede)} mm")
    elif s.forma == "U" and p.apoio == lt.MESA:
        c, w = 1000 * lt.y_da_alma(s), p.pilar.secao
        if any(abs(c + y) > 500 * lt._mesas(w)[0][0] - lig.borda_minima(d) + 0.5 or abs(c + y) < 1000 * (w.tw / 2 + w.raio) + 0.625 * d for y, _ in p.furos.posicoes):
            raise LigacaoInvalida("os parafusos, centrados na alma do U, caem fora da mesa do pilar ou em cima da alma dele: mude o gabarito ou use a chapa simples")


def _perna(p: Parametros) -> float:
    """mm, a maior perna dos filetes do tubo, que avança na chapa de topo."""
    return max(p.solda_mesa, p.solda_alma) * 2 ** 0.5


def _do_tubo(p: Parametros, d: float) -> float:
    """mm, da face do tubo ao centro do parafuso: a borda usual ou o que a porca pede para sair da solda."""
    return max(lig.borda_minima(d), 1.5 * d, _perna(p) + 0.9 * d + 1)


def _longe(p: Parametros) -> float:
    """mm, o maior espaço entre parafusos na peça ligada mais fina (NBR 8800, 6.3.10)."""
    w = p.pilar.secao
    return lig.espacamento_maximo(0.0, min(p.t_chapa, 1000 * (min(e for _, e in lt._mesas(w)) if p.apoio == lt.MESA else w.tw))).rd


def furar(p: Parametros, d_max: float) -> Parametros:
    """A chapa de topo e os furos de partida, com o maior parafuso usual que cabe. `p` já traz as soldas e os recortes."""
    s = p.viga.secao
    h, teto = 1000 * s.h, min(d_max, 15.9 if s.h < 0.23 else 19.05 if s.h < 0.45 else 22.2)
    for d in (d for d in DIAMETROS if d <= teto + 1e-6):
        for tentar in (_no_u,) if s.forma == "U" else (_acima_e_abaixo, _dos_lados):
            q = replace(p, furos=Furacao(d), t_chapa=lt._chapa(max(9.5, 0.5 * d, 1000 * s.tw) if p.apoio == lt.VIGA else 0.8 * d))
            if tentar(q, d, h) and len({z for _, z in q.furos.posicoes}) > 1:
                return q
    raise LigacaoInvalida(f"não cabem duas filas de parafusos na chapa de topo da viga {DE_VIGA[s.forma]}: mude o desnível ou os perfis" if p.apoio == lt.VIGA else
                          f"os parafusos da chapa de topo da viga {DE_VIGA[s.forma]} não cabem no pilar: {'troque o perfil' if p.apoio == lt.MESA and _passa_da_mesa(p, s) else 'solde a viga nele ou troque o perfil'}")


def ate_o_topo(p: Parametros, alto: float) -> Parametros:
    """No tubo, a fila de cima que não tem o pilar atrás dela não desce para entre as mesas, onde não há acesso: os furos vão para as colunas dos lados (D-3265),
    entre os enrijecedores do pilar, onde a porca cabe. `alto` é onde o pilar acaba, em mm do meio da viga."""
    s, baixo = p.viga.secao, lambda x: 5.0 * math.floor(x / 5 + 1e-6)
    enrijecedor = lt._meio_das_mesas(s)[0][0] - p.enrijecedores / 2
    for d in sorted((d for d in DIAMETROS if d <= p.furos.d + 1e-6), reverse=True):
        q, livre = replace(p, furos=Furacao(d), t_chapa=lt._chapa(0.8 * d)), baixo(enrijecedor - 0.9 * d) if p.enrijecedores else math.inf
        if _dos_lados(q, d, 1000 * s.h, -livre, min(livre, baixo(alto - lig.borda_minima(d)))) and len({z for _, z in q.furos.posicoes}) > 1:
            return q
    raise LigacaoInvalida(f"o pilar acaba {p.fim_do_pilar:.0f} mm acima do topo da viga {DE_VIGA[p.viga.secao.forma]}: a fila de cima dos parafusos fica sem ele atrás, "
                          "e as colunas dos lados do tubo não cabem no pilar: suba o pilar, solde a viga nele ou use um pilar mais largo")


def _borda(d: float) -> float:
    return 5.0 * round(1.75 * d / 5 + 0.49)


def _cabe_no_apoio(p: Parametros, gabarito: float, d: float) -> bool:
    """As colunas e a chapa, contadas do meio do apoio: na mesa do pilar, entre a concordância e a borda; na alma dele, entre as mesas."""
    centro, largura = lt.na_chapa(p.viga.secao)
    c, w = 1000 * abs(centro), p.pilar.secao
    if p.apoio == lt.MESA:
        return c + gabarito / 2 + lig.borda_minima(d) <= 500 * lt._mesas(w)[0][0] and gabarito / 2 - c >= 1000 * (w.tw / 2 + w.raio) + 0.9 * d + 4 - 0.01
    if p.apoio == lt.ALMA:
        try:
            lt._caber_entre_as_mesas(p, 2 * c / 1000 + largura + 2 * p.sobra_lat / 1000, "a chapa de topo")
        except LigacaoInvalida:
            return False
    return True


def _abrir_para(p: Parametros, gabarito: float, borda: float, largura: float) -> None:
    """A sobra dos lados que a coluna pede; 10 mm ou, na alma do apoio, nenhuma quando ela já cabe."""
    p.sobra_lat = max(10.0 if p.apoio == lt.MESA else 0.0, _acima(gabarito / 2 + borda - largura / 2))


def _fora_da_alma(p: Parametros, d: float) -> float:
    """mm, o menor gabarito que livra a alma do pilar atrás da mesa ligada."""
    return 2 * (1000 * (p.pilar.secao.tw / 2 + p.pilar.secao.raio) + 0.9 * d + 4 + 1000 * abs(lt.na_chapa(p.viga.secao)[0])) if p.apoio == lt.MESA else 0.0


def _filas(de: float, ate: float, d: float, maximo: float) -> list[float]:
    """Do fundo ao topo da faixa, com 3 d de espaço no mínimo e `maximo` no máximo."""
    vao, entre = ate - de, _acima(3 * d)
    if vao < 2.7 * d:
        return []
    n = max(1, min(int(vao // entre), math.ceil(vao / maximo - 1e-9)))
    passo = 5.0 * math.floor(vao / n / 5 + 1e-9) if vao >= entre else vao
    return [round((de + ate) / 2) + passo * (k - n / 2) for k in range(n + 1)]


def _no_u(p: Parametros, d: float, h: float) -> bool:
    """Uma coluna de cada lado da alma, entre as alturas das mesas, como na viga I."""
    s, (centro, largura) = p.viga.secao, lt.na_chapa(p.viga.secao)
    minimo = max(_fora_da_alma(p, d), 2 * (1000 * (s.tw / 2 + lt._ate_a_parte_reta(s)) + 0.9 * d + 4))
    gabarito = 10.0 * math.ceil(minimo / 10 - 1e-9)
    _abrir_para(p, gabarito, lig.borda_minima(d), 1000 * largura)
    if p.apoio == lt.VIGA:
        fundo, topo = -h / 2, h / 2
        de, ate = (1000 * z for z in lt._alma_do_apoio(p, abs(centro) + largura / 2 + p.sobra_lat / 1000))
        sobra = lambda recorte, livre: 5.0 * math.floor((min(-recorte, livre) if recorte else max(0.0, min(15.0, livre))) / 5 + 1e-9)  # noqa: E731
        p.sobra_sup, p.sobra_inf = sobra(p.recorte_cima, ate - topo), sobra(p.recorte_baixo, fundo - de)
        perna = lt._perna_da_mesa(s)
        if any(not recorte and q < perna for recorte, q in ((p.recorte_cima, p.sobra_sup), (p.recorte_baixo, p.sobra_inf))):
            return False                                    # a solda por fora da mesa não cabe na chapa
        de, ate = lt._filas_na_chapa(p, d)
    else:
        p.sobra_sup = p.sobra_inf = 15.0
        ate = 1000 * lt._reta(s)[1] - _borda(d)
        de = -ate
    p.furos.posicoes = [(y, z) for z in _filas(de, ate, d, min(150.0, _longe(p))) for y in (-gabarito / 2, gabarito / 2)]
    return _cabe_no_apoio(p, gabarito, d)


def _acima_e_abaixo(p: Parametros, d: float, h: float) -> bool:
    """Uma fila acima e outra abaixo do tubo, na mesma folga da macro do modelo."""
    b, minima, dentro, fora = 1000 * p.viga.secao.b, lig.borda_minima(d), _do_tubo(p, d), max(lig.borda_minima(d), 1.5 * d)
    sobra = _acima(dentro + fora)
    gabarito = 10.0 * math.ceil(max(min(b - 2 * minima, _longe(p) - 10), 3 * d, _fora_da_alma(p, d)) / 10 - 1e-9)
    p.sobra_sup = p.sobra_inf = sobra
    _abrir_para(p, gabarito, minima, b)
    z = float(math.floor(h / 2 + (sobra + dentro - fora) / 2))
    p.furos.posicoes = [(y, k * z) for k in (-1, 1) for y in (-gabarito / 2, gabarito / 2)]
    return _cabe_no_apoio(p, gabarito, d) and _cabe_na_altura(p)


def _dos_lados(p: Parametros, d: float, h: float, de: float = -math.inf, ate: float = math.inf) -> bool:
    """Uma coluna de cada lado do tubo, onde não há altura para as filas de cima e de baixo ou a mesa do pilar é estreita para elas.
    As filas ficam entre `de` e `ate`, em mm do meio da viga."""
    b = 1000 * p.viga.secao.b
    gabarito = 10.0 * math.ceil(max(b + 2 * _do_tubo(p, d), _fora_da_alma(p, d)) / 10 - 1e-9)
    p.sobra_sup = p.sobra_inf = _acima(max(p.solda_mesa * 2 ** 0.5 + 2, 1.5 * d + _borda(d) - h / 2))          # o tubo baixo pede chapa mais alta que ele
    _abrir_para(p, gabarito, lig.borda_minima(d), b)
    meia = h / 2 + p.sobra_sup - _borda(d)
    p.furos.posicoes = [(y, z) for z in _filas(max(-meia, de), min(meia, ate), d, min(150.0, _longe(p))) for y in (-gabarito / 2, gabarito / 2)]
    return _cabe_no_apoio(p, gabarito, d) and _cabe_na_altura(p)


def _cabe_na_altura(p: Parametros) -> bool:
    if p.apoio != lt.VIGA:
        return True
    (inf, sup), (baixo, cima) = lt._altura_da_chapa(p), lt._alma_do_apoio(p, (p.viga.secao.b + p.sobra_lat / 500) / 2)
    return inf >= baixo - 1e-6 and sup <= cima + 1e-6


def desnivel_que_livra(p: Parametros) -> None:
    """Na alma de outra viga, o tubo passa inteiro entre as mesas dela ou não se liga: diz de quanto descer ou subir."""
    a, m, ha = p.pilar.secao, 1000 * lt._meio_do_apoio(p), 500 * p.pilar.secao.h
    (_, ts), (_, ti) = lt._mesas(a)
    livra = max(lt.FOLGA_DO_RECORTE, 1000 * a.raio + _acima(lt._perna_da_mesa(p.viga.secao) + 2))
    h, sobe = 1000 * p.viga.secao.h, 500 * p.viga.secao.h
    acima, abaixo = sobe - (m + ha - 1000 * ts - livra), m - ha + 1000 * ti + livra + sobe
    de, ate = math.ceil(p.desnivel + acima - 1e-6), math.floor(p.desnivel - abaixo + 1e-6)
    if de > ate:
        raise LigacaoInvalida(f"o tubo não se recorta, e o de {h:.0f} mm não passa entre as mesas da viga de apoio: use uma de apoio mais alta")
    if acima > 0.5 or abaixo > 0.5:
        raise LigacaoInvalida(f"o tubo não se recorta, e as mesas da viga de apoio ficam no caminho dele: use desnível de {de} a {ate} mm")


def marcar(p: Parametros, g: Ligacao) -> None:
    """O tubo redondo é um corpo só no desenho, e os filetes dele não se inclinam com as faces da malha."""
    if p.viga.secao.forma == "TC":
        g.em_faces[p.viga.nome] = p.viga.secao.h


__all__ = ["DE_VIGA", "TIPOS_DA_VIGA", "X", "ate_o_topo", "cantos", "conferir", "conferir_furos", "desnivel_que_livra", "furar", "marcar", "soldas", "tubo"]
