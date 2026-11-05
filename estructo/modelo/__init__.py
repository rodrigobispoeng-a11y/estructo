"""Modelo de domínio mínimo do Estructo (C.1). Sem Qt.

Unidades internas do ADR-0001: m, kN, kPa, MPa, rad. IDs persistentes (UUID) que nunca mudam
depois de criados. `Projeto.revisao` sobe a cada alteração registrada. A validação devolve uma
lista de problemas e não impede salvar: um projeto incompleto pode ser salvo, identificado como tal.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from estructo.geometria.secoes import SecaoInvalida, validar_parametros
from estructo.criterios import POR_CHAVE as POR_CHAVE_CRITERIO
from estructo.normas.consequencia_6118 import (
    CLASSE_CONSEQUENCIA_PADRAO, CLASSES_CONSEQUENCIA, RESUMO_CASOS_TIPICOS, VIDA_UTIL_PROJETO_PADRAO_ANOS,
    atp_pode_ser_dispensada,
)
from estructo.normas.vento_6123 import (
    CASO_S1_PLANO, CASO_S1_USUARIO, CASOS_S1, CATEGORIAS as CATEGORIAS_VENTO, CLASSES as CLASSES_VENTO,
    GRUPOS_S3, S1_MINIMO_NORMATIVO, TABELA_1 as TABELA_S2, V0_MAXIMO_ISOPLETAS, V0_MINIMO_ISOPLETAS,
)
from estructo.normas.reducao_6120 import (
    ORIGEM_MODELO_1980, PERCENTUAL_MAXIMO, PERCENTUAL_MINIMO, tabela_modelo_1980,
)

ERRO, AVISO = "erro", "aviso"

TIPOS_PAVIMENTO = ("Fundação", "Térreo", "Tipo", "Cobertura", "Outro")
# Decisão do Eng. Rodrigo (05/11/2026, C.9.3): só o tipo Fundação aceita altura (pé-direito) zero;
# a Fundação fica então na mesma cota do pavimento de cima, por definição.
TIPO_FUNDACAO = "Fundação"
TIPOS_MATERIAL = ("concreto", "aço passivo", "aço ativo")
FORMAS_SECAO = ("retangular", "T", "L", "circular")
AGREGADOS = ("basalto ou diabásio", "granito ou gnaisse", "calcário", "arenito")   # NBR 6118:2014 8.2.8
PERFIS_NORMA = ("NBR 6118:2026", "NBR 6118:2014 (só validação)")
# Perfil em que não existem a ATP (5.3, tabela 5.1) nem a vida útil de 50 anos do 6.2.4 (C.9.5).
PERFIL_NORMA_2014 = PERFIS_NORMA[1]

# Estratégia de análise global do edifício (PLANEJAMENTO 6.1; nomes da documentação do TQS).
# Só dado de entrada (C.9.1): nenhuma análise existe ainda.
MODELO_IV, MODELO_VI = "IV", "VI"
MODELOS_ESTRUTURAIS = (MODELO_IV, MODELO_VI)
DESCRICOES_MODELO = {
    MODELO_IV: ("Lajes de cada pavimento analisadas como grelhas; as reações das lajes são "
                "transferidas ao pórtico espacial formado por vigas e pilares."),
    MODELO_VI: ("Lajes integradas ao modelo global junto com vigas e pilares, contribuindo "
                "também para a resposta às ações horizontais."),
}
# Padrão Modelo IV, o primeiro a ser validado (PLANEJAMENTO R3); decisão do Eng. Rodrigo (DUVIDAS D-05).
# Decisão do Eng. Rodrigo pendente.
MODELO_ESTRUTURAL_PADRAO = MODELO_IV


def novo_id() -> str:
    return str(uuid.uuid4())


def carimbo_data_hora(agora: datetime | str | None = None) -> str:
    """Data-hora local em ISO 8601 (ex.: "2026-11-05T14:30:00"), com precisão de segundos.

    `agora` pode ser datetime, texto ISO 8601 (conferido) ou None (relógio local)."""
    if agora is None:
        agora = datetime.now()
    if isinstance(agora, str):
        datetime.fromisoformat(agora)          # ValueError se não for ISO 8601
        return agora
    if isinstance(agora, datetime):
        return agora.isoformat(timespec="seconds")
    raise TypeError(f"data-hora inválida: {agora!r}")


def _iso_valido(texto: str) -> bool:
    try:
        datetime.fromisoformat(texto)
    except ValueError:
        return False
    return True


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
    """Pavimento do edifício.

    `cota` é a cota ABSOLUTA do nível osso da estrutura (N.O: face superior da estrutura, sem
    revestimento nem contrapiso; decisão do Eng. Rodrigo em 05/11/2026): a coordenada Z global do
    modelo do edifício, em m.
    Será a elevação do pavimento na exportação IFC (ainda não implementada). Não há outra cota a
    somar: o antigo `Projeto.cota_referencia` foi removido (DUVIDAS D-08, item C.9.6, decisão do
    Eng. Rodrigo)."""
    nome: str = ""
    cota: float = 0.0          # m, cota absoluta do nível osso, N.O (Z global do edifício; DUVIDAS D-08)
    altura: float = 3.0        # m, até o pavimento de cima (0 só para o tipo Fundação)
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
class DirecaoVento:
    """Direção de incidência do vento (C.12.1). Dados informados pelo usuário, cada um com origem
    em `origens` (campo → texto, ex.: {"ca": "NBR 6123:1988 figura 4, l1/l2 = 0,5, h/l1 = 3"}).

    `angulo`: rad, sentido para onde o vento sopra, medido do eixo X global do edifício no
    sentido anti-horário (convenção a confirmar contra o TQS, DUVIDAS D-11). `ca`: coeficiente de
    arrasto (adimensional; 0 = não informado). `largura`: m, dimensão da fachada perpendicular ao
    vento; a área efetiva de cada pavimento é largura × faixa de influência (HIPÓTESE, D-11)."""
    nome: str = ""
    angulo: float = 0.0          # rad
    ca: float = 0.0              # adimensional; 0 = não informado
    largura: float = 0.0         # m; 0 = não informada
    origens: dict[str, str] = field(default_factory=dict)   # "ca", "largura" → origem do valor
    id: str = field(default_factory=novo_id)


@dataclass
class Vento:
    """Dados de vento do edifício pela NBR 6123:1988 (C.12.1; edição 2023 a conferir, D-10).

    `v0`: m/s, velocidade básica (isopletas). `caso_s1`: um de `CASOS_S1` (5.2); `s1` só é usado no
    caso talude ou morro, informado pelo usuário com origem. `categoria` (I..V, 5.3.1), `classe`
    (A, B, C, 5.3.2) e `grupo_s3` (1..5, tabela 3); "" ou 0 = não informado.
    `cota_terreno`: m, cota absoluta do terreno (mesmo referencial N.O dos pavimentos); None = a
    cota do pavimento Fundação ou, sem ele, o nível mais baixo (HIPÓTESE CONSERVADORA, D-09).
    `origens`: campo → texto de origem ("v0", "s1", "categoria", "classe", "grupo_s3",
    "cota_terreno")."""
    v0: float = 0.0              # m/s; 0 = não informado
    caso_s1: str = CASO_S1_PLANO
    s1: float = 1.0              # só no caso talude ou morro (valor do usuário)
    categoria: str = ""          # I..V; "" = não informada
    classe: str = ""             # A, B, C; "" = não informada
    grupo_s3: int = 0            # 1..5; 0 = não informado
    cota_terreno: float | None = None   # m, absoluta; None = Fundação ou nível mais baixo (D-09)
    direcoes: list[DirecaoVento] = field(default_factory=list)
    origens: dict[str, str] = field(default_factory=dict)


@dataclass
class LinhaReducao:
    """Linha da tabela de redução das cargas variáveis (C.13.1, NBR 6120; DUVIDAS D-12).

    Vale para `pisos` pisos ou mais, até a linha seguinte. `percentual` em % (0 a 100) da soma
    das cargas variáveis dos pisos considerados. `origem` é obrigatória (item e edição da norma,
    ou decisão do projetista)."""
    pisos: int = 1
    percentual: float = 0.0     # %, 0 a 100
    origem: str = ""


# HIPÓTESE CONSERVADORA (DUVIDAS D-12): sem o uso de cada piso no modelo, ficam fora da redução
# (não reduzem e interrompem a contagem) os tipos cujo uso costuma ser excluído ou é desconhecido:
# Térreo (garagem, salão, área de reunião), Cobertura e Outro. O tipo Fundação nunca é piso.
TIPOS_EXCLUIDOS_REDUCAO_PADRAO = ("Térreo", "Cobertura", "Outro")


@dataclass
class ReducaoSobrecarga:
    """Configuração da redução das cargas variáveis em pilares e fundações (C.13.1, NBR 6120).

    Padrão (HIPÓTESE CONSERVADORA, DUVIDAS D-12): `ativada` False, tabela vazia, redução 0 %.
    A tabela da NBR 6120:1980 2.2.1.8 só entra por ação do usuário (`carregar_modelo_1980`), como
    modelo para conferência. `tipos_excluidos`: tipos de pavimento (TIPOS_PAVIMENTO) fora da
    redução; `pavimentos_excluidos`: ids de pavimentos fora da redução (todas as ocorrências),
    para usos excluídos num tipo que reduz (ex.: um "Tipo" usado como garagem). Contagem dos pisos
    em `estructo.cargas.reducao_sobrecarga`."""
    ativada: bool = False
    tabela: list[LinhaReducao] = field(default_factory=list)
    tipos_excluidos: list[str] = field(default_factory=lambda: list(TIPOS_EXCLUIDOS_REDUCAO_PADRAO))
    pavimentos_excluidos: list[str] = field(default_factory=list)

    def carregar_modelo_1980(self) -> None:
        """Troca a tabela pelo modelo da NBR 6120:1980 2.2.1.8 (origem marcada "conferir na
        NBR 6120:2019, D-12"). Não ativa a redução: ativar é decisão do usuário."""
        self.tabela = [LinhaReducao(l.pisos, l.percentual, l.origem) for l in tabela_modelo_1980()]


def _ordem_vertical(pav: Pavimento) -> tuple[float, int]:
    """Chave de ordenação de baixo para cima. Na mesma cota, o pavimento de altura zero (Fundação)
    vem antes: ele fica, por definição, na cota do pavimento de cima (C.9.3)."""
    return (pav.cota, 0 if pav.altura == 0 else 1)


class CotaInvalida(ValueError):
    """Pedido de `Edificio.definir_cota_absoluta` que não pode ser atendido."""


@dataclass
class Edificio:
    """Edifício: pavimentos de baixo para cima, corpos e juntas.

    As cotas dos pavimentos são absolutas: coordenada Z global do modelo do edifício (m), que será
    a elevação dos pavimentos na exportação IFC (DUVIDAS D-08, decisão do Eng. Rodrigo: o Z global
    é só a cota N.O definida no editor do edifício; o antigo `Projeto.cota_referencia` foi removido
    no item C.9.6).

    `criado_em` e `modificado_em`: data-hora local ISO 8601 (ex.: "2026-11-05T14:30:00");
    "" = desconhecido (arquivos anteriores ao C.9.3).

    C.9.5 (NBR 6118:2023/Em1:2026; não se aplicam ao perfil 2014): `classe_consequencia` (CC1, CC2
    ou CC3, tabela 5.1; padrão CC3, 5.3.3), avaliação técnica de projeto (ATP: `atp_responsavel`,
    5.3.6; dispensa só em CC1/CC2 com acordo registrado em `atp_justificativa_dispensa`, 5.3.5) e
    `vida_util_projeto_anos` (padrão 50, 6.2.4). Só dados de entrada: não mudam nenhum cálculo."""
    nome: str = "Edifício"
    uso: str = ""
    pavimentos: list[Pavimento] = field(default_factory=list)   # de baixo para cima
    corpos: list[Corpo] = field(default_factory=list)
    juntas: list[Junta] = field(default_factory=list)
    modelo_estrutural: str = MODELO_ESTRUTURAL_PADRAO   # "IV" ou "VI" (MODELOS_ESTRUTURAIS); DUVIDAS D-05
    titulo: str = ""            # título do edifício (texto de apresentação, separado do nome)
    descricao: str = ""         # texto livre
    criado_em: str = ""         # ISO 8601 data-hora local; "" = desconhecido
    modificado_em: str = ""     # ISO 8601 data-hora local; "" = desconhecido
    classe_consequencia: str = CLASSE_CONSEQUENCIA_PADRAO   # CLASSES_CONSEQUENCIA; 5.3.3: na dúvida, CC3
    atp_responsavel: str = ""   # avaliador da ATP (5.3.6); "" = não informado
    atp_dispensada: bool = False                # 5.3.5: só CC1/CC2, por acordo formalizado
    atp_justificativa_dispensa: str = ""        # registro do acordo de dispensa
    vida_util_projeto_anos: int = VIDA_UTIL_PROJETO_PADRAO_ANOS   # anos; 6.2.4
    vento: Vento | None = None  # C.12.1, NBR 6123; None = vento não informado (arquivos antigos)
    # C.13.1, NBR 6120 (D-12): padrão desativada; arquivos antigos abrem desativados
    reducao_sobrecarga: ReducaoSobrecarga = field(default_factory=ReducaoSobrecarga)
    id: str = field(default_factory=novo_id)

    def marcar_alteracao(self, agora: datetime | str | None = None) -> str:
        """Atualiza `modificado_em` (ver `marcar_alteracao_edificio`)."""
        return marcar_alteracao_edificio(self, agora)

    def instancias(self) -> list[InstanciaPavimento]:
        """Pavimentos expandidos pelas repetições, de baixo para cima.

        A repetição k (1..n) de um pavimento com cota c e altura h fica na cota c + (k-1)·h.
        Uma Fundação de altura zero gera uma ocorrência na mesma cota do pavimento de cima e vem
        antes dele na lista."""
        resultado = []
        for pav in sorted(self.pavimentos, key=_ordem_vertical):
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
        A cota do pavimento mais baixo fica como está. Uma Fundação de altura zero deixa o
        pavimento seguinte na mesma cota dela."""
        ordenados = sorted(self.pavimentos, key=_ordem_vertical)
        for anterior, atual in zip(ordenados, ordenados[1:]):
            atual.cota = round(anterior.cota + anterior.altura * max(anterior.repeticoes, 1), 9)

    def definir_cota_absoluta(self, pavimento_id: str, cota: float, repeticao: int = 1) -> float:
        """Faz a ocorrência `repeticao` (k, 1..n) do pavimento ficar na cota absoluta `cota` (m).

        Translação vertical do edifício inteiro: todas as cotas se deslocam do mesmo
        delta = cota − (cota_pavimento + (k−1)·altura); alturas e repetições não mudam. A base do
        pavimento passa a ser cota − (k−1)·altura. Devolve o delta (m). Nada muda se houver erro.
        Não atualiza `modificado_em` nem a revisão do projeto (cabe a quem chama)."""
        pav = next((p for p in self.pavimentos if p.id == pavimento_id), None)
        if pav is None:
            raise CotaInvalida(f"pavimento não encontrado neste edifício (id {pavimento_id!r}).")
        if not _finito(cota):
            raise CotaInvalida(f"cota inválida: {cota!r} (informe um número finito, em m).")
        n = pav.repeticoes if isinstance(pav.repeticoes, int) and not isinstance(pav.repeticoes, bool) \
            and pav.repeticoes >= 1 else 1
        if not isinstance(repeticao, int) or isinstance(repeticao, bool) or not 1 <= repeticao <= n:
            raise CotaInvalida(f"{pav.nome}: repetição {repeticao!r} fora de 1..{n}.")
        for p in self.pavimentos:
            if not _finito(p.cota) or not _finito(p.altura):
                raise CotaInvalida(f"{p.nome}: cota ou altura inválida; corrija antes de definir a cota.")
        delta = cota - (pav.cota + (repeticao - 1) * pav.altura)
        for p in self.pavimentos:
            p.cota = round(p.cota + delta, 9)
        return delta


def marcar_alteracao_edificio(edificio: Edificio, agora: datetime | str | None = None) -> str:
    """Grava em `edificio.modificado_em` a data-hora `agora` (ISO 8601 local; None = relógio)."""
    edificio.modificado_em = carimbo_data_hora(agora)
    return edificio.modificado_em


def novo_edificio(nome: str = "Edifício", agora: datetime | str | None = None) -> Edificio:
    """Edifício novo (decisão do Eng. Rodrigo, 05/11/2026, C.9.3): começa sempre com o pavimento
    "Fundação", tipo Fundação, cota 0,00 m e altura (pé-direito) 0,00 m. `criado_em` e
    `modificado_em` recebem `agora` (None = relógio local)."""
    carimbo = carimbo_data_hora(agora)
    return Edificio(nome, pavimentos=[Pavimento("Fundação", 0.0, 0.0, TIPO_FUNDACAO)],
                    criado_em=carimbo, modificado_em=carimbo)


@dataclass
class Material:
    nome: str = ""
    tipo: str = "concreto"
    resistencia: float = 0.0          # MPa: fck (concreto) ou fyk/fptk (aço)
    modulo: float | None = None       # MPa; None = calculado pela norma (C.4)
    peso_especifico: float = 25.0     # kN/m³
    agregado: str = "granito ou gnaisse"   # concreto: define αE (NBR 6118:2014 8.2.8)
    origens: dict[str, str] = field(default_factory=dict)  # campo → "NBR 6118:2026 item ..." ou "usuário"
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
    numero: str = ""                         # número do projeto (texto livre, ex.: "2026-031")
    perfil_unidades: str = "TQS"
    norma: str = PERFIS_NORMA[0]
    norte: float = 0.0                       # rad, ângulo do norte em relação ao eixo Y do projeto
    origem_x: float = 0.0                    # m, coordenadas da origem local no referencial da obra
    origem_y: float = 0.0
    # O campo `cota_referencia` (cota do nível 0,00) foi removido no item C.9.6 (DUVIDAS D-08,
    # decisão do Eng. Rodrigo): o Z global é só a cota absoluta N.O de cada pavimento, definida no
    # editor do edifício. Arquivos provisórios antigos com o campo abrem e o descartam com aviso.
    # Texto livre que descreve o referencial das cotas absolutas N.O dos pavimentos
    # (ex.: "RN da prefeitura"). Só informativo: não entra em nenhum cálculo.
    referencial_altimetrico: str = ""
    edificios: list[Edificio] = field(default_factory=list)
    materiais: list[Material] = field(default_factory=list)
    secoes: list[Secao] = field(default_factory=list)
    criterios: list[Criterio] = field(default_factory=list)
    regioes: list[RegiaoDurabilidade] = field(default_factory=lambda: [RegiaoDurabilidade()])
    incendio: Incendio = field(default_factory=Incendio)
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
            if e.vento is not None and isinstance(e.vento.direcoes, list):
                ids.extend(d.id for d in e.vento.direcoes)
        for lista in (self.materiais, self.secoes, self.criterios, self.regioes):
            ids.extend(x.id for x in lista)
        return ids


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _inteiro(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _validar_consequencia(e: Edificio, base: str, norma: str) -> list[Problema]:
    """C.9.5: classe de consequência, ATP e vida útil (NBR 6118:2023/Em1:2026, 5.3 e 6.2.4).

    Integridade dos dados (classe fora da lista, tipos, vida útil não inteira ou ≤ 0) vale em
    qualquer perfil. As regras normativas (5.3.5, 5.3.6, 6.2.4) não existem na NBR 6118:2014 e
    não são aplicadas no perfil 2014. Perfil desconhecido: aplica as regras (conservador)."""
    p: list[Problema] = []
    nome = e.nome or "Edifício"
    classe_ok = e.classe_consequencia in CLASSES_CONSEQUENCIA
    if not classe_ok:
        p.append(Problema(ERRO, f"{base}.classe_consequencia",
                          f"{nome}: classe de consequência desconhecida ({e.classe_consequencia}); "
                          f"use {', '.join(CLASSES_CONSEQUENCIA)} (tabela 5.1)."))
    tipos_ok = True
    for campo in ("atp_responsavel", "atp_justificativa_dispensa"):
        if not isinstance(getattr(e, campo), str):
            tipos_ok = False
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser texto."))
    if not isinstance(e.atp_dispensada, bool):
        tipos_ok = False
        p.append(Problema(ERRO, f"{base}.atp_dispensada", f"{nome}: dispensa da ATP deve ser sim/não."))
    vida = e.vida_util_projeto_anos
    vida_ok = _inteiro(vida) and vida > 0
    if not vida_ok:
        p.append(Problema(ERRO, f"{base}.vida_util_projeto_anos",
                          f"{nome}: vida útil de projeto deve ser um número inteiro de anos maior que zero."))
    if norma == PERFIL_NORMA_2014:
        return p
    if tipos_ok and e.atp_dispensada:
        if classe_ok and not atp_pode_ser_dispensada(e.classe_consequencia):
            p.append(Problema(ERRO, f"{base}.atp_dispensada",
                              f"{nome}: a avaliação técnica de projeto não pode ser dispensada na classe "
                              f"{e.classe_consequencia}; só em CC1 e CC2 (NBR 6118:2023/Em1:2026, 5.3.5)."))
        if not e.atp_justificativa_dispensa.strip():
            p.append(Problema(ERRO, f"{base}.atp_justificativa_dispensa",
                              f"{nome}: dispensa da ATP sem registro do acordo entre projetista e "
                              "contratante (NBR 6118:2023/Em1:2026, 5.3.5)."))
    elif tipos_ok and not e.atp_responsavel.strip():
        # Pendência de projeto (documentação), não de cálculo: só avisa.
        p.append(Problema(AVISO, f"{base}.atp_responsavel",
                          f"{nome}: responsável pela avaliação técnica de projeto não informado "
                          "(NBR 6118:2023/Em1:2026, 5.3)."))
    if vida_ok and vida != VIDA_UTIL_PROJETO_PADRAO_ANOS:
        p.append(Problema(AVISO, f"{base}.vida_util_projeto_anos",
                          f"{nome}: vida útil de projeto de {vida} anos; os procedimentos da norma "
                          f"consideram {VIDA_UTIL_PROJETO_PADRAO_ANOS} anos (NBR 6118:2023/Em1:2026, 6.2.4)."))
    return p


def cota_terreno_vento(edificio: Edificio) -> tuple[float | None, str]:
    """Cota absoluta (m) do terreno usada para medir z do vento, e a origem do valor.

    `Vento.cota_terreno` informado manda. Sem ele, HIPÓTESE CONSERVADORA (DUVIDAS D-09): a cota do
    pavimento de tipo Fundação (a menor, se houver mais de um) ou, sem Fundação, a menor cota de
    pavimento. Medir z a partir do nível mais baixo dá z maior, logo S2 maior. None se não há
    cota válida."""
    vento = edificio.vento
    if vento is not None and vento.cota_terreno is not None:
        return vento.cota_terreno, (vento.origens.get("cota_terreno") or "usuário")
    validos = [p for p in edificio.pavimentos if _finito(p.cota)]
    fundacoes = [p.cota for p in validos if p.tipo == TIPO_FUNDACAO]
    if fundacoes:
        return min(fundacoes), "cota do pavimento Fundação (hipótese conservadora, DUVIDAS D-09)"
    if validos:
        return min(p.cota for p in validos), "menor cota de pavimento (hipótese conservadora, DUVIDAS D-09)"
    return None, "sem pavimentos com cota válida"


def _validar_vento(e: Edificio, base: str) -> list[Problema]:
    """C.12.1: dados de vento (NBR 6123:1988 4.2, 5.2, 5.3, 5.4; edição 2023 a conferir, D-10).
    Sem vento informado (None) não há problema a apontar: o vento é dado opcional até o G03."""
    v = e.vento
    if v is None:
        return []
    p: list[Problema] = []
    nome = e.nome or "Edifício"
    b = f"{base}.vento"
    if not isinstance(v.origens, dict):
        p.append(Problema(ERRO, f"{b}.origens", f"{nome}: origens do vento devem ser um dicionário."))
        origens: dict = {}
    else:
        origens = v.origens
    if not _finito(v.v0) or v.v0 <= 0:
        p.append(Problema(ERRO, f"{b}.v0", f"{nome}: velocidade básica V0 deve ser maior que zero (m/s)."))
    else:
        if not V0_MINIMO_ISOPLETAS <= v.v0 <= V0_MAXIMO_ISOPLETAS:
            p.append(Problema(AVISO, f"{b}.v0", f"{nome}: V0 = {v.v0:g} m/s fora da faixa das isopletas "
                                                f"({V0_MINIMO_ISOPLETAS:g} a {V0_MAXIMO_ISOPLETAS:g} m/s, "
                                                "NBR 6123:1988 5.1, figura 1); confira."))
        if not str(origens.get("v0", "")).strip():
            p.append(Problema(AVISO, f"{b}.origens", f"{nome}: informe a origem de V0 (local, isopleta)."))
    if v.caso_s1 not in CASOS_S1:
        p.append(Problema(ERRO, f"{b}.caso_s1", f"{nome}: caso de S1 desconhecido ({v.caso_s1}); "
                                                f"use {', '.join(CASOS_S1)} (5.2)."))
    elif v.caso_s1 == CASO_S1_USUARIO:
        if not _finito(v.s1) or v.s1 <= 0:
            p.append(Problema(ERRO, f"{b}.s1", f"{nome}: S1 de talude ou morro deve ser maior que zero (5.2 b)."))
        elif v.s1 < S1_MINIMO_NORMATIVO:
            p.append(Problema(AVISO, f"{b}.s1", f"{nome}: S1 = {v.s1:g} abaixo do menor valor da 5.2 "
                                                f"({S1_MINIMO_NORMATIVO:g}); confira."))
        if not str(origens.get("s1", "")).strip():
            p.append(Problema(ERRO, f"{b}.origens", f"{nome}: S1 informado pelo usuário exige a origem "
                                                    "(cálculo da 5.2 b, estudo topográfico)."))
    if v.categoria not in CATEGORIAS_VENTO:
        p.append(Problema(ERRO, f"{b}.categoria", f"{nome}: categoria de rugosidade não informada ou "
                                                  f"inválida ({v.categoria!r}); use {', '.join(CATEGORIAS_VENTO)} (5.3.1)."))
    if v.classe not in CLASSES_VENTO:
        p.append(Problema(ERRO, f"{b}.classe", f"{nome}: classe não informada ou inválida ({v.classe!r}); "
                                               f"use {', '.join(CLASSES_VENTO)} (5.3.2)."))
    if isinstance(v.grupo_s3, bool) or v.grupo_s3 not in GRUPOS_S3:
        p.append(Problema(ERRO, f"{b}.grupo_s3", f"{nome}: grupo de S3 não informado ou inválido "
                                                 f"({v.grupo_s3!r}); use 1 a 5 (tabela 3)."))
    if v.cota_terreno is not None and not _finito(v.cota_terreno):
        p.append(Problema(ERRO, f"{b}.cota_terreno", f"{nome}: cota do terreno inválida."))
    elif v.categoria in CATEGORIAS_VENTO and v.classe in CLASSES_VENTO:
        terreno, _ = cota_terreno_vento(e)
        cotas = [i.cota for i in e.instancias() if _finito(i.cota)]
        zg = TABELA_S2[(v.categoria, v.classe)].zg
        if terreno is not None and cotas and max(cotas) - terreno > zg:
            p.append(Problema(ERRO, b, f"{nome}: pavimento a {max(cotas) - terreno:.2f} m do terreno, acima da "
                                       f"altura gradiente da categoria {v.categoria} ({zg:g} m, 5.3.3)."))
    if not isinstance(v.direcoes, list) or not v.direcoes:
        p.append(Problema(AVISO, f"{b}.direcoes", f"{nome}: nenhuma direção de incidência do vento; "
                                                  "forças de arrasto não calculadas."))
        return p
    nomes_dir = [d.nome for d in v.direcoes]
    for k, d in enumerate(v.direcoes):
        bd = f"{b}.direcoes[{k}]"
        rotulo = d.nome or f"direção {k + 1}"
        orig = d.origens if isinstance(d.origens, dict) else {}
        if not d.nome.strip():
            p.append(Problema(ERRO, f"{bd}.nome", f"{nome}: direção de vento sem nome."))
        elif nomes_dir.count(d.nome) > 1:
            p.append(Problema(ERRO, f"{bd}.nome", f"{nome}: nome de direção repetido ({d.nome})."))
        if not _finito(d.angulo):
            p.append(Problema(ERRO, f"{bd}.angulo", f"{rotulo}: ângulo inválido."))
        if not _finito(d.ca) or d.ca <= 0:
            p.append(Problema(ERRO, f"{bd}.ca", f"{rotulo}: coeficiente de arrasto Ca deve ser maior que zero."))
        elif not str(orig.get("ca", "")).strip():
            p.append(Problema(ERRO, f"{bd}.origens", f"{rotulo}: informe a origem de Ca "
                                                     "(ex.: NBR 6123 figura 4, relações l1/l2 e h/l1)."))
        if not _finito(d.largura) or d.largura <= 0:
            p.append(Problema(ERRO, f"{bd}.largura", f"{rotulo}: largura da fachada perpendicular ao vento "
                                                     "deve ser maior que zero (m)."))
    return p


def _validar_reducao(e: Edificio, base: str) -> list[Problema]:
    """C.13.1: redução das cargas variáveis (NBR 6120; edição 2019 a conferir, DUVIDAS D-12).

    ERRO: pisos não inteiro ou < 1, pisos repetidos, percentual fora de 0 a 100 %, linha sem
    origem, linha do modelo da 1980 com valor alterado e origem do modelo mantida, tipo ou
    pavimento excluído inexistente. AVISO: percentual que decresce com o número de pisos, redução
    ativada sem tabela, ou ativada com valores do modelo da 1980 não conferidos na 2019."""
    r = e.reducao_sobrecarga
    nome = e.nome or "Edifício"
    b = f"{base}.reducao_sobrecarga"
    if not isinstance(r, ReducaoSobrecarga):
        return [Problema(ERRO, b, f"{nome}: configuração da redução de sobrecarga inválida.")]
    p: list[Problema] = []
    if not isinstance(r.ativada, bool):
        p.append(Problema(ERRO, f"{b}.ativada", f"{nome}: redução de sobrecarga ativada deve ser sim/não."))
    if not isinstance(r.tabela, list):
        p.append(Problema(ERRO, f"{b}.tabela", f"{nome}: tabela de redução deve ser uma lista."))
        linhas: list = []
    else:
        linhas = r.tabela
    modelo = {(l.pisos, float(l.percentual)) for l in tabela_modelo_1980()}
    validas: list[tuple[int, float]] = []
    vistos: set[int] = set()
    usa_modelo = False
    for k, linha in enumerate(linhas):
        bl = f"{b}.tabela[{k}]"
        if not isinstance(linha, LinhaReducao):
            p.append(Problema(ERRO, bl, f"{nome}: linha {k + 1} da tabela de redução inválida."))
            continue
        pisos_ok = _inteiro(linha.pisos) and linha.pisos >= 1
        if not pisos_ok:
            p.append(Problema(ERRO, f"{bl}.pisos", f"{nome}: linha {k + 1}: número de pisos deve ser "
                                                   f"inteiro ≥ 1 ({linha.pisos!r})."))
        elif linha.pisos in vistos:
            p.append(Problema(ERRO, f"{bl}.pisos", f"{nome}: linha {k + 1}: já existe linha para "
                                                   f"{linha.pisos} pisos."))
            pisos_ok = False
        perc_ok = _finito(linha.percentual) and PERCENTUAL_MINIMO <= linha.percentual <= PERCENTUAL_MAXIMO
        if not perc_ok:
            p.append(Problema(ERRO, f"{bl}.percentual", f"{nome}: linha {k + 1}: percentual de redução "
                                                        f"deve estar entre 0 e 100 % ({linha.percentual!r})."))
        origem = linha.origem.strip() if isinstance(linha.origem, str) else ""
        if not origem:
            p.append(Problema(ERRO, f"{bl}.origem", f"{nome}: linha {k + 1}: informe a origem do valor "
                                                    "(item e edição da NBR 6120 ou decisão do projetista)."))
        elif origem == ORIGEM_MODELO_1980:
            if pisos_ok and perc_ok and (linha.pisos, float(linha.percentual)) not in modelo:
                p.append(Problema(ERRO, f"{bl}.origem", f"{nome}: linha {k + 1} alterada mantém a origem do "
                                                        "modelo da NBR 6120:1980; informe a origem do novo valor."))
            usa_modelo = True
        if pisos_ok:
            vistos.add(linha.pisos)
            if perc_ok:
                validas.append((linha.pisos, float(linha.percentual)))
    ordenadas = sorted(validas)
    for (n0, r0), (n1, r1) in zip(ordenadas, ordenadas[1:]):
        if r1 < r0:
            p.append(Problema(AVISO, f"{b}.tabela", f"{nome}: a redução decresce de {r0:g} % ({n0} pisos) "
                                                    f"para {r1:g} % ({n1} pisos); confira a tabela."))
    if r.ativada is True and not linhas:
        p.append(Problema(AVISO, f"{b}.tabela", f"{nome}: redução ativada sem tabela; nenhuma redução é aplicada."))
    if r.ativada is True and usa_modelo:
        p.append(Problema(AVISO, f"{b}.tabela", f"{nome}: redução ativada com valores da NBR 6120:1980 2.2.1.8 "
                                                "não conferidos na NBR 6120:2019 (DUVIDAS D-12)."))
    if not isinstance(r.tipos_excluidos, list):
        p.append(Problema(ERRO, f"{b}.tipos_excluidos", f"{nome}: tipos excluídos devem ser uma lista."))
    else:
        for k, tipo in enumerate(r.tipos_excluidos):
            if tipo not in TIPOS_PAVIMENTO:
                p.append(Problema(ERRO, f"{b}.tipos_excluidos[{k}]",
                                  f"{nome}: tipo de pavimento excluído desconhecido ({tipo!r})."))
    if not isinstance(r.pavimentos_excluidos, list):
        p.append(Problema(ERRO, f"{b}.pavimentos_excluidos", f"{nome}: pavimentos excluídos devem ser uma lista."))
    else:
        ids = {pav.id for pav in e.pavimentos}
        for k, pid in enumerate(r.pavimentos_excluidos):
            if pid not in ids:
                p.append(Problema(ERRO, f"{b}.pavimentos_excluidos[{k}]",
                                  f"{nome}: pavimento excluído da redução não encontrado (id {pid!r})."))
    return p


def validar(projeto: Projeto) -> list[Problema]:
    """Problemas do projeto. ERRO deixa o projeto incompleto; AVISO só informa."""
    p: list[Problema] = []
    if not projeto.obra.nome.strip():
        p.append(Problema(ERRO, "obra.nome", "Nome da obra não informado."))
    if not projeto.obra.autores:
        p.append(Problema(AVISO, "obra.autores", "Nenhum autor informado."))
    if not isinstance(projeto.numero, str):
        p.append(Problema(ERRO, "numero", "Número do projeto deve ser texto."))
    if projeto.norma not in PERFIS_NORMA:
        p.append(Problema(ERRO, "norma", f"Norma desconhecida: {projeto.norma}."))
    for nome in ("norte", "origem_x", "origem_y"):
        if not _finito(getattr(projeto, nome)):
            p.append(Problema(ERRO, nome, "Valor numérico inválido."))
    if not projeto.edificios:
        p.append(Problema(ERRO, "edificios", "Nenhum edifício cadastrado."))
    for i, e in enumerate(projeto.edificios):
        base = f"edificios[{i}]"
        if not e.nome.strip():
            p.append(Problema(ERRO, f"{base}.nome", "Edifício sem nome."))
        if e.modelo_estrutural not in MODELOS_ESTRUTURAIS:
            p.append(Problema(ERRO, f"{base}.modelo_estrutural",
                              f"{e.nome or 'Edifício'}: modelo estrutural desconhecido ({e.modelo_estrutural}); "
                              f"use {' ou '.join(MODELOS_ESTRUTURAIS)}."))
        for nome_campo in ("titulo", "descricao"):
            if not isinstance(getattr(e, nome_campo), str):
                p.append(Problema(ERRO, f"{base}.{nome_campo}", f"{e.nome or 'Edifício'}: {nome_campo} deve ser texto."))
        datas_ok = {}
        for nome_campo in ("criado_em", "modificado_em"):
            valor = getattr(e, nome_campo)
            if not isinstance(valor, str):
                p.append(Problema(ERRO, f"{base}.{nome_campo}", f"{e.nome or 'Edifício'}: data deve ser texto ISO 8601."))
            elif valor and not _iso_valido(valor):
                # Data é registro de gerenciamento, não dado de engenharia: só avisa.
                p.append(Problema(AVISO, f"{base}.{nome_campo}",
                                  f"{e.nome or 'Edifício'}: data fora do formato ISO 8601 ({valor})."))
            elif valor:
                datas_ok[nome_campo] = datetime.fromisoformat(valor)
        if len(datas_ok) == 2:
            try:
                invertidas = datas_ok["modificado_em"] < datas_ok["criado_em"]
            except TypeError:          # uma com fuso e outra sem: não compara
                invertidas = False
            if invertidas:
                p.append(Problema(AVISO, f"{base}.modificado_em",
                                  f"{e.nome or 'Edifício'}: data de alteração anterior à de criação."))
        p.extend(_validar_consequencia(e, base, projeto.norma))
        p.extend(_validar_vento(e, base))
        p.extend(_validar_reducao(e, base))
        if not e.pavimentos:
            p.append(Problema(ERRO, f"{base}.pavimentos", f"{e.nome or 'Edifício'} sem pavimentos."))
        nomes: set[str] = set()
        cotas: list[tuple[float, bool]] = []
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
            altura_zero = _finito(pav.altura) and pav.altura == 0
            if not _finito(pav.altura) or pav.altura < 0:
                p.append(Problema(ERRO, f"{b}.altura", f"{pav.nome}: altura deve ser maior que zero."))
            elif altura_zero and pav.tipo != TIPO_FUNDACAO:
                p.append(Problema(ERRO, f"{b}.altura", f"{pav.nome}: altura deve ser maior que zero "
                                                       f"(altura zero só no tipo {TIPO_FUNDACAO})."))
            elif altura_zero and pav.repeticoes != 1:
                p.append(Problema(ERRO, f"{b}.repeticoes", f"{pav.nome}: altura zero exige uma só repetição."))
            if not _finito(pav.cota):
                p.append(Problema(ERRO, f"{b}.cota", f"{pav.nome}: cota inválida."))
            elif any(abs(pav.cota - c) < 1e-6 and z == altura_zero for c, z in cotas):
                # A Fundação de altura zero divide a cota com o pavimento de cima (C.9.3); dois
                # pavimentos de altura não nula (ou duas Fundações de altura zero) não.
                p.append(Problema(ERRO, f"{b}.cota", f"{pav.nome}: cota repetida no mesmo edifício."))
            else:
                cotas.append((pav.cota, altura_zero))
            if pav.tipo not in TIPOS_PAVIMENTO:
                p.append(Problema(ERRO, f"{b}.tipo", f"{pav.nome}: tipo desconhecido ({pav.tipo})."))
            if not isinstance(pav.repeticoes, int) or isinstance(pav.repeticoes, bool) or pav.repeticoes < 1:
                p.append(Problema(ERRO, f"{b}.repeticoes", f"{pav.nome}: repetições deve ser inteiro ≥ 1."))
        ordenados = sorted((x for x in e.pavimentos if _finito(x.cota) and _finito(x.altura)
                            and isinstance(x.repeticoes, int)), key=_ordem_vertical)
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
    trrf = projeto.incendio.trrf
    if not isinstance(trrf, int) or isinstance(trrf, bool) or trrf < 0:   # bool é int em Python
        p.append(Problema(ERRO, "incendio.trrf", "TRRF deve ser um número inteiro de minutos."))
    elif trrf == 0:
        p.append(Problema(AVISO, "incendio.trrf", "TRRF não informado (NBR 14432)."))
    elif not projeto.incendio.origem_trrf.strip():
        p.append(Problema(AVISO, "incendio.origem_trrf", "Informe de onde vem o TRRF (NBR 14432, grupo, altura)."))
    ids = projeto.todos_os_ids()
    repetidos = {i for i in ids if ids.count(i) > 1}
    for i in sorted(repetidos):
        p.append(Problema(ERRO, "id", f"ID repetido: {i}."))
    return p
