"""Vento e desaprumo como casos do pórtico espacial (fatia 1 de vento e estabilidade, 27/11/2026). Sem Qt; kN, m.

Forças por piso: `estructo.cargas.forcas_vento` (NBR 6123:2023; S2 pela cota do critério `vento_cota_s2`, D-366).
Ca de cada caso: o digitado na aba Vento ou o do cálculo automático (`estructo.cargas.arrasto`, D-472).

Larguras (D-366): a faixa entre o piso k e o k+1 tem a largura ℓ1 da planta da ocorrência k+1 (vigas com a largura,
lajes e seções dos pilares), projetada perpendicular ao vento, como em `arrasto.dimensoes`.

Aplicação no pórtico (hipótese D-366): a força de cada piso vai aos nós de topo dos lances de pilar que chegam ao
piso (só os pilares com «Recebe vento»; nenhum marcado = todos), como cargas nodais horizontais na direção do caso;
a meia faixa abaixo do 1º piso (`na_base`) vai ao pé dos lances da cota mais baixa e passa à reação (S.11e3c).
O TQS V22 também põe o vento nos nós dos pilares (FOR0001.POR do Mod-Padrão). A divisão entre os nós é pela largura
de fachada de cada um (células entre os pontos médios das coordenadas transversais, limitadas pela extensão da
planta) mais uma parcela linear que leva a resultante ao centro da fachada deslocado da excentricidade:
    Fi = wi·[F/W + F·(sr − s̄)·(si − s̄)/I],  W = Σwi,  s̄ = Σwi·si/W,  I = Σwi·(si − s̄)²,
com sr = centro da extensão ± e (NBR 6123:2023, 6.1.4; e = excentricidade da aba × largura da planta do piso).
Nós na mesma linha transversal (até 1 cm) dividem a célula em partes iguais. Assim ΣFi = F e a resultante
passa em sr (provado no teste). Todos os nós na mesma linha transversal (I = 0): força dividida pelas larguras e a
torção F·(sr − s̄) como momento em torno de Z, dividido igualmente entre os nós.

Piso com planta diferente da de cima (D-2627, critério `vento_faixa_de_cima_no_pe`, como o TQS): a meia faixa de cima
do piso vai ao pé dos lances que nascem nele e a resultante fica no centro da fachada da planta de cima; a meia faixa
de baixo segue nos topos dos lances que chegam, com a planta do próprio piso. Com «não», a força inteira do piso vai
aos topos dos lances que chegam (D-366). Com os mesmos nós e a mesma extensão as duas regras coincidem.

Casos: com excentricidade, dois por direção («Vento 90° +e» e «Vento 90° -e», D-367, decisão do Eng. Rodrigo de
27/11/2026: 8 casos com os ângulos padrão); sem excentricidade, um («Vento 90°»). Tipo «vento» (ψ0 = 0,6, ψ1 = 0,3,
ψ2 = 0, NBR 6118:2023, tabela 11.2), conjunto ELU_horizontal, como o desaprumo (S.6).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.cargas import arrasto
from estructo.cargas import forcas_vento as fv
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo.conjuntos_metalicos import banzos_de_pilar

CONJUNTO = dp.CONJUNTO
TOL_COTA = 0.05          # m: nó de topo de lance a esta distância da cota do piso pertence ao piso
TOL_LINHA = 0.01         # m: nós a esta distância transversal estão na mesma linha (dividem a largura)


@dataclass(frozen=True)
class CasoDeVento:
    nome: str
    angulo: float                # rad
    sinal: int                   # +1, −1 ou 0 (sem excentricidade)
    forcas: fv.ForcasVento
    ca_origem: str
    cota_inicial: float | None = None    # onde o vento começa (D-3091); None = o piso mais baixo


def nome_do_caso(angulo: float, sinal: int) -> str:
    g = math.degrees(angulo) % 360.0
    texto = f"Vento {round(g, 6):g}°"
    return texto if sinal == 0 else f"{texto} {'+e' if sinal > 0 else '-e'}"


def _pontos(edificio, inst):
    por_pav = {p.id: p for p in edificio.pavimentos}
    return arrasto._pontos_da_planta(edificio, por_pav[inst.pavimento_id], inst.indice)


def _transversal(angulo):
    return -math.sin(angulo), math.cos(angulo)


def _extensao(pontos, angulo):
    tx, ty = _transversal(angulo)
    s = [x * tx + y * ty for x, y in pontos]
    return (min(s), max(s)) if s else None


def _mesma_extensao(a, b) -> bool:
    return (a is None and b is None) or (a is not None and b is not None
                                         and all(abs(p - q) <= 1e-6 for p, q in zip(a, b)))


def larguras_das_faixas(edificio, angulo: float) -> list[float]:
    """ℓ1 de cada faixa entre ocorrências consecutivas: a planta da ocorrência de cima (0 sem elementos)."""
    inst = edificio.instancias()
    saida = []
    for cima in inst[1:]:
        ext = _extensao(_pontos(edificio, cima), angulo)
        saida.append(round(ext[1] - ext[0], 9) if ext else 0.0)
    return saida


def _valor(projeto, edificio, chave):
    from estructo import criterios as cr
    return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor


def cota_inicial_do_caso(projeto, edificio, digitada: float | None) -> float | None:
    """D-3091: onde o vento começa. A cota digitada; vazia, com o critério `vento_cota_inicial_no_terreo` (padrão, como o
    TQS), o piso Térreo mais baixo; sem Térreo, ou com ele no nível mais baixo, None (o piso mais baixo)."""
    if digitada is not None or not bool(_valor(projeto, edificio, "vento_cota_inicial_no_terreo")):
        return digitada
    return arrasto.cota_do_terreo(edificio)


def casos_do_edificio(projeto, edificio) -> tuple[list[CasoDeVento], list[str]]:
    """Os casos de vento do edifício (forças características por piso) e os avisos. Sem V0 informado: nenhum caso."""
    v = edificio.vento
    avisos: list[str] = []
    if not v.informado:
        return [], ["VENTO-SEM-V0: V0 não informado na aba Vento; o pórtico fica sem vento"]
    inst = edificio.instancias()
    if len(inst) < 2:
        return [], ["VENTO-PISOS: edifício com um piso só; o pórtico fica sem vento"]
    modo = str(_valor(projeto, edificio, "vento_cota_s2"))
    exc = float(v.excentricidade) / 100.0
    sinais = (1, -1) if exc > 0.0 else (0,)
    casos = []
    for caso in v.casos:
        cota = cota_inicial_do_caso(projeto, edificio, caso.cota_inicial)
        if caso.ca is not None:
            ca, origem = float(caso.ca), "Ca digitado na aba Vento"
        else:
            r = arrasto.calcular(edificio, caso.angulo, cota, v.turbulencia)
            if r.ca is None:
                avisos.append(f"VENTO-CA: {nome_do_caso(caso.angulo, 0)} sem Ca ({r.motivo}); caso fora do pórtico")
                continue
            ca, origem = float(r.ca), r.motivo
            avisos += [f"VENTO-CA: {nome_do_caso(caso.angulo, 0)}: {a}" for a in r.dimensoes.avisos]
        f = fv.forcas_por_piso([i.cota for i in inst], larguras_das_faixas(edificio, caso.angulo), ca, v.v0, v.s1,
                               v.s3, v.categoria, v.classe, modo=modo, cota_inicial=cota,
                               excentricidade=exc)
        for s in sinais:
            casos.append(CasoDeVento(nome_do_caso(caso.angulo, s), caso.angulo, s, f, origem, cota))
    return casos, avisos


def _pela_posicao(item) -> tuple:
    """A2 (revisão do código, 10/12/2026): os nós de um piso pela posição, não pela ordem das barras (que segue o id):
    a ordem decide as somas da distribuição da força do piso."""
    no = item[0]
    return (round(no.x, 6), round(no.y, 6), round(no.z, 6), no.id)


def recebem_vento(edificio) -> set[str]:
    """Os ids dos pilares que recebem vento (nenhum marcado: todos) e dos banzos dos pilares treliçados metálicos (D-3145)."""
    marcados = {p.id for p in edificio.pilares if getattr(p, "recebe_vento", True)} | banzos_de_pilar(edificio)
    return marcados or {p.id for p in edificio.pilares}


def _pontas_em_z(snap: ct.AnalysisSnapshot, nos, recebe):
    """[(barra, nó de baixo, nó de cima, z da ponta de baixo, z da de cima)] dos trechos não horizontais de `recebe`. No banzo do pilar treliçado o
    z é o da ponta da barra, que pode estar fora do nó: o dela é o da viga que chega ali (D-3145)."""
    offs = None
    for b in snap.barras:
        if b.tipo != "portico" or not b.origem or b.origem[0].elemento_id not in recebe:
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        za, zc = a.z, c.z
        if b.origem[0].motivo == "barra_metalica":
            offs = {o.id: o.vetor for o in snap.offsets} if offs is None else offs
            (pa, _a, _oa), (pc, _c, _oc) = dp._pontas(snap, b, offs)  # noqa: SLF001
            za, zc = pa[2], pc[2]
        if abs(za - zc) < 1e-6:
            continue
        yield (b, a, c, za, zc) if za < zc else (b, c, a, zc, za)


def _nos_dos_pisos(snap: ct.AnalysisSnapshot, cotas, recebe) -> dict[int, list[tuple[ct.NoAnalitico, str]]]:
    """{índice do piso: [(nó de topo de lance de pilar, id do pilar)]}. `recebe`: ids dos pilares que recebem vento."""
    nos = {n.id: n for n in snap.nos}
    achados: dict[int, dict[str, tuple[ct.NoAnalitico, str]]] = {}
    for b, _pe, topo, _z0, z in _pontas_em_z(snap, nos, recebe):
        k = min(range(len(cotas)), key=lambda i: abs(cotas[i] - z))
        if abs(cotas[k] - z) <= TOL_COTA:
            achados.setdefault(k, {})[topo.id] = (topo, b.origem[0].elemento_id)
    return {k: sorted(v.values(), key=_pela_posicao) for k, v in achados.items()}     # A2: soma pela posição


def _nos_dos_pes(snap: ct.AnalysisSnapshot, cotas, recebe) -> dict[int, list[tuple[ct.NoAnalitico, str]]]:
    """{índice do piso: [(nó de pé de lance de pilar que nasce no piso, id do pilar)]} (D-2627)."""
    nos = {n.id: n for n in snap.nos}
    achados: dict[int, dict[str, tuple[ct.NoAnalitico, str]]] = {}
    for b, pe, _topo, z, _z1 in _pontas_em_z(snap, nos, recebe):
        k = min(range(len(cotas)), key=lambda i: abs(cotas[i] - z))
        if abs(cotas[k] - z) <= TOL_COTA:
            achados.setdefault(k, {})[pe.id] = (pe, b.origem[0].elemento_id)
    return {k: sorted(v.values(), key=_pela_posicao) for k, v in achados.items()}


def _nos_da_base(snap: ct.AnalysisSnapshot, cota: float, recebe) -> list[tuple[ct.NoAnalitico, str]]:
    """Nós de pé dos lances de pilar que nascem na cota do piso mais baixo (D-366: a meia faixa de baixo vai ao pé do
    lance, como no .POR do TQS V22); nenhum: os nós dos vínculos dos pilares que recebem vento."""
    nos = {n.id: n for n in snap.nos}
    pe: dict[str, tuple[ct.NoAnalitico, str]] = {}
    por_no: dict[str, str] = {}
    for b, baixo, alto, z, _z1 in _pontas_em_z(snap, nos, recebe):
        por_no.setdefault(baixo.id, b.origem[0].elemento_id)
        por_no.setdefault(alto.id, b.origem[0].elemento_id)
        if abs(z - cota) <= TOL_COTA:
            pe[baixo.id] = (baixo, b.origem[0].elemento_id)
    if pe:
        return sorted(pe.values(), key=_pela_posicao)
    return sorted(((nos[v.no], por_no[v.no]) for v in snap.vinculos if v.no in por_no), key=_pela_posicao)


def distribuir(posicoes, forca: float, extensao: tuple[float, float], alvo: float) -> tuple[list[float], float]:
    """(forças nos nós, momento que sobra quando todos estão na mesma linha). `posicoes`: coordenada transversal de
    cada nó; a resultante das forças passa em `alvo` (ver o cabeçalho)."""
    n = len(posicoes)
    lo, hi = extensao
    # nós na mesma linha transversal (tolerância TOL_LINHA) formam um grupo: a célula do grupo vai em partes iguais
    ordem = sorted(range(n), key=lambda i: posicoes[i])
    grupos: list[list[int]] = []
    for i in ordem:
        if grupos and abs(posicoes[i] - posicoes[grupos[-1][0]]) <= TOL_LINHA:
            grupos[-1].append(i)
        else:
            grupos.append([i])
    s = [min(max(sum(posicoes[i] for i in g) / len(g), lo), hi) for g in grupos]
    cortes = [lo] + [0.5 * (a + b) for a, b in zip(s, s[1:])] + [hi]
    w_g = [max(cortes[j + 1] - cortes[j], 0.0) for j in range(len(grupos))]
    if sum(w_g) <= 1e-12:
        w_g = [1.0] * len(grupos)
    w = [0.0] * n
    for g, wg in zip(grupos, w_g):
        for i in g:
            w[i] = wg / len(g)
    W = sum(w)
    sb = sum(wi * si for wi, si in zip(w, posicoes)) / W
    inercia = sum(wi * (si - sb) ** 2 for wi, si in zip(w, posicoes))
    if inercia <= 1e-9 * max(W, 1.0):
        return [forca * wi / W for wi in w], forca * (alvo - sb)
    k = forca * (alvo - sb) / inercia
    return [wi * (forca / W + k * (si - sb)) for wi, si in zip(w, posicoes)], 0.0


def com_vento(snap: ct.AnalysisSnapshot, edificio, casos: list[CasoDeVento],
              base_no_primeiro_piso: bool = False,
              faixa_de_cima_no_pe: bool = False, _hash: bool = True) -> tuple[ct.AnalysisSnapshot, list[str]]:
    """O snapshot com um caso por `CasoDeVento` (cargas nodais nos nós de topo dos lances de pilar de cada piso e, a meia
    faixa da base, no pé dos lances da cota mais baixa). `base_no_primeiro_piso` (D-2351, critério
    `vento_base_no_primeiro_piso`, como o TQS V26): a meia faixa da base soma-se à força do 1º piso.
    `faixa_de_cima_no_pe` (D-2627, critério `vento_faixa_de_cima_no_pe`, como o TQS): a meia faixa acima de cada piso
    vai ao pé dos lances que nascem nele, com a extensão da planta de cima."""
    if not casos:
        return snap, []
    inst = edificio.instancias()
    cotas = [i.cota for i in inst]
    recebe, banzos = recebem_vento(edificio), banzos_de_pilar(edificio)
    pisos = _nos_dos_pisos(snap, cotas, recebe)
    pes = _nos_dos_pes(snap, cotas, recebe) if faixa_de_cima_no_pe else {}
    existentes = {k.id for k in snap.casos}
    exc = float(edificio.vento.excentricidade) / 100.0
    novos_casos, nodais, avisos = list(snap.casos), list(snap.cargas_nodais), []
    base_nos = None
    for caso in casos:
        if caso.nome in existentes:
            raise ValueError(f"o snapshot já tem o caso {caso.nome}")
        dx, dy = math.cos(caso.angulo), math.sin(caso.angulo)
        tx, ty = _transversal(caso.angulo)
        novos_casos.append(ct.CasoAnalise(
            caso.nome, CONJUNTO, f"vento NBR 6123:2023, Ca = {caso.forcas.ca:g} ({caso.ca_origem}), "
            f"S2 {caso.forcas.modo}", tipo=cb.VENTO))
        base = []
        pisos_caso = list(caso.forcas.pisos)
        if base_no_primeiro_piso and caso.forcas.na_base > 1e-9 and pisos_caso:
            # D-2351: como o FOR0001.POR do TQS V26, a meia faixa de baixo vai ao nó do 1º piso (o de menor cota)
            k1 = min(range(len(pisos_caso)), key=lambda i: pisos_caso[i].cota)
            pisos_caso[k1] = replace(pisos_caso[k1], forca=pisos_caso[k1].forca + caso.forcas.na_base)
        elif caso.forcas.na_base > 1e-9:
            # D-366 (S.11e3c, 29/11/2026): a meia faixa de baixo do primeiro piso vai ao pé dos lances, como o TQS; sobre
            # o apoio ela passa direto à reação (o cortante na base e a carga horizontal das fundações a contam)
            if base_nos is None:
                base_nos = _nos_da_base(snap, cotas[0], recebe)
            base = [fv.ForcaPiso(-1, cotas[0], caso.forcas.na_base, 0.0, 0.0)] if base_nos else []
            if base_nos and abs(base_nos[0][0].z - cotas[0]) > TOL_COTA and base:
                avisos.append(f"VENTO-BASE: {caso.nome}: nenhum pilar nasce na cota mais baixa; "
                              f"{caso.forcas.na_base:.2f} kN nos vínculos dos pilares")
            if not base_nos:
                avisos.append(f"VENTO-BASE: {caso.nome}: sem pé de pilar na base; {caso.forcas.na_base:.2f} kN fora do "
                              f"pórtico")
        for piso in pisos_caso + base:
            k = max(piso.indice, 0)                # −1: pé dos lances do piso mais baixo
            nos = pisos.get(piso.indice, []) if piso.indice >= 0 else base_nos
            if not nos:
                avisos.append(f"VENTO-PISO: {caso.nome}: {inst[k].nome} sem pilar que chegue ao piso; "
                              f"{piso.forca:.2f} kN fora do pórtico")
                continue
            ext = _extensao(_pontos(edificio, inst[k]), caso.angulo)
            partes = [(piso.forca, nos, ext)]
            if faixa_de_cima_no_pe and piso.de_cima > 1e-9 and pes.get(k) and k + 1 < len(inst):
                ext_cima = _extensao(_pontos(edificio, inst[k + 1]), caso.angulo)
                if [n.id for n, _p in pes[k]] != [n.id for n, _p in nos] or not _mesma_extensao(ext, ext_cima):
                    partes = [(piso.forca - piso.de_cima, nos, ext), (piso.de_cima, pes[k], ext_cima)]
            no_piso: dict[str, list] = {}          # nó: [nó, pilar, força, momento]; as duas partes somam no mesmo nó
            for forca, nos_parte, ext_parte in partes:
                pos = [n.x * tx + n.y * ty for n, _p in nos_parte]
                if ext_parte is None:
                    ext_parte = (min(pos), max(pos))
                e = exc * (ext_parte[1] - ext_parte[0])        # 6.1.4: e pela largura da planta da parte (D-366)
                alvo = 0.5 * (ext_parte[0] + ext_parte[1]) + caso.sinal * e
                forcas, mz = distribuir(pos, forca, ext_parte, alvo)
                for (no, pilar), f in zip(nos_parte, forcas):
                    soma = no_piso.setdefault(no.id, [no, pilar, 0.0, 0.0])
                    soma[2] += f
                    soma[3] += -mz / len(nos_parte)
            for no, pilar, f, m in no_piso.values():
                origem = (ct.OrigemAnalitica(pilar, 0, "carga", None, inst[k].indice, 1, "vento"),)
                # momento de Z de uma força F·d em s·t: (t × d)z·s·F = −s·F; o que sobra vai como momento nodal
                sobe = piso.cota - no.z if pilar in banzos else 0.0            # o nó do banzo fica no eixo da viga, abaixo do piso
                nodais.append(ct.CargaNodal(ct.id_curto("CV", caso.nome, no.id), caso.nome, no.id, (ct.arred(f * dx), ct.arred(f * dy), 0.0),
                                            (ct.arred(-f * dy * sobe) + 0.0, ct.arred(f * dx * sobe) + 0.0, ct.arred(m)), origem))
    novo = replace(snap, casos=tuple(novos_casos), cargas_nodais=tuple(nodais), hash="")
    return (ct.com_hash(novo) if _hash else novo), avisos


def ligado(projeto, edificio) -> bool:
    return float(_valor(projeto, edificio, "analise_acoes_horizontais")) >= 0.5


def acoes_horizontais(projeto, edificio, snap: ct.AnalysisSnapshot,
                      _hash: bool = True) -> tuple[ct.AnalysisSnapshot, list[str]]:
    """Desaprumo (S.6, θa dos critérios) e vento no snapshot, quando o critério `analise_acoes_horizontais` está
    ligado (D-368: desligado até a comparação com o TQS); desligado devolve o snapshot como veio.
    `_hash=False` (PG.60, uso interno): o snapshot mudado sai com o hash vazio, para quem ainda vai mexer nele."""
    if not ligado(projeto, edificio):
        return snap, []
    casos, av = casos_do_edificio(projeto, edificio)
    from estructo.analitico import dinamica_vento as dv
    _dinamica, casos, av_din = dv.do_projeto(projeto, edificio, snap, casos)       # DIN.3: só com o critério ligado
    av = av + av_din
    snap, avisos = desaprumo_do_edificio(projeto, edificio, snap, casos)
    from estructo.analitico import vento_cobertura as vcb
    na_cobertura = vcb.com_cpi(edificio)
    snap, av2 = com_vento(snap, edificio, casos, base_no_primeiro_piso(projeto, edificio),
                          faixa_de_cima_no_pe(projeto, edificio), _hash=_hash and not na_cobertura)
    if na_cobertura:                       # MET.21c2 e MET.21e: a pressão do telhado nas terças e a da parede nos pilares, com os cpi
        snap, av3 = vcb.com_vento_na_cobertura(edificio, snap, {c.nome: c.angulo for c in casos})
        av2 = av2 + av3
        snap = ct.com_hash(snap) if _hash else snap
    return snap, avisos + av + av2


def base_no_primeiro_piso(projeto, edificio) -> bool:
    """D-2351: o critério `vento_base_no_primeiro_piso` (padrão sim, como o TQS)."""
    return bool(_valor(projeto, edificio, "vento_base_no_primeiro_piso"))


def faixa_de_cima_no_pe(projeto, edificio) -> bool:
    """D-2627: o critério `vento_faixa_de_cima_no_pe` (padrão sim, como o TQS)."""
    return bool(_valor(projeto, edificio, "vento_faixa_de_cima_no_pe"))


def desaprumo_do_edificio(projeto, edificio, snap: ct.AnalysisSnapshot, casos: list[CasoDeVento]):
    """O desaprumo no snapshot (S.6, θa dos critérios): com o critério `desaprumo_regra_30` (padrão), direção a direção
    pela regra de 30 % de 11.3.3.4.1 contra os casos de vento (D-376); desligado, as quatro direções com θ1,mín
    (D-215). Devolve (snapshot, avisos)."""
    theta, explicacao = dp.theta_do_projeto(projeto, edificio)
    avisos = [f"DESAPRUMO: {explicacao}"]
    if float(_valor(projeto, edificio, "desaprumo_no_portico")) < 0.5:
        # AT.3 (D-2242): como o TQS, o desaprumo não entra no pórtico; fica só o momento (o «Mig» do PORALF), com θ1
        # sem o mínimo, por direção, para o relatório
        sem_minimo, _ = dp.theta_do_projeto(projeto, edificio, minimo=False)
        z0 = dp.cota_da_base(snap)
        medido, _ = dp.com_desaprumo(snap, sem_minimo, _hash=False)
        mig = {d: dp.momento_de_tombamento(medido, dp.nome_do_caso(d), d, z0) for d in dp.DIRECOES}
        texto = ", ".join(f"{d:g}° {m:.1f}" for d, m in mig.items())
        avisos.append(f"DESAPRUMO-FORA: desaprumo fora do pórtico, como o TQS (critério «desaprumo_no_portico», "
                      f"D-2242); momento de desaprumo (θ1 sem o mínimo, kN·m): {texto}")
        return snap, avisos
    if float(_valor(projeto, edificio, "desaprumo_regra_30")) < 0.5:
        snap, _mapa = dp.com_desaprumo(snap, theta)
        return snap, avisos
    sem_minimo, _ = dp.theta_do_projeto(projeto, edificio, minimo=False)
    z0 = dp.cota_da_base(snap)
    momentos: dict[float, list[float]] = {}
    for c in casos:
        momentos.setdefault(round(math.degrees(c.angulo), 6) % 360.0, []).append(c.forcas.momento_na_base(z0))
    snap, av = dp.com_desaprumo_pelo_vento(snap, theta, sem_minimo, momentos, z0)
    return snap, avisos + av


__all__ = [
    "CasoDeVento",
    "acoes_horizontais",
    "base_no_primeiro_piso",
    "casos_do_edificio",
    "com_vento",
    "desaprumo_do_edificio",
    "distribuir",
    "faixa_de_cima_no_pe",
    "larguras_das_faixas",
    "ligado",
    "nome_do_caso",
]
