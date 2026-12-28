"""P.6i1 (pedido de 13/11/2026 16h48; domínio combinado com a frente de Blocos): sapata e viga alavanca no modelo
(`elementos.Sapata`, `elementos.VigaAlavanca`): geometria em planta, validação e a ligação pilar → fundação. Sem Qt.

O sistema local da sapata é o do bloco (`modelo.blocos`): origem em `sapata.origem`, x local girado de `sapata.angulo`
(rad, anti-horário); ponto local (u, v) → planta: origem + R(θ)·(u, v). O dimensionamento (motor do SapataCalc, P.6a)
e o desenho ficam para o P.6i3.
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.geometria import poligonos as pg
from estructo.modelo.blocos import _finito, _positivo, para_local, para_planta, secao_do_pilar
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao


def contorno_na_planta(sapata) -> list[tuple[float, float]]:
    return [para_planta(sapata, q) for q in sapata.contorno]


def cota_do_topo(sapata, cota_da_planta: float) -> float:
    """Topo da sapata: cota da planta menos o desnível (positivo para baixo, convenção do DFS)."""
    return cota_da_planta - float(sapata.desnivel_topo)


def fundacao_do_pilar(pav, pilar_id: str):
    """(combinado com Blocos, 13/11 16h49) A fundação da planta em que o pilar nasce: o `BlocoEstacas`, a `Sapata` ou o
    `Tubulao` que o lista em `pilares`, ou None."""
    for f in (*getattr(pav, "blocos", ()), *getattr(pav, "sapatas", ()), *getattr(pav, "tubuloes", ())):
        if isinstance(f.pilares, list) and pilar_id in f.pilares:
            return f
    return None


def _validar_vigas_de_rigidez(sapata, base: str, nome: str, contorno_ok: bool) -> list:
    """SE.3f2: seção maior que a sapata em altura, dentro da base e sem passar por cima de outra paralela; só na sapata reta e retangular."""
    from estructo.modelo import ERRO, Problema
    vigas, campo = sapata.vigas_rigidez, f"{base}.vigas_rigidez"
    if not isinstance(vigas, list):
        return [Problema(ERRO, campo, f"{nome}: vigas de rigidez inválidas.")]
    if not vigas:
        return []
    erros = []
    for v in vigas:
        if v.direcao not in ("x", "y") or not (_finito(v.posicao) and _positivo(v.b) and _positivo(v.h)):
            erros.append(f"viga de rigidez {v.nome}: direção, posição ou seção inválida")
    if erros or not contorno_ok or not (_positivo(sapata.altura) and _positivo(sapata.altura_borda)):
        return [Problema(ERRO, campo, f"{nome}: {e}.") for e in erros]
    if sapata.tipo == "Corrida" or not retangular(sapata) or abs(float(sapata.altura) - float(sapata.altura_borda)) > 1e-9:
        return [Problema(ERRO, campo, f"{nome}: viga de rigidez só na sapata reta (h0 = h1), de base retangular, isolada, de divisa ou associada.")]
    b0, b1, c0, c1 = _caixa(sapata.contorno)
    for v in vigas:
        inicio, fim = (c0, c1) if v.direcao == "x" else (b0, b1)
        if v.h <= float(sapata.altura) + 1e-9:
            erros.append(f"viga de rigidez {v.nome}: a altura, contada do fundo, deve ser maior que a da sapata")
        if v.posicao - v.b / 2.0 < inicio - 1e-6 or v.posicao + v.b / 2.0 > fim + 1e-6:
            erros.append(f"viga de rigidez {v.nome}: sai da base")
    for i, v in enumerate(vigas):
        erros += [f"vigas de rigidez {v.nome} e {w.nome}: uma por cima da outra" for w in vigas[i + 1:]
                  if v.direcao == w.direcao and abs(v.posicao - w.posicao) < (v.b + w.b) / 2.0 - 1e-6]
    return [Problema(ERRO, campo, f"{nome}: {e}.") for e in erros]


def erro_das_vigas_de_rigidez(sapata) -> str:
    """O primeiro problema das vigas de rigidez, sem o ponto; vazio sem problema."""
    ok = len(sapata.contorno) >= 3 and not pg.problemas_poligono(sapata.contorno)
    return next((p.mensagem.rstrip(".") for p in _validar_vigas_de_rigidez(sapata, "sapata", sapata.nome or "Sapata", ok)), "")


def faixa_da_viga_de_rigidez(sapata, viga) -> tuple[float, float, float, float]:
    """(u0, u1, v0, v1) locais, em planta."""
    b0, b1, c0, c1 = _caixa(sapata.contorno)
    a, b = viga.posicao - viga.b / 2.0, viga.posicao + viga.b / 2.0
    return (b0, b1, a, b) if viga.direcao == "x" else (a, b, c0, c1)


def caixas_das_vigas_de_rigidez(sapata) -> list[tuple[float, float, float, float, float, float]]:
    """[(u0, u1, v0, v1, z0, z1)] do concreto delas acima da sapata, sem contar duas vezes os cruzamentos; z do fundo da sapata."""
    h = float(sapata.altura)
    ao_longo_x = sorted((v for v in sapata.vigas_rigidez if v.direcao == "x"), key=lambda v: v.posicao)
    saida = [(*faixa_da_viga_de_rigidez(sapata, v), h, float(v.h)) for v in ao_longo_x]
    for v in (v for v in sapata.vigas_rigidez if v.direcao == "y"):
        u0, u1, de, ate = faixa_da_viga_de_rigidez(sapata, v)
        for cruza in ao_longo_x:
            _a, _b, c0, c1 = faixa_da_viga_de_rigidez(sapata, cruza)
            if c0 - de > 1e-9:
                saida.append((u0, u1, de, c0, h, float(v.h)))
            if v.h - cruza.h > 1e-9:
                saida.append((u0, u1, c0, c1, float(cruza.h), float(v.h)))
            de = c1
        if ate - de > 1e-9:
            saida.append((u0, u1, de, ate, h, float(v.h)))
    return saida


def forma_das_vigas_de_rigidez(sapata) -> float:
    """m²: as faces verticais delas acima da sapata, por camadas de mesma planta; o cruzamento não leva fôrma por dentro."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    caixas = caixas_das_vigas_de_rigidez(sapata)
    niveis = sorted({round(z, 9) for c in caixas for z in c[4:]})
    return sum(unary_union([box(u0, v0, u1, v1) for u0, u1, v0, v1, z0, z1 in caixas if z0 < (a + b) / 2.0 < z1]).length * (b - a)
               for a, b in zip(niveis, niveis[1:]))


def _validar_corrida(sapata, base, nome, contorno) -> list:
    """Corrida sob parede (sem pilares, carga linear positiva) ou sob pilar-parede (um pilar, a carga do pórtico); a
    parede (largura bw, centrada no y local) dentro da base."""
    from estructo.modelo import ERRO, Problema
    p = []
    pilares = sapata.pilares if isinstance(sapata.pilares, list) else []
    if len(pilares) > 1:
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: a sapata corrida fica sob a parede ou sob um pilar-parede."))
    q = getattr(sapata, "carga_linear", None)
    if not pilares and q is not None and not _positivo(q):    # None: a das paredes do pavimento de cima
        p.append(Problema(ERRO, f"{base}.carga_linear", f"{nome}: carga linear da parede (kN/m) deve ser positiva."))
    bw = getattr(sapata, "largura_parede", None)
    if not _positivo(bw):
        p.append(Problema(ERRO, f"{base}.largura_parede", f"{nome}: largura da parede deve ser positiva."))
    elif contorno is not None and not getattr(sapata, "eixo_parede", None) and (
            min(x for x, _ in contorno) > -bw / 2 + 1e-9 or max(x for x, _ in contorno) < bw / 2 - 1e-9):
        p.append(Problema(ERRO, f"{base}.largura_parede", f"{nome}: a base é mais estreita que a parede."))
    return p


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
    if not (_finito(sapata.folga) and sapata.folga >= 0):
        p.append(Problema(ERRO, f"{base}.folga", f"{nome}: folga da plataforma deve ser número não negativo."))
    for campo, rotulo in (("fck", "fck"), ("fyk", "fyk"), ("cobrimento", "cobrimento")):
        valor = getattr(sapata, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser positivo (ou o do edifício)."))
    if getattr(sapata, "tensao_admissivel", None) is not None and not _positivo(sapata.tensao_admissivel):
        p.append(Problema(ERRO, f"{base}.tensao_admissivel", f"{nome}: tensão admissível deve ser positiva (ou vazia)."))
    if sapata.lado_divisa not in ("", *LADOS_DIVISA):
        p.append(Problema(ERRO, f"{base}.lado_divisa", f"{nome}: lado da divisa desconhecido ({sapata.lado_divisa})."))
    df = getattr(sapata, "profundidade", None)
    if df is not None and not (_finito(df) and _positivo(sapata.altura) and df >= sapata.altura - 1e-9):
        p.append(Problema(ERRO, f"{base}.profundidade", f"{nome}: a cota de apoio Df deve ser no mínimo a altura (h1)."))
    p += _validar_vigas_de_rigidez(sapata, base, nome, contorno_ok)
    if sapata.tipo == "Corrida":
        return p + _validar_corrida(sapata, base, nome, contorno if contorno_ok else None)
    pilares = sapata.pilares if isinstance(sapata.pilares, list) else None
    if pilares is None or not all(isinstance(i, str) for i in pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilares inválidos."))
        return p
    if len(set(pilares)) != len(pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar repetido."))
    if sapata.tipo in ("Isolada", "Divisa") and not pilares:
        # 16/12/2026: a sapata movida para longe do pilar se solta dele (cartão do Eng. Rodrigo); sem pilar não há carga
        p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: sapata sem pilar (solta ao mover); leve-a de "
                                                    "volta para debaixo de um pilar ou apague."))
    if sapata.tipo == "Associada" and len(pilares) < 2:
        p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: sapata associada com menos de dois pilares."))
    elif sapata.tipo in ("Isolada", "Divisa") and len(pilares) > 1:
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: sapata {sapata.tipo.lower()} com mais de um pilar (use a "
                                                    "associada)."))
    if edificio is None or pavimento is None:
        return p
    por_id = {x.id: x for x in pilares_da_fundacao(edificio)}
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
    pilares = {x.id: x for x in pilares_da_fundacao(edificio)} if edificio is not None else {}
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
PARA_FORA = {"Esquerda": (-1.0, 0.0), "Direita": (1.0, 0.0), "Abaixo": (0.0, -1.0), "Acima": (0.0, 1.0)}
# MET.20s (D-3557, hipóteses), m: da placa de base à divisa, e da face do pilar à divisa sem placa de base lançada
DA_PLACA_A_DIVISA = 0.05
AFASTAMENTO_SEM_PLACA = 0.20


def contorno_local(tipo: str, secoes_locais, aba: float | None = None, dimensoes=None,
                   lado_divisa: str = LADOS_DIVISA[0], com_divisa: bool | None = None,
                   afastamento: float = 0.0) -> list[tuple[float, float]]:
    """P.6i2: retângulo da base (local, anti-horário) em volta da envoltória das seções dos pilares (u0..u1, v0..v1).
    - `aba` (m): a base passa a aba da envoltória em todos os lados; na de divisa, menos no lado da divisa, em que a
      face da sapata fica na face do pilar;
    - `dimensoes` (B em x local, L em y local, m): retângulo B × L centrado na envoltória; na de divisa, encostado na
      face do pilar do lado da divisa e centrado na outra direção.
    `com_divisa` None = só a de divisa encosta na divisa; True também na associada de divisa (sapatas especiais,
    fatia 1, 27/11/2026: pilar na divisa e pilar interno na mesma base, sem viga alavanca).
    `afastamento` (m): da face do pilar à divisa, sob pilar metálico (MET.20s).
    ValueError se a base não cobrir os pilares ou se faltar medida."""
    us = [q[0] for s in secoes_locais for q in s]
    vs = [q[1] for s in secoes_locais for q in s]
    if not us:
        raise ValueError("sem pilares para a sapata")
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    divisa = (tipo == "Divisa") if com_divisa is None else bool(com_divisa)
    if divisa and lado_divisa not in LADOS_DIVISA:
        raise ValueError(f"lado da divisa desconhecido ({lado_divisa})")
    af = float(afastamento) if divisa else 0.0
    if not (_finito(af) and af >= 0):
        raise ValueError("o afastamento da divisa deve ser um número não negativo")
    if dimensoes is not None:
        b, l = (float(x) for x in dimensoes)
        if not (_positivo(b) and _positivo(l)):
            raise ValueError("as dimensões da sapata devem ser positivas")
        if b < u1 - u0 - 1e-9 or l < v1 - v0 - 1e-9:
            raise ValueError("a sapata não cobre o pilar (dimensões menores que a seção)")
        if af and (b < u1 - u0 + af - 1e-9 if lado_divisa in ("Esquerda", "Direita") else l < v1 - v0 + af - 1e-9):
            raise ValueError("a sapata não cobre o pilar afastado da divisa")
        uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
        a, c = (uc - b / 2, uc + b / 2), (vc - l / 2, vc + l / 2)
        if divisa:
            a = {"Esquerda": (u0 - af, u0 - af + b), "Direita": (u1 + af - b, u1 + af)}.get(lado_divisa, a)
            c = {"Abaixo": (v0 - af, v0 - af + l), "Acima": (v1 + af - l, v1 + af)}.get(lado_divisa, c)
    else:
        if aba is None or not (_finito(aba) and aba >= 0):
            raise ValueError("a aba da sapata deve ser um número não negativo")
        e = {lado: (af if divisa and lado == lado_divisa else float(aba)) for lado in LADOS_DIVISA}
        a, c = (u0 - e["Esquerda"], u1 + e["Direita"]), (v0 - e["Abaixo"], v1 + e["Acima"])
    if a[1] - a[0] <= 1e-9 or c[1] - c[0] <= 1e-9:
        raise ValueError("a sapata ficaria sem área (aba zero sobre pilar sem largura)")
    return [(a[0], c[0]), (a[1], c[0]), (a[1], c[1]), (a[0], c[1])]


def _de_5_em_5(m: float) -> float:
    import math
    return math.ceil(round(m / 0.05, 6)) * 0.05


def contorno_na_resultante(secoes_locais, cargas, aba: float | None = None, dimensoes=None,
                           lado_divisa: str | None = None, afastamento: float = 0.0) -> list[tuple[float, float]]:
    """Sapatas especiais, fatia 1 (27/11/2026): base retangular (local, anti-horário) com o centroide na resultante das
    cargas verticais dos pilares, para a pressão no solo ficar uniforme (Bowles, Foundation Analysis and Design, 5ª ed.,
    1996, §9-3, sapata associada retangular). `cargas`: N (kN, > 0 compressão) de cada seção, na mesma ordem.
    - direção da divisa (`lado_divisa`): a base começa na face do pilar mais próxima da divisa e vai até o simétrico
      dela em relação à resultante (comprimento = 2 × distância da divisa à resultante); essa medida sai do cálculo, a
      de `dimensoes` nessa direção é ignorada. Se a base não cobrir os pilares, recusa: caso de viga alavanca;
      `afastamento` (m): da face do pilar à divisa, sob pilar metálico (MET.20x); a base começa na divisa;
    - direção sem divisa: base simétrica em relação à resultante, com a `aba` do pilar mais afastado dela, ou com a
      medida de `dimensoes` (B em u, L em v), que precisa cobrir os pilares; com `aba` também dada, a medida que não
      cobre cresce até a aba do pilar mais afastado (fatia 2, associada na resultante sem divisa).
    Medidas calculadas (comprimento pela resultante, largura pela aba) arredondadas para cima de 5 em 5 cm, como as
    sapatas do escritório (pranchas 004/006); a excentricidade que sobra é de no máximo 2,5 cm e entra na verificação.
    Hipótese D-620: só N entra na resultante (os momentos na base dos pilares ficam para a verificação das tensões no
    solo, que o motor do SapataCalc faz com eles)."""
    secoes = [list(s) for s in secoes_locais]
    ns = [float(n) for n in cargas]
    if not secoes or len(ns) != len(secoes):
        raise ValueError("informe uma carga para cada pilar da sapata")
    if not all(_finito(n) and n >= 0 for n in ns) or sum(ns) <= 0:
        raise ValueError("as cargas dos pilares devem ser de compressão, com soma positiva")
    if lado_divisa is not None and lado_divisa not in LADOS_DIVISA:
        raise ValueError(f"lado da divisa desconhecido ({lado_divisa})")
    if dimensoes is None and (aba is None or not (_finito(aba) and aba >= 0)):
        raise ValueError("a aba da sapata deve ser um número não negativo")
    centros = [pg.centroide(s) for s in secoes]
    total = sum(ns)
    resultante = (sum(n * c[0] for n, c in zip(ns, centros)) / total,
                  sum(n * c[1] for n, c in zip(ns, centros)) / total)
    limites = []
    for eixo, (menor, maior) in enumerate((("Esquerda", "Direita"), ("Abaixo", "Acima"))):
        vals = [q[eixo] for s in secoes for q in s]
        lo, hi, r = min(vals), max(vals), resultante[eixo]
        if lado_divisa in (menor, maior):
            face = lo - afastamento if lado_divisa == menor else hi + afastamento
            comprimento = _de_5_em_5(2 * abs(r - face))
            a, b = (face, face + comprimento) if lado_divisa == menor else (face - comprimento, face)
            if a > lo + 1e-9 or b < hi - 1e-9:
                raise ValueError("a resultante das cargas fica perto demais da divisa: a base centrada nela não cobre "
                                 "todos os pilares (use a viga alavanca)")
        else:
            meia = max(r - lo, hi - r)
            if dimensoes is not None:
                dado = float(dimensoes[eixo])
                if not _positivo(dado) or dado / 2 < meia - 1e-9:
                    if aba is None or not (_finito(aba) and aba >= 0):
                        raise ValueError("a medida dada não cobre os pilares com a base centrada na resultante")
                    # fatia 2 (27/11/2026): sem divisa, a base cresce até cobrir o pilar mais afastado com a aba
                    meia = _de_5_em_5(2 * (meia + float(aba))) / 2
                else:
                    meia = dado / 2
            else:
                meia = _de_5_em_5(2 * (meia + float(aba))) / 2
            a, b = r - meia, r + meia
        limites.append((a, b))
    (a0, a1), (c0, c1) = limites
    return [(a0, c0), (a1, c0), (a1, c1), (a0, c1)]


def sapata_sob_pilares(edificio, pavimento_id: str, ids_pilares, tipo: str = "Isolada", aba: float | None = 0.40,
                       dimensoes=None, lado_divisa: str = LADOS_DIVISA[0], altura: float = 0.60,
                       altura_borda: float = 0.25, nome: str = "S1", com_divisa: bool | None = None, cargas=None,
                       afastamento: float | None = 0.0):
    """P.6i2: sapata sob o pilar (isolada, de divisa) ou os pilares (associada) que nascem na planta. Origem no centro
    das seções e eixo x pelo pilar (um) ou pela direção entre os dois centros mais afastados (vários), como o bloco
    (`modelo.blocos.centro_dos_pilares`, `angulo_dos_pilares`); base por `contorno_local`. ValueError com o motivo.
    `com_divisa`: ver `contorno_local` (associada de divisa). `cargas` (N por pilar, na ordem de `ids_pilares`): base
    centrada na resultante (`contorno_na_resultante`), com a divisa em `lado_divisa` se `com_divisa`. `afastamento`:
    ver `afastamento_da_divisa`."""
    from estructo.modelo.blocos import angulo_dos_pilares, centro_dos_pilares
    from estructo.modelo.elementos import TIPOS_SAPATA, Sapata
    if tipo not in TIPOS_SAPATA:
        raise ValueError(f"tipo de sapata desconhecido ({tipo})")
    if tipo == "Corrida":
        raise ValueError("a sapata corrida vai sob a parede (Fundações › Sapata corrida), não sob pilares")
    ids = list(ids_pilares)
    if tipo == "Associada" and len(ids) < 2:
        raise ValueError("a sapata associada precisa de ao menos dois pilares")
    if tipo != "Associada" and len(ids) != 1:
        raise ValueError(f"a sapata {tipo.lower()} é de um pilar só (para dois ou mais, use a associada)")
    if not (_positivo(altura) and _positivo(altura_borda) and altura_borda <= altura):
        raise ValueError("alturas inválidas: 0 < h0 ≤ h1")
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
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
    divisa = (tipo == "Divisa") if com_divisa is None else bool(com_divisa)
    af = afastamento_da_divisa(edificio, pavimento_id, sapata, divisa, lado_divisa, afastamento)
    if cargas is not None:
        base = contorno_na_resultante(locais, cargas, aba, dimensoes, lado_divisa if divisa else None, af)
    else:
        base = contorno_local(tipo, locais, aba, dimensoes, lado_divisa, com_divisa, af)
    sapata.lado_divisa = lado_divisa if af else ""
    sapata.contorno = [(float(u), float(v)) for u, v in base]
    return sapata


def sapata_corrida(p0, p1, largura_parede: float, carga_linear: float, altura: float = 0.40, nome: str = "SC1",
                   largura: float | None = None, tensao_admissivel: float | None = None,
                   profundidade: float | None = None, gama_c: float = 25.0, gama_solo: float = 18.0):
    """Sapata corrida sob parede (sapatas especiais, fatia 3, 27/11/2026): a parede do ponto `p0` ao `p1` (eixo, m, na
    planta), com a origem no meio e o x local transversal (ângulo da parede − 90°), o y local ao longo da parede.
    Largura B: a dada, ou a mínima pela pressão característica (`fundacoes.sapatas.corrida.largura_minima`, de 5 em
    5 cm, nunca menor que a parede). Sapata reta (h0 = h1). ValueError com o motivo."""
    from estructo.fundacoes.sapatas import corrida as cr
    from estructo.modelo.elementos import Sapata
    (x0, y0), (x1, y1) = p0, p1
    comprimento = math.hypot(x1 - x0, y1 - y0)
    if comprimento < 1e-6:
        raise ValueError("a parede precisa de dois pontos distintos")
    if not (_positivo(largura_parede) and _positivo(carga_linear) and _positivo(altura)):
        raise ValueError("largura da parede, carga linear e altura devem ser positivas")
    if largura is None:
        if tensao_admissivel is None:
            raise ValueError("sem a tensão admissível, informe a largura da corrida")
        dados = cr.DadosCorrida(q=float(carga_linear), bw=float(largura_parede), h=float(altura),
                                sigma_adm=float(tensao_admissivel),
                                profundidade=float(profundidade if profundidade is not None else altura),
                                gama_c=gama_c, gama_solo=gama_solo)
        largura = max(cr.largura_minima(dados), float(largura_parede))
    if largura < largura_parede - 1e-9:
        raise ValueError("a corrida é mais estreita que a parede")
    b, c = float(largura) / 2, comprimento / 2
    return Sapata(nome=nome, tipo="Corrida", origem=((x0 + x1) / 2, (y0 + y1) / 2),
                  angulo=math.atan2(y1 - y0, x1 - x0) - math.pi / 2, contorno=[(-b, -c), (b, -c), (b, c), (-b, c)],
                  altura=float(altura), altura_borda=float(altura), pilares=[], tensao_admissivel=tensao_admissivel,
                  profundidade=profundidade, carga_linear=float(carga_linear), largura_parede=float(largura_parede))


def sapata_corrida_sob_pilar(edificio, pavimento_id: str, pilar_id: str, largura: float, altura: float = 0.40,
                             nome: str = "SC1", tensao_admissivel: float | None = None,
                             profundidade: float | None = None):
    """Sapata corrida sob pilar-parede (sapatas especiais, fatia 3, 27/11/2026, a segunda pedida): o y local ao longo
    do maior lado da seção, origem no centro dela; largura B dada (o cálculo diz a mínima, `calcular_corrida`) e o
    comprimento do pilar mais a mesma aba (B − bw)/2 nas pontas, como a aba transversal (hipótese D-622). A carga vem
    do pórtico (o pilar nasce na corrida). ValueError com o motivo."""
    from estructo.modelo.elementos import Sapata
    pilar = next((p for p in pilares_da_fundacao(edificio) if p.id == pilar_id), None)
    if pilar is None:
        raise ValueError(f"pilar inexistente ({pilar_id})")
    if pilar.nasce_pavimento_id != pavimento_id:
        raise ValueError(f"o pilar {pilar.nome} não nasce nesta planta")
    secao = secao_do_pilar(edificio, pilar, pavimento_id)
    lados = [(math.dist(a, b), a, b) for a, b in zip(secao, secao[1:] + secao[:1])]
    _comp, a, b = max(lados, key=lambda t: t[0])
    angulo = math.atan2(b[1] - a[1], b[0] - a[0]) - math.pi / 2
    u = (math.cos(angulo), math.sin(angulo))
    v = (-u[1], u[0])
    cx = sum(x for x, _y in secao) / len(secao)
    cy = sum(y for _x, y in secao) / len(secao)
    proj_u = [(x - cx) * u[0] + (y - cy) * u[1] for x, y in secao]
    proj_v = [(x - cx) * v[0] + (y - cy) * v[1] for x, y in secao]
    bw, comp = max(proj_u) - min(proj_u), max(proj_v) - min(proj_v)
    if not (_positivo(largura) and _positivo(altura)):
        raise ValueError("largura e altura devem ser positivas")
    if largura < bw - 1e-9:
        raise ValueError("a corrida é mais estreita que o pilar-parede")
    aba = (float(largura) - bw) / 2
    b2, c2 = float(largura) / 2, comp / 2 + aba
    uc, vc = (max(proj_u) + min(proj_u)) / 2, (max(proj_v) + min(proj_v)) / 2
    origem = (cx + uc * u[0] + vc * v[0], cy + uc * u[1] + vc * v[1])
    return Sapata(nome=nome, tipo="Corrida", origem=origem, angulo=angulo,
                  contorno=[(-b2, -c2), (b2, -c2), (b2, c2), (-b2, c2)], altura=float(altura),
                  altura_borda=float(altura), pilares=[pilar.id], tensao_admissivel=tensao_admissivel,
                  profundidade=profundidade, carga_linear=None, largura_parede=bw)


def carga_das_paredes_acima(edificio, pavimento_id: str, p0, p1, largura_parede: float) -> float | None:
    """Carga linear característica (kN/m) das paredes do pavimento de cima sobre o trecho reto p0–p1 (planta) da
    corrida (Eng. Rodrigo, 27/11/2026: a carga da parede vem das paredes do pavimento de cima). Entram as cargas
    lineares das lajes da planta imediatamente acima (`Laje.cargas_lineares`, permanentes e variáveis) com trecho
    paralelo ao eixo e a no máximo bw/2 dele, na parte que se sobrepõe; vale o maior total por metro ao longo do
    trecho (as paredes que se somam no mesmo ponto somam). None sem parede sobre o eixo."""
    from estructo.modelo.comandos import pavimento_acima
    acima = pavimento_acima(edificio, pavimento_id)
    if acima is None:
        return None
    (x0, y0), (x1, y1) = p0, p1
    comp = math.hypot(x1 - x0, y1 - y0)
    if comp < 1e-9:
        return None
    ux, uy = (x1 - x0) / comp, (y1 - y0) / comp
    tol = float(largura_parede) / 2 + 1e-6
    trechos = []                                     # (s0, s1, valor) ao longo do eixo
    for laje in getattr(acima, "lajes", []) or []:
        for c in getattr(laje, "cargas_lineares", []) or []:
            for a, b in zip(c.pontos, c.pontos[1:]):
                sa = (a[0] - x0) * ux + (a[1] - y0) * uy
                sb = (b[0] - x0) * ux + (b[1] - y0) * uy
                da = -(a[0] - x0) * uy + (a[1] - y0) * ux
                db = -(b[0] - x0) * uy + (b[1] - y0) * ux
                if abs(da) > tol or abs(db) > tol:
                    continue                         # fora da faixa da parede ou atravessando
                lo, hi = max(min(sa, sb), 0.0), min(max(sa, sb), comp)
                if hi - lo > 1e-6:
                    trechos.append((lo, hi, float(c.valor)))
    if not trechos:
        return None
    pontos = sorted({v for lo, hi, _ in trechos for v in (lo, hi)})
    meios = [(a + b) / 2 for a, b in zip(pontos, pontos[1:])]
    return max(sum(v for lo, hi, v in trechos if lo <= m <= hi) for m in meios)


def contorno_em_l(p0, p1, p2, largura: float) -> list[tuple[float, float]]:
    """Contorno da corrida em L (anti-horário quando a quina vira à esquerda): o eixo p0–p1–p2 (ângulo reto em p1)
    afastado B/2 dos dois lados, com a quina em esquadro e as pontas retas em p0 e p2. ValueError fora do esquadro."""
    def unit(a, b):
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        if n < 1e-6:
            raise ValueError("a parede precisa de pontos distintos")
        return ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    d1, d2 = unit(p0, p1), unit(p1, p2)
    if abs(d1[0] * d2[0] + d1[1] * d2[1]) > 1e-6:
        raise ValueError("a corrida contínua em L pede a quina em ângulo reto")
    b = float(largura) / 2
    n1, n2 = (-d1[1], d1[0]), (-d2[1], d2[0])

    def p(c, *termos):
        return (c[0] + sum(k * v[0] for k, v in termos), c[1] + sum(k * v[1] for k, v in termos))
    pts = [p(p0, (b, n1)), p(p1, (b, n1), (b, n2)), p(p2, (b, n2)), p(p2, (-b, n2)), p(p1, (-b, n1), (-b, n2)),
           p(p0, (-b, n1))]
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def sapata_corrida_em_l(p0, p1, p2, largura_parede: float, carga_linear: float | None, altura: float = 0.40,
                        nome: str = "SC1", largura: float | None = None, tensao_admissivel: float | None = None,
                        profundidade: float | None = None, gama_c: float = 25.0, gama_solo: float = 18.0):
    """Corrida contínua em L sob parede (Eng. Rodrigo, 27/11/2026: «em L»): uma sapata só, eixo p0–p1–p2 com a
    quina em ângulo reto em p1 (origem na quina, ângulo zero: local = planta − p1). Largura B dada ou a mínima pela
    carga (`corrida.largura_minima`), a mesma nos dois trechos. `carga_linear` None = das paredes do pavimento de
    cima (a largura, então, precisa ser dada ou calculada antes por quem chama)."""
    from estructo.fundacoes.sapatas import corrida as cr
    from estructo.modelo.elementos import Sapata
    if not (_positivo(largura_parede) and _positivo(altura)):
        raise ValueError("largura da parede e altura devem ser positivas")
    if largura is None:
        if tensao_admissivel is None or not _positivo(carga_linear):
            raise ValueError("sem a tensão admissível e a carga, informe a largura da corrida")
        dados = cr.DadosCorrida(q=float(carga_linear), bw=float(largura_parede), h=float(altura),
                                sigma_adm=float(tensao_admissivel),
                                profundidade=float(profundidade if profundidade is not None else altura),
                                gama_c=gama_c, gama_solo=gama_solo)
        largura = max(cr.largura_minima(dados), float(largura_parede))
    if largura < largura_parede - 1e-9:
        raise ValueError("a corrida é mais estreita que a parede")
    planta = contorno_em_l(p0, p1, p2, largura)
    ox, oy = p1
    return Sapata(nome=nome, tipo="Corrida", origem=(float(ox), float(oy)), angulo=0.0,
                  contorno=[(x - ox, y - oy) for x, y in planta], altura=float(altura), altura_borda=float(altura),
                  pilares=[], tensao_admissivel=tensao_admissivel, profundidade=profundidade,
                  carga_linear=float(carga_linear) if carga_linear is not None else None,
                  largura_parede=float(largura_parede),
                  eixo_parede=[(p[0] - ox, p[1] - oy) for p in (p0, p1, p2)])


def trechos_da_corrida(sapata) -> list:
    """Os trechos retos do eixo da corrida sob parede, na planta: o eixo em L, ou o y local da reta."""
    if getattr(sapata, "eixo_parede", None):
        pts = [para_planta(sapata, q) for q in sapata.eixo_parede]
    else:
        ys = [y for _x, y in sapata.contorno]
        pts = [para_planta(sapata, (0.0, min(ys))), para_planta(sapata, (0.0, max(ys)))]
    return list(zip(pts, pts[1:]))


def eixo_da_viga_alavanca(edificio, pav, va):
    """P.6i2: eixo em planta da viga alavanca, do centro do pilar da sapata de divisa (sem pilar: a origem dela) ao
    centro do elemento de equilíbrio (pilar: centro da seção; sapata: o do pilar dela, ou a origem). None se faltar."""
    def centro(ident):
        sap = next((s for s in getattr(pav, "sapatas", ()) if s.id == ident), None)
        pid = sap.pilares[0] if sap is not None and sap.pilares else (None if sap is not None else ident)
        pilar = next((p for p in pilares_da_fundacao(edificio) if p.id == pid), None) if pid else None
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


def sapata_do(pav, ident: str):
    return next((s for s in getattr(pav, "sapatas", None) or () if s.id == ident), None)


def fundacao_do_equilibrio(pav, va):
    """A sapata do equilíbrio da viga alavanca ou, com o equilíbrio lançado num pilar, a fundação dele. None se não houver."""
    return sapata_do(pav, va.equilibrio) or fundacao_do_pilar(pav, va.equilibrio)


def viga_por_cima(pav, f):
    """MET.20p (D-3556): a viga alavanca mais alta que a fundação `f`, em cima da qual o pilar dela assenta; o fundo da viga fica na base das sapatas."""
    vigas = [v for v in getattr(pav, "vigas_alavanca", None) or () if float(v.h) > float(getattr(f, "altura", 0.0)) + 1e-6
             and any(x is not None and x.id == f.id for x in (sapata_do(pav, v.sapata_divisa), fundacao_do_equilibrio(pav, v)))]
    return max(vigas, key=lambda v: float(v.h), default=None)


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
    pilar = next((p for p in pilares_da_fundacao(edificio) if p.id == equilibrio_id), None)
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


# --- P.6i3b: edição da sapata lançada -------------------------------------------------------------------------------
def secoes_no_sistema_da_sapata(edificio, pavimento_id: str, sapata):
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    pilares = [por_id[i] for i in sapata.pilares if i in por_id]
    if not pilares:
        raise ValueError(f"a sapata {sapata.nome} não tem pilar; apague e lance de novo sob o pilar")
    return pilares, [[para_local(sapata, q) for q in secao_do_pilar(edificio, p, pavimento_id)] for p in pilares]


def _alem(secao, lado: str) -> float:
    """m, da origem ao ponto da seção (local) mais perto da divisa em `lado`."""
    x, y = PARA_FORA[lado]
    return max(x * u + y * v for u, v in secao)


def _na_divisa(edificio, pavimento_id: str, sapata, lado: str) -> list:
    """Os pilares da sapata com a face mais perto da divisa em `lado` (até 5 cm uma da outra): são os que decidem onde ela fica."""
    if lado not in PARA_FORA:
        raise ValueError(f"lado da divisa desconhecido ({lado})")
    pilares, locais = secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    alem = [_alem(s, lado) for s in locais]
    return [p for p, a in zip(pilares, alem) if a >= max(alem) - DA_PLACA_A_DIVISA - 1e-6]


def sob_pilar_metalico(edificio, pavimento_id: str, sapata, lado: str | None = None) -> bool:
    """`lado`: a divisa desse lado fica junto só de pilar metálico, e a sapata pode se afastar dele (MET.20s, MET.20x). None: há algum
    pilar metálico na sapata."""
    from estructo.modelo.conjuntos_metalicos import perfis_do_pilar
    if not sapata.pilares:
        return False
    if lado is not None:
        return all(perfis_do_pilar(edificio, p, pavimento_id) for p in _na_divisa(edificio, pavimento_id, sapata, lado))
    return any(perfis_do_pilar(edificio, p, pavimento_id) for p in pilares_da_fundacao(edificio) if p.id in sapata.pilares)


def afastamento_da_divisa(edificio, pavimento_id: str, sapata, divisa: bool, lado: str, pedido: float | None) -> float:
    """MET.20s (D-3557) e MET.20x (D-3758): m, da face do pilar à divisa. `pedido` None: o que as placas de base lançadas passam da face para
    esse lado, mais `DA_PLACA_A_DIVISA`, de 5 em 5 cm para cima (sem placa no pilar da divisa, pelo menos `AFASTAMENTO_SEM_PLACA`). `divisa`: a
    sapata encosta na divisa (a de divisa e a associada com o pilar na divisa). Sem ela ou com pilar de concreto junto da divisa é zero, e
    pedir outro valor é recusado."""
    from estructo.modelo import placas_de_base
    if not divisa or not sob_pilar_metalico(edificio, pavimento_id, sapata, lado):
        if pedido:
            raise ValueError("a sapata só se afasta da divisa sob pilar metálico" if divisa else "o afastamento da divisa é só da sapata na divisa")
        return 0.0
    if pedido is not None:
        return float(pedido)
    pilares, secoes = secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    placas = {p.id: placas_de_base.do_pilar(edificio, p) for p in pilares}
    face = max(_alem(s, lado) for s in secoes)
    minimo = 0.0 if all(placas[p.id] for p in _na_divisa(edificio, pavimento_id, sapata, lado)) else AFASTAMENTO_SEM_PLACA
    alem = max((_alem([para_local(sapata, c) for c in q.contorno], lado) for qs in placas.values() for q in qs), default=None)
    if alem is None:
        return minimo
    return round(max(minimo, _de_5_em_5(max(alem - face, 0.0) + DA_PLACA_A_DIVISA)), 9)


def parametros_da_sapata(edificio, pavimento_id: str, sapata) -> dict:
    """P.6i3b: as escolhas da janela de lançamento que reproduzem a sapata (para os dois cliques e o inspector),
    lidas no sistema local dela: abas = distância da envoltória das seções dos pilares à borda em cada lado; abas iguais
    (fora o lado da divisa, que tem aba zero) dão o modo "aba", senão o modo "dimensões" (B × L). ValueError sem
    pilar."""
    _p, locais = secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    u0, u1, v0, v1 = _caixa([q for s in locais for q in s])
    a0, a1, c0, c1 = _caixa(sapata.contorno)
    abas = {"Esquerda": u0 - a0, "Direita": a1 - u1, "Abaixo": v0 - c0, "Acima": c1 - v1}
    lado = LADOS_DIVISA[0]
    rentes = [k for k in LADOS_DIVISA if abs(abas[k]) < 1e-6]
    # associada de divisa (sapatas especiais, fatia 1): um lado só rente à face dos pilares
    guardado = sapata.lado_divisa if sapata.tipo in ("Divisa", "Associada") and sapata.lado_divisa in abas else ""
    divisa = sapata.tipo == "Divisa" or (sapata.tipo == "Associada" and (len(rentes) == 1 or bool(guardado)))
    if divisa:
        lado = rentes[0] if rentes else LADOS_DIVISA[0]
    afastada = bool(guardado) and abas[guardado] >= 1e-6 and sob_pilar_metalico(edificio, pavimento_id, sapata, guardado)      # MET.20s
    lado = guardado or lado                                                         # também se o pilar virou concreto depois
    outras = [v for k, v in abas.items() if not (divisa and k == lado)]
    por_aba = all(abs(v - outras[0]) < 1e-6 for v in outras) and outras[0] >= -1e-9
    if divisa and not afastada and abs(abas[lado]) >= 1e-6:
        por_aba = False
    return {"tipo": sapata.tipo, "modo": "aba" if por_aba else "dimensoes", "divisa": divisa,
            "aba": round(max(outras[0], 0.0), 9) if por_aba else 0.40,
            "b": round(a1 - a0, 9), "l": round(c1 - c0, 9), "lado_divisa": lado,
            "afastamento": round(abas[lado], 9) if afastada else 0.0 if divisa else None,
            "altura": float(sapata.altura), "altura_borda": float(sapata.altura_borda), "folga": float(sapata.folga)}


def campos_redimensionados(edificio, pavimento_id: str, sapata, valores: dict) -> dict:
    """P.6i3b: os campos do comando `alterar` para a sapata com as escolhas `valores` (as da janela): a base refeita por
    `contorno_local` em volta dos mesmos pilares, no sistema local atual (origem e ângulo ficam, inclusive se a sapata
    foi girada à mão). ValueError com o motivo."""
    from estructo.modelo.elementos import TIPOS_SAPATA
    tipo = valores.get("tipo", sapata.tipo)
    if tipo not in TIPOS_SAPATA:
        raise ValueError(f"tipo de sapata desconhecido ({tipo})")
    pilares, locais = secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    if tipo == "Associada" and len(pilares) < 2:
        raise ValueError("a sapata associada precisa de ao menos dois pilares")
    if tipo != "Associada" and len(pilares) != 1:
        raise ValueError(f"a sapata {tipo.lower()} é de um pilar só")
    h1, h0 = float(valores.get("altura", sapata.altura)), float(valores.get("altura_borda", sapata.altura_borda))
    if not (_positivo(h1) and _positivo(h0) and h0 <= h1):
        raise ValueError("alturas inválidas: 0 < h0 ≤ h1")
    folga = float(valores.get("folga", sapata.folga))
    if not (_finito(folga) and folga >= 0):
        raise ValueError("a folga deve ser um número não negativo")
    por_aba = valores.get("modo", "aba") == "aba"
    com_divisa = True if tipo == "Divisa" else (tipo == "Associada" and bool(valores.get("divisa", False)))
    lado = valores.get("lado_divisa", LADOS_DIVISA[0])
    af = afastamento_da_divisa(edificio, pavimento_id, sapata, com_divisa, lado, valores.get("afastamento", 0.0))
    contorno = contorno_local(tipo, locais, valores.get("aba") if por_aba else None,
                              None if por_aba else (valores["b"], valores["l"]), lado, com_divisa, af)
    campos = {"tipo": tipo, "contorno": [(float(u), float(v)) for u, v in contorno], "altura": h1, "altura_borda": h0,
              "folga": folga}
    if (novo := lado if af else "") != sapata.lado_divisa:
        campos["lado_divisa"] = novo
    return campos


def campos_na_resultante(edificio, pavimento_id: str, sapata, cargas: dict) -> dict:
    """Sapatas especiais, fatia 1 (27/11/2026): «Centrar a base na resultante» da associada. `cargas`: {id do pilar: N
    (kN)}, as da combinação característica escolhida. A base fica com o centroide na resultante
    (`contorno_na_resultante`), no sistema local atual: na associada de divisa (lado rente lido por
    `parametros_da_sapata`), a base continua na divisa e o comprimento sai do cálculo; a outra medida fica a atual.
    Devolve os campos do comando `alterar`. ValueError com o motivo."""
    if sapata.tipo != "Associada":
        raise ValueError("só a sapata associada se centra na resultante das cargas")
    pilares, locais = secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    faltam = [p.nome for p in pilares if p.id not in cargas]
    if faltam:
        raise ValueError(f"sem a carga de {', '.join(faltam)}")
    par = parametros_da_sapata(edificio, pavimento_id, sapata)
    # a menor aba atual (da face dos pilares à borda), para a base crescer se a resultante a afastar de um pilar
    a0, a1, c0, c1 = _caixa(sapata.contorno)
    s0, s1, t0, t1 = _caixa([q for sec in locais for q in sec])
    aba = max(min(s0 - a0, a1 - s1, t0 - c0, c1 - t1), 0.0)
    contorno = contorno_na_resultante(locais, [cargas[p.id] for p in pilares], aba=aba, dimensoes=(par["b"], par["l"]),
                                      lado_divisa=par["lado_divisa"] if par["divisa"] else None, afastamento=par["afastamento"] or 0.0)
    campos = {"contorno": [(float(u), float(v)) for u, v in contorno]}
    if sapata.lado_divisa and not par["afastamento"]:                               # o pilar virou concreto: a base voltou à face dele
        campos["lado_divisa"] = ""
    return campos


# --- P.6i3a: forma em 3D e em planta --------------------------------------------------------------------------------
def _caixa(pontos):
    us, vs = [q[0] for q in pontos], [q[1] for q in pontos]
    return min(us), max(us), min(vs), max(vs)


def retangular(sapata) -> bool:
    """A base é o retângulo da caixa dela no sistema local (o que o lançamento cria)."""
    if not isinstance(sapata.contorno, list) or len(sapata.contorno) != 4:
        return False
    u0, u1, v0, v1 = _caixa(sapata.contorno)
    return all(min(abs(u - u0), abs(u - u1)) < 1e-9 and min(abs(v - v0), abs(v - v1)) < 1e-9 for u, v in sapata.contorno)


def plataforma(edificio, pavimento_id: str, sapata):
    """P.6i3a: (u0, u1, v0, v1) local do topo plano (h1) da sapata chanfrada, como o `plataforma` do SapataCalc
    (`aplicacoes.sapata.plataforma`): a caixa das seções dos pilares mais a `folga`, limitada à base. Sapata reta
    (h0 = h1), sem pilares ou não retangular: None (prisma reto)."""
    if abs(float(sapata.altura) - float(sapata.altura_borda)) < 1e-9 or not retangular(sapata):
        return None
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    pts = []
    for ident in sapata.pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            continue
        try:
            pts += [para_local(sapata, q) for q in secao_do_pilar(edificio, pilar, pavimento_id)]
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
    b0, b1, c0, c1 = _caixa(sapata.contorno)
    if not pts:
        solta = getattr(sapata, "plataforma_solta", None)       # 16/12/2026: a sapata solta do pilar ao mover
        if not sapata.pilares and solta is not None and len(solta) == 4:
            u0, u1, v0, v1 = (float(c) for c in solta)
            u0, u1, v0, v1 = max(u0, b0), min(u1, b1), max(v0, c0), min(v1, c1)
            if u1 - u0 > 1e-9 and v1 - v0 > 1e-9:
                return u0, u1, v0, v1
        return None
    a0, a1, d0, d1 = _caixa(pts)
    if a0 >= b1 - 1e-9 or a1 <= b0 + 1e-9 or d0 >= c1 - 1e-9 or d1 <= c0 + 1e-9:
        # 16/12/2026 (bug da sapata movida sem o pilar): pilar fora da base, a caixa limitada à base sairia invertida
        # (um canto do lado do pilar, o outro do lado oposto) e a planta ligava a base a ela por uma diagonal. Sem
        # plataforma possível: prisma reto (o Mover solta a sapata do pilar antes de chegar aqui, `comandos.mover`)
        return None
    g = float(sapata.folga)
    return max(a0 - g, b0), min(a1 + g, b1), max(d0 - g, c0), min(d1 + g, c1)


def topo_na_planta(edificio, pavimento_id: str, sapata) -> list[tuple[float, float]]:
    """D-4237: contorno em planta do topo plano da sapata: a base inteira na sapata reta, a plataforma na chanfrada."""
    topo = plataforma(edificio, pavimento_id, sapata)
    if topo is None:
        return contorno_na_planta(sapata)
    u0, u1, v0, v1 = topo
    return [para_planta(sapata, q) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]


def nao_cobre_os_pilares(edificio, pavimento_id: str, sapata, pilares=None) -> list[str]:
    """16/12/2026: ids dos pilares da sapata cuja seção sai da base (caixa local, tolerância de 1 mm). `pilares`:
    {id: pilar} que substituem os do edifício (o pilar movido junto, antes de aplicar). Corrida, sem pilar ou sem
    contorno: []."""
    if not isinstance(sapata.contorno, list) or len(sapata.contorno) < 3:
        return []
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    por_id.update(pilares or {})
    b0, b1, c0, c1 = _caixa(sapata.contorno)
    fora = []
    for ident in sapata.pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            continue
        try:
            a0, a1, d0, d1 = _caixa([para_local(sapata, q) for q in secao_do_pilar(edificio, pilar, pavimento_id)])
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        if a0 < b0 - 1e-3 or a1 > b1 + 1e-3 or d0 < c0 - 1e-3 or d1 > c1 + 1e-3:
            fora.append(ident)
    return fora


def malha_da_sapata(edificio, pavimento_id: str, sapata, topo: float, calices=()):
    """P.6i3a: malha fechada em planta (vértices (x, y, z), triângulos, arestas) da sapata com topo na cota `topo`:
    fundo em topo − h1; na chanfrada, as faces verticais da borda sobem até o fundo + h0 e os quatro planos inclinados
    vão da borda à plataforma (h1); na reta, o prisma da base. None se a geometria não fechar. `calices`: os do
    `modelo.calices`, que levam a plataforma até o colarinho."""
    h1, h0 = float(sapata.altura), float(sapata.altura_borda)
    fundo = topo - h1
    contorno = list(sapata.contorno)
    if pg.area_assinada(contorno) < 0:
        contorno = contorno[::-1]
    base = [para_planta(sapata, q) for q in contorno]
    n = len(base)
    if calices:
        from estructo.modelo.calices import plataforma as ate_o_colarinho
        plat = ate_o_colarinho(edificio, pavimento_id, sapata, calices)
    else:
        plat = plataforma(edificio, pavimento_id, sapata)
    vert = [(x, y, fundo) for x, y in base]
    tris = [(0, k + 1, k) for k in range(1, n - 1)]                             # fundo, normal para baixo
    ares = [(k, (k + 1) % n) for k in range(n)]
    if plat is None:                                                            # prisma reto
        vert += [(x, y, topo) for x, y in base]
        tris += [(n, n + k, n + k + 1) for k in range(1, n - 1)]
        for k in range(n):
            a, b = k, (k + 1) % n
            tris += [(a, b, n + b), (a, n + b, n + a)]
            ares += [(n + a, n + b), (a, n + a)]
        for u0, u1, v0, v1, z0, z1 in caixas_das_vigas_de_rigidez(sapata):      # SE.3f2: caixas fechadas sobre o topo
            k0, cantos = len(vert), [para_planta(sapata, q) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
            vert += [(x, y, fundo + z) for z in (z0, z1) for x, y in cantos]
            tris += [tuple(k0 + i for i in t) for t in ((0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7))]
            for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
                tris += [(k0 + a, k0 + b, k0 + 4 + b), (k0 + a, k0 + 4 + b, k0 + 4 + a)]
                ares += [(k0 + a, k0 + b), (k0 + 4 + a, k0 + 4 + b), (k0 + a, k0 + 4 + a)]
        return vert, tris, ares
    # chanfrada (base retangular, 4 cantos na ordem anti-horária do contorno)
    u0, u1, v0, v1 = plat
    b0, b1, c0, c1 = _caixa(contorno)
    cantos_plat = []
    for u, v in contorno:                                                       # canto da plataforma do mesmo quadrante
        cantos_plat.append(para_planta(sapata, (u0 if abs(u - b0) < 1e-9 else u1, v0 if abs(v - c0) < 1e-9 else v1)))
    vert += [(x, y, fundo + h0) for x, y in base]                               # 4..7: topo da borda
    vert += [(x, y, topo) for x, y in cantos_plat]                              # 8..11: plataforma
    for k in range(4):
        a, b = k, (k + 1) % 4
        tris += [(a, b, 4 + b), (a, 4 + b, 4 + a)]                              # face vertical da borda
        tris += [(4 + a, 4 + b, 8 + b), (4 + a, 8 + b, 8 + a)]                  # plano inclinado
        ares += [(4 + a, 4 + b), (8 + a, 8 + b), (a, 4 + a), (4 + a, 8 + a)]
    tris += [(8, 9, 10), (8, 10, 11)]
    return vert, tris, ares


def volume_da_sapata(edificio, pavimento_id: str, sapata) -> float:
    """m³ pela malha (teorema da divergência), para conferir com a fórmula do tronco no teste. Volume com sinal: a
    malha tem as normais para fora, então um valor negativo denuncia triângulos invertidos (o teste confere)."""
    vert, tris, _a = malha_da_sapata(edificio, pavimento_id, sapata, 0.0)
    v = 0.0
    for i, j, k in tris:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = vert[i], vert[j], vert[k]
        v += (x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1)) / 6.0
    return v


def centroide_da_sapata(edificio, pavimento_id: str, sapata) -> tuple[float, float]:
    """P.6i3d2: (u, v) local do centroide do volume da sapata, onde atua o peso próprio (o SapataCalc o põe no
    centroide do volume: a plataforma fora do centro desloca a resultante). Pela malha: soma dos tetraedros com o
    ápice na origem, volume com sinal vezes o centroide (a + b + c)/4."""
    vert, tris, _a = malha_da_sapata(edificio, pavimento_id, sapata, 0.0)
    v = sx = sy = 0.0
    for i, j, k in tris:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = vert[i], vert[j], vert[k]
        d = (x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1)) / 6.0
        v += d
        sx += d * (x1 + x2 + x3) / 4.0
        sy += d * (y1 + y2 + y3) / 4.0
    if abs(v) < 1e-12:
        raise ValueError(f"{sapata.nome}: volume nulo")
    return para_local(sapata, (sx / v, sy / v))


def volume_do_reaterro(edificio, pavimento_id: str, sapata) -> float | None:
    """P.6i3d2: m³ de solo entre o topo da sapata e o terreno, como o `volume_solo_acima` do SapataCalc: com Df ≥ h1,
    Df·A − V da sapata − (Df − h1)·Σ área dos pilares (a seção do pilar acima do topo não é solo). None sem Df."""
    df = getattr(sapata, "profundidade", None)
    if df is None:
        return None
    h1 = float(sapata.altura)
    if df < h1 - 1e-9:
        raise ValueError(f"{sapata.nome}: a cota de apoio Df ({df:g} m) é menor que a altura da sapata ({h1:g} m)")
    if any(v.h > df for v in sapata.vigas_rigidez):                             # o que sai do terreno não ocupa lugar de solo
        sapata = replace(sapata, vigas_rigidez=[replace(v, h=min(v.h, df)) for v in sapata.vigas_rigidez if df > h1 + 1e-9])
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    areas = sum(abs(pg.area(list(secao_do_pilar(edificio, por_id[i], pavimento_id))))
                for i in sapata.pilares if i in por_id)
    return max(0.0, df * abs(pg.area(list(sapata.contorno))) - volume_da_sapata(edificio, pavimento_id, sapata)
               - max(0.0, df - h1) * areas)


def montar_corridas(valores: dict, pontos, nomes, edificio=None, pavimento_id: str = "") -> list:
    """As corridas do eixo clicado (`nomes`: um por corrida, no máximo um por trecho): três pontos em esquadro fazem
    uma corrida contínua em L (Eng. Rodrigo, 27/11/2026); senão, uma por trecho reto. Com «Carga das paredes do
    pavimento de cima», a carga fica a do modelo (None na sapata) e a largura calculada usa a maior das paredes
    sobre os trechos (`modelo.sapatas.carga_das_paredes_acima`). ValueError com o motivo."""
    pontos = [tuple(p) for p in pontos]
    das_paredes = bool(valores.get("das_paredes", False))
    calculada = valores.get("largura_calculada", True)

    def carga(trechos):
        if not das_paredes:
            return valores["carga_linear"]
        if edificio is None:
            raise ValueError("sem o modelo para ler as paredes de cima")
        qs = [carga_das_paredes_acima(edificio, pavimento_id, a, b, valores["largura_parede"]) for a, b in trechos]
        if any(q is None for q in qs):
            raise ValueError("sem parede no pavimento de cima sobre o eixo clicado (informe a carga)")
        return max(qs)

    def largura(q):
        if not calculada:
            return valores["largura"]
        from estructo.fundacoes.sapatas import corrida as cr
        dados = cr.DadosCorrida(q=float(q), bw=valores["largura_parede"], h=valores["altura"],
                                sigma_adm=valores["tensao_admissivel"], profundidade=valores["profundidade"])
        return max(cr.largura_minima(dados), valores["largura_parede"])

    def em_esquadro(a, b, c):
        u = (b[0] - a[0], b[1] - a[1])
        w = (c[0] - b[0], c[1] - b[1])
        n = (u[0] ** 2 + u[1] ** 2) ** 0.5 * (w[0] ** 2 + w[1] ** 2) ** 0.5
        return n > 1e-9 and abs(u[0] * w[0] + u[1] * w[1]) / n < 1e-6
    if len(pontos) == 3 and em_esquadro(*pontos):
        trechos = list(zip(pontos, pontos[1:]))
        q = carga(trechos)
        s = sapata_corrida_em_l(*pontos, valores["largura_parede"], q, valores["altura"], nomes[0],
                                   largura=largura(q), tensao_admissivel=valores["tensao_admissivel"],
                                   profundidade=valores["profundidade"])
        if das_paredes:
            s.carga_linear = None
        return [s]
    saida = []
    for (a, b), nome in zip(zip(pontos, pontos[1:]), nomes):
        q = carga([(a, b)])
        s = sapata_corrida(a, b, valores["largura_parede"], q, valores["altura"], nome, largura=largura(q),
                              tensao_admissivel=valores["tensao_admissivel"], profundidade=valores["profundidade"])
        if das_paredes:
            s.carga_linear = None
        saida.append(s)
    return saida
