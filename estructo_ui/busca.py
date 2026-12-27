"""Busca universal da barra superior (ADR-0003, ACESSO-FERRAMENTAS 3.9), item D.2B.5.

Resultados agrupados: Comandos (com caminho e atalho), Critérios, Pavimentos, Materiais e Seções.
Elementos, vistas, casos e ajuda entram quando existirem. A busca ignora acento e caixa e aceita
várias palavras (todas precisam aparecer). Sem Qt de interface: só lê o registro e o projeto.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo import criterios as cr
from estructo.funcionalidades import nome as nome_funcionalidade
from estructo.modelo import Projeto
from estructo_ui.comandos import RegistroComandos, normalizar
from estructo_ui.ferramentas_metalicas import motivo

GRUPOS = ("Comandos", "Critérios", "Pavimentos", "Materiais", "Seções")
MAXIMO_POR_GRUPO = 8


@dataclass(frozen=True)
class Resultado:
    grupo: str        # um de GRUPOS
    rotulo: str
    detalhe: str      # caminho e atalho, item da norma, edifício...
    tipo: str         # "comando", "criterio", "pavimento", "material", "secao"
    alvo: tuple       # id do comando; chave do critério; (edifício, pavimento) ou id do objeto

    @property
    def texto(self) -> str:
        return f"{self.rotulo}  —  {self.detalhe}" if self.detalhe else self.rotulo


def _casa(termos: list[str], *campos: str) -> bool:
    alvo = " ".join(normalizar(c) for c in campos)
    return all(t in alvo for t in termos)


def buscar(texto: str, registro: RegistroComandos, projeto: Projeto | None) -> list[Resultado]:
    termos = normalizar(texto).split()
    if not termos:
        return []
    resultados: list[Resultado] = []

    # Comandos: a ordem do registro (prefixo do rótulo primeiro) vale para uma palavra só
    comandos = registro.pesquisar(texto) if len(termos) == 1 else [
        c for c in registro.todos() if _casa(termos, c.rotulo, c.caminho, *c.palavras)]
    for c in comandos[:MAXIMO_POR_GRUPO]:
        atalho = registro.atalho(c.id)
        detalhe = c.caminho + (f"  ({atalho})" if atalho else "")
        if c.id in registro.fora_do_tipo:   # MET.20a
            detalhe += f"  • {motivo(c.id)}"
        elif not registro.disponivel(c.id):   # 3.1.3: nada some sem aviso
            detalhe += f"  • {nome_funcionalidade(c.funcionalidade)} desligada: escolha para ativar"
        resultados.append(Resultado("Comandos", c.rotulo, detalhe, "comando", (c.id,)))

    achados = [d for d in cr.CATALOGO if _casa(termos, d.rotulo, d.chave, d.grupo, d.item)]
    for d in achados[:MAXIMO_POR_GRUPO]:
        resultados.append(Resultado("Critérios", d.rotulo, f"{d.grupo} • NBR 6118 {d.item}", "criterio", (d.chave,)))

    if projeto is not None:
        pavimentos = [(e, p) for e in projeto.edificios for p in e.pavimentos
                      if _casa(termos, p.nome, p.tipo, e.nome)]
        for e, p in pavimentos[:MAXIMO_POR_GRUPO]:
            resultados.append(Resultado("Pavimentos", p.nome or "(sem nome)", e.nome, "pavimento", (e.id, p.id)))
        materiais = [m for m in projeto.materiais if _casa(termos, m.nome, m.tipo)]
        for m in materiais[:MAXIMO_POR_GRUPO]:
            resultados.append(Resultado("Materiais", m.nome, m.tipo, "material", (m.id,)))
        secoes = [s for s in projeto.secoes if _casa(termos, s.nome, s.forma)]
        for s in secoes[:MAXIMO_POR_GRUPO]:
            resultados.append(Resultado("Seções", s.nome, s.forma, "secao", (s.id,)))
    return resultados
