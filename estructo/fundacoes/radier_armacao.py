"""SE.4b: as barras do radier para a prancha, a partir das malhas e dos reforços de `radier.armar` (D-2818). Sem Qt; m na planta, cm nos trechos.

- Malha: a primeira barra a um cobrimento da borda e as outras até o espaçamento do cálculo. Nas bordas e nos furos a barra de baixo sobe e
  a de cima desce h − 2c, e as duas fecham a borda livre (NBR 6118:2023, 20.2). Contorno recortado: um comprimento por trecho reto da borda;
  borda inclinada: comprimento variável, com a média no quantitativo; quando a mais longa pede emenda, um só pedaço varia.
- Barra acima de 12 m: emenda por traspasse, ℓ0t = α0t·ℓb (9.5.2.2, sem reduzir pela armadura que sobra). As barras vizinhas invertem a
  ordem dos pedaços, e metade delas é emendada em cada seção (α0t = 1,8). Se as duas seções ficam a menos de 1,2·ℓ0t uma da outra, contam
  como a mesma: α0t = 2,0.
- Reforço: barra reta, ou com gancho de 90° (ponta reta de 8φ, 9.4.2.3) onde a borda chega antes da ancoragem.
- Furos (D-2852): as barras a menos de um cobrimento da face dele são cortadas, e as de `radier_furos.reforcar` as repõem dos dois lados.
"""
from __future__ import annotations

import math

from estructo.desenho import distribuicao as ds
from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_furos as rf
from estructo.fundacoes.muros.motor import ancoragem as anm
from estructo.lajes.armacao import Faixa, PosicaoLaje
from estructo.lajes.furos import PAPEL_REFORCO as REFORCO_DO_FURO

MALHA = "malha do radier"
REFORCO = "reforço do radier"
USINA = 1200                                      # cm, barra comercial
MENOR_PEDACO = 300                                # cm, com a dobra, para não emendar um toco
SOBRA_DA_EMENDA = 50                              # cm retos além do traspasse no pedaço da ponta (radier alto: a dobra é grande)
BEIRAS_JUNTAS = 0.05                              # m: bordas a menos disso ficam com uma barra só
VARIACAO = 300                                    # cm, a maior diferença de comprimento numa faixa de barras emendadas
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


def linhas_da_malha(contornos, direcao: str, s: float, cob: float, beiras=()) -> list[float]:
    """O t de cada barra da malha: a primeira e a última a um cobrimento da borda. `beiras` (`radier_furos.beiras`): onde também há uma, junto
    de um recorte do contorno; o espaçamento se ajusta entre elas."""
    ts = [q[1 if direcao == "x" else 0] for c in contornos for q in c]
    t0, t1 = min(ts) + cob, max(ts) - cob
    linhas = [t0]
    fixas = [t for t in beiras if t0 + BEIRAS_JUNTAS < t < t1 - BEIRAS_JUNTAS]
    fixas = [t for k, t in enumerate(fixas) if k == 0 or t - fixas[k - 1] > BEIRAS_JUNTAS]
    for a, b in zip([t0, *fixas], [*fixas, t1]):
        n = ds.quantidade(b - a, s)
        passo = (b - a) / (n - 1) if n > 1 else 0.0
        linhas += [a + k * passo for k in range(1, n - 1)] + [b] * (n > 1)
    return linhas


def _tiras(contornos, direcao: str, s: float, cob: float, beiras=()) -> list[tuple[list[float], list[tuple[float, float]], list[tuple[float, float]]]]:
    """[(linhas t, (a, b) da primeira, (a, b) da última)]: as barras da malha juntas por trecho reto da borda."""
    j = 1 if direcao == "x" else 0
    ts = sorted({round(q[j], 6) for c in contornos for q in c})
    linhas = linhas_da_malha(contornos, direcao, s, cob, beiras)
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


def pedacos(total_cm: int, dobras: tuple[int, int], bitola: float, par, face: str, h: float,
            proporcoes=(0.5, 1.0), variacao: int = 0) -> tuple[list[int], int, bool]:
    """(trechos retos em cm, traspasse em cm, alternadas?) da barra de `total_cm` retos mais as dobras das pontas. `variacao`: quanto a barra mais
    curta da mesma faixa tem a menos, tirado do maior pedaço (as emendas alternadas precisam servir a todas)."""
    if total_cm + sum(dobras) <= USINA:
        return [total_cm], 0, False
    for proporcao in proporcoes:
        l0 = math.ceil(traspasse(bitola, par, face, h, proporcao) * 100.0 - 1e-6)
        menor = max(MENOR_PEDACO - dobras[1], l0 + SOBRA_DA_EMENDA)
        ps, resta = [], total_cm
        while resta + dobras[1] + (0 if ps else dobras[0]) > USINA:
            p = USINA - (0 if ps else dobras[0])
            if resta - p + l0 < menor:
                p = resta + l0 - menor
            ps.append(p)
            resta -= p - l0
        ps.append(resta)
        if proporcao == 1.0:
            return ps, l0, False
        if all(_afastadas(ps, l0, corte) for corte in (0, variacao // 2, variacao)):
            return ps, l0, True
    raise AssertionError


def _afastadas(ps: list[int], l0: int, corte: int) -> bool:
    """As emendas da barra e as da vizinha invertida, com o maior pedaço encurtado em `corte`, a 1,2·ℓ0t ou mais uma da outra (9.5.2.1)."""
    ps = list(ps)
    ps[ps.index(max(ps))] -= corte
    centros, total = _emendas(ps, l0), sum(ps) - l0 * (len(ps) - 1)
    return min(abs(a - (total - b)) for a in centros for b in centros) >= 1.2 * l0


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


def _repartir(n: int, p, q, dobras) -> list[tuple[int, int]]:
    """[(primeira, última)]: a tira de `n` barras que vão de `p` a `q` (retos, m) em partes em que a emenda serve a todas: ou todas cabem na barra
    comercial, ou todas emendam e a diferença de comprimento cabe num pedaço só."""
    def reto(k: int) -> int:
        f = k / (n - 1) if n > 1 else 0.0
        return _baixo((p[1] + f * (q[1] - p[1])) - (p[0] + f * (q[0] - p[0])))

    def partes(i: int, j: int) -> list[tuple[int, int]]:
        curta, longa = sorted((reto(i), reto(j)))
        if i == j or longa + sum(dobras) <= USINA or longa - curta <= VARIACAO:
            return [(i, j)]
        m = (i + j) // 2
        return partes(i, m) + partes(m + 1, j)
    return partes(0, n - 1)


def _por_malha(saida: _Posicoes, malha, contornos, h: float, par, pilares=(), beiras=()) -> list[str]:
    """As barras da malha (com a emenda anotada nela); devolve os avisos."""
    cob, d, dobra = par.cobrimento, malha.direcao, dobra_da_borda(h, par.cobrimento)
    avisos = []
    for tira, p, q in _tiras(contornos, d, malha.espacamento, cob, beiras):
        p, q = ((z[0] + cob, z[1] - cob) for z in (p, q))
        if (p[1] - p[0] + q[1] - q[0]) / 2.0 < 0.10:
            avisos.append(f"trecho do radier estreito demais para a malha em {d}: detalhe à parte")
            continue
        n = len(tira)
        for i, j in _repartir(n, p, q, (dobra, dobra)):
            pontas = [tuple(u + (v - u) * (k / (n - 1) if n > 1 else 0.0) for u, v in zip(p, q)) for k in (i, j)]
            if n == 1:                                     # uma barra só: a média das duas bordas da tira
                pontas = [tuple((u + v) / 2.0 for u, v in zip(p, q))] * 2
            _faixas_da_malha(saida, malha, tira[i:j + 1], *pontas, dobra, h, par, pilares)
    return avisos


def _faixas_da_malha(saida: _Posicoes, malha, ts, p, q, dobra: int, h: float, par, pilares) -> None:
    """As barras nas linhas `ts`, a primeira de p[0] a p[1] e a última de q[0] a q[1] (já sem o cobrimento)."""
    d, n = malha.direcao, len(ts)
    a = (p[0] + q[0]) / 2.0
    curta, longa = sorted((_baixo(p[1] - p[0]), _baixo(q[1] - q[0])))
    variavel = max(abs(p[0] - q[0]), abs(p[1] - q[1])) > 0.01
    ps, l0, alternadas = pedacos(longa, (dobra, dobra), malha.bitola, par, malha.face, h, variacao=longa - curta)
    # a emenda serve à barra mais longa; nas outras encurta só o maior pedaço, que sai com o comprimento médio
    maior = ps.index(max(ps))
    ps[maior] -= longa - (curta + longa) // 2
    malha.emenda = max(malha.emenda, l0)
    # a barra de comprimento variável fica perto do meio da tira, onde a borda inclinada dá o comprimento médio
    fr = 0.5 - 0.08 * alternadas if variavel else POS_NA_PLANTA[d]
    # duas linhas representativas quando as barras vizinhas invertem os pedaços
    for espelho in ((False, True) if alternadas and n > 1 else (False,)):
        seq = [(c, k == maior) for k, c in enumerate(ps)][::-1 if espelho else 1]
        quantas = n if not alternadas or n == 1 else (n // 2 if espelho else n - n // 2)
        # a segunda linha do outro lado do nome da laje, para os textos não se juntarem
        t = _linha(ts, 1.0 - fr if espelho else fr, d, () if variavel else pilares, 1.25 * malha.espacamento if len(seq) > 1 else 0.0)
        u = a
        for k, (c, varia) in enumerate(seq):
            e0, e1 = u, u + c / 100.0
            # as emendas na mesma linha separadas no desenho: pedaços seguidos nunca na mesma linha
            tk = t + (k % 2) * 1.25 * malha.espacamento
            # a faixa fora do meio da barra, onde ficam a chamada dela e os reforços junto dos pilares
            uf = e0 + (e1 - e0) * (0.5 if len(seq) > 1 and c < 600 else 0.7 if espelho else 0.3)
            f = Faixa([_pt(d, e0, tk), _pt(d, e1, tk)], _pt(d, uf, ts[0]), _pt(d, uf, ts[-1]), quantas,
                      direcao=d, chave=d, parcial=True)
            f.variavel = variavel and varia and longa - curta > 1
            saida.por(MALHA, malha.face, d, malha.bitola, malha.espacamento * (2.0 if alternadas else 1.0),
                      [dobra if k == 0 else 0, c, dobra if k == len(seq) - 1 else 0], f)
            u = e1 - l0 / 100.0


def _por_reforco(saida: _Posicoes, r, h: float, par, papel: str = REFORCO) -> None:
    """As barras do reforço (com a emenda anotada nele): acima de 12 m, em pedaços emendados como os da malha."""
    if r.quantidade < 1:
        return
    d, g, n = r.direcao, gancho(r.bitola, h, par.cobrimento, par.fyk), r.quantidade
    dobras = tuple(g if z else 0 for z in r.ganchos)
    ps, r.emenda, alternadas = pedacos(_baixo(r.comprimento), dobras, r.bitola, par, r.face, h, (0.5, 1.0) if n > 1 and dobras[0] == dobras[1] else (1.0,))
    meio, meia = (r.t[0] + r.t[1]) / 2.0, (n - 1) * r.espacamento / 2.0
    for espelho in ((False, True) if alternadas else (False,)):
        seq = ps[::-1] if espelho else ps
        quantas = n if not alternadas else n // 2 if espelho else n - n // 2
        t = meio if len(ps) == 1 else meio + meia * (0.5 if espelho else -0.5)
        u = r.s[0]
        for k, c in enumerate(seq):
            e0, e1 = u, u + c / 100.0
            tk = t + (k % 2) * r.espacamento
            f = Faixa([_pt(d, e0, tk), _pt(d, e1, tk)], _pt(d, (e0 + e1) / 2.0, meio - meia), _pt(d, (e0 + e1) / 2.0, meio + meia), quantas,
                      direcao=d, chave=d, parcial=True)
            if papel == REFORCO_DO_FURO:
                f.reforco = r                  # o desenho separa por furo e lado (`aplicacoes.radier_desenho`)
            saida.por(papel, r.face, d, r.bitola, r.espacamento * (2.0 if alternadas else 1.0),
                      [dobras[0] if k == 0 else 0, c, dobras[1] if k == len(seq) - 1 else 0], f)
            u = e1 - r.emenda / 100.0


def posicoes(malhas, reforcos, contornos, h: float, par, pilares=(), furos=(), dos_furos=()) -> tuple[list[PosicaoLaje], list[str]]:
    """([PosicaoLaje], avisos): N1… na ordem de montagem de cada face (x e y da malha, depois os reforços).
    `pilares`: os contornos deles, só para o lugar da barra representativa. `furos` (`radier_furos.furos_da_laje`) e
    `dos_furos`, o reforço em volta deles."""
    saida, avisos = [], []
    for face in ra.FACES:
        ps = _Posicoes()
        for m in malhas:
            if m.face == face:
                avisos += _por_malha(ps, m, rf.contornos_da_malha(contornos, furos, m.direcao, par.cobrimento), h, par, pilares,
                                     rf.beiras(contornos[0], furos, m.direcao, par.cobrimento))
        for r in reforcos:
            if r.face == face:
                partes = rf.partes(r, par.cobrimento)
                for z in partes:
                    _por_reforco(ps, z, h, par)
                r.emenda = max((z.emenda for z in partes), default=0)
        for r in dos_furos:
            if r.face == face:
                _por_reforco(ps, r, h, par, REFORCO_DO_FURO)
        saida += ps.lista
    return saida, avisos


def peso(posicoes_) -> float:
    """kg das barras, sem perdas."""
    return sum(p.quantidade * p.comprimento_cm / 100.0 * ra._massa(p.bitola) for p in posicoes_)


__all__ = ["MALHA", "REFORCO", "REFORCO_DO_FURO", "dobra_da_borda", "gancho", "linhas_da_malha", "pedacos", "peso", "posicoes", "traspasse"]
