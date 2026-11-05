"""Classe de consequência, avaliação técnica de projeto (ATP) e vida útil de projeto (C.9.5). Sem Qt.

Fonte: NBR 6118:2023 com a Emenda 1:2026 (perfil "NBR 6118:2026" do Estructo), itens 5.3
(5.3.3, 5.3.4, 5.3.5, 5.3.6), tabela 5.1 e 6.2.4. Esses dispositivos não existem na NBR 6118:2014
(docs/normas/delta-6118-2023-em1-2026.md). Os resumos abaixo são palavras próprias do Estructo,
não texto da norma; para a lista completa de casos, consultar a tabela 5.1.

Só dados de entrada e regras de validação: nada aqui altera cálculo.
"""
from __future__ import annotations

REFERENCIA_TABELA = "NBR 6118:2023/Em1:2026, tabela 5.1"

CC1, CC2, CC3 = "CC1", "CC2", "CC3"
CLASSES_CONSEQUENCIA = (CC1, CC2, CC3)

# 5.3.3: havendo dúvida sobre a classe, adota-se a CC3 (a mais exigente).
CLASSE_CONSEQUENCIA_PADRAO = CC3

# 5.3.5: a ATP só pode ser dispensada nas classes CC1 e CC2, por acordo entre projetista e
# contratante registrado na documentação do projeto. Na CC3 é sempre obrigatória.
CLASSES_ATP_DISPENSAVEL = (CC1, CC2)

# Resumo em palavras próprias dos casos típicos da tabela 5.1 (não exaustivo).
RESUMO_CASOS_TIPICOS = {
    CC1: ("Consequência baixa. Exemplos: casa unifamiliar com até dois pavimentos habitáveis; "
          "construção agrícola sem ocupação permanente de pessoas. "
          f"Referência: {REFERENCIA_TABELA}."),
    CC2: ("Consequência média. Exemplos: prédio residencial multifamiliar ou comercial com até "
          "cinco pavimentos habitáveis; contenção com altura de empuxo de até 2,5 m; reforma "
          f"de pequeno porte. Referência: {REFERENCIA_TABELA}."),
    CC3: ("Consequência alta. Exemplos: prédio residencial ou comercial com mais de cinco "
          "pavimentos habitáveis; edificação de uso coletivo ou de importância especial; "
          "subsolo; contenção com altura de empuxo acima de 2,5 m; estrutura protendida; "
          "balanço acima de 3 m. Na dúvida, adotar esta classe (5.3.3). "
          f"Referência: {REFERENCIA_TABELA}."),
}

# 5.3.4 b): profundidade da avaliação conforme a classe (resumo próprio).
ESCOPO_ATP = {
    CC1: "Revisão do memorial e dos documentos do projeto (5.3.4).",
    CC2: "Revisão do memorial e dos documentos do projeto (5.3.4).",
    CC3: "Modelos e análises próprios e independentes do avaliador (5.3.4).",
}

# 6.2.4: os procedimentos da norma pressupõem vida útil de projeto de 50 anos.
VIDA_UTIL_PROJETO_PADRAO_ANOS = 50


def atp_pode_ser_dispensada(classe: str) -> bool:
    """True só para CC1 e CC2 (5.3.5). Classe desconhecida: False (hipótese conservadora)."""
    return classe in CLASSES_ATP_DISPENSAVEL
