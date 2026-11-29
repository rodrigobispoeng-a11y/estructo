"""Laje lisa maciça: negativo sobre os pilares internos (L.7c1, 29/11/2026; hipóteses na D-1031). Sem Qt; kN·m/m, m.

Achado da comparação de aço com o TQS (D-1030, edifício EST-TESTE-VALIDACAO): a laje lisa de 20 cm do Piso 1 saía
sem nenhum negativo nas linhas dos pilares internos sem viga (P7, P8, P9); o TQS arma essas linhas com faixas de ø8 a
ø20. Regra adotada (as hipóteses conservadoras da D-1031):

1. Pilar interno: pilar que apoia a planta com o centroide dentro do painel maciço, longe das bordas (fora da faixa
   das vigas do contorno) e sem viga chegando (`puncao.do_modelo.vigas_no_pilar`).
2. Para cada pilar e cada direção das barras d, a seção de apoio é a do pilar (u0..u1, a projeção dele em d). Na
   direção transversal a linha do pilar vai até o meio da distância ao pilar interno vizinho da mesma fila ou, sem
   vizinho, até a face do painel (o pórtico equivalente da NBR 6118:2023 14.7.8 divide a linha de pilares do mesmo
   jeito; aqui o momento vem da grelha, 14.7.8 primeiro parágrafo).
3. Momento de cada alinhamento da malha na linha: o maior m− por metro das estações a até meia dimensão do pilar + uma
   malha do eixo dele, na envoltória de ELU (como o negativo de borda, `esforcos.momentos`).
4. Faixas de arranjo constante (`bandas`): cada alinhamento com o arranjo do seu pico; vizinhos de mesmo arranjo
   juntos, com Md = o maior; faixa mais estreita que `lajes_faixas_largura_minima` junta com a vizinha mais armada.
   O agrupamento %M1/%M2 dos positivos (D-444) não serve aqui: com %M1 = 0,90 o M̄ da linha inteira fica 90 % do pico
   sobre o pilar (medido no Piso 1 do edifício de teste: 115 de 128 kN·m/m em 10 m de linha).
5. Armadura de cada faixa: flexão por metro (17.2, `dimensionamento.as_flexao`), mínima de armadura negativa
   ρs ≥ ρmín (Tabela 19.1), s ≤ mín(2h; 20 cm) e φ ≤ h/8 (20.1), bitola e série do escritório (D-960).
6. Comprimento: do momento nulo do momento médio da faixa (`nervurada.perfil_momento_faixa`, `zona_negativa`), mais
   al = d (18.3.2.3.1, sem armadura transversal) e ℓb,nec (9.4.2.5, boa aderência) de cada lado, como o negativo sobre
   o capitel da nervurada (D-503 item 5); limitado à face de fora das vigas do contorno menos o cobrimento delas; com
   `lajes_negativo_submultiplo_usina`, cresce igualmente para os dois lados até o comprimento padrão (D-441).
7. Barras retas nas duas pontas (padrão do escritório para a maciça, D-960 item 3).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx

NEGATIVA_PILAR = dm.NEGATIVA_PILAR
TOL = 1e-6


@dataclass(frozen=True)
class PilarInterno:
    nome: str
    centro: tuple            # m
    caixa: tuple             # (x0, y0, x1, y1) m, a caixa do polígono do pilar


@dataclass
class FaixaPilar:
    """Uma faixa do negativo sobre um pilar interno numa direção das barras."""
    pilar: str
    direcao: str                    # direção das barras
    zona: str                       # "máximo" ou "demais"
    t0: float                       # m, faixa na direção transversal
    t1: float
    u0: float                       # m, o pilar na direção das barras
    u1: float
    camada: dm.Camada
    de: tuple = (0.0, 0.0)          # m, pontas da barra na direção das barras
    zona_negativa: tuple = (0.0, 0.0)    # m, trecho de m− médio > 0 da faixa
    lb_nec: float = 0.0             # m
    avisos: list = field(default_factory=list)
    alinhamentos: list = field(default_factory=list)     # `faixas.Faixa` (pico de cada alinhamento da faixa)

    @property
    def chave(self) -> str:
        return f"{self.pilar}:{self.direcao}:{self.t0:.3f}"


def pilares_internos(edificio, pav, painel) -> list[PilarInterno]:
    """Os pilares sem viga com o centroide dentro do painel, fora da faixa das vigas do contorno (hipótese 1)."""
    from estructo.geometria import poligonos as pg
    from estructo.puncao import do_modelo as pdm
    saida = []
    for p in sorted(edificio.pilares, key=lambda x: x.nome):
        sec = pdm.secao_do_pilar(edificio, pav, p)
        if sec is None:
            continue
        poli = [tuple(map(float, q)) for q in sec[0]]
        cx, cy = pg.centroide(poli)
        fx0, fx1 = painel.faces("x")
        fy0, fy1 = painel.faces("y")
        if not (fx0 + TOL < cx < fx1 - TOL and fy0 + TOL < cy < fy1 - TOL):
            continue
        if pdm.vigas_no_pilar(pav, poli):
            continue
        xs, ys = [q[0] for q in poli], [q[1] for q in poli]
        saida.append(PilarInterno(p.nome, (cx, cy), (min(xs), min(ys), max(xs), max(ys))))
    return saida


def _faixa_transversal(pilar: PilarInterno, pilares: list, painel, direcao: str, malha: float) -> tuple[float, float]:
    """Hipótese 2: (t0, t1) da linha do pilar na direção transversal às barras."""
    k_u, k_t = (0, 1) if direcao == "x" else (1, 0)
    u, t = pilar.centro[k_u], pilar.centro[k_t]
    f0, f1 = painel.faces("y" if direcao == "x" else "x")
    # mesma fila: os pilares cuja seção cruza a mesma seção de apoio (dentro de uma malha)
    fila = [q for q in pilares if q is not pilar and abs(q.centro[k_u] - u) <= max(malha, 1e-3)]
    antes = [q.centro[k_t] for q in fila if q.centro[k_t] < t - TOL]
    depois = [q.centro[k_t] for q in fila if q.centro[k_t] > t + TOL]
    t0 = 0.5 * (max(antes) + t) if antes else f0
    t1 = 0.5 * (min(depois) + t) if depois else f1
    return t0, t1


def picos_na_linha(proc, painel, direcao: str, u0: float, u1: float, t0: float, t1: float,
                   malha: float) -> list[fx.Faixa]:
    """Hipótese 3: o maior m− por metro (módulo) de cada alinhamento das barras em `direcao` com alinhamento em
    [t0, t1], nas estações com u em [u0 − malha, u1 + malha], envoltória de ELU."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    k = 0 if direcao == "x" else 1
    picos: dict = {}
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != painel.laje_id or es._direcao(b) != direcao:
            continue
        largura = float(b.largura_tributaria or 0.0)
        if largura <= 0:
            continue
        t = es._alinhamento(snap, b, direcao, painel)
        if not t0 - TOL <= t <= t1 + TOL:
            continue
        ests = cm.estacoes(snap, b.id)
        por_caso = {caso: cm.esforcos_nas_estacoes(snap, proc.resultados[caso], b.id, ests) for caso in casos}
        for k_e, e in enumerate(ests):
            p = cm.ponto_da_estacao(snap, e)
            if not u0 - malha - TOL <= p[k] <= u1 + malha + TOL:
                continue
            for c in elu:
                mb = -sum(f * float(por_caso[caso][k_e][4]) for caso, f in c.parcelas)
                m = -mb / largura                       # m− em módulo (tração em cima)
                atual = picos.get(t)
                if atual is None or m > atual.m:
                    picos[t] = fx.Faixa(direcao, t, largura, m, c.nome, b.id, (p[0], p[1]), mb)
    return [picos[t] for t in sorted(picos)]


def _camada(md: float, painel, direcao: str, par: dm.ParametrosLaje) -> dm.Camada:
    """Hipótese 5: armadura negativa por metro."""
    from estructo.vigas.parametros import rho_min_tabela
    h = painel.h
    ac = h * 1.0 * 1e4
    phi_max = h * 1000 / 8                          # 20.1
    s_max = min(2 * h, 0.20)                        # 20.1
    phi = min(par.bitolas)
    for _ in range(2):
        cam = dm._camada(NEGATIVA_PILAR, direcao, dm.SUPERIOR, max(md, 0.0), h, h - par.cobrimento - phi / 2000,
                         rho_min_tabela(par.fck) * ac, "Tabela 19.1: armadura negativa, ρs ≥ ρmín", s_max, phi_max, par)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    return cam


def comprimento(perfil, u0: float, u1: float, cam: dm.Camada, par: dm.ParametrosLaje, painel,
                submultiplo: bool = True, minimo_cm: int = 100) -> tuple[tuple, tuple, float]:
    """Hipótese 6: ((a, b) pontas da barra, (ua, ub) trecho de m− médio > 0, ℓb,nec) em m, na direção das barras."""
    from estructo.concreto import ancoragem as anc
    from estructo.lajes import nervurada as nv
    ua, ub = nv.zona_negativa(perfil, u0, u1)
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    razao = min(cam.as_necessaria / cam.as_efetiva, 1.0) if cam.as_efetiva > 0 else 1.0
    lb = anc.lb_nec(par.fck, cam.bitola, razao, 1.0, aco, True) / 1000.0
    a, b = ua - cam.d - lb, ub + cam.d + lb
    e0, e1 = painel.eixos(cam.direcao)
    la, lb_lado = painel.lados_da_direcao(cam.direcao)
    lim0 = e0 - (painel.apoios[la].b / 2 - painel.apoios[la].cobrimento)
    lim1 = e1 + (painel.apoios[lb_lado].b / 2 - painel.apoios[lb_lado].cobrimento)
    a, b = max(a, lim0), min(b, lim1)
    if submultiplo:
        reta = am._cm(b - a)
        extra = am.submultiplo_usina(reta, minimo_cm) - reta
        a -= (extra // 2) / 100
        b = a + (reta + extra) / 100
        if a < lim0 - TOL:                            # encostou no contorno: cresce só para o outro lado
            a, b = lim0, lim0 + (reta + extra) / 100
        if b > lim1 + TOL:
            b, a = lim1, max(lim1 - (reta + extra) / 100, lim0)
    return (a, b), (ua, ub), lb


def bandas(picos: list[fx.Faixa], t0: float, t1: float, painel, direcao: str, par: dm.ParametrosLaje,
           largura_minima: float) -> list[tuple[float, float, float, list]]:
    """Hipótese 4: [(t0, t1, Md, alinhamentos)] da linha do pilar, em faixas de arranjo constante:
    - cada alinhamento recebe o arranjo (bitola, s) do seu pico (cada um tem pelo menos o que pede);
    - alinhamentos vizinhos com o mesmo arranjo formam uma faixa;
    - faixa mais estreita que `largura_minima` (critério `lajes_faixas_largura_minima`) junta com a vizinha de
      maior armadura, até nenhuma sobrar estreita ou restar uma só;
    - Md da faixa = o momento da faixa distribuído na largura dela (Σ m·b / Σ b dos picos dos alinhamentos), como o
      TQS faz nas faixas e como a D-503 (item 2) sobre o capitel.
    As faixas cobrem [t0, t1] sem vão: o limite entre duas é a borda da largura tributária do alinhamento."""
    fs = sorted(picos, key=lambda f: f.coord)
    if not fs:
        return []
    grupos = []                     # [lo, hi, md, [faixas], arranjo]
    for k, f in enumerate(fs):
        cam = _camada(max(f.m, 0.0), painel, direcao, par)
        arr = (cam.bitola, cam.espacamento)
        lo = t0 if k == 0 else grupos[-1][1]
        hi = t1 if k == len(fs) - 1 else min(t1, max(lo, f.coord + f.largura / 2))
        if grupos and grupos[-1][4] == arr:
            g = grupos[-1]
            g[1], g[2] = hi, max(g[2], f.m)
            g[3].append(f)
        else:
            grupos.append([lo, hi, max(f.m, 0.0), [f], arr])

    def area(g):
        return dm.area_barra(g[4][0]) / g[4][1]
    while len(grupos) > 1:
        estreitas = [g for g in grupos if g[1] - g[0] < largura_minima - TOL]
        if not estreitas:
            break
        g = min(estreitas, key=lambda q: (q[1] - q[0], -area(q)))
        k = grupos.index(g)
        viz = [q for q in (grupos[k - 1] if k > 0 else None, grupos[k + 1] if k + 1 < len(grupos) else None) if q]
        alvo = max(viz, key=area)
        alvo[0], alvo[1] = min(alvo[0], g[0]), max(alvo[1], g[1])
        alvo[2] = max(alvo[2], g[2])
        alvo[3] = sorted(alvo[3] + g[3], key=lambda f: f.coord)
        if area(g) > area(alvo):
            alvo[4] = g[4]
        grupos.remove(g)
    return [(g[0], g[1], sum(max(f.m, 0.0) * f.largura for f in g[3]) / sum(f.largura for f in g[3]), g[3])
            for g in grupos]


def faixas_sobre_pilares(proc, painel, pilares: list[PilarInterno], par: dm.ParametrosLaje, malha: float,
                         submultiplo: bool = True, minimo_cm: int = 100,
                         bitolas: tuple = ()) -> list[FaixaPilar]:
    """As faixas do negativo sobre os pilares internos do painel (hipóteses do cabeçalho). `bitolas`: as do critério
    `lajes_negativo_pilar_bitolas` (vazio: as da laje)."""
    import dataclasses
    from estructo.lajes import nervurada as nv
    if bitolas:
        par = dataclasses.replace(par, bitolas=tuple(bitolas))
    saida = []
    for pil in pilares:
        x0, y0, x1, y1 = pil.caixa
        for d in ("x", "y"):
            u0, u1 = (x0, x1) if d == "x" else (y0, y1)
            t0, t1 = _faixa_transversal(pil, pilares, painel, d, malha)
            picos = picos_na_linha(proc, painel, d, u0, u1, t0, t1, malha)
            k_t = 1 if d == "x" else 0
            for a_t, b_t, md, fs in bandas(picos, t0, t1, painel, d, par, par.faixas_largura_minima):
                cam = _camada(md, painel, d, par)
                perfil = nv.perfil_momento_faixa(proc, painel, a_t, b_t, d)
                de, zn, lb = comprimento(perfil, u0, u1, cam, par, painel, submultiplo, minimo_cm)
                zona = "pilar" if a_t - TOL <= pil.centro[k_t] <= b_t + TOL else "lateral"
                f = FaixaPilar(pil.nome, d, zona, a_t, b_t, u0, u1, cam, de, zn, lb,
                               avisos=[f"{NEGATIVA_PILAR} {pil.nome} ({d}): {a}" for a in cam.avisos])
                f.alinhamentos = fs
                saida.append(f)
    return saida


def posicoes(faixas: list[FaixaPilar]) -> list[am.PosicaoLaje]:
    """`armacao.PosicaoLaje` retas (hipótese 7), distribuídas na largura de cada faixa, uma chave por faixa."""
    from estructo.lajes import nervurada as nv
    saida: list[am.PosicaoLaje] = []
    for f in faixas:
        cam = f.camada
        a, b = f.de
        rep = f.t0 + 0.7 * (f.t1 - f.t0)
        faixa = nv._faixa_da_regiao(f.direcao, a, b, f.t0, f.t1, cam.espacamento, rep, 0.12)
        faixa.chave = f.chave
        pos = am.PosicaoLaje(0, NEGATIVA_PILAR, dm.SUPERIOR, f.direcao, cam.bitola, cam.espacamento,
                             [0, am._cm(b - a), 0], [faixa])
        saida.append(pos)
    return saida
