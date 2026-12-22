"""Arquivo de projeto `.estr` (H.5, ADR-0004 aprovado em 08/11/2026). Sem Qt.

O arquivo é um banco SQLite (sqlite.org, "SQLite As An Application File Format"):

- `manifesto`: formato, versão de esquema, unidades (ADR-0001), referencial, norma, revisão;
- `projeto`, `edificios`, `pavimentos`: os dados de cada nível, sem os elementos;
- `objetos`: uma linha por elemento físico (pilar, viga, laje, abertura), com tipo, edifício,
  pavimento, revisão e os dados em JSON. Consulta por pavimento e tipo sem ler o edifício;
- `diferencas`: as diferenças confirmadas pelo `Historico` (H.2), na ordem;
- `blobs`: resultados grandes copiados para dentro do arquivo só em "Compactar modelo" (FER-01);
- `imagens` (EM.4, 11/12/2026, opcional): as perspectivas já renderizadas (PNG), cada uma com a chave do modelo que
  a gerou, para não renderizar de novo depois de reabrir. Tabela a mais não muda a versão do esquema: quem não a
  conhece não a lê.

Leitura estrita: a montagem final passa pelo `arquivo_provisorio.de_dicionario`, que recusa campo
desconhecido; a versão de esquema mais nova que a do programa é erro, nunca adivinhação.

Gravação:
- `salvar`/`abrir`: arquivo inteiro, gravado num temporário na mesma pasta e trocado pelo final
  (`os.replace`), para não corromper o original numa queda;
- `ArquivoProjeto`: arquivo de trabalho local (fora do OneDrive, ADR-0004). `gravar` atualiza, numa
  transação só, apenas as linhas que mudaram; `salvar` copia o trabalho por `backup()` para um
  temporário ao lado do destino e troca. Se o programa cair, `recuperar(trabalho)` reabre o que já
  tinha sido gravado no trabalho.

Migração: uma função por versão em `MIGRACOES`, aplicada numa cópia em memória (o arquivo em disco
não muda ao abrir). Projeto com folha emitida que precisaria de migração abre só para leitura até o
usuário confirmar (ADR-0004; PLANEJAMENTO 8.4).
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from estructo import versao as versao_programa
from estructo.modelo import Projeto, json_em_pedacos
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo.arquivo_provisorio import ArquivoInvalido
from estructo.modelo.dicionario_rapido import como_dicionario
from estructo.modelo.documentos_sob_demanda import itens_crus, lido_igual, montado
from estructo.prioridade import ceder, de_baixa_prioridade

FORMATO = "estructo-projeto"
VERSAO_ESQUEMA = 1


class ArquivoMaisNovo(ArquivoInvalido):
    """O arquivo traz dados que este programa não lê, provavelmente por ter sido gravado por uma versão mais nova."""

    def __init__(self, mensagem: str, versao_arquivo: str = "", versao_programa: str = "") -> None:
        super().__init__(mensagem)
        self.versao_arquivo = versao_arquivo
        self.versao_programa = versao_programa


EXTENSAO = ".estr"                                # decisão do Eng. Rodrigo, 09/11/2026
CABECALHO_SQLITE = b"SQLite format 3\x00"
UNIDADES = {"forca": "kN", "comprimento": "m", "momento": "kN·m", "tensao": "kPa", "material": "MPa",
            "angulo": "rad"}                          # ADR-0001; a tela converte (tf etc.)
REFERENCIAL = "X e Y em planta, Z para cima, origem do edifício (MODELO-ANALITICO 2.1)"

ESQUEMA = """
CREATE TABLE manifesto (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE projeto (id TEXT PRIMARY KEY, dados TEXT NOT NULL);
CREATE TABLE edificios (id TEXT PRIMARY KEY, ordem INTEGER NOT NULL, dados TEXT NOT NULL);
CREATE TABLE pavimentos (edificio_id TEXT NOT NULL, id TEXT NOT NULL, ordem INTEGER NOT NULL,
                         dados TEXT NOT NULL, PRIMARY KEY (edificio_id, id));
CREATE TABLE objetos (edificio_id TEXT NOT NULL, id TEXT NOT NULL, tipo TEXT NOT NULL, pavimento_id TEXT,
                      ordem INTEGER NOT NULL, revisao INTEGER NOT NULL, dados TEXT NOT NULL,
                      PRIMARY KEY (edificio_id, id));
CREATE INDEX objetos_por_pavimento ON objetos (edificio_id, pavimento_id, tipo);
CREATE TABLE diferencas (seq INTEGER PRIMARY KEY AUTOINCREMENT, revisao INTEGER NOT NULL,
                         edificio_id TEXT NOT NULL, descricao TEXT NOT NULL, dados TEXT NOT NULL);
CREATE TABLE blobs (nome TEXT PRIMARY KEY, hash TEXT NOT NULL, dados BLOB NOT NULL);
"""
ESQUEMA_IMAGENS = "CREATE TABLE IF NOT EXISTS imagens (nome TEXT PRIMARY KEY, chave TEXT NOT NULL, dados BLOB NOT NULL)"


def _imagens_para_gravar(projeto: Projeto) -> list[tuple[str, str, bytes]]:
    """EM.4: as perspectivas renderizadas (só se o módulo delas já foi carregado: sem ele não há imagem nova nem lida)."""
    import sys
    pf = sys.modules.get("estructo.desenho.perspectivas_folha")
    if pf is None:
        return []
    return [(f"perspectiva/{vaga}", chave, png) for vaga, chave, png in pf.imagens_para_gravar(projeto)]


def _ler_imagens(con: sqlite3.Connection) -> None:
    """EM.4: as perspectivas gravadas, entregues ao módulo delas; arquivo sem a tabela (ou ilegível) não tem nenhuma."""
    try:
        linhas = list(con.execute("SELECT nome, chave, dados FROM imagens WHERE nome LIKE 'perspectiva/%'"))
    except sqlite3.Error:
        return
    if linhas:
        from estructo.desenho import perspectivas_folha as pf
        pf.carregar_imagens_gravadas([(n[len("perspectiva/"):], c, d) for n, c, d in linhas])

# versão v -> função que leva o banco da v para a v+1 (nenhuma ainda: o esquema 1 é o primeiro)
MIGRACOES: dict[int, Callable[[sqlite3.Connection], None]] = {}

_LISTAS_PAVIMENTO = (("vigas", "Viga"), ("lajes", "Laje"), ("aberturas", "Abertura"), ("bordos", "Bordo"))


def _texto(valor: Any) -> str:
    if de_baixa_prioridade():         # item 8: numa linha de fundo, em pedaços (o mesmo texto, sem prender a tela)
        return json_em_pedacos.dumps(valor, sort_keys=True, separators=(",", ":"), ceder=ceder)
    return json.dumps(valor, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


# --- decomposição do projeto em linhas ------------------------------------------------------------
class _Linhas(dict):
    """Dicionário que recusa chave repetida: ID repetido nunca some em silêncio ao salvar."""

    def __init__(self, tabela: str) -> None:
        super().__init__()
        self.tabela = tabela

    def __setitem__(self, chave, valor) -> None:
        if chave in self:
            raise ArquivoInvalido(f"ID repetido em {self.tabela}: {chave}; corrija antes de salvar")
        super().__setitem__(chave, valor)


def _linhas(projeto: Projeto, memo_textos: dict | None = None) -> dict[str, dict[tuple, tuple]]:
    """{tabela: {chave: valores}}; os valores não incluem a chave. Falha (ValueError) antes de gravar
    qualquer coisa se algum número não for finito ou se um ID se repetir.

    IU.F37 (11/12/2026, Ctrl+S de obra grande): os documentos de desenho são a maior parte do arquivo (OBRA-7: 62 de
    76 MB de texto, quase todo na linha do edifício) e quase nunca mudam entre dois salvamentos. `memo_textos`
    guarda o texto de cada documento pela identidade e pela revisão ({id(doc): (doc, revisão, texto)}): todo comando
    que cria ou altera um documento lhe dá uma revisão nova (`revisoes.marcar_revisao`, H.4; o desfazer devolve a
    antiga com o conteúdo antigo), então editar um detalhe refaz só o texto dele. A linha do edifício sai com uma
    marca no lugar de cada documento, trocada pelo texto guardado (o texto é compacto: sem recuo a acertar). O
    coletor de ciclos fica parado na montagem. Resultado igual byte a byte ao caminho sem memo."""
    import gc
    ligado = gc.isenabled()
    gc.disable()
    if memo_textos is None:                    # M10: o mesmo texto, sem montar os documentos pendentes (D-1950)
        memo_textos = {}
    try:
        return _linhas_montadas(projeto, memo_textos)
    finally:
        if ligado:
            gc.enable()


_MARCA_DOCUMENTO = "\x00estructo-documento:{}\x00"
_MARCA_NO_TEXTO = '"\\u0000estructo-documento:{}\\u0000"'      # a marca como sai no JSON, com as aspas


def _sem_documentos(projeto: Projeto) -> tuple[Any, list]:
    """Cópia rasa do projeto com uma marca no lugar de cada documento, e os documentos na ordem das marcas."""
    import copy
    esqueleto = copy.copy(projeto)
    esqueleto.edificios = []
    documentos = []
    for e in projeto.edificios:
        sem_docs = copy.copy(e)
        sem_docs.documentos = [_MARCA_DOCUMENTO.format(len(documentos) + k) for k in range(len(e.documentos))]
        documentos += itens_crus(e.documentos)          # M10: os não montados vão como foram lidos
        esqueleto.edificios.append(sem_docs)
    return esqueleto, documentos


def texto_do_documento(d, memo_textos: dict) -> str:
    """O texto de um documento na linha do edifício, guardado em `memo_textos` enquanto ele for o mesmo objeto com a
    mesma revisão (IU.F37)."""
    guardado = memo_textos.get(id(d))
    if guardado is None or guardado[0] is not d or guardado[1] != d.revisao:
        guardado = memo_textos[id(d)] = (d, d.revisao, _texto_novo(d, memo_textos))
    return guardado[2]


def _texto_novo(d, memo_textos: dict) -> str:
    """Item 8 do 3º ranking (13/12/2026): documento montado depois de lido e não mexido (`lido_igual`) grava o texto
    do dicionário lido, como se continuasse pendente (M10), e aproveita o texto já guardado para o pendente."""
    if not montado(d):
        return _texto(d.dados)
    lido = lido_igual(d)
    if lido is None:
        return _texto(como_dicionario(d))
    guardado = memo_textos.get(id(lido))
    if guardado is not None and guardado[0] is lido and guardado[1] == lido.revisao:
        return guardado[2]
    return _texto(lido.dados)


def aquecer_textos(projeto: Projeto, memo_textos: dict, limite_s: float = 0.015) -> bool:
    """IU.F37: prepara aos poucos o texto dos documentos que ainda não estão em `memo_textos` (a tela chama com a
    interface parada, depois de abrir a obra ou de o processamento refazer os desenhos), para o Ctrl+S seguinte já
    achar tudo pronto. Prepara pelo menos um documento e para quando passa de `limite_s`; devolve True quando não sobra
    documento por preparar. Mesmo texto do salvar: só adianta o trabalho."""
    import time
    fim = time.perf_counter() + limite_s
    feito = False
    for e in projeto.edificios:
        for d in itens_crus(e.documentos):              # M10: sem montar os pendentes
            guardado = memo_textos.get(id(d))
            if guardado is not None and guardado[0] is d and guardado[1] == d.revisao:
                continue
            if feito and time.perf_counter() > fim:
                return False
            texto_do_documento(d, memo_textos)
            feito = True
    return True


def _texto_do_edificio(e: dict, documentos: list, memo_textos: dict) -> str | None:
    """A linha do edifício com o texto guardado de cada documento no lugar da marca (None: a marca aparece também num
    texto do projeto, e quem chama segue pelo caminho inteiro)."""
    marcas = e["documentos"]
    texto = _texto(e)
    partes, inicio = [], 0
    for marca in marcas:
        n = int(marca[len("\x00estructo-documento:"):-1])
        procurada = _MARCA_NO_TEXTO.format(n)
        k = texto.find(procurada, inicio)
        if k < 0 or texto.count(procurada) != 1:
            return None
        partes += [texto[inicio:k], texto_do_documento(documentos[n], memo_textos)]
        inicio = k + len(procurada)
    partes.append(texto[inicio:])
    return "".join(partes)


def _linhas_montadas(projeto: Projeto, memo_textos: dict | None) -> dict[str, dict[tuple, tuple]]:
    documentos: list = []
    if memo_textos is not None:
        esqueleto, documentos = _sem_documentos(projeto)
        bruto = como_dicionario(esqueleto)        # item 8 do 3º ranking: o mesmo JSON do `asdict`, mais depressa
    else:
        bruto = como_dicionario(projeto)
    edificios = bruto.pop("edificios")
    linhas: dict[str, dict[tuple, tuple]] = {t: _Linhas(t) for t in ("projeto", "edificios", "pavimentos", "objetos")}
    linhas["projeto"][(projeto.id,)] = (_texto(bruto),)
    for i, e in enumerate(edificios):
        eid = e["id"]
        pavimentos, pilares = e.pop("pavimentos"), e.pop("pilares")
        texto = _texto(e) if memo_textos is None else _texto_do_edificio(e, documentos, memo_textos)
        if texto is None:                                    # marca repetida num texto do projeto: caminho inteiro
            return _linhas_montadas(projeto, None)
        linhas["edificios"][(eid,)] = (i, texto)
        for k, pl in enumerate(pilares):
            linhas["objetos"][(eid, pl["id"])] = ("Pilar", None, k, pl["revisao"], _texto(pl))
        for k, p in enumerate(pavimentos):
            for lista, tipo in _LISTAS_PAVIMENTO:
                for j, obj in enumerate(p.pop(lista)):
                    linhas["objetos"][(eid, obj["id"])] = (tipo, p["id"], j, obj["revisao"], _texto(obj))
            linhas["pavimentos"][(eid, p["id"])] = (k, _texto(p))
    return linhas


_COLUNAS = {"projeto": (("id",), ("dados",)),
            "edificios": (("id",), ("ordem", "dados")),
            "pavimentos": (("edificio_id", "id"), ("ordem", "dados")),
            "objetos": (("edificio_id", "id"), ("tipo", "pavimento_id", "ordem", "revisao", "dados"))}


def _ler_linhas(con: sqlite3.Connection) -> dict[str, dict[tuple, tuple]]:
    saida = {}
    for tabela, (chave, valores) in _COLUNAS.items():
        cols = ", ".join(chave + valores)
        saida[tabela] = {tuple(r[:len(chave)]): tuple(r[len(chave):])
                         for r in con.execute(f"SELECT {cols} FROM {tabela}")}
    return saida


def _montar(con: sqlite3.Connection) -> Projeto:
    try:
        linhas = _ler_linhas(con)
    except sqlite3.Error as erro:
        raise ArquivoInvalido(f"arquivo de projeto incompleto: {erro}") from erro
    try:
        if len(linhas["projeto"]) != 1:
            raise ArquivoInvalido("o arquivo deve ter exatamente um projeto")
        (dados_projeto,), = linhas["projeto"].values()
        bruto = json.loads(dados_projeto)
        objetos: dict[tuple, list] = {}
        for (eid, _), (tipo, pav, ordem, _rev, dados) in linhas["objetos"].items():
            objetos.setdefault((eid, pav, tipo), []).append((ordem, json.loads(dados)))
        def lista(eid, pav, tipo):
            return [d for _, d in sorted(objetos.pop((eid, pav, tipo), []), key=lambda x: x[0])]
        pav_por_edificio: dict[str, list] = {}
        for (eid, _), (ordem, dados) in linhas["pavimentos"].items():
            pav_por_edificio.setdefault(eid, []).append((ordem, json.loads(dados)))
        edificios = []
        for (eid,), (_, dados) in sorted(linhas["edificios"].items(), key=lambda x: x[1][0]):
            e = json.loads(dados)
            e["pilares"] = lista(eid, None, "Pilar")
            e["pavimentos"] = []
            for _, p in sorted(pav_por_edificio.pop(eid, []), key=lambda x: x[0]):
                for nome, tipo in _LISTAS_PAVIMENTO:
                    p[nome] = lista(eid, p.get("id"), tipo)
                e["pavimentos"].append(p)
            edificios.append(e)
    except (json.JSONDecodeError, TypeError, AttributeError) as erro:
        raise ArquivoInvalido(f"conteúdo inválido: {erro}") from erro
    if objetos or pav_por_edificio:
        raise ArquivoInvalido("há elementos ou pavimentos sem edifício ou sem pavimento no arquivo")
    bruto["edificios"] = edificios
    return provisorio.de_dicionario({"formato": provisorio.FORMATO, "versao_formato": provisorio.VERSAO_FORMATO,
                                     "projeto": bruto})


# --- manifesto, esquema e migração ----------------------------------------------------------------
def _manifesto(projeto: Projeto) -> dict[str, str]:
    programa = versao_programa.atual()
    return {"formato": FORMATO, "versao_esquema": str(VERSAO_ESQUEMA), "unidades": _texto(UNIDADES),
            "referencial": REFERENCIAL, "norma": projeto.norma, "revisao": str(projeto.revisao),
            "sqlite": sqlite3.sqlite_version,
            # versão do programa que gravou (14/11/2026): chaves novas do manifesto não quebram a leitura nas versões
            # anteriores, que só leem "formato" e "versao_esquema"
            "programa_versao": programa.numero, "programa_commit": programa.commit}


def _programa_do_arquivo(con: sqlite3.Connection) -> str:
    """Versão do Estructo que gravou o arquivo ("" nos arquivos anteriores a 14/11/2026)."""
    try:
        linha = con.execute("SELECT valor FROM manifesto WHERE chave = 'programa_versao'").fetchone()
    except sqlite3.DatabaseError:
        return ""
    return linha[0] if linha else ""


def _montar_explicando(con: sqlite3.Connection) -> Projeto:
    """`_montar`, com a causa provável quando o arquivo traz o que este programa não conhece: o elemento novo
    (campo desconhecido) vem de uma versão mais nova do Estructo, que o usuário resolve atualizando o programa."""
    try:
        return _montar(con)
    except ArquivoInvalido as erro:
        gravou, este = _programa_do_arquivo(con), versao_programa.atual().numero
        if versao_programa.mais_nova(gravou, este):
            raise ArquivoMaisNovo(f"Este projeto foi salvo pelo Estructo {gravou}, mais novo que este ({este}), e "
                                  f"traz dados que esta versão ainda não lê. Feche o Estructo e abra de novo pelo "
                                  f"atalho \"Abrir Estructo\", que baixa a versão nova.\n\nDetalhe: {erro}",
                                  gravou, este) from erro
        if "campos desconhecidos" in str(erro):
            origem = f"pelo Estructo {gravou}" if gravou else "por outra versão do Estructo"
            raise ArquivoMaisNovo(f"Este projeto foi salvo {origem} e traz dados que esta versão ({este}) não "
                                  f"conhece; o mais provável é que ele venha de uma versão mais nova. Feche o "
                                  f"Estructo e abra de novo pelo atalho \"Abrir Estructo\", que baixa a versão "
                                  f"nova.\n\nDetalhe: {erro}", gravou, este) from erro
        raise


def _criar_esquema(con: sqlite3.Connection) -> None:
    con.executescript(ESQUEMA)


def _versao(con: sqlite3.Connection) -> int:
    try:
        linhas = dict(con.execute("SELECT chave, valor FROM manifesto"))
    except sqlite3.DatabaseError as erro:
        raise ArquivoInvalido(f"não é um arquivo de projeto do Estructo: {erro}") from erro
    if linhas.get("formato") != FORMATO:
        raise ArquivoInvalido("não é um arquivo de projeto do Estructo")
    try:
        return int(linhas.get("versao_esquema", ""))
    except ValueError as erro:
        raise ArquivoInvalido("versão de esquema ilegível") from erro


def _migrar(con: sqlite3.Connection) -> int:
    """Leva o banco (uma cópia em memória) até a versão atual; devolve a versão de origem."""
    origem = versao = _versao(con)
    if versao > VERSAO_ESQUEMA:
        raise ArquivoInvalido(f"esquema {versao} é mais novo que o deste programa ({VERSAO_ESQUEMA}); "
                              "atualize o Estructo")
    while versao < VERSAO_ESQUEMA:
        if versao not in MIGRACOES:
            raise ArquivoInvalido(f"sem migração do esquema {versao} para {versao + 1}")
        with con:
            MIGRACOES[versao](con)
            versao += 1
            con.execute("UPDATE manifesto SET valor = ? WHERE chave = 'versao_esquema'", (str(versao),))
    return origem


def _tem_emissao(projeto: Projeto) -> bool:
    from estructo.modelo.emissao import ATUALIZAR, EMITIDA
    return any(f.status in (EMITIDA, ATUALIZAR) for e in projeto.edificios for f in e.folhas)


def e_sqlite(caminho: str | os.PathLike) -> bool:
    try:
        with open(caminho, "rb") as f:
            return f.read(len(CABECALHO_SQLITE)) == CABECALHO_SQLITE
    except OSError:
        return False


# --- abrir e salvar o arquivo inteiro -------------------------------------------------------------
@dataclass(frozen=True)
class Aberto:
    projeto: Projeto
    origem: str                 # "estructo", "json_provisorio"
    esquema_original: int       # versão de esquema lida do disco (0 no JSON provisório)
    somente_leitura: bool       # emissão registrada e migração não confirmada
    versao_programa: str = ""   # versão do Estructo que gravou o arquivo ("" antes de 14/11/2026 e no JSON)


def _copiar_para_memoria(caminho: Path) -> sqlite3.Connection:
    """Cópia em memória do arquivo. Sem URI (caminho com #, ? ou % fica intacto) e sem modo só leitura,
    para o SQLite poder desfazer uma transação interrompida por queda (journal pendente) antes de ler."""
    if not e_sqlite(caminho):
        raise ArquivoInvalido(f"não é um arquivo de projeto do Estructo: {caminho}")
    try:
        origem = sqlite3.connect(caminho)
    except sqlite3.Error as erro:
        raise ArquivoInvalido(f"não foi possível ler: {erro}") from erro
    memoria = sqlite3.connect(":memory:")
    try:
        origem.backup(memoria)
    except sqlite3.DatabaseError as erro:
        memoria.close()
        raise ArquivoInvalido(f"não é um arquivo de projeto do Estructo: {erro}") from erro
    finally:
        origem.close()
    return memoria


def _abrir_em_memoria(caminho: Path, confirmar_migracao: bool) -> tuple[sqlite3.Connection, Aberto]:
    con = _copiar_para_memoria(caminho)
    try:
        origem = _migrar(con)
        projeto = _montar_explicando(con)
        gravou = _programa_do_arquivo(con)
        _ler_imagens(con)
    except BaseException:
        con.close()
        raise
    migrou = origem < VERSAO_ESQUEMA
    return con, Aberto(projeto, "estructo", origem, migrou and not confirmar_migracao and _tem_emissao(projeto),
                       gravou)


def abrir_detalhado(caminho: str | os.PathLike, confirmar_migracao: bool = False) -> Aberto:
    caminho = Path(caminho)
    if not e_sqlite(caminho):                      # JSON provisório (C.1): importa mantendo os IDs
        if not caminho.is_file():
            raise FileNotFoundError(caminho)
        try:
            return Aberto(provisorio.abrir(caminho), "json_provisorio", 0, False)
        except UnicodeDecodeError as erro:
            raise ArquivoInvalido("não é um arquivo de projeto do Estructo") from erro
    con, aberto = _abrir_em_memoria(caminho, confirmar_migracao)
    con.close()
    return aberto


def abrir(caminho: str | os.PathLike) -> Projeto:
    return abrir_detalhado(caminho).projeto


def _escrever_linhas(con: sqlite3.Connection, linhas: dict[str, dict[tuple, tuple]]) -> None:
    for tabela, (chave, valores) in _COLUNAS.items():
        cols = chave + valores
        con.executemany(f"INSERT INTO {tabela} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                        [k + v for k, v in linhas[tabela].items()])


def _trocar_atomicamente(destino: Path, escrever: Callable[[Path], None]) -> Path:
    """Escreve num temporário na pasta do destino e troca. Em qualquer falha o destino fica como estava."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    descritor, nome = tempfile.mkstemp(dir=destino.parent, prefix=destino.name + ".", suffix=".tmp")
    os.close(descritor)
    temporario = Path(nome)
    try:
        temporario.unlink()                         # o SQLite cria o arquivo do zero
        escrever(temporario)
        provisorio.substituir(temporario, destino)     # tenta de novo se o OneDrive segura o arquivo (28/11/2026)
    except BaseException:
        for resto in (temporario, Path(f"{temporario}-journal")):
            resto.unlink(missing_ok=True)
        raise
    return destino


def _novo_banco(caminho: Path, projeto: Projeto | None, linhas: dict, diferencas: list[tuple] = (),
                manifesto: dict[str, str] | None = None, imagens: list | None = None) -> None:
    con = sqlite3.connect(caminho)
    try:
        with con:
            _criar_esquema(con)
            con.executemany("INSERT INTO manifesto VALUES (?, ?)",
                            (manifesto if manifesto is not None else _manifesto(projeto)).items())
            _escrever_linhas(con, linhas)
            con.executemany("INSERT INTO diferencas (revisao, edificio_id, descricao, dados) VALUES (?, ?, ?, ?)",
                            diferencas)
            if imagens is None and projeto is not None:
                imagens = _imagens_para_gravar(projeto)
            if imagens:
                con.execute(ESQUEMA_IMAGENS)
                con.executemany("INSERT INTO imagens (nome, chave, dados) VALUES (?, ?, ?)", imagens)
    finally:
        con.close()


def salvar(projeto: Projeto, caminho: str | os.PathLike, memo_textos: dict | None = None) -> Path:
    """Grava o projeto inteiro de forma atômica. `memo_textos`: o texto guardado de cada documento (IU.F37, `_linhas`)."""
    return preparar_gravacao(projeto, memo_textos)(caminho)


def preparar_gravacao(projeto: Projeto, memo_textos: dict | None = None) -> Callable[[str | os.PathLike], Path]:
    """IU.F43 (11/12/2026): o texto do projeto inteiro (as linhas e o manifesto), tirado agora; devolve `gravar(caminho)`,
    que só escreve no disco e não lê mais o projeto (pode rodar noutra linha enquanto o usuário edita). O arquivo é o
    mesmo de `salvar` no mesmo instante, byte a byte."""
    linhas = _linhas(projeto, memo_textos)         # falha aqui não toca o disco
    manifesto = _manifesto(projeto)
    imagens = _imagens_para_gravar(projeto)        # EM.4: as perspectivas renderizadas, tiradas agora também
    return lambda caminho: _trocar_atomicamente(Path(caminho),
                                                lambda tmp: _novo_banco(tmp, None, linhas, manifesto=manifesto,
                                                                        imagens=imagens))


# --- arquivo de trabalho (gravação incremental e recuperação) -------------------------------------
@dataclass(frozen=True)
class Gravacao:
    inseridas: int
    alteradas: int
    apagadas: int

    @property
    def total(self) -> int:
        return self.inseridas + self.alteradas + self.apagadas


def _linha_diferenca(projeto: Projeto, dif) -> tuple:
    return (projeto.revisao, dif.edificio_id, dif.descricao, _texto(asdict(dif)))


class ArquivoProjeto:
    """Arquivo de trabalho local de um projeto aberto. `gravar` depois de cada comando confirmado
    (só as linhas que mudaram); `salvar` copia para o destino do usuário."""

    def __init__(self, trabalho: Path, destino: Path | None, con: sqlite3.Connection) -> None:
        self.trabalho, self.destino, self._con = trabalho, destino, con
        self._linhas = _ler_linhas(con)

    @classmethod
    def criar(cls, projeto: Projeto, trabalho: str | os.PathLike,
              destino: str | os.PathLike | None = None) -> "ArquivoProjeto":
        trabalho = Path(trabalho)
        trabalho.unlink(missing_ok=True)
        trabalho.parent.mkdir(parents=True, exist_ok=True)
        _novo_banco(trabalho, projeto, _linhas(projeto))
        return cls(trabalho, Path(destino) if destino else None, sqlite3.connect(trabalho))

    @classmethod
    def de_arquivo(cls, destino: str | os.PathLike, trabalho: str | os.PathLike,
                   confirmar_migracao: bool = False) -> tuple["ArquivoProjeto", Aberto]:
        """Abre o arquivo do usuário e faz dele o arquivo de trabalho por `backup()` (já migrado): o
        histórico de diferenças e os resultados guardados continuam no trabalho e voltam no salvar."""
        destino, trabalho = Path(destino), Path(trabalho)
        if not e_sqlite(destino):
            aberto = abrir_detalhado(destino, confirmar_migracao)
            return cls.criar(aberto.projeto, trabalho), aberto
        memoria, aberto = _abrir_em_memoria(destino, confirmar_migracao)
        try:
            trabalho.unlink(missing_ok=True)
            trabalho.parent.mkdir(parents=True, exist_ok=True)
            alvo = sqlite3.connect(trabalho)
            memoria.backup(alvo)
        finally:
            memoria.close()
        arquivo = cls(trabalho, destino, alvo)
        # a referência das próximas gravações é o projeto como o programa o tem (números já normalizados
        # pela leitura), não o texto antigo das linhas: sem isso, 0 gravado como int contaria como mudança
        arquivo._linhas = _linhas(aberto.projeto)
        return arquivo, aberto

    def gravar(self, projeto: Projeto, diferencas=()) -> Gravacao:
        """Uma transação: linhas novas, alteradas e apagadas, mais as diferenças confirmadas."""
        novas = _linhas(projeto)
        ins = alt = apg = 0
        with self._con:
            for tabela, (chave, valores) in _COLUNAS.items():
                antes, depois = self._linhas[tabela], novas[tabela]
                where = " AND ".join(f"{c} = ?" for c in chave)
                for k in antes.keys() - depois.keys():
                    self._con.execute(f"DELETE FROM {tabela} WHERE {where}", k)
                    apg += 1
                for k, v in depois.items():
                    if k not in antes:
                        cols = chave + valores
                        self._con.execute(f"INSERT INTO {tabela} ({', '.join(cols)}) "
                                          f"VALUES ({', '.join('?' * len(cols))})", k + v)
                        ins += 1
                    elif antes[k] != v:
                        sets = ", ".join(f"{c} = ?" for c in valores)
                        self._con.execute(f"UPDATE {tabela} SET {sets} WHERE {where}", v + k)
                        alt += 1
            self._con.executemany("INSERT OR REPLACE INTO manifesto VALUES (?, ?)", _manifesto(projeto).items())
            self._con.executemany("INSERT INTO diferencas (revisao, edificio_id, descricao, dados) VALUES (?, ?, ?, ?)",
                                  [_linha_diferenca(projeto, d) for d in diferencas])
        self._linhas = novas
        return Gravacao(ins, alt, apg)

    def diferencas(self) -> list[dict]:
        return [{"seq": s, "revisao": r, "edificio_id": e, "descricao": d, "dados": json.loads(t)}
                for s, r, e, d, t in self._con.execute(
                    "SELECT seq, revisao, edificio_id, descricao, dados FROM diferencas ORDER BY seq")]

    def salvar(self, destino: str | os.PathLike | None = None) -> Path:
        destino = Path(destino) if destino else self.destino
        if destino is None:
            raise ValueError("sem destino para salvar")

        def copiar(tmp: Path) -> None:
            alvo = sqlite3.connect(tmp)
            try:
                self._con.backup(alvo)
            finally:
                alvo.close()
        _trocar_atomicamente(destino, copiar)
        self.destino = destino
        return destino

    def fechar(self, apagar_trabalho: bool = True) -> None:
        self._con.close()
        if apagar_trabalho:
            self.trabalho.unlink(missing_ok=True)


def recuperar(trabalho: str | os.PathLike) -> Projeto:
    """Depois de uma queda: o projeto como estava na última gravação do arquivo de trabalho."""
    return abrir(trabalho)


# --- compactar e restaurar (FER-01, G.15) ---------------------------------------------------------
# Conteúdo do modelo compactado (pedido FER-02 de 09/11/2026): o usuário escolhe o que vai junto.
# Categoria → extensões guardadas da pasta de resultados. Listagens e desenhos entram quando os
# gates que os geram (G08/G11) definirem os arquivos; até lá não há o que guardar.
CATEGORIAS_COMPACTAR: dict[str, tuple[str, ...]] = {
    "processamento": (".npy",),
    "listagens": (),
    "desenhos": (),
}
CONTEUDOS_COMPACTAR: dict[str, tuple[str, ...]] = {
    "backup": (),                                             # só o essencial para processar de novo
    "envio": ("listagens", "desenhos"),                       # para conferência, sem os resultados pesados
    "completo": ("processamento", "listagens", "desenhos"),
}


def conteudo_compactado(caminho: str | os.PathLike) -> str:
    """Conteúdo escolhido ao compactar ("" se o arquivo não veio do Compactar)."""
    con = _copiar_para_memoria(Path(caminho))
    try:
        _versao(con)
        linha = con.execute("SELECT valor FROM manifesto WHERE chave = 'conteudo_compactado'").fetchone()
    finally:
        con.close()
    return linha[0] if linha else ""


def compactar(caminho: str | os.PathLike, pasta_resultados: str | os.PathLike | None,
              destino: str | os.PathLike, conteudo: str = "completo") -> Path:
    """Cópia única e transportável: o projeto com os arquivos da pasta de resultados das categorias
    do `conteudo` escolhido, guardados na tabela `blobs` com o SHA-256 do conteúdo."""
    if conteudo not in CONTEUDOS_COMPACTAR:
        raise ValueError(f"conteúdo de compactação desconhecido: {conteudo}")
    extensoes = tuple(ext for cat in CONTEUDOS_COMPACTAR[conteudo] for ext in CATEGORIAS_COMPACTAR[cat])
    con = _copiar_para_memoria(Path(caminho))
    try:
        _migrar(con)
        with con:
            con.execute("DELETE FROM blobs")                     # só o que o conteúdo escolhido pede
            con.execute("INSERT OR REPLACE INTO manifesto VALUES ('conteudo_compactado', ?)", (conteudo,))
            if extensoes and pasta_resultados and Path(pasta_resultados).is_dir():
                for arquivo in sorted(Path(pasta_resultados).iterdir()):
                    if not (arquivo.is_file() and arquivo.suffix in extensoes):
                        continue
                    dados = arquivo.read_bytes()
                    con.execute("INSERT OR REPLACE INTO blobs (nome, hash, dados) VALUES (?, ?, ?)",
                                (arquivo.name, hashlib.sha256(dados).hexdigest(), dados))

        def escrever(tmp: Path) -> None:
            con.execute("VACUUM INTO ?", (str(tmp),))
        return _trocar_atomicamente(Path(destino), escrever)
    finally:
        con.close()


def restaurar(caminho: str | os.PathLike, pasta_resultados: str | os.PathLike) -> list[Path]:
    """Extrai os resultados guardados por `compactar` para a pasta de trabalho, conferindo o hash."""
    con = _copiar_para_memoria(Path(caminho))
    try:
        _versao(con)
        linhas = list(con.execute("SELECT hash, nome, dados FROM blobs ORDER BY nome"))
    except sqlite3.Error as erro:
        raise ArquivoInvalido(f"arquivo de projeto incompleto: {erro}") from erro
    finally:
        con.close()
    for h, nome, dados in linhas:              # confere tudo antes de escrever qualquer arquivo
        if not _nome_de_resultado_valido(nome):
            raise ArquivoInvalido(f"nome de resultado inválido: {nome!r}")
        if hashlib.sha256(dados).hexdigest() != h:
            raise ArquivoInvalido(f"resultado {nome} corrompido (hash não confere)")
    pasta = Path(pasta_resultados)
    pasta.mkdir(parents=True, exist_ok=True)
    saida = []
    for _, nome, dados in linhas:
        alvo = pasta / nome
        alvo.write_bytes(dados)
        saida.append(alvo)
    return saida


def _nome_de_resultado_valido(nome) -> bool:
    """Só um nome simples terminado em .npy: sem pasta, sem `..`, sem fluxo alternativo do NTFS (`:`)."""
    return (isinstance(nome, str) and nome.endswith(".npy") and len(nome) > 4
            and not any(c in nome for c in '/\\:*?"<>|\0') and nome not in (".", ".."))
