"""SE.4b: as barras do radier para a prancha, a partir das malhas e dos reforços de `radier.armar` (D-2818). Sem Qt; m na planta, cm nos trechos.

- Malha: a primeira barra a um cobrimento da borda e as outras até o espaçamento do cálculo. Nas bordas e nos furos a barra de baixo sobe e
  a de cima desce h − 2c, e as duas fecham a borda livre (NBR 6118:2023, 20.2). Contorno recortado: um comprimento por trecho reto da borda;
  borda inclinada: comprimento variável, com a média no quantitativo.
- Barra acima de 12 m: emenda por traspasse, ℓ0t = α0t·ℓb (9.5.2.2, sem reduzir pela armadura que sobra). As barras vizinhas invertem a
  ordem dos pedaços, e metade delas é emendada em cada seção (α0t = 1,8). Se as duas seções ficam a menos de 1,2·ℓ0t uma da outra, contam
  como a mesma: α0t = 2,0.
- Reforço: barra reta, ou com gancho de 90° (ponta reta de 8φ, 9.4.2.3) onde a borda chega antes da ancoragem.
"""
from __future__ import annotations

import math

from estructo.desenho import distribuicao as ds
from estructo.fundacoes import radier as ra
from estructo.fundacoes.muros.motor import ancoragem as anm
from estructo.lajes.armacao import Faixa, PosicaoLaje

MALHA = "malha do radier"
REFORCO = "reforço do radier"
USINA = 1200                                      # cm, barra comercial
MENOR_PEDACO = 300                                # cm, para não emendar um toco
POS_NA_PLANTA = {"x": 0.30, "y": 0.70}            # onde a barra representativa cruza a planta, como nas lajes
FRACOES = (0.0, 0.05, -0.05, 0.10, -0.10, 0.15, -0.15)       # tentativas em volta dela, para sair dos pilares


def _baixo(v_m: float) -> int:
    return int(math.floor(v_m * 100.0 + 1e-6))


def _intervalos(contornos, direcao: str, t: float) -> list[tuple[float, float]]:
    """Os trechos de concreto na linha `t` (paralela a `direcao`)."""
    i, j = (0, 1) if direcao == "x" else (1, 0)
    cortes = sorted(p[i] + (t - p[j]) / (q[j] - p[j]) * (q[i] - p[i]) for c in contornos for p, q in zip(c, c[1:] + c[:1])
                    if (p[j] - t) * (q[j] - t) < 0.0)
    return list(zip(cortes[::2], cortes[1::2]))


def _tiras(contornos, direcao: str, s: float, cob: float) -> list[tuple[list[float], list[tuple[float, float]], list[tuple[float, float]]]]:
    """[(linhas t, (a, b) da primeira, (a, b) da última)]: as barras da malha juntas por trecho reto da borda."""
    j = 1 if direcao == "x" else 0
    ts = sorted({round(q[j], 6) for c in contornos for q in c})
    t0, t1 = ts[0] + cob, ts[-1] - cob
    n = ds.quantidade(t1 - t0, s)
    passo = (t1 - t0) / (n - 1) if n > 1 else 0.0
    linhas = [t0 + k * passo for k in range(n)]
    tiras: list = []
    for a, b in zip(ts, ts[1:]):
        dentro = [t for t in linhas if a < t <= b]
        if not dentro:
            continue
        # a barra que cai na quebra da borda vale pelo lado mais curto
        pontas = [_intervalos(contornos, direcao, min(max(t, a + 1e-5), b - 1e-5)) for t in (dentro[0], dentro[-1])]
        for p, q in zip(*pontas):
            igual = next((z for z in tiras if z[0][-1] == linhas[linhas.index(dentro[0]) - 1] and all(
                abs(u - v) < 0.005 for w in (z[1], z[2], p, q) for u, v in zip(w, p))), None)
            if igual is not None:
                igual[0].extend(dentro)
                igual[2] = q
            else:
                tiras.append([list(dentro), p, q])
    return [tuple(z) for z in tiras]


def traspasse(bitola: float, par, face: str, h: float, proporcao: float) -> float:
    """m: ℓ0t (9.5.2.2)."""
    lb = ra.ancoragem(bitola, par, face, h)
    return anm.traspasse_tracao(lb, lb, bitola, proporcao)["l0t"]


def pedacos(total_cm: int, dobras: tuple[int, int], bitola: float, par, face: str, h: float) -> tuple[list[int], int, bool]:
    """(trechos retos em cm, traspasse em cm, alternadas?) da barra de `total_cm` retos mais as dobras das pontas."""
    if total_cm + sum(dobras) <= USINA:
        return [total_cm], 0, False
    for proporcao in (0.5, 1.0):
        l0 = math.ceil(traspasse(bitola, par, face, h, proporcao) * 100.0 - 1e-6)
        ps, resta = [], total_cm
        while resta + dobras[1] + (0 if ps else dobras[0]) > USINA:
            p = USINA - (0 if ps else dobras[0])
            if resta - p + l0 + dobras[1] < MENOR_PEDACO:
                p = resta + l0 + dobras[1] - MENOR_PEDACO
            ps.append(p)
            resta -= p - l0
        ps.append(resta)
        if proporcao == 1.0:
            return ps, l0, False
        centros = _emendas(ps, l0)
        espelho = [total_cm - c for c in centros]
        if min(abs(a - b) for a in centros for b in espelho) >= 1.2 * l0:
            return ps, l0, True
    raise AssertionError


def _emendas(ps: list[int], l0: int) -> list[float]:
    """O meio de cada emenda, do começo da barra (cm)."""
    saida, s = [], 0
    for p in ps[:-1]:
        s += p
        saida.append(s - l0 / 2.0)
        s -= l0
    return saida


def dobra_da_borda(h: float, cob: float) -> int:
    """cm: h − 2c, para baixo."""
    return _baixo(h - 2.0 * cob)


def gancho(bitola: float, h: float, cob: float, fyk: float) -> int:
    """cm: a perna de fora do gancho de 90° (ponta reta de 8φ, pino da Tabela 9.1), para cima, até h − 2c."""
    return min(math.ceil(anm.gancho_90(bitola, fyk)["perna_externa"] * 100.0 - 1e-6), dobra_da_borda(h, cob))


class _Posicoes:
    """Junta na mesma marca as barras iguais (papel, face, direção, bitola, espaçamento e trechos)."""

    def __init__(self):
        self.lista: list[PosicaoLaje] = []

    def por(self, papel: str, face: str, direcao: str, bitola: float, s: float, trechos: list[int], faixa: Faixa) -> None:
        chave = (papel, face, direcao, bitola, round(s, 4), tuple(trechos))
        pos = next((p for p in self.lista if (p.papel, p.face, p.direcao, p.bitola, round(p.espacamento, 4), tuple(p.trechos)) == chave), None)
        if pos is None:
            pos = PosicaoLaje(len(self.lista) + 1, papel, face, direcao, bitola, s, list(trechos))
            self.lista.append(pos)
        pos.faixas.append(faixa)


def _pt(direcao: str, u: float, t: float) -> tuple[float, float]:
    return (u, t) if direcao == "x" else (t, u)


def _linha(ts, fracao: float, direcao: str, pilares, largura: float) -> float:
    """O t da barra representativa: perto de `fracao` da tira, sem passar por cima de um pilar (com as linhas vizinhas até `largura`)."""
    j = 1 if direcao == "x" else 0
    caixas = [(min(q[j] for q in p) - 0.15, max(q[j] for q in p) + 0.15) for p in pilares]
    vao = ts[-1] - ts[0]
    linhas = [ts[0] + min(max(fracao + k, 0.0), 1.0) * vao for k in FRACOES]
    return min(linhas, key=lambda t: sum(a < t + largura and t < b for a, b in caixas))


def _por_malha(saida: _Posicoes, malha, contornos, h: float, par, pilares=()) -> list[str]:
    """As barras da malha (com a emenda anotada nela); devolve os avisos."""
    cob, d, dobra = par.cobrimento, malha.direcao, dobra_da_borda(h, par.cobrimento)
    avisos = []
    for ts, p, q in _tiras(contornos, d, malha.espacamento, cob):
        a, b = (p[0] + q[0]) / 2.0 + cob, (p[1] + q[1]) / 2.0 - cob
        if b - a < 0.10:
            avisos.append(f"trecho do radier estreito demais para a malha em {d}: detalhe à parte")
            continue
        variavel = max(abs(p[0] - q[0]), abs(p[1] - q[1])) > 0.01
        ps, l0, alternadas = pedacos(_baixo(b - a), (dobra, dobra), malha.bitola, par, malha.face, h)
        malha.emenda = max(malha.emenda, l0)
        # a barra de comprimento variável sai com o comprimento médio: perto do meio da tira, onde a borda inclinada dá esse comprimento
        n, fr = len(ts), 0.5 - 0.08 * alternadas if variavel else POS_NA_PLANTA[d]
        # duas linhas representativas quando as barras vizinhas invertem os pedaços
        for espelho in ((False, True) if alternadas and n > 1 else (False,)):
            seq = ps[::-1] if espelho else ps
            quantas = n if not alternadas or n == 1 else (n // 2 if espelho else n - n // 2)
            # a segunda linha do outro lado do nome da laje, para os textos não se juntarem
            t = _linha(ts, 1.0 - fr if espelho else fr, d, () if variavel else pilares, 1.25 * malha.espacamento if len(seq) > 1 else 0.0)
            u = a
            for k, c in enumerate(seq):
                e0, e1 = u, u + c / 100.0
                # as emendas na mesma linha separadas no desenho: pedaços seguidos nunca na mesma linha
                tk = t + (k % 2) * 1.25 * malha.espacamento
                # a faixa fora do meio da barra, onde ficam a chamada dela e os reforços junto dos pilares
                uf = e0 + (e1 - e0) * (0.5 if len(seq) > 1 and c < 600 else 0.7 if espelho else 0.3)
                f = Faixa([_pt(d, e0, tk), _pt(d, e1, tk)], _pt(d, uf, ts[0]), _pt(d, uf, ts[-1]), quantas,
                          direcao=d, chave=d, parcial=True)
                f.variavel = variavel
                saida.por(MALHA, malha.face, d, malha.bitola, malha.espacamento * (2.0 if alternadas else 1.0),
                          [dobra if k == 0 else 0, c, dobra if k == len(seq) - 1 else 0], f)
                u = e1 - l0 / 100.0
    return avisos


def _por_reforco(saida: _Posicoes, r, h: float, par) -> list[str]:
    if r.quantidade < 1:
        return []
    d, g = r.direcao, gancho(r.bitola, h, par.cobrimento, par.fyk)
    c = _baixo(r.comprimento)
    dobras = tuple(g if z else 0 for z in r.ganchos)
    if c + sum(dobras) > USINA:
        return [f"reforço de {c} cm em {d}: emendar por traspasse na obra, em seções alternadas"]
    meio, u = (r.t[0] + r.t[1]) / 2.0, sum(r.s) / 2.0
    meia = (r.quantidade - 1) * r.espacamento / 2.0
    f = Faixa([_pt(d, r.s[0], meio), _pt(d, r.s[1], meio)], _pt(d, u, meio - meia), _pt(d, u, meio + meia), r.quantidade,
              direcao=d, chave=d, parcial=True)
    saida.por(REFORCO, r.face, d, r.bitola, r.espacamento, [dobras[0], c, dobras[1]], f)
    return []


def posicoes(malhas, reforcos, contornos, h: float, par, pilares=()) -> tuple[list[PosicaoLaje], list[str]]:
    """([PosicaoLaje], avisos): N1… na ordem de montagem de cada face (x e y da malha, depois os reforços).
    `pilares`: os contornos deles, só para o lugar da barra representativa."""
    saida, avisos = [], []
    for face in ra.FACES:
        ps = _Posicoes()
        for m in malhas:
            if m.face == face:
                avisos += _por_malha(ps, m, contornos, h, par, pilares)
        for r in reforcos:
            if r.face == face:
                avisos += _por_reforco(ps, r, h, par)
        saida += ps.lista
    return saida, avisos


def peso(posicoes_) -> float:
    """kg das barras, sem perdas."""
    return sum(p.quantidade * p.comprimento_cm / 100.0 * ra._massa(p.bitola) for p in posicoes_)


__all__ = ["MALHA", "REFORCO", "dobra_da_borda", "gancho", "pedacos", "peso", "posicoes", "traspasse"]
