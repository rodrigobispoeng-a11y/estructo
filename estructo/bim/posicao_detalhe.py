"""BIM.8 (28/11/2026): a posição do detalhe no modelo, gravada no documento quando a aplicação o gera.

O sistema local da colocação 3D de cada aplicação (`colisao.colocacao`) é o do elemento no modelo, onde ele é definido
sem ambiguidade (D-930):
- sapata e bloco: origem em `origem`, x local girado de `angulo`, z = 0 no FUNDO (cota da planta − `desnivel_topo` −
  `altura`), como nos contratos dos elementos (`modelo.elementos.Sapata` e `BlocoEstacas`);
- escada: x local ao longo da subida com x = 0 no pé (`pontos[0]`), y local de 0 (lado direito da subida) à largura,
  z = 0 no pé do lance (cota da ocorrência − desnível + deslocamento do concreto, `geometria.solidos.solidos_da_escada`).
Os outros tipos (pilar, viga, muro, alavanca, estacas) continuam encaixados pela caixa no IFC (`bim.exportar_ifc`).
Sem Qt."""
from __future__ import annotations

import math

TIPOS = ("sapata", "bloco", "escada")


def _elementos_por_nome(edificio) -> dict:
    """{NOME: (pavimento, elemento, tipo)} das sapatas, blocos e escadas."""
    saida = {}
    for pav in edificio.pavimentos:
        for lista, tipo in (("sapatas", "sapata"), ("blocos", "bloco"), ("escadas", "escada")):
            for el in getattr(pav, lista, None) or ():
                saida.setdefault((tipo, str(el.nome).strip().upper()), (pav, el))
    return saida


def posicao_do_elemento(tipo: str, el) -> dict | None:
    """{"id", "x", "y", "angulo", "z"} do elemento (z acima da cota da ocorrência da planta), ou None."""
    try:
        if tipo in ("sapata", "bloco"):
            x, y = (float(v) for v in el.origem)
            z = -float(el.desnivel_topo or 0.0) - float(el.altura)
            return {"id": el.id, "x": x, "y": y, "angulo": float(el.angulo or 0.0), "z": z}
        if tipo == "escada":
            from estructo.modelo import escadas as esc
            (x0, y0), _ = el.pontos
            ux, uy = esc.direcao(el)
            meia = float(el.largura) / 2
            # y local 0 no lado direito da subida: origem = pé − n·(largura/2), n à esquerda (−uy, ux)
            return {"id": el.id, "x": float(x0) + uy * meia, "y": float(y0) - ux * meia,
                    "angulo": math.atan2(uy, ux),
                    "z": -float(el.desnivel_inicio) + esc.deslocamento_do_concreto(el)}
    except (TypeError, ValueError, ZeroDivisionError, AttributeError):
        return None
    return None


def posicao_analitica(edificio, doc) -> dict:
    """A posição do documento pelo modelo de hoje: {"elementos": [...]}; {} quando o tipo não tem sistema local
    definido ou os elementos não estão no modelo."""
    ap = getattr(doc, "aplicacao", None) or {}
    tipo = ap.get("tipo")
    if tipo not in TIPOS:
        return {}
    por_nome = _elementos_por_nome(edificio)
    if tipo == "escada" and ap.get("escada_id"):
        alvos = [el for pav in edificio.pavimentos for el in getattr(pav, "escadas", None) or ()
                 if el.id == ap["escada_id"]]
    else:
        alvos = [por_nome[(tipo, n.strip().upper())][1] for n in str(doc.nome or "").split("=")
                 if (tipo, n.strip().upper()) in por_nome]
    elementos = [p for p in (posicao_do_elemento(tipo, el) for el in alvos) if p is not None]
    return {"elementos": elementos} if elementos else {}


def gravar_posicoes(edificio, documentos) -> None:
    """Grava `posicao_modelo` nos documentos gerados (`aplicacoes.detalhar.gerar`)."""
    for doc in documentos:
        pos = posicao_analitica(edificio, doc)
        if pos:
            doc.posicao_modelo = pos


def mudou(gravada: dict, atual: dict, tolerancia: float = 0.005) -> bool:
    """O elemento saiu do lugar do detalhe (± `tolerancia` m, ou 0,001 rad)?"""
    a = {p["id"]: p for p in (gravada or {}).get("elementos", ())}
    b = {p["id"]: p for p in (atual or {}).get("elementos", ())}
    if set(a) != set(b):
        return True
    return any(abs(a[k][c] - b[k][c]) > tolerancia for k in a for c in ("x", "y", "z")) or \
        any(abs(math.remainder(a[k]["angulo"] - b[k]["angulo"], 2 * math.pi)) > 1e-3 for k in a)
