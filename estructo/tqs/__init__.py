"""Extratores das listagens textuais do TQS (ROADMAP E.9, PROTOCOLO-TQS seção 2, TOLERANCIAS seção 1). Sem Qt.

Regras:
- Só formatos textuais documentados (CLAUDE.md): nada de decifrar arquivo proprietário.
- O cabeçalho da listagem (cliente, endereço, caminho do edifício) não é guardado: o inicial é cortado e linhas de
  cabeçalho de página repetido não viram título nem dado.
- Cada número lido guarda as casas decimais impressas: a meia unidade da última casa é a parcela de
  arredondamento do atol (TOLERANCIAS 1).
- A conversão tf→kN recebe o fator do caso explicitamente (D-17, 9,80665); nunca um fator escondido.
"""
from __future__ import annotations

import math
import numbers
import re
from dataclasses import dataclass

NUMERO = r"[-+]?\d+(?:[.,]\d+)?"


@dataclass(frozen=True)
class ValorLido:
    """Número como a listagem imprime: valor na unidade da listagem e casas decimais impressas."""
    valor: float
    casas: int

    @classmethod
    def de_texto(cls, texto: str) -> "ValorLido":
        texto = texto.strip()
        if not re.fullmatch(NUMERO, texto):
            raise ValueError(f"número inválido na listagem: {texto!r}")
        decimais = re.split(r"[.,]", texto)
        return cls(float(texto.replace(",", ".")), len(decimais[1]) if len(decimais) > 1 else 0)

    @property
    def meia_unidade(self) -> float:
        """Arredondamento da fonte (TOLERANCIAS 1): meia unidade da última casa impressa."""
        return 0.5 * 10.0 ** (-self.casas)


def texto_de_bytes(conteudo: bytes | str) -> str:
    """UTF-8 (com ou sem BOM) ou, se não for, ISO-8859-1 (o padrão do TQS); CRLF, CR ou LF viram LF."""
    if isinstance(conteudo, str):
        texto = conteudo
    else:
        try:
            texto = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = conteudo.decode("latin-1")
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def normalizar_nome(nome: str) -> str:
    """Nomes de elemento comparados sem espaços e em maiúsculas: "p 10" = "P10" (D48 do CalcPunc)."""
    return re.sub(r"\s+", "", str(nome or "")).upper()


# 1 tf = 1000 kg × g. Faixa plausível de g na superfície da Terra (≈ 9,78 no equador a ≈ 9,83 nos polos), com
# folga; o valor do caso vem do manifesto (D-17: 9,80665). Fora dela é erro de digitação ou de unidade.
FATOR_TF_KN_FAIXA = (9.7, 9.9)


def validar_fator(fator_tf_kn: float) -> float:
    """O fator tf→kN do caso vem do manifesto (D-17). Aceita só número real finito dentro da faixa plausível."""
    if (not isinstance(fator_tf_kn, numbers.Real) or isinstance(fator_tf_kn, bool)
            or not math.isfinite(fator_tf_kn)
            or not FATOR_TF_KN_FAIXA[0] <= float(fator_tf_kn) <= FATOR_TF_KN_FAIXA[1]):
        raise ValueError("fator tf→kN do caso inválido (esperado o do manifesto, D-17: 9,80665)")
    return float(fator_tf_kn)


_CABECALHO_PAGINA = re.compile(r"^\s*(TQS\b|CAD/TQS|Cliente|Endere|Edif|Obra|Folha|P[áa]gina|Data\b)", re.IGNORECASE)


def linha_de_cabecalho(linha: str) -> bool:
    """Linha de cabeçalho de página do TQS (cliente, edifício, folha): nunca vira título nem dado."""
    return bool(_CABECALHO_PAGINA.match(linha))
