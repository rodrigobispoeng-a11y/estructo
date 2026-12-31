"""T.7e: as plantas de armação de lajes só com a armadura importada do TQS, sem grelha nem dimensionamento. Sem Qt.

A planta importada (`Pavimento.armadura_lajes_tqs`, T.5N3c) já traz os ferros, as vigotas e as tabelas do TQS; do
processamento o desenho só usava a geometria de cada laje (nome, espessura, enchimentos). Aqui ela sai do modelo: cada laje
vira uma `LajeProcessada` sem barras nenhumas do Estructo, e a montagem das plantas é a de sempre
(`laje_desenho._documentos_do_pavimento`), sem os estribos, a tela, as nervuras dos shafts e os detalhes típicos, que são do
Estructo e não do desenho do TQS.
"""
from __future__ import annotations

import logging
from types import SimpleNamespace

from estructo.desenho.montagem import chave_natural
from estructo.lajes import dimensionamento as dm
from estructo.tqs import so_tqs
from estructo.tqs.vigotas_tqs import CHAVE as VIGOTAS_TQS

_LOG = logging.getLogger(__name__)
FACES = {dm.INFERIOR: "positiva", dm.SUPERIOR: "negativa"}


def _dados(pavimento, face: str) -> dict:
    return (getattr(pavimento, "armadura_lajes_tqs", None) or {}).get(face) or {}


def tem_desenho(pavimento, face: str) -> bool:
    """A planta da `face` importada do TQS tem o que desenhar (ferros ou vigotas)."""
    dados = _dados(pavimento, face)
    return bool(dados.get("ferros") or (dados.get(VIGOTAS_TQS) or {}).get("vigotas"))


def _laje(laje, com_vigotas: set):
    from estructo.lajes import painel as pn
    from estructo.lajes.armacao import ArmacaoLaje
    from estructo.lajes.processamento import LajeProcessada
    from estructo.modelo.enchimentos import cubetas_da_laje
    xs, ys = [float(q[0]) for q in laje.contorno], [float(q[1]) for q in laje.contorno]
    p = pn.Painel(laje.id, laje.nome, min(xs), min(ys), max(xs), max(ys), float(laje.espessura),
                  {lado: pn.Apoio(lado, "", "", 0.0, 0.0) for lado in ("x0", "x1", "y0", "y1")})
    lp = LajeProcessada(laje.id, laje.nome, painel=p, armacao=ArmacaoLaje(p, None))
    if getattr(laje, "nervura", None) is not None:
        try:
            lp.cubetas = cubetas_da_laje(laje)
        except ValueError as erro:                     # a fôrma sai sem os enchimentos; os ferros do TQS não dependem deles
            _LOG.info("enchimentos da laje %s não desenhados: %s", laje.nome, erro)
    if laje.nome in com_vigotas:
        lp.trelicada = SimpleNamespace(tipos=[], direcao="x", montagem=None)       # as vigotas e as tabelas vêm da planta do TQS
    return lp


def processamento(pavimento):
    """O `ProcessamentoLajes` do pavimento só com a geometria das lajes (as que têm contorno)."""
    from estructo.lajes.processamento import ProcessamentoLajes
    vigotas = _dados(pavimento, dm.INFERIOR).get(VIGOTAS_TQS) or {}
    com_vigotas = {t["laje"] for t in vigotas.get("tipos", ())} if vigotas.get("vigotas") else set()
    res = ProcessamentoLajes(pavimento.id, None)
    res.lajes = {laje.id: _laje(laje, com_vigotas) for laje in pavimento.lajes if len(laje.contorno) >= 3}
    return res


def documentos(projeto, edificio, pavimentos=None) -> tuple[list, list[str]]:
    """As plantas de lajes dos pavimentos importados do TQS e os avisos; o que falta vai para `so_tqs.anotar`."""
    from estructo.aplicacoes import laje_desenho as ld
    docs, avisos = [], []
    crit = getattr(projeto, "criterios", ()) or ()
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.lajes or (pavimentos is not None and pav.id not in pavimentos):
            continue
        nomes = ", ".join(sorted((laje.nome for laje in pav.lajes), key=chave_natural))
        faltam = [f for f in FACES if not tem_desenho(pav, f)]
        if len(faltam) == len(FACES):
            so_tqs.anotar(so_tqs.FORA, "Lajes", pav.nome, nomes, "pavimento sem planta de armação de lajes do TQS")
            continue
        for f in faltam:
            so_tqs.anotar(so_tqs.INCOMPLETO, "Lajes", pav.nome, nomes, f"sem a planta {FACES[f]} do TQS")
        try:
            ld._documentos_do_pavimento(edificio, pav, processamento(pav), crit, docs, avisos)
        except Exception as erro:                      # noqa: BLE001 (como em `laje_desenho.documentos`: um pavimento não derruba os outros)
            avisos.append(f"{pav.nome}: plantas de lajes não geradas ({str(erro)[:160]})")
            so_tqs.anotar(so_tqs.FORA, "Lajes", pav.nome, nomes, f"planta não desenhada ({str(erro)[:160]})")
    return docs, avisos
