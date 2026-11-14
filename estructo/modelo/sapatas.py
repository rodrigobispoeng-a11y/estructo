"""P.6i1 (pedido de 13/11/2026 16h48; domínio combinado com a frente de Blocos): sapata e viga alavanca no modelo
(`elementos.Sapata`, `elementos.VigaAlavanca`): geometria em planta, validação e a ligação pilar → fundação. Sem Qt.

O sistema local da sapata é o do bloco (`modelo.blocos`): origem em `sapata.origem`, x local girado de `sapata.angulo`
(rad, anti-horário); ponto local (u, v) → planta: origem + R(θ)·(u, v). O dimensionamento (motor do SapataCalc, P.6a)
e o desenho ficam para o P.6i3.
"""
from __future__ import annotations

from estructo.geometria import poligonos as pg
from estructo.modelo.blocos import _finito, _positivo, para_local, para_planta, secao_do_pilar

TIPOS_EQUILIBRIO = ("Sapata", "Pilar")     # onde a viga alavanca se equilibra


def contorno_na_planta(sapata) -> list[tuple[float, float]]:
    return [para_planta(sapata, q) for q in sapata.contorno]


def cota_do_topo(sapata, cota_da_planta: float) -> float:
    """Topo da sapata: cota da planta menos o desnível (positivo para baixo, convenção do DFS)."""
    return cota_da_planta - float(sapata.desnivel_topo)


def fundacao_do_pilar(pav, pilar_id: str):
    """(combinado com Blocos, 13/11 16h49) A fundação da planta em que o pilar nasce: o `BlocoEstacas` ou a `Sapata`
    que o lista em `pilares`, ou None."""
    for f in (*getattr(pav, "blocos", ()), *getattr(pav, "sapatas", ())):
        if isinstance(f.pilares, list) and pilar_id in f.pilares:
            return f
    return None


def validar_sapata(sapata, base: str, edificio=None, pavimento=None) -> list:
    """P.6i1: tipo, origem, contorno, alturas (0 < h0 ≤ h1), materiais e a ligação com os pilares (existem, nascem na
    planta da sapata e ficam dentro dela; a isolada e a de divisa com um pilar só, a associada com dois ou mais)."""
    from estructo.modelo import AVISO, ERRO, Problema
    from estructo.modelo.elementos import TIPOS_SAPATA
    p: list = []
    nome = sapata.nome or "Sapata"
    if sapata.tipo not in TIPOS_SAPATA:
        p.append(Problema(ERRO, f"{base}.tipo", f"{nome}: tipo de sapata desconhecido ({sapata.tipo})."))
    origem_ok = (isinstance(sapata.origem, (tuple, list)) and len(sapata.origem) == 2
                 and all(_finito(c) for c in sapata.origem) and _finito(sapata.angulo))
    if not origem_ok:
        p.append(Problema(ERRO, f"{base}.origem", f"{nome}: origem ou ângulo inválidos."))
    contorno = sapata.contorno if isinstance(sapata.contorno, list) else []
    contorno_ok = (len(contorno) >= 3 and all(isinstance(q, (tuple, list)) and len(q) == 2
                                               and all(_finito(c) for c in q) for q in contorno))
    if contorno_ok:
        erros = pg.problemas_poligono(contorno)
        if erros:
            contorno_ok = False
            p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: contorno inválido ({erros[0]})."))
    else:
        p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: o contorno precisa de pelo menos três pontos."))
    if not _positivo(sapata.altura):
        p.append(Problema(ERRO, f"{base}.altura", f"{nome}: altura (h1) deve ser número positivo."))
    elif not (_positivo(sapata.altura_borda) and sapata.altura_borda <= sapata.altura):
        p.append(Problema(ERRO, f"{base}.altura_borda", f"{nome}: altura na borda (h0) deve ser positiva e no máximo a "
                                                         "altura total (h1)."))
    if not _finito(sapata.desnivel_topo):
        p.append(Problema(ERRO, f"{base}.desnivel_topo", f"{nome}: desnível do topo inválido."))
    for campo, rotulo in (("fck", "fck"), ("fyk", "fyk"), ("cobrimento", "cobrimento")):
        valor = getattr(sapata, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser positivo (ou o do edifício)."))
    pilares = sapata.pilares if isinstance(sapata.pilares, list) else None
    if pilares is None or not all(isinstance(i, str) for i in pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilares inválidos."))
        return p
    if len(set(pilares)) != len(pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar repetido."))
    if sapata.tipo == "Associada" and len(pilares) < 2:
        p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: sapata associada com menos de dois pilares."))
    elif sapata.tipo in ("Isolada", "Divisa") and len(pilares) > 1:
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: sapata {sapata.tipo.lower()} com mais de um pilar (use a "
                                                    "associada)."))
    if edificio is None or pavimento is None:
        return p
    por_id = {x.id: x for x in edificio.pilares}
    for ident in pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar inexistente ({ident or 'vazio'})."))
            continue
        if pilar.nasce_pavimento_id != pavimento.id:
            p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: o pilar {pilar.nome} não nasce na planta "
                                                        f"{pavimento.nome}."))
            continue
        if contorno_ok and origem_ok:
            try:
                secao = [para_local(sapata, q) for q in secao_do_pilar(edificio, pilar, pavimento.id)]
            except (TypeError, ValueError, ZeroDivisionError, IndexError):
                continue
            if any(pg.ponto_no_poligono(q, contorno) == pg.FORA for q in secao):
                p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: a seção do pilar {pilar.nome} sai da sapata."))
    return p


def validar_viga_alavanca(va, base: str, edificio=None, pavimento=None) -> list:
    """P.6i1: seção positiva; a sapata de divisa existe na mesma planta e é do tipo Divisa; o equilíbrio é outra sapata
    da planta ou um pilar que nasce nela."""
    from estructo.modelo import ERRO, Problema
    p: list = []
    nome = va.nome or "Viga alavanca"
    for campo in ("b", "h"):
        if not _positivo(getattr(va, campo)):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser número positivo."))
    if not _finito(va.desnivel_topo):
        p.append(Problema(ERRO, f"{base}.desnivel_topo", f"{nome}: desnível do topo inválido."))
    if pavimento is None:
        return p
    sapatas = {s.id: s for s in getattr(pavimento, "sapatas", ())}
    divisa = sapatas.get(va.sapata_divisa)
    if divisa is None:
        p.append(Problema(ERRO, f"{base}.sapata_divisa", f"{nome}: sem a sapata de divisa na planta {pavimento.nome}."))
    elif divisa.tipo != "Divisa":
        p.append(Problema(ERRO, f"{base}.sapata_divisa", f"{nome}: {divisa.nome} não é sapata de divisa."))
    pilares = {x.id: x for x in edificio.pilares} if edificio is not None else {}
    if va.equilibrio == va.sapata_divisa and va.equilibrio:
        p.append(Problema(ERRO, f"{base}.equilibrio", f"{nome}: o equilíbrio não pode ser a própria sapata de divisa."))
    elif va.equilibrio in sapatas:
        pass
    elif va.equilibrio in pilares:
        if pilares[va.equilibrio].nasce_pavimento_id != pavimento.id:
            p.append(Problema(ERRO, f"{base}.equilibrio", f"{nome}: o pilar de equilíbrio "
                                                           f"{pilares[va.equilibrio].nome} não nasce na planta "
                                                           f"{pavimento.nome}."))
    else:
        p.append(Problema(ERRO, f"{base}.equilibrio", f"{nome}: sem a sapata ou o pilar de equilíbrio."))
    return p
