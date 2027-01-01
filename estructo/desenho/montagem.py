"""Montagem automática das folhas pelos critérios de pranchas (P.7e, D.2O.3). Sem Qt.

Planeja onde cada documento entra e devolve uma diferença só (um Ctrl+Z desfaz a montagem toda); o edifício volta ao
estado de antes ao fim do planejamento. As vistas que já estão nas folhas não se mexem (o arranjo manual aceito fica,
PLANEJAMENTO 18.x «Montagem automática»), e um documento que já tem vista em alguma folha não entra de novo.

- Ordenação «Manter a sequência numérica»: os documentos em ordem natural do nome (P2 antes de P10), folha a folha;
  quando um não cabe na folha atual, passa para a seguinte e a sequência não volta para trás.
- Ordenação «Otimizar a área útil»: do maior para o menor (área no papel), cada um na primeira folha em que cabe
  (first fit decreasing).
- Caderno com «permitir redução de escala»: o documento que não cabe na escala dele tenta as escalas usuais seguintes
  (ESCALAS_USUAIS), da maior para a menor.
O lugar dentro da folha é o de `folha.lugar_livre`: varredura de cima para baixo e da esquerda para a direita, fora das
áreas reservadas e da relação do aço, com o espaçamento dos critérios. A relação do aço cresce para baixo com cada
documento com ferro, por isso a coluna dela fica livre, e ela não pode sair da área útil. O que não coube volta em `nao_couberam`, para a
lista de emissão (P.7k) criar as folhas novas no formato de `formato_das_folhas`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from estructo.desenho import folha as fl

# escalas usuais de desenho (1:N) para a redução do caderno; hipótese, as do critério de plotagem do escritório
ESCALAS_USUAIS = (1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 150, 200, 250, 500, 1000)


@dataclass
class ResultadoMontagem:
    diferenca: object                                      # comandos.Diferenca
    nao_couberam: list = field(default_factory=list)       # ids dos documentos
    reduzidos: dict = field(default_factory=dict)          # id → (escala do documento, escala usada)


def formato_das_folhas(criterios=None) -> str:
    """O formato das folhas novas: o do caderno quando ligado, senão o da prancha."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    return c.formato_caderno if c.caderno else c.formato


def chave_natural(nome: str) -> list:
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.casefold()) for t in re.split(r"(\d+)", nome) if t]


def _tamanho(doc, escala: int) -> tuple[float, float]:
    c = fl.caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
    return (c[2] - c[0]) * 1000.0 / escala, (c[3] - c[1]) * 1000.0 / escala


def _escalas(doc, c) -> list[int]:
    if not (c.caderno and c.permitir_reducao_escala):
        return [doc.escala]
    return [doc.escala] + [e for e in ESCALAS_USUAIS if e > doc.escala]


def _relacao_livre(edificio, folha, c) -> bool:
    """A relação do aço cabe na área útil da folha sem cruzar nenhuma vista."""
    rel = fl.caixa_da_relacao(edificio, folha, c)
    if rel is None:
        return True
    docs = {d.id: d for d in edificio.documentos}
    from estructo.desenho import relacao_prancha as rp
    if rp._com_coluna_de_notas(folha, c):
        # 09/12/2026 (VP201 da OBRA-3): na folha das protendidas a relação pode ficar no vão de dentro de um detalhe
        caixas = [b for v in fl.vistas_da_folha(edificio, folha.id) if v.documento_id in docs
                  for b in rp.caixas_dos_objetos(v, docs[v.documento_id])]
        pedacos = rp.caixas(rp.desenho(edificio, folha, c))
        papel = fl.papel_da_folha(folha, c)
        return all(fl.cabe_relacao(q, papel) for q in pedacos) and \
            not any(fl._cruza(r, q) for r in caixas for q in pedacos)
    caixas = [fl.caixa_no_papel(v, docs[v.documento_id]) for v in fl.vistas_da_folha(edificio, folha.id)
              if v.documento_id in docs]
    return fl.cabe_relacao(rel, fl.papel_da_folha(folha, c)) and not any(r is not None and fl._cruza(r, rel) for r in caixas)


def _tem_aco(doc) -> bool:
    """O documento põe linhas na relação do aço da folha: ferros que formam barra ou, na reserva do DXF do TQS (T.8),
    a tabela de ferros declarada. EO.5b (07/12/2026, OBRA-3 folha 008): a reserva não tem ferro inteligente, então a
    montagem não reservava a coluna nem conferia a relação, e a tabela, que virou dupla, cobriu o P25."""
    from estructo.desenho import relacao_ferros as rf
    from estructo.tqs import reserva_dxf as rd
    return bool(rf._ferros(doc)) or bool(rd.posicoes_declaradas(doc))


def _tentar(edificio, folha, doc, c, voltar_ao_topo=True):
    """(diferença, escala) da vista do documento na folha, ou None se não cabe em nenhuma escala permitida.

    A relação do aço da folha cresce para baixo com cada documento com ferro (P.7d): o documento com ferro fica fora
    da coluna da relação, e com ele na folha a relação ainda tem de caber na área útil sem cruzar nenhuma vista."""
    from estructo.desenho import relacao_prancha as rp
    from estructo.modelo import comandos as cm
    com_ferro = _tem_aco(doc)
    evitar = [rp.coluna(folha, c)] if com_ferro else []
    # OBRA-3 R02, entrega 026 (09/12/2026): na folha das protendidas com a coluna de notas, o detalhe que não cabe ao
    # lado da coluna da relação passa por cima dela, e a relação começa logo abaixo dele (`relacao_prancha.desenho`)
    por_cima = com_ferro and rp._com_coluna_de_notas(folha, c)
    from estructo.desenho import localizacao_dos_pilares as lp
    reserva = lp.reserva(edificio, folha, doc, c)                    # AS.2w: o canto do esquema dos pilares, à esquerda do carimbo
    if reserva is lp.NAO_CABE:
        return None
    evitar += reserva
    for escala in _escalas(doc, c):
        largura, altura = _tamanho(doc, escala)
        pos = fl.lugar_livre(edificio, folha, largura, altura, c, evitar, voltar_ao_topo)
        if pos is None and por_cima:
            pos = fl.lugar_livre(edificio, folha, largura, altura, c, [], voltar_ao_topo)
        if pos is None:
            continue
        try:
            dif = fl.inserir_vista(edificio, folha.id, doc.id, escala, pos, c)
        except cm.ComandoRecusado:
            return None
        if not com_ferro:
            return dif, escala
        cm.aplicar(edificio, dif)
        try:
            ok = _relacao_livre(edificio, folha, c)
        finally:
            cm.reverter(edificio, dif)
        return (dif, escala) if ok else None
    return None


def montar(edificio, folha_ids, documento_ids=None, criterios=None, ordem=None,
           preencher_vaos: bool = False) -> ResultadoMontagem:
    """Distribui os documentos (todos os que ainda não têm vista, se `documento_ids` é None) nas folhas dadas.
    `ordem` (ids): a sequência pedida por quem puxa os detalhes (P.7k, por pavimento), no lugar da ordem natural do
    nome; «Otimizar a área útil» continua do maior para o menor. `preencher_vaos` (D-1546, vigas): o que vem depois
    de um detalhe que não coube ainda entra nos vãos da folha, como a entrega (OBRA-1 015: V107 ao lado da V104)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import ORDENACOES, CriteriosPranchas
    c = criterios or CriteriosPranchas()
    folhas = [f for i in folha_ids for f in edificio.folhas if f.id == i]
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    from estructo.desenho.tarja_igualado import fora_do_projeto
    # 25/11/2026: o desenho tirado da folha de propósito (fora do projeto) não volta sozinho pela montagem
    from estructo.desenho.detalhe3d_folha import e_detalhe_bim_salvo
    # 01/12/2026: o detalhe BIM salvo no modelo é a matriz da lista de detalhes típicos; na folha entra uma cópia
    docs = [d for d in edificio.documentos if d.id not in com_vista and not e_detalhe_bim_salvo(d)
            and (documento_ids is None and not fora_do_projeto(d) or documento_ids is not None and d.id in documento_ids)]
    otimizar = c.ordenacao == ORDENACOES[1]
    if otimizar:
        docs.sort(key=lambda d: (-_tamanho(d, d.escala)[0] * _tamanho(d, d.escala)[1], chave_natural(d.nome)))
    elif ordem is not None:
        posicao = {i: k for k, i in enumerate(ordem)}
        docs.sort(key=lambda d: (posicao.get(d.id, len(posicao)), chave_natural(d.nome)))
    else:
        docs.sort(key=lambda d: chave_natural(d.nome))
    feitas, resultado, atual, montadas = [], ResultadoMontagem(None), 0, set()
    try:
        for doc in docs:
            if not otimizar and resultado.nao_couberam and not preencher_vaos:
                # OBRA-3 R02, folha 006 (Eng. Rodrigo, 08/12/2026 21h31 Cuiabá): em ordem crescente, da esquerda para a
                # direita e de cima para baixo; o que vem depois de um que não coube não volta para trás preencher o
                # vão (P303 entrava antes do P11): segue com ele para a folha de continuação
                resultado.nao_couberam.append(doc.id)
                continue
            inicio = 0 if otimizar else atual
            for k in range(inicio, len(folhas)):
                # OBRA-3 R02, folha 011: depois do primeiro detalhe que a montagem pôs na folha, o seguinte não volta
                # ao alto dela preencher um vão (a V28 entrava depois da V16); antes dele, uma vista posta à mão no pé
                # da folha não impede começar do alto
                tentativa = _tentar(edificio, folhas[k], doc, c, otimizar or k not in montadas)
                if tentativa is not None:
                    dif, escala = tentativa
                    cm.aplicar(edificio, dif)                  # a próxima vista vê esta
                    feitas.append(dif)
                    if escala != doc.escala:
                        resultado.reduzidos[doc.id] = (doc.escala, escala)
                    atual = k
                    montadas.add(k)
                    break
            else:
                resultado.nao_couberam.append(doc.id)
    finally:
        for dif in reversed(feitas):
            cm.reverter(edificio, dif)
    resultado.diferenca = cm._juntar("Montar folhas", edificio, feitas)
    return resultado


def redistribuir(edificio, folha_id: str, criterios=None) -> ResultadoMontagem:
    """Pedido de 25/11/2026: «Redistribuir» reorganiza as vistas que já estão na folha (por exemplo, depois de apagar
    um detalhe), pela mesma regra da montagem automática: ordem natural do nome (ou do maior para o menor, com
    «Otimizar a área útil»), cada vista no primeiro lugar livre de `folha.lugar_livre`, longe da coluna da relação do
    aço. A escala e o recorte de cada vista ficam; só a posição muda. Uma diferença só (um Ctrl+Z desfaz tudo). A vista
    que não cabe mais fica onde estava e volta em `nao_couberam` (ids das vistas)."""
    from estructo.desenho import relacao_prancha as rp
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import ORDENACOES, CriteriosPranchas
    c = criterios or CriteriosPranchas()
    folha = next((f for f in edificio.folhas if f.id == folha_id), None)
    resultado = ResultadoMontagem(cm.Diferenca("Redistribuir a folha", edificio.id))
    if folha is None:
        return resultado
    docs = {d.id: d for d in edificio.documentos}
    vistas = [v for v in fl.vistas_da_folha(edificio, folha_id) if v.documento_id in docs]
    if not vistas:
        return resultado
    caixas = {v.id: fl.caixa_no_papel(v, docs[v.documento_id]) for v in vistas}
    if c.ordenacao == ORDENACOES[1]:
        vistas.sort(key=lambda v: (-(caixas[v.id][2] - caixas[v.id][0]) * (caixas[v.id][3] - caixas[v.id][1])
                                   if caixas[v.id] else 0.0, chave_natural(docs[v.documento_id].nome)))
    else:
        vistas.sort(key=lambda v: chave_natural(docs[v.documento_id].nome))
    feitas = []
    novas: dict[str, tuple[float, float]] = {}
    try:
        tirar = cm.apagar(edificio, [v.id for v in vistas])        # a folha fica vazia para o planejamento
        cm.aplicar(edificio, tirar)
        feitas.append(tirar)
        for v in vistas:
            r = caixas[v.id]
            if r is None:
                continue
            largura, altura = r[2] - r[0], r[3] - r[1]
            evitar = [rp.coluna(folha, c)] if _tem_aco(docs[v.documento_id]) else []
            pos = fl.lugar_livre(edificio, folha, largura, altura, c, evitar)
            if pos is None:
                resultado.nao_couberam.append(v.id)
                pos = (r[0], r[1])                          # fica onde estava
            nova = (round(pos[0] + v.posicao[0] - r[0], 1), round(pos[1] + v.posicao[1] - r[1], 1))
            novas[v.id] = nova
            volta = cm.criar(edificio, _com_posicao(v, nova))   # a próxima vista vê esta
            cm.aplicar(edificio, volta)
            feitas.append(volta)
    finally:
        for dif in reversed(feitas):
            cm.reverter(edificio, dif)
    difs = [cm.alterar(edificio, v.id, posicao=novas[v.id]) for v in vistas
            if v.id in novas and tuple(novas[v.id]) != tuple(v.posicao)]
    resultado.diferenca = cm.Diferenca("Redistribuir a folha", edificio.id,
                                       alterados=tuple(e for d in difs for e in d.alterados))
    return resultado


def _com_posicao(vista, posicao):
    import copy
    nova = copy.deepcopy(vista)
    nova.posicao = posicao
    return nova
