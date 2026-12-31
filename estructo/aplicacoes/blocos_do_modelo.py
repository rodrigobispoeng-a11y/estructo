"""P.7n: detalhes dos blocos do modelo para a prancha de blocos (formato da 005 do escritório). Sem Qt.

Cada bloco do pavimento vira o contrato do cálculo (`modelo.blocos.para_contrato`), a armação (`blocos.armacao` ou,
sobre uma estaca, `blocos.uma_estaca`) e o documento de desenho da frente de blocos (`aplicacoes.bloco_desenho` e
`bloco_uma_estaca_desenho`). O processamento ainda não entrega os esforços dos blocos (Q.4d), então a armação é a de
partida (necessidades nulas: só as armaduras mínimas e construtivas do arranjo); a prancha serve para conferir o
desenho, não as armaduras, como a das sapatas (P.7h).

Elementos iguais saem num detalhe só, como na prancha 005 («B40=B41», tabela «(X2)»): mesma forma, estacas, altura,
embutimento, materiais, cobrimento, seção e posição dos pilares e as mesmas peças de armação. O nome junta os nomes em
ordem crescente e o `multiplicador` do documento conta os elementos.
"""
from __future__ import annotations

from dataclasses import astuple, replace
from functools import partial

from estructo.aplicacoes.indicacoes import marcar_multiplicador
from estructo.desenho.montagem import chave_natural
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.tqs import so_tqs

_R = 4                                  # casas (m) na comparação de geometria: 0,1 mm


def _arredondar(v):
    if isinstance(v, float):
        return round(v, _R) + 0.0
    if isinstance(v, (tuple, list)):
        return tuple(_arredondar(x) for x in v)
    return v


def assinatura(contrato, armacao) -> tuple:
    """O que precisa coincidir para dois blocos saírem no mesmo detalhe (sem o nome nem os IDs)."""
    estacas = tuple(_arredondar((e.x, e.y, e.diametro, e.inclinacao, e.azimute)) for e in contrato.estacas)
    pilares = tuple(_arredondar((p.x, p.y, p.poligono, p.rotacao, *((p.perfis,) if p.perfis else ()), *((tuple(astuple(q) for q in p.placas),) if p.placas else ()))) for p in contrato.pilares)
    pecas = tuple((q.marca, q.aco, q.bitola_mm, q.quantidade, q.comprimento_cm, q.grupos)
                  for q in armacao.posicoes())
    return (_arredondar(contrato.contorno), _arredondar((contrato.altura, contrato.embutimento, contrato.fck,
                                                         contrato.fyk, contrato.cobrimento)), estacas, pilares, pecas)


def _armar(contrato, estacas_bloco_maior: int = 4, dimensionada=None):
    """(armação, função de desenho) do bloco; sobre uma estaca, o arranjo da D-250 com Nd = 0 (partida). Acima de
    `estacas_bloco_maior` estacas (critério blocos_estacas_bloco_maior, D-253), o desenho de bloco maior (Q.9f)."""
    if len(contrato.estacas) == 1:
        from estructo.aplicacoes import bloco_uma_estaca_desenho as bu
        from estructo.fundacoes.blocos import uma_estaca as ue
        arm = dimensionada if dimensionada is not None else ue.armar(contrato, 0.0)[0]
        return arm, bu.documento
    from estructo.aplicacoes import bloco_desenho as bd
    from estructo.fundacoes.blocos import armacao as ar
    arm = dimensionada if dimensionada is not None else ar.armar_bloco(contrato, ar.Necessidades())
    if any(p.familia == "cinta" for p in arm.pecas):
        # D-481: bloco de contorno não retangular no modelo B2=B3=B22 do escritório
        from estructo.aplicacoes import bloco_poligonal_desenho as bp
        return arm, bp.documento
    if any(p.familia == "gaiola x" for p in arm.pecas):
        # D-433 (Eng. Rodrigo, 21/11/2026): bloco de 4 ou mais estacas no arranjo do B10 da prancha 006
        from estructo.aplicacoes import bloco_maior_desenho as bm
        return arm, bm.documento
    if any(p.familia == "estribo transversal" for p in arm.pecas):
        # D-429 (Eng. Rodrigo, 21/11/2026): bloco de 2 estacas no arranjo do BE25 da prancha 007
        from estructo.aplicacoes import bloco_duas_estacas_desenho as b2
        return arm, b2.documento
    return arm, partial(bd.documento, estacas_bloco_maior=estacas_bloco_maior)


def _armados(edificio, pavimento, criterios=(), proc=None, recusados: list | None = None) -> tuple[list, list[str]]:
    """[(bloco, contrato, armação, função de desenho)] em ordem natural e os avisos (ver `documentos`). `recusados`:
    recebe (bloco, motivo) dos blocos que o processamento calculou e recusou (`impossivel_dimensionar.recusa_bloco`,
    07/12/2026); eles não saem com a armação de partida."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo.blocos import para_contrato
    feitos, avisos = [], []
    for b in sorted(getattr(pavimento, "blocos", []), key=lambda b: chave_natural(b.nome)):
        if so_tqs.ativo() and not getattr(b, "armadura_tqs", None):         # T.7e
            continue
        if recusados is not None and proc is not None and not getattr(b, "armadura_tqs", None):
            motivo = imp.recusa_bloco(proc.blocos.get(b.id))
            if motivo is not None:
                avisos.append(f"{b.nome}: impossível dimensionar ({motivo})")
                recusados.append((b, motivo))
                continue
        try:
            contrato = para_contrato(edificio, pavimento.id, b)
            limite = parametros(criterios, getattr(edificio, "norma", "NBR 6118:2023"), edificio=edificio.id,
                                elemento=b.id).estacas_bloco_maior
            dimensionada = proc.armacao(b.id) if proc is not None else None
            item = proc.blocos.get(b.id) if proc is not None else None
            if (dimensionada is not None and item.altura_ajustada is not None
                    and abs(float(b.altura) - item.altura_ajustada) > 1e-9):
                # D-428: a armação é da altura aumentada; com o modelo noutra altura ela não serve
                avisos.append(f"{b.nome}: dimensionado com h = {item.altura_ajustada * 100:.0f} cm e o modelo está com "
                              f"{float(b.altura) * 100:.0f} cm; sai com a armação de partida")
                dimensionada = None
            elif proc is not None and dimensionada is None:
                item = proc.blocos.get(b.id)
                avisos.append(f"{b.nome}: sem a armação dimensionada ({item.erro if item else 'não processado'}); "
                              "sai com a de partida")
            if getattr(b, "armadura_tqs", None):       # T.5N3b: posições do desenho do bloco do TQS
                from estructo.tqs.armadura_blocos import armacao_importada
                try:
                    base = _armar(contrato, int(limite), dimensionada)[0]     # o arranjo (linhas, níveis)
                    dimensionada, _av = armacao_importada(contrato, b.armadura_tqs, base=base)
                except ForaDoDominio as erro:
                    if so_tqs.ativo():
                        so_tqs.anotar(so_tqs.FORA, "Blocos", pavimento.nome, b.nome,
                                      "arranjo do desenho do TQS que o Estructo ainda não desenha")
                        continue
                    avisos.append(f"{b.nome}: {erro}")
            arm, desenhar = _armar(contrato, int(limite), dimensionada)
            arm, painel = _com_painel(contrato, arm, b, proc)
        except (ForaDoDominio, ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            avisos.append(f"{b.nome}: {erro}")
            continue
        feitos.append((b, contrato, arm, _com_aplicacao(desenhar, b.id, painel)))
    return feitos, avisos


def _com_painel(contrato, arm, bloco, proc) -> tuple:
    """Painel «Armadura longitudinal» do editor (TQS V26, D-723): (armação com a bitola e a quantidade impostas
    pelo engenheiro em `bloco.armadura_editor`, campos do painel com o As,calc do dimensionamento). Só no arranjo de 2
    estacas; nos outros, (armação, [])."""
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos import painel_longitudinal as pl
    item = proc.blocos.get(bloco.id) if proc is not None else None
    nec = getattr(item, "necessidades", None) or ar.Necessidades()
    campos = pl.campos_duas_estacas(contrato, arm, nec)
    impostas = dict(getattr(bloco, "armadura_editor", None) or {})
    if not campos or not impostas or so_tqs.ativo():          # T.7e: a armadura do TQS sai como veio
        return arm, campos
    arm = ar.impor_longitudinal_duas(contrato, arm, impostas)
    return arm, pl.campos_duas_estacas(contrato, arm, nec)


def _com_aplicacao(desenhar, bloco_id: str, painel: list):
    """O documento leva o id do bloco e os campos do painel do editor (`aplicacao["longitudinal"]`)."""
    if not painel:
        return desenhar
    from estructo.fundacoes.blocos import painel_longitudinal as pl

    def feito(contrato, arm):
        doc = desenhar(contrato, arm)
        if isinstance(doc.aplicacao, dict):
            doc.aplicacao = {**doc.aplicacao, "bloco_id": bloco_id,
                             "longitudinal": [pl.para_dict(c) for c in painel]}
        return doc
    return feito


def _guardar_exigido(doc, armacoes: list) -> None:
    """P.15d2: o As que o dimensionamento pediu por marca, para a conferência adotada × calculada do editor."""
    from estructo.aplicacoes import conferencia_armadura as ca
    from estructo.fundacoes.blocos import armacao as ar
    exigido = ca.juntar(*(ca.por_ferro(doc, ar.exigencias(a), a.pecas) for a in armacoes))
    if exigido and isinstance(doc.aplicacao, dict):
        doc.aplicacao["exigido"] = exigido


def chaves_de_igualacao(edificio, pavimento, criterios=(), proc=None) -> dict[str, tuple]:
    """«Igualar elementos similares» (21/11/2026): id do bloco → `assinatura` (geometria e armação), para
    `modelo.igualacao.igualar`."""
    feitos, _ = _armados(edificio, pavimento, criterios, proc)
    return {b.id: assinatura(contrato, arm) for b, contrato, arm, _d in feitos}


def documentos(edificio, pavimento, criterios=(), proc=None) -> tuple[list, list[str]]:
    """(documentos em ordem crescente, avisos). Cada documento tem o `pavimento_id` do bloco; o bloco que não detalha
    vira aviso com o nome dele. `criterios`: as sobrescritas do projeto (`Projeto.criterios`), para os valores efetivos
    dos critérios de blocos de cada bloco. `proc`: o `fundacoes.blocos.processamento.ProcessamentoBlocos` (fatia de
    blocos); com ele o bloco sai com a armação dimensionada pelo pórtico, sem ele com a de partida, avisada; o bloco
    calculado e recusado (ERRO na Central) sai só com a planta e a tarja «IMPOSSÍVEL DIMENSIONAR» (07/12/2026).

    Igualação (Eng. Rodrigo, 21/11/2026): por padrão cada bloco sai no seu detalhe. Os blocos igualados pelo botão
    «Igualar elementos similares» (`modelo.igualacao`, campo `igualado`) saem no detalhe do primeiro («B1=B2», com o
    `multiplicador`) e cada um dos outros no seu, com a tarja «Elemento IGUALADO»; o que deixou de ter a mesma
    geometria e armação do primeiro sai no detalhe próprio, sem tarja, avisado."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.desenho.tarja_igualado import tarjar
    recusados: list = []
    feitos, avisos = _armados(edificio, pavimento, criterios, proc, recusados)
    por_id = {b.id: (b, contrato, arm, desenhar) for b, contrato, arm, desenhar in feitos}
    grupos: dict[str, list] = {}
    for b, contrato, arm, desenhar in feitos:
        cabeca = getattr(b, "igualado", "") or b.id
        if cabeca != b.id and (cabeca not in por_id
                               or assinatura(contrato, arm) != assinatura(por_id[cabeca][1], por_id[cabeca][2])):
            avisos.append(f"{b.nome}: igualado, mas não tem mais a mesma geometria e armação do primeiro do grupo; "
                          "sai no detalhe próprio")
            cabeca = b.id
        grupos.setdefault(cabeca, []).append((b.nome, contrato, arm, desenhar))
    docs = []
    for membros in grupos.values():
        nome = "=".join(m[0] for m in membros)
        _n, contrato, arm, desenhar = membros[0]
        doc = desenhar(replace(contrato, id=nome), arm)
        doc.nome, doc.pavimento_id, doc.multiplicador = nome, pavimento.id, len(membros)
        _guardar_exigido(doc, [m[2] for m in membros])       # P.15d2: a maior exigência dos igualados
        marcar_multiplicador(doc)              # «2X» ao lado de «B1=B3», como a referência 005 (P.7q)
        docs.append(doc)
        for n, c, a, d in membros[1:]:
            proprio = d(replace(c, id=n), a)
            proprio.nome, proprio.pavimento_id = n, pavimento.id
            _guardar_exigido(proprio, [a])
            tarjar(proprio, nome)
            docs.append(proprio)
    for b, motivo in recusados:               # «IMPOSSÍVEL DIMENSIONAR» (07/12/2026): a planta com a tarja
        try:
            docs.append(imp.de_bloco(edificio, pavimento.id, b, motivo))
        except (ValueError, KeyError, IndexError) as erro:
            avisos.append(f"{b.nome}: {erro}")
    docs.sort(key=lambda d: chave_natural(d.nome))
    return docs, avisos
