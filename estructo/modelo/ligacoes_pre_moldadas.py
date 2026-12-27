"""Ligação da viga pré-moldada com os apoios, para a análise (PRE.6a, ADR-0022, D-2835 e D-2836). Sem Qt.

Como no TQS PREO: a peça nasce biapoiada e carrega o peso próprio, a laje e a capa com as pontas livres para girar; só
depois da solidarização a ligação transmite momento, e só para as cargas que vêm depois. Em cada ponta de peça apoiada:
- viga não solidarizada: articulada em todos os casos;
- viga solidarizada (com capa, ou marcada): articulada no peso próprio; nos outros casos, o fator f = K/(K + 3·E·I/L)
  dado na ponta («Articular um trecho» ou o engaste parcial da viga) ou o padrão do edifício, em critério;
- solidarizada na montagem: o mesmo fator em todos os casos; a peça em balanço, que sem isso não para em pé, engasta.
Onde a peça passa inteira sobre o apoio não há ligação: a viga é contínua. A viga moldada no local segue as regras dela.

PRE.6b (D-2837 a D-2839): a peça assenta fora do eixo do apoio, no consolo, na aba ou em metade do topo. A ligação traz o ponto
de apoio (`APOIO`), e a análise vai do eixo até ele por barra rígida, em todas as cargas: o pilar recebe R·e, e a viga de apoio, torção.

PRE.6j (D-2975): a viga solidarizada com o pilar (`ATE_O_PILAR`) só assenta no consolo no peso próprio. Nas cargas que vêm depois, o vão
dela vai até o eixo do pilar, e a ligação fica nele. O critério `pre_moldados_solidarizada_no_consolo` ligado volta ao consolo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace

from estructo.modelo.elementos import NA_MONTAGEM, PELA_CAPA, SOLTA

ROTULA_NO_PESO = "rotula_no_peso"       # chave da ligação que gira livre só no caso do peso próprio
APOIO = "apoio"                         # chave: abscissa (m) do ponto em que a peça assenta; None = no eixo, como a moldada no local
ATE_O_PILAR = "ate_o_pilar"             # chave: a viga assenta no consolo do pilar só no peso próprio; solidarizada, vai até o eixo dele
VIGA_DE_APOIO = "viga_de_apoio"         # chave: id da viga que recebe a peça fora do eixo e por isso torce
PILAR_DO_APOIO = "pilar_do_apoio"       # chave: nome do pilar que recebe a peça, ou vazio (a ligação da NBR 9062, 5.1.2.10, é com ele)
GIRO = "giro"                           # chave: abscissa (m) do ponto de apoio, também na viga inclinada; None sem consolo na face
NO_MEIO = "no_meio"                     # chave: abscissa (m) do apoio seguinte, quando a peça passa inteira sobre ele; None = a outra ponta
CALCULADA = "ligacao_9062"              # chave, também em `Viga.articulacoes`: os dados da ligação de que saiu o fator (PRE.6c)
DIVISOR_DA_VIGA_TORCIDA = 1.0 / 0.15    # rigidez à torção da viga fissurada, 15 % da elástica (NBR 6118:2023, 14.6.6.2; D-2839)
JUNTO = 1e-3                            # m; ponto de apoio que ainda é o eixo
PERTO = 1.0                             # m, da articulação informada ao apoio (a tolerância de `articulacao.barra_da_ponta`)
NO_APOIO = 0.05                         # m, folga dos nós da ponta em volta do apoio


def solidarizada(viga) -> bool:
    if viga.capa_ligacao == PELA_CAPA:
        return bool(viga.capa_h or viga.capa_alma_h)
    return viga.capa_ligacao != SOLTA


def _informado(viga, s: float, face: float, lado: str, comprimento: float, apoios) -> dict:
    """Os fatores dados pelo usuário na ponta da peça junto do apoio que vai de `s` à `face` de onde ela sai.
    A articulação vale só no mais perto dela entre os `apoios` da viga com ligação desse lado."""
    perto_do_apoio = PERTO + abs(face - s)
    perto = [(abs(float(a.get("s", 0.0)) - s), i, a) for i, a in enumerate(viga.articulacoes or [])
             if isinstance(a, dict) and a.get("lado", "inicio") == lado and abs(float(a.get("s", 0.0)) - s) <= perto_do_apoio
             and min(apoios, key=lambda x: abs(float(a.get("s", 0.0)) - x)) == s]
    achado = dict(min(perto, key=lambda x: x[:2])[2]) if perto else {}
    na_ponta = s <= PERTO if lado == "inicio" else s >= comprimento - PERTO
    f = float((viga.fixidez_inicio if lado == "inicio" else viga.fixidez_fim) or 0.0) if na_ponta else 0.0
    if "flexao" not in achado and 0.0 < f < 1.0:
        achado["flexao"] = f
    return achado


@dataclass(frozen=True)
class PecaApoiada:
    """Uma peça de viga na planta e o que a apoia. `p` e `q`: as pontas; `giros`: a abscissa em que cada uma assenta; `meio`: os apoios sobre os
    quais ela passa inteira."""
    viga: object
    entrada: object
    peca: object
    p: object
    q: object
    x0: float
    x1: float
    giros: tuple[float | None, float | None]
    meio: tuple


def pecas_apoiadas(edificio, pavimento_id: str, ocorrencia: int, criterios=(), com_peca: bool = False) -> list[PecaApoiada]:
    """As peças das vigas pré-moldadas na repetição `ocorrencia` da planta, na ordem do eixo de cada viga. `com_peca`: com a
    `pecas_pre_moldadas.Peca` de cada uma, que a análise não usa."""
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo.pre_moldado import e_pre_moldado
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or not e_pre_moldado(edificio) or not any(pc._pre_moldada(v) for v in pav.vigas):
        return []
    folga, fracao = (pc._criterio(f"pre_moldados_{c}", edificio, criterios) for c in ("folga_viga", "ponto_de_apoio"))
    achada = next(((vista, planta, terminam) for vista, planta, terminam, indices in pc.leituras(edificio, pav)
                   if ocorrencia in indices), None)
    if achada is None:
        return []
    vista, planta, _terminam = achada
    familias = {f.id: f for f in edificio.familias_consolo}
    consolos = tuple((c, familias[c.familia_id]) for c in planta.consolos if c.familia_id in familias)
    ids = {v.nome: v.id for v in planta.vigas} | {q.nome: q.id for q in vista.pilares if not q.ficticio}
    saida = []
    for viga, entrada, recebem, auxiliar in pc.entradas_da_planta(*achada):
        com_apoios = pc.com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
        vaos = pc.vaos_da_viga(viga, com_apoios, recebem, folga, auxiliar)
        pecas = (pc._cortar(viga, planta.id, entrada, recebem, folga, auxiliar, pc._consolos_da_viga(vista, planta, viga),
                             pc.pinos_dos_consolos(vista, planta)) if com_peca
                 else [None] * len(vaos))
        for peca, (p, q, x0, x1, *_dentes) in zip(pecas, vaos, strict=True):
            de, ate = p.apoio.centro if p.apoio else -math.inf, q.apoio.centro if q.apoio else math.inf        # ponta livre
            giros = tuple(None if ponta.apoio is None else _ponto_de_apoio(
                vista, planta, viga, com_apoios, recebem, ponta, lado, (x0, x1), consolos, ids.get(ponta.apoio.nome, ""), folga, fracao)
                for ponta, lado in ((p, "inicio"), (q, "fim")))
            meio = tuple(sorted((x for x in com_apoios.apoios if de < x.centro < ate), key=lambda x: x.centro))
            saida.append(PecaApoiada(viga, com_apoios, peca, p, q, x0, x1, giros, meio))
    return saida


def ligacoes(edificio, pavimento_id: str, ocorrencia: int, criterios=()) -> dict[str, list[dict]]:
    """{id da viga pré-moldada: ligações}, na repetição `ocorrencia` da planta. Cada ligação é uma articulação no formato de
    `Viga.articulacoes`, com a marca `ROTULA_NO_PESO`. A viga moldada no local não aparece."""
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.vigas.entrada import PILAR
    lista = pecas_apoiadas(edificio, pavimento_id, ocorrencia, criterios)
    if not lista:
        return {}
    vertical, lateral = (pc._criterio(f"pre_moldados_{c}", edificio, criterios) for c in ("engaste_vigas", "engaste_lateral_vigas"))
    no_consolo = bool(pc._criterio("pre_moldados_solidarizada_no_consolo", edificio, criterios))
    vigas = {v.nome: v.id for p in edificio.pavimentos if p.id == pavimento_id for v in p.vigas}
    das_vigas: dict[str, list[PecaApoiada]] = {}
    for x in lista:
        das_vigas.setdefault(x.viga.id, []).append(x)
    saida: dict[str, list[dict]] = {}
    for pecas in das_vigas.values():
        viga, entrada = pecas[0].viga, pecas[0].entrada
        no_plano = math.cos(entrada.inclinacao) if entrada.inclinacao else 1.0
        achadas = []
        for x in pecas:
            balanco = pc._em_balanco(entrada, x.p, x.q)
            for ponta, lado, de_la, giro in ((x.p, "inicio", pc.DEPOIS, x.giros[0]), (x.q, "fim", pc.ANTES, x.giros[1])):
                if ponta.apoio is None:
                    continue
                if pc._na_ponta(entrada, ponta.k, de_la):
                    s = 0.0 if lado == "inicio" else entrada.comprimento
                else:
                    s = ponta.apoio.centro
                face = max(s, ponta.apoio.s1) if lado == "inicio" else min(s, ponta.apoio.s0)
                assenta = None if entrada.inclinacao else giro
                seguinte = (x.meio[0] if lado == "inicio" else x.meio[-1]).centro * no_plano if x.meio else None
                fora_do_eixo = assenta is not None and abs(assenta - s) > JUNTO
                na_viga = ponta.apoio.tipo != PILAR and fora_do_eixo
                ate_o_pilar = (ponta.apoio.tipo == PILAR and fora_do_eixo and ponta.na_face and not ponta.na_aba and not no_consolo
                               and solidarizada(viga))
                achadas.append((s * no_plano, face * no_plano, lado, balanco, {APOIO: assenta, ATE_O_PILAR: ate_o_pilar, VIGA_DE_APOIO:
                                vigas.get(ponta.apoio.nome, "") if na_viga else "", PILAR_DO_APOIO:
                                ponta.apoio.nome if ponta.apoio.tipo == PILAR else "",
                                GIRO: None if giro is None else giro * no_plano, NO_MEIO: seguinte}))
        saida[viga.id] = [{**_ligacao(viga, s, face, lado, entrada.comprimento * no_plano, [x[0] for x in achadas if x[2] == lado],
                                      balanco, vertical, lateral), **onde} for s, face, lado, balanco, onde in achadas]
    return saida


def _ponto_de_apoio(vista, planta, viga, entrada, recebem, ponta, lado: str, peca: tuple, consolos, apoio_id: str, folga: float,
                    fracao: float) -> float | None:
    """m, abscissa em que a peça assenta (ADR-0022, 3): a `fracao` do consolo ou da aba, a partir da face; no topo, o meio da
    área em que ela encosta. None na face sem consolo: não há onde assentar, e a consistência acusa."""
    from estructo.modelo import apoios_pre_moldados as ap
    from estructo.modelo import pecas_pre_moldadas as pc
    a, de_la, sentido = ponta.apoio, *((pc.DEPOIS, 1.0) if lado == "inicio" else (pc.ANTES, -1.0))
    aqui = pc.encontro(viga, entrada, a, recebem)
    if ponta.na_aba:
        return ponta.s + sentido * fracao * aqui.abas[pc.LADOS.index(de_la)]
    if not ponta.na_face:
        r0, r1 = aqui.recuos if aqui is not None else (0.0, 0.0)
        return (max(peca[0], a.s0 + r0) + min(peca[1], a.s1 - r1)) / 2
    faces = ap.face_do_apoio(SimpleNamespace(pontos=list(entrada.eixo)), entrada, a, de_la)
    achado = ap.consolo_na_face(vista, planta, consolos, apoio_id, faces[0], folga) if faces and apoio_id else None
    return ponta.s + sentido * fracao * achado[1].comprimento if achado is not None else None


def vigas_torcidas(ligacoes_da_planta: dict) -> frozenset[str]:
    """As vigas que recebem outra fora do eixo. A torção delas é de equilíbrio (NBR 6118:2023, 17.5.1.2)."""
    return frozenset(a[VIGA_DE_APOIO] for lista in ligacoes_da_planta.values() for a in lista if a.get(VIGA_DE_APOIO))


def bracos(ligacoes_da_viga, apoios) -> dict[tuple, dict]:
    """{(chave do nó de apoio, lado): ligação} das que assentam fora do eixo. `apoios` = [(chave, s0, s1)] dos nós de apoio da viga na
    análise; vale o mais perto do apoio da peça."""
    saida = {}
    for a in ligacoes_da_viga or ():
        if a.get(APOIO) is None:
            continue
        longe, _i, chave = min(((max(s0 - a["s"], a["s"] - s1, 0.0), i, k) for i, (k, s0, s1) in enumerate(apoios)),
                               default=(math.inf, 0, None))
        if longe <= PERTO:
            saida[(chave, a["lado"])] = a
    return saida


def barra_da_ponta(intervalos, ligacao: dict):
    """A barra da peça na ligação: `intervalos` = [(chave, s0, s1)] das barras da viga. No pilar largo ela começa perto da
    face, longe do centro: vale a mais perto do trecho entre o apoio e a face e, dentro dele, a mais perto do apoio."""
    de, ate = sorted((ligacao["s"], ligacao["face"]))
    candidatas = []
    for i, (chave, s0, s1) in enumerate(intervalos):
        x = s0 if ligacao["lado"] == "inicio" else s1
        fora = max(de - x, x - ate, 0.0)
        candidatas.append((0.0 if fora <= NO_APOIO else fora, abs(x - ligacao["s"]), i, chave))
    fora, _d, _i, chave = min(candidatas, default=(math.inf, 0.0, 0, None))
    return chave if fora <= PERTO else None


def _ligacao(viga, s: float, face: float, lado: str, comprimento: float, apoios, balanco: bool, vertical: float,
             lateral: float) -> dict:
    dado = _informado(viga, s, face, lado, comprimento, apoios)
    art = {"s": s, "face": face, "lado": lado, **{k: dado[k] for k in ("torcao", "translacao", CALCULADA) if k in dado}}
    if not solidarizada(viga):
        return {**art, "flexao": 0.0, "flexao_lateral": 0.0, ROTULA_NO_PESO: False}
    na_montagem = viga.capa_ligacao == NA_MONTAGEM
    preso = na_montagem and balanco
    return {**art, "flexao": dado.get("flexao", 1.0 if preso else vertical),
            "flexao_lateral": dado.get("flexao_lateral", 1.0 if preso else lateral), ROTULA_NO_PESO: not na_montagem}
