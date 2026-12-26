"""Títulos dos elementos (pedido do Eng. Rodrigo, 07/11/2026): padrão de prefixo, sufixo e nota por
tipo de elemento, e o próximo título livre. Sem Qt.

O título é prefixo + número (com um mínimo de dígitos) + sufixo (P1, P01, V12A, L3-T). A numeração começa no primeiro
número do padrão (1, 101, 526…; J.26). O "próximo título disponível" é o menor número, a partir dele, que ainda não está em uso no escopo do elemento: pilares e fundações por edifício, vigas e
lajes por planta (como a numeração do TQS). A nota é um texto que acompanha o título na planta de
fôrmas, no detalhamento ou nos dois (o desenho entra no G05A/G11A; aqui fica o dado).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

TIPOS_TITULO = ("Pilar", "Viga", "Laje", "Fundação")
PREFIXOS_PADRAO = {"Pilar": "P", "Viga": "V", "Laje": "L", "Fundação": "F", "VigaAlavanca": "VA", "Tubulao": "T",
                   "CortinaEstacas": "CE", "Sondagem": "SP-"}   # P.6i2: VA; P.6h1: CE; P.17f
LOCAIS_NOTA = ("Planta de fôrmas", "Detalhamento", "Planta de fôrmas e detalhamento")


@dataclass
class PadraoTitulo:
    tipo: str
    prefixo: str
    sufixo: str = ""
    nota: str = ""
    nota_em: str = LOCAIS_NOTA[2]
    digitos: int = 1                  # mínimo de algarismos do número (2 → P01), como no TQS V25
    inicio: int = 1                   # J.26 (pedido de 11/11/2026 22h42): primeiro número (V101, V201, PC526…)

    def titulo(self, numero: int) -> str:
        return f"{self.prefixo}{numero:0{self.digitos}d}{self.sufixo}"

    def numero(self, titulo: str) -> int | None:
        """Número de um título que segue este padrão (None se não segue)."""
        m = re.fullmatch(re.escape(self.prefixo) + r"(\d+)" + re.escape(self.sufixo), titulo.strip())
        return int(m.group(1)) if m else None

    def nota_para(self, local: str) -> str:
        """Nota a escrever junto do título em "Planta de fôrmas" ou "Detalhamento"."""
        return self.nota if self.nota and (self.nota_em == local or self.nota_em == LOCAIS_NOTA[2]) else ""

    def validar(self) -> list[str]:
        erros = []
        if self.tipo not in TIPOS_TITULO:
            erros.append(f"Tipo de elemento '{self.tipo}' desconhecido no padrão de títulos.")
        if not self.prefixo.strip():
            erros.append(f"{self.tipo}: o prefixo do título é obrigatório.")
        elif self.prefixo[-1].isdigit():
            erros.append(f"{self.tipo}: o prefixo não pode terminar em algarismo (o número viria colado).")
        if self.sufixo and self.sufixo[0].isdigit():
            erros.append(f"{self.tipo}: o sufixo não pode começar com algarismo.")
        if any(c.isspace() for c in self.prefixo + self.sufixo):
            erros.append(f"{self.tipo}: prefixo e sufixo sem espaços.")
        if not isinstance(self.digitos, int) or not 1 <= self.digitos <= 4:
            erros.append(f"{self.tipo}: número de dígitos entre 1 e 4.")
        if not isinstance(self.inicio, int) or isinstance(self.inicio, bool) or not 1 <= self.inicio <= 99999:
            erros.append(f"{self.tipo}: o primeiro número vai de 1 a 99999.")
        if self.nota_em not in LOCAIS_NOTA:
            erros.append(f"{self.tipo}: local da nota '{self.nota_em}' desconhecido.")
        return erros


def padroes_iniciais() -> list[PadraoTitulo]:
    return [PadraoTitulo(t, PREFIXOS_PADRAO[t]) for t in TIPOS_TITULO]


def padrao_do_tipo(padroes: list[PadraoTitulo], tipo: str) -> PadraoTitulo:
    return next((p for p in padroes if p.tipo == tipo), PadraoTitulo(tipo, PREFIXOS_PADRAO.get(tipo, tipo[:1])))


def proximo_titulo(padrao: PadraoTitulo, usados: list[str], ignorar: str | None = None) -> str:
    """Menor número livre a partir do primeiro número do padrão (preenche lacunas: com P1, P2 e P4 em uso, devolve P3;
    com início 101 e V101 em uso, V102). `ignorar` é o título do próprio elemento, que não conta como em uso."""
    # compara pelo número, não pelo texto: P1 e P01 são o mesmo título quando o mínimo de dígitos muda
    proprio = padrao.numero(ignorar) if ignorar else None
    ocupados = {n for n in (padrao.numero(t) for t in usados if t) if n is not None} - {proprio}
    n = padrao.inicio
    while n in ocupados:
        n += 1
    return padrao.titulo(n)


# --- nome padrão do edifício (Eng. Rodrigo, 21/11/2026: «Sugerir nome padrão» no Renomear edifício) ------------------
# Modelo do escritório: E2026XXX-RES-FULANO-R0 = E (estrutura) + ano + sequência do projeto (3 dígitos), o uso, o
# cliente ou empreendimento e a revisão. Siglas do uso e palavras ignoradas no cliente: hipótese (D-430).
SIGLAS_USO = {"Residencial": "RES", "Comercial (lojas)": "COM", "Escritórios": "ESC", "Garagem e estacionamento": "GAR",
              "Hoteleiro": "HOT", "Hospitalar": "HOS", "Escolar": "EDU", "Industrial": "IND", "Auditório ou templo": "AUD",
              "Misto (residencial e comercial)": "MIS", "Muro de arrimo / contenções": "CON",
              "Somente protensão de vigas isoladas": "PRO"}
SIGLA_USO_INDEFINIDO = "EDF"
_PALAVRAS_IGNORADAS = {"CONSTRUTORA", "INCORPORADORA", "INCORPORACOES", "EMPREENDIMENTOS", "ENGENHARIA", "LTDA",
                       "SA", "S/A", "ME", "EIRELI", "DE", "DA", "DO", "DAS", "DOS", "E"}
TAMANHO_MAX_CLIENTE = 12


def sigla_do_cliente(texto: str) -> str:
    """Cliente ou empreendimento em maiúsculas, sem acento nem espaço, sem as palavras de razão social
    («Construtora Alfa Ltda» → ALFA); até 12 caracteres."""
    import re
    import unicodedata
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().upper()
    palavras = [p for p in re.split(r"[^A-Z0-9/]+", sem_acento) if p and p not in _PALAVRAS_IGNORADAS]
    return re.sub(r"[^A-Z0-9]", "", "".join(palavras))[:TAMANHO_MAX_CLIENTE]


def sugerir_nome_edificio(uso: str, cliente: str, ano: int, sequencia: int, revisao: int = 0,
                          nomes_usados=()) -> str:
    """E<ano><sequência 3 dígitos>-<uso>-<cliente>-R<revisão>, ex.: E2026012-RES-ALFA-R0. Sem cliente, a parte sai.
    Nome já usado por outro edifício: acrescenta -2, -3…"""
    if not (1 <= int(sequencia) <= 999) or int(revisao) < 0:
        raise ValueError("sequência de 1 a 999 e revisão a partir de 0")
    partes = [f"E{int(ano)}{int(sequencia):03d}", SIGLAS_USO.get(uso, SIGLA_USO_INDEFINIDO)]
    if sigla_do_cliente(cliente):
        partes.append(sigla_do_cliente(cliente))
    partes.append(f"R{int(revisao)}")
    nome, k, usados = "-".join(partes), 2, set(nomes_usados)
    base = nome
    while nome in usados:
        nome, k = f"{base}-{k}", k + 1
    return nome
