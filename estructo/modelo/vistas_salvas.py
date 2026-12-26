"""Vistas salvas da vista 3D (pedido do Eng. Rodrigo de 28/11/2026, painel «Vistas» do Trimble Connect). Sem Qt.

Uma vista salva guarda a câmera, o corte, a visibilidade (modo, pavimento, ocultar, isolar, transparência, cor), o
olho de cada IFC das disciplinas e as marcações; aplicar a vista volta a tudo isso de uma vez. Fica no edifício
(`Edificio.vistas_salvas`), fora da assinatura do processamento (não muda cálculo).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from estructo.modelo.anotacoes import Marcacao, validar_camera, validar_marcacao
from estructo.modelo.elementos import _novo_id
from estructo.modelo.estado_vista import estado_do_arquivo, validar_estado

NOME_BASE = "Vista"
MINIATURA_MAX = 200_000          # caracteres do PNG em base64 (a miniatura é pequena, ~160 × 100 px)


@dataclass
class VistaSalva:
    nome: str = ""
    camera: dict = field(default_factory=dict)          # anotacoes.CAMPOS_CAMERA (+ ortogonal, campo, escala)
    estado: dict = field(default_factory=dict)          # estado_vista (corte, visibilidade, IFC)
    marcacoes: list[Marcacao] = field(default_factory=list)
    miniatura: str = ""                                 # PNG em base64 (cartão do painel)
    autor: str = ""
    data: str = ""                                      # dd/mm/aaaa
    id: str = field(default_factory=_novo_id)


def validar_vista_salva(v: VistaSalva) -> list[str]:
    nome = v.nome if isinstance(v.nome, str) and v.nome.strip() else "Vista salva"
    erros = []
    if not isinstance(v.nome, str) or not v.nome.strip():
        erros.append("Vista salva sem nome.")
    if not all(isinstance(getattr(v, c), str) for c in ("miniatura", "autor", "data", "id")):
        erros.append(f"{nome}: campos que deveriam ser texto.")
    elif len(v.miniatura) > MINIATURA_MAX:
        erros.append(f"{nome}: miniatura grande demais.")
    if not v.camera:
        erros.append(f"{nome}: sem câmera.")
    erros += [f"{nome}: {e}" for e in validar_camera(v.camera)]
    erros += [f"{nome}: {e}" for e in validar_estado(v.estado)]
    if not isinstance(v.marcacoes, list) or not all(isinstance(m, Marcacao) for m in v.marcacoes):
        erros.append(f"{nome}: marcações inválidas.")
    else:
        erros += [f"{nome}: {e}" for m in v.marcacoes for e in validar_marcacao(m)]
    return erros


def validar_vistas(vistas: list[VistaSalva]) -> list[str]:
    erros = [e for v in vistas for e in validar_vista_salva(v)]
    vistos: set[str] = set()
    for v in vistas:
        chave = v.nome.strip().casefold() if isinstance(v.nome, str) else ""
        if chave and chave in vistos:
            erros.append(f"Duas vistas salvas com o nome {v.nome.strip()}.")
        vistos.add(chave)
    return erros


def construir_vista_salva(dados: dict, construir) -> VistaSalva:
    """Vista salva lida do arquivo (`construir(classe, dados, campo)` acusa campos desconhecidos)."""
    dados = dict(dados)
    marcacoes = []
    for k, m in enumerate(dados.pop("marcacoes", []) or []):
        mc = construir(Marcacao, m, f"marcacoes[{k}]")
        mc.pontos = [tuple(p) if isinstance(p, list) else p for p in mc.pontos]
        marcacoes.append(mc)
    camera = dados.pop("camera", {}) or {}
    if isinstance(camera, dict):
        camera = {c: tuple(v) if isinstance(v, list) else v for c, v in camera.items()}
    estado = dados.pop("estado", {}) or {}
    v = construir(VistaSalva, dados, "")
    v.marcacoes, v.camera, v.estado = marcacoes, camera, estado_do_arquivo(estado)
    return v


def nome_livre(vistas: list[VistaSalva], base: str = NOME_BASE) -> str:
    """O próximo nome «Vista n» que não existe (n = maior número usado + 1; começa em 1)."""
    padrao = re.compile(rf"^{re.escape(base)}\s+(\d+)$", re.IGNORECASE)
    usados = [int(m.group(1)) for v in vistas if (m := padrao.match(v.nome.strip()))]
    return f"{base} {max(usados, default=0) + 1}"


def mover(vistas: list[VistaSalva], vista_id: str, passo: int) -> bool:
    """Sobe (−1) ou desce (+1) a vista na lista; falso na ponta ou se não existe."""
    k = next((i for i, v in enumerate(vistas) if v.id == vista_id), None)
    if k is None or not 0 <= k + passo < len(vistas):
        return False
    vistas[k], vistas[k + passo] = vistas[k + passo], vistas[k]
    return True
