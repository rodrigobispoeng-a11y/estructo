"""A folha da treliça lida do modelo de fabricação (AS.2w), no modelo da tesoura aprovada (MET.37) e na posição em que ela fica na obra. Sem Qt.

O banzo inclinado sai inclinado e a cumeeira, no alto: a elevação é a treliça vista de lado, sem girar. Cada barra leva a marca da peça num círculo, o
perfil ao longo dela e, uma vez por marca, o triângulo da inclinação. As medidas da elevação são as dos nós; as de fabricação de cada barra estão no
quadro das posições e no desenho dela.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aco import tipo_da_peca as tp
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_trelica as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_folha import (
    CONJUNTOS,
    ESCALAS_DE_PECA,
    N_EIXO,
    N_MARCA,
    N_QUADRO,
    N_SUBTITULO,
    SUBTITULO_MM,
    TRACO_PONTO,
    _dec,
    _documento,
    _escala,
    _Folha,
    _largura,
    _mm,
    _tracejar,
    _unicos,
)
from estructo.desenho import documento as dd
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd

Z = np.array([0.0, 0.0, 1.0])
BANZO, INFERIOR, MONTANTE, DIAGONAL, APOIO = "Banzo", "Banzo inferior", "Montante", "Diagonal", "Apoio de terça"
DE_PE = math.sin(math.radians(80.0))     # a barra da alma mais em pé que isto, ou no esquadro do banzo, é montante
LEVE = 0.05                              # o que a treliça no plano de prumo pode sair dele: a parte da normal que não é horizontal
EMENDA = 300.0                           # mm: a terça que acaba sobre a treliça para antes do meio dela
PERTO = 300.0                            # mm: da ponta do banzo ao encontro dos eixos
NO_EIXO, NA_PONTA = 40.0, 60.0           # mm: do meio da presilha ao eixo da barra, de lado; quanto ela pode passar da ponta
MESMA_DISTANCIA = 6.0                    # mm: presilhas igualmente espaçadas
ELEVACAO_MM = 740.0                      # mm de papel: a elevação de um lado ao outro da A1, acima do carimbo, com as cotas das alturas


@dataclass(eq=False)
class Barra:
    corpo: vs.Corpo                      # em mm nos eixos da treliça: s, u, v
    marca: str
    perfil: str
    a: np.ndarray                        # as pontas do eixo no plano (s, v), da esquerda para a direita ou de baixo para cima
    b: np.ndarray
    meia: float                          # mm: meia largura no plano
    lado: float                          # u do meio
    peso: float
    corte: float
    pontas: tuple = ()
    funcao: str = ""
    pt: float = 0.0
    presilhas: tuple = ()

    @property
    def d(self) -> np.ndarray:
        return (self.b - self.a) / np.linalg.norm(self.b - self.a)

    @property
    def meio(self) -> np.ndarray:
        return (self.a + self.b) / 2


class Lida:
    """A treliça como está na obra: s na horizontal do plano dela, u para o lado e v para cima, a partir do canto de baixo à esquerda."""

    def __init__(self, o, peca) -> None:
        R, T = peca.lugar.R, np.array(peca.lugar.origem, float)
        g = peca.geometria
        perfis = [(p, q, [np.asarray(f, float) @ R.T + T for f in p.faces]) for p, q in g.perfis]
        todos = np.vstack([np.vstack(f) for *_x, f in perfis])
        plano = todos[:, :2] - todos[:, :2].mean(0)
        d = np.linalg.svd(plano, full_matrices=False)[2][0]
        d = d * (1.0 if d[int(np.argmax(np.abs(d)))] > 0 else -1.0)
        self.d = np.array([d[0], d[1], 0.0])
        self.R = np.array([self.d, np.cross(Z, self.d), Z])
        q = todos @ self.R.T
        meio = (q[:, 1].min() + q[:, 1].max()) / 2
        self.T = -np.array([q[:, 0].min(), meio, q[:, 2].min()])
        self.L, self.grossura, self.H = (float(v) for v in np.ptp(q, axis=0))
        self.barras = [self._barra(p, c, [f @ self.R.T + self.T for f in faces]) for p, c, faces in perfis]
        self.chapas = [(o.f.chapas[c], vs.corpo([(np.asarray(f, float) @ R.T + T) @ self.R.T + self.T for f in p.faces], pd.CHAPA, dono=SimpleNamespace(chapa=o.f.chapas[c])), c)
                       for p, c in g.chapas]
        self._funcoes()

    def _barra(self, parte, c, faces) -> Barra:
        e = px.eixo_do_perfil(faces)
        pts = np.vstack(faces)
        no_plano = np.array([e[0], e[2]])
        n = np.linalg.norm(no_plano) or 1.0
        if (no_plano[1] < 0 if abs(no_plano[1]) > DE_PE * n else no_plano[0] < 0):
            e, no_plano = -e, -no_plano
        no_plano = no_plano / n
        normal = np.array([-no_plano[1], no_plano[0]])
        q = pts[:, [0, 2]]
        s, w = q @ no_plano, q @ normal
        meio = (w.min() + w.max()) / 2 * normal
        return Barra(mc.corpo_detalhado(pd.ParteDetalhada(pd.PERFIL, parte.nome, parte.marca, parte.aco, faces)), parte.marca, parte.nome, s.min() * no_plano + meio, s.max() * no_plano + meio,
                     float(np.ptp(w)) / 2, float(pts[:, 1].min() + pts[:, 1].max()) / 2, c.peso, c.comprimento, _pontas(faces, e))

    def dos(self, *funcoes) -> list[Barra]:
        return [b for b in self.barras if b.funcao in funcoes]

    def _funcoes(self) -> None:
        """O banzo é a barra que não tem outra por cima ou não tem outra por baixo, no meio dela; o perfil pode ser um em cada lado."""
        deitadas = [b for b in self.barras if b.d[1] <= DE_PE]
        fora: dict[str, list[Barra]] = {BANZO: [], INFERIOR: []}
        for b in deitadas:
            s = b.meio[0]
            outras = [_na_reta(c, s) for c in deitadas if c is not b and min(c.a[0], c.b[0]) < s < max(c.a[0], c.b[0])]
            if not outras or b.meio[1] > max(outras) - b.meia:
                fora[BANZO].append(b)
            elif b.meio[1] < min(outras) + b.meia:
                fora[INFERIOR].append(b)
        dentro = {b.perfil for b in deitadas if not any(b is c for bs in fora.values() for c in bs)}
        for funcao, bs in fora.items():
            maior = max(bs, key=lambda b: b.corte, default=None)
            for b in bs:                                     # a diagonal da ponta, onde o outro banzo não chega, também fica por fora
                if b.perfil == maior.perfil or b.perfil not in dentro:
                    b.funcao = funcao
        de_cima = self.dos(BANZO)
        if not de_cima:
            return
        for b in self.barras:
            if b.funcao:
                continue
            c = min(de_cima, key=lambda c: abs(c.meio[0] - b.meio[0]) - (c.b[0] - c.a[0]) / 2)
            if b.a[1] > _na_reta(c, b.a[0]) and b.b[1] > _na_reta(c, b.b[0]):
                b.funcao = APOIO
            else:
                b.funcao = MONTANTE if b.d[1] > DE_PE or abs(float(b.d @ c.d)) < 0.02 else DIAGONAL
        for b in self.barras:
            b.pt = self._pt(b)
            b.presilhas = self._presilhas(b) if b.funcao in (MONTANTE, DIAGONAL) else ()

    def _pt(self, b: Barra) -> float:
        """A distância entre os encontros do eixo dela com os dos banzos; no banzo, com os das barras dele nas pontas."""
        if b.funcao == APOIO:
            return 0.0
        quais = self.dos(BANZO, INFERIOR) if b.funcao in (MONTANTE, DIAGONAL) else [c for c in self.dos(BANZO, INFERIOR, MONTANTE) if c is not b and c.meia > 0.9 * b.meia]
        fim, n = [0.0, float(np.linalg.norm(b.b - b.a))], float(np.linalg.norm(b.b - b.a))
        for k, ponta in enumerate((b.a, b.b)):
            achados = [t for c in quais if (t := _encontro(b, c)) is not None and np.linalg.norm(b.a + t * b.d - ponta) < PERTO and _dentro(c, b.a + t * b.d)]
            if achados:
                fim[k] = min(achados, key=lambda t, alvo=n * k: abs(t - alvo))
        return fim[1] - fim[0]

    def _presilhas(self, b: Barra) -> tuple:
        """[(marca da chapa, mm da ponta de baixo ou da esquerda)] das que juntam as duas cantoneiras dela."""
        saida = []
        for marca, c, _f in self.chapas:
            m = np.array([(c.caixa[0][i] + c.caixa[1][i]) / 2 for i in (0, 2)]) - b.a
            t = float(m @ b.d)
            if -NA_PONTA < t < np.linalg.norm(b.b - b.a) + NA_PONTA and abs(float(m[0] * b.d[1] - m[1] * b.d[0])) < NO_EIXO and float(max(c.caixa[1][[0, 2]] - c.caixa[0][[0, 2]])) < 4 * b.meia:
                saida.append((marca, t))
        return tuple(sorted(saida, key=lambda x: x[1]))

    def nos(self) -> list[float]:
        """s dos nós do banzo inferior: onde o eixo de cada montante o encontra, e as pontas."""
        saida = [0.0, self.L]
        for b in self.dos(MONTANTE):
            for c in self.dos(INFERIOR):
                if (t := _encontro(b, c)) is not None and c.a[0] - b.meia <= (s := float((b.a + t * b.d)[0])) <= c.b[0] + b.meia:
                    saida.append(s)
                    break
        return _juntos(saida, self.L)

    def nos_de_cima(self) -> list[float]:
        saida = [0.0, self.L]
        for b in self.dos(MONTANTE):
            for c in self.dos(BANZO):
                if (t := _encontro(b, c)) is not None and c.a[0] - b.meia <= (s := float((b.a + t * b.d)[0])) <= c.b[0] + b.meia:
                    saida.append(s)
                    break
        return _juntos(saida, self.L)

    def tercas(self, edificio) -> list[float]:
        """s do eixo das terças que passam sobre ela."""
        saida = []
        for t in edificio.barras_metalicas:
            if t.funcao != "Terça":
                continue
            p, q = (np.array(x, float) * 1000.0 @ self.R.T + self.T for x in (t.inicio, t.fim))
            if min(p[1], q[1]) > EMENDA or max(p[1], q[1]) < -EMENDA or abs(p[1] - q[1]) < 50.0:
                continue
            m = p + min(1.0, max(0.0, p[1] / (p[1] - q[1]))) * (q - p)
            if -50.0 < m[0] < self.L + 50.0 and any(-50.0 < m[2] - _na_reta(c, m[0]) < 1000 * mt.PERTO_DO_BANZO for c in self.dos(BANZO) if c.a[0] - 50 < m[0] < c.b[0] + 50):
                saida.append(float(m[0]))
        return _unicos(sorted(saida), mt.MESMO_LUGAR)


def _na_reta(b: Barra, s: float) -> float:
    """v do eixo de `b` em s."""
    return float(b.a[1] + (b.b[1] - b.a[1]) * (s - b.a[0]) / (b.b[0] - b.a[0])) if abs(b.b[0] - b.a[0]) > 1e-6 else float(b.meio[1])


def _encontro(b: Barra, c: Barra) -> float | None:
    """mm ao longo de `b`, desde a ponta dela, até o eixo de `c`."""
    x = b.d[0] * c.d[1] - b.d[1] * c.d[0]
    if abs(x) < 0.05:
        return None
    r = c.a - b.a
    return float((r[0] * c.d[1] - r[1] * c.d[0]) / x)


def _dentro(c: Barra, p) -> bool:
    t = float((p - c.a) @ c.d)
    return -PERTO < t < float(np.linalg.norm(c.b - c.a)) + PERTO


def _juntos(valores, L: float) -> list[float]:
    """Sem os repetidos das duas faces, e sem o nó a menos de 60 mm da ponta: é o montante do apoio."""
    return [0.0, *(v for v in _unicos(sorted(valores), 20.0) if 60.0 < v < L - 60.0), L]


def _pontas(faces, e) -> tuple[int, int]:
    """O ângulo entre o corte e o eixo em cada ponta, em graus: o da maior face que fecha a ponta."""
    saida = []
    s = np.vstack(faces) @ e
    for alvo in (s.min(), s.max()):
        maior, angulo = 0.0, 90
        for f in faces:
            n = px._normal(f)
            a = float(np.linalg.norm(n))
            if a < 1.0 or abs(float(f.mean(0) @ e) - alvo) > 0.25 * (s.max() - s.min()) or abs(float(n @ e)) < 0.17 * a or a <= maior:
                continue
            maior, angulo = a, round(math.degrees(math.asin(min(1.0, abs(float(n @ e)) / a))))
        saida.append(angulo)
    return tuple(saida)


def lida(o, peca) -> Lida | None:
    """A treliça de prumo lida do arquivo; None na que fica deitada (a do plano da cobertura) e nas outras peças."""
    if not isinstance(peca, px.Exata) or peca.elemento != pd.ESCADA or not peca.geometria.perfis or tp.nome(peca.geometria.peca) != tp.TRELICA:
        return None
    t = Lida(o, peca)
    return t if t.L > t.grossura and t.H > 2 * t.grossura and t.dos(BANZO) and t.dos(INFERIOR) and t.dos(MONTANTE) else None


# --- a folha ----------------------------------------------------------------------------------------------------------
def documento(o, marca: fb.Marca, t: Lida, ordem: int, cabecalho, notas_da_peca=(), **dados):
    from estructo.aplicacoes.metalica_desenho import _tabela
    peca = marca.peca
    f = _Folha(o.escala(marca.marca, 0) or _escala(ESCALAS_DE_PECA, (t.L, ELEVACAO_MM), (t.H, 300.0)))
    mm, u = f.mm, f.t
    oc = mv.Ocupado()
    f.em(0.0, 0.0)
    direita = np.array([1.0, 0.0, 0.0])
    da_alma = {id(b.corpo) for b in t.dos(MONTANTE, DIAGONAL)}
    ls = vs.vista([*(b.corpo for b in t.barras), *(c for _m, c, _f in t.chapas)], direita, Z, (), max(0.5, mv.QUADRO_MM * f.escala), ocultas=lambda c: id(c) in da_alma)
    ls = mv.sem_coladas([x for x in ls if not x.oculta or _na_mesa(t, x)], mv.JUNTO_MM * f.escala)
    mv.desenhar(f, ls)
    vistas = [[f.p(x.a), f.p(x.b)] for x in ls]
    for p, q in vistas:
        oc.reta(p, q)
    da_frente = _da_frente(t)
    for b in da_frente:
        if b.funcao != APOIO:
            _tracejar(f, N_EIXO, f.p(b.a), f.p(b.b), TRACO_PONTO)
            oc.reta(f.p(b.a), f.p(b.b))
    solida = _solida(t)
    planos = mt.planos_dos_cortes(solida)
    mt.marcas_dos_cortes(f, oc, planos, vistas)
    _circulos(f, oc, t, da_frente)
    outras: dict[tuple, str] = {}
    das_presilhas = {m for b in t.barras for m, _s in b.presilhas}
    for nome, c, _f in t.chapas:
        if nome not in das_presilhas:
            outras[tuple(round(float(c.caixa[0][i] + c.caixa[1][i]) / 2000, 2) for i in (0, 2))] = nome
    alturas = [p[1] for x in vistas for p in x]
    oc.caixa(-12.0 * u, min(alturas), -1.0 * u, max(alturas))            # o lugar das cotas das alturas
    for c, nome in sorted(outras.items()):
        mv.chamada_livre(f, oc, [nome], c, preferir=(0.4, 1.4 if c[1] > t.H / 2000 else -1.4), distancias=(5.0, 7.0, 9.5, 12.0, 15.0, 19.0))
    escritos, quantas = set(), Counter((round(float(b.meio[0])), round(float(b.meio[1]))) for b in t.barras)
    for b in da_frente:
        duas = quantas[round(float(b.meio[0])), round(float(b.meio[1]))] > 1
        nome = ("2 " if duas else "") + b.perfil
        if mt.perfil_na_barra(f, oc, f.p(b.a), f.p(b.b), b.meia / 1000, nome, 1.0 if b.funcao == BANZO else -1.0):
            escritos.add(b.perfil)
    ditas = set()
    for b in da_frente:
        if b.funcao in (BANZO, INFERIOR, DIAGONAL) and b.marca not in ditas and mt.inclinacao(f, oc, f.p(b.a), f.p(b.b), b.meia / 1000, b.funcao != DIAGONAL):
            ditas.add(b.marca)
    baixo, alto = min(p[1] for x in vistas for p in x), max(p[1] for x in vistas for p in x)
    L, nos = t.L / 1000, [v / 1000 for v in t.nos()]
    y = baixo - 4.3 * u
    mv.corrente(f, nos, y - 2.0 * u, pes=dict.fromkeys(nos, y))
    mv.corrente(f, [0.0, L], y - 5.2 * u, pes=dict.fromkeys((0.0, L), y))
    f.acumuladas([1000 * v for v in nos], 1000 * y, 7.4)
    de_cima, y = [v / 1000 for v in t.nos_de_cima()], alto + 4.3 * u
    mv.corrente(f, de_cima, y + 2.0 * u, pes=dict.fromkeys(de_cima, y))
    dos_banzos = [b.corpo.caixa for b in t.barras if b.funcao != APOIO]
    topo = max(float(c[1][2]) for c in dos_banzos) / 1000
    f.cota((-3.0 * u, baixo), (-3.0 * u, topo), (-1.0, 0.0), 5.2 * u, 0.0, texto=_mm(1000 * (topo - baixo)))
    if (na_ponta := max((float(c[1][2]) for c in dos_banzos if c[0][0] < 50.0 and c[1][2] - c[0][2] < 1.5 * t.H and c[1][0] < t.L / 4), default=0.0)) and 1000 * topo - na_ponta > 20.0:
        f.cota((-3.0 * u, baixo), (-3.0 * u, na_ponta / 1000), (-1.0, 0.0), 2.0 * u, 0.0, texto=_mm(na_ponta - 1000 * baixo))
    eixos = t.tercas(o.edificio)
    mt.de_cima(f, _solida(t, True), f.caixa()[1] - 4.0 * u, eixos, t.L)
    # os quadros
    x0, y0 = f.caixa()[0], f.caixa()[1] - 5.0 * u
    fim, _fundo = _tabela(f, x0, y0, f"POSIÇÕES DE UMA {marca.marca}", (("POS.", 12), ("QUANT.", 16), ("BARRA", 30), ("PERFIL", 46), ("PT A PT (mm)", 24), ("CORTE (mm)", 22), ("PONTAS", 24),
                                                                       ("PRESILHAS, DESDE A PONTA (mm)", 62), ("kg/un.", 18), ("kg", 18)), _linhas(t))
    x1 = fim + 10.0 * u / 2
    n = Counter(c for _m, _c, c in t.chapas)
    linhas = [[o.f.chapas[c], str(q), c.texto("Ch "), c.aco, _dec(c.peso * q)] for c, q in sorted(n.items(), key=lambda i: fb.nu.ordem_da_marca(o.f.chapas[i[0]]))]
    fim, baixo_ = _tabela(f, x1, y0, f"CHAPAS DE UMA {marca.marca}", (("MARCA", 16), ("QUANT.", 16), ("CHAPA", 46), ("AÇO", 30), ("kg", 20)), linhas) if linhas else (x1, y0)
    desde = len(f.objetos)
    mt.cortes(f, SimpleNamespace(f=SimpleNamespace(chapas={m: m for m, _c, _f in t.chapas})), solida, planos, x1, baixo_ - 8.0 * u)
    faltam = [p for p in dict.fromkeys(b.perfil for b in t.barras) if p not in escritos]
    notas = ["Desenhada na posição em que fica na obra; medidas em mm.",
             "Comprimento de corte pela ponta mais comprida; pontas: ângulo entre o corte e o eixo da barra, desde a ponta da esquerda ou, no montante, de baixo.",
             "PT: encontro dos eixos da barra e dos banzos. Os triângulos dão a inclinação: nos banzos, em 1000 mm; nas diagonais, o comprimento do eixo da peça.",
             *([f"Perfil das barras sem ele escrito na elevação: {', '.join(faltam)}."] if faltam else []),
             *([f"Presilhas {', '.join(sorted(das_presilhas))} entre as duas cantoneiras, pelo meio delas, desde a mesma ponta."] if das_presilhas else []),
             *notas_da_peca]
    from estructo.aplicacoes import sapata_desenho as sd
    # as notas à direita dos cortes, na altura deles, onde sobra lugar na folha
    k, x2, y2 = 0, _fim_dos_cortes(f, desde) + 8.0 * u / 2, baixo_ - 8.0 * u
    f.texto(N_SUBTITULO, "NOTAS", (x2, y2), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    for i, nota in enumerate(notas, 1):
        for j, linha in enumerate(sd.quebrar(nota, max(50, int((f.caixa()[2] - x2) / mm / LETRA_MM)))):
            f.texto(N_QUADRO, (f"{i}. " if not j else "    ") + linha, (x2, y2 - (5.0 + 3.6 * k) * mm), alinhar="esquerda")
            k += 1
    cabecalho(f, marca, tp.TRELICA, f"ESCALA 1:{f.escala}   {_dec(peca.peso)} kg/conj" + (f"   TOTAL {_dec(marca.quantidade * peca.peso)} kg" if marca.quantidade > 1 else ""),
              x0, f.caixa()[3] + 7.0 * u)
    return _documento(f, marca.marca, CONJUNTOS, 1000 + ordem, marca=marca.marca, elemento_id=peca.elemento_id, pecas=[x.nome for x in marca.pecas], quantidade=marca.quantidade,
                      peso=round(peca.peso, 3), **dados)


LETRA_MM = 1.75                          # de papel: a largura média da letra das notas


def _fim_dos_cortes(f: _Folha, desde: int) -> float:
    return max((c[2] for x in f.objetos[desde:] if (c := dd.caixa_objeto(x)) is not None), default=f.caixa()[0])


def _na_mesa(t: Lida, x: vs.Linha) -> bool:
    """A linha encoberta que se mostra: a da barra da alma atrás da mesa do banzo; a da cantoneira de trás, não."""
    m = np.array([(x.a[0] + x.b[0]) / 2, (x.a[1] + x.b[1]) / 2])
    for c in t.dos(BANZO, INFERIOR):
        r = m - c.a
        if 0.0 < float(r @ c.d) < float(np.linalg.norm(c.b - c.a)) and abs(float(r[0] * c.d[1] - r[1] * c.d[0])) < c.meia - 1.0:
            return float(x.corpo.caixa[0][1] + x.corpo.caixa[1][1]) < 0.0
    return False


def _da_frente(t: Lida) -> list[Barra]:
    """Uma barra em cada lugar da elevação: das duas cantoneiras, a da frente, que é a de menor u (quem olha está do lado de s × v)."""
    saida: list[Barra] = []
    for b in sorted(t.barras, key=lambda b: b.lado):
        if all(np.linalg.norm(b.meio - c.meio) > 20.0 for c in saida):
            saida.append(b)
    return sorted(saida, key=lambda b: (b.funcao, float(b.meio[0])))


def _circulos(f: _Folha, oc: mv.Ocupado, t: Lida, da_frente) -> None:
    """A marca de cada barra num círculo junto dela; quando a de trás é outra peça, as duas."""
    for b in da_frente:
        nomes = list(dict.fromkeys(c.marca for c in sorted(t.barras, key=lambda c: c.lado) if np.linalg.norm(b.meio - c.meio) <= 20.0))
        r = (max(_largura(n, 2.0) for n in nomes) / 2 + 0.9) * f.mm
        normal, melhor = np.array([-b.d[1], b.d[0]]), None
        sinal = -1.0 if b.funcao == INFERIOR else 1.0
        for m in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74):
            for lado in (sinal, -sinal):
                c = np.array(f.p(b.a + m * (b.b - b.a))) + normal * lado * (b.meia / 1000 + r + 0.8 * f.mm)
                for passo in (b.d,) if len(nomes) == 1 or b.funcao in (BANZO, INFERIOR) else (normal * lado, b.d, -b.d):          # ao lado, acima ou abaixo
                    centros = [c + passo * 2.1 * r * k for k in range(len(nomes))]
                    peso = sum(oc.peso((x - r, y - r, x + r, y + r)) for x, y in centros) + abs(m - 0.5) * 0.1
                    if melhor is None or peso < melhor[0]:
                        melhor = peso, centros
        for nome, c in zip(nomes, melhor[1]):
            f.prim(N_MARCA, "Círculo", [tuple(c)], raio=r)
            f.texto(N_MARCA, nome, tuple(c), altura_mm=2.0)
            oc.caixa(c[0] - r, c[1] - r, c[0] + r, c[1] + r)


def _solida(t: Lida, com_apoios: bool = False) -> SimpleNamespace:
    """A treliça como `metalica_trelica` a lê para os cortes e para a vista de cima."""
    barras = [(SimpleNamespace(funcao=BANZO if b.funcao == APOIO else b.funcao, perfil=b.perfil), b.corpo) for b in t.barras if com_apoios or b.funcao != APOIO]
    return SimpleNamespace(barras=barras, chapas=[] if com_apoios else [c for _m, c, _f in t.chapas], dos=lambda *fs: [c for b, c in barras if b.funcao in fs])


NA_LISTA = {BANZO: "Banzo superior"}


def _linhas(t: Lida) -> list[list[str]]:
    por: dict[str, list[Barra]] = {}
    for b in t.barras:
        por.setdefault(b.marca, []).append(b)
    saida = []
    for marca, bs in sorted(por.items(), key=lambda i: fb.nu.ordem_da_marca(i[0])):
        b = bs[0]
        saida.append([marca, str(len(bs)), " e ".join(dict.fromkeys(NA_LISTA.get(x.funcao, x.funcao) for x in bs)), b.perfil, " / ".join(dict.fromkeys(_mm(round(x.pt)) for x in bs if x.pt)), _mm(b.corte),
                      f"{b.pontas[0]}° / {b.pontas[1]}°", _das_presilhas(b), _dec(b.peso), _dec(b.peso * len(bs))])
    return saida


def _das_presilhas(b: Barra) -> str:
    """«4 ch73: 130 + 3 × 224», as distâncias ao longo da barra."""
    if not b.presilhas:
        return ""
    s = [x for _m, x in b.presilhas]
    passos = np.diff(s)
    texto = _mm(round(s[0]))
    if len(passos):
        iguais = np.ptp(passos) < MESMA_DISTANCIA
        texto += f" + {len(passos)} × {_mm(round(float(passos.mean())))}" if iguais and len(passos) > 1 else "".join(f" + {_mm(round(float(p)))}" for p in passos)
    return f"{len(s)} {' e '.join(dict.fromkeys(m for m, _x in b.presilhas))}: {texto}"


__all__ = ["Lida", "documento", "lida"]
