"""P.7l (DOC-19, DOC-23, D-264): Emitir — as folhas escolhidas (fôrmas e armaduras) nos formatos escolhidos, DXF e PDF,
numa pasta; cada folha emitida ganha a revisão (P.7g), a não ser que o usuário peça para emitir sem gerar revisão
(opção desligada por padrão, com aviso). Sem Qt.

- Folha com vistas (armação, detalhes): `saida_folha.exportar_dxf` e `exportar_pdf` (P.7f).
- Folha de fôrmas, locação ou cargas sem vistas: a planta do pavimento da folha em DXF, pelo gravador da P.7l1
  (`gravar_planta(pavimento_id, caminho)`, que a tela fornece, porque os traços saem da vista da planta). O PDF da planta
  ainda não existe: fica avisado, sem inventar.
- A folha é emitida (revisão nova, P.7g) antes de gravar, para o carimbo e o nome do arquivo já levarem a revisão
  desta emissão: `<código da folha>_<título>_<revisão>.<ext>`. Se nada for gravado, a folha fica como estava.

A emissão trabalha numa cópia da lista de folhas; quem chama grava a lista nova pelo comando da lista de emissão.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from estructo.modelo import emissao as em

FORMATOS = ("dxf", "pdf")
CONTEUDOS_DE_PLANTA = ("Formas", "Locação", "Cargas")
AVISO_SEM_REVISAO = ("Emitir sem gerar revisão: os arquivos saem com a revisão atual e a lista de emissão não "
                     "registra esta emissão. Use só para reimpressão de folhas que não mudaram.")


@dataclass
class ResultadoEmissao:
    folhas: list                                         # a lista de folhas depois da emissão (cópia)
    arquivos: list = field(default_factory=list)        # caminhos gravados
    avisos: list = field(default_factory=list)
    emitidas: list = field(default_factory=list)        # ids das folhas que ganharam revisão


def _limpo(texto: str) -> str:
    return re.sub(r"[^\w\-]+", "_", str(texto or ""), flags=re.UNICODE).strip("_") or "folha"


def e_de_planta(edificio, folha) -> bool:
    """Folha de fôrmas, locação ou cargas sem vistas: sai a planta do pavimento (P.7l1)."""
    com_vista = any(v.folha_id == folha.id for v in edificio.vistas_folha)
    return folha.conteudo in CONTEUDOS_DE_PLANTA and not com_vista


def nome_do_arquivo(projeto, edificio, folha, formato: str, criterios=None) -> str:
    """`<código>_<título>_<revisão>.<ext>`; a folha nunca emitida (sem revisão) sai como «R--»."""
    from estructo.desenho import carimbo as cb
    codigo = cb.dados_do_carimbo(projeto, edificio, folha, criterios)["codigo"]
    revisao = folha.rotulo_revisao if folha.revisao >= 0 else "R--"
    return f"{_limpo(codigo)}_{_limpo(folha.titulo)}_{revisao}.{formato}"


def emitir(projeto, edificio, folha_ids, pasta, data: str, formatos=FORMATOS, sem_revisao: bool = False,
           criterios=None, gravar_planta=None) -> ResultadoEmissao:
    """Grava os arquivos das folhas `folha_ids` em `pasta` e devolve a lista de folhas com as revisões novas."""
    from pathlib import Path

    from estructo.desenho import saida_folha as sf
    formatos = [f for f in formatos if f in FORMATOS]
    folhas = copy.deepcopy(edificio.folhas)
    resultado = ResultadoEmissao(folhas)
    if not formatos:
        resultado.avisos.append("Escolha ao menos um formato (DXF ou PDF).")
        return resultado
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    if sem_revisao:
        resultado.avisos.append(AVISO_SEM_REVISAO)
    for k, f in enumerate(folhas):
        if f.id not in folha_ids:
            continue
        alvo = copy.deepcopy(f)
        if not sem_revisao and alvo.status != em.EMITIDA:
            em.emitir(alvo, data)
        planta = e_de_planta(edificio, alvo)
        if not planta and not any(v.folha_id == f.id for v in edificio.vistas_folha):
            resultado.avisos.append(f"{f.titulo}: folha vazia; puxe os detalhes antes de emitir.")
            continue
        gravou = False
        for formato in formatos:
            caminho = pasta / nome_do_arquivo(projeto, edificio, alvo, formato, criterios)
            try:
                if planta:
                    if formato == "pdf":
                        resultado.avisos.append(f"{f.titulo}: o PDF da planta de fôrmas ainda não existe; saiu só o "
                                                "DXF.")
                        continue
                    if gravar_planta is None or not alvo.pavimento_id:
                        resultado.avisos.append(f"{f.titulo}: folha de planta sem pavimento; nada gravado.")
                        continue
                    gravar_planta(alvo.pavimento_id, str(caminho))
                elif formato == "dxf":
                    sf.exportar_dxf(projeto, edificio, alvo, caminho, criterios)
                else:
                    sf.exportar_pdf(projeto, edificio, alvo, caminho, criterios)
            except (OSError, ValueError) as erro:
                resultado.avisos.append(f"{f.titulo} ({formato.upper()}): {erro}")
                continue
            resultado.arquivos.append(str(caminho))
            gravou = True
        if gravou and alvo != f:                         # emitida: a revisão nova entra na lista
            folhas[k] = alvo
            resultado.emitidas.append(f.id)
    return resultado
