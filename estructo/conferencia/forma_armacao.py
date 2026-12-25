"""FR.1c: conferência fôrma × armação (procedimento França 9999, D-1060). Sem Qt.

Confere os documentos de armadura contra o modelo e a emissão, sem cálculo novo. Itens:

- FR-CON-01 todo detalhe de armadura corresponde a um elemento da fôrma (elemento apagado ou renomeado depois do
  detalhe);
- FR-CON-02 toda viga, sapata, bloco e escada tem detalhe (o tipo que ainda não tem nenhum detalhe fica como «não
  detalhado ainda», sem alerta: o detalhamento dele não começou);
- FR-CON-03 relação de ferros coerente com o desenho (marca, forma, espaçamento, ganchos e dobras da norma, comprimento
  declarado: `desenho.relacao_ferros.conferir`);
- FR-CON-04 carimbo com obra, cliente, endereço e responsável técnico preenchidos, quando há folhas;
- FR-CON-05 a FR-CON-08: itens que o programa ainda não confere (NÃO VERIFICÁVEL, conferir à mão).

Pilares e lajes têm a conferência própria (FR-PIL, FR-LAJ); aqui entram só no FR-CON-01 e no FR-CON-03.
"""
from __future__ import annotations

import re

from estructo.conferencia import NAO_VERIFICAVEL, ItemConferencia, Ocorrencia, item

MANUAL = "ainda não conferido pelo programa; conferir à mão"
TIPOS_CONFERIDOS = ("pilar", "viga", "laje", "sapata", "alavanca", "bloco", "escada")


def _nomes(texto) -> list[str]:
    return [n for n in re.split(r"\s*[=,;]\s*", str(texto or "")) if n]


def _referencias(doc) -> list[tuple[str, str]]:
    """(tipo, chave) de cada elemento que o detalhe diz armar: chave = id (viga, laje, escada) ou nome (pilar,
    sapata, alavanca, bloco)."""
    app = doc.aplicacao or {}
    tipo = app.get("tipo")
    dados = app.get("dados") if isinstance(app.get("dados"), dict) else {}
    if tipo == "pilar":
        return [("pilar", n) for n in _nomes(dados.get("nome") or doc.nome)]
    if tipo == "viga" and app.get("viga_id"):
        return [("viga", str(app["viga_id"]))]
    if tipo == "laje":
        return [("laje", str(x["id"])) for x in app.get("lajes_3d") or [] if x.get("id")] or \
            [("laje", str(x)) for x in app.get("lajes") or []]
    if tipo in ("escada", "escada_especial") and app.get("escada_id"):
        do_conjunto = app.get("conjunto") or {}            # VI.10e8: os dois lances e o patamar
        return [("escada", str(i)) for i in do_conjunto.get("lances") or [app["escada_id"]]] + \
            [("laje", str(i)) for i in (do_conjunto.get("patamar"),) if i]
    if tipo == "alavanca":
        refs = [("alavanca", n) for n in _nomes(dados.get("nome") or doc.nome)]
        s2 = app.get("sapata2")
        if isinstance(s2, dict) and s2.get("nome"):
            refs.append(("sapata", str(s2["nome"])))
        return refs
    if tipo in ("sapata", "bloco"):
        return [(tipo, n) for n in _nomes(dados.get("nome") or dados.get("id") or doc.nome)]
    return []


def _modelo(edificio) -> dict[str, dict[str, tuple]]:
    """{tipo: {chave: (elemento, pavimento ou None)}} com as chaves de `_referencias`."""
    m: dict[str, dict[str, tuple]] = {t: {} for t in TIPOS_CONFERIDOS}
    for p in edificio.pilares:
        m["pilar"][p.nome] = (p, None)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            m["viga"][v.id] = (v, pav)
        for la in pav.lajes:
            m["laje"][la.id] = (la, pav)
        for s in pav.sapatas:
            m["sapata"][s.nome] = (s, pav)
        for va in pav.vigas_alavanca:
            m["alavanca"][va.nome] = (va, pav)
        for b in pav.blocos:
            m["bloco"][b.nome] = (b, pav)
        for e in pav.escadas:
            m["escada"][e.id] = (e, pav)
    return m


def _ponto(el):
    pts = getattr(el, "pontos", None) or getattr(el, "contorno", None)
    if pts:
        xs, ys = [float(q[0]) for q in pts], [float(q[1]) for q in pts]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    if hasattr(el, "x") and hasattr(el, "y"):
        return float(el.x), float(el.y)
    return None


def conferir(projeto, edificio) -> list[ItemConferencia]:
    from estructo.desenho import relacao_ferros as rf
    docs = [d for d in edificio.documentos if (d.aplicacao or {}).get("tipo")]
    modelo = _modelo(edificio)
    itens: list[ItemConferencia] = []
    sem_detalhe = "nenhum detalhe de armadura no projeto"

    # FR-CON-01 ------------------------------------------------------------------------------------------------------
    d01 = "Todo detalhe de armadura corresponde a um elemento da fôrma"
    refs = [(d, t, k) for d in docs for t, k in _referencias(d)]
    if not refs:
        itens.append(ItemConferencia("FR-CON-01", d01, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc = []
        for d, t, k in refs:
            if k not in modelo[t]:
                quem = k if t in ("pilar", "sapata", "alavanca", "bloco") else "elemento"
                oc.append(Ocorrencia(None, d.nome, f"{quem} do detalhe não existe mais na fôrma (apagado ou renomeado)",
                                     d.pavimento_id or None))
        itens.append(item("FR-CON-01", d01, oc, f"{len(docs)} detalhes conferidos"))

    # FR-CON-02 ------------------------------------------------------------------------------------------------------
    d02 = "Toda viga, sapata, bloco e escada com detalhe de armadura"
    armados = {(t, k) for _d, t, k in refs}
    # a sapata de divisa e a de equilíbrio entram pelo detalhe da viga alavanca (P.6i1)
    for va, _pav in modelo["alavanca"].values():
        if ("alavanca", va.nome) in armados:
            ids = {va.sapata_divisa, getattr(va, "equilibrio", "")}
            armados |= {("sapata", s.nome) for s, _p in modelo["sapata"].values() if s.id in ids}
    oc, iniciados, nao_iniciados = [], [], []
    for t, rotulo in (("viga", "vigas"), ("sapata", "sapatas"), ("bloco", "blocos"), ("escada", "escadas")):
        if not modelo[t]:
            continue
        if not any(tt == t for tt, _k in armados):
            nao_iniciados.append(rotulo)
            continue
        iniciados.append(rotulo)
        for k, (el, pav) in modelo[t].items():
            if (t, k) not in armados and getattr(el, "detalhar", True):
                oc.append(Ocorrencia(el.id, f"{el.nome} ({pav.nome})", "elemento sem detalhe de armadura", pav.id,
                                     _ponto(el)))
    if not iniciados and not oc:
        itens.append(ItemConferencia("FR-CON-02", d02, NAO_VERIFICAVEL,
                                     sem_detalhe if not nao_iniciados else
                                     "detalhamento ainda não iniciado: " + ", ".join(nao_iniciados)))
    else:
        resumo = "todos os elementos detalhados: " + ", ".join(iniciados)
        if nao_iniciados:
            resumo += "; ainda não iniciado: " + ", ".join(nao_iniciados)
        itens.append(item("FR-CON-02", d02, oc, resumo))

    # FR-CON-03 ------------------------------------------------------------------------------------------------------
    d03 = "Relação de ferros coerente com o desenho (marcas, formas, ganchos e dobras)"
    com_ferros = [d for d in docs if any(getattr(o, "ferro", None) is not None for o in d.objetos)]
    if not com_ferros:
        itens.append(ItemConferencia("FR-CON-03", d03, NAO_VERIFICAVEL, sem_detalhe))
    else:
        oc = []
        for d in com_ferros:
            avisos = rf.conferir(d)
            if avisos:
                textos = list(dict.fromkeys(a.mensagem for a in avisos))
                mais = f" (e mais {len(textos) - 3})" if len(textos) > 3 else ""
                oc.append(Ocorrencia(None, d.nome, "; ".join(textos[:3]) + mais, d.pavimento_id or None))
        itens.append(item("FR-CON-03", d03, oc, f"{len(com_ferros)} detalhes sem divergência"))

    # FR-CON-04 ------------------------------------------------------------------------------------------------------
    d04 = "Carimbo com obra, cliente, endereço e responsável técnico"
    if not edificio.folhas:
        itens.append(ItemConferencia("FR-CON-04", d04, NAO_VERIFICAVEL, "edifício sem folhas na lista de emissão"))
    else:
        obra = projeto.obra
        faltam = [rot for rot, valor in (("nome da obra", obra.nome), ("cliente", obra.cliente),
                                         ("endereço", obra.endereco), ("cidade", obra.cidade),
                                         ("responsável técnico", "".join(obra.autores)))
                  if not str(valor or "").strip()]
        oc = [Ocorrencia(None, "Dados da obra", f"{f} em branco no carimbo das {len(edificio.folhas)} folhas")
              for f in faltam]
        itens.append(item("FR-CON-04", d04, oc, "dados da obra preenchidos"))

    # FR-CON-05 a 08 -----------------------------------------------------------------------------------------------
    for codigo, descricao in (
            ("FR-CON-05", "Apoios do detalhe coerentes com a fôrma"),
            ("FR-CON-06", "Furos de vigas e lajes detalhados"),
            ("FR-CON-07", "Nada sobreposto nas pranchas"),
            ("FR-CON-08", "Nomes com os prefixos do escritório (VT, VA, VB, PAR, LR, VR, LE, VE)")):
        itens.append(ItemConferencia(codigo, descricao, NAO_VERIFICAVEL, MANUAL))
    return itens
