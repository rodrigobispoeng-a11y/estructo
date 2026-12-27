"""Esquema de plotagem da planta (J.14, pedido do Eng. Rodrigo de 11/11/2026 00h57, respostas de 01h06). Sem Qt.

Cada parte de cada objeto da planta (a face da viga, o eixo dela, o título, a hachura do pilar...) tem quatro
propriedades em cada um dos três estados da vista:

- nível: a cor na tela, índice de 1 a 255 (paleta ACI dos CADs, como os níveis do TQS);
- hachura: o nível da hachura (0 = sem hachura) e a transparência dela, de 0 (opaca) a 100 %;
- estilo de linha: um de `TIPOS_LINHA`; o traço é em mm de papel e segue a escala da vista;
- espessura na tela, em pixels.

Além delas, `visivel` diz se a parte aparece no estado. Os estados são o modelador (edição), a verificação
(Ctrl+Shift+V: nós, eixos, ícones de apoio) e as fôrmas (Ctrl+P: só o que vai para a prancha, sem edição).

Só o estado fôrmas passa pela conversão: o nível vira a cor e a espessura impressas (`Conversao`), como a tabela de
penas de um CTB. Formato próprio em JSON (arquivo `.LAYER`), configurável pelo usuário. Há o esquema padrão do
programa (`dados/esquema-plotagem-padrao.LAYER`); cada edifício guarda no modelo só o que muda em relação a ele
(`Edificio.esquema_plotagem`), e o esquema completo pode ser exportado e importado para outros usuários.
Hipóteses (lista de partes, níveis e espessuras iniciais): DUVIDAS D-64. Substitui a tabela de penas da D-62.
"""
from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

FORMATO = "estructo-esquema-plotagem"
VERSAO = 1
ESTADOS = ("modelador", "verificacao", "formas")
NOMES_ESTADOS = {"modelador": "Modelador", "verificacao": "Verificação (Ctrl+Shift+V)",
                 "formas": "Fôrmas (Ctrl+P)"}
TIPOS_LINHA = ("Contínua", "Tracejada", "Traço-ponto", "Pontilhada", "Traço-dois-pontos", "Traço longo-traço")
# traço e espaço em mm de papel (seguem a escala da vista, J.14b): risco, vão, risco, vão...
PADROES_TRACO_MM = {"Contínua": (), "Tracejada": (3.0, 1.5), "Traço-ponto": (6.0, 1.5, 0.5, 1.5),
                    "Pontilhada": (0.5, 1.5), "Traço-dois-pontos": (6.0, 1.5, 0.5, 1.5, 0.5, 1.5),
                    "Traço longo-traço": (8.0, 1.5, 2.0, 1.5)}   # eixo da viga (Rodrigo, 11/11/2026 02h39)
# padrão da hachura (pedido de 11/11/2026 09h12: o desnível com cor, opacidade e padrão configuráveis); "Sólida" é o
# preenchimento cheio de antes
PADROES_HACHURA = ("Sólida", "Diagonal", "Diagonal invertida", "Cruzada", "Cruzada diagonal", "Horizontal",
                   "Vertical", "Pontilhada")
NIVEIS = (1, 255)
ESPESSURA_TELA_PX = (1, 10)
ESPESSURA_IMPRESSA_MM = (0.05, 2.0)
ARQUIVO_PADRAO = Path(__file__).parent / "dados" / "esquema-plotagem-padrao.LAYER"

# objeto → partes (nome da parte → tipo, que diz quais propriedades a janela mostra: linha, hachura ou texto)
PARTES: dict[str, dict[str, str]] = {
    "Pilar": {"contorno": "linha", "preenchimento": "hachura", "hachura_continua": "linha", "morre": "linha",
              "centro": "linha", "titulo": "texto", "dimensao": "texto"},
    "Viga": {"face": "linha", "oculta": "linha",       # T.10f: face rente ao fundo da laje (viga invertida), tracejada
             "preenchimento": "hachura", "eixo": "linha", "no": "linha", "apoio": "linha",
             "titulo": "texto", "dimensao": "texto", "desnivel_negativo": "hachura", "desnivel_positivo": "hachura",
             # 09/12/2026 (Eng. Rodrigo, folha 012 da OBRA-3): a viga protendida com fundo amarelo e listras laranja
             "protendida": "hachura", "protendida_listras": "hachura"},
    "Laje": {"contorno": "linha", "preenchimento": "hachura", "titulo": "texto", "dimensao": "texto",
             "desnivel_negativo": "hachura", "desnivel_positivo": "hachura",
             "paineis": "linha",                       # PRE.8: painéis alveolares
             "direcao": "linha",                       # P.11a: símbolo da direção das vigotas (P.7l1: layer própria)
             # 13/12/2026 (Eng. Rodrigo): rampa com hachura laranja transparente e a linha de interrupção à meia altura
             "rampa": "hachura", "rampa_interrupcao": "linha"},
    "Abertura": {"contorno": "linha", "diagonais": "linha"},
    "Bordo": {"linha": "linha"},
    "Escada": {"contorno": "linha", "degraus": "linha"},       # K.9b3: lance de escada (degraus e seta de subida)
    "Cubeta": {"contorno": "linha", "interno": "linha",        # P.14: cubetas (pegada e a outra face)
               "enchimento": "linha",                          # P.14b2: bloco de enchimento (EPS)
               "enchimento_trelicada": "linha"},               # 05/12/2026: o EPS da laje treliçada (parte própria)
    "Muro": {"contorno": "linha", "preenchimento": "hachura", "base": "linha", "titulo": "texto",
             "dimensao": "texto"},                     # P.6c2: muro de arrimo (fuste em planta e a base tracejada)
    "Parede": {"contorno": "linha", "preenchimento": "hachura", "titulo": "texto",
               "dimensao": "texto"},                   # PS.3b: parede de concreto da piscina (como a viga)
    "Bloco": {"contorno": "linha", "preenchimento": "hachura", "concreto": "linha", "estacas": "linha", "titulo": "texto",
              "dimensao": "texto"},                    # Q.2b2: bloco sobre estacas (contorno e estacas tracejadas)
    "Cortina": {"contorno": "linha", "preenchimento": "hachura", "estacas": "linha", "titulo": "texto",
                "dimensao": "texto"},                  # P.6h1: viga de coroamento e as estacas tracejadas embaixo
    "Sondagem": {"contorno": "linha", "preenchimento": "hachura", "titulo": "texto",
                 "dimensao": "texto"},                 # P.17f: furo de sondagem (círculo com a cruz)
    "Furo de viga": {"quadro": "linha", "titulo": "texto"},
    "Consolo": {"contorno": "linha", "titulo": "texto"},           # P.12e1c
    "Volumetria": {"projecao": "linha"},          # N.2: projeção tracejada dos sólidos de volumetria
    "Vizinho": {"linha": "linha"},
    "Eixo": {"linha": "linha", "bolha": "linha", "texto": "texto"},
    "Corte": {"linha": "linha", "texto": "texto",
              "secao": "hachura"},              # 23/11/2026: preenchimento da seção rebatida (cinza médio)
    "Cota": {"linha": "linha", "simbolo": "linha", "texto": "texto"},
    "Texto": {"texto": "texto"},
    "Nota": {"caixa": "hachura", "texto": "texto"},
    "Nível": {"simbolo": "linha", "texto": "texto"},
    "Inclinação": {"seta": "linha", "texto": "texto"},
    "Título": {"texto": "texto", "linha": "linha",
               "quadro": "linha",                     # EO.3: quadro tracejado do pavimento encartado na folha vizinha
               "limite": "linha"},                    # EO.1 002: limite do terreno da locação geral (tracejado, 0,5)
    "Nuvem": {"linha": "linha", "texto": "texto"},
    "Chamada": {"linha": "linha", "texto": "texto"},
    "Tag": {"forma": "linha", "texto": "texto"},
    # 23/11/2026 10h26 (Eng. Rodrigo): cargas com item próprio nos parâmetros de visualização; ligadas por padrão no
    # modelo, ocultas nas fôrmas
    "Carga": {"simbolo": "linha", "texto": "texto"},
}
NOMES_PARTES = {"contorno": "Contorno", "preenchimento": "Preenchimento", "hachura_continua": "Hachura (continua)",
                "morre": "Pilar que morre", "titulo": "Título", "dimensao": "Dimensão", "face": "Faces",
                "eixo": "Eixo", "no": "Nós", "apoio": "Ícone de apoio", "diagonais": "Diagonais", "linha": "Linha",
                "quadro": "Quadro", "limite": "Limite do terreno", "bolha": "Bolha", "texto": "Texto", "simbolo": "Símbolo", "caixa": "Caixa",
                "seta": "Seta", "forma": "Forma", "centro": "Ponto do centro (CG)",
                "desnivel_negativo": "Desnível − (rebaixo)", "desnivel_positivo": "Desnível +",
                "protendida": "Viga protendida (fundo)", "protendida_listras": "Viga protendida (listras)",
                "projecao": "Projeção", "degraus": "Degraus e seta", "base": "Base (projeção)",
                "interno": "Face menor", "estacas": "Estacas", "secao": "Seção rebatida",
                "paineis": "Painéis alveolares", "direcao": "Direção das vigotas", "oculta": "Faces ocultas", "enchimento": "Bloco de enchimento (EPS)",
                "enchimento_trelicada": "Bloco de EPS da treliçada", "rampa": "Rampa (hachura)",
                "rampa_interrupcao": "Rampa (linha de interrupção)",
                "concreto": "Hachura de concreto (agregados)"}


class EsquemaInvalido(ValueError):
    def __init__(self, erros):
        self.erros = [erros] if isinstance(erros, str) else list(erros)
        super().__init__("; ".join(self.erros))


@dataclass
class Propriedades:
    visivel: bool = True
    nivel: int = 7                       # cor na tela (ACI 1–255)
    hachura_nivel: int = 0               # 0 = sem hachura
    hachura_transparencia: int = 0       # %, 0 opaca a 100 invisível
    hachura_padrao: str = "Sólida"       # um de PADROES_HACHURA
    estilo_linha: str = "Contínua"
    espessura_px: int = 1                # na tela


@dataclass
class Conversao:
    """Nível → pena impressa (só no estado fôrmas)."""
    cor: str = "#000000"
    espessura_mm: float = 0.18


@dataclass
class Esquema:
    partes: dict[str, dict[str, dict[str, Propriedades]]] = field(default_factory=dict)   # objeto → parte → estado
    conversao: dict[int, Conversao] = field(default_factory=dict)                         # nível → pena impressa

    def propriedades(self, objeto: str, parte: str, estado: str) -> Propriedades:
        return self.partes[objeto][parte][estado]

    def pena_impressa(self, nivel: int) -> Conversao:
        return self.conversao.get(int(nivel), Conversao())


# --- paleta ACI (índice de cor dos CADs) -------------------------------------------------------------------------
_ACI_FIXAS = {1: (255, 0, 0), 2: (255, 255, 0), 3: (0, 255, 0), 4: (0, 255, 255), 5: (0, 0, 255), 6: (255, 0, 255),
              7: (255, 255, 255), 8: (128, 128, 128), 9: (192, 192, 192)}
_ACI_CINZAS = {250: (51, 51, 51), 251: (80, 80, 80), 252: (105, 105, 105), 253: (130, 130, 130), 254: (190, 190, 190),
               255: (255, 255, 255)}
# 10–249: 24 matizes de 15° (10, 20, ..., 240) × 5 brilhos (1,00; 0,65; 0,50; 0,30; 0,15) × cheio/claro (par/ímpar)
_BRILHOS = (1.0, 0.65, 0.5, 0.3, 0.15)


def cor_aci(nivel: int, fundo_escuro: bool = True) -> str:
    """#RRGGBB do índice ACI. A cor 7 é branca no fundo escuro e preta no claro, como nos CADs; no fundo claro os
    cinzas (8, 9, 250–254) também se invertem (o cinza-escuro de preenchimento vira cinza-claro, D-64). Construção da
    paleta pelo padrão do AutoCAD (matiz a cada 15°, cinco brilhos, versão cheia e esbatida), aproximada (D-64)."""
    n = int(nivel)
    if not NIVEIS[0] <= n <= NIVEIS[1]:
        raise ValueError(f"nível fora de 1 a 255 ({nivel})")
    if n == 7 and not fundo_escuro:
        rgb = (0, 0, 0)
    elif n in _ACI_FIXAS:
        rgb = _ACI_FIXAS[n]
        if not fundo_escuro and n in (8, 9):
            rgb = tuple(255 - c for c in rgb)
    elif n in _ACI_CINZAS:
        rgb = _ACI_CINZAS[n] if fundo_escuro or n == 255 else tuple(255 - c for c in _ACI_CINZAS[n])
    else:
        matiz = (n // 10 - 1) * 15.0
        resto = n % 10
        brilho = _BRILHOS[resto // 2]
        saturacao = 1.0 if resto % 2 == 0 else 0.5
        rgb = _hsv(matiz, saturacao, brilho)
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _hsv(h: float, s: float, v: float) -> tuple[int, int, int]:
    c = v * s
    x = c * (1 - abs((h / 60.0) % 2 - 1))
    m = v - c
    r, g, b = ((c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x))[int(h // 60) % 6]
    return tuple(int(round((q + m) * 255)) for q in (r, g, b))


# --- leitura e gravação --------------------------------------------------------------------------------------------
def _cor_valida(cor) -> bool:
    return isinstance(cor, str) and len(cor) == 7 and cor[0] == "#" and all(c in "0123456789abcdefABCDEF"
                                                                            for c in cor[1:])


def _inteiro(v, minimo, maximo) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and minimo <= v <= maximo


def _ler_propriedades(dados, caminho: str, erros: list, base: Propriedades) -> Propriedades:
    if not isinstance(dados, dict):
        erros.append(f"{caminho}: esperado objeto")
        return base
    conhecidos = set(asdict(base))
    for chave in set(dados) - conhecidos:
        erros.append(f"{caminho}.{chave}: propriedade desconhecida")
    p = copy.deepcopy(base)
    for chave, valor in dados.items():
        if chave in conhecidos:
            setattr(p, chave, valor)
    if not isinstance(p.visivel, bool):
        erros.append(f"{caminho}.visivel: deve ser true ou false")
    if not _inteiro(p.nivel, *NIVEIS):
        erros.append(f"{caminho}.nivel: inteiro de 1 a 255 ({p.nivel!r})")
    if not _inteiro(p.hachura_nivel, 0, NIVEIS[1]):
        erros.append(f"{caminho}.hachura_nivel: inteiro de 0 (sem hachura) a 255 ({p.hachura_nivel!r})")
    if not _inteiro(p.hachura_transparencia, 0, 100):
        erros.append(f"{caminho}.hachura_transparencia: inteiro de 0 a 100 % ({p.hachura_transparencia!r})")
    if p.hachura_padrao not in PADROES_HACHURA:
        erros.append(f"{caminho}.hachura_padrao: desconhecido ({p.hachura_padrao!r})")
    if p.estilo_linha not in TIPOS_LINHA:
        erros.append(f"{caminho}.estilo_linha: desconhecido ({p.estilo_linha!r})")
    if not _inteiro(p.espessura_px, *ESPESSURA_TELA_PX):
        erros.append(f"{caminho}.espessura_px: inteiro de {ESPESSURA_TELA_PX[0]} a {ESPESSURA_TELA_PX[1]} "
                     f"({p.espessura_px!r})")
    return p


def _ler_conversao(dados, caminho: str, erros: list) -> Conversao | None:
    if not isinstance(dados, dict) or set(dados) - {"cor", "espessura_mm"}:
        erros.append(f"{caminho}: esperado {{\"cor\", \"espessura_mm\"}}")
        return None
    cor, esp = dados.get("cor", "#000000"), dados.get("espessura_mm", 0.18)
    ok = True
    if not _cor_valida(cor):
        erros.append(f"{caminho}.cor: use #RRGGBB ({cor!r})")
        ok = False
    if not (isinstance(esp, (int, float)) and not isinstance(esp, bool)
            and ESPESSURA_IMPRESSA_MM[0] <= esp <= ESPESSURA_IMPRESSA_MM[1]):      # NaN falha a comparação
        erros.append(f"{caminho}.espessura_mm: de {ESPESSURA_IMPRESSA_MM[0]:g} a {ESPESSURA_IMPRESSA_MM[1]:g} mm "
                     f"({esp!r})")
        ok = False
    return Conversao(cor.upper(), float(esp)) if ok else None


def aplicar_sobre(base: Esquema, dados: dict, completo: bool = False) -> Esquema:
    """O esquema `base` com o que `dados` define por cima (formato do arquivo, ver `para_dados`). Com `completo`,
    `dados` tem de trazer todas as partes, estados e níveis (o arquivo padrão). EsquemaInvalido com todos os erros."""
    if not isinstance(dados, dict):
        raise EsquemaInvalido("esquema de plotagem: esperado objeto")
    erros: list[str] = []
    for chave in set(dados) - {"formato", "versao", "descricao", "partes", "conversao"}:
        erros.append(f"{chave}: campo desconhecido")
    if "formato" in dados and dados["formato"] != FORMATO:
        erros.append(f"formato: esperado {FORMATO!r}")
    if "versao" in dados and not (_inteiro(dados["versao"], 1, VERSAO)):
        erros.append(f"versao: este programa lê até a versão {VERSAO} ({dados['versao']!r})")
    saida = copy.deepcopy(base)
    partes = dados.get("partes", {})
    if not isinstance(partes, dict):
        erros.append("partes: esperado objeto")
        partes = {}
    for objeto, por_parte in partes.items():
        if objeto not in PARTES:
            erros.append(f"partes.{objeto}: objeto desconhecido")
            continue
        if not isinstance(por_parte, dict):
            erros.append(f"partes.{objeto}: esperado objeto")
            continue
        for parte, por_estado in por_parte.items():
            if parte not in PARTES[objeto]:
                erros.append(f"partes.{objeto}.{parte}: parte desconhecida")
                continue
            if not isinstance(por_estado, dict):
                erros.append(f"partes.{objeto}.{parte}: esperado objeto")
                continue
            for estado, props in por_estado.items():
                if estado not in ESTADOS:
                    erros.append(f"partes.{objeto}.{parte}.{estado}: estado desconhecido")
                    continue
                atual = saida.partes.get(objeto, {}).get(parte, {}).get(estado, Propriedades())
                novo = _ler_propriedades(props, f"partes.{objeto}.{parte}.{estado}", erros, atual)
                saida.partes.setdefault(objeto, {}).setdefault(parte, {})[estado] = novo
    conversao = dados.get("conversao", {})
    if not isinstance(conversao, dict):
        erros.append("conversao: esperado objeto")
        conversao = {}
    for chave, valor in conversao.items():
        try:
            nivel = int(chave)
        except (TypeError, ValueError):
            nivel = None
        if nivel is None or str(nivel) != str(chave) or not NIVEIS[0] <= nivel <= NIVEIS[1]:
            erros.append(f"conversao.{chave}: nível de 1 a 255")
            continue
        pena = _ler_conversao(valor, f"conversao.{chave}", erros)
        if pena is not None:
            saida.conversao[nivel] = pena
    if completo:
        for objeto, partes_obj in PARTES.items():
            for parte in partes_obj:
                for estado in ESTADOS:
                    if estado not in saida.partes.get(objeto, {}).get(parte, {}):
                        erros.append(f"partes.{objeto}.{parte}.{estado}: faltando no esquema completo")
        faltam = [n for n in range(NIVEIS[0], NIVEIS[1] + 1) if n not in saida.conversao]
        if faltam:
            erros.append(f"conversao: faltam os níveis {faltam[:5]}{'...' if len(faltam) > 5 else ''}")
    if erros:
        raise EsquemaInvalido(erros)
    return saida


def para_dados(esquema: Esquema, descricao: str = "") -> dict:
    """O esquema completo no formato do arquivo .LAYER (JSON; níveis da conversão como texto)."""
    dados = {"formato": FORMATO, "versao": VERSAO}
    if descricao:
        dados["descricao"] = descricao
    dados["partes"] = {o: {p: {e: asdict(pr) for e, pr in estados.items()} for p, estados in partes.items()}
                       for o, partes in esquema.partes.items()}
    dados["conversao"] = {str(n): asdict(c) for n, c in sorted(esquema.conversao.items())}
    return dados


def diferencas(base: Esquema, esquema: Esquema) -> dict:
    """Só o que o esquema muda em relação à base (o que o edifício guarda no modelo)."""
    partes: dict = {}
    for objeto, por_parte in esquema.partes.items():
        for parte, por_estado in por_parte.items():
            for estado, props in por_estado.items():
                antes = base.partes.get(objeto, {}).get(parte, {}).get(estado)
                mudou = {k: v for k, v in asdict(props).items() if antes is None or getattr(antes, k) != v}
                if mudou:
                    partes.setdefault(objeto, {}).setdefault(parte, {})[estado] = mudou
    conversao = {str(n): asdict(c) for n, c in sorted(esquema.conversao.items()) if base.conversao.get(n) != c}
    saida = {}
    if partes:
        saida["partes"] = partes
    if conversao:
        saida["conversao"] = conversao
    return saida


_PADRAO: Esquema | None = None


def padrao() -> Esquema:
    """O esquema padrão do programa (lido uma vez; devolve cópia)."""
    global _PADRAO
    if _PADRAO is None:
        _PADRAO = aplicar_sobre(Esquema(), json.loads(ARQUIVO_PADRAO.read_text(encoding="utf-8")), completo=True)
    return copy.deepcopy(_PADRAO)


def do_edificio(sobreposicao: dict | None) -> Esquema:
    """O esquema do edifício: o padrão com a sobreposição gravada no modelo."""
    return aplicar_sobre(padrao(), sobreposicao or {})


def validar_sobreposicao(sobreposicao) -> list[str]:
    if sobreposicao == {}:
        return []
    try:
        do_edificio(sobreposicao if isinstance(sobreposicao, dict) else None)
    except EsquemaInvalido as erro:
        return erro.erros
    return [] if isinstance(sobreposicao, dict) else ["esquema de plotagem: esperado objeto"]


def exportar(esquema: Esquema, caminho: str | Path) -> Path:
    """Grava o esquema completo num arquivo .LAYER para outro usuário importar."""
    destino = Path(caminho)
    destino.write_text(json.dumps(para_dados(esquema, "Esquema de plotagem do Estructo"), ensure_ascii=False,
                                  indent=1), encoding="utf-8")
    return destino


def importar(caminho: str | Path) -> dict:
    """Lê um .LAYER (completo ou parcial) e devolve a sobreposição a gravar no edifício (só o que difere do padrão)."""
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as erro:
        raise EsquemaInvalido(f"arquivo .LAYER não é JSON válido (linha {erro.lineno})") from None
    except (OSError, UnicodeDecodeError) as erro:
        raise EsquemaInvalido(f"não foi possível ler o arquivo .LAYER ({erro})") from None
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise EsquemaInvalido(f"o arquivo não é um esquema de plotagem do Estructo (formato {FORMATO!r})")
    return diferencas(padrao(), aplicar_sobre(padrao(), dados))
