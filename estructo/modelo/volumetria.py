"""Objetos de volumetria (N.1, PLANEJAMENTO 15.4, pedido de 10/11/2026 15h06). Sem Qt e sem cálculo estrutural.

Sólidos 3D **sem caráter estrutural**, só de volumetria, para o IFC e a compatibilização. Um tipo próprio do modelo,
separado de pilar, viga e laje: não entra na análise, nas cargas, no dimensionamento, nos quantitativos estruturais
nem na consistência estrutural; não apoia e não é apoiado. Fica na planta (o andar do IFC), como as vigas.

Convenções (hipóteses DUVIDAS D-100, até a conferência com o EAG do TQS):
- `origem` (m, planta) é o ponto de inserção: o centro da base na caixa, no cilindro e no cone; a origem do sistema
  local do contorno na extrusão; o ponto do eixo vertical de giro na revolução.
- `angulo` (rad, anti-horário) gira o sistema local em volta do eixo vertical que passa na origem.
- `cota_base` (m) é medida a partir do piso estrutural da planta (cota do pavimento); positiva para cima.
- Caixa: `largura` no x local, `profundidade` no y local, `altura` em z.
- Cilindro: `raio` e `altura`. Cone: `raio` (base), `raio_topo` (0 = cone com ponta; maior que zero = tronco) e
  `altura`.
- Extrusão: `contorno` em coordenadas locais (m), extrudado na vertical por `altura`.
- Revolução: `perfil` em pares (r, z) no plano vertical local x–z (r ≥ 0 é a distância ao eixo, z acima da base),
  girado de 0 até `angulo_revolucao` (rad, anti-horário, a partir do x local) em volta do eixo vertical.
- Varredura (extrusão ao longo de caminho, N.2c, D-106): `secao` em pares (u, v) andando pelo `caminho`, polilinha
  aberta em planta no sistema local; u fica à esquerda do sentido do caminho e v para cima a partir da base. Nas dobras
  a seção é cortada no plano da bissetriz (meia-esquadria); nas pontas, no plano perpendicular ao trecho.
  `em_pe` (MET.33b) põe o caminho no plano vertical local x–z: o u sobe e o v vai para −y.
- Composto (N.5, ADR-0020): `operacao` (união, diferença ou interseção) entre os `operandos`, sólidos guardados inteiros
  no sistema local do composto. A diferença é o primeiro menos os demais. Um operando pode ser outro composto. Nasce de
  `combinar_volumetria` e volta a ser os sólidos de origem com `separar_volumetria`.
- Pavimento-tipo: o objeto repete em cada ocorrência da planta, como os elementos dela.

Classe IFC (PLANEJAMENTO 15.4, D-09 do PLANEJAMENTO em proposta): `IfcBuildingElementProxy` por padrão, com escolha
entre as classes não estruturais; nunca uma classe estrutural.

Comandos de domínio com nome estável e parâmetros serializáveis (PLANEJAMENTO 10.1): `criar_volumetria`,
`alterar_volumetria` e `apagar_volumetria` montam a `Diferenca`; quem aplica é o `Historico`, como em todo comando.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, fields
from typing import Any

from estructo.geometria import poligonos as pg


def _novo_id() -> str:
    from estructo.modelo.ids import novo_id
    return novo_id()


TIPOS_VOLUMETRIA = ("Caixa", "Cilindro", "Cone", "Extrusão", "Revolução", "Varredura")
COMPOSTO = "Composto"                      # N.5: nasce de outros sólidos, não de cliques; por isso fora da lista acima
OPERACOES = ("União", "Diferença", "Interseção")
MAXIMO_NIVEIS = 20                         # composto dentro de composto

# Material de aparência → cor padrão (#RRGGBB). Só aparência: nenhum peso, nenhuma propriedade mecânica.
MATERIAIS_APARENCIA = {
    "Genérico": "#B8B8B8", "Concreto": "#A9A9A4", "Alvenaria": "#C1765B", "Vidro": "#9FD3E6", "Metal": "#8C96A0",
    "Madeira": "#B08455", "Solo": "#8B6B47", "Água": "#5DA9E9", "Vegetação": "#6FA86A",
}

# Classes IFC4 não estruturais aceitas (D-100); a lista definitiva sai do ADR do perfil IFC (G03).
CLASSE_IFC_PADRAO = "IfcBuildingElementProxy"
CLASSES_IFC_VOLUMETRIA = (CLASSE_IFC_PADRAO, "IfcFurnishingElement", "IfcCovering", "IfcRailing",
                          "IfcDistributionElement", "IfcGeographicElement", "IfcTransportElement")
# Classes que fingiriam elemento estrutural: recusadas com mensagem própria (15.4: "nada sai como IfcBeam...").
CLASSES_IFC_ESTRUTURAIS = ("IfcBeam", "IfcColumn", "IfcSlab", "IfcWall", "IfcWallStandardCase", "IfcFooting",
                           "IfcPile", "IfcMember", "IfcPlate", "IfcRamp", "IfcRoof", "IfcStair")

PREFIXO_NOME = "VOL"
ANGULO_COMPLETO = 2 * math.pi


@dataclass
class ObjetoVolumetria:
    """Sólido de volumetria (N.1). Medidas em m e rad (ADR-0001)."""
    nome: str = "VOL1"
    id: str = field(default_factory=_novo_id)
    tipo: str = TIPOS_VOLUMETRIA[0]
    origem: tuple[float, float] = (0.0, 0.0)
    cota_base: float = 0.0
    angulo: float = 0.0
    largura: float = 1.0                  # Caixa
    profundidade: float = 1.0             # Caixa
    altura: float = 1.0                   # Caixa, Cilindro, Cone, Extrusão
    raio: float = 0.5                     # Cilindro; Cone: raio da base
    raio_topo: float = 0.0                # Cone
    contorno: list[tuple[float, float]] = field(default_factory=list)   # Extrusão, local
    perfil: list[tuple[float, float]] = field(default_factory=list)     # Revolução, (r, z)
    angulo_revolucao: float = ANGULO_COMPLETO                           # Revolução
    caminho: list[tuple[float, float]] = field(default_factory=list)    # Varredura, local (polilinha aberta)
    secao: list[tuple[float, float]] = field(default_factory=list)      # Varredura, (u, v)
    em_pe: bool = False                   # Varredura (MET.33b): o caminho fica no plano x–z local, o u para cima e o v para −y
    operacao: str = ""                    # Composto: uma de OPERACOES
    operandos: list["ObjetoVolumetria"] = field(default_factory=list)   # Composto, em coordenadas locais
    material: str = "Genérico"
    cor: str = ""                         # "" = a cor do material
    opacidade: float = 1.0                # 0 transparente a 1 opaco
    classe_ifc: str = CLASSE_IFC_PADRAO
    atributos: dict[str, str] = field(default_factory=dict)   # vão para um Pset próprio no IFC (N.6)
    grupo: str = ""                       # N.4a: sólidos inseridos juntos por um objeto paramétrico
    objeto_parametrico: str = ""          # N.4a: nome da definição que o criou ("" = sólido avulso)
    # PS.3 (pedido de 28/11/2026): enchimento da piscina (banco de alvenaria): kN/m³; 0 = sem peso. Só a piscina
    # usa (carga na laje de fundo sob o sólido); o resto do programa continua sem peso para a volumetria
    peso_especifico: float = 0.0
    revisao: int = 0

    def cor_efetiva(self) -> str:
        return self.cor or MATERIAIS_APARENCIA.get(self.material, MATERIAIS_APARENCIA["Genérico"])

    def descricao(self) -> str:
        """Texto curto do tamanho, em cm, para a árvore e o painel: "Caixa 120×80×300"."""
        cm = lambda v: f"{v * 100:.1f}".rstrip("0").rstrip(".").replace(".", ",")   # noqa: E731
        if self.tipo == "Caixa":
            return f"Caixa {cm(self.largura)}×{cm(self.profundidade)}×{cm(self.altura)}"
        if self.tipo == "Cilindro":
            return f"Cilindro Ø{cm(2 * self.raio)}×{cm(self.altura)}"
        if self.tipo == "Cone":
            return f"Cone Ø{cm(2 * self.raio)}/Ø{cm(2 * self.raio_topo)}×{cm(self.altura)}"
        if self.tipo == "Extrusão":
            return f"Extrusão {len(self.contorno)} vértices×{cm(self.altura)}"
        if self.tipo == "Varredura":
            comprimento = pg.comprimento(self.caminho) if _pares(self.caminho) else 0.0
            return f"Varredura {cm(comprimento)} ({len(self.secao)} vértices)"
        if self.tipo == COMPOSTO:
            return f"{self.operacao} de {len(self.operandos)} sólidos"
        return f"Revolução {math.degrees(self.angulo_revolucao):.0f}°"


# --- leitura do arquivo -----------------------------------------------------------------------
def construir_volumetria(dados: dict[str, Any], construir) -> ObjetoVolumetria:
    """`construir(classe, dados, caminho)` é o construtor estrito do formato. Pares do JSON (listas) viram tuplas."""
    if not isinstance(dados, dict):
        return construir(ObjetoVolumetria, dados, "volumetria")
    bruto = dict(dados)
    if isinstance(bruto.get("origem"), list) and len(bruto["origem"]) == 2:
        bruto["origem"] = tuple(bruto["origem"])
    for campo in ("contorno", "perfil", "caminho", "secao"):
        if isinstance(bruto.get(campo), list):
            try:
                bruto[campo] = pg.normalizar(bruto[campo])
            except (TypeError, ValueError, IndexError):
                pass                                # a validação acusa
    if isinstance(bruto.get("operandos"), list):        # N.5
        bruto["operandos"] = [construir_volumetria(o, construir) for o in bruto["operandos"]]
    return construir(ObjetoVolumetria, bruto, "volumetria")


# --- validação --------------------------------------------------------------------------------
def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def _cor_valida(c: Any) -> bool:
    return isinstance(c, str) and len(c) == 7 and c[0] == "#" and all(x in "0123456789abcdefABCDEF" for x in c[1:])


def _pares(pontos: Any) -> bool:
    return isinstance(pontos, list) and all(isinstance(q, tuple) and len(q) == 2 and all(_finito(c) for c in q)
                                            for q in pontos)


CAMPOS_POR_TIPO = {
    "Caixa": ("largura", "profundidade", "altura"),
    "Cilindro": ("raio", "altura"),
    "Cone": ("raio", "altura"),
    "Extrusão": ("altura",),
    "Revolução": (),
    "Varredura": (),
    COMPOSTO: (),
}
DOBRA_MAXIMA = math.radians(179.0)    # Varredura: dobra maior que isto é volta (a esquadria iria ao infinito, D-106)


def problemas_varredura(caminho, secao) -> list[tuple[str, str]]:
    """Caminho: polilinha aberta sem trecho nulo, sem voltar e sem se cruzar, dobras até 179°. Seção: polígono
    simples. Junta: em cada trecho, a reta paralela na distância u (u da seção) fica com comprimento positivo,
    Lᵢ − u·(tg(φᵢ/2) + tg(φᵢ₊₁/2)) > 0 (φ a dobra com sinal, à esquerda positiva; nas pontas φ = 0); é linear em u,
    então basta conferir o menor e o maior u da seção."""
    p: list[tuple[str, str]] = []
    if not _pares(caminho) or len(caminho) < 2:
        p.append(("caminho", "o caminho precisa de dois pontos ou mais."))
    else:
        p.extend(("caminho", f"caminho: {m.replace('eixo', 'caminho')}") for m in pg.problemas_polilinha(caminho))
    if not _pares(secao) or len(secao) < 3:
        p.append(("secao", "a seção precisa de três vértices ou mais."))
    else:
        p.extend(("secao", f"seção: {m}") for m in pg.problemas_poligono(secao))
    if p:
        return p
    dobras = dobras_do_caminho(caminho)
    if any(abs(f) > DOBRA_MAXIMA for f in dobras):
        return [("caminho", "o caminho não pode dobrar mais de 179° (volta sobre si).")]
    tg = [0.0, *(math.tan(f / 2) for f in dobras), 0.0]
    us = [u for u, _ in secao]
    for i, (a, b) in enumerate(zip(caminho, caminho[1:])):
        L = math.dist(a, b)
        if any(L - u * (tg[i] + tg[i + 1]) <= pg.TOL for u in (min(us), max(us))):
            return [("secao", f"a seção é larga demais para a dobra no trecho {i + 1} do caminho (as juntas se "
                              "cruzam).")]
    from estructo.geometria.volumetria import anel_da_varredura
    if pg.problemas_poligono(anel_da_varredura(caminho, secao)):     # trechos longe no caminho, perto na faixa
        return [("secao", "a faixa da seção se sobrepõe ao longo do caminho (o sólido passaria por dentro de si).")]
    return []


def dobras_do_caminho(caminho) -> list[float]:
    """Ângulo de cada dobra interna do caminho (rad, à esquerda positivo, entre −π e π)."""
    saida = []
    for a, b, c in zip(caminho, caminho[1:], caminho[2:]):
        a1 = math.atan2(b[1] - a[1], b[0] - a[0])
        a2 = math.atan2(c[1] - b[1], c[0] - b[0])
        saida.append((a2 - a1 + math.pi) % (2 * math.pi) - math.pi)
    return saida


def _niveis(obj: ObjetoVolumetria) -> int:
    return 1 + max((_niveis(o) for o in obj.operandos if isinstance(o, ObjetoVolumetria)), default=0)


def _problemas_composto(obj: ObjetoVolumetria) -> list[tuple[str, str]]:
    if obj.operacao not in OPERACOES:
        return [("operacao", f"operação desconhecida ({obj.operacao or 'vazia'}): união, diferença ou interseção.")]
    ops = obj.operandos
    if not (isinstance(ops, list) and len(ops) >= 2 and all(isinstance(o, ObjetoVolumetria) for o in ops)):
        return [("operandos", "o composto precisa de dois sólidos ou mais (nasce de `combinar_volumetria`).")]
    if _niveis(obj) > MAXIMO_NIVEIS:
        return [("operandos", f"operações demais uma dentro da outra (máximo {MAXIMO_NIVEIS}).")]
    p = [("operandos", f"{o.nome}: {m}") for o in ops for _, m in problemas_volumetria(o)]
    if p:
        return p
    from estructo.geometria import booleanas
    try:
        booleanas.malha_local(obj)
    except ValueError as erro:
        return [("operacao", f"{erro}.")]
    return []


def problemas_volumetria(obj: ObjetoVolumetria) -> list[tuple[str, str]]:
    """(campo, mensagem) de cada problema; vazio = válido."""
    p: list[tuple[str, str]] = []
    if not isinstance(obj.nome, str) or not obj.nome.strip():
        p.append(("nome", "o nome não pode ficar vazio."))
    for campo in ("grupo", "objeto_parametrico"):                 # N.4a
        if not isinstance(getattr(obj, campo), str):
            p.append((campo, f"{campo} deve ser texto."))
    if not (_finito(obj.peso_especifico) and obj.peso_especifico >= 0):      # PS.3
        p.append(("peso_especifico", "peso específico deve ser zero (sem peso) ou positivo."))
    if obj.tipo not in CAMPOS_POR_TIPO:
        return p + [("tipo", f"tipo de sólido desconhecido ({obj.tipo}).")]
    if not (isinstance(obj.origem, tuple) and len(obj.origem) == 2 and all(_finito(c) for c in obj.origem)):
        p.append(("origem", "ponto de inserção inválido."))
    for campo in ("cota_base", "angulo"):
        if not _finito(getattr(obj, campo)):
            p.append((campo, f"{campo} deve ser número."))
    for campo in CAMPOS_POR_TIPO[obj.tipo]:
        if not _positivo(getattr(obj, campo)):
            p.append((campo, f"{campo} deve ser positivo."))
    if obj.tipo == "Cone" and not (_finito(obj.raio_topo) and obj.raio_topo >= 0):
        p.append(("raio_topo", "o raio do topo não pode ser negativo."))
    if obj.tipo == "Extrusão":
        if not _pares(obj.contorno) or len(obj.contorno) < 3:
            p.append(("contorno", "o contorno precisa de três vértices ou mais."))
        else:
            p.extend(("contorno", f"contorno: {m}") for m in pg.problemas_poligono(obj.contorno))
    if obj.tipo == "Revolução":
        if not _pares(obj.perfil) or len(obj.perfil) < 3:
            p.append(("perfil", "o perfil precisa de três vértices ou mais."))
        elif any(r < -pg.TOL for r, _ in obj.perfil):
            p.append(("perfil", "o perfil não pode passar para o outro lado do eixo (r negativo)."))
        else:
            p.extend(("perfil", f"perfil: {m}") for m in pg.problemas_poligono(obj.perfil))
        if not (_finito(obj.angulo_revolucao) and 0 < obj.angulo_revolucao <= ANGULO_COMPLETO + 1e-12):
            p.append(("angulo_revolucao", "o ângulo de revolução deve ficar entre 0 e 360°."))
    if not isinstance(obj.em_pe, bool):
        p.append(("em_pe", "em_pe deve ser verdadeiro ou falso."))
    if obj.tipo == "Varredura":
        p.extend(problemas_varredura(obj.caminho, obj.secao))
    if obj.tipo == COMPOSTO:
        p.extend(_problemas_composto(obj))
    if obj.material not in MATERIAIS_APARENCIA:
        p.append(("material", f"material de aparência desconhecido ({obj.material})."))
    if not (obj.cor == "" or _cor_valida(obj.cor)):
        p.append(("cor", "a cor deve ser #RRGGBB ou vazia (cor do material)."))
    if not (_finito(obj.opacidade) and 0.0 <= obj.opacidade <= 1.0):
        p.append(("opacidade", "a opacidade deve ficar entre 0 e 1."))
    if obj.classe_ifc in CLASSES_IFC_ESTRUTURAIS:
        p.append(("classe_ifc", f"{obj.classe_ifc} é classe estrutural; o objeto de volumetria não finge elemento "
                                "estrutural (escolha uma classe não estrutural)."))
    elif obj.classe_ifc not in CLASSES_IFC_VOLUMETRIA:
        p.append(("classe_ifc", f"classe IFC fora da lista aceita ({obj.classe_ifc})."))
    if not (isinstance(obj.atributos, dict) and all(isinstance(k, str) and k.strip() and isinstance(v, str)
                                                    for k, v in obj.atributos.items())):
        p.append(("atributos", "atributos: nome preenchido e valor em texto."))
    return p


def validar_volumetria(obj: ObjetoVolumetria, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    rotulo = obj.nome if isinstance(obj.nome, str) and obj.nome else "objeto de volumetria"
    return [Problema(ERRO, f"{base}.{campo}", f"{rotulo}: {msg}") for campo, msg in problemas_volumetria(obj)]


# --- criação pelos pontos clicados na planta (N.2) ----------------------------------------------
ALTURA_PADRAO = 1.0           # m: altura do sólido criado pela planta (hipótese D-102; muda no painel)
PERFIL_PADRAO = [(0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0)]   # revolução: o cilindro Ø100 × 100 (D-102)
SECAO_PADRAO = [(-0.1, 0.0), (0.1, 0.0), (0.1, 0.2), (-0.1, 0.2)]   # varredura: 20 × 20 cm centrada (D-108)
CLIQUES = {"Caixa": 2, "Cilindro": 2, "Cone": 2, "Extrusão": 3, "Revolução": 1, "Varredura": 2}   # mínimo de pontos
ATE_O_ENTER = ("Extrusão", "Varredura")    # tipos que pedem pontos até o Enter (os outros fecham no último clique)
PARAMETRICO = "Paramétrico"                # N.4c2: o clique insere o objeto escolhido na biblioteca (vários sólidos)
CLIQUES[PARAMETRICO] = 1
TRELICA = "Treliça"                        # N.7b: os dois apoios primeiro, depois a janela com a geometria
CLIQUES[TRELICA] = 2


def campos_dos_pontos(tipo: str, pontos) -> dict[str, Any] | None:
    """Campos do sólido a partir dos pontos clicados (m, planta); None se ainda não dá um sólido.
    Caixa: dois cantos opostos (lados nos eixos x e y). Cilindro e cone: o centro e um ponto da borda da base.
    Extrusão: os vértices do contorno (a origem fica no primeiro). Revolução: o ponto do eixo e o perfil padrão.
    Varredura (N.4c1): os pontos do caminho (a origem fica no primeiro) e a seção padrão."""
    pts = [(float(p[0]), float(p[1])) for p in pontos]
    if tipo not in CLIQUES or tipo in (PARAMETRICO, TRELICA) or len(pts) < CLIQUES[tipo]:
        return None
    if tipo == "Caixa":
        (x0, y0), (x1, y1) = pts[:2]
        if abs(x1 - x0) <= pg.TOL or abs(y1 - y0) <= pg.TOL:
            return None
        return {"origem": ((x0 + x1) / 2, (y0 + y1) / 2), "largura": abs(x1 - x0), "profundidade": abs(y1 - y0),
                "altura": ALTURA_PADRAO}
    if tipo in ("Cilindro", "Cone"):
        r = math.dist(pts[0], pts[1])
        if r <= pg.TOL:
            return None
        return {"origem": pts[0], "raio": r, "altura": ALTURA_PADRAO}
    if tipo == "Extrusão":
        ox, oy = pts[0]
        contorno = [(x - ox, y - oy) for x, y in pts]
        if pg.problemas_poligono(contorno):
            return None
        return {"origem": pts[0], "contorno": contorno, "altura": ALTURA_PADRAO}
    if tipo == "Varredura":
        ox, oy = pts[0]
        caminho = [(x - ox, y - oy) for x, y in pts]
        if problemas_varredura(caminho, SECAO_PADRAO):
            return None
        return {"origem": pts[0], "caminho": caminho, "secao": list(SECAO_PADRAO)}
    return {"origem": pts[0], "perfil": list(PERFIL_PADRAO)}


def objetos_dos_pontos(tipo: str, pontos) -> list[ObjetoVolumetria]:
    """Os sólidos que o clique cria (prévia): o do tipo, ou os do objeto paramétrico escolhido (N.4c2) no último
    ponto."""
    if tipo == PARAMETRICO:
        from estructo.modelo import parametricos as pm
        return pm.objetos_da_insercao(pontos[-1]) if pontos else []
    if tipo == TRELICA:
        from estructo.modelo import parametricos as pm
        return pm.trelica_entre_pontos(pontos[0], pontos[1]) if len(pontos) > 1 else []
    obj = objeto_dos_pontos(tipo, pontos)
    return [obj] if obj is not None else []


def objeto_dos_pontos(tipo: str, pontos, nome: str = "") -> ObjetoVolumetria | None:
    """O sólido provisório (prévia) ou o que o clique cria; None se os pontos ainda não bastam."""
    campos = campos_dos_pontos(tipo, pontos)
    if campos is None:
        return None
    return ObjetoVolumetria(nome=nome or "VOL", tipo=tipo, **campos)


# --- criação pelo 3D (N.2b, D-103) -----------------------------------------------------------
TOL_COTA = 1e-6          # m (relativa acima de 1 m): o ponto clicado no piso conta como do pavimento desse piso;
                         # o picking do VTK vem em float32 (erro relativo ~6e-8), a tolerância cobre com folga
ANGULO_RASANTE_MIN = math.radians(1.0)   # raio quase paralelo ao plano: o ponto iria para o horizonte, recusa


def pavimento_da_cota(edificio, z: float) -> tuple[str, float] | None:
    """(id do pavimento, cota do piso da ocorrência) do ponto na cota z: a ocorrência mais alta com o piso até z
    (pavimento-tipo: a ocorrência clicada; o sólido vale em todas, D-103). Abaixo do edifício: o mais baixo."""
    ocorrencias = edificio.instancias()
    if not ocorrencias or not math.isfinite(z):
        return None
    tol = TOL_COTA * max(1.0, abs(z))
    abaixo = [i for i in ocorrencias if i.cota <= z + tol]
    escolhida = max(abaixo, key=lambda i: i.cota) if abaixo else min(ocorrencias, key=lambda i: i.cota)
    return escolhida.pavimento_id, escolhida.cota


def ponto_no_plano_horizontal(origem, direcao, z: float) -> tuple[float, float] | None:
    """Interseção do raio origem + t·direção (t ≥ 0: à frente da câmera) com o plano horizontal na cota z (geometria
    analítica: t = (z − z₀)/dz). None se o plano fica atrás da origem ou se o raio é rasante (menos de 1° com o plano,
    o ponto iria para o horizonte)."""
    ox, oy, oz = (float(c) for c in origem)
    dx, dy, dz = (float(c) for c in direcao)
    norma = math.sqrt(dx * dx + dy * dy + dz * dz)
    if norma <= 0.0 or abs(dz) / norma < math.sin(ANGULO_RASANTE_MIN):
        return None
    t = (z - oz) / dz
    if t < 0.0:
        return None
    return ox + t * dx, oy + t * dy


def campos_do_3d(edificio, tipo: str, pontos3d) -> tuple[str, dict[str, Any]] | None:
    """(pavimento, campos) do sólido pelos pontos clicados no 3D (m, absolutos). O 1º ponto dá o pavimento e a cota
    da base; os pontos valem em planta (x, y), como os da planta (`campos_dos_pontos`). None se ainda não bastam."""
    pts = [tuple(float(c) for c in p) for p in pontos3d]
    if not pts:
        return None
    achado = pavimento_da_cota(edificio, pts[0][2])
    campos = campos_dos_pontos(tipo, [(x, y) for x, y, _ in pts])
    if achado is None or campos is None:
        return None
    pav_id, cota_piso = achado
    campos["cota_base"] = pts[0][2] - cota_piso
    return pav_id, campos


def objetos_do_3d(edificio, tipo: str, pontos3d) -> tuple[str, list[ObjetoVolumetria]] | None:
    """(pavimento, sólidos) da prévia no 3D; o paramétrico (N.4c2) fica no último ponto, com a base na cota dele."""
    pts = [tuple(float(c) for c in p) for p in pontos3d]
    if tipo == PARAMETRICO:
        achado = pavimento_da_cota(edificio, pts[-1][2]) if pts else None
        if achado is None:
            return None
        from estructo.modelo import parametricos as pm
        return achado[0], pm.objetos_da_insercao(pts[-1][:2], pts[-1][2] - achado[1])
    if tipo == TRELICA:                           # N.7b: a base fica na cota do primeiro ponto
        achado = pavimento_da_cota(edificio, pts[0][2]) if pts else None
        if achado is None or len(pts) < 2:
            return None
        from estructo.modelo import parametricos as pm
        return achado[0], pm.trelica_entre_pontos(pts[0], pts[1], pts[0][2] - achado[1])
    achado = campos_do_3d(edificio, tipo, pts)
    if achado is None:
        return None
    return achado[0], [ObjetoVolumetria(nome="VOL", tipo=tipo, **achado[1])]


def criar_pelo_3d(edificio, tipo: str, pontos3d):
    """A diferença do `criar_volumetria` pelos pontos clicados no 3D, ou None se os pontos não bastam."""
    if tipo == PARAMETRICO:                       # N.4c2: o objeto da biblioteca no ponto clicado
        pts = [tuple(float(c) for c in p) for p in pontos3d]
        achado = pavimento_da_cota(edificio, pts[-1][2]) if pts else None
        if achado is None:
            return None
        from estructo.modelo import parametricos as pm
        return pm.inserir_no_ponto(edificio, achado[0], pts[-1][:2], pts[-1][2] - achado[1])
    achado = campos_do_3d(edificio, tipo, pontos3d)
    if achado is None:
        return None
    pav_id, campos = achado
    return criar_volumetria(edificio, pav_id, tipo, **campos)


# --- comandos de domínio (nome estável, parâmetros serializáveis) -----------------------------
_PARES = ("origem",)
_LISTAS_DE_PARES = ("contorno", "perfil", "caminho", "secao")


def _de_json(campos: dict[str, Any]) -> dict[str, Any]:
    """Listas do JSON viram tuplas nos campos de ponto (o caminho da IA, PLANEJAMENTO 10.1)."""
    saida = dict(campos)
    for c in _PARES:
        if isinstance(saida.get(c), list):
            saida[c] = tuple(saida[c])
    for c in _LISTAS_DE_PARES:
        if isinstance(saida.get(c), list):
            saida[c] = [tuple(q) for q in saida[c]]
    if isinstance(saida.get("atributos"), dict):
        saida["atributos"] = dict(saida["atributos"])
    return saida


def proximo_nome(pavimento) -> str:
    usados = {o.nome for o in pavimento.volumetria}
    k = 1
    while f"{PREFIXO_NOME}{k}" in usados:
        k += 1
    return f"{PREFIXO_NOME}{k}"


def criar_volumetria(edificio, pavimento_id: str, tipo: str, **campos: Any):
    """Comando `criar_volumetria`: novo sólido na planta. `campos` são os do `ObjetoVolumetria` (JSON aceito). Sem
    nome, recebe o próximo VOLn livre da planta."""
    from estructo.modelo.comandos import ComandoRecusado, criar
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado(f"planta {pavimento_id or 'vazia'} não existe")
    conhecidos = {f.name for f in fields(ObjetoVolumetria)} - {"id", "revisao", "tipo"}
    desconhecidos = set(campos) - conhecidos
    if desconhecidos:
        raise ComandoRecusado(f"campos desconhecidos {sorted(desconhecidos)}")
    campos = _de_json(campos)
    campos.setdefault("nome", proximo_nome(pav))
    obj = ObjetoVolumetria(tipo=tipo, **campos)
    problemas = problemas_volumetria(obj)
    if problemas:
        raise ComandoRecusado("; ".join(m for _, m in problemas))
    return criar(edificio, obj, pavimento_id)


def alterar_volumetria(edificio, ident: str, **campos: Any):
    """Comando `alterar_volumetria`: muda campos do sólido pelo ID."""
    from estructo.modelo.comandos import ComandoRecusado, alterar, localizar
    tipo = localizar(edificio, ident)[0]
    if tipo != "ObjetoVolumetria":
        raise ComandoRecusado(f"{ident} não é objeto de volumetria")
    return alterar(edificio, ident, **_de_json(campos))


def apagar_volumetria(edificio, ids):
    """Comando `apagar_volumetria`: apaga os sólidos (nada depende deles)."""
    from estructo.modelo.comandos import ComandoRecusado, apagar, localizar
    ids = [ids] if isinstance(ids, str) else list(ids)
    for ident in ids:
        if localizar(edificio, ident)[0] != "ObjetoVolumetria":
            raise ComandoRecusado(f"{ident} não é objeto de volumetria")
    return apagar(edificio, ids)


def ids_do_grupo(edificio, ids) -> frozenset[str]:
    """N.4c3: os ids com os sólidos dos mesmos grupos (objeto paramétrico inserido junto); o resto fica como veio."""
    ids = frozenset(ids)
    grupos = {o.grupo for p in edificio.pavimentos for o in p.volumetria if o.id in ids and o.grupo}
    return ids | {o.id for p in edificio.pavimentos for o in p.volumetria if o.grupo in grupos}


def desagrupar_volumetria(edificio, ids):
    """Comando `desagrupar_volumetria` (N.4c3): os sólidos dos grupos tocados por `ids` deixam de andar juntos (o
    grupo fica vazio; o nome da definição em `objeto_parametrico` fica como registro)."""
    import copy

    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    todos = ids_do_grupo(edificio, [ids] if isinstance(ids, str) else ids)
    alterados = []
    for pav in edificio.pavimentos:
        for o in pav.volumetria:
            if o.id in todos and o.grupo:
                depois = copy.deepcopy(o)
                depois.grupo = ""
                alterados.append(Entrada(o.id, "ObjetoVolumetria", pav.id, antes=copy.deepcopy(o), depois=depois))
    if not alterados:
        raise ComandoRecusado("nenhum sólido agrupado na seleção")
    return Diferenca(f"Desagrupar {len(alterados)} sólidos", edificio.id, alterados=tuple(alterados))


# --- operações entre sólidos (N.5, ADR-0020) ---------------------------------------------------
def _solidos_pedidos(edificio, ids) -> list[tuple[Any, int, ObjetoVolumetria]]:
    """(pavimento, posição na lista, sólido) de cada id, na ordem pedida e sem repetir."""
    from estructo.modelo.comandos import ComandoRecusado, localizar
    saida = []
    for ident in dict.fromkeys([ids] if isinstance(ids, str) else ids):
        tipo, pav_id, k, obj = localizar(edificio, ident)
        if tipo != "ObjetoVolumetria":
            raise ComandoRecusado(f"{getattr(obj, 'nome', ident)} não é objeto de volumetria")
        saida.append((next(p for p in edificio.pavimentos if p.id == pav_id), k, obj))
    return saida


def _recusar_enchimento_de_piscina(pavimento, objetos) -> None:
    """O enchimento vira carga no fundo da piscina pela forma dele: some com o sólido sem avisar se virar outro."""
    from estructo.modelo.comandos import ComandoRecusado
    ids = {o.id for o in objetos}
    for pis in getattr(pavimento, "piscinas", None) or ():
        if ids & set(pis.enchimentos):
            raise ComandoRecusado(f"há enchimento da piscina {pis.nome} na seleção; tire-o da piscina antes")


def combinar_volumetria(edificio, ids, operacao: str, nome: str = ""):
    """Comando `combinar_volumetria`: os sólidos viram um só, pela `operacao` ("União", "Diferença" ou "Interseção"),
    num só desfazer. A diferença é o primeiro de `ids` menos os demais. O resultado fica com o nome (ou `nome`), a
    aparência, a classe IFC, os atributos, o ponto de inserção e a cota da base do primeiro; os originais ficam
    guardados nele (`separar_volumetria` devolve)."""
    import copy

    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    achados = _solidos_pedidos(edificio, ids)
    if len(achados) < 2:
        raise ComandoRecusado("escolha dois sólidos de volumetria ou mais")
    pav = achados[0][0]
    if any(p.id != pav.id for p, _, _ in achados):
        raise ComandoRecusado("os sólidos precisam estar na mesma planta")
    objetos = [o for _, _, o in achados]
    _recusar_enchimento_de_piscina(pav, objetos)
    base = objetos[0]
    operandos = []
    for o in objetos:
        novo = copy.deepcopy(o)
        novo.origem = (o.origem[0] - base.origem[0], o.origem[1] - base.origem[1])
        novo.cota_base = o.cota_base - base.cota_base
        operandos.append(novo)
    obj = ObjetoVolumetria(
        nome=nome.strip() or base.nome, tipo=COMPOSTO, origem=base.origem, cota_base=base.cota_base, operacao=operacao,
        operandos=operandos, material=base.material, cor=base.cor, opacidade=base.opacidade, classe_ifc=base.classe_ifc,
        atributos=dict(base.atributos), peso_especifico=base.peso_especifico)
    problemas = problemas_volumetria(obj)
    if problemas:
        raise ComandoRecusado("; ".join(m for _, m in problemas))
    if operacao == "Diferença":
        from estructo.geometria import booleanas
        dentro = copy.copy(obj)
        dentro.operacao, corta = "Interseção", False
        for o in operandos[1:]:
            dentro.operandos = [operandos[0], o]
            try:
                booleanas.malha_local(dentro)
                corta = True
            except ValueError:
                continue
        if not corta:
            raise ComandoRecusado(f"nenhum dos sólidos corta {base.nome}")
    apagados = tuple(Entrada(o.id, "ObjetoVolumetria", pav.id, k, o) for _, k, o in achados)
    criado = Entrada(obj.id, "ObjetoVolumetria", pav.id, len(pav.volumetria) - len(achados), obj)
    return Diferenca(f"{operacao} de {len(achados)} sólidos", edificio.id, criados=(criado,), apagados=apagados)


def separar_volumetria(edificio, ids):
    """Comando `separar_volumetria`: cada composto de `ids` volta a ser os sólidos de que nasceu, na posição em que
    ele está agora (movido, girado, espelhado ou escalado junto). Um operando composto continua composto. O nome do
    sólido volta se ainda está livre na planta; senão, o próximo VOLn."""
    import copy

    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    achados = [a for a in _solidos_pedidos(edificio, ids) if a[2].tipo == COMPOSTO]
    if not achados:
        raise ComandoRecusado("nenhum sólido composto na seleção (união, diferença ou interseção)")
    for pav, _, o in achados:
        _recusar_enchimento_de_piscina(pav, [o])
    saem = {o.id for _, _, o in achados}
    ids_em_uso = {o.id for p in edificio.pavimentos for o in p.volumetria} - saem
    nomes = {p.id: {o.nome for o in p.volumetria if o.id not in saem} for p in edificio.pavimentos}
    criados, contagem = [], {p.id: sum(o.id not in saem for o in p.volumetria) for p in edificio.pavimentos}
    for pav, _, comp in achados:
        c, s = math.cos(comp.angulo), math.sin(comp.angulo)
        for op in comp.operandos:
            novo = copy.deepcopy(op)
            u, v = op.origem
            novo.origem = (comp.origem[0] + c * u - s * v, comp.origem[1] + s * u + c * v)
            novo.angulo = op.angulo + comp.angulo
            novo.cota_base = op.cota_base + comp.cota_base
            if novo.id in ids_em_uso:                 # cópia de um composto já separado
                novo.id = _novo_id()
            k = 1
            while novo.nome in nomes[pav.id]:
                novo.nome, k = f"{PREFIXO_NOME}{k}", k + 1
            ids_em_uso.add(novo.id)
            nomes[pav.id].add(novo.nome)
            criados.append(Entrada(novo.id, "ObjetoVolumetria", pav.id, contagem[pav.id], novo))
            contagem[pav.id] += 1
    apagados = tuple(Entrada(o.id, "ObjetoVolumetria", p.id, k, o) for p, k, o in achados)
    return Diferenca(f"Separar em {len(criados)} sólidos", edificio.id, criados=tuple(criados), apagados=apagados)


COMANDOS = {"criar_volumetria": criar_volumetria, "alterar_volumetria": alterar_volumetria,
            "apagar_volumetria": apagar_volumetria, "desagrupar_volumetria": desagrupar_volumetria,
            "combinar_volumetria": combinar_volumetria, "separar_volumetria": separar_volumetria}
