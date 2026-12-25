"""Comandos de domínio dos comandos do modelador ligados na thread «Interface e funções» (15/11/2026). Sem Qt.

Cada função devolve uma `Diferenca` (o Ctrl+Z desfaz, o MCP chama pelo mesmo nome) ou recusa com `ComandoRecusado`.
As hipóteses de comportamento sem referência explícita do Eng. Rodrigo estão na D-392 (docs/duvidas/D-392.md).
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace
from typing import Iterable

from estructo.geometria import poligonos as pg
from estructo.modelo.comandos import (ComandoRecusado, Diferenca, _lados_da_viga, _sem_excecao_de_eixo,
                                      _soltar_cotas_das_vigas, alterar, localizar)

Ponto = tuple[float, float]


# --- utilitários de geometria ----------------------------------------------------------------------------------------
def _unitario(a: Ponto, b: Ponto) -> Ponto:
    c = math.dist(a, b)
    return ((b[0] - a[0]) / c, (b[1] - a[1]) / c)


def projetar_na_reta(p: Ponto, a: Ponto, b: Ponto) -> Ponto:
    """Pé da perpendicular de `p` à reta AB (reta inteira, não o segmento)."""
    ux, uy = _unitario(a, b)
    t = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
    return (a[0] + t * ux, a[1] + t * uy)


def intersecao_de_retas(a: Ponto, b: Ponto, c: Ponto, d: Ponto) -> Ponto | None:
    """Cruzamento das retas AB e CD; None se paralelas (até 1e-12 no produto vetorial dos unitários)."""
    ux, uy = _unitario(a, b)
    vx, vy = _unitario(c, d)
    den = ux * vy - uy * vx
    if abs(den) <= 1e-12:
        return None
    t = ((c[0] - a[0]) * vy - (c[1] - a[1]) * vx) / den
    return (a[0] + t * ux, a[1] + t * uy)


def levar_eixo_ao_cg(viga) -> None:
    """Viga lançada pela face (pedido do Eng. Rodrigo, 22/11/2026 21h25 Cuiabá): «o eixo da viga deve se manter no CG
    e não no ponto de inserção; os pontos de vinculação da viga também ficam no CG». A face só serve para lançar: a
    polilinha guardada passa a ser a do centroide (`eixo_no_centroide`, a mesma esquadria das faces) e o alinhamento
    volta a «Eixo», sem excentricidade. As faces não se movem. Vale para a viga nova, antes de criá-la."""
    from estructo.geometria.solidos import eixo_no_centroide
    if viga.alinhamento == "Eixo" and abs(viga.excentricidade) <= pg.TOL:
        return
    viga.pontos = [tuple(p) for p in eixo_no_centroide(viga.pontos, viga.b, viga.alinhamento, viga.excentricidade)]
    viga.alinhamento, viga.excentricidade = "Eixo", 0.0


def _trecho_mais_perto(pontos: list[Ponto], p: Ponto) -> tuple[int, Ponto, Ponto]:
    trechos = [(k, a, b) for k, (a, b) in enumerate(zip(pontos, pontos[1:])) if math.dist(a, b) > pg.TOL]
    if not trechos:
        raise ComandoRecusado("viga sem eixo")
    return min(trechos, key=lambda t: pg.distancia_ponto_segmento(p, t[1], t[2]))


def _viga(edificio, ident: str):
    tipo, pav_id, _i, viga = localizar(edificio, ident)
    if tipo != "Viga":
        raise ComandoRecusado(f"{getattr(viga, 'nome', ident)} não é uma viga")
    return pav_id, viga


# --- Vigas › Geometria ------------------------------------------------------------------------------------------------
def retificar_vigas(edificio, ids: Iterable[str], tolerancia: float) -> Diferenca:
    """Retificar pelos eixos (D-392, item 1): cada vértice do eixo da viga a até `tolerancia` (m) da reta de um eixo
    de locação vai para essa reta, pelo pé da perpendicular; perto de duas retas não paralelas, vai para o cruzamento
    delas. Vigas sem vértice perto de eixo ficam como estão; nenhuma mudando, recusa."""
    eixos = [(tuple(map(float, x.pontos[0])), tuple(map(float, x.pontos[1]))) for x in edificio.eixos
             if len(x.pontos) >= 2 and math.dist(x.pontos[0], x.pontos[1]) > pg.TOL]
    if not eixos:
        raise ComandoRecusado("o edifício não tem eixos de locação")
    alterados, nomes = [], []
    for ident in ids:
        try:
            pav_id, viga = _viga(edificio, ident)
        except ComandoRecusado:
            continue
        _sem_excecao_de_eixo(viga)          # revisor J.15i: exceção por ocorrência no eixo recusa
        novos = []
        for p in (tuple(map(float, q)) for q in viga.pontos):
            perto = sorted((math.dist(p, projetar_na_reta(p, a, b)), (a, b)) for a, b in eixos)
            perto = [r for d, r in perto if d <= tolerancia + 1e-12]
            q = p
            if len(perto) >= 2:
                cruz = next((c for c in (intersecao_de_retas(*perto[0], *outro) for outro in perto[1:]) if c), None)
                q = cruz if cruz is not None and math.dist(cruz, p) <= tolerancia * math.sqrt(2) + 1e-12 \
                    else projetar_na_reta(p, *perto[0])
            elif perto:
                q = projetar_na_reta(p, *perto[0])
            novos.append((round(q[0], 9), round(q[1], 9)))
        if any(math.dist(a, b) > 1e-9 for a, b in zip(novos, viga.pontos)):
            alterados.extend(alterar(edificio, ident, pontos=novos).alterados)
            alterados.extend(_soltar_cotas_das_vigas(edificio, pav_id, (ident,)))
            nomes.append(viga.nome)
    if not nomes:
        raise ComandoRecusado(f"nenhum vértice das vigas escolhidas a até {tolerancia * 100:.0f} cm de um eixo")
    return Diferenca(f"Retificar pelos eixos: {', '.join(nomes)}", edificio.id, alterados=tuple(alterados))


def mover_face(edificio, ident: str, ponto_face: Ponto, ponto_destino: Ponto) -> Diferenca:
    """Mover face (D-392, item 2): a face da viga mais perto do primeiro clique vai até a paralela que passa pelo
    segundo; a outra face fica parada. Mudam a largura b e a excentricidade (o alinhamento e o eixo ficam), na
    convenção de `comandos._lados_da_viga` (normal à esquerda do sentido do trecho clicado).
    PRE.6h (D-2927): no trecho com largura ou excentricidade própria muda só ele, com os vizinhos seguidos de faces iguais;
    na face da viga muda a viga, e os trechos de faces próprias ficam no lugar."""
    from estructo.modelo.trechos_viga import numero_de_trechos, secao_do_trecho, secoes_com_trecho
    pav_id, viga = _viga(edificio, ident)
    pontos = [tuple(map(float, q)) for q in viga.pontos]
    clicado, a, b = _trecho_mais_perto(pontos, ponto_face)
    ux, uy = _unitario(a, b)
    nx, ny = -uy, ux

    def normal(p):
        return (p[0] - a[0]) * nx + (p[1] - a[1]) * ny
    direita, esquerda = _lados_da_viga(viga, clicado)
    t_clique, t_alvo = normal(ponto_face), normal(ponto_destino)
    move_esquerda = abs(esquerda - t_clique) <= abs(direita - t_clique)
    if move_esquerda:
        esquerda = t_alvo
    else:
        direita = t_alvo
    largura = esquerda - direita
    if largura <= 0.01 - 1e-12:
        raise ComandoRecusado("a face passaria da outra face (largura menor que 1 cm)")
    if viga.alinhamento == "Face superior":
        exc = esquerda
    elif viga.alinhamento == "Face inferior":
        exc = direita
    else:
        exc = (esquerda + direita) / 2.0
    largura, exc = round(largura, 9), round(exc, 9)
    faces = [(t["b"], t["exc"]) for t in (secao_do_trecho(viga, i) for i in range(numero_de_trechos(viga)))]

    def iguais(x, y) -> bool:
        return abs(x[0] - y[0]) <= 1e-9 and abs(x[1] - y[1]) <= 1e-9
    if iguais((largura, exc), faces[clicado]):
        raise ComandoRecusado("a face já está nessa posição")
    nova, campos = copy.copy(viga), {}
    if iguais(faces[clicado], (viga.b, viga.excentricidade)):
        mudam = {i for i, f in enumerate(faces) if iguais(f, faces[clicado])}
        nova.b, nova.excentricidade = largura, exc
        campos = {"b": largura, "excentricidade": exc}
    else:
        inicio = fim = clicado
        while inicio > 0 and iguais(faces[inicio - 1], faces[clicado]):
            inicio -= 1
        while fim + 1 < len(faces) and iguais(faces[fim + 1], faces[clicado]):
            fim += 1
        mudam = set(range(inicio, fim + 1))
    for i, f in enumerate(faces):
        b_i, exc_i = (largura, exc) if i in mudam else f
        nova.secoes_trecho = secoes_com_trecho(nova, i, b=b_i, exc=exc_i)
    if nova.secoes_trecho != viga.secoes_trecho:
        campos["secoes_trecho"] = nova.secoes_trecho
    alterados = list(alterar(edificio, ident, **campos).alterados)
    return Diferenca(f"Mover face de {viga.nome} (b = {f'{largura * 100:.1f}'.replace('.', ',')} cm)", edificio.id,
                     alterados=tuple(alterados))


# --- Vigas › Ligações -------------------------------------------------------------------------------------------------
def ponta_mais_perto(viga, ponto: Ponto) -> str:
    """"inicio" ou "fim": a ponta do eixo da viga mais perto do ponto."""
    return "inicio" if math.dist(viga.pontos[0], ponto) <= math.dist(viga.pontos[-1], ponto) else "fim"


def pilar_na_ponta(edificio, pavimento_id: str, viga, ponta: str):
    """O pilar cujo contorno na planta contém a ponta da viga (ou None)."""
    from estructo import planta as pl
    p = tuple(map(float, viga.pontos[0 if ponta == "inicio" else -1]))
    for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum"):
        if f.tipo == "Pilar" and f.camada == "ativo" and any(
                len(c) >= 3 and pg.ponto_no_poligono(p, c) != pg.FORA for c in f.contornos):
            return f
    return None


def alternar_articulacao(edificio, ident: str, ponto: Ponto) -> Diferenca:
    """Articular extremos (D-392, item 3): a ponta da viga mais perto do clique alterna entre articulada (o padrão da
    viga apoiada em viga, D-30) e engastada (`engaste_inicio`/`engaste_fim`, que o pórtico e a grelha já leem). Ponta
    dentro de pilar recusa: a ligação viga-pilar é rígida e a articulação nela ainda não existe no modelo de análise."""
    pav_id, viga = _viga(edificio, ident)
    _sem_excecao_de_eixo(viga)
    if len(viga.pontos) < 2:
        raise ComandoRecusado("viga sem eixo")
    ponta = ponta_mais_perto(viga, ponto)
    pilar = pilar_na_ponta(edificio, pav_id, viga, ponta)
    if pilar is not None:
        raise ComandoRecusado(f"a ponta de {viga.nome} está no pilar {pilar.titulo}: a articulação viga-pilar ainda "
                              "não existe no modelo de análise (D-392)")
    campo = f"engaste_{ponta}"
    engastada = not getattr(viga, campo)
    texto = "engastada" if engastada else "articulada"
    lado = "inicial" if ponta == "inicio" else "final"
    return Diferenca(f"{viga.nome}: ponta {lado} {texto}", edificio.id,
                     alterados=alterar(edificio, ident, **{campo: engastada}).alterados)


def ligacao_forcada_com_pilar(edificio, viga_id: str, pilar_id: str, ponto_viga: Ponto) -> Diferenca:
    """Ligação forçada com pilar (D-392, item 4): a ponta da viga mais perto do primeiro clique vai, ao longo do
    trecho da ponta, até o pé da perpendicular do ponto de inserção do pilar na reta desse trecho. O pé tem de cair
    dentro do contorno do pilar (senão a reta da viga não passa pelo pilar e o comando recusa). Assim a viga passa a
    apoiar no pilar pela geometria, que é o que o pórtico e a grelha reconhecem."""
    from estructo import planta as pl
    pav_id, viga = _viga(edificio, viga_id)
    _sem_excecao_de_eixo(viga)
    tipo, _p, _i, pilar = localizar(edificio, pilar_id)
    if tipo != "Pilar":
        raise ComandoRecusado("o segundo clique precisa ser num pilar")
    pontos = [tuple(map(float, q)) for q in viga.pontos]
    if len(pontos) < 2:
        raise ComandoRecusado("viga sem eixo")
    ponta = ponta_mais_perto(viga, ponto_viga)
    a, b = (pontos[1], pontos[0]) if ponta == "inicio" else (pontos[-2], pontos[-1])
    alvo = projetar_na_reta((float(pilar.x), float(pilar.y)), a, b)
    figura = next((f for f in pl.figuras_da_planta(edificio, pav_id, "Nenhum")
                   if f.elemento_id == pilar_id and f.camada == "ativo"), None)
    if figura is None:
        raise ComandoRecusado(f"{pilar.nome} não aparece nesta planta")
    if not any(len(c) >= 3 and pg.ponto_no_poligono(alvo, c) != pg.FORA for c in figura.contornos):
        raise ComandoRecusado(f"a reta de {viga.nome} não passa pelo pilar {pilar.nome}")
    if ((alvo[0] - a[0]) * (b[0] - a[0]) + (alvo[1] - a[1]) * (b[1] - a[1])) <= 0:
        raise ComandoRecusado(f"o pilar {pilar.nome} fica atrás do trecho da ponta de {viga.nome}")
    alvo = (round(alvo[0], 9), round(alvo[1], 9))
    if ponta == "inicio":
        pontos[0] = alvo
    else:
        pontos[-1] = alvo
    alterados = list(alterar(edificio, viga_id, pontos=pontos).alterados)
    alterados.extend(_soltar_cotas_das_vigas(edificio, pav_id, (viga_id,)))
    return Diferenca(f"Ligação forçada de {viga.nome} com {pilar.nome}", edificio.id, alterados=tuple(alterados))


# --- Pilares ----------------------------------------------------------------------------------------------------------
def cruzamentos_de_eixos(edificio, janela: tuple[float, float, float, float] | None = None) -> list[Ponto]:
    """Pontos onde dois eixos de locação (segmentos) se cruzam, sem repetição (1 mm), em ordem de y e x. Com `janela`
    (x0, y0, x1, y1), só os de dentro dela («Vários em janela»)."""
    segs = [(tuple(map(float, x.pontos[0])), tuple(map(float, x.pontos[1]))) for x in edificio.eixos
            if len(x.pontos) >= 2 and math.dist(x.pontos[0], x.pontos[1]) > pg.TOL]
    achados: list[Ponto] = []
    for i, (a, b) in enumerate(segs):
        for c, d in segs[i + 1:]:
            p = intersecao_de_retas(a, b, c, d)
            if p is None or pg.distancia_ponto_segmento(p, a, b) > 1e-6 or pg.distancia_ponto_segmento(p, c, d) > 1e-6:
                continue
            p = (round(p[0], 6), round(p[1], 6))
            if janela is not None:
                x0, x1 = sorted((janela[0], janela[2]))
                y0, y1 = sorted((janela[1], janela[3]))
                if not (x0 - 1e-9 <= p[0] <= x1 + 1e-9 and y0 - 1e-9 <= p[1] <= y1 + 1e-9):
                    continue
            if all(math.dist(p, q) > 1e-3 for q in achados):
                achados.append(p)
    return sorted(achados, key=lambda q: (q[1], q[0]))


def pontos_sem_pilar(edificio, pavimento_id: str, pontos: Iterable[Ponto]) -> list[Ponto]:
    """Os pontos que não caem dentro de um pilar já desenhado na planta (o cruzamento que já tem pilar fica)."""
    from estructo import planta as pl
    pilares = [c for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum")
               if f.tipo == "Pilar" and f.camada == "ativo" for c in f.contornos if len(c) >= 3]
    return [p for p in pontos if all(pg.ponto_no_poligono(p, c) == pg.FORA for c in pilares)]


def secoes_por_planta(edificio, pilar_id: str, secoes: dict[str, tuple[float, float]]) -> Diferenca:
    """Seções por planta: b e h (m) do lance de cada pavimento dado (os outros ficam). Só seção retangular."""
    import copy
    tipo, _p, _i, pilar = localizar(edificio, pilar_id)
    if tipo != "Pilar":
        raise ComandoRecusado("escolha um pilar")
    lances = copy.deepcopy(pilar.lances)
    mudou = False
    for lance in lances:
        if lance.pavimento_id not in secoes:
            continue
        b, h = (float(v) for v in secoes[lance.pavimento_id])
        if not (b > 0 and h > 0):
            raise ComandoRecusado("b e h precisam ser maiores que zero")
        if lance.poligono is not None or lance.abas is not None:
            raise ComandoRecusado(f"{pilar.nome}: seção não retangular; altere pelo painel Propriedades")
        if abs(lance.b - b) > 1e-9 or abs(lance.h - h) > 1e-9:
            lance.b, lance.h, mudou = b, h, True
    if not mudou:
        raise ComandoRecusado("nenhuma seção mudou")
    return Diferenca(f"Seções por planta de {pilar.nome}", edificio.id,
                     alterados=alterar(edificio, pilar_id, lances=lances).alterados)


# --- Fundações --------------------------------------------------------------------------------------------------------
def fixar_cota_fundacao(edificio, ids: Iterable[str], cota: float, referencia: str = "topo") -> Diferenca:
    """Fixar cota de topo ou base (D-392, item 5): o desnível do topo de cada bloco, sapata ou tubulão escolhido passa a dar a
    cota absoluta pedida (m) no topo, ou na base (topo = base + altura). Convenção do domínio: topo = cota da planta −
    desnível (positivo para baixo)."""
    if referencia not in ("topo", "base"):
        raise ComandoRecusado("referência da cota: topo ou base")
    alterados, nomes = [], []
    for ident in ids:
        try:
            tipo, pav_id, _i, obj = localizar(edificio, ident)
        except ComandoRecusado:
            continue
        if tipo not in ("BlocoEstacas", "Sapata", "Tubulao"):
            continue
        pav = next(p for p in edificio.pavimentos if p.id == pav_id)
        topo = float(cota) + (float(obj.comprimento if tipo == "Tubulao" else obj.altura) if referencia == "base" else 0.0)
        desnivel = round(float(pav.cota) - topo, 9)
        if abs(desnivel - float(obj.desnivel_topo)) > 1e-9:
            alterados.extend(alterar(edificio, ident, desnivel_topo=desnivel).alterados)
            nomes.append(obj.nome)
    if not alterados:
        raise ComandoRecusado("escolha blocos, sapatas ou tubulões com cota diferente da pedida")
    return Diferenca(f"Fixar cota de {referencia}: {', '.join(nomes)}", edificio.id, alterados=tuple(alterados))


def inserir_estaca(edificio, bloco_id: str, ponto: Ponto, espacamento_min: float = 3.0,
                   folga_borda: float = 0.15) -> Diferenca:
    """Inserir estacas (D-392, item 6): uma estaca no ponto clicado (planta), com o diâmetro D das estacas que o bloco já
    tem. A cabeça inteira fica dentro do bloco, com o eixo a pelo menos D/2 + folga da borda, e o eixo a pelo menos
    `espacamento_min` × D dos das outras (os critérios `blocos_folga_borda` e `blocos_espacamento_min_d`, os mesmos da
    verificação do bloco). O bloco passa a arranjo personalizado (`arranjo` vazio); altura, armadura e verificações
    são refeitas pelo cálculo do bloco."""
    import copy
    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.modelo import blocos as bl
    tipo, _p, _i, bloco = localizar(edificio, bloco_id)
    if tipo != "BlocoEstacas":
        raise ComandoRecusado("escolha um bloco sobre estacas")
    if not bloco.estacas:
        raise ComandoRecusado(f"{bloco.nome} não tem estaca para dar o diâmetro")
    u, v = bl.para_local(bloco, ponto)
    if pg.ponto_no_poligono((u, v), bloco.contorno) != pg.DENTRO:
        raise ComandoRecusado(f"o ponto está fora do contorno de {bloco.nome}")
    d = float(bloco.estacas[0].diametro)
    lados = zip(bloco.contorno, bloco.contorno[1:] + bloco.contorno[:1])
    if min(pg.distancia_ponto_segmento((u, v), a, b) for a, b in lados) < d / 2 + folga_borda - 1e-9:
        raise ComandoRecusado(f"a estaca sai do bloco (eixo a menos de D/2 + {folga_borda * 100:.0f} cm da borda)"
                              .replace(".", ","))
    if any(math.dist((u, v), (e.x, e.y)) < espacamento_min * d - 1e-9 for e in bloco.estacas):
        raise ComandoRecusado(f"espaçamento menor que {espacamento_min:g} × D entre eixos de estacas".replace(".", ","))
    usados = {e.id for e in bloco.estacas}
    k = len(bloco.estacas) + 1
    while f"E{k}" in usados:
        k += 1
    estacas = copy.deepcopy(bloco.estacas) + [Estaca(f"E{k}", round(u, 9), round(v, 9), d)]
    return Diferenca(f"Inserir estaca E{k} em {bloco.nome}", edificio.id,
                     alterados=alterar(edificio, bloco_id, estacas=estacas, arranjo="").alterados)


def inserir_broca(edificio, pavimento_id: str, ponto: Ponto, diametro: float = 0.25, profundidade: float = 2.0,
                  nome: str = "") -> Diferenca:
    """BR.2 (Eng. Rodrigo, 09/12/2026): Fundações › Estaca broca. Uma broca (`Pilar` com `estaca_broca`, D-1400) sob a
    viga baldrame clicada na planta `pavimento_id`, centrada no eixo dela, com o diâmetro e a profundidade (do fundo da
    viga à ponta, D-1401) dados; ver `fundacoes.estacas.broca.nova`. Sem nome, o próximo «Pn» livre."""
    from estructo.fundacoes.estacas import broca
    if not nome:
        usados = {p.nome for p in edificio.pilares}
        k = len(edificio.pilares) + 1
        while f"P{k}" in usados:
            k += 1
        nome = f"P{k}"
    elif any(p.nome == nome for p in edificio.pilares):
        raise ComandoRecusado(f"já existe o pilar {nome}")
    try:
        pilar = broca.nova(edificio, pavimento_id, tuple(map(float, ponto)), diametro, profundidade, nome)
    except ValueError as erro:
        raise ComandoRecusado(str(erro)) from erro
    from estructo.modelo.comandos import criar
    dif = criar(edificio, pilar)
    return Diferenca(f"Inserir estaca broca {nome} ø{diametro * 100:g}", edificio.id, criados=dif.criados)


def _no_do_bloco(bloco, ref: str) -> bool:
    """`ref` cita uma estaca ou um pilar do bloco, ou um nó derivado deles (`<pilar>.k`, `S.<nó>`, `A.<nó>`,
    `<estaca>.M…`), na convenção de nomes de `bielas.montar`."""
    base = ref[2:] if ref[:2] in ("S.", "A.") else ref
    donos = [e.id for e in bloco.estacas] + list(bloco.pilares)
    return any(base == d or base.startswith(d + ".") for d in donos)


def editar_trelica_bloco(edificio, bloco_id: str, acao: str, de: str, para: str, tipo: str = "") -> Diferenca:
    """Q.5e: liga, desliga ou acrescenta barras da treliça (B3) do bloco. A operação entra no fim da lista
    `edicao_trelica` do bloco e vale em todas as combinações (`blocos.edicao_trelica`); os extremos são ids de estaca,
    de pilar (todos os nós dele no topo) ou de um nó da treliça. Desfazer tira a operação."""
    from estructo.fundacoes.blocos.edicao_trelica import EdicaoBarra
    tipo_el, _p, _i, bloco = localizar(edificio, bloco_id)
    if tipo_el != "BlocoEstacas":
        raise ComandoRecusado("escolha um bloco sobre estacas")
    try:
        e = EdicaoBarra(str(acao), str(de).strip(), str(para).strip(), str(tipo or ""))
    except ValueError as erro:
        raise ComandoRecusado(str(erro)) from erro
    fora = [r for r in (e.de, e.para) if not _no_do_bloco(bloco, r)]
    if fora:
        raise ComandoRecusado(f"{bloco.nome}: {', '.join(fora)} não é estaca, pilar nem nó da treliça deste bloco")
    lista = [dict(x) for x in bloco.edicao_trelica] + [e.para_dict()]
    return Diferenca(f"Treliça de {bloco.nome}: {e.descricao()}", edificio.id,
                     alterados=alterar(edificio, bloco_id, edicao_trelica=lista).alterados)


def remover_edicao_trelica(edificio, bloco_id: str, indice: int) -> Diferenca:
    """Q.8b4: tira a edição de posição `indice` (0 = a primeira) da lista do bloco; as outras continuam na ordem.
    Desfazer põe a edição de volta no mesmo lugar."""
    tipo_el, _p, _i, bloco = localizar(edificio, bloco_id)
    if tipo_el != "BlocoEstacas":
        raise ComandoRecusado("escolha um bloco sobre estacas")
    lista = [dict(x) for x in bloco.edicao_trelica]
    try:
        k = int(indice)
    except (TypeError, ValueError) as erro:
        raise ComandoRecusado(f"{bloco.nome}: diga a posição da edição a remover") from erro
    if not 0 <= k < len(lista):
        raise ComandoRecusado(f"{bloco.nome}: não há a edição {k + 1} da treliça (são {len(lista)})")
    from estructo.fundacoes.blocos.edicao_trelica import EdicaoBarra
    tirada = EdicaoBarra.de_dict(lista.pop(k))
    return Diferenca(f"Treliça de {bloco.nome}: remover «{tirada.descricao()}»", edificio.id,
                     alterados=alterar(edificio, bloco_id, edicao_trelica=lista).alterados)


def limpar_edicao_trelica(edificio, bloco_id: str) -> Diferenca:
    """Q.5e: volta à treliça automática do bloco (apaga todas as edições)."""
    tipo_el, _p, _i, bloco = localizar(edificio, bloco_id)
    if tipo_el != "BlocoEstacas":
        raise ComandoRecusado("escolha um bloco sobre estacas")
    if not bloco.edicao_trelica:
        raise ComandoRecusado(f"{bloco.nome}: a treliça já é a automática")
    return Diferenca(f"Treliça de {bloco.nome}: voltar à automática", edificio.id,
                     alterados=alterar(edificio, bloco_id, edicao_trelica=[]).alterados)


def sapatas_do_sapatacalc(edificio, pavimento_id: str, dados: dict) -> Diferenca:
    """Fundações › Importar de outros programas: o projeto do SapataCalc (JSON do app da família, `schema_version` 4)
    vira uma sapata na planta, sob os pilares do modelo com os mesmos nomes dos pilares do app (`columns[].id`), que
    precisam nascer nesta planta. Vêm B (x local), L (y local), h, o cobrimento, o fck, a profundidade e a tensão
    admissível (só no modo «Admissível»). A forma da sapata no SapataCalc (`footing.shape`) é a do perfil: «Retangular»
    é a reta (h0 = h, por definição do app) e «Trapezoidal» a chanfrada (h0 e folga do arquivo); a base em planta é
    B × L nas duas. A base do Estructo fica centrada no centroide das seções dos pilares (`sapata_sob_pilares`): sapata
    do app com os pilares fora do centro dela (excêntrica, de divisa) é recusada, para não entrar em outro lugar
    (D-392 item 7). O cálculo continua pelo SapataCalc dentro do Estructo."""
    from estructo.modelo.sapatas import sapata_sob_pilares
    sapata_app = dados.get("footing") if isinstance(dados, dict) else None
    colunas = dados.get("columns") if isinstance(dados, dict) else None
    if not isinstance(sapata_app, dict) or not isinstance(colunas, list) or not colunas:
        raise ComandoRecusado("o arquivo não é um projeto do SapataCalc (faltam a sapata ou os pilares)")
    forma = sapata_app.get("shape", "Retangular")
    if forma not in ("Retangular", "Trapezoidal"):
        raise ComandoRecusado(f"sapata «{forma}» do SapataCalc: forma desconhecida (Retangular ou Trapezoidal)")
    try:
        from estructo.fundacoes.sapatas.sapatacalc.geometry import outline
        secoes = [outline({"angle": 0.0, **c}) for c in colunas]
        areas = [abs(pg.area(q)) for q in secoes]
        cx = sum(pg.centroide(q)[0] * a for q, a in zip(secoes, areas)) / sum(areas)
        cy = sum(pg.centroide(q)[1] * a for q, a in zip(secoes, areas)) / sum(areas)
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as erro:
        raise ComandoRecusado(f"SapataCalc: pilares do arquivo incompletos ({erro})") from None
    if math.hypot(cx, cy) > 1e-3:
        raise ComandoRecusado(f"no SapataCalc os pilares estão fora do centro da sapata ({cx:.3f}; {cy:.3f}) m: "
                              "sapata excêntrica ou de divisa não é importada".replace(".", ","))
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado("planta inexistente")
    por_nome = {p.nome: p for p in edificio.pilares}
    faltam = [c.get("id") for c in colunas if c.get("id") not in por_nome]
    if faltam:
        raise ComandoRecusado(f"pilares do SapataCalc sem pilar de mesmo nome no modelo: {', '.join(map(str, faltam))}")
    ids = [por_nome[c["id"]].id for c in colunas]
    try:
        b, l, h = (float(sapata_app[k]) for k in ("B", "L", "h"))
        h0 = float(sapata_app["h0"]) if forma == "Trapezoidal" else h
        usados = {s.nome for s in pav.sapatas}
        k = len(pav.sapatas) + 1
        while f"S{k}" in usados:
            k += 1
        nome = f"S{k}"
        sapata = sapata_sob_pilares(edificio, pavimento_id, ids, "Associada" if len(ids) > 1 else "Isolada",
                                    aba=None, dimensoes=(b, l), altura=h, altura_borda=h0, nome=nome)
    except (KeyError, TypeError, ValueError) as erro:
        raise ComandoRecusado(f"SapataCalc: {erro}") from None
    if forma == "Trapezoidal" and sapata_app.get("folga") is not None:
        sapata.folga = float(sapata_app["folga"])
    if sapata_app.get("cover") is not None:
        sapata.cobrimento = float(sapata_app["cover"])
    if sapata_app.get("depth") is not None:
        sapata.profundidade = float(sapata_app["depth"])
    materiais = dados.get("materials") or {}
    if materiais.get("fck") is not None:
        sapata.fck = float(materiais["fck"])
    solo = dados.get("soil") or {}
    if solo.get("mode") == "Admissível" and solo.get("limit") is not None:
        sapata.tensao_admissivel = float(solo["limit"])
    from estructo.modelo.comandos import criar
    dif = criar(edificio, sapata, pavimento_id)
    return Diferenca(f"Importar {nome} do SapataCalc ({dados.get('name', '')})".replace(" ()", ""), edificio.id,
                     criados=dif.criados)


# --- Lajes (lote 4) ----------------------------------------------------------------------------------------------------
def _laje(edificio, ident: str):
    from estructo.modelo.elementos import Laje
    tipo, pav_id, _, obj = localizar(edificio, ident)
    if not isinstance(obj, Laje):
        raise ComandoRecusado(f"{getattr(obj, 'nome', ident)} não é laje")
    return pav_id, obj


def _retangulo(a: Ponto, b: Ponto) -> list[Ponto]:
    x0, x1 = sorted((float(a[0]), float(b[0])))
    y0, y1 = sorted((float(a[1]), float(b[1])))
    if x1 - x0 < 1e-3 or y1 - y0 < 1e-3:
        raise ComandoRecusado("os dois cantos precisam formar um retângulo (mais de 1 mm em cada lado)")
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _vazios_fora(laje, regiao: list[Ponto]) -> tuple[list, int]:
    """Os vazios da nervura cuja pegada não tem área comum com `regiao` (m²; acima de 1 mm²), e quantos saem."""
    from estructo.modelo.consultas_planta import AREA_MINIMA_INTERFERENCIA, area_comum
    from estructo.modelo.enchimentos import contorno_da_cubeta
    n = laje.nervura
    ficam = [v for v in n.vazios
             if area_comum(contorno_da_cubeta(n.forma, n.angulo, v), regiao) <= AREA_MINIMA_INTERFERENCIA]
    return ficam, len(n.vazios) - len(ficam)


def _laje_nervurada_com(edificio, laje_id: str, pontos: Iterable[Ponto], acao: str):
    import copy
    pav_id, laje = _laje(edificio, laje_id)
    if laje.nervura is None:
        raise ComandoRecusado(f"{laje.nome} não é nervurada nem treliçada: {acao} só em laje com fôrma")
    if any(pg.ponto_no_poligono(tuple(p), laje.contorno) == pg.FORA for p in pontos):
        raise ComandoRecusado(f"{acao}: fica fora da {laje.nome}")
    return pav_id, laje, copy.deepcopy(laje)


def inserir_capitel(edificio, laje_id: str, canto_a: Ponto, canto_b: Ponto) -> Diferenca:
    """Lajes › Capitéis: região maciça retangular (dois cantos) na laje nervurada, o CAPITEL do TQS (K.3d8c). Os
    vazios com pegada sobre o capitel saem (maciço). Pode encostar no contorno da laje, não sair dele."""
    import copy
    from estructo.modelo.comandos import Entrada
    capitel = _retangulo(canto_a, canto_b)
    pav_id, laje, depois = _laje_nervurada_com(edificio, laje_id, capitel, "o capitel")
    from estructo.modelo.consultas_planta import AREA_MINIMA_INTERFERENCIA, area_comum
    if pg.area(capitel) - area_comum(capitel, laje.contorno) > AREA_MINIMA_INTERFERENCIA or any(
            len(f) >= 3 and area_comum(capitel, f) > AREA_MINIMA_INTERFERENCIA for f in laje.furos):
        raise ComandoRecusado(f"o capitel: fica fora da {laje.nome} (laje não convexa ou furo)")
    depois.nervura.vazios, saem = _vazios_fora(laje, capitel)
    depois.nervura.capiteis.append(capitel)
    return Diferenca(f"Capitel em {laje.nome} ({saem} enchimento(s) a menos)", edificio.id,
                     alterados=(Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois),))


def inserir_capitel_poligonal(edificio, laje_id: str, pontos) -> Diferenca:
    """L.10n6 (D-505), Lajes › Capitel poligonal: região maciça de lados paralelos aos eixos da planta (L, T, U, cruz),
    pelos vértices na ordem. Os vazios com pegada sobre o capitel saem (maciço). Pode encostar no contorno da laje,
    não sair dele. Recusa lado inclinado (o capitel acompanha as nervuras) e polígono que se cruza."""
    import copy
    from estructo.modelo.comandos import Entrada
    from estructo.modelo.consultas_planta import AREA_MINIMA_INTERFERENCIA, area_comum
    pts = [(round(float(p[0]), 6), round(float(p[1]), 6)) for p in pontos]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    pts = [p for i, p in enumerate(pts) if p != pts[i - 1]]
    # tira os vértices no meio de um lado reto (três pontos alinhados)
    limpos = [p for i, p in enumerate(pts)
              if abs(pg._vetorial(pts[i - 1], p, pts[(i + 1) % len(pts)])) > 1e-9] if len(pts) >= 3 else pts
    if len(limpos) < 4:
        raise ComandoRecusado("o capitel poligonal precisa de quatro vértices ou mais")
    if any(abs(a[0] - b[0]) > 1e-4 and abs(a[1] - b[1]) > 1e-4 for a, b in zip(limpos, limpos[1:] + limpos[:1])):
        raise ComandoRecusado("o capitel: os lados acompanham as nervuras (paralelos aos eixos x e y)")
    if pg.problemas_poligono(limpos):
        raise ComandoRecusado("o capitel: polígono inválido (lados que se cruzam)")
    capitel = limpos if pg.area_assinada(limpos) > 0 else list(reversed(limpos))
    if any(math.dist(a, b) < 1e-3 for a, b in zip(capitel, capitel[1:] + capitel[:1])):
        raise ComandoRecusado("o capitel: lado com menos de 1 mm")
    pav_id, laje, depois = _laje_nervurada_com(edificio, laje_id, capitel, "o capitel")
    if pg.area(capitel) - area_comum(capitel, laje.contorno) > AREA_MINIMA_INTERFERENCIA or any(
            len(f) >= 3 and area_comum(capitel, f) > AREA_MINIMA_INTERFERENCIA for f in laje.furos):
        raise ComandoRecusado(f"o capitel: fica fora da {laje.nome} (laje não convexa ou furo)")
    depois.nervura.vazios, saem = _vazios_fora(laje, capitel)
    depois.nervura.capiteis.append(capitel)
    return Diferenca(f"Capitel poligonal em {laje.nome} ({saem} enchimento(s) a menos)", edificio.id,
                     alterados=(Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois),))


def inserir_nervura(edificio, laje_id: str, inicio: Ponto, fim: Ponto, largura: float = 0.002) -> Diferenca:
    """Lajes › Inserir nervuras: nervura maciça ao longo da linha (dois pontos dentro da laje); saem os vazios
    cortados pela linha (faixa de 2 mm em volta dela, para pegar só o que a linha atravessa). Recusa se a linha não
    corta vazio nenhum."""
    import copy
    from estructo.modelo.comandos import Entrada
    if math.dist(inicio, fim) < 1e-3:
        raise ComandoRecusado("a nervura precisa de dois pontos distintos")
    pav_id, laje, depois = _laje_nervurada_com(edificio, laje_id, (inicio, fim), "a nervura")
    ux, uy = _unitario(inicio, fim)
    nx, ny = -uy * largura / 2, ux * largura / 2
    faixa = [(inicio[0] + nx, inicio[1] + ny), (fim[0] + nx, fim[1] + ny), (fim[0] - nx, fim[1] - ny),
             (inicio[0] - nx, inicio[1] - ny)]
    depois.nervura.vazios, saem = _vazios_fora(laje, faixa)
    if not saem:
        raise ComandoRecusado("a linha não atravessa nenhum enchimento")
    return Diferenca(f"Nervura em {laje.nome} ({saem} enchimento(s) a menos)", edificio.id,
                     alterados=(Entrada(laje_id, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois),))


def copiar_forma_nervura(edificio, origem_id: str, destino_ids: Iterable[str]) -> Diferenca:
    """Lajes › Copiar formas de nervura: o destino fica com o tipo, a fôrma, a capa, o ângulo, o material de
    enchimento e os critérios de distribuição da origem; a espessura vira capa + altura da fôrma (D-99) e os vazios
    são redistribuídos no contorno do destino (`enchimentos.redistribuir`). Os capitéis do destino ficam; os grupos de
    vigotas justapostas saem (eram do arranjo antigo)."""
    import copy
    from estructo.modelo import enchimentos as en
    from estructo.modelo.comandos import Entrada
    from estructo.modelo.elementos import NervuraLaje
    _pav_o, origem = _laje(edificio, origem_id)
    if origem.nervura is None:
        raise ComandoRecusado(f"{origem.nome} não tem fôrma de nervura para copiar")
    if origem.nervura.painel is not None:
        raise ComandoRecusado(f"{origem.nome} é alveolar: use o comando «Laje alveolar» nas outras lajes")
    o = origem.nervura
    alterados = []
    for ident in dict.fromkeys(destino_ids):
        if ident == origem_id:
            continue
        pav_id, laje = _laje(edificio, ident)
        if len(laje.contorno) < 3:
            raise ComandoRecusado(f"{laje.nome}: laje sem contorno fechado")
        depois = copy.deepcopy(laje)
        depois.tipo = origem.tipo
        depois.espessura = round(o.capa + o.forma.altura, 9)
        depois.nervura = NervuraLaje(forma=copy.deepcopy(o.forma), capa=o.capa, angulo=o.angulo,
                                     peso_enchimento=o.peso_enchimento, vazios=[],
                                     capiteis=copy.deepcopy(laje.nervura.capiteis) if laje.nervura else [],
                                     distribuicao=copy.deepcopy(o.distribuicao))
        en.redistribuir(edificio, pav_id, depois)
        if depois.nervura.capiteis:
            for capitel in depois.nervura.capiteis:
                depois.nervura.vazios, _ = _vazios_fora(depois, capitel)
        alterados.append(Entrada(ident, "Laje", pav_id, antes=copy.deepcopy(laje), depois=depois))
    if not alterados:
        raise ComandoRecusado("escolha a laje de destino (diferente da de origem)")
    return Diferenca(f"Copiar a fôrma de {origem.nome} ({o.forma.nome}) para {len(alterados)} laje(s)", edificio.id,
                     alterados=tuple(alterados))


def lancar_radier(edificio, pavimento_id: str, canto_a: Ponto, canto_b: Ponto, espessura: float, nome: str) -> Diferenca:
    """Lajes › Radier (hipótese D-392, item 8): laje maciça retangular (dois cantos) na planta de fundação, com a
    espessura do critério. Recusa fora de planta de fundação e sobre laje existente. O apoio no solo (molas) é da
    análise, não deste comando."""
    from estructo.modelo.comandos import criar
    from estructo.modelo.consultas_planta import AREA_MINIMA_INTERFERENCIA, area_comum
    from estructo.modelo.elementos import Laje
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or pav.tipo != "Fundação":
        raise ComandoRecusado("o radier vai na planta de fundação")
    if not (isinstance(espessura, (int, float)) and math.isfinite(espessura) and espessura > 0):
        raise ComandoRecusado("a espessura do radier precisa ser maior que zero")
    contorno = _retangulo(canto_a, canto_b)
    for outra in pav.lajes:
        if len(outra.contorno) >= 3 and area_comum(contorno, outra.contorno) > AREA_MINIMA_INTERFERENCIA:
            raise ComandoRecusado(f"o radier ficaria sobre a {outra.nome}")
    return criar(edificio, Laje(nome, contorno=contorno, espessura=float(espessura)), pavimento_id)


# --- radier estaqueado (SE.5b) -------------------------------------------------------------------------------------------
def nomes_de_estacas(edificio, quantos: int) -> list[str]:
    """Os próximos «En» livres no edifício: os números das estacas dos blocos e os nomes das dos radiers já estão tomados, para a planta de locação
    e os resultados falarem da mesma estaca."""
    from estructo.desenho import locacao_estacas as le
    usados = {f"E{n}" for n in le.numeros_das_estacas(edificio).values()} | le.nomes_nos_radiers(edificio)
    saida, k = [], 1
    while len(saida) < quantos:
        if f"E{k}" not in usados:
            saida.append(f"E{k}")
        k += 1
    return saida


def com_aberturas(edificio, laje):
    """A laje com os shafts dela somados aos furos, para a posição das estacas."""
    outros = [[tuple(q) for q in a.contorno] for p in edificio.pavimentos for a in p.aberturas if a.laje_id == laje.id]
    return replace(laje, furos=[*laje.furos, *outros]) if outros else laje


def malha_de_estacas(laje, nx: int, ny: int, borda: float, diametro: float) -> list[Ponto]:
    """Os centros de `nx` × `ny` estacas igualmente espaçadas na caixa do radier, com as de fora a `borda` (m) dele, do eixo à face; uma só numa
    direção fica no meio. As que não cabem inteiras no concreto (radier em L, furo) saem."""
    if min(nx, ny) < 1:
        raise ComandoRecusado("informe ao menos uma estaca em cada direção")
    xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]

    def linha(a: float, b: float, n: int) -> list[float]:
        if n == 1:
            return [(a + b) / 2.0]
        if b - a - 2.0 * borda <= 0.0:
            raise ComandoRecusado("a distância à borda não cabe no radier")
        return [a + borda + k * (b - a - 2.0 * borda) / (n - 1) for k in range(n)]
    pontos = [(round(x, 4), round(y, 4)) for y in reversed(linha(min(ys), max(ys), ny)) for x in linha(min(xs), max(xs), nx)]
    aneis = [laje.contorno, *(f for f in laje.furos if len(f) > 2)]

    def cabe(p) -> bool:
        return (pg.ponto_no_poligono(p, laje.contorno) == pg.DENTRO and all(pg.ponto_no_poligono(p, f) == pg.FORA for f in aneis[1:])
                and min(pg.distancia_ponto_segmento(p, a, b) for c in aneis for a, b in zip(c, c[1:] + c[:1])) >= diametro / 2.0 - pg.TOL)
    return [p for p in pontos if cabe(p)]


def definir_estacas_radier(edificio, laje_id: str, estacas: list) -> Diferenca:
    """As estacas do radier passam a ser `estacas` (`EstacaRadier`). Recusa a que sai do concreto, encosta em outra ou repete o nome."""
    from estructo.modelo.elementos import EstacaRadier, problemas_das_estacas
    tipo, _p, _i, laje = localizar(edificio, laje_id)
    if tipo != "Laje":
        raise ComandoRecusado("escolha a laje do radier")
    estacas = [EstacaRadier(**e) if isinstance(e, dict) else e for e in estacas]
    nomes = [e.nome.strip() for e in estacas]
    repetido = next((n for n in nomes if not n or nomes.count(n) > 1), None)
    if repetido is not None:
        raise ComandoRecusado(f"há mais de uma estaca {repetido}" if repetido else "há estaca sem nome")
    from estructo.modelo import ERRO
    erro = next((p.mensagem for p in problemas_das_estacas(replace(com_aberturas(edificio, laje), estacas=estacas), "", laje.nome) if p.severidade == ERRO), None)
    if erro:
        raise ComandoRecusado(erro.rstrip("."))
    return Diferenca(f"Estacas do radier {laje.nome}: {len(estacas)}", edificio.id, alterados=alterar(edificio, laje_id, estacas=estacas).alterados)


def definir_vigas_rigidez(edificio, sapata_id: str, vigas: list) -> Diferenca:
    """SE.3f2: as vigas de rigidez da sapata passam a ser `vigas` (`VigaRigidez` ou os campos dela). Recusa nome vazio ou repetido e, no
    `alterar`, a viga que não cabe na sapata."""
    from estructo.modelo.elementos import VigaRigidez
    tipo, _p, _i, sapata = localizar(edificio, sapata_id)
    if tipo != "Sapata":
        raise ComandoRecusado("escolha a sapata")
    vigas = [VigaRigidez(**v) if isinstance(v, dict) else replace(v) for v in vigas]
    nomes = [v.nome.strip() for v in vigas]
    repetido = next((n for n in nomes if not n or nomes.count(n) > 1), None)
    if repetido is not None:
        raise ComandoRecusado(f"há mais de uma viga {repetido}" if repetido else "há viga sem nome")
    return Diferenca(f"Vigas de rigidez da sapata {sapata.nome}: {len(vigas)}", edificio.id, alterados=alterar(edificio, sapata_id, vigas_rigidez=vigas).alterados)


def inserir_estaca_radier(edificio, laje_id: str, ponto: Ponto, modelo=None) -> Diferenca:
    """Uma estaca no ponto clicado, com os dados de `modelo` (`EstacaRadier`), da última do radier ou, na primeira, os padrões."""
    from estructo.modelo.elementos import EstacaRadier, _novo_id
    tipo, _p, _i, laje = localizar(edificio, laje_id)
    if tipo != "Laje":
        raise ComandoRecusado("clique dentro de um radier")
    base = modelo or (laje.estacas[-1] if laje.estacas else EstacaRadier())
    [nome] = nomes_de_estacas(edificio, 1)
    nova = replace(base, id=_novo_id(), nome=nome, x=round(float(ponto[0]), 4), y=round(float(ponto[1]), 4))
    d = definir_estacas_radier(edificio, laje_id, [*laje.estacas, nova])
    return Diferenca(f"Inserir estaca {nome} no radier {laje.nome}", edificio.id, alterados=d.alterados)


# --- Interação solo-estrutura (SE.7b) ------------------------------------------------------------------------------------
def definir_sondagem(edificio, ids: Iterable[str], escolha: str) -> Diferenca:
    """A sondagem de várias fundações numa ação só: blocos, sapatas, tubulões e estacas de radier (pelo id da estaca). `escolha`: o id do furo, um
    critério de `interacao.perfis` ou "" (o do edifício)."""
    from estructo.fundacoes.interacao.perfis import CRITERIOS, ESCOLHIDA
    furos = {s.id: s.nome for pav in edificio.pavimentos for s in pav.sondagens}
    if escolha and (escolha == ESCOLHIDA or escolha not in (*CRITERIOS, *furos)):
        raise ComandoRecusado("a sondagem escolhida não existe no edifício")
    pedidos = set(ids)
    da_laje = {e.id: laje for pav in edificio.pavimentos for laje in pav.lajes for e in laje.estacas if e.id in pedidos}
    entradas = []
    for ident in sorted(pedidos - set(da_laje)):
        tipo, _p, _i, obj = localizar(edificio, ident)
        if tipo not in ("BlocoEstacas", "Sapata", "Tubulao"):
            raise ComandoRecusado(f"{obj.nome} não é uma fundação com sondagem própria")
        if obj.sondagem != escolha:
            entradas += alterar(edificio, ident, sondagem=escolha).alterados
    for laje in {laje.id: laje for laje in da_laje.values()}.values():
        if any(e.id in pedidos and e.sondagem != escolha for e in laje.estacas):
            entradas += alterar(edificio, laje.id, estacas=[replace(e, sondagem=escolha) if e.id in pedidos else e for e in laje.estacas]).alterados
    return Diferenca(f"Sondagem das fundações: {furos.get(escolha) or ('critério próprio' if escolha else 'critério do edifício')}", edificio.id,
                     alterados=tuple(entradas))


def definir_linha_da_camada(edificio, sondagem_id: str, camada: int, grandeza: str, linha: str) -> Diferenca:
    """A linha da tabela de coeficientes (`interacao.tabelas`) da camada de índice `camada` (0 = a de cima) do furo; "" volta ao NSPT.
    `grandeza`: a chave com o tipo de fundação, como «sapata.tensao» ou «estaca.capacidade»."""
    from estructo.fundacoes.interacao.tabelas import LINHAS, validas
    tipo, _p, _i, furo = localizar(edificio, sondagem_id)
    if tipo != "Sondagem" or not 0 <= camada < len(furo.camadas):
        raise ComandoRecusado("a camada da sondagem não existe")
    if grandeza not in LINHAS or (linha and linha not in LINHAS[grandeza]):
        raise ComandoRecusado(f"linha da tabela desconhecida: {linha or grandeza}")
    atual = furo.camadas[camada]
    if linha and not validas(atual.tipo, {grandeza: linha}):
        raise ComandoRecusado("a rocha não tem linha de Aoki e Velloso: a ponta segue os critérios da estaca em rocha")
    linhas = {g: v for g, v in {**atual.linhas, grandeza: linha}.items() if v}
    novas = [replace(c, linhas=linhas) if i == camada else c for i, c in enumerate(furo.camadas)]
    return Diferenca(f"Linha da tabela de coeficientes em {furo.nome}", edificio.id, alterados=alterar(edificio, sondagem_id, camadas=novas).alterados)


# --- Modelo (lote 5) ---------------------------------------------------------------------------------------------------
def editar_eixos(edificio, mudancas: dict[str, dict]) -> Diferenca:
    """Modelo › Editar eixos: nome e pontas (m) de vários eixos numa diferença só. A orientação gravada é refeita pelos
    pontos (""), como num eixo novo. Recusa nome vazio, nome repetido no edifício e eixo de comprimento zero."""
    import copy
    from estructo.modelo.comandos import Entrada
    atuais = {x.id: x for x in edificio.eixos}
    estranhos = set(mudancas) - set(atuais)
    if estranhos:
        raise ComandoRecusado(f"eixo {sorted(estranhos)[0]} não existe")
    novos = {i: (str(m.get("nome", atuais[i].nome)).strip(), m.get("pontos", atuais[i].pontos))
             for i, m in mudancas.items()}
    nomes = [novos[x.id][0] if x.id in novos else x.nome for x in edificio.eixos]
    for nome, pontos in novos.values():
        if not isinstance(nome, str) or not nome.strip():
            raise ComandoRecusado("o eixo precisa de nome")
        if nomes.count(nome) > 1:
            raise ComandoRecusado(f"já existe outro eixo {nome}")
        if len(pontos) != 2 or math.dist(*pontos) < 1e-3:
            raise ComandoRecusado(f"eixo {nome}: as duas pontas precisam ser distintas")
    alterados = []
    for ident, (nome, pontos) in novos.items():
        eixo = atuais[ident]
        pontos = [(float(p[0]), float(p[1])) for p in pontos]
        if nome == eixo.nome and pontos == list(eixo.pontos):
            continue
        depois = copy.deepcopy(eixo)
        depois.nome, depois.pontos = nome.strip(), pontos
        if pontos != list(eixo.pontos):
            depois.orientacao = ""
        alterados.append(Entrada(ident, "Eixo", "", antes=copy.deepcopy(eixo), depois=depois))
    if not alterados:
        raise ComandoRecusado("nenhum eixo mudou")
    return Diferenca(f"Editar {len(alterados)} eixo(s)", edificio.id, alterados=tuple(alterados))
