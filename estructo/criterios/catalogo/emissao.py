"""Critérios do catálogo: Emissão do memorial.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio

# P.9e: critérios de emissão do memorial (pela regra do P.8). Hipótese provisória até o modelo do Eng. Rodrigo (D-267):
# o formato fica isolado em `desenho/memorial_pdf.py`; estes valores só escolhem o que entra.
SECOES_MEMORIAL = ("Objeto e escopo", "Dados de entrada", "Armadura e detalhamento", "Avisos do detalhamento",
                   "Hipóteses e pendências")

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    # níveis de informação (pedido do Eng. Rodrigo, 28/11/2026): Básico (o antigo Resumido), Intermediário (padrão)
    # e Completo (o antigo Detalhado); `desenho.memorial_pdf.nivel_valido` lê os nomes antigos
    DefinicaoCriterio("memorial_nivel", "Memorial: nível de informação", "Emissão do memorial", "Intermediário",
                      0.0, 0.0, "adimensional", "critério de emissão (P.9e; níveis do Eng. Rodrigo, 28/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha", opcoes=("Básico", "Intermediário", "Completo")),
    DefinicaoCriterio("memorial_agrupamento", "Memorial: agrupamento dos elementos", "Emissão do memorial",
                      "Por tipo de elemento", 0.0, 0.0, "adimensional",
                      "critério de emissão (P.9e; hipótese provisória, D-267)", ("escritório", "edifício"), (),
                      tipo="escolha", opcoes=("Por tipo de elemento", "Por pavimento")),
    DefinicaoCriterio("memorial_secoes", "Memorial detalhado: seções de cada elemento", "Emissão do memorial",
                      SECOES_MEMORIAL, 0.0, 0.0, "adimensional",
                      "critério de emissão (P.9e; hipótese provisória, D-267)", ("escritório", "edifício"), (),
                      tipo="lista", opcoes=SECOES_MEMORIAL),
    DefinicaoCriterio("memorial_formato", "Memorial: formato do arquivo", "Emissão do memorial", "PDF",
                      0.0, 0.0, "adimensional",
                      "critério de emissão (P.9e; exportação só em DXF e PDF, decisão de 14/11/2026)",
                      ("escritório", "edifício"), (), tipo="escolha", opcoes=("PDF",)),
    # M.2 (28/11/2026): textos próprios do escritório na parte descritiva do memorial, na ordem da referência do Eng.
    # Rodrigo (privado/REF-MEMORIAL). Vazio = a seção não entra; a introdução vazia é gerada do modelo
    DefinicaoCriterio("memorial_texto_introducao", "Memorial: texto de introdução e objetivo (vazio = gerado do modelo)",
                      "Emissão do memorial", "", 0.0, 0.0, "adimensional",
                      "texto do escritório (M.2, 28/11/2026)", ("escritório", "edifício"), (), tipo="texto"),
    DefinicaoCriterio("memorial_texto_execucao",
                      "Memorial: texto de estrutura de concreto e processo executivo (vazio = sem a seção)",
                      "Emissão do memorial", "", 0.0, 0.0, "adimensional",
                      "texto do escritório (M.2, 28/11/2026)", ("escritório", "edifício"), (), tipo="texto"),
    DefinicaoCriterio("memorial_texto_controle", "Memorial: texto de controle de qualidade (vazio = sem a seção)",
                      "Emissão do memorial", "", 0.0, 0.0, "adimensional",
                      "texto do escritório (M.2, 28/11/2026)", ("escritório", "edifício"), (), tipo="texto"),
    # Custo estimado do Resumo estrutural e da comparação de edifícios (pedido do Eng. Rodrigo, 28/11/2026). Valores
    # de partida, HIPÓTESE a trocar pela cotação do escritório (R$, material e mão de obra): concreto usinado e lançado,
    # fôrma de madeira montada e aço CA-50 cortado, dobrado e colocado.
    DefinicaoCriterio("custo_concreto", "Custo estimado: concreto (R$/m³)", "Custo estimado", 650.0, 0.0, 100000.0,
                      "adimensional", "preço de referência (hipótese; ajustar pela cotação)", ("escritório", "edifício"),
                      ()),
    DefinicaoCriterio("custo_forma", "Custo estimado: fôrma (R$/m²)", "Custo estimado", 120.0, 0.0, 100000.0,
                      "adimensional", "preço de referência (hipótese; ajustar pela cotação)", ("escritório", "edifício"),
                      ()),
    DefinicaoCriterio("custo_aco", "Custo estimado: aço (R$/kg)", "Custo estimado", 11.0, 0.0, 100000.0,
                      "adimensional", "preço de referência (hipótese; ajustar pela cotação)", ("escritório", "edifício"),
                      ()),
    # R.6 (29/11/2026): protensão como nos «Preços cadastrados» do resumo de materiais do TQS: aço de protensão por kg
    # (cordoalha engraxada CP190 RB, peso + 4 %) e ancoragens por unidade. Valores de partida, HIPÓTESE (a cotar).
    DefinicaoCriterio("custo_cordoalha", "Custo estimado: aço de protensão, cordoalha (R$/kg)", "Custo estimado",
                      15.0, 0.0, 100000.0, "adimensional", "preço de referência (hipótese; ajustar pela cotação)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("custo_ancoragem_ativa", "Custo estimado: ancoragem de protensão ativa (R$/unidade)",
                      "Custo estimado", 150.0, 0.0, 100000.0, "adimensional",
                      "preço de referência (hipótese; ajustar pela cotação)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("custo_ancoragem_passiva", "Custo estimado: ancoragem de protensão passiva (R$/unidade)",
                      "Custo estimado", 90.0, 0.0, 100000.0, "adimensional",
                      "preço de referência (hipótese; ajustar pela cotação)", ("escritório", "edifício"), ()),
    # R.8 (22/12/2026): a «Forma de nervura» dos preços cadastrados do TQS, que sai zerada até o escritório cotar
    DefinicaoCriterio("custo_forma_nervura", "Custo estimado: fôrma ou enchimento de nervura (R$/unidade; 0 = sem preço)",
                      "Custo estimado", 0.0, 0.0, 100000.0, "adimensional",
                      "sem preço de partida, como nos preços cadastrados do TQS", ("escritório", "edifício"), ()),
    # R.6c (05/12/2026): carbono incorporado (A1–A3, do berço ao portão) no resumo de materiais, como o «Carbono
    # incorporado na estrutura» do RESDES do TQS. Fatores de partida, HIPÓTESE (D-1130) até o escritório adotar uma
    # base brasileira (Sidac ou DAP do fornecedor): ICE v3.0 (Univ. de Bath/Circular Ecology, 2019), pela Tabela 2 de
    # Orr, Gibbons e Arnold, «A brief guide to calculating embodied carbon», The Structural Engineer, jul/2020, p. 24.
    # Concreto: C32/40 com 25 % de escória = 0,120 kgCO2e/kg e C40/50 com 25 % de escória = 0,138 kgCO2e/kg, vezes a
    # massa específica do concreto simples, 2400 kg/m³ (NBR 6118, 8.2.2): 288 e 331 kgCO2e/m³. Aço: média mundial do
    # worldsteel (ICE v3.0) = 1,99 kgCO2e/kg, também para as cordoalhas (hipótese: sem fator próprio na fonte).
    DefinicaoCriterio("carbono_concreto_ate_c32", "Carbono incorporado: concreto até C32 (kgCO2e/m³)",
                      "Carbono incorporado", 288.0, 0.0, 5000.0, "adimensional",
                      "ICE v3.0, C32/40 25 % escória, 0,120 kgCO2e/kg × 2400 kg/m³ (hipótese, D-1130)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("carbono_concreto_acima_c32", "Carbono incorporado: concreto acima de C32 (kgCO2e/m³)",
                      "Carbono incorporado", 331.2, 0.0, 5000.0, "adimensional",
                      "ICE v3.0, C40/50 25 % escória, 0,138 kgCO2e/kg × 2400 kg/m³ (hipótese, D-1130)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("carbono_aco", "Carbono incorporado: aço das armaduras passivas (kgCO2e/kg)", "Carbono incorporado",
                      1.99, 0.0, 100.0, "adimensional",
                      "ICE v3.0, média mundial worldsteel 2018 (hipótese, D-1130)", ("escritório", "edifício"), ()),
    DefinicaoCriterio("carbono_cordoalha", "Carbono incorporado: cordoalha de protensão (kgCO2e/kg)",
                      "Carbono incorporado", 1.99, 0.0, 100.0, "adimensional",
                      "igual ao aço, ICE v3.0 (hipótese, D-1130)", ("escritório", "edifício"), ()),
    # FR.9b (procedimento França 9503, D-1244): painel «Avaliação prévia» dos Relatórios (só leitura, não invalida nada)
    DefinicaoCriterio("avaliacao_taxa_preliminar", "Avaliação prévia: taxa de aço do quantitativo preliminar "
                      "(0 = sem comparação)", "Avaliação prévia", 0.0, 0.0, 1000.0, "adimensional",
                      "procedimento França 9503 e checklist 9999 (taxa coerente com o quantitativo preliminar; D-1244)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("avaliacao_taxa_base", "Avaliação prévia: base da taxa preliminar", "Avaliação prévia",
                      "kg/m³ de concreto", 0.0, 0.0, "adimensional", "procedimento França 9503 (D-1244)",
                      ("escritório", "edifício"), (), tipo="escolha", opcoes=("kg/m³ de concreto", "kg/m² de área")),
    DefinicaoCriterio("avaliacao_taxa_tolerancia", "Avaliação prévia: desvio aceito da taxa (%)", "Avaliação prévia",
                      15.0, 0.0, 100.0, "adimensional", "hipótese do engenheiro, ±15 % (D-1244)",
                      ("escritório", "edifício"), ()),
    DefinicaoCriterio("avaliacao_semelhanca_minima", "Avaliação prévia: semelhança mínima dos pavimentos semelhantes "
                      "(%)", "Avaliação prévia", 90.0, 50.0, 100.0, "adimensional",
                      "hipótese do engenheiro, 90 % das peças iguais (índice de Jaccard; D-1244)",
                      ("escritório", "edifício"), ()),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    **{c: ("Emissão",) for c in ("memorial_nivel", "memorial_agrupamento", "memorial_secoes",
                                 "memorial_formato", "memorial_texto_introducao", "memorial_texto_execucao",
                                 "memorial_texto_controle")},                # P.9e e M.2
}
