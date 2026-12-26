"""Esforços da punção da laje lisa pelo pórtico espacial, no Modelo VI (VI.11e6c, D-2739).

No Modelo VI as lajes estão no pórtico. O TQS tira a força e os momentos da punção dali: o que ele imprime em cada
pilar é o salto dos esforços do pilar no nó do piso (esforço logo abaixo − logo acima), dos lances de baixo e de cima.
A grelha do pavimento, com o pilar apoiado em molas, dá momentos menores (60 a 85 % nos pilares medidos), contra a
segurança.

Equilíbrio do nó: a soma das ações das barras do pilar nele mais a ação da laje é nula, então a ação da laje sobre o
pilar é menos a soma das forças que as barras do pilar entregam ao nó. A reação devolvida é a do pilar na laje, no
sentido das reações da grelha (`do_modelo.esforcos_do_pilar`), com os momentos em torno do eixo do pilar na planta.

As vigas de transição e o VTN entram como nas vigas (`vigas.processamento.esforco_do_portico`): o pórtico das
transições enrijecidas no lugar do elástico e a envoltória com o VTN; os casos horizontais × 0,95·γz (15.7.2); o
pavimento repetido, com todas as ocorrências.

O pórtico da obra grande ocupa gigabytes e não vai aos processos de trabalho: os esforços já reduzidos ficam no objeto
do projeto (fora dos campos gravados), com a chave do conteúdo do modelo, e vão com ele aos processos.
"""
from __future__ import annotations

from estructo import criterios as cr
from estructo.fundacoes.blocos import cargas as cb

CRITERIO = "puncao_esforcos_do_portico"
ATRIBUTO = "_puncao_do_portico"          # no Projeto: {id do edifício: (chave do modelo, {planta: {pilar: [...]}})}
DAS_ETAPAS = "_puncao_das_etapas"         # PRE.10b: {id do edifício: {planta: {pilar: [`EsforcoPilar`]}}}, com a chave do outro
SEM_PORTICO = ("esforços da punção pela grelha do pavimento, sem os do pórtico espacial neste pilar; no Modelo VI os "
               "momentos da grelha costumam ser menores que os do pórtico (D-2739)")


def vale(projeto, edificio, pavimento_id: str | None = None) -> bool:
    """Modelo VI com o critério ligado. No Modelo IV as lajes não estão no pórtico: fica a grelha."""
    return (getattr(edificio, "modelo_estrutural", "IV") == "VI"
            and _sim(cr.valor_efetivo(CRITERIO, getattr(projeto, "criterios", ()) or (), edificio.norma,
                                     edificio=edificio.id, pavimento=pavimento_id).valor))


def _sim(valor) -> bool:
    return valor is True or str(valor).strip().lower() in ("sim", "1", "1.0", "true")


def _pontas(snap, pilares: set[str]) -> dict:
    """{(planta, ocorrência, pilar): [(barra, 0 | 6, (x, y) da ponta)]}: as pontas das barras dos lances nos nós do pilar
    na planta. Ficam fora o nó do meio do lance (escada), que não é do pilar na planta, e o da base, que leva a planta do
    lance de cima mas não tem lance embaixo."""
    lances = [b for b in snap.barras if b.tipo == "portico" and b.origem[0].motivo == "lance_pilar"
              and b.origem[0].elemento_id in pilares]
    topos = {(b.origem[0].elemento_id, b.no_j) for b in lances}
    saida: dict = {}
    for b in lances:
        pilar = b.origem[0].elemento_id
        for k, ident, off in ((0, b.no_i, b.offset_i), (6, b.no_j, b.offset_j)):
            no = snap.no(ident)
            if (pilar, ident) not in topos or not any(x.motivo == "pilar" and x.elemento_id == pilar for x in no.origem):
                continue
            v = snap.offset(off).vetor if off else (0.0, 0.0, 0.0)
            saida.setdefault((no.planta_id, no.ocorrencia, pilar), []).append((b.id, k, (no.x + v[0], no.y + v[1])))
    return saida


def reacao_do_pilar(resultado, pontas, centro) -> tuple[float, float, float]:
    """(Fz, Mx, My) do pilar na laje num caso, em torno do eixo vertical por `centro` (kN, kN·m): menos a soma das
    ações das pontas das barras do pilar no nó, com M = Σ(Mᵢ + rᵢ × Fᵢ)."""
    f = mx = my = 0.0
    for barra, k, (x, y) in pontas:
        s, e = resultado.esforcos[barra], resultado.eixos[barra]
        fz = sum(s[k + i] * e[i][2] for i in range(3))
        f -= fz
        mx -= sum(s[k + 3 + i] * e[i][0] for i in range(3)) + (y - centro[1]) * fz
        my -= sum(s[k + 3 + i] * e[i][1] for i in range(3)) - (x - centro[0]) * fz
    return f, mx, my


def modelos_do_elu(projeto, edificio, portico) -> list[tuple]:
    """[(sufixo do nome, snapshot, resultados, combinações de ELU)] dos pórticos que valem no dimensionamento, com os casos
    horizontais × 0,95·γz (15.7.2): o principal, ou o das transições enrijecidas no lugar dele, e o VTN. Também das lajes
    (`lajes.do_portico`)."""
    from estructo.vigas import processamento as pv
    from estructo.vigas import segunda_ordem as so
    snap, resultados, combs, _avisos = portico
    combs = [c for c in combs if c.finalidade == cb.ELU]
    fatores = so.do_projeto(projeto, edificio, portico)
    auxiliares = so.dos_auxiliares(projeto, edificio, portico) if fatores else {}
    modelos = [("", snap, resultados, fatores)]
    enrijecido, vtn = getattr(portico, "enrijecido", None), getattr(portico, "vtn", None)
    if enrijecido is not None:
        extra = (" (transição enrijecida)", *enrijecido, (auxiliares or {}).get("enrijecido", fatores))
        modelos = [*modelos, extra] if pv._elastico_com_transicao(projeto, edificio) else [extra]
    if vtn is not None:
        modelos.append((" (VTN)", *vtn, (auxiliares or {}).get("vtn", fatores)))
    return [(sufixo, s, res, so.majorar(snap, combs, fat) if fat else combs) for sufixo, s, res, fat in modelos]


def calcular(projeto, edificio, portico) -> dict:
    """{planta: {pilar: [(combinação de ELU, F, Mx, My)]}} dos pilares candidatos à punção sem viga chegando."""
    from estructo.puncao import do_modelo as dm
    centros: dict = {}
    for pav in edificio.pavimentos:
        for p in dm.pilares_candidatos(edificio, pav) if pav.lajes and vale(projeto, edificio, pav.id) else ():
            poli, lance = dm.secao_do_pilar(edificio, pav, p)
            if dm.vigas_no_pilar(pav, poli):
                continue
            try:
                centros[pav.id, p.id] = dm.pilar_calcpunc(p, poli, lance)[1]
            except dm.ErroPuncao:                    # seção sem verificação: só esse pilar fica fora, com o aviso dela
                continue
    if not centros:
        return {}
    varias = {pid: len({i.indice for i in edificio.instancias_de(pid)}) > 1 for pid, _p in centros}
    saida: dict = {}
    for sufixo, s, res, majoradas in modelos_do_elu(projeto, edificio, portico):
        for (planta, ocorrencia, pilar), pontas in _pontas(s, {p for _pid, p in centros}).items():
            centro = centros.get((planta, pilar))
            if centro is None:
                continue
            casos = {n: reacao_do_pilar(r, pontas, centro) for n, r in res.items()}
            lista = saida.setdefault(planta, {}).setdefault(pilar, [])
            for c in majoradas:
                if any(n not in casos for n, _f in c.parcelas):
                    continue
                nome = f"{c.nome}{sufixo}" + (f" (ocorrência {ocorrencia})" if varias[planta] else "")
                lista.append((nome, *(float(sum(f * casos[n][g] for n, f in c.parcelas)) for g in range(3))))
    return saida


# --- guardados no projeto ----------------------------------------------------------------------------------------------
def guardar(projeto, edificio, portico) -> dict | None:
    """Calcula e guarda com a chave do modelo; `portico` None (não resolvido) também fica guardado, para a punção não
    tentar resolvê-lo de novo em cada planta. O cálculo que falha vale como sem o pórtico, e não derruba quem chama (as
    lajes, as vigas e o global)."""
    if not vale_no_edificio(projeto, edificio):
        return None
    from estructo import execucao_global as eg
    try:
        dados = calcular(projeto, edificio, portico) if portico is not None else None
    except Exception:                    # noqa: BLE001 (a punção fica na grelha, avisada)
        dados = None
    from estructo.aplicacoes import etapas_no_calculo as ec
    projeto.__dict__[DAS_ETAPAS] = {**(projeto.__dict__.get(DAS_ETAPAS) or {}),
                                    edificio.id: ec.na_puncao(portico) if portico is not None else None}
    todos = dict(projeto.__dict__.get(ATRIBUTO) or {})
    todos[edificio.id] = (eg.chave_do_portico(projeto, edificio), dados)
    projeto.__dict__[ATRIBUTO] = todos
    return dados


def vale_no_edificio(projeto, edificio) -> bool:
    """Alguma planta com laje lê o pórtico: a do Modelo VI e, no pré-moldado, a de qualquer modelo com etapas de montagem."""
    from estructo.aplicacoes.etapas_no_calculo import tem_etapas
    return any(p.lajes and (vale(projeto, edificio, p.id) or tem_etapas(edificio)) for p in edificio.pavimentos)


def em_dia(projeto, edificio) -> bool:
    """Há esforços guardados para o modelo como está agora."""
    from estructo import execucao_global as eg
    chave, _dados = (projeto.__dict__.get(ATRIBUTO) or {}).get(edificio.id, (None, None))
    return chave is not None and chave == eg.chave_do_portico(projeto, edificio)


def garantir(projeto, edificio) -> dict | None:
    """Os esforços do modelo como está agora: os guardados; senão os do pórtico guardado pelo último global ou, sem ele,
    do pórtico resolvido aqui. None quando o pórtico não resolve."""
    if not vale_no_edificio(projeto, edificio):
        return None
    from estructo import execucao_global as eg
    if em_dia(projeto, edificio):
        return projeto.__dict__[ATRIBUTO][edificio.id][1]
    try:
        portico = eg.portico_completo(projeto, edificio, "punção das lajes")
    except Exception:                    # noqa: BLE001 (o pórtico que não resolve: a punção fica na grelha, avisada)
        portico = None
    return guardar(projeto, edificio, portico)


def da_planta(projeto, edificio, pavimento_id: str) -> dict | None:
    """{pilar: [(combinação, F, Mx, My)]} da planta; None sem o pórtico. Só chamar com `vale`."""
    dados = garantir(projeto, edificio)
    return None if dados is None else dados.get(pavimento_id, {})


def das_etapas_na_planta(projeto, edificio, pavimento_id: str) -> dict | None:
    """PRE.10b (D-3616): {pilar: [`EsforcoPilar`]} das etapas de montagem na planta; {} sem etapas e None quando o pórtico não resolve."""
    from estructo.aplicacoes.etapas_no_calculo import tem_etapas
    if not tem_etapas(edificio) or not vale_no_edificio(projeto, edificio):
        return {}
    garantir(projeto, edificio)
    dados = (projeto.__dict__.get(DAS_ETAPAS) or {}).get(edificio.id)
    return None if dados is None else dados.get(pavimento_id, {})
