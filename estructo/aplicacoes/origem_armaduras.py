"""T.7e: de onde sai a armadura do detalhamento de uma obra importada do TQS. Sem Qt.

Pedido do Eng. Rodrigo (30/12/2026), as duas opções do «Gerar detalhamento»: «uma opção de detalhamento exclusivo que
considere apenas armaduras já detalhadas no TQS, e montagem de planta de formas, perspectivas, etc, mantendo exatamente
as armaduras já existentes importadas. Outra opção gera o detalhamento a partir do processamento pelo Estructo».

- «Só as armaduras do TQS» (`TQS`): os detalhes saem dos ferros importados, sem grelha, pórtico nem dimensionamento
  (`tqs.so_tqs`), e nada é completado. O que não tem armadura do TQS não sai e vai para a lista de faltas.
- «Pelo processamento do Estructo» (`ESTRUCTO`): a armadura importada sai dos elementos, e o processamento de sempre os
  dimensiona e detalha.

Nada se perde na troca: a armadura importada (`armadura_tqs`, `desenho_tqs` e `armadura_lajes_tqs`) e os detalhes editados
ou verificados da opção que sai ficam em `Edificio.armaduras_guardadas` e voltam com ela. O detalhe gerado não se guarda:
sai de novo dos mesmos ferros (TQS) ou do cálculo (Estructo). O detalhe que existe nas duas opções fica com o mesmo id, e
as vistas dele nas folhas continuam onde estavam. A troca é uma `Diferenca` só (um desfazer), com o par `armaduras`.
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field

from estructo.modelo import comandos as cm
from estructo.tqs import so_tqs
from estructo.tqs.so_tqs import FORA, INCOMPLETO, Falta

TQS, ESTRUCTO = "tqs", "estructo"
ROTULOS = {TQS: "Só com as armaduras do TQS", ESTRUCTO: "Pelo processamento do Estructo"}
CAMPOS = ("armadura_tqs", "desenho_tqs")
DE_ANTES = "importacao_anterior"      # em `aplicacao`: o detalhe editado é de uma importação do TQS anterior à de agora
ANTERIOR = "armadura_anterior"        # em `aplicacao`: o detalhe ainda mostra a armadura da opção de antes
SEM_ARMADURA = {"pecas", "metalicas"}                        # tipos do Detalhar que são só geometria: valem nas duas opções
SO_FORMA = {("forma_piscina", "piscina"), ("forma_pre_moldado", "montagem_vigotas")}
_NAO_LIDO = re.compile(r"não importad|não lid|sem representação|ficou com 2 ramos|representações diferentes")


@dataclass
class Troca:
    diferenca: cm.Diferenca
    faltas: list[Falta] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    detalhes: int = 0                       # quantos detalhes ficam com a armadura da opção


# --- o que o edifício tem --------------------------------------------------------------------------------------------
def _elementos(edificio):
    """(tipo da lista de faltas, elemento, pavimento ou None) dos elementos que podem ter armadura do TQS."""
    for p in edificio.pilares:
        yield "Pilares", p, None
    for pav in edificio.pavimentos:
        for campo, tipo in (("vigas", "Vigas"), ("blocos", "Blocos"), ("sapatas", "Sapatas")):
            for x in getattr(pav, campo, None) or ():
                yield tipo, x, pav


def tem_armadura_em_uso(edificio) -> bool:
    """Algum elemento do edifício está com a armadura importada do TQS."""
    return any(getattr(x, c, None) for _t, x, _p in _elementos(edificio) for c in CAMPOS) or \
        any(getattr(p, "armadura_lajes_tqs", None) for p in edificio.pavimentos)


def tem_armadura_do_tqs(edificio) -> bool:
    """O edifício tem armadura importada do TQS, em uso ou guardada: as duas opções aparecem no «Gerar detalhamento»."""
    return bool((edificio.armaduras_guardadas or {}).get(TQS)) or tem_armadura_em_uso(edificio)


def origem(edificio) -> str:
    """A opção escolhida por último; na obra importada em que ninguém escolheu, "" (os dois misturados, como até a T.7b)."""
    return (edificio.armaduras_guardadas or {}).get("origem", "")


def em_uso(edificio) -> str:
    """A opção que o «Gerar detalhamento» mostra marcada: a escolhida; sem escolha, a do TQS."""
    return origem(edificio) or TQS


# --- os detalhes de cada opção ---------------------------------------------------------------------------------------
def _aplicacao(doc) -> dict:
    return doc.aplicacao if isinstance(doc.aplicacao, dict) else {}


def e_de_armadura(doc) -> bool:
    """O detalhe foi gerado pelo programa e mostra armadura (as fôrmas, os cortes e as peças metálicas ficam nas duas)."""
    from estructo.aplicacoes import detalhar as dtl
    if not dtl._da_aplicacao(doc):
        return False
    k = dtl.chave(doc)[:2]
    return k not in SO_FORMA and any(k in d for t, d in dtl.DETALHES_DO_TIPO.items() if t not in SEM_ARMADURA)


_LAJE_DO_ESTRUCTO = ("tela", "tipico")            # tela soldada e detalhes típicos: critério do Estructo


def _e_laje(doc) -> bool:
    return doc.tipo == "armadura_laje" and _aplicacao(doc).get("tipo") == "laje"


def do_tqs(edificio, doc) -> bool:
    """O detalhe mostra a armadura importada do TQS que está nos elementos (ou o desenho do DXF dele, T.8)."""
    from estructo.tqs.reserva_dxf import e_reserva
    from estructo.tqs.trava import armadura_do_detalhe
    if _e_laje(doc) and _aplicacao(doc).get("formato") in _LAJE_DO_ESTRUCTO:       # saem de critério do Estructo
        return False
    if _e_laje(doc):
        from estructo.lajes.dimensionamento import INFERIOR
        pav = next((p for p in edificio.pavimentos if p.id == doc.pavimento_id), None)
        dados = getattr(pav, "armadura_lajes_tqs", None) or {}
        return bool(dados.get(_aplicacao(doc).get("face") or INFERIOR))      # as vigotas saem com a positiva
    if _aplicacao(doc).get("tipo") == "impossivel_dimensionar":
        return False
    return e_reserva(doc) or armadura_do_detalhe(edificio, doc) is not None


def _editado(doc) -> bool:
    from estructo.desenho import verificacao as vf
    return doc.verificacao != vf.GERADA or bool(doc.tqs_editor)


def _protendida(edificio, doc) -> bool:
    from estructo.modelo.elementos import viga_protendida_no_detalhe
    from estructo.tqs.trava import elemento_do_detalhe
    achado = elemento_do_detalhe(edificio, doc)
    return achado is not None and achado[0] == "viga" and viga_protendida_no_detalhe(achado[1])


# --- só com as armaduras do TQS --------------------------------------------------------------------------------------
def documentos_so_tqs(projeto, edificio) -> tuple[list, list[Falta], list[str], list]:
    """Os detalhes que saem só dos ferros importados do TQS, o que ficou de fora ou incompleto, os avisos do desenho e os
    detalhes que ficaram de fora só porque a fôrma mudou (T.9). Não resolve grelha nem pórtico e não dimensiona."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.tqs import forma_importada as fi
    from estructo.tqs.reserva_dxf import aplicar_reservas, com_reserva, e_reserva
    docs, avisos = [], []
    with so_tqs.coletando() as faltas:
        for fazer in (dtl._pilares, dtl._blocos, dtl._sapatas, dtl._vigas, dtl._lajes):
            feitos, av = fazer(projeto, edificio)
            docs += feitos
            avisos += av
    reservas = {x.id for _t, x, _p in com_reserva(edificio)}
    docs, av = aplicar_reservas(edificio, docs, ("pilares", "blocos", "sapatas", "vigas"))
    avisos += av
    # a estaca do bloco, a tarja «IMPOSSÍVEL DIMENSIONAR» e o que mais não vier do desenho do TQS ficam de fora; o detalhe
    # típico de furo sai dos ferros das vigas do TQS
    docs = [d for d in docs if do_tqs(edificio, d) or d.tipo == "detalhe_tipico"]
    from estructo.bim.posicao_detalhe import gravar_posicoes
    gravar_posicoes(edificio, docs)
    mudaram = [d for d in docs if fi.forma_mudou(edificio, d)]
    docs = [d for d in docs if not any(d is x for x in mudaram)]
    for d in mudaram:
        faltas.append(Falta(FORA, _tipo_do_doc(d), _pavimento(edificio, d), d.nome,
                            "a fôrma mudou depois da importação do TQS: confirme a armadura em «Detalhar elementos»"))
    faltas += _sem_detalhe(edificio, docs, faltas, reservas)
    faltas += _incompletos(edificio, [d for d in docs if not e_reserva(d)], avisos)
    faltas += _nunca_importados(edificio)
    return docs, faltas, avisos, mudaram


def _pavimento(edificio, doc) -> str:
    return next((p.nome for p in edificio.pavimentos if p.id == doc.pavimento_id), "")


def _tipo_do_doc(doc) -> str:
    app = str(_aplicacao(doc).get("tipo") or "")
    return next((r for t, r in (("pilar", "Pilares"), ("viga", "Vigas"), ("bloco", "Blocos"), ("sapata", "Sapatas"),
                                ("laje", "Lajes")) if t in app), "Outros detalhes")


def _desenhados(edificio, docs) -> dict[str, list]:
    """{id do elemento: os detalhes dele}, os dos iguais («P1=P2») em cada um."""
    from estructo.modelo.elementos import nome_exibido
    por_viga: dict[str, list] = {}
    por_nome: dict[tuple, list] = {}
    for d in docs:
        a = _aplicacao(d)
        por_viga.setdefault(a.get("viga_id") or a.get("elemento_id") or "", []).append(d)
        for n in (d.nome or "").split(" ")[0].split("="):
            por_nome.setdefault((_tipo_do_doc(d), d.pavimento_id if _tipo_do_doc(d) != "Pilares" else "", n), []).append(d)
    saida = {}
    for tipo, x, pav in _elementos(edificio):
        nomes = {x.nome, nome_exibido(x)} if tipo in ("Pilares", "Vigas") else {x.nome}
        achados = [*por_viga.get(x.id, ()), *(d for n in nomes for d in por_nome.get((tipo, pav.id if pav else "", n), ()))]
        saida[x.id] = list({id(d): d for d in achados}.values())
    return saida


def _sem_detalhe(edificio, docs, faltas, reservas) -> list[Falta]:
    ja = {(f.tipo, f.onde, n) for f in faltas if f.situacao == FORA for n in f.nome.split(" ")[0].split("=")}
    desenhados = _desenhados(edificio, docs)
    saida = []
    for tipo, x, pav in _elementos(edificio):
        onde = pav.nome if pav is not None else ""
        if desenhados[x.id] or (tipo, onde, x.nome) in ja:
            continue
        lida = getattr(x, "armadura_tqs", None) or x.id in reservas
        if tipo == "Pilares" and not lida and not x.detalhar:       # T.7h: OBRA-10 P309 a P315, apoios fictícios de 5 × 5 cm
            saida.append(Falta(FORA, tipo, onde, x.nome, "pilar fictício, marcado para não detalhar no TQS" if x.ficticio
                               else "marcado para não detalhar no TQS"))
            continue
        saida.append(Falta(FORA, tipo, onde, x.nome, "armadura do TQS lida, mas o detalhe não se desenha com ela" if lida
                           else "sem armadura do TQS"))
    return saida


def _incompletos(edificio, docs, avisos) -> list[Falta]:
    """Os elementos cujo desenho não traz toda a armadura do TQS: ferro que o leitor não importou (avisos do desenho) e
    posição que diverge da tabela de ferros do próprio TQS (T.6)."""
    from estructo.tqs.conferencia import conferir_tabela
    desenhados = _desenhados(edificio, docs)
    saida = []
    for tipo, x, pav in _elementos(edificio):
        dele = desenhados[x.id]
        if not dele:
            continue
        onde = pav.nome if pav is not None else ""
        comecos = {f"{onde} {x.nome}: ".lstrip(), f"{x.nome}: ", *(f"{d.nome}: " for d in dele)}
        motivos = [a.split(": ", 1)[1] for a in avisos if _NAO_LIDO.search(a) and any(a.startswith(c) for c in comecos)] \
            if pav is None or sum(1 for p in edificio.pavimentos for y in p.vigas if y.nome == x.nome) < 2 else \
            [a.split(": ", 1)[1] for a in avisos if _NAO_LIDO.search(a) and a.startswith(f"{onde} {x.nome}: ")]
        tabela = (getattr(x, "armadura_tqs", None) or {}).get("tabela")
        if tabela:
            ditas = {m.group(1) for a in motivos if (m := re.match(r"(N\d+)", a))}        # já dito: o ferro não foi importado
            try:
                divs = conferir_tabela(x.nome, dele, tabela)
            except (ValueError, KeyError, TypeError, AttributeError):
                divs = []                           # tabela gravada malformada: sem conferência, como na Central (T.6b)
            motivos += [f"diverge da tabela de ferros do TQS: {d.mensagem}" for d in divs if f"N{d.pos}" not in ditas]
        if motivos:
            saida.append(Falta(INCOMPLETO, tipo, onde, x.nome, "; ".join(dict.fromkeys(motivos))))
    return saida + _lajes_incompletas(edificio, docs)


def _lajes_incompletas(edificio, docs) -> list[Falta]:
    """A planta de lajes é uma por pavimento e face: o que o leitor não leu do desenho e o que diverge da tabela dele."""
    from estructo.lajes.dimensionamento import INFERIOR
    from estructo.tqs.conferencia import _divergencias_por_elemento
    com_docs = copy.copy(edificio)              # rasa: a conferência lê os detalhes de agora, ainda fora do edifício
    com_docs.documentos = list(docs)
    motivos: dict[tuple, list] = {}
    for pav in edificio.pavimentos:
        if any(_e_laje(d) and d.pavimento_id == pav.id for d in docs):
            for face, dados in (pav.armadura_lajes_tqs or {}).items():
                lidos = [a for a in (dados or {}).get("avisos", ()) if _NAO_LIDO.search(a)]
                if lidos:
                    motivos.setdefault((pav.nome, face), []).extend(lidos)
    for a, _nome, divs in _divergencias_por_elemento(com_docs):
        if a.tipo == "laje":
            motivos.setdefault((a.pavimento.nome, a.face), []).extend(
                f"diverge da tabela de ferros do TQS: {d.mensagem}" for d in divs)
    return [Falta(INCOMPLETO, "Lajes", onde, "Armadura positiva" if face == INFERIOR else "Armadura negativa", "; ".join(m))
            for (onde, face), m in motivos.items() if m]


NAO_SE_IMPORTA = "a armadura não é importada do TQS"
NUNCA_IMPORTADOS = (("escadas", "Escadas"), ("muros", "Muros"), ("cortinas", "Cortinas"), ("tubuloes", "Tubulões"),
                    ("vigas_alavanca", "Vigas alavanca"), ("consolos", "Consolos"), ("piscinas", "Piscinas e reservatórios"),
                    ("rpus", "Cabos das lajes protendidas"))


def _nunca_importados(edificio) -> list[Falta]:
    """O que o Estructo desenha, mas não importa armado do TQS: não sai nesta opção."""
    from estructo.desenho.montagem import chave_natural
    saida = []
    for pav in edificio.pavimentos:
        for campo, tipo in NUNCA_IMPORTADOS:
            nomes = sorted({str(getattr(x, "nome", "") or "sem nome") for x in getattr(pav, campo, None) or ()}, key=chave_natural)
            if nomes:
                saida.append(Falta(FORA, tipo, pav.nome, ", ".join(nomes), NAO_SE_IMPORTA))
        com_estacas = sorted((b.nome for b in getattr(pav, "blocos", None) or ()), key=chave_natural)
        if com_estacas:
            saida.append(Falta(FORA, "Estacas", pav.nome, "estacas de " + ", ".join(com_estacas), NAO_SE_IMPORTA))
    return saida


# os detalhes que a opção do TQS desenha, e os que a lista já mostra pelos elementos do modelo
_DESENHADOS = {"pilar", "pilar_lance", "bloco", "sapata", "viga", "laje", "tipico_furo_viga"}
_JA_LISTADOS = {"escada", "escada_especial", "muro", "cortina", "tubulao", "alavanca", "consolo", "piscina", "cabos_laje",
                "elevacao_cabos_laje", "estaca"}


def _dos_detalhes_tirados(edificio, apagados) -> list[Falta]:
    """Os detalhes do Estructo que saem e não são de elemento da lista (punção, radier, cálice, diafragma, viga de rigidez,
    capa...): um por detalhe, com o rótulo do «Detalhar elementos». Tipo novo entra sozinho."""
    from estructo.aplicacoes import detalhar as dtl
    saida = []
    for d in apagados:
        k = dtl.chave(d)[:2]
        if _e_laje(d) and _aplicacao(d).get("formato") in _LAJE_DO_ESTRUCTO:
            saida.append(Falta(FORA, "Lajes", _pavimento(edificio, d), d.nome, NAO_SE_IMPORTA))
            continue
        if k[1] in _DESENHADOS | _JA_LISTADOS or k[1].startswith("reserva_tqs_"):
            continue
        rotulo = next((r for t, r in dtl.ROTULOS.items() if k in dtl.DETALHES_DO_TIPO[t]), "Outros detalhes").split(" (")[0]
        saida.append(Falta(FORA, rotulo, _pavimento(edificio, d), d.nome, NAO_SE_IMPORTA))
    return saida


# --- guardar e devolver ----------------------------------------------------------------------------------------------
def _texto(dados: dict) -> str:
    return json.dumps(dados, ensure_ascii=False, separators=(",", ":")) if any(dados.values()) else ""


def _guardado(edificio, qual: str) -> dict:
    texto = (edificio.armaduras_guardadas or {}).get(qual) or ""
    return {"elementos": {}, "lajes": {}, "documentos": [], "donos": {}, **(json.loads(texto) if texto else {})}


def _documento(dados: dict):
    from estructo.modelo.arquivo_provisorio import _documento as ler
    return ler(copy.deepcopy(dados), "armaduras_guardadas")


def _estado(edificio, para: str) -> dict:
    """O par `Diferenca.armaduras` do lado de agora: só os elementos e pavimentos que a troca muda."""
    if para == ESTRUCTO:
        elementos = {x.id: {c: getattr(x, c) for c in CAMPOS} for _t, x, _p in _elementos(edificio)
                     if any(getattr(x, c, None) for c in CAMPOS)}
        lajes = {p.id: p.armadura_lajes_tqs for p in edificio.pavimentos if p.armadura_lajes_tqs}
    else:
        g = _guardado(edificio, TQS)
        elementos = {x.id: {c: getattr(x, c) for c in CAMPOS} for _t, x, _p in _elementos(edificio) if x.id in g["elementos"]}
        lajes = {p.id: p.armadura_lajes_tqs for p in edificio.pavimentos if p.id in g["lajes"]}
    return {"elementos": copy.deepcopy(elementos), "lajes": copy.deepcopy(lajes),
            "guardadas": dict(edificio.armaduras_guardadas or {})}


def _donos(edificio, docs) -> dict[str, dict]:
    """{id do detalhe: {id do elemento: [nome, nome exibido]}}: o detalhe guardado acha o elemento mesmo renomeado."""
    from estructo.modelo.elementos import nome_exibido
    saida: dict[str, dict] = {}
    por_id = {x.id: x for _t, x, _p in _elementos(edificio)}
    for ident, dele in _desenhados(edificio, docs).items():
        for d in dele:
            saida.setdefault(d.id, {})[ident] = [por_id[ident].nome, nome_exibido(por_id[ident])]
    return saida


def _guardar(edificio, antes: dict, docs: list) -> dict:
    """{"documentos", "donos"} com os detalhes `docs` e os que já estavam em `antes`; na mesma chave, o de agora vale."""
    from estructo.aplicacoes.detalhar import chave
    from estructo.desenho.documento import para_dict
    por_chave = {json.dumps(chave(_documento(d))): d for d in antes["documentos"]}
    por_chave.update({json.dumps(chave(d)): para_dict(d) for d in docs})
    donos = {**antes["donos"], **_donos(edificio, docs)}
    return {"documentos": list(por_chave.values()), "donos": {d["id"]: donos[d["id"]] for d in por_chave.values() if d["id"] in donos}}


def _renomear(doc, nomes: dict[str, str]) -> None:
    """O detalhe guardado com os nomes de agora dos elementos: no nome dele, nos dados e nos textos do desenho."""
    if not nomes:
        return
    padrao = re.compile(r"(?<![\w.])(" + "|".join(re.escape(n) for n in sorted(nomes, key=len, reverse=True)) + r")(?![\w.])")

    def trocar_nome(texto: str) -> str:
        return padrao.sub(lambda m: nomes[m[1]], texto)
    doc.nome = trocar_nome(doc.nome)
    doc.aplicacao = {c: trocar_nome(v) if isinstance(v, str) and c != "arquivo" else v for c, v in doc.aplicacao.items()}
    for o in doc.objetos:
        if o.anotacao is not None and getattr(o.anotacao, "texto", ""):
            o.anotacao.texto = trocar_nome(o.anotacao.texto)


def _voltam(edificio, guarda: dict) -> tuple[list, list[dict]]:
    """(detalhes da guarda religados aos elementos de agora, os que não têm mais elemento ou pavimento, como estavam)."""
    from estructo.modelo.elementos import nome_exibido
    por_id = {x.id: x for _t, x, _p in _elementos(edificio)}
    pavimentos = {p.id for p in edificio.pavimentos}
    ficam, soltos = [], []
    for dados in guarda["documentos"]:
        donos = guarda["donos"].get(dados["id"], {})
        if donos and not any(i in por_id for i in donos) or dados.get("pavimento_id") and dados["pavimento_id"] not in pavimentos:
            soltos.append(dados)
            continue
        doc = _documento(dados)
        nomes = {velho: novo for i, antigos in donos.items() if i in por_id
                 for velho, novo in zip(antigos, (por_id[i].nome, nome_exibido(por_id[i])))}
        _renomear(doc, nomes if any(a != b for a, b in nomes.items()) else {})
        ficam.append(doc)
    return ficam, soltos


def _com_outra_armadura(edificio, docs, puros) -> set[str]:
    """Os ids dos detalhes editados que o Estructo desenhou, no todo ou em parte, embora o elemento tenha armadura do TQS: o
    bloco de arranjo que não se desenha com os ferros do TQS e o pilar com lances completados. `puros`: os detalhes de
    `documentos_so_tqs`, com os de fôrma mudada. O que não se desenha sem o processamento (viga protendida, pilar em L) não
    tem o puro, mas tem os ferros do TQS: continua sendo do TQS."""
    from estructo.aplicacoes.detalhar import chave
    com_puro = {chave(d) for d in puros}
    niveis: dict[str, set] = {}                  # {pilar: os níveis dos lances que saem com os ferros do TQS}
    for d in puros:
        if _tipo_do_doc(d) == "Pilares":
            for n in _nomes_do_doc(d):
                niveis.setdefault(n, set()).update(_niveis(d))
    saida = set()
    for d in docs:
        if _tipo_do_doc(d) == "Pilares":
            do_tqs_ = [niveis[n] for n in _nomes_do_doc(d) if n in niveis]
            do_estructo = not _niveis(d) <= set().union(*do_tqs_) if do_tqs_ else len(_niveis(d)) > _lances_no_tqs(edificio, d)
        else:
            do_estructo = _tipo_do_doc(d) == "Blocos" and chave(d) not in com_puro
        if do_estructo:
            saida.add(d.id)
    return saida


def _nomes_do_doc(doc) -> list[str]:
    return (doc.nome or "").split(" ")[0].split("=")


def _niveis(doc) -> set[str]:
    """Os níveis de topo dos lances que o detalhe do pilar mostra."""
    return {str(la.get("nivel", "")) for la in _aplicacao(doc).get("lances") or ()}


def _lances_no_tqs(edificio, doc) -> int:
    """Quantos lances do pilar o desenho importado mostra, pelo título («Lances 1 - 4») ou pelas marcas de nível."""
    from estructo.tqs.trava import armadura_do_detalhe
    achada = armadura_do_detalhe(edificio, doc)
    dados = achada.dados if achada is not None else {}
    de_ate = dados.get("lances_tqs") or ()
    return int(de_ate[1]) - int(de_ate[0]) + 1 if len(de_ate) == 2 else max(len(dados.get("niveis") or ()) - 1, 0)


def trocar(projeto, edificio, para: str) -> Troca:
    """A diferença que põe os detalhes do edifício na opção `para` (ver o módulo). Na do Estructo os detalhes que
    mostravam a armadura do TQS ficam marcados (`ANTERIOR`, desatualizados) até o processamento os refazer; quem chama
    processa e depois tira os que sobraram (`sobras`)."""
    if para not in ROTULOS:
        raise ValueError(f"origem das armaduras desconhecida: {para}")
    return _para_o_tqs(projeto, edificio) if para == TQS else _para_o_estructo(projeto, edificio)


def _para_o_estructo(projeto, edificio) -> Troca:
    antes = _estado(edificio, ESTRUCTO)
    g, volta = _guardado(edificio, TQS), _guardado(edificio, ESTRUCTO)
    from estructo.aplicacoes.detalhar import chave
    from estructo.desenho import verificacao as vf
    from estructo.tqs.reserva_dxf import e_reserva
    dos_tqs = [d for d in edificio.documentos if e_de_armadura(d) and do_tqs(edificio, d)]
    if any(_editado(d) for d in dos_tqs):         # o editado com armadura do Estructo é desta opção e fica como está
        from estructo.aplicacoes import laje_desenho as ld
        with ld.textos_rapidos():
            docs, _f, _a, mudaram = documentos_so_tqs(projeto, edificio)
        nossos = _com_outra_armadura(edificio, [d for d in dos_tqs if _editado(d)], [*docs, *mudaram])
        dos_tqs = [d for d in dos_tqs if d.id not in nossos]
    religados, soltos = _voltam(edificio, volta)
    alterados, apagados, voltam = [], [], {chave(x): x for x in religados}
    for d in dos_tqs:
        k = chave(d)
        if k in voltam:
            alterados.append((d, voltam.pop(k)))
        elif e_reserva(d):                      # o desenho do DXF não vira detalhe calculado: sai já
            apagados.append(d)
        else:
            depois = copy.deepcopy(d)
            depois.verificacao, depois.desatualizado, depois.tqs_editor = vf.GERADA, True, {}
            from estructo.aplicacoes.laje_desenho import ARMADURA_CALCULADA
            depois.aplicacao = {**{c: v for c, v in _aplicacao(depois).items() if c not in (ARMADURA_CALCULADA, DE_ANTES)}, ANTERIOR: True}
            alterados.append((d, depois))
    mudados = {a.id for a, _d in alterados} | {d.id for d in apagados}
    existentes = {chave(d): d for d in edificio.documentos if e_de_armadura(d) and d.id not in mudados}
    criados, a_mais = [], []
    for k, d in voltam.items():
        if k not in existentes:
            criados.append(d)
        elif _editado(existentes[k]):              # os dois editados: o que está no edifício vale, o outro segue guardado
            a_mais.append(next(x for x in volta["documentos"] if x["id"] == d.id))
        else:                                      # o gerado depois não apaga o editado
            alterados.append((existentes[k], d))
    resto = {"documentos": [*soltos, *a_mais], "donos": volta["donos"]}
    guardar = {"elementos": {**g["elementos"], **antes["elementos"]}, "lajes": {**g["lajes"], **antes["lajes"]},
               **_guardar(edificio, g, [d for d in dos_tqs if _editado(d) or _protendida(edificio, d)])}
    depois = {"elementos": {i: {c: {} for c in CAMPOS} for i in antes["elementos"]}, "lajes": {i: {} for i in antes["lajes"]},
              "guardadas": {"origem": ESTRUCTO, TQS: _texto(guardar), ESTRUCTO: _texto(resto) if resto["documentos"] else ""}}
    return Troca(_diferenca(edificio, ESTRUCTO, criados, alterados, apagados, (antes, depois)), detalhes=len(alterados),
                 avisos=[f"{x['nome']}: o detalhe editado continua guardado; o elemento dele não está mais no modelo" for x in soltos])


def _para_o_tqs(projeto, edificio) -> Troca:
    from estructo.aplicacoes.detalhar import chave, mesmo_desenho
    from estructo.tqs import forma_importada as fi
    antes = _estado(edificio, TQS)
    g, outra = _guardado(edificio, TQS), _guardado(edificio, ESTRUCTO)
    atuais = [d for d in edificio.documentos if e_de_armadura(d)]
    na_guarda, soltos = _voltam(edificio, g)
    ja_eram = {d.id for d in atuais if origem(edificio) != ESTRUCTO and do_tqs(edificio, d)}
    com_armadura = {"elementos": {}, "lajes": {}, "guardadas": antes["guardadas"]}
    for _t, x, _p in _elementos(edificio):
        if x.id in g["elementos"]:            # a que está no elemento (importado de novo) vale sobre a guardada
            com_armadura["elementos"][x.id] = {c: getattr(x, c) or g["elementos"][x.id].get(c) or {} for c in CAMPOS}
    for p in edificio.pavimentos:
        if p.id in g["lajes"]:
            com_armadura["lajes"][p.id] = p.armadura_lajes_tqs or g["lajes"][p.id]
    cm._por_armaduras(edificio, com_armadura)
    try:
        novos, faltas, avisos, mudaram = documentos_so_tqs(projeto, edificio)
        ja_eram -= _com_outra_armadura(edificio, [d for d in atuais if d.id in ja_eram and _editado(d)], [*novos, *mudaram])
        guardados, de_antes = {}, []
        donos_novos = {i for i, x in com_armadura["elementos"].items()
                       if x["armadura_tqs"] and _simples(x["armadura_tqs"]) != g["elementos"][i].get("armadura_tqs")}
        for d in na_guarda:
            if do_tqs(edificio, d):               # o elemento dele ainda tem a armadura
                guardados[chave(d)] = d
                if donos_novos & set(g["donos"].get(d.id, ())) or com_armadura["lajes"].get(d.pavimento_id) and _e_laje(d) and \
                        _simples(com_armadura["lajes"][d.pavimento_id]) != g["lajes"][d.pavimento_id]:
                    de_antes.append(d)
            else:
                soltos.append(next(x for x in g["documentos"] if x["id"] == d.id))
        ficam = {chave(d): copy.deepcopy(d) for d in atuais if d.id in ja_eram and (_editado(d) or _protendida(edificio, d))}
        motivos = {}                   # a marca que já existia fica: quem a tira é o engenheiro (T.9) ou o refazer
        sem_puro = {chave(d) for d in atuais} - {chave(d) for d in (*novos, *mudaram)}
        for d in (*guardados.values(), *ficam.values()):
            if any(d is x for x in de_antes):
                d.aplicacao[DE_ANTES] = True
            mudou = fi.forma_mudou(edificio, d)
            d.desatualizado = bool(d.desatualizado or mudou or any(d is x for x in de_antes))
            if mudou:
                motivos[d.id] = ("detalhe editado mantido e marcado ⚠: a fôrma mudou depois da importação; confirme a armadura "
                                 "em «Detalhar elementos»")
            elif d.desatualizado:
                motivos[d.id] = ("detalhe editado da importação anterior do TQS, mantido e marcado ⚠: confira com a armadura nova"
                                 if _aplicacao(d).get(DE_ANTES) else "detalhe editado mantido e marcado ⚠: confira com a armadura do TQS")
            elif chave(d) in sem_puro and not _protendida(edificio, d):
                motivos[d.id] = "detalhe editado mantido: ele não se desenha de novo só com os ferros do TQS, para conferir"
    finally:
        cm._por_armaduras(edificio, antes)
    finais = {**{chave(d): d for d in novos}, **guardados, **ficam}
    por_chave = {chave(d): d for d in atuais}
    criados = [d for k, d in finais.items() if k not in por_chave]
    alterados = [(por_chave[k], d) for k, d in finais.items()
                 if k in por_chave and not (_igual(por_chave[k], d) and mesmo_desenho(por_chave[k], d))]
    apagados = [d for d in atuais if chave(d) not in finais]
    mantidos = [*guardados.values(), *ficam.values()]
    faltas = _sem_os_que_sairam(edificio, faltas, mantidos)
    faltas += [Falta(INCOMPLETO, _tipo_do_doc(d), _pavimento(edificio, d), d.nome, motivos[d.id]) for d in mantidos if d.id in motivos]
    faltas += [Falta(FORA, _tipo_do_doc(_documento(x)), "", x["nome"], "o detalhe editado continua guardado: o elemento ou a "
                     "armadura dele não está mais no modelo") for x in soltos]
    ditos = {(f.tipo, f.onde, f.nome) for f in faltas}
    tirados = [Falta(*x) for x in json.loads((edificio.armaduras_guardadas or {}).get("tirados") or "[]")]
    tirados = [f for f in tirados if not f.onde or any(p.nome == f.onde for p in edificio.pavimentos)]
    tirados += _dos_detalhes_tirados(edificio, apagados)
    tirados = [f for f in {(f.tipo, f.onde, f.nome): f for f in tirados}.values() if (f.tipo, f.onde, f.nome) not in ditos]
    faltas += tirados
    guardar = _guardar(edificio, outra, [d for d in atuais if d.id not in ja_eram and _editado(d)])
    sobra = {"documentos": soltos, "donos": {x["id"]: g["donos"][x["id"]] for x in soltos if x["id"] in g["donos"]}}
    depois = {**com_armadura, "guardadas": {
        "origem": TQS, TQS: _texto(sobra), ESTRUCTO: _texto(guardar),
        # os detalhes do Estructo que saíram: a lista continua completa ao gerar de novo
        **({"tirados": json.dumps([[f.situacao, f.tipo, f.onde, f.nome, f.motivo] for f in tirados], ensure_ascii=False)} if tirados else {})}}
    return Troca(_diferenca(edificio, TQS, criados, alterados, apagados, (antes, depois)), faltas, avisos, len(finais))


def _simples(dados):
    """Como o arquivo guarda (listas no lugar das tuplas), para comparar com a guarda."""
    return json.loads(json.dumps(dados))


def _igual(a, b) -> bool:
    return (a.verificacao, a.desatualizado, a.tqs_editor, a.multiplicador) == (b.verificacao, b.desatualizado, b.tqs_editor, b.multiplicador)


def _sem_os_que_sairam(edificio, faltas, docs) -> list[Falta]:
    """Tira da lista o que não se gera sem cálculo, mas já tinha detalhe com a armadura do TQS (a viga protendida e o
    editado de fôrma mudada, que ganha a sua linha)."""
    if not docs:
        return faltas
    com = {(_tipo_do_doc(d), _pavimento(edificio, d), n) for d in docs for n in (d.nome or "").split(" ")[0].split("=")}
    from estructo.modelo.elementos import nome_exibido
    for pav in edificio.pavimentos:
        com |= {("Vigas", pav.nome, v.nome) for v in pav.vigas if ("Vigas", pav.nome, nome_exibido(v)) in com}
    return [f for f in faltas if f.situacao != FORA or (f.tipo, f.onde, f.nome) not in com]


def _diferenca(edificio, para, criados, alterados, apagados, armaduras) -> cm.Diferenca:
    from estructo.aplicacoes import detalhar as dtl
    entradas = []
    for atual, novo in alterados:                  # o mesmo id e a mesma vida na folha; só o desenho e o estado mudam
        depois = copy.deepcopy(atual)
        for c in (*dtl.CAMPOS_DO_DESENHO, "nome", "verificacao", "desatualizado", "tqs_editor", "multiplicador"):
            setattr(depois, c, copy.deepcopy(getattr(novo, c)))
        entradas.append(cm.Entrada(atual.id, "DocumentoDesenho", "", antes=copy.deepcopy(atual), depois=depois))
    n = len(edificio.documentos)
    ids = {d.id for d in edificio.documentos}
    novos = []
    for d in criados:
        d = copy.deepcopy(d)
        if d.id in ids:
            d.id = type(d)(tipo=d.tipo, nome=d.nome).id
        novos.append(cm.Entrada(d.id, "DocumentoDesenho", "", n + len(novos), d))
    saem = [x for d in apagados for x in dtl._entradas_apagar(edificio, d)]
    igual = armaduras[0] == armaduras[1]
    return cm.Diferenca(f"Armaduras: {ROTULOS[para].lower().replace('tqs', 'TQS').replace('estructo', 'Estructo')}", edificio.id,
                        criados=tuple(novos), alterados=tuple(entradas), apagados=tuple(saem),
                        armaduras=None if igual else armaduras)


def sobras(edificio, tipos) -> tuple[cm.Diferenca, list[str], list[str]]:
    """Depois do processamento da opção do Estructo: tira os detalhes que ainda mostram a armadura do TQS nos `tipos` que
    ele detalhou (o elemento que o cálculo não armou). O que está em folha emitida fica, marcado desatualizado. Devolve a
    diferença, os nomes dos que saem e os dos que continuam com a armadura do TQS."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import verificacao as vf
    marcados = [d for d in edificio.documentos if _aplicacao(d).get(ANTERIOR) and d.desatualizado]
    saem = [d for d in marcados if not vf.folhas_emitidas_com(edificio, d.id)
            and any(dtl.chave(d)[:2] in dtl.DETALHES_DO_TIPO.get(t, ()) for t in tipos)]
    fora = {d.id for d in saem}
    entradas = tuple(x for d in saem for x in dtl._entradas_apagar(edificio, d))
    return (cm.Diferenca("Tirar os detalhes que o processamento não refez", edificio.id, apagados=entradas),
            [d.nome for d in saem], [d.nome for d in marcados if d.id not in fora])


def em_folha_emitida(edificio, diferenca) -> list[str]:
    """Os detalhes de folha já emitida que a troca muda ou tira: quem chama confirma antes."""
    from estructo.desenho import verificacao as vf
    return [(x.antes or x.depois).nome for x in (*diferenca.alterados, *diferenca.apagados)
            if x.tipo == "DocumentoDesenho" and vf.folhas_emitidas_com(edificio, x.id)]


# --- a lista do que ficou de fora ------------------------------------------------------------------------------------
def linhas_das_faltas(faltas) -> list[tuple[str, str]]:
    """(rótulo, texto) para a janela de consulta: primeiro o incompleto, depois o que ficou de fora, juntando os
    elementos do mesmo tipo e pavimento com o mesmo motivo."""
    from estructo.desenho.montagem import chave_natural
    grupos: dict[tuple, list] = {}
    for f in sorted(faltas, key=lambda f: (f.situacao != INCOMPLETO, f.tipo, f.onde)):
        grupos.setdefault((f.situacao, f.tipo, f.onde, f.motivo), []).append(f.nome)
    return [(("Incompleto" if s == INCOMPLETO else "De fora") + f" · {t}" + (f" · {o}" if o else ""),
             f"{', '.join(sorted(dict.fromkeys(n), key=chave_natural))}: {m}") for (s, t, o, m), n in grupos.items()]
