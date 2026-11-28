"""M.2 (ADR-0008, seção 2): catálogo de comandos para o controle por IA. Sem Qt e sem MCP.

Cada entrada tem nome estável, a função (envelope com parâmetros serializáveis), o nível mínimo (Leitura ou
Modelagem), se a ação se desfaz, a unidade declarada de cada parâmetro e uma descrição curta.

Unidades da borda (D-163, respondida pelo aceite do ADR-0008): as do perfil "TQS" do ADR-0001, fixas e independentes
do perfil do projeto: comprimentos em m, seções em cm, ângulos em graus, forças em tf. O núcleo segue em m, rad e kN;
a conversão fica só nos envelopes deste módulo.

Envelopes de Modelagem recebem o edifício como primeiro parâmetro (a sessão resolve pelo `edificio_id`) e devolvem a
`Diferenca` sem aplicar (planejadores). Envelopes de Leitura recebem o projeto e devolvem dados JSON.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Callable

LEITURA, MODELAGEM = "Leitura", "Modelagem"
ANGULOS_VOLUMETRIA = ("angulo", "angulo_revolucao")     # rad no núcleo, graus na borda


@dataclass(frozen=True)
class EntradaCatalogo:
    nome: str
    funcao: Callable[..., Any]
    nivel: str                                   # LEITURA ou MODELAGEM
    descricao: str
    unidades: dict[str, str] = field(default_factory=dict)
    desfaz: bool = True
    chave_pavimento: str | None = None           # parâmetro com o pavimento (chave do desfazer por pavimento, J.22)


CATALOGO: dict[str, EntradaCatalogo] = {}


def registrar(nome: str, nivel: str, descricao: str, unidades: dict[str, str] | None = None, desfaz: bool = True,
              chave_pavimento: str | None = None):
    def decorador(funcao):
        if nome in CATALOGO:
            raise ValueError(f"comando repetido no catálogo: {nome}")
        CATALOGO[nome] = EntradaCatalogo(nome, funcao, nivel, descricao, dict(unidades or {}), desfaz,
                                         chave_pavimento)
        return funcao
    return decorador


# --- conversões da borda ------------------------------------------------------------------------------------------
def _graus(rad: float) -> float:
    return math.degrees(rad)


def _cm(m: float) -> float:
    return m * 100.0


def _volumetria_do_json(campos: dict[str, Any]) -> dict[str, Any]:
    """Ângulos da volumetria em graus na borda → rad no núcleo; o resto (m) passa igual."""
    saida = dict(campos or {})
    for c in ANGULOS_VOLUMETRIA:
        if c in saida and isinstance(saida[c], (int, float)) and not isinstance(saida[c], bool):
            saida[c] = math.radians(saida[c])
    return saida


# --- leitura ------------------------------------------------------------------------------------------------------
def edificio_do_projeto(projeto, edificio_id: str = ""):
    from estructo.modelo.comandos import ComandoRecusado
    if not projeto.edificios:
        raise ComandoRecusado("o projeto não tem edifício")
    if not edificio_id:
        return projeto.edificios[0]
    e = next((x for x in projeto.edificios if x.id == edificio_id), None)
    if e is None:
        raise ComandoRecusado(f"edifício {edificio_id} não existe")
    return e


@registrar("listar_edificios", LEITURA, "Edifícios do projeto (id, nome, número de pavimentos).")
def listar_edificios(projeto) -> list[dict]:
    return [{"id": e.id, "nome": e.nome, "pavimentos": len(e.pavimentos)} for e in projeto.edificios]


@registrar("listar_pavimentos", LEITURA, "Pavimentos do edifício, de baixo para cima (cota e pé-direito em m; pé-direito até o pavimento de baixo, "
           "zero no mais baixo).", {"cota": "m", "pe_direito": "m"})
def listar_pavimentos(projeto, edificio_id: str = "") -> list[dict]:
    e = edificio_do_projeto(projeto, edificio_id)
    return [{"id": p.id, "nome": p.nome, "cota": p.cota, "pe_direito": p.pe_direito, "repeticoes": p.repeticoes}
            for p in sorted(e.pavimentos, key=lambda p: p.cota)]


LISTAS_DA_PLANTA = ("vigas", "lajes", "aberturas", "bordos", "furos_viga", "volumetria", "escadas", "blocos", "muros",
                    "sapatas", "vigas_alavanca", "cargas_pontuais",
                    "cargas_cobertura", "impactos_pilar", "cargas_reservatorio", "alinhamentos_alvenaria")


def _resumo(tipo: str, obj, pavimento_id: str) -> dict:
    """Resumo de um elemento nas unidades da borda (m, cm, graus). Só os campos com unidade conhecida."""
    r: dict[str, Any] = {"id": obj.id, "tipo": tipo, "nome": getattr(obj, "nome", ""), "pavimento_id": pavimento_id}
    if tipo == "Pilar":
        r.update(x=obj.x, y=obj.y, angulo=_graus(obj.angulo), forma=obj.forma,
                 secoes=[{"pavimento_id": lc.pavimento_id, "b": _cm(lc.b), "h": _cm(lc.h)} for lc in obj.lances])
    elif tipo == "Viga":
        r.update(pontos=[list(p) for p in obj.pontos], b=_cm(obj.b), h=_cm(obj.h))
    elif tipo == "Laje":
        r.update(contorno=[list(p) for p in obj.contorno], espessura=_cm(obj.espessura), rebaixo=obj.rebaixo)
    elif tipo == "Escada":
        r.update(pontos=[list(p) for p in obj.pontos], largura=obj.largura, espessura=_cm(obj.espessura),
                 espelho=_cm(obj.espelho), piso=_cm(obj.piso), modelo=obj.tipo)
    elif tipo == "ObjetoVolumetria":
        r.update(forma=obj.tipo, origem=list(obj.origem), angulo=_graus(obj.angulo), cota_base=obj.cota_base)
    elif tipo == "BlocoEstacas":
        r.update(origem=list(obj.origem), angulo=_graus(obj.angulo), altura=obj.altura, estacas=len(obj.estacas),
                 pilares=list(obj.pilares))
    elif tipo == "Sapata":                               # P.6i1
        r.update(origem=list(obj.origem), angulo=_graus(obj.angulo), altura=obj.altura,
                 altura_borda=obj.altura_borda, modelo=obj.tipo, pilares=list(obj.pilares))
    elif tipo == "VigaAlavanca":
        r.update(b=_cm(obj.b), h=_cm(obj.h), sapata_divisa=obj.sapata_divisa, equilibrio=obj.equilibrio)
    elif hasattr(obj, "pontos"):
        r.update(pontos=[list(p) for p in obj.pontos])
    return r


UNIDADES_RESUMO = {"x": "m", "y": "m", "pontos": "m", "contorno": "m", "origem": "m", "angulo": "graus",
                   "b": "cm", "h": "cm", "espessura": "cm", "espelho": "cm", "piso": "cm", "largura": "m",
                   "rebaixo": "m", "cota_base": "m", "altura": "m"}


@registrar("listar_elementos", LEITURA, "Elementos de uma planta (e os pilares que passam por ela), resumidos.",
           UNIDADES_RESUMO)
def listar_elementos(projeto, pavimento_id: str, edificio_id: str = "") -> list[dict]:
    from estructo.modelo.comandos import ComandoRecusado, LISTAS
    e = edificio_do_projeto(projeto, edificio_id)
    pav = next((p for p in e.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado(f"planta {pavimento_id} não existe")
    tipos = {v: k for k, v in LISTAS.items()}
    saida = [_resumo("Pilar", p, pavimento_id) for p in e.pilares if p.lance(pavimento_id) is not None]
    for lista in LISTAS_DA_PLANTA:
        saida += [_resumo(tipos[lista], x, pavimento_id) for x in getattr(pav, lista, ())]
    return saida


@registrar("ler_elemento", LEITURA, "Um elemento pelo ID, resumido nas unidades da borda.", UNIDADES_RESUMO)
def ler_elemento(projeto, id: str, edificio_id: str = "") -> dict:   # noqa: A002 (nome do parâmetro na borda)
    from estructo.modelo.comandos import localizar
    e = edificio_do_projeto(projeto, edificio_id)
    tipo, pav_id, _k, obj = localizar(e, id)
    return _resumo(tipo, obj, pav_id)


@registrar("consistencia", LEITURA, "Erros e avisos da validação do projeto (o mesmo crivo da tela).")
def consistencia(projeto) -> list[dict]:
    from estructo.modelo import validar
    return [{"severidade": p.severidade, "caminho": p.caminho, "mensagem": p.mensagem} for p in validar(projeto)]


# --- modelagem (planejadores: devolvem a Diferenca sem aplicar) ----------------------------------------------------
@registrar("mover", MODELAGEM, "Move os elementos de (dx, dy) em planta.", {"dx": "m", "dy": "m"})
def mover(edificio, ids: list[str], dx: float, dy: float):
    from estructo.modelo import comandos as cmd
    return cmd.mover(edificio, ids, dx, dy)


@registrar("copiar", MODELAGEM, "Copia os elementos deslocados de (dx, dy), com nomes novos.", {"dx": "m", "dy": "m"})
def copiar(edificio, ids: list[str], dx: float, dy: float):
    from estructo.modelo import comandos as cmd
    return cmd.copiar(edificio, ids, dx, dy)


@registrar("girar", MODELAGEM, "Gira os elementos em volta de (cx, cy); ângulo anti-horário.",
           {"cx": "m", "cy": "m", "angulo": "graus"})
def girar(edificio, ids: list[str], cx: float, cy: float, angulo: float, manter_originais: bool = False):
    from estructo.modelo import comandos as cmd
    return cmd.girar(edificio, ids, (cx, cy), math.radians(angulo), apagar_originais=not manter_originais)


@registrar("apagar", MODELAGEM, "Apaga os elementos (recusa se outro elemento depende deles).")
def apagar(edificio, ids: list[str]):
    from estructo.modelo import comandos as cmd
    return cmd.apagar(edificio, ids)


@registrar("criar_volumetria", MODELAGEM, "Novo sólido de volumetria na planta (caixa, cilindro, cone, extrusão...).",
           {"campos.origem": "m", "campos.largura": "m", "campos.profundidade": "m", "campos.altura": "m",
            "campos.raio": "m", "campos.cota_base": "m", "campos.angulo": "graus", "campos.angulo_revolucao": "graus"},
           chave_pavimento="pavimento_id")
def criar_volumetria(edificio, pavimento_id: str, tipo: str, campos: dict | None = None):
    from estructo.modelo import volumetria as vol
    return vol.criar_volumetria(edificio, pavimento_id, tipo, **_volumetria_do_json(campos or {}))


@registrar("alterar_volumetria", MODELAGEM, "Muda campos de um sólido de volumetria.",
           {"campos.angulo": "graus", "campos.angulo_revolucao": "graus", "campos.*": "m"})
def alterar_volumetria(edificio, id: str, campos: dict):   # noqa: A002
    from estructo.modelo import volumetria as vol
    return vol.alterar_volumetria(edificio, id, **_volumetria_do_json(campos))


@registrar("apagar_volumetria", MODELAGEM, "Apaga sólidos de volumetria.")
def apagar_volumetria(edificio, ids: list[str]):
    from estructo.modelo import volumetria as vol
    return vol.apagar_volumetria(edificio, ids)


def como_json(valor: Any) -> Any:
    """Tuplas → listas, dataclasses → dicionários (resultado das ferramentas)."""
    if is_dataclass(valor) and not isinstance(valor, type):
        return {f.name: como_json(getattr(valor, f.name)) for f in fields(valor)}
    if isinstance(valor, dict):
        return {str(k): como_json(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [como_json(v) for v in valor]
    return valor
