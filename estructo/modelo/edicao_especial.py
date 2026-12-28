"""IU.TM2 (25/12/2026, Eng. Rodrigo: «crie ferramentas iguais aos do tekla para modelagem»): dividir em partes, ajustar a
ponta, cortar e copiar para outros pavimentos. Vigas e barras metálicas; sem Qt.

Como no Tekla: «ajustar a ponta» leva a ponta mais perto até a linha ou até a outra peça, encurtando ou estendendo; «cortar»
tira o pedaço que fica do lado indicado da linha ou dentro do contorno, e a peça cortada no meio vira duas. A laje não se
corta por aqui: o contorno dela é o das vigas (a abertura faz o recorte).

Cada função devolve uma `Diferenca` só (um Ctrl+Z). As etapas rodam numa cópia rasa da planta: `comandos.aplicar` troca o
valor dos campos e nunca o muda por dentro, então o modelo aberto não é tocado.
"""
from __future__ import annotations

import copy
import math
import re
from collections.abc import Callable, Iterable
from types import SimpleNamespace

from estructo.geometria import poligonos as pg
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import flambagem
from estructo.modelo import ligacoes_dos_pedacos as lp
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.perfis_metalicos import U_DOBRADO, UE_DOBRADO, invertido, medidas_do_variavel, nome_variavel, perfil

Intervalo = tuple[float, float]
TOL = 1e-6                                       # m
MINIMO = 0.05                                    # m: pedaço menor que isto não fica
ATRAVESSADA = 0.87                               # cosseno: a peça que corre junto da terça não é apoio dela (D-3320)
NO_APOIO = 0.05                                  # m: o transpasse a até isto do eixo do apoio é o dele, como na verificação
PARALELAS = 1e-6                                 # seno do ângulo entre as direções
MAXIMO_DE_PARTES = 200


# --- a cópia de trabalho ----------------------------------------------------------------------------------------------
def _rasa(edificio, pavimento_id: str):
    """O edifício com a planta `pavimento_id` trocada por outra com cópias rasas dos elementos, para compor comandos."""
    leve = copy.copy(edificio)
    leve.pavimentos = [_planta_rasa(p) if p.id == pavimento_id else p for p in edificio.pavimentos]
    return leve


def _planta_rasa(pav):
    nova = copy.copy(pav)
    for lista in {n for t, n in cm.LISTAS.items() if t not in cm.DO_EDIFICIO}:
        setattr(nova, lista, [copy.copy(o) for o in getattr(pav, lista)])
    return nova


def _diferenca(antes, depois, pavimento_id: str, descricao: str) -> cm.Diferenca:
    """A diferença só desta planta (comparar o edifício inteiro montaria os documentos guardados)."""
    def so(e):
        return SimpleNamespace(id=e.id, pavimentos=[p for p in e.pavimentos if p.id == pavimento_id],
                               **{cm.LISTAS[t]: [] for t in cm.DO_EDIFICIO})
    return cm.diferenca_entre(so(antes), so(depois), descricao)


def _somar(edificio, descricao: str, difs: list) -> cm.Diferenca:
    return cm.Diferenca(descricao, edificio.id, criados=tuple(e for d in difs for e in d.criados),
                        alterados=tuple(e for d in difs for e in d.alterados),
                        apagados=tuple(e for d in difs for e in d.apagados))


def _separar(edificio, ids: Iterable[str]) -> tuple[dict[str, list], list]:
    """As vigas por planta e as barras entre os elementos dados; os outros tipos ficam de fora."""
    vigas: dict[str, list] = {}
    barras = []
    for ident in dict.fromkeys(ids):
        try:
            tipo, pav_id, _i, objeto = cm.localizar(edificio, ident)
        except cm.ComandoRecusado:                       # cubeta, carga ou marca: não é peça
            continue
        if tipo == "Viga":
            vigas.setdefault(pav_id, []).append(objeto)
        elif tipo == "BarraMetalica":
            barras.append(objeto)
    if not (vigas or barras):
        raise cm.ComandoRecusado("escolha antes as vigas ou as barras metálicas")
    return vigas, barras


def _livre_de_macro(edificio, barra) -> None:
    from estructo.modelo import conjuntos_metalicos as cjm
    if (macro := cjm.da_barra(edificio, barra.id)) is not None:
        raise cm.ComandoRecusado(f"{barra.nome} é da macro {macro.nome}, que a refaria inteira: solte a macro antes")


def _reta(barra) -> None:
    """AS.4c: a flecha é a da corda inteira; noutra corda o raio seria outro."""
    if barra.flecha:
        raise cm.ComandoRecusado(f"{barra.nome} é um perfil curvo: mude as pontas dele pelos nós, ou a flecha nas propriedades")


def _perfil_do_trecho(barra, s0: float, s1: float) -> str:
    """MET.42c: no trecho da barra de altura variável, o perfil com as alturas que ela tem ali; nos outros, o mesmo. O quanto o perfil passa das pontas
    da linha entra na conta."""
    medidas = medidas_do_variavel(barra.perfil)
    if not medidas:
        return barra.perfil
    h0, h1, *resto = medidas
    a, b = (0.0 if s0 <= TOL else bm.fracao(barra, s0)), (1.0 if s1 >= barra.comprimento - TOL else bm.fracao(barra, s1))
    try:
        return nome_variavel(h0 + (h1 - h0) * a, h0 + (h1 - h0) * b, *resto)
    except ValueError as erro:
        raise cm.ComandoRecusado(f"{barra.nome}: {erro}") from None


def _mudar_barra(edificio, barra, **campos) -> cm.Diferenca:
    _livre_de_macro(edificio, barra)
    return cm.alterar(edificio, barra.id, **campos)


# --- dividir e unir ---------------------------------------------------------------------------------------------------
def posicoes_iguais(comprimento: float, partes: int) -> list[float]:
    if not 2 <= int(partes) <= MAXIMO_DE_PARTES:
        raise cm.ComandoRecusado(f"divida em 2 a {MAXIMO_DE_PARTES} partes")
    return [comprimento * k / int(partes) for k in range(1, int(partes))]


def comprimento(objeto) -> float:
    return objeto.comprimento if isinstance(objeto, bm.BarraMetalica) else pg.comprimento(objeto.pontos)


def dividir(edificio, ids: Iterable[str], partes: int = 0, distancia: float | None = None, do_fim: bool = False,
            nomear: Callable[[object, list[str]], str] | None = None, em: dict[str, list[float]] | None = None) -> cm.Diferenca:
    """Divide cada viga ou barra em `partes` iguais ou, com `distancia`, em duas, a essa distância da ponta inicial (ou da
    final, com `do_fim`). Com `em`, id → abscissas, cada uma nos lugares dela. O primeiro pedaço fica com o nome. A ligação e a
    solda ficam no pedaço em que estão (MET.42c, D-4402)."""
    vigas, barras = _separar(edificio, ids)
    filhos: dict[str, list[str]] = {}

    def cortes(objeto) -> list[float]:
        total = comprimento(objeto)
        if em is not None:
            onde = sorted(em[objeto.id])
        elif distancia is None:
            onde = posicoes_iguais(total, partes)
        else:
            onde = [total - distancia if do_fim else distancia]
        if any(b - a < MINIMO for a, b in zip([0.0, *onde], [*onde, total])):
            raise cm.ComandoRecusado(f"{objeto.nome} tem {total:.2f} m e ficaria com um pedaço sem comprimento".replace(".", ","))
        return onde
    difs = []
    for pav_id, lista in vigas.items():
        leve = _rasa(edificio, pav_id)
        for viga in lista:
            for s in reversed(cortes(viga)):
                dif = cm.dividir_viga(leve, viga.id, s, _nome_de_viga(leve, pav_id, viga, nomear))
                filhos.setdefault(viga.id, []).append(dif.criados[0].id)
                cm.aplicar(leve, dif)
        difs.append(_diferenca(edificio, leve, pav_id, ""))
    nomes = _nomes_de_barra(edificio)
    novas = 0
    for barra in barras:
        dif = _barra_em_pedacos(edificio, barra, _complemento(cortes(barra), barra.comprimento), nomes, novas)
        novas += len(dif.criados)
        filhos[barra.id] = [e.id for e in dif.criados]
        difs.append(dif)
    n = sum(map(len, vigas.values())) + len(barras)
    return lp.ao_partir(edificio, _somar(edificio, f"Dividir {n} peça(s)", difs), filhos)


def _complemento(cortes: list[float], total: float) -> list[Intervalo]:
    return list(zip([0.0, *cortes], [*cortes, total]))


def _nome_de_viga(edificio, pavimento_id: str, viga, nomear) -> str:
    usados = [v.nome for v in next(p for p in edificio.pavimentos if p.id == pavimento_id).vigas]
    if nomear is not None:
        return nomear(viga, usados)
    nome = viga.nome
    while nome in usados:
        nome += "'"
    return nome


def _nomes_de_barra(edificio):
    """Dá o próximo nome livre a partir do nome da barra de onde ela sai, com o mesmo prefixo: a que sai da V10 é a V11, se livre."""
    usados = {b.nome for b in edificio.barras_metalicas}

    def proximo(origem: str) -> str:
        achado = re.fullmatch(r"(.*?)(\d+)", origem)
        prefixo, k = (achado[1], int(achado[2])) if achado else (bm.PREFIXO, 0)
        while (nome := f"{prefixo}{k}") in usados or k == 0:
            k += 1
        usados.add(nome)
        return nome
    return proximo


def _barra_em_pedacos(edificio, barra, pedacos: list[Intervalo], nomes, ja_criadas: int = 0) -> cm.Diferenca:
    """A barra reduzida aos `pedacos` (abscissas): o primeiro fica com ela. A ponta que nasce do corte é contínua e termina na
    linha; a que era da barra mantém a articulação e o quanto o perfil passa dela (MET.32)."""
    _reta(barra)
    total = barra.comprimento

    def ponto(s: float):
        if s <= TOL:
            return barra.inicio
        if s >= total - TOL:
            return barra.fim
        return tuple(round(a + (b - a) * s / total, 9) + 0.0 for a, b in zip(barra.inicio, barra.fim))

    def campos(s0: float, s1: float) -> dict:
        nome = _perfil_do_trecho(barra, s0, s1)
        return {"inicio": ponto(s0), "fim": ponto(s1), "articulada_inicio": barra.articulada_inicio and s0 <= TOL,
                "articulada_fim": barra.articulada_fim and s1 >= total - TOL,
                "semirrigidas": {k: dict(m) for k, m in barra.semirrigidas.items() if (s0 <= TOL if k == "inicio" else s1 >= total - TOL)},      # MET.43
                "ponta_inicio": barra.ponta_inicio if s0 <= TOL else 0.0,
                "ponta_fim": barra.ponta_fim if s1 >= total - TOL else 0.0, "perfil": nome, "cargas_3d": c3.recortar(barra.cargas_3d, s0, s1, total),      # MET.35
                "grupo_perfil": barra.grupo_perfil if nome == barra.perfil else ""}          # com outro perfil, sai do grupo (MET.21h)
    dif = _mudar_barra(edificio, barra, **campos(*pedacos[0]))
    criados = []
    for s0, s1 in pedacos[1:]:
        nova = copy.deepcopy(barra)
        nova.id, nova.nome, nova.revisao = bm._novo_id(), nomes(barra.nome), 0  # noqa: SLF001
        for nome, valor in campos(s0, s1).items():
            setattr(nova, nome, valor)
        nova.transpasses = bm.transpasses_na_nova_posicao(barra, nova.inicio, nova.fim)
        criados.append(cm.Entrada(nova.id, "BarraMetalica", "", len(edificio.barras_metalicas) + ja_criadas + len(criados), nova))
    return cm.Diferenca("", edificio.id, criados=tuple(criados), alterados=dif.alterados)


def unir(edificio, ids: Iterable[str]) -> cm.Diferenca:
    """Une as vigas, ou as barras, que se encontram pela ponta numa só; fica a de menor número. A emenda entre elas sai (D-4402)."""
    vigas, barras = _separar(edificio, ids)
    if barras and vigas:
        raise cm.ComandoRecusado("escolha só vigas ou só barras metálicas para unir")
    if barras:
        dif = _unir_barras(edificio, barras)
        return lp.ao_unir(edificio, dif, [b.id for b in barras], dif.alterados[0].id)
    if len(vigas) > 1:
        raise cm.ComandoRecusado("as vigas precisam estar na mesma planta")
    pav_id, lista = next(iter(vigas.items()))
    if len(lista) < 2:
        raise cm.ComandoRecusado("escolha duas ou mais vigas que se encontram pela ponta")
    if len(lista) == 2:
        return unir_duas_vigas(edificio, *(v.id for v in lista))
    leve = _rasa(edificio, pav_id)
    restam = [v.id for v in lista]
    while len(restam) > 1:                               # une a primeira com qualquer uma que a toque, até acabar
        recusa = None
        for outra in restam[1:]:
            try:
                dif = cm.unir_vigas(leve, restam[0], outra)
            except cm.ComandoRecusado as erro:
                recusa = recusa or erro
                continue
            cm.aplicar(leve, dif)
            saiu = dif.apagados[0].id
            fica = outra if saiu == restam[0] else restam[0]
            restam = [fica, *(i for i in restam if i not in (saiu, fica))]
            break
        else:
            raise recusa
    fica = cm.localizar(leve, restam[0])[3]
    dif = _diferenca(edificio, leve, pav_id, f"Unir {len(lista)} vigas em {fica.nome}")
    return lp.ao_unir(edificio, dif, [v.id for v in lista], fica.id)


def dividir_uma_viga(edificio, ident: str, posicao: float, nome_novo: str) -> cm.Diferenca:
    """`comandos.dividir_viga` com as ligações e as soldas dela nos pedaços certos."""
    dif = cm.dividir_viga(edificio, ident, posicao, nome_novo)
    return lp.ao_partir(edificio, dif, {ident: [dif.criados[0].id]})


def unir_duas_vigas(edificio, id_a: str, id_b: str) -> cm.Diferenca:
    """`comandos.unir_vigas` com as ligações e as soldas das duas na que fica."""
    dif = cm.unir_vigas(edificio, id_a, id_b)
    sairam = {e.id for e in dif.apagados}
    return lp.ao_unir(edificio, dif, (id_a, id_b), id_b if id_a in sairam else id_a)


def _unir_barras(edificio, barras: list) -> cm.Diferenca:
    if len(barras) < 2:
        raise cm.ComandoRecusado("escolha duas ou mais barras que se encontram pela ponta")
    for b in barras:
        _livre_de_macro(edificio, b)
        _reta(b)
    fica = min(barras, key=lambda b: (cm._numero_do_titulo(b.nome), b.nome))  # noqa: SLF001
    variavel = all(medidas_do_variavel(b.perfil) for b in barras)
    for campo, rotulo in (*(() if variavel else (("perfil", "perfis"),)), ("funcao", "funções"), ("carga_permanente", "cargas"), ("carga_variavel", "cargas"), ("sem_peso_proprio", "contas do peso próprio"),
                          ("so_tracao", "comportamentos à compressão")):
        for b in barras:
            if getattr(b, campo) != getattr(fica, campo):
                raise cm.ComandoRecusado(f"{fica.nome} e {b.nome} têm {rotulo} diferentes: iguale antes de unir")
    eixo = _direcao(fica.inicio, fica.fim)

    def abscissa(p) -> float:
        return sum((c - o) * u for c, o, u in zip(p, fica.inicio, eixo))
    trechos = []
    altura = bm.eixos_locais(fica.inicio, fica.fim, fica.angulo)[2]
    for b in barras:
        if any(math.dist(p, tuple(o + u * abscissa(p) for o, u in zip(fica.inicio, eixo))) > bm._MESMO_PONTO  # noqa: SLF001
               for p in (b.inicio, b.fim)):
            raise cm.ComandoRecusado(f"{b.nome} não está na mesma reta de {fica.nome}")
        if abs(sum(p * q for p, q in zip(bm.eixos_locais(b.inicio, b.fim, b.angulo)[2], altura))) < 1.0 - 1e-6:
            raise cm.ComandoRecusado(f"{fica.nome} e {b.nome} têm giros da seção diferentes: iguale antes de unir")
        if math.dist(bm.deslocamento(copy.replace(b, perfil=fica.perfil)), bm.deslocamento(fica)) > 1e-6:          # MET.32; na altura variável, o do mesmo perfil
            raise cm.ComandoRecusado(f"{fica.nome} e {b.nome} têm posições diferentes em relação à linha: iguale antes de unir")
        pontas = sorted(((abscissa(b.inicio), b.inicio, b.articulada_inicio, b.ponta_inicio, b.semirrigidas.get("inicio")),
                         (abscissa(b.fim), b.fim, b.articulada_fim, b.ponta_fim, b.semirrigidas.get("fim"))))
        trechos.append((pontas[0], pontas[1], b))
    trechos.sort(key=lambda t: t[0][0])
    for (_a, fim, b), (inicio, _b, c) in zip(trechos, trechos[1:]):
        if abs(inicio[0] - fim[0]) > bm._MESMO_PONTO:  # noqa: SLF001
            raise cm.ComandoRecusado(f"{b.nome} e {c.nome} precisam se encontrar pela ponta")
    primeira, ultima = trechos[0][0], trechos[-1][1]
    do_perfil = {"perfil": _perfil_da_uniao([(b, inicio, fim) for inicio, fim, b in trechos], eixo)} if variavel else {}
    if do_perfil and do_perfil["perfil"] != fica.perfil:
        do_perfil["grupo_perfil"] = ""
    cargas, ate = [], 0.0                                # MET.35: medidas do começo da barra unida
    for (inicio, _p, _a, _r, _m), _fim, b in trechos:
        n = b.comprimento
        dela = c3.invertidas(b.cargas_3d, n) if abscissa(b.inicio) > inicio + TOL else b.cargas_3d
        cargas, ate = (c3.unir(cargas, ate, dela, n) if ate else copy.deepcopy(dela)), ate + n
    campos, como = _transpasses_da_uniao(edificio, [(inicio[0] - primeira[0], b) for inicio, _fim, b in trechos], primeira[1], eixo)
    dif = cm.alterar(edificio, fica.id, cargas_3d=cargas, flambagem=flambagem.juntos([b.flambagem for b in barras]), inicio=primeira[1], fim=ultima[1], articulada_inicio=primeira[2], articulada_fim=ultima[2],
                     ponta_inicio=primeira[3], ponta_fim=ultima[3], semirrigidas={k: m for k, m in (("inicio", primeira[4]), ("fim", ultima[4])) if m},
                     **do_perfil, **campos)
    indices = {b.id: k for k, b in enumerate(edificio.barras_metalicas)}
    saem = tuple(cm.Entrada(b.id, "BarraMetalica", "", indices[b.id], b) for b in barras if b is not fica)
    return cm.Diferenca(f"Unir {len(barras)} barras em {fica.nome}{como}", edificio.id, alterados=dif.alterados, apagados=saem)


def _perfil_da_uniao(trechos: list, eixo) -> str:
    """MET.42c: o perfil de altura variável das barras juntas. As mesas têm de seguir retas de uma ponta à outra: a altura em cada encontro é a da reta
    entre as duas de fora, a menos de 0,5 mm. `trechos`: [(barra, ponta de menor abscissa, ponta de maior)], em ordem."""
    medidas = []
    for b, _i, _f in trechos:
        a_favor = sum((q - p) * u for p, q, u in zip(b.inicio, b.fim, eixo)) > 0.0
        medidas.append(medidas_do_variavel(b.perfil if a_favor else invertido(b.perfil)))
    if len({m[2:] for m in medidas}) > 1:
        raise cm.ComandoRecusado("as barras têm mesas ou espessuras diferentes: iguale antes de unir")
    x0, x1 = trechos[0][1][0] - trechos[0][1][3], trechos[-1][2][0] + trechos[-1][2][3]
    h0, h1 = medidas[0][0], medidas[-1][1]
    for m, (b, i, f) in zip(medidas, trechos):
        for h, x in ((m[0], i[0] - i[3]), (m[1], f[0] + f[3])):
            if abs(h0 + (h1 - h0) * (x - x0) / (x1 - x0) - h) > 0.5:
                raise cm.ComandoRecusado(f"a altura não segue reta de uma barra à outra em {b.nome}: a peça unida ficaria com outra forma")
    try:
        return nome_variavel(h0, h1, *medidas[0][2:])
    except ValueError as erro:
        raise cm.ComandoRecusado(str(erro)) from None


def _transpasses_da_uniao(edificio, trechos: list, origem, eixo) -> tuple[dict, str]:
    """MET.9w (D-4071): os transpasses da terça unida e como ela ficou no encontro. `trechos`: (abscissa em que começa, barra), em ordem. No encontro
    sobre um apoio entra um transpasse com as medidas dos vizinhos; fora dele o perfil segue corrido, e volta inteiro o transpasse que o corte tinha
    encurtado."""
    if not any(b.transpasses for _x, b in trechos):
        dobrada = perfil(trechos[0][1].perfil).familia in (U_DOBRADO, UE_DOBRADO) and trechos[0][1].funcao == "Terça"
        return {}, ", com o perfil corrido no encontro, sem transpasse" if dobrada else ""
    grupos = []
    for x, b in trechos:
        invertida = sum((q - p) * u for p, q, u in zip(b.inicio, b.fim, eixo)) < 0.0
        grupos.append(sorted([x + b.comprimento - s, depois, antes] if invertida else [x + s, antes, depois] for s, antes, depois in b.transpasses))
    existentes = [t for g in grupos for t in g]
    novos, corrido = [], False
    for k, (x, _b) in enumerate(trechos[1:], 1):
        apoio = _apoio_perto(edificio, {b.id for _x, b in trechos}, origem, eixo, x)
        if apoio is not None and all(abs(t[0] - apoio) > NO_APOIO for t in existentes):
            esquerda = next((t for t in reversed(existentes) if t[0] < x), existentes[0])
            direita = next((t for t in existentes if t[0] > x), existentes[-1])
            novos.append([apoio, max(esquerda[1:]), max(direita[1:])])
            continue
        corrido = corrido or apoio is None
        if grupos[k - 1] and sum(grupos[k - 1][-1][::2]) >= x - TOL:
            grupos[k - 1][-1][2] = max(grupos[k - 1][-1][1:])
        if grupos[k] and grupos[k][0][0] - grupos[k][0][1] <= x + TOL:
            grupos[k][0][1] = max(grupos[k][0][1:])
    todos = sorted([*existentes, *novos])
    fim = trechos[-1][0] + trechos[-1][1].comprimento
    for a, b in zip([[0.0, 0.0, 0.0], *todos], [*todos, [fim, 0.0, 0.0]]):
        if (a in novos or b in novos) and b[0] - a[0] - a[2] - b[1] < 0.1 * (b[0] - a[0]):
            raise cm.ComandoRecusado("os transpasses não cabem entre os apoios vizinhos do encontro")
    medidas = sorted({v for t in novos for v in t[1:]})
    como = f", com transpasse de {' e '.join(f'{v:.2f}' for v in medidas)} m para cada lado do apoio".replace(".", ",") if novos else ""
    if corrido:
        como += ", com o perfil corrido no encontro que não está num apoio"
    return {"transpasses": tuple((round(s, 6), antes, depois) for s, antes, depois in todos),
            "chapa_extremo": max(b.chapa_extremo for _x, b in trechos)}, como


def _apoio_perto(edificio, ids: set[str], origem, eixo, x: float) -> float | None:
    """A abscissa do apoio em que a terça, a partir de `origem` na direção `eixo`, tem o encontro `x`: a do eixo da peça que passa ali atravessada, a do pilar
    da planta ou a do nó com vínculo, onde o pórtico põe o nó."""
    p, folga = tuple(o + u * x for o, u in zip(origem, eixo)), bm._MESMO_PONTO  # noqa: SLF001

    def abscissa(q) -> float:
        return sum((c - o) * u for c, o, u in zip(q, origem, eixo))

    def atravessa(a, b) -> bool:
        c = math.dist(a, b)
        return c > TOL and abs(sum((v - u) * w for u, v, w in zip(a, b, eixo))) / c < ATRAVESSADA
    for b in edificio.barras_metalicas:
        if b.id not in ids and b.funcao in bm.APOIAM_A_TERCA and atravessa(b.inicio, b.fim):
            q = bm.ponto_em(b, bm.abscissa_de(b, p))
            if math.dist(p, q) <= folga:
                return abscissa(q)
    for n in edificio.nos_metalicos:
        if n.presos and n.presos[2] and math.dist(p, n.ponto) <= folga:
            return abscissa(n.ponto)
    plano = math.hypot(eixo[0], eixo[1])
    if plano < TOL:
        return None
    from estructo.geometria.solidos import eixo_no_centroide, solidos_do_pilar
    for pav in edificio.pavimentos:
        for inst in edificio.instancias_de(pav.id):
            for viga in pav.vigas:
                v = pt.ler(viga, pav.id, inst.indice)
                pontos = eixo_no_centroide(v.pontos, v.b, v.alinhamento, v.excentricidade)
                total, andado = pg.comprimento(pontos), 0.0
                for a, b in zip(pontos, pontos[1:]):
                    trecho = math.dist(a, b)
                    if trecho > TOL and atravessa((*a, 0.0), (*b, 0.0)) and pg.distancia_ponto_segmento(p[:2], a, b) <= v.b / 2 + folga:
                        fracao = (andado + sum((c - d) * (e - d) for c, d, e in zip(p, a, b)) / trecho) / total
                        topo = inst.cota - v.dfs - (0.0 if v.dfs_fim is None else (v.dfs_fim - v.dfs) * fracao)
                        if topo - v.h - folga <= p[2] <= topo + v.h / 2 + folga:
                            seno = (eixo[0] * (b[1] - a[1]) - eixo[1] * (b[0] - a[0])) / trecho
                            return ((a[0] - origem[0]) * (b[1] - a[1]) - (a[1] - origem[1]) * (b[0] - a[0])) / trecho / seno
                    andado += trecho
    for pilar in edificio.pilares:
        for q in solidos_do_pilar(edificio, pilar):
            if q.z0 - folga <= p[2] <= q.z1 + folga and (pg.ponto_no_poligono(p[:2], q.contorno) != pg.FORA or any(
                    pg.distancia_ponto_segmento(p[:2], a, b) <= folga for a, b in zip(q.contorno, [*q.contorno[1:], q.contorno[0]]))):
                centro = pg.centroide(q.contorno)
                return sum((c - o) * u for c, o, u in zip(centro, origem, eixo)) / plano ** 2
    return None


def _direcao(a, b):
    c = math.dist(a, b)
    if c < TOL:
        raise cm.ComandoRecusado("peça sem comprimento")
    return tuple((q - p) / c for p, q in zip(a, b))


# --- ajustar a ponta --------------------------------------------------------------------------------------------------
def _na_linha(p, q, a, b) -> float | None:
    """Posição, em metros a partir de `p` (negativa para trás), em que a reta `p`–`q` cruza a reta `a`–`b` em planta."""
    ux, uy, vx, vy = q[0] - p[0], q[1] - p[1], b[0] - a[0], b[1] - a[1]
    cu, cv = math.hypot(ux, uy), math.hypot(vx, vy)
    if cu < TOL or cv < TOL:
        return None
    seno = (ux * vy - uy * vx) / (cu * cv)
    if abs(seno) < PARALELAS:
        return None
    return round(((a[0] - p[0]) * vy - (a[1] - p[1]) * vx) / cv / seno, 9) + 0.0


def _ponta_ate(total: float, no_inicio: float | None, no_fim: float | None) -> tuple[int, float] | None:
    """(ponta, abscissa dela depois) a partir de onde o trecho de cada ponta cruza o alvo: a ponta que anda menos. As
    abscissas são medidas do início da peça."""
    escolhas = [(abs(s), 0, s) for s in (no_inicio,) if s is not None and s < total - MINIMO]
    escolhas += [(abs(total - s), 1, s) for s in (no_fim,) if s is not None and s > MINIMO]
    return min(escolhas)[1:] if escolhas else None


def ajustar_na_linha(edificio, ids: Iterable[str], a, b) -> cm.Diferenca:
    """A ponta mais perto de cada peça vai até a reta `a`–`b` da planta (nas barras, até o plano vertical por ela)."""
    if math.dist(a[:2], b[:2]) < TOL:
        raise cm.ComandoRecusado("os dois pontos da linha são o mesmo")
    vigas, barras = _separar(edificio, ids)
    difs, n = [], 0
    for pav_id, lista in vigas.items():
        leve = _rasa(edificio, pav_id)
        for viga in lista:
            pts = [tuple(map(float, p)) for p in viga.pontos]
            total = pg.comprimento(pts)
            fim = _na_linha(pts[-1], pts[-2], a, b)
            achado = _ponta_ate(total, _na_linha(pts[0], pts[1], a, b), None if fim is None else total - fim)
            if achado is not None:
                n += _levar_ponta_da_viga(leve, pav_id, viga, total, *achado)
        difs.append(_diferenca(edificio, leve, pav_id, ""))
    for barra in barras:
        horizontal = math.dist(barra.inicio[:2], barra.fim[:2])
        s = _na_linha(barra.inicio, barra.fim, a, b)
        if s is None:
            continue
        s *= barra.comprimento / horizontal
        if (dif := _levar_ponta_da_barra(edificio, barra, _ponta_ate(barra.comprimento, s, s))) is not None:
            difs.append(dif)
            n += 1
    if not n:
        raise cm.ComandoRecusado("nenhuma ponta vai até essa linha: a peça é paralela a ela ou já termina nela")
    return _somar(edificio, f"Ajustar a ponta de {n} peça(s)", difs)


def _levar_ponta_da_viga(leve, pav_id: str, viga, total: float, ponta: int, s: float) -> bool:
    atual = 0.0 if ponta == 0 else total
    if abs(s - atual) <= TOL:
        return False
    if 0.0 < s < total:                                  # encurtar: o que está depois do corte sai com o pedaço
        _tirar_da_viga(leve, pav_id, viga.id, [(0.0, s) if ponta == 0 else (s, total)], None)
        return True
    cm._sem_excecao_de_eixo(viga)  # noqa: SLF001
    viga = cm.localizar(leve, viga.id)[3]
    p, q = (viga.pontos[0], viga.pontos[1]) if ponta == 0 else (viga.pontos[-1], viga.pontos[-2])
    u, avanco = _direcao(q, p), abs(s - atual)
    novo = tuple(round(c + d * avanco, 9) + 0.0 for c, d in zip(p, u))
    pontos = [novo, *viga.pontos[1:]] if ponta == 0 else [*viga.pontos[:-1], novo]
    campos: dict = {"pontos": pontos}
    if viga.dfs_fim is not None:                         # viga inclinada: segue na mesma rampa
        rampa = (viga.dfs_fim - viga.dfs) / total * avanco
        campos |= {"dfs": round(viga.dfs - rampa, 9)} if ponta == 0 else {"dfs_fim": round(viga.dfs_fim + rampa, 9)}
    if ponta == 0:                                       # as posições são medidas do início: o resto fica no lugar
        campos["cargas"] = [c if c.trecho is None else copy.replace(c, trecho=tuple(t + avanco for t in c.trecho)) for c in viga.cargas]
        campos["articulacoes"] = [dict(a, s=round(float(a.get("s", 0.0)) + avanco, 6)) for a in viga.articulacoes]
        campos["cargas_3d"] = c3.recortar(viga.cargas_3d, -avanco, total, total)             # MET.35
    difs = [cm.alterar(leve, viga.id, **campos)]
    if ponta == 0:
        difs += [cm.alterar(leve, h.id, posicao=h.posicao + avanco) for h in _hospedados(leve, pav_id, viga.id)]
    for dif in difs:
        cm.aplicar(leve, dif)
    return True


def _levar_ponta_da_barra(edificio, barra, achado) -> cm.Diferenca | None:
    if achado is None:
        return None
    _reta(barra)
    ponta, s = achado
    if abs(s - (0.0 if ponta == 0 else barra.comprimento)) <= TOL:
        return None
    u = _direcao(barra.inicio, barra.fim)
    novo = tuple(round(c + d * s, 9) + 0.0 for c, d in zip(barra.inicio, u))
    a, b = (s, barra.comprimento) if ponta == 0 else (0.0, s)
    return _mudar_barra(edificio, barra, **{("inicio", "fim")[ponta]: novo, "cargas_3d": c3.recortar(barra.cargas_3d, a, b, barra.comprimento)})


def definir_comprimento(edificio, ident: str, novo: float, do_inicio: bool = False) -> cm.Diferenca:
    """IU.TM3: a viga ou a barra fica com o comprimento `novo` (m), na mesma direção; anda a ponta final ou, com `do_inicio`, a inicial."""
    novo = float(novo)
    if not novo >= MINIMO:                               # o NaN também para aqui
        raise cm.ComandoRecusado(f"o comprimento mínimo é {MINIMO * 100:.0f} cm")
    vigas, barras = _separar(edificio, [ident])
    if barras:
        total = barras[0].comprimento
        dif = _levar_ponta_da_barra(edificio, barras[0], (0, total - novo) if do_inicio else (1, novo))
    else:
        (pav_id, (viga,)), = vigas.items()
        total, leve = comprimento(viga), _rasa(edificio, pav_id)
        mudou = _levar_ponta_da_viga(leve, pav_id, viga, total, *((0, total - novo) if do_inicio else (1, novo)))
        dif = _diferenca(edificio, leve, pav_id, "") if mudou else None
    if dif is None:
        raise cm.ComandoRecusado("a peça já tem esse comprimento")
    return cm.Diferenca("Mudar o comprimento", edificio.id, criados=dif.criados, alterados=dif.alterados, apagados=dif.apagados)


def mover_ponta(edificio, ident: str, ponta: int, destino, origem=None) -> cm.Diferenca:
    """IU.TM3: a ponta 0 (inicial) ou 1 (final) da viga ou da barra vai até `destino`; as peças que chegam nela ficam onde estão. `origem`: onde a
    ponta aparece no desenho, que na viga alinhada pela face não é o ponto dela. A viga não sai do nível."""
    vigas, barras = _separar(edificio, [ident])
    peca = barras[0] if barras else next(iter(vigas.values()))[0]
    atual = ((peca.inicio, peca.fim) if barras else (peca.pontos[0], peca.pontos[-1]))[ponta]
    base = atual if origem is None else origem
    novo = tuple(round(float(c + d - o), 9) + 0.0 for c, d, o in zip(atual, destino, base))
    if math.dist(novo, atual) <= TOL:
        raise cm.ComandoRecusado("a ponta já está nesse ponto")
    vizinho = ((peca.fim, peca.inicio) if barras else (peca.pontos[1], peca.pontos[-2]))[ponta]
    if math.dist(novo, vizinho) < MINIMO:
        raise cm.ComandoRecusado(f"a peça ficaria com menos de {MINIMO * 100:.0f} cm")
    if barras:
        _reta(peca)
        dif = _mudar_barra(edificio, peca, **{("inicio", "fim")[ponta]: novo})
    else:
        u, trecho = _direcao(vizinho, atual), math.dist(vizinho, atual)
        d = [n - v for n, v in zip(novo, vizinho)]
        ao_longo = d[0] * u[0] + d[1] * u[1]
        if abs(d[0] * u[1] - d[1] * u[0]) <= TOL and ao_longo > 0:      # na mesma reta: furos e cargas não saem do lugar
            total = comprimento(peca)
            return definir_comprimento(edificio, ident, total - trecho + ao_longo, do_inicio=ponta == 0)
        dif = cm.mover_vertice(edificio, ident, 0 if ponta == 0 else len(peca.pontos) - 1, novo, next(iter(vigas)))
    return cm.Diferenca(f"Mover a ponta de {peca.nome}", edificio.id, criados=dif.criados, alterados=dif.alterados, apagados=dif.apagados)


def ajustar_na_peca(edificio, ids: Iterable[str], alvo_id: str) -> cm.Diferenca:
    """A ponta mais perto de cada barra vai até o eixo da peça `alvo_id` (pilar, viga ou barra), na reta da própria barra."""
    from estructo.aplicacoes.vista_de_trabalho import pecas
    _vigas, barras = _separar(edificio, [i for i in ids if i != alvo_id])
    if not barras:
        raise cm.ComandoRecusado("escolha também a barra que vai até a peça")
    trechos = [x for x in pecas(edificio) if x.id == alvo_id]
    if not trechos:
        raise cm.ComandoRecusado("a peça de referência não tem eixo no espaço")
    difs = []
    for barra in barras:
        perto = [_mais_perto(barra.inicio, barra.fim, x.a, x.b) for x in trechos]
        perto = [x for x in perto if x is not None]
        if not perto:
            continue
        _folga, s = min(perto)
        if (dif := _levar_ponta_da_barra(edificio, barra, _ponta_ate(barra.comprimento, s, s))) is not None:
            difs.append(dif)
    if not difs:
        raise cm.ComandoRecusado(f"nenhuma ponta vai até {trechos[0].nome}: a barra é paralela a ela ou já termina nela")
    return _somar(edificio, f"Ajustar {len(difs)} barra(s) até {trechos[0].nome}", difs)


def _mais_perto(p, q, a, b) -> tuple[float, float] | None:
    """(folga entre as peças, abscissa a partir de `p`) do ponto da reta `p`–`q` mais perto do segmento `a`–`b`."""
    u, v = _direcao(p, q), tuple(d - c for c, d in zip(a, b))
    comp = math.dist(a, b)
    if comp < TOL:
        return None
    v = tuple(c / comp for c in v)
    w = tuple(c - d for c, d in zip(p, a))
    uv, uw, vw = (sum(c * d for c, d in zip(x, y)) for x, y in ((u, v), (u, w), (v, w)))
    if 1.0 - uv * uv < PARALELAS:
        return None
    t = min(max((vw - uv * uw) / (1.0 - uv * uv), 0.0), comp)
    alvo = tuple(c + d * t for c, d in zip(a, v))
    s = sum((c - d) * e for c, d, e in zip(alvo, p, u))
    return round(math.dist(alvo, tuple(c + d * s for c, d in zip(p, u))), 6), s


# --- cortar -----------------------------------------------------------------------------------------------------------
def cortar_por_linha(edificio, ids: Iterable[str], a, b, lado_que_sai, nomear=None) -> cm.Diferenca:
    """Tira de cada peça o que fica do lado da reta `a`–`b` em que está o ponto `lado_que_sai`."""
    def lado(p) -> float:
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    c = math.dist(a[:2], b[:2])
    if c < TOL:
        raise cm.ComandoRecusado("os dois pontos da linha são o mesmo")
    if abs(lado(lado_que_sai)) / c < TOL:
        raise cm.ComandoRecusado("o terceiro clique diz o lado que sai: clique fora da linha")
    sinal = math.copysign(1.0, lado(lado_que_sai))

    def cruza(p, q) -> list[float]:
        s = _na_linha(p, q, a, b)
        return [] if s is None else [s]
    return _cortar(edificio, ids, cruza, lambda p: lado(p) * sinal / c > TOL, nomear)


def cortar_por_poligono(edificio, ids: Iterable[str], poligono, nomear=None) -> cm.Diferenca:
    """Tira de cada peça o que fica dentro do polígono da planta."""
    poligono = pg.normalizar([tuple(p) for p in poligono])
    if pg.problemas_poligono(poligono) or abs(pg.area_assinada(poligono)) <= pg.TOL:
        raise cm.ComandoRecusado("o contorno do corte tem lados que se cruzam ou não tem área")

    def cruza(p, q) -> list[float]:
        saida = []
        for a, b in zip(poligono, [*poligono[1:], poligono[0]]):
            s = _na_linha(p, q, a, b)
            if s is not None:
                na_aresta = _na_linha(a, b, p, q)
                if -TOL <= na_aresta <= math.dist(a, b) + TOL:
                    saida.append(s)
        return saida
    return _cortar(edificio, ids, cruza, lambda p: pg.ponto_no_poligono(p, poligono) == pg.DENTRO, nomear)


def _que_saem(pontos, cruza, dentro) -> list[Intervalo]:
    """Os intervalos da polilinha (em planta) dentro da região, juntos os que se tocam."""
    saida: list[list[float]] = []
    s0 = 0.0
    for p, q in zip(pontos, pontos[1:]):
        c = math.dist(p[:2], q[:2])
        if c < TOL:
            continue
        marcas = sorted({0.0, c, *(s for s in cruza(p, q) if TOL < s < c - TOL)})
        for u, v in zip(marcas, marcas[1:]):
            meio = (u + v) / 2 / c
            if dentro((p[0] + (q[0] - p[0]) * meio, p[1] + (q[1] - p[1]) * meio)):
                if saida and s0 + u - saida[-1][1] <= TOL:
                    saida[-1][1] = s0 + v
                else:
                    saida.append([s0 + u, s0 + v])
        s0 += c
    return [(u, v) for u, v in saida]


def _que_ficam(saem: list[Intervalo], total: float, nome: str) -> list[Intervalo]:
    """O que sobra; pedaço menor que `MINIMO` sai junto."""
    marcas = [0.0, *(s for par in saem for s in par), total]
    ficam = [(a, b) for a, b in zip(marcas[::2], marcas[1::2]) if b - a >= MINIMO]
    if not ficam:
        raise cm.ComandoRecusado(f"{nome} sairia inteira: use Apagar")
    return ficam


def _cortar(edificio, ids, cruza, dentro, nomear) -> cm.Diferenca:
    vigas, barras = _separar(edificio, ids)
    difs, n, filhos = [], 0, {}
    for pav_id, lista in vigas.items():
        leve = _rasa(edificio, pav_id)
        for viga in lista:
            saem = _que_saem(viga.pontos, cruza, dentro)
            if saem:
                n += 1
                havia = _vigas_da(leve, pav_id)
                _tirar_da_viga(leve, pav_id, viga.id, saem, nomear)
                filhos[viga.id] = [i for i in _vigas_da(leve, pav_id) if i not in havia]
        difs.append(_diferenca(edificio, leve, pav_id, ""))
    nomes, novas = _nomes_de_barra(edificio), 0
    for barra in barras:
        saem = _que_saem((barra.inicio, barra.fim), cruza, dentro)
        if not saem:
            continue
        n += 1
        razao = barra.comprimento / math.dist(barra.inicio[:2], barra.fim[:2])
        ficam = _que_ficam([(u * razao, v * razao) for u, v in saem], barra.comprimento, barra.nome)
        dif = _barra_em_pedacos(edificio, barra, ficam, nomes, novas)
        novas += len(dif.criados)
        filhos[barra.id] = [e.id for e in dif.criados]
        difs.append(dif)
    if not n:
        raise cm.ComandoRecusado("o corte não alcança nenhuma das peças escolhidas")
    return lp.ao_partir(edificio, _somar(edificio, f"Cortar {n} peça(s)", difs), filhos)


def _vigas_da(edificio, pav_id: str) -> list[str]:
    return [v.id for p in edificio.pavimentos if p.id == pav_id for v in p.vigas]


def _hospedados(edificio, pav_id: str, viga_id: str) -> list:
    """Furos e consolos presos à viga."""
    from estructo.modelo import consolos as cs
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    return [*(f for f in pav.furos_viga if f.viga_id == viga_id), *(c for _p, c in cs.hospedados(edificio, (viga_id,)))]


def _tirar_da_viga(leve, pav_id: str, ident: str, saem: list[Intervalo], nomear) -> None:
    """Tira os intervalos da viga, de trás para a frente. Furos, consolos e cargas do pedaço saem com ele; o que fica
    mantém o nome, a seção de cada trecho e quem se apoia nele."""
    viga = cm.localizar(leve, ident)[3]
    total = pg.comprimento(viga.pontos)
    ficam = _que_ficam(saem, total, viga.nome)
    cortes = sorted({s for par in ficam for s in par if TOL < s < total - TOL}, reverse=True)
    ficam_em = {round(a, 6) for a, _b in ficam}
    for s in cortes:                                     # corta nos limites e apaga os pedaços que saem
        fica = round(s, 6) in ficam_em
        nome = _nome_de_viga(leve, pav_id, viga, nomear if fica else None)
        dif = cm.dividir_viga(leve, ident, s, nome)
        novo = dif.criados[0].id
        cm.aplicar(leve, dif)
        if not fica:
            cm.aplicar(leve, cm.apagar(leve, [novo], propagar=True))
    if ficam[0][0] > TOL:                                # o começo sai: a viga assume o pedaço seguinte
        _assumir(leve, pav_id, ident, novo)


def _assumir(leve, pav_id: str, ident: str, seguinte: str) -> None:
    """A viga `ident` passa a ser o pedaço `seguinte`, que some: o que é do elemento (detalhe, tabelas) continua dela."""
    viga, nova = (cm.localizar(leve, i)[3] for i in (ident, seguinte))
    if presos := _hospedados(leve, pav_id, ident):
        cm.aplicar(leve, cm.apagar(leve, [h.id for h in presos], propagar=True))
    for h in _hospedados(leve, pav_id, seguinte):
        cm.aplicar(leve, cm.alterar(leve, h.id, **{"viga_id" if hasattr(h, "viga_id") else "hospedeiro_id": ident}))
    campos = {f: getattr(nova, f) for f in nova.__dataclass_fields__ if f not in ("id", "nome", "revisao")}
    campos["apoios"] = [i for i in campos["apoios"] if i != ident]
    cm.aplicar(leve, cm.alterar(leve, viga.id, **campos))
    cm.aplicar(leve, cm.apagar(leve, [seguinte], propagar=True))


def contorno_da_peca(edificio, ident: str, pavimento_id: str) -> list[tuple[float, float]]:
    """O contorno em planta da peça que corta: o pilar, a sapata, o bloco ou a viga reta."""
    from estructo.geometria import solidos
    tipo, _pav, _i, objeto = cm.localizar(edificio, ident)
    if tipo == "Pilar":
        lance = objeto.lance(pavimento_id) or (objeto.lances[0] if objeto.lances else None)
        if lance is not None:
            return [tuple(p) for p in solidos.contorno_do_pilar(objeto, lance)]
    elif tipo == "Viga" and len(objeto.pontos) == 2:
        return [tuple(p) for p in solidos.faixa_viga(objeto.pontos[0], objeto.pontos[1], objeto.b, objeto.alinhamento, objeto.excentricidade)]
    elif tipo == "Laje":
        return [tuple(p) for p in objeto.contorno]
    raise cm.ComandoRecusado("a peça que corta precisa ser um pilar, uma viga reta ou uma laje")


# --- copiar para outros pavimentos ------------------------------------------------------------------------------------
def copiar_para_pavimentos(edificio, ids: Iterable[str], destinos: Iterable[str]) -> cm.Diferenca:
    """Os elementos escolhidos nas mesmas coordenadas de cada planta de `destinos` (`comandos.copiar_planta`). As barras
    metálicas sobem ou descem a diferença de cota entre as plantas. O pilar não entra: ele é do edifício, do pavimento em
    que nasce ao em que morre."""
    destinos = list(dict.fromkeys(destinos))
    if not destinos:
        raise cm.ComandoRecusado("escolha ao menos um pavimento de destino")
    por_id = {p.id: p for p in edificio.pavimentos}
    if fora := [d for d in destinos if d not in por_id]:
        raise cm.ComandoRecusado(f"planta de destino {fora[0]} não existe")
    por_planta: dict[str, list[str]] = {}
    barras = []
    for ident in dict.fromkeys(ids):
        try:
            tipo, pav_id, _i, _o = cm.localizar(edificio, ident)
        except cm.ComandoRecusado:
            continue
        if tipo == "BarraMetalica":
            barras.append(ident)
        elif any(tipo in tipos for tipos in cm.GRUPOS_COPIAR_PLANTA.values()):
            por_planta.setdefault(pav_id, []).append(ident)
    if not (por_planta or barras):
        raise cm.ComandoRecusado("nada a copiar: os pilares e as fundações não se copiam para outro pavimento")
    difs = [cm.copiar_planta(edificio, origem, cm.GRUPOS_COPIAR_PLANTA, destino, so=lista)
            for origem, lista in por_planta.items() for destino in destinos if destino != origem]
    difs += _barras_nos_pavimentos(edificio, barras, [por_id[d] for d in destinos]) if barras else []
    if not difs:
        raise cm.ComandoRecusado("o destino da cópia tem de ser outra planta")
    dif = cm._juntar("", edificio, difs)  # noqa: SLF001
    return cm.Diferenca(f"Copiar {len(dif.criados)} elemento(s) para {len(destinos)} pavimento(s)", edificio.id, criados=dif.criados)


def _barras_nos_pavimentos(edificio, ids: list[str], destinos: list) -> list[cm.Diferenca]:
    por_id = {b.id: b for b in edificio.barras_metalicas}
    cotas = {p.id: p.cota for p in edificio.pavimentos}
    ocupados = {_lugar(b) for b in edificio.barras_metalicas}
    nomes = _nomes_de_barra(edificio)
    difs = []
    for destino in destinos:
        criados = []
        for i in ids:
            de = cotas.get(bm.pavimento_da_barra(edificio, por_id[i]))
            if de is None or abs(destino.cota - de) < TOL:
                continue
            nova = copy.deepcopy(por_id[i])
            nova.id, nova.revisao = bm._novo_id(), 0  # noqa: SLF001
            bm.transladar(nova, 0.0, 0.0, destino.cota - de)
            if _lugar(nova) in ocupados:
                raise cm.ComandoRecusado(f"já existe uma barra onde cairia a cópia de {nova.nome} em {destino.nome}")
            ocupados.add(_lugar(nova))
            nova.nome = nomes(nova.nome)
            criados.append(cm.Entrada(nova.id, "BarraMetalica", "", len(por_id) + len(criados), nova))
        if criados:
            difs.append(cm.Diferenca("", edificio.id, criados=tuple(criados)))
    return difs


def _lugar(b) -> frozenset:
    return frozenset(tuple(round(c, 3) + 0.0 for c in p) for p in (b.inicio, b.fim))
