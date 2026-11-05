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

from estructo.geometria.secoes import SecaoInvalida, validar_parametros
from estructo.criterios import POR_CHAVE as POR_CHAVE_CRITERIO
from estructo.funcionalidades import OBRIGATORIAS as FUNCIONALIDADES_OBRIGATORIAS
from estructo.funcionalidades import PADRAO_PROJETO_NOVO as PADRAO_FUNCIONALIDADES
from estructo.funcionalidades import POR_CHAVE as POR_CHAVE_FUNCIONALIDADE

ERRO, AVISO = "erro", "aviso"

TIPOS_PAVIMENTO = ("Fundação", "Térreo", "Tipo", "Cobertura", "Outro")
TIPOS_MATERIAL = ("concreto", "aço passivo", "aço ativo")
FORMAS_SECAO = ("retangular", "T", "L", "circular")
AGREGADOS = ("basalto ou diabásio", "granito ou gnaisse", "calcário", "arenito")   # NBR 6118:2014 8.2.8
# Perfil padrão: NBR 6118:2023 com a emenda de 2026 (decisão do Eng. Rodrigo, DUVIDAS D-10).
PERFIS_NORMA = ("NBR 6118:2023 + Emenda 2026", "NBR 6118:2014 (só validação)")
# Nomes antigos gravados em projetos provisórios → nome atual (D.0).
NOMES_ANTIGOS_NORMA = {"NBR 6118:2026": PERFIS_NORMA[0]}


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
class Corpo:
    """Parte do edifício separada por junta (ENT-02). Corpos não se unem por coincidência de nível."""
    nome: str = ""
    id: str = field(default_factory=novo_id)


@dataclass
class Junta:
    nome: str = ""
    corpo_a: str = ""          # id do corpo
    corpo_b: str = ""
    abertura: float = 0.02     # m
    id: str = field(default_factory=novo_id)


@dataclass(frozen=True)
class InstanciaPavimento:
    """Ocorrência real de um pavimento no edifício (um pavimento "Tipo" com 8 repetições gera 8)."""
    pavimento_id: str
    nome: str
    indice: int        # 1..repeticoes
    cota: float        # m
    altura: float      # m


@dataclass
class Edificio:
    nome: str = "Edifício"
    uso: str = ""
    pavimentos: list[Pavimento] = field(default_factory=list)   # de baixo para cima
    corpos: list[Corpo] = field(default_factory=list)
    juntas: list[Junta] = field(default_factory=list)
    id: str = field(default_factory=novo_id)

    def instancias(self) -> list[InstanciaPavimento]:
        """Pavimentos expandidos pelas repetições, de baixo para cima.

        A repetição k (1..n) de um pavimento com cota c e altura h fica na cota c + (k-1)·h."""
        resultado = []
        for pav in sorted(self.pavimentos, key=lambda p: p.cota):
            n = pav.repeticoes if isinstance(pav.repeticoes, int) and pav.repeticoes >= 1 else 1
            for k in range(1, n + 1):
                nome = pav.nome if n == 1 else f"{pav.nome} {k}"
                resultado.append(InstanciaPavimento(pav.id, nome, k, pav.cota + (k - 1) * pav.altura, pav.altura))
        return resultado

    def instancias_de(self, pavimento_id: str) -> list[InstanciaPavimento]:
        """Quais ocorrências mudam quando o pavimento (o tipo) muda (ENT-03)."""
        return [i for i in self.instancias() if i.pavimento_id == pavimento_id]

    def encadear_cotas(self) -> None:
        """Recalcula as cotas de baixo para cima: cota seguinte = cota + altura × repetições.
        A cota do pavimento mais baixo fica como está."""
        ordenados = sorted(self.pavimentos, key=lambda p: p.cota)
        for anterior, atual in zip(ordenados, ordenados[1:]):
            atual.cota = round(anterior.cota + anterior.altura * max(anterior.repeticoes, 1), 9)


@dataclass
class Material:
    nome: str = ""
    tipo: str = "concreto"
    resistencia: float = 0.0          # MPa: fck (concreto) ou fyk/fptk (aço)
    modulo: float | None = None       # MPa; None = calculado pela norma (C.4)
    peso_especifico: float = 25.0     # kN/m³
    agregado: str = "granito ou gnaisse"   # concreto: define αE (NBR 6118:2014 8.2.8)
    origens: dict[str, str] = field(default_factory=dict)  # campo → "NBR 6118:2014 item ..." ou "usuário"
    id: str = field(default_factory=novo_id)


@dataclass
class Secao:
    nome: str = ""
    forma: str = "retangular"
    parametros: dict[str, float] = field(default_factory=dict)   # m (b, h, bf, hf, d...)
    overrides: dict[str, float] = field(default_factory=dict)    # propriedade → valor do usuário (m², m⁴)
    id: str = field(default_factory=novo_id)


@dataclass
class Criterio:
    """Sobrescrita de um critério do catálogo (`estructo.criterios`, PLANEJAMENTO 7.2).

    `alvo` é o id do edifício, do pavimento ou do elemento; vazio no escopo escritório."""
    chave: str = ""
    valor: float = 0.0
    escopo: str = "escritório"
    alvo: str = ""
    autor: str = ""
    data: str = ""               # dd/mm/aaaa da alteração
    id: str = field(default_factory=novo_id)


@dataclass
class RegiaoDurabilidade:
    """Região com a mesma classe de agressividade (ENT-09). Cobrimento vem da norma; o usuário
    pode substituir por elemento, com justificativa obrigatória."""
    nome: str = "Superestrutura"
    caa: str = "II"
    controle_rigoroso: bool = False
    cobrimentos_usuario: dict[str, float] = field(default_factory=dict)   # elemento → mm
    justificativa: str = ""
    id: str = field(default_factory=novo_id)


@dataclass
class Incendio:
    """Situação de incêndio (ENT-10). A verificação ainda não existe e isso fica declarado."""
    trrf: int = 0                  # min; 0 = não informado
    origem_trrf: str = ""          # ex.: "NBR 14432, tabela A.1, grupo A-2, altura 23 m"
    metodo: str = "Tabular (NBR 15200) — verificação ainda não implementada"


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
    regioes: list[RegiaoDurabilidade] = field(default_factory=lambda: [RegiaoDurabilidade()])
    incendio: Incendio = field(default_factory=Incendio)
    # D.2B.6: opcionais ligadas (concreto armado é implícito); estructo.funcionalidades
    funcionalidades: list[str] = field(default_factory=lambda: list(PADRAO_FUNCIONALIDADES))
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
        for lista in (self.materiais, self.secoes, self.criterios, self.regioes):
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
        elif [x.nome for x in projeto.edificios].count(e.nome) > 1:
            p.append(Problema(ERRO, f"{base}.nome", f"Nome de edifício repetido: {e.nome}."))
        if not e.pavimentos:
            p.append(Problema(ERRO, f"{base}.pavimentos", f"{e.nome or 'Edifício'} sem pavimentos."))
        nomes: set[str] = set()
        cotas: list[float] = []
        ids_corpos = {c.id for c in e.corpos}
        nomes_corpos = [c.nome for c in e.corpos]
        for k, corpo in enumerate(e.corpos):
            if not corpo.nome.strip():
                p.append(Problema(ERRO, f"{base}.corpos[{k}].nome", "Corpo sem nome."))
            elif nomes_corpos.count(corpo.nome) > 1:
                p.append(Problema(ERRO, f"{base}.corpos[{k}].nome", f"Nome de corpo repetido: {corpo.nome}."))
        for k, junta in enumerate(e.juntas):
            b = f"{base}.juntas[{k}]"
            if junta.corpo_a not in ids_corpos or junta.corpo_b not in ids_corpos:
                p.append(Problema(ERRO, b, f"Junta {junta.nome or k + 1}: corpos não encontrados."))
            elif junta.corpo_a == junta.corpo_b:
                p.append(Problema(ERRO, b, f"Junta {junta.nome or k + 1}: liga o corpo a ele mesmo."))
            if not _finito(junta.abertura) or junta.abertura <= 0:
                p.append(Problema(ERRO, f"{b}.abertura", f"Junta {junta.nome or k + 1}: abertura deve ser maior que zero."))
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
            if not isinstance(pav.repeticoes, int) or isinstance(pav.repeticoes, bool) or pav.repeticoes < 1:
                p.append(Problema(ERRO, f"{b}.repeticoes", f"{pav.nome}: repetições deve ser inteiro ≥ 1."))
        ordenados = sorted((x for x in e.pavimentos if _finito(x.cota) and _finito(x.altura)
                            and isinstance(x.repeticoes, int)), key=lambda x: x.cota)
        for baixo, cima in zip(ordenados, ordenados[1:]):
            topo = baixo.cota + baixo.altura * max(baixo.repeticoes, 1)
            if topo > cima.cota + 1e-6:
                p.append(Problema(ERRO, base, f"{baixo.nome} invade {cima.nome}: termina na cota "
                                              f"{topo:.3f} m, acima de {cima.cota:.3f} m."))
            elif topo < cima.cota - 1e-6:
                p.append(Problema(AVISO, base, f"Vão entre {baixo.nome} (termina em {topo:.3f} m) e "
                                               f"{cima.nome} ({cima.cota:.3f} m)."))
    for i, m in enumerate(projeto.materiais):
        b = f"materiais[{i}]"
        if not m.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Material sem nome."))
        if m.tipo not in TIPOS_MATERIAL:
            p.append(Problema(ERRO, f"{b}.tipo", f"{m.nome}: tipo desconhecido ({m.tipo})."))
        if not _finito(m.resistencia) or m.resistencia <= 0:
            p.append(Problema(ERRO, f"{b}.resistencia", f"{m.nome}: resistência deve ser maior que zero."))
        elif m.tipo == "concreto" and not 20.0 <= m.resistencia <= 90.0:
            # NBR 6118:2014 8.2.1: classes C20 a C90
            p.append(Problema(ERRO, f"{b}.resistencia", f"{m.nome}: fck fora das classes C20 a C90 (NBR 6118 8.2.1)."))
        elif m.tipo == "concreto" and 50.0 < m.resistencia < 55.0:
            # 8.2.5 e 8.2.8 não definem a expressão entre C50 e C55: rejeitado (DUVIDAS D-03)
            p.append(Problema(ERRO, f"{b}.resistencia",
                              f"{m.nome}: fck entre 50 e 55 MPa não tem expressão definida na NBR 6118 "
                              "(8.2.5, 8.2.8); use C50 ou C55 (DUVIDAS D-03)."))
        if m.tipo == "concreto" and m.agregado not in AGREGADOS:
            p.append(Problema(ERRO, f"{b}.agregado", f"{m.nome}: agregado desconhecido ({m.agregado})."))
        if m.nome and [x.nome for x in projeto.materiais].count(m.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de material repetido: {m.nome}."))
        if m.modulo is not None and (not _finito(m.modulo) or m.modulo <= 0):
            p.append(Problema(ERRO, f"{b}.modulo", f"{m.nome}: módulo deve ser maior que zero."))
        if not _finito(m.peso_especifico) or m.peso_especifico <= 0:
            p.append(Problema(ERRO, f"{b}.peso_especifico", f"{m.nome}: peso específico deve ser maior que zero."))
    for i, s in enumerate(projeto.secoes):
        b = f"secoes[{i}]"
        if not s.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Seção sem nome."))
        elif [x.nome for x in projeto.secoes].count(s.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de seção repetido: {s.nome}."))
        try:
            validar_parametros(s.forma, s.parametros)
        except SecaoInvalida as erro:
            sufixo = f".{erro.parametro}" if erro.parametro else ""
            p.append(Problema(ERRO, f"{b}.parametros{sufixo}", f"{s.nome}: {erro}."))
        for chave, valor in s.overrides.items():
            if not _finito(valor) or valor <= 0:
                p.append(Problema(ERRO, f"{b}.overrides.{chave}", f"{s.nome}: valor substituto de {chave} deve ser maior que zero."))
    from estructo.normas.durabilidade_6118 import CLASSES_AGRESSIVIDADE, ELEMENTOS, classe_minima
    ids_edificios = {e.id for e in projeto.edificios}
    ids_pavimentos = {p_.id for e in projeto.edificios for p_ in e.pavimentos}
    vistos_crit = set()
    for i, c in enumerate(projeto.criterios):
        b = f"criterios[{i}]"
        d = POR_CHAVE_CRITERIO.get(c.chave)
        if d is None:
            p.append(Problema(ERRO, f"{b}.chave", f"Critério desconhecido: {c.chave}."))
            continue
        if c.escopo not in d.escopos:
            p.append(Problema(ERRO, f"{b}.escopo", f"{d.rotulo}: escopo {c.escopo} não permitido "
                                                  f"(permitidos: {', '.join(d.escopos)})."))
        if not d.valido(c.valor):
            p.append(Problema(ERRO, f"{b}.valor", f"{d.rotulo}: valor fora da faixa {d.minimo:g} a {d.maximo:g}."))
        if c.escopo == "edifício" and c.alvo not in ids_edificios:
            p.append(Problema(ERRO, f"{b}.alvo", f"{d.rotulo}: edifício não encontrado."))
        elif c.escopo == "pavimento" and c.alvo not in ids_pavimentos:
            p.append(Problema(ERRO, f"{b}.alvo", f"{d.rotulo}: pavimento não encontrado."))
        elif c.escopo == "elemento" and not c.alvo.strip():
            p.append(Problema(ERRO, f"{b}.alvo", f"{d.rotulo}: informe o elemento."))
        chave_unica = (c.chave, c.escopo, c.alvo if c.escopo != "escritório" else "")
        if chave_unica in vistos_crit:
            p.append(Problema(ERRO, f"{b}.chave", f"{d.rotulo}: sobrescrita repetida no mesmo escopo e alvo."))
        vistos_crit.add(chave_unica)
    if not isinstance(projeto.funcionalidades, list):
        p.append(Problema(ERRO, "funcionalidades", "Funcionalidades devem ser uma lista."))
    else:
        for i, f in enumerate(projeto.funcionalidades):
            if not isinstance(f, str) or f not in POR_CHAVE_FUNCIONALIDADE:
                p.append(Problema(ERRO, f"funcionalidades[{i}]", f"Funcionalidade desconhecida: {f}."))
            elif f in FUNCIONALIDADES_OBRIGATORIAS:
                p.append(Problema(ERRO, f"funcionalidades[{i}]", f"{f} é sempre ligada; não vai na lista."))
        if len(set(map(str, projeto.funcionalidades))) != len(projeto.funcionalidades):
            p.append(Problema(ERRO, "funcionalidades", "Funcionalidade repetida."))
    if not projeto.regioes:
        p.append(Problema(ERRO, "regioes", "Nenhuma região de agressividade ambiental cadastrada."))
    nomes_regioes = [r.nome for r in projeto.regioes]
    for i, r in enumerate(projeto.regioes):
        b = f"regioes[{i}]"
        if not r.nome.strip():
            p.append(Problema(ERRO, f"{b}.nome", "Região sem nome."))
        elif nomes_regioes.count(r.nome) > 1:
            p.append(Problema(ERRO, f"{b}.nome", f"Nome de região repetido: {r.nome}."))
        if r.caa not in CLASSES_AGRESSIVIDADE:
            p.append(Problema(ERRO, f"{b}.caa", f"{r.nome}: classe de agressividade desconhecida ({r.caa})."))
        for elemento, valor in r.cobrimentos_usuario.items():
            if elemento not in ELEMENTOS:
                p.append(Problema(ERRO, f"{b}.cobrimentos_usuario", f"{r.nome}: elemento desconhecido ({elemento})."))
            elif not _finito(valor) or valor <= 0:
                p.append(Problema(ERRO, f"{b}.cobrimentos_usuario", f"{r.nome}: cobrimento de {elemento} deve ser maior que zero."))
        if r.cobrimentos_usuario and not r.justificativa.strip():
            p.append(Problema(ERRO, f"{b}.justificativa", f"{r.nome}: cobrimento alterado sem justificativa."))
    caas = [r.caa for r in projeto.regioes if r.caa in CLASSES_AGRESSIVIDADE]
    if caas:
        pior = max(caas, key=CLASSES_AGRESSIVIDADE.index)
        minimo = classe_minima(pior)
        for i, m in enumerate(projeto.materiais):
            if m.tipo == "concreto" and _finito(m.resistencia) and m.resistencia < minimo:
                p.append(Problema(AVISO, f"materiais[{i}].resistencia",
                                  f"{m.nome}: abaixo de C{minimo:g}, mínimo da CAA {pior} "
                                  f"(NBR 6118:2014 tabela 7.1); confira onde este concreto é usado."))
    incendio_ligado = isinstance(projeto.funcionalidades, list) and "incendio" in projeto.funcionalidades
    if projeto.incendio.trrf == 0:
        if incendio_ligado:   # funcionalidade desligada: não cobra o TRRF (D.2B.6)
            p.append(Problema(AVISO, "incendio.trrf", "TRRF não informado (NBR 14432)."))
    elif (not isinstance(projeto.incendio.trrf, int) or isinstance(projeto.incendio.trrf, bool)
          or projeto.incendio.trrf < 0):
        p.append(Problema(ERRO, "incendio.trrf", "TRRF deve ser um número inteiro de minutos."))
    elif incendio_ligado and not projeto.incendio.origem_trrf.strip():
        p.append(Problema(AVISO, "incendio.origem_trrf", "Informe de onde vem o TRRF (NBR 14432, grupo, altura)."))
    ids = projeto.todos_os_ids()
    repetidos = {i for i in ids if ids.count(i) > 1}
    for i in sorted(repetidos):
        p.append(Problema(ERRO, "id", f"ID repetido: {i}."))
    return p
