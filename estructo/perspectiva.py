"""Perspectivas da estrutura para a folha de emissão (G.10, DOC-12). Sem Qt e sem VTK.

Pedido do Eng. Rodrigo (26/11/2026 23h20 Cuiabá): «gerar uma folha com as perspectivas do edifício nesse estilo»,
com a prancha 001-SCO-PE-TREL-PER-GERAL-R00 do escritório como referência (privado/REF-PRANCHAS); às 23h22: «opções
de cor e de realismo nas vistas 3D, com sombras, simulação de ambient occlusion, luz do sol, textura realista de
concreto». Este módulo guarda o que a perspectiva é (vista, estilo, cores, sol) e a geometria da câmera; a imagem sai
de um renderizador registrado pela interface (`registrar_renderizador`, o VTK de `estructo_ui.vista3d.perspectiva`),
para o domínio continuar sem dependência gráfica.

Projeção: paralela (isométrica), como a referência: as arestas verticais do edifício ficam verticais no papel e a
escala 1:N vale em toda a figura, medida no plano da vista (a isométrica verdadeira encurta cada eixo do modelo pelo
fator cos(35,26°) = 0,816; a folha usa a escala da projeção, não a do eixo, como o AutoCAD faz na referência).
"""
from __future__ import annotations

import logging
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field, fields

Vetor = tuple[float, float, float]

# --- vistas -------------------------------------------------------------------------------------------------------
# a câmera olha para o centro do edifício a partir de uma quina: «frontal» é o lado de y mínimo (a fachada da rua no
# lançamento usual), «esquerda» o lado de x mínimo. A elevação isométrica verdadeira é atan(1/√2) = 35,264°.
ELEVACAO_ISOMETRICA = math.degrees(math.atan(1.0 / math.sqrt(2.0)))
VISTAS: dict[str, float] = {               # nome → azimute (graus, a partir de +x, anti-horário) da câmera
    "Frontal esquerda": 225.0,
    "Frontal direita": 315.0,
    "Posterior direita": 45.0,
    "Posterior esquerda": 135.0,
}
VISTAS_PADRAO = tuple(VISTAS)


def direcao_da_vista(vista: str, elevacao: float = ELEVACAO_ISOMETRICA) -> Vetor:
    """Vetor unitário do alvo para a câmera."""
    if vista not in VISTAS:
        raise ValueError(f"vista '{vista}' desconhecida")
    az, el = math.radians(VISTAS[vista]), math.radians(elevacao)
    return (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))


def base_da_vista(direcao: Vetor) -> tuple[Vetor, Vetor]:
    """(direita, cima) do plano da vista: «cima» é o z do modelo projetado no plano (verticais ficam verticais)."""
    dx, dy, dz = direcao
    # direita = z × d normalizado (horizontal); cima = d × direita
    rx, ry = -dy, dx
    n = math.hypot(rx, ry)
    if n < 1e-12:
        raise ValueError("vista na vertical: sem direção horizontal")
    rx, ry = rx / n, ry / n
    direita = (rx, ry, 0.0)
    cima = (dy * 0.0 - dz * ry, dz * rx - dx * 0.0, dx * ry - dy * rx)
    return direita, cima


def extensao_projetada(pontos: Iterable[Sequence[float]], vista: str,
                       elevacao: float = ELEVACAO_ISOMETRICA) -> tuple[float, float, float, float]:
    """(umin, vmin, umax, vmax) em m dos pontos projetados no plano da vista (u para a direita, v para cima)."""
    direita, cima = base_da_vista(direcao_da_vista(vista, elevacao))
    us, vs = [], []
    for p in pontos:
        us.append(sum(p[i] * direita[i] for i in range(3)))
        vs.append(sum(p[i] * cima[i] for i in range(3)))
    if not us:
        raise ValueError("sem pontos")
    return min(us), min(vs), max(us), max(vs)


def vertices_dos_prismas(prismas) -> list[Vetor]:
    """Os cantos de cada prisma (contorno embaixo e em cima) ou os vértices da malha, para a extensão da vista."""
    saida: list[Vetor] = []
    for p in prismas:
        vs = getattr(p, "vertices", ())
        if vs:
            saida += [tuple(map(float, v)) for v in vs]
            continue
        for x, y in p.contorno:
            saida.append((float(x), float(y), float(p.z0)))
            saida.append((float(x), float(y), float(p.z1)))
    return saida


# escalas usuais das perspectivas (a referência tem 1:50 no pavimento isolado e as gerais sem escala impressa)
ESCALAS = (25, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500, 750, 1000, 1250, 1500, 2000)


def escala_que_cabe(largura_m: float, altura_m: float, largura_mm: float, altura_mm: float,
                    escalas: Sequence[int] = ESCALAS, passo: int | None = None) -> int:
    """A menor escala da lista (a figura maior) em que a vista de largura × altura (m) cabe em largura × altura (mm
    de papel). Se nenhuma couber, a maior da lista. Com `passo`, a escala é livre, arredondada para cima no múltiplo
    do passo (as perspectivas gerais da referência não têm escala impressa: a figura enche o papel)."""
    if largura_mm <= 0 or altura_mm <= 0:
        raise ValueError("área de papel vazia")
    if passo:
        precisa = max(largura_m * 1000.0 / largura_mm, altura_m * 1000.0 / altura_mm)
        return max(passo, math.ceil(precisa / passo - 1e-9) * passo)
    for n in sorted(escalas):
        if largura_m * 1000.0 / n <= largura_mm + 1e-9 and altura_m * 1000.0 / n <= altura_mm + 1e-9:
            return n
    return max(escalas)


def pixels(medida_mm: float, dpi: int) -> int:
    """Pixels da imagem para `medida_mm` de papel na resolução `dpi` (25,4 mm por polegada), arredondado para cima."""
    return max(1, math.ceil(medida_mm / 25.4 * dpi - 1e-9))


# os lados do edifício para o nome das fachadas (o frontal é o de y mínimo, como nas vistas)
LADOS_DO_EDIFICIO = ("Frontal", "Lateral direita", "Posterior", "Lateral esquerda")

# --- estilo -------------------------------------------------------------------------------------------------------
# «Trimble» (pedido do Eng. Rodrigo de 28/11/2026 14h40 Cuiabá: «quero usar o estilo do Trimble nas perspectivas da
# prancha»): a aparência da vista 3D da tela (Trimble Connect medido, #676), desenhada fora da tela; padrão da folha
ESTILOS = ("Trimble", "Esquemático", "Realista", "Ray tracing")
# «Ray tracing» (08/12/2026 15h19 Cuiabá, o Eng. Rodrigo escolheu o 4º dos presets mostrados na folha 001: «Externo,
# fundo branco», com contorno das arestas): o render físico do Mitsuba (estructo.render.raytracing), em projeção
# paralela na caixa da figura, como as outras; os nomes são as chaves de raytracing.PRESETS
PRESETS_RAYTRACING = ("externo_sol", "interno_branco", "externo_escuro", "externo_branco", "externo_preto",
                      "armaduras")
PRESET_RAYTRACING_PADRAO = "externo_branco"
TEXTURAS = ("Nenhuma", "Concreto liso", "Concreto aparente", "Concreto granular", "Concreto desgastado", "Reboco")
# as três últimas são fotos PBR (Poly Haven, CC0) enviadas pelo Eng. Rodrigo em 27/11/2026; as outras, procedurais
# grupos de cor da perspectiva (o tipo do prisma da `geometria.solidos` cai num deles)
GRUPOS = ("Pilares", "Vigas", "Lajes", "Escadas", "Fundações", "Contenções")
GRUPO_DO_TIPO = {
    "Pilar": "Pilares", "Viga": "Vigas", "Capa": "Vigas", "Barra metálica": "Vigas", "Chapa metálica": "Vigas", "Parafusos": "Vigas",
    "Fechamento": "Vigas",
    "Consolo": "Pilares", "Laje": "Lajes", "Painel": "Lajes",
    "Enchimento": "Lajes", "Cubeta": "Lajes",
    "Escada": "Escadas", "Bloco": "Fundações", "Estaca": "Fundações", "Sapata": "Fundações", "Tubulão": "Fundações",
    "Enchimento do cálice": "Fundações",
    "VigaAlavanca": "Fundações", "Muro": "Contenções", "Cortina": "Contenções", "Parede": "Contenções",
}
# cores amostradas da prancha 001 do escritório (PDF, 150 dpi): topo do concreto #D4D4BF, faces laterais #9F9F9F e
# #828282, arestas #8A8A61; estacas e blocos em amarelo-claro
COR_CONCRETO_REF = "#D4D4BF"
COR_FUNDACAO_REF = "#E4E2AE"
CORES_PADRAO = {g: COR_CONCRETO_REF for g in GRUPOS} | {"Fundações": COR_FUNDACAO_REF}
COR_LATERAL_CLARA, COR_LATERAL_ESCURA, COR_ARESTA_REF = "#9F9F9F", "#828282", "#8A8A61"
# EO.1/OBRA-3 R02 (08/12/2026, pedido do Eng. Rodrigo: a folha 001 igual à entrega do escritório): cores medidas na
# prancha 001-SCO-PE-PERSPECTIVAS-R00 da entrega (PDF, 100 dpi, 12 cores): topo #BDC2C6 (cinza-azulado claro), faces
# laterais #6C6C6D e #5D5D5D, arestas #4B4B4B; as fundações na mesma cor do topo. É o padrão (`EstiloPerspectiva`).
COR_TOPO_ESCRITORIO = "#BDC2C6"
COR_LATERAL_CLARA_ESC, COR_LATERAL_ESCURA_ESC, COR_ARESTA_ESC = "#6C6C6D", "#5D5D5D", "#4B4B4B"
CORES_ESCRITORIO = {g: COR_TOPO_ESCRITORIO for g in GRUPOS}
# a ordem das quinas na entrega (1 a 4, linha a linha): posterior direita, frontal direita, posterior esquerda,
# frontal esquerda (OBRA-3 R00; hipótese D-1333 de que é a regra do escritório)
ORDEM_VISTAS_ESCRITORIO = ("Posterior direita", "Frontal direita", "Posterior esquerda", "Frontal esquerda")
# cor de partida do Realista: concreto cinza-claro, sem o bege da referência
COR_CONCRETO_REALISTA = "#BDBAB2"


def cor_hex_valida(c) -> bool:
    return isinstance(c, str) and len(c) == 7 and c[0] == "#" and all(ch in "0123456789abcdefABCDEF" for ch in c[1:])


def rgb(c: str) -> tuple[float, float, float]:
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


# o que é desenho da folha (não muda a imagem renderizada)
FOLHA_SO = ("chamadas", "fachadas", "altura_chamada", "pavimento_isolado", "detalhes_ampliados", "link_modelo",
            "titulos_numerados", "nota", "ordem_vistas", "bloco_viewer")


@dataclass
class EstiloPerspectiva:
    """O estilo das perspectivas (critério do projeto). Esquemático: cores chapadas por orientação da face, como o
    «Shaded» do AutoCAD da referência (topo na cor do grupo, laterais em dois cinzas fixos). Realista: luz do sol
    com sombras projetadas, oclusão de ambiente e textura de concreto."""
    # padrão desde 08/12/2026: o ray tracing «Externo, fundo branco» escolhido pelo Eng. Rodrigo para a folha 001; as
    # cores abaixo (as da entrega do escritório, ver COR_TOPO_ESCRITORIO) valem no Esquemático
    estilo: str = "Ray tracing"
    cores: dict = field(default_factory=lambda: dict(CORES_ESCRITORIO))  # grupo → #RRGGBB
    lateral_clara: str = COR_LATERAL_CLARA_ESC     # Esquemático: faces voltadas para ±x
    lateral_escura: str = COR_LATERAL_ESCURA_ESC   # Esquemático: faces voltadas para ±y
    arestas: bool = True
    cor_aresta: str = COR_ARESTA_ESC
    sol_azimute: float = 325.0                 # graus, anti-horário, de onde vem a luz (ver `sol_na_vista`)
    sol_altura: float = 45.0                   # graus acima do horizonte
    # o sol acompanha a vista (padrão): o azimute conta a partir do da câmera, e as quatro quinas saem com as duas
    # fachadas iluminadas, uma mais que a outra; desligado, o azimute é o do modelo (+x = 0°), um sol só
    sol_na_vista: bool = True
    sombras: bool = False
    oclusao: bool = False
    textura: str = "Nenhuma"
    fundo: str = "#FFFFFF"
    dpi: int = 300
    # G.10b1 (28/11/2026): chamadas automáticas nas quinas (fachadas, reservatório, contenções, escadas), com o nome
    # da rua de cada lado do edifício (lado → texto; vazio = só «FACHADA FRONTAL») e a altura do texto no papel
    chamadas: bool = False                     # 08/12/2026: a entrega do escritório não tem chamadas
    fachadas: dict = field(default_factory=dict)
    altura_chamada: float = 2.0
    # G.10b2 (28/11/2026): a perspectiva isolada de um pavimento, no alto à direita da folha: «Automático», «Nenhum»
    # ou o nome do pavimento
    pavimento_isolado: str = "Nenhum"          # 08/12/2026: a entrega não tem o pavimento isolado
    # G.10b3 (28/11/2026): quantos detalhes ampliados (contenções, escadas, reservatório) em moldura tracejada; 0 = sem
    detalhes_ampliados: int = 0
    # G.10b4 (28/11/2026): o link do modelo 3D (Trimble Connect, visualizador web): com ele, a folha leva o QR code e as
    # INSTRUÇÕES acima da NOTA, como a prancha 001; vazio = sem QR
    link_modelo: str = ""
    # EO.1/OBRA-3 R02 (08/12/2026), como a entrega 001 do escritório: «PERSPECTIVA DA ESTRUTURA n» em negrito acima
    # de cada figura (sem o título da folha); a NOTA de perspectiva ilustrativa só se pedida; a ordem das quinas
    titulos_numerados: bool = True
    nota: bool = False
    ordem_vistas: tuple = ORDEM_VISTAS_ESCRITORIO
    # 08/12/2026 14h43 (perspectivas.dxf do escritório): o bloco do Viewer 3D no alto da coluna do carimbo (imagem do
    # celular, QR do `link_modelo` ou o lugar dele, INSTRUÇÕES e NOTA); no lugar da NOTA e do QR antigos (G.10b4)
    bloco_viewer: bool = True
    # Ray tracing: o preset (luz, fundo, material) e as amostras por pixel (mais = menos granulado, mais lento)
    preset_raytracing: str = PRESET_RAYTRACING_PADRAO
    amostras_raytracing: int = 128

    def cor(self, tipo: str) -> str:
        return self.cores.get(GRUPO_DO_TIPO.get(tipo, "Vigas"), COR_CONCRETO_REF)

    def validar(self) -> list[str]:
        erros = []
        if self.estilo not in ESTILOS:
            erros.append(f"Perspectiva: estilo '{self.estilo}' desconhecido.")
        for g, c in self.cores.items():
            if g not in GRUPOS:
                erros.append(f"Perspectiva: grupo '{g}' desconhecido.")
            elif not cor_hex_valida(c):
                erros.append(f"Perspectiva: cor de {g} inválida (#RRGGBB).")
        for nome in ("lateral_clara", "lateral_escura", "cor_aresta", "fundo"):
            if not cor_hex_valida(getattr(self, nome)):
                erros.append(f"Perspectiva: {nome.replace('_', ' ')} inválida (#RRGGBB).")
        if not 0.0 <= self.sol_azimute < 360.0:
            erros.append("Perspectiva: azimute do sol fora de 0 a 360°.")
        if not 5.0 <= self.sol_altura <= 90.0:
            erros.append("Perspectiva: altura do sol fora de 5 a 90°.")
        if self.textura not in TEXTURAS:
            erros.append(f"Perspectiva: textura '{self.textura}' desconhecida.")
        if not (isinstance(self.dpi, int) and 72 <= self.dpi <= 600):
            erros.append("Perspectiva: resolução fora de 72 a 600 dpi.")
        if not isinstance(self.fachadas, dict) or any(k not in LADOS_DO_EDIFICIO or not isinstance(v, str)
                                                       for k, v in self.fachadas.items()):
            erros.append("Perspectiva: nome de fachada inválido (lado: texto).")
        if not isinstance(self.pavimento_isolado, str) or not self.pavimento_isolado.strip():
            erros.append("Perspectiva: pavimento isolado vazio (Automático, Nenhum ou o nome).")
        if not (isinstance(self.detalhes_ampliados, int) and 0 <= self.detalhes_ampliados <= 4):
            erros.append("Perspectiva: detalhes ampliados fora de 0 a 4.")
        link = self.link_modelo
        if not isinstance(link, str) or (link and (not link.startswith(("https://", "http://")) or len(link) > 1000
                                                   or any(c.isspace() for c in link))):
            erros.append("Perspectiva: link do modelo 3D inválido (endereço http ou https, sem espaços).")
        if sorted(self.ordem_vistas or ()) != sorted(VISTAS):
            erros.append("Perspectiva: a ordem das vistas deve ter as quatro quinas, cada uma uma vez.")
        if self.preset_raytracing not in PRESETS_RAYTRACING:
            erros.append(f"Perspectiva: preset de ray tracing '{self.preset_raytracing}' desconhecido.")
        if not (isinstance(self.amostras_raytracing, int) and 8 <= self.amostras_raytracing <= 4096):
            erros.append("Perspectiva: amostras do ray tracing fora de 8 a 4096.")
        if not 1.0 <= float(self.altura_chamada) <= 5.0:
            erros.append("Perspectiva: altura do texto das chamadas fora de 1,0 a 5,0 mm.")
        return erros

    def para_render(self) -> dict:
        """Só o que muda a imagem (a chave do PNG guardado): sem as chamadas, que são desenho da folha."""
        return {k: v for k, v in asdict(self).items() if k not in FOLHA_SO}

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, dados: dict | None) -> EstiloPerspectiva:
        nomes = {f.name for f in fields(cls)}
        e = cls(**{k: v for k, v in (dados or {}).items() if k in nomes})
        e.cores = dict(CORES_ESCRITORIO) | dict(e.cores or {})
        e.fachadas = dict(e.fachadas or {})
        e.ordem_vistas = tuple(e.ordem_vistas or ORDEM_VISTAS_ESCRITORIO)
        return e


REFERENCIA_G10 = "Referência G.10"


def estilo_pre_definido(nome: str) -> EstiloPerspectiva:
    """Os pontos de partida: «Trimble» (o da vista 3D da tela), «Esquemático» (o da referência) e «Realista» (concreto
    cinza com textura)."""
    if nome == "Trimble":
        return EstiloPerspectiva(estilo="Trimble", cores=dict(CORES_PADRAO), lateral_clara=COR_LATERAL_CLARA,
                                 lateral_escura=COR_LATERAL_ESCURA, cor_aresta=COR_ARESTA_REF, sombras=False,
                                 oclusao=False, textura="Nenhuma")
    if nome == "Esquemático":       # o da referência de 26/11 (bege); o padrão é o da entrega (cinza)
        return EstiloPerspectiva(estilo="Esquemático", cores=dict(CORES_PADRAO), lateral_clara=COR_LATERAL_CLARA,
                                 lateral_escura=COR_LATERAL_ESCURA, cor_aresta=COR_ARESTA_REF, sombras=False,
                                 oclusao=False, textura="Nenhuma")
    if nome == "Escritório":        # a prancha 001 da entrega (08/12/2026): o Esquemático cinza
        return EstiloPerspectiva(estilo="Esquemático")
    if nome == "Ray tracing":       # o padrão (08/12/2026): a folha 001 com o preset escolhido pelo Eng. Rodrigo
        return EstiloPerspectiva()
    if nome == REFERENCIA_G10:      # o padrão até 08/12/2026 (G.10/G.10b): Trimble, chamadas, pavimento isolado, NOTA
        return EstiloPerspectiva(estilo="Trimble", cores=dict(CORES_PADRAO), lateral_clara=COR_LATERAL_CLARA,
                                 lateral_escura=COR_LATERAL_ESCURA, cor_aresta=COR_ARESTA_REF, sombras=True,
                                 oclusao=True, textura="Concreto aparente", chamadas=True,
                                 pavimento_isolado="Automático", detalhes_ampliados=2, titulos_numerados=False,
                                 nota=True, ordem_vistas=VISTAS_PADRAO, bloco_viewer=False)
    if nome == "Realista":
        cores = {g: COR_CONCRETO_REALISTA for g in GRUPOS} | {"Fundações": "#C9C3A8"}
        # textura padrão: a foto «Concreto granular» (escolha do Eng. Rodrigo em 27/11/2026 00h42)
        return EstiloPerspectiva(estilo="Realista", cores=cores, arestas=False, cor_aresta="#5A5A5A",
                                 textura="Concreto granular", sombras=True, oclusao=True)
    raise ValueError(f"estilo '{nome}' desconhecido")


def sol(estilo: EstiloPerspectiva, vista: str | None = None) -> Vetor:
    """Vetor unitário do modelo para o sol; com `sol_na_vista`, o azimute soma ao da câmera da `vista`."""
    az = estilo.sol_azimute + (VISTAS[vista] if estilo.sol_na_vista and vista in VISTAS else 0.0)
    az, el = math.radians(az % 360.0), math.radians(estilo.sol_altura)
    return (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))


def cor_da_face(normal: Vetor, tipo: str, estilo: EstiloPerspectiva) -> str:
    """Esquemático: topo (e fundo) na cor do grupo; face vertical voltada mais para x na lateral clara, mais para y
    na escura (as duas famílias de faces da isométrica ficam com tons diferentes, como na referência)."""
    nx, ny, nz = normal
    if abs(nz) >= max(abs(nx), abs(ny)):
        return estilo.cor(tipo)
    return estilo.lateral_clara if abs(nx) >= abs(ny) else estilo.lateral_escura


# --- dados da perspectiva no documento ----------------------------------------------------------------------------
@dataclass
class Perspectiva:
    """Uma figura da folha: que vista, de quais pavimentos (vazio = edifício inteiro) e onde (m no documento: a
    caixa da imagem, já na escala do documento)."""
    vista: str = "Frontal esquerda"
    pavimentos: tuple = ()
    caixa: tuple = (0.0, 0.0, 1.0, 1.0)       # xmin, ymin, xmax, ymax (m do documento)
    elevacao: float = ELEVACAO_ISOMETRICA
    # G.10b3: detalhe ampliado = só as peças dentro desta caixa 3D (x0, y0, z0, x1, y1, z1, m do modelo), cortadas nela
    recorte: tuple = ()
    # 01/12/2026 (Eng. Rodrigo: «botão para enviar para a folha de perspectiva»): imagem pronta do ray tracing, em
    # JPEG codificado em base64 (mora no projeto); com ela a figura não é renderizada de novo
    imagem: str = ""

    def validar(self) -> list[str]:
        erros = []
        if self.vista not in VISTAS:
            erros.append(f"Perspectiva: vista '{self.vista}' desconhecida.")
        c = self.caixa
        if not (isinstance(c, (tuple, list)) and len(c) == 4 and c[2] > c[0] and c[3] > c[1]):
            erros.append("Perspectiva: caixa inválida.")
        if not 5.0 <= self.elevacao <= 85.0:
            erros.append("Perspectiva: elevação da câmera fora de 5 a 85°.")
        return erros


# --- renderizador (registrado pela interface) ---------------------------------------------------------------------
Renderizador = Callable[..., bytes]
_renderizador: Renderizador | None = None


def registrar_renderizador(funcao: Renderizador | None) -> None:
    """A interface registra a função que faz o PNG: f(prismas, vista, estilo, largura_px, altura_px, elevacao,
    extensao) → bytes do PNG. Sem renderizador, a folha mostra a moldura da figura com o aviso."""
    global _renderizador
    _renderizador = funcao


def renderizador() -> Renderizador | None:
    if _renderizador is None:
        try:                                    # o renderizador padrão (VTK), quando a interface está instalada
            from estructo_ui.vista3d import (
                perspectiva as _pv,  # noqa: F401 (registra-se ao importar)
            )
        except Exception:                        # noqa: BLE001 (sem VTK ou sem OpenGL: fica a moldura)
            return None
    return _renderizador


def prismas_do_edificio(edificio) -> list:
    """Os prismas do edifício inteiro, com o recorte dos encontros da vista 3D."""
    from estructo.geometria.encontros import recortar_encontros
    from estructo.geometria.solidos_pecas import solidos_do_edificio       # PRE.4c: a peça pré-moldada real
    todos = [p for lista in solidos_do_edificio(edificio).values() for p in lista]
    try:
        todos = [p for lista in recortar_encontros(todos).values() for p in lista]
    except Exception:                            # geometria degenerada: fica o simplificado
        logging.getLogger(__name__).debug("recorte dos encontros falhou; perspectiva sem recorte", exc_info=True)
    return todos


def prismas_da_perspectiva(edificio, pavimentos: Sequence[str] = (), todos: list | None = None) -> list:
    """Os prismas do edifício (com o recorte dos encontros da vista 3D), só dos `pavimentos` quando dados. `todos`:
    os de `prismas_do_edificio` já feitos (EM.4: várias figuras do mesmo modelo numa operação só)."""
    todos = prismas_do_edificio(edificio) if todos is None else todos
    if pavimentos:
        escolhidos = set(pavimentos)
        todos = [p for p in todos if p.pavimento_id in escolhidos]
    return todos
