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

from dataclasses import replace
from functools import partial

from estructo.aplicacoes.indicacoes import marcar_multiplicador
from estructo.desenho.montagem import chave_natural
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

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
    pilares = tuple(_arredondar((p.x, p.y, p.poligono, p.rotacao)) for p in contrato.pilares)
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
    arm = dimensionada if dimensionada is not None else ar.armar(contrato, ar.Necessidades())
    return arm, partial(bd.documento, estacas_bloco_maior=estacas_bloco_maior)


def documentos(edificio, pavimento, criterios=(), proc=None) -> tuple[list, list[str]]:
    """(documentos em ordem crescente, avisos). Cada documento tem o `pavimento_id` do bloco e o `multiplicador` dos
    blocos iguais; o bloco que não detalha vira aviso com o nome dele. `criterios`: as sobrescritas do projeto
    (`Projeto.criterios`), para os valores efetivos dos critérios de blocos de cada bloco. `proc`: o
    `fundacoes.blocos.processamento.ProcessamentoBlocos` (fatia de blocos); com ele o bloco sai com a armação
    dimensionada pelo pórtico, sem ele (ou se o bloco não fechou) com a de partida, avisada."""
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo.blocos import para_contrato
    grupos: dict[tuple, list] = {}
    avisos = []
    for b in sorted(getattr(pavimento, "blocos", []), key=lambda b: chave_natural(b.nome)):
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
            arm, desenhar = _armar(contrato, int(limite), dimensionada)
        except (ForaDoDominio, ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            avisos.append(f"{b.nome}: {erro}")
            continue
        grupos.setdefault(assinatura(contrato, arm), []).append((b.nome, contrato, arm, desenhar))
    docs = []
    for membros in grupos.values():
        nome = "=".join(m[0] for m in membros)
        _n, contrato, arm, desenhar = membros[0]
        doc = desenhar(replace(contrato, id=nome), arm)
        doc.nome, doc.pavimento_id, doc.multiplicador = nome, pavimento.id, len(membros)
        marcar_multiplicador(doc)              # «2X» ao lado de «B1=B3», como a referência 005 (P.7q)
        docs.append(doc)
    docs.sort(key=lambda d: chave_natural(d.nome))
    return docs, avisos
