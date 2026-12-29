"""Pavimento tipo e exceções por ocorrência (H.3, PLANEJAMENTO 5.1). Sem Qt.

Um pavimento com `repeticoes = N` guarda os elementos uma vez só e vale nas N ocorrências: editar o
elemento (comando `alterar` do H.2) muda todas. Editar uma ocorrência isolada não duplica a planta:
grava uma exceção no próprio elemento, em `excecoes["<pavimento_id>#<n>"] = {campo: valor}`, que
vale só na ocorrência n (1..N). A exceção é visível (`listar_excecoes`) e, como é um campo do
elemento, passa pela diferença, pelo rollback e pelo desfazer do H.2.

Regras:
- campo editado no tipo vale em todas as ocorrências, menos onde uma exceção fixou outro valor
  para o mesmo campo (a exceção continua, visível, até ser removida);
- o pilar atravessa plantas: a chave diz a planta e a ocorrência, e a exceção pode mudar a seção
  (`b`, `h`) do lance daquela ocorrência, além dos campos escalares do pilar;
- não variam por ocorrência: ID, nome, revisão, as próprias exceções e as relações (apoios,
  vigas do contorno, laje da abertura, nasce/morre e lances do pilar).
"""
from __future__ import annotations

import copy
import dataclasses
import re
from dataclasses import dataclass, fields
from typing import Any

from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

FIXOS = {"id", "nome", "revisao", "excecoes", "apoios", "vigas_contorno", "laje_id",
         "nasce_pavimento_id", "morre_pavimento_id", "lances", "perfil", "cargas_3d", "flambagem",
         # P.6c7d e K.10: os níveis vinculados valem em todas as ocorrências (o derivado é que varia, `niveis`)
         "nivel_topo", "nivel_base", "nivel_inicio", "nivel_fim",
         "regiao"}                      # PRE.9: a etapa diz até que piso a região está montada
# o pilar atravessa várias plantas: posição, giro, inserção e apoio na base não variam por ocorrência
# (mudá-los numa ocorrência seria outro pilar; registro no PROGRESSO do H.3)
FIXOS_PILAR = {"x", "y", "angulo", "insercao", "nasce_em", "inclinado", "forma", "topo_dx", "topo_dy", "estiramento",
               "semirrigidas"}          # MET.43c: a placa de base é uma só
CAMPOS_DO_LANCE = ("b", "h")


def chave(pavimento_id: str, indice: int) -> str:
    return f"{pavimento_id}#{indice}"


def ler_chave(texto: str) -> tuple[str, int] | None:
    """Só a forma canônica "<pavimento_id>#<n>", n inteiro ≥ 1 em dígitos ASCII sem zero à esquerda."""
    pav_id, sep, n = texto.partition("#") if isinstance(texto, str) else ("", "", "")
    if not sep or not pav_id or not re.fullmatch(r"[1-9][0-9]*", n):
        return None
    return pav_id, int(n)


def campos_variaveis(elemento: Any) -> set[str]:
    nomes = {f.name for f in fields(elemento)} - FIXOS
    if isinstance(elemento, el.Pilar):
        nomes = (nomes - FIXOS_PILAR) | set(CAMPOS_DO_LANCE)
    if getattr(elemento, "perfil", "") or any(lc.perfil for lc in getattr(elemento, "lances", ())):
        nomes -= {"b", "h", "secoes_trecho"}               # MET.20b: a seção é a do perfil, igual em todas
    return nomes


@dataclass(frozen=True)
class Excecao:
    """Linha visível de uma exceção (árvore, inspector, auditoria)."""
    elemento_id: str
    elemento: str
    pavimento_id: str
    pavimento: str
    indice: int
    campos: tuple[tuple[str, Any], ...]


def resolver(elemento: Any, pavimento_id: str, indice: int) -> Any:
    """Cópia do elemento como ele é na ocorrência `indice` da planta (com a exceção aplicada)."""
    copia = copy.deepcopy(elemento)
    copia.excecoes = {}
    valores = elemento.excecoes.get(chave(pavimento_id, indice), {}) if isinstance(elemento.excecoes, dict) else {}
    for nome, valor in valores.items():
        if isinstance(copia, el.Pilar) and nome in CAMPOS_DO_LANCE:
            lance = copia.lance(pavimento_id)
            if lance is not None:
                setattr(lance, nome, copy.deepcopy(valor))
        elif nome == "cargas" and isinstance(valor, list):     # K.4a: exceção lida do arquivo vem como dicionário
            setattr(copia, nome, [_carga(c) for c in valor])
        elif nome == "cargas_lineares" and isinstance(valor, list):     # K.4d: idem, com os pontos em tuplas
            setattr(copia, nome, [_carga_linear(c) for c in valor])
        elif nome == "estacas" and isinstance(copia, el.Laje) and isinstance(valor, list):        # SE.5: idem, as estacas do radier
            setattr(copia, nome, [el.EstacaRadier(**e) if isinstance(e, dict) else copy.deepcopy(e) for e in valor])
        elif nome == "vigas_rigidez" and isinstance(valor, list):      # SE.3f2: idem
            setattr(copia, nome, [el.VigaRigidez(**v) if isinstance(v, dict) else copy.deepcopy(v) for v in valor])
        elif nome == "nervura" and isinstance(valor, dict):            # K.3d8a: idem, fôrma e vazios
            setattr(copia, nome, el.nervura_do_dicionario(valor))
        elif nome == "etapas" and isinstance(valor, list):            # P.6c7b: idem, as etapas do muro
            from estructo.modelo.muros import etapa_do_dicionario
            setattr(copia, nome, [etapa_do_dicionario(copy.deepcopy(x)) for x in valor])
        else:
            setattr(copia, nome, copy.deepcopy(valor))
    return copia


def _carga(c: Any) -> Any:
    """Dicionário da exceção vira CargaAplicada; com campo desconhecido fica como está (a validação acusa)."""
    if isinstance(c, dict) and set(c) <= {f.name for f in dataclasses.fields(el.CargaAplicada)}:
        return el.CargaAplicada(**el._carga_do_arquivo(c))      # trecho (D-467) e região (D-468) em tuplas
    return copy.deepcopy(c)


def _carga_linear(c: Any) -> Any:
    """K.4d: dicionário vira CargaLinearLaje; com campo desconhecido fica como está (a validação acusa)."""
    if isinstance(c, dict) and set(c) <= {f.name for f in dataclasses.fields(el.CargaLinearLaje)}:
        d = dict(c)
        if isinstance(d.get("pontos"), list):
            d["pontos"] = [tuple(q) for q in d["pontos"]]
        return el.CargaLinearLaje(**d)
    return copy.deepcopy(c)


def ler(elemento: Any, pavimento_id: str, indice: int) -> Any:
    """Como `resolver`, só para leitura (desenho, sólidos): sem exceção nessa ocorrência, devolve o próprio elemento,
    sem copiar (J.7, latência do G05A). Quem recebe não pode alterar o que recebeu."""
    excecoes = elemento.excecoes if isinstance(elemento.excecoes, dict) else {}
    if not excecoes.get(chave(pavimento_id, indice)):
        return elemento
    return resolver(elemento, pavimento_id, indice)


def elementos_da_ocorrencia(edificio, pavimento_id: str, indice: int) -> list:
    """Pilares que passam pela planta e vigas, lajes e aberturas dela, resolvidos na ocorrência."""
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or not 1 <= indice <= pav.repeticoes:
        raise KeyError(f"ocorrência {indice} da planta {pavimento_id} não existe")
    pilares = [p for p in edificio.pilares if p.lance(pavimento_id) is not None]
    return [resolver(x, pavimento_id, indice) for x in (*pilares, *pav.vigas, *pav.lajes, *pav.aberturas, *pav.bordos)]


def listar_excecoes(edificio) -> list[Excecao]:
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    saida = []
    todos = (*edificio.pilares, *(x for pv in edificio.pavimentos
                                  for x in (*pv.vigas, *pv.lajes, *pv.aberturas, *pv.bordos, *getattr(pv, "escadas", ()),
                                                      *getattr(pv, "blocos", ()), *getattr(pv, "muros", ()),
                                                      *getattr(pv, "sapatas", ()), *getattr(pv, "tubuloes", ()),
                                                      *getattr(pv, "vigas_alavanca", ()),
                                                      *getattr(pv, "cortinas", ()), *getattr(pv, "sondagens", ()))))
    for x in todos:
        for k, valores in (x.excecoes.items() if isinstance(x.excecoes, dict) else ()):
            lida = ler_chave(k)
            if lida is None or not isinstance(valores, dict):
                continue
            saida.append(Excecao(x.id, x.nome, lida[0], nomes.get(lida[0], "?"), lida[1],
                                 tuple(sorted(valores.items()))))
    return sorted(saida, key=lambda e: (e.pavimento, e.indice, e.elemento))


# --- comandos (passam pelo Historico do H.2) ---------------------------------------------------
def alterar_ocorrencia(edificio, ident: str, pavimento_id: str, indice: int, **campos: Any) -> cmd.Diferenca:
    """Exceção na ocorrência `indice`: grava só os campos dados, sem tocar no tipo."""
    _, _, _, obj = cmd.localizar(edificio, ident)
    pav = next((x for x in edificio.pavimentos if x.id == pavimento_id), None)
    if pav is None or not (isinstance(indice, int) and 1 <= indice <= pav.repeticoes):
        raise cmd.ComandoRecusado(f"a ocorrência {indice} não existe nesta planta")
    if pav.repeticoes == 1:
        raise cmd.ComandoRecusado(f"{pav.nome} tem uma ocorrência só: edite o elemento direto")
    proibidos = set(campos) - campos_variaveis(obj)
    if proibidos:
        raise cmd.ComandoRecusado(f"campos que não variam por ocorrência: {sorted(proibidos)}")
    novas = copy.deepcopy(obj.excecoes)
    k = chave(pavimento_id, indice)
    novas[k] = {**novas.get(k, {}), **copy.deepcopy(campos)}
    dif = cmd.alterar(edificio, ident, excecoes=novas)
    return cmd.Diferenca(f"Alterar {obj.nome} só na ocorrência {indice}", dif.edificio_id, alterados=dif.alterados)


def valor_no_tipo(elemento: Any, pavimento_id: str, campo: str) -> Any:
    """O valor do campo no tipo (sem exceção); no pilar, b e h são os do lance da planta."""
    if isinstance(elemento, el.Pilar) and campo in CAMPOS_DO_LANCE:
        lance = elemento.lance(pavimento_id)
        return getattr(lance, campo) if lance is not None else None
    return getattr(elemento, campo)


def definir_na_ocorrencia(edificio, ident: str, pavimento_id: str, indice: int, **campos: Any) -> cmd.Diferenca:
    """J.9 (painel Propriedades numa ocorrência): os campos dados passam a valer na ocorrência `indice`. O valor
    diferente do do tipo fica na exceção; o igual ao do tipo sai dela (a ocorrência volta ao tipo nesse campo), e a
    exceção sem campos some. Recusa o que não varia por ocorrência, a ocorrência que não existe e o comando que não
    muda nada."""
    _, _, _, obj = cmd.localizar(edificio, ident)
    pav = next((x for x in edificio.pavimentos if x.id == pavimento_id), None)
    if pav is None or not (isinstance(indice, int) and 1 <= indice <= pav.repeticoes):
        raise cmd.ComandoRecusado(f"a ocorrência {indice} não existe nesta planta")
    if pav.repeticoes == 1:
        raise cmd.ComandoRecusado(f"{pav.nome} tem uma ocorrência só: edite o elemento direto")
    proibidos = set(campos) - campos_variaveis(obj)
    if proibidos:
        raise cmd.ComandoRecusado(f"campos que não variam por ocorrência: {sorted(proibidos)}")
    novas = copy.deepcopy(obj.excecoes)
    k = chave(pavimento_id, indice)
    valores = dict(novas.get(k, {}))
    for nome, valor in campos.items():
        if valor == valor_no_tipo(obj, pavimento_id, nome):
            valores.pop(nome, None)
        else:
            valores[nome] = copy.deepcopy(valor)
    if valores:
        novas[k] = valores
    else:
        novas.pop(k, None)
    if novas == obj.excecoes:
        raise cmd.ComandoRecusado(f"{obj.nome} já está assim na ocorrência {indice}")
    dif = cmd.alterar(edificio, ident, excecoes=novas)
    return cmd.Diferenca(f"Alterar {obj.nome} só na ocorrência {indice}", dif.edificio_id, alterados=dif.alterados)


def remover_excecao(edificio, ident: str, pavimento_id: str, indice: int, *campos: str) -> cmd.Diferenca:
    """Tira os campos dados da exceção (ou a exceção inteira, sem campos): a ocorrência volta ao tipo."""
    _, _, _, obj = cmd.localizar(edificio, ident)
    k = chave(pavimento_id, indice)
    if k not in obj.excecoes:
        raise cmd.ComandoRecusado(f"{obj.nome} não tem exceção na ocorrência {indice}")
    novas = copy.deepcopy(obj.excecoes)
    if campos:
        for c in campos:
            novas[k].pop(c, None)
        if not novas[k]:
            del novas[k]
    else:
        del novas[k]
    dif = cmd.alterar(edificio, ident, excecoes=novas)
    return cmd.Diferenca(f"Voltar {obj.nome} ao tipo na ocorrência {indice}", dif.edificio_id, alterados=dif.alterados)


def ocorrencias_alteradas(dif: cmd.Diferenca, ident: str) -> list[tuple[str, int]]:
    """(pavimento_id, n) cujas exceções o comando mudou no elemento (para a planta e o 3D)."""
    entrada = next((e for e in dif.alterados if e.id == ident), None)
    if entrada is None:
        return []
    antes, depois = entrada.antes.excecoes or {}, entrada.depois.excecoes or {}
    chaves = {k for k in set(antes) | set(depois) if antes.get(k) != depois.get(k)}
    return sorted(x for x in (ler_chave(k) for k in chaves) if x is not None)


def _edificio_da_ocorrencia(edificio, pavimento_id: str, indice: int):
    """Cópia rasa do edifício com a planta e os pilares resolvidos na ocorrência (para validar as
    relações nela). Os outros pavimentos são os mesmos objetos (só leitura); sem exceção, o elemento é o próprio
    (`ler`, J.7)."""
    vista = copy.copy(edificio)
    vista.pilares = [ler(p, pavimento_id, indice) if p.lance(pavimento_id) is not None else p
                     for p in edificio.pilares]
    vista.pavimentos = []
    for pav in edificio.pavimentos:
        if pav.id == pavimento_id:
            pav = copy.copy(pav)
            pav.vigas = [ler(x, pavimento_id, indice) for x in pav.vigas]
            pav.lajes = [ler(x, pavimento_id, indice) for x in pav.lajes]
            pav.aberturas = [ler(x, pavimento_id, indice) for x in pav.aberturas]
            pav.bordos = [ler(x, pavimento_id, indice) for x in pav.bordos]
        vista.pavimentos.append(pav)
    return vista


# --- validação --------------------------------------------------------------------------------
def validar_excecoes(edificio, base: str) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    p: list = []
    por_id = {pv.id: pv for pv in edificio.pavimentos}
    ocorrencias: set[tuple[str, int]] = set()
    grupos = [("pilares", None, edificio.pilares)]
    grupos += [(f"pavimentos[{k}].{nome}", pv, getattr(pv, nome))
               for k, pv in enumerate(edificio.pavimentos) for nome in ("vigas", "lajes", "aberturas", "bordos", "escadas",
                                                                                    "blocos", "muros", "sapatas", "tubuloes",
                                                                                    "vigas_alavanca", "cortinas", "sondagens")
               if hasattr(pv, nome)]
    for caminho_lista, pav_dono, lista in grupos:
        for j, x in enumerate(lista):
            b = f"{base}.{caminho_lista}[{j}].excecoes"
            if not isinstance(x.excecoes, dict):
                p.append(Problema(ERRO, b, f"{x.nome}: exceções inválidas."))
                continue
            for k, valores in x.excecoes.items():
                lida = ler_chave(k)
                if lida is None or not isinstance(valores, dict) or not valores:
                    p.append(Problema(ERRO, b, f"{x.nome}: exceção mal formada ({k})."))
                    continue
                pav_id, n = lida
                pav = por_id.get(pav_id)
                if pav is None or (pav_dono is not None and pav is not pav_dono) or (
                        isinstance(x, el.Pilar) and x.lance(pav_id) is None):
                    p.append(Problema(ERRO, b, f"{x.nome}: exceção numa planta por onde o elemento não passa."))
                    continue
                if not 1 <= n <= pav.repeticoes:
                    # repetições reduzidas depois da exceção: avisa, não apaga dado do usuário
                    p.append(Problema(AVISO, b, f"{x.nome}: exceção na ocorrência {n} de {pav.nome}, que tem "
                                                f"{pav.repeticoes} ocorrência(s)."))
                    continue
                estranhos = set(valores) - campos_variaveis(x)
                if estranhos:
                    p.append(Problema(ERRO, b, f"{x.nome}: campos que não variam por ocorrência {sorted(estranhos)}."))
                    continue
                r = resolver(x, pav_id, n)
                if isinstance(r, el.Viga):
                    erros = el.validar_viga(r, b)
                elif isinstance(r, el.Laje):
                    erros = el.validar_laje(r, b)
                elif isinstance(r, el.Abertura):
                    erros = el.validar_abertura(r, b)
                elif isinstance(r, el.Escada):                 # K.9b1: a escada da ocorrência também fecha os espelhos
                    erros = el.validar_escada(r, b)
                elif isinstance(r, el.BlocoEstacas):           # Q.2b: geometria do bloco da ocorrência
                    from estructo.modelo.blocos import validar_bloco
                    erros = validar_bloco(r, b)
                elif isinstance(r, el.Sapata):                 # P.6i1: geometria da sapata da ocorrência
                    from estructo.modelo.sapatas import validar_sapata
                    erros = validar_sapata(r, b)
                elif isinstance(r, el.Tubulao):                # SE.6b1
                    from estructo.modelo.tubuloes import validar_tubulao
                    erros = validar_tubulao(r, b)
                elif isinstance(r, el.VigaAlavanca):
                    from estructo.modelo.sapatas import validar_viga_alavanca
                    erros = validar_viga_alavanca(r, b)
                elif type(r).__name__ == "Muro":               # P.6c1: seção do muro da ocorrência
                    from estructo.modelo.muros import validar_muro
                    erros = validar_muro(r, b)
                elif type(r).__name__ == "Sondagem":           # P.17f
                    from estructo.modelo.sondagens import validar_sondagem
                    erros = validar_sondagem(r, b)
                elif type(r).__name__ == "CortinaEstacas":     # P.6h1
                    from estructo.modelo.cortinas import validar_cortina
                    erros = validar_cortina(r, b)
                else:
                    erros = el.validar_pilar(edificio, r, b)
                p.extend(Problema(e.severidade, e.caminho, f"{pav.nome}, ocorrência {n}: {e.mensagem}")
                         for e in erros if e.severidade == ERRO)
                if chave(pav_id, n) != k:
                    continue
                ocorrencias.add((pav_id, n))
    # relações em cada ocorrência que tem exceção (abertura dentro da laje, apoios etc.), só os erros
    # que o tipo não tem
    if ocorrencias:
        base_relacoes = {e.mensagem for e in el.validar_relacoes(edificio, base)}
        for pav_id, n in sorted(ocorrencias):
            nome = por_id[pav_id].nome
            for e in el.validar_relacoes(_edificio_da_ocorrencia(edificio, pav_id, n), base):
                if e.severidade == ERRO and e.mensagem not in base_relacoes:
                    p.append(Problema(ERRO, e.caminho, f"{nome}, ocorrência {n}: {e.mensagem}"))
    return p
