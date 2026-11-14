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


# --- P.6i2: lançamento -------------------------------------------------------------------------------------------
LADOS_DIVISA = ("Esquerda", "Direita", "Abaixo", "Acima")   # lado da divisa no sistema local (x local = eixo do pilar)


def contorno_local(tipo: str, secoes_locais, aba: float | None = None, dimensoes=None,
                   lado_divisa: str = LADOS_DIVISA[0]) -> list[tuple[float, float]]:
    """P.6i2: retângulo da base (local, anti-horário) em volta da envoltória das seções dos pilares (u0..u1, v0..v1).
    - `aba` (m): a base passa a aba da envoltória em todos os lados; na de divisa, menos no lado da divisa, em que a
      face da sapata fica na face do pilar;
    - `dimensoes` (B em x local, L em y local, m): retângulo B × L centrado na envoltória; na de divisa, encostado na
      face do pilar do lado da divisa e centrado na outra direção.
    ValueError se a base não cobrir os pilares ou se faltar medida."""
    us = [q[0] for s in secoes_locais for q in s]
    vs = [q[1] for s in secoes_locais for q in s]
    if not us:
        raise ValueError("sem pilares para a sapata")
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    divisa = tipo == "Divisa"
    if divisa and lado_divisa not in LADOS_DIVISA:
        raise ValueError(f"lado da divisa desconhecido ({lado_divisa})")
    if dimensoes is not None:
        b, l = (float(x) for x in dimensoes)
        if not (_positivo(b) and _positivo(l)):
            raise ValueError("as dimensões da sapata devem ser positivas")
        if b < u1 - u0 - 1e-9 or l < v1 - v0 - 1e-9:
            raise ValueError("a sapata não cobre o pilar (dimensões menores que a seção)")
        uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
        a, c = (uc - b / 2, uc + b / 2), (vc - l / 2, vc + l / 2)
        if divisa:
            a = {"Esquerda": (u0, u0 + b), "Direita": (u1 - b, u1)}.get(lado_divisa, a)
            c = {"Abaixo": (v0, v0 + l), "Acima": (v1 - l, v1)}.get(lado_divisa, c)
    else:
        if aba is None or not (_finito(aba) and aba >= 0):
            raise ValueError("a aba da sapata deve ser um número não negativo")
        e = {lado: (0.0 if divisa and lado == lado_divisa else float(aba)) for lado in LADOS_DIVISA}
        a, c = (u0 - e["Esquerda"], u1 + e["Direita"]), (v0 - e["Abaixo"], v1 + e["Acima"])
    if a[1] - a[0] <= 1e-9 or c[1] - c[0] <= 1e-9:
        raise ValueError("a sapata ficaria sem área (aba zero sobre pilar sem largura)")
    return [(a[0], c[0]), (a[1], c[0]), (a[1], c[1]), (a[0], c[1])]


def sapata_sob_pilares(edificio, pavimento_id: str, ids_pilares, tipo: str = "Isolada", aba: float | None = 0.40,
                       dimensoes=None, lado_divisa: str = LADOS_DIVISA[0], altura: float = 0.60,
                       altura_borda: float = 0.25, nome: str = "S1"):
    """P.6i2: sapata sob o pilar (isolada, de divisa) ou os pilares (associada) que nascem na planta. Origem no centro
    das seções e eixo x pelo pilar (um) ou pela direção entre os dois centros mais afastados (vários), como o bloco
    (`modelo.blocos.centro_dos_pilares`, `angulo_dos_pilares`); base por `contorno_local`. ValueError com o motivo."""
    from estructo.modelo.blocos import angulo_dos_pilares, centro_dos_pilares
    from estructo.modelo.elementos import TIPOS_SAPATA, Sapata
    if tipo not in TIPOS_SAPATA:
        raise ValueError(f"tipo de sapata desconhecido ({tipo})")
    ids = list(ids_pilares)
    if tipo == "Associada" and len(ids) < 2:
        raise ValueError("a sapata associada precisa de ao menos dois pilares")
    if tipo != "Associada" and len(ids) != 1:
        raise ValueError(f"a sapata {tipo.lower()} é de um pilar só (para dois ou mais, use a associada)")
    if not (_positivo(altura) and _positivo(altura_borda) and altura_borda <= altura):
        raise ValueError("alturas inválidas: 0 < h0 ≤ h1")
    por_id = {p.id: p for p in edificio.pilares}
    pilares = []
    for ident in ids:
        p = por_id.get(ident)
        if p is None:
            raise ValueError(f"pilar inexistente ({ident})")
        if p.nasce_pavimento_id != pavimento_id:
            raise ValueError(f"o pilar {p.nome} não nasce nesta planta")
        pilares.append(p)
    secoes = [secao_do_pilar(edificio, p, pavimento_id) for p in pilares]
    sapata = Sapata(nome=nome, tipo=tipo, origem=centro_dos_pilares(secoes), angulo=angulo_dos_pilares(pilares, secoes),
                    altura=float(altura), altura_borda=float(altura_borda), pilares=[p.id for p in pilares])
    locais = [[para_local(sapata, q) for q in s] for s in secoes]
    sapata.contorno = [(float(u), float(v)) for u, v in contorno_local(tipo, locais, aba, dimensoes, lado_divisa)]
    return sapata


def eixo_da_viga_alavanca(edificio, pav, va):
    """P.6i2: eixo em planta da viga alavanca, do centro do pilar da sapata de divisa (sem pilar: a origem dela) ao
    centro do elemento de equilíbrio (pilar: centro da seção; sapata: o do pilar dela, ou a origem). None se faltar."""
    def centro(ident):
        sap = next((s for s in getattr(pav, "sapatas", ()) if s.id == ident), None)
        pid = sap.pilares[0] if sap is not None and sap.pilares else (None if sap is not None else ident)
        pilar = next((p for p in edificio.pilares if p.id == pid), None) if pid else None
        if pilar is not None:
            try:
                return pg.centroide(secao_do_pilar(edificio, pilar, pav.id))
            except (ValueError, ZeroDivisionError, IndexError):
                pass
        return tuple(map(float, sap.origem)) if sap is not None else None
    a, b = centro(va.sapata_divisa), centro(va.equilibrio)
    if a is None or b is None or (abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9):
        return None
    return a, b


def viga_alavanca_entre(edificio, pav, divisa_id: str, equilibrio_id: str, b: float = 0.25, h: float = 0.60,
                        nome: str = "VA1"):
    """P.6i2: viga alavanca da sapata de divisa ao equilíbrio (outra sapata da planta ou pilar que nasce nela).
    ValueError com o motivo (sem divisa, divisa que já tem viga alavanca, equilíbrio inválido, seção)."""
    from estructo.modelo.elementos import VigaAlavanca
    sapatas = {s.id: s for s in getattr(pav, "sapatas", ())}
    divisa = sapatas.get(divisa_id)
    if divisa is None or divisa.tipo != "Divisa":
        raise ValueError("escolha uma sapata de divisa")
    if any(v.sapata_divisa == divisa_id for v in getattr(pav, "vigas_alavanca", ())):
        raise ValueError(f"{divisa.nome} já tem viga alavanca")
    if equilibrio_id == divisa_id:
        raise ValueError("o equilíbrio não pode ser a própria sapata de divisa")
    pilar = next((p for p in edificio.pilares if p.id == equilibrio_id), None)
    if equilibrio_id not in sapatas and (pilar is None or pilar.nasce_pavimento_id != pav.id):
        raise ValueError("o equilíbrio é outra sapata ou um pilar que nasce nesta planta")
    if equilibrio_id in divisa.pilares:
        raise ValueError("o equilíbrio não pode ser o pilar da própria sapata de divisa")
    if not (_positivo(b) and _positivo(h)):
        raise ValueError("a seção da viga alavanca deve ser positiva")
    return VigaAlavanca(nome=nome, sapata_divisa=divisa_id, equilibrio=equilibrio_id, b=float(b), h=float(h))


def secoes_locais(edificio, pavimento_id: str, pilares):
    """P.6i2: seções dos pilares no sistema local que a sapata sob eles terá (origem no centro, eixo como o do bloco),
    para a prévia da janela da associada."""
    from estructo.modelo.blocos import angulo_dos_pilares, centro_dos_pilares
    from estructo.modelo.elementos import Sapata
    secoes = [secao_do_pilar(edificio, p, pavimento_id) for p in pilares]
    ref = Sapata(origem=centro_dos_pilares(secoes), angulo=angulo_dos_pilares(list(pilares), secoes))
    return [[para_local(ref, q) for q in s] for s in secoes]
