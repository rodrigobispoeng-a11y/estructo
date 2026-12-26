"""Configuração do DWG (J.14d, pedido do Eng. Rodrigo de 11/11/2026 01h06, resposta 8). Sem Qt.

O segundo arquivo de configuração, separado do .LAYER da tela (D-64): para cada parte de cada objeto do esquema de
plotagem, o nome da layer no DWG/DXF, a cor (ACI 1–255, ou 256 = BYLAYER), o tipo de linha e a espessura (lineweight,
mm). O padrão nasce das layers da fôrma: a cor é o nível da parte no estado fôrmas, o tipo de linha é o estilo dela e
a espessura é a pena impressa desse nível (conversão do esquema). Cada edifício guarda só o que muda (como o esquema,
D-64), e o arquivo completo sai e entra por exportar e importar (extensão .DWGCFG, JSON).

Hipóteses (DUVIDAS D-67): o nome da layer padrão é OBJETO-PARTE em maiúsculas, sem acento; os tipos de linha usam os
nomes do acad.lin (CONTINUOUS, DASHED, DASHDOT, DOT, DIVIDE, CENTER); a espessura é arredondada para o lineweight
padrão do DWG mais próximo, na hora de gravar o DWG.
"""
from __future__ import annotations

import copy
import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

from estructo.desenho import esquema_plotagem as ep

FORMATO = "estructo-config-dwg"
VERSAO = 1
EXTENSAO = ".DWGCFG"
COR_BYLAYER = 256
# estilo de linha do Estructo → tipo de linha do acad.lin (hipótese D-67)
TIPOS_LINHA_DWG = {"Contínua": "CONTINUOUS", "Tracejada": "DASHED", "Traço-ponto": "DASHDOT", "Pontilhada": "DOT",
                   "Traço-dois-pontos": "DIVIDE", "Traço longo-traço": "CENTER"}
# lineweights padrão do DWG, em mm (AutoCAD)
LINEWEIGHTS_MM = (0.0, 0.05, 0.09, 0.13, 0.15, 0.18, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.53, 0.60, 0.70, 0.80,
                  0.90, 1.00, 1.06, 1.20, 1.40, 1.58, 2.00, 2.11)
# Parte do esquema → nível do TQS na planta de fôrmas (numeração dos níveis do TQS-Formas, a do LAYERST.DAT de
# fôrmas). DUVIDAS D-340, confirmada pelo Eng. Rodrigo em 14/11/2026 (ele ajusta as camadas depois,
# por isso o nível é editável por parte): a correspondência foi montada pela planta de fôrmas de exemplo do TQS
# (F_2_2_Planta_de_formas.DXF, REF-TQS) e pelos nomes das camadas; partes sem nível (eixo e nós da viga, apoios,
# contorno da laje, bordo, muro) ficam na layer da configuração do DWG.
NIVEL_TQS_PADRAO: dict[tuple[str, str], int] = {
    ("Viga", "face"): 1, ("Viga", "oculta"): 201, ("Viga", "titulo"): 8, ("Viga", "dimensao"): 11,
    ("Viga", "desnivel_negativo"): 60, ("Viga", "desnivel_positivo"): 60, ("Viga", "preenchimento"): 23,
    ("Pilar", "contorno"): 3, ("Pilar", "morre"): 4, ("Pilar", "preenchimento"): 6, ("Pilar", "hachura_continua"): 6,
    ("Pilar", "centro"): 242, ("Pilar", "titulo"): 9, ("Pilar", "dimensao"): 12,
    ("Laje", "titulo"): 10, ("Laje", "dimensao"): 13, ("Laje", "desnivel_negativo"): 60,
    ("Laje", "desnivel_positivo"): 60, ("Laje", "direcao"): 240, ("Laje", "paineis"): 208,
    ("Abertura", "contorno"): 241, ("Abertura", "diagonais"): 241,
    ("Escada", "contorno"): 25, ("Escada", "degraus"): 25,
    ("Cubeta", "contorno"): 251, ("Cubeta", "interno"): 252, ("Cubeta", "enchimento"): 208,
    ("Cubeta", "enchimento_trelicada"): 208,
    ("Bloco", "contorno"): 39, ("Bloco", "estacas"): 36,
    ("Cortina", "contorno"): 39, ("Cortina", "estacas"): 36,     # P.6h1: como o bloco (D-456)
    ("Furo de viga", "quadro"): 40, ("Furo de viga", "titulo"): 41,
    ("Eixo", "linha"): 205, ("Eixo", "bolha"): 205, ("Eixo", "texto"): 29,
    ("Corte", "linha"): 20, ("Corte", "texto"): 19,
    ("Cota", "linha"): 221, ("Cota", "simbolo"): 221, ("Cota", "texto"): 221,
    ("Nível", "simbolo"): 17, ("Nível", "texto"): 17,
    ("Texto", "texto"): 32,
}
NIVEL_TQS_MAXIMO = 255
_NOME_LAYER = re.compile(r"^[A-Za-z0-9_$\-]{1,255}$")


class ConfigDwgInvalida(ValueError):
    def __init__(self, erros):
        self.erros = [erros] if isinstance(erros, str) else list(erros)
        super().__init__("; ".join(self.erros))


@dataclass
class LayerDwg:
    layer: str = "0"
    cor: int = 7
    tipo_linha: str = "CONTINUOUS"
    espessura_mm: float = 0.18
    nivel_tqs: int = 0          # nível do TQS-Formas (LAYERST.DAT) que dá nome e cor à layer; 0 = sem nível (D-340)


@dataclass
class ConfigDwg:
    partes: dict[str, dict[str, LayerDwg]] = field(default_factory=dict)   # objeto → parte → layer

    def layer(self, objeto: str, parte: str) -> LayerDwg:
        return self.partes[objeto][parte]

    def layers(self) -> dict[str, list[tuple[str, str]]]:
        """Layer → partes que vão para ela (várias partes podem dividir a mesma layer)."""
        saida: dict[str, list[tuple[str, str]]] = {}
        for objeto, por_parte in self.partes.items():
            for parte, cfg in por_parte.items():
                saida.setdefault(cfg.layer, []).append((objeto, parte))
        return saida


def nome_padrao(objeto: str, parte: str) -> str:
    """OBJETO-PARTE em maiúsculas, sem acento nem espaço (Furo de viga › quadro → FURO_DE_VIGA-QUADRO)."""
    def limpo(texto: str) -> str:
        sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
        return re.sub(r"[^A-Za-z0-9]+", "_", sem_acento).strip("_").upper()
    return f"{limpo(objeto)}-{limpo(parte)}"


def lineweight(espessura_mm: float) -> float:
    """O lineweight padrão do DWG mais perto da espessura (empate: o mais fino)."""
    return min(LINEWEIGHTS_MM, key=lambda w: (round(abs(w - espessura_mm), 9), w))


def padrao(esquema: ep.Esquema | None = None) -> ConfigDwg:
    """A configuração inicial: as layers da fôrma do esquema (o padrão do programa, se não vier outro)."""
    esquema = esquema or ep.padrao()
    cfg = ConfigDwg()
    for objeto, partes in ep.PARTES.items():
        for parte in partes:
            p = esquema.propriedades(objeto, parte, "formas")
            cfg.partes.setdefault(objeto, {})[parte] = LayerDwg(
                nome_padrao(objeto, parte), int(p.nivel), TIPOS_LINHA_DWG.get(p.estilo_linha, "CONTINUOUS"),
                float(esquema.pena_impressa(p.nivel).espessura_mm), NIVEL_TQS_PADRAO.get((objeto, parte), 0))
    return cfg


def _ler_layer(dados, caminho: str, erros: list, base: LayerDwg) -> LayerDwg:
    if not isinstance(dados, dict):
        erros.append(f"{caminho}: esperado objeto")
        return base
    saida = copy.deepcopy(base)
    for chave in set(dados) - set(asdict(base)):
        erros.append(f"{caminho}.{chave}: campo desconhecido")
    if "layer" in dados:
        if isinstance(dados["layer"], str) and _NOME_LAYER.match(dados["layer"]):
            saida.layer = dados["layer"]
        else:
            erros.append(f"{caminho}.layer: só letras, algarismos, _, $ e - ({dados['layer']!r})")
    if "cor" in dados:
        v = dados["cor"]
        if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= COR_BYLAYER:
            saida.cor = v
        else:
            erros.append(f"{caminho}.cor: ACI de 1 a 255 ou 256 (BYLAYER)")
    if "tipo_linha" in dados:
        if dados["tipo_linha"] in TIPOS_LINHA_DWG.values():
            saida.tipo_linha = dados["tipo_linha"]
        else:
            erros.append(f"{caminho}.tipo_linha: um de {sorted(TIPOS_LINHA_DWG.values())}")
    if "espessura_mm" in dados:
        v = dados["espessura_mm"]
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0.0 <= v <= LINEWEIGHTS_MM[-1]:
            saida.espessura_mm = float(v)
        else:
            erros.append(f"{caminho}.espessura_mm: de 0 a {LINEWEIGHTS_MM[-1]} mm")
    if "nivel_tqs" in dados:
        v = dados["nivel_tqs"]
        if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= NIVEL_TQS_MAXIMO:
            saida.nivel_tqs = v
        else:
            erros.append(f"{caminho}.nivel_tqs: inteiro de 0 (sem nível) a {NIVEL_TQS_MAXIMO}")
    return saida


def aplicar_sobre(base: ConfigDwg, dados: dict) -> ConfigDwg:
    if not isinstance(dados, dict):
        raise ConfigDwgInvalida("configuração do DWG: esperado objeto")
    erros: list[str] = []
    for chave in set(dados) - {"formato", "versao", "descricao", "partes"}:
        erros.append(f"{chave}: campo desconhecido")
    if "formato" in dados and dados["formato"] != FORMATO:
        erros.append(f"formato: esperado {FORMATO!r}")
    if "versao" in dados and not (isinstance(dados["versao"], int) and 1 <= dados["versao"] <= VERSAO):
        erros.append(f"versao: este programa lê até a versão {VERSAO}")
    saida = copy.deepcopy(base)
    partes = dados.get("partes", {})
    if not isinstance(partes, dict):
        erros.append("partes: esperado objeto")
        partes = {}
    for objeto, por_parte in partes.items():
        if objeto not in ep.PARTES or not isinstance(por_parte, dict):
            erros.append(f"partes.{objeto}: objeto desconhecido")
            continue
        for parte, props in por_parte.items():
            if parte not in ep.PARTES[objeto]:
                erros.append(f"partes.{objeto}.{parte}: parte desconhecida")
                continue
            atual = saida.partes.get(objeto, {}).get(parte, LayerDwg())
            saida.partes.setdefault(objeto, {})[parte] = _ler_layer(props, f"partes.{objeto}.{parte}", erros, atual)
    if erros:
        raise ConfigDwgInvalida(erros)
    return saida


def para_dados(cfg: ConfigDwg, descricao: str = "") -> dict:
    dados = {"formato": FORMATO, "versao": VERSAO}
    if descricao:
        dados["descricao"] = descricao
    dados["partes"] = {o: {p: asdict(c) for p, c in partes.items()} for o, partes in cfg.partes.items()}
    return dados


def diferencas(base: ConfigDwg, cfg: ConfigDwg) -> dict:
    partes: dict = {}
    for objeto, por_parte in cfg.partes.items():
        for parte, c in por_parte.items():
            antes = base.partes.get(objeto, {}).get(parte)
            mudou = {k: v for k, v in asdict(c).items() if antes is None or getattr(antes, k) != v}
            if mudou:
                partes.setdefault(objeto, {})[parte] = mudou
    return {"partes": partes} if partes else {}


def do_edificio(sobreposicao: dict | None, esquema: ep.Esquema | None = None) -> ConfigDwg:
    """A configuração do edifício: as layers da fôrma (do esquema do edifício) com a sobreposição gravada."""
    return aplicar_sobre(padrao(esquema), sobreposicao or {})


def validar_sobreposicao(sobreposicao) -> list[str]:
    if sobreposicao == {}:
        return []
    if not isinstance(sobreposicao, dict):
        return ["configuração do DWG: esperado objeto"]
    try:
        do_edificio(sobreposicao)
    except ConfigDwgInvalida as erro:
        return erro.erros
    return []


def exportar(cfg: ConfigDwg, caminho: str | Path) -> Path:
    destino = Path(caminho)
    destino.write_text(json.dumps(para_dados(cfg, "Configuração do DWG do Estructo"), ensure_ascii=False, indent=1),
                       encoding="utf-8")
    return destino


def importar(caminho: str | Path, esquema: ep.Esquema | None = None) -> dict:
    """Lê um arquivo de configuração do DWG (completo ou parcial); devolve a sobreposição (só o que difere)."""
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise ConfigDwgInvalida(f"o arquivo não é JSON válido (linha {erro.lineno})") from None
    except (OSError, UnicodeDecodeError) as erro:
        raise ConfigDwgInvalida(f"não foi possível ler o arquivo ({erro})") from None
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ConfigDwgInvalida(f"o arquivo não é uma configuração do DWG do Estructo (formato {FORMATO!r})")
    base = padrao(esquema)
    return diferencas(base, aplicar_sobre(base, dados))
