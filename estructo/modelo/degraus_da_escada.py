"""AS.11c: os degraus com cantoneiras de apoio, de chapa dobrada com o espelho e de madeira (D-4343 a D-4345). Sem Qt.

As peças que `macros_escada._degraus` não faz sozinha. As cantoneiras levam as chaves das chapas laterais, «DG3E» e «DG3D»: uma aba embaixo do degrau
e a outra na alma da longarina. Contas em metros; perfis e espessuras, em milímetros."""
from __future__ import annotations

import math

import numpy as np

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido
from estructo.modelo.perfis_metalicos import contorno, perfil

SUFIXOS = "FTEDRS"                       # das chapas de um degrau: frente, traseira, esquerda, direita, recuada e espelho
DA_PONTA = 0.045                         # m, do parafuso à ponta da cantoneira
FOLGA_NA_PONTA = 0.003                   # m, da cantoneira às chapas em pé
RECUO_NA_MADEIRA = 0.015                 # m, da borda da prancha à cantoneira
DA_QUEBRA = 0.026                        # m, do parafuso à emenda em esquadria da longarina
MINIMA = 0.13                            # m, de cantoneira
# mm: da quina ao furo, pela aba nominal (AISC Steel Construction Manual, 14ª ed., Tabela 1-7A)
GABARITOS = {51: 29.0, 64: 35.0, 76: 45.0, 89: 51.0, 102: 64.0}
Z = np.array([0.0, 0.0, 1.0])


def tem_cantoneiras(v: dict) -> bool:
    return v["prender"] == cj.COM_CANTONEIRAS


def _abas_iguais(nome: str, rotulo: str) -> tuple[object, float]:
    q = perfil(nome)
    g = GABARITOS.get(round(q.b))
    if q.forma != "L" or abs(q.b - q.h) > 0.5 or g is None:
        raise ConjuntoInvalido(f'{rotulo}: use um perfil L de abas iguais, de 2" a 4"')
    return q, g


def cantoneira_do_pe(v: dict) -> tuple[object, float]:
    """(perfil, mm da quina ao furo), com lugar para a chave no parafuso da alma e no chumbador."""
    from estructo.aco.conferencia_modelo import raio_da_chave
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    q, g = _abas_iguais(v["cantoneira_pe"], "Cantoneiras do pé")
    for nome in (v["parafuso_topo"], v["chumbador"]):
        d = PARAFUSOS[nome][0]
        if g - q.tw < raio_da_chave(d) or q.b - g < borda_minima(d) - 0.5:
            raise ConjuntoInvalido(f"o parafuso de {nome} não cabe na aba da {v['cantoneira_pe']} do pé: use uma maior ou outro diâmetro")
    return q, g


def entre_no_pe(comprimento: float) -> float:
    """mm entre os dois parafusos da alma nas cantoneiras do pé, entre os chumbadores."""
    return max(50.0, comprimento - 2 * 35.0 - 90.0)


def cantoneira(v: dict) -> tuple[object, float]:
    """(perfil, mm da quina ao furo) da cantoneira do degrau."""
    q, g = _abas_iguais(v["cantoneira"], "Cantoneiras")
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.aco.ligacoes import borda_minima
    d = PARAFUSOS[v["diametro"]][0]
    if q.b - g < borda_minima(d) - 0.5 or g < q.tw + 1.25 * d:
        raise ConjuntoInvalido(f"o parafuso de {v['diametro']} não cabe na aba da {v['cantoneira']}: use uma maior ou outro diâmetro")
    return q, g


def material(v: dict) -> str:
    return ps.nome_da_madeira(v["madeira"])


def dobrado(s, v: dict, g) -> bool:
    """O degrau de uma chapa só. O último, que tem a viga do piso de cima por espelho, e o que sai no nível do patamar são de três chapas."""
    return v["degrau"] in cj.DE_UMA_CHAPA and not g.patamar and g is not s.degraus[-1] and not (g is s.degraus[0] and s.partida is not None)


def bordas(s, v: dict, g) -> tuple[float, float, float]:
    """(x da face de fora de trás, altura da aba da frente, da de trás) do degrau de uma chapa só, em m, com a espessura do piso. Positiva para cima."""
    t = v["espessura"] / 1000
    if v["degrau"] == cj.BANDEJA:
        return g.x + g.comprimento, t + v["concreto"] / 1000, t + v["concreto"] / 1000
    baixo = -(g.z - s.baixo(g))
    if v["degrau"] == cj.DOBRADO:
        x, alto = espelho(s, v, g)
        return x + t, -(g.z - s.no_pe) if g is s.degraus[0] else baixo, alto - g.z + t           # a do primeiro fecha até a placa do pé
    return g.x + g.comprimento, baixo, v["aba"] / 1000 + t if v["degrau"] == cj.DOBRADO_EM_Z else baixo


def seguinte(s, g):
    k = next(i for i, q in enumerate(s.degraus) if q is g)
    return s.degraus[k + 1] if k + 1 < len(s.degraus) else None


def espelho(s, v: dict, g) -> tuple[float, float]:
    """(x da face da frente, cota do alto) do espelho entre o degrau e o seguinte: ele sobe por trás da frente do de cima e acaba antes da dobra dela."""
    t, cima = v["espessura"] / 1000, seguinte(s, g)
    return cima.x - s.bocel + t, cima.z - 2 * t - 0.001


def pontas(s, v: dict, g, lado: int) -> tuple[float, float]:
    """x em que a cantoneira começa e acaba."""
    t, x0 = v["espessura"] / 1000, g.x - s.bocel
    inicio, fundo, tras = s.inicio(g), s.fundo(g, lado), s.tras(g, lado * s.largura / 2)
    recuada, cortada = inicio > x0 + 1e-6, fundo < tras - 1e-6
    vies = abs(s.tan) * perfil(v["cantoneira"]).b / 1000 if g is s.degraus[-1] and not cortada else 0.0
    if v["degrau"] == cj.DE_MADEIRA:
        a, b = inicio if recuada else x0 + RECUO_NA_MADEIRA, fundo if cortada else tras - RECUO_NA_MADEIRA - vies
    elif v["degrau"] == cj.DE_GRADE:                         # de uma frente à outra, soldada nelas
        # a de trás segue o viés: encosta na quina da cantoneira de um lado e na ponta da aba do outro
        inclina = (s.fundo(g, 1) - s.fundo(g, -1)) / s.largura
        return inicio + t, fundo - t * math.hypot(1.0, inclina) - max(0.0, lado * inclina) * perfil(v["cantoneira"]).b / 1000
    elif dobrado(s, v, g):
        tras, _frente, sobe = bordas(s, v, g)
        a, b = x0 + 2 * t + FOLGA_NA_PONTA, tras - 2 * t - (0.0 if sobe > 0.0 else FOLGA_NA_PONTA)
    else:
        a = inicio if recuada else x0 + (2 if v["degrau"] in cj.DE_UMA_CHAPA else 1) * t + FOLGA_NA_PONTA
        b = fundo if cortada else tras - t * math.hypot(1.0, s.tan if vies else 0.0) - vies - FOLGA_NA_PONTA
    comp = 0.005 * math.floor((b - a) / 0.005 + 1e-6)
    return a, a + comp


def por_cantoneiras(s, v: dict, f, g, piso: float) -> list[str]:
    """As duas cantoneiras embaixo do degrau, com os parafusos nele, menos na grade, que se solda nelas. `piso`: mm."""
    nome, (q, da_quina) = f"DG{g.k}", cantoneira(v)
    secao, meia = [(1000 * a, 1000 * b) for a, b in contorno(q)], q.b / 2000
    for sufixo, lado in (("E", 1), ("D", -1)):
        a, b = pontas(s, v, g, lado)
        if b - a < MINIMA:
            raise ConjuntoInvalido("o degrau é curto para as cantoneiras de apoio")
        z, y = g.z - piso / 1000, lado * s.largura / 2
        f.chapa(nome + sufixo, s.ponto((a + b) / 2, y - lado * meia, z - meia), -lado * s.w, -Z, secao, 1000 * (b - a), v["aco"], perfil=v["cantoneira"])
        if v["degrau"] != cj.DE_GRADE:
            lugares = [s.ponto(x, y - lado * da_quina / 1000, z) for x in (a + DA_PONTA, b - DA_PONTA)]
            f.parafusar(f"PI{g.k}{sufixo}", lugares, -Z, {"diametro": v["diametro"], "classe": classe_do_parafuso(v)})
    return [nome + "E", nome + "D"]


def classe_do_parafuso(v: dict) -> str:
    """Dos parafusos do piso na cantoneira: na madeira, o comum."""
    return "ASTM A307" if v["degrau"] == cj.DE_MADEIRA else "ASTM A325"


def na_longarina(s, v: dict, g, lado: int, piso: float) -> list[tuple[float, float]]:
    """(x, z) dos parafusos da cantoneira na alma."""
    a, b = pontas(s, v, g, lado)
    x0, x1, z = a + DA_PONTA, b - DA_PONTA, g.z - (piso + cantoneira(v)[1]) / 1000
    if g is s.degraus[-1] and s.trechos[-1][0] == "chegada":                 # longe da emenda em esquadria da longarina que chega em nível
        (xa, za), (xq, zq) = s.nos[-3:-1]
        meio = math.atan2(zq - za, xq - xa) / 2              # a esquadria é normal à bissetriz dos dois trechos
        no_corte = xq - (z - zq) * math.tan(meio)
        folga = DA_QUEBRA / math.cos(meio)
        from estructo.aco.fabricacao import PARAFUSOS
        if abs(x1 - no_corte) < folga and no_corte - folga - x0 > 2.7 * PARAFUSOS[v["diametro"]][0] / 1000:      # a distância mínima entre furos (6.3.9)
            x1 = no_corte - folga
    return [(x0, z), (x1, z)]


def dobrar(s, v: dict, f, g, y0: float, y1: float) -> None:
    """O degrau de uma chapa só: a frente, o piso e a borda de trás, para baixo ou para cima, com raio interno igual à espessura."""
    t, nome = v["espessura"] / 1000, f"DG{g.k}"
    x0, (tras, frente, sobe) = g.x - s.bocel, bordas(s, v, g)
    if v["degrau"] == cj.DOBRADO and sobe - t < 0.05:
        raise ConjuntoInvalido("o espelho é baixo para o degrau de chapa dobrada")
    if min(abs(frente), abs(sobe)) < 3 * t:
        raise ConjuntoInvalido(f"a aba do degrau é curta para dobrar a chapa: use pelo menos {3000 * t:.0f} mm, com a espessura")
    cima = seguinte(s, g)
    if v["degrau"] == cj.DOBRADO_EM_Z and g.z + v["aba"] / 1000 > (livre := s.baixo(cima) - 0.005):
        raise ConjuntoInvalido(f"a aba de trás encosta no degrau de cima: use até {1000 * (livre - g.z):.0f} mm")
    meia = 1.5 * t * math.pi / 4                             # do arco, de cada lado da linha de dobra
    a, b, c = x0 + 2 * t, tras - 2 * t, y1 - y0              # o trecho plano do piso
    y_frente, y_tras = -(abs(frente) - 2 * t) - 2 * meia, b - a + 2 * meia + abs(sobe) - 2 * t
    f.chapa(nome, s.ponto(a, y0, g.z - _enchimento(v) - t / 2), s.w, s.d,
            [(0.0, 1000 * y_frente), (1000 * c, 1000 * y_frente), (1000 * c, 1000 * y_tras), (0.0, 1000 * y_tras)], v["espessura"], v["aco"])
    raio, angulo = v["espessura"], (math.copysign(90.0, -x) for x in (frente, sobe))
    f.chapas[nome].dobras = [(c, -meia, 0.0, -meia, next(angulo), raio), (0.0, b - a + meia, c, b - a + meia, next(angulo), raio)]
    encher(v, f.chapas[nome])


def _enchimento(v: dict) -> float:
    """m de concreto em cima do piso do degrau."""
    return v["concreto"] / 1000 if v["degrau"] == cj.BANDEJA else 0.0


def encher(v: dict, chapa) -> None:
    chapa.concreto = v["concreto"] if v["degrau"] == cj.BANDEJA else 0.0


def com_relevo(chapa, v: dict) -> None:
    """A chapa do piso em xadrez, com a face da frente, que leva o relevo, para cima. A do degrau, de frente para baixo, passa a correr da esquerda para a direita."""
    if v["relevo"] != cj.COM_RELEVO or v["degrau"] not in (cj.DE_CHAPA, cj.DOBRADO_EM_U, cj.DOBRADO_EM_Z, cj.DOBRADO):
        return
    if v["espessura"] not in ps.XADREZ:
        raise ConjuntoInvalido("a chapa xadrez é de " + ", ".join(f"{t:g}".replace(".", ",") for t in ps.XADREZ) + " mm: mude a espessura das chapas ou a superfície")
    if chapa.normal[2] < 0.0:
        c = max(x for x, _y in chapa.contorno)
        chapa.origem, chapa.u = tuple(o + c * u for o, u in zip(chapa.origem, chapa.u)), tuple(-u for u in chapa.u)
        virado = [(c - x, y) for x, y in reversed(chapa.contorno)]
        k = min((i for i, p in enumerate(virado) if p[0] < 1e-9), key=lambda i: virado[i][1])           # começa pelo canto da frente, como a lisa
        chapa.contorno = virado[k:] + virado[:k]
        chapa.dobras = [(c - x1, y1, c - x0, y0, -angulo, raio) for x0, y0, x1, y1, angulo, raio in chapa.dobras]
    chapa.xadrez = True


def por_espelho(s, v: dict, f, g, y0: float, y1: float) -> str:
    """O espelho de chapa solta, em cima do patamar ou do degrau de três chapas."""
    t, (x, alto), nome = v["espessura"], espelho(s, v, g), f"{'PT' if g.patamar else 'DG'}{g.k}S"
    # u × v aponta para trás
    f.chapa(nome, s.ponto(x + t / 2000, y0, g.z), s.w, Z, [(0.0, 0.0), (1000 * (y1 - y0), 0.0), (1000 * (y1 - y0), 1000 * (alto - g.z)), (0.0, 1000 * (alto - g.z))], t, v["aco"])
    return nome


def fechar_espelhos(s, v: dict, f, perna: float) -> None:
    """A solda da borda de baixo de cada frente no espelho que sobe por trás dela."""
    for g in s.degraus[:-1]:
        cima = seguinte(s, g)
        da_frente = f"DG{cima.k}" if dobrado(s, v, cima) else f"{'PT' if cima.patamar else 'DG'}{cima.k}F"
        de_baixo = f"DG{g.k}" if dobrado(s, v, g) else f"{'PT' if g.patamar else 'DG'}{g.k}S"
        f.soldar(f"SR{g.k}", da_frente, [de_baixo], {"perna": perna, "lados": ps.UM_LADO}, ps.FABRICA if v["prender"] == cj.SOLDADO else ps.OBRA)


def chapas_do(s, v: dict, g) -> set[str]:
    """Os sufixos das chapas do degrau, sem os que dependem da ligação de uma ponta."""
    if v["degrau"] == cj.DE_MADEIRA:
        saida = {""}
    elif dobrado(s, v, g):
        saida = {""}
    else:
        saida = {"", "F", "T", *("S" if v["degrau"] == cj.DOBRADO and g is not s.degraus[-1] else "")}
    return saida | (set("ED") if v["prender"] != cj.SOLDADO else set())
