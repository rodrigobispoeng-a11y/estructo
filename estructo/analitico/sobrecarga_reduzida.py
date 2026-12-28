"""D-2079 (OBRA-7, 13/12/2026): redução da carga variável nos pilares e nas fundações, como o TQS.

O TQS monta, para o grupo de combinações ELU2 «Pilares e fundações», o caso ACID_R («cargas acidentais reduzidas»):
a carga variável de cada piso multiplicada por (1 − redutor do piso), com o redutor lido dos dados do edifício
(FLCARRPO.LST, quadro «Fatores de redução de sobrecarga por piso»; OBRA-7: 0 nos três pisos de cima, 0,20 e 0,40 nos
dois seguintes, 0,60 nos de baixo). As combinações de vigas e lajes (ELU1) e as de serviço seguem com a carga inteira.

Regra da norma (NBR 6120:2019, 6.12, redução das cargas variáveis; o texto do projeto de revisão de 2017, tabela 6.10,
lido em 13/12/2026): nos pilares e nas fundações, a carga variável dos pisos acima do elemento pode ser multiplicada
por 1,0 (até 3 pisos), 0,8 (4 pisos), 0,6 (5 pisos) e 0,4 (6 pisos ou mais), contados de cima para baixo. Como o TQS,
o redutor é do piso: o 4º piso a partir do topo tem 20 % de redução, o 5º 40 % e os outros 60 %, e a carga acumulada
num pilar soma cada piso com o seu fator. A redução é OPCIONAL e informada pelo engenheiro, como no TQS (Eng. Rodrigo,
13/12/2026: «o TQS permite a redução; é opcional e inserida pelo usuário»): só o redutor do pavimento
(`Pavimento.redutor_sobrecarga`, digitado ou importado do TQS) reduz; sem ele, a carga vai inteira. A regra da norma
fica como sugestão (`sugestao_nbr`), e os usos que ela exclui (reservatório, cobertura, depósito…) ficam com ele.

No pórtico o caso «Variável reduzida» tem as mesmas cargas do caso «Variável», cada uma × (1 − redutor) do nível em
que está (o nó da barra: a planta e a ocorrência do nó; no pilar, o nó de cima, D-590), no mesmo conjunto de rigidez.
Ele não entra no gerador de combinações: as combinações de ELU e características dos pilares e das fundações trocam a
parcela «Variável» por ele, com o mesmo fator (`combinacoes_de_pilares`). Sem pórtico, sem trocar nada.
"""
from __future__ import annotations

from dataclasses import replace

from estructo.analitico import contrato as ct

CASO = "Variável reduzida"
ORIGINAL = "Variável"
TIPO = "variável reduzida"       # fora do gerador (`combinacoes.combinacoes`) e dos casos verticais da estabilidade
CRITERIO = "cargas_reducao_sobrecarga"
# NBR 6120:2019, 6.12: fração REDUZIDA do piso contado de cima (1º, 2º, 3º: 0; 4º: 20 %; 5º: 40 %; 6º em diante: 60 %)
REDUCAO_NBR = (0.0, 0.0, 0.0, 0.20, 0.40)
REDUCAO_MAXIMA_NBR = 0.60


def ligado(projeto, edificio) -> bool:
    from estructo import criterios as cr
    try:
        v = cr.valor_efetivo(CRITERIO, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id)
    except KeyError:
        return False
    return float(v.valor) >= 0.5


def reducao_nbr(posicao_do_topo: int) -> float:
    """Fração reduzida do piso na posição `posicao_do_topo` (1 = o piso mais alto), NBR 6120:2019, 6.12."""
    k = posicao_do_topo - 1
    return REDUCAO_NBR[k] if 0 <= k < len(REDUCAO_NBR) else REDUCAO_MAXIMA_NBR


def redutores(edificio) -> dict[tuple[str, int], float]:
    """(id do pavimento, ocorrência) → fração reduzida da carga variável daquele nível: o redutor informado no
    pavimento (`redutor_sobrecarga`, digitado ou importado do TQS); sem ele, 0 (carga inteira). A redução é opcional e
    do engenheiro, como no TQS (Eng. Rodrigo, 13/12/2026): a regra da NBR 6120 só sugere (`sugestao_nbr`)."""
    saida = {}
    for i in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == i.pavimento_id)
        r = getattr(pav, "redutor_sobrecarga", None)
        saida[(i.pavimento_id, i.indice)] = float(r) if r is not None else 0.0
    return saida


def sugestao_nbr(edificio) -> dict[tuple[str, int], float]:
    """A regra da NBR 6120:2019, 6.12, contada de cima, por (id do pavimento, ocorrência): só a sugestão para o
    engenheiro preencher os redutores (os usos que a norma exclui ficam com ele)."""
    inst = sorted(edificio.instancias(), key=lambda i: -i.cota)
    return {(i.pavimento_id, i.indice): reducao_nbr(pos) for pos, i in enumerate(inst, start=1)}


def _nivel_da_barra(snap, barra_id: str, posicao: float | None = None):
    b = _barra(snap, barra_id)
    ni, nj = snap.no(b.no_i), snap.no(b.no_j)
    if b.tipo == "portico" and abs(ni.z - nj.z) > abs(ni.x - nj.x) + abs(ni.y - nj.y):
        no = ni if ni.z > nj.z else nj               # pilar: o lance é da planta de cima (D-590)
    elif posicao is not None:
        L = ((ni.x - nj.x) ** 2 + (ni.y - nj.y) ** 2 + (ni.z - nj.z) ** 2) ** 0.5
        no = ni if posicao <= L / 2 else nj
    else:
        no = ni
    return no.planta_id, no.ocorrencia


def _barra(snap, barra_id: str):
    indice = snap.__dict__.get("_indice_barras_reduzida")
    if indice is None:
        indice = {b.id: b for b in snap.barras}
        object.__setattr__(snap, "_indice_barras_reduzida", indice)
    return indice[barra_id]


def _escala(v, f):
    return tuple(f * x for x in v)


def com_variavel_reduzida(projeto, edificio, snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot:
    """O pórtico com o caso «Variável reduzida» (D-2079), com o critério ligado e o caso «Variável» no snapshot;
    senão o mesmo snapshot."""
    original = next((c for c in snap.casos if c.id == ORIGINAL), None)
    if original is None or any(c.id == CASO for c in snap.casos) or not ligado(projeto, edificio):
        return snap
    red = redutores(edificio)
    if not any(r > 0.0 for r in red.values()):
        return snap                                   # nenhum redutor informado: sem o caso (carga inteira)

    da_viga = {v.id: pav.id for pav in edificio.pavimentos for v in pav.vigas}

    def fator(nivel, origem=()) -> float:
        """A carga da viga é da planta dela, também na ponta ligada à base do pilar, cujo nó é da planta de cima (D-4280)."""
        o = next((o for o in origem if o.elemento_id in da_viga), None)
        return 1.0 - red.get((da_viga[o.elemento_id], o.ocorrencia) if o is not None else nivel, 0.0)
    cargas = [replace(c, id=f"{c.id}~R", caso=CASO, q=_escala(c.q, fator(_nivel_da_barra(snap, c.barra_id), _barra(snap, c.barra_id).origem[:1])))
              for c in snap.cargas if c.caso == ORIGINAL]
    conc = []
    for c in snap.cargas_concentradas:
        if c.caso == ORIGINAL:
            f = fator(_nivel_da_barra(snap, c.barra_id, c.posicao), _barra(snap, c.barra_id).origem[:1])
            conc.append(replace(c, id=f"{c.id}~R", caso=CASO, forca=_escala(c.forca, f),
                                momento=_escala(c.momento, f)))
    nodais = []
    for c in snap.cargas_nodais:
        if c.caso == ORIGINAL:
            n = snap.no(c.no)
            f = fator((n.planta_id, n.ocorrencia), c.origem)
            nodais.append(replace(c, id=f"{c.id}~R", caso=CASO, forca=_escala(c.forca, f),
                                  momento=_escala(c.momento, f)))
    sup = []
    cascas = {k.id: k for k in snap.cascas}
    for c in snap.cargas_de_superficie:
        if c.caso == ORIGINAL:
            nos = [snap.no(i) for i in cascas[c.casca_id].nos]
            alto = max(nos, key=lambda n: n.z)
            f = fator((alto.planta_id, alto.ocorrencia))
            sup.append(replace(c, id=f"{c.id}~R", caso=CASO, pressao=_escala(c.pressao, f), q=_escala(c.q, f)))
    caso = replace(original, id=CASO, tipo=TIPO, psi=None,
                   descricao="variável com a redução por piso nos pilares e fundações (NBR 6120, 6.12; D-2079)")
    return ct.com_hash(replace(snap, casos=snap.casos + (caso,), cargas=snap.cargas + tuple(cargas),
                               cargas_concentradas=snap.cargas_concentradas + tuple(conc),
                               cargas_nodais=snap.cargas_nodais + tuple(nodais),
                               cargas_de_superficie=snap.cargas_de_superficie + tuple(sup)))


_TROCADAS: list = [None]          # (combs, snapshot, saída): a última troca, para a 2ª ordem guardada (PG.23)


def esquecer() -> None:
    """Solta as últimas combinações trocadas e o pórtico delas (PG.63)."""
    _TROCADAS[0] = None


def combinacoes_de_pilares(snap, combs: list) -> list:
    """As combinações de ELU e características dos pilares e das fundações com «Variável» trocada por «Variável
    reduzida» (mesmo fator), como o grupo ELU2 do TQS; as de serviço ficam com a carga inteira. Sem o caso no pórtico,
    as mesmas. A mesma lista de entrada dá a mesma lista de saída (a 2ª ordem fica guardada pela identidade)."""
    if not any(c.id == CASO for c in snap.casos):
        return combs
    ult = _TROCADAS[0]
    if ult is not None and ult[0] is combs and ult[1] is snap:
        return ult[2]
    from estructo.fundacoes.blocos.cargas import CARACTERISTICA, ELU
    saida = [replace(c, parcelas=tuple((CASO if k == ORIGINAL else k, f) for k, f in c.parcelas))
             if c.finalidade in (ELU, CARACTERISTICA) and any(k == ORIGINAL for k, _f in c.parcelas) else c
             for c in combs]
    _TROCADAS[0] = (combs, snap, saida)
    return saida
