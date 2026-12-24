"""Objetos de volumetria na interface (N.2, N.2b e N.3, PLANEJAMENTO 15.4).

Tudo o que a janela principal precisa para os sólidos de volumetria fica aqui, para a janela só ligar as pontas:
- os comandos do ribbon (BIM › Volumetria) e a dica de cada um na barra de comando;
- a criação pelos pontos clicados na planta (`criar_pela_planta`), sempre pelo comando de domínio
  `criar_volumetria` (diferença, desfazer e o caminho do MCP, PLANEJAMENTO 10.1);
- o painel Propriedades (`DESCRICAO_VOLUMETRIA` e `AtributosVolumetria`), que também altera pelo comando de domínio
  `alterar_volumetria` (`diferenca_das_alteracoes`).
Medidas no painel: cm para as dimensões (como as seções), m para a cota da base, graus para os ângulos.
"""
from __future__ import annotations

import math
from typing import Any

from estructo.modelo import volumetria as vol
from estructo.propriedades import CALCULADO, ESCOLHA, NUMERO, TEXTO, DescricaoObjeto, Propriedade

# comando da planta → id do comando no registro (ribbon, busca, repetir com Enter)
COMANDOS = {"vol_caixa": "volumetria.caixa", "vol_cilindro": "volumetria.cilindro", "vol_cone": "volumetria.cone",
            "vol_extrusao": "volumetria.extrusao", "vol_revolucao": "volumetria.revolucao",
            "vol_varredura": "volumetria.varredura", "vol_parametrico": "volumetria.parametrico",
            "vol_trelica": "volumetria.trelica"}
DICAS = {
    "vol_caixa": ("Caixa de volumetria", "clique dois cantos opostos da base, na planta ou no 3D (altura de 1 m; muda no painel)"),
    "vol_cilindro": ("Cilindro de volumetria", "clique o centro e um ponto da borda da base, na planta ou no 3D"),
    "vol_cone": ("Cone de volumetria", "clique o centro e um ponto da borda da base (o topo em ponta; o raio do topo "
                                       "muda no painel)"),
    "vol_extrusao": ("Extrusão de volumetria", "clique os vértices do contorno e Enter, na planta ou no 3D "
                                              "(dois cantos opostos e Enter: retângulo)"),
    "vol_revolucao": ("Revolução de volumetria", "clique o ponto do eixo de giro, na planta ou no 3D (o perfil muda no painel)"),
    "vol_varredura": ("Extrusão ao longo de caminho", "clique os pontos do caminho e Enter, na planta ou no 3D (seção "
                                                      "de 20 × 20 cm; muda no painel)"),
    "vol_parametrico": ("Objeto paramétrico", "clique o ponto de inserção, na planta ou no 3D (o objeto, os valores e o "
                                              "ângulo vêm da biblioteca)"),
    "vol_trelica": ("Treliça", "clique os dois apoios, na planta ou no 3D; depois defina a geometria na janela"),
}


def _opcoes(valores) -> tuple[tuple[str, Any], ...]:
    return tuple((v, v) for v in valores)


def _texto_dos_pares(pares, escala: float = 100.0) -> str:
    """[(0, 0), (0.5, 0)] → "0;0 | 50;0" (cm)."""
    fmt = lambda v: f"{round(v * escala, 4):.12g}".replace(".", ",")   # noqa: E731  (sem perder casas ao regravar)
    return " | ".join(f"{fmt(a)};{fmt(b)}" for a, b in pares)


def pares_do_texto(texto: str, escala: float = 100.0) -> list[tuple[float, float]]:
    """Inverso de `_texto_dos_pares`: "0;0 | 50;0" (cm) → [(0.0, 0.0), (0.5, 0.0)] (m). ValueError se mal escrito."""
    saida = []
    for parte in str(texto).split("|"):
        parte = parte.strip()
        if not parte:
            continue
        a, b = parte.split(";")
        saida.append((float(a.strip().replace(",", ".")) / escala, float(b.strip().replace(",", ".")) / escala))
    return saida


_NOMES_GEOMETRIA = {"largura": "Largura (x local)", "profundidade": "Profundidade (y local)", "altura": "Altura",
                    "raio": "Raio (da base, no cone)", "raio_topo": "Raio do topo (cone; 0 = ponta)"}

DESCRICAO_VOLUMETRIA = DescricaoObjeto("Volumetria", "vol_caixa", (
    Propriedade("nome", "Nome", "Identificação", TEXTO),
    Propriedade("tipo", "Sólido", "Identificação", CALCULADO, calcular=lambda o: o.get("tipo")),
    Propriedade("tamanho", "Tamanho", "Identificação", CALCULADO, calcular=lambda o: o.get("tamanho")),
    Propriedade("volume", "Volume (não estrutural)", "Identificação", CALCULADO, calcular=lambda o: o.get("volume")),
    Propriedade("objeto_parametrico", "Objeto paramétrico", "Identificação", CALCULADO,       # N.4a
                calcular=lambda o: o.get("objeto_parametrico") or "—"),
    *(Propriedade(c, r, "Geometria", NUMERO, grandeza="dimensao_secao", minimo=0.0,
                  minimo_inclusivo=c == "raio_topo", casas=1) for c, r in _NOMES_GEOMETRIA.items()),
    Propriedade("contorno_texto", "Contorno (x;y em cm, | entre vértices)", "Geometria", TEXTO, obrigatorio=False),
    Propriedade("perfil_texto", "Perfil (r;z em cm, | entre vértices)", "Geometria", TEXTO, obrigatorio=False),
    Propriedade("caminho_texto", "Caminho (x;y em cm, | entre pontos)", "Geometria", TEXTO, obrigatorio=False),   # N.2c
    Propriedade("secao_texto", "Seção (u;v em cm: u à esquerda do caminho, v para cima)", "Geometria", TEXTO,
                obrigatorio=False),
    Propriedade("operacao", "Operação", "Geometria", ESCOLHA, opcoes=_opcoes(vol.OPERACOES)),           # N.5
    Propriedade("solidos", "Sólidos de origem", "Geometria", CALCULADO, calcular=lambda o: o.get("solidos")),
    Propriedade("angulo_revolucao_graus", "Ângulo de revolução (°)", "Geometria", NUMERO, grandeza="adimensional",
                minimo=0.0, maximo=360.0, minimo_inclusivo=False, casas=1),
    Propriedade("x", "Inserção x", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("y", "Inserção y", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("cota_base", "Base acima do piso da planta", "Posição", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("angulo_graus", "Ângulo (°)", "Posição", NUMERO, grandeza="adimensional", casas=2),
    Propriedade("material", "Material de aparência", "Aparência", ESCOLHA, opcoes=_opcoes(vol.MATERIAIS_APARENCIA)),
    Propriedade("cor", "Cor (#RRGGBB; vazio = a do material)", "Aparência", TEXTO, obrigatorio=False),
    Propriedade("opacidade", "Opacidade (0 a 1)", "Aparência", NUMERO, grandeza="adimensional", minimo=0.0,
                maximo=1.0, casas=2),
    # PS.3b: enchimento da piscina (banco de alvenaria): o peso vira carga γ·altura na laje de fundo; 0 = sem carga
    Propriedade("peso_especifico", "Peso específico (carga na piscina; 0 = sem)", "Carga", NUMERO,
                grandeza="peso_especifico", minimo=0.0, casas=1),
    Propriedade("classe_ifc", "Classe IFC", "IFC", ESCOLHA, opcoes=_opcoes(vol.CLASSES_IFC_VOLUMETRIA)),
    Propriedade("atributos_texto", "Atributos (nome=valor, | entre eles)", "IFC", TEXTO, obrigatorio=False),
))

# campos que cada sólido mostra (os outros saem do painel)
CAMPOS_DO_TIPO = {
    "Caixa": {"largura", "profundidade", "altura"},
    "Cilindro": {"raio", "altura"},
    "Cone": {"raio", "raio_topo", "altura"},
    "Extrusão": {"altura", "contorno_texto"},
    "Revolução": {"perfil_texto", "angulo_revolucao_graus"},
    "Varredura": {"caminho_texto", "secao_texto"},
    vol.COMPOSTO: {"operacao", "solidos"},
}
_TEXTOS = ("contorno_texto", "perfil_texto", "caminho_texto", "secao_texto")
_GEOMETRIA = set(_NOMES_GEOMETRIA) | set(_TEXTOS) | {"angulo_revolucao_graus", "operacao", "solidos"}


def descricao_para(objetos) -> DescricaoObjeto:
    """A descrição só com os campos de geometria dos tipos escolhidos (todos do mesmo tipo: os dele)."""
    tipos = {o.tipo for o in objetos}
    mostrar = set.intersection(*(CAMPOS_DO_TIPO.get(t, set()) for t in tipos)) if tipos else set()
    props = tuple(p for p in DESCRICAO_VOLUMETRIA.propriedades if p.chave not in _GEOMETRIA or p.chave in mostrar)
    return DescricaoObjeto(DESCRICAO_VOLUMETRIA.tipo, ICONES.get(next(iter(tipos)) if len(tipos) == 1 else "",
                                                                "vol_caixa"), props)


ICONES = {"Caixa": "vol_caixa", "Cilindro": "vol_cilindro", "Cone": "vol_cone", "Extrusão": "vol_extrusao",
          "Revolução": "vol_revolucao", "Varredura": "vol_varredura", vol.PARAMETRICO: "vol_parametrico",
          vol.TRELICA: "vol_trelica",
          vol.COMPOSTO: "vol_uniao"}


class AtributosVolumetria:
    """Adaptador do painel: lê do objeto e converte unidades; `campos_do_dominio` traduz o que o painel mudou para os
    campos do `ObjetoVolumetria` (a janela aplica pelo `alterar_volumetria`)."""
    tipo_titulo = "ObjetoVolumetria"
    dominio = True                     # a janela aplica pelo comando de domínio, não campo a campo

    def __init__(self, obj: vol.ObjetoVolumetria, pavimento=None) -> None:
        self.obj, self.pavimento = obj, pavimento

    def titulos_em_uso(self) -> list[str]:
        return [o.nome for o in self.pavimento.volumetria] if self.pavimento else [self.obj.nome]

    def get(self, chave: str, padrao: Any = None) -> Any:
        o = self.obj
        if chave == "tamanho":
            return o.descricao()
        if chave == "volume":
            from estructo.geometria.volumetria import volume
            try:
                return f"{volume(o):.3f} m³".replace(".", ",")
            except (TypeError, ValueError, ZeroDivisionError):
                return "—"
        if chave == "solidos":
            return " − ".join(q.nome for q in o.operandos) if o.operacao == "Diferença" else \
                ", ".join(q.nome for q in o.operandos)
        if chave in ("x", "y"):
            return o.origem[0 if chave == "x" else 1]
        if chave == "angulo_graus":
            return math.degrees(o.angulo)
        if chave == "angulo_revolucao_graus":
            return math.degrees(o.angulo_revolucao)
        if chave == "contorno_texto":
            return _texto_dos_pares(o.contorno)
        if chave in ("perfil_texto", "caminho_texto", "secao_texto"):
            return _texto_dos_pares(getattr(o, chave.removesuffix("_texto")))
        if chave == "atributos_texto":
            return " | ".join(f"{k}={v}" for k, v in o.atributos.items())
        return getattr(o, chave, padrao)

    def __getitem__(self, chave: str) -> Any:
        return self.get(chave)

    def campos_do_dominio(self, alteracoes: dict[str, Any]) -> dict[str, Any]:
        """Campos do `ObjetoVolumetria` para o `alterar_volumetria`. ValueError com o motivo se um texto não lê."""
        o, campos = self.obj, {}
        for chave, valor in alteracoes.items():
            if chave in ("x", "y"):
                x, y = campos.get("origem", o.origem)
                campos["origem"] = (float(valor), y) if chave == "x" else (x, float(valor))
            elif chave == "angulo_graus":
                campos["angulo"] = math.radians(float(valor))
            elif chave == "angulo_revolucao_graus":
                campos["angulo_revolucao"] = math.radians(float(valor))
            elif chave in _TEXTOS:
                try:
                    campos[chave.removesuffix("_texto")] = pares_do_texto(valor)
                except ValueError as erro:
                    raise ValueError(f"{chave.removesuffix('_texto')}: escreva x;y | x;y em cm") from erro
            elif chave == "atributos_texto":
                atributos = {}
                for parte in str(valor).split("|"):
                    if not parte.strip():
                        continue
                    if "=" not in parte:
                        raise ValueError("atributos: escreva nome=valor | nome=valor")
                    k, v = parte.split("=", 1)
                    atributos[k.strip()] = v.strip()
                campos["atributos"] = atributos
            elif chave in ("tipo", "tamanho", "volume", "objeto_parametrico", "solidos"):
                continue
            else:
                campos[chave] = valor
        return campos


TIPO_DO_COMANDO = {comando: tipo for tipo, comando in ICONES.items()}     # "vol_caixa" → "Caixa"


def iniciar_no_3d(vistas, comando: str, ativa, ao_pedir) -> int:
    """N.2b: o comando da planta também corre nas vistas 3D com edifício (cliques viram pontos do sólido). `ativa`:
    se o comando continua; `ao_pedir(vista, tipo, pontos)`: cria o sólido. Devolve quantas vistas entraram."""
    n = 0
    for vista in vistas:
        if vista.cena.edificio is None:
            continue
        if not getattr(vista, "_volumetria_ligada", False):
            vista.volumetriaPedida.connect(lambda tipo, pontos, v=vista: ao_pedir(v, tipo, pontos))
            vista._volumetria_ligada = True
        vista.iniciar_volumetria(TIPO_DO_COMANDO[comando], ativa)
        n += 1
    return n


def preparar(janela, comando: str) -> bool:
    """N.4c2: antes do clique, o objeto paramétrico se escolhe na biblioteca (os outros sólidos não pedem nada).
    Devolve se o comando segue."""
    if comando != "vol_parametrico":
        return True
    if janela._planta_de_trabalho() is None and not any(v.cena.edificio is not None for v in janela._vistas_3d()):
        return True                               # sem onde clicar: a janela principal avisa, sem abrir a biblioteca
    from estructo.modelo import parametricos as pm
    from estructo_ui import volumetria_parametricos as vp
    escolha = vp.perguntar_parametrico(janela)
    pm.definir_insercao(escolha)
    return escolha is not None


def trelica_por_pontos(janela, edificio, pavimento_id: str, p0, p1, cota_base: float = 0.0):
    """N.7b: com os dois apoios clicados, abre a janela das treliças (vão e direção prontos) e devolve a diferença do
    `inserir_parametrico`; None se a janela foi cancelada. `cota_base`: a cota do clique no 3D acima do piso."""
    from estructo.modelo import parametricos as pm
    from estructo_ui import volumetria_parametricos as vp
    if pm.vao_e_angulo(p0, p1)[0] <= vol.pg.TOL:
        janela.statusBar().showMessage("Treliça: os dois apoios estão no mesmo ponto", 5000)
        return None
    escolha = vp.perguntar_parametrico(janela, (tuple(p0[:2]), tuple(p1[:2])))
    if escolha is None:
        return None
    dif = pm.inserir_parametrico(edificio, pavimento_id, escolha.definicao, p0[:2], escolha.angulo,
                                 cota_base + escolha.cota_base, escolha.valores)
    pm.lembrar_trelica(escolha)
    return dif


def trelica_pelo_3d(janela, edificio, pontos):
    achado = vol.pavimento_da_cota(edificio, float(pontos[0][2]))
    if achado is None:
        return None
    return trelica_por_pontos(janela, edificio, achado[0], pontos[0], pontos[1], float(pontos[0][2]) - achado[1])


def criar_pela_planta(edificio, pavimento_id: str, tipo: str, pontos):
    """A diferença do `criar_volumetria` com os campos dos pontos clicados, ou None se os pontos não bastam."""
    if tipo == vol.PARAMETRICO:                   # N.4c2: o objeto escolhido na biblioteca, no ponto clicado
        from estructo.modelo import parametricos as pm
        return pm.inserir_no_ponto(edificio, pavimento_id, tuple(pontos[-1]))
    campos = vol.campos_dos_pontos(tipo, pontos)
    if campos is None:
        return None
    return vol.criar_volumetria(edificio, pavimento_id, tipo, **campos)


# --- grupo do objeto paramétrico (N.4c3) -------------------------------------------------------------
def selecionar_grupo(janela) -> bool:
    """Volumetria › Selecionar grupo: a seleção leva junto os sólidos inseridos com ela (Mover, Girar, Copiar e
    Apagar da aba Modelo agem no grupo inteiro)."""
    e = janela._edificio_de_trabalho()
    if e is None or not janela._selecao_3d:
        janela.statusBar().showMessage("Selecione um sólido do objeto paramétrico", 4000)
        return False
    todos = vol.ids_do_grupo(e, janela._selecao_3d)
    janela._selecionar_do_3d(todos)
    return True


def desagrupar(janela) -> bool:
    """Volumetria › Desagrupar: os sólidos do grupo passam a ser avulsos, pelo comando de domínio."""
    from estructo.modelo.comandos import ComandoRecusado
    e = janela._edificio_de_trabalho()
    if e is None:
        return False
    try:
        dif = vol.desagrupar_volumetria(e, janela._selecao_3d)
    except ComandoRecusado as recusa:
        janela.statusBar().showMessage(f"Desagrupar: {recusa}", 5000)
        return False
    return janela._executar_dominio(dif)


# --- operações entre sólidos (N.5) ---------------------------------------------------------------------
def _solidos_escolhidos(janela) -> list[vol.ObjetoVolumetria]:
    e = janela._edificio_de_trabalho()
    return [o for p in e.pavimentos for o in p.volumetria if o.id in janela._selecao_3d] if e is not None else []


def perguntar_base(janela, objetos) -> vol.ObjetoVolumetria | None:
    """Diferença: de qual sólido os outros são tirados (a seleção não guarda a ordem dos cliques). Sugere o maior."""
    from PySide6.QtWidgets import QInputDialog

    from estructo.geometria.volumetria import volume
    ordem = sorted(objetos, key=volume, reverse=True)
    rotulos = [f"{o.nome}: {o.descricao()}" for o in ordem]
    escolha, ok = QInputDialog.getItem(janela, "Diferença", "Sólido que fica (os outros são tirados dele):", rotulos, 0,
                                       False)
    return ordem[rotulos.index(escolha)] if ok else None


def _executar_operacao(janela, rotulo: str, montar) -> bool:
    """Monta e executa o comando de domínio e deixa os sólidos que nasceram selecionados."""
    from estructo.modelo.comandos import ComandoRecusado
    try:
        dif = montar()
        feito = janela._executar_dominio(dif)
    except ComandoRecusado as recusa:
        janela.statusBar().showMessage(f"{rotulo}: {recusa}", 6000)
        return False
    if feito:
        janela._selecionar_do_3d(frozenset(x.id for x in dif.criados))
    return feito


def combinar(janela, operacao: str) -> bool:
    """Volumetria › União, Diferença e Interseção: os sólidos da seleção viram um só (`combinar_volumetria`)."""
    objetos = _solidos_escolhidos(janela)
    if len(objetos) < 2:
        janela.statusBar().showMessage(f"{operacao}: selecione dois sólidos de volumetria ou mais, da mesma planta", 5000)
        return False
    if operacao == "Diferença":
        base = perguntar_base(janela, objetos)
        if base is None:
            return False
        objetos.sort(key=lambda o: o.id != base.id)
    return _executar_operacao(janela, operacao, lambda: vol.combinar_volumetria(
        janela._edificio_de_trabalho(), [o.id for o in objetos], operacao))


def separar(janela) -> bool:
    """Volumetria › Separar: o sólido da operação volta a ser os sólidos de origem (`separar_volumetria`)."""
    objetos = _solidos_escolhidos(janela)
    if not objetos:
        janela.statusBar().showMessage("Separar: selecione um sólido de união, diferença ou interseção", 5000)
        return False
    return _executar_operacao(janela, "Separar", lambda: vol.separar_volumetria(
        janela._edificio_de_trabalho(), [o.id for o in objetos]))


ACOES = {"volumetria.selecionar_grupo": selecionar_grupo, "volumetria.desagrupar": desagrupar,
         "volumetria.uniao": lambda j: combinar(j, "União"), "volumetria.diferenca": lambda j: combinar(j, "Diferença"),
         "volumetria.intersecao": lambda j: combinar(j, "Interseção"), "volumetria.separar": separar}
