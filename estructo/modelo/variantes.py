"""Variantes de um edifício (pedido do Eng. Rodrigo, 21/11/2026). Sem Qt.

A cópia feita para um teste ou uma alteração pontual é uma *variante* do edifício principal: fica ligada a ele
(`Edificio.variante_de`, com descrição, data e autor em `Edificio.variante`), aparece dentro dele na árvore e não emite
pranchas. «Tornar principal» troca os papéis sem perder nada; «Comparar com o principal» lista o que mudou, casando os
elementos pelo nome (os ids da cópia são novos).
"""
from __future__ import annotations

import dataclasses
import re

AVISO_EMISSAO = "variante de edifício não emite pranchas; torne-a principal para emitir."


def principal_de(projeto, edificio):
    """O edifício principal da família de `edificio` (ele mesmo, se já for o principal)."""
    if not edificio.variante_de:
        return edificio
    return next((e for e in projeto.edificios if e.id == edificio.variante_de), edificio)


def variantes_de(projeto, edificio) -> list:
    return [e for e in projeto.edificios if e.variante_de == edificio.id]


def problema_variante(projeto, edificio) -> str:
    """Mensagem se a ligação da variante está quebrada (sem principal, ou principal que também é variante)."""
    alvo = next((e for e in projeto.edificios if e.id == edificio.variante_de), None)
    if alvo is None:
        return "variante de um edifício que não existe mais."
    if alvo.variante_de:
        return f"variante de outra variante ({alvo.nome}); ligue ao principal."
    return ""


def nome_da_variante(projeto, principal) -> str:
    """Nome do principal + -V1, -V2… (o próximo livre no projeto)."""
    base = re.sub(r"-V\d+$", "", principal.nome)
    usados = {e.nome for e in projeto.edificios}
    n = 1
    while f"{base}-V{n}" in usados:
        n += 1
    return f"{base}-V{n}"


def criar_variante(projeto, origem, descricao: str = "", data: str = "", autor: str = "", nome: str = ""):
    """Duplica `origem` como variante do principal dela (variante de variante liga ao mesmo principal)."""
    from estructo.modelo import duplicar_edificio
    principal = principal_de(projeto, origem)
    nova = duplicar_edificio(projeto, origem, nome or nome_da_variante(projeto, principal))
    nova.variante_de = principal.id
    nova.variante = {"descricao": descricao.strip(), "data": data, "autor": autor}
    nova.folhas, nova.documentos, nova.vistas_folha = [], [], []    # a variante não emite: sem lista de emissão
    return nova


def tornar_principal(projeto, variante) -> None:
    """A variante assume o lugar do principal: o antigo principal e as outras variantes passam a variantes dela.
    O antigo principal guarda a descrição «Principal até <data>» para não se perder."""
    if not variante.variante_de:
        return
    antigo = principal_de(projeto, variante)
    familia = [antigo] + [e for e in variantes_de(projeto, antigo) if e is not variante]
    info = dict(variante.variante)
    variante.variante_de, variante.variante = "", {}
    for e in familia:
        e.variante_de = variante.id
    antigo.variante = {"descricao": "Principal anterior", "data": info.get("data", ""), "autor": info.get("autor", "")}
    # a lista de emissão (folhas e documentos) é do principal: passa para o novo
    variante.folhas, antigo.folhas = antigo.folhas, []
    variante.documentos, antigo.documentos = antigo.documentos, []
    variante.vistas_folha, antigo.vistas_folha = antigo.vistas_folha, []
    # a ordem no projeto: o novo principal ocupa a posição do antigo
    i, j = projeto.edificios.index(antigo), projeto.edificios.index(variante)
    projeto.edificios[i], projeto.edificios[j] = projeto.edificios[j], projeto.edificios[i]


# --- comparação ---------------------------------------------------------------------------------------------------

def _sem_ids(valor):
    """O conteúdo sem os ids (novos na cópia) e sem as referências por id: o que fica é o que se vê no projeto. As vigas
    do contorno da laje também são ids (a laje dividida por viga, D-510, as preenche)."""
    if dataclasses.is_dataclass(valor) and not isinstance(valor, type):
        valor = {f.name: getattr(valor, f.name) for f in dataclasses.fields(valor)}
    if isinstance(valor, dict):
        return {k: _sem_ids(v) for k, v in valor.items()
                if not (k == "id" or k.endswith("_id") or k.endswith("_ids") or k in ("alvo", "religar", "vigas_contorno"))}
    if isinstance(valor, (list, tuple)):
        return [_sem_ids(v) for v in valor]
    if isinstance(valor, float):
        return round(valor, 9)
    return valor


def _por_nome(itens) -> dict:
    saida = {}
    for k, item in enumerate(itens):
        nome = getattr(item, "nome", "") or f"#{k + 1}"
        while nome in saida:
            nome += "'"
        saida[nome] = item
    return saida


def _comparar_lista(rotulo: str, a, b, saida: list[str], onde: str = "") -> None:
    pa, pb = _por_nome(a), _por_nome(b)
    pref = f"{onde} › " if onde else ""
    for nome in sorted(pa.keys() - pb.keys()):
        saida.append(f"{pref}{rotulo} {nome}: removido na variante")
    for nome in sorted(pb.keys() - pa.keys()):
        saida.append(f"{pref}{rotulo} {nome}: acrescentado na variante")
    for nome in sorted(pa.keys() & pb.keys()):
        da, db = _sem_ids(pa[nome]), _sem_ids(pb[nome])
        if da != db:
            campos = sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))
            saida.append(f"{pref}{rotulo} {nome}: mudou {', '.join(ROTULOS.get(c, c) for c in campos)}")


# nome dos campos na lista de diferenças; os que não estão aqui saem com o nome do modelo
ROTULOS = {"b": "a largura b", "h": "a altura h", "x": "a posição x", "y": "a posição y", "angulo": "o ângulo",
           "pontos": "a geometria", "espessura": "a espessura", "lances": "as seções", "cargas": "as cargas",
           "fck": "o fck", "fck_pilares": "o fck dos pilares", "fck_fundacoes": "o fck das fundações",
           "fck_protendidos": "o fck dos protendidos", "fck_vigas_protendidas": "o fck das vigas protendidas", "protendido": "a marca de protendido",
           "cota": "a cota", "pe_direito": "o pé-direito", "altura": "a altura", "tipo": "o tipo", "repeticoes": "as repetições",
           "uso": "o uso", "fundacao": "a fundação", "modelo_estrutural": "o modelo estrutural", "norma": "a norma",
           "caa": "a CAA", "controle_rigoroso": "o controle rigoroso", "cobrimentos_usuario": "os cobrimentos",
           "vento": "o vento", "empuxo": "o empuxo", "tipo_estrutura": "o tipo de estrutura",
           "pre_moldado": "os dados das peças pré-moldadas"}

LISTAS_DO_PAVIMENTO = (("vigas", "Viga"), ("lajes", "Laje"), ("aberturas", "Abertura"), ("escadas", "Escada"),
                       ("blocos", "Bloco"), ("sapatas", "Sapata"), ("tubuloes", "Tubulão"), ("vigas_alavanca", "Viga alavanca"),
                       ("muros", "Muro"), ("cortinas", "Cortina de estacas"), ("consolos", "Consolo"), ("sondagens", "Sondagem"), ("furos_viga", "Furo em viga"))
CAMPOS_DO_EDIFICIO = ("uso", "fundacao", "modelo_estrutural", "norma", "fck", "fck_pilares", "fck_fundacoes", "fck_protendidos", "fck_vigas_protendidas", "caa",
                      "controle_rigoroso", "cobrimentos_usuario", "vento", "empuxo", "tipo_estrutura", "pre_moldado")
CAMPOS_DO_PAVIMENTO = ("cota", "pe_direito", "tipo", "repeticoes", "fck", "fck_pilares", "protendido")


def comparar(projeto, principal, variante) -> list[str]:
    """O que a variante tem de diferente do principal: dados do edifício, pavimentos, pilares, elementos de cada
    pavimento (casados pelo nome) e critérios próprios. Lista vazia: iguais."""
    saida: list[str] = []
    for campo in CAMPOS_DO_EDIFICIO:
        if _sem_ids(getattr(principal, campo)) != _sem_ids(getattr(variante, campo)):
            saida.append(f"Edifício: mudou {ROTULOS.get(campo, campo)}")
    pa, pb = _por_nome(principal.pavimentos), _por_nome(variante.pavimentos)
    for nome in pa.keys() - pb.keys():
        saida.append(f"Pavimento {nome}: removido na variante")
    for nome in pb.keys() - pa.keys():
        saida.append(f"Pavimento {nome}: acrescentado na variante")
    for nome in [n for n in pa if n in pb]:
        a, b = pa[nome], pb[nome]
        mudou = [c for c in CAMPOS_DO_PAVIMENTO if _sem_ids(getattr(a, c)) != _sem_ids(getattr(b, c))]
        if mudou:
            saida.append(f"Pavimento {nome}: mudou {', '.join(ROTULOS.get(c, c) for c in mudou)}")
        for lista, rotulo in LISTAS_DO_PAVIMENTO:
            _comparar_lista(rotulo, getattr(a, lista), getattr(b, lista), saida, nome)
    _comparar_lista("Pilar", principal.pilares, variante.pilares, saida)
    _comparar_lista("Barra metálica", principal.barras_metalicas, variante.barras_metalicas, saida)
    _comparar_lista("Chapa metálica", principal.chapas_metalicas, variante.chapas_metalicas, saida)
    _comparar_lista("Grupo de parafusos", principal.parafusos_metalicos, variante.parafusos_metalicos, saida)
    _comparar_lista("Solda", principal.soldas_metalicas, variante.soldas_metalicas, saida)
    _comparar_lista("Ligação", principal.ligacoes_metalicas, variante.ligacoes_metalicas, saida)
    _comparar_lista("Ligação dimensionada", principal.ligacoes_projeto, variante.ligacoes_projeto, saida)
    _comparar_lista("Nó", principal.nos_metalicos, variante.nos_metalicos, saida)
    _comparar_lista("Carga em plano", principal.cargas_de_plano, variante.cargas_de_plano, saida)
    saida += _comparar_criterios(projeto, principal, variante)
    return saida


def _comparar_criterios(projeto, principal, variante) -> list[str]:
    """Pelo valor efetivo (sobrescrita do edifício ou do pavimento, senão o do escritório ou o da norma): a cópia
    nasce com o conjunto próprio de critérios, e só o que vale diferente conta."""
    from estructo import criterios as cr
    pavs = {p.nome: p for p in principal.pavimentos}
    alvos = {principal.id, variante.id} | {p.id for p in principal.pavimentos} | {p.id for p in variante.pavimentos}
    chaves = sorted({c.chave for c in projeto.criterios if c.alvo in alvos and c.chave in cr.POR_CHAVE})
    saida = []
    for chave in chaves:
        pontos = [("", None, None)] + [(p.nome, pavs[p.nome].id, p.id) for p in variante.pavimentos if p.nome in pavs]
        for nome_pav, pa, pb in pontos:
            a = cr.valor_efetivo(chave, projeto.criterios, principal.norma, edificio=principal.id, pavimento=pa).valor
            b = cr.valor_efetivo(chave, projeto.criterios, variante.norma, edificio=variante.id, pavimento=pb).valor
            if a != b:
                saida.append(f"Critério {chave}{f' ({nome_pav})' if nome_pav else ''}: {a} → {b}")
                break
    return saida
