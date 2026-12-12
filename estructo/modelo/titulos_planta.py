"""G.18 e G.16: títulos de fôrma replicados em todas as plantas (pedido do Eng. Rodrigo, 05/12/2026; PLANEJAMENTO 13.4
[v0.21]). Sem Qt.

O usuário insere um título numa planta e o Estructo põe o mesmo título, na mesma posição em planta (X, Y do modelo), em
todas as plantas do edifício. O grupo (`GrupoTitulosPlanta`, guardado no edifício) é o molde; cada planta tem a sua
instância, um `DesenhoPlanta` comum com `grupo_titulo` apontando o grupo. Por ser um desenho comum da planta, a
instância já entra na seleção, nos grips, nas propriedades, no Delete, na folha de fôrmas, no DXF e no PDF.

Regras (D-1120 e D-1121, hipóteses registradas, a confirmar pelo Eng. Rodrigo):
- mover ou editar uma instância vinculada propaga ao grupo e a todas as vinculadas (é o que mantém «a mesma posição»);
- apagar uma instância apaga só ela: o pavimento entra em `apagados` e a regeneração não a recria; apagar em todos só
  pelo comando explícito `apagar_em_todos`;
- a instância desvinculada fica onde está, com o texto dela, e o grupo não a mexe mais;
- pavimento criado depois recebe as instâncias dos grupos (`completar_pavimentos`); uma instância por planta (o
  pavimento tipo com várias ocorrências é uma planta só);
- cópia de uma instância (Copiar, Colar, Matriz) vira texto solto: o grupo já tem a instância daquela planta.

Tudo passa pelos comandos de domínio (`Diferenca`, um passo de desfazer por comando, nome estável para o MCP). A
propagação entra na mesma diferença do comando do usuário (`completar_diferenca`, chamada pelo `Historico`).
"""
from __future__ import annotations

import copy
import math
import re

from estructo.modelo import elementos as el

# campos do DesenhoPlanta que a instância vinculada repete do grupo (o ponto é tratado à parte: anda pelo deslocamento)
SINCRONIZADOS = ("tipo", "texto", "altura_texto", "fonte", "negrito", "italico", "angulo", "cor", "estilo_anotacao")
TIPOS_TITULO = ("Título", "Texto")
CAMPOS = ("pavimento", "PAVIMENTO", "nivel", "escala")
TEXTO_AUTOMATICO = "PLANTA DE FÔRMAS DO PAVIMENTO {PAVIMENTO}"     # G.16: o mesmo padrão do comando Título (10/11)
AFASTAMENTO_AUTOMATICO_MM = 15.0    # G.16: mm de papel do contorno da planta até a base do título (hipótese D-1122)


# --- campos do texto ----------------------------------------------------------------------------------------------
def texto_do_nivel(cota: float) -> str:
    """«+3,00», «0,00», «−1,50» (m, duas casas, vírgula), como o símbolo de nível da planta."""
    texto = f"{abs(cota):.2f}".replace(".", ",")
    return ("+" if round(cota, 2) > 0 else "-" if round(cota, 2) < 0 else "") + texto


def resolver_campos(texto: str, pavimento, denominador: float | None = None) -> str:
    """O texto com os campos trocados pelos dados da planta: {pavimento} (nome como digitado), {PAVIMENTO} (em
    maiúsculas), {nivel} (cota do piso) e {escala} («1/50», da vista; sem escala o campo fica como está). Chave
    desconhecida fica como está (o usuário vê o que digitou)."""
    def troca(m: re.Match) -> str:
        chave = m.group(1)
        if chave == "pavimento":
            return pavimento.nome
        if chave == "PAVIMENTO":
            return pavimento.nome.upper()
        if chave == "nivel":
            return texto_do_nivel(float(pavimento.cota))
        if chave == "escala" and denominador:
            return f"1/{round(denominador)}"
        return m.group(0)
    return re.sub(r"\{(\w+)\}", troca, texto or "")


# --- consultas ----------------------------------------------------------------------------------------------------
def grupo(edificio, grupo_id: str):
    return next((g for g in getattr(edificio, "grupos_titulos", None) or () if g.id == grupo_id), None)


def instancias(edificio, grupo_id: str) -> list[tuple[object, el.DesenhoPlanta]]:
    """(pavimento, desenho) de cada instância do grupo, na ordem dos pavimentos."""
    return [(p, d) for p in edificio.pavimentos for d in p.desenhos if d.grupo_titulo == grupo_id]


def _molde(g, pontos=None) -> el.DesenhoPlanta:
    """Instância nova do grupo (vinculada, com o estilo e a posição do grupo)."""
    return el.DesenhoPlanta(g.tipo, g.nome, pontos=list(pontos if pontos is not None else g.pontos), texto=g.texto,
                            altura_texto=g.altura_texto, fonte=g.fonte, negrito=g.negrito, italico=g.italico,
                            angulo=g.angulo, cor=g.cor, estilo_anotacao=g.estilo_anotacao, grupo_titulo=g.id)


def _grupo_do_desenho(d: el.DesenhoPlanta, automatico: bool = False) -> el.GrupoTitulosPlanta:
    return el.GrupoTitulosPlanta(d.nome or d.tipo, tipo=d.tipo, texto=d.texto, pontos=list(d.pontos[:1]),
                                 altura_texto=d.altura_texto, fonte=d.fonte, negrito=d.negrito, italico=d.italico,
                                 angulo=d.angulo, cor=d.cor, estilo_anotacao=d.estilo_anotacao,
                                 automatico=automatico)


def _entrada_desenho(pav, d, indice: int):
    from estructo.modelo.comandos import Entrada
    return Entrada(d.id, "DesenhoPlanta", pav.id, indice, d)


# --- comandos de domínio ------------------------------------------------------------------------------------------
def criar_em_todos(edificio, pavimento_id: str, desenho: el.DesenhoPlanta, automatico: bool = False):
    """«titulos.criar_em_todos»: o título `desenho` (Título ou Texto, um ponto) entra na planta `pavimento_id` e, na
    mesma posição, em todas as outras plantas do edifício. Um Ctrl+Z desfaz o grupo inteiro."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    if desenho.tipo not in TIPOS_TITULO or not desenho.pontos:
        raise ComandoRecusado("o título replicado é um Título ou um Texto com um ponto")
    if not any(p.id == pavimento_id for p in edificio.pavimentos):
        raise ComandoRecusado("planta inexistente")
    g = _grupo_do_desenho(desenho, automatico)
    criados = [Entrada(g.id, "GrupoTitulosPlanta", "", len(edificio.grupos_titulos), g)]
    for pav in edificio.pavimentos:
        if pav.id == pavimento_id:
            d = copy.deepcopy(desenho)
            d.pontos, d.grupo_titulo, d.desvinculado = list(desenho.pontos[:1]), g.id, False
        else:
            d = _molde(g)
        criados.append(_entrada_desenho(pav, d, len(pav.desenhos)))
    return Diferenca(f"Título em todas as plantas ({len(criados) - 1})", edificio.id, criados=tuple(criados))


def apagar_em_todos(edificio, grupo_id: str):
    """«titulos.apagar_em_todos»: apaga o grupo e todas as instâncias dele (as desvinculadas também saem: são do
    grupo). Um Ctrl+Z volta tudo."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    g = grupo(edificio, grupo_id)
    if g is None:
        raise ComandoRecusado("título replicado inexistente")
    apagados = [Entrada(g.id, "GrupoTitulosPlanta", "", edificio.grupos_titulos.index(g), g)]
    apagados += [Entrada(d.id, "DesenhoPlanta", p.id, p.desenhos.index(d), d) for p, d in instancias(edificio, g.id)]
    return Diferenca(f"Apagar o título {g.nome} em todos os pavimentos", edificio.id, apagados=tuple(apagados))


def desvincular(edificio, desenho_id: str):
    """«titulos.desvincular»: a instância deixa de acompanhar o grupo (fica onde está, com o texto dela)."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada, localizar
    tipo, pav_id, _k, d = localizar(edificio, desenho_id)
    if tipo != "DesenhoPlanta" or not d.grupo_titulo:
        raise ComandoRecusado("o desenho não é um título replicado")
    if d.desvinculado:
        raise ComandoRecusado("o título já está desvinculado")
    depois = copy.deepcopy(d)
    depois.desvinculado = True
    return Diferenca(f"Desvincular o título {d.nome or d.tipo}", edificio.id,
                     alterados=(Entrada(d.id, "DesenhoPlanta", pav_id, antes=copy.deepcopy(d), depois=depois),))


def revincular(edificio, desenho_id: str):
    """«titulos.revincular»: a instância desvinculada volta a seguir o grupo (posição e texto do grupo)."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada, localizar
    tipo, pav_id, _k, d = localizar(edificio, desenho_id)
    g = grupo(edificio, d.grupo_titulo) if tipo == "DesenhoPlanta" else None
    if g is None or not d.desvinculado:
        raise ComandoRecusado("o desenho não é um título desvinculado")
    depois = _molde(g)
    depois.id, depois.nome = d.id, d.nome
    return Diferenca(f"Vincular o título {d.nome or d.tipo}", edificio.id,
                     alterados=(Entrada(d.id, "DesenhoPlanta", pav_id, antes=copy.deepcopy(d), depois=depois),))


def completar_pavimentos(edificio):
    """«titulos.completar»: cada grupo ganha a instância que falta nas plantas onde não foi apagada (pavimento criado
    depois do título). Vazia se nada falta."""
    from estructo.modelo.comandos import Diferenca
    criados = []
    for g in getattr(edificio, "grupos_titulos", None) or ():
        tem = {p.id for p, _d in instancias(edificio, g.id)}
        for pav in edificio.pavimentos:
            if pav.id not in tem and pav.id not in g.apagados:
                criados.append(_entrada_desenho(pav, _molde(g), len(pav.desenhos) + sum(
                    1 for e in criados if e.pavimento_id == pav.id)))
    return Diferenca("Completar os títulos das plantas", edificio.id, criados=tuple(criados))


def instancias_faltantes(edificio, pavimento) -> list[el.DesenhoPlanta]:
    """As instâncias que o pavimento `pavimento` (novo, fora do edifício ainda) recebe dos grupos do edifício."""
    tem = {d.grupo_titulo for d in pavimento.desenhos if d.grupo_titulo}
    return [_molde(g) for g in getattr(edificio, "grupos_titulos", None) or ()
            if g.id not in tem and pavimento.id not in g.apagados]


# --- G.16: o título automático do canto superior esquerdo -----------------------------------------------------------
def caixa_das_plantas(edificio) -> tuple[float, float, float, float] | None:
    """(xmin, ymin, xmax, ymax) de todos os elementos de todas as plantas (m), para o título automático ficar fora de
    todas na mesma posição."""
    from estructo import planta as pl
    # fluidez (11/12/2026): as figuras dos vizinhos (lajes e vigas esmaecidas, contornos iguais em qualquer camada que
    # não a ativa) entravam uma vez por planta vizinha; o mínimo e o máximo não dependem da ordem nem da repetição,
    # então cada pavimento vizinho entra uma vez (OBRA-7: metade da conta do título automático)
    figuras, vizinhos = [], {}
    for pav in edificio.pavimentos:
        figuras += pl.figuras_da_planta(edificio, pav.id, "Nenhum")
        for camada, viz in pl.vizinhos_do_pavimento(edificio, pav.id):
            vizinhos.setdefault(id(viz), (camada, viz))
    for camada, viz in vizinhos.values():
        figuras += pl._figuras_lajes(viz, camada) + pl._figuras_vigas_pelo_valor(viz, camada)
    xs, ys = [], []
    for f in figuras:
        for anel in f.contornos:
            xs += [q[0] for q in anel]
            ys += [q[1] for q in anel]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def topo_dos_eixos(edificio) -> float | None:
    """Maior y das pontas dos eixos de locação do edifício (m); None sem eixos."""
    ys = [q[1] for x in getattr(edificio, "eixos", None) or () for q in x.pontos]
    return max(ys) if ys else None


def criar_automatico(edificio, pavimento_id: str, denominador: float, altura_texto: float = 8.0,
                     texto: str = TEXTO_AUTOMATICO, raio_bolha_mm: float = 8.0):
    """«titulos.criar_automatico» (G.16): o título de fôrma padrão no canto superior esquerdo, acima de todas as
    plantas (e das bolhas dos eixos: a bolha de raio `raio_bolha_mm` fica além da ponta do eixo), a
    `AFASTAMENTO_AUTOMATICO_MM` de papel, alinhado à esquerda do contorno, replicado em todas. Recusa se já existe."""
    from estructo.modelo.comandos import ComandoRecusado
    if any(g.automatico for g in getattr(edificio, "grupos_titulos", None) or ()):
        raise ComandoRecusado("o título automático já existe (apague-o em todos os pavimentos para recriar)")
    caixa = caixa_das_plantas(edificio)
    if caixa is None:
        raise ComandoRecusado("nenhum elemento nas plantas para posicionar o título")
    xmin, _ymin, _xmax, ymax = caixa
    m_por_mm = denominador / 1000.0
    topo = ymax
    eixos = topo_dos_eixos(edificio)
    if eixos is not None:
        topo = max(topo, eixos + 2 * raio_bolha_mm * m_por_mm)
    d = el.DesenhoPlanta("Título", "Título da planta", pontos=[(xmin, topo + AFASTAMENTO_AUTOMATICO_MM * m_por_mm)],
                         texto=texto, altura_texto=altura_texto)
    return criar_em_todos(edificio, pavimento_id, d, automatico=True)


# --- propagação (chamada pelo Historico na mesma diferença) ----------------------------------------------------------
def _mudou_estilo(antes, depois) -> dict:
    return {c: getattr(depois, c) for c in SINCRONIZADOS if getattr(antes, c) != getattr(depois, c)}


def completar_diferenca(edificio, dif):
    """O edifício já está com `dif` aplicada (chamada pelo `Historico.executar` dentro do bloco com rollback, antes da
    conferência de erros). Acrescenta à diferença (e aplica, só por setattr: o rollback guarda os valores) o que o
    grupo precisa:
    - instância vinculada movida ou editada: o grupo e as outras vinculadas recebem o mesmo deslocamento e os mesmos
      campos (D-1120);
    - instância apagada sem o grupo: o pavimento entra em `apagados` do grupo (a regeneração não a recria, D-1121);
    - instância criada numa planta que já tem a do grupo (cópia, colar, matriz) ou de grupo que não existe: vira
      texto solto."""
    from estructo.modelo.comandos import Diferenca, Entrada
    grupos = {g.id: g for g in getattr(edificio, "grupos_titulos", None) or ()}
    if not grupos and not any(getattr(e.objeto, "grupo_titulo", "") for e in dif.criados):
        return dif
    tocados = {e.id for e in (*dif.criados, *dif.alterados, *dif.apagados)}
    alterados = list(dif.alterados)
    posicao = {e.id: k for k, e in enumerate(alterados)}
    grupos_apagados = {e.id for e in dif.apagados if e.tipo == "GrupoTitulosPlanta"}
    mudou = False

    def alterar(obj, pav_id: str, tipo: str, mudar) -> None:
        nonlocal mudou
        antes = alterados[posicao[obj.id]].antes if obj.id in posicao else copy.deepcopy(obj)
        mudar(obj)
        entrada = Entrada(obj.id, tipo, pav_id, antes=antes, depois=copy.deepcopy(obj))
        if obj.id in posicao:
            alterados[posicao[obj.id]] = entrada
        else:
            posicao[obj.id] = len(alterados)
            alterados.append(entrada)
        mudou = True

    # cópias e órfãs viram texto solto
    for e in dif.criados:
        d = e.objeto
        if e.tipo != "DesenhoPlanta" or not getattr(d, "grupo_titulo", ""):
            continue
        pav = next((p for p in edificio.pavimentos if p.id == e.pavimento_id), None)
        if d.grupo_titulo not in grupos or pav is None or any(
                x is not d and x.grupo_titulo == d.grupo_titulo for x in pav.desenhos):
            d.grupo_titulo, d.desvinculado = "", False      # o objeto criado ainda não está em outra ação
            mudou = True
    # instâncias apagadas: o pavimento fica lembrado no grupo
    for e in dif.apagados:
        d = e.objeto
        if e.tipo != "DesenhoPlanta" or not getattr(d, "grupo_titulo", ""):
            continue
        g = grupos.get(d.grupo_titulo)
        if g is None or g.id in grupos_apagados or e.pavimento_id in g.apagados:
            continue
        alterar(g, "", "GrupoTitulosPlanta", lambda x, p=e.pavimento_id: setattr(x, "apagados", [*x.apagados, p]))
    # instância vinculada movida ou editada: o grupo e as outras vinculadas acompanham
    for e in list(dif.alterados):
        if e.tipo != "DesenhoPlanta" or not getattr(e.depois, "grupo_titulo", ""):
            continue
        antes, depois = e.antes, e.depois
        g = grupos.get(depois.grupo_titulo)
        if g is None or depois.desvinculado or antes.desvinculado or antes.grupo_titulo != depois.grupo_titulo:
            continue
        campos = _mudou_estilo(antes, depois)
        dx = dy = 0.0
        if antes.pontos and depois.pontos:
            dx, dy = depois.pontos[0][0] - antes.pontos[0][0], depois.pontos[0][1] - antes.pontos[0][1]
        if not campos and math.hypot(dx, dy) <= 1e-12:
            continue

        def mudar(x, campos=campos, dx=dx, dy=dy):
            for c, v in campos.items():
                setattr(x, c, copy.deepcopy(v))
            if x.pontos and (dx or dy):
                x.pontos = [(q[0] + dx, q[1] + dy) for q in x.pontos]
        alterar(g, "", "GrupoTitulosPlanta", mudar)
        for pav, outra in instancias(edificio, g.id):
            if outra.id == depois.id or outra.desvinculado or outra.id in tocados:
                continue
            alterar(outra, pav.id, "DesenhoPlanta", mudar)
    if not mudou:
        return dif
    return Diferenca(dif.descricao, dif.edificio_id, criados=dif.criados, alterados=tuple(alterados),
                     apagados=dif.apagados)


# --- validação -------------------------------------------------------------------------------------------------------
def validar_grupos(edificio, base: str) -> list:
    """Grupo com tipo de título, um ponto finito e texto; instância apontando grupo que não existe é aviso (vira texto
    solto ao ser copiada)."""
    from estructo.modelo import AVISO, ERRO, Problema
    p = []
    ids = set()
    for k, g in enumerate(getattr(edificio, "grupos_titulos", None) or ()):
        caminho = f"{base}.grupos_titulos[{k}]"
        ids.add(g.id)
        if g.tipo not in TIPOS_TITULO:
            p.append(Problema(ERRO, f"{caminho}.tipo", f"Título replicado {g.nome}: tipo desconhecido ({g.tipo})."))
        if (not isinstance(g.pontos, list) or len(g.pontos) != 1 or not all(
                isinstance(q, tuple) and len(q) == 2 and all(isinstance(c, (int, float)) and math.isfinite(c)
                                                            for c in q) for q in g.pontos)):
            p.append(Problema(ERRO, f"{caminho}.pontos", f"Título replicado {g.nome}: posição inválida."))
        if not isinstance(g.texto, str):
            p.append(Problema(ERRO, f"{caminho}.texto", f"Título replicado {g.nome}: texto inválido."))
    for pav in edificio.pavimentos:
        for d in pav.desenhos:
            if d.grupo_titulo and d.grupo_titulo not in ids:
                p.append(Problema(AVISO, f"{base}.pavimentos", f"{d.nome or d.tipo} ({pav.nome}): o título replicado "
                                  "de origem não existe mais; fica como texto solto."))
    return p
