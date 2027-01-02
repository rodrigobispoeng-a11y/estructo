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

import contextlib
import contextvars
import copy
import math
from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Callable

LEITURA, MODELAGEM = "Leitura", "Modelagem"
# M.3a (D-870): roda os processamentos validados sem mexer no modelo; a sessão decide onde roda (sem tela: na hora;
# com tela: pela janela de andamento, M.3b)
PROCESSAMENTO = "Processamento"
# M.4b (D-872): grava arquivos e dá revisão às folhas; não se desfaz. Sem tela, só no nível Execução e numa pasta nova
# ou vazia; com tela, a janela Emitir abre com o pedido da IA e só o engenheiro emite
EMISSAO = "Emissão"
# TK.6 (D-3332): os pedidos à ponte com o Tekla que mudam algo; só com tela, e a pessoa conclui em qualquer nível
PONTE = "Ponte"
# BP.3: muda a biblioteca de perfis e materiais do escritório, que é um arquivo de todos os projetos e não se desfaz. A função devolve uma
# `biblioteca_dados.Mudanca`; em qualquer nível que não o Leitura vira proposta, e só o aceite do engenheiro grava
BIBLIOTECA = "Biblioteca"
ANGULOS_VOLUMETRIA = ("angulo", "angulo_revolucao")     # rad no núcleo, graus na borda


@dataclass(frozen=True)
class EntradaCatalogo:
    nome: str
    funcao: Callable[..., Any]
    nivel: str                                   # LEITURA, MODELAGEM, PROCESSAMENTO, EMISSAO ou PONTE
    descricao: str
    unidades: dict[str, str] = field(default_factory=dict)
    desfaz: bool = True
    chave_pavimento: str | None = None           # parâmetro com o pavimento (chave do desfazer por pavimento, J.22)


CATALOGO: dict[str, EntradaCatalogo] = {}

# M.2c3: os padrões de título do projeto (P, V, L…) chegam aos envelopes, que só recebem o edifício, por este contexto,
# que a sessão abre em volta de cada chamada
_PADROES_TITULO: contextvars.ContextVar[tuple] = contextvars.ContextVar("padroes_titulo", default=())


# M.4a: o projeto da chamada, para os envelopes de Modelagem que precisam dele além do edifício (Detalhar elementos)
_PROJETO: contextvars.ContextVar[Any] = contextvars.ContextVar("projeto", default=None)
# M.3b (D-870): quem roda o processamento global; sem tela, `execucao_global.executar` direto; com tela, a sessão Qt
# põe aqui a janela de andamento (etapas passo a passo e Cancelar). Assinatura: (projeto, edificio, grupos) →
# ResultadoGlobal, ou None quando o engenheiro cancelou
_PROCESSADOR: contextvars.ContextVar[Callable | None] = contextvars.ContextVar("processador", default=None)


@contextlib.contextmanager
def com_processador(processador):
    marca = _PROCESSADOR.set(processador)
    try:
        yield
    finally:
        _PROCESSADOR.reset(marca)


# M.4b: quem emite; sem tela, `emitir_sem_tela`; com tela, a janela Emitir com o pedido marcado. Assinatura:
# (projeto, edificio, folha_ids, formatos, pasta) → ResultadoEmissao, ou None quando o engenheiro cancelou
_EMISSOR: contextvars.ContextVar[Callable | None] = contextvars.ContextVar("emissor", default=None)


@contextlib.contextmanager
def com_emissor(emissor):
    marca = _EMISSOR.set(emissor)
    try:
        yield
    finally:
        _EMISSOR.reset(marca)


# SF.4: quem atualiza as folhas; só com tela (as plantas são desenhadas por ela). Assinatura: (projeto, edificio,
# folha_ids) → títulos das folhas em dia, ou None quando o engenheiro não aceitou
_ATUALIZADOR: contextvars.ContextVar[Callable | None] = contextvars.ContextVar("atualizador", default=None)


@contextlib.contextmanager
def com_atualizador(atualizador):
    marca = _ATUALIZADOR.set(atualizador)
    try:
        yield
    finally:
        _ATUALIZADOR.reset(marca)


@contextlib.contextmanager
def no_projeto(projeto):
    marca = _PADROES_TITULO.set(tuple(getattr(projeto, "padroes_titulo", None) or ()))
    marca_projeto = _PROJETO.set(projeto)
    try:
        yield
    finally:
        _PROJETO.reset(marca_projeto)
        _PADROES_TITULO.reset(marca)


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
                    "sapatas", "tubuloes", "vigas_alavanca", "cortinas", "consolos", "cargas_pontuais",
                    "cargas_cobertura", "impactos_pilar", "cargas_reservatorio", "cargas_empuxo")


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
        if obj.operacao:                                 # N.5
            r.update(operacao=obj.operacao, solidos=[o.nome for o in obj.operandos])
    elif tipo == "BlocoEstacas":
        r.update(origem=list(obj.origem), angulo=_graus(obj.angulo), altura=obj.altura, estacas=len(obj.estacas),
                 pilares=list(obj.pilares))
    elif tipo == "Sapata":                               # P.6i1
        r.update(origem=list(obj.origem), angulo=_graus(obj.angulo), altura=obj.altura,
                 altura_borda=obj.altura_borda, modelo=obj.tipo, pilares=list(obj.pilares))
    elif tipo == "Tubulao":                              # SE.6b1
        r.update(origem=list(obj.origem), fuste=_cm(obj.fuste), base=_cm(obj.base), comprimento=obj.comprimento,
                 altura_base=_cm(obj.altura_base), rodape=_cm(obj.rodape), escavacao=obj.escavacao, pilares=list(obj.pilares))
    elif tipo == "Consolo":                              # P.12e1c
        r.update(familia_id=obj.familia_id, hospedeiro_id=obj.hospedeiro_id, rebaixo=obj.rebaixo,
                 direcao=_graus(obj.direcao), afastamento=obj.afastamento, posicao=obj.posicao, lado=obj.lado)
    elif tipo == "VigaAlavanca":
        r.update(b=_cm(obj.b), h=_cm(obj.h), sapata_divisa=obj.sapata_divisa, equilibrio=obj.equilibrio)
    elif tipo == "CargaPontual":                         # M.2i: em tf e tf·m, como a tela
        r.update(pontos=[list(p) for p in obj.pontos], permanente=_componentes_tf(obj.permanente),
                 variavel=_componentes_tf(obj.variavel))
    elif tipo == "CargaCobertura":                       # M.2j: em tf/m²
        r.update(pontos=[list(p) for p in obj.pontos], composicao=obj.composicao,
                 permanente=_em(obj.permanente, "pressao", "tf/m²"), variavel=_em(obj.variavel, "pressao", "tf/m²"))
    elif tipo == "CargaReservatorio":                    # M.2j: peso da água em tf
        r.update(pontos=[list(p) for p in obj.pontos], modelo=obj.modelo, capacidade=obj.capacidade,
                 diametro=obj.diametro, natureza=obj.natureza, peso=_em(obj.peso, "forca", "tf"))
    elif tipo == "CargaEmpuxo":                          # EMP.1 (D-2274): pressões em tf/m², como o TQS
        r.update(pontos=[list(p) for p in obj.pontos], pavimento_base_id=obj.pavimento_base_id, caso=obj.caso,
                 **{k: _em(getattr(obj, k), "pressao", "tf/m²") for k in ("g_base", "g_topo", "q_base", "q_topo")})
    elif hasattr(obj, "pontos"):
        r.update(pontos=[list(p) for p in obj.pontos])
    if tipo in ("Viga", "Laje") and getattr(obj, "cargas", None):   # M.2i: só quando há (tf/m na viga, tf/m² na laje)
        grandeza, unidade = ("forca_por_comprimento", "tf/m") if tipo == "Viga" else ("pressao", "tf/m²")
        r["cargas"] = [{"natureza": c.natureza, "valor": _em(c.valor, grandeza, unidade), "descricao": c.descricao,
                        **({"trecho": list(c.trecho)} if getattr(c, "trecho", None) else {})} for c in obj.cargas]
    return r


def _em(valor, grandeza: str, unidade: str) -> float:
    from estructo import unidades as un
    return un.de_interna(float(valor), grandeza, unidade)


def _componentes_tf(valores) -> list[float]:
    return [_em(v, "forca" if k < 3 else "momento", "tf" if k < 3 else "tf·m") for k, v in enumerate(valores)]


UNIDADES_RESUMO = {"x": "m", "y": "m", "pontos": "m", "contorno": "m", "origem": "m", "angulo": "graus",
                   "b": "cm", "h": "cm", "espessura": "cm", "espelho": "cm", "piso": "cm", "largura": "m",
                   "rebaixo": "m", "cota_base": "m", "altura": "m",
                   "cargas.valor": "tf/m (viga), tf/m² (laje)", "cargas.trecho": "m",
                   "permanente": "tf (FX, FY, FZ), tf·m (MX, MY)", "variavel": "tf (FX, FY, FZ), tf·m (MX, MY); tf/m² na cobertura",
                   "capacidade": "L", "diametro": "m", "peso": "tf"}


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


# M.2c4: vista da planta em SVG (sem Qt e sem tela; serve ao stdio e ao HTTP). y para cima como na planta.
CORES_VISTA = {"Pilar": "#555555", "Viga": "#2F6F9F", "Laje": "#E8E4D8", "Abertura": "#FFFFFF", "Bordo": "#999999",
               "Escada": "#B07A3A"}


def _svg_da_planta(figuras, volumetria, largura_px: int) -> tuple[str, list[float]]:
    from xml.sax.saxutils import escape
    pontos = [q for f in figuras for c in f.contornos for q in c] + [q for c in volumetria for q in c]
    if not pontos:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>', [0.0, 0.0, 0.0, 0.0]
    x0, x1 = min(q[0] for q in pontos), max(q[0] for q in pontos)
    y0, y1 = min(q[1] for q in pontos), max(q[1] for q in pontos)
    margem = 0.05 * max(x1 - x0, y1 - y0, 1.0)
    x0, y0, x1, y1 = x0 - margem, y0 - margem, x1 + margem, y1 + margem
    escala = largura_px / (x1 - x0)
    altura_px = max(1, round((y1 - y0) * escala))

    def caminho(c):
        return "M" + " L".join(f"{(x - x0) * escala:.1f},{(y1 - y) * escala:.1f}" for x, y in c) + " Z"
    corpo = []
    ordem = {"Laje": 0, "Abertura": 1, "Escada": 2, "Bordo": 3, "Viga": 4, "Pilar": 5}
    for f in sorted(figuras, key=lambda f: (f.camada == "ativo", ordem.get(f.tipo, 9))):
        cor = CORES_VISTA.get(f.tipo, "#777777") if f.camada == "ativo" else "#DDDDDD"
        d = " ".join(caminho(c) for c in (*f.contornos, *f.furos))
        corpo.append(f'<path d="{d}" fill="{cor}" fill-rule="evenodd" stroke="#222222" stroke-width="0.8">'
                     f'<title>{escape(f.tipo)} {escape(f.nome)}</title></path>')
        if f.camada == "ativo" and f.titulo:
            px, py = f.posicao_rotulo
            corpo.append(f'<text x="{(px - x0) * escala:.1f}" y="{(y1 - py) * escala:.1f}" font-size="11" '
                         f'text-anchor="middle" fill="#000000">{escape(f.titulo)}</text>')
    for c in volumetria:
        corpo.append(f'<path d="{caminho(c)}" fill="none" stroke="#7A4FA0" stroke-dasharray="4 2"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura_px}" height="{altura_px}" '
           f'viewBox="0 0 {largura_px} {altura_px}"><rect width="100%" height="100%" fill="#FFFFFF"/>'
           + "".join(corpo) + "</svg>")
    return svg, [x0, y0, x1, y1]


@registrar("capturar_vista", LEITURA,
           "Desenho da planta em SVG (pilares, vigas, lajes, aberturas, volumetria tracejada; o que é de outras plantas "
           "em cinza), com a caixa em m e a escala em px/m. y para cima na planta, para baixo no SVG.",
           {"caixa": "m", "escala": "px/m"})
def capturar_vista(projeto, pavimento_id: str, edificio_id: str = "", largura_px: int = 1200) -> dict:
    from estructo.geometria import volumetria as gv
    from estructo.modelo.comandos import ComandoRecusado
    from estructo.planta import figuras_da_planta
    e = edificio_do_projeto(projeto, edificio_id)
    pav = next((p for p in e.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado(f"planta {pavimento_id} não existe")
    if not 200 <= int(largura_px) <= 4000:
        raise ComandoRecusado("largura_px deve ficar entre 200 e 4000")
    volumetria = [c for obj in pav.volumetria for c in gv.projecao_planta(obj)]
    svg, caixa = _svg_da_planta(figuras_da_planta(e, pav.id), volumetria, int(largura_px))
    escala = int(largura_px) / (caixa[2] - caixa[0]) if caixa[2] > caixa[0] else 0.0
    return {"pavimento_id": pav.id, "nome": pav.nome, "caixa": caixa, "escala": escala, "svg": svg}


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


# --- M.2c1: criar pilar, viga, laje e eixo (o mesmo `criar` do lançamento na planta) -------------------------------
def _pavimento(edificio, pavimento_id: str):
    from estructo.modelo.comandos import ComandoRecusado
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado(f"planta {pavimento_id} não existe")
    return pav


def _positivo(nome: str, valor: float) -> float:
    from estructo.modelo.comandos import ComandoRecusado
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor) or valor <= 0:
        raise ComandoRecusado(f"{nome} deve ser positivo.")
    return float(valor)


def _pontos(nome: str, pontos, minimo: int) -> list[tuple[float, float]]:
    from estructo.modelo.comandos import ComandoRecusado
    try:
        saida = [(float(x), float(y)) for x, y in pontos]
    except (TypeError, ValueError) as erro:
        raise ComandoRecusado(f"{nome}: lista de pontos [x, y] em m") from erro
    if len(saida) < minimo or not all(math.isfinite(c) for q in saida for c in q):
        raise ComandoRecusado(f"{nome}: pelo menos {minimo} pontos [x, y] em m")
    if any(math.dist(a, b) <= 1e-6 for a, b in zip(saida, saida[1:])):
        raise ComandoRecusado(f"{nome}: dois pontos seguidos iguais")
    return saida


def _opcao(nome: str, valor: str, opcoes: tuple[str, ...]) -> str:
    from estructo.modelo.comandos import ComandoRecusado
    if valor not in opcoes:
        raise ComandoRecusado(f"{nome} deve ser um de {list(opcoes)}")
    return valor


def _titulo(tipo: str, usados: list[str], nome: str) -> str:
    """Nome dado pela IA (se livre) ou o próximo do padrão de títulos (P1, V1, L1…)."""
    from estructo.modelo.comandos import ComandoRecusado
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    if nome:
        if nome in usados:
            raise ComandoRecusado(f"já existe {tipo.lower()} com o nome {nome}")
        return nome
    return proximo_titulo(padrao_do_tipo(list(_PADROES_TITULO.get()), tipo), usados)


@registrar("criar_pilar", MODELAGEM,
           "Novo pilar em (x, y), seção b × h em todos os lances entre nasce e morre. Cada lance fica na planta a que "
           "chega (D-590, como o TQS): o pilar nasce no nível de `nasce` e chega ao de `morre`. Sem plantas: da mais "
           "baixa à mais alta, como no painel. Forma: Retangular, Em L, Em U, Em T ou Circular (diâmetro = b); nas "
           "formas com abas, `abas` = [[comprimento, espessura], ...] em cm (L e T: 2 abas; U: 3), senão as do painel "
           "(espessura 20 cm).",
           {"x": "m", "y": "m", "b": "cm", "h": "cm", "angulo": "graus", "abas": "cm"})
def criar_pilar(edificio, x: float, y: float, b: float = 20.0, h: float = 40.0, angulo: float = 0.0,
                nasce_pavimento_id: str = "", morre_pavimento_id: str = "", insercao: str = "Centro",
                nome: str = "", forma: str = "Retangular", abas: list[list[float]] | None = None):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    from estructo.modelo.pre_moldado import e_misto
    plantas = sorted(edificio.pavimentos, key=lambda p: p.cota)
    if not plantas:
        raise cmd.ComandoRecusado("o edifício não tem plantas")
    forma = _opcao("forma", forma, el.FORMAS_DO_LANCAMENTO)
    nasce = _pavimento(edificio, nasce_pavimento_id).id if nasce_pavimento_id else plantas[0].id
    ordem = [p.id for p in plantas]
    morre = _pavimento(edificio, morre_pavimento_id).id if morre_pavimento_id else plantas[-1].id    # D-590
    if ordem.index(morre) < ordem.index(nasce):
        raise cmd.ComandoRecusado("o pilar morre abaixo de onde nasce")
    largura = _positivo("b", b) / 100.0
    altura = largura if forma == "Circular" else _positivo("h", h) / 100.0
    pilar = el.Pilar(nome=_titulo("Pilar", [p.nome for p in edificio.pilares], nome),
                     x=float(x), y=float(y), angulo=math.radians(float(angulo)),
                     insercao=_opcao("insercao", insercao, el.INSERCOES_PILAR),
                     nasce_pavimento_id=nasce, morre_pavimento_id=morre,
                     lances=[el.LancePilar("", largura, altura)], moldada_no_local=e_misto(edificio))
    if not el.plantas_do_pilar(edificio, pilar):          # D-590: nasce e morre na mesma planta sem repetição
        raise cmd.ComandoRecusado("o pilar precisa chegar a uma planta acima da que nasce")
    if forma != "Retangular" or abas:                    # M.2e: as formas do lançamento (20/11/2026)
        if abas and forma not in el.FORMAS_COM_ABAS:
            raise cmd.ComandoRecusado(f"abas: só nas formas {', '.join(el.FORMAS_COM_ABAS)}")
        el.sincronizar_lances(edificio, pilar)
        el.definir_forma(pilar, forma)
        if abas:
            em_m = [[float(c) / 100.0, float(e) / 100.0] for c, e in _pares("abas", abas)]
            problemas = el.problemas_abas(forma, em_m)
            if problemas:
                raise cmd.ComandoRecusado("abas: " + "; ".join(problemas))
            for lc in pilar.lances:
                el.definir_abas(pilar, lc, em_m)
    return cmd.criar(edificio, pilar)          # `criar` faz um lance por planta com a seção do primeiro


def _pares(nome: str, valores) -> list[tuple[float, float]]:
    from estructo.modelo.comandos import ComandoRecusado
    try:
        pares = [(float(a), float(b)) for a, b in valores]
    except (TypeError, ValueError) as erro:
        raise ComandoRecusado(f"{nome}: lista de pares [comprimento, espessura]") from erro
    return pares


@registrar("criar_viga", MODELAGEM, "Nova viga na planta pelos pontos do eixo (polilinha), seção b × h. Com "
           "`ligar_pontas`, cada ponta perto de outra viga quase perpendicular vai para o eixo dela, como no lançamento "
           "da tela (D-43; ponta dentro de pilar fica onde está); sem, os pontos valem como dados.",
           {"pontos": "m", "b": "cm", "h": "cm", "dfs": "m"}, chave_pavimento="pavimento_id")
def criar_viga(edificio, pavimento_id: str, pontos: list[list[float]], b: float = 14.0, h: float = 40.0,
               dfs: float = 0.0, alinhamento: str = "Eixo", nome: str = "", ligar_pontas: bool = False):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    from estructo.modelo.pre_moldado import e_misto
    pav = _pavimento(edificio, pavimento_id)
    eixo = _pontos("pontos", pontos, 2)
    if ligar_pontas and pav.vigas:
        eixo = _ligar_pontas(edificio, pav, eixo)
    viga = el.Viga(nome=_titulo("Viga", [v.nome for v in pav.vigas], nome),
                   alinhamento=_opcao("alinhamento", alinhamento, el.ALINHAMENTOS_VIGA),
                   b=_positivo("b", b) / 100.0, h=_positivo("h", h) / 100.0, dfs=float(dfs),
                   pontos=eixo, moldada_no_local=e_misto(edificio))
    return cmd.criar(edificio, viga, pav.id)


def _ligar_pontas(edificio, pav, eixo: list) -> list:
    """M.2f: as duas pontas pela `ligacao_vigas.ligar_ponta` do lançamento (a de início pela polilinha invertida);
    ponta dentro de pilar ativo da planta fica (a captura no pilar vale, como na tela)."""
    from estructo import planta as pl
    from estructo.geometria import poligonos as pg
    from estructo.geometria.ligacao_vigas import ligar_ponta
    pilares = [c for f in pl.figuras_da_planta(edificio, pav.id) if f.tipo == "Pilar" and f.camada == "ativo"
               for c in f.contornos]
    vigas = [(v.pontos, v.b) for v in pav.vigas]

    def no_pilar(p) -> bool:
        return any(pg.ponto_no_poligono(tuple(p), c) != pg.FORA for c in pilares)

    if not no_pilar(eixo[-1]):
        eixo, _k = ligar_ponta(eixo, vigas)
    if not no_pilar(eixo[0]):
        invertido, _k = ligar_ponta(list(reversed(eixo)), vigas)
        eixo = list(reversed(invertido))
    return [tuple(p) for p in eixo]


@registrar("criar_laje", MODELAGEM,
           "Nova laje maciça na planta pelo contorno (polígono); as vigas sobre os lados viram o contorno de apoio. "
           "Recusa contorno que entra em outra laje.",
           {"contorno": "m", "espessura": "cm", "rebaixo": "m"}, chave_pavimento="pavimento_id")
def criar_laje(edificio, pavimento_id: str, contorno: list[list[float]], espessura: float = 10.0,
               rebaixo: float = 0.0, nome: str = ""):
    from estructo import planta as pl
    from estructo.geometria import poligonos as pg
    from estructo.geometria.encontros import area_em_comum
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    pav = _pavimento(edificio, pavimento_id)
    poligono = _pontos("contorno", contorno, 3)
    if math.dist(poligono[0], poligono[-1]) <= 1e-6:
        poligono = poligono[:-1]                  # o polígono fechado repete o primeiro ponto
    if len(poligono) < 3 or abs(pg.area(poligono)) <= 1e-6:
        raise cmd.ComandoRecusado("contorno: polígono sem área")
    sobre = next((lj for lj in pav.lajes if area_em_comum(poligono, lj.contorno) > 1e-4), None)
    if sobre is not None:                         # J.3: o mesmo crivo do lançamento pelo vazio
        raise cmd.ComandoRecusado(f"o contorno entra na laje {sobre.nome}")
    figuras = pl.figuras_da_planta(edificio, pav.id)
    laje = el.Laje(nome=_titulo("Laje", [lj.nome for lj in pav.lajes], nome), contorno=poligono,
                   espessura=_positivo("espessura", espessura) / 100.0, rebaixo=float(rebaixo),
                   vigas_contorno=pl.vigas_do_painel(figuras, poligono))
    return cmd.criar(edificio, laje, pav.id)


# --- M.2g: abertura e laje (o mesmo critério do lançamento na planta) -------------------------------------------
@registrar("criar_abertura", MODELAGEM,
           "Nova abertura (shaft ou furo em laje) pelo contorno; a laje hospedeira é a que contém a abertura inteira, "
           "sem encostar na borda (o mesmo critério da tela). O shaft tira enchimentos e ganha faixa maciça; o furo em "
           "laje não interfere na distribuição.", {"contorno": "m"}, chave_pavimento="pavimento_id")
def criar_abertura(edificio, pavimento_id: str, contorno: list[list[float]], tipo: str = "Shaft", nome: str = ""):
    from estructo.geometria import poligonos as pg
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    pav = _pavimento(edificio, pavimento_id)
    _opcao("tipo", tipo, el.TIPOS_ABERTURA)
    poligono = _pontos("contorno", contorno, 3)
    if math.dist(poligono[0], poligono[-1]) <= 1e-6:
        poligono = poligono[:-1]
    if len(poligono) < 3 or abs(pg.area_assinada(poligono)) <= 1e-9:
        raise cmd.ComandoRecusado("contorno: polígono sem área")
    laje = next((lj for lj in pav.lajes if pg.contido_estritamente(poligono, lj.contorno)), None)
    if laje is None:      # o mesmo recado de `JanelaPrincipal._lancar_abertura`
        raise cmd.ComandoRecusado("a abertura precisa ficar inteira dentro de uma laje, sem encostar na borda")
    abertura = el.Abertura(nome=_titulo("Abertura", [a.nome for a in pav.aberturas], nome), laje_id=laje.id,
                           contorno=poligono, tipo=tipo)
    return cmd.criar(edificio, abertura, pav.id)


@registrar("alterar_laje", MODELAGEM, "Muda a espessura (cm) e o rebaixo (m, positivo para baixo do nível da planta) "
           "de uma laje; o que não for dado fica como está.", {"espessura": "cm", "rebaixo": "m"})
def alterar_laje(edificio, id: str, espessura: float | None = None, rebaixo: float | None = None):  # noqa: A002
    from estructo.modelo import comandos as cmd
    tipo, _pav_id, _i, _obj = cmd.localizar(edificio, id)
    if tipo != "Laje":
        raise cmd.ComandoRecusado(f"{id} não é uma laje")
    campos = {}
    if espessura is not None:
        campos["espessura"] = _positivo("espessura", espessura) / 100.0
    if rebaixo is not None:
        if isinstance(rebaixo, bool) or not math.isfinite(float(rebaixo)):
            raise cmd.ComandoRecusado("rebaixo: número em m")
        campos["rebaixo"] = float(rebaixo)
    if not campos:
        raise cmd.ComandoRecusado("nada a alterar: dê espessura e/ou rebaixo")
    return cmd.alterar(edificio, id, **campos)


@registrar("criar_rampa", MODELAGEM,
           "Nova rampa (laje inclinada de lados livres) na planta onde o topo chega: o primeiro lado do contorno é o pé e o "
           "topo é o lado mais longe dele. `nivel_inicio` e `nivel_fim`: {pavimento, desnivel, auxiliar}, como na escada; sem "
           "`nivel_inicio`, o pé vai à planta de baixo; sem `nivel_fim`, o topo fica na planta. As pontas correm até a viga "
           "ou o patamar do nível delas e os níveis ficam vinculados.",
           {"contorno": "m", "espessura": "cm"}, chave_pavimento="pavimento_id")
def criar_rampa(edificio, pavimento_id: str, contorno: list[list[float]], espessura: float = 12.0,
                nivel_inicio: dict | None = None, nivel_fim: dict | None = None, nome: str = ""):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import rampas_lancamento as rl
    from estructo.modelo.niveis import NivelVinculado
    pav = _pavimento(edificio, pavimento_id)
    poligono = _pontos("contorno", contorno, 4)
    if math.dist(poligono[0], poligono[-1]) <= 1e-6:
        poligono = poligono[:-1]
    inicio, fim = _nivel("nivel_inicio", nivel_inicio), _nivel("nivel_fim", nivel_fim) or NivelVinculado(pav.id)
    if fim.pavimento not in (None, pav.id):
        raise cmd.ComandoRecusado("nivel_fim: a rampa pertence à planta onde o topo chega; troque o pavimento_id")
    fim.pavimento = pav.id
    if inicio is not None and inicio.pavimento is None:
        inicio.pavimento = pav.id
    try:
        _pav, laje, _ligadas = rl.montar(edificio, inicio, fim, poligono, _positivo("espessura", espessura) / 100.0,
                                         _titulo("Laje", [x.nome for x in pav.lajes], nome))
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    return cmd.criar(edificio, laje, pav.id)


def _nivel(campo: str, dados):
    from estructo.modelo import comandos as cmd
    from estructo.modelo.niveis import NivelVinculado, nivel_do_dicionario
    nivel = nivel_do_dicionario(dados)
    if nivel is not None and not isinstance(nivel, NivelVinculado):
        raise cmd.ComandoRecusado(f"{campo}: esperado {{'pavimento': id ou null, 'desnivel': m, 'auxiliar': número ou null}}")
    return nivel


@registrar("alterar_rampa", MODELAGEM,
           "Muda a espessura (cm) e os níveis do pé e do topo de uma rampa. `desnivel_pe` e `desnivel_topo` são em relação à "
           "planta (m, positivo para baixo) e soltam o vínculo daquela ponta; `nivel_inicio` e `nivel_fim` vinculam. O que não "
           "for dado fica como está.", {"espessura": "cm", "desnivel_pe": "m", "desnivel_topo": "m"})
def alterar_rampa(edificio, id: str, espessura: float | None = None, desnivel_pe: float | None = None,  # noqa: A002
                  desnivel_topo: float | None = None, nivel_inicio: dict | None = None, nivel_fim: dict | None = None):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import rampas_lancamento as rl
    campos = {k: _nivel(k, v) for k, v in (("nivel_inicio", nivel_inicio), ("nivel_fim", nivel_fim)) if v is not None}
    if espessura is not None:
        campos["espessura"] = _positivo("espessura", espessura) / 100.0
    if not campos and desnivel_pe is None and desnivel_topo is None:
        raise cmd.ComandoRecusado("nada a alterar: dê a espessura, um desnível ou um nível")
    return rl.mudar(edificio, id, desnivel_pe, desnivel_topo, **campos)


@registrar("criar_furo_viga", MODELAGEM,
           "Novo furo horizontal que atravessa a viga na largura (passagem de tubulação), centrado a `posicao` m do "
           "primeiro ponto do eixo. Medidas em cm; `distancia` (o H) parte da referência: Topo (do topo da viga ao "
           "topo do furo), Base (do fundo ao fundo) ou Eixo (do meio da altura ao centro, positiva para cima). No "
           "circular, `largura` é o diâmetro.", {"posicao": "m", "largura": "cm", "altura": "cm", "distancia": "cm"})
def criar_furo_viga(edificio, viga_id: str, posicao: float, formato: str = "Retangular", largura: float = 20.0,
                    altura: float = 20.0, referencia: str = "Topo", distancia: float = 25.0, nome: str = ""):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    tipo, pav_id, _i, viga = cmd.localizar(edificio, viga_id)
    if tipo != "Viga":
        raise cmd.ComandoRecusado(f"{viga_id} não é uma viga")
    pav = _pavimento(edificio, pav_id)
    _opcao("formato", formato, el.FORMATOS_FURO)
    _opcao("referencia", referencia, el.REFERENCIAS_FURO)
    if isinstance(posicao, bool) or not isinstance(posicao, (int, float)) or not math.isfinite(posicao):
        raise cmd.ComandoRecusado("posicao: número em m")
    if isinstance(distancia, bool) or not isinstance(distancia, (int, float)) or not math.isfinite(distancia):
        raise cmd.ComandoRecusado("distancia: número em cm")
    furo = el.FuroViga(nome=_titulo("Furo", [f.nome for f in pav.furos_viga], nome) if nome else
                       _proximo_furo(pav), viga_id=viga.id, posicao=round(float(posicao), 4), formato=formato,
                       largura=_positivo("largura", largura) / 100.0, altura=_positivo("altura", altura) / 100.0,
                       referencia=referencia, distancia=float(distancia) / 100.0)
    erros = el.validar_furo_viga(furo, viga, "furo")    # o mesmo crivo da consistência, com o recado do furo
    if erros:
        raise cmd.ComandoRecusado("; ".join(p.mensagem for p in erros))
    return cmd.criar(edificio, furo, pav.id)


def _proximo_furo(pav) -> str:
    """F1, F2… como o lançamento na planta (`principal.edicao`)."""
    usados, n = {f.nome for f in pav.furos_viga}, 1
    while f"F{n}" in usados:
        n += 1
    return f"F{n}"


# --- M.2i: cargas (K.4a e D-461), em tf como a tela -------------------------------------------------------------
@registrar("aplicar_carga", MODELAGEM,
           "Acrescenta uma carga ao elemento: na laje, por área (tf/m², além do peso próprio); na viga, linear (tf/m), "
           "na viga inteira ou num `trecho` [início, fim] em m ao longo do eixo. Natureza Permanente ou Variável. As "
           "cargas que o elemento já tem ficam.", {"valor": "tf/m² (laje) ou tf/m (viga)", "trecho": "m"})
def aplicar_carga(edificio, id: str, valor: float, natureza: str = "Permanente", descricao: str = "",  # noqa: A002
                  trecho: list[float] | None = None):
    from estructo import unidades as un
    from estructo.modelo import ERRO
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    tipo, _pav_id, _i, obj = cmd.localizar(edificio, id)
    if tipo not in ("Laje", "Viga"):
        raise cmd.ComandoRecusado(f"{id} não é laje nem viga")
    _opcao("natureza", natureza, el.NATUREZAS_CARGA)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise cmd.ComandoRecusado("valor: número em tf/m² (laje) ou tf/m (viga)")
    if trecho is not None and tipo != "Viga":
        raise cmd.ComandoRecusado("trecho só vale na viga")
    if tipo == "Laje":
        interno = un.para_interna(float(valor), "pressao", "tf/m²")
    else:
        interno = un.para_interna(float(valor), "forca_por_comprimento", "tf/m")
    carga = el.CargaAplicada(natureza, interno, str(descricao))
    if trecho is not None:
        par = _pontos("trecho", [trecho], 1)[0] if len(trecho) == 2 else None
        if par is None:
            raise cmd.ComandoRecusado("trecho: [início, fim] em m")
        carga.trecho = par
    depois = [*obj.cargas, carga]
    copia = copy.copy(obj)
    copia.cargas = depois
    erros = [p.mensagem for p in el.problemas_das_cargas(copia, "cargas", obj.nome) if p.severidade == ERRO]
    if erros:                                       # o mesmo crivo da consistência, com o recado da carga
        raise cmd.ComandoRecusado("; ".join(erros))
    return cmd.alterar(edificio, id, cargas=depois)


@registrar("criar_carga_pontual", MODELAGEM,
           "Nova carga concentrada num ponto da planta (D-461): `permanente` e `variavel` com 5 componentes [FX, FY, "
           "FZ, MX, MY] em tf e tf·m, eixos globais, FZ positiva para baixo (D-462). Quem recebe (pilar, viga ou "
           "laje) sai da posição no processamento; ponto sobre abertura, furo ou fora da estrutura é recusado (D-466).",
           {"ponto": "m", "permanente": "tf (FX, FY, FZ), tf·m (MX, MY)", "variavel": "tf, tf·m"},
           chave_pavimento="pavimento_id")
def criar_carga_pontual(edificio, pavimento_id: str, ponto: list[float], permanente: list[float] | None = None,
                        variavel: list[float] | None = None, descricao: str = "", nome: str = ""):
    from estructo import unidades as un
    from estructo.cargas.posicao import onde_cai
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    pav = _pavimento(edificio, pavimento_id)
    xy = _pontos("ponto", [ponto], 1)[0]
    recebe, _i, motivo = onde_cai(edificio, pav, xy)
    if not recebe:
        raise cmd.ComandoRecusado(f"a carga pontual não pode ser lançada {motivo}")

    def componentes(campo, valores):
        if valores is None:
            return [0.0] * 5
        if not isinstance(valores, (list, tuple)) or len(valores) != 5 or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in valores):
            raise cmd.ComandoRecusado(f"{campo}: 5 números [FX, FY, FZ, MX, MY] em tf e tf·m")
        return [un.para_interna(float(v), "forca" if k < 3 else "momento", "tf" if k < 3 else "tf·m")
                for k, v in enumerate(valores)]

    g, q = componentes("permanente", permanente), componentes("variavel", variavel)
    usados, n = {c.nome for c in pav.cargas_pontuais}, 1
    while f"C{n}" in usados:                         # C1, C2… como o lançamento na planta
        n += 1
    carga = el.CargaPontual(_titulo("Carga", list(usados), nome) if nome else f"C{n}",
                            pontos=[(round(xy[0], 4), round(xy[1], 4))], permanente=g, variavel=q,
                            descricao=str(descricao))
    return cmd.criar(edificio, carga, pav.id)


@registrar("criar_cobertura", MODELAGEM,
           "Nova carga de cobertura (telhado, D-464) num retângulo alinhado aos eixos, por dois cantos opostos. A "
           "parcela permanente vem da `composicao` (NBR 6120:2019, Tabela 6: CER, CERGC, FIBOND, ALUACO, ALUALU, "
           "FIBCAN) ou é dada em `permanente` (tf/m²), não as duas; `variavel` é a sobrecarga (tf/m²). Quem recebe sai "
           "da posição no processamento.", {"canto1": "m", "canto2": "m", "permanente": "tf/m²", "variavel": "tf/m²"},
           chave_pavimento="pavimento_id")
def criar_cobertura(edificio, pavimento_id: str, canto1: list[float], canto2: list[float], composicao: str = "",
                    permanente: float | None = None, variavel: float = 0.0, descricao: str = "", nome: str = ""):
    from estructo import unidades as un
    from estructo.cargas.cobertura import TELHADOS_POR_CODIGO, origem_telhado
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    pav = _pavimento(edificio, pavimento_id)
    a, b = _pontos("canto1", [canto1], 1)[0], _pontos("canto2", [canto2], 1)[0]
    if math.isclose(a[0], b[0], abs_tol=1e-6) or math.isclose(a[1], b[1], abs_tol=1e-6):
        raise cmd.ComandoRecusado("retângulo sem área (os cantos têm de diferir em x e em y)")
    if composicao:
        _opcao("composicao", composicao, tuple(TELHADOS_POR_CODIGO))
        if permanente is not None:
            raise cmd.ComandoRecusado("dê a permanente ou a composição do telhado, não as duas")
        g = TELHADOS_POR_CODIGO[composicao].peso
    else:
        g = un.para_interna(_numero("permanente", 0.0 if permanente is None else permanente), "pressao", "tf/m²")
    q = un.para_interna(_numero("variavel", variavel), "pressao", "tf/m²")
    usados, n = {c.nome for c in pav.cargas_cobertura}, 1
    while f"CB{n}" in usados:                        # CB1, CB2… como o lançamento na planta
        n += 1
    cantos = [(round(x, 4), round(y, 4)) for x, y in (a, b)]
    carga = el.CargaCobertura(_titulo("Cobertura", list(usados), nome) if nome else f"CB{n}",
                              pontos=el.retangulo_cobertura(*cantos), composicao=composicao, permanente=g,
                              variavel=q, descricao=str(descricao) or (TELHADOS_POR_CODIGO[composicao].descricao
                                                                      if composicao else ""),
                              origem=origem_telhado(composicao) if composicao else None)
    return cmd.criar(edificio, carga, pav.id)


@registrar("criar_reservatorio", MODELAGEM,
           "Novo reservatório circular (caixa d'água, D-470) pelo centro. `modelo` do catálogo Fortlev (FTL100 a "
           "FTL15000; padrão FTL1000) ou vazio com `capacidade` (L) e `diametro` da base (m). A carga é o peso da "
           "água na `natureza` (padrão Permanente). O círculo inteiro tem de estar numa laje, fora de furo e abertura.",
           {"centro": "m", "capacidade": "L", "diametro": "m"}, chave_pavimento="pavimento_id")
def criar_reservatorio(edificio, pavimento_id: str, centro: list[float], modelo: str = "FTL1000",
                       capacidade: float | None = None, diametro: float | None = None, natureza: str = "Permanente",
                       descricao: str = "", nome: str = ""):
    from estructo.cargas.posicao import reservatorio_na_laje
    from estructo.cargas.reservatorios import POR_CODIGO
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    pav = _pavimento(edificio, pavimento_id)
    q = _pontos("centro", [centro], 1)[0]
    _opcao("natureza", natureza, el.NATUREZAS_CARGA)
    if modelo:
        _opcao("modelo", modelo, tuple(POR_CODIGO))
        r = POR_CODIGO[modelo]
        cap, dia, alt = float(r.capacidade), float(r.diametro_base), float(r.altura)
    else:
        if capacidade is None or diametro is None:
            raise cmd.ComandoRecusado("sem modelo, dê a capacidade (L) e o diâmetro da base (m)")
        cap, dia, alt = _positivo("capacidade", capacidade), _positivo("diametro", diametro), 0.0
    usados, n = {x.nome for x in pav.cargas_reservatorio}, 1 + len(pav.cargas_reservatorio)
    while f"RS{n}" in usados:                        # RS1, RS2… como a tela
        n += 1
    titulo = _titulo("Reservatório", list(usados), nome) if nome else f"RS{n}"
    centro_q = (round(q[0], 4), round(q[1], 4))
    _laje, motivo = reservatorio_na_laje(pav, centro_q, dia)
    if motivo:                                       # o mesmo recado da tela
        raise cmd.ComandoRecusado(f"Reservatório {titulo}: {motivo}")
    carga = el.CargaReservatorio(titulo, pontos=[centro_q], modelo=modelo, capacidade=cap, diametro=dia, altura=alt,
                                 natureza=natureza, descricao=str(descricao))
    return cmd.criar(edificio, carga, pav.id)


def _numero(nome: str, valor) -> float:
    from estructo.modelo.comandos import ComandoRecusado
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ComandoRecusado(f"{nome}: número")
    return float(valor)


# --- M.2k: sapata e bloco sob pilares (o domínio do lançamento na planta) ----------------------------------------
def _pilares_da_fundacao(edificio, pav, ids) -> list[str]:
    """Os pilares da fundação nova: existem, nascem na planta e não têm bloco, sapata nem tubulão (o crivo da tela). O pilar treliçado metálico
    vai pelo id dele ou pelo de um banzo."""
    from estructo.modelo.conjuntos_metalicos import banzos_por_pilar, pilares_da_fundacao
    from estructo.modelo.comandos import ComandoRecusado
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise ComandoRecusado("pilares: lista de ids")
    dono = {b: q for q, banzos in banzos_por_pilar(edificio).items() for b in banzos}
    ids = list(dict.fromkeys(dono.get(i, i) for i in ids))
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
    faltam = [i for i in ids if i not in por_id]
    if faltam:
        raise ComandoRecusado(f"pilar inexistente ({', '.join(faltam)})")
    fora = [por_id[i].nome for i in ids if por_id[i].nasce_pavimento_id != pav.id]
    if fora:
        raise ComandoRecusado(f"{', '.join(fora)} não nasce{'m' if len(fora) > 1 else ''} nesta planta")
    for lista, nome in ((pav.blocos, "bloco"), (getattr(pav, "sapatas", []), "sapata"), (getattr(pav, "tubuloes", []), "tubulão")):
        ocupados = {i for b in lista for i in b.pilares}
        com = [por_id[i].nome for i in ids if i in ocupados]
        if com:
            raise ComandoRecusado(f"{', '.join(com)} já {'têm' if len(com) > 1 else 'tem'} {nome}")
    return list(ids)


@registrar("criar_sapata", MODELAGEM,
           "Nova sapata sob o pilar (Isolada, Divisa) ou os pilares (Associada) que nascem na planta. Base pela `aba` "
           "(cm, além da seção em todos os lados; na de divisa, menos no lado da divisa) ou por `b` × `l` (cm, x e y "
           "locais), não os dois; alturas h1 (`altura`) e h0 (`altura_borda`) em cm. O pilar não pode ter outra "
           "fundação. `afastamento` (cm): da face do pilar à divisa, só na de divisa sob pilar metálico; vazio = o que a placa de base pede.",
           {"afastamento": "cm", "aba": "cm", "b": "cm", "l": "cm", "altura": "cm", "altura_borda": "cm", "folga": "cm"},
           chave_pavimento="pavimento_id")
def criar_sapata(edificio, pavimento_id: str, pilares: list[str], tipo: str = "Isolada", aba: float | None = None,
                 b: float | None = None, l: float | None = None, lado_divisa: str = "Esquerda",  # noqa: E741
                 altura: float = 60.0, altura_borda: float = 25.0, folga: float = 5.0, nome: str = "",
                 afastamento: float | None = None):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import sapatas as sp
    pav = _pavimento(edificio, pavimento_id)
    if aba is not None and (b is not None or l is not None):
        raise cmd.ComandoRecusado("dê a aba ou b × l, não os dois")
    if (b is None) != (l is None):
        raise cmd.ComandoRecusado("dê b e l juntos")
    ids = _pilares_da_fundacao(edificio, pav, pilares)
    dimensoes = None if b is None else (_positivo("b", b) / 100.0, _positivo("l", l) / 100.0)
    aba_m = None if dimensoes is not None else _positivo("aba", 40.0 if aba is None else aba) / 100.0
    titulo = _titulo("Sapata", [x.nome for x in getattr(pav, "sapatas", [])], nome)
    try:
        sapata = sp.sapata_sob_pilares(edificio, pav.id, ids, tipo, aba=aba_m, dimensoes=dimensoes,
                                       lado_divisa=lado_divisa, altura=_positivo("altura", altura) / 100.0,
                                       altura_borda=_positivo("altura_borda", altura_borda) / 100.0, nome=titulo,
                                       com_divisa=True if tipo == "Divisa" else None,
                                       afastamento=None if afastamento is None else float(afastamento) / 100.0)
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    sapata.folga = _positivo("folga", folga) / 100.0
    return cmd.criar(edificio, sapata, pav.id)


@registrar("criar_tubulao", MODELAGEM,
           "Novo tubulão sob o pilar (ou os pilares) que nascem na planta: diâmetros do fuste e da base (cm), comprimento do topo ao fundo (m), "
           "altura da base (cm; vazia = a menor com β ≥ 60°), rodapé (cm), topo abaixo da planta (cm), escavação Manual ou Mecânica. O pilar não "
           "pode ter outra fundação.",
           {"fuste": "cm", "base": "cm", "comprimento": "m", "altura_base": "cm", "rodape": "cm", "desnivel_topo": "cm"},
           chave_pavimento="pavimento_id")
def criar_tubulao(edificio, pavimento_id: str, pilares: list[str], fuste: float = 90.0, base: float = 180.0, comprimento: float = 6.0,
                  altura_base: float | None = None, rodape: float = 20.0, desnivel_topo: float = 0.0, escavacao: str = "Manual",
                  nome: str = ""):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import tubuloes as mt
    pav = _pavimento(edificio, pavimento_id)
    ids = _pilares_da_fundacao(edificio, pav, pilares)
    _opcao("escavacao", escavacao, mt.ESCAVACOES)
    titulo = _titulo("Tubulao", [x.nome for x in getattr(pav, "tubuloes", [])], nome)
    try:
        tubulao = mt.tubulao_sob_pilares(
            edificio, pav.id, ids, nome=titulo, fuste=_positivo("fuste", fuste) / 100.0, base=_positivo("base", base) / 100.0,
            comprimento=_positivo("comprimento", comprimento), rodape=_positivo("rodape", rodape) / 100.0, desnivel_topo=desnivel_topo / 100.0,
            altura_base=None if altura_base is None else _positivo("altura_base", altura_base) / 100.0, escavacao=escavacao)
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    return cmd.criar(edificio, tubulao, pav.id)


@registrar("criar_bloco", MODELAGEM,
           "Novo bloco sobre estacas sob o pilar ou os pilares que nascem na planta: `estacas` (n) e `arranjo` do "
           "catálogo (vazio = o primeiro do n), ou `arranjo` Livre com as `posicoes` [[x, y]] dos eixos (m, em relação "
           "ao centro dos pilares; 3 ou mais) e o `contorno` (poligonal ou retangular); `diametro` da estaca (cm); "
           "espaçamento (× D), folga (cm) e altura "
           "(cm) vazios = os dos critérios do projeto e a altura automática (D-211, D-247). O pilar não pode ter "
           "outra fundação.", {"diametro": "cm", "espacamento": "× D", "folga": "cm", "altura": "cm", "posicoes": "m"},
           chave_pavimento="pavimento_id")
def criar_bloco(edificio, pavimento_id: str, pilares: list[str], estacas: int = 2, arranjo: str = "",
                diametro: float = 40.0, espacamento: float | None = None, folga: float | None = None,
                altura: float | None = None, nome: str = "", posicoes: list[list[float]] | None = None,
                contorno: str = "poligonal"):
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo import comandos as cmd
    from estructo.modelo.blocos import bloco_sob_pilares
    pav = _pavimento(edificio, pavimento_id)
    if arranjo == ar.NOME_LIVRE:                   # M.2m (Q.9j): as posições dos eixos, em m, locais
        _opcao("contorno", contorno, tuple(c for c, _t in ar.FORMAS_CONTORNO))
        if not isinstance(posicoes, list):
            raise cmd.ComandoRecusado("bloco livre: dê as posicoes [[x, y], ...] dos eixos das estacas (m)")
        escolhido = ar.livre(_pontos("posicoes", posicoes, 1) if posicoes else [], contorno)
    else:
        if posicoes is not None:
            raise cmd.ComandoRecusado("posicoes só no arranjo Livre")
        if isinstance(estacas, bool) or estacas not in ar.CATALOGO:
            raise cmd.ComandoRecusado(f"estacas: um de {sorted(ar.CATALOGO)} (ou arranjo Livre com as posicoes)")
        opcoes = ar.CATALOGO[estacas]
        escolhido = next((a for a in opcoes if a.nome == arranjo), None) if arranjo else opcoes[0]
        if escolhido is None:
            raise cmd.ComandoRecusado(f"arranjo de {estacas} estacas: um de {[a.nome for a in opcoes]} ou Livre")
    ids = _pilares_da_fundacao(edificio, pav, pilares)
    projeto = _PROJETO.get()
    crit = parametros(projeto.criterios, edificio.norma, edificio=edificio.id) if projeto is not None else None
    titulo = _titulo("Bloco", [x.nome for x in pav.blocos], nome)
    try:
        bloco = bloco_sob_pilares(edificio, pav.id, ids, escolhido, _positivo("diametro", diametro) / 100.0,
                                  nome=titulo, altura=None if altura is None else _positivo("altura", altura) / 100.0,
                                  fator=None if espacamento is None else _positivo("espacamento", espacamento),
                                  folga=None if folga is None else _positivo("folga", folga) / 100.0, criterios=crit)
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    return cmd.criar(edificio, bloco, pav.id)


@registrar("criar_sapata_corrida", MODELAGEM,
           "Sapata corrida sob parede pelo eixo (sapatas especiais, fatia 3): três pontos em esquadro fazem uma corrida "
           "em L; senão, uma por trecho reto. Parede (cm) e carga linear característica no topo da sapata (tf/m) ou "
           "`das_paredes` (a carga das paredes lançadas nas lajes da planta de cima); largura B dada (cm) ou a mínima "
           "pela pressão (σadm em tf/m², Df em m, de 5 em 5 cm); altura em cm.",
           {"pontos": "m", "largura_parede": "cm", "carga_linear": "tf/m", "tensao_admissivel": "tf/m²",
            "profundidade": "m", "altura": "cm", "largura": "cm"}, chave_pavimento="pavimento_id")
def criar_sapata_corrida(edificio, pavimento_id: str, pontos: list[list[float]], largura_parede: float = 20.0,
                         carga_linear: float | None = None, das_paredes: bool = False,
                         tensao_admissivel: float = 20.0, profundidade: float = 1.0, altura: float = 40.0,
                         largura: float | None = None):
    from estructo import unidades as un
    from estructo.modelo import comandos as cmd
    from estructo.modelo import sapatas as sp
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    pav = _pavimento(edificio, pavimento_id)
    eixo = _pontos("pontos", pontos, 2)
    if not das_paredes and carga_linear is None:
        raise cmd.ComandoRecusado("dê a carga_linear (tf/m) ou das_paredes = true")
    valores = {"das_paredes": bool(das_paredes), "largura_parede": _positivo("largura_parede", largura_parede) / 100,
               "carga_linear": un.para_interna(_positivo("carga_linear", carga_linear), "forca_por_comprimento",
                                               "tf/m") if carga_linear is not None else 0.0,
               "tensao_admissivel": un.para_interna(_positivo("tensao_admissivel", tensao_admissivel), "pressao",
                                                    "tf/m²"),
               "profundidade": _positivo("profundidade", profundidade), "altura": _positivo("altura", altura) / 100,
               "largura_calculada": largura is None,
               "largura": _positivo("largura", largura) / 100 if largura is not None else 0.0}
    padrao = padrao_do_tipo(list(_PADROES_TITULO.get()), "Sapata")
    existentes, nomes = [x.nome for x in getattr(pav, "sapatas", [])], []
    for _ in range(len(eixo) - 1):
        nomes.append(proximo_titulo(padrao, existentes + nomes))
    try:
        corridas = sp.montar_corridas(valores, eixo, nomes, edificio, pav.id)
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    difs = [cmd.criar(edificio, c, pav.id) for c in corridas]
    return difs[0] if len(difs) == 1 else _juntar(edificio, difs, f"Sapata corrida {', '.join(nomes[:len(difs)])}")


def _juntar(edificio, difs, descricao: str):
    """Uma diferença só (um desfazer) com os criados de várias."""
    from estructo.modelo.comandos import Diferenca
    return Diferenca(descricao, edificio.id, criados=tuple(e for d in difs for e in d.criados))


@registrar("criar_viga_alavanca", MODELAGEM,
           "Viga alavanca (de equilíbrio) da sapata de divisa ao equilíbrio: outra sapata da planta ou um pilar que "
           "nasce nela. Seção b × h em cm.", {"b": "cm", "h": "cm"}, chave_pavimento="pavimento_id")
def criar_viga_alavanca(edificio, pavimento_id: str, sapata_divisa: str, equilibrio: str, b: float = 25.0,
                        h: float = 60.0, nome: str = ""):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import sapatas as sp
    pav = _pavimento(edificio, pavimento_id)
    titulo = _titulo("VigaAlavanca", [x.nome for x in pav.vigas_alavanca], nome)
    try:
        va = sp.viga_alavanca_entre(edificio, pav, sapata_divisa, equilibrio, _positivo("b", b) / 100,
                                    _positivo("h", h) / 100, titulo)
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    return cmd.criar(edificio, va, pav.id)


@registrar("criar_cortina", MODELAGEM,
           "Nova cortina de estacas pelo eixo das estacas (P.6h1): tipologia Espaçada, Justaposta ou Secante; lado do "
           "solo contido (Esquerdo/Direito do sentido); diâmetro (cm), espaçamento máximo eixo a eixo (m) e altura de "
           "escavação H (m); viga de coroamento b × h (cm). Recusa pelas regras de espaçamento do MuroCalc.",
           {"pontos": "m", "diametro": "cm", "espacamento": "m", "altura_escavacao": "m", "largura_viga": "cm",
            "altura_viga": "cm"}, chave_pavimento="pavimento_id")
def criar_cortina(edificio, pavimento_id: str, pontos: list[list[float]], tipologia: str = "Espaçada",
                  lado_contido: str = "Esquerdo", tipo_estaca: str = "Hélice contínua", diametro: float = 60.0,
                  espacamento: float = 1.0, altura_escavacao: float = 3.0, largura_viga: float = 80.0,
                  altura_viga: float | None = None, nome: str = ""):
    from estructo.modelo import ERRO
    from estructo.modelo import comandos as cmd
    from estructo.modelo import cortinas as ct
    pav = _pavimento(edificio, pavimento_id)
    _opcao("tipologia", tipologia, ct.TIPOLOGIAS_CORTINA)
    _opcao("lado_contido", lado_contido, ct.LADOS_CONTIDO)
    _opcao("tipo_estaca", tipo_estaca, ct.TIPOS_ESTACA_CORTINA)
    cortina = ct.CortinaEstacas(nome=_titulo("CortinaEstacas", [x.nome for x in pav.cortinas], nome),
                                pontos=_pontos("pontos", pontos, 2), lado_contido=lado_contido, tipologia=tipologia,
                                tipo_estaca=tipo_estaca, diametro=_positivo("diametro", diametro) / 100,
                                espacamento=_positivo("espacamento", espacamento),
                                altura_escavacao=_positivo("altura_escavacao", altura_escavacao),
                                largura_viga=_positivo("largura_viga", largura_viga) / 100)
    if altura_viga is not None:
        cortina.altura_viga = _positivo("altura_viga", altura_viga) / 100
    erros = [p.mensagem for p in ct.validar_cortina(cortina, "cortina") if p.severidade == ERRO]
    if erros:
        raise cmd.ComandoRecusado("; ".join(erros))
    return cmd.criar(edificio, cortina, pav.id)


# --- M.2l: muro de arrimo e escada (o mesmo lançamento da planta) ------------------------------------------------
@registrar("criar_muro", MODELAGEM,
           "Novo muro de arrimo lançado como uma viga (D-158) pela linha de referência: a face livre no L-INT, a "
           "divisa no L-EXT; aterro do `lado_aterro` (Esquerdo/Direito do sentido da linha). Seção: altura H e "
           "largura da base B (m), ponta a (m; vazio = 0,30 no L-INT e B − t_base no L-EXT), espessuras do fuste e "
           "altura da base (cm). As armaduras saem do processamento (D-270).",
           {"pontos": "m", "altura": "m", "largura_base": "m", "ponta": "m", "espessura_topo": "cm",
            "espessura_base": "cm", "altura_base": "cm"}, chave_pavimento="pavimento_id")
def criar_muro(edificio, pavimento_id: str, pontos: list[list[float]], tipologia: str = "L-INT",
               lado_aterro: str = "Esquerdo", altura: float = 3.0, largura_base: float = 2.0,
               ponta: float | None = None, espessura_topo: float = 20.0, espessura_base: float = 20.0,
               altura_base: float = 30.0, nome: str = ""):
    from estructo.modelo import ERRO
    from estructo.modelo import comandos as cmd
    from estructo.modelo import muros as mu
    pav = _pavimento(edificio, pavimento_id)
    _opcao("tipologia", tipologia, mu.TIPOLOGIAS_MURO)
    _opcao("lado_aterro", lado_aterro, mu.LADOS_ATERRO)
    linha = _pontos("pontos", pontos, 2)
    tb = _positivo("espessura_base", espessura_base) / 100.0
    B = _positivo("largura_base", largura_base)
    a = (B - tb if tipologia == "L-EXT" else 0.30) if ponta is None else _numero("ponta", ponta)
    muro = mu.Muro(nome=_titulo("Muro", [x.nome for x in pav.muros], nome), pontos=linha, lado_aterro=lado_aterro,
                   tipologia=tipologia, altura=_positivo("altura", altura),
                   espessura_topo=_positivo("espessura_topo", espessura_topo) / 100.0, espessura_base=tb,
                   altura_base=_positivo("altura_base", altura_base) / 100.0, largura_base=B, ponta=a)
    erros = [p.mensagem for p in mu.validar_muro(muro, "muro") if p.severidade == ERRO]
    if erros:                                         # as regras da seção do MuroCalc, com o recado do muro
        raise cmd.ComandoRecusado("; ".join(erros))
    return cmd.criar(edificio, muro, pav.id)


@registrar("criar_escada", MODELAGEM,
           "Nova escada pelo pé e pelo topo da linha de subida (K.9b3): o topo fica no nível da planta e o pé na de "
           "baixo; espelho perto de 17,5 cm fechando o desnível e os pisos cabendo na linha. Em L, em U e helicoidal "
           "(K.9d4) pedem também `direcao`, um ponto para onde a escada parte do pé; o giro sai do lado da chegada. "
           "Ajustes finos pela tela.",
           {"pe": "m", "topo": "m", "direcao": "m", "largura": "m"}, chave_pavimento="pavimento_id")
def criar_escada(edificio, pavimento_id: str, pe: list[float], topo: list[float], nome: str = "", tipo: str = "Lisa",
                 direcao: list[float] | None = None, largura: float = 1.20):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    from estructo.modelo import escadas as esc
    pav = _pavimento(edificio, pavimento_id)
    a, b = _pontos("pe", [pe], 1)[0], _pontos("topo", [topo], 1)[0]
    _opcao("tipo", tipo, el.TIPOS_ESCADA)
    largura = _positivo("largura", largura)
    if tipo in el.TIPOS_ESCADA_GIRO and direcao is None:
        raise cmd.ComandoRecusado(f"escada {esc.eg.rotulo(tipo)}: informe `direcao`, um ponto para onde ela parte do pé")
    try:
        campos = esc.parametros_por_dois_pontos(edificio, pav.id, a, b)
        if tipo in el.TIPOS_ESCADA_GIRO:
            d = _pontos("direcao", [direcao], 1)[0]
            campos |= {"pontos": [a, d], **esc.eg.campos_pelos_cliques(tipo, campos["desnivel_inicio"], a, b, d, largura,
                                                                       esc.limites_de_conforto())}
    except ValueError as erro:
        raise cmd.ComandoRecusado(str(erro)) from erro
    escada = el.Escada(nome=_titulo("Escada", [x.nome for x in pav.escadas], nome), tipo=tipo, **{"largura": largura, **campos})
    return cmd.criar(edificio, escada, pav.id)


@registrar("criar_eixo", MODELAGEM, "Novo eixo de locação entre dois pontos (todas as plantas); nome automático "
           "(1, 2…, A, B…) se vazio.", {"inicio": "m", "fim": "m"})
def criar_eixo(edificio, inicio: list[float], fim: list[float], nome: str = ""):
    from estructo.geometria.malha_eixos import proximo_nome
    from estructo.modelo import comandos as cmd
    from estructo.modelo import elementos as el
    a, b = _pontos("inicio e fim", [inicio, fim], 2)
    usados = {x.nome for x in edificio.eixos}
    if nome and nome in usados:
        raise cmd.ComandoRecusado(f"já existe eixo com o nome {nome}")
    if not nome:
        nome = proximo_nome(edificio.eixos[-1].nome) if edificio.eixos else "1"
        while nome in usados:
            nome = proximo_nome(nome)
    eixo = el.Eixo(nome, pontos=[a, b])
    eixo.orientacao = el.orientacao_do_eixo(eixo)
    return cmd.criar(edificio, eixo)


# --- G.18 e G.16 (05/12/2026): títulos de fôrma replicados em todas as plantas -------------------------------------
@registrar("criar_titulo_em_todos", MODELAGEM, "Título (ou texto) posto em todas as plantas do edifício, na mesma "
           "posição; campos {PAVIMENTO}, {pavimento}, {nivel} e {escala} saem com os dados de cada planta. Apagar "
           "numa planta (apagar) não mexe nas outras.", {"ponto": "m"}, chave_pavimento="pavimento_id")
def criar_titulo_em_todos(edificio, pavimento_id: str, texto: str, ponto: list[float], tipo: str = "Título",
                          altura_texto: float = 8.0):
    from estructo.modelo import elementos as el
    from estructo.modelo import titulos_planta as tp
    d = el.DesenhoPlanta(tipo, "Título" if tipo == "Título" else "Texto", pontos=[_ponto("ponto", ponto)],
                         texto=texto, altura_texto=altura_texto)
    return tp.criar_em_todos(edificio, pavimento_id, d)


@registrar("criar_titulo_automatico", MODELAGEM, "G.16: título de fôrma padrão no canto superior esquerdo de todas "
           "as plantas, na escala 1:`denominador`.", chave_pavimento="pavimento_id")
def criar_titulo_automatico(edificio, pavimento_id: str, denominador: float = 50.0):
    from estructo.modelo import titulos_planta as tp
    return tp.criar_automatico(edificio, pavimento_id, denominador)


@registrar("apagar_titulo_em_todos", MODELAGEM, "Apaga o título replicado (grupo) em todas as plantas.")
def apagar_titulo_em_todos(edificio, grupo_id: str):
    from estructo.modelo import titulos_planta as tp
    return tp.apagar_em_todos(edificio, grupo_id)


@registrar("desvincular_titulo", MODELAGEM, "A instância do título replicado nesta planta deixa de seguir o grupo "
           "(ou volta a seguir, com `vincular`).")
def desvincular_titulo(edificio, id: str, vincular: bool = False):   # noqa: A002
    from estructo.modelo import titulos_planta as tp
    return tp.revincular(edificio, id) if vincular else tp.desvincular(edificio, id)


@registrar("cotar_automaticamente", MODELAGEM, "G.17: cotagem automática das plantas de fôrmas (faces dos pilares, "
           "eixos, acumulada, total, aberturas) na escala 1:`denominador`; mantém as cotas editadas e não devolve as "
           "apagadas. Sem `pavimento_ids`, todas as plantas.")
def cotar_automaticamente(edificio, pavimento_ids: list[str] | None = None, denominador: float = 50.0):
    from estructo.desenho import cotagem_automatica as ca
    from estructo.modelo.comandos import ComandoRecusado
    if not denominador > 0:
        raise ComandoRecusado("denominador da escala deve ser positivo")
    ids = list(pavimento_ids) if pavimento_ids else [p.id for p in edificio.pavimentos]
    return ca.cotar(edificio, ids, float(denominador) / 1000.0)


# --- M.2c2: espelhar, matriz, dividir e unir vigas, volumetria e paramétricos ---------------------------------------
def _ponto(nome: str, valor) -> tuple[float, float]:
    return _pontos(nome, [valor], 1)[0]


MAXIMO_DE_COPIAS = 999      # o mesmo teto da janela Converter (estructo_ui/janelas/converter.py): sem ele uma chamada
                            # da IA trava a tela (a cópia renomeia uma a uma)


def _quantidade(nome: str, valor: int, minimo: int) -> int:
    from estructo.modelo.comandos import ComandoRecusado
    if isinstance(valor, bool) or not minimo <= int(valor) <= MAXIMO_DE_COPIAS:
        raise ComandoRecusado(f"{nome} deve ficar entre {minimo} e {MAXIMO_DE_COPIAS}")
    return int(valor)


def _nomear_como_a_tela(obj, usados: list[str]) -> str:
    """Títulos das cópias como na tela (Converter elementos): P, V e L pelo próximo título livre; eixo 1 → 2, B → C;
    o resto com apóstrofo."""
    from estructo.geometria.malha_eixos import proximo_nome
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    tipo = type(obj).__name__
    if tipo in ("Pilar", "Viga", "Laje"):
        return proximo_titulo(padrao_do_tipo(list(_PADROES_TITULO.get()), tipo), usados)
    nome = obj.nome
    while nome in usados:
        nome = proximo_nome(nome) if tipo == "Eixo" else nome + "'"
    return nome


@registrar("espelhar", MODELAGEM, "Espelha os elementos pela reta de a a b: cópias espelhadas (nomes novos) ou, com "
           "apagar_originais, os próprios elementos vão para o outro lado.", {"a": "m", "b": "m"})
def espelhar(edificio, ids: list[str], a: list[float], b: list[float], apagar_originais: bool = False):
    from estructo.modelo import comandos as cmd
    return cmd.espelhar(edificio, ids, _ponto("a", a), _ponto("b", b), apagar_originais=bool(apagar_originais),
                        nomear=_nomear_como_a_tela)


@registrar("matriz", MODELAGEM, "Cópias em grade: (i·dx; j·dy), i = 0..nx, j = 0..ny, menos (0; 0). Distância 0 "
           f"numa direção: nenhuma cópia nela. nx e ny até {MAXIMO_DE_COPIAS}.", {"dx": "m", "dy": "m"})
def matriz(edificio, ids: list[str], dx: float, nx: int, dy: float = 0.0, ny: int = 0):
    from estructo.modelo import comandos as cmd
    return cmd.matriz(edificio, ids, float(dx), _quantidade("nx", nx, 0), float(dy), _quantidade("ny", ny, 0),
                      nomear=_nomear_como_a_tela)


@registrar("matriz_polar", MODELAGEM, "n_itens no total (o original conta), cada cópia k girada k·angulo_entre em "
           f"volta de (cx, cy), anti-horário; n_itens de 2 a {MAXIMO_DE_COPIAS}.",
           {"cx": "m", "cy": "m", "angulo_entre": "graus"})
def matriz_polar(edificio, ids: list[str], cx: float, cy: float, n_itens: int, angulo_entre: float,
                 girar_elementos: bool = True):
    from estructo.modelo import comandos as cmd
    return cmd.matriz_polar(edificio, ids, (float(cx), float(cy)), _quantidade("n_itens", n_itens, 2),
                            math.radians(float(angulo_entre)), girar_elementos=bool(girar_elementos),
                            nomear=_nomear_como_a_tela)


@registrar("dividir_viga", MODELAGEM, "Corta a viga em duas a `posicao` m do primeiro ponto do eixo; a segunda parte "
           "recebe o próximo título livre (ou `nome_novo`). O encontro fica indefinido até dizer quem apoia em quem.",
           {"posicao": "m"})
def dividir_viga(edificio, id: str, posicao: float, nome_novo: str = ""):   # noqa: A002
    from estructo.modelo import comandos as cmd
    tipo, pav_id, _k, viga = cmd.localizar(edificio, id)
    if tipo != "Viga":
        raise cmd.ComandoRecusado(f"{viga.nome} não é uma viga")
    pav = _pavimento(edificio, pav_id)
    from estructo.modelo.edicao_especial import dividir_uma_viga
    return dividir_uma_viga(edificio, id, float(posicao), _titulo("Viga", [v.nome for v in pav.vigas], nome_novo))


@registrar("trocar_perfis", MODELAGEM, "Troca o perfil de aço de pilares, vigas e barras de uma vez. `trocas`: lista de {id, perfil, "
           "pavimentos}; `perfil` é a designação do catálogo e `pavimentos` (opcional) os ids das plantas dos lances do pilar.")
def trocar_perfis(edificio, trocas: list[dict]):
    from estructo.modelo.barras_de_aco import trocar_perfis as trocar
    return trocar(edificio, trocas)


@registrar("contraflecha_das_vigas", MODELAGEM, "Põe a contraflecha de fábrica em vigas e barras de aço de uma vez. `contraflechas`: {id: metros}, "
           "para cima no meio do vão; zero a tira. O relatório Perfis de aço sugere a de cada viga mista.")
def contraflecha_das_vigas(edificio, contraflechas: dict[str, float]):
    from estructo.modelo.barras_de_aco import dar_contraflechas
    return dar_contraflechas(edificio, contraflechas)


@registrar("agrupar_perfis", MODELAGEM, "Agrupa peças de aço do mesmo tipo (`ids`): passam a dividir o perfil, os extremos e as outras propriedades "
           "comuns, e mudar uma muda todas. Valem as da peça de perfil mais pesado.")
def agrupar_perfis(edificio, ids: list[str]):
    from estructo.modelo import grupos_de_perfis as gp
    return gp.agrupar(edificio, ids)


@registrar("desagrupar_perfis", MODELAGEM, "Tira as peças de aço `ids` do grupo de perfis; elas ficam com as propriedades que têm.")
def desagrupar_perfis(edificio, ids: list[str]):
    from estructo.modelo import grupos_de_perfis as gp
    return gp.desagrupar(edificio, ids)


@registrar("atribuir_regiao_de_montagem", MODELAGEM, "Põe os pilares, vigas e lajes `ids` do edifício pré-moldado na região de montagem `regiao` "
           "(o id da região); vazia, tira a região e o elemento entra em todas as etapas.")
def atribuir_regiao_de_montagem(edificio, ids: list[str], regiao: str = ""):
    from estructo.modelo import etapas_montagem as em
    return em.atribuir_regiao(edificio, ids, regiao)


@registrar("posicionar_perfis", MODELAGEM, "Ajusta a posição das peças de aço `ids` em relação à linha lançada, sem mudar a linha. `campos`: pos_plano "
           "(Meio, Esquerda, Direita), pos_altura (Meio, Acima, Abaixo), desloc_lateral e desloc_altura (m, para a direita e para cima), ponta_inicio e "
           "ponta_fim (m; positivo passa da ponta da linha) e angulo (rad). Os lados são os de quem olha do início para o fim. A viga não gira nem "
           "avança as pontas; o pilar aceita o giro, o centro e os quatro cantos.")
def posicionar_perfis(edificio, ids: list[str], campos: dict):
    from estructo.modelo import comandos as cm
    from estructo.modelo import posicao_perfis as pp
    if estranhos := set(campos) - set(pp.CAMPOS):
        raise cm.ComandoRecusado(f"campos de posição desconhecidos: {', '.join(sorted(estranhos))}")
    return pp.posicionar(edificio, ids, **campos)


@registrar("encostar_perfis", MODELAGEM, "Encosta a face das barras e vigas de aço `ids` na face da peça de aço `apoio_id`. `lado`: Em cima, Embaixo, "
           "À direita ou À esquerda do apoio; `folga` em m.")
def encostar_perfis(edificio, ids: list[str], apoio_id: str, lado: str = "Em cima", folga: float = 0.0):
    from estructo.modelo import posicao_perfis as pp
    return pp.encostar(edificio, ids, apoio_id, lado, float(folga))


def _criterios_da_sessao():
    projeto = _PROJETO.get()
    return projeto.criterios if projeto is not None else ()


@registrar("numerar_pecas", MODELAGEM, "Guarda no projeto as marcas das peças de aço (pilares, vigas, conjuntos e chapas): daqui em diante, mudar uma peça não "
           "renumera as outras. `do_zero` esquece as marcas guardadas e recomeça no número 1; só com as pranchas ainda não emitidas.")
def numerar_pecas(edificio, do_zero: bool = False):
    from estructo.aplicacoes import numerar_pecas as np
    return np.numerar(edificio, _criterios_da_sessao(), do_zero)


@registrar("trocar_marca", MODELAGEM, "Troca à mão a marca `marca` de uma peça de aço por `nova`, na obra já numerada. `chapa`: a marca é de uma chapa; `perfil`: a do "
           "perfil principal de um conjunto. O nome antigo não se usa em outra peça.")
def trocar_marca(edificio, marca: str, nova: str, chapa: bool = False, perfil: bool = False):
    from estructo.aplicacoes import numerar_pecas as np
    from estructo.modelo.marcas_fixas import CHAPA, PECA, PERFIL
    return np.trocar_marca(edificio, CHAPA if chapa else PERFIL if perfil else PECA, marca, nova, _criterios_da_sessao())


@registrar("escolher_peca_principal", MODELAGEM, "A peça `id` passa a ser a principal do conjunto soldado dela, e a igual a ela nos conjuntos de mesma marca: dá a "
           "função, a marca e a posição do desenho.")
def escolher_peca_principal(edificio, id: str):
    from estructo.aplicacoes import numerar_pecas as np
    return np.trocar_principal(edificio, id, _criterios_da_sessao())


def _plano(origem, eixo_x, eixo_y):
    """O SCU dos argumentos: a origem e duas direções."""
    from estructo.modelo import ajuste_de_pecas as aj
    o = tuple(float(c) for c in origem)
    return aj.scu_por_pontos(o, *(tuple(a + float(b) for a, b in zip(o, d)) for d in (eixo_x, eixo_y)))


@registrar("estender_perfis", MODELAGEM, "Leva a ponta mais perto das peças de aço `ids` (perfil ou chapa) até a face da peça `limite_id`, encurtando ou "
           "estendendo, com `folga` em m. Sem limite, anda `distancia` m na ponta `ponta` (0 início, 1 fim; na chapa, o número do lado). A linha do "
           "pórtico não muda.", {"distancia": "m", "folga": "m"})
def estender_perfis(edificio, ids: list[str], limite_id: str = "", distancia: float | None = None, ponta: int | None = None, folga: float = 0.0):
    from estructo.modelo import ajuste_de_pecas as aj
    return aj.estender_varias(edificio, ids, None if ponta is None else {i: int(ponta) for i in ids}, limite_id, None,
                              None if distancia is None else float(distancia), float(folga))


@registrar("recortar_no_encontro", MODELAGEM, "Corta cada perfil de aço de `ids` no encontro com os outros da lista: a ponta para na face e a mesa se "
           "recorta quando precisa. `meia_esquadria` corta os dois de canto a canto; `folga` em mm.")
def recortar_no_encontro(edificio, ids: list[str], meia_esquadria: bool = False, folga: float = 0.0):
    from estructo.geometria.ligacoes_metalicas import candidatas
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    novas = candidatas(edificio, lgm.ENCONTRO, ids, {**lgm.padroes(lgm.ENCONTRO), "forma": lgm.MEIA_ESQUADRIA if meia_esquadria else lgm.RETO, "folga": float(folga)})
    if not novas:
        raise cm.ComandoRecusado("as peças não se encontram, ou já têm o corte")
    return lgm.lancar(edificio, novas)


@registrar("recortar_a_ponta", MODELAGEM, "Corta a ponta dos perfis de aço `ids`, sem depender de outra peça. `ponta`: início, fim ou duas. `encurtar` em mm "
           "(negativo estica a barra); `inclina_altura` e `inclina_largura` em graus, zero no esquadro. O dente das mesas: `altura_em_cima`, `altura_embaixo` e "
           "`comprimento` em mm.", {"encurtar": "mm", "altura_em_cima": "mm", "altura_embaixo": "mm", "comprimento": "mm"})
def recortar_a_ponta(edificio, ids: list[str], ponta: str = "início", encurtar: float = 0.0, inclina_altura: float = 0.0, inclina_largura: float = 0.0,
                     altura_em_cima: float = 0.0, altura_embaixo: float = 0.0, comprimento: float = 100.0):
    from estructo.geometria.ligacoes_metalicas import candidatas
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    quais = {"início": lgm.NO_INICIO, "fim": lgm.NO_FIM, "duas": lgm.NAS_DUAS_PONTAS}
    if ponta not in quais:
        raise cm.ComandoRecusado("a ponta é início, fim ou duas")
    novas = candidatas(edificio, lgm.NA_PONTA, ids, {
        **lgm.padroes(lgm.NA_PONTA), "ponta": quais[ponta], "recuo": float(encurtar), "inclina_altura": math.radians(inclina_altura),
        "inclina_largura": math.radians(inclina_largura), "recorte_cima": float(altura_em_cima), "recorte_baixo": float(altura_embaixo),
        "recorte_comprimento": float(comprimento)})
    if not novas:
        raise cm.ComandoRecusado("escolha os perfis de aço a recortar")
    return lgm.lancar(edificio, novas)


@registrar("abrir_na_alma", MODELAGEM, "Abre a alma dos perfis de aço I ou U de `ids` com um vazio redondo, de `diametro`, ou retangular, de `largura` (ao longo da "
           "peça) por `altura` com os cantos no `raio` (sem ele, o usual). `posicao`: do começo da peça ao centro do primeiro (sem ela, no meio); "
           "`acima_do_meio`: do meio da altura ao centro. `quantidade` vazios de `espacamento` em `espacamento`. Medidas em mm. A resistência não se verifica.",
           {"diametro": "mm", "largura": "mm", "altura": "mm", "raio": "mm", "posicao": "mm", "acima_do_meio": "mm", "espacamento": "mm"})
def abrir_na_alma(edificio, ids: list[str], diametro: float | None = None, largura: float | None = None, altura: float | None = None, raio: float | None = None,
                  posicao: float | None = None, acima_do_meio: float = 0.0, quantidade: int = 1, espacamento: float = 500.0):
    from estructo.geometria.ligacoes_metalicas import candidatas
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    if None in (largura, altura) if diametro is None else (largura, altura, raio) != (None, None, None):
        raise cm.ComandoRecusado("diga só o diâmetro ou, na retangular, a largura, a altura e, se quiser, o raio")
    forma = {"forma": lgm.CIRCULAR, "diametro": float(diametro)} if diametro is not None else \
        {"forma": lgm.QUADRADA, "largura": float(largura), "altura": float(altura), "raio": None if raio is None else float(raio)}
    novas = candidatas(edificio, lgm.ABERTURA, ids, {
        **lgm.padroes(lgm.ABERTURA), **forma, "posicao": None if posicao is None else float(posicao), "excentricidade": float(acima_do_meio),
        "quantidade": int(quantidade), "passo": float(espacamento)})
    if not novas:
        raise cm.ComandoRecusado("escolha os perfis de aço a abrir")
    return lgm.lancar(edificio, novas)


@registrar("cortar_no_plano", MODELAGEM, "Corta os perfis de aço `ids` no plano que passa em `origem` (x, y, z em m) com as direções `eixo_x` e `eixo_y`, "
           "também inclinado. Sai o lado mais curto; a barra que acaba antes cresce até o plano.")
def cortar_no_plano(edificio, ids: list[str], origem: list[float], eixo_x: list[float], eixo_y: list[float]):
    from estructo.modelo import ajuste_de_pecas as aj
    return aj.cortar_no_scu(edificio, ids, _plano(origem, eixo_x, eixo_y))


@registrar("dividir_na_peca", MODELAGEM, "Divide cada viga ou barra metálica de `ids` onde ela cruza a peça de aço `alvo_id` ou, sem ela, o plano que passa em "
           "`origem` (x, y, z em m) com as direções `eixo_x` e `eixo_y`. A ligação e a solda ficam no pedaço em que estão.")
def dividir_na_peca(edificio, ids: list[str], alvo_id: str = "", origem: list[float] | None = None, eixo_x: list[float] | None = None,
                    eixo_y: list[float] | None = None):
    from estructo.modelo import ajuste_de_pecas as aj
    plano = None if alvo_id else _plano(origem or [0.0, 0.0, 0.0], eixo_x or [1.0, 0.0, 0.0], eixo_y or [0.0, 1.0, 0.0])
    return aj.dividir_em(edificio, ids, alvo_id, plano, nomear=_nomear_como_a_tela)


@registrar("enrijecer_no_plano", MODELAGEM, "Enrijecedores nos perfis de aço `ids`, no plano que passa em `origem` (x, y, z em m) com as direções `eixo_x` e "
           "`eixo_y`, também inclinado. `espessura` em mm. `no_esquadro`: no mesmo ponto, perpendicular ao perfil.", {"espessura": "mm"})
def enrijecer_no_plano(edificio, ids: list[str], origem: list[float], eixo_x: list[float], eixo_y: list[float], espessura: float = 9.5,
                       no_esquadro: bool = False):
    from estructo.modelo import ajuste_de_pecas as aj
    return aj.enrijecer_no_scu(edificio, ids, _plano(origem, eixo_x, eixo_y), {"espessura": float(espessura)}, bool(no_esquadro))


@registrar("copiar_pecas_de_aco", MODELAGEM, "`vezes` cópias das peças de aço `ids` a cada (dx, dy, dz) m, com as chapas, os parafusos, as soldas e as "
           "ligações delas. Pilar e viga do pavimento só em planta.", {"dx": "m", "dy": "m", "dz": "m"})
def copiar_pecas_de_aco(edificio, ids: list[str], dx: float = 0.0, dy: float = 0.0, dz: float = 0.0, vezes: int = 1):
    from estructo.modelo import nos_metalicos as nm
    return nm.copiar(edificio, ids, (float(dx), float(dy), float(dz)), int(vezes))


@registrar("copiar_com_ajuste", MODELAGEM, "Copia as chapas, os parafusos e as barras `ids`, que estão no perfil `de_id`, para os perfis `para_ids`, "
           "ajustados à seção e ao comprimento de cada um. `medir`: Da ponta mais perto, Do início, Do fim ou Do meio.")
def copiar_com_ajuste(edificio, ids: list[str], de_id: str, para_ids: list[str], medir: str = "Da ponta mais perto"):
    from estructo.modelo import ajuste_de_pecas as aj
    from estructo.modelo import comandos as cm
    if medir not in aj.REFERENCIAS:
        raise cm.ComandoRecusado(f"medir: use {', '.join(aj.REFERENCIAS)}")
    return aj.copiar_com_ajuste(edificio, ids, de_id, para_ids, medir)


@registrar("espelhar_pecas_de_aco", MODELAGEM, "Espelha as peças de aço `ids`, com o que está ligado nelas, no plano que passa em `origem` (x, y, z em m) com as "
           "direções `eixo_x` e `eixo_y`. `apagar_originais` move em vez de copiar.")
def espelhar_pecas_de_aco(edificio, ids: list[str], origem: list[float], eixo_x: list[float], eixo_y: list[float], apagar_originais: bool = False):
    from estructo.modelo import ajuste_de_pecas as aj
    return aj.espelhar(edificio, ids, _plano(origem, eixo_x, eixo_y), bool(apagar_originais))


@registrar("dividir_chapas", MODELAGEM, "Corta as chapas de aço `ids` pela linha que passa nos pontos `a` e `b` (x, y, z em m), na perpendicular a elas, "
           "com `folga` em m tirada entre as partes. Os furos e as soldas ficam na parte de cada um.", {"folga": "m"})
def dividir_chapas(edificio, ids: list[str], a: list[float], b: list[float], folga: float = 0.0):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.dividir(edificio, ids, lambda c: tc.linha_por_pontos(c, a, b), float(folga))


@registrar("juntar_chapas", MODELAGEM, "Junta chapas de aço `ids` encostadas, de mesma espessura e aço, numa só, com o nome da primeira. As que se "
           "encontram em ângulo viram uma chapa dobrada, com `raio` interno em mm (sem ele, 1,5 vez a espessura).", {"raio": "mm"})
def juntar_chapas(edificio, ids: list[str], raio: float | None = None):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.juntar(edificio, ids, None if raio is None else float(raio))


@registrar("dobrar_chapa", MODELAGEM, "Dobra a chapa de aço `id` na linha dos pontos `a` e `b` (x, y, z em m, no plano dela). `angulo` em graus, positivo "
           "para a frente; `raio` interno em mm (sem ele, 1,5 vez a espessura). Sai do lugar a parte menor ou, com `outra_parte`, a maior.",
           {"angulo": "°", "raio": "mm"})
def dobrar_chapa(edificio, id: str, a: list[float], b: list[float], angulo: float = 90.0, raio: float | None = None, outra_parte: bool = False):  # noqa: A002
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.dobrar(edificio, id, tc.linha_por_pontos(tc._chapa(edificio, id), a, b),  # noqa: SLF001
                     float(angulo), None if raio is None else float(raio), bool(outra_parte))


@registrar("criar_aba_na_chapa", MODELAGEM, "Uma aba dobrada no lado `lado` (de 0, na ordem do contorno) da chapa de aço `id`. `altura` por fora em m; "
           "`angulo` em graus, positivo para a frente; `raio` interno em mm; `recuo` em m, de cada ponta do lado. `manter_medida` conserva a "
           "medida da chapa por fora.", {"altura": "m", "angulo": "°", "raio": "mm", "recuo": "m"})
def criar_aba_na_chapa(edificio, id: str, lado: int, altura: float, angulo: float = 90.0, raio: float | None = None, recuo: float = 0.0,  # noqa: A002
                       manter_medida: bool = False):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.criar_aba(edificio, id, int(lado), float(altura), float(angulo), None if raio is None else float(raio), float(recuo), bool(manter_medida))


@registrar("desdobrar_chapas", MODELAGEM, "Tira as dobras das chapas de aço `ids`; cada uma volta a ser plana, com o contorno aberto.")
def desdobrar_chapas(edificio, ids: list[str]):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.desdobrar(edificio, ids)


@registrar("chanfrar_cantos_da_chapa", MODELAGEM, "Corta os cantos salientes das chapas de aço `ids`. `tipo`: Reto, Arredondado ou Côncavo; `medida` em m (no "
           "reto, ao longo do lado, com `outra` no lado seguinte; nos outros, o raio). `cantos`: os números deles, de 0; sem eles, todos.",
           {"medida": "m", "outra": "m"})
def chanfrar_cantos_da_chapa(edificio, ids: list[str], tipo: str = "Reto", medida: float = 0.02, outra: float | None = None, cantos: list[int] | None = None):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.chanfrar_cantos(edificio, ids, tipo, float(medida), None if outra is None else float(outra),
                              None if cantos is None else {i: [int(k) for k in cantos] for i in ids})


@registrar("chanfrar_lados_da_chapa", MODELAGEM, "Abre o chanfro de solda nos lados das chapas de aço `ids`. `angulo` em graus, `nariz` em mm; `face`: Frente, "
           "Atrás ou Dois lados. `lados`: os números deles, de 0; sem eles, todos. `tirar` desfaz.", {"angulo": "°", "nariz": "mm"})
def chanfrar_lados_da_chapa(edificio, ids: list[str], angulo: float = 45.0, nariz: float = 2.0, face: str = "Frente", lados: list[int] | None = None,
                            tirar: bool = False):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.chanfrar_lados(edificio, ids, float(angulo), float(nariz), face, None if lados is None else {i: [int(k) for k in lados] for i in ids}, bool(tirar))


@registrar("alongar_furos_da_chapa", MODELAGEM, "Troca os furos redondos das chapas e dos perfis de aço `ids` por oblongos. `tipo`: Pouco alongado ou Muito alongado (NBR "
           "8800:2024, Tabela 14), Comprimento (com `comprimento` total em mm) ou Redondo. `angulo` em graus, a partir do eixo x da chapa; no perfil e na "
           "chapa de ligação, 0 ao longo da peça ou 90 atravessado, em todos os furos do grupo de parafusos. A resistência "
           "da ligação com o furo alongado não é verificada.", {"angulo": "°", "comprimento": "mm"})
def alongar_furos_da_chapa(edificio, ids: list[str], tipo: str = "Pouco alongado", angulo: float = 0.0, comprimento: float = 0.0):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.alongar_furos(edificio, ids, tipo, float(angulo), float(comprimento))


@registrar("criar_furos_e_parafusos", MODELAGEM, "Cria um grupo de furos, de parafusos ou de chumbadores nas peças de aço que estiverem no lugar, com a mesma "
           "distribuição. Os `pontos` [[x, y], ...] em m são do plano que passa em `origem` (x, y, z em m) com as direções `eixo_x` e `eixo_y`; a cabeça fica do "
           "lado para onde o plano olha. `objeto`: Furos, Parafusos ou Chumbadores. `distribuicao`: «Por um ponto, no centro» ou «Por um ponto, no canto» (um "
           "ponto), «Em um retângulo» (dois cantos opostos; com `por_borda`, o passo é o que sobra) ou «Polar» (o centro, com `circulo` em m, ou o centro e o "
           "lugar do primeiro). `furo` em mm: 0 é o padrão do diâmetro. `so_a_da_frente`: fura só a peça do lado de quem olha.",
           {"pontos": "m", "passo_x": "m", "passo_y": "m", "borda_x": "m", "borda_y": "m", "circulo": "m", "furo": "mm", "embutimento": "mm", "graute": "mm",
            "inicio": "°", "abertura": "°"})
def criar_furos_e_parafusos(edificio, objeto: str, origem: list[float], eixo_x: list[float], eixo_y: list[float], pontos: list[list[float]],
                            distribuicao: str = "Por um ponto, no centro", linhas: int = 2, colunas: int = 2, passo_x: float = 0.07, passo_y: float = 0.07,
                            borda_x: float = 0.04, borda_y: float = 0.04, por_borda: bool = True, sentido: str = "Direita e acima", quantidade: int = 6,
                            circulo: float | None = None, inicio: float = 0.0, abertura: float = 360.0, diametro: str = '3/4"', classe: str = "", furo: float = 0.0,
                            so_a_da_frente: bool = False, tipo_do_chumbador: str = "Reto com porca embutida", embutimento: float = 300.0, graute: float = 0.0,
                            inverter: bool = False):
    from estructo.aplicacoes import lancar_pecas as lp
    v = lp.ValoresDosParafusos(
        diametro=diametro, classe=classe or ("ASTM A36" if objeto == lp.CHUMBADORES else lp.ValoresDosParafusos.classe), linhas=int(linhas), colunas=int(colunas),
        passo_v=float(passo_y), passo_h=float(passo_x), arranjo=distribuicao, quantidade=int(quantidade), circulo=None if circulo is None else float(circulo),
        inicio=float(inicio), abertura=float(abertura), borda_v=float(borda_y), borda_h=float(borda_x), sentido=sentido,
        medida=lp.PELA_BORDA if por_borda else lp.PELO_PASSO, objeto=objeto, furo=float(furo), pecas=lp.SO_A_DA_FRENTE if so_a_da_frente else lp.TODAS,
        tipo=tipo_do_chumbador, embutimento=float(embutimento), graute=float(graute), inverter=bool(inverter))
    lp.conferir(v, pontos)
    return lp.parafusos(edificio, _plano(origem, eixo_x, eixo_y), pontos, v).diferenca


@registrar("mudar_distribuicao_dos_furos", MODELAGEM, "Muda a distribuição dos grupos `ids` de furos, parafusos ou chumbadores já lançados. Só o que for "
           "dado muda: o centro do grupo fica no lugar e, em «Por um ponto, no canto», o canto. `distribuicao` troca o arranjo (os mesmos nomes de "
           "`criar_furos_e_parafusos`); `largura` e `altura` são as do retângulo.",
           {"passo_x": "m", "passo_y": "m", "borda_x": "m", "borda_y": "m", "circulo": "m", "largura": "m", "altura": "m", "inicio": "°", "abertura": "°"})
def mudar_distribuicao_dos_furos(edificio, ids: list[str], distribuicao: str | None = None, linhas: int | None = None, colunas: int | None = None,
                                 passo_x: float | None = None, passo_y: float | None = None, borda_x: float | None = None, borda_y: float | None = None,
                                 por_borda: bool | None = None, sentido: str | None = None, largura: float | None = None, altura: float | None = None,
                                 quantidade: int | None = None, circulo: float | None = None, inicio: float | None = None, abertura: float | None = None):
    from estructo.aplicacoes import distribuicao_de_furos as df
    from estructo.aplicacoes import lancar_pecas as lp
    campos = {"arranjo": distribuicao, "linhas": linhas, "colunas": colunas, "passo_h": passo_x, "passo_v": passo_y, "borda_h": borda_x, "borda_v": borda_y,
              "medida": None if por_borda is None else lp.PELA_BORDA if por_borda else lp.PELO_PASSO, "sentido": sentido, "largura": largura, "altura": altura,
              "quantidade": quantidade, "circulo": circulo, "inicio": inicio, "abertura": abertura}
    return df.mudar(edificio, ids, **{c: x for c, x in campos.items() if x is not None})


@registrar("furar_chapa", MODELAGEM, "Abre furos redondos sem parafuso na chapa de aço `id`, com o `diametro` em mm, nos `pontos` [[x, y], ...] em m, nos eixos da "
           "chapa aberta (os do contorno dela).", {"diametro": "mm", "pontos": "m"})
def furar_chapa(edificio, id: str, pontos: list[list[float]], diametro: float):  # noqa: A002
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.furar(edificio, id, pontos, float(diametro))


@registrar("tirar_furos_da_chapa", MODELAGEM, "Fecha os furos lançados nas chapas de aço `ids`, redondos e oblongos, e as aberturas do meio delas. `perto`: [[x, y], ...] em m nos eixos da "
           "chapa, para fechar só os mais próximos; sem ele, todos os furos e aberturas. O furo de um parafuso sai com o parafuso.", {"perto": "m"})
def tirar_furos_da_chapa(edificio, ids: list[str], perto: list[list[float]] | None = None):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.tirar_furos(edificio, ids, None if perto is None else {i: perto for i in ids})


@registrar("escarear_furos_da_chapa", MODELAGEM, "Abre a boca em cone dos furos redondos das chapas de aço `ids`, para o parafuso de cabeça escareada. `boca`: o diâmetro na "
           "face, em mm (sem ele, o da cabeça do parafuso do furo); `angulo` do cone em graus; `face`: Da cabeça do parafuso, Frente ou Atrás. `perto`: "
           "[[x, y], ...] em m nos eixos da chapa, para mudar só os furos mais próximos. `tirar` volta ao furo reto. A resistência do parafuso escareado "
           "não é verificada.", {"boca": "mm", "angulo": "°", "perto": "m"})
def escarear_furos_da_chapa(edificio, ids: list[str], boca: float | None = None, angulo: float = 82.0, face: str = "Da cabeça do parafuso",
                            perto: list[list[float]] | None = None, tirar: bool = False):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.escarear(edificio, ids, None if boca is None else float(boca), float(angulo), face, None if perto is None else {i: perto for i in ids}, bool(tirar))


@registrar("recortar_chapa", MODELAGEM, "Tira da chapa de aço `id` o que está dentro do `contorno` [[x, y], ...] em m, nos eixos da chapa aberta (os do contorno dela), ou do "
           "círculo de `diametro` em mm e `centro` [x, y] em m. `raio` em mm nos cantos do recorte. O recorte que não chega à borda abre um vazio no meio.",
           {"contorno": "m", "centro": "m", "diametro": "mm", "raio": "mm"})
def recortar_chapa(edificio, id: str, contorno: list[list[float]] | None = None, centro: list[float] | None = None,  # noqa: A002
                   diametro: float = 0.0, raio: float = 0.0):
    from estructo.modelo import recorte_de_chapas as rc
    from estructo.modelo.comandos import ComandoRecusado
    if (contorno is None) == (centro is None):
        raise ComandoRecusado("dê o contorno do recorte ou o centro e o diâmetro")
    forma = rc.circulo(*map(float, centro), float(diametro) / 1000) if contorno is None else [tuple(map(float, p)) for p in contorno]
    return rc.recortar(edificio, id, forma, float(raio) / 1000)


@registrar("recortar_chapa_em_volta", MODELAGEM, "Recorta a chapa de aço `id` para as peças de aço `outras` passarem por ela, com `folga` em mm em toda a volta. `forma`: "
           "Contorno da peça ou Retangular; `raio` em mm nos cantos.", {"folga": "mm", "raio": "mm"})
def recortar_chapa_em_volta(edificio, id: str, outras: list[str], folga: float = 0.0, forma: str = "Contorno da peça", raio: float = 0.0):  # noqa: A002
    from estructo.modelo import recorte_de_chapas as rc
    return rc.recortar_em_volta(edificio, id, outras, float(folga) / 1000, forma, float(raio) / 1000)


@registrar("levar_chapa_ao_encontro", MODELAGEM, "Leva um lado da chapa de aço `id` à face da peça `alvo`. `encontro`: Em bisel, rente à peça; No esquadro; ou Meia-esquadria com "
           "a outra chapa, que corta as duas. `lado`: o número dele, de 0; sem ele, o mais perto. `folga` em mm entre as faces. O bisel vai até 60°.", {"folga": "mm"})
def levar_chapa_ao_encontro(edificio, id: str, alvo: str, encontro: str = "Em bisel, rente à peça", lado: int | None = None, folga: float = 0.0):  # noqa: A002
    from estructo.modelo import recorte_de_chapas as rc
    return rc.encontrar(edificio, id, alvo, encontro, None if lado is None else int(lado), float(folga) / 1000)


@registrar("ampliar_chapas", MODELAGEM, "Leva o contorno das chapas de aço `ids` para fora, à `distancia` em m; negativa encolhe. Os furos ficam no lugar.",
           {"distancia": "m"})
def ampliar_chapas(edificio, ids: list[str], distancia: float):
    from estructo.modelo import trabalho_em_chapas as tc
    return tc.ampliar(edificio, ids, float(distancia))


@registrar("girar_pecas_de_aco", MODELAGEM, "Gira as peças de aço `ids`, com o que está ligado nelas, de `angulo` graus em torno do eixo que passa em `origem` "
           "(x, y, z em m) na `direcao`, anti-horário para quem olha da ponta dele. Com `vezes`, faz cópias a cada giro; `avanco` anda no eixo a cada uma.",
           {"angulo": "graus", "avanco": "m"})
def girar_pecas_de_aco(edificio, ids: list[str], origem: list[float], angulo: float, direcao: list[float] = (0.0, 0.0, 1.0), vezes: int = 0,
                       avanco: float = 0.0):
    import math

    from estructo.modelo import ajuste_de_pecas as aj
    eixo = aj.eixo_por_pontos(origem, [a + b for a, b in zip(origem, direcao)])
    return aj.girar(edificio, ids, eixo, math.radians(float(angulo)), int(vezes), float(avanco))


@registrar("definir_lote_fase", MODELAGEM, "Põe as peças de aço que levam os elementos `ids` num lote de fabricação (`lote`), numa fase de montagem (`fase`) ou nos "
           "dois; texto vazio tira. Omitido, o outro não muda.")
def definir_lote_fase(edificio, ids: list[str], lote: str | None = None, fase: str | None = None):
    from estructo.aplicacoes import listas_aco as li
    todas = li.pecas(edificio, _criterios_da_sessao())
    return li.definir(edificio, li.do_modelo(todas, ids), todas, lote, fase)


def _busca_de_aco(condicoes: list[dict], todas: bool, nome: str = ""):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import lotes_aco as la
    try:
        busca = la.BuscaSalva(nome, [la.CondicaoDeBusca(str(c["campo"]), str(c.get("operador", "é")), str(c.get("valor", ""))) for c in condicoes], bool(todas))
    except (KeyError, TypeError, AttributeError) as erro:
        raise cmd.ComandoRecusado("cada condição é {campo, operador, valor}") from erro
    if problema := la.problema_da_busca(busca):
        raise cmd.ComandoRecusado(problema)
    return busca


CONDICOES = ("`condicoes`: lista de {campo, operador, valor}. Campos de texto: Peça, Marca, Nome, Perfil, Aço, Pavimento, Lote, Fase (é, não é, contém, não contém, "
             "começa com); de número: Comprimento (mm), Peso (kg), Espessura de chapa (mm) (é, a partir de, até). `todas`: cumprir todas ou basta uma.")


@registrar("salvar_busca_de_aco", MODELAGEM, "Guarda no projeto uma busca de peças de aço com `nome`; a de mesmo nome é trocada. " + CONDICOES)
def salvar_busca_de_aco(edificio, nome: str, condicoes: list[dict], todas: bool = True):
    from estructo.modelo import lotes_aco as la
    return la.salvar_busca(edificio, _busca_de_aco(condicoes, todas, nome))


@registrar("apagar_busca_de_aco", MODELAGEM, "Apaga a busca de peças de aço salva com este `nome`.")
def apagar_busca_de_aco(edificio, nome: str):
    from estructo.modelo import lotes_aco as la
    return la.apagar_busca(edificio, nome)


@registrar("buscar_pecas_de_aco", LEITURA, "Peças de aço que saem da fábrica, com marca, perfil, peso, lote e fase, e o peso e o centro de gravidade do conjunto delas. "
           "`busca`: o nome de uma busca salva; ou " + CONDICOES + " Sem busca nem condições, todas as peças.",
           {"comprimento": "mm", "peso": "kg", "centro": "m"})
def buscar_pecas_de_aco(projeto, busca: str = "", condicoes: list[dict] | None = None, todas: bool = True, edificio_id: str = "") -> dict:
    from estructo.aplicacoes import listas_aco as li
    from estructo.modelo import comandos as cmd
    from estructo.modelo import lotes_aco as la
    e = edificio_do_projeto(projeto, edificio_id)
    escolhida = None
    if busca:
        o = la.da(e)
        escolhida = next((b for b in o.buscas if b.nome.casefold() == busca.casefold()), None) if o else None
        if escolhida is None:
            raise cmd.ComandoRecusado(f"não há busca com o nome {busca}")
    elif condicoes:
        escolhida = _busca_de_aco(condicoes, todas)
    pecas = li.pecas(e, projeto.criterios)
    if escolhida is not None:
        pecas = li.buscar(pecas, escolhida)
    conta = li.pesar(pecas)
    return {"quantidade": conta.quantidade, "peso": round(conta.peso, 2), "centro": [round(v, 4) for v in conta.centro] if conta.centro else None,
            "pecas": [{"marca": p.marca, "peca": p.funcao, "nome": p.nome, "perfil": p.perfil, "aco": p.aco, "comprimento": round(p.comprimento, 1),
                       "peso": round(p.peso, 2), "pavimento": p.pavimento, "lote": p.lote, "fase": p.fase, "ids": list(p.ids)} for p in pecas]}


@registrar("unir_vigas", MODELAGEM, "Une duas vigas que se encontram pela ponta numa só; fica a de menor numeração.")
def unir_vigas(edificio, id_a: str, id_b: str):
    from estructo.modelo.edicao_especial import unir_duas_vigas
    return unir_duas_vigas(edificio, id_a, id_b)


@registrar("dividir_pecas", MODELAGEM, "Divide cada viga ou barra metálica de `ids` em `partes` iguais ou, com `distancia`, em duas, a essa "
           "distância da ponta inicial (da final com `do_fim`). A ligação e a solda ficam no pedaço em que estão; o corte que passa por dentro de uma é "
           "recusado, menos na emenda.", {"distancia": "m"})
def dividir_pecas(edificio, ids: list[str], partes: int = 0, distancia: float | None = None, do_fim: bool = False):
    from estructo.modelo import edicao_especial as ee
    return ee.dividir(edificio, ids, int(partes), None if distancia is None else float(distancia), bool(do_fim), _nomear_como_a_tela)


@registrar("unir_pecas", MODELAGEM, "Une numa só as vigas, ou as barras metálicas, que se encontram pela ponta; fica a de menor numeração. "
           "As ligações continuam na peça unida, e a emenda entre as duas sai.")
def unir_pecas(edificio, ids: list[str]):
    from estructo.modelo import edicao_especial as ee
    return ee.unir(edificio, ids)


@registrar("ajustar_ponta", MODELAGEM, "Leva a ponta mais perto de cada viga ou barra metálica de `ids` até a reta (x1, y1)–(x2, y2) da planta, "
           "encurtando ou estendendo.", {"x1": "m", "y1": "m", "x2": "m", "y2": "m"})
def ajustar_ponta(edificio, ids: list[str], x1: float, y1: float, x2: float, y2: float):
    from estructo.modelo import edicao_especial as ee
    return ee.ajustar_na_linha(edificio, ids, (float(x1), float(y1)), (float(x2), float(y2)))


@registrar("cortar_pecas", MODELAGEM, "Tira de cada viga ou barra metálica de `ids` o que fica dentro do `contorno` da planta (lista de [x, y]).",
           {"contorno": "m"})
def cortar_pecas(edificio, ids: list[str], contorno: list[list[float]]):
    from estructo.modelo import edicao_especial as ee
    return ee.cortar_por_poligono(edificio, ids, [(float(p[0]), float(p[1])) for p in contorno], _nomear_como_a_tela)


@registrar("copiar_para_pavimentos", MODELAGEM, "Copia os elementos de `ids` para as plantas de `destinos` (ids), nas mesmas coordenadas. Os "
           "pilares não se copiam: vão do pavimento em que nascem ao em que morrem.")
def copiar_para_pavimentos(edificio, ids: list[str], destinos: list[str]):
    from estructo.modelo import edicao_especial as ee
    return ee.copiar_para_pavimentos(edificio, ids, destinos)


@registrar("desagrupar_volumetria", MODELAGEM, "Os sólidos dos grupos tocados por `ids` deixam de andar juntos.")
def desagrupar_volumetria(edificio, ids: list[str]):
    from estructo.modelo import volumetria as vol
    return vol.desagrupar_volumetria(edificio, ids)


@registrar("combinar_volumetria", MODELAGEM,
           "Operação booleana entre sólidos de volumetria da mesma planta: `operacao` é «União», «Diferença» (o primeiro "
           "de `ids` menos os demais) ou «Interseção». Fica um sólido só, com o nome do primeiro (ou `nome`); "
           "`separar_volumetria` devolve os originais.")
def combinar_volumetria(edificio, ids: list[str], operacao: str, nome: str = ""):
    from estructo.modelo import volumetria as vol
    return vol.combinar_volumetria(edificio, ids, operacao, nome)


@registrar("separar_volumetria", MODELAGEM,
           "Desfaz a operação booleana: cada sólido composto de `ids` volta a ser os sólidos de que nasceu, na posição "
           "atual dele.")
def separar_volumetria(edificio, ids: list[str]):
    from estructo.modelo import volumetria as vol
    return vol.separar_volumetria(edificio, ids)


@registrar("inserir_parametrico", MODELAGEM,
           "Insere um objeto paramétrico de volumetria (definição JSON: nome, parâmetros e partes, com expressões em m "
           "e graus) no ponto, num só desfazer; os sólidos ficam agrupados.",
           {"ponto": "m", "angulo": "graus", "cota_base": "m",
            "valores": "m ou graus, conforme o parâmetro da definição"}, chave_pavimento="pavimento_id")
def inserir_parametrico(edificio, pavimento_id: str, definicao: dict, ponto: list[float], angulo: float = 0.0,
                        cota_base: float = 0.0, valores: dict | None = None):
    from estructo.modelo import parametricos as pm
    return pm.inserir_parametrico(edificio, pavimento_id, definicao, _ponto("ponto", ponto),
                                  math.radians(float(angulo)), float(cota_base), valores)


# --- M.2c3: pedido composto ---------------------------------------------------------------------------------------
MAXIMO_DE_ACOES = 50


@registrar("pedido_composto", MODELAGEM,
           "Várias ferramentas de Modelagem em sequência, como uma ação só (uma proposta, um Ctrl+Z). Cada ação é "
           "{ferramenta, parametros}, com as unidades daquela ferramenta; cada uma enxerga o resultado das "
           f"anteriores. Até {MAXIMO_DE_ACOES} ações; uma recusada recusa o pedido inteiro.",
           {"acoes": "as unidades de cada ferramenta"})
def pedido_composto(edificio, acoes: list[dict], descricao: str = ""):
    from estructo.modelo import comandos as cmd
    if not isinstance(acoes, list) or not 1 <= len(acoes) <= MAXIMO_DE_ACOES:
        raise cmd.ComandoRecusado(f"acoes: lista de 1 a {MAXIMO_DE_ACOES} ações")
    copia = copy.deepcopy(edificio)
    for k, acao in enumerate(acoes, 1):
        nome = acao.get("ferramenta") if isinstance(acao, dict) else None
        entrada = CATALOGO.get(nome)
        if entrada is None or entrada.nivel != MODELAGEM or nome == "pedido_composto":
            raise cmd.ComandoRecusado(f"ação {k}: {nome!r} não é uma ferramenta de Modelagem")
        params = acao.get("parametros") or {}
        if not isinstance(params, dict):
            raise cmd.ComandoRecusado(f"ação {k}: parametros deve ser um objeto JSON")
        params = dict(params)
        if params.pop("edificio_id", edificio.id) != edificio.id:
            raise cmd.ComandoRecusado(f"ação {k}: o pedido composto vale num edifício só")
        try:
            dif = entrada.funcao(copia, **params)
            cmd.aplicar(copia, dif)
        except cmd.ComandoRecusado as recusa:
            raise cmd.ComandoRecusado(f"ação {k} ({nome}): {recusa}") from recusa
        except (TypeError, ValueError, KeyError, IndexError, AttributeError, StopIteration) as erro:
            raise cmd.ComandoRecusado(f"ação {k} ({nome}): parâmetros inválidos ({erro})") from erro
    return cmd.diferenca_entre(edificio, copia, descricao or f"{len(acoes)} ações")


# --- M.3a: processamento global e resultados (D-870) --------------------------------------------------------------
GRUPOS_IA = ("grelhas", "vigas", "portico", "pilares", "fundacoes")    # os de `execucao_global.DO_GRUPO`
ATRIBUTO_RESULTADOS = "_processamento_ia"     # no projeto, fora dos campos (não vai para o arquivo)


def _ultimo(projeto) -> dict:
    guardado = getattr(projeto, ATRIBUTO_RESULTADOS, None)
    if guardado is None:
        guardado = {}
        setattr(projeto, ATRIBUTO_RESULTADOS, guardado)
    return guardado


def _texto_erro(valor) -> str | None:
    return None if valor is None else (str(valor) or type(valor).__name__)


def resumo_do_global(edificio, r, nomes_pav: dict[str, str]) -> dict:
    """O `ResultadoGlobal` em JSON curto: por passo, erros e duração; por elemento, se atende e a mensagem de erro.
    Só lê o que os processamentos validados de cada frente devolveram (nenhuma conta aqui)."""
    vigas = []
    for pav_id, grelha in r.vigas.items():
        for v in sorted(grelha.vigas.values(), key=lambda v: v.nome):
            vigas.append({"pavimento": nomes_pav.get(pav_id, pav_id), "id": v.viga_id, "nome": v.nome, "ok": v.ok,
                          "erro": v.erro, "avisos": list(v.avisos)})
    pilares = []
    if r.pilares is not None:
        for p in r.pilares.ordenados():
            pilares.append({"id": p.pilar_id, "nome": p.nome, "ok": p.ok, "lances": len(p.lances),
                            "erros": [f"{la.nivel}: {la.erro}" for la in p.lances if la.erro],
                            "avisos": list(p.avisos)})
    sapatas = [] if r.sapatas is None else [
        {"id": s.sapata_id, "nome": s.nome, "ok": s.ok, "erro": _texto_erro(getattr(s, "erro", None))}
        for s in r.sapatas.ordenadas()]
    blocos = [] if r.blocos is None else [
        {"id": b.bloco_id, "nome": b.nome, "ok": b.ok, "erro": _texto_erro(getattr(b, "erro", None))}
        for b in r.blocos.ordenados()]
    radiers = [] if r.radiers is None else [
        *({"id": z.laje_id, "nome": z.nome, "ok": z.ok, "erro": "", "avisos": list(z.avisos)} for z in r.radiers.radiers.values()),
        *({"id": k, "nome": nome, "ok": False, "erro": erro, "avisos": []} for k, (nome, _pav, erro) in r.radiers.erros.items())]
    return {"edificio_id": edificio.id, "passos": list(r.passos), "ok": r.ok, "cancelado": r.cancelado,
            "erros": dict(r.erros), "erros_vigas": {nomes_pav.get(k, k): v for k, v in r.erros_vigas.items()},
            "duracao_s": {k: round(v, 3) for k, v in r.duracao.items()},
            "avisos_portico": list(r.avisos_portico), "vigas": vigas, "pilares": pilares, "sapatas": sapatas,
            "blocos": blocos, "radiers": radiers,
            "contagem": {nome: {"total": len(lista), "atendem": sum(1 for x in lista if x["ok"])}
                         for nome, lista in (("vigas", vigas), ("pilares", pilares), ("sapatas", sapatas),
                                             ("blocos", blocos), ("radiers", radiers))}}


@registrar("processar", PROCESSAMENTO,
           "Processamento global do edifício (pórtico espacial, grelhas e vigas, pilares, fundações) pelos motores "
           "validados, sem detalhamento e sem mexer no modelo; as grelhas e o pórtico sempre entram, como no Dimensionar da tela. Devolve o resumo por elemento (atende ou não, erros); "
           "o resultado fica guardado para `resultados_processamento`. Grupos: " + ", ".join(GRUPOS_IA) + ".",
           desfaz=False)
def processar(projeto, edificio_id: str = "", grupos: list[str] | None = None) -> dict:
    from estructo import execucao_global as eg
    from estructo import processamento as prc
    from estructo.modelo.comandos import ComandoRecusado
    e = edificio_do_projeto(projeto, edificio_id)
    escolhidos = list(grupos) if grupos else list(GRUPOS_IA)
    estranhos = [g for g in escolhidos if g not in GRUPOS_IA]
    if estranhos:
        raise ComandoRecusado(f"grupos desconhecidos: {', '.join(map(str, estranhos))} (use {', '.join(GRUPOS_IA)})")
    escolhidos = list(dict.fromkeys(["grelhas", "portico", *escolhidos]))    # sempre entram, como no Dimensionar
    da_tela = _PROCESSADOR.get()
    r = (da_tela or eg.executar)(projeto, e, tuple(escolhidos))
    if r is None:
        raise ComandoRecusado("o engenheiro cancelou o processamento na janela de andamento")
    if da_tela is None:                       # SF.7: a tela já registra o global dela
        eg.registrar(projeto, e, escolhidos, r)
    _ultimo(projeto)[e.id] = (prc.assinaturas(e, projeto.criterios), r, tuple(escolhidos))
    return resumo_do_global(e, r, {p.id: p.nome for p in e.pavimentos})


@registrar("resultados_processamento", LEITURA,
           "Resumo do último `processar` desta sessão no edifício, com `desatualizado` verdadeiro quando o modelo ou "
           "os critérios mudaram depois dele (as plantas alteradas vêm em `plantas_alteradas`).")
def resultados_processamento(projeto, edificio_id: str = "") -> dict:
    from estructo import processamento as prc
    from estructo.modelo.comandos import ComandoRecusado
    e = edificio_do_projeto(projeto, edificio_id)
    guardado = _ultimo(projeto).get(e.id)
    if guardado is None:
        raise ComandoRecusado("o edifício ainda não foi processado nesta sessão (chame `processar`)")
    assinaturas, r, grupos = guardado
    atuais = prc.assinaturas(e, projeto.criterios)
    alteradas = sorted(k for k in set(atuais) | set(assinaturas) if atuais.get(k) != assinaturas.get(k))
    nomes = {p.id: p.nome for p in e.pavimentos}
    return {**resumo_do_global(e, r, nomes), "grupos": list(grupos), "desatualizado": bool(alteradas),
            "plantas_alteradas": [nomes.get(k, "dados do edifício e critérios" if k == prc.EDIFICIO else k)
                                  for k in alteradas]}


# --- M.3c: tabelas de resultados (as mesmas das telas «Resultados de …»), em tf na borda -------------------------
TIPOS_RESULTADO = ("vigas", "pilares", "sapatas", "blocos")


def _tf(valor):
    from estructo import unidades as un
    return None if valor is None else un.de_interna(float(valor), "forca", "tf")


def _tabela(edificio, r, tipo: str) -> tuple[tuple, list[tuple[str, dict]]]:
    """(colunas, [(id do elemento, linha como dicionário)]) da tela de resultados do tipo, com as forças em tf."""
    if tipo == "vigas":
        from estructo.vigas import processamento as pv
        colunas = pv.COLUNAS_RESULTADOS
        nomes = {p.id: p.nome for p in edificio.pavimentos}
        saida = []
        for pav_id, grelha in r.vigas.items():
            ids = {v.nome: v.viga_id for v in grelha.vigas.values()}
            for ln in pv.linhas_resultados(grelha, "tf·m", "tf"):
                saida.append((ids.get(ln[0], ""), {"Pavimento": nomes.get(pav_id, pav_id), **dict(zip(colunas, ln))}))
        return ("Pavimento", *colunas), saida
    if tipo == "pilares":
        from estructo.pilares import processamento as pp
        if r.pilares is None:
            return pp.COLUNAS, []
        colunas = tuple(c + (" (tf)" if c == "Nd máx" else " (tf·m)" if c in ("Mxd máx", "Myd máx") else "")
                        for c in pp.COLUNAS)
        saida = []
        for p in r.pilares.ordenados():
            for la in p.lances:
                ln = list(pp.linha(p, la))
                ln[3:6] = [_tf(v) for v in ln[3:6]]          # kN e kN·m → tf e tf·m (mesmo fator)
                saida.append((p.pilar_id, dict(zip(colunas, ln))))
        return colunas, saida
    if tipo == "sapatas":
        from estructo.fundacoes.sapatas import processamento as ps
        colunas = tuple("Nk máx (tf)" if c == "Nk máx" else "σ máx / σadm (kPa)" if c == "σ máx / σadm" else c
                        for c in ps.COLUNAS)
        if r.sapatas is None:
            return colunas, []
        saida = []
        for s in r.sapatas.ordenadas():
            ln = list(ps.linha(edificio, s))
            ln[3] = _tf(ln[3])
            saida.append((s.sapata_id, dict(zip(colunas, ln))))
        return colunas, saida
    from estructo.fundacoes.blocos import processamento as pb
    colunas = tuple("Nk máx (tf)" if c == "Nk máx" else "R máx / adm (kN)" if c == "R máx / adm" else c
                    for c in pb.COLUNAS)
    if r.blocos is None:
        return colunas, []
    saida = []
    for b in r.blocos.ordenados():
        ln = list(pb.linha(edificio, b))
        ln[4] = _tf(ln[4])
        saida.append((b.bloco_id, dict(zip(colunas, ln))))
    return colunas, saida


def _guardado(projeto, edificio_id: str):
    from estructo.modelo.comandos import ComandoRecusado
    e = edificio_do_projeto(projeto, edificio_id)
    guardado = _ultimo(projeto).get(e.id)
    if guardado is None:
        raise ComandoRecusado("o edifício ainda não foi processado nesta sessão (chame `processar`)")
    return e, guardado[1]


@registrar("tabela_resultados", LEITURA,
           "A tabela da tela «Resultados de …» do último `processar` (vigas, pilares, sapatas ou blocos), uma linha "
           "por seção de viga, lance de pilar, sapata ou bloco. Forças em tf e momentos em tf·m; as colunas de texto "
           "dizem a unidade no título.", {"forcas": "tf", "momentos": "tf·m", "dimensoes": "cm"})
def tabela_resultados(projeto, tipo: str, edificio_id: str = "") -> dict:
    from estructo.modelo.comandos import ComandoRecusado
    if tipo not in TIPOS_RESULTADO:
        raise ComandoRecusado(f"tipo: use {', '.join(TIPOS_RESULTADO)}")
    e, r = _guardado(projeto, edificio_id)
    colunas, linhas = _tabela(e, r, tipo)
    return {"tipo": tipo, "colunas": list(colunas), "linhas": [{"id": i, **ln} for i, ln in linhas]}


@registrar("resultado_elemento", LEITURA,
           "As linhas da tabela de resultados de UM elemento (viga, pilar, sapata ou bloco) pelo id, do último "
           "`processar`. Forças em tf e momentos em tf·m.", {"forcas": "tf", "momentos": "tf·m", "dimensoes": "cm"})
def resultado_elemento(projeto, id: str, edificio_id: str = "") -> dict:
    from estructo.modelo.comandos import ComandoRecusado
    e, r = _guardado(projeto, edificio_id)
    for tipo in TIPOS_RESULTADO:
        colunas, linhas = _tabela(e, r, tipo)
        achadas = [ln for i, ln in linhas if i == id]
        if achadas:
            return {"id": id, "tipo": tipo, "colunas": list(colunas), "linhas": achadas}
    raise ComandoRecusado(f"elemento {id} sem resultado no último processamento (ou não existe)")


# --- M.4a: detalhes e folhas (documentação pela IA) ---------------------------------------------------------------
@registrar("listar_detalhes", LEITURA,
           "Detalhes de armação do edifício (id, nome, tipo, pavimento, estado da verificação e se o cálculo mudou "
           "depois de editado: `desatualizado`).")
def listar_detalhes(projeto, edificio_id: str = "") -> list[dict]:
    e = edificio_do_projeto(projeto, edificio_id)
    nomes = {p.id: p.nome for p in e.pavimentos}
    return [{"id": d.id, "nome": d.nome, "tipo": (d.aplicacao or {}).get("tipo", d.tipo),
             "pavimento": nomes.get(d.pavimento_id, ""), "verificacao": d.verificacao, "desatualizado": d.desatualizado}
            for d in e.documentos]


@registrar("listar_folhas", LEITURA,
           "Folhas (pranchas) do edifício: id, título, conteúdo, formato, pavimento, estado, revisão, fase e o que mudou "
           "desde que os desenhos dela foram montados (`desatualizada`; vazio = em dia).")
def listar_folhas(projeto, edificio_id: str = "") -> list[dict]:
    from estructo.modelo.emissao import descricao_desatualizada
    e = edificio_do_projeto(projeto, edificio_id)
    nomes = {p.id: p.nome for p in e.pavimentos}
    return [{"id": f.id, "titulo": f.titulo, "conteudo": f.conteudo, "formato": f.formato,
             "pavimento": nomes.get(f.pavimento_id, ""), "status": f.status, "revisao": f.rotulo_revisao,
             "fase": f.fase, "desatualizada": descricao_desatualizada(f), "detalhes": sum(1 for v in e.vistas_folha if v.folha_id == f.id)} for f in e.folhas]


def _processamentos_validos(projeto, edificio) -> dict:
    """Os processamentos do último `processar` da sessão, se o modelo não mudou depois dele (D-871); senão nada, e os
    detalhes saem com a armação de partida, como o «Detalhar elementos» sem Dimensionar."""
    from estructo import processamento as prc
    guardado = _ultimo(projeto).get(edificio.id) if projeto is not None else None
    if guardado is None or guardado[0] != prc.assinaturas(edificio, projeto.criterios):
        return {}
    r = guardado[1]
    return {"pilares": r.pilares, "sapatas": r.sapatas, "blocos": r.blocos, "radiers": r.radiers, "grelhas": dict(r.vigas) or None}


@registrar("detalhar_elementos", MODELAGEM,
           "«Detalhar elementos»: gera ou refaz os detalhes de armação dos tipos pedidos (pilares, blocos, sapatas, "
           "escadas, vigas, lajes, punção, muros, cortinas), com a armação do último `processar` desta sessão quando o "
           "modelo não mudou depois dele (senão, a de partida). Detalhe editado ou verificado não é sobrescrito; "
           "detalhe que está em folha emitida não é refeito pela IA, fica marcado como desatualizado (D-871). Detalhe "
           "com armadura do TQS cuja fôrma mudou depois da importação não é refeito nem criado: fica marcado (T.9); "
           "veja manter_armadura_tqs.",
           desfaz=True)
def detalhar_elementos(edificio, tipos: list[str] | None = None):
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo.comandos import ComandoRecusado
    escolhidos = tuple(tipos) if tipos else dt.PADRAO
    estranhos = [t for t in escolhidos if t not in dt.TIPOS]
    if estranhos:
        raise ComandoRecusado(f"tipos desconhecidos: {', '.join(map(str, estranhos))} (use {', '.join(dt.TIPOS)})")
    projeto = _PROJETO.get()
    if projeto is None:
        raise ComandoRecusado("detalhar_elementos precisa do projeto da sessão")
    res = dt.detalhar(projeto, edificio, escolhidos, **_processamentos_validos(projeto, edificio))
    if res.refeitos_emitidos:                       # D-871: a IA não refaz detalhe de folha emitida
        res = dt.sem_refazer(res, list(res.refeitos_emitidos))
    return res.diferenca


@registrar("otimizar_textos_lajes", MODELAGEM,
           "PG.34: otimizar os textos das lajes (na tela, automático no «Gerar detalhamento» e no «Emitir»): as plantas de lajes que o processamento global gerou sem o arranjo fino "
           "dos textos (alguma sobreposição aceita para ganhar tempo) refeitas com o arranjo completo; sem "
           "documento_ids, todas. Planta editada à mão não é refeita; planta em folha emitida não é refeita pela IA "
           "(D-871).", desfaz=True)
def otimizar_textos_lajes(edificio, documento_ids: list[str] | None = None):
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo.comandos import ComandoRecusado
    projeto = _PROJETO.get()
    if projeto is None:
        raise ComandoRecusado("otimizar_textos_lajes precisa do projeto da sessão")
    from estructo.modelo import comandos as cm
    res = dt.otimizar_textos_lajes(projeto, edificio, set(documento_ids) if documento_ids else None)
    d = res.diferenca                               # D-871: a IA não refaz detalhe de folha emitida (fica como está)
    return cm.Diferenca(d.descricao, d.edificio_id,
                        alterados=tuple(e for e in d.alterados if e.id not in res.refeitos_emitidos))


@registrar("manter_armadura_tqs", MODELAGEM,
           "T.9: confirma que a armadura importada do TQS dos detalhes vale na fôrma nova (a fôrma mudou depois da "
           "importação): grava a fôrma de agora e tira a marca de desatualizado; o próximo detalhar_elementos põe a "
           "armadura do TQS na fôrma nova. Só detalhes que existem; o detalhe novo com a fôrma alterada (apagado ou "
           "grupo de iguais que se dividiu) não é criado pelo detalhar_elementos e só se confirma na tela, como as "
           "plantas de armação de lajes.", desfaz=True)
def manter_armadura_tqs(edificio, documento_ids: list[str]):
    from estructo.modelo.comandos import ComandoRecusado
    from estructo.tqs import forma_importada as fi
    faltam = sorted(set(documento_ids or []) - {d.id for d in edificio.documentos})
    if faltam:
        raise ComandoRecusado(f"detalhes que não existem: {', '.join(faltam)} (os pendentes se confirmam na tela)")
    dif, lajes = fi.confirmar(edificio, list(documento_ids or []))
    if lajes:
        raise ComandoRecusado("armação de lajes do TQS: confirme a fôrma nova na tela (Detalhar elementos)")
    return dif


# --- M.4b: emitir folhas (D-872) ----------------------------------------------------------------------------------
def emitir_sem_tela(projeto, edificio, folha_ids, formatos, pasta):
    """Sem tela (processo stdio): emite numa pasta nova ou vazia (nunca grava por cima de arquivo), sem as folhas de
    planta (a planta de fôrmas sai da vista da tela), e põe a lista de folhas com as revisões novas no edifício."""
    import datetime
    from pathlib import Path

    from estructo.desenho import emitir as emt
    from estructo.modelo.comandos import ComandoRecusado
    if not pasta:
        raise ComandoRecusado("pasta: diga a pasta da emissão (nova ou vazia)")
    destino = Path(pasta)
    if destino.exists() and (not destino.is_dir() or any(destino.iterdir())):
        raise ComandoRecusado("pasta: sem tela a emissão só grava numa pasta nova ou vazia")
    planta = [f.titulo for f in edificio.folhas if f.id in folha_ids and emt.e_de_planta(edificio, f)]
    if planta:
        raise ComandoRecusado("folhas de planta (" + ", ".join(planta) + ") só se emitem com o Estructo aberto")
    r = emt.emitir(projeto, edificio, list(folha_ids), str(destino), datetime.date.today().strftime("%d/%m/%Y"),
                   formatos, False, projeto.criterios_pranchas, None)
    if r.emitidas:
        edificio.folhas = r.folhas
        projeto.revisao += 1
    return r


@registrar("emitir_folhas", EMISSAO,
           "Emite as folhas em DXF e/ou PDF (revisão nova em cada folha emitida, como o Emitir da tela). Não se desfaz. "
           "Com o Estructo aberto, abre a janela Emitir com o pedido marcado e só o engenheiro emite; sem tela, só no "
           "nível Execução, numa pasta nova ou vazia e sem as folhas de planta.", desfaz=False)
def emitir_folhas(projeto, folha_ids: list[str], formatos: list[str] | None = None, pasta: str = "",
                  edificio_id: str = "") -> dict:
    from estructo.desenho import emitir as emt
    from estructo.modelo.comandos import ComandoRecusado
    e = edificio_do_projeto(projeto, edificio_id)
    ids = {f.id for f in e.folhas}
    faltam = [i for i in folha_ids or [] if i not in ids]
    if not folha_ids or faltam:
        raise ComandoRecusado("folha_ids: " + (f"não existem {', '.join(faltam)}" if faltam else "nenhuma folha"))
    formatos = list(formatos or emt.FORMATOS)
    if any(f not in emt.FORMATOS for f in formatos):
        raise ComandoRecusado(f"formatos: use {', '.join(emt.FORMATOS)}")
    r = (_EMISSOR.get() or emitir_sem_tela)(projeto, e, list(folha_ids), formatos, pasta)
    if r is None:
        raise ComandoRecusado("o engenheiro não emitiu (janela Emitir fechada sem emitir)")
    titulos = {f.id: f.titulo for f in e.folhas}
    return {"pasta": r.pasta, "arquivos": list(r.arquivos), "avisos": list(r.avisos),
            "emitidas": [titulos.get(i, i) for i in r.emitidas]}


# --- SF.4: atualizar as folhas desatualizadas -----------------------------------------------------------------------
@registrar("atualizar_folhas", EMISSAO,
           "Refaz pelo modelo de agora os desenhos das folhas desatualizadas (as de `folha_ids`; vazio = todas), como o "
           "«Atualizar folhas» da lista de emissão: a disposição, a escala e as anotações ficam, e a revisão não muda. "
           "Só com o Estructo aberto; no nível Proposta o engenheiro confirma na tela. As que ficam em "
           "`esperam_processamento` precisam do processamento global antes.")
def atualizar_folhas(projeto, folha_ids: list[str] | None = None, edificio_id: str = "") -> dict:
    from estructo.modelo.comandos import ComandoRecusado
    e = edificio_do_projeto(projeto, edificio_id)
    existentes = {f.id for f in e.folhas}
    faltam = [i for i in folha_ids or [] if i not in existentes]
    if faltam:
        raise ComandoRecusado(f"folha_ids: não existem {', '.join(faltam)}")
    ids = [f.id for f in e.folhas if f.desatualizada and (not folha_ids or f.id in folha_ids)]
    if not ids:
        return {"atualizadas": [], "esperam_processamento": []}
    atualizador = _ATUALIZADOR.get()
    if atualizador is None:
        raise ComandoRecusado("as folhas só se atualizam com o Estructo aberto (a tela desenha as plantas)")
    em_dia = atualizador(projeto, e, ids)
    if em_dia is None:
        raise ComandoRecusado("o engenheiro não aceitou atualizar as folhas")
    return {"atualizadas": list(em_dia),
            "esperam_processamento": [f.titulo for f in e.folhas if f.id in ids and f.desatualizada]}


@registrar("refazer_detalhe", MODELAGEM,
           "«Refazer pelo cálculo» de um detalhe (D-391): volta ao desenho do cálculo de agora, «Gerada», sem a marca; "
           "a edição feita à mão nele se perde (o desfazer traz de volta). Detalhe de folha emitida não é refeito pela "
           "IA (D-871): o engenheiro refaz na tela.")
def refazer_detalhe(edificio, documento_id: str):
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import verificacao as vf
    from estructo.modelo.comandos import ComandoRecusado
    projeto = _PROJETO.get()
    if projeto is None:
        raise ComandoRecusado("refazer_detalhe precisa do projeto da sessão")
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None:
        raise ComandoRecusado(f"detalhe {documento_id} não existe")
    if vf.folhas_emitidas_com(edificio, documento_id):
        raise ComandoRecusado(f"{doc.nome} está em folha emitida: a IA não muda o desenho emitido (D-871); "
                              "o engenheiro refaz na tela")
    return dt.refazer_pelo_calculo(projeto, edificio, documento_id)


# --- M.2d2: detalhes típicos da biblioteca do escritório (P.2c pela IA; envelope do ADR-0008) --------------------------
def _biblioteca_do_escritorio():
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.modelo.comandos import ComandoRecusado
    bib = dt.biblioteca_do_escritorio()
    if bib is None:
        raise ComandoRecusado("a biblioteca de detalhes típicos do escritório não está aberta (abra o Estructo; a pasta "
                              "das bibliotecas fica nas Configurações)")
    return bib


@registrar("listar_objetos_parametricos", LEITURA,
           "Objetos paramétricos de volumetria guardados no projeto e os exemplos de fábrica, com a definição que o "
           "`inserir_parametrico` recebe (parâmetros em m ou graus, com os limites).")
def listar_objetos_parametricos(projeto) -> list[dict]:
    from estructo.modelo import biblioteca_parametrica as bp
    try:
        do_projeto = bp.do_projeto(projeto)
    except bp.ArquivoInvalido:                # objeto que não lê no arquivo: a janela avisa; aqui ficam os exemplos
        do_projeto = bp.BibliotecaParametrica()
    bibliotecas = (("projeto", do_projeto), ("exemplo", bp.exemplos()))
    return [{"nome": i["definicao"]["nome"], "origem": origem, **i} for origem, b in bibliotecas
            for i in bp.dados_dos_itens(b)]


@registrar("listar_detalhes_tipicos", LEITURA,
           "Detalhes típicos da biblioteca do escritório (id, nome, categoria), com quantos estão inseridos no edifício "
           "e quantos desses mudariam com `redefinir_detalhes` (conteúdo ou nome diferente do da biblioteca).")
def listar_detalhes_tipicos(projeto, edificio_id: str = "") -> list[dict]:
    from estructo.modelo import comandos as cmd
    e = edificio_do_projeto(projeto, edificio_id)
    saida = []
    for d in _biblioteca_do_escritorio().detalhes:
        inseridos = cmd.detalhes_inseridos(e, d.id)
        saida.append({"id": d.id, "nome": d.nome, "categoria": d.categoria, "inseridos": len(inseridos),
                      "a_redefinir": sum(1 for _p, x in inseridos if cmd.diferenca_do_inserido(x, d))})
    return saida


@registrar("redefinir_detalhes", MODELAGEM,
           "Leva o conteúdo e o nome atuais de um detalhe típico da biblioteca do escritório (`detalhe_id`, de "
           "`listar_detalhes_tipicos`) aos inseridos dele no edifício: todos, ou só os `inseridos` pedidos (IDs dos "
           "desenhos). Nome do inserido (DT1…), ponto e ângulo ficam; um desfazer volta todos (P.2c).")
def redefinir_detalhes(edificio, detalhe_id: str, inseridos: list[str] | None = None):
    from estructo.modelo import comandos as cmd
    detalhe = next((d for d in _biblioteca_do_escritorio().detalhes if d.id == detalhe_id), None)
    if detalhe is None:
        raise cmd.ComandoRecusado(f"detalhe típico {detalhe_id} não existe na biblioteca do escritório")
    return cmd.redefinir_detalhes(edificio, detalhe, inseridos)


# --- BP.3: a biblioteca de perfis e materiais do escritório -------------------------------------------------------------
_GRUPO = "perfis, aços, meios de ligação ou telhas e painéis"


@contextlib.contextmanager
def _recusa_da_biblioteca():
    from estructo.modelo.comandos import ComandoRecusado
    try:
        yield
    except (ValueError, TypeError) as erro:
        raise ComandoRecusado(str(erro)) from erro


@registrar("listar_biblioteca", LEITURA,
           "Biblioteca de perfis e materiais, a de fábrica e a do escritório, com a origem de cada item e se o projeto o usa. Sem `grupo`, a contagem; "
           f"`grupo`: {_GRUPO}. Os perfis pedem `categoria` (a lista vem sem ela) ou `busca`, um trecho do nome.")
def listar_biblioteca(projeto, grupo: str = "", categoria: str = "", busca: str = "") -> dict:
    from estructo.aco import biblioteca_dados as bd
    with _recusa_da_biblioteca():
        return bd.listar(grupo, categoria, busca)


@registrar("ler_item_da_biblioteca", LEITURA,
           "Dados de um item da biblioteca, com as unidades, no formato que `criar_na_biblioteca` e `editar_na_biblioteca` recebem; no perfil, também as "
           "propriedades da seção. `tipo` só nos meios de ligação de fábrica com nome repetido (o 5.8 é parafuso e chumbador).")
def ler_item_da_biblioteca(projeto, grupo: str, nome: str, tipo: str = "") -> dict:
    from estructo.aco import biblioteca_dados as bd
    with _recusa_da_biblioteca():
        return bd.ler(grupo, nome, tipo)


_SO_COM_ACEITE = " Vale para todos os projetos e não se desfaz: fica como proposta até o engenheiro aceitar."
_DADOS = "as unidades de `ler_item_da_biblioteca` (perfis, parafusos e produtos em mm; tensões em MPa)"


@registrar("criar_na_biblioteca", BIBLIOTECA,
           f"Cria um item na biblioteca do escritório. `grupo`: {_GRUPO}. `dados`: os campos de `ler_item_da_biblioteca` de um item parecido, com nome novo."
           + _SO_COM_ACEITE, unidades={"dados": _DADOS}, desfaz=False)
def criar_na_biblioteca(projeto, grupo: str, dados: dict):
    from estructo.aco import biblioteca_dados as bd
    return bd.criar(grupo, dados)


@registrar("copiar_na_biblioteca", BIBLIOTECA,
           "Copia um item, de fábrica ou próprio, para a biblioteca do escritório. `novo_nome` vazio: o nome com um número. `mudancas`: os campos a trocar na "
           "cópia; no perfil, mudar uma medida recalcula a área e a massa. `tipo` como em `ler_item_da_biblioteca`." + _SO_COM_ACEITE, unidades={"mudancas": _DADOS}, desfaz=False)
def copiar_na_biblioteca(projeto, grupo: str, nome: str, novo_nome: str = "", mudancas: dict | None = None, tipo: str = ""):
    from estructo.aco import biblioteca_dados as bd
    return bd.copiar(grupo, nome, novo_nome, mudancas, tipo)


@registrar("editar_na_biblioteca", BIBLIOTECA,
           "Muda campos de um item do escritório. Os de fábrica não mudam, e os que o projeto aberto usa também não: copie com outro nome."
           + _SO_COM_ACEITE, unidades={"mudancas": _DADOS}, desfaz=False)
def editar_na_biblioteca(projeto, grupo: str, nome: str, mudancas: dict):
    from estructo.aco import biblioteca_dados as bd
    return bd.editar(grupo, nome, mudancas)


@registrar("apagar_da_biblioteca", BIBLIOTECA,
           "Apaga itens do escritório. O projeto que os usa guarda os valores." + _SO_COM_ACEITE, desfaz=False)
def apagar_da_biblioteca(projeto, grupo: str, nomes: list[str]):
    from estructo.aco import biblioteca_dados as bd
    return bd.apagar(grupo, nomes)


@registrar("usar_perfis_da_biblioteca", BIBLIOTECA,
           "Tira perfis de fábrica das listas de escolha (`em_uso` falso) ou os traz de volta. As peças lançadas não mudam." + _SO_COM_ACEITE, desfaz=False)
def usar_perfis_da_biblioteca(projeto, nomes: list[str], em_uso: bool = False):
    from estructo.aco import biblioteca_dados as bd
    return bd.usar_perfis(nomes, em_uso)


def como_json(valor: Any) -> Any:
    """Tuplas → listas, dataclasses → dicionários (resultado das ferramentas)."""
    if is_dataclass(valor) and not isinstance(valor, type):
        return {f.name: como_json(getattr(valor, f.name)) for f in fields(valor)}
    if isinstance(valor, dict):
        return {str(k): como_json(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [como_json(v) for v in valor]
    return valor


from estructo.aplicacao import catalogo_tekla  # noqa: E402,F401  (registra os comandos da ponte com o Tekla)
