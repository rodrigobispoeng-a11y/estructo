"""PS.3: tradutor do modelo do pavimento (paredes, lajes, escadas, enchimentos) para o cálculo da piscina. Sem Qt.

- Parede (28/11/2026 16h40, «as paredes acompanham a laje de fundo»): cada trecho da linha média, dividido onde muda a
  laje de fundo embaixo dele (`modelo.piscinas.trechos_no_fundo`; nomes PA1.1a, PA1.1b), vira uma
  `analise.ParedeCalc` do topo (cota − dfs) até a superfície média da laje embaixo dela; a altura lançada não vale na
  piscina. Parede ou parte dela sem laje de fundo embaixo é recusada com mensagem.
- Laje: o contorno, o topo na cota − rebaixo (o desnível) e a espessura; laje com furo é recusada (D-810).
- Região da água: lajes − projeção das paredes (Clipper); ficam as partes que não tocam o contorno externo das lajes
  (as abas, fora das paredes, tocam).
- Nível d'água interno: topo da parede mais baixa do contorno (água de um lado só) − `folga_agua` (extravasor, NBR 6118:2023, 11.4.1.3).
  Borda infinita (`Parede.borda_infinita`, D-832): a parede marcada separa as regiões em bacias (tanque e calha); cada
  bacia tem o nível no menor topo entre o contorno dela e as bordas que a limitam, menos a folga. Parede interna sem a
  marca (prainha, banco) liga as regiões numa bacia só, com a água por cima.
- Enchimentos (volumetria com `peso_especifico` > 0, caixa ou extrusão): carga γ·altura na projeção; escadas: carga
  γc·(Δh/2 + espelho/2) na projeção do lance (degraus maciços sobre o fundo, D-819).
- Solo: o empuxo do edifício (`Edificio.empuxo`) com a sobreposição da piscina; terreno na cota − desnivel_terreno; kv
  de Bowles (`muro_casca.kv_de_bowles`, D-816) se a piscina não der o kv.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import replace

import pyclipper

from estructo.analitico.muro_casca import kv_de_bowles
from estructo.modelo import piscinas as ps
from estructo.modelo.piscinas import retangulo_do_trecho
from estructo.piscinas import analise as an

ESCALA = 1e4          # m → inteiro do Clipper (0,1 mm)
TOL_COTA = 0.01       # m: base da parede dentro da espessura da laje


def _para(p):
    return [(round(x * ESCALA), round(y * ESCALA)) for x, y in p]


def _de(p):
    return tuple((x / ESCALA, y / ESCALA) for x, y in p)


def regioes_de_agua(lajes, paredes) -> tuple:
    """Lajes − paredes, sem as partes que tocam o contorno externo das lajes (abas)."""
    pc = pyclipper.Pyclipper()
    for lj in lajes:
        pc.AddPath(_para(lj.contorno), pyclipper.PT_SUBJECT, True)
    for p in paredes:
        pc.AddPath(_para(retangulo_do_trecho(p.p0, p.p1, p.espessura)), pyclipper.PT_CLIP, True)
    resto = pc.Execute(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    un = pyclipper.Pyclipper()
    for lj in lajes:
        un.AddPath(_para(lj.contorno), pyclipper.PT_SUBJECT, True)
    uniao = un.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    of = pyclipper.PyclipperOffset()
    of.AddPaths(uniao, pyclipper.JT_MITER, pyclipper.ET_CLOSEDPOLYGON)
    dentro = of.Execute(-0.001 * ESCALA)              # contorno das lajes recuado 1 mm
    out = []
    for p in resto:
        if pyclipper.Orientation(p) is False:          # furo (anel da aba)
            continue
        ic = pyclipper.Pyclipper()
        ic.AddPath(p, pyclipper.PT_SUBJECT, True)
        ic.AddPaths(dentro, pyclipper.PT_CLIP, True)
        inter = ic.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
        if abs(sum(pyclipper.Area(q) for q in inter) - abs(pyclipper.Area(p))) <= 1e-6 * abs(pyclipper.Area(p)) + 1:
            out.append(_de(p))
    return tuple(out)


def _por_id(lista):
    return {x.id: x for x in lista}


def _caixa(v):
    """Projeção em planta da caixa ou da extrusão de volumetria (sistema local girado em volta da origem)."""
    c, s = math.cos(v.angulo), math.sin(v.angulo)
    if v.tipo == "Caixa":
        w, d = v.largura / 2, v.profundidade / 2
        local = [(-w, -d), (w, -d), (w, d), (-w, d)]
    elif v.tipo == "Extrusão":
        local = list(v.contorno)
    else:
        return None
    return tuple((v.origem[0] + c * x - s * y, v.origem[1] + s * x + c * y) for x, y in local)


def _projecao_escada(esc):
    from estructo.modelo import escadas as es
    if es.muda_de_direcao(esc):             # K.9d4: em L e em U o segundo ponto só dá a direção
        return tuple(es.contorno(esc))
    (x0, y0), (x1, y1) = esc.pontos[0], esc.pontos[-1]
    L = math.hypot(x1 - x0, y1 - y0)
    nx, ny = -(y1 - y0) / L * esc.largura / 2, (x1 - x0) / L * esc.largura / 2
    return ((x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny))


def criterio(projeto, edificio, chave: str, elemento: str | None = None):
    """Valor do critério `chave` (Central de critérios) no ponto (edifício, elemento); sem projeto, o padrão."""
    from estructo import criterios as cr
    if projeto is None:
        return cr.POR_CHAVE[chave].padrao
    norma = getattr(edificio, "norma", None) or getattr(projeto, "norma", "")
    return cr.valor_efetivo(chave, getattr(projeto, "criterios", []), norma, edificio=getattr(edificio, "id", None),
                            elemento=elemento).valor


def fatores_do_projeto(projeto, edificio, piscina) -> an.FatoresPiscina:
    """γf da categoria Piscinas da Central (revisão PS.2, A9)."""
    c = lambda k: float(criterio(projeto, edificio, k, piscina.id))
    if ps.eh_reservatorio(piscina):
        return an.FatoresPiscina(gama_g=c("reservatorios_gama_g"), gama_agua=c("reservatorios_gama_agua"),
                                 gama_empuxo=c("reservatorios_gama_empuxo"), gama_na=c("reservatorios_gama_na"),
                                 gama_q=c("reservatorios_gama_q"))
    return an.FatoresPiscina(gama_agua=c("piscinas_gama_agua"), gama_empuxo=c("piscinas_gama_empuxo"),
                             gama_na=c("piscinas_gama_na"))


def criterios_de_dimensionamento(projeto, edificio, piscina):
    """`CriteriosDimensionamento` com os valores da Central (revisão PS.2, A9)."""
    from estructo.piscinas import dimensionamento as dp
    c = lambda k: criterio(projeto, edificio, k, piscina.id)
    if ps.eh_reservatorio(piscina):
        return dp.CriteriosDimensionamento(
            cobrimento=float(c("reservatorios_cobrimento")), cobrimento_solo=float(c("reservatorios_cobrimento_solo")),
            wk_limite=float(c("reservatorios_wk_limite")), wk_pela_altura=bool(c("reservatorios_wk_pela_altura")),
            retracao=bool(c("reservatorios_retracao")), bitolas=dp.BITOLAS_RESERVATORIO,
            espacamentos=dp.ESPACAMENTOS_RESERVATORIO if c("reservatorios_espacamentos_padrao") else (),
            momento_no_eixo=bool(c("reservatorios_momento_no_eixo")))
    return dp.CriteriosDimensionamento(cobrimento=float(c("piscinas_cobrimento")),
                                       cobrimento_solo=float(c("piscinas_cobrimento_solo")),
                                       wk_limite=float(c("piscinas_wk_limite")),
                                       wk_pela_altura=bool(c("piscinas_wk_pela_altura")),
                                       retracao=bool(c("piscinas_retracao")))


def fs_flutuacao(projeto, edificio, piscina) -> float:
    chave = "reservatorios_fs_flutuacao" if ps.eh_reservatorio(piscina) else "piscinas_fs_flutuacao"
    return float(criterio(projeto, edificio, chave, piscina.id))


def paredes_do_contorno(paredes, regioes) -> list:
    """As paredes com a água de um lado só (o contorno da piscina, onde fica o extravasor). A parede interna de
    desnível (prainha, banco) tem água dos dois lados e não define o nível (revisão PS.3a, B1)."""
    saida = []
    for p in paredes:
        (x0, y0), (x1, y1) = p.p0, p.p1
        L = math.hypot(x1 - x0, y1 - y0)
        off = p.espessura / 2 + an.AFASTAMENTO_LADO
        nx, ny = -(y1 - y0) / L * off, (x1 - x0) / L * off
        lados = []
        for t in (0.25, 0.5, 0.75):
            m = (x0 + t * (x1 - x0), y0 + t * (y1 - y0))
            lados.append((any(an.dentro((m[0] + nx, m[1] + ny), r) for r in regioes),
                          any(an.dentro((m[0] - nx, m[1] - ny), r) for r in regioes)))
        if any(a != b for a, b in lados):
            saida.append(p)
    return saida


def _regiao_de(p, regioes) -> int:
    return next((i for i, r in enumerate(regioes) if an.dentro(p, r)), -1)


def celulas_do_reservatorio(paredes, regioes, nivel: float) -> tuple[tuple[int, ...], ...]:
    """As regiões de água de cada célula (RS.1): a parede interna com o topo acima do nível d'água separa duas células;
    a mais baixa (defletor, degrau) liga as duas. Ordem: da esquerda para a direita e de baixo para cima."""
    altas = {p.nome for p in paredes if p.z_topo > nivel + 1e-6}
    raizes = _bacias(paredes, regioes, altas)[0]
    grupos: dict[int, list[int]] = {}
    for i, r in enumerate(raizes):
        grupos.setdefault(r, []).append(i)

    def ordem(g):
        xs = [x for i in g for x, _y in regioes[i]]
        ys = [y for i in g for _x, y in regioes[i]]
        return round(min(ys), 3), round(min(xs), 3)
    return tuple(tuple(g) for g in sorted(grupos.values(), key=ordem))


def niveis_por_bacia(paredes, regioes, bordas: set, folga: float, lamina: float = 0.0) -> tuple[float, ...]:
    """O nível d'água de cada região (D-832). Cada aresta da região está na face de uma parede: do outro lado, fora
    da água, a parede é contorno; outra região, a parede liga as duas na mesma bacia, salvo se for borda infinita
    (`bordas`, nomes das paredes de cálculo), que limita as duas. Nível da bacia: menor topo dos limites − folga; se o
    menor topo é o de uma borda infinita, mais a `lamina` que verte por cima dela (critério, D-832)."""
    raizes, limites = _bacias(paredes, regioes, bordas)
    topo = {p.nome: p.z_topo for p in paredes}
    por_bacia: dict[int, set] = {}
    for i, r in enumerate(raizes):
        por_bacia.setdefault(r, set()).update(limites[i])

    def nivel(nomes):
        if not nomes:
            return None
        z = min(topo[n] for n in nomes)
        verte = any(n in bordas and abs(topo[n] - z) < 1e-9 for n in nomes)
        return z - folga + (lamina if verte else 0.0)
    return tuple(nivel(por_bacia[r]) for r in raizes)


def _bacias(paredes, regioes, bordas: set) -> tuple[list[int], list[set]]:
    """(bacia de cada região, paredes que limitam cada região): duas regiões com uma parede fora de `bordas` entre elas
    são a mesma bacia."""
    pai = list(range(len(regioes)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    limites: list[set] = [set() for _ in regioes]
    for ir, r in enumerate(regioes):
        for a, b in zip(r, (*r[1:], r[0])):
            for t in (0.1, 0.3, 0.5, 0.7, 0.9):
                q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                for p in paredes:
                    (x0, y0), (x1, y1) = p.p0, p.p1
                    L = math.hypot(x1 - x0, y1 - y0)
                    ux, uy = (x1 - x0) / L, (y1 - y0) / L
                    s_ = (q[0] - x0) * ux + (q[1] - y0) * uy
                    d = -(q[0] - x0) * uy + (q[1] - y0) * ux            # distância com sinal à linha média
                    if not (-p.espessura / 2 - 1e-6 <= s_ <= L + p.espessura / 2 + 1e-6
                            and abs(abs(d) - p.espessura / 2) < 1e-4):
                        continue
                    sg = -1.0 if d > 0 else 1.0                          # atravessa a parede
                    dist = p.espessura + an.AFASTAMENTO_LADO
                    outra = _regiao_de((q[0] - sg * uy * dist, q[1] + sg * ux * dist), regioes)
                    if outra < 0 or p.nome in bordas:
                        limites[ir].add(p.nome)
                    if outra >= 0 and outra != ir and p.nome not in bordas:
                        pai[raiz(outra)] = raiz(ir)
    return [raiz(i) for i in range(len(regioes))], limites


def contorno_da_tampa(paredes, regioes) -> tuple:
    """A face externa das paredes que fecham a água: a união da água com a projeção das paredes (Clipper), sem furos."""
    pc = pyclipper.Pyclipper()
    for r in regioes:
        pc.AddPath(_para(r), pyclipper.PT_SUBJECT, True)
    for p in paredes:
        pc.AddPath(_para(retangulo_do_trecho(p.p0, p.p1, p.espessura)), pyclipper.PT_SUBJECT, True)
    un = [q for q in pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
          if pyclipper.Orientation(q)]
    return _de(max(un, key=lambda q: abs(pyclipper.Area(q))))


def _apoios_nos_cantos(paredes) -> tuple:
    """D-2683: o reservatório suspenso sem viga nem pilar embaixo do fundo se apoia nos encontros das paredes do
    contorno (os cantos e as pontas das divisórias): 4 apoios com uma célula, 6 com duas."""
    pontos: list = []
    for p in paredes:
        for q in (p.p0, p.p1):
            if not any(math.dist(q, v) < 1e-6 for v in pontos):
                pontos.append(q)
    return tuple(an.ApoioCalc(f"AP{i}", "canto", (q,)) for i, q in enumerate(sorted(pontos), start=1))


def entrada_da_piscina(edificio, pavimento, piscina, *, projeto=None, malha: float | None = None,
                       fatores: an.FatoresPiscina | None = None) -> an.EntradaPiscina:
    """`projeto` dá os critérios da Central (γf, malha, γsat do empuxo); sem ele, os padrões do catálogo."""
    if malha is None:
        malha = float(criterio(projeto, edificio, "piscinas_malha", piscina.id))
    if fatores is None:
        fatores = fatores_do_projeto(projeto, edificio, piscina)
    cota = float(pavimento.cota)
    lajes_m = _por_id(pavimento.lajes)
    paredes_m = _por_id(pavimento.paredes)
    lajes = []
    for i in piscina.lajes:
        lj = lajes_m.get(i)
        if lj is None:
            raise an.PiscinaInvalida(f"{piscina.nome}: laje {i} não está na planta")
        if lj.furos:
            raise an.PiscinaInvalida(f"{piscina.nome}: laje {lj.nome} com furo (D-810)")
        lajes.append(an.LajeCalc(lj.nome, tuple(tuple(p) for p in lj.contorno), cota - float(lj.rebaixo),
                                 float(lj.espessura)))
    paredes = []
    bordas: set = set()
    for i in piscina.paredes:
        par = paredes_m.get(i)
        if par is None:
            raise an.PiscinaInvalida(f"{piscina.nome}: parede {i} não está na planta")
        topo = cota - float(par.dfs)
        # a parede acompanha a laje de fundo embaixo dela, trecho a trecho (pedido de 28/11/2026 16h40)
        trechos = ps.trechos_no_fundo(par, pavimento, cota) or []
        pts = [tuple(p) for p in par.pontos]
        por_trecho: dict[int, int] = {}
        for k, *_ in trechos:
            por_trecho[k] = por_trecho.get(k, 0) + 1
        letra: dict[int, int] = {}
        for k, a, b, fundo, ljm in trechos:
            nome = par.nome if len(pts) == 2 else f"{par.nome}.{k + 1}"
            if por_trecho[k] > 1:
                letra[k] = letra.get(k, 0) + 1
                nome += "abcdefghijklmnopqrstuvwxyz"[letra[k] - 1]
            apoio = [lj for lj in lajes if ljm is not None and lj.nome == ljm.nome]
            if not apoio:
                raise an.PiscinaInvalida(f"{piscina.nome}: parede {nome} sem laje de fundo da piscina na base")
            z_base = apoio[0].z_media
            if topo <= apoio[0].z_topo + TOL_COTA:
                raise an.PiscinaInvalida(f"{piscina.nome}: parede {nome} com o topo abaixo da laje de fundo")
            paredes.append(an.ParedeCalc(nome, a, b, z_base, topo, float(par.espessura)))
            if getattr(par, "borda_infinita", False):
                bordas.add(nome)
        if not trechos:
            raise an.PiscinaInvalida(f"{piscina.nome}: parede {par.nome} sem laje de fundo da piscina na base")
    if not lajes:
        raise an.PiscinaInvalida(f"{piscina.nome}: sem laje de fundo")
    regioes = regioes_de_agua(lajes, paredes)
    if not regioes:
        raise an.PiscinaInvalida(f"{piscina.nome}: as paredes não fecham a região da água")
    contorno = paredes_do_contorno(paredes, regioes) or paredes
    topo_min = min((p.z_topo for p in contorno), default=max(lj.z_topo for lj in lajes))
    reservatorio = ps.eh_reservatorio(piscina)
    tampas: tuple = ()
    if reservatorio and float(piscina.tampa_espessura) > 0:
        topo_tampa = topo_min - float(piscina.tampa_defasagem)
        tampas = (an.TampaCalc("Tampa", contorno_da_tampa(paredes, regioes), topo_tampa, float(piscina.tampa_espessura),
                               float(piscina.sobrecarga_tampa),
                               tuple((float(a["x"]), float(a["y"]), float(a["lx"]), float(a["ly"]))
                                     for a in piscina.aberturas or [])),)
        topo_min = tampas[0].z_fundo                 # a folga é da face inferior da tampa ao nível d'água
        externas = {p.nome for p in contorno}        # a divisória que chega à tampa para no topo dela
        paredes = [p if p.nome in externas or p.z_topo < tampas[0].z_fundo
                   else replace(p, z_topo=min(p.z_topo, topo_tampa)) for p in paredes]
    nivel = topo_min - float(piscina.folga_agua)
    celulas = celulas_do_reservatorio(paredes, regioes, nivel) if reservatorio else ()
    niveis: tuple = ()
    if bordas:
        lamina = float(criterio(projeto, edificio, "piscinas_lamina_borda", piscina.id))
        brutos = niveis_por_bacia(paredes, regioes, bordas, float(piscina.folga_agua), lamina)
        niveis = tuple(nivel if v is None else v for v in brutos)
        nivel = max(niveis)                       # o maior: wk pela altura d'água a favor da segurança (D-832)
    cargas = []
    vol = _por_id(pavimento.volumetria)
    for i in piscina.enchimentos:
        v = vol.get(i)
        if v is None or not v.peso_especifico:
            continue
        proj = _caixa(v)
        if proj is None:
            raise an.PiscinaInvalida(f"{piscina.nome}: enchimento {v.nome} ({v.tipo}): só caixa ou extrusão")
        cargas.append((proj, float(v.peso_especifico) * float(v.altura)))
    esc_m = _por_id(pavimento.escadas)
    for i in piscina.escadas:
        esc = esc_m.get(i)
        if esc is None or len(esc.pontos) < 2:
            continue
        if esc.tipo == "Helicoidal":        # K.9d4: o arco poria uma reta da malha do fundo em cada ponto dele
            raise an.PiscinaInvalida(f"{piscina.nome}: escada {esc.nome} helicoidal não vira carga no fundo; lance a carga dela "
                                     "como enchimento")
        dh = abs(float(esc.desnivel_inicio) - float(esc.desnivel_fim))
        cargas.append((_projecao_escada(esc), an.GAMA_CONCRETO * (dh / 2 + float(esc.espelho) / 2)))
    emp = edificio.empuxo
    def herda(campo):
        v = getattr(piscina, campo)
        return getattr(emp, campo) if v is None else v
    gama_sat = herda("gama_sat")
    if gama_sat is None:
        from estructo.modelo.empuxo import gama_sat_do_criterio
        gama_sat = gama_sat_do_criterio(projeto, edificio, piscina.id)        # revisão PS.3a, B2
    na = piscina.nivel_agua_externo if piscina.nivel_agua_externo is not None else emp.nivel_agua
    apoios: tuple = ()
    if getattr(piscina, "elevada", False):
        na = None                                   # sem solo nem lençol em volta da piscina elevada (D-834)
        apoios = apoios_da_piscina(edificio, pavimento, lajes)
        if not apoios and reservatorio:
            apoios = _apoios_nos_cantos(paredes)
        if not apoios:
            raise an.PiscinaInvalida(f"{piscina.nome}: piscina elevada sem viga ou pilar sob o fundo (D-834)")
    kv = piscina.kv if piscina.kv is not None else kv_de_bowles(piscina.tensao_admissivel)
    solo = an.SoloCalc(cota_terreno=cota - float(piscina.desnivel_terreno), kv=kv, gama=float(herda("gama")),
                       gama_sat=float(gama_sat), phi=float(herda("phi")), sobrecarga=float(herda("sobrecarga")),
                       nivel_agua=na)
    torcao = 1.0
    if reservatorio:
        solo = replace(solo, kh=kv * float(criterio(projeto, edificio, "reservatorios_solo_horizontal", piscina.id)))
        torcao = float(criterio(projeto, edificio, "reservatorios_fator_torcao", piscina.id))
    base = piscina.fck or getattr(pavimento, "fck", None) or edificio.fck
    # fck diferenciado de parede ou laje: o menor governa (a favor da segurança, sem fck por superfície; revisão PS.3b)
    proprios = [float(x.fck) for x in (*(paredes_m[i] for i in piscina.paredes), *(lajes_m[i] for i in piscina.lajes))
                if getattr(x, "fck", None)]
    fck = min([float(base), *proprios])
    return an.EntradaPiscina(tuple(paredes), tuple(lajes), regioes, nivel, solo, fck=float(fck), malha=malha,
                             fatores=fatores, cargas_area=tuple(cargas), niveis_agua=niveis, apoios=apoios,
                             reservatorio=reservatorio, tampas=tampas, celulas=celulas,
                             sobrecarga_fundo=float(piscina.sobrecarga_fundo) if reservatorio else 0.0,
                             misula=float(piscina.misula) if reservatorio else 0.0, fator_torcao=torcao)


def apoios_da_piscina(edificio, pavimento, lajes) -> tuple:
    """D-834: os apoios da piscina elevada, do pavimento dela: cada trecho reto do eixo de viga que passa sob uma laje de
    fundo (recortado na caixa da laje, bordas incluídas) e cada pilar que chega ao pavimento com o centro sob uma laje.
    Trecho inclinado em planta fica de fora (o modelo é ortogonal, D-810)."""
    from estructo.geometria.solidos import contorno_do_pilar
    saida = []
    for v in pavimento.vigas:
        pts = [tuple(map(float, p)) for p in v.pontos]
        for k, (a, b) in enumerate(itertools.pairwise(pts)):
            nome = v.nome if len(pts) == 2 else f"{v.nome}.{k + 1}"
            for lj in lajes:
                x0, y0, x1, y1 = _caixa_pts(lj.contorno)
                if abs(a[1] - b[1]) < TOL_COTA and y0 - TOL_COTA <= a[1] <= y1 + TOL_COTA:
                    s0, s1 = max(min(a[0], b[0]), x0), min(max(a[0], b[0]), x1)
                    if s1 - s0 > 1e-3:
                        saida.append(an.ApoioCalc(nome, "viga", ((s0, a[1]), (s1, a[1])), float(v.b), float(v.h)))
                elif abs(a[0] - b[0]) < TOL_COTA and x0 - TOL_COTA <= a[0] <= x1 + TOL_COTA:
                    s0, s1 = max(min(a[1], b[1]), y0), min(max(a[1], b[1]), y1)
                    if s1 - s0 > 1e-3:
                        saida.append(an.ApoioCalc(nome, "viga", ((a[0], s0), (a[0], s1)), float(v.b), float(v.h)))
    for pl in edificio.pilares:
        lance = pl.lance(pavimento.id)
        if lance is None:
            continue
        sec = list(contorno_do_pilar(pl, lance))
        c = (sum(p[0] for p in sec) / len(sec), sum(p[1] for p in sec) / len(sec))
        if any(an.dentro(c, lj.contorno) for lj in lajes):
            saida.append(an.ApoioCalc(pl.nome, "pilar", (c,)))
    return tuple(saida)


def _caixa_pts(contorno) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    return min(xs), min(ys), max(xs), max(ys)

