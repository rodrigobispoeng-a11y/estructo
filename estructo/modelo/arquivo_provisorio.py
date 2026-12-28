"""Salvar e abrir projeto em JSON **provisório** (C.1).

O formato definitivo sai do ADR de persistência do G01. Este arquivo se identifica como
provisório, tem versão de formato e é lido de forma estrita: campo desconhecido ou versão
diferente é erro explícito, nunca adivinhação.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from estructo.aco import biblioteca
from estructo.modelo import NOMES_ANTIGOS_NORMA, converter_altura_antiga, uso_da_lista
from estructo.modelo.anotacoes import construir_anotacao
from estructo.modelo import json_em_pedacos
from estructo.modelo.dicionario_rapido import como_dicionario
from estructo.prioridade import ceder, de_baixa_prioridade
from estructo.modelo.documentos_sob_demanda import ListaDocumentos, itens_crus, lido_igual, montado
from estructo.modelo.modelos_ifc import ModeloIFC
from estructo.modelo.caixas_corte import construir_caixa
from estructo.modelo.barras_metalicas import construir_barra
from estructo.modelo.conjuntos_metalicos import construir_conjunto
from estructo.modelo.ligacoes_modelo import construir_ligacao
from estructo.modelo.casos_ignorados import construir_caso_ignorado
from estructo.modelo.ligacoes_projeto import construir_ligacao_de_projeto
from estructo.modelo.lotes_aco import construir_organizacao
from estructo.modelo.marcas_fixas import construir_numeracao
from estructo.modelo.pecas_soldadas import construir_chapa, construir_parafusos, construir_solda
from estructo.modelo.pecas_detalhadas import construir_detalhamento
from estructo.modelo.nos_metalicos import construir_no
from estructo.modelo.cargas_3d import construir_carga_de_plano
from estructo.modelo.vistas_salvas import construir_vista_salva
from estructo.modelo.vistas_desenho import construir_vista_de_desenho
from estructo.modelo.vistas_trabalho import construir_vista
from estructo.modelo.organizador import construir_grupo
from estructo.modelo.emissao import Folha
from estructo.modelo.pranchas import CriteriosPranchas
from estructo.modelo.registro_processamento import RegistroProcessamento
from estructo.modelo.vento import Vento
from estructo.modelo.empuxo import Empuxo
from estructo.modelo.pre_moldado import PreMoldado
from estructo.modelo.elementos import construir_bloco, construir_desenho, construir_eixo, construir_escada
from estructo.modelo.elementos import CotagemPlanta, construir_grupo_titulos
from estructo.modelo.elementos import AlinhamentoAlvenaria, ImpactoPilar
from estructo.modelo.elementos import construir_carga_cobertura, construir_carga_empuxo, construir_carga_pontual, construir_carga_reservatorio, construir_sapata, construir_tubulao, construir_viga_alavanca
from estructo.modelo.casos_carga import CasoCarga
from estructo.modelo.elementos import construir_abertura, construir_bordo, construir_furo_viga, construir_laje, construir_pilar, construir_viga
from estructo.modelo.titulos import PadraoTitulo
from estructo.modelo.volumetria import construir_volumetria
from estructo.modelo.muros import construir_muro
from estructo.modelo.cortinas import construir_cortina
from estructo.modelo.consolos import Consolo, FamiliaConsolo
from estructo.modelo.piscinas import construir_parede, construir_piscina
from estructo.modelo.sondagens import construir_sondagem
from estructo.modelo.protensao_lajes import (construir_cabo, construir_linha_cotagem, construir_perfil, construir_rpu,
                                             construir_rte)
from estructo.vistas import ModeloVista
from estructo.estilo3d import construir_estilo
from estructo.estilo_planta import construir_estilo_planta
from estructo.modelo import (
    CortePlanta, Corpo, Criterio, Edificio, Incendio, Junta, Material, NivelAuxiliar, Obra, Pavimento, Projeto, RegiaoDurabilidade, Secao,
)

FORMATO = "estructo-projeto-provisorio"
VERSAO_FORMATO = 1
AVISO = "Formato provisório até o ADR de persistência (G01). Pode mudar sem conversão automática."
EXTENSAO = ".estructo.json"


class ArquivoInvalido(ValueError):
    pass


def para_dicionario(projeto: Projeto, memo_documentos: dict | None = None) -> dict[str, Any]:
    biblioteca.sincronizar(projeto)
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "aviso": AVISO,
            "incompleto": projeto.incompleto(memo_documentos), "projeto": asdict(projeto)}


def _construir(classe, dados: dict[str, Any], caminho: str):
    if not isinstance(dados, dict):
        raise ArquivoInvalido(f"{caminho}: esperado objeto")
    from estructo.desenho.documento import _nomes_dos_campos      # I9 (11/12/2026): nomes guardados por classe
    desconhecidos = dados.keys() - _nomes_dos_campos(classe)
    if desconhecidos:
        raise ArquivoInvalido(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    return classe(**dados)


def _com_vigas(pavimento: Any, caminho: str) -> Any:
    if not isinstance(pavimento, dict):
        return pavimento                    # _construir acusa o erro
    def construtor(sub: str):
        return lambda c, d, cam: _construir(c, d, f"{caminho}.{sub}")
    # TR.2 (D-2741): os pares de temperatura em tupla, como no modelo (o JSON devolve lista)
    pares = {c: tuple(pavimento[c]) for c in ("temperatura", "temperatura_2") if isinstance(pavimento.get(c), list)}
    return {**pavimento, **pares,
            "vigas": [construir_viga(v, construtor(f"vigas[{j}]")) for j, v in enumerate(pavimento.get("vigas", []))],
            "lajes": [construir_laje(lj, construtor(f"lajes[{j}]")) for j, lj in enumerate(pavimento.get("lajes", []))],
            "aberturas": [construir_abertura(a, construtor(f"aberturas[{j}]"))
                          for j, a in enumerate(pavimento.get("aberturas", []))],
            "bordos": [construir_bordo(b, construtor(f"bordos[{j}]")) for j, b in enumerate(pavimento.get("bordos", []))],
            "desenhos": [construir_desenho(d, construtor(f"desenhos[{j}]"))
                         for j, d in enumerate(pavimento.get("desenhos", []))],
            "furos_viga": [construir_furo_viga(f, construtor(f"furos_viga[{j}]"))
                           for j, f in enumerate(pavimento.get("furos_viga", []))],
            "consolos": [_construir(Consolo, x, f"{caminho}.consolos[{j}]")          # P.12e1c
                         for j, x in enumerate(pavimento.get("consolos", []))],
            "volumetria": [construir_volumetria(o, construtor(f"volumetria[{j}]"))
                           for j, o in enumerate(pavimento.get("volumetria", []))],
            "escadas": [construir_escada(x, construtor(f"escadas[{j}]"))
                        for j, x in enumerate(pavimento.get("escadas", []))],
            "blocos": [construir_bloco(x, construtor(f"blocos[{j}]"))
                       for j, x in enumerate(pavimento.get("blocos", []))],
            "muros": [construir_muro(x, construtor(f"muros[{j}]"))
                      for j, x in enumerate(pavimento.get("muros", []))],
            "cortinas": [construir_cortina(x, construtor(f"cortinas[{j}]"))        # P.6h1
                         for j, x in enumerate(pavimento.get("cortinas", []))],
            "paredes": [construir_parede(x, construtor(f"paredes[{j}]"))            # PS.3
                        for j, x in enumerate(pavimento.get("paredes", []))],
            "piscinas": [construir_piscina(x, construtor(f"piscinas[{j}]"))         # PS.3
                         for j, x in enumerate(pavimento.get("piscinas", []))],
            "sondagens": [construir_sondagem(x, construtor(f"sondagens[{j}]"))     # P.17f
                          for j, x in enumerate(pavimento.get("sondagens", []))],
            "sapatas": [construir_sapata(x, construtor(f"sapatas[{j}]"))          # P.6i1
                        for j, x in enumerate(pavimento.get("sapatas", []))],
            "tubuloes": [construir_tubulao(x, construtor(f"tubuloes[{j}]"))        # SE.6b1
                         for j, x in enumerate(pavimento.get("tubuloes", []))],
            "vigas_alavanca": [construir_viga_alavanca(x, construtor(f"vigas_alavanca[{j}]"))
                               for j, x in enumerate(pavimento.get("vigas_alavanca", []))],
            "cargas_pontuais": [construir_carga_pontual(x, construtor(f"cargas_pontuais[{j}]"))   # D-461
                                for j, x in enumerate(pavimento.get("cargas_pontuais", []))],
            "cargas_cobertura": [construir_carga_cobertura(x, construtor(f"cargas_cobertura[{j}]"))   # D-464
                                 for j, x in enumerate(pavimento.get("cargas_cobertura", []))],
            "impactos_pilar": [_construir(ImpactoPilar, x, f"{caminho}.impactos_pilar[{j}]")   # D-465
                               for j, x in enumerate(pavimento.get("impactos_pilar", []))],
            "cargas_reservatorio": [construir_carga_reservatorio(x, construtor(f"cargas_reservatorio[{j}]"))   # D-470
                                    for j, x in enumerate(pavimento.get("cargas_reservatorio", []))],
            "cargas_empuxo": [construir_carga_empuxo(x, construtor(f"cargas_empuxo[{j}]"))   # EMP.1 (D-2274)
                              for j, x in enumerate(pavimento.get("cargas_empuxo", []))],
            "cortes": [_construir(CortePlanta, _corte_do_arquivo(c), f"{caminho}.cortes[{j}]")
                       for j, c in enumerate(pavimento.get("cortes", []))],
            "niveis_auxiliares": [_construir(NivelAuxiliar, n, f"{caminho}.niveis_auxiliares[{j}]")
                                  for j, n in enumerate(pavimento.get("niveis_auxiliares", []))],
            "alinhamentos_alvenaria": [_construir(AlinhamentoAlvenaria, _pontos_em_tuplas(x),        # D-724
                                                  f"{caminho}.alinhamentos_alvenaria[{j}]")
                                       for j, x in enumerate(pavimento.get("alinhamentos_alvenaria", []))],
            "rpus": [construir_rpu(x, construtor(f"rpus[{j}]"))                     # LP.1a
                     for j, x in enumerate(pavimento.get("rpus", []))],
            "rtes": [construir_rte(x, construtor(f"rtes[{j}]"))
                     for j, x in enumerate(pavimento.get("rtes", []))],
            "cabos_laje": [construir_cabo(x, construtor(f"cabos_laje[{j}]"))          # LP.5
                           for j, x in enumerate(pavimento.get("cabos_laje", []))],
            "linhas_cotagem_cabos": [construir_linha_cotagem(x, construtor(f"linhas_cotagem_cabos[{j}]"))   # LP.6
                                     for j, x in enumerate(pavimento.get("linhas_cotagem_cabos", []))]}


def _pontos_em_tuplas(dados: Any) -> Any:
    """Pontos (listas no JSON) viram tuplas; o que não for par fica para a validação."""
    if isinstance(dados, dict) and isinstance(dados.get("pontos"), list):
        dados = {**dados, "pontos": [tuple(p) if isinstance(p, list) else p for p in dados["pontos"]]}
    return dados


def _corte_do_arquivo(dados: Any) -> Any:
    """Pontas do corte (listas no JSON) viram tuplas; o que não for par fica para a validação."""
    if not isinstance(dados, dict):
        return dados
    return {k: (tuple(v) if k in ("a", "b") and isinstance(v, list) else v) for k, v in dados.items()}


def _documento(dados: Any, caminho: str):
    from estructo.desenho import documento as dd
    if not isinstance(dados, dict):
        raise ArquivoInvalido(f"{caminho}: esperado objeto")
    try:
        return dd.de_dict({"formato": dd.FORMATO, "versao_formato": dd.VERSAO_FORMATO, **dados})
    except dd.DocumentoInvalido as erro:
        raise ArquivoInvalido(f"{caminho}: {erro}") from erro


def _documentos_lidos(dados: Any, caminho: str):
    """M10 (D-1950, 13/12/2026): os documentos ficam como foram lidos e só se montam quando pedidos
    (`documentos_sob_demanda`); aqui só a forma (lista de objetos), que é barata."""
    if not isinstance(dados, list):
        raise ArquivoInvalido(f"{caminho}: esperada lista")
    for k, d in enumerate(dados):
        if not isinstance(d, dict):
            raise ArquivoInvalido(f"{caminho}[{k}]: esperado objeto")
    return ListaDocumentos.lidos(dados, caminho)


def _vista(dados: Any, caminho: str):
    from estructo.modelo.emissao import VistaFolha
    if isinstance(dados, dict):                       # pares e recorte voltam como tuplas
        dados = {k: (tuple(v) if k in ("posicao", "origem", "recorte") and isinstance(v, list) else v)
                 for k, v in dados.items()}
    return _construir(VistaFolha, dados, caminho)


def _folha(dados: Any, caminho: str):
    """P.7g: as revisões voltam como RevisaoFolha; as alterações pendentes, como listas [natureza, tipo, nome]."""
    from estructo.modelo.emissao import RevisaoFolha
    if isinstance(dados, dict):
        revisoes = dados.get("revisoes", [])
        if not isinstance(revisoes, list):
            raise ArquivoInvalido(f"{caminho}.revisoes: esperada lista")
        dados = {**dados, "revisoes": [_construir(RevisaoFolha, r, f"{caminho}.revisoes[{k}]")
                                       for k, r in enumerate(revisoes)]}
        for chave in ("alteracoes", "desatualizada"):          # SF.1: a marca de desatualizada, como as alterações
            alteracoes = dados.get(chave, [])
            if not (isinstance(alteracoes, list) and all(isinstance(a, list) and len(a) == 3
                                                          and all(isinstance(x, str) for x in a) for a in alteracoes)):
                raise ArquivoInvalido(f"{caminho}.{chave}: esperada lista de [natureza, tipo, nome]")
    return _construir(Folha, dados, caminho)


def _pilares_no_topo(e: dict[str, Any]) -> list:
    """D-590: pilares de arquivo anterior a 27/11/2026 (sem `lances_no_topo`) com o lance passado para a planta de cima."""
    pilares = e.get("pilares", [])
    if e.get("lances_no_topo") is True or not isinstance(pilares, list):
        return pilares
    from estructo.modelo.elementos import converter_lances_antigos
    return converter_lances_antigos(converter_altura_antiga(e.get("pavimentos", [])), pilares)


def de_dicionario(dados: dict[str, Any]) -> Projeto:
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido("não é um arquivo de projeto do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise ArquivoInvalido(f"versão de formato {dados.get('versao_formato')} não suportada "
                              f"(esta versão lê {VERSAO_FORMATO})")
    bruto = dict(dados.get("projeto") or {})
    if bruto.get("norma") in NOMES_ANTIGOS_NORMA:   # projeto salvo antes do D.0
        bruto["norma"] = NOMES_ANTIGOS_NORMA[bruto["norma"]]
    if "registro_ia" in bruto and not (isinstance(bruto["registro_ia"], list)       # M.2: linhas do registro da IA
                                      and all(isinstance(x, dict) for x in bruto["registro_ia"])):
        raise ArquivoInvalido("registro_ia: esperada lista de registros")
    if "objetos_parametricos" in bruto and not (isinstance(bruto["objetos_parametricos"], list)       # N.4e
                                               and all(isinstance(x, dict) for x in bruto["objetos_parametricos"])):
        raise ArquivoInvalido("objetos_parametricos: esperada lista de objetos")
    if "funcionalidades" in bruto and not (isinstance(bruto["funcionalidades"], list)
                                          and all(isinstance(f, str) for f in bruto["funcionalidades"])):
        raise ArquivoInvalido("funcionalidades: esperada lista de textos")
    try:
        bruto["obra"] = _construir(Obra, bruto.get("obra", {}), "obra")
        bruto["edificios"] = [
            _construir(Edificio, {
                **e,
                # 09/12/2026: o fck das vigas protendidas separado do dos protendidos; o arquivo de antes fica com o
                # dos protendidos, que era o das vigas marcadas
                "fck_vigas_protendidas": e.get("fck_vigas_protendidas", e.get("fck_protendidos", 35.0)),
                "pavimentos": [_construir(Pavimento, _com_vigas(p, f"edificios[{i}].pavimentos[{k}]"),
                                          f"edificios[{i}].pavimentos[{k}]")
                               for k, p in enumerate(converter_altura_antiga(e.get("pavimentos", [])))],
                "pilares": [construir_pilar(pl, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].pilares[{k}].{cam}"))
                            for k, pl in enumerate(_pilares_no_topo(e))],
                "lances_no_topo": True,
                "corpos": [_construir(Corpo, c, f"edificios[{i}].corpos[{k}]")
                           for k, c in enumerate(e.get("corpos", []))],
                "juntas": [_construir(Junta, j, f"edificios[{i}].juntas[{k}]")
                           for k, j in enumerate(e.get("juntas", []))],
                "anotacoes": [construir_anotacao(
                                  a, lambda c, d, cam, i=i, k=k: _construir(
                                      c, d, f"edificios[{i}].anotacoes[{k}]" + (f".{cam}" if cam else "")))
                              for k, a in enumerate(e.get("anotacoes", []))],
                "modelos_ifc": [_construir(ModeloIFC, m, f"edificios[{i}].modelos_ifc[{k}]")
                                for k, m in enumerate(e.get("modelos_ifc", []))],
                "vistas_salvas": [construir_vista_salva(
                                      v, lambda c, d, cam, i=i, k=k: _construir(
                                          c, d, f"edificios[{i}].vistas_salvas[{k}]" + (f".{cam}" if cam else "")))
                                  for k, v in enumerate(e.get("vistas_salvas", []))],
                "grupos_3d": [construir_grupo(
                                  g, lambda c, d, cam, i=i, k=k: _construir(
                                      c, d, f"edificios[{i}].grupos_3d[{k}]" + (f".{cam}" if cam else "")))
                              for k, g in enumerate(e.get("grupos_3d", []))],
                "caixas_corte": [construir_caixa(
                                     c, lambda cl, d, cam, i=i, k=k: _construir(
                                         cl, d, f"edificios[{i}].caixas_corte[{k}]" + (f".{cam}" if cam else "")))
                                 for k, c in enumerate(e.get("caixas_corte", []))],
                "folhas": [_folha(f, f"edificios[{i}].folhas[{k}]")
                           for k, f in enumerate(e.get("folhas", []))],
                # P.7a (D-262): documentos de desenho e vistas nas folhas
                # M10 (D-1950, 13/12/2026): montados só quando pedidos (`documentos_sob_demanda`)
                "documentos": _documentos_lidos(e.get("documentos", []), f"edificios[{i}].documentos"),
                "vistas_folha": [_vista(v, f"edificios[{i}].vistas_folha[{k}]")
                                 for k, v in enumerate(e.get("vistas_folha", []))],
                "cortes": [_construir(CortePlanta, _corte_do_arquivo(c), f"edificios[{i}].cortes[{k}]")
                           for k, c in enumerate(e.get("cortes", []))],
                "eixos": [construir_eixo(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].eixos[{k}]"))
                          for k, x in enumerate(e.get("eixos", []))],
                # G.18: arquivo anterior sem o campo abre sem títulos replicados
                "grupos_titulos": [construir_grupo_titulos(x, lambda c, d, cam, i=i, k=k: _construir(
                                       c, d, f"edificios[{i}].grupos_titulos[{k}]"))
                                   for k, x in enumerate(e.get("grupos_titulos", []))],
                # G.17c: arquivo anterior sem o campo abre sem registro de cotagem
                "cotagens": [_construir(CotagemPlanta, x, f"edificios[{i}].cotagens[{k}]")
                             for k, x in enumerate(e.get("cotagens", []))],
                # LP.3c2: catálogo de perfis de cabo (arquivo anterior sem o campo abre com o catálogo vazio)
                "perfis_cabos": [construir_perfil(x, lambda c, d, cam, i=i, k=k: _construir(
                                     c, d, f"edificios[{i}].perfis_cabos[{k}]"))
                                 for k, x in enumerate(e.get("perfis_cabos", []))],
                # P.12e1c: arquivo anterior sem o campo abre sem famílias de consolo
                "familias_consolo": [_construir(FamiliaConsolo, x, f"edificios[{i}].familias_consolo[{k}]")
                                     for k, x in enumerate(e.get("familias_consolo", []))],
                # MET.20c: arquivo anterior sem os campos abre sem barras e sem vistas de trabalho
                "barras_metalicas": [construir_barra(x, lambda c, d, cam, i=i, k=k: _construir(
                                         c, d, f"edificios[{i}].barras_metalicas[{k}]"))
                                     for k, x in enumerate(e.get("barras_metalicas", []))],
                "nos_metalicos": [construir_no(x, lambda c, d, cam, i=i, k=k: _construir(
                                      c, d, f"edificios[{i}].nos_metalicos[{k}]"))
                                  for k, x in enumerate(e.get("nos_metalicos", []))],
                "cargas_de_plano": [construir_carga_de_plano(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].cargas_de_plano[{k}]"))
                                    for k, x in enumerate(e.get("cargas_de_plano", []))],
                "conjuntos_metalicos": [construir_conjunto(x, lambda c, d, cam, i=i, k=k: _construir(
                                            c, d, f"edificios[{i}].conjuntos_metalicos[{k}]"))
                                        for k, x in enumerate(e.get("conjuntos_metalicos", []))],
                "chapas_metalicas": [construir_chapa(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].chapas_metalicas[{k}]"))
                                     for k, x in enumerate(e.get("chapas_metalicas", []))],
                "parafusos_metalicos": [construir_parafusos(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].parafusos_metalicos[{k}]"))
                                        for k, x in enumerate(e.get("parafusos_metalicos", []))],
                "soldas_metalicas": [construir_solda(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].soldas_metalicas[{k}]"))
                                     for k, x in enumerate(e.get("soldas_metalicas", []))],
                "ligacoes_metalicas": [construir_ligacao(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].ligacoes_metalicas[{k}]"))
                                       for k, x in enumerate(e.get("ligacoes_metalicas", []))],
                "ligacoes_projeto": [construir_ligacao_de_projeto(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].ligacoes_projeto[{k}]"))
                                     for k, x in enumerate(e.get("ligacoes_projeto", []))],
                "numeracao_metalica": [construir_numeracao(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].numeracao_metalica[{k}]"))
                                       for k, x in enumerate(e.get("numeracao_metalica", []))],
                "organizacao_metalica": [construir_organizacao(x, lambda c, d, cam, i=i, k=k: _construir(c, d, f"edificios[{i}].organizacao_metalica[{k}]"))
                                         for k, x in enumerate(e.get("organizacao_metalica", []))],
                "detalhamentos_metalicos": [construir_detalhamento(x, lambda c, d, cam, i=i, k=k: _construir(
                                                c, d, f"edificios[{i}].detalhamentos_metalicos[{k}]"))
                                            for k, x in enumerate(e.get("detalhamentos_metalicos", []))],
                "casos_ignorados": [construir_caso_ignorado(x, lambda c, d, cam, i=i, k=k: _construir(
                                        c, d, f"edificios[{i}].casos_ignorados[{k}]"))
                                    for k, x in enumerate(e.get("casos_ignorados", []))],
                "vistas_trabalho": [construir_vista(x, lambda c, d, cam, i=i, k=k: _construir(
                                        c, d, f"edificios[{i}].vistas_trabalho[{k}]"))
                                    for k, x in enumerate(e.get("vistas_trabalho", []))],
                "vistas_desenho": [construir_vista_de_desenho(x, lambda c, d, cam, i=i, k=k: _construir(
                                       c, d, f"edificios[{i}].vistas_desenho[{k}]"))
                                   for k, x in enumerate(e.get("vistas_desenho", []))],
                "vento": _construir(Vento, e.get("vento", {}), f"edificios[{i}].vento"),
                # P.6c7: arquivo anterior sem o campo abre com o padrão
                "empuxo": _construir(Empuxo, e.get("empuxo", {}), f"edificios[{i}].empuxo"),
                # PRE.3: arquivo anterior sem o campo abre como moldado no local
                "pre_moldado": _construir(PreMoldado, e.get("pre_moldado", {}), f"edificios[{i}].pre_moldado"),
                # D-460: arquivo anterior sem o campo abre só com os casos padrão
                "casos_carga": [_construir(CasoCarga, {**c, "psi": tuple(c["psi"])} if isinstance(c, dict) and
                                           isinstance(c.get("psi"), list) else c, f"edificios[{i}].casos_carga[{k}]")
                                for k, c in enumerate(e.get("casos_carga", []))],     # D-469: ψ em tupla
                "processamento": _construir(RegistroProcessamento, e.get("processamento", {}),
                                            f"edificios[{i}].processamento")},
                f"edificios[{i}]")
            for i, e in enumerate(bruto.get("edificios", []))]
        bruto["materiais"] = [_construir(Material, m, f"materiais[{i}]") for i, m in enumerate(bruto.get("materiais", []))]
        bruto["secoes"] = [_construir(Secao, s, f"secoes[{i}]") for i, s in enumerate(bruto.get("secoes", []))]
        if "regioes" in bruto:
            bruto["regioes"] = [_construir(RegiaoDurabilidade, r, f"regioes[{i}]") for i, r in enumerate(bruto["regioes"])]
        if "incendio" in bruto:
            bruto["incendio"] = _construir(Incendio, bruto["incendio"], "incendio")
        if "padroes_titulo" in bruto:          # arquivos anteriores a 07/11/2026 ficam com os iniciais
            bruto["padroes_titulo"] = [_construir(PadraoTitulo, t, f"padroes_titulo[{i}]")
                                       for i, t in enumerate(bruto["padroes_titulo"])]
        if "criterios_pranchas" in bruto:      # arquivos anteriores ao D.2O.3 ficam com os iniciais
            bruto["criterios_pranchas"] = _construir(CriteriosPranchas, bruto["criterios_pranchas"], "criterios_pranchas")
            # 25/11/2026: o código antigo do padrão ganha a fase (EST-PE-TER-09); o código que o usuário mudou fica
            # 07/12/2026: e os dois padrões antigos passam à nomenclatura do escritório, com o número no início
            from estructo.modelo.pranchas import MODELOS_CODIGO_ANTIGOS
            if bruto["criterios_pranchas"].modelo_codigo in MODELOS_CODIGO_ANTIGOS:
                bruto["criterios_pranchas"].modelo_codigo = CriteriosPranchas().modelo_codigo
        if "modelos_vista" in bruto:           # arquivos anteriores ao D.2M ficam com os iniciais
            bruto["modelos_vista"] = [_construir(ModeloVista, m, f"modelos_vista[{i}]")
                                      for i, m in enumerate(bruto["modelos_vista"])]
        if "estilo_3d" in bruto:              # arquivos anteriores ao I.6d ficam com o estilo inicial
            bruto["estilo_3d"] = construir_estilo(bruto["estilo_3d"])
        if "estilo_planta" in bruto:          # arquivos anteriores a 10/11/2026 ficam com o estilo inicial
            bruto["estilo_planta"] = construir_estilo_planta(bruto["estilo_planta"])
        bruto["criterios"] = [_construir(Criterio, c, f"criterios[{i}]") for i, c in enumerate(bruto.get("criterios", []))]
        for c in bruto["criterios"]:           # P.8a: critério do tipo lista volta como tupla
            if isinstance(c.valor, list):
                c.valor = tuple(c.valor)
        projeto = _construir(Projeto, bruto, "projeto")
        try:
            biblioteca.completar(projeto)      # BP.1: antes de validar, os perfis e aços próprios dele já existem
        except biblioteca.ArquivoInvalido as erro:
            raise ArquivoInvalido(str(erro)) from erro
        for e in projeto.edificios:            # uso em texto livre (antes de 07/11/2026)
            e.uso = uso_da_lista(e.uso)
        from estructo.modelo.niveis import sincronizar_niveis
        for e in projeto.edificios:            # P.6c7d e K.10a: o vínculo de nível acompanha as cotas na abertura
            sincronizar_niveis(e)
        from estructo.modelo import nomear_cortes_sem_titulo
        for e in projeto.edificios:            # 13/12/2026: obra importada do TQS antes da correção (cortes rebatidos
            nomear_cortes_sem_titulo(e)        # sem título, erro grave que bloqueava o processamento) abre com letras
        from estructo.modelo.ids import novo_id
        vistos: set = set()                    # MET.22g: antes, duplicar o edifício repetia o id dos grupos do organizador
        for e in projeto.edificios:
            for g in e.grupos_3d:
                if g.id in vistos:
                    antigo, g.id = g.id, novo_id()
                    for v in e.vistas_desenho:
                        v.grupo_id = g.id if v.grupo_id == antigo else v.grupo_id
                vistos.add(g.id)
        return projeto
    except TypeError as erro:  # tipo errado dentro de um campo
        raise ArquivoInvalido(str(erro)) from erro


def _json(valor: Any) -> str:
    if de_baixa_prioridade():         # item 8: numa linha de fundo, em pedaços (o mesmo texto, sem prender a tela)
        return json_em_pedacos.dumps(valor, indent=2, ceder=ceder)
    return json.dumps(valor, ensure_ascii=False, indent=2, allow_nan=False)


_MARCA_DOCUMENTO = "\x00estructo-documento:{}:{}\x00"
_MARCA_NO_JSON = "\\u0000estructo-documento:"          # como o começo da marca sai no JSON


def para_texto(projeto: Projeto, memo_documentos: dict | None = None, memo_textos: dict | None = None,
               incompleto: bool | None = None) -> str:
    """O texto do arquivo provisório, igual byte a byte a `json.dumps(para_dicionario(...), indent=2)`.

    IU.F35 (11/12/2026, cópia de recuperação mais leve): ver `para_partes`."""
    return "".join(para_partes(projeto, memo_documentos, memo_textos, incompleto))


def _cabecalho(incompleto: bool, projeto: Any) -> dict[str, Any]:
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "aviso": AVISO, "incompleto": incompleto,
            "projeto": projeto}


def para_partes(projeto: Projeto, memo_documentos: dict | None = None, memo_textos: dict | None = None,
                incompleto: bool | None = None) -> list[str]:
    """`para_texto` em pedaços, na ordem (gravados um atrás do outro sem juntar 180 MB na memória).

    IU.F35 (11/12/2026, cópia de recuperação mais leve): os documentos de desenho são a maior parte do projeto de uma
    obra grande (OBRA-7: 37 de 53 MB) e quase nunca mudam entre duas cópias. `memo_textos` guarda o JSON de cada
    documento pela identidade e pela revisão ({id(doc): (doc, recuo, revisão, texto)}; IU.F37: todo comando que cria
    ou altera um documento lhe dá uma revisão nova, `revisoes.marcar_revisao`, então só o documento editado é refeito).
    O resto do projeto vai
    para o JSON com cada documento trocado por uma marca, e a marca vira o texto guardado com o recuo da linha onde ela
    está (o `indent` só soma o recuo da profundidade a cada linha). O coletor de ciclos fica parado durante a montagem:
    os milhares de dicionários novos o disparavam sobre o projeto inteiro (OBRA-7: 1,5 → 0,95 s). `incompleto`: já
    sabido (a validação do último comando, `Historico.problemas`); None = valida aqui."""
    if incompleto is None:
        incompleto = projeto.incompleto(memo_documentos)
    biblioteca.sincronizar(projeto)                          # BP.1
    import gc
    ligado = gc.isenabled()
    gc.disable()
    try:
        if memo_textos is None:
            return [_json(_cabecalho(incompleto, como_dicionario(projeto)))]
        return _partes_com_documentos_guardados(projeto, memo_textos, incompleto)
    finally:
        if ligado:
            gc.enable()


def _partes_com_documentos_guardados(projeto: Projeto, memo_textos: dict, incompleto: bool) -> list[str]:
    import copy
    esqueleto = copy.copy(projeto)
    esqueleto.edificios = []
    documentos = []
    for i, e in enumerate(projeto.edificios):
        sem_docs = copy.copy(e)
        sem_docs.documentos = [_MARCA_DOCUMENTO.format(i, k) for k in range(len(e.documentos))]
        documentos += itens_crus(e.documentos)          # M10: os não montados vão como foram lidos
        esqueleto.edificios.append(sem_docs)
    texto = _json(_cabecalho(incompleto, como_dicionario(esqueleto)))   # item 8: o JSON do `asdict`, mais depressa
    if not documentos:
        return [texto]
    if texto.count(_MARCA_NO_JSON) != len(documentos):    # a marca também num texto do projeto: o caminho inteiro
        return [_json(_cabecalho(incompleto, como_dicionario(projeto)))]
    partes, inicio, k = [], 0, 0
    for d in documentos:
        k = texto.index(_MARCA_NO_JSON, k)
        recuo = k - 2 - texto.rfind("\n", 0, k)               # as aspas da marca vêm antes dela, em k − 1
        guardado = memo_textos.get(id(d))
        if guardado is None or guardado[0] is not d or guardado[1] != recuo or guardado[2] != d.revisao:
            guardado = memo_textos[id(d)] = (d, recuo, d.revisao, _texto_do_documento(d, recuo, memo_textos))
        partes += [texto[inicio:k - 1], guardado[3]]
        inicio = texto.index('"', k) + 1                       # fecha as aspas da marca
        k = inicio
    partes.append(texto[inicio:])
    return partes


def _texto_do_documento(d, recuo: int, memo_textos: dict) -> str:
    """O JSON de um documento com o recuo da linha. Item 8 do 3º ranking (13/12/2026): o documento montado depois de
    lido e não mexido (`lido_igual`) sai do dicionário lido, como se continuasse pendente (M10), aproveitando o texto
    já guardado para o pendente."""
    if montado(d):
        lido = lido_igual(d)
        if lido is None:
            return _json(como_dicionario(d)).replace("\n", "\n" + " " * recuo)
        guardado = memo_textos.get(id(lido))
        if guardado is not None and guardado[0] is lido and guardado[1] == recuo and guardado[2] == lido.revisao:
            return guardado[3]
        d = lido
    return _json(d.dados).replace("\n", "\n" + " " * recuo)


def salvar(projeto: Projeto, caminho: str | os.PathLike, memo_documentos: dict | None = None,
           memo_textos: dict | None = None, incompleto: bool | None = None) -> Path:
    """Grava de forma atômica (arquivo temporário + troca), para não corromper o original. `memo_documentos`: o de
    `validar` (IU.F8: a cópia de recuperação da tela não reconfere os documentos); `memo_textos` e `incompleto`: ver
    `para_partes` (IU.F35)."""
    return gravar_texto(para_partes(projeto, memo_documentos, memo_textos, incompleto), caminho)


TAMANHO_ESCRITA = 1 << 20     # item 8: caracteres por escrita quando se cede a vez à tela


def gravar_texto(texto: str | list[str], caminho: str | os.PathLike, ceder=None) -> Path:
    """A gravação atômica de `salvar`, com o texto já pronto, inteiro ou em pedaços (IU.F35: a tela grava a cópia de
    recuperação fora da linha da interface). `ceder` (item 8 do 3º ranking, 13/12/2026): chamado entre escritas de
    até `TAMANHO_ESCRITA` caracteres; a conversão para UTF-8 de um pedaço de dezenas de MB segurava o GIL de uma vez."""
    destino = Path(caminho)
    partes = [texto] if isinstance(texto, str) else texto
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=destino.parent, suffix=".tmp",
                                     delete=False) as temporario:
        if ceder is None:
            temporario.writelines(partes)
        else:
            for parte in partes:
                for inicio in range(0, len(parte), TAMANHO_ESCRITA):
                    temporario.write(parte[inicio:inicio + TAMANHO_ESCRITA])
                    ceder()
        nome_temporario = temporario.name
    try:
        substituir(nome_temporario, destino)
    except BaseException:
        Path(nome_temporario).unlink(missing_ok=True)
        raise
    return destino


TENTATIVAS_SUBSTITUIR = 8
ESPERA_SUBSTITUIR_S = 0.25


def substituir(origem, destino, tentativas: int = TENTATIVAS_SUBSTITUIR, espera_s: float = ESPERA_SUBSTITUIR_S,
               dormir=None) -> None:
    """`os.replace` que tenta de novo quando o Windows recusa por o destino estar aberto em outro programa (OneDrive
    sincronizando, antivírus lendo, explorador gerando miniatura): «acesso negado» ou «arquivo em uso» passam em
    décimos de segundo. Estabilidade, 28/11/2026: o salvamento automático falhava em silêncio nesses instantes.
    Depois de `tentativas` (cerca de 2 s no total), levanta o último erro."""
    import time
    dormir = dormir or time.sleep
    for n in range(tentativas):
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            if n == tentativas - 1:
                raise
            dormir(espera_s * (1 + n // 2))


def abrir(caminho: str | os.PathLike) -> Projeto:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ArquivoInvalido(f"JSON inválido: {erro}") from erro
    return de_dicionario(dados)
