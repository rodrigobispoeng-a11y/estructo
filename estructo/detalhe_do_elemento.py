"""Os desenhos de detalhe de um elemento do modelo (R.16, Eng. Rodrigo, 25/12/2026: «ao clicar com o direito em qualquer
elemento, adicione a opção de abrir o editor de armaduras», «ou o detalhamento da peça se for metálica»). Sem Qt.

O desenho é achado pelos ids que o detalhamento grava nele (`viga_id`, `lajes`, `bloco_id`...) e pelo nome: o detalhe de iguais
chama «P1=P4», o do pilar longo «P1 Lances 5 - 8», o da cortina «CT1 T1 CORTE». As plantas das lajes levam o nome do pavimento."""
from __future__ import annotations

from estructo.modelo.elementos import LAJE_PI

METALICAS = "metalicas"                      # MET.22: montagem e fabricação da estrutura metálica
# tipo do elemento → tipos do «Detalhar elementos» que o desenham, na ordem de procura
TIPOS = {"Pilar": ("pilares",), "Viga": ("vigas",), "Laje": ("lajes", "cabos_lajes"), "Sapata": ("sapatas",), "VigaAlavanca": ("sapatas",),
         "BlocoEstacas": ("blocos",), "Tubulao": ("tubuloes",), "Muro": ("muros",), "CortinaEstacas": ("cortinas",),
         "Escada": ("escadas",), "Piscina": ("piscinas",), "Consolo": ("consolos",), "BarraMetalica": (METALICAS,),
         "ChapaMetalica": (METALICAS,)}
DO_PAVIMENTO = frozenset({"vigas", "lajes", "cabos_lajes", "consolos"})     # saem da grelha do pavimento do elemento
_IDS = ("viga_id", "elemento_id", "bloco_id", "escada_id", "laje_id", "pilar_id")
_LISTAS_DE_IDS = ("elementos", "lajes")
_SO_GEOMETRIA = ("forma_pre_moldado", "forma_piscina")                      # a fôrma não é a armadura do elemento
# dos desenhos do mesmo elemento, os que ficam para o fim: a estaca do bloco, a capa da viga e a viga de rigidez da sapata
_DEPOIS = ("estaca", "viga_capa", "viga_rigidez", "tipico_furo_viga")
_DE_PLANTA = frozenset({"planta_formas", "prancha", "perspectiva", "corte_esquematico", "corte_edificio", "ampliado_formas",
                        "ampliado_armaduras", "detalhe_tipico"})


def de_aco(obj) -> bool:
    """A barra ou a chapa metálica, a viga em perfil de aço ou o pilar com todos os lances em perfil de aço."""
    from estructo.modelo.barras_metalicas import BarraMetalica
    from estructo.modelo.pecas_soldadas import ChapaMetalica
    lances = getattr(obj, "lances", None)
    return isinstance(obj, (BarraMetalica, ChapaMetalica)) or bool(getattr(obj, "perfil", "")) or (
        bool(lances) and all(getattr(la, "perfil", "") for la in lances))


def dono(edificio, tipo: str, pavimento_id: str, obj) -> tuple:
    """(tipo, pavimento, objeto) de quem leva a armadura: o furo está na viga; a parede e o fundo da piscina, na piscina; a sapata de
    divisa e a do equilíbrio, na viga alavanca."""
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        return tipo, pavimento_id, obj
    if tipo == "FuroViga":
        viga = next((v for v in pav.vigas if v.id == obj.viga_id), None)
        return ("Viga", pavimento_id, viga) if viga is not None else (tipo, pavimento_id, obj)
    if tipo in ("Parede", "Laje"):
        campo = "paredes" if tipo == "Parede" else "lajes"
        piscina = next((x for x in pav.piscinas if obj.id in getattr(x, campo)), None)
        if piscina is not None:
            return "Piscina", pavimento_id, piscina
    if tipo == "Sapata":
        alavanca = next((va for va in pav.vigas_alavanca if obj.id in (va.sapata_divisa, va.equilibrio)), None)
        if alavanca is not None:
            return "VigaAlavanca", pavimento_id, alavanca
    return tipo, pavimento_id, obj


def tipos_de_detalhe(tipo: str, obj) -> tuple[str, ...]:
    """Os tipos do «Detalhar elementos» que desenham o elemento; vazio quando ele não tem detalhe."""
    if de_aco(obj):
        return (METALICAS,)
    if tipo == "Pilar" and getattr(obj, "estaca_broca", False):
        return ("brocas",)
    if tipo == "Laje" and (obj.estacas or obj.base_elastica_nspt or
                           max(obj.base_elastica, obj.base_elastica_kv, obj.base_elastica_tensao_admissivel) > 0):
        return ("radier", "lajes")
    if tipo == "Laje" and obj.tipo == LAJE_PI:
        return ("pecas",)
    return TIPOS.get(tipo, ())


def _ids(ap: dict) -> set:
    saida = {ap[k] for k in _IDS if isinstance(ap.get(k), str)}
    for k in _LISTAS_DE_IDS:
        if isinstance(ap.get(k), (list, tuple)):
            saida |= {x for x in ap[k] if isinstance(x, str)}
    for bloco, campo in (((ap.get("dados") or {}).get("muro") if isinstance(ap.get("dados"), dict) else None, "id"),
                         (ap.get("cortina"), "cortina_id")):
        if isinstance(bloco, dict) and bloco.get(campo):
            saida.add(bloco[campo])
    return saida


def _pelo_nome(doc, nome: str) -> bool:
    partes = [x.strip() for x in (doc.nome or "").split("=")]
    return bool(nome) and any(x == nome or x.startswith(nome + " ") for x in partes)


def _do_elemento(doc, tipo: str, obj, pavimento_id: str) -> bool:
    ap = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if obj.id in _ids(ap):
        return True
    if doc.pavimento_id and pavimento_id and doc.pavimento_id != pavimento_id:
        return False
    nome = getattr(obj, "nome", "")
    if doc.tipo == "estrutura_metalica":              # o nome da peça se repete entre os pavimentos: só pelo id
        return False
    if tipo == "Piscina" and ap.get("tipo") == "piscina":
        return ap.get("piscina") == nome
    if tipo == "Laje" and ap.get("tipo") in ("cabos_laje", "elevacao_cabos_laje"):
        return doc.pavimento_id == pavimento_id       # a planta de cabos é do pavimento inteiro
    return _pelo_nome(doc, nome)


def documentos(edificio, tipo: str, obj, pavimento_id: str = "", no_pavimento: str = "") -> list:
    """Os desenhos do elemento, o que abre primeiro na frente: o do grupo de iguais antes do próprio (que leva só a tarja) e, no
    pilar detalhado em trechos, o do lance de `no_pavimento`."""
    from estructo.aplicacoes import detalhar as dtl
    kinds = tipos_de_detalhe(tipo, obj)
    todos = {par for ps in dtl.DETALHES_DO_TIPO.values() for par in ps}
    pares = {par: k for k, t in enumerate(kinds) for par in dtl.DETALHES_DO_TIPO.get(t, ())}
    saida = []
    for i, d in enumerate(edificio.documentos):
        if d.tipo in _SO_GEOMETRIA:
            continue
        ap = d.aplicacao if isinstance(d.aplicacao, dict) else {}
        par = dtl.chave(d)[:2]
        if par not in pares and (par in todos or d.tipo in _DE_PLANTA):
            continue
        if not _do_elemento(d, tipo, obj, pavimento_id):
            continue
        do_lance = any(str(x.get("lance", "")).partition("#")[0] == no_pavimento for x in ap.get("lances", ()) if isinstance(x, dict))
        saida.append(((par not in pares, pares.get(par, 0), ap.get("tipo") in _DEPOIS, "=" not in (d.nome or ""), not do_lance, i), d))
    return [d for _k, d in sorted(saida, key=lambda x: x[0])]



# --- a peça metálica (MET.30) -------------------------------------------------------------------------------------------
def desenhos_da_peca(edificio, obj) -> tuple:
    """(o desenho do conjunto de fábrica, o da peça simples) da peça de aço; None no que ainda não existe. A peça sem nada soldado tem um
    desenho só, e ele vem nos dois lugares; a chapa solta não tem conjunto."""
    conjunto = simples = None
    for d in edificio.documentos:
        ap = d.aplicacao if isinstance(d.aplicacao, dict) else {}
        if d.tipo != "estrutura_metalica" or obj.id not in (ap.get("elementos") or ()):
            continue
        if ap.get("peca_simples") or "elemento_id" not in ap and "pecas" not in ap:
            simples = simples or d
        else:
            conjunto = conjunto or d
    if conjunto is not None and simples is None and not e_chapa(obj) and "elemento_id" in conjunto.aplicacao \
            and not conjunto.aplicacao.get("pecas_no_desenho"):
        simples = conjunto
    return conjunto, simples


def e_chapa(obj) -> bool:
    from estructo.modelo.pecas_soldadas import ChapaMetalica
    return isinstance(obj, ChapaMetalica)


CONJUNTO, PECA = "conjunto", "peca"


def opcoes_da_peca(edificio, obj) -> tuple[str, ...]:
    """Que desenhos a peça de aço tem: o do conjunto, se sai da fábrica com outras soldadas nela, e o dela sozinha. Antes de o detalhamento
    existir, os dois: só ele diz se a peça leva chapas."""
    from estructo.modelo import pecas_soldadas as ps
    if e_chapa(obj):
        return (CONJUNTO, PECA) if ps.conjunto_da(edificio, obj.id) is not None else (PECA,)
    conjunto, simples = desenhos_da_peca(edificio, obj)
    if conjunto is None:
        return (CONJUNTO, PECA)
    if "elemento_id" not in conjunto.aplicacao:              # a barra da treliça sai no desenho dela
        return (CONJUNTO,)
    return (PECA,) if simples is conjunto else (CONJUNTO, PECA)
