"""Limpar edifício (pedido do Eng. Rodrigo, 22/11/2026 19h26 Cuiabá): «um botão na ribbon para limpar os dados de
processamento, desenhos, relatórios etc. de um edifício». Sem Qt.

O que cada categoria apaga (hipóteses na D-459, a mais conservadora em cada ponto):

- ``processamento``: o registro do último processamento global do edifício (revisão, assinaturas das fôrmas e as
  listas da Central de avisos vindas do cálculo; `RegistroProcessamento`) e os resultados numéricos da pasta de
  resultados do projeto (``<projeto>-resultados/*.npy``). Tudo se refaz pelo Processar.
- ``desenhos_gerados``: detalhes de armação gerados pelo programa (documento com ``aplicacao``) e nunca editados
  (verificação «Gerada»). Saem com as vistas deles nas folhas.
- ``desenhos_editados``: detalhes gerados e depois editados, em verificação ou verificados (trabalho do engenheiro;
  desmarcado por padrão).
- ``desenhos_manuais``: documentos desenhados à mão (sem ``aplicacao``: detalhes típicos, desenhos livres;
  desmarcado por padrão).
- ``folhas_emitidas`` (pedido de 22/11/2026 19h37 Cuiabá): as folhas já emitidas, com o histórico de revisões, e as
  vistas delas; desmarcado por padrão. Com elas fora, os desenhos que elas protegiam seguem a regra da sua categoria.
- ``relatorios``: os demais arquivos da pasta de resultados do projeto (listagens, relatórios e desenhos exportados).
  A pasta é do projeto, não do edifício: com mais de um edifício no projeto o padrão é desmarcado.

LE.1 (pedido do Eng. Rodrigo, 16/12/2026: «o botão de limpar o edifício não está fazendo a limpeza completa: ainda
ficam resquícios de relatórios, os detalhamentos de armaduras; a lista de emissão ainda fica preenchida com as pranchas
(sem desenho); listas de materiais ainda ficam disponíveis»). Inventário dos produtos gerados, medido no edifício-exemplo
por `tools/bench/inventario_limpeza.py` (global com detalhamento + «Gerar detalhamento» + limpeza):

- no projeto: os documentos (armaduras, plantas de fôrmas, cortes, perspectivas, tabela de consumo, detalhes típicos
  postos pelo Gerar), as vistas deles, as folhas da lista de emissão e o registro do processamento (avisos da Central,
  grupos processados e conferências). As cotas automáticas das plantas de fôrmas (`DesenhoPlanta.cota_auto`, com o
  registro `CotagemPlanta`) também saem do Gerar, mas ficam: decisão do Eng. Rodrigo (16/12/2026, cartão do LE.1),
  as cotas da planta são do modelo;
- ao lado do projeto: o «<projeto>.resultados» (memórias do memorial, U.15p) e a pasta «<projeto>-resultados»;
- fora do projeto: as grelhas do último global (`analitico.memoria_grelhas`, GD.9), que deixavam o Gerar detalhamento
  rodar sem processar de novo;
- na sessão (a tela limpa): o resultado do último global (relatórios, pasta Grelha e Pilares «em dia», quantitativos),
  os processamentos de cada grupo, a estabilidade global e os cálculos de muros, cortinas e sapatas.

Antes do LE.1 ficavam: as folhas não emitidas (vazias), o «.resultados», as grelhas guardadas e o
resultado do global na sessão (os relatórios abriam como antes); e a categoria do processamento ficava desligada quando
o registro não tinha avisos (contagem zero), e então nada da sessão saía.

Nunca se apaga: o modelo (elementos, cargas, critérios), as cotas e textos das plantas (também as automáticas), e as
folhas ainda não emitidas que continuam com algum desenho (montadas à mão ou com desenho feito à mão) ou que nunca
tiveram desenho. A folha não emitida que fica sem nenhuma vista depois da limpeza sai junto com os desenhos. Sem marcar
as folhas emitidas, o documento que tem vista numa folha já emitida também fica (o histórico de revisões da folha não
pode perder o desenho que foi emitido).

Os desenhos saem por uma diferença de domínio (um Ctrl+Z volta todos); as folhas, pela lista de emissão (como o
Excluir dela, fora do Ctrl+Z). O registro do processamento e os arquivos
apagados não voltam pelo desfazer: o processamento se refaz e os arquivos se geram de novo.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path

from estructo.modelo import comandos as cm
from estructo.modelo import emissao as em
from estructo.modelo.registro_processamento import RegistroProcessamento

PROCESSAMENTO, DESENHOS_GERADOS, DESENHOS_EDITADOS, DESENHOS_MANUAIS, FOLHAS_EMITIDAS, RELATORIOS = (
    "processamento", "desenhos_gerados", "desenhos_editados", "desenhos_manuais", "folhas_emitidas", "relatorios")
CATEGORIAS = (PROCESSAMENTO, DESENHOS_GERADOS, DESENHOS_EDITADOS, DESENHOS_MANUAIS, FOLHAS_EMITIDAS, RELATORIOS)
ROTULOS = {
    PROCESSAMENTO: "Resultados do processamento",
    DESENHOS_GERADOS: "Desenhos de armação gerados (não editados)",
    DESENHOS_EDITADOS: "Desenhos de armação editados ou verificados",
    DESENHOS_MANUAIS: "Desenhos feitos à mão (detalhes típicos e livres)",
    FOLHAS_EMITIDAS: "Folhas já emitidas (com o histórico de revisões)",
    RELATORIOS: "Relatórios, listagens e arquivos exportados",
}
DESCRICOES = {
    PROCESSAMENTO: "Pórtico, grelhas e dimensionamento do último Processar, com os avisos do cálculo na Central, os "
                   "relatórios e as memórias guardadas com o projeto. Refaz-se pelo Processar.",
    DESENHOS_GERADOS: "Detalhes, plantas, cortes e perspectivas gerados e nunca editados, com as vistas e as folhas "
                      "não emitidas que ficam vazias.",
    DESENHOS_EDITADOS: "Detalhes gerados que o engenheiro editou ou verificou. A edição se perde.",
    DESENHOS_MANUAIS: "Documentos desenhados no editor, sem cálculo por trás. Não se refazem sozinhos.",
    FOLHAS_EMITIDAS: "Saem da lista de emissão com as revisões. Os desenhos delas passam a seguir as opções acima.",
    RELATORIOS: "Arquivos da pasta de resultados do projeto, também nas subpastas (vale para todos os edifícios do "
                "projeto).",
}
# padrão da janela: o que se refaz sozinho vem marcado; trabalho do engenheiro, desmarcado
PADRAO = {PROCESSAMENTO: True, DESENHOS_GERADOS: True, DESENHOS_EDITADOS: False, DESENHOS_MANUAIS: False,
          FOLHAS_EMITIDAS: False, RELATORIOS: True}
EXTENSOES_PROCESSAMENTO = (".npy",)     # arquivo.CATEGORIAS_COMPACTAR["processamento"]
GERADA = "Gerada"                       # estructo.desenho.verificacao.GERADA


def pasta_resultados(caminho_projeto: str | Path | None) -> Path | None:
    """A pasta de resultados ao lado do arquivo do projeto (a mesma do Compactar/Restaurar, FER-01)."""
    if not caminho_projeto:
        return None
    origem = Path(caminho_projeto)
    return origem.with_name(origem.stem + "-resultados")


def folha_emitida(folha) -> bool:
    return folha.revisao >= 0 or folha.status in (em.EMITIDA, em.ATUALIZAR)


def categoria_do_documento(doc) -> str:
    if not getattr(doc, "aplicacao", None):
        return DESENHOS_MANUAIS
    return DESENHOS_GERADOS if getattr(doc, "verificacao", GERADA) == GERADA else DESENHOS_EDITADOS


def folhas_a_apagar(edificio, categorias) -> list:
    """As folhas que saem: as emitidas, se a categoria foi marcada, e (LE.1) as não emitidas que ficam sem nenhuma
    vista depois da limpeza (`folhas_vazias`)."""
    emitidas = [f for f in edificio.folhas if folha_emitida(f)] if FOLHAS_EMITIDAS in set(categorias) else []
    vazias = {f.id for f in folhas_vazias(edificio, categorias)}
    return [f for f in edificio.folhas if f in emitidas or f.id in vazias]


def _documentos_que_saem(edificio, categorias) -> set[str]:
    escolhidas = set(categorias)
    protegidos = documentos_protegidos(edificio, escolhidas)
    return {d.id for d in edificio.documentos
            if d.id not in protegidos and categoria_do_documento(d) in escolhidas}


def folhas_vazias(edificio, categorias) -> list:
    """LE.1: as folhas ainda não emitidas que tinham desenho e ficam sem nenhuma vista depois da limpeza (as pranchas
    do «Gerar detalhamento», sem desenho, ficavam na lista de emissão). A folha com algum desenho que fica (feito à
    mão, editado e não marcado) continua, e a folha que nunca teve vista (criada à mão, ainda vazia) também."""
    saem = _documentos_que_saem(edificio, categorias)
    vistas: dict[str, list] = {}
    for v in edificio.vistas_folha:
        vistas.setdefault(v.folha_id, []).append(v)
    return [f for f in edificio.folhas if not folha_emitida(f) and vistas.get(f.id)
            and all(v.documento_id in saem for v in vistas[f.id])]


def documentos_protegidos(edificio, categorias=()) -> set[str]:
    """Ids dos documentos com vista numa folha emitida que fica (esses nunca saem na limpeza)."""
    saem = {f.id for f in edificio.folhas if folha_emitida(f)} if FOLHAS_EMITIDAS in set(categorias) else set()
    emitidas = {f.id for f in edificio.folhas if folha_emitida(f) and f.id not in saem}
    return {v.documento_id for v in edificio.vistas_folha if v.folha_id in emitidas}


@dataclass
class Levantamento:
    """O que cada categoria apagaria, para a janela mostrar antes de confirmar."""
    processamento: bool = False                         # o edifício tem registro de processamento
    avisos_do_calculo: int = 0                          # avisos guardados no registro
    documentos: dict = field(default_factory=dict)      # categoria → [nomes]
    protegidos: list = field(default_factory=list)      # nomes dos documentos em folha emitida
    folhas_emitidas: list = field(default_factory=list)  # títulos das folhas já emitidas
    arquivos: dict = field(default_factory=dict)        # categoria → [Path]
    folhas_vazias: list = field(default_factory=list)   # LE.1: títulos das folhas não emitidas que ficam sem desenho
    # LE.1: resultados fora do registro: o global guardado na sessão (relatórios) e as memórias ao lado do projeto
    resultados_sessao: bool = False
    resultados_salvos: bool = False

    def quantidade(self, categoria: str) -> int:
        if categoria == PROCESSAMENTO:
            return (int(self.processamento or self.resultados_sessao or self.resultados_salvos)
                    + len(self.arquivos.get(PROCESSAMENTO, [])))
        if categoria == FOLHAS_EMITIDAS:
            return len(self.folhas_emitidas)
        if categoria == RELATORIOS:
            return len(self.arquivos.get(RELATORIOS, []))
        return len(self.documentos.get(categoria, []))

    @property
    def vazio(self) -> bool:
        return not any(self.quantidade(c) for c in CATEGORIAS)


def arquivos_da_pasta(pasta: str | Path | None) -> dict[str, list[Path]]:
    """Arquivos da pasta de resultados por categoria; LE.1: também os das subpastas (antes só os soltos na pasta, como o
    Compactar, e o que estava numa subpasta ficava)."""
    saida: dict[str, list[Path]] = {PROCESSAMENTO: [], RELATORIOS: []}
    if not pasta or not Path(pasta).is_dir():
        return saida
    for arquivo in sorted(Path(pasta).rglob("*")):
        if arquivo.is_file():
            saida[PROCESSAMENTO if arquivo.suffix.lower() in EXTENSOES_PROCESSAMENTO else RELATORIOS].append(arquivo)
    return saida


def registro_vazio(reg) -> bool:
    """O registro do processamento sem nada: nem revisão, nem fôrmas, avisos, grupos processados ou conferências."""
    return not (reg.existe or reg.formas or reg.grupos or reg.avisos or reg.grupos_processados or reg.conferencias)


def levantar(edificio, pasta: str | Path | None = None, caminho_projeto: str | Path | None = None) -> Levantamento:
    """O que a limpeza apagaria. `caminho_projeto`: para conferir as memórias guardadas ao lado dele (LE.1); a tela
    acrescenta `resultados_sessao`."""
    reg = edificio.processamento
    # LE.1: os grupos processados e as conferências (R.1) também contam; antes, registro sem avisos dava contagem zero
    # e a caixa do processamento ficava desligada
    lev = Levantamento(processamento=not registro_vazio(reg),
                       avisos_do_calculo=sum(len(v) for v in reg.avisos.values()))
    lev.resultados_salvos = tem_resultados_salvos(caminho_projeto, edificio.id)
    lev.folhas_emitidas = [f.titulo for f in edificio.folhas if folha_emitida(f)]
    lev.folhas_vazias = [f.titulo for f in folhas_vazias(edificio, (DESENHOS_GERADOS,))]

    protegidos = documentos_protegidos(edificio)
    for doc in edificio.documentos:
        if doc.id in protegidos:
            lev.protegidos.append(doc.nome)
        else:
            lev.documentos.setdefault(categoria_do_documento(doc), []).append(doc.nome)
    lev.arquivos = arquivos_da_pasta(pasta)
    return lev


def diferenca_desenhos(edificio, categorias) -> cm.Diferenca:
    """Os documentos das categorias de desenho escolhidas e as vistas deles nas folhas, mais as vistas das folhas
    emitidas e das folhas que ficam vazias (LE.1) que saem, numa diferença (um Ctrl+Z). Documento com vista em folha
    emitida que fica não sai. Vazia quando não há o que apagar."""
    escolhidas = set(categorias)
    folhas_fora = {f.id for f in folhas_a_apagar(edificio, escolhidas)}
    ids = _documentos_que_saem(edificio, escolhidas)
    # LE.1: e as vistas soltas, de folha que já não está na lista (o Ctrl+Z de uma limpeza devolve as vistas, e as
    # folhas, fora do desfazer, não voltam)
    existentes = {f.id for f in edificio.folhas}
    entradas = [cm.Entrada(v.id, "VistaFolha", "", k, v) for k, v in enumerate(edificio.vistas_folha)
                if v.documento_id in ids or v.folha_id in folhas_fora or v.folha_id not in existentes]
    entradas += [cm.Entrada(d.id, "DocumentoDesenho", "", k, d) for k, d in enumerate(edificio.documentos)
                 if d.id in ids]
    return cm.Diferenca(f"Limpar {len(ids)} desenho(s) do edifício {edificio.nome}", edificio.id,
                        apagados=tuple(entradas))


def folhas_restantes(edificio, categorias) -> list:
    """A lista de emissão depois da limpeza (a tela a aplica pelo desfazer das configurações)."""
    saem = {f.id for f in folhas_a_apagar(edificio, categorias)}
    return [copy.deepcopy(f) for f in edificio.folhas if f.id not in saem]


def tem_resultados_salvos(caminho_projeto, edificio_id: str) -> bool:
    """LE.1: o «<projeto>.resultados» (U.15p) tem as memórias do edifício."""
    if not caminho_projeto:
        return False
    from estructo import resultados_salvos as rs
    return edificio_id in (rs.abrir(caminho_projeto).get("edificios") or {})


def limpar_resultados_salvos(caminho_projeto, edificio_id: str) -> bool:
    """LE.1: tira o edifício do «<projeto>.resultados» (as memórias do memorial do último processamento); sem nenhum
    edifício, o arquivo sai. Devolve se mudou. Os outros edifícios do projeto ficam."""
    if not tem_resultados_salvos(caminho_projeto, edificio_id):
        return False
    from estructo import resultados_salvos as rs
    dados = rs.abrir(caminho_projeto)
    del dados["edificios"][edificio_id]
    caminho = rs.caminho_dos_resultados(caminho_projeto)
    if dados["edificios"]:
        rs._escrever(caminho, dados)
    else:
        caminho.unlink(missing_ok=True)
    return True


def limpar_registro(edificio) -> RegistroProcessamento:
    """Zera o registro do último processamento do edifício; devolve o antigo (cópia)."""
    antigo = copy.deepcopy(edificio.processamento)
    edificio.processamento = RegistroProcessamento()
    return antigo


def apagar_arquivos(arquivos) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Apaga os arquivos; devolve (apagados, [(arquivo, erro)]). Um arquivo aberto em outro programa não derruba os
    outros."""
    feitos, falhas = [], []
    for arquivo in arquivos:
        try:
            Path(arquivo).unlink()
            feitos.append(Path(arquivo))
        except FileNotFoundError:
            continue
        except OSError as erro:
            falhas.append((Path(arquivo), str(erro)))
    return feitos, falhas
