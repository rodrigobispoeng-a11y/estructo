"""O travejamento de dois perfis que trabalham juntos (MET.14l2h, pedido do Eng. Rodrigo de 01/01/2027): as chapas entre as costas da dupla cantoneira ou dos dois U, e a
chapa ou a cantoneira dobrada que passa por fora, de um perfil ao outro. Sem Qt.

Serve ao perfil duplo lançado como uma barra só e a dois perfis paralelos lançados à parte. As medidas são as da calculadora de travessas (D-4277) e as de partida da
D-4278; a resistência da barra e a da ligação não se verificam aqui.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.aco.fabricacao import comprimento_do_parafuso
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

CHAPA_ENTRE = 60.0               # mm ao longo da barra (D-3440)
ALEM_DO_CORDAO = 3.0             # mm, da chapa além da perna do filete (D-4277)
ESBELTEZ_DE_UM = 40.0            # de cada perfil entre duas peças (D-4277)
VAOS_MINIMOS = 3                 # NBR 8800, 5.3.6.1: duas ligações no vão
RENTE = 0.5                      # mm: o desencontro das duas faces que a peça ainda assenta
PARALELOS = 0.001                # seno
FACE_MINIMA = 20.0               # mm da face plana para a peça se apoiar nela sem que o usuário escolha; menos do que isso é a ponta de uma aba
PEDE_CUNHA, CUNHA = 0.05, 25.4 * 5 / 16               # a inclinação da mesa em que a porca não assenta com arruela plana, e mm da arruela em cunha da ASTM F436 (D-4277)
LONGE = 1.5                      # m entre dois perfis que ainda se travejam
CHAPAS = (6.3, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0)


@dataclass
class _Corpo:
    """Um dos dois perfis na seção, em mm: [(t, n)], de través e na normal das faces."""
    nome: str
    secao: list
    r: float                     # mm, o menor raio de giração de um perfil só

    def extremos(self, k: int) -> tuple[float, float]:
        return min(p[k] for p in self.secao), max(p[k] for p in self.secao)

    def face(self, sinal: int) -> tuple[float, float, float]:
        """(n, de, até) da face plana de cima (+1) ou de baixo (−1)."""
        n = self.extremos(1)[sinal > 0]
        ts = [p[0] for a, b in zip(self.secao, (*self.secao[1:], self.secao[0])) if abs(a[1] - n) < 0.05 and abs(b[1] - n) < 0.05 for p in (a, b)]
        return (n, min(ts), max(ts)) if ts else (n, 0.0, 0.0)

    def atras(self, sinal: int, ts) -> list[float]:
        """mm de material atrás da face em cada um dos `ts`."""
        from shapely.geometry import LineString, Polygon
        n, poligono, medidas = self.face(sinal)[0], Polygon(self.secao), []
        for t in ts:
            corte = poligono.intersection(LineString([(t, n + sinal), (t, n - sinal * 2000.0)]))
            partes = [c for c in getattr(corte, "geoms", [corte]) if not c.is_empty]
            medidas.append(max((c.length for c in partes if abs(max(sinal * q[1] for q in c.coords) - sinal * n) < 0.05), default=math.inf))
        return medidas

    def inclinada(self, sinal: int, t: float) -> float:
        """A inclinação da face de dentro, onde a porca assenta: a da mesa do U laminado."""
        a, b = self.atras(sinal, (t - 4.0, t + 4.0))
        return abs(a - b) / 8.0 if math.isfinite(a) and math.isfinite(b) else 0.0

    def fina(self, sinal: int) -> list[tuple[float, float]]:
        """Os trechos da face em que atrás dela só há a mesa ou a aba, sem a alma nem a curva: onde a porca cabe."""
        _n, de, ate = self.face(sinal)
        ts = np.arange(math.ceil(de) + 0.5, ate, 1.0)
        medidas = self.atras(sinal, ts)
        firmes = sorted(m for m in medidas if math.isfinite(m))                  # entre as pontas das mesas do U em pé não há material
        limite = 1.35 * firmes[len(firmes) // 2] if firmes else 0.0                     # a mesa do U engrossa para a alma
        saida: list[list[float]] = []
        for t, m in zip(ts, medidas):
            if math.isfinite(m) and m <= limite:
                if saida and t - saida[-1][1] < 1.01:
                    saida[-1][1] = t
                else:
                    saida.append([t, t])
        return [(a - 0.5, b + 0.5) for a, b in saida]


@dataclass
class _Par:
    """Os dois perfis num trecho: `O` no começo dele, no eixo; `T` de través, do primeiro para o segundo, e `N` para cima."""
    O: np.ndarray
    eixo: np.ndarray
    T: np.ndarray
    N: np.ndarray
    comprimento: float           # mm
    corpos: tuple[_Corpo, _Corpo]
    duplo: pf.Perfil | None      # do perfil lançado como uma barra só

    def p(self, x: float, t: float, n: float) -> np.ndarray:
        return self.O + (x * self.eixo + t * self.T + n * self.N) / 1000.0


def _raio_de_giracao(nome: str) -> float:
    from estructo.aco.secoes import secao
    s = secao(nome)
    return 1000 * (s.rmin_componente or s.rmin)


def _pares(obra) -> list[_Par]:
    ids = obra.x.pecas
    for i in ids:
        if pf.perfil(obra.de[i][0].nome).alturas:
            raise LigacaoInvalida(f"{obra.nome(i)} tem altura variável: o travejamento pede perfil de altura constante")
    if len(ids) == 1:
        p = pf.perfil(obra.de[ids[0]][0].nome)
        if p.forma not in (*pf.DE_COSTAS, "2LU"):
            raise LigacaoInvalida(f"{obra.nome(ids[0])} é um perfil só: escolha uma barra de perfil duplo ou dois perfis paralelos")
        saida = []
        for qs, inicio, eixo in gl._linhas(obra, ids[0]):  # noqa: SLF001
            a, b = sorted(qs[:2], key=lambda q: sum(u for u, _v in q.secao))
            T, N, fim = a.R[:, 1], a.R[:, 2], max(float((q.origem + q.s1 * eixo - inicio) @ eixo) for q in qs)
            r = _raio_de_giracao(a.nome)
            saida.append(_Par(inicio, eixo, T, N, 1000 * fim, tuple(_Corpo(obra.nome(ids[0]), gl._secao_mm(q), r) for q in (a, b)), p))  # noqa: SLF001
        return saida
    return [_dos_dois(obra, *ids[:2], um, outro) for um, outro in _linhas_iguais(obra, *ids[:2])]


def _linhas_iguais(obra, i: str, j: str) -> list[tuple]:
    """Cada linha da primeira peça com a da segunda que está ao lado dela."""
    de_j, saida = gl._linhas(obra, j), []  # noqa: SLF001
    for um in gl._linhas(obra, i):  # noqa: SLF001
        ao_lado = [(float(np.linalg.norm(np.cross(x[1] - um[1], um[2]))), k) for k, x in enumerate(de_j) if float(np.linalg.norm(np.cross(x[2], um[2]))) < PARALELOS]
        if not ao_lado:
            raise LigacaoInvalida(f"{obra.nome(i)} e {obra.nome(j)} não são paralelos")
        saida.append((um, de_j[min(ao_lado)[1]]))
    return saida


def _dos_dois(obra, i: str, j: str, um, outro) -> _Par:
    (qa, inicio, eixo), (qb, *_resto) = um, outro
    faixas = []
    for qs in (qa, qb):
        s = [float((q.origem + k * q.R[:, 0] - inicio) @ eixo) for q in qs for k in (q.s0, q.s1)]
        faixas.append((min(s), max(s)))
    de, ate = max(a for a, _b in faixas), min(b for _a, b in faixas)
    nomes = f"{obra.nome(i)} e {obra.nome(j)}"
    if ate - de < 0.10:
        raise LigacaoInvalida(f"{nomes} não correm lado a lado")
    a, b, O = qa[0], qb[0], inicio + de * eixo

    def no_plano(q, d) -> list[float]:
        return [1000 * float((q.origem + u * q.R[:, 1] + v * q.R[:, 2] - O) @ d) for u, v in q.secao]
    # de través: o eixo da seção do primeiro que aponta para o segundo
    eixos = [(a.R[:, 1], a.R[:, 2]), (a.R[:, 2], a.R[:, 1])]
    afastam = [abs(sum(f(no_plano(b, d)) - f(no_plano(a, d)) for f in (min, max))) for d, _n in eixos]
    T, N = eixos[0] if afastam[0] >= afastam[1] else eixos[1]
    if sum(f(no_plano(b, T)) - f(no_plano(a, T)) for f in (min, max)) < 0:
        T = -T
    if N[2] < -1e-6 or abs(N[2]) <= 1e-6 and (N[1], N[0]) < (0.0, 0.0):                         # «em cima» é para cima
        N = -N
    corpos = tuple(_Corpo(obra.nome(k), list(zip(no_plano(q, T), no_plano(q, N))), _raio_de_giracao(q.nome)) for k, q in ((i, a), (j, b)))
    vao = corpos[1].extremos(0)[0] - corpos[0].extremos(0)[1]
    if vao < 1.0:
        raise LigacaoInvalida(f"{nomes} se encostam ou se atravessam: o travejamento passa de um ao outro")
    if vao > 1000 * LONGE:
        raise LigacaoInvalida(f"{nomes} estão a {vao / 1000:.2f} m um do outro: longe demais para trabalharem juntos".replace(".", ","))
    return _Par(O, eixo, T, N, 1000 * (ate - de), corpos, None)


def _faces(par: _Par, v: dict) -> list[int]:
    """+1, a de cima; −1, a de baixo."""
    def serve(sinal: int, minima: float) -> bool:
        (na, a0, a1), (nb, b0, b1) = (c.face(sinal) for c in par.corpos)
        return abs(na - nb) <= RENTE and min(a1 - a0, b1 - b0) >= minima and (v["prender"] != lm.PARAFUSADA or all(any(t1 - t0 >= FACE_MINIMA for t0, t1 in c.fina(sinal)) for c in par.corpos))
    pedidas = {lm.EM_CIMA: (1,), lm.EMBAIXO: (-1,), lm.NAS_DUAS_FACES: (1, -1)}.get(v["face"])
    if pedidas is None:
        pedidas = tuple(s for s in (1, -1) if serve(s, FACE_MINIMA))
        if not pedidas:
            raise LigacaoInvalida("os dois perfis não têm faces planas no mesmo plano para a peça assentar: confira a altura e o giro deles")
    minima = FACE_MINIMA if v["prender"] == lm.PARAFUSADA else 2.0
    for s in pedidas:
        if not serve(s, minima):
            raise LigacaoInvalida(f"{'em cima' if s > 0 else 'embaixo'} os dois perfis não têm faces planas no mesmo plano para a peça assentar")
    return list(pedidas)


def _quantas(par: _Par, v: dict, no_fim: bool) -> list[float]:
    """mm, do começo do trecho ao meio de cada peça."""
    L, n = par.comprimento, int(v["quantidade"] or 0)
    recuo = v["recuo"]
    if not n:
        vaos = math.ceil(L / v["passo"] - 1e-9) if v["passo"] else None
        if vaos is None and par.duplo is not None and par.duplo.forma in pf.DE_COSTAS:
            from estructo.aco import monossimetricas as mono
            from estructo.aco.secoes import secao
            vaos = mono.ligacoes_minimas(secao(par.duplo.nome), L / 1000, L / 1000, L / 1000, True) + 1
        elif vaos is None:
            vaos = max(VAOS_MINIMOS, math.ceil(L / (ESBELTEZ_DE_UM * min(c.r for c in par.corpos)) - 1e-9))
        n = vaos + 1 if no_fim else max(1, vaos - 1)
    if recuo is None:
        recuo = v["comprimento"] / 2 if no_fim else L / (n + 1)
    if n == 1:
        return [L / 2 if v["recuo"] is None else recuo]
    if recuo < v["comprimento"] / 2 - 0.1 or (L - 2 * recuo) / (n - 1) < v["comprimento"] + 1.0:
        raise LigacaoInvalida(f"{n} peças de {v['comprimento']:.0f} mm não cabem no comprimento dos perfis".replace(".", ","))
    return [recuo + k * (L - 2 * recuo) / (n - 1) for k in range(n)]


def _comprida(par: _Par, v: dict, dobrada: bool) -> float:
    """mm ao longo da barra: a chapa por fora tão alta quanto a distância entre os eixos dos dois perfis, e a aba da cantoneira a que o furo pede (D-4278)."""
    if par.duplo is not None or dobrada:
        return CHAPA_ENTRE
    meios = [sum(c.extremos(0)) / 2 for c in par.corpos]
    return 10.0 * math.ceil(min(max(100.0, meios[1] - meios[0]), 400.0) / 10 - 1e-9)


def _bitola(v: dict, cabe) -> dict:
    """Com o diâmetro pedido ou, no automático, o maior que cabe."""
    for d in ((v["diametro"],) if v["diametro"] != lm.AUTOMATICO else ('7/8"', '3/4"', '5/8"', '1/2"')):
        if (r := cabe(gl._d({"diametro": d})[0])) is not None:  # noqa: SLF001
            return {"diametro": d, "classe": v["classe"], "lugar": r}
    raise LigacaoInvalida("a face dos perfis é estreita demais para o parafuso: diminua o diâmetro ou use a solda")


def _nas_filas(v: dict, n: int, d: float, comprimento: float, comeca: float = 0.0) -> list[float]:
    """mm, do meio da peça a cada fila de furos ao longo da barra; `comeca`: o que a dobra toma de um lado."""
    meio, borda = comeca / 2, gl._borda(d)  # noqa: SLF001
    if n == 1:
        sobra = (comprimento - comeca) / 2
    else:
        entre = (comprimento - comeca - 2 * borda) / (n - 1)
        sobra = borda if entre >= 3 * d - 0.1 else 0.0
    if sobra < lg.borda_minima(d) - 0.1:
        raise LigacaoInvalida(f"{n} fila{'s' if n > 1 else ''} de parafusos não cabe{'m' if n > 1 else ''} em {comprimento:.0f} mm: aumente a medida ao longo da barra")
    return [meio] if n == 1 else [meio + (k - (n - 1) / 2) * entre for k in range(n)]


def fazer(obra, v: dict, f) -> None:
    for k, par in enumerate(_pares(obra)):
        s = gl._numero(k)  # noqa: SLF001
        peca = v["peca"]
        if peca == lm.AUTOMATICO:
            peca = lm.ENTRE_AS_COSTAS if par.duplo is not None and par.duplo.forma in pf.DE_COSTAS else lm.CHAPA_POR_FORA
        if peca == lm.ENTRE_AS_COSTAS:
            _entre_as_costas(obra, dict(v), f, par, s)
        else:
            _por_fora(obra, dict(v), f, par, s, peca == lm.CANTONEIRA_DOBRADA)


def _entre_as_costas(obra, v: dict, f, par: _Par, s: str) -> None:
    if par.duplo is None or par.duplo.forma not in pf.DE_COSTAS:
        raise LigacaoInvalida("só a dupla cantoneira e os dois U pelas costas levam chapa entre as costas: use a chapa por fora ou a cantoneira dobrada")
    t, (baixo, cima) = par.duplo.folga, par.corpos[1].extremos(1)
    f.auto.update(espessura=t, comprimento=CHAPA_ENTRE)
    if v["espessura"] is not None and abs(v["espessura"] - t) > 0.05:
        raise LigacaoInvalida(f"o afastamento dos dois perfis é de {t:g} mm, e a chapa fica nele: deixe a espessura vazia ou troque o perfil pelo da outra chapa".replace(".", ","))
    v["comprimento"] = v["comprimento"] or CHAPA_ENTRE
    parafusada = v["prender"] == lm.PARAFUSADA
    f.auto["perna"] = lg.perna_minima(min(t, max(par.duplo.tw, par.duplo.tf)))
    perna = v["perna"] or f.auto["perna"]
    passa = 0.0 if parafusada else perna + ALEM_DO_CORDAO
    f.auto["largura"] = alto = cima - baixo + 2 * passa
    if v["largura"] and not parafusada and v["largura"] < cima - baixo + 2 * perna - 0.05:
        raise LigacaoInvalida(f"a chapa soldada passa das abas para o cordão ter apoio: use pelo menos {math.ceil(cima - baixo + 2 * perna - 0.05)} mm de través")
    alto = v["largura"] or alto
    contorno = gl._retangulo(-v["comprimento"] / 2, v["comprimento"] / 2, (baixo + cima - alto) / 2, (baixo + cima + alto) / 2)  # noqa: SLF001
    jogo, furos = None, []
    if parafusada:
        from estructo.aco.cantoneira_dupla import parafuso_padrao
        if v["diametro"] == lm.AUTOMATICO:
            padrao = parafuso_padrao(par.duplo.h)
            v["diametro"] = min(lm.DIAMETROS, key=lambda d: abs(gl._d({"diametro": d})[0] - padrao))  # noqa: SLF001
        f.auto["diametro"], f.auto["filas"] = v["diametro"], 1
        jogo, (d, furo) = v, gl._d(v)  # noqa: SLF001
        furos = [(x, (baixo + cima) / 2, furo) for x in _nas_filas(v, v["filas"] or 1, d, v["comprimento"])]
        gl._conferir_furos(f, contorno, furos, d)  # noqa: SLF001
    feitas, lugares = [], []
    for j, x in enumerate(_marcar(f, par, v, False)):
        f.chapa(f"TV{j + 1}{s}", par.p(x, 0.0, 0.0), par.eixo, par.N, contorno, t, v["aco"])
        feitas.append(f"TV{j + 1}{s}")
        lugares += [par.p(x + a, t / 2, b) for a, b, _o in furos]
    _prender(obra, v, f, s, feitas, lugares, par.T, jogo, ps.AO_LONGO)
    if f.vista is None:
        m = v["comprimento"]
        f.vista = gl.Vista(contorno, furos, [gl._retangulo(-m, m, baixo, cima)], "Chapa entre os perfis, de lado")  # noqa: SLF001


def _marcar(f, par: _Par, v: dict, no_fim: bool) -> list[float]:
    onde = _quantas(par, v, no_fim)
    f.auto.update(quantidade=len(onde), recuo=onde[0], passo=onde[1] - onde[0] if len(onde) > 1 else par.comprimento)
    return onde


def _prender(obra, v: dict, f, s: str, feitas: list, lugares: list, direcao, jogo, lados: str) -> None:
    if jogo is not None:
        f.parafusar(f"PF{s}", lugares, direcao, jogo)
        return
    for k, i in enumerate(obra.x.pecas):
        f.soldar(f"S{'' if len(obra.x.pecas) == 1 else 'AB'[k]}{s}", i, feitas, v, lados=lados)


def _por_fora(obra, v: dict, f, par: _Par, s: str, dobrada: bool) -> None:
    a, b = par.corpos
    faces = _faces(par, v)
    parafusada, separados = v["prender"] == lm.PARAFUSADA, par.duplo is None
    fina = min(pf.perfil(q[0].nome).tf for q in obra.de.values())
    meios = [sum(c.extremos(0)) / 2 for c in par.corpos]
    minima = max((meios[1] - meios[0]) / 40, 0.8 * fina if separados else 0.0)                      # D-4277
    f.auto["espessura"] = CHAPAS[0] if dobrada else next((c for c in CHAPAS if c >= minima - 1e-9), CHAPAS[-1])
    t = v["espessura"] = v["espessura"] or f.auto["espessura"]
    f.auto["comprimento"] = _comprida(par, v, dobrada)
    f.auto["perna"] = lg.perna_minima(min(t, max(max(q.tw, q.tf) for q in (pf.perfil(x[0].nome) for x in obra.de.values()))))
    jogo, perna = None, v["perna"] or f.auto["perna"]
    if parafusada and (ocos := [x for x, q in obra.de.items() if pf.vazio(pf.perfil(q[0].nome))]):
        raise LigacaoInvalida(f"{obra.nome(ocos[0])} é fechado, e a porca ficaria dentro dele: use a solda")
    if parafusada:
        f.auto["filas"] = 2 if separados and not dobrada else 1
        n = v["filas"] or f.auto["filas"]
        gramis = {}

        def cabe(d: float):
            """A linha de furos de cada perfil: no meio do trecho livre mais perto do outro."""
            borda, saida = lg.borda_minima(d), []
            for c, sinal_t in ((a, -1.0), (b, 1.0)):
                comuns = []
                for sinal in faces:
                    _n, de, ate = c.face(sinal)
                    comuns.append([(x, y) for x0, x1 in c.fina(sinal) if (y := min(x1 - d, ate - borda)) >= (x := max(x0 + d, de + borda)) - 0.01])
                livres = [(max(x0, y0), min(x1, y1)) for x0, x1 in comuns[0] for y0, y1 in comuns[-1] if min(x1, y1) >= max(x0, y0) - 0.01]
                if not livres:
                    return None
                x0, x1 = min(livres, key=lambda w, g=sinal_t: g * (w[0] + w[1]))
                saida.append((x0 + x1) / 2)
            return saida
        jogo = _bitola(v, cabe)
        gramis = jogo.pop("lugar")
        d, furo = gl._d(jogo)  # noqa: SLF001
        f.auto["diametro"] = jogo["diametro"]
        borda, comeca = gl._borda(d), t if dobrada else 0.0  # noqa: SLF001
        precisa = comeca + 2 * borda + (n - 1) * gl._acima(3 * d)  # noqa: SLF001
        f.auto["comprimento"] = max(f.auto["comprimento"], gl._acima(precisa))  # noqa: SLF001
        de, ate = gramis[0] - borda, gramis[1] + borda
    else:
        pontas = []
        for c, lado in ((a, 0), (b, 1)):                     # o cordão corre na face, dentro da ponta dela; na ponta de uma aba, a chapa vai rente
            lados = [c.face(x) for x in faces]
            larga = min(q[2] - q[1] for q in lados) >= FACE_MINIMA
            pontas.append((max(q[1] for q in lados) if lado == 0 else min(q[2] for q in lados), perna + ALEM_DO_CORDAO if larga else 0.0))
        de, ate = pontas[0][0] + pontas[0][1], pontas[1][0] - pontas[1][1]
    v["comprimento"] = v["comprimento"] or f.auto["comprimento"]
    f.auto["largura"] = ate - de
    if v["largura"] is not None:
        meio = (de + ate) / 2
        de, ate = meio - v["largura"] / 2, meio + v["largura"] / 2
    if de > a.extremos(0)[1] - 5.0 or ate < b.extremos(0)[0] + 5.0:
        raise LigacaoInvalida("a peça não chega aos dois perfis: aumente a medida de través")
    aba, c = v["aba"] if dobrada else 0.0, v["comprimento"]
    furos = [(x, y, furo) for x in _nas_filas(v, n, d, c, comeca) for y in gramis] if parafusada else []
    onde = _marcar(f, par, v, separados)
    feitas, todos = [], {}
    for sinal in faces:
        nivel, N = a.face(sinal)[0], sinal * par.N
        V = np.cross(N, par.eixo)                            # eixo × V = N
        y = 1.0 if V @ par.T > 0 else -1.0
        # a dobrada se dobra em x = 0, com a face de fora dela nos perfis
        contorno = [(float(x + (c / 2 if dobrada else 0.0)), float(w)) for x, w in gl._retangulo(-c / 2, c / 2, *sorted((y * de, y * ate)))]  # noqa: SLF001
        locais = [(float(x + (c / 2 if dobrada else 0.0)), float(y * w), o) for x, w, o in furos]
        if parafusada:
            gl._conferir_furos(f, contorno, locais, d)  # noqa: SLF001
        lugares = todos.setdefault(sinal, [])
        for j, x in enumerate(onde):
            chave = f"TV{j + 1}{'A' if sinal > 0 else 'B'}{s}"
            f.chapa(chave, par.p(x - (c / 2 if dobrada else 0.0), 0.0, nivel + (0.0 if dobrada else sinal * t / 2)), par.eixo, V, contorno, t, v["aco"], aba=aba)
            feitas.append(chave)
            lugares += [par.p(x + q, w, nivel + sinal * t) for q, w, _o in furos]
        if f.vista is None:
            perfis = [gl._retangulo(-1.0 * c, 2.0 * c if dobrada else c, *sorted((y * q0, y * q1))) for q0, q1 in (q.extremos(0) for q in par.corpos)]  # noqa: SLF001
            f.vista = gl.Vista(contorno, locais, perfis, "Cantoneira dobrada, de frente para os perfis" if dobrada else "Chapa, de frente para os perfis")
    if jogo is not None:
        cunha = any(c_.inclinada(sinal, y) > PEDE_CUNHA + 1e-3 for sinal in faces for c_, y in zip(par.corpos, gramis))
        if cunha:
            f.avisar("A mesa do U laminado é inclinada: use arruela em cunha (ASTM F436) do lado da porca. O comprimento do parafuso já conta com ela.")
        for sinal, lugares in todos.items():
            pega = t + max(c_.atras(sinal, [y])[0] for c_, y in zip(par.corpos, gramis)) + CUNHA if cunha else 0.0
            f.parafusar(f"PF{'A' if sinal > 0 else 'B'}{s}", lugares, -sinal * par.N, jogo, **({"comprimento": comprimento_do_parafuso(jogo["diametro"], pega)} if cunha else {}))
    else:
        _prender(obra, v, f, s, feitas, [], None, None, ps.TRES_LADOS)


def candidatas(edificio, ids, nova) -> list:
    """Uma por barra de perfil duplo escolhida e uma por dois perfis paralelos, cada um com o mais perto dele."""
    ja = {i for x in edificio.ligacoes_metalicas if x.tipo == lm.TRAVEJAMENTO for i in x.pecas}
    todas = ps.pecas(edificio)
    livres = [i for i in ids if i not in ja]
    duplos = [i for i in livres if (nomes := ps.perfis_da_peca(*todas[i])) and pf.perfil(nomes[0]).forma in (*pf.DE_COSTAS, "2LU")]
    saida, soltos = [nova([i]) for i in duplos], [i for i in livres if i not in duplos]
    if len(soltos) == 2:
        return [*saida, nova(soltos)]
    pares, retas = [], {}
    for i in soltos:
        try:
            q = gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.TRAVEJAMENTO, pecas=[i])).de[i][0]  # noqa: SLF001
        except (LigacaoInvalida, ValueError):
            continue
        retas[i] = q.origem, q.R[:, 0]
    for k, i in enumerate(retas):
        for j in list(retas)[k + 1:]:
            (p, d), (q, e) = retas[i], retas[j]
            if float(np.linalg.norm(np.cross(d, e))) > PARALELOS or float(np.linalg.norm(np.cross(q - p, d))) > 2 * LONGE:
                continue
            try:
                x = lm.LigacaoMetalica(tipo=lm.TRAVEJAMENTO, pecas=[i, j])
                par, = _pares(gl._Obra(edificio, x))  # noqa: SLF001
            except (LigacaoInvalida, ValueError):
                continue
            pares.append((par.corpos[1].extremos(0)[0] - par.corpos[0].extremos(0)[1], i, j))
    usados: set[str] = set()
    for _vao, i, j in sorted(pares):
        if not {i, j} & usados:
            usados |= {i, j}
            saida.append(nova([i, j]))
    return saida
