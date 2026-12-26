"""Padrão de camadas e de textos dos detalhes típicos (DT.1). Sem Qt.

Pedido do Eng. Rodrigo (07/12/2026, thread «DET. TÍPICOS»): «organizar os detalhes típicos e disponibilizar como padrão
na lista de detalhes típicos» e «ajuste layers, formato e tamanhos de texto, para ficar padronizado de acordo com as
plantas de fôrmas». Os DXFs da biblioteca do escritório (WSE_DET-TÍPICOS_V0) chegam com mais de cem camadas (nomes do
TQS, números soltos, «0», «ESTACA_30», «TEXTARM»...) e quarenta alturas de texto. Este módulo diz, para cada entidade do
DXF, o nível do detalhe (número e nome) e a altura de texto do padrão.

Camadas. O nível do detalhe típico é o nível do TQS-Fôrmas (`documento.TIPOS_DOCUMENTO["detalhe_tipico"]` usa a tabela
«formas»), e o nome é o da camada na planta de fôrmas do escritório (LAYERST de fôrmas e a legenda de níveis do desenho
PADRÃO-PENAS da própria biblioteca: 154 hachura de concreto, 157 hachura de solo, 170 texto preto, 220 linha do ferro...):
- camada com nome do padrão de fôrmas (VIGAS, COTAS, TEXTOS, ESTACAS...): o nível dela (`CAMADAS_FORMA`);
- camada com número (o TQS grava o número quando o nível não tem nome): o próprio número;
- camada com outro nome: o apelido (`APELIDOS`: LINHACOTA → COTAS, TEXTARM → 170, HACHURA_SOLO → 157...);
- camada «0», número fora da legenda e nome sem regra: pela entidade (texto → 170; linha tracejada do TQS → 175, 176 ou
  177 pelo tipo de linha; traço com a cor 154 → 154; camada só de linhas soltas, com 100 ou mais delas → 23 HACHURA, os
  padrões de EPS, sub-base e alvenaria; o resto → VIGAS, o contorno do concreto). Hipótese D-1310.
Os ferros vão todos para o 220 («linha que representa o ferro» da legenda; FERRO, FERROLONG e FERRO-ESTRIBOS também),
a barra cortada (círculo) fica no nível em que veio (224 nos detalhes do escritório). Hipótese D-1311.

Textos (altura das maiúsculas no papel, a mesma série da planta de fôrmas, `planta.ALTURAS_TEXTO_MM` e a legenda
PADRÃO-PENAS: eixos e títulos 20 cm, nomes 16 cm, dimensões 12 cm, cotas e textos 10 cm, níveis 9 cm, em 1:50):
- título (≥ 3,6 mm no original): 4,0 mm, nível 105 «TÍTULOS» (título de todo detalhe com 4 mm, regra de 27/11/2026);
- nome (2,8 a 3,6 mm): 3,2 mm; dimensão (2,2 a 2,8 mm): 2,4 mm; texto (1,9 a 2,2 mm): 2,0 mm (cotas e textos da
  fôrma); 1,7 a 1,9 mm: 1,8 mm (os níveis, COTEXTOS);
- texto de cota (camada COTAS e os apelidos dela, como LINHACOTA): sempre 2,0 mm, centrado onde estava (Eng. Rodrigo,
  07/12/2026: «dimensão do texto da cota 2mm»);
- os outros abaixo de 1,7 mm ficam como vieram: são as chamadas dos croquis de armadura (muros, estacas, punção), que
  com 2 mm se encostam (capturas de 07/12/2026). Hipótese D-1312.
As palavras soltas de uma chamada do TQS («N2», «ø», «6.3», «C/15», um TEXT cada) viram um texto só
(`importar_dxf_detalhe._juntar_palavras`).
A fonte é a Romans de todos os desenhos (`elementos.FONTE_PADRAO`).
"""
from __future__ import annotations

import re

# --- camadas ----------------------------------------------------------------------------------------------------------
# camada com nome na planta de fôrmas do TQS → nível (LAYERST de fôrmas; os mesmos números de `config_dwg`)
CAMADAS_FORMA: dict[str, int] = {
    "VIGAS": 1, "PILNASC": 2, "PILARES": 3, "PILMOR": 4, "PILREF": 5, "PILHACH": 6, "NOMEVIGA": 8, "NOMEPIL": 9,
    "NOMELAJE": 10, "DIMVIGA": 11, "DIMPIL": 12, "DIMLAJE": 13, "NIVELELEV": 14, "METALICA": 15, "NIVELAJE": 17,
    "SECVIGA2": 18, "TITCORTES": 19, "LINCORTES": 20, "COTEXTOS": 21, "DIVISAS": 22, "HACHURA": 23, "JUNTDILAT": 24,
    "ESCADAVISTA": 25, "PARSLAJE": 28, "TITEIXOS": 29, "SECVIGA": 30, "TEXTOSREF": 31, "TEXTOS": 32, "CAPITEIS": 33,
    "PROJECOES": 34, "SENTLAJES": 35, "ESTACAS": 36, "TUBULOES": 37, "BLOCOS": 39, "FUROVIGA": 40, "TEXTO_FURO": 41,
    "VIGAINV": 201, "EIXOS": 205, "BURACO": 206, "BLOCOEPS": 208, "ESCADAPROJ": 218, "COTAS": 221, "SAPATAS": 227,
    "DIRLAJE": 240, "VAZIOS": 241, "INSPIL": 242, "PILVAR": 244, "FORPLASEXT": 251, "FORPLASINT": 252,
}
# níveis numerados da legenda de fôrmas do escritório (desenho PADRÃO-PENAS) → nome do nível no detalhe
NOMES_NUMERADOS: dict[int, str] = {
    105: "TÍTULOS", 150: "HACHURA SÓLIDA 25%", 151: "HACHURA SÓLIDA 50%", 152: "HACHURA SÓLIDA 75%",
    153: "HACHURA SÓLIDA 100%", 154: "HACHURA CONCRETO", 155: "SÓLIDO", 156: "REGIÃO DESTACADA", 157: "HACHURA SOLO",
    158: "HACHURA INCLINADA", 159: "HACHURA CRUZADA", 160: "HACHURA ALVENARIA", 161: "HACHURA INCLINADA VERDE",
    162: "HACHURA INCLINADA AZUL", 163: "HACHURA SÓLIDA AMARELA", 164: "HACHURA SÓLIDA VERMELHA",
    165: "HACHURA SÓLIDA AZUL", 166: "HACHURA ARGAMASSA", 170: "TEXTO 01", 171: "TEXTO 02", 172: "TEXTO 03",
    173: "TEXTO 04", 174: "SÍMBOLOS", 175: "EIXO PILARES", 176: "LINHA PONTILHADA", 177: "LINHA TRACEJADA",
    178: "LINHA GROSSA", 220: "FERRO", 224: "FERRO CORTADO", 239: "FERRO NO GABARITO",
}
NIVEL_TITULO, NIVEL_TEXTO, NIVEL_FERRO, NIVEL_CONTORNO = 105, 170, 220, CAMADAS_FORMA["VIGAS"]
NIVEL_HACHURA_CONCRETO = 154
NIVEL_HACHURA = CAMADAS_FORMA["HACHURA"]
MINIMO_HACHURA = 100                # linhas soltas numa camada sem regra a partir das quais ela é uma hachura
# tipo de linha do TQS (ESTILO_TQS_000n) → nível da legenda: 1 e 5 tracejadas, 2 pontilhada, 3 traço-ponto (eixo de
# pilares), 4 traço-dois-pontos (eixo)
TRACEJADOS = {"ESTILO_TQS_0001": 177, "ESTILO_TQS_0002": 176, "ESTILO_TQS_0003": 175, "ESTILO_TQS_0004": 205,
              "ESTILO_TQS_0005": 177}
# níveis que já são tracejados no padrão (os da tabela acima, VIGAINV e FORPLASINT): a linha tracejada fica neles
NIVEIS_TRACEJADOS = frozenset({*TRACEJADOS.values(), 201, 252})
COR_HACHURA_CONCRETO = 154          # cor ACI dos traços da hachura de concreto desenhados na camada «0»
# outros nomes que os DXFs do escritório trazem → nome do padrão de fôrmas ou nível numerado (D-1310, D-1311)
APELIDOS: dict[str, str | int] = {
    "LINHACOTA": "COTAS", "TEXTARM": NIVEL_TEXTO, "WSE": NIVEL_TEXTO, "INDICACAO": 174, "TITULOS": NIVEL_TITULO,
    "HACHURA_SOLO": 157, "SOLONET": 157, "SOLO": 157, "HACHURA_GERAL": "HACHURA", "HACHURA_DFS": "HACHURA",
    "DETALHES": "VIGAS", "LINHA2": "VIGAS", "L2": "VIGAS", "L4": "VIGAS", "ESTACA_30": "ESTACAS",
    "ESTACA_50": "ESTACAS", "FERRO": NIVEL_FERRO, "FERRO-ESTRIBOS": NIVEL_FERRO, "FERROLONG": NIVEL_FERRO,
}
NIVEL_MAXIMO = 255
_NUMERO = re.compile(r"^\d{1,3}$")


def _do_padrao(n: int) -> bool:
    return n in NOMES_NUMERADOS or n in CAMADAS_FORMA.values()


def nivel_da_camada(camada: str, texto: bool = False, cor: int = 256, tipo_linha: str = "",
                    hachura: bool = False) -> int:
    """Nível do padrão para uma entidade da `camada` do DXF. `texto`: TEXT/MTEXT; `cor`: ACI própria (256 = BYLAYER);
    `tipo_linha`: o efetivo (o da camada quando BYLAYER); `hachura`: a camada só tem linhas soltas, `MINIMO_HACHURA` ou
    mais.

    DT.2 (D-1313): a linha tracejada do TQS (ESTILO_TQS_000n) que cairia num nível contínuo (ESTACA_30 → ESTACAS,
    INDICACAO, DETALHES → VIGAS, os ferros FERROLONG e 220, textos 170 e 171, COTAS) vai para o nível tracejado do
    estilo dela, senão saía cheia na prancha: no levantamento dos 75 DXFs da biblioteca (07/12/2026) eram cerca de 160
    linhas, como a estaca em planta dos blocos e os ferros tracejados da punção."""
    nivel = _nivel_da_camada(camada, texto, cor, tipo_linha, hachura)
    estilo = (tipo_linha or "").upper()
    if not texto and estilo in TRACEJADOS and nivel not in NIVEIS_TRACEJADOS:
        return TRACEJADOS[estilo]
    return nivel


def _nivel_da_camada(camada: str, texto: bool, cor: int, tipo_linha: str, hachura: bool) -> int:
    nome = (camada or "0").strip().upper()
    if nome in CAMADAS_FORMA:
        return CAMADAS_FORMA[nome]
    if _NUMERO.match(nome) and _do_padrao(int(nome)):
        return int(nome)
    apelido = APELIDOS.get(nome)
    if isinstance(apelido, int):
        return apelido
    if isinstance(apelido, str):
        return CAMADAS_FORMA[apelido]
    if texto:
        return NIVEL_TEXTO
    if (tipo_linha or "").upper() in TRACEJADOS:
        return TRACEJADOS[tipo_linha.upper()]
    if cor == COR_HACHURA_CONCRETO:
        return NIVEL_HACHURA_CONCRETO
    return NIVEL_HACHURA if hachura else NIVEL_CONTORNO


def nome_do_nivel(numero: int) -> str:
    """Nome do nível no detalhe: a camada de fôrmas, o nome da legenda numerada ou «NÍVEL n»."""
    for nome, n in CAMADAS_FORMA.items():
        if n == numero:
            return nome
    return NOMES_NUMERADOS.get(numero, f"NÍVEL {numero}")


# --- textos -----------------------------------------------------------------------------------------------------------
ALTURA_TITULO_MM = 4.0          # `titulos.TITULO_DETALHE_MM` e os eixos da fôrma (TITEIXOS, 20 cm em 1:50)
ALTURA_NOME_MM = 3.2            # títulos de vigas, pilares e lajes da fôrma (`planta.ALTURAS_TEXTO_MM["titulo"]`)
ALTURA_DIMENSAO_MM = 2.4        # dimensões da fôrma (`planta.ALTURAS_TEXTO_MM["dimensao"]`)
ALTURA_TEXTO_MM = 2.0           # cotas e textos da fôrma (`estilos_cota.FORMA.texto_mm`)
ALTURA_NIVEL_MM = 1.8           # textos dos níveis (COTEXTOS, 9 cm em 1:50)
LIMITES_MM = ((3.6, ALTURA_TITULO_MM), (2.8, ALTURA_NOME_MM), (2.2, ALTURA_DIMENSAO_MM), (1.9, ALTURA_TEXTO_MM),
              (1.7, ALTURA_NIVEL_MM))


NIVEIS_DE_COTA = frozenset({CAMADAS_FORMA["COTAS"]})
ALTURA_COTA_MM = 2.0            # texto de cota (Eng. Rodrigo, 07/12/2026), o de `estilos_cota.FORMA.texto_mm`


def altura_padrao(altura_mm: float, nivel: int = 0) -> float:
    """Altura do texto no papel (mm) no padrão de fôrmas, pela altura original no papel e o nível (D-1312): cota
    sempre 2 mm; os outros abaixo de 1,7 mm ficam com a original (croquis de armadura)."""
    if nivel in NIVEIS_DE_COTA:
        return ALTURA_COTA_MM
    for limite, altura in LIMITES_MM:
        if altura_mm >= limite - 1e-9:
            return altura
    return altura_mm


def nivel_do_texto(nivel: int, altura_mm: float) -> int:
    """O texto que vira título (≥ 3,6 mm no original) vai para o nível dos títulos; os outros ficam no da camada."""
    return NIVEL_TITULO if altura_padrao(altura_mm, nivel) == ALTURA_TITULO_MM else nivel




# --- saída na prancha -------------------------------------------------------------------------------------------------
DESCRICAO_CAMADA = "Estructo: detalhe típico no padrão de fôrmas"     # marca as camadas para o PDF (cor da pena)


def e_padronizado(doc) -> bool:
    """O documento é um detalhe típico com os níveis do padrão de fôrmas (DT.1): algum nível com número e nome do
    padrão. Os detalhes de antes (tudo no nível 1 «Geral») e os desenhados à mão seguem a saída de antes."""
    if getattr(doc, "tipo", "") != "detalhe_tipico":
        return False
    return any(nome_do_nivel(n.numero) == n.nome and not n.nome.startswith("NÍVEL ") for n in doc.niveis)


def camada_do_nivel(numero: int, camadas: dict | None = None, tabelas=None) -> tuple[str, int, str]:
    """(camada, cor ACI, tipo de linha) do nível na planta de fôrmas: a da biblioteca padronizada (`camadas`, lida da
    legenda do escritório); sem ela, o nome do padrão de fôrmas ou o número, com a cor da tabela de fôrmas importada
    (Preferências › Camadas) ou, sem tabela, a do número (D-136)."""
    c = (camadas or {}).get(str(numero))
    if c:
        return c["camada"], int(c["cor"]), c["tipo_linha"]
    nome = next((k for k, n in CAMADAS_FORMA.items() if n == numero), str(numero))
    cor = None
    tabela = (tabelas or {}).get("formas")
    if tabela is not None:
        nome = tabela.camada(numero) or nome
        cor = tabela.cor(numero)
    return nome, int(cor) if cor and 1 <= cor <= 255 else int(numero), "CONTINUOUS"


# --- categorias da lista (DT.3) ---------------------------------------------------------------------------------------
# Ordem da lista: a da emissão das pranchas (fundações e muros, pilares, vigas, lajes, protendidas, escadas), depois os
# complementos (reservatórios, pisos, fôrmas) e os gerais (D-1314).
ORDEM_CATEGORIAS = ("Fundações", "Muros de arrimo", "Pilares", "Vigas", "Lajes", "Protensão", "Escadas", "Reservatórios",
                    "Pisos", "Fôrmas", "Gerais")
# detalhe da biblioteca do escritório que estava na pasta errada → categoria pelo conteúdo (D-1314)
CATEGORIA_PELO_CONTEUDO = {
    "TELA-PISO-Q92A": "Pisos", "TELA-PISO-Q92B": "Pisos",       # telas de piso (estavam em DETALHES-LAJES)
    "DET-REFORCO-FUROS": "Lajes",       # «reforço para furos em lajes», laje maciça também (estava em DETALHES-PROTENSÃO)
    "DET-VIGA-PROTENDIDA": "Protensão",  # junto dos outros detalhes de protensão
    "PADRÃO-PENAS": "Gerais",            # é a legenda de níveis e penas do escritório, não um detalhe de fôrma
}
# nome do arquivo que não diz o que o desenho é: o DWG «FOR-FURO-VIGA» do escritório é cópia byte a byte do FOR-JUNTA-01
# (detalhe das juntas de dilatação; conferido pelo hash do DWG e do DXF em 07/12/2026). A biblioteca não tem detalhe de
# furo em viga (D-1315).
NOME_PELO_CONTEUDO = {"FOR-FURO-VIGA": "FOR-JUNTA-01"}


def _chave_natural(nome: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", nome)]


def organizar(detalhes, categorias) -> tuple[list, list]:
    """DT.3: nomes e categorias pelo conteúdo do desenho, categorias na `ORDEM_CATEGORIAS` (as outras depois, na ordem em
    que estavam) e detalhes em ordem natural de nome dentro de cada categoria (ESTACA-Ø30 antes de ESTACA-Ø100). Muda os
    detalhes no lugar e devolve (detalhes, categorias) na ordem nova."""
    for d in detalhes:
        d.nome = NOME_PELO_CONTEUDO.get(d.nome.upper(), d.nome)
        d.categoria = CATEGORIA_PELO_CONTEUDO.get(d.nome.upper(), d.categoria)
    usadas = list(dict.fromkeys([*categorias, *(d.categoria for d in detalhes)]))
    ordem = [c for c in ORDEM_CATEGORIAS if c in usadas or c in ("Escadas", "Gerais")]
    ordem += [c for c in usadas if c not in ordem]
    posicao = {c: k for k, c in enumerate(ordem)}
    detalhes = sorted(detalhes, key=lambda d: (posicao[d.categoria], _chave_natural(d.nome)))
    return detalhes, ordem


# DT.2c (07/12/2026, revisão do Eng. Rodrigo: «igual ao original»): critérios das chamadas e hachuras dos típicos
SETA_CHAMADA_TIPICOS_MM = 1.5            # seta das chamadas dos típicos, como nos DXFs do escritório (mm de papel)
# hachuras sólidas plotadas pretas no original (o selante do piso): 75 %, 100 % e «SÓLIDO»
NIVEIS_SOLIDO_PRETO = frozenset({152, 153, 155})
