"""Armadura das nervuras transversais dos shafts e reforço das aberturas da laje treliçada (S.5, pedido do Eng. Rodrigo
de 22/11/2026: «adicione a armadura transversal nas nervuras e o reforço das aberturas»). Sem Qt; kN, m, cm².

Nervura transversal (P.14f): faixa maciça de largura b (a da fôrma, 10 cm) e altura h da laje, onde as vigotas cortadas
pelo shaft apoiam. É uma viga de seção b × h:
- esforços: as barras da grelha da laje que ficam dentro do retângulo da nervura (S.5: linha da grelha no eixo dela),
  envoltória de ELU (M+ tracionando embaixo, M−, |V|), como em `lajes.esforcos`;
- flexão: `vigas.flexao.dimensionar_md` (17.2.2, retângulo b × h; NBR 6118 17.3.5.2.1 para a mínima);
- cortante: verificação de VSd ≤ VRd1 (19.4.1, elemento sem armadura transversal); onde passa, estribo (Eng. Rodrigo, 23/12/2026;
  D-2546, `estribos_do_shaft`), e aviso quando nem ele basta;
- detalhamento (D-447, item 8): 2 barras embaixo e 2 em cima (φ6,3, ou as do M−); as barras entram na vigota de apoio
  até a face oposta menos o cobrimento.

Reforço da abertura (capa, junto da tela): a tela interrompida pelo shaft é reposta nas faces dele, metade de cada lado
(D-447, item 9, hipótese conservadora): As por face = as,tela · dimensão da abertura / 2, no mínimo 2 φ6,3; as barras
passam máx(ℓb (9.4.2.4, boa aderência); 50 cm) além dos cantos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.concreto import ancoragem as anc
from estructo.lajes import dimensionamento as dm

BITOLAS_NERVURA = (8.0, 10.0, 12.5, 16.0)      # mm, barras de baixo (2 por nervura)
BITOLAS_REFORCO = (6.3, 8.0, 10.0, 12.5, 16.0)  # mm, reforço das faces da abertura (2 por face)
# critérios do escritório (Eng. Rodrigo, 22/11/2026 13h13 Cuiabá): `lajes_trelicada_reforco_bitola_minima` e
# `lajes_trelicada_reforco_alem_da_face`; estes são os padrões
BITOLA_MIN_REFORCO = 12.5                      # mm
ALEM_DA_FACE_MIN = 0.50                        # m: o reforço passa no mínimo isto além da face da abertura
PORTA_ESTRIBO = 6.3                            # mm, barras de cima (mínimo)


def _ceil5(cm: float) -> int:
    """Arredonda para cima a 5 cm (comprimentos de corte do escritório)."""
    return int(math.ceil(cm / 5.0 - 1e-9) * 5)


@dataclass
class ArmaduraNervura:
    retangulo: list                    # cantos (m), planta
    direcao: str                       # "x" ou "y": ao longo da nervura
    b: float                           # m
    h: float                           # m
    comprimento: float                 # m, da nervura (entre as faces das vigotas de apoio)
    md_pos: float = 0.0                # kN·m (ELU)
    md_neg: float = 0.0                # kN·m (ELU, módulo)
    vd: float = 0.0                    # kN (ELU, módulo)
    as_inf: float = 0.0                # cm², necessária (com a mínima)
    as_sup: float = 0.0                # cm²
    n_inf: int = 2
    phi_inf: float = 8.0
    n_sup: int = 2
    phi_sup: float = PORTA_ESTRIBO
    vrd1: float = 0.0                  # kN, 19.4.1 (sem armadura transversal)
    c_barra_cm: int = 0                # comprimento das barras longitudinais
    estribada: bool = False            # CT.10 (D-2546): com estribos onde V > VRd1 (`estribos_do_shaft`)
    avisos: list = field(default_factory=list)


@dataclass
class ReforcoAbertura:
    face: str                          # "x0", "x1", "y0", "y1" (face da abertura)
    direcao: str                       # "x" ou "y": ao longo da barra
    eixo: tuple                        # ((xa, ya), (xb, yb)) m, a barra
    n: int
    phi: float
    as_nec: float                      # cm²
    c_cm: int


def armar_nervura(b: float, h: float, comprimento: float, md_pos: float, md_neg: float, vd: float, fck: float,
                  cobrimento: float, apoio: float = 0.0, fyk: float = 500.0, mesa: tuple | None = None, n: int = 2) -> ArmaduraNervura:
    """Armadura da nervura b × h (m) de `comprimento` (m) com os esforços de cálculo; `apoio`: quanto as barras entram
    em cada vigota de apoio (m). `mesa`: (bf, hf) da capa, m: com ela, o M+ que pediria armadura dupla no retângulo b × h
    é resolvido na seção T (14.6.2.2; CT.6, D-2544). `n`: barras em cada face (CT.9: a tira maciça larga leva mais de 2)."""
    from estructo.vigas import flexao as vf
    a = ArmaduraNervura([], "", b, h, comprimento, md_pos, md_neg, vd, n_inf=n, n_sup=n)
    # d' = c + φ/2 com φ = 10 mm (hipótese da D-447; a bitola sai depois e só pode reduzir d')
    d_linha = cobrimento + 0.005
    r_inf = vf.dimensionar_md(b, h, d_linha, fck, max(md_pos, 0.0), fyk)
    if mesa is not None and r_inf.armadura_dupla:
        r_inf = vf.dimensionar_md(b, h, d_linha, fck, md_pos, fyk, *mesa)
    a.as_inf = r_inf.as_adotada
    if r_inf.armadura_dupla or not r_inf.ok:
        a.avisos.append(f"nervura {b * 100:.0f}×{h * 100:.0f}: M+ = {md_pos:.2f} kN·m pede armadura dupla ou excede "
                        "As,máx; aumentar a nervura")
    a.phi_inf = next((p for p in BITOLAS_NERVURA if n * dm.area_barra(p) >= a.as_inf - 1e-9), BITOLAS_NERVURA[-1])
    if n * dm.area_barra(a.phi_inf) < a.as_inf - 1e-9:
        a.avisos.append(f"nervura: As = {a.as_inf:.2f} cm² não cabe em {n} φ{BITOLAS_NERVURA[-1]:g}")
    a.as_sup = 0.0
    if md_neg > 1e-9:
        r_sup = vf.dimensionar_md(b, h, d_linha, fck, -md_neg, fyk)
        a.as_sup = r_sup.as_adotada
    a.phi_sup = next((p for p in (PORTA_ESTRIBO, *BITOLAS_NERVURA) if n * dm.area_barra(p) >= a.as_sup - 1e-9),
                     BITOLAS_NERVURA[-1])
    # cortante sem estribos (19.4.1): τRd = 0,25·fctd, fctd = 0,7·0,3·fck^(2/3)/γc (8.2.5), k = |1,6 − d| ≥ 1 (barras
    # de baixo de apoio a apoio), ρ1 = As1/(bw·d) ≤ 0,02, VRd1 = τRd·k·(1,2 + 40ρ1)·bw·d
    d = h - d_linha
    fctd = anc.fctd(min(fck, 50.0))               # `concreto.ancoragem` (otimização, item 5)
    rho1 = min(a.n_inf * dm.area_barra(a.phi_inf) * 1e-4 / (b * d), 0.02)
    a.vrd1 = 0.25 * fctd * 1000.0 * max(1.0, 1.6 - d) * (1.2 + 40 * rho1) * b * d
    if vd > a.vrd1 + 1e-9:
        a.avisos.append(f"nervura {b * 100:.0f}×{h * 100:.0f}: VSd = {vd:.2f} kN > VRd1 = {a.vrd1:.2f} kN (19.4.1, "
                        "sem estribos); aumentar a nervura")
    a.c_barra_cm = _ceil5((comprimento + 2 * apoio) * 100)
    return a


def esforcos_da_nervura(proc, laje_id: str, retangulo, direcao: str) -> tuple[float, float, float]:
    """(Md+, Md−, Vd) de ELU nas barras da grelha da laje dentro do `retangulo` que correm na `direcao` (ao longo da
    nervura); M+ traciona embaixo (M = −My, como em `lajes.esforcos`)."""
    x0, x1 = min(q[0] for q in retangulo), max(q[0] for q in retangulo)
    y0, y1 = min(q[1] for q in retangulo), max(q[1] for q in retangulo)
    return envoltoria(esforcos_das_barras(proc, laje_id, direcao, dentro=lambda p: x0 - 1e-6 <= p[0] <= x1 + 1e-6
                                          and y0 - 1e-6 <= p[1] <= y1 + 1e-6).values())


def envoltoria(esforcos) -> tuple[float, float, float]:
    """O maior de cada um dos (Md+, Md−, Vd)."""
    mp = mn = v = 0.0
    for a, b, c in esforcos:
        mp, mn, v = max(mp, a), max(mn, b), max(v, c)
    return mp, mn, v


def esforcos_das_barras(proc, laje_id: str, direcao: str, barras=None, dentro=None) -> dict:
    """{barra da grelha: (Md+, Md−, Vd) de ELU} das barras da laje que correm na `direcao`: só as `barras` (ids), se
    dadas, e só as estações em que `dentro(ponto)` vale, se dado."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes.esforcos import _direcao
    snap = proc.snapshot
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    saida = {}
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != laje_id or _direcao(b) != direcao:
            continue
        if barras is not None and b.id not in barras:
            continue
        mp = mn = v = 0.0
        for e in cm.estacoes(snap, b.id):
            if dentro is not None and not dentro(cm.ponto_da_estacao(snap, e)):
                continue
            ef = {caso: cm.esforcos_na_estacao(snap, proc.resultados[caso], e) for caso in casos}
            for c in elu:
                m = -sum(f * float(ef[caso][4]) for caso, f in c.parcelas)
                vz = sum(f * float(ef[caso][2]) for caso, f in c.parcelas)
                mp, mn, v = max(mp, m), max(mn, -m), max(v, abs(vz))
        saida[b.id] = (mp, mn, v)
    return saida


@dataclass
class TransversalDoBloco:
    """CT.6 (D-2544): um trecho de apoio a apoio (ou até o shaft) de uma nervura transversal dos blocos com calha."""
    coord: float                       # m, ao longo da vigota
    inicio: float                      # m, ao longo da nervura: eixo da viga ou borda do shaft
    fim: float
    armadura: ArmaduraNervura          # embaixo e o cortante: o pior do trecho
    phi_inicio: float                  # mm, 2 barras de cima na viga do início e na do fim, cada uma com o M− da metade
    phi_fim: float                     # dela (com uma ponta só em viga, o M− do trecho inteiro)


def barras_da_calha(snap, laje_id: str, forma, altura_laje: float) -> dict:
    """{barra da grelha: dimensões da seção} das transversais T que os blocos com calha formam (CT.3, D-2541)."""
    b, passo = 2 * forma.calha, forma.comprimento + 2 * forma.calha
    secoes = {}
    for s in snap.secoes:
        d = dict(s.dimensoes) if s.forma == "T_nervura" else {}
        if d and abs(d["intereixo"] - passo) < 1e-4 and abs(d["bw_inferior"] - b) < 1e-4 and d["h"] < altura_laje - 1e-6:
            secoes[s.id] = d
    return {x.id: secoes[x.secao_id] for x in snap.barras
            if x.secao_id in secoes and x.origem[0].elemento_id == laje_id}


def armar_transversais_do_bloco(proc, laje_id: str, forma, direcao_vigota: str, altura_laje: float, par,
                                trechos, comprimento: float, apoio: float) -> tuple[ArmaduraNervura, list[TransversalDoBloco]] | None:
    """Armadura das nervuras transversais que os blocos com calha formam (alma 2 · calha, altura da laje menos a base da
    vigota): a do pior caso da laje (`comprimento` entre faces das vigas, `apoio` da barra em cada uma) e a de cada
    um dos `trechos` [(coordenada, início, fim, início em viga, fim em viga)], com a envoltória de ELU das barras T da
    grelha que estão nele (CT.6, D-2544) e a seção retangular da alma; a mesa só entra no M+ que o retângulo não resolve com armadura simples. Trecho sem barra na grelha: a do pior caso. None sem essas barras na grelha."""
    from estructo.lajes import trelicada as tl
    snap = proc.snapshot
    barras = barras_da_calha(snap, laje_id, forma, altura_laje)
    if not barras:
        return None
    direcao, k = ("y", 1) if direcao_vigota == "x" else ("x", 0)
    b, h = 2 * forma.calha, min(d["h"] for d in barras.values())
    secao = next(iter(barras.values()))
    esforcos = esforcos_das_barras(proc, laje_id, direcao, barras)
    meios = {}
    for x in snap.barras:
        if x.id in esforcos:
            p, q = snap.no(x.no_i), snap.no(x.no_j)
            meios[x.id] = ((p.x + q.x) / 2, (p.y + q.y) / 2)

    def armar(comp, esf, entra=0.0):
        # largura colaborante com a = 0,60 do comprimento (as duas pontas contínuas, a menor)
        bf = tl.largura_colaborante(b, secao["intereixo"], tl.distancia_a(comp, 2))
        a = armar_nervura(b, h, comp, *esf, par.fck, par.cobrimento, apoio=entra, fyk=par.fyk, mesa=(bf, secao["capa"]))
        a.direcao = direcao
        return a
    pior = armar(comprimento, envoltoria(esforcos.values()), apoio)
    saida = []
    for c, ini, fim, viga_i, viga_f in trechos:
        ids = [i for i, m in meios.items() if abs(m[1 - k] - c) < 0.01 and ini < m[k] < fim]
        if not ids:
            # os avisos do pior caso já saem na nervura dele
            saida.append(TransversalDoBloco(c, ini, fim, replace(pior, avisos=[]), pior.phi_sup, pior.phi_sup))
            continue
        a, meio = armar(fim - ini, envoltoria(esforcos[i] for i in ids)), (ini + fim) / 2
        metades = [a.phi_sup, a.phi_sup]
        if viga_i and viga_f:
            metades = [armar(0.0, (0.0, max((esforcos[i][1] for i in ids if (meios[i][k] < meio) == antes), default=0.0),
                                   0.0)).phi_sup for antes in (True, False)]
        saida.append(TransversalDoBloco(c, ini, fim, a, *metades))
    return pior, saida


def armar_nervuras(lp, proc, par, base_vigota: float, estribos: bool = False) -> list[ArmaduraNervura]:
    """As armaduras das nervuras transversais da laje processada `lp` (com `nervuras_aberturas`). CT.10 (D-2546): cada uma com a
    soma dos esforços das linhas da grelha da faixa dela, na seção dessa faixa: o maciço encostado trabalha junto."""
    from estructo.lajes import estribos_do_shaft as eds
    from estructo.lajes import tiras_do_shaft as ts
    tr = lp.trelicada
    saida = []
    retangulos = getattr(lp, "nervuras_aberturas", ()) or ()
    if not retangulos:
        return saida
    dn = "y" if tr.direcao == "x" else "x"                # a nervura corre na transversal das vigotas
    k = 0 if dn == "x" else 1
    faixas = eds.faixas_das_nervuras(eds.linhas(proc, lp.laje_id, dn), retangulos, k, lp.vazios_laje, par)
    for rr, (minhas, t0, t1, util, alto) in zip(retangulos, faixas):
        comp = max(q[k] for q in rr) - min(q[k] for q in rr)
        b = max(q[1 - k] for q in rr) - min(q[1 - k] for q in rr)
        h, n = tr.secao.h, 2
        u0, u1 = min(q[k] for q in rr), max(q[k] for q in rr)
        soma = [envoltoria(esforcos_das_barras(proc, lp.laje_id, dn, x.barras,
                                               lambda p, i=u0, f=u1, k=k: i - 1e-6 <= p[k] <= f + 1e-6).values()) for x in minhas]
        md_p, md_n, vd = (sum(q[i] for q in soma) for i in range(3))
        if minhas:
            b, h = util, alto
            rr = [(t, u) if dn == "y" else (u, t) for t, u in ((t0, u0), (t1, u0), (t1, u1), (t0, u1))]
            n = max(2, ts._quantas(b))

        def armar(n, b=b, h=h, comp=comp, esforcos=(md_p, md_n, vd)):
            return armar_nervura(b, h, comp, *esforcos, par.fck, par.cobrimento, apoio=max(base_vigota - par.cobrimento, 0.0),
                                 fyk=par.fyk, n=n)
        a = armar(n)
        if estribos and vd > a.vrd1 + 1e-9:
            mais = eds.barras_para_os_ramos(n, b, h - par.cobrimento - 0.005, vd, par.fck, par.cobrimento, a.phi_inf)
            a = armar(mais) if mais > n else a
        a.retangulo, a.direcao = [tuple(q) for q in rr], dn
        saida.append(a)
    return saida


def area_tela(phi_mm: float, espacamento_cm: float) -> float:
    """cm²/m da tela soldada (fios φ a cada s)."""
    return dm.area_barra(phi_mm) * 100.0 / espacamento_cm


def barras_do_reforco(as_nec: float, bitola_min: float) -> tuple[int, float]:
    """(n, φ) do reforço de uma face: 2 barras; se nem φ16 basta, 3 ou 4 (CT.9)."""
    for n in (2, 3, 4):
        phi = next((p for p in BITOLAS_REFORCO if p >= bitola_min - 1e-9 and n * dm.area_barra(p) >= as_nec - 1e-9), None)
        if phi is not None:
            return n, phi
    return 4, BITOLAS_REFORCO[-1]


def reforcar_abertura(contorno, painel, as_tela: float, fck: float, cobrimento: float, fyk: float = 500.0,
                      afastamento: float = 0.04, bitola_min: float = BITOLA_MIN_REFORCO,
                      alem_da_face: float = ALEM_DA_FACE_MIN, cortadas: dict | None = None) -> list[ReforcoAbertura]:
    """Barras de reforço nas 4 faces da abertura retangular `contorno` (m), na capa: As por face = as_tela (cm²/m) ×
    dimensão da abertura na outra direção / 2, no mínimo 2 φ6,3; a barra passa ℓb além de cada canto (limitada às faces
    do painel menos o cobrimento) e fica a `afastamento` da face. `bitola_min` e `alem_da_face`: os critérios do
    escritório (no mínimo φ12,5 e 50 cm além da face da abertura). `cortadas` {direção: (cm², início, fim)}: as
    barras de cima que a abertura interrompe, repostas metade de cada lado (D-2545); o reforço cobre de `início` a `fim`
    delas (a continuidade sobre a viga), quando dados."""
    from estructo.vigas import armacao as va
    from estructo.vigas import parametros as pm
    x0, x1 = min(q[0] for q in contorno), max(q[0] for q in contorno)
    y0, y1 = min(q[1] for q in contorno), max(q[1] for q in contorno)
    saida = []
    for face, direcao, dim_outra, pos in (("y0", "x", y1 - y0, y0 - afastamento), ("y1", "x", y1 - y0, y1 + afastamento),
                                          ("x0", "y", x1 - x0, x0 - afastamento), ("x1", "y", x1 - x0, x1 + afastamento)):
        as_nec = as_tela * dim_outra / 2.0 + (cortadas or {}).get(direcao, (0.0,))[0] / 2.0
        n, phi = barras_do_reforco(as_nec, bitola_min)
        lb = va.lb_cm(fck, phi, fyk, True, pm.PADRAO) / 100.0
        # pedido do Eng. Rodrigo (22/11/2026 13h13 Cuiabá): no negativo, no mínimo 50 cm a partir da face da abertura
        lb = max(lb, alem_da_face)
        lo, hi, l0, l1 = (x0, x1, painel.x0, painel.x1) if direcao == "x" else (y0, y1, painel.y0, painel.y1)
        nominal = _ceil5((hi - lo + 2 * lb) * 100)          # face + 2·máx(ℓb; 50 cm), para cima em 5 cm
        meio = (lo + hi) / 2
        a, b = max(meio - nominal / 200.0, l0 + cobrimento), min(meio + nominal / 200.0, l1 - cobrimento)
        # sem espaço no painel: a barra termina no cobrimento da face da viga e o comprimento desce a 5 cm
        c = nominal if b - a >= nominal / 100.0 - 1e-9 else int(math.floor((b - a) * 100 / 5.0 + 1e-9) * 5)
        _as, ini, fim = (cortadas or {}).get(direcao, (0.0, None, None))
        if ini is not None and (ini < a or fim > b):
            a, b = min(a, ini), max(b, fim)
            c = _ceil5((b - a) * 100)
        eixo = ((a, pos), (b, pos)) if direcao == "x" else ((pos, a), (pos, b))
        saida.append(ReforcoAbertura(face, direcao, eixo, n, phi, as_nec, c))
    return saida


JUNTO_DA_VIGA = 0.30                # m: vazio a menos disto da face da viga: ali não há laje para o negativo


def cortar_negativos(lp, contorno, alvos, par, dobra_viga_cm: int, as_tela: float, bitola_min: float,
                     alem_da_face: float) -> list:
    """D-2545: as barras de cima das lajes `alvos` (a do shaft e as vizinhas) que atravessam a abertura `contorno` da treliçada `lp`
    param um cobrimento antes dela (`furos.interromper`, a regra da maciça) e são repostas nos reforços das faces. Fica só
    o lado da barra que passa pelo apoio; o que sobra no vão não tem função.
    Com a abertura encostada na viga (`JUNTO_DA_VIGA`) não há laje entre as duas: a barra que vinha da vizinha acaba na
    viga, com a dobra do negativo de borda, e a da própria laje sai (D-2543). Devolve os avisos."""
    import dataclasses
    from estructo.lajes import furos as fu
    furo = (min(q[0] for q in contorno), min(q[1] for q in contorno),
            max(q[0] for q in contorno), max(q[1] for q in contorno))
    cortadas: dict = {}
    for alvo in alvos:
        de_cima = [p for p in alvo.armacao.posicoes if p.papel in (dm.NEGATIVA_BORDA, dm.NEGATIVA_CONTINUIDADE)]
        novas, c, _tocos_curtos = fu.interromper(de_cima, alvo.painel, furo, par.cobrimento)
        if not c:
            continue
        novas = [p for p in novas if _ponta_na_viga(p, lp.painel, furo, dobra_viga_cm)]
        alvo.armacao.posicoes = fu.remarcar([p for p in alvo.armacao.posicoes if all(p is not q for q in de_cima)]
                                            + novas)
        for (_face, d), barras in c.items():
            soma, ini, fim = cortadas.get(d, (0.0, None, None))
            e0, e1 = lp.painel.eixos(d)
            for n, phi, a, b in barras:
                soma += n * dm.area_barra(phi)
                if a < e0 - 0.5 or b > e1 + 0.5:           # passa para a laje vizinha: o reforço também passa
                    ini, fim = min(a, a if ini is None else ini), max(b, b if fim is None else fim)
            cortadas[d] = (soma, ini, fim)
    if not cortadas:
        return []
    comuns = (contorno, lp.painel, as_tela, par.fck, par.cobrimento, par.fyk)
    antes = reforcar_abertura(*comuns, bitola_min=bitola_min, alem_da_face=alem_da_face)
    depois = reforcar_abertura(*comuns, bitola_min=bitola_min, alem_da_face=alem_da_face, cortadas=cortadas)
    avisos = []
    for a, b in zip(antes, depois):
        if a in lp.reforcos_aberturas:
            lp.reforcos_aberturas[lp.reforcos_aberturas.index(a)] = b
            area = b.n * dm.area_barra(b.phi)
        else:                               # a face com nervura: o reforço está nas barras de cima dela
            juntar_reforcos_nas_nervuras(lp.nervuras_armadas, [dataclasses.replace(b, as_nec=b.as_nec - a.as_nec)])
            continue
        if area < b.as_nec - 1e-9:
            avisos.append(f"abertura: o reforço da face {b.face} pede {b.as_nec:.2f} cm² e {b.n} φ{b.phi:g} têm {area:.2f} cm²")
    return avisos


def _ponta_na_viga(p, painel, furo, dobra_viga_cm: int) -> bool:
    """False: o toco `p` sai (não passa por nenhum apoio do `painel`, ou é o negativo de borda entre a viga e o `furo`
    encostado nela). Com o furo encostado, a barra que vem da vizinha acaba na viga, com a dobra."""
    from estructo.lajes import armacao as am
    if not getattr(p, "_toco", False):
        return True
    f = p.faixas[0]
    d = f.direcao
    k = 0 if d == "x" else 1
    lado = painel.lados_da_direcao(d)[0 if f.ponta_lo else 1]
    face = painel.faces(d)[0 if f.ponta_lo else 1]
    vao = furo[k] - face if f.ponta_lo else face - furo[k + 2]
    ponta, corte = f.eixo if f.ponta_lo else f.eixo[::-1]
    if vao >= JUNTO_DA_VIGA or painel.apoios[lado].livre:
        return any(f.eixo[0][k] < e < f.eixo[1][k] for e in painel.eixos(d))
    e = painel.eixos(d)[0 if f.ponta_lo else 1]
    if p.papel == dm.NEGATIVA_BORDA or (ponta[k] >= e if f.ponta_lo else ponta[k] <= e):
        return False
    cob = painel.apoios[lado].cobrimento
    fim = face - cob if f.ponta_lo else face + cob        # atravessa a viga, até o cobrimento da face do lado do furo
    corte = (fim, corte[1]) if k == 0 else (corte[0], fim)
    f.eixo = [ponta, corte] if f.ponta_lo else [corte, ponta]
    reta = am._cm(abs(fim - ponta[k]))
    p.trechos = [p.trechos[0], reta, dobra_viga_cm] if f.ponta_lo else [dobra_viga_cm, reta, p.trechos[2]]
    return True


def juntar_reforcos_nas_nervuras(nervuras: list[ArmaduraNervura], reforcos: list[ReforcoAbertura]) -> list:
    """Face da abertura com nervura transversal encostada (a nervura corre ao longo da face): o reforço dessa face vai
    para as barras de cima da nervura (as_sup += As do reforço, D-447 item 9), e a barra solta da capa sai. Devolve os
    reforços que ficam."""
    ficam = []
    for r in reforcos:
        (xa, ya), (xb, yb) = r.eixo
        alvo = None
        for a in nervuras:
            if a.direcao != r.direcao:
                continue
            k = 0 if r.direcao == "y" else 1                # coordenada transversal da barra
            c = xa if r.direcao == "y" else ya
            lo, hi = min(q[k] for q in a.retangulo), max(q[k] for q in a.retangulo)
            if lo - 0.05 <= c <= hi + 0.05:
                alvo = a
                break
        if alvo is None:
            ficam.append(r)
            continue
        alvo.as_sup += r.as_nec
        alvo.phi_sup = max(r.phi, next((p for p in (PORTA_ESTRIBO, *BITOLAS_NERVURA)
                                        if alvo.n_sup * dm.area_barra(p) >= alvo.as_sup - 1e-9), BITOLAS_NERVURA[-1]))
    return ficam


def lado_de_fora(a: ArmaduraNervura, vazios) -> float:
    """+1 ou −1: o lado (na coordenada transversal da nervura) oposto ao vazio mais próximo; é onde a faixa dos
    chamadas ficam, fora do shaft."""
    k = 0 if a.direcao == "y" else 1
    c = (min(q[k] for q in a.retangulo) + max(q[k] for q in a.retangulo)) / 2
    if not vazios:
        return -1.0
    centros = [(min(q[k] for q in v) + max(q[k] for q in v)) / 2 for v in vazios]
    perto = min(centros, key=lambda x: abs(x - c))
    return -1.0 if perto >= c else 1.0


def extensao_do_vazio(a: ArmaduraNervura, vazios) -> tuple[float, float]:
    """(início, fim) ao longo da nervura do vazio mais próximo dela (o shaft que ela borda); sem vazio, o meio dela."""
    k = 1 if a.direcao == "y" else 0                   # coordenada ao longo da nervura
    t = 0 if a.direcao == "y" else 1
    u0, u1 = min(q[k] for q in a.retangulo), max(q[k] for q in a.retangulo)
    if not vazios:
        return (u0 + u1) / 2, (u0 + u1) / 2
    c = (min(q[t] for q in a.retangulo) + max(q[t] for q in a.retangulo)) / 2
    v = min(vazios, key=lambda v: abs((min(q[t] for q in v) + max(q[t] for q in v)) / 2 - c))
    return min(q[k] for q in v), max(q[k] for q in v)
