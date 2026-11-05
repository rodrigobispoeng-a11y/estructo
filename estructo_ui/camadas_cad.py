"""Tabelas de conversão de camadas CAD do usuário (D.2.2): estado em memória + preferências.

Decisão (recomendação adotada no D.2.2): as tabelas `LAYERST.DAT` são configuração do
escritório/usuário, não dado de engenharia do projeto. Nas preferências (QSettings, D.1) fica só o
CAMINHO do arquivo e a codificação escolhida, por tipo de desenho; o conteúdo é relido do disco ao
abrir o programa (e a janela de camadas). Nada do arquivo é copiado para o repositório nem para o
projeto, e o arquivo é só lido: este módulo nunca chama `gravar_layerst`.

Leitura e validação são do domínio (`estructo.exportacao.camadas_tqs`); aqui só se guarda o
resultado para a tela. Preferência não é dado do projeto, então não passa pelo `QUndoStack`
(mesmo critério das configurações do D.1).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from estructo.exportacao.camadas_tqs import ResultadoLeitura, TabelasCamadas, TipoDesenho, ler_layerst
from estructo_ui.preferencias import CODIFICACOES_CAMADAS, OrigemTabelaCamadas, Preferencias


@dataclass(frozen=True)
class EstadoTabelaCamadas:
    """O que a tela mostra para um tipo de desenho."""
    tipo: TipoDesenho
    origem: OrigemTabelaCamadas | None = None   # None = nenhuma tabela importada
    leitura: ResultadoLeitura | None = None     # None = arquivo não lido (sumiu ou não há origem)
    aviso: str = ""                             # problema de acesso ao arquivo, ao reabrir

    @property
    def em_uso(self) -> bool:
        """A tabela vale para a exportação: arquivo lido e com pelo menos uma regra válida."""
        return self.leitura is not None and bool(self.leitura.tabela.regras)


def texto_arquivo_sumido(caminho: str) -> str:
    return (f"Arquivo não encontrado: {caminho}. A tabela fica sem efeito até o arquivo voltar "
            "(Reler arquivo) ou ser importado de novo.")


class CamadasCad:
    """As duas tabelas (formas e armaduras) do usuário. Toda escrita vai para as preferências."""

    def __init__(self, preferencias: Preferencias) -> None:
        self.preferencias = preferencias
        self._estados: dict[TipoDesenho, EstadoTabelaCamadas] = {t: EstadoTabelaCamadas(t) for t in TipoDesenho}

    # --- leitura ----------------------------------------------------------------------
    @staticmethod
    def ler(tipo: TipoDesenho, caminho: str, codificacao: str = "") -> ResultadoLeitura:
        """Lê o arquivo sem adotar (a tela decide). Nunca lança: problemas vêm no resultado."""
        if codificacao not in CODIFICACOES_CAMADAS:
            raise ValueError(f"codificação desconhecida: {codificacao!r}")
        return ler_layerst(caminho, TipoDesenho(tipo), codificacao or None)

    def _ler_origem(self, origem: OrigemTabelaCamadas) -> EstadoTabelaCamadas:
        if not Path(origem.caminho).is_file():
            # arquivo sumido (rede, pendrive, renomeado): aviso, nunca exceção; a preferência fica
            return EstadoTabelaCamadas(origem.tipo, origem, None, texto_arquivo_sumido(origem.caminho))
        return EstadoTabelaCamadas(origem.tipo, origem, self.ler(origem.tipo, origem.caminho, origem.codificacao))

    def carregar(self) -> None:
        """Relê das preferências e do disco as tabelas dos dois tipos."""
        origens = self.preferencias.ler_camadas_cad()
        self._estados = {t: (self._ler_origem(origens[t]) if t in origens else EstadoTabelaCamadas(t))
                         for t in TipoDesenho}

    def reler(self, tipo: TipoDesenho) -> EstadoTabelaCamadas:
        estado = self._estados[TipoDesenho(tipo)]
        if estado.origem is not None:
            self._estados[estado.tipo] = self._ler_origem(estado.origem)
        return self._estados[estado.tipo]

    # --- alterações (gravam nas preferências na hora) ----------------------------------
    def adotar(self, leitura: ResultadoLeitura, codificacao: str = "") -> EstadoTabelaCamadas:
        """Passa a usar a tabela lida. Só o caminho e a codificação vão para as preferências."""
        tabela = leitura.tabela
        if not tabela.regras:
            raise ValueError("a leitura não tem nenhuma regra válida; não há o que adotar")
        origem = OrigemTabelaCamadas(tabela.tipo, str(Path(tabela.origem).absolute()), codificacao)
        self.preferencias.gravar_camadas_cad(origem)
        self._estados[tabela.tipo] = EstadoTabelaCamadas(tabela.tipo, origem, leitura)
        return self._estados[tabela.tipo]

    def remover(self, tipo: TipoDesenho) -> None:
        """Deixa de usar a tabela do tipo. O arquivo não é apagado nem alterado."""
        tipo = TipoDesenho(tipo)
        self.preferencias.remover_camadas_cad(tipo)
        self._estados[tipo] = EstadoTabelaCamadas(tipo)

    # --- consultas --------------------------------------------------------------------
    def estado(self, tipo: TipoDesenho) -> EstadoTabelaCamadas:
        return self._estados[TipoDesenho(tipo)]

    def tabelas(self) -> TabelasCamadas:
        """Só as tabelas em uso, para a exportação (escolha sempre pelo tipo, 13.5)."""
        tabelas = TabelasCamadas()
        for estado in self._estados.values():
            if estado.em_uso:
                tabelas = tabelas.com(estado.leitura.tabela)
        return tabelas

    def avisos(self) -> list[str]:
        """Avisos para a barra de estado ao abrir (arquivo sumido, preferência corrigida)."""
        saida = [f"Camadas CAD de {e.tipo.rotulo.lower()}: {e.aviso}" for e in self._estados.values() if e.aviso]
        saida += [f"Preferência de camadas CAD inválida ignorada: {c}" for c in self.preferencias.corrigidas_camadas]
        return saida


__all__ = ["CamadasCad", "EstadoTabelaCamadas", "texto_arquivo_sumido"]
