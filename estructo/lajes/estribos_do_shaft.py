"""CT.10 (D-2546): estribos da laje treliçada junto dos shafts, nos trechos em que o cortante passa de VRd1 (19.4.1): nas tiras
maciças ao lado deles, nas vigotas que eles cortam ou que passam ao lado e nas nervuras transversais (as das faces do shaft e as
dos blocos com calha mais perto). Sem Qt; kN, m.

Como nas faixas de cisalhamento do TQS (.FAT), o trecho é o da barra da grelha com V > VRd1. O cálculo do estribo é o das nervuradas
(`nervurada.estribos_da_faixa`: 19.4.2 e 17.4.2.2, modelo I; mínimo 17.4.1.1.1). O espaçamento e os ramos são os
do TQS, 10 a 20 cm (D-2548, contra a 18.3.3.2 nestas peças baixas); pelo critério, os da 18.3.3.2. Hipóteses:
- trechos a menos de d um do outro viram um só: uma fissura a 45° passaria entre os dois sem cruzar estribo;
- junto de viga vale o V a d da face (19.4.1), como nas vigotas; junto do shaft não há essa redução;
- a vigota (9 cm) leva grampos de 1 ramo, que abraçam a barra de baixo dela e são postos na fabricação;
- no arranjo padrão (D-2549, `grampos_do_shaft`), um grampo só, e no cruzamento de duas faixas só a transversal leva grampos;
- a nervura da face do shaft trabalha com o maciço encostado nela do lado de fora: a soma das linhas da grelha da faixa toda.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import SimpleNamespace

from estructo.lajes import grampos_do_shaft as gs
from estructo.lajes import nervurada as nv

TUDO, SEM_TRANSVERSAIS, SO_AVISO = ("Tiras, vigotas e nervuras transversais (TQS)", "Só tiras e vigotas", "Só o aviso")
COMO_TQS, PELA_NORMA = ESPACAMENTOS = ("Como o TQS (10 a 20 cm)", "Pelo limite da norma (0,6·d)")      # D-2548
UM_GRAMPO, POR_TRECHO = ARRANJOS = ("Um grampo só, sem cruzamentos", "Um estribo por trecho (TQS)")      # D-2549
OPCOES = (TUDO, SEM_TRANSVERSAIS, SO_AVISO)
EPS = 1e-6                          # m: a estação da ponta da barra, para dentro dela (o V tem salto no nó)
VIZINHO = 0.10                      # m: folga (cabe uma nervura da calha) até a qual o maciço solto é da nervura ao lado
FOLGA_ENTRE_JOGOS = 0.05            # m: do último estribo de um trecho ao primeiro do seguinte (D-2548)
ENCOSTA = 2e-3                      # m: folga entre duas faixas que se tocam


@dataclass(frozen=True)
class Opcoes:
    """Os critérios: onde armar (`OPCOES`), os ramos, as bitolas (mm) e o menor espaçamento (m) dos estribos das nervuradas."""
    onde: str = TUDO
    ramos: str = nv.RAMOS_AUTOMATICO
    bitolas: tuple = nv.ESTRIBO_BITOLAS
    s_min: float = nv.ESTRIBO_S_MIN
    espacamento: str = COMO_TQS          # D-2548
    arranjo: str = POR_TRECHO            # D-2549

    @property
    def como_tqs(self) -> bool:
        return self.espacamento == COMO_TQS

    @property
    def simples(self) -> bool:
        return self.arranjo == UM_GRAMPO


@dataclass
class Linha:
    """As barras da grelha da laje no mesmo alinhamento, com a mesma seção."""
    coord: float
    b: float
    h: float
    calha: bool                     # nervura transversal (seção T) dos blocos com calha
    barras: dict = field(default_factory=dict)          # id → (início, fim) m, ao longo dela
    perfil: list = field(default_factory=list)          # [(u, |V| de ELU em kN)]


@dataclass
class _Peca:
    """O que `nervurada.estribos_da_faixa` lê e escreve de uma faixa."""
    direcao: str
    faixa: float
    d: float
    vrd1: float
    v: float
    arranjo: object
    avisos: list = field(default_factory=list)
    estribos: list = field(default_factory=list)
    b_barras: float = 0.0


def linhas(proc, laje_id: str, direcao: str) -> list[Linha]:
    """As linhas da grelha da laje na `direcao`, com o cortante de ELU de cada barra ao longo delas."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes.esforcos import _direcao
    snap, k = proc.snapshot, 0 if direcao == "x" else 1
    secoes = {s.id: s for s in snap.secoes}
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    achadas: dict = {}
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != laje_id or _direcao(b) != direcao:
            continue
        p, q = ((n.x, n.y) for n in (snap.no(b.no_i), snap.no(b.no_j)))
        s = secoes[b.secao_id]
        dims = dict(s.dimensoes)
        if abs(p[1 - k] - q[1 - k]) > 1e-3 or "h" not in dims:       # barra inclinada do canto
            continue
        chave = (round(p[1 - k], 3), round(float(dims.get("bw_inferior", dims.get("b", 0.0))), 4), round(float(dims["h"]), 4),
                 s.forma == "T_nervura")
        lin = achadas.setdefault(chave, Linha(*chave))
        a, z = sorted((p[k], q[k]))
        lin.barras[b.id] = (a, z)
        for e in cm.estacoes(snap, b.id):
            vz = {caso: float(cm.esforcos_na_estacao(snap, proc.resultados[caso], e)[2]) for caso in casos}
            u = min(max(cm.ponto_da_estacao(snap, e)[k], a + EPS), z - EPS)
            lin.perfil.append((u, max((abs(sum(f * vz[caso] for caso, f in c.parcelas)) for c in elu), default=0.0)))
    for lin in achadas.values():
        lin.perfil.sort()
    return sorted(achadas.values(), key=lambda x: (x.coord, x.b))


def faixa_da_nervura(todas: list[Linha], retangulo, k: int, vazios=()) -> tuple[list[Linha], float, float, float, float]:
    """([linhas], t0, t1, b, h): as linhas da grelha que são a nervura transversal da face do shaft (`retangulo`, ao longo da
    coordenada `k`), a faixa que elas cobrem, a largura (só a que é delas: a da nervura da calha que
    invade o retângulo é da calha) e a altura. O maciço que a grelha põe na mesma faixa ou encostado, do lado de
    fora do shaft, é parte dela; a nervura dos blocos com calha só entra com o eixo dentro do retângulo (senão ela passa inteira ao
    lado). O maciço encostado que não acompanha a nervura toda soma o esforço dele, mas não a largura (a favor da segurança)."""
    t0, t1 = min(q[1 - k] for q in retangulo), max(q[1 - k] for q in retangulo)
    u0, u1 = min(q[k] for q in retangulo), max(q[k] for q in retangulo)
    c = (t0 + t1) / 2
    faces = [(min(q[1 - k] for q in v), max(q[1 - k] for q in v)) for v in vazios if len(v) >= 3]
    piso = max((b for _a, b in faces if b <= t0 + 0.02 and c - b < 0.5), default=-math.inf)     # o shaft de cada lado
    teto = min((a for a, _b in faces if a >= t1 - 0.02 and a - c < 0.5), default=math.inf)
    escolhidas, restam = [], [x for x in todas if any(min(z, u1) - max(a, u0) > 0.01 for a, z in x.barras.values())]
    for x in list(restam):
        a, z = x.coord - x.b / 2, x.coord + x.b / 2
        if (t0 < x.coord < t1) if x.calha else (min(z, t1) - max(a, t0) > 1e-3):
            escolhidas.append(x)
            restam.remove(x)
    if escolhidas:
        t0, t1 = min(x.coord - x.b / 2 for x in escolhidas), max(x.coord + x.b / 2 for x in escolhidas)
    cresceu = bool(escolhidas)
    while cresceu:
        cresceu = False
        for x in [x for x in restam if not x.calha]:
            a, z = x.coord - x.b / 2, x.coord + x.b / 2
            if a < piso - ENCOSTA or z > teto + ENCOSTA or not (abs(z - t0) <= ENCOSTA or abs(a - t1) <= ENCOSTA):
                continue
            if sum(max(min(f, u1) - max(i, u0), 0.0) for i, f in x.barras.values()) < 0.9 * (u1 - u0):
                continue
            escolhidas.append(x)
            restam.remove(x)
            t0, t1, cresceu = min(t0, a), max(t1, z), True
    h = min((x.h for x in escolhidas), default=0.0)
    b = t1 - t0
    if escolhidas:
        t0, t1 = max(t0, piso), min(t1, teto)
        fim, b = t0, 0.0                 # a união das larguras, sem contar duas vezes o que se sobrepõe
        for a, z in sorted((x.coord - x.b / 2, x.coord + x.b / 2) for x in escolhidas):
            b += max(min(z, t1) - max(a, fim), 0.0)
            fim = max(fim, min(z, t1))
        escolhidas += [x for x in restam if not x.calha and piso - ENCOSTA <= x.coord - x.b / 2 and x.coord + x.b / 2 <= teto + ENCOSTA
                       and (abs(x.coord + x.b / 2 - t0) <= ENCOSTA or abs(x.coord - x.b / 2 - t1) <= ENCOSTA)]
    return escolhidas, t0, t1, b, h


def _sem_armadura(x: Linha, par) -> float:
    """VRd1 (kN) do maciço da linha sem barras (19.4.1, ρ1 = 0)."""
    from estructo.lajes.trelicada import vrd1
    return vrd1(x.b, x.h - par.cobrimento - 0.005, 0.0, par.fck)


def faixas_das_nervuras(todas: list[Linha], retangulos, k: int, vazios, par) -> list[tuple]:
    """A `faixa_da_nervura` de cada uma das nervuras das faces dos shafts. O maciço que sobra na frente do shaft, entre as duas
    nervuras, não tem armadura própria: onde passa do VRd1 sem armadura, o esforço dele vai para a mais próxima, sem dar largura."""
    saida = [faixa_da_nervura(todas, r, k, vazios) for r in retangulos]
    bordas = [[(t0, t1)] for _ls, t0, t1, _b, _h in saida]
    trechos = [(min(q[k] for q in r), max(q[k] for q in r)) for r in retangulos]
    usadas = {id(x) for ls, *_ in saida for x in ls}
    soltas = [x for x in todas if not x.calha and id(x) not in usadas
              and max((v for _u, v in x.perfil), default=0.0) > _sem_armadura(x, par) + 1e-9]
    while soltas:
        perto = []
        for x in soltas:
            a, z = x.coord - x.b / 2, x.coord + x.b / 2
            for i, (u0, u1) in enumerate(trechos):
                if saida[i][0] and any(min(f, u1) - max(c, u0) > 0.01 for c, f in x.barras.values()):
                    folga = min(max(a - t1, t0 - z, 0.0) for t0, t1 in bordas[i])
                    if folga <= VIZINHO:
                        perto.append((max(a - saida[i][2], saida[i][1] - z, 0.0), i, x))
        if not perto:
            break
        _f, i, x = min(perto, key=lambda q: q[:2])
        saida[i][0].append(x)
        bordas[i].append((x.coord - x.b / 2, x.coord + x.b / 2))
        soltas = [y for y in soltas if y is not x]
    return saida


def macicos_sem_peca(lp, proc, par, shafts, alcance: float) -> list[str]:
    """Os avisos dos maciços transversais junto dos shafts que não entraram em nervura nenhuma, ou que passam da ponta dela, e têm
    V > VRd1 sem armadura (19.4.1, ρ1 = 0): nada ali fica sem conferir."""
    dn = "y" if lp.trelicada.direcao == "x" else "x"
    k = 0 if dn == "x" else 1
    faces = [(min(q[1 - k] for q in v), max(q[1 - k] for q in v)) for v in shafts]
    ao_longo = [(min(q[k] for q in v), max(q[k] for q in v)) for v in shafts]
    todas = linhas(proc, lp.laje_id, dn)
    rs = lp.nervuras_aberturas
    ponta = lp.trelicada.secao.bw / 2 + 2e-3         # da ponta da nervura ao eixo da vigota: já é a vigota
    donas: dict = {}
    for r, (ls, *_) in zip(rs, faixas_das_nervuras(todas, rs, k, lp.vazios_laje, par)):
        for x in ls:
            donas.setdefault(id(x), []).append((min(q[k] for q in r), max(q[k] for q in r)))
    avisos = []
    for x in todas:
        if x.calha or not _perto(faces, x.coord, x.coord, alcance):
            continue
        fora = [v for u, v in x.perfil if any(a - alcance < u < z + alcance for a, z in ao_longo)
                and not any(u0 - ponta <= u <= u1 + ponta for u0, u1 in donas.get(id(x), ()))]
        v, r1 = max(fora, default=0.0), _sem_armadura(x, par)
        if v > r1 + 1e-9:
            avisos.append(f"maciço junto do shaft em {'y' if dn == 'x' else 'x'} = {x.coord:.2f} m: cortante V = {v:.2f} kN > VRd1 = "
                          f"{r1:.2f} kN (19.4.1), sem nervura que o arme")
    return avisos


def recortar(perfil: list, u0: float, u1: float, d0: float = 0.0, d1: float = 0.0) -> list:
    """O perfil entre `u0` e `u1`; `d0` e `d1` (m): a distância da face de viga em que vale o V a d dela (19.4.1)."""
    pts = [(u, v) for u, v in perfil if u0 - EPS <= u <= u1 + EPS]
    for face, d in ((u0, d0), (u1, d1)):
        longe = [p for p in pts if abs(p[0] - face) >= d - EPS]
        if d > 0 and longe:
            v_d = min(longe, key=lambda p: abs(p[0] - face))[1]
            pts = [(u, min(v, v_d)) if abs(u - face) < d - EPS else (u, v) for u, v in pts]
    return pts


def barras_para_os_ramos(n: int, b: float, d: float, vd: float, fck: float, cobrimento: float, phi: float) -> int:
    """Quantas barras de baixo a faixa `b` precisa para os grampos, um em cada barra, respeitarem a distância entre ramos da
    18.3.3.2; VRd2 = 0,27·αv2·fcd·b·d (17.4.2.2)."""
    entre = nv.espacamento_dos_ramos(vd, 0.27 * (1 - fck / 250.0) * fck / 1.4 * 1000.0 * b * d, d)
    livre = b - 2 * cobrimento - phi / 1000.0
    return n if livre <= entre + 1e-9 else max(n, math.ceil(livre / entre - 1e-9) + 1)


def barras_dos_estribos(n: int, b: float, h: float, vd: float, par, phi: float, como_tqs: bool) -> int:
    """Barras de baixo da faixa que leva estribos: `n`, se a lista do TQS basta para o cortante (D-2548); senão as que os ramos pedem
    pela norma (`barras_para_os_ramos`)."""
    d = h - par.cobrimento - 0.005
    if como_tqs:
        p = _Peca("x", b, d, 0.0, vd, SimpleNamespace(n=n, phi=phi))
        nv.estribos_da_faixa(p, h, [(0.0, vd), (1.0, vd)], (0.0, math.inf), par.cobrimento, par.fck, como_tqs=True)
        if all(e.ok for e in p.estribos):
            return n
    return barras_para_os_ramos(n, b, d, vd, par.fck, par.cobrimento, phi)


def _centrar(e, livre: float, lim: float) -> None:
    """D-2548: teto(L/s) estribos (nos trechos curtos, um, como o TQS, que chega a pôr zero), centrados no trecho e dentro de
    `livre`–`lim`. A área por metro do trecho não fica abaixo da calculada; só sem lugar para todos o espaçamento aperta."""
    e.pecas = n = max(1, math.ceil(e.comprimento_regiao / e.s - 1e-3))
    if (n - 1) * e.s > lim - livre + 1e-9:
        e.s = math.floor((lim - livre) / (n - 1) * 100.0 + 1e-6) / 100.0
    meio, vao = 0.5 * (e.inicio + e.fim), (n - 1) * e.s
    primeiro = max(min(meio - vao / 2, lim - vao), livre)
    e.inicio, e.fim = primeiro - e.s / 2, primeiro + vao + e.s / 2


def estribar(direcao: str, coord: float, b: float, h: float, d: float, vrd1: float, barras: tuple, perfil: list, limites: tuple,
             par, opcoes: Opcoes, uma_barra: bool = False, transversais=(), cruzamentos: list | None = None,
             faixa: tuple | None = None) -> tuple[list, list]:
    """([FaixaEstribos], avisos) da peça b × h no eixo `coord`, um jogo por trecho com V > VRd1. `barras`: (n, φ mm) de baixo;
    `uma_barra`: grampos de 1 ramo (a vigota). No arranjo de um grampo só (D-2549), a tira ou a vigota passa às `transversais` o que
    cruza com elas, em `cruzamentos`; a nervura transversal, que ocupa a `faixa` (t0, t1), recebe."""
    zonas: list = []
    for de, ate, v in nv.trechos_acima(perfil, vrd1):
        if zonas and de - zonas[-1][1] < d:
            zonas[-1] = (zonas[-1][0], ate, max(v, zonas[-1][2]))
        else:
            zonas.append((de, ate, v))
    if opcoes.simples:
        if faixa is None:
            fora, passam = gs.separar(coord, b, zonas, limites, transversais, gs.espacamento(d, not opcoes.como_tqs))
            if cruzamentos is not None:
                cruzamentos += passam
        else:
            fora = [(*z, *limites) for z in gs.somar_cruzamentos(*faixa, b, zonas, perfil, limites, cruzamentos or [])]
        return gs.armar(direcao, coord, b, h, d, vrd1, 1 if uma_barra else barras[0], fora, par, not opcoes.como_tqs)
    # smáx = 0,6·d (18.3.3.2) nas peças baixas fica abaixo do espaçamento de execução do critério: vale o da norma
    s_min = min(opcoes.s_min, math.floor(60.0 * d + 1e-6) / 100.0)
    saida, avisos = [], []
    livre = limites[0]                   # até onde vão os estribos já postos
    for i, (de, ate, v) in enumerate(zonas):
        lim = zonas[i + 1][0] if i + 1 < len(zonas) else limites[1]
        # sem escolha do TQS que baste para o cortante, o trecho fica com o cálculo da norma (D-2548)
        for como_tqs in (True, False) if opcoes.como_tqs else (False,):
            p = _Peca(direcao, b, d, vrd1, v, SimpleNamespace(n=1 if uma_barra else barras[0], phi=barras[1]))
            nv.estribos_da_faixa(p, h, [(de, v), (max(ate, de + EPS), v)], (de, math.inf), par.cobrimento, par.fck,
                                 nv.RAMOS_1 if uma_barra else opcoes.ramos, opcoes.bitolas, s_min, como_tqs=como_tqs)
            if all(e.ok for e in p.estribos):
                break
        for e in p.estribos:
            if uma_barra or barras[0] < 2:
                e.avisos = [a for a in e.avisos if "2 ramos não serve" not in a]
            e.afastado = True
            if e.como_tqs:
                _centrar(e, livre, lim)
                livre = e.inicio + (e.quantidade - 0.5) * e.s + FOLGA_ENTRE_JOGOS
                saida.append(nv.FaixaEstribos(direcao, e.lado, [coord], e, b))
                avisos += e.avisos
                continue
            # o último não passa do fim da peça (nem entra no trecho seguinte): o jogo recua, e só sem espaço atrás aperta
            recuo = min(max(e.inicio + (e.quantidade - 0.5) * e.s - lim, 0.0), max(e.inicio - livre, 0.0))
            e.inicio, e.fim = e.inicio - recuo, e.fim - recuo
            nv.caber_na_faixa(e, lim)
            livre = e.inicio + e.quantidade * e.s
            saida.append(nv.FaixaEstribos(direcao, e.lado, [coord], e, b))
            avisos += e.avisos + ([] if e.ok else [f"VSd = {v:.2f} kN: os estribos não bastam (17.4.2.2)"])
    return saida, avisos


def _perto(faces, a: float, z: float, alcance: float) -> bool:
    return any(a < t1 + alcance and z > t0 - alcance for t0, t1 in faces)


def das_tiras(lp, proc, par, opcoes: Opcoes, transversais=()) -> None:
    """Os estribos das tiras maciças (`lp.tiras_do_shaft`), em `lp.estribos_do_shaft`: cada tira com o V da linha mais carregada
    dela vezes o número de linhas, como a armadura de baixo (CT.9)."""
    if opcoes.onde == SO_AVISO:
        return
    por_direcao: dict = {}
    for t in lp.tiras_do_shaft:
        a, k = t.armadura, 0 if t.direcao == "x" else 1
        if a.vd <= a.vrd1 + 1e-9:
            continue
        ls = por_direcao.setdefault(t.direcao, linhas(proc, lp.laje_id, t.direcao))
        s0, s1 = t.vao
        minhas = [recortar(x.perfil, s0, s1) for x in ls if t.tira[0] < x.coord < t.tira[1] and x.b < t.tira[1] - t.tira[0] + 5e-3]
        minhas = [p for p in minhas if p]
        us = sorted({u for p in minhas for u, _v in p})
        perfil = [(u, len(minhas) * max(q[1] for p in minhas for q in nv.somar_perfis([(1.0, p)], (u,)) if q[0] == u)) for u in us]
        d = a.h - par.cobrimento - 0.005
        eixo = [p[k] for p in t.posicao.faixas[0].eixo]
        faixas, avisos = estribar(t.direcao, sum(t.tira) / 2, a.b, a.h, d, a.vrd1, (a.n_inf, a.phi_inf), perfil,
                                  (min(eixo), max(eixo)), par, opcoes, transversais=transversais, cruzamentos=lp.cruzamentos_do_shaft)
        lp.estribos_do_shaft += faixas
        a.estribada = (bool(faixas) or opcoes.simples) and not avisos
        a.avisos += [f"estribos: {x}" for x in avisos]


def das_vigotas(lp, proc, par, opcoes: Opcoes, shafts, alcance: float, transversais=()) -> None:
    """Os estribos das vigotas junto dos shafts (cortadas, ou a menos de `alcance` m) que passam de VRd1 sem a treliça colaborar."""
    if opcoes.onde == SO_AVISO or not shafts:
        return
    dim = lp.trelicada
    k = 0 if dim.direcao == "x" else 1
    faces = [(min(q[1 - k] for q in v), max(q[1 - k] for q in v)) for v in shafts]
    pior = [v for v in dim.vigotas if not v.cortante_ok and _perto(faces, v.coord, v.coord, alcance)]
    if not pior:
        return
    ls = linhas(proc, lp.laje_id, dim.direcao)
    d = dim.secao.h - par.cobrimento_da_vigota - dim.trelica.phi_inferior / 2000.0
    f0, f1 = lp.painel.faces(dim.direcao)
    for v in pior:
        ini, fim = (v.trecho[0], v.trecho[1]) if v.trecho is not None else (f0, f1)
        perfil = sorted(p for x in ls if abs(x.coord - v.linha_grelha) < 2e-3 for p in x.perfil)
        perfil = recortar(perfil, ini, fim, d if abs(ini - f0) < 0.01 else 0.0, d if abs(fim - f1) < 0.01 else 0.0)
        if fim - ini <= 0.0:             # o shaft encosta na viga: não há vigota desse lado
            v.estribada, v.avisos = True, [a for a in v.avisos if not a.startswith("cortante V")]
            continue
        if not perfil:
            continue
        n, phi = v.adicional if v.adicional[0] else (1, dim.trelica.phi_inferior)
        faixas, avisos = estribar(dim.direcao, v.coord, dim.secao.bw, dim.secao.h, d, v.vrd1, (n, phi), perfil, (ini, fim), par,
                                  opcoes, uma_barra=True, transversais=transversais, cruzamentos=lp.cruzamentos_do_shaft)
        lp.estribos_do_shaft += faixas
        if not avisos:
            v.estribada, v.avisos = True, [a for a in v.avisos if not a.startswith("cortante V")]
        dim.avisos += [f"vigota em {v.coord:.2f} m: estribos: {a}" for a in avisos]
    # o aviso do cortante sai quando todos os trechos da vigota estão resolvidos
    boas = {f"vigota em {v.coord:.2f} m: " for v in pior} - {f"vigota em {v.coord:.2f} m: " for v in dim.vigotas if not v.cortante_ok}
    dim.avisos[:] = [a for a in dim.avisos if not (" cortante V = " in a and any(a.startswith(b) for b in boas))]


def _nervuras_das_faces(lp, proc, par) -> list[tuple]:
    """[(armadura, t0, t1, perfil, limites)] das nervuras transversais das faces dos shafts (`lp.nervuras_armadas`)."""
    if not lp.nervuras_armadas:
        return []
    dn = lp.nervuras_armadas[0].direcao
    k = 0 if dn == "x" else 1
    faixas = faixas_das_nervuras(linhas(proc, lp.laje_id, dn), lp.nervuras_aberturas, k, lp.vazios_laje, par)
    saida = []
    for a, r, (minhas, t0, t1, _b, _h) in zip(lp.nervuras_armadas, lp.nervuras_aberturas, faixas):
        u0, u1 = min(q[k] for q in r), max(q[k] for q in r)
        saida.append((a, t0, t1, recortar(nv.somar_perfis([(1.0, x.perfil) for x in minhas]), u0, u1), (u0, u1)))
    return saida


def _nervuras_dos_blocos(lp, proc, par, shafts, alcance: float) -> list[tuple]:
    """[(armadura, t0, t1, perfil, limites)] das nervuras transversais dos blocos com calha que passam junto dos shafts
    (`lp.nervuras_do_bloco`)."""
    if not shafts or not lp.nervuras_do_bloco:
        return []
    direcao = lp.nervura_do_bloco.direcao
    k = 0 if direcao == "x" else 1
    faces = [(min(q[1 - k] for q in v), max(q[1 - k] for q in v)) for v in shafts]
    ls = [x for x in linhas(proc, lp.laje_id, direcao) if x.calha]
    saida = []
    for n in lp.nervuras_do_bloco:
        a = n.armadura
        if not _perto(faces, n.coord, n.coord, alcance):
            continue
        d = a.h - par.cobrimento - 0.005
        # a ponta na viga começa na face dela, com o V a d
        ini, fim, d0, d1 = n.inicio, n.fim, 0.0, 0.0
        for p in lp.paineis_transversais:
            (e0, e1), (f0, f1) = p.eixos(direcao), p.faces(direcao)
            if abs(ini - e0) < 5e-3 and not p.apoios[p.lados_da_direcao(direcao)[0]].livre:
                ini, d0 = f0, d
            if abs(fim - e1) < 5e-3 and not p.apoios[p.lados_da_direcao(direcao)[1]].livre:
                fim, d1 = f1, d
        perfil = recortar(sorted(q for x in ls if abs(x.coord - n.coord) < 0.01 for q in x.perfil), ini, fim, d0, d1)
        if perfil:
            saida.append((a, n.coord - a.b / 2, n.coord + a.b / 2, perfil, (ini, fim)))
    return saida


def _estribar_transversais(lp, pecas, par, opcoes: Opcoes) -> None:
    for a, t0, t1, perfil, limites in pecas:
        # pelo perfil também: a barra da ponta, com o meio fora do trecho, não entra no `vd` da peça, e é ela que leva os cruzamentos
        if a.vd <= a.vrd1 + 1e-9 and not nv.trechos_acima(perfil, a.vrd1):
            continue

        def jogos(n, a=a, t0=t0, t1=t1, perfil=perfil, limites=limites):
            return estribar(a.direcao or lp.nervura_do_bloco.direcao, (t0 + t1) / 2, a.b, a.h, a.h - par.cobrimento - 0.005, a.vrd1,
                            (n, a.phi_inf), perfil, limites, par, opcoes, cruzamentos=lp.cruzamentos_do_shaft, faixa=(t0, t1))
        faixas, avisos = jogos(a.n_inf)
        if avisos and opcoes.simples:        # os cruzamentos pedem mais linhas do que há barras: mais barras de baixo para elas (D-2549)
            for n in range(a.n_inf + 1, gs.linhas_que_cabem(a.b, par.cobrimento) + 1):
                mais, sem = jogos(n)
                if not sem:
                    a.n_inf, faixas, avisos = n, mais, sem
                    break
        lp.estribos_do_shaft += faixas
        if not avisos:
            a.estribada = True
            a.avisos = [x for x in a.avisos if "VRd1" not in x]
        a.avisos += [f"estribos: {x}" for x in avisos]


def das_nervuras(lp, proc, par, opcoes: Opcoes) -> None:
    """Os estribos das nervuras transversais das faces dos shafts."""
    if opcoes.onde == TUDO:
        _estribar_transversais(lp, _nervuras_das_faces(lp, proc, par), par, opcoes)


def das_transversais(lp, proc, par, opcoes: Opcoes, shafts, alcance: float) -> None:
    """Os estribos das nervuras transversais dos blocos com calha que passam junto dos shafts."""
    if opcoes.onde == TUDO:
        _estribar_transversais(lp, _nervuras_dos_blocos(lp, proc, par, shafts, alcance), par, opcoes)


def avisos_de_cruzamento(lp, par) -> list[str]:
    """D-2549: nenhum grampo pode atravessar o de outra direção; onde o arranjo não consegue evitar, avisa."""
    return [f"grampos junto do shaft se cruzam em {f.direcao} = {f.estribo.inicio:.2f} m com os de {g.direcao} = {g.estribo.inicio:.2f} m: rever"
            for f, g in gs.cruzados(lp.estribos_do_shaft, par.cobrimento)]


def transversais_do_shaft(lp, proc, par, opcoes: Opcoes, shafts, alcance: float) -> list:
    """As nervuras transversais que levam os grampos dos cruzamentos (D-2549): só as que já têm trecho com V > VRd1. Nas outras, a tira
    ou a vigota passa com os grampos dela."""
    if not opcoes.simples or opcoes.onde != TUDO:
        return []
    return [gs.Transversal(t0, t1, *limites) for a, t0, t1, perfil, limites in
            (*_nervuras_das_faces(lp, proc, par), *_nervuras_dos_blocos(lp, proc, par, shafts, alcance)) if nv.trechos_acima(perfil, a.vrd1)]
