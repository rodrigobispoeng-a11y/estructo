"""T.9: a fôrma de quando a armadura do TQS foi importada, para marcar o detalhe desatualizado quando ela muda. Sem Qt.

PLANEJAMENTO 13.8 (Emissão) e riscos R15/R16: os detalhes importados entram nas folhas como os nativos; mudança
posterior da fôrma marca o detalhe importado como desatualizado e pede confirmação; o Estructo nunca refaz sozinho uma
armadura importada. A armadura do TQS foi desenhada para a fôrma do TQS: com a viga, o pilar, o bloco, a sapata ou as
lajes alterados depois, as posições (comprimentos, quantidades, dobras) deixam de valer, e o Detalhar não pode pô-las
na fôrma nova em silêncio.

Como: na importação (`edificio_pasta.importar`), cada elemento com armadura do TQS guarda em `armadura_tqs["forma"]`
uma assinatura da fôrma dele (as lajes, uma por pavimento, em cada face de `armadura_lajes_tqs`). A assinatura é o
resumo SHA-1 dos campos de geometria arredondados a 0,1 mm (e a 1e-6 rad nos ângulos), sem o que não muda a fôrma
(cargas, critérios, títulos, edições do editor). Entram também os vizinhos que mudam a armadura: os apoios da viga (a
seção e a posição do pilar, a largura e o eixo da viga de apoio), as cotas e os pés-direitos das plantas do pilar e os
pilares que nascem no bloco ou na sapata; nas lajes, as vigas do pavimento (largura e eixo).

Elemento importado antes da T.9 (sem assinatura) não é conferido: não há fôrma de referência (`forma_mudou` = False).
«Manter a armadura do TQS na fôrma nova» (`confirmar`) grava a assinatura de agora: a marca sai e o próximo Detalhar
põe a armadura do TQS na fôrma nova; o outro caminho é «Liberar armadura do TQS» (T.5N2b), que volta ao cálculo.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, is_dataclass

CHAVE = "forma"           # em `armadura_tqs` (e em cada face de `Pavimento.armadura_lajes_tqs`)
CASAS = 4                 # m: 0,1 mm (e rad: 1e-4, ~0,006°)


def _canonico(v):
    if is_dataclass(v) and not isinstance(v, type):
        v = asdict(v)
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), CASAS) + 0.0
    if isinstance(v, dict):
        return {str(k): _canonico(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, (list, tuple)):
        return [_canonico(x) for x in v]
    return repr(v)


def _resumo(dados) -> str:
    texto = json.dumps(_canonico(dados), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()


def _campos(obj, nomes) -> dict:
    return {n: getattr(obj, n, None) for n in nomes}


_LANCE = ("b", "h", "poligono", "abas", "dx", "dy", "dx_topo", "dy_topo")
_PILAR = ("x", "y", "angulo", "forma", "canto_abas", "insercao", "revestimento", "nasce_pavimento_id",
          "morre_pavimento_id", "inclinado", "topo_dx", "topo_dy", "altura_fundacao", "rebaixo_base", "desnivel_topo")
_VIGA = ("alinhamento", "b", "h", "dfs", "dfs_fim", "nivel_auxiliar", "excentricidade", "pontos", "apoios",
         "secoes_trecho")
_BLOCO = ("origem", "angulo", "contorno", "altura", "desnivel_topo", "embutimento", "estacas", "pilares")
_SAPATA = ("tipo", "origem", "angulo", "contorno", "altura", "altura_borda", "desnivel_topo", "folga", "pilares",
           "largura_parede", "eixo_parede")
_LAJE = ("tipo", "contorno", "furos", "espessura", "rebaixo", "nivel_auxiliar", "nervura")


def _pilar_na_planta(pilar, pavimento, edificio) -> dict:
    """A posição do pilar e a seção do lance da planta (ou, sem lance nela, a do lance da planta de cota mais próxima:
    o pilar que nasce no bloco tem o primeiro lance na planta de cima)."""
    lance = pilar.lance(pavimento.id) if pavimento is not None else None
    if lance is None and pilar.lances:
        cotas = {p.id: p.cota for p in edificio.pavimentos}
        ref = pavimento.cota if pavimento is not None else 0.0
        lance = min(pilar.lances, key=lambda lc: abs(cotas.get(lc.pavimento_id, ref) - ref))
    return {"pilar": _campos(pilar, ("x", "y", "angulo", "forma", "canto_abas", "insercao")),
            "lance": _campos(lance, _LANCE) if lance is not None else None}


def dados_da_forma(tipo: str, elemento, pavimento, edificio) -> dict:
    """Os campos de geometria do elemento (e dos vizinhos que mudam a armadura) que a assinatura resume."""
    if tipo == "viga":
        pilares = {p.id: p for p in edificio.pilares}
        vigas = {v.id: v for v in (pavimento.vigas if pavimento is not None else ())}
        apoios = []
        for ident in elemento.apoios:
            if ident in pilares:
                apoios.append(_pilar_na_planta(pilares[ident], pavimento, edificio))
            elif ident in vigas:
                apoios.append(_campos(vigas[ident], ("b", "h", "dfs", "pontos")))
            else:
                apoios.append(None)
        return {"viga": _campos(elemento, _VIGA), "apoios": apoios}
    if tipo == "pilar":
        plantas = {p.id: p for p in edificio.pavimentos}
        lances = [{"planta": lc.pavimento_id, **_campos(lc, _LANCE),
                   "cota": getattr(plantas.get(lc.pavimento_id), "cota", None),
                   "pe_direito": getattr(plantas.get(lc.pavimento_id), "pe_direito", None)}
                  for lc in elemento.lances]
        return {"pilar": _campos(elemento, _PILAR), "lances": lances}
    if tipo in ("bloco", "sapata"):
        pilares = {p.id: p for p in edificio.pilares}
        return {tipo: _campos(elemento, _BLOCO if tipo == "bloco" else _SAPATA),
                "pilares": [_pilar_na_planta(pilares[i], pavimento, edificio) if i in pilares else None
                            for i in elemento.pilares]}
    if tipo == "laje":
        return {"lajes": [_campos(x, _LAJE) for x in elemento.lajes],
                "aberturas": [repr(a) for a in getattr(elemento, "aberturas", ())],
                "vigas": [_campos(v, ("b", "h", "dfs", "pontos")) for v in elemento.vigas]}
    raise ValueError(f"tipo sem fôrma conferida: {tipo}")


def assinatura(tipo: str, elemento, pavimento, edificio) -> str:
    return _resumo(dados_da_forma(tipo, elemento, pavimento, edificio))


# --- registro na importação --------------------------------------------------------------------------------------
def _elementos_com_armadura(edificio):
    """(tipo, elemento, pavimento, dados) de todo elemento com armadura do TQS; nas lajes, um por face."""
    for p in edificio.pilares:
        if getattr(p, "armadura_tqs", None):
            yield "pilar", p, None, p.armadura_tqs
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            if getattr(v, "armadura_tqs", None):
                yield "viga", v, pav, v.armadura_tqs
        for b in getattr(pav, "blocos", None) or ():
            if getattr(b, "armadura_tqs", None):
                yield "bloco", b, pav, b.armadura_tqs
        for s in getattr(pav, "sapatas", None) or ():
            if getattr(s, "armadura_tqs", None):
                yield "sapata", s, pav, s.armadura_tqs
        for _face, dados in (getattr(pav, "armadura_lajes_tqs", None) or {}).items():
            if dados:
                yield "laje", pav, pav, dados


def registrar(edificio) -> int:
    """Grava a assinatura da fôrma de agora em toda armadura do TQS do edifício (fim da importação). Devolve quantas."""
    n = 0
    for tipo, elem, pav, dados in _elementos_com_armadura(edificio):
        dados[CHAVE] = assinatura(tipo, elem, pav, edificio)
        n += 1
    return n


# --- conferência ---------------------------------------------------------------------------------------------------
def forma_mudou(edificio, doc) -> bool:
    """O detalhe `doc` tem armadura do TQS e a fôrma do elemento não é mais a da importação. Sem assinatura gravada
    (importado antes da T.9) não há referência: False."""
    from estructo.tqs.trava import armadura_do_detalhe
    achada = armadura_do_detalhe(edificio, doc)
    if achada is None or not achada.dados.get(CHAVE):
        return False
    return achada.dados[CHAVE] != assinatura(achada.tipo, achada.elemento, achada.pavimento, edificio)


def detalhes_com_forma_alterada(edificio, documento_ids=None) -> list:
    """Os documentos (na ordem do edifício) com armadura do TQS cuja fôrma mudou depois da importação."""
    ids = None if documento_ids is None else set(documento_ids)
    return [d for d in edificio.documentos if (ids is None or d.id in ids) and forma_mudou(edificio, d)]


def detalhes_alterados_nas_folhas(edificio, folha_ids) -> list:
    """Os detalhes importados com a fôrma alterada que têm vista nas folhas `folha_ids` (para confirmar a emissão)."""
    folhas = set(folha_ids)
    ids = {v.documento_id for v in edificio.vistas_folha if v.folha_id in folhas}
    return detalhes_com_forma_alterada(edificio, ids)


def e_importado(edificio, doc) -> bool:
    """O detalhe tem a armadura do TQS (origem «importado do TQS» na prancha e no memorial, R16)."""
    from estructo.tqs.trava import armadura_do_detalhe
    return armadura_do_detalhe(edificio, doc) is not None


# --- «Manter a armadura do TQS na fôrma nova» ----------------------------------------------------------------------
def confirmar(edificio, documento_ids):
    """O engenheiro confirma que a armadura do TQS vale na fôrma nova: a assinatura de agora entra na armadura dos
    elementos (viga, pilar, bloco, sapata pelo comando `alterar`) e o detalhe perde a marca ⚠, numa diferença só (um
    Ctrl+Z). As lajes ficam no pavimento, fora dos comandos de elemento: voltam em `lajes` como (pavimento, valor novo
    de `armadura_lajes_tqs`) para a tela gravar com desfazer, como o «Liberar armadura do TQS». Devolve (diferença,
    lajes)."""
    from estructo.modelo import comandos as cm
    from estructo.tqs.trava import armadura_do_detalhe
    alterados, lajes, feitos = [], {}, set()
    for doc in edificio.documentos:
        if doc.id not in set(documento_ids):
            continue
        achada = armadura_do_detalhe(edificio, doc)
        if achada is None:
            continue
        nova = assinatura(achada.tipo, achada.elemento, achada.pavimento, edificio)
        if achada.tipo == "laje":
            pav = achada.pavimento
            atual = lajes.get(pav.id, (pav, dict(getattr(pav, "armadura_lajes_tqs", None) or {})))[1]
            face = dict(atual.get(achada.face) or {})
            if face.get(CHAVE) != nova:
                face[CHAVE] = nova
                atual[achada.face] = face
                lajes[pav.id] = (pav, atual)
        elif achada.elemento.id not in feitos and achada.dados.get(CHAVE) != nova:
            feitos.add(achada.elemento.id)
            arm = dict(achada.elemento.armadura_tqs)
            arm[CHAVE] = nova
            alterados += cm.alterar(edificio, achada.elemento.id, armadura_tqs=arm).alterados
        if doc.desatualizado:
            depois = copy.deepcopy(doc)
            depois.desatualizado = False
            alterados.append(cm.Entrada(doc.id, "DocumentoDesenho", "", antes=copy.deepcopy(doc), depois=depois))
    dif = cm.Diferenca("Manter a armadura do TQS na fôrma nova", edificio.id, alterados=tuple(alterados))
    return dif, list(lajes.values())


# --- origem na prancha e no memorial (R16) --------------------------------------------------------------------------
MARCA_TABELA = "(TQS)"
LEGENDA_PRANCHA = "(TQS) ARMADURA DO TQS, SEM VERIFICAÇÃO DO ESTRUCTO"
PENDENCIA_MEMORIAL = ("armadura importada do TQS ({arquivo}): o detalhe é o do TQS, sem dimensionamento nem "
                      "verificação do Estructo; a responsabilidade pela armadura é do projetista.")
PENDENCIA_FORMA = "a fôrma mudou depois da importação do TQS: a armadura importada está desatualizada."


def _arquivo(dados: dict) -> str:
    arqs = dados.get("arquivos") or ([dados["arquivo"]] if dados.get("arquivo") else [])
    return ", ".join(str(a) for a in arqs) or "desenho do TQS"


def marcar_memorias(edificio, memorias) -> int:
    """R16: a memória do elemento com armadura do TQS ganha a pendência de origem (e a de fôrma alterada), que vão às
    «Hipóteses e pendências» do elemento e à conclusão do memorial. Casa pelo id do elemento (vigas, pilares, blocos,
    sapatas e lajes do pavimento com armadura do TQS) ou pelo id do detalhe. Devolve quantas memórias marcou."""
    por_id: dict[str, tuple[str, bool]] = {}
    alteradas = {d.id for d in detalhes_com_forma_alterada(edificio)}
    from estructo.tqs.trava import armadura_do_detalhe
    for doc in edificio.documentos:
        achada = armadura_do_detalhe(edificio, doc)
        if achada is None:
            continue
        ids = [doc.id] + ([x.id for x in achada.elemento.lajes] if achada.tipo == "laje" else [achada.elemento.id])
        for i in ids:
            arq, mudou = por_id.get(i, ("", False))
            arq = ", ".join(x for x in (arq, _arquivo(achada.dados)) if x and x not in arq.split(", "))
            por_id[i] = (arq, mudou or doc.id in alteradas)
    # elemento com armadura do TQS ainda sem detalhe
    for tipo, elem, _pav, dados in _elementos_com_armadura(edificio):
        if tipo != "laje":
            por_id.setdefault(elem.id, (_arquivo(dados), False))
    n = 0
    for m in memorias:
        achado = por_id.get(m.elemento_id)
        if achado is None:
            continue
        texto = PENDENCIA_MEMORIAL.format(arquivo=achado[0])
        if texto not in m.pendencias:
            m.pendencias.append(texto)
        if achado[1] and PENDENCIA_FORMA not in m.pendencias:
            m.pendencias.append(PENDENCIA_FORMA)
        n += 1
    return n
