"""Detalhes típicos (J.20, pedido do Eng. Rodrigo, 11/11/2026 20h22). Sem Qt.

Um detalhe típico é um desenho guardado numa biblioteca do escritório, em categorias que o usuário cria, e inserido na
planta como um bloco: um `DesenhoPlanta` do tipo "Detalhe" com o ponto de inserção, o ângulo e uma cópia do conteúdo
(o projeto não depende do arquivo da biblioteca para abrir igual em outra máquina).

O conteúdo tem duas partes (hipótese D-89):
- geometria (linhas, polilinhas, círculos e arcos) em metros do objeto detalhado, desenhada na escala do detalhe
  (1:`escala`, padrão 1:20);
- anotações (textos, cotas, títulos, notas, hachuras…), que são `DesenhoPlanta` com pontos em metros do objeto e
  tamanhos em mm de papel.

Ao inserir numa planta impressa a 1:N, a geometria cresce pelo fator N/`escala`, para sair no papel no tamanho do
detalhe (um detalhe a 1:20 numa planta a 1:50 fica 2,5 vezes maior no modelo). Textos e símbolos continuam em mm de
papel e por isso acompanham a escala da planta, como os títulos; a cota mostra a medida do objeto detalhado, não a do
modelo aumentado.

Transformação de cada ponto local p (oráculo dos testes): P = base + R(θ)·(f·p), com f = N/escala e R a rotação
anti-horária de θ.
"""
from __future__ import annotations

import copy
import json
import math
import os
import tempfile
import uuid
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

FORMATO = "estructo-detalhes-tipicos"
VERSAO_FORMATO = 1
EXTENSAO = ".estructo-detalhes.json"
TIPOS_PRIMITIVA = ("Linha", "Polilinha", "Círculo", "Arco")
ESCALA_PADRAO = 20
CATEGORIA_BIM = "Detalhes BIM (do modelo)"      # igual a detalhe3d_folha.CATEGORIA_BIM
CATEGORIAS_PADRAO = ("Vigas", "Pilares", "Lajes", "Fundações", "Escadas", "Gerais")


def _novo_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class Primitiva:
    """Linha e Polilinha: `pontos` (m); a polilinha pode ser `fechada`. Círculo: `pontos` = [centro], `raio` (m). Arco:
    `pontos` = [centro], `raio`, `inicio` e `varredura` (rad, anti-horário a partir de +x)."""
    tipo: str = "Linha"
    pontos: list = field(default_factory=list)
    fechada: bool = False
    raio: float = 0.0
    inicio: float = 0.0
    varredura: float = 0.0


@dataclass
class DetalheTipico:
    nome: str = ""
    categoria: str = "Gerais"
    escala: int = ESCALA_PADRAO   # N de 1:N em que o detalhe foi desenhado
    descricao: str = ""
    primitivas: list = field(default_factory=list)    # Primitiva
    anotacoes: list = field(default_factory=list)     # elementos.DesenhoPlanta (pontos locais, m)
    id: str = field(default_factory=_novo_id)
    # P.2b (D-137): níveis do editor, [número, nome], e o nível de cada objeto (primitivas, depois anotações); vazios =
    # tudo no nível 1 "Geral" (os detalhes gravados antes da P.2b)
    niveis: list = field(default_factory=list)
    nivel_objetos: list = field(default_factory=list)
    # P.3d1: ferros (ferro_desenho.Ferro, pontos locais em m); no nivel_objetos vêm depois das anotações
    ferros: list = field(default_factory=list)
    # thread «Interface e funções» (15/11/2026): referência externa (DXF da arquitetura) inserida como detalhe; a
    # geometria está em m do modelo e não cresce com a escala da planta (fator 1)
    tamanho_real: bool = False
    # P.17g (Eng. Rodrigo, 21/11/2026, D-392 item 10): a referência externa fica ligada ao arquivo DXF e guarda a
    # configuração dela (estructo.desenho.referencia_externa.CONFIG_PADRAO); vazio nos outros detalhes
    referencia: dict = field(default_factory=dict)
    # P.6h3b (cortina de estacas, pedido do Eng. Rodrigo de 27/11/2026: «adicione os detalhes típicos e sequência
    # executiva, exatamente como no modelo»): detalhe típico PARAMÉTRICO; os textos levam campos «{NOME}» e
    # `parametros["tabelas"]` descreve as tabelas que crescem com os dados (`desenho.tipico_parametrico`); vazio nos outros
    parametros: dict = field(default_factory=dict)


@dataclass
class BibliotecaDetalhes:
    categorias: list = field(default_factory=lambda: list(CATEGORIAS_PADRAO))
    detalhes: list = field(default_factory=list)      # DetalheTipico
    # DT.1 (07/12/2026): camada de cada nível na planta de fôrmas do escritório, {"154": {"camada": "154", "cor": 8,
    # "tipo_linha": "CONTINUOUS"}}, lida da legenda PADRÃO-PENAS ao padronizar a biblioteca (`padrao_tipicos`); a
    # prancha põe os detalhes típicos nessas camadas e cores. Vazio = biblioteca de antes (camadas pelo nome do nível)
    camadas: dict = field(default_factory=dict)


def validar_camadas(camadas) -> list[str]:
    """DT.1: {nível (texto de 1 a 255): {"camada": nome, "cor": ACI 1–255, "tipo_linha": nome}}."""
    if not isinstance(camadas, dict):
        return ["camadas: esperado objeto"]
    erros = []
    for chave, v in camadas.items():
        ok = (isinstance(chave, str) and chave.isdigit() and 1 <= int(chave) <= 255 and isinstance(v, dict)
              and set(v) == {"camada", "cor", "tipo_linha"} and isinstance(v["camada"], str) and v["camada"].strip()
              and _inteiro(v["cor"]) and 1 <= v["cor"] <= 255 and isinstance(v["tipo_linha"], str))
        if not ok:
            erros.append(f"camadas[{chave!r}]: esperado nível de 1 a 255 com camada, cor (ACI) e tipo de linha")
    return erros


class ArquivoInvalido(ValueError):
    pass


# --- validação ------------------------------------------------------------------------------------------------------
def _finito(v) -> bool:
    t = type(v)
    if t is float or t is int:            # GD.8: o caso comum sem os isinstance (a biblioteca tem ~300 mil pontos)
        return math.isfinite(v)
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _ponto_ok(p) -> bool:
    return isinstance(p, (tuple, list)) and len(p) == 2 and _finito(p[0]) and _finito(p[1])


def validar_primitiva(p: Primitiva) -> list[str]:
    if p.tipo not in TIPOS_PRIMITIVA:
        return [f"tipo de primitiva desconhecido ({p.tipo})"]
    if not isinstance(p.fechada, bool):
        return [f"{p.tipo}: fechada deve ser sim ou não"]
    if not all(_finito(v) for v in (p.raio, p.inicio, p.varredura)):
        return [f"{p.tipo}: raio e ângulos devem ser números"]
    if not isinstance(p.pontos, list) or not all(map(_ponto_ok, p.pontos)):
        return [f"{p.tipo}: pontos inválidos"]
    minimo = {"Linha": 2, "Polilinha": 2, "Círculo": 1, "Arco": 1}[p.tipo]
    if len(p.pontos) < minimo or (p.tipo == "Linha" and len(p.pontos) != 2):
        return [f"{p.tipo}: número de pontos inválido"]
    if p.tipo in ("Círculo", "Arco") and (len(p.pontos) != 1 or not _finito(p.raio) or p.raio <= 0):
        return [f"{p.tipo}: centro único e raio positivo"]
    if p.tipo == "Arco" and not (_finito(p.inicio) and _finito(p.varredura) and abs(p.varredura) > 1e-12):
        return ["Arco: ângulos inválidos"]
    return []


def validar_detalhe(d: DetalheTipico) -> list[str]:
    from estructo.modelo.elementos import DesenhoPlanta, validar_desenho
    erros = []
    if not isinstance(d.nome, str) or not d.nome.strip():
        erros.append("o detalhe precisa de nome")
    if not isinstance(d.categoria, str) or not d.categoria.strip():
        erros.append(f"{d.nome}: categoria vazia")
    if not isinstance(d.escala, int) or isinstance(d.escala, bool) or not 1 <= d.escala <= 1000:
        erros.append(f"{d.nome}: escala de 1:1 a 1:1000")
    if not d.primitivas and not d.anotacoes and not d.ferros:
        erros.append(f"{d.nome}: detalhe vazio")
    if not isinstance(d.ferros, list):
        erros.append(f"{d.nome}: ferros deve ser lista")
    else:
        from estructo.desenho.ferro_desenho import validar_ferro
        for f in d.ferros:
            erros.extend(f"{d.nome}: {m}" for m in validar_ferro(f))
    for p in d.primitivas:
        erros.extend(f"{d.nome}: {m}" for m in validar_primitiva(p))
    erros.extend(f"{d.nome}: {m}" for m in _erros_dos_niveis(d))
    if not isinstance(d.referencia, dict):
        erros.append(f"{d.nome}: referência deve ser um objeto")
    elif d.referencia:
        from estructo.desenho.referencia_externa import validar_config
        erros.extend(f"{d.nome}: {m}" for m in validar_config(d.referencia, len(d.primitivas)))
    for a in d.anotacoes:
        if not isinstance(a, DesenhoPlanta) or a.tipo == "Detalhe":
            erros.append(f"{d.nome}: anotação inválida (detalhe dentro de detalhe não entra)")
            continue
        erros.extend(f"{d.nome}: {pr.mensagem}" for pr in validar_desenho(a, "anotacao"))
    return erros


def _inteiro(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _erros_dos_niveis(d: DetalheTipico) -> list[str]:
    erros = []
    if not isinstance(d.niveis, list) or not isinstance(d.nivel_objetos, list):
        return ["níveis devem ser listas"]
    numeros = []
    for n in d.niveis:
        if not (isinstance(n, (list, tuple)) and len(n) == 2 and _inteiro(n[0]) and 1 <= n[0] <= 255
                and isinstance(n[1], str)):
            erros.append(f"nível inválido {n!r} (número de 1 a 255 e nome)")
            continue
        numeros.append(n[0])
    if len(set(numeros)) != len(numeros):
        erros.append("número de nível repetido")
    validos = set(numeros) if d.niveis else {1}
    if d.niveis and not d.nivel_objetos and 1 not in validos:
        erros.append("sem o nível de cada objeto, tudo vai para o nível 1, que precisa existir")
    if d.nivel_objetos:
        if len(d.nivel_objetos) != len(d.primitivas) + len(d.anotacoes) + len(d.ferros if isinstance(d.ferros, list)
                                                                                  else ()):
            erros.append("os níveis dos objetos precisam de um nível por objeto")
        for v in d.nivel_objetos:
            if not _inteiro(v) or v not in validos:
                erros.append(f"nível {v} de objeto não existe")
    return erros


# --- dicionário e arquivo -------------------------------------------------------------------------------------------
def para_dict(d: DetalheTipico) -> dict[str, Any]:
    return asdict(d)


_CAMPOS: dict = {}


def _construir(classe, dados, caminho: str):
    if not isinstance(dados, dict):
        raise ArquivoInvalido(f"{caminho}: esperado objeto")
    campos = _CAMPOS.get(classe)
    if campos is None:                    # GD.8: `fields` contado uma vez por classe (era 1 s ao abrir a padrão)
        campos = _CAMPOS[classe] = frozenset(f.name for f in fields(classe))
    desconhecidos = dados.keys() - campos
    if desconhecidos:
        raise ArquivoInvalido(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    return classe(**dados)


def _pontos(lista, caminho: str) -> list:
    if not isinstance(lista, list):
        raise ArquivoInvalido(f"{caminho}: esperada lista de pontos")
    return [tuple(p) if isinstance(p, list) else p for p in lista]


def de_dict(dados: dict[str, Any], caminho: str = "detalhe") -> DetalheTipico:
    """Leitura estrita: campo desconhecido ou valor fora do lugar é erro (como o arquivo do projeto)."""
    from estructo.modelo.elementos import DesenhoPlanta
    if not isinstance(dados, dict):
        raise ArquivoInvalido(f"{caminho}: esperado objeto")
    dados = dict(dados)
    prims = []
    for k, p in enumerate(dados.pop("primitivas", []) or []):
        prim = _construir(Primitiva, p, f"{caminho}.primitivas[{k}]")
        prim.pontos = _pontos(prim.pontos, f"{caminho}.primitivas[{k}].pontos")
        prims.append(prim)
    anots = []
    for k, a in enumerate(dados.pop("anotacoes", []) or []):
        an = _construir(DesenhoPlanta, a, f"{caminho}.anotacoes[{k}]")
        an.pontos = _pontos(an.pontos, f"{caminho}.anotacoes[{k}].pontos")
        anots.append(an)
    from estructo.desenho.ferro_desenho import de_dict as ferro_de_dict
    ferros = []
    for k, f in enumerate(dados.pop("ferros", []) or []):
        try:
            ferros.append(ferro_de_dict(f, f"{caminho}.ferros[{k}]"))
        except (ValueError, TypeError) as erro:
            raise ArquivoInvalido(str(erro)) from erro
    d = _construir(DetalheTipico, dados, caminho)
    d.primitivas, d.anotacoes, d.ferros = prims, anots, ferros
    if isinstance(d.niveis, list):
        d.niveis = [list(n) if isinstance(n, (list, tuple)) else n for n in d.niveis]
    erros = validar_detalhe(d)
    if erros:
        raise ArquivoInvalido(f"{caminho}: " + "; ".join(erros))
    return d


def gravar(biblioteca: BibliotecaDetalhes, caminho: str | Path) -> None:
    """Grava a biblioteca de forma atômica (arquivo temporário e troca)."""
    for d in biblioteca.detalhes:
        if (d.parametros or {}).get("detalhe_bim"):
            continue
        erros = validar_detalhe(d)
        if erros:
            raise ValueError("; ".join(erros))
    caminho = Path(caminho)
    # os detalhes BIM do modelo (01/12/2026) aparecem na lista mas moram no projeto, não na biblioteca do escritório
    proprios = [d for d in biblioteca.detalhes if not (d.parametros or {}).get("detalhe_bim")]
    erros = validar_camadas(biblioteca.camadas)
    if erros:
        raise ValueError("; ".join(erros))
    conteudo = {"formato": FORMATO, "versao_formato": VERSAO_FORMATO,
                "categorias": [c for c in biblioteca.categorias if c != CATEGORIA_BIM],
                "detalhes": [para_dict(d) for d in proprios]}
    if biblioteca.camadas:
        conteudo["camadas"] = biblioteca.camadas
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(conteudo, f, ensure_ascii=False, indent=1)
        os.replace(tmp, caminho)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# JA.17 (20/12/2026, notebook): a janela Blocos de detalhes abria a biblioteca do usuário (22 MB, 73 detalhes, ~136 mil
# primitivas) com a leitura estrita inteira a cada vez: ~2,5 s por abertura. A janela edita a biblioteca (renomear
# categoria muda os detalhes no lugar), então cada `abrir` devolve uma cópia nova; a 1ª leitura do mesmo conteúdo na
# sessão (ou a memória em disco do GD.10b) fica guardada como pickle e as seguintes só o desfazem
_COPIAS: dict = {"par": None, "proxima": None, "linha": None}
# "par": (chave do conteúdo, pacote da leitura), trocado de uma vez. JA.23: "proxima" é a cópia seguinte já desfeita
# numa linha de fundo, (pacote de origem, biblioteca); "linha" é a linha que a prepara.


# JA.23 (20/12/2026, notebook: Blocos de detalhes da 2ª abertura em diante 0,86–0,98 s, 0,375 s no `pickle.loads` da
# biblioteca de 22 MB): o pacote guarda cada detalhe num pickle à parte, e depois de cada `abrir` uma linha de fundo de
# prioridade baixa desfaz a cópia seguinte detalhe a detalhe, cedendo a vez à tela entre um e outro
# (`estructo.prioridade.ceder`). A próxima abertura leva a cópia pronta.
def _empacotar(lida: BibliotecaDetalhes) -> tuple:
    import pickle
    esqueleto = BibliotecaDetalhes(lida.categorias, [], lida.camadas)
    return (pickle.dumps(esqueleto, pickle.HIGHEST_PROTOCOL),
            tuple(pickle.dumps(d, pickle.HIGHEST_PROTOCOL) for d in lida.detalhes))


def _desempacotar(pacote: tuple, ceder=None) -> BibliotecaDetalhes:
    """Objetos novos, iguais aos empacotados; `ceder()` roda entre um detalhe e outro (linha de fundo)."""
    import pickle
    biblioteca = pickle.loads(pacote[0])
    for blob in pacote[1]:
        biblioteca.detalhes.append(pickle.loads(blob))
        if ceder is not None:
            ceder()
    return biblioteca


def _preparar_proxima() -> None:
    """Desfaz numa linha de fundo a cópia seguinte do pacote guardado (uma linha por vez)."""
    import threading
    linha = _COPIAS["linha"]
    if linha is not None and linha.is_alive():
        return
    par = _COPIAS["par"]
    if par is None:
        return
    pacote = par[1]

    def preparar():
        from estructo import prioridade
        prioridade.baixa_prioridade()
        pronta = _desempacotar(pacote, prioridade.ceder)
        if _COPIAS["par"] is not None and _COPIAS["par"][1] is pacote:     # o arquivo não mudou nesse meio tempo
            _COPIAS["proxima"] = (pacote, pronta)
    linha = threading.Thread(target=preparar, name="biblioteca-detalhes", daemon=True)
    _COPIAS["linha"] = linha
    linha.start()


def preparar_seguinte() -> None:
    """JA.25: desfaz a cópia seguinte numa linha de fundo agora (quem abriu com `preparar_seguinte=False` chama ao
    terminar de usar a biblioteca, por exemplo ao fechar a janela)."""
    _preparar_proxima()


def abrir(caminho: str | Path, preparar_seguinte: bool = True) -> BibliotecaDetalhes:
    """A biblioteca do arquivo; arquivo que ainda não existe é a biblioteca vazia com as categorias padrão. Cada chamada
    devolve objetos novos (quem abre pode editar), iguais aos da leitura estrita do arquivo.

    JA.25 (20/12/2026): `preparar_seguinte=False` não começa a cópia seguinte (JA.23) agora; quem abriu chama
    `preparar_seguinte()` depois. A janela Blocos de detalhes abre assim: a linha de fundo desfazendo a cópia disputava
    a linha da tela durante a montagem da janela (a vez do Python) e deixava ~1 milhão de objetos novos para a coleta
    de lixo cair na 1ª pintura (biblioteca padrão de 24,6 MB, nuvem: construtor 270–350 → 90–125 ms)."""
    caminho = Path(caminho)
    if not caminho.exists():
        return BibliotecaDetalhes()
    try:
        dados = caminho.read_bytes()
    except OSError as erro:
        raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
    chave = _chave_do_conteudo(dados)
    par = _COPIAS["par"]
    if par is not None and par[0] == chave:
        proxima, _COPIAS["proxima"] = _COPIAS["proxima"], None
        lida = proxima[1] if proxima is not None and proxima[0] is par[1] else _desempacotar(par[1])
    else:
        lida = _lida_do_conteudo(dados, chave, caminho, guardar=False)
        _COPIAS.update(par=(chave, _empacotar(lida)), proxima=None)
    if preparar_seguinte:
        _preparar_proxima()
    return lida


# JA.22 (20/12/2026, notebook: a 1ª abertura de Blocos de detalhes na sessão levava 3,2 a 7,9 s com a biblioteca de
# 22 MB): o programa lê a biblioteca do usuário num processo de trabalho logo depois da partida (`copia_preparada`) e
# guarda o par pronto (`guardar_copia`); a 1ª abertura passa a só desfazer o pacote, como as seguintes. O processo
# devolve os bytes do pacote: a linha da tela não faz a leitura nem a validação.
def copia_preparada(caminho: str | Path) -> tuple | None:
    """(chave do conteúdo, pacote da leitura estrita) do arquivo, para `guardar_copia`; None se ele não existe. Roda no
    processo de trabalho; erro de leitura sobe (a janela mostra o mesmo erro ao abrir)."""
    caminho = Path(caminho)
    if not caminho.exists():
        return None
    dados = caminho.read_bytes()
    chave = _chave_do_conteudo(dados)
    lida = _lida_do_conteudo(dados, chave, caminho, guardar=False)
    return chave, _empacotar(lida)


def guardar_copia(par: tuple | None) -> None:
    """Guarda o par de `copia_preparada` para o próximo `abrir` (que confere a chave com os bytes do arquivo na hora) e
    já desfaz a 1ª cópia numa linha de fundo (JA.23)."""
    if par is not None:
        _COPIAS.update(par=(tuple(par[0]), par[1]), proxima=None)
        _preparar_proxima()


def _de_texto(texto: str, caminho: Path) -> BibliotecaDetalhes:
    """O corpo de `abrir`, do texto já lido do `caminho` (o nome só vai nas mensagens de erro)."""
    try:
        dados = json.loads(texto)
    except ValueError as erro:
        raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido(f"{caminho.name}: não é uma biblioteca de detalhes típicos do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise ArquivoInvalido(f"{caminho.name}: versão {dados.get('versao_formato')} não suportada")
    desconhecidos = set(dados) - {"formato", "versao_formato", "categorias", "detalhes", "camadas"}
    if desconhecidos:
        raise ArquivoInvalido(f"{caminho.name}: campos desconhecidos {sorted(desconhecidos)}")
    if not isinstance(dados.get("detalhes", []), list):
        raise ArquivoInvalido(f"{caminho.name}: detalhes inválidos")
    categorias = dados.get("categorias", [])
    if not isinstance(categorias, list) or not all(isinstance(c, str) and c.strip() for c in categorias):
        raise ArquivoInvalido(f"{caminho.name}: categorias inválidas")
    detalhes = [de_dict(d, f"detalhes[{k}]") for k, d in enumerate(dados.get("detalhes", []))]
    for d in detalhes:                                   # categoria usada e não listada entra na lista
        if d.categoria not in categorias:
            categorias.append(d.categoria)
    camadas = dados.get("camadas", {})
    erros = validar_camadas(camadas)
    if erros:
        raise ArquivoInvalido(f"{caminho.name}: " + "; ".join(erros))
    return BibliotecaDetalhes(categorias, detalhes, camadas)


# --- biblioteca ------------------------------------------------------------------------------------------------------
def da_categoria(biblioteca: BibliotecaDetalhes, categoria: str) -> list[DetalheTipico]:
    return sorted((d for d in biblioteca.detalhes if d.categoria == categoria), key=lambda d: d.nome.lower())


def criar_categoria(biblioteca: BibliotecaDetalhes, nome: str) -> str:
    nome = (nome or "").strip()
    if not nome:
        raise ValueError("a categoria precisa de nome")
    if nome.lower() in (c.lower() for c in biblioteca.categorias):
        raise ValueError(f"a categoria {nome} já existe")
    biblioteca.categorias.append(nome)
    return nome


def renomear_categoria(biblioteca: BibliotecaDetalhes, antigo: str, novo: str) -> None:
    novo = (novo or "").strip()
    if antigo not in biblioteca.categorias:
        raise ValueError(f"categoria {antigo} não existe")
    if not novo or (novo.lower() != antigo.lower() and novo.lower() in (c.lower() for c in biblioteca.categorias)):
        raise ValueError("nome de categoria vazio ou repetido")
    biblioteca.categorias[biblioteca.categorias.index(antigo)] = novo
    for d in biblioteca.detalhes:
        if d.categoria == antigo:
            d.categoria = novo


def apagar_categoria(biblioteca: BibliotecaDetalhes, nome: str) -> None:
    """Só categoria vazia: apagar não leva detalhes junto sem querer."""
    if any(d.categoria == nome for d in biblioteca.detalhes):
        raise ValueError(f"a categoria {nome} tem detalhes; mova ou apague os detalhes antes")
    biblioteca.categorias.remove(nome)


def adicionar(biblioteca: BibliotecaDetalhes, detalhe: DetalheTipico) -> DetalheTipico:
    erros = validar_detalhe(detalhe)
    if erros:
        raise ValueError("; ".join(erros))
    if any(d.nome.lower() == detalhe.nome.lower() and d.categoria == detalhe.categoria for d in biblioteca.detalhes):
        raise ValueError(f"já existe {detalhe.nome} em {detalhe.categoria}")
    if detalhe.categoria not in biblioteca.categorias:
        biblioteca.categorias.append(detalhe.categoria)
    biblioteca.detalhes.append(detalhe)
    return detalhe


def substituir(biblioteca: BibliotecaDetalhes, detalhe: DetalheTipico) -> DetalheTipico:
    """P.2b: grava a edição de um detalhe que já está na biblioteca (pelo `id`), no mesmo lugar da lista."""
    erros = validar_detalhe(detalhe)
    if erros:
        raise ValueError("; ".join(erros))
    k = next((i for i, d in enumerate(biblioteca.detalhes) if d.id == detalhe.id), None)
    if k is None:
        raise ValueError(f"{detalhe.nome} não está na biblioteca")
    outro = next((d for d in biblioteca.detalhes if d.id != detalhe.id and d.nome.lower() == detalhe.nome.lower()
                  and d.categoria == detalhe.categoria), None)
    if outro is not None:
        raise ValueError(f"já existe {outro.nome} em {detalhe.categoria}")
    if detalhe.categoria not in biblioteca.categorias:
        biblioteca.categorias.append(detalhe.categoria)
    biblioteca.detalhes[k] = detalhe
    return detalhe


# --- do desenho da planta para o detalhe e de volta ----------------------------------------------------------------
def caixa(detalhe: DetalheTipico) -> tuple[float, float, float, float] | None:
    """Caixa envolvente (xmin, ymin, xmax, ymax) em m locais: pontos, círculos inteiros e arcos pela caixa do círculo
    (hipótese simples, só para enquadrar a prévia)."""
    xs, ys = [], []
    for p in detalhe.primitivas:
        for x, y in p.pontos:
            r = p.raio if p.tipo in ("Círculo", "Arco") else 0.0
            xs += [x - r, x + r]
            ys += [y - r, y + r]
    for a in detalhe.anotacoes:
        for x, y in a.pontos:
            xs.append(x)
            ys.append(y)
    from estructo.desenho.ferro_desenho import caixa as caixa_ferro
    for f in detalhe.ferros:             # eixo e pontas da faixa, como no documento
        c = caixa_ferro(f)
        if c is not None:
            xs += [c[0], c[2]]
            ys += [c[1], c[3]]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def de_selecao(nome: str, categoria: str, escala_planta: int, base, primitivas_mundo=(), anotacoes_mundo=(),
               escala: int = ESCALA_PADRAO) -> DetalheTipico:
    """Detalhe a partir do que foi desenhado na planta com as ferramentas do Estructo: as formas (linhas, polilinhas,
    círculos, arcos) e os desenhos selecionados. A planta está a 1:`escala_planta`; o detalhe guarda tudo em m do
    objeto detalhado na escala 1:`escala`: p_local = (P − base)/f, f = escala_planta/escala. O raio divide por f."""
    f = escala_planta / escala
    bx, by = float(base[0]), float(base[1])

    def local(p):
        return ((p[0] - bx) / f, (p[1] - by) / f)
    prims = []
    for p in primitivas_mundo:
        q = copy.deepcopy(p)
        q.pontos = [local(x) for x in q.pontos]
        q.raio = q.raio / f
        prims.append(q)
    anots = []
    for a in anotacoes_mundo:
        q = copy.deepcopy(a)
        q.pontos = [local(x) for x in q.pontos]
        q.id = _novo_id()
        q.ancoras = []                  # sem elementos da planta dentro do detalhe: a cota vira solta
        q.cadeia = ""
        anots.append(q)
    d = DetalheTipico(nome=nome, categoria=categoria, escala=escala, primitivas=prims, anotacoes=anots)
    erros = validar_detalhe(d)
    if erros:
        raise ValueError("; ".join(erros))
    return d


def desenho_de_insercao(detalhe: DetalheTipico, ponto, angulo: float = 0.0):
    """O `DesenhoPlanta` "Detalhe" que vai para a planta: ponto de inserção, ângulo e a cópia do conteúdo."""
    from estructo.modelo.elementos import DesenhoPlanta
    return DesenhoPlanta(tipo="Detalhe", nome=detalhe.nome, texto=detalhe.nome, pontos=[(float(ponto[0]),
                         float(ponto[1]))], angulo=float(angulo), conteudo=para_dict(detalhe))


def fator(escala_planta: float, escala_detalhe: float) -> float:
    """f = N/escala: o mesmo tamanho no papel (detalhe a 1:20 numa planta a 1:50 → 2,5)."""
    return escala_planta / escala_detalhe


def _transformar(base, angulo: float, f: float):
    c, s = math.cos(angulo), math.sin(angulo)
    bx, by = float(base[0]), float(base[1])

    def t(p):
        x, y = f * p[0], f * p[1]
        return (bx + c * x - s * y, by + s * x + c * y)
    return t


def expandir(desenho, escala_planta: float) -> tuple[list[Primitiva], list[tuple[Any, Any]]]:
    """Conteúdo do "Detalhe" na posição da planta: primitivas em m do modelo e pares (anotação na planta, anotação
    original). A original serve para a tela escrever na cota a medida do objeto (antes de aumentar). Cota linear
    girada fora de múltiplo de 90° vira cota alinhada, para medir na direção certa."""
    detalhe = de_dict(desenho.conteudo) if isinstance(desenho.conteudo, dict) else desenho.conteudo
    f = 1.0 if detalhe.tamanho_real else fator(escala_planta, detalhe.escala)
    if detalhe.tamanho_real and detalhe.referencia:        # P.17g: escala da referência externa (1 = a do DXF)
        f = float(detalhe.referencia.get("escala", 1.0))
    ang = desenho.angulo
    t = _transformar(desenho.pontos[0], ang, f)
    prims = []
    # P.3d2: o ferro inserido aparece com as dobras e a faixa (os textos do ferro ficam para a tabela ligada, P.3g)
    from estructo.desenho.ferro_desenho import representacao
    dos_ferros = []
    for fe in detalhe.ferros:
        rep = representacao(fe, detalhe.escala)
        dos_ferros += [*rep.eixo, *rep.faixa]
    for p in (*detalhe.primitivas, *dos_ferros):
        q = copy.deepcopy(p)
        q.pontos = [t(x) for x in p.pontos]
        q.raio = p.raio * f
        if q.tipo == "Arco":
            q.inicio = (p.inicio + ang) % (2 * math.pi)
        prims.append(q)
    anots = []
    quartos = round(math.degrees(ang) / 90.0)
    reto = abs(math.degrees(ang) - 90.0 * quartos) < 1e-6
    for k, a in enumerate(detalhe.anotacoes):
        q = copy.deepcopy(a)
        q.id = f"{desenho.id}#{k}"
        q.pontos = [t(x) for x in a.pontos]
        if q.tipo in ("Texto", "Nota"):
            q.angulo = (a.angulo + ang) % (2 * math.pi)
        if q.tipo == "Cota linear":
            if not reto:
                q.tipo, q.orientacao = "Cota alinhada", ""
                # a alinhada mede entre os dois pontos; para valer a medida da linear, os pontos medidos vão para a
                # projeção na direção da cota (horizontal ou vertical no detalhe)
                p1, p2, pos = a.pontos
                o = a.orientacao or _orientacao_local(p1, p2, pos)
                if o == "horizontal":
                    p2 = (p2[0], p1[1])
                else:
                    p2 = (p1[0], p2[1])
                q.pontos = [t(p1), t(p2), t(pos)]
            elif a.orientacao and quartos % 2:
                q.orientacao = "vertical" if a.orientacao == "horizontal" else "horizontal"
        anots.append((q, a))
    return prims, anots


def _orientacao_local(p1, p2, pos) -> str:
    from estructo.desenho.cotas import orientacao_linear
    return orientacao_linear(p1, p2, pos)


# ------------------------------------------------------------------------------------------------- biblioteca do escritório
# P.6h3b: o detalhamento (sem Qt) usa os detalhes típicos paramétricos da biblioteca do escritório (a cortina de estacas
# com os detalhes típicos e o método executivo do modelo do escritório). A interface diz onde ela está
# (`caminho_detalhes_tipicos`, pasta das bibliotecas nas Configurações); lida uma vez por data de modificação.
_ESCRITORIO: dict = {"caminho": None, "lida": None, "mtime": None}

# GD.15 (14/12/2026): a última biblioteca lida só para leitura, pelo conteúdo do arquivo. A do escritório nasce como
# cópia da padrão (DT.1) e, sem edição, tem os mesmos bytes: as duas leituras do «Gerar detalhamento» (~2,5 s cada na
# OBRA-3, 24 MB e 255 mil primitivas) viram uma. Quem pede por aqui só lê (`biblioteca_do_escritorio`,
# `biblioteca_padrao`); a janela da biblioteca, que edita, usa `abrir`.
_POR_CONTEUDO: dict = {"chave": None, "lida": None}


def _chave_do_conteudo(dados: bytes) -> tuple:
    import hashlib
    return len(dados), hashlib.sha256(dados).digest()


def _abrir_para_leitura(caminho: Path) -> BibliotecaDetalhes:
    try:
        dados = caminho.read_bytes()
    except OSError as erro:
        raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
    chave = _chave_do_conteudo(dados)
    if _POR_CONTEUDO["chave"] != chave:
        lida = _lida_do_conteudo(dados, chave, caminho)
        _POR_CONTEUDO.update(chave=None, lida=lida)
        _POR_CONTEUDO["chave"] = chave
    return _POR_CONTEUDO["lida"]


def _lida_do_conteudo(dados: bytes, chave: tuple, caminho: Path, guardar: bool = True) -> BibliotecaDetalhes:
    """A leitura estrita dos bytes (`_de_texto`), ou a mesma guardada em disco pelo conteúdo (GD.10b); objetos novos.
    `guardar=False` só lê a memória em disco (gravá-la comprimida custa ~2× a leitura: fora da abertura da janela)."""
    # GD.10b (14/12/2026): a biblioteca já lida guardada em disco pelo conteúdo e pela impressão do código
    # (`pilares.memoria_lances`), na pasta irmã `memoria-tipicos`: o pickle volta em ~1/3 do tempo da leitura do
    # JSON com a validação (OBRA-3: 24 MB, ~2,3 s na 1ª leitura da sessão)
    from estructo.pilares import memoria_lances as ml
    raiz = ml.pasta()
    raiz = None if raiz is None else raiz.parent / "memoria-tipicos"
    k = ml.chave("biblioteca_tipicos", chave[0], chave[1].hex()) if raiz is not None else None
    achou, lida = ml.ler_em(raiz, k) if k is not None else (False, None)
    if not achou or not isinstance(lida, BibliotecaDetalhes):
        try:
            texto = dados.decode("utf-8")
        except ValueError as erro:
            raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
        lida = _de_texto(texto, caminho)
        if k is not None and guardar:
            ml.gravar_em(raiz, k, lida, conferir=False, limite=LIMITE_MEMORIA_TIPICOS)
    return lida


LIMITE_MEMORIA_TIPICOS = 300_000_000      # bytes da pasta `memoria-tipicos` (as mais antigas saem)


def definir_biblioteca_do_escritorio(caminho) -> None:
    _ESCRITORIO.update(caminho=None if caminho is None else Path(caminho), lida=None, mtime=None)


def biblioteca_do_escritorio() -> BibliotecaDetalhes | None:
    """A biblioteca do escritório, ou None (sem caminho, arquivo que não existe ou inválido)."""
    caminho = _ESCRITORIO["caminho"]
    if caminho is None or not caminho.exists():
        return None
    mtime = caminho.stat().st_mtime
    if _ESCRITORIO["lida"] is None or _ESCRITORIO["mtime"] != mtime:
        try:
            _ESCRITORIO.update(lida=_abrir_para_leitura(caminho), mtime=mtime)
        except (ArquivoInvalido, OSError, ValueError):
            return None
    return _ESCRITORIO["lida"]


# EM.27 (23/12/2026): a legenda (camada, cor e tipo de linha de cada nível) é tudo o que a prancha lê da biblioteca.
# Montar os 80 detalhes para ela custava 3 s e 260 MB; ler só o JSON, 0,5 s. Os processos da emissão a recebem do
# principal (`receber_legenda`), com a biblioteca dele.
_LEGENDA: dict = {"chave": None, "camadas": None}
_RECEBIDA = "recebida"


def receber_legenda(camadas: dict) -> None:
    """A legenda da biblioteca já definida neste processo (`definir_biblioteca_do_escritorio`), sem a ler."""
    _LEGENDA.update(chave=(_ESCRITORIO["caminho"], _RECEBIDA), camadas=camadas)


def legenda_do_escritorio() -> dict:
    """As camadas da biblioteca do escritório por nível; vazia sem biblioteca, ou com ela inválida."""
    caminho = _ESCRITORIO["caminho"]
    if _LEGENDA["chave"] == (caminho, _RECEBIDA):
        return _LEGENDA["camadas"]
    if caminho is None or not caminho.exists():
        return {}
    mtime = caminho.stat().st_mtime
    if _ESCRITORIO["lida"] is not None and _ESCRITORIO["mtime"] == mtime:
        return _ESCRITORIO["lida"].camadas
    if _LEGENDA["chave"] != (caminho, mtime):
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        camadas = dados.get("camadas", {}) if isinstance(dados, dict) and dados.get("formato") == FORMATO else {}
        _LEGENDA.update(chave=(caminho, mtime), camadas={} if validar_camadas(camadas) else camadas)
    return _LEGENDA["camadas"]


def procurar(biblioteca: BibliotecaDetalhes | None, nome: str, categoria: str | None = None) -> DetalheTipico | None:
    if biblioteca is None:
        return None
    return next((d for d in biblioteca.detalhes if d.nome == nome and (categoria is None or d.categoria == categoria)),
                None)


# --- biblioteca padrão do escritório (DT.1, 07/12/2026) ----------------------------------------------------------------
# Decisão do Eng. Rodrigo (cartão de 07/12/2026, «Fora do repositório, no instalador»): a biblioteca padrão de detalhes
# típicos do escritório não entra no repositório (público); o instalador a leva da pasta privada `biblioteca-padrao/`
# da cópia local (fora do git) e o programa a procura ao lado dele. Na primeira abertura, sem biblioteca do usuário, a
# padrão vira a dele; depois, «Atualizar pela biblioteca padrão» traz os novos e os revistos.
PASTA_PADRAO = "biblioteca-padrao"
NOME_PADRAO = "detalhes-tipicos-padrao" + EXTENSAO
VARIAVEL_PADRAO = "ESTRUCTO_BIBLIOTECA_PADRAO"


def caminho_da_padrao() -> Path | None:
    """O arquivo da biblioteca padrão: o da variável de ambiente `VARIAVEL_PADRAO`; no instalado, a pasta
    `PASTA_PADRAO` dos dados do programa; rodando do código, a da raiz da cópia local. None se não há."""
    import sys
    candidatos = []
    if os.environ.get(VARIAVEL_PADRAO):
        candidatos.append(Path(os.environ[VARIAVEL_PADRAO]))
    if getattr(sys, "_MEIPASS", None):
        candidatos.append(Path(sys._MEIPASS) / PASTA_PADRAO / NOME_PADRAO)
    candidatos.append(Path(__file__).resolve().parents[2] / PASTA_PADRAO / NOME_PADRAO)
    return next((c for c in candidatos if c.is_file()), None)


_PADRAO_LIDA: dict = {"chave": None, "lida": None}


def biblioteca_padrao() -> BibliotecaDetalhes | None:
    """GD.7 (14/12/2026): a biblioteca padrão (`caminho_da_padrao`) lida uma vez por arquivo e data de modificação,
    como a do escritório, só para LEITURA (quem muda detalhes copia antes, como `_com_campos`). O «Gerar
    detalhamento» da OBRA-3 a lia e validava a cada uso (~4 s). None sem biblioteca padrão; arquivo inválido sobe
    `ArquivoInvalido` como `abrir`."""
    caminho = caminho_da_padrao()
    if caminho is None:
        return None
    st = caminho.stat()
    chave = (str(caminho), st.st_mtime_ns, st.st_size)
    if _PADRAO_LIDA["chave"] != chave:
        _PADRAO_LIDA.update(chave=None, lida=_abrir_para_leitura(caminho))
        _PADRAO_LIDA["chave"] = chave
    return _PADRAO_LIDA["lida"]


def atualizar_pela_padrao(biblioteca: BibliotecaDetalhes, padrao: BibliotecaDetalhes) -> tuple[int, int]:
    """Traz para a `biblioteca` do usuário os detalhes da `padrao`: o de mesmo id (ou, sem ele, mesmo nome e categoria)
    é trocado pelo da padrão, guardando o id do usuário (os inseridos nos projetos continuam ligados); o que falta entra.
    Os outros detalhes do usuário ficam. As camadas da padrão valem por cima das dele. Devolve (novos, atualizados)."""
    novos = atualizados = 0
    for d in padrao.detalhes:
        copia = copy.deepcopy(d)
        k = next((i for i, x in enumerate(biblioteca.detalhes) if x.id == d.id), None)
        if k is None:
            k = next((i for i, x in enumerate(biblioteca.detalhes)
                      if x.nome.lower() == d.nome.lower() and x.categoria == d.categoria), None)
        if k is None:
            biblioteca.detalhes.append(copia)
            novos += 1
        else:
            copia.id = biblioteca.detalhes[k].id
            biblioteca.detalhes[k] = copia
            atualizados += 1
        if copia.categoria not in biblioteca.categorias:
            biblioteca.categorias.append(copia.categoria)
    biblioteca.camadas = {**biblioteca.camadas, **padrao.camadas}
    return novos, atualizados
