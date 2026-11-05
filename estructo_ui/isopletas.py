"""Arquivo de isopletas do escritório no editor de vento (C.12.3b): estado em memória + preferências.

Direito autoral: a figura das isopletas da NBR 6123 (e qualquer digitalização dela) não acompanha o
programa. O escritório digitaliza as isopletas do seu exemplar licenciado (`docs/formatos/isopletas.md`)
e importa o arquivo aqui. Como as tabelas de camadas CAD (D.2.2), só o CAMINHO vai para as
preferências do usuário (D.1); o conteúdo nunca é copiado (nem para as preferências, nem para o
projeto) e é relido do disco a cada abertura. Arquivo que sumiu vira aviso, nunca exceção.

Leitura, validação e consulta ponto → V0 são do domínio (`estructo.cargas.isopletas`).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from estructo.cargas.isopletas import IsopletasInvalidas, MapaIsopletas, ProblemaIsopletas, ler_isopletas
from estructo_ui.preferencias import Preferencias


@dataclass(frozen=True)
class EstadoIsopletas:
    """O que o mapa mostra: caminho gravado, mapa lido (None = sem arquivo em uso) e aviso."""
    caminho: str = ""                                  # "" = nenhum arquivo importado
    mapa: MapaIsopletas | None = None
    aviso: str = ""                                    # arquivo sumido ou que deixou de ser válido
    problemas: tuple[ProblemaIsopletas, ...] = ()      # da releitura que falhou

    @property
    def em_uso(self) -> bool:
        return self.mapa is not None


def texto_arquivo_sumido(caminho: str) -> str:
    return (f"Arquivo de isopletas não encontrado: {caminho}. O mapa fica sem isopletas até o arquivo "
            "voltar ou ser importado de novo.")


def texto_arquivo_invalido(caminho: str) -> str:
    return (f"O arquivo de isopletas {caminho} não pôde ser relido (veja os problemas). O mapa fica sem "
            "isopletas até o arquivo ser corrigido ou outro ser importado.")


def ler(caminho: str) -> MapaIsopletas:
    """Lê sem adotar (a tela decide). Problema de acesso ou de conteúdo: `IsopletasInvalidas`."""
    return ler_isopletas(caminho)


def carregar(preferencias: Preferencias) -> EstadoIsopletas:
    """Relê das preferências e do disco o arquivo em uso."""
    caminho = preferencias.ler_isopletas()
    if caminho is None:
        return EstadoIsopletas()
    if not Path(caminho).is_file():
        # rede desligada, pendrive, renomeado: aviso; a preferência fica (o arquivo pode voltar)
        return EstadoIsopletas(caminho, None, texto_arquivo_sumido(caminho))
    try:
        return EstadoIsopletas(caminho, ler(caminho))
    except IsopletasInvalidas as erro:
        return EstadoIsopletas(caminho, None, texto_arquivo_invalido(caminho), erro.problemas)


def adotar(preferencias: Preferencias, caminho: str, mapa: MapaIsopletas) -> EstadoIsopletas:
    """Passa a usar o arquivo lido. Só o caminho absoluto vai para as preferências."""
    absoluto = str(Path(caminho).absolute())
    preferencias.gravar_isopletas(absoluto)
    return EstadoIsopletas(absoluto, mapa)


def esquecer(preferencias: Preferencias) -> EstadoIsopletas:
    """Deixa de usar o arquivo. O arquivo não é apagado nem alterado."""
    preferencias.remover_isopletas()
    return EstadoIsopletas()


__all__ = ["EstadoIsopletas", "adotar", "carregar", "esquecer", "ler", "texto_arquivo_invalido",
           "texto_arquivo_sumido"]
