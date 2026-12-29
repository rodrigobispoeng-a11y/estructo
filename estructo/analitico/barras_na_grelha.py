"""O que as barras e os nós de aço soltos descarregam nas vigas, na grelha da planta (AS.9i9, D-4360). Sem Qt.

A barra de `edificio.barras_metalicas` só existe no pórtico (`barras_soltas`). A flecha e a fissuração das vigas saem da grelha do pavimento, que não a
via: a viga tinha a barra no ELU e não no serviço. Aqui a força que ela faz na viga, caso a caso, sai do pórtico já resolvido e entra na grelha, como a
normal do pilar que nasce na viga (`pilares_nascendo`, D-1055).

Força no nó da viga = − Σ (forças de ponta das barras de aço ligadas ali, levadas ao nó: M + r × F) + cargas lançadas no nó de aço + reação do apoio dele.
É a ação e reação no corpo livre do nó (Beer e Johnston, *Mecânica Vetorial para Engenheiros: Estática*, 9.ª ed., seções 3.16 e 4.1).

Como no pilar que nasce na viga, esta carga não vai ao pórtico pela transferência, em que a barra já existe: entra em `vigas.processamento.grelha_carregada`
e não em `cargas.carregar_grelha`.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace

import numpy as np

from estructo.analitico import barras_soltas as bs
from estructo.analitico import cargas as cg
from estructo.analitico import contrato as ct
from estructo.geometria import poligonos as pg
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.ids import ordem_estavel
from estructo.modelo.requadros_na_planta import MOTIVO_APOIO as MOTIVO_NO_REQUADRO

MOTIVO = "barra_na_viga"
COMPONENTES = (2, 3, 4)            # FZ, MX e MY globais; as forças no plano do piso e MZ não entram na grelha
DESPREZIVEL = 1e-6                 # kN e kN·m
FOLGA_EM_PLANTA, FOLGA_NA_ALTURA = 0.10, 1.5         # m: `vigas_com_aco` acha a mais, nunca a menos
NA_PONTA = 0.25                    # m: da ponta da viga na grelha ao eixo do requadro que a apoia, no máximo a meia mesa e a folga
DO_ACO = (bs.MOTIVO, bs.MOTIVO_DO_NO)


def tem_aco_solto(edificio) -> bool:
    return bool(edificio.barras_metalicas or edificio.nos_metalicos)


def vigas_com_aco(edificio, pavimento_id: str) -> set[str]:
    """As vigas da planta em que alguma barra ou nó de aço solto pode se apoiar, em qualquer ocorrência, pela posição deles. Vazio na planta sem lajes
    e só com vigas de aço, que se verificam pelo pórtico; com laje, a flecha e os esforços dela saem da grelha, qualquer que seja a viga."""
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or not tem_aco_solto(edificio) or (not pav.lajes and all(v.perfil for v in pav.vigas)):
        return set()
    linhas = np.array([(*b.inicio, *b.fim) for b in edificio.barras_metalicas] + [(*n.ponto, *n.ponto) for n in edificio.nos_metalicos], dtype=float)
    menor, maior = np.minimum(linhas[:, :3], linhas[:, 3:]), np.maximum(linhas[:, :3], linhas[:, 3:])
    saida = set()
    for inst in edificio.instancias_de(pavimento_id):
        for v in pav.vigas:
            r = pt.ler(v, pavimento_id, inst.indice)
            longe = r.b / 2 + FOLGA_EM_PLANTA
            altura = r.h + max(abs(r.dfs), abs(r.dfs_fim or 0.0)) + FOLGA_NA_ALTURA
            for a, b in zip(r.pontos, r.pontos[1:]):
                a, b = tuple(map(float, a[:2])), tuple(map(float, b[:2]))
                perto = (menor[:, 0] <= max(a[0], b[0]) + longe) & (maior[:, 0] >= min(a[0], b[0]) - longe) & \
                    (menor[:, 1] <= max(a[1], b[1]) + longe) & (maior[:, 1] >= min(a[1], b[1]) - longe) & \
                    (menor[:, 2] <= inst.cota + altura) & (maior[:, 2] >= inst.cota - altura)
                if any(_distancia(a, b, tuple(q[:2]), tuple(q[3:5])) <= longe for q in linhas[perto].tolist()):
                    saida.add(v.id)
                    break
    return saida


def _distancia(a, b, c, d) -> float:
    """Entre os segmentos ab e cd, em planta."""
    if pg.segmentos_se_tocam(a, b, c, d):
        return 0.0
    return min(pg.distancia_ponto_segmento(p, *s) for p, s in ((a, (c, d)), (b, (c, d)), (c, (a, b)), (d, (a, b))))


def forcas_do_portico(edificio, portico) -> dict[tuple, dict[str, float]]:
    """{(MOTIVO, viga, x, y, componente): {caso: kN ou kN·m}} do aço solto em cada viga, nos casos verticais do pórtico: o da transição enrijecida, quando
    há, como a normal do pilar que nasce na viga. No piso repetido, a grelha é uma só: em cada ponto vale a ocorrência que mais pesa nele."""
    if portico is None or not tem_aco_solto(edificio):
        return {}
    guardadas = getattr(portico, "__dict__", {}).get("_aco_nas_vigas")
    if guardadas is None:
        guardadas = _das_ocorrencias(edificio, *(getattr(portico, "enrijecido", None) or (portico[0], portico[1])))
        if hasattr(portico, "__dict__"):
            portico.__dict__["_aco_nas_vigas"] = guardadas
    return guardadas


def _das_ocorrencias(edificio, snap, resultados) -> dict[tuple, dict[str, float]]:
    casos = [c.id for c in snap.casos if c.conjunto_id == "ELU_vertical" and c.id in resultados]
    repeticoes = {v.id: [i.indice for i in edificio.instancias_de(p.id)] for p in edificio.pavimentos for v in p.vigas}
    pontos = defaultdict(dict)                                   # {(viga, x, y): {ocorrência: casos × 6}}
    for no, (viga, ocorrencia) in _nos_das_vigas(edificio, snap).items():
        n = snap.no(no)
        f = np.array([_no_no(snap, resultados[c], c, no) for c in casos])
        if np.abs(f[:, COMPONENTES]).max(initial=0.0) > DESPREZIVEL:
            pontos[viga, round(n.x, 3), round(n.y, 3)][ocorrencia] = f
    saida = {}
    for (viga, x, y), por_ocorrencia in pontos.items():
        nada = np.zeros((len(casos), 6))
        f = max((por_ocorrencia.get(k, nada) for k in repeticoes[viga]), key=lambda q: (round(-q[:, 2].sum(), 6), np.abs(q[:, 3:5]).sum()))
        if f is not nada:
            saida.update({(MOTIVO, viga, x, y, k): dict(zip(casos, f[:, k].tolist())) for k in COMPONENTES})
    return saida


def _nos_das_vigas(edificio, snap) -> dict[str, tuple[str, int]]:
    """{nó: (viga, ocorrência)} dos nós de viga em que chega aço solto. O nó no pilar que apoia a viga fica fora: ali a força desce por ele."""
    z = {n.id: n.z for n in snap.nos}
    com_aco = {n for b in snap.barras if b.origem and b.origem[0].motivo == bs.MOTIVO for n in (b.no_i, b.no_j)}
    com_aco |= {n.id for n in snap.nos if any(o.motivo == bs.MOTIVO_DO_NO for o in n.origem)}
    apoiados = {v.no for v in snap.vinculos if not (v.origem and v.origem[0].motivo in DO_ACO)}
    apoiados |= {max((b.no_i, b.no_j), key=z.get) for b in snap.barras if b.origem and b.origem[0].motivo == "lance_pilar"}
    nomes = {v.id: (k, v.nome) for k, p in enumerate(edificio.pavimentos) for v in p.vigas}
    saida = {}
    for b in snap.barras:
        o = b.origem[0] if b.tipo == "portico" and b.origem else None
        if o is None or o.motivo != "trecho_viga" or o.elemento_id not in nomes:
            continue
        for n in (b.no_i, b.no_j):
            if n in com_aco and n not in apoiados and (n not in saida or nomes[o.elemento_id] < nomes[saida[n][0]]):
                saida[n] = o.elemento_id, o.ocorrencia
    return saida


def _no_no(snap, resultado, caso: str, no: str) -> np.ndarray:
    """(FX, FY, FZ, MX, MY, MZ) globais do aço solto no nó, no caso."""
    ligadas, offsets, cargas, reacoes = _indices(snap)
    total = np.zeros(6)
    for b, ponta, offset in ligadas.get(no, ()):
        eixos = np.array(resultado.eixos[b])                     # x, y e z locais nas linhas
        f = np.array(resultado.esforcos[b][6 * ponta:6 * ponta + 6])
        forca, momento = eixos.T @ f[:3], eixos.T @ f[3:]
        total[:3] -= forca
        total[3:] -= momento + np.cross(offsets.get(offset, (0.0, 0.0, 0.0)), forca)
    for c in cargas.get(no, ()):
        if c.caso == caso:
            total += (*c.forca, *c.momento)
    for v in reacoes.get(no, ()):
        total += resultado.reacoes.get(v, resultado.reacoes.get(no, np.zeros(6)))
    return total


def _indices(snap) -> tuple[dict, dict, dict, dict]:
    guardados = snap.__dict__.get("_aco_por_no")
    if guardados is None:
        ligadas, cargas, reacoes = defaultdict(list), defaultdict(list), defaultdict(list)
        for b in snap.barras:
            if b.origem and b.origem[0].motivo == bs.MOTIVO:
                ligadas[b.no_i].append((b.id, 0, b.offset_i))
                ligadas[b.no_j].append((b.id, 1, b.offset_j))
        for c in snap.cargas_nodais:
            if c.origem and c.origem[0].motivo == bs.MOTIVO_DO_NO:
                cargas[c.no].append(c)
        for v in snap.vinculos:
            if v.origem and v.origem[0].motivo in DO_ACO:
                reacoes[v.no].append(v.id)
        guardados = ligadas, {o.id: o.vetor for o in snap.offsets}, cargas, reacoes
        snap.__dict__["_aco_por_no"] = guardados
    return guardados


def carregar(edificio, snap: ct.AnalysisSnapshot, pavimento_id: str, ocorrencia: int, do_portico: dict | None) -> ct.AnalysisSnapshot:
    """A grelha carregada com o que o aço solto descarrega nas vigas dela. `do_portico`: a `forcas_do_portico`; None (grelha sem o pórtico resolvido) deixa a
    carga fora, com aviso."""
    if not tem_aco_solto(edificio) or next((p.valor for p in snap.parametros if p.chave == "nivel_auxiliar"), 0):
        return snap
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    diag, novas = [], []
    if do_portico is None:
        tocadas = vigas_com_aco(edificio, pavimento_id)
        diag = [ct.Diagnostico("aviso", "K4-BARRA-SEM-PORTICO", f"{v.nome}: sem o pórtico resolvido, a carga das barras e dos nós de aço que se apoiam na viga "
                               "fica fora da flecha e da fissuração (D-4360)", v.id) for v in sorted(pav.vigas, key=ordem_estavel) if v.id in tocadas]
    else:
        novas = _concentradas(pav, snap, ocorrencia, do_portico, diag)
    if not novas and not diag:
        return snap
    diagnosticos = tuple(sorted(set(snap.diagnosticos) | set(diag), key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    return ct.com_hash(replace(snap, cargas_concentradas=tuple(sorted((*snap.cargas_concentradas, *novas), key=ct.ordem_de_cargas(snap))),
                               diagnosticos=diagnosticos))


def _presos_nos_requadros(snap) -> dict[str, list[tuple[tuple[float, float], tuple[bool, ...]]]]:
    """{viga: [(ponto, restrições)]} dos apoios da grelha nos requadros do piso metálico."""
    saida = defaultdict(list)
    for v in snap.vinculos:
        if v.origem and v.origem[0].motivo == MOTIVO_NO_REQUADRO:
            n = snap.no(v.no)
            for o in v.origem:
                saida[o.elemento_id].append(((n.x, n.y), v.restricoes))
    return saida


def _concentradas(pav, snap, ocorrencia: int, do_portico: dict, diag: list) -> list[ct.CargaConcentrada]:
    vigas, por_ponto, novas = {v.id: v for v in pav.vigas}, defaultdict(dict), []
    for chave, valores in do_portico.items():
        if chave[0] == MOTIVO and chave[1] in vigas:
            _m, viga, x, y, componente = chave
            for caso, valor in valores.items():
                por_ponto[viga, x, y].setdefault(caso, np.zeros(6))[componente] = valor
    if not por_ponto:
        return []
    geo, casos, barras = cg._Geometria(snap), {c.id for c in snap.casos}, defaultdict(list)          # noqa: SLF001
    for b in snap.barras:
        if b.tipo == "grelha_viga":
            barras[b.origem[0].elemento_id].append(b.id)
    presos = _presos_nos_requadros(snap)
    for (viga, x, y), por_caso in por_ponto.items():
        v = vigas[viga]
        for q, restricoes in presos.get(viga, ()):               # D-4510: ali a grelha tem o apoio, e a reação é dele
            if math.dist(q, (x, y)) <= NA_PONTA:
                por_caso = {caso: np.where(restricoes, 0.0, f) for caso, f in por_caso.items()}
        perto = [(round(d, 9), geo.ordem(i), i, t, p) for i in barras[viga] for t, p, d in (cg._projecao(geo, i, (x, y)),)]             # noqa: SLF001
        if not perto:
            diag.append(ct.Diagnostico("aviso", "K4-BARRA-SEM-VIGA", f"{v.nome}: a grelha não tem barra desta viga; a carga do aço que se apoia nela fica "
                                       "fora da flecha e da fissuração (D-4360)", v.id))
            continue
        _d, _o, barra, pos, p = min(perto)
        origem = (ct.OrigemAnalitica(viga, v.revisao, "carga", None, ocorrencia, 1, MOTIVO),)
        for caso, f in por_caso.items():
            if np.abs(f).max() <= DESPREZIVEL:
                continue
            if caso not in casos:
                diag.append(ct.Diagnostico("aviso", "K4-BARRA-CASO", f"{v.nome}: o caso «{caso}» do pórtico não existe na grelha; a parcela dele que vem do aço "
                                           "apoiado na viga fica fora da flecha e da fissuração (D-4360)", v.id))
                continue
            forca = (0.0, 0.0, f[2])
            mx, my, _mz = cg._transporte((x - p[0], y - p[1], 0.0), forca)                          # noqa: SLF001
            novas.append(ct.CargaConcentrada(ct.id_curto("BN", caso, barra, viga, x, y), caso, barra, ct.arred(pos), (0.0, 0.0, ct.arred(f[2])),
                                             (ct.arred(f[3] + mx), ct.arred(f[4] + my), 0.0), origem))
    return novas
