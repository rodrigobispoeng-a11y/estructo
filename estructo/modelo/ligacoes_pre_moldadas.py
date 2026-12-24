"""Ligação da viga pré-moldada com os apoios, para a análise (PRE.6a, ADR-0022, D-2835 e D-2836). Sem Qt.

Como no TQS PREO: a peça nasce biapoiada e carrega o peso próprio, a laje e a capa com as pontas livres para girar; só
depois da solidarização a ligação transmite momento, e só para as cargas que vêm depois. Em cada ponta de peça apoiada:
- viga não solidarizada: articulada em todos os casos;
- viga solidarizada (com capa, ou marcada): articulada no peso próprio; nos outros casos, o fator f = K/(K + 3·E·I/L)
  dado na ponta («Articular um trecho» ou o engaste parcial da viga) ou o padrão do edifício, em critério;
- solidarizada na montagem: o mesmo fator em todos os casos; a peça em balanço, que sem isso não para em pé, engasta.
Onde a peça passa inteira sobre o apoio não há ligação: a viga é contínua. A viga moldada no local segue as regras dela.
"""
from __future__ import annotations

import math

from estructo.modelo.elementos import NA_MONTAGEM, PELA_CAPA, SOLTA

ROTULA_NO_PESO = "rotula_no_peso"       # chave da ligação que gira livre só no caso do peso próprio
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


def ligacoes(edificio, pavimento_id: str, ocorrencia: int, criterios=()) -> dict[str, list[dict]]:
    """{id da viga pré-moldada: ligações}, na repetição `ocorrencia` da planta. Cada ligação é uma articulação no formato de
    `Viga.articulacoes`, com a marca `ROTULA_NO_PESO`. A viga moldada no local não aparece."""
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo.pre_moldado import e_pre_moldado
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or not e_pre_moldado(edificio) or not any(pc._pre_moldada(v) for v in pav.vigas):
        return {}
    vertical, lateral, folga = (pc._criterio(f"pre_moldados_{c}", edificio, criterios)
                                for c in ("engaste_vigas", "engaste_lateral_vigas", "folga_viga"))
    achada = next(((vista, planta, terminam) for vista, planta, terminam, indices in pc.leituras(edificio, pav)
                   if ocorrencia in indices), None)
    if achada is None:
        return {}
    saida: dict[str, list[dict]] = {}
    for viga, entrada, recebem, auxiliar in pc.entradas_da_planta(*achada):
        entrada = pc.com_as_vigas_de_apoio(viga, entrada, recebem, auxiliar)
        no_plano = math.cos(entrada.inclinacao) if entrada.inclinacao else 1.0
        achadas = []
        for p, q, *_corte in pc.vaos_da_viga(viga, entrada, recebem, folga, auxiliar):
            balanco = pc._em_balanco(entrada, p, q)
            for ponta, lado, de_la in ((p, "inicio", pc.DEPOIS), (q, "fim", pc.ANTES)):
                if ponta.apoio is None:
                    continue
                if pc._na_ponta(entrada, ponta.k, de_la):
                    s = 0.0 if lado == "inicio" else entrada.comprimento
                else:
                    s = ponta.apoio.centro
                face = max(s, ponta.apoio.s1) if lado == "inicio" else min(s, ponta.apoio.s0)
                achadas.append((s * no_plano, face * no_plano, lado, balanco))
        saida[viga.id] = [_ligacao(viga, s, face, lado, entrada.comprimento * no_plano, [x[0] for x in achadas if x[2] == lado],
                                   balanco, vertical, lateral) for s, face, lado, balanco in achadas]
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
    art = {"s": s, "face": face, "lado": lado, **{k: dado[k] for k in ("torcao", "translacao") if k in dado}}
    if not solidarizada(viga):
        return {**art, "flexao": 0.0, "flexao_lateral": 0.0, ROTULA_NO_PESO: False}
    na_montagem = viga.capa_ligacao == NA_MONTAGEM
    preso = na_montagem and balanco
    return {**art, "flexao": dado.get("flexao", 1.0 if preso else vertical),
            "flexao_lateral": dado.get("flexao_lateral", 1.0 if preso else lateral), ROTULA_NO_PESO: not na_montagem}
