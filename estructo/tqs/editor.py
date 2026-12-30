"""T.7: as posições do TQS conferidas viram barras do editor de armaduras (ferro inteligente da Fase P). Sem Qt.

O detalhe gerado com a armadura importada do TQS (viga, pilar, bloco, sapata e planta de armação de lajes, T.5N) fica
travado inteiro no editor (T.5N2b/T.5N3d). «TQS › Ferros no editor» solta, detalhe a detalhe, as posições que conferem
com a tabela de ferros do próprio TQS (T.6, `conferencia.posicoes_divergentes`):

- cada ferro de posição conferida ganha a origem «importado do TQS» (`Ferro.origem = "tqs"`) e passa a ser um ferro
  comum do editor (grips, janela do ferro, renumerar, apagar, ferros novos ao lado), ligado ao elemento importado pelo
  `aplicacao` do detalhe (o mesmo de antes) e pelo `DocumentoDesenho.tqs_editor`;
- a posição divergente (T.6b) não vira ferro do editor: continua travada (`DocumentoDesenho.editaveis` não a entrega,
  hipótese conservadora: o desenho lido não é o que o TQS listou, conferir antes); o erro TQS-TAB segue na Central;
- o elemento sem a tabela de ferros do TQS (sem conferência) não é levado: não há posição conferida;
- «Tornar editável» no próprio editor (T.7b, Eng. Rodrigo 30/12/2026: «tornar editável a armadura lida») solta o detalhe
  aberto inteiro (`preparar(..., todas=True)`): é o engenheiro que pede, com o desenho na frente, então as posições que
  divergem da tabela e as do elemento sem tabela também ficam livres, apontadas em `tqs_editor["divergentes"]` e
  `["sem_tabela"]`; o erro TQS-TAB segue na Central;
- trava de cálculo: o detalhe passa a «Editada» (P.7j), e o Detalhar elementos / o Processar não o refazem nem o apagam
  (`aplicacoes.detalhar`: só «Gerada» se refaz; o levado ao editor também não sai quando o grupo de iguais se divide).
  «Refazer pelo cálculo» e «Liberar armadura do TQS» continuam pedidos explícitos do engenheiro (com confirmação) e
  tiram a marca.

A tabela geral e o resumo de aço continuam saindo dos ferros do detalhe pelo `desenho/tabela_aco.py` (a relação de
ferros não muda com a origem), e o desenho continua o das pranchas do escritório (os objetos são os mesmos).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace

from estructo.desenho import documento as dd
from estructo.desenho import verificacao as vf
from estructo.tqs.trava import armadura_do_detalhe

ORIGEM = "tqs"


@dataclass
class Levados:
    """O resultado do «Ferros no editor»: a diferença (um desfazer) e o relatório por detalhe."""
    diferenca: object
    linhas: list = field(default_factory=list)          # (rótulo, texto) da janela de consulta
    detalhes: int = 0
    posicoes: int = 0
    travadas: int = 0


def levado(doc) -> bool:
    """O detalhe já foi levado ao editor (T.7)."""
    return bool(getattr(doc, "tqs_editor", None))


def posicoes_do_detalhe(doc) -> list[int]:
    """As marcas (N) dos ferros do detalhe, em ordem."""
    return sorted({o.ferro.marca for o in doc.objetos if o.ferro is not None})


def _nome(achada, doc) -> str:
    return doc.nome if achada.tipo == "laje" else achada.elemento.nome


def preparar(edificio, doc, todas: bool = False) -> tuple[dd.DocumentoDesenho | None, str]:
    """(o detalhe levado ao editor, texto) ou (None, por que não). Não muda o `doc`. `todas`: «Tornar editável», que
    solta também as posições divergentes e o detalhe sem a tabela de ferros do TQS."""
    from estructo.tqs.conferencia import posicoes_divergentes
    if levado(doc) and not (todas and doc.tqs_editor.get("travadas")):
        return None, "já está no editor"
    achada = armadura_do_detalhe(edificio, doc)
    if achada is None:
        return None, "sem armadura importada do TQS"
    sem_tabela = achada.dados.get("tabela") is None
    if sem_tabela and not todas:
        return None, "sem a tabela de ferros do TQS: sem conferência, nenhuma posição vai ao editor"
    # no detalhe que já está no editor, só as travadas: a posição que o engenheiro desenhou depois não é do TQS
    antes = doc.tqs_editor if levado(doc) else {}
    marcas = [n for n in posicoes_do_detalhe(doc) if not antes or n in antes.get("travadas", ())]
    if not marcas:
        return None, "sem ferros no detalhe"
    divergentes = set() if sem_tabela else posicoes_divergentes(edificio, achada.elemento, achada.face or None)
    apontadas = [n for n in marcas if n in divergentes]
    travadas = [] if todas else apontadas
    livres = [n for n in marcas if n not in travadas]
    if not livres:
        return None, f"nenhuma posição confere com a tabela do TQS ({', '.join(f'N{n}' for n in travadas)})"
    novo = copy.deepcopy(doc)
    for o in novo.objetos:
        if o.ferro is not None and o.ferro.marca in livres:
            o.ferro = replace(o.ferro, origem=ORIGEM)
    novo.tqs_editor = {"tipo": achada.tipo, "elemento": getattr(achada.elemento, "id", ""), "face": achada.face,
                       "posicoes": sorted({*antes.get("posicoes", ()), *livres}), "travadas": travadas,
                       **({"divergentes": apontadas} if todas and apontadas else {}),
                       **({"sem_tabela": True} if sem_tabela else {})}
    novo.verificacao = vf.estado_apos_edicao(doc.verificacao)       # «Gerada» → «Editada»: o cálculo não refaz
    texto = f"{len(livres)} posição(ões) no editor ({', '.join(f'N{n}' for n in livres)})"
    if travadas:
        texto += f"; travadas por divergir da tabela do TQS: {', '.join(f'N{n}' for n in travadas)}"
    elif apontadas:
        texto += f"; divergem da tabela do TQS, conferir: {', '.join(f'N{n}' for n in apontadas)}"
    elif sem_tabela:
        texto += "; sem a tabela de ferros do TQS para conferir"
    return novo, texto


def levar_ao_editor(edificio, documento_ids=None, todas: bool = False):
    """«TQS › Ferros no editor»: os detalhes `documento_ids` (todos do edifício, se None) com armadura do TQS e tabela de
    ferros conferida viram detalhes do editor; uma diferença só (um desfazer). Recusa se nenhum detalhe vai. `todas`: «Tornar
    editável» do editor (`preparar`)."""
    from estructo.modelo import comandos as cm
    pedidos = None if documento_ids is None else set(documento_ids)
    res = Levados(None)
    alterados = []
    for doc in getattr(edificio, "documentos", []) or []:
        if pedidos is not None and doc.id not in pedidos:
            continue
        if pedidos is None and armadura_do_detalhe(edificio, doc) is None:
            continue                                     # o detalhe do Estructo não entra no relatório
        novo, texto = preparar(edificio, doc, todas)
        res.linhas.append((doc.nome, texto))
        if novo is None:
            continue
        res.detalhes += 1
        res.posicoes += len(novo.tqs_editor["posicoes"])
        res.travadas += len(novo.tqs_editor["travadas"])
        alterados.append(cm.Entrada(doc.id, "DocumentoDesenho", "", antes=copy.deepcopy(doc), depois=novo))
    if not alterados:
        motivo = res.linhas[0][1] if len(res.linhas) == 1 else "nenhum detalhe do TQS com posição conferida"
        raise cm.ComandoRecusado(f"{'Tornar editável' if todas else 'Ferros no editor'}: {motivo}")
    res.diferenca = cm.Diferenca("Posições do TQS no editor", edificio.id, alterados=tuple(alterados))
    return res


