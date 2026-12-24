"""NLFG.1 (VI.12): o `analitico.nlfg` aplicado ao edifício processado: critérios, combinações de ELU do pórtico (também as
do VTN, como o Pórtico NLFG do TQS) e a seção com a armadura detalhada de cada barra. Sem Qt; m.

- Pilar: a seção e o arranjo escolhidos no dimensionamento do lance, na posição dele na planta (o mesmo giro da
  `pilares.dimensionamento.dimensionar_lance_do_modelo`).
- Viga: as barras que passam no meio da barra do pórtico, nas posições do corte do detalhe (`vigas.armacao.cortes`), com a
  mesa colaborante da entrada da viga, simétrica (só a flexão vertical usa a seção). Barra que passa no corte conta com a
  área inteira, mesmo dentro do comprimento de ancoragem.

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


def analisar(projeto, edificio, pilares: dict, vigas: dict, portico, andamento=None) -> list[nlfg.ResultadoNLFG]:
    """Um `ResultadoNLFG` por pórtico: o principal (com a transição enrijecida, quando há, como os casos verticais do
    TQS) e o do VTN, com «(VTN)» no nome das combinações. `portico`: o do Processamento global."""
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
        saida.append(nlfg.analisar(s, cs, SecoesDoEdificio(edificio, pilares, vigas), crit, passo))
    return saida


class SecoesDoEdificio:
    """`secao_de` do `nlfg.analisar` a partir dos resultados do Processamento global: `pilares` = `ProcessamentoPilares.
    resultados` ({(pilar, lance): ResultadoPilar}); `vigas` = {pavimento: `ProcessamentoGrelha`}."""

    def __init__(self, edificio, pilares: dict, vigas: dict):
        self.edificio, self.pilares, self.vigas = edificio, pilares, vigas
        self._por_id = {p.id: p for p in edificio.pilares}
        self._snap = None
        self._secoes: dict[str, nlfg.SecaoArmada] = {}

    def __call__(self, snap, barra) -> nlfg.SecaoArmada | None:
        if self._snap is not snap:
            self._snap = snap
            self._secoes = {**self._dos_pilares(snap), **self._das_vigas(snap)}
        return self._secoes.get(barra.id)

    def _dos_pilares(self, snap) -> dict:
        saida = {}
        for (pilar_id, lance), barras in _lances(snap).items():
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

    def _das_vigas(self, snap) -> dict:
        grupos: dict[tuple[str, str], list] = {}
        offsets = {o.id: o.vetor for o in snap.offsets}
        for b in snap.barras:
            if nlfg.tipo_da_barra(b) == nlfg.VIGA:
                (xi, yi, _zi), (xj, yj, _zj) = nlfg.pontas(snap, b, offsets)
                grupos.setdefault((snap.no(b.no_j).planta_id, b.origem[0].elemento_id), []).append(
                    (b.id, (0.5 * (xi + xj), 0.5 * (yi + yj))))
        saida = {}
        for (planta, viga_id), barras in grupos.items():
            proc = self.vigas.get(planta)
            vp = proc.vigas.get(viga_id) if proc is not None else None
            if vp is None or vp.armacao is None or vp.dimensionamento is None or vp.protensao is not None:
                continue
            saida.update(secoes_da_viga(vp, barras))
        return saida


def _lances(snap) -> dict:
    """Como `combinacoes._barras_de_pilar`, mas a planta do lance vem de quem é dono da barra inteira (os nós criados na
    subdivisão levam a planta do nó de baixo)."""
    topo: dict[tuple, str] = {}
    grupos: dict[tuple, list] = {}
    for b in snap.barras:
        if nlfg.tipo_da_barra(b) != nlfg.PILAR:
            continue
        o = b.origem[0]
        no = snap.no(b.no_j)
        grupos.setdefault((o.elemento_id, o.ocorrencia, _base(snap, b)), []).append(b)
        chave = (o.elemento_id, o.ocorrencia, _base(snap, b))
        if chave not in topo or no.z > snap.no(topo[chave]).z:
            topo[chave] = no.id
    plantas: dict[tuple, set] = {}
    for (p, oc, _z), no in topo.items():
        plantas.setdefault((p, snap.no(no).planta_id), set()).add(oc)
    saida: dict[tuple[str, str], list] = {}
    for (p, oc, z), barras in grupos.items():
        planta = snap.no(topo[(p, oc, z)]).planta_id
        lance = planta if len(plantas[(p, planta)]) == 1 else f"{planta}#{oc}"
        saida.setdefault((p, lance), []).extend(barras)
    return saida


def _base(snap, b) -> float:
    """Cota da base do lance: a da base da barra menos o começo do intervalo dela (m a partir da base do lance)."""
    ini = b.origem[0].intervalo
    return round(min(snap.no(b.no_i).z, snap.no(b.no_j).z) - (ini[0] if ini else 0.0), 2)


def secoes_da_viga(vp, barras) -> dict[str, nlfg.SecaoArmada]:
    """{barra: seção armada} de uma viga; `barras` = [(id, (x, y) do meio da barra na planta)]."""
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.concreto.secao.geometria import Barra
    from estructo.concreto.secao.materiais import Aco
    from estructo.vigas import armacao as am
    from estructo.vigas.entrada import posicao_no_eixo
    ent, par = vp.dimensionamento.entrada, vp.dimensionamento.parametros
    k = 1.0 / math.cos(ent.inclinacao)
    s_de = {}
    for bid, p in barras:
        s = posicao_no_eixo(ent.eixo, p)[0] * k
        s_de[bid] = min(max(s, ent.s_inicio), ent.s_fim)
    pedidos = tuple((s, "") for s in sorted(set(s_de.values())))
    cortes = am.cortes(vp.armacao, replace(vp.dimensionamento, entrada=replace(ent, cortes_extras=pedidos)))
    por_s = {round(c.s, 6): c for c in cortes if c.secao == am.CORTE_PEDIDO}
    concreto, aco = Concreto(par.fck), Aco(fyk=par.fyk)
    memo, saida = {}, {}
    for bid, s in s_de.items():
        c = por_s.get(round(s, 6))
        if c is None or not c.barras:
            continue
        if c.s not in memo:
            bw, h = c.bw * CM, c.h * CM
            contorno = _contorno(bw, h, ent.mesa_em(s))
            yg = SecaoConcreto(concreto, [contorno]).centroide[1]
            memo[c.s] = nlfg.SecaoArmada(SecaoConcreto(
                concreto, [[(x, y - yg) for x, y in contorno]], [],
                [Barra(q.x * CM - bw / 2.0, q.y * CM - yg, q.phi, aco) for q in c.barras]), nlfg.VIGA)
        saida[bid] = memo[c.s]
    return saida


def _contorno(bw: float, h: float, mesa) -> list[tuple[float, float]]:
    """Retângulo ou T de mesa simétrica, com x = 0 no meio da alma e y = 0 na face de baixo."""
    a = bw / 2.0
    if mesa is None or mesa[1] >= h - 1e-9:
        return [(-a, 0.0), (a, 0.0), (a, h), (-a, h)]
    b, y = a + mesa[0] / 2.0, h - mesa[1]
    return [(-a, 0.0), (a, 0.0), (a, y), (b, y), (b, h), (-b, h), (-b, y), (-a, y)]


__all__ = ["SUFIXO_VTN", "SecoesDoEdificio", "analisar", "criterios", "secoes_da_viga"]
