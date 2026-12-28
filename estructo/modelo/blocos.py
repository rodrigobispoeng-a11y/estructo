"""Q.2b: bloco sobre estacas no modelo (`elementos.BlocoEstacas`): geometria em planta, validação e conversão para o
contrato de cálculo da frente de blocos (`fundacoes.blocos.contrato.Bloco`). Sem Qt.

Sistema local do bloco (o do contrato): origem em `bloco.origem`, x local girado de `bloco.angulo` (rad,
anti-horário), z para cima e z = 0 no fundo do bloco. Ponto local (u, v) → planta: origem + R(θ)·(u, v).

Pilar no bloco (hipótese da D-216): o ponto de referência, onde os esforços do pilar chegam, é o centroide da seção do
pilar na planta do bloco; o polígono da seção vai em coordenadas locais em relação a esse ponto, já girado
(`rotacao` = 0), para servir a qualquer forma de pilar (retangular, L, U, circular, poligonal).
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

from estructo.geometria import poligonos as pg
from estructo.modelo import placas_de_base
from estructo.modelo.conjuntos_metalicos import perfis_do_pilar, pilares_da_fundacao

FYK_PADRAO = 500.0                       # MPa, CA-50 (NBR 7480), o aço das armaduras do edifício
ELEMENTO_COBRIMENTO = "em contato com o solo"   # linha da NBR 6118, tabela 7.2, usada para o bloco


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def para_planta(bloco, ponto) -> tuple[float, float]:
    """Ponto local (u, v) do bloco → planta."""
    c, s = math.cos(bloco.angulo), math.sin(bloco.angulo)
    u, v = ponto
    return (bloco.origem[0] + c * u - s * v, bloco.origem[1] + s * u + c * v)


def para_local(bloco, ponto) -> tuple[float, float]:
    """Ponto da planta → local (u, v) do bloco (rotação inversa)."""
    c, s = math.cos(bloco.angulo), math.sin(bloco.angulo)
    dx, dy = ponto[0] - bloco.origem[0], ponto[1] - bloco.origem[1]
    return (c * dx + s * dy, -s * dx + c * dy)


def contorno_na_planta(bloco) -> list[tuple[float, float]]:
    return [para_planta(bloco, p) for p in bloco.contorno]


def estacas_na_planta(bloco) -> list[tuple[Any, tuple[float, float]]]:
    """(estaca, centro da cabeça na planta) de cada estaca."""
    return [(e, para_planta(bloco, (e.x, e.y))) for e in bloco.estacas]


def cota_do_topo(bloco, cota_da_planta: float) -> float:
    """Topo do bloco: cota da planta menos o desnível (positivo para baixo, convenção do DFS)."""
    return cota_da_planta - float(bloco.desnivel_topo)


def secao_do_pilar(edificio, pilar, pavimento_id: str) -> list[tuple[float, float]]:
    """Seção do pilar na planta (a do lance da planta do bloco; sem lance, a do primeiro)."""
    from estructo.geometria.solidos import caixa_do_pilar
    lance = pilar.lance(pavimento_id) or (pilar.lances[0] if pilar.lances else None)
    if lance is None:
        raise ValueError(f"{pilar.nome}: pilar sem seção")
    return list(caixa_do_pilar(pilar, lance))


def secao_no_bloco(edificio, pilar, pavimento_id: str, bloco) -> list[tuple[float, float]]:
    """Seção (planta) por onde a carga do pilar entra no bloco: a do pilar (`secao_do_pilar`); no apoio na planta sobre
    o bloco (viga apoiada direto nele, sem pilar, D-1674), o pilar fictício do bloco no TQS (`dados_tqs["ficticio"]`
    = [?, Xpil, Ypil] cm, nos eixos do apoio), que é a seção com que o TQS dimensiona o bloco (BLOCO.LST da OBRA-4,
    BE2–BE4: «Xpil = 50,0 Ypil = 25,0» com o apoio de 70 × 70). Hipótese da D-1780: menor que a seção do apoio (que é
    o bloco inteiro), dá o fendilhamento maior; sem o fictício, a seção do apoio."""
    if getattr(pilar, "apoio_na_planta", False):
        fict = (getattr(bloco, "dados_tqs", None) or {}).get("ficticio") or ()
        if len(fict) >= 3 and _positivo(fict[1]) and _positivo(fict[2]):
            cx, cy = pg.centroide(secao_do_pilar(edificio, pilar, pavimento_id))
            bx, by = float(fict[1]) / 100.0, float(fict[2]) / 100.0
            c, s = math.cos(float(pilar.angulo)), math.sin(float(pilar.angulo))
            return [(cx + c * u - s * v, cy + s * u + c * v)
                    for u, v in ((-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2))]
    return secao_do_pilar(edificio, pilar, pavimento_id)


def pilares_no_bloco(edificio, pavimento_id: str, bloco) -> tuple:
    """`contrato.PilarNoBloco` de cada pilar do bloco (hipótese do cabeçalho, D-216)."""
    from estructo.fundacoes.blocos.contrato import PilarNoBloco
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    saida = []
    for ident in bloco.pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            raise ValueError(f"{bloco.nome}: pilar inexistente ({ident or 'vazio'})")
        secao = [para_local(bloco, q) for q in secao_no_bloco(edificio, pilar, pavimento_id, bloco)]
        cx, cy = pg.centroide(secao)
        saida.append(PilarNoBloco(pilar.id, cx, cy, tuple((u - cx, v - cy) for u, v in secao), 0.0,
                                  tuple(tuple((u - cx, v - cy) for u, v in (para_local(bloco, q) for q in c))
                                        for c in perfis_do_pilar(edificio, pilar, pavimento_id)),
                                  tuple(q.levar(lambda c, cx=cx, cy=cy: (para_local(bloco, c)[0] - cx, para_local(bloco, c)[1] - cy))
                                        for q in placas_de_base.do_pilar(edificio, pilar, bloco))))
    return tuple(saida)


def cobrimento_do_bloco(edificio, bloco) -> float:
    """m: o do bloco; senão o do usuário no edifício para "em contato com o solo"; senão o nominal da tabela 7.2 da
    NBR 6118 pela CAA e pela edição do edifício (`normas.durabilidade_6118`)."""
    if bloco.cobrimento is not None:
        return float(bloco.cobrimento)
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get(ELEMENTO_COBRIMENTO)
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    c = cobrimento_nominal(edificio.caa_projeto, ELEMENTO_COBRIMENTO, edificio.norma,
                           controle_rigoroso=edificio.controle_rigoroso)
    return c.valor / 1000.0


def altura_do_solo(bloco) -> float:
    """Q.4d (D-700): solo sobre o topo do bloco, m. `altura_solo` do modelo; None = o desnível do topo abaixo da planta
    (hipótese: o terreno na cota da planta da fundação); nunca negativa."""
    h = getattr(bloco, "altura_solo", None)
    if h is None:
        h = float(getattr(bloco, "desnivel_topo", 0.0) or 0.0)
    return max(0.0, float(h))


def para_contrato(edificio, pavimento_id: str, bloco, gama_solo: float = 0.0):
    """`contrato.Bloco` do bloco do modelo. As estacas são as mesmas instâncias (o modelo guarda o `contrato.Estaca`);
    o contorno vai em coordenadas locais; fck, fyk e cobrimento pelos padrões do edifício quando None. `gama_solo`
    (kN/m³, critério `blocos_gama_solo`): com ele, o solo sobre o topo entra no contrato (Q.4d, D-700); 0 = sem solo
    (desenho)."""
    from estructo.fundacoes.blocos.contrato import Bloco
    fck = float(bloco.fck) if bloco.fck is not None else float(edificio.fck_fundacoes)
    fyk = float(bloco.fyk) if bloco.fyk is not None else FYK_PADRAO
    from estructo.fundacoes.blocos.edicao_trelica import EdicaoBarra
    edicao = tuple(EdicaoBarra.de_dict(e) for e in (getattr(bloco, "edicao_trelica", None) or ()))
    return Bloco(bloco.id, tuple(tuple(p) for p in bloco.contorno), float(bloco.altura), tuple(bloco.estacas),
                 pilares_no_bloco(edificio, pavimento_id, bloco), float(bloco.embutimento), fck, fyk,
                 cobrimento_do_bloco(edificio, bloco), edicao_trelica=edicao,
                 solo=float(gama_solo) * altura_do_solo(bloco))


def validar_bloco(bloco, base: str, edificio=None, pavimento=None) -> list:
    """Q.2b: geometria, estacas, materiais e a ligação com os pilares (os pilares existem, nascem na planta do bloco e
    ficam dentro dele)."""
    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    nome = bloco.nome or "Bloco"
    origem_ok = (isinstance(bloco.origem, (tuple, list)) and len(bloco.origem) == 2
                 and all(_finito(c) for c in bloco.origem) and _finito(bloco.angulo))
    if not origem_ok:
        p.append(Problema(ERRO, f"{base}.origem", f"{nome}: origem ou ângulo inválidos."))
    contorno = bloco.contorno if isinstance(bloco.contorno, list) else []
    contorno_ok = (len(contorno) >= 3 and all(isinstance(q, (tuple, list)) and len(q) == 2
                                               and all(_finito(c) for c in q) for q in contorno))
    if contorno_ok:
        erros = pg.problemas_poligono(contorno)
        if erros:
            contorno_ok = False
            p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: contorno inválido ({erros[0]})."))
    else:
        p.append(Problema(ERRO, f"{base}.contorno", f"{nome}: o contorno precisa de pelo menos três pontos."))
    if not _positivo(bloco.altura):
        p.append(Problema(ERRO, f"{base}.altura", f"{nome}: altura deve ser número positivo."))
    elif not (_finito(bloco.embutimento) and 0.0 <= bloco.embutimento < bloco.altura):
        p.append(Problema(ERRO, f"{base}.embutimento", f"{nome}: embutimento das estacas deve ficar entre 0 e a altura "
                                                        "do bloco."))
    if not _finito(bloco.desnivel_topo):
        p.append(Problema(ERRO, f"{base}.desnivel_topo", f"{nome}: desnível do topo inválido."))
    h_solo = getattr(bloco, "altura_solo", None)
    if h_solo is not None and not (_finito(h_solo) and h_solo >= 0.0):
        p.append(Problema(ERRO, f"{base}.altura_solo", f"{nome}: altura de solo sobre o bloco deve ser zero ou "
                                                        "positiva."))
    mola = getattr(bloco, "mola_vertical", None)
    if mola is not None and not (_finito(mola) and mola > 0.0):
        p.append(Problema(ERRO, f"{base}.mola_vertical", f"{nome}: mola vertical do bloco no pórtico deve ser positiva "
                                                          "(vazio = bases pelos critérios)."))
    for campo, rotulo in (("fck", "fck"), ("fyk", "fyk"), ("cobrimento", "cobrimento")):
        valor = getattr(bloco, campo)
        if valor is not None and not _positivo(valor):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {rotulo} deve ser positivo (ou o do edifício)."))
    estacas = bloco.estacas if isinstance(bloco.estacas, list) else []
    if not estacas:
        p.append(Problema(ERRO, f"{base}.estacas", f"{nome}: bloco sem estacas."))
    ids = [getattr(e, "id", None) for e in estacas]
    if len(set(ids)) != len(ids):
        p.append(Problema(ERRO, f"{base}.estacas", f"{nome}: estacas com o mesmo nome."))
    for i, e in enumerate(estacas):
        be = f"{base}.estacas[{i}]"
        if not isinstance(e, Estaca):
            p.append(Problema(ERRO, be, f"{nome}: estaca inválida."))
            continue
        rotulo = f"{nome}, estaca {e.id}"
        if not (_finito(e.x) and _finito(e.y)):
            p.append(Problema(ERRO, f"{be}.x", f"{rotulo}: posição inválida."))
            continue
        if not _positivo(e.diametro):
            p.append(Problema(ERRO, f"{be}.diametro", f"{rotulo}: diâmetro deve ser positivo."))
        if not (_finito(e.inclinacao) and 0.0 <= e.inclinacao < 90.0 and _finito(e.azimute)):
            p.append(Problema(ERRO, f"{be}.inclinacao", f"{rotulo}: inclinação entre 0° e 90° e azimute finito."))
        for campo in ("comprimento", "modulo", "rigidez_axial", "adm_compressao", "adm_tracao"):
            valor = getattr(e, campo)
            if valor is not None and not _positivo(valor):
                p.append(Problema(ERRO, f"{be}.{campo}", f"{rotulo}: {campo.replace('_', ' ')} deve ser positivo."))
        if not (_finito(e.rigidez_transversal) and e.rigidez_transversal >= 0):
            p.append(Problema(ERRO, f"{be}.rigidez_transversal", f"{rotulo}: rigidez transversal deve ser ≥ 0."))
        kr, ka = getattr(e, "rigidez_rotacao", 0.0), getattr(e, "rigidez_acoplada", 0.0)   # Q.3b2
        if not (_finito(kr) and kr >= 0 and _finito(ka)):
            p.append(Problema(ERRO, f"{be}.rigidez_rotacao", f"{rotulo}: rigidez à rotação deve ser ≥ 0."))
        elif e.rigidez_transversal * kr < ka * ka - 1e-9 * max(1.0, ka * ka):
            p.append(Problema(ERRO, f"{be}.rigidez_acoplada", f"{rotulo}: rigidez da cabeça não é positiva "
                                                               "(kt·k_rot < k_acop²)."))
        if contorno_ok:
            onde = pg.ponto_no_poligono((e.x, e.y), contorno)
            if onde != pg.DENTRO:
                p.append(Problema(ERRO, f"{be}.x", f"{rotulo}: a cabeça da estaca fica fora do bloco."))
            elif _positivo(e.diametro) and min(pg.distancia_ponto_segmento((e.x, e.y), a, b)
                                               for a, b in zip(contorno, contorno[1:] + contorno[:1])) < e.diametro / 2:
                p.append(Problema(AVISO, f"{be}.x", f"{rotulo}: a estaca sai do contorno do bloco."))
    pilares = bloco.pilares if isinstance(bloco.pilares, list) else None
    if pilares is None or not all(isinstance(i, str) for i in pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilares inválidos."))
        return p
    if len(set(pilares)) != len(pilares):
        p.append(Problema(ERRO, f"{base}.pilares", f"{nome}: pilar repetido."))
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
                secao = [para_local(bloco, q) for q in secao_no_bloco(edificio, pilar, pavimento.id, bloco)]
            except (TypeError, ValueError, ZeroDivisionError, IndexError):
                continue
            if any(pg.ponto_no_poligono(q, contorno) == pg.FORA for q in secao):
                p.append(Problema(AVISO, f"{base}.pilares", f"{nome}: a seção do pilar {pilar.nome} sai do bloco."))
    return p


# ------------------------------------------------------------------------------------------------- Q.2b2 lançamento
ALTURA_MINIMA = 0.40          # m, hipótese D-245 (menor altura que o lançamento propõe)
PASSO_ALTURA = 0.05           # m, a altura proposta sobe de 5 em 5 cm


def centro_dos_pilares(secoes) -> tuple[float, float]:
    """Centroide da reunião das seções dos pilares (média das áreas), hipótese D-245: sem cargas no modelo, o
    estaqueamento fica sob o centro geométrico dos pilares; com o processamento, o centro das cargas permanentes
    (Q.4d)."""
    areas = [abs(pg.area(s)) for s in secoes]
    cs = [pg.centroide(s) for s in secoes]
    a = sum(areas)
    return (sum(c[0] * w for c, w in zip(cs, areas)) / a, sum(c[1] * w for c, w in zip(cs, areas)) / a)


def angulo_dos_pilares(pilares, secoes) -> float:
    """Eixo x do bloco (rad): um pilar → o do pilar; vários → a direção entre os dois centroides mais afastados,
    levada a (−90°, 90°] (D-245)."""
    if len(pilares) == 1:
        return float(pilares[0].angulo)
    cs = [pg.centroide(s) for s in secoes]
    a, b = max(((p, q) for i, p in enumerate(cs) for q in cs[i + 1:]), key=lambda pq: math.dist(*pq))
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    if ang <= -math.pi / 2 + 1e-12:
        ang += math.pi
    elif ang > math.pi / 2 + 1e-12:
        ang -= math.pi
    return ang


def altura_rigida(estacas, secoes_locais, contorno=None) -> float:
    """Menor altura que deixa o bloco rígido pela hipótese conservadora da D-211 (em aberto; 22.7.1 remete à 22.6.1),
    o maior dos dois critérios: por estaca, h ≥ 2·c/3, com c a distância do eixo da estaca à face mais próxima dos
    pilares (estaca dentro da seção: c = 0); e por direção x e y do bloco, h ≥ (a − ap)/3, com a a dimensão do
    contorno e ap a menor dimensão dos pilares nessa direção (a menor dá o maior valor). Arredondada para cima de 5 em
    5 cm, no mínimo 0,40 m (D-245)."""
    c = 0.0
    for e in estacas:
        dist = []
        for s in secoes_locais:
            if pg.ponto_no_poligono((e.x, e.y), s) != pg.FORA:
                dist.append(0.0)
            else:
                dist.append(min(pg.distancia_ponto_segmento((e.x, e.y), a, b) for a, b in zip(s, s[1:] + s[:1])))
        c = max(c, min(dist))
    h = 2.0 * c / 3.0
    if contorno:
        for k in (0, 1):
            a = max(q[k] for q in contorno) - min(q[k] for q in contorno)
            ap = min(max(q[k] for q in s) - min(q[k] for q in s) for s in secoes_locais)
            h = max(h, (a - ap) / 3.0)
    return max(ALTURA_MINIMA, math.ceil(h / PASSO_ALTURA - 1e-9) * PASSO_ALTURA)

def altura_bielas(estacas, secoes_locais, d_linha: float, beta: float = 0.85, tg: float = 0.57) -> float:
    """D-247 (opção A3 do `docs/blocos/ESTUDO-D-247.md`, padrões provisórios até a rodada de testes): menor altura em
    que toda biela de um nó do pilar até uma estaca fica com tg θ ≥ `tg` (NBR 6118:2023, 22.3.1; o alvo é critério).
    Com todos os nós ligados a todas as estacas, a parte vertical da treliça é um problema de transporte com origens e
    destinos positivos, que sempre tem solução só com bielas comprimidas, para qualquer momento.

    Forma fechada, sem resolver a treliça: os nós do pilar são os centroides das sub-regiões da seção
    (`geometria.dividir_secao`, D-204; na treliça eles andam com a tensão, aqui ficam na geometria), na cota
    d' + β·d; D_max é a maior distância em planta de um nó a uma estaca; h = d' + tg·D_max/β. Estaca com o eixo dentro
    da seção do pilar fica de fora: recebe a carga direta (D-247, opção C2). Com vários pilares, cada pilar alcança as
    estacas mais próximas dele que dos outros (hipótese provisória, opção A4 do estudo). Sem estaca a alcançar: 0."""
    from estructo.fundacoes.blocos.geometria import dividir_secao
    cent = [pg.centroide(s) for s in secoes_locais]
    dmax = 0.0
    for k, s in enumerate(secoes_locais):
        nos = [pg.centroide(r) for r in dividir_secao(list(s)) if len(r) >= 3 and abs(pg.area(r)) > 1e-12]
        for e in estacas:
            if pg.ponto_no_poligono((e.x, e.y), s) != pg.FORA:
                continue
            dist = [math.dist((e.x, e.y), c) for c in cent]
            if dist[k] > min(dist) + 1e-9:
                continue
            dmax = max(dmax, max(math.dist((e.x, e.y), q) for q in nos))
    return 0.0 if dmax == 0.0 else d_linha + tg * dmax / beta


def altura_automatica(estacas, secoes_locais, contorno, d_linha: float, beta: float = 0.85,
                      tg: float = 0.57) -> float:
    """Altura proposta no lançamento (D-247, recomendação b): a maior entre a do bloco rígido (`altura_rigida`, D-211)
    e a das bielas (`altura_bielas`), arredondada para cima de 5 em 5 cm, no mínimo 0,40 m (D-245)."""
    h = max(altura_rigida(estacas, secoes_locais, contorno), altura_bielas(estacas, secoes_locais, d_linha, beta, tg))
    return max(ALTURA_MINIMA, math.ceil(h / PASSO_ALTURA - 1e-9) * PASSO_ALTURA)


def bloco_sob_pilares(edificio, pavimento_id: str, ids_pilares, arranjo, diametro: float, nome: str = "B1",
                      altura: float | None = None, fator: float | None = None, folga: float | None = None,
                      embutimento: float = 0.05, criterios=None, origem=None, angulo: float | None = None):
    """Q.2b2: bloco do arranjo padrão (`fundacoes.blocos.arranjos`) sob um ou vários pilares que nascem na planta.
    Origem no centro dos pilares e eixo x pelo `angulo_dos_pilares`; estacas no espaçamento do critério (padrão 3·D,
    D-242) e contorno a D/2 + folga dos eixos. Se a seção de algum pilar sair desse contorno, o contorno passa a ser o
    retângulo que envolve o das estacas e as seções afastadas da folga (D-245). Altura: a informada ou a
    `altura_automatica` (D-211 e ângulo das bielas, D-247). Espaçamento e folga: os informados; senão os de
    `criterios` (`ParametrosBlocos`, valores efetivos
    do projeto); senão os padrões do catálogo. As escolhas (arranjo, espaçamento, folga, altura automática) ficam
    gravadas no bloco para a edição (Q.2b3)."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo.elementos import BlocoEstacas
    if not ids_pilares:
        raise ValueError("escolha ao menos um pilar")
    if not _positivo(diametro):
        raise ValueError("diâmetro da estaca deve ser positivo")
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    pilares = []
    for ident in ids_pilares:
        p = por_id.get(ident)
        if p is None:
            raise ValueError(f"pilar inexistente ({ident})")
        if p.nasce_pavimento_id != pavimento_id:
            raise ValueError(f"o pilar {p.nome} não nasce nesta planta")
        pilares.append(p)
    crit = parametros() if criterios is None else criterios
    fator = crit.espacamento_min_d if fator is None else fator
    folga = crit.folga_borda if folga is None else folga
    secoes = [secao_do_pilar(edificio, p, pavimento_id) for p in pilares]
    # Q.2b3: na edição de um bloco já lançado, a posição e o ângulo dele ficam (o usuário pode tê-lo arrastado ou girado)
    origem = centro_dos_pilares(secoes) if origem is None else (float(origem[0]), float(origem[1]))
    angulo = angulo_dos_pilares(pilares, secoes) if angulo is None else float(angulo)
    bloco = BlocoEstacas(nome=nome, origem=origem, angulo=angulo,
                         pilares=[p.id for p in pilares], embutimento=embutimento)
    locais = [[para_local(bloco, q) for q in s] for s in secoes]
    pts = arranjo.coordenadas(diametro, fator)
    if arranjo.tipo == ar.LIVRE:                     # Q.9j: posições do usuário, contorno pela D-483
        erros = ar.problemas_livre(pts, diametro)
        if erros:
            raise ValueError(erros[0])
        contorno = [tuple(q) for q in ar.contorno_livre(pts, diametro, folga, arranjo.contorno)]
    else:
        contorno = [tuple(q) for q in ar.contorno(pts, diametro, folga)]
    if any(pg.ponto_no_poligono(q, contorno) == pg.FORA for s in locais for q in s):
        xs = [q[0] for q in contorno] + [q[0] + k * folga for sec in locais for q in sec for k in (-1, 1)]
        ys = [q[1] for q in contorno] + [q[1] + k * folga for sec in locais for q in sec for k in (-1, 1)]
        contorno = [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
    bloco.contorno = [(float(x), float(y)) for x, y in contorno]
    bloco.estacas = [Estaca(f"E{i}", float(x), float(y), float(diametro)) for i, (x, y) in enumerate(pts, 1)]
    if altura is not None:
        bloco.altura = float(altura)
    else:
        # D-247 (b): maior entre o bloco rígido (D-211) e o ângulo das bielas; d' pelo critério da bitola (D-202)
        d_linha = max(cobrimento_do_bloco(edificio, bloco), embutimento) + crit.phi_d_linha / 2000.0
        # o alvo nunca fica abaixo do tg θ mínimo da treliça, senão a altura não garante as bielas na faixa
        bloco.altura = altura_automatica(bloco.estacas, locais, bloco.contorno, d_linha, crit.beta,
                                         max(crit.tg_altura, crit.tg_min))
    bloco.arranjo, bloco.espacamento_d, bloco.folga_borda = arranjo.nome, float(fator), float(folga)
    bloco.forma_contorno = arranjo.contorno if arranjo.tipo == ar.LIVRE else ""
    bloco.altura_automatica = altura is None
    if bloco.altura <= embutimento:
        raise ValueError("altura do bloco deve passar do embutimento das estacas")
    return bloco


def manter_dados_das_estacas(novas, antigas) -> list:
    """Edição de um bloco lançado: as estacas `novas` (só posição e diâmetro, de `bloco_sob_pilares`) com os dados que as
    `antigas` traziam (comprimento, inclinação, rigidezes, cargas admissíveis e seção), que a janela não mostra. Com o
    mesmo número de estacas, cada uma herda da de mesma ordem; com outro número, vale o que era igual em todas. Outro
    diâmetro é outra estaca: ficam só o comprimento, o módulo do fuste e a inclinação."""
    if not antigas:
        return list(novas)
    campos = ["inclinacao", "azimute", "comprimento", "modulo"]
    if all(abs(n.diametro - a.diametro) < 1e-9 for n in novas for a in antigas):
        campos += ["rigidez_axial", "rigidez_transversal", "rigidez_rotacao", "rigidez_acoplada", "adm_compressao",
                   "adm_tracao", "secao"]
    if len(novas) == len(antigas):
        return [replace(n, **{c: getattr(a, c) for c in campos}) for n, a in zip(novas, antigas)]
    comuns = {c: getattr(antigas[0], c) for c in campos
              if all(getattr(a, c) == getattr(antigas[0], c) for a in antigas)}
    return [replace(n, **comuns) for n in novas]


def _distancia_ao_segmento(p, a, b) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = 0.0 if dx * dx + dy * dy == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def parametros_do_bloco(bloco) -> dict:
    """As escolhas da janela (`_parametros_do_bloco`) e a altura de solo sobre o bloco (Q.4d; None = pelo DFS)."""
    v = _parametros_do_bloco(bloco)
    v["altura_solo"] = getattr(bloco, "altura_solo", None)
    return v


def _parametros_do_bloco(bloco) -> dict:
    """Q.2b3: as escolhas da janela de lançamento que reproduzem um bloco lançado (para editá-lo): as guardadas no
    lançamento; num bloco sem elas (arquivo antigo), inferidas: número de estacas,
    arranjo do catálogo cujas posições coincidem com as do bloco (senão o primeiro do número), diâmetro, espaçamento em
    diâmetros (menor distância entre eixos / D) e folga de borda (menor distância de um eixo ao contorno − D/2, que só
    vale com o contorno do arranjo, sem o alargamento da D-245). Altura do bloco antigo: a dele (informada)."""
    from estructo.fundacoes.blocos import arranjos as ar
    n = len(bloco.estacas)
    if bloco.arranjo == ar.NOME_LIVRE and bloco.folga_borda is not None and bloco.estacas:
        # Q.9j: o bloco livre volta com as posições dele
        return {"n": ar.NOME_LIVRE, "arranjo": ar.NOME_LIVRE, "diametro": float(bloco.estacas[0].diametro),
                "espacamento": float(bloco.espacamento_d if bloco.espacamento_d is not None else ar.ESPACAMENTO_MIN_D),
                "folga": float(bloco.folga_borda), "estacas": [(float(e.x), float(e.y)) for e in bloco.estacas],
                "contorno": bloco.forma_contorno or ar.CONTORNO_POLIGONAL,
                "altura": None if bloco.altura_automatica else float(bloco.altura)}
    if bloco.arranjo and bloco.espacamento_d is not None and bloco.folga_borda is not None and bloco.estacas:
        # as escolhas guardadas no lançamento (a inferência abaixo erra a folga quando o contorno foi alargado pelas
        # seções dos pilares, D-245)
        return {"n": n, "arranjo": bloco.arranjo, "diametro": float(bloco.estacas[0].diametro),
                "espacamento": float(bloco.espacamento_d), "folga": float(bloco.folga_borda),
                "altura": None if bloco.altura_automatica else float(bloco.altura)}
    if not bloco.estacas:
        raise ValueError(f"{bloco.nome}: bloco sem estacas")
    d = float(bloco.estacas[0].diametro)
    pts = [(float(k.x), float(k.y)) for k in bloco.estacas]
    menor = min((math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:]), default=None)
    fator = menor / d if menor else ar.ESPACAMENTO_MIN_D
    ctn = list(bloco.contorno)
    folga = min(_distancia_ao_segmento(q, ctn[i], ctn[(i + 1) % len(ctn)]) for q in pts for i in range(len(ctn))) - d / 2
    alvo = sorted((round(x, 6), round(y, 6)) for x, y in pts)
    nome = next((a.nome for a in ar.CATALOGO.get(n, ())
                 if sorted((round(x, 6), round(y, 6)) for x, y in a.coordenadas(d, fator)) == alvo), None)
    if nome is None:
        # Q.9j: posições fora do catálogo (estaca inserida, bloco importado) editam como bloco livre, sem perdê-las;
        # contorno retangular se o do bloco for o retângulo das estacas, senão o poligonal
        retangulo = len(ctn) == 4 and {(round(x, 6), round(y, 6)) for x, y in ctn} == {
            (round(x, 6), round(y, 6)) for x, y in ar.contorno_livre(pts, d, max(folga, 0.0), ar.CONTORNO_RETANGULAR)}
        return {"n": ar.NOME_LIVRE, "arranjo": ar.NOME_LIVRE, "diametro": d, "espacamento": round(fator, 4),
                "folga": round(max(folga, 0.0), 4), "estacas": pts,
                "contorno": ar.CONTORNO_RETANGULAR if retangulo else ar.CONTORNO_POLIGONAL,
                "altura": float(bloco.altura)}
    return {"n": n, "arranjo": nome, "diametro": d, "espacamento": round(fator, 4), "folga": round(max(folga, 0.0), 4),
            "altura": float(bloco.altura)}
