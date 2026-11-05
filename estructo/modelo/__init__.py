"""Modelo de domínio mínimo do Estructo (C.1). Sem Qt.

Unidades internas do ADR-0001: m, kN, kPa, MPa, rad. IDs persistentes (UUID) que nunca mudam
depois de criados. `Projeto.revisao` sobe a cada alteração registrada. A validação devolve uma
lista de problemas e não impede salvar: um projeto incompleto pode ser salvo, identificado como tal.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Any

ERRO, AVISO = "erro", "aviso"

TIPOS_PAVIMENTO = ("Fundação", "Térreo", "Tipo", "Cobertura", "Outro")
TIPOS_MATERIAL = ("concreto", "aço passivo", "aço ativo")
FORMAS_SECAO = ("retangular", "T", "L", "circular")
PERFIS_NORMA = ("NBR 6118:2026", "NBR 6118:2014 (só validação)")


def novo_id() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True)
class Problema:
    severidade: str
    caminho: str      # ex.: "edificios[0].pavimentos[2].altura"
    mensagem: str


@dataclass
class Obra:
    nome: str = ""
    cliente: str = ""
    cidade: str = ""
    uf: str = ""
    endereco: str = ""
    autores: list[str] = field(default_factory=list)


@dataclass
class Pavimento:
    nome: str = ""
    cota: float = 0.0          # m, cota estrutural do piso
    altura: float = 3.0        # m, até o pavimento de cima
    tipo: str = "Tipo"
    repeticoes: int = 1        # ocorrências iguais (pavimento tipo)
    id: str = field(default_factory=novo_id)


@dataclass
class Edificio:
    nome: str = "Edifício"
    uso: str = ""
    pavimentos: list[Pavimento] = field(default_factory=list)
    id: str = field(default_factory=novo_id)


@dataclass
class Material:
    nome: str = ""
    tipo: str = "concreto"
    resistencia: float = 0.0          # MPa: fck (concreto) ou fyk/fptk (aço)
    modulo: float | None = None       # MPa; None = calculado pela norma (C.4)
    peso_especifico: float = 25.0     # kN/m³
    origens: dict[str, str] = field(default_factory=dict)  # campo → "NBR 6118:2026 item ..." ou "usuário"
    id: str = field(default_factory=novo_id)


@dataclass
class Secao:
    nome: str = ""
    forma: str = "retangular"
    parametros: dict[str, float] = field(default_factory=dict)   # m (b, h, bf, hf, d...)
    id: str = field(default_factory=novo_id)


@dataclass
class Criterio:
    chave: str = ""
    valor: Any = None
    grandeza: str = "adimensional"
    referencia: str = ""        # só o item da norma, nunca o texto
    escopo: str = "projeto"
    id: str = field(default_factory=novo_id)


@dataclass
class Projeto:
    obra: Obra = field(default_factory=Obra)
    perfil_unidades: str = "TQS"
    norma: str = PERFIS_NORMA[0]
    norte: float = 0.0                       # rad, ângulo do norte em relação ao eixo Y do projeto
    origem_x: float = 0.0                    # m, coordenadas da origem local no referencial da obra
    origem_y: float = 0.0
    cota_referencia: float = 0.0             # m, cota altimétrica do nível 0,00 do projeto
    referencial_altimetrico: str = ""        # ex.: "RN da prefeitura" (texto livre)
    edificios: list[Edificio] = field(default_factory=list)
    materiais: list[Material] = field(default_factory=list)
    secoes: list[Secao] = field(default_factory=list)
    criterios: list[Criterio] = field(default_factory=list)
    revisao: int = 0
    id: str = field(default_factory=novo_id)

    def registrar_alteracao(self) -> int:
        self.revisao += 1
        return self.revisao

    def incompleto(self) -> bool:
        return any(p.severidade == ERRO for p in validar(self))

    def todos_os_ids(self) -> list[str]:
        ids = [self.id]
        for e in self.edificios:
            ids.append(e.id)
            ids.extend(p.id for p in e.pavimentos)
        for lista in (self.materiais, self.secoes, self.criterios):
            ids.extend(x.id for x in lista)
        return ids


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validar(projeto: Projeto) -> list[Problema]:
    """Problemas do projeto. ERRO deixa o projeto incompleto; AVISO só informa."""
    p: list[Problema] = []
    if not projeto.obra.nome.strip():
        p.append(Problema(ERRO, "obra.nome", "Nome da obra não informado."))
    if not projeto.obra.autores:
        p.append(Problema(AVISO, "obra.autores", "Nenhum autor informado."))
    if projeto.norma not in PERFIS_NORMA:
        p.append(Problema(ERRO, "norma", f"Norma desconhecida: {projeto.norma}."))
    for nome in ("norte", "origem_x", "origem_y", "cota_referencia"):
        if not _finito(getattr(projeto, nome)):
            p.append(Problema(ERRO, nome, "Valor numérico inválido."))
    if not projeto.edificios:
        p.append(Problema(ERRO, "edificios", "Nenhum edifício cadastrado."))
    for i, e in enumerate(projeto.edificios):
        base = f"edificios[{i}]"
        if not e.nome.strip():
            p.append(Problema(ERRO, f"{base}.nome", "Edifício sem nome."))
        if not e.pavimentos:
            p.append(Problema(ERRO, f"{base}.pavimentos", f"{e.nome or 'Edifício'} sem pavimentos."))
        nomes: set[str] = set()
        cotas: list[float] = []
        for k, pav in enumerate(e.pavimentos):
            b = f"{base}.pavimentos[{k}]"
            if not pav.nome.strip():
                p.append(Problema(ERRO, f"{b}.nome", "Pavimento sem nome."))
            elif pav.nome in nomes:
                p.append(Problema(ERRO, f"{b}.nome", f"Nome de pavimento repetido: {pav.nome}."))
            nomes.add(pav.nome)
            if not _finito(pav.altura) or pav.altura <= 0:
                p.append(Problema(ERRO, f"{b}.altura", f"{pav.nome}: altura deve ser maior que zero."))
            if not _finito(pav.cota):
                p.append(Problema(ERRO, f"{b}.cota", f"{pav.nome}: cota inválida."))
            elif any(abs(pav.cota - c) < 1e-6 for c in cotas):
                p.append(Problema(ERRO, f"{b}.cota", f"{pav.nome}: cota repetida no mesmo edifício."))
            else:
                cotas.append(pav.cota)
            if pav.tipo not in TIPOS_PAVIMENTO:
                p.append(Problema(ERRO, f"{b}.tipo", f"{pav.nome}: tipo desconhecido ({pav.tipo})."))
            if not isinstance(pav.repeticoes, int) or pav.repeticoes < 1:
                p.append(Problema(ERRO, f"{b}.repeticoes", f"{pav.nome}: repetições deve ser inteiro ≥ 1."))
    for i, m in enumerate(projeto.materiais):
        b = f"materiais[{i}]"
        if not m.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Material sem nome."))
        if m.tipo not in TIPOS_MATERIAL:
            p.append(Problema(ERRO, f"{b}.tipo", f"{m.nome}: tipo desconhecido ({m.tipo})."))
        if not _finito(m.resistencia) or m.resistencia <= 0:
            p.append(Problema(ERRO, f"{b}.resistencia", f"{m.nome}: resistência deve ser maior que zero."))
        if m.modulo is not None and (not _finito(m.modulo) or m.modulo <= 0):
            p.append(Problema(ERRO, f"{b}.modulo", f"{m.nome}: módulo deve ser maior que zero."))
        if not _finito(m.peso_especifico) or m.peso_especifico <= 0:
            p.append(Problema(ERRO, f"{b}.peso_especifico", f"{m.nome}: peso específico deve ser maior que zero."))
    for i, s in enumerate(projeto.secoes):
        b = f"secoes[{i}]"
        if s.forma not in FORMAS_SECAO:
            p.append(Problema(ERRO, f"{b}.forma", f"{s.nome}: forma desconhecida ({s.forma})."))
        for chave, valor in s.parametros.items():
            if not _finito(valor) or valor <= 0:
                p.append(Problema(ERRO, f"{b}.parametros.{chave}", f"{s.nome}: {chave} deve ser maior que zero."))
    ids = projeto.todos_os_ids()
    repetidos = {i for i in ids if ids.count(i) > 1}
    for i in sorted(repetidos):
        p.append(Problema(ERRO, "id", f"ID repetido: {i}."))
    return p
