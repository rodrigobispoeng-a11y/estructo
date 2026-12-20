"""Layers do DXF das plantas no padrão do escritório (20/12/2026, Eng. Rodrigo, com o modelo «LAYERS-DXF.dxf»: «quero
que as layers do DXF saiam exatamente nesse modelo, com as mesmas cores, espessura e layers como padrão»). Sem Qt.

O modelo fica em `dados/layers-escritorio.json` (só a tabela de layers e os tipos de linha, tirados do DXF modelo por
`tools/extrair_layers_escritorio.py`; o desenho do modelo não vem para o repositório): 78 layers com o nome, a cor
ACI, o tipo de linha e a espessura «Padrão» (lineweight −3: a pena sai pela CTB do escritório, pela cor), na ordem do
modelo, com as mesmas plotável/congelada.

A conversão é feita só no arquivo que o usuário recebe (`aplicar`), depois de montado o DXF da planta: o PDF, a tela
do editor de folhas e a emissão continuam lendo o DXF interno, cujas layers (PILAR-CONTORNO, VIGA-PROTENDIDA...)
guiam as cores e penas do PDF. Cada entidade vai para a layer do modelo da parte de onde saiu (`partes`: objeto ›
parte do esquema de plotagem → layer), com cor, tipo de linha e espessura BYLAYER. Hipóteses da correspondência
(partes que o modelo não tem, como a escada e o eixo da viga): DUVIDAS D-2390.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ARQUIVO = Path(__file__).parent / "dados" / "layers-escritorio.json"
FORMATO = "estructo-layers-escritorio"
ESPESSURA_PADRAO = -3            # lineweight «Padrão» (DEFAULT) do DWG: a pena vem da CTB
SEM_LAYER = ("0", "DEFPOINTS")
# os tipos de linha do Estructo estão em décimos de cm de papel × LTSCALE; os do modelo (TQS) em cm × LTSCALE 5:
# o mesmo traço no papel com o padrão do modelo × 10 (ESTILO_TQS_0001 0,7/−0,3 → 7/−3, como `planta_dxf`)
FATOR_TIPO_LINHA = 10.0
SUFIXO_TRACEJADO = "-TRACEJADO"      # `locacao_estacas.config_da_locacao`
TIPO_TRACEJADO = "ESTILO_TQS_0001"


@dataclass(frozen=True)
class LayerModelo:
    nome: str
    cor: int
    tipo_linha: str = "CONTINUOUS"
    espessura: int = ESPESSURA_PADRAO
    cor_verdadeira: int | None = None
    plotavel: bool = True
    congelada: bool = False
    desligada: bool = False


@dataclass
class Modelo:
    layers: list[LayerModelo] = field(default_factory=list)
    tipos_linha: dict[str, tuple[str, tuple[float, ...]]] = field(default_factory=dict)   # nome → (descrição, padrão)
    partes: dict[str, dict[str, str]] = field(default_factory=dict)
    apelidos: dict[str, str] = field(default_factory=dict)           # NOME (maiúsculas) → layer do modelo

    def layer(self, nome: str) -> LayerModelo | None:
        alvo = nome.upper()
        return next((l for l in self.layers if l.nome.upper() == alvo), None)

    def layer_da_parte(self, objeto: str, parte: str) -> str | None:
        return self.partes.get(objeto, {}).get(parte)


@lru_cache(maxsize=1)
def modelo() -> Modelo:
    dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
    if dados.get("formato") != FORMATO:
        raise ValueError(f"{ARQUIVO.name}: formato {dados.get('formato')!r} (esperado {FORMATO!r})")
    layers = [LayerModelo(l["nome"], int(l["cor"]), l.get("tipo_linha", "CONTINUOUS"),
                          int(l.get("espessura", ESPESSURA_PADRAO)), l.get("cor_verdadeira"),
                          bool(l.get("plotavel", True)), bool(l.get("congelada", False)),
                          bool(l.get("desligada", False))) for l in dados["layers"]]
    tipos = {n: (t.get("descricao", ""), tuple(float(v) for v in t["padrao"]))
             for n, t in dados.get("tipos_linha", {}).items()}
    return Modelo(layers, tipos, dados.get("partes", {}),
                  {k.upper(): v for k, v in dados.get("apelidos", {}).items()})


def mapa_de_layers(config=None, m: Modelo | None = None) -> dict[str, str]:
    """Layer interna (MAIÚSCULAS) → layer do modelo: o nome padrão OBJETO-PARTE e o nome da configuração do DWG do
    edifício (`config`) de cada parte, os apelidos (LAYERST.DAT do TQS) e as próprias layers do modelo."""
    from estructo.desenho import config_dwg as cd
    m = m or modelo()
    mapa: dict[str, str] = {}
    for l in m.layers:
        mapa[l.nome.upper()] = l.nome
    mapa.update(m.apelidos)
    for objeto, partes in m.partes.items():
        for parte, destino in partes.items():
            mapa[cd.nome_padrao(objeto, parte).upper()] = destino
    if config is not None:
        for objeto, partes in config.partes.items():
            for parte, c in partes.items():
                destino = m.layer_da_parte(objeto, parte)
                if destino is not None:
                    mapa[c.layer.upper()] = destino
    return mapa


def _destino(nome: str, mapa: dict[str, str]) -> str | None:
    from estructo.desenho import planta_dxf as pd
    chave = nome.upper()
    if chave in mapa:
        return mapa[chave]
    # D-1747: o EPS sobre a hachura volta para a layer do EPS; D-1603: o bloco tracejado da locação, para a do bloco
    for sufixo in (pd.SUFIXO_EPS_SOBRE_HACHURA.upper(), SUFIXO_TRACEJADO):
        if chave.endswith(sufixo):
            return mapa.get(chave[: -len(sufixo)])
    return None


def _garantir_tipo_linha(dxf, nome: str, m: Modelo) -> str:
    if nome in dxf.linetypes:
        return nome
    if nome.upper() == "CONTINUOUS" or nome not in m.tipos_linha:
        return "CONTINUOUS"
    from estructo.desenho import planta_dxf as pd
    descricao, padrao = m.tipos_linha[nome]
    if nome.upper() == "ESTILO_TQS_0004":
        # o traço longo e dois curtos dos eixos já aprovado na planta (07/12/2026), com o nome da layer EIXOS do modelo
        valores = list(pd.PADRAO_EIXO_PRINCIPAL)
    else:
        valores = [v * FATOR_TIPO_LINHA for v in padrao]
    dxf.linetypes.add(nome, pattern=valores, description=descricao)
    return nome


def _entidades(dxf):
    for bloco in dxf.blocks:            # o espaço do modelo, o do papel e os blocos (EPS, cubetas)
        yield from bloco


def aplicar(dxf, config=None, m: Modelo | None = None) -> dict[str, int]:
    """Leva o DXF da planta para as layers do modelo do escritório, no próprio documento: cada entidade (também dentro
    dos blocos) na layer do modelo da parte dela, com cor, tipo de linha e espessura BYLAYER; a tabela de layers vira a
    do modelo, na ordem dele (as 78, usadas ou não); layer interna sem correspondência fica como estava. Devolve
    layer do modelo → entidades que foram para ela."""
    m = m or modelo()
    mapa = mapa_de_layers(config, m)
    contagem: dict[str, int] = {}
    restantes: set[str] = set()
    for e in _entidades(dxf):
        if not e.dxf.hasattr("layer"):
            continue
        atual = e.dxf.layer
        destino = _destino(atual, mapa)
        if destino is None:
            if atual.upper() not in SEM_LAYER:
                restantes.add(atual)
            continue
        e.dxf.layer = destino
        tracejada = atual.upper().endswith(SUFIXO_TRACEJADO)
        contagem[destino] = contagem.get(destino, 0) + 1
        for atributo, porLayer in (("color", 256), ("lineweight", -1)):
            if e.dxf.hasattr(atributo):
                e.dxf.set(atributo, porLayer)
        for atributo in ("true_color", "transparency"):
            if e.dxf.hasattr(atributo):
                e.dxf.discard(atributo)
        if tracejada:
            # D-1603 (Eng. Rodrigo, 10/12/2026): o contorno do bloco da locação das estacas continua tracejado, com o
            # traço da VIGAINV do modelo, na layer do bloco
            e.dxf.linetype = _garantir_tipo_linha(dxf, TIPO_TRACEJADO, m)
        elif e.dxf.hasattr("linetype") and e.dxf.linetype.upper() not in ("BYLAYER", "BYBLOCK"):
            e.dxf.linetype = "BYLAYER"
    _tabela_do_modelo(dxf, m, restantes)
    return contagem


def _tabela_do_modelo(dxf, m: Modelo, restantes: set[str]) -> None:
    """A tabela de layers do modelo, na ordem dele; as layers internas que ninguém mais usa saem."""
    guardadas = {}
    for nome in restantes:
        if nome in dxf.layers:
            l = dxf.layers.get(nome)
            guardadas[nome] = (l.dxf.color, l.dxf.get("linetype", "CONTINUOUS"), l.dxf.get("lineweight", -3))
    for l in list(dxf.layers):
        if l.dxf.name != "0":                       # a 0 não sai; as outras voltam na ordem do modelo
            dxf.layers.remove(l.dxf.name)
    for lm in m.layers:
        tipo = _garantir_tipo_linha(dxf, lm.tipo_linha, m)
        if lm.nome == "0":
            camada = dxf.layers.get(lm.nome)
            camada.dxf.color, camada.dxf.linetype = lm.cor, tipo
        else:
            camada = dxf.layers.add(lm.nome, color=lm.cor, linetype=tipo)
        camada.dxf.lineweight = lm.espessura
        if lm.cor_verdadeira is not None:
            camada.dxf.true_color = lm.cor_verdadeira
        camada.dxf.plot = 1 if lm.plotavel else 0
        if lm.congelada:
            camada.freeze()
        if lm.desligada:
            camada.off()
    for nome, (cor, tipo, peso) in sorted(guardadas.items()):
        if nome not in dxf.layers:
            camada = dxf.layers.add(nome, color=abs(cor) or 7,
                                    linetype=tipo if tipo in dxf.linetypes else "CONTINUOUS")
            camada.dxf.lineweight = peso


def aplicar_no_arquivo(caminho, config=None) -> dict[str, int]:
    """Lê o DXF gravado, leva para as layers do modelo e grava por cima."""
    import ezdxf
    dxf = ezdxf.readfile(str(caminho))
    contagem = aplicar(dxf, config)
    dxf.saveas(str(caminho))
    return contagem
