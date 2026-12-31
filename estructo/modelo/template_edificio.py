"""Templates de edifício (pedido do Eng. Rodrigo, 07/11/2026). Sem Qt.

Um template guarda os dados do edifício (uso, norma, fundação, modelo, materiais, durabilidade,
pavimentos, corpos e juntas) e os valores dos critérios do edifício. Criar com base em template
gera ids novos: o edifício novo não fica ligado ao template nem ao edifício de origem.
Formato JSON provisório, como o arquivo de projeto (o formato definitivo sai de ADR).
"""
from __future__ import annotations

import copy
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from estructo.modelo import Corpo, Edificio, Junta, Pavimento, Projeto, converter_altura_antiga, novo_id
from estructo.modelo.lotes_aco import OrganizacaoMetalica
from estructo.modelo.registro_processamento import RegistroProcessamento
from estructo.modelo.vento import Vento
from estructo.modelo.empuxo import Empuxo
from estructo.modelo.pre_moldado import PreMoldado

FORMATO = "estructo-template-edificio"
VERSAO_FORMATO = 1
EXTENSAO = ".estedf"


class TemplateInvalido(ValueError):
    pass


@dataclass
class TemplateEdificio:
    edificio: Edificio
    criterios: dict[str, object] = field(default_factory=dict)   # chave → valor (escopo edifício; P.8a: valor do tipo)


def do_projeto(projeto: Projeto | None, edificio: Edificio) -> TemplateEdificio:
    criterios = {}
    if projeto is not None:
        from estructo.criterios import POR_CHAVE, normalizar
        criterios = {c.chave: (normalizar(POR_CHAVE[c.chave], c.valor) if c.chave in POR_CHAVE else c.valor)
                     for c in projeto.criterios if c.escopo == "edifício" and c.alvo == edificio.id}
    copia = copy.deepcopy(edificio)
    copia.pilares = []                 # o template guarda a configuração, não os elementos (D.2K)
    copia.anotacoes, copia.folhas = [], []   # nem as pendências e folhas da obra (D.2O)
    copia.modelos_ifc, copia.vistas_salvas = [], []   # nem os IFC e as vistas salvas da obra (27–28/11/2026)
    copia.caixas_corte = []            # nem as caixas de corte salvas
    copia.grupos_3d = []               # nem os grupos do organizador (citam pavimentos e elementos da obra)
    copia.familias_consolo = []        # nem as famílias de consolo (P.12e1c)
    copia.detalhamentos_metalicos = []
    copia.chapas_metalicas, copia.parafusos_metalicos, copia.soldas_metalicas = [], [], []           # MET.25
    copia.ligacoes_metalicas, copia.ligacoes_projeto = [], []      # MET.28 e MET.29
    copia.numeracao_metalica, copia.casos_ignorados = [], []      # AS.2 e AS.1
    copia.organizacao_metalica = _so_as_buscas(copia.organizacao_metalica)      # AS.8b: lotes e fases são da obra; as buscas, do escritório
    copia.barras_metalicas, copia.conjuntos_metalicos, copia.vistas_trabalho = [], [], []            # MET.20c e MET.20d
    copia.nos_metalicos, copia.cargas_de_plano = [], []            # MET.20g e MET.35
    copia.vistas_desenho = []          # MET.22g
    copia.ponte_tekla = {}             # nem as peças no modelo do Tekla (TK.2b)
    copia.armaduras_guardadas = {}     # nem as armaduras guardadas (T.7e)
    copia.eixos = []                   # nem os eixos de locação (J.3i)
    copia.grupos_titulos, copia.cotagens = [], []   # nem os títulos replicados (G.18) nem a cotagem (G.17c)
    copia.vento.v0, copia.vento.origem_v0 = 0.0, ""   # V0 é do local da obra; S1, S2 e S3 seguem (D.2Q)
    copia.empuxo = Empuxo()            # P.6c7: o solo é do local da obra, como o V0: o template volta ao padrão
    copia.processamento = RegistroProcessamento()     # o template nunca foi processado (D.2P)
    for pav in copia.pavimentos:
        pav.vigas, pav.lajes, pav.aberturas, pav.bordos, pav.desenhos, pav.furos_viga, pav.volumetria = [], [], [], [], [], [], []
        pav.escadas = []
        pav.blocos = []
        pav.muros = []
        pav.sapatas, pav.vigas_alavanca = [], []         # P.6i1
        pav.tubuloes = []                                # SE.6b1
        pav.cortinas = []                                # P.6h1
        pav.consolos = []                                # P.12e1c
        pav.paredes = []                                 # PS.3
        pav.piscinas = []
        pav.sondagens = []                               # P.17f
        pav.cargas_pontuais = []                         # D-461
        pav.cargas_cobertura = []                        # D-464
        pav.impactos_pilar = []                          # D-465
        pav.cargas_reservatorio = []                     # D-470
        pav.cargas_empuxo = []                           # EMP.1 (D-2274)
        pav.alinhamentos_alvenaria = []                  # D-724
        pav.rpus, pav.rtes, pav.cabos_laje, pav.linhas_cotagem_cabos = [], [], [], []   # LP.1a, LP.5, LP.6
    return TemplateEdificio(copia, criterios)


def _so_as_buscas(lista) -> list[OrganizacaoMetalica]:
    """As buscas de peças de aço salvas com nome, sem o lote e a fase de cada peça."""
    return [OrganizacaoMetalica(buscas=copy.deepcopy(o.buscas)) for o in lista if o.buscas]


def _ler_buscas(dados) -> list[OrganizacaoMetalica]:
    from estructo.modelo.lotes_aco import construir_organizacao, validar_organizacao
    if not dados:
        return []
    try:
        lista = _so_as_buscas([construir_organizacao(o, _construir) for o in dados])
        erros = validar_organizacao(lista)
    except (TypeError, AttributeError, ValueError) as erro:
        raise TemplateInvalido(f"buscas de peças de aço: {erro}") from erro
    if erros:
        raise TemplateInvalido(f"buscas de peças de aço: {'; '.join(erros)}")
    return lista


def salvar(template: TemplateEdificio, caminho: str | os.PathLike) -> Path:
    destino = Path(caminho)
    dados = {"formato": FORMATO, "versao_formato": VERSAO_FORMATO,
             "edificio": asdict(template.edificio), "criterios": template.criterios}
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return destino


def _construir(classe, dados: Any, caminho: str):
    if not isinstance(dados, dict):
        raise TemplateInvalido(f"{caminho}: esperado objeto")
    desconhecidos = set(dados) - {f.name for f in fields(classe)}
    if desconhecidos:
        raise TemplateInvalido(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    try:
        return classe(**dados)
    except TypeError as erro:
        raise TemplateInvalido(f"{caminho}: {erro}") from erro


def ler(caminho: str | os.PathLike) -> TemplateEdificio:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise TemplateInvalido(f"JSON inválido: {erro}") from erro
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise TemplateInvalido("não é um template de edifício do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise TemplateInvalido(f"versão {dados.get('versao_formato')} não suportada")
    bruto = dict(dados.get("edificio") or {})
    bruto.pop("pilares", None)          # elementos não entram no template (D.2K)
    bruto.pop("anotacoes", None)        # nem anotações e folhas da obra (D.2O)
    bruto.pop("folhas", None)
    bruto.pop("modelos_ifc", None)     # nem os IFC das disciplinas (27/11/2026)
    bruto.pop("vistas_salvas", None)   # nem as vistas salvas do 3D (28/11/2026)
    bruto.pop("caixas_corte", None)
    bruto.pop("grupos_3d", None)       # nem os grupos do organizador
    bruto.pop("familias_consolo", None)
    bruto.pop("barras_metalicas", None)
    bruto.pop("conjuntos_metalicos", None)
    bruto.pop("detalhamentos_metalicos", None)
    for campo in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas", "ligacoes_metalicas", "ligacoes_projeto", "numeracao_metalica", "casos_ignorados"):
        bruto.pop(campo, None)
    bruto["organizacao_metalica"] = _ler_buscas(bruto.get("organizacao_metalica"))        # AS.8b
    bruto.pop("nos_metalicos", None)
    bruto.pop("cargas_de_plano", None)
    bruto.pop("vistas_trabalho", None)
    bruto.pop("vistas_desenho", None)
    bruto.pop("ponte_tekla", None)
    bruto.pop("armaduras_guardadas", None)
    bruto.pop("eixos", None)            # nem os eixos de locação (J.3i)
    bruto["vento"] = _construir(Vento, bruto.get("vento", {}), "vento")   # D.2Q
    bruto["empuxo"] = _construir(Empuxo, bruto.get("empuxo", {}), "empuxo")   # P.6c7
    bruto["pre_moldado"] = _construir(PreMoldado, bruto.get("pre_moldado", {}), "pre_moldado")   # PRE.3
    bruto.pop("processamento", None)    # D.2P: edifício do template nunca foi processado
    bruto["pavimentos"] = [_construir(Pavimento, {**p, "vigas": [], "lajes": [], "aberturas": [], "bordos": [], "desenhos": [], "furos_viga": [], "volumetria": [], "escadas": [], "blocos": [], "muros": [], "sapatas": [], "tubuloes": [], "vigas_alavanca": [], "cortinas": [], "consolos": [], "paredes": [], "piscinas": [], "sondagens": [], "cargas_pontuais": [], "cargas_cobertura": [], "impactos_pilar": [], "cargas_reservatorio": [], "cargas_empuxo": [], "alinhamentos_alvenaria": [], "rpus": [], "rtes": [], "cabos_laje": [], "linhas_cotagem_cabos": []} if isinstance(p, dict) else p, f"pavimentos[{k}]")
                           for k, p in enumerate(converter_altura_antiga(bruto.get("pavimentos", [])))]
    bruto["corpos"] = [_construir(Corpo, c, f"corpos[{k}]") for k, c in enumerate(bruto.get("corpos", []))]
    bruto["juntas"] = [_construir(Junta, j, f"juntas[{k}]") for k, j in enumerate(bruto.get("juntas", []))]
    edificio = _construir(Edificio, bruto, "edificio")
    criterios = dados.get("criterios") or {}
    # P.8a: o valor segue o tipo do critério (número, texto, sim/não ou lista)
    if not isinstance(criterios, dict) or not all(isinstance(v, (int, float, str, list)) for v in criterios.values()):
        raise TemplateInvalido("criterios: esperado chave → valor (número, texto, sim/não ou lista)")
    from estructo.criterios import POR_CHAVE, normalizar

    def _valor(k, v):
        d = POR_CHAVE.get(k)
        if d is not None:
            return normalizar(d, tuple(v) if isinstance(v, list) else v)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    return TemplateEdificio(edificio, {k: _valor(k, v) for k, v in criterios.items()})


def novo_edificio(template: TemplateEdificio, nome: str | None = None) -> Edificio:
    """Cópia do edifício do template com ids novos (pavimentos, corpos e juntas religadas)."""
    e = copy.deepcopy(template.edificio)
    e.id = novo_id()
    if nome:
        e.nome = nome
    for p in (*e.pavimentos, *e.organizacao_metalica):
        p.id = novo_id()
    return _religar(e, template.edificio)


def _religar(e: Edificio, origem: Edificio) -> Edificio:
    ids = {}
    for antigo, corpo in zip(origem.corpos, e.corpos):
        corpo.id = novo_id()
        ids[antigo.id] = corpo.id
    for junta in e.juntas:
        junta.id = novo_id()
        junta.corpo_a, junta.corpo_b = ids.get(junta.corpo_a, ""), ids.get(junta.corpo_b, "")
    return e


def aplicar_criterios(projeto: Projeto, edificio: Edificio, criterios: dict[str, object]) -> None:
    """Põe os valores do template nos critérios do edifício (que já existem como cópia do padrão)."""
    from estructo.criterios import POR_CHAVE, normalizar
    from estructo.modelo import Criterio
    proprios = {c.chave: c for c in projeto.criterios if c.escopo == "edifício" and c.alvo == edificio.id}
    for chave, valor in criterios.items():
        d = POR_CHAVE.get(chave)
        if d is None or "edifício" not in d.escopos or not d.valido(valor):
            continue
        valor = normalizar(d, valor)          # P.8a: lista lida do arquivo vira tupla
        if chave in proprios:
            proprios[chave].valor, proprios[chave].autor = valor, "template"
        else:
            projeto.criterios.append(Criterio(chave, valor, "edifício", edificio.id, "template"))
