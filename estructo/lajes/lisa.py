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
   juntos, com Md = o maior; faixa mais estreita que `lajes_negativo_pilar_largura_minima` (30 cm) se alarga até ela
   sobre as vizinhas menos armadas. É o que o TQS fez no ARN0003 do edifício de teste: uma faixa por linha da grelha (35 cm),
   ø20 junto do pilar e ø16 nas vizinhas.
   O agrupamento %M1/%M2 dos positivos (D-444) não serve aqui: com %M1 = 0,90 o M̄ da linha inteira fica 90 % do pico
   sobre o pilar (medido no Piso 1 do edifício de teste: 115 de 128 kN·m/m em 10 m de linha).
5. Armadura de cada faixa: flexão por metro (17.2, `dimensionamento.as_flexao`), mínima de armadura negativa
   ρs ≥ ρmín (Tabela 19.1), s ≤ mín(2h; 20 cm) e φ ≤ h/8 (20.1), bitola e série do escritório (D-960).
6. Comprimento: o maior entre ¼ do vão (o maior dos dois vãos da linha) + ℓb,nec além da face do pilar (como o
   TQS e o negativo de continuidade, D-1032; ARN0003: C = 600) e, do momento nulo do momento médio da faixa (`nervurada.perfil_momento_faixa`, `zona_negativa`), mais
   al = d (18.3.2.3.1, sem armadura transversal) e ℓb,nec (9.4.2.5, boa aderência) de cada lado, como o negativo sobre
   o capitel da nervurada (D-503 item 5); limitado à face de fora das vigas do contorno menos o cobrimento delas; com
   `lajes_negativo_submultiplo_usina`, cresce igualmente para os dois lados até o comprimento padrão (D-441).
   Pilares desalinhados (D-3023): dois pilares são da mesma fila quando a reta entre eles desvia no máximo 1:4 da linha
   (`DESALINHO`) ou até uma malha da grelha. Sem isso cada um armava a linha inteira até a face do painel e as faixas saíam em dobro. O pico e o trecho
   de m− da faixa procuram na seção do pilar e na do vizinho da fila, porque as barras dela passam a servir às duas.
7. Barras retas nas duas pontas (padrão do escritório para a maciça, D-960 item 3).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import partial

import numpy as np

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fx

NEGATIVA_PILAR = dm.NEGATIVA_PILAR
TOL = 1e-6
DESALINHO = 0.25          # desvio máximo da fila de pilares, por metro de distância entre eles (D-3023)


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
    apoio: tuple = ()               # m, a seção com os vizinhos da fila, onde se procura o pico (D-3023)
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


def _vizinhos(pilar: PilarInterno, pilares: list, ao_longo: int, malha: float) -> tuple:
    """(antes, depois): os pilares vizinhos na fila que corre no eixo `ao_longo` (0 = x, 1 = y), None sem vizinho. Da mesma
    fila: desvio até uma malha ou até `DESALINHO` × a distância entre os dois (D-3023); de vários, o mais próximo."""
    c, v = pilar.centro[ao_longo], pilar.centro[1 - ao_longo]

    def desvio(q):
        return abs(q.centro[1 - ao_longo] - v)
    fila = [q for q in pilares if q is not pilar and abs(q.centro[ao_longo] - c) > TOL
            and desvio(q) <= max(malha, 1e-3, DESALINHO * abs(q.centro[ao_longo] - c)) + TOL]

    def mais_perto(lado):
        return min(lado, key=lambda q: (round(abs(q.centro[ao_longo] - c) + desvio(q), 6), q.nome), default=None)
    return (mais_perto([q for q in fila if q.centro[ao_longo] < c]), mais_perto([q for q in fila if q.centro[ao_longo] > c]))


def _faixa_transversal(pilar: PilarInterno, pilares: list, painel, direcao: str, malha: float) -> tuple[float, float, list]:
    """Hipótese 2: (t0, t1) da linha do pilar na direção transversal às barras e os vizinhos da fila que a limitam."""
    k_t = 1 if direcao == "x" else 0
    t = pilar.centro[k_t]
    f0, f1 = painel.faces("y" if direcao == "x" else "x")
    antes, depois = _vizinhos(pilar, pilares, k_t, malha)
    t0 = 0.5 * (antes.centro[k_t] + t) if antes else f0
    t1 = 0.5 * (depois.centro[k_t] + t) if depois else f1
    return t0, t1, [q for q in (antes, depois) if q]


def _u_do_no(snap, no_id: str, k: int) -> float:
    no = snap.no(no_id)
    return no.x if k == 0 else no.y


def picos_na_linha(proc, painel, direcao: str, u0: float, u1: float, t0: float, t1: float,
                   malha: float, torcao=None, bases: dict | None = None, fora: tuple | None = None) -> list[fx.Faixa]:
    """Hipótese 3: o maior m− por metro (módulo) de cada alinhamento das barras em `direcao` com alinhamento em
    [t0, t1], nas estações com u em [u0 − malha, u1 + malha], envoltória de ELU. `torcao`
    (`wood_armer.TorcaoDaGrelha`): soma o |Mxy| da grelha, como o TQS (D-2466). `bases`
    (`esforcos.larguras_das_secoes`): o b que divide o momento de cada barra (D-2467). `fora`: só as barras fora
    deste trecho (a laje em volta do capitel, D-2900)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    k = 0 if direcao == "x" else 1
    picos: dict = {}
    lidas = []
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != painel.laje_id or es._direcao(b) != direcao:
            continue
        largura = float(b.largura_tributaria or 0.0)
        if largura <= 0:
            continue
        base = (bases or {}).get(b.id, largura)
        t = es._alinhamento(snap, b, direcao, painel)
        if not t0 - TOL <= t <= t1 + TOL:
            continue
        if fora and fora[0] < (_u_do_no(snap, b.no_i, k) + _u_do_no(snap, b.no_j, k)) / 2 < fora[1]:
            continue
        ests = cm.estacoes(snap, b.id)
        pontos = [cm.ponto_da_estacao(snap, e) for e in ests]
        usadas = [k_e for k_e, p in enumerate(pontos) if u0 - malha - TOL <= p[k] <= u1 + malha + TOL]
        if usadas:
            lidas.append((b, t, largura, base, ests, pontos, usadas))
    if not lidas or not elu:
        return []
    # ΣMy de cada combinação em todas as estações das barras, em bloco (no Modelo VI são dezenas de combinações por planta)
    mys = np.array(cm.esforco_nas_combinacoes(snap, proc.resultados, elu, [(q[0].id, q[4]) for q in lidas], 4))
    inicio = 0
    for b, t, largura, base, ests, pontos, usadas in lidas:
        mb = -mys[:, inicio:inicio + len(ests)][:, usadas].T                 # estações × combinações
        inicio += len(ests)
        tor = torcao.nas_combinacoes(b.id, elu, ests)[:, usadas].T if torcao is not None else np.zeros_like(mb)
        m = (tor - mb) / base                             # m− em módulo (tração em cima)
        k_e, k_c = divmod(int(np.argmax(m)), len(elu))
        atual = picos.get(t)
        if atual is None or m[k_e, k_c] > atual.m:
            p = pontos[usadas[k_e]]
            picos[t] = fx.Faixa(direcao, t, largura, float(m[k_e, k_c]), elu[k_c].nome, b.id, (p[0], p[1]),
                                float(mb[k_e, k_c]), torcao=float(tor[k_e, k_c]), base=0.0 if base == largura else base)
    return [picos[t] for t in sorted(picos)]


def _camada(md: float, painel, direcao: str, par: dm.ParametrosLaje, h: float | None = None) -> dm.Camada:
    """Hipótese 5: armadura negativa por metro. `h` (m): a altura da seção, se não for a da laje (capitel, D-2462)."""
    from estructo.vigas.parametros import rho_min_tabela
    h = h or painel.h
    ac = h * 1.0 * 1e4
    phi_max = h * 1000 / 8                          # 20.1
    s_max = min(2 * h, 0.20)                        # 20.1
    phi = min(par.bitolas)
    for _ in range(2):
        d = par.altura_util(h, phi, direcao) if par.camadas_tqs else h - par.cobrimento - phi / 2000   # D-2463
        cam = dm._camada(NEGATIVA_PILAR, direcao, dm.SUPERIOR, max(md, 0.0), h, d,
                         rho_min_tabela(par.fck) * ac, "Tabela 19.1: armadura negativa, ρs ≥ ρmín", s_max, phi_max, par)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    return cam


def comprimento(perfil, u0: float, u1: float, cam: dm.Camada, par: dm.ParametrosLaje, painel,
                submultiplo: bool = True, minimo_cm: int = 100, vao: float = 0.0,
                fracao_vao: float = 0.25, apoio: tuple | None = None) -> tuple[tuple, tuple, float]:
    """Hipótese 6: ((a, b) pontas da barra, (ua, ub) trecho de m− médio > 0, ℓb,nec) em m, na direção das barras. `apoio`: a
    seção com os vizinhos desalinhados da fila, de onde sai o trecho de m− (D-3023; None: a do pilar)."""
    from estructo.concreto import ancoragem as anc
    from estructo.lajes import nervurada as nv
    ua, ub = nv.zona_negativa(perfil, *(apoio or (u0, u1)))
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    razao = min(cam.as_necessaria / cam.as_efetiva, 1.0) if cam.as_efetiva > 0 else 1.0
    lb = anc.lb_nec(par.fck, cam.bitola, razao, 1.0, aco, True) / 1000.0
    a, b = ua - cam.d - lb, ub + cam.d + lb
    if vao > 0:                                      # D-1032: ¼ do vão + ℓb além da face do pilar
        a, b = min(a, u0 - fracao_vao * vao - lb), max(b, u1 + fracao_vao * vao + lb)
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


def _mais_aco(cam: dm.Camada) -> tuple:
    return cam.as_efetiva, cam.as_necessaria


def camada_da_linha(linha: fx.Faixa, painel, direcao: str, par: dm.ParametrosLaje, capitel: tuple, h: float,
                    em_volta: list[fx.Faixa]) -> dm.Camada:
    """D-2900: o negativo de uma linha da malha sobre o pilar com capitel de caixa `capitel` (x0, y0, x1, y1) e altura
    total `h`, como as faixas do TQS: a altura do capitel só vale dentro dele. A linha que passa ao lado leva a da laje; a
    que o cruza leva o maior aço entre o pico no pilar, com a altura do capitel, e o da laje logo depois da borda dele
    (`em_volta`, `picos_na_linha` com `fora`; a linha da malha dividida, que só existe no capitel, usa a da faixa em que está)."""
    t0, t1 = (capitel[1], capitel[3]) if direcao == "x" else (capitel[0], capitel[2])
    if not t0 - TOL <= linha.coord <= t1 + TOL:
        return _camada(linha.m, painel, direcao, par)
    no_pilar = _camada(linha.m, painel, direcao, par, h)
    na_borda = max((q.m for q in em_volta if abs(q.coord - linha.coord) <= max(q.base, q.largura) / 2 + TOL), default=0.0)
    if na_borda <= 0.0:
        return no_pilar
    return max(no_pilar, _camada(na_borda, painel, direcao, par), key=_mais_aco)


def bandas(picos: list[fx.Faixa], t0: float, t1: float, painel, direcao: str, par: dm.ParametrosLaje,
           largura_minima: float, da_linha=None) -> list[tuple[float, float, float, list]]:
    """Hipótese 4: [(t0, t1, Md, alinhamentos)] da linha do pilar, em faixas de arranjo constante:
    - cada alinhamento recebe o arranjo (bitola, s) do seu pico (cada um tem pelo menos o que pede);
    - alinhamentos vizinhos com o mesmo arranjo formam uma faixa;
    - faixa mais estreita que `largura_minima` (critério `lajes_negativo_pilar_largura_minima`, 30 cm como o TQS)
      se alarga até ela tomando metade de cada vizinha menos armada (a vizinha que ficaria estreita, ou que é mais
      armada, é absorvida com o arranjo da maior);
    - Md da faixa = o maior pico dos seus alinhamentos (o TQS arma uma faixa por linha da grelha, ARN0003).
    As faixas cobrem [t0, t1] sem vão: o limite entre duas é a borda da largura tributária do alinhamento.
    `da_linha`: a camada de um alinhamento, quando não é a do pico dele com a altura da laje (`camada_da_linha`)."""
    fs = sorted(picos, key=lambda f: f.coord)
    if not fs:
        return []
    grupos = []                     # [lo, hi, md, [faixas], arranjo]
    for k, f in enumerate(fs):
        cam = _camada(max(f.m, 0.0), painel, direcao, par) if da_linha is None else da_linha(f)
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

    def juntar(alvo, g):
        alvo[0], alvo[1] = min(alvo[0], g[0]), max(alvo[1], g[1])
        alvo[2] = max(alvo[2], g[2])
        alvo[3] = sorted(alvo[3] + g[3], key=lambda f: f.coord)
        if area(g) > area(alvo):
            alvo[4] = g[4]
        grupos.remove(g)
    # a faixa estreita mais armada primeiro: ela se alarga até a largura mínima tomando metade de cada vizinha (as
    # vizinhas encolhem; a que ficar estreita demais é absorvida). Juntar a faixa inteira espalhava o pico de um
    # alinhamento só por metros de borda (Piso 1 do edifício de teste: 5,5 m de ø10 c/10 por um pico de 35 cm)
    for _ in range(4 * len(grupos)):
        estreitas = [g for g in grupos if g[1] - g[0] < largura_minima - TOL]
        if len(grupos) <= 1 or not estreitas:
            break
        g = max(estreitas, key=lambda q: (area(q), -(q[1] - q[0])))
        k = grupos.index(g)
        esq = grupos[k - 1] if k > 0 else None
        dir_ = grupos[k + 1] if k + 1 < len(grupos) else None
        falta = largura_minima - (g[1] - g[0])
        lados = [q for q in (esq, dir_) if q is not None]
        parte = falta / len(lados)
        for q in lados:
            # a vizinha mais armada que ela já não cede: junta (fica o arranjo da maior)
            if area(q) >= area(g) - 1e-12 or (q[1] - q[0]) - parte < largura_minima - TOL:
                juntar(g, q)
            elif q is esq:
                q[1] -= parte
                g[0] = q[1]
            else:
                q[0] += parte
                g[1] = q[0]
    # o alargamento pode deixar lado a lado faixas de mesmo arranjo: viram uma só (D-2467, P7 da EST-OP-LAJES)
    for k in range(len(grupos) - 1, 0, -1):
        if grupos[k][4] == grupos[k - 1][4]:
            juntar(grupos[k - 1], grupos[k])
    for k, g in enumerate(grupos):                      # sem vão entre as faixas
        g[0] = t0 if k == 0 else grupos[k - 1][1]
    grupos[-1][1] = t1
    return [(g[0], g[1], g[2], g[3]) for g in grupos]


def vao_da_linha(pilar: PilarInterno, pilares: list, painel, direcao: str, malha: float) -> float:
    """O maior dos dois vãos da linha do pilar na direção das barras: até o pilar interno vizinho da mesma linha ou,
    sem ele, até o eixo da viga do contorno."""
    k_u = 0 if direcao == "x" else 1
    u = pilar.centro[k_u]
    e0, e1 = painel.eixos(direcao)
    antes, depois = _vizinhos(pilar, pilares, k_u, malha)
    return max(u - (antes.centro[k_u] if antes else e0), (depois.centro[k_u] if depois else e1) - u)


def faixas_sobre_pilares(proc, painel, pilares: list[PilarInterno], par: dm.ParametrosLaje, malha: float,
                         submultiplo: bool = True, minimo_cm: int = 100,
                         bitolas: tuple = (), largura_minima: float = 0.30, fracao_vao: float = 0.25,
                         ancoragem_vao: bool = True, bitola_minima: float = 0.0,
                         capiteis: tuple = (), torcao=None, bases: dict | None = None) -> list[FaixaPilar]:
    """As faixas do negativo sobre os pilares internos do painel (hipóteses do cabeçalho). `bitolas`: as do critério
    `lajes_negativo_pilar_bitolas` (vazio: as da laje); `bitola_minima` (mm, 0 = sem): critério
    `lajes_negativo_pilar_bitola_minima` (FR.5b). `capiteis`: ((polígono, h total), …) dos capitéis da laje maciça
    (D-2460); as linhas dentro do capitel do pilar têm o negativo dimensionado com a altura dele (D-2462: as faixas do
    TQS V25 sobre o capitel do P7 do EST-OP-LAJES vão de face a face dele com d = 22,5 cm na laje de 16 / capitel de
    26), que é a seção da face do pilar; as de fora, com a da laje (`camada_da_linha`, D-2900)."""
    from estructo.geometria import poligonos as pg
    import dataclasses
    from estructo.lajes import nervurada as nv
    if bitolas:
        par = dataclasses.replace(par, bitolas=tuple(bitolas))
    if bitola_minima > 0:     # FR.5b (procedimento França 9503, D-1169): ø mínimo sobre o pilar
        par = dataclasses.replace(par, bitolas=tuple(b for b in par.bitolas if b >= bitola_minima - 1e-9)
                                  or par.bitolas)
    saida = []
    for pil in pilares:
        x0, y0, x1, y1 = pil.caixa
        capitel = max(((float(hc), poli) for poli, hc in capiteis if float(hc) > painel.h
                       and pg.ponto_no_poligono(tuple(pil.centro), [tuple(q) for q in poli]) != pg.FORA),
                      key=lambda q: q[0], default=None)
        for d in ("x", "y"):
            u0, u1 = (x0, x1) if d == "x" else (y0, y1)
            t0, t1, vizinhos = _faixa_transversal(pil, pilares, painel, d, malha)
            # D-3023: a seção de apoio da faixa vai do pilar aos vizinhos desalinhados da fila
            k_u = 0 if d == "x" else 1
            w0, w1 = min([u0, *(q.caixa[k_u] for q in vizinhos)]), max([u1, *(q.caixa[k_u + 2] for q in vizinhos)])
            picos = picos_na_linha(proc, painel, d, w0, w1, t0, t1, malha, torcao, bases)
            k_t = 1 if d == "x" else 0
            vao = vao_da_linha(pil, pilares, painel, d, malha) if ancoragem_vao else 0.0
            da_linha = None
            if capitel is not None:
                h_cap, poli = capitel
                caixa = (min(x for x, _y in poli), min(y for _x, y in poli), max(x for x, _y in poli), max(y for _x, y in poli))
                # até os vizinhos desalinhados: fora deste capitel a altura é a da laje
                no_capitel = (caixa[k_u], caixa[k_u + 2])
                if (w0, w1) != (u0, u1):                 # nas linhas que cruzam o capitel, o pico com a altura dele é o do pilar
                    do_pilar = {f.coord: f for f in picos_na_linha(proc, painel, d, u0, u1, t0, t1, malha, torcao, bases)}
                    picos = [do_pilar.get(f.coord, f) if caixa[1 - k_u] - TOL <= f.coord <= caixa[3 - k_u] + TOL else f
                             for f in picos]
                em_volta = picos_na_linha(proc, painel, d, min(w0, no_capitel[0]), max(w1, no_capitel[1]), t0, t1, malha, torcao,
                                          bases, fora=no_capitel)
                da_linha = partial(camada_da_linha, painel=painel, direcao=d, par=par, capitel=caixa, h=h_cap,
                                   em_volta=em_volta)
            for a_t, b_t, md, fs in bandas(picos, t0, t1, painel, d, par, largura_minima, da_linha):
                cam = _camada(md, painel, d, par) if da_linha is None else max(map(da_linha, fs), key=_mais_aco)
                perfil = nv.perfil_momento_faixa(proc, painel, a_t, b_t, d)
                de, zn, lb = comprimento(perfil, u0, u1, cam, par, painel, submultiplo, minimo_cm, vao, fracao_vao, (w0, w1))
                zona = "pilar" if a_t - TOL <= pil.centro[k_t] <= b_t + TOL else "lateral"
                f = FaixaPilar(pil.nome, d, zona, a_t, b_t, u0, u1, cam, de, zn, lb, (w0, w1),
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


def faixas_de_borda(proc, painel, lado: str, pilares: list[PilarInterno], par: dm.ParametrosLaje, malha: float,
                    largura_minima: float = 1.00, fracao_vao: float = 0.25, ancoragem: bool = True,
                    dobra_viga_cm: int = 15, submultiplo: bool = True,
                    minimo_cm: int = 100, torcao=None,
                    bases: dict | None = None) -> list[tuple[FaixaPilar, am.PosicaoLaje]]:
    """L.7c1 (D-1031 item 8): o negativo de borda (sem continuidade) do painel da laje lisa, em faixas como a linha
    do pilar, no lugar de uma camada só com o pico da borda inteira (no Piso 1 do edifício de teste o pico junto dos
    pilares de canto armava os 20 m da borda com ø12,5 c/10):
    - alinhamentos perpendiculares à borda, pico de m− a até b/2 + uma malha do eixo da viga (como `esforcos`);
    - faixas de arranjo constante (`bandas`), largura mínima `lajes_faixas_largura_minima`, Md = o maior pico;
    - mínima da borda sem continuidade pelo critério `lajes_negativo_borda_minima` (ρmín como o TQS, D-1032), s ≤ mín(2h; 20 cm), φ ≤ h/8 (20.1);
    - comprimento: a dobra na viga e a reta até `fracao_vao` × o vão da borda à linha dos pilares internos (o vão do
      painel sem eles) + ℓb,nec além da face (D-1032), no comprimento padrão; ponta de dentro reta (D-960).
    HIPÓTESE (D-1169): o ø8 mínimo do procedimento França 9503 «mesmo em borda» não se aplica a estas faixas (seguem a
    mínima geral do negativo); fica para a calibração."""
    from estructo.concreto import ancoragem as anc
    from estructo.vigas.parametros import rho_min_tabela
    d = "y" if lado.startswith("y") else "x"
    k_u = 0 if d == "x" else 1
    ap = painel.apoios[lado]
    e0, e1 = painel.eixos(d)
    eixo = e0 if lado in ("x0", "y0") else e1
    t0, t1 = painel.faces("y" if d == "x" else "x")
    picos = picos_na_linha(proc, painel, d, eixo - ap.b / 2, eixo + ap.b / 2, t0, t1, malha, torcao, bases)
    if not picos:
        return []
    linhas = sorted({round(p.centro[k_u], 3) for p in pilares})
    vao = min((abs(u - eixo) for u in linhas), default=e1 - e0)
    h = painel.h
    ac = h * 1.0 * 1e4
    phi_max, s_max = h * 1000 / 8, min(2 * h, 0.20)

    def camada(md):
        phi = min(par.bitolas)
        for _ in range(2):
            d_c = par.altura_util(h, phi, d) if par.camadas_tqs else h - par.cobrimento - phi / 2000   # D-2463
            c = dm._camada(dm.NEGATIVA_BORDA, d, dm.SUPERIOR, max(md, 0.0), h, d_c,
                           par.minima_borda * rho_min_tabela(par.fck) * ac, dm._texto_minima_borda(par),
                           s_max, phi_max, par, lado=lado)
            if c.bitola == phi:
                break
            phi = c.bitola
        return c
    saida = []
    for a_t, b_t, md, fs in bandas(picos, t0, t1, painel, d, par, largura_minima):
        cam = camada(md)
        alem = max(fracao_vao * vao, painel.apoios[lado].alem_minimo)          # D-2919: ao lado de uma protendida
        lb = 0.0
        if ancoragem:
            razao = min(cam.as_necessaria / cam.as_efetiva, 1.0) if cam.as_efetiva > 0 else 1.0
            lb = anc.lb_nec(par.fck, cam.bitola, razao, 1.0, "CA-60" if par.fyk >= 600 else "CA-50", True) / 1000.0
            alem += lb
        dobra = max(am._cm(h - 2 * ap.cobrimento), int(dobra_viga_cm))
        reta = am._cm(ap.b - ap.cobrimento + alem)
        if submultiplo:
            reta += am.submultiplo_usina(dobra + reta, minimo_cm) - (dobra + reta)
        if lado in ("x0", "y0"):
            a = eixo - (ap.b / 2 - ap.cobrimento)
            b = a + reta / 100
            frac = 0.85
        else:
            b = eixo + (ap.b / 2 - ap.cobrimento)
            a = b - reta / 100
            frac = 0.15
        rep = a_t + 0.5 * (b_t - a_t)
        from estructo.lajes import nervurada as nv
        faixa = nv._faixa_da_regiao(d, a, b, a_t, b_t, cam.espacamento, rep, frac)
        faixa.lado, faixa.chave, faixa.parcial = lado, f"{lado}:{a_t:.3f}", True
        pos = am.PosicaoLaje(0, dm.NEGATIVA_BORDA, dm.SUPERIOR, d, cam.bitola, cam.espacamento, [dobra, reta, 0],
                             [faixa])
        f = FaixaPilar(f"borda {lado}", d, "borda", a_t, b_t, eixo - ap.b / 2, eixo + ap.b / 2, cam, (a, b),
                       (eixo, eixo), lb, avisos=[f"{dm.NEGATIVA_BORDA} {lado}: {x}" for x in cam.avisos])
        f.alinhamentos = fs
        saida.append((f, pos))
    return saida
