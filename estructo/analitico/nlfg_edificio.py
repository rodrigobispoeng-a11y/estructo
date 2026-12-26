"""NLFG.1 (VI.12): o `analitico.nlfg` aplicado ao edifício processado: critérios, combinações de ELU do pórtico (também as
do VTN, como o Pórtico NLFG do TQS) e a seção com a armadura detalhada de cada barra. Sem Qt; m.

- Pilar: a seção e o arranjo escolhidos no dimensionamento do lance, na posição dele na planta (o mesmo giro da
  `pilares.dimensionamento.dimensionar_lance_do_modelo`).
- Viga: as barras que passam em cada ponto, nas posições do corte do detalhe (`vigas.armacao.cortes`), com a mesa
  colaborante da entrada da viga, simétrica (só a flexão vertical usa a seção). Na rigidez a barra conta inteira; na
  verificação, só a parte da força que a ancoragem reta desenvolve até ali.

Fora (None, a barra fica com a rigidez inicial e sem verificação): viga protendida (a relação N-M-1/r não leva a armadura
ativa), lâmina de pilar-parede (o arranjo é do pilar inteiro), elemento sem detalhe.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo import criterios as cr
from estructo.analitico import combinacoes as cm
from estructo.analitico import nlfg
from estructo.fundacoes.blocos import cargas as cb

CM = 0.01
SUFIXO_VTN = " (VTN)"


def criterios(projeto, edificio) -> nlfg.CriteriosNLFG:
    def v(chave: str) -> float:
        return float(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    return nlfg.CriteriosNLFG(
        compr_viga=v("nlfg_compr_viga"), compr_pilar=v("nlfg_compr_pilar"), curva_obliqua=v("nlfg_curva_obliqua") >= 0.5,
        multiplicador_vigas=v("nlfg_multiplicador_vigas"), multiplicador_pilares=v("nlfg_multiplicador_pilares"),
        fluencia=v("nlfg_fluencia"), desaprumo_x=v("nlfg_desaprumo_x") / 1000.0,
        desaprumo_y=v("nlfg_desaprumo_y") / 1000.0, momento_minimo=v("nlfg_momento_minimo") >= 0.5,
        gama_f3=v("p_delta_gama_f3"), voltas_rigidez=int(round(v("nlfg_voltas_rigidez"))),
        momento_por_gama_f3=v("nlfg_momento_por_gama_f3") >= 0.5)


def analisar(projeto, edificio, pilares: dict, vigas: dict, portico, andamento=None,
             processos: int = 1, cancelar=None) -> list[nlfg.ResultadoNLFG]:
    """Um `ResultadoNLFG` por pórtico: o principal (com a transição enrijecida, quando há, como os casos verticais do
    TQS) e o do VTN, com «(VTN)» no nome das combinações. `portico`: o do Processamento global.
    `processos` e `cancelar`: os do `nlfg.analisar`."""
    snap, _res, combs = portico[0], portico[1], portico[2]
    enrijecido, vtn = getattr(portico, "enrijecido", None), getattr(portico, "vtn", None)
    elu = [c for c in combs if c.finalidade == cb.ELU]
    if not elu:
        raise ValueError("NLFG: o pórtico não tem combinação de ELU")
    modelos = [(enrijecido[0] if enrijecido is not None else snap, elu)]
    if vtn is not None:
        modelos.append((vtn[0], [replace(c, nome=c.nome + SUFIXO_VTN) for c in elu]))
    crit, total, saida = criterios(projeto, edificio), len(elu) * len(modelos), []
    for i, (s, cs) in enumerate(modelos):
        passo = None if andamento is None else (lambda k, _n, i=i: andamento(i * len(elu) + k, total))
        saida.append(nlfg.analisar(s, cs, SecoesDoEdificio(edificio, pilares, vigas, s), crit, passo,
                                   elastico=None if enrijecido is None else snap, processos=processos,
                                   cancelar=cancelar))
    return saida


class SecoesDoEdificio:
    """`secao_de` do `nlfg.analisar` a partir dos resultados do Processamento global: `pilares` = `ProcessamentoPilares.
    resultados` ({(pilar, lance): ResultadoPilar}); `vigas` = {pavimento: `ProcessamentoGrelha`}; `portico`: o snapshot
    antes da subdivisão, que diz o lance de cada barra."""

    def __init__(self, edificio, pilares: dict, vigas: dict, portico):
        self.edificio, self.pilares, self.vigas = edificio, pilares, vigas
        self._por_id = {p.id: p for p in edificio.pilares}
        self._snap = None
        self._das_vigas: dict[str, nlfg.SecaoArmada] = {}
        self._dos_pilares = self._pilares(portico)

    def __call__(self, snap, barra, original: str) -> nlfg.SecaoArmada | None:
        if self._snap is not snap:
            self._snap, self._das_vigas = snap, self._vigas(snap)
        return self._dos_pilares.get(original) or self._das_vigas.get(barra.id)

    def _pilares(self, portico) -> dict:
        """{barra do pórtico antes da subdivisão: seção}: todos os pedaços levam a armadura do lance da barra de origem."""
        saida = {}
        for (pilar_id, lance), barras in cm._barras_de_pilar(portico).items():
            pilar = self._por_id.get(pilar_id)
            r = self.pilares.get((pilar_id, lance)) or self.pilares.get((pilar_id, lance.partition("#")[0]))
            escolha = getattr(r, "escolha", None)
            if pilar is None or escolha is None or any(cm._lamina_da_barra(b) for b in barras):
                continue
            a = nlfg.SecaoArmada(escolha.secao, nlfg.PILAR, self._giro(pilar, lance))
            saida.update((b.id, a) for b in barras)
        return saida

    def _giro(self, pilar, lance: str) -> float:
        from estructo.modelo import pavimento_tipo as pt
        from estructo.pilares.dimensionamento import geometria_do_lance
        from estructo.pilares.poligono_equivalente import equivalente
        planta, _, n = lance.partition("#")
        p = pt.ler(pilar, planta, int(n) if n else 1)
        geo, lc = equivalente(p, p.lance(planta))
        return math.degrees(geo.angulo) + geometria_do_lance(geo, lc)[5]

    def _vigas(self, snap) -> dict:
        grupos: dict[tuple[str, str], list] = {}
        offsets = {o.id: o.vetor for o in snap.offsets}
        for b in snap.barras:
            if nlfg.tipo_da_barra(b) == nlfg.VIGA:
                pi, pj = nlfg.pontas(snap, b, offsets)
                grupos.setdefault((snap.no(b.no_j).planta_id, b.origem[0].elemento_id), []).append(
                    (b.id, pi[:2], pj[:2]))
        saida = {}
        for (planta, viga_id), barras in grupos.items():
            proc = self.vigas.get(planta)
            vp = proc.vigas.get(viga_id) if proc is not None else None
            if vp is None or vp.armacao is None or vp.dimensionamento is None or vp.protensao is not None:
                continue
            saida.update(secoes_da_viga(vp, barras))
        return saida


def secoes_da_viga(vp, barras) -> dict[str, nlfg.SecaoArmada]:
    """{barra: seção armada} de uma viga; `barras` = [(id, ponta i, ponta j)] na planta. A rigidez usa o corte do meio da
    barra; a verificação, o de cada estação, com a área das barras reduzida dentro da ancoragem reta."""
    from estructo.concreto.secao import Concreto
    from estructo.concreto.secao.materiais import Aco
    from estructo.vigas import armacao as am
    from estructo.vigas.entrada import posicao_no_eixo
    ent, par = vp.dimensionamento.entrada, vp.dimensionamento.parametros
    k = 1.0 / math.cos(ent.inclinacao)

    def em(p) -> float:
        return min(max(posicao_no_eixo(ent.eixo, p)[0] * k, ent.s_inicio), ent.s_fim)

    s_de = {}
    for bid, pi, pj in barras:
        si, sj = em(pi), em(pj)
        s_de[bid] = tuple((x, round(si + x * (sj - si), 6)) for x in nlfg.ESTACOES_VIGA)
    pedidos = tuple((s, "") for s in sorted({s for v in s_de.values() for _x, s in v}))
    cortes = am.cortes(vp.armacao, replace(vp.dimensionamento, entrada=replace(ent, cortes_extras=pedidos)))
    por_s = {round(c.s, 6): c for c in cortes if c.secao == am.CORTE_PEDIDO}
    concreto, aco, lb = Concreto(am.fck_das_barras(ent, par, True)), Aco(fyk=par.fyk), am._lb_porta(vp.dimensionamento)
    memo: dict = {}

    def secao(s: float, ancorada: bool):
        c = por_s.get(s)
        if c is None or not c.barras:
            return None
        if (s, ancorada) not in memo:
            fracoes = _fracoes_ancoradas(vp.armacao, s, lb) if ancorada else {}
            memo[s, ancorada] = _secao_do_corte(c, ent.mesa_em(s), concreto, aco, fracoes, ent)
        return memo[s, ancorada]

    saida = {}
    for bid, estacoes in s_de.items():
        meio = secao(estacoes[len(estacoes) // 2][1], False)
        verificar = tuple((x, secao(s, True)) for x, s in estacoes)
        if meio is not None and all(q is not None for _x, q in verificar):
            saida[bid] = nlfg.SecaoArmada(meio, nlfg.VIGA, estacoes=verificar)
    return saida


def _secao_do_corte(c, mesa, concreto, aco, fracoes: dict[int, list[float]], ent=None):
    """`fracoes`: por marca, a fração ancorada de cada barra dela que passa no corte (sem a marca: inteira)."""
    from estructo.concreto.secao import SecaoConcreto
    from estructo.concreto.secao.geometria import Barra
    bw, h = c.bw * CM, c.h * CM
    alma, base = bw, None
    if ent is not None and ent.peca is not None and ent.peca.bw is not None:         # PRE.6d: a alma e a mesa de baixo da peça
        alma, base = ent.alma(bw), (ent.peca.b_fundo, ent.peca.mesa_fundo)
    contorno = _contorno(alma, h, mesa, base)
    yg = SecaoConcreto(concreto, [contorno]).centroide[1]
    barras, vez = [], {}
    for q in c.barras:
        f, k = fracoes.get(q.marca), vez.get(q.marca, 0)
        vez[q.marca] = k + 1
        phi = q.phi * math.sqrt(f[k] if f is not None and k < len(f) else 1.0)
        if phi >= 3.0:                              # menos que isso não conta (limite do `geometria.Barra`)
            barras.append(Barra(q.x * CM - bw / 2.0, q.y * CM - yg, phi, aco))
    return SecaoConcreto(concreto, [[(x, y - yg) for x, y in contorno]], [], barras)


def _fracoes_ancoradas(armacao, s: float, lb) -> dict[int, list[float]]:
    """{marca: fração de cada barra que passa em s}: fração da força de escoamento que a barra desenvolve ali, σs/fyd =
    distância à ponta reta/ℓb (9.4.2.4 e 9.4.2.5), nada antes de ℓb,mín. Ponta com gancho conta ancorada. Peça por peça: na
    emenda por traspasse as duas têm a mesma marca, e uma cresce enquanto a outra diminui."""
    saida: dict[int, list[float]] = {}
    for b in armacao.barras:
        if not b.s0 - 1e-6 <= s <= b.s1 + 1e-6:
            continue
        pontas = ([] if b.gancho_e > 0 or b.ancorada_e else [s - b.s0]) + (
            [] if b.gancho_d > 0 or b.ancorada_d else [b.s1 - s])
        f = 1.0
        if pontas:
            d, l_b = min(pontas), lb(b.phi, b.face)
            minimo = max(0.3 * l_b, 10.0 * b.phi / 1000.0, 0.10)
            f = 0.0 if d < minimo - 1e-9 else min(1.0, d / l_b)
        saida.setdefault(armacao.marca(b), []).extend([f] * b.qtd)
    return saida


def _contorno(bw: float, h: float, mesa, base=None) -> list[tuple[float, float]]:
    """Retângulo ou T de mesa simétrica, com x = 0 no meio da alma e y = 0 na face de baixo. `base`: (largura, espessura) da
    mesa de baixo da peça pré-moldada."""
    a = bw / 2.0
    direita = [(a, 0.0)]
    if base is not None and base[0] > bw + 1e-9 and base[1] > 1e-9:
        direita = [(base[0] / 2.0, 0.0), (base[0] / 2.0, base[1]), (a, base[1])]
    if mesa is None or mesa[1] >= h - 1e-9:
        direita.append((a, h))
    else:
        b, y = a + mesa[0] / 2.0, h - mesa[1]
        direita += [(a, y), (b, y), (b, h)]
    esquerda = [(-x, y) for x, y in reversed(direita)]
    return [esquerda[-1], *direita, *esquerda[:-1]]


__all__ = ["SUFIXO_VTN", "SecoesDoEdificio", "analisar", "criterios", "secoes_da_viga"]
