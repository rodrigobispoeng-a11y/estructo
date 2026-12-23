"""Critérios do catálogo: Gerais: coeficientes de ponderação, serviço e cargas.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _DIM, _GLOBAL, _GRELHA, _TODOS

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("gama_c", "γc (concreto, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM),
    DefinicaoCriterio("gama_s", "γs (aço, combinações normais)", "Coeficientes de ponderação",
                      1.15, 1.0, 1.5, "adimensional", "12.4.1, tabela 12.1", _TODOS, _DIM),
    DefinicaoCriterio("gama_f", "γf (ações, combinações normais)", "Coeficientes de ponderação",
                      1.4, 1.0, 2.0, "adimensional", "11.7.1, tabela 11.1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    # S.4a (G06): γ das permanentes favoráveis e ψ da ação variável de edifício (regra de 13/11/2026: tudo nos critérios)
    DefinicaoCriterio("gama_g_favoravel", "γg (permanentes favoráveis)", "Coeficientes de ponderação",
                      1.0, 0.8, 1.4, "adimensional", "11.7.1, tabela 11.1; NBR 8681, tabela 1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("psi0_variavel", "ψ0 (carga variável de edifício)", "Coeficientes de ponderação",
                      0.5, 0.0, 1.0, "adimensional", "11.7.1, tabela 11.2", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("psi1_variavel", "ψ1 (carga variável de edifício)", "Coeficientes de ponderação",
                      0.4, 0.0, 1.0, "adimensional", "11.7.1, tabela 11.2", ("escritório", "edifício"),
                      ("combinações de ações",) + _GRELHA),
    DefinicaoCriterio("psi2_variavel", "ψ2 (carga variável de edifício)", "Coeficientes de ponderação",
                      0.3, 0.0, 1.0, "adimensional", "11.7.1, tabela 11.2", ("escritório", "edifício"),
                      ("combinações de ações",) + _GRELHA),
    # D-471: combinação última excepcional (impacto em pilar, D-465)
    DefinicaoCriterio("gama_g_excepcional", "γg (permanentes, combinação excepcional)", "Coeficientes de ponderação",
                      1.2, 1.0, 1.4, "adimensional", "11.7.1, tabela 11.1; NBR 8681, 5.1.3.3", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("gama_q_excepcional", "γq (variáveis, combinação excepcional)", "Coeficientes de ponderação",
                      1.0, 1.0, 1.4, "adimensional", "11.7.1, tabela 11.1", ("escritório", "edifício"),
                      ("combinações de ações",) + _GLOBAL + _DIM),
    DefinicaoCriterio("psi_excepcional", "ψ das variáveis na combinação excepcional", "Coeficientes de ponderação",
                      "ψ0", 0.0, 0.0, "adimensional", "NBR 8681, 5.1.3.3 (ψ0 conservador; ψ2 se a ação é muito curta)",
                      ("escritório", "edifício"), ("combinações de ações",) + _GLOBAL + _DIM, tipo="escolha",
                      opcoes=("ψ0", "ψ2")),
    DefinicaoCriterio("flecha_denominador", "Flecha limite: vão / n (aceitabilidade visual)", "Serviço",
                      250.0, 100.0, 1000.0, "adimensional", "13.3, tabela 13.3", _TODOS,
                      ("verificação de flechas",)),
    # L.6d (D-822): idade da carga de longa duração na flecha diferida (17.3.2.1.2); 0 = sem a idade (Δξ = 2)
    DefinicaoCriterio("flecha_idade_t0", "Flecha diferida: idade t0 da carga de longa duração (meses; 0 = Δξ = 2)",
                      "Serviço", 0.0, 0.0, 69.0, "adimensional", "17.3.2.1.2, tabela 17.1; D-822", _TODOS,
                      ("verificação de flechas",)),
    # L.6h (D-824): método da flecha diferida e umidade do ambiente para φ (Tabela 8.2)
    # AT.2 (D-2241, regra da D-2240): padrão = o do TQS (GRELHANL ILENTA = 1, «majoração pelos coeficientes α»): a
    # flecha imediata de cada parcela, na ordem peso próprio → demais permanentes → variáveis, vezes (1 + α) da parcela
    DefinicaoCriterio("flecha_diferida_metodo", "Flecha diferida: método", "Serviço",
                      "αf por parcela de carga (como o TQS)", 0.0, 0.0, "adimensional",
                      "17.3.2.1.2 (αf); fluência na grelha pelo módulo efetivo, φ da Tabela 8.2 (D-823, D-824); "
                      "αf por parcela como a grelha não linear do TQS, padrão desde a D-2241", _TODOS,
                      ("verificação de flechas",), tipo="escolha",
                      opcoes=("αf (17.3.2.1.2)", "Fluência na grelha (módulo efetivo)",
                              "αf por parcela de carga (como o TQS)")),
    DefinicaoCriterio("flecha_alfa_peso_proprio", "Flecha diferida por parcela: α da permanente imediata (primeiros incrementos)",
                      "Serviço", 1.5, 0.0, 4.0, "adimensional",
                      "17.3.2.1.2; TQS GRELHANL ALFAF1 (padrão 1,5); D-2241, D-2605", _TODOS, ("verificação de flechas",)),
    DefinicaoCriterio("flecha_alfa_permanentes", "Flecha diferida por parcela: α das demais permanentes (incrementos seguintes)",
                      "Serviço", 1.3, 0.0, 4.0, "adimensional",
                      "17.3.2.1.2; TQS GRELHANL ALFAF2 (padrão 1,3); D-2241, D-2605", _TODOS, ("verificação de flechas",)),
    DefinicaoCriterio("fluencia_umidade", "Fluência: umidade relativa do ambiente (%)", "Serviço",
                      70.0, 40.0, 90.0, "adimensional", "8.2.11, Tabela 8.2; D-824 (70 %: abaixo dos 75 % usuais, φ maior)",
                      _TODOS, ("verificação de flechas",)),
    # L.6l (D-828): um φ para a grelha do pavimento (a peça mais fina, D-826) ou um por elemento (2Ac/u de cada peça)
    DefinicaoCriterio("fluencia_escopo", "Fluência na grelha: coeficiente φ", "Serviço",
                      "Um φ por pavimento (peça mais fina)", 0.0, 0.0, "adimensional",
                      "8.2.11, Tabela 8.2 (2Ac/u de cada peça); D-826, D-828", _TODOS, ("verificação de flechas",),
                      tipo="escolha", opcoes=("Um φ por pavimento (peça mais fina)", "Um φ por elemento")),
    DefinicaoCriterio("peso_especifico_concreto_armado", "Peso específico do concreto armado (peso próprio)",
                      "Cargas", 25.0, 20.0, 30.0, "peso_especifico", "NBR 6120:2019, tabela 1 (K.4a)",
                      ("escritório", "edifício"), ("análise global (esforços)", "dimensionamento de lajes",
                                                   "dimensionamento de vigas", "dimensionamento de pilares",
                                                   "dimensionamento de sapatas")),
    # D-378 (rodada R1 da ponte TQS × Estructo, 29/11/2026): área das cargas distribuídas da laje, como o TQS
    DefinicaoCriterio("cargas_area_laje", "Cargas distribuídas da laje: área em que se aplicam", "Cargas",
                      "Entre as faces das vigas e pilares (TQS)", 0.0, 0.0, "adimensional",
                      "TQS: AREA da laje no LDF, entre as faces (D-378, D-373 «manter como o TQS»)",
                      ("escritório", "edifício"), ("análise global (esforços)", "dimensionamento de lajes",
                                                   "dimensionamento de vigas", "dimensionamento de pilares",
                                                   "dimensionamento de sapatas"),
                      tipo="escolha", opcoes=("Entre as faces das vigas e pilares (TQS)",
                                              "Contorno da laje (eixos das vigas)")),
    # VI.10d9f (D-1676, OBRA-4): o TQS aplica as cargas lançadas do lance de escada (e o peso próprio da laje) na
    # área inclinada (GREFOR.LST: carga lançada = q × área / cos α, 1,10 a 1,29 vezes a projeção)
    DefinicaoCriterio("cargas_area_escada", "Cargas lançadas no lance de escada: área em que se aplicam", "Cargas",
                      "Área inclinada do lance (TQS)", 0.0, 0.0, "adimensional",
                      "TQS: GREFOR.LST, carga lançada no lance = q × área inclinada (D-1676; a favor da segurança)",
                      ("escritório", "edifício"), ("análise global (esforços)", "dimensionamento de lajes",
                                                   "dimensionamento de vigas", "dimensionamento de pilares",
                                                   "dimensionamento de sapatas"),
                      tipo="escolha", opcoes=("Área inclinada do lance (TQS)", "Projeção horizontal")),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "gama_c": ("Gerais", "Vigas", "Pilares", "Lajes", "Fundações"),
    "gama_s": ("Gerais", "Vigas", "Pilares", "Lajes", "Fundações"),
    "gama_f": ("Gerais", "Análise"),
    "gama_g_favoravel": ("Gerais", "Análise"),
    "psi0_variavel": ("Gerais", "Análise"),
    "psi1_variavel": ("Gerais", "Análise"),
    "psi2_variavel": ("Gerais", "Análise"),
    "gama_g_excepcional": ("Gerais", "Análise"),
    "gama_q_excepcional": ("Gerais", "Análise"),
    "psi_excepcional": ("Gerais", "Análise"),
    "flecha_denominador": ("Vigas", "Lajes"),
    "flecha_idade_t0": ("Vigas", "Lajes"),
    "flecha_diferida_metodo": ("Vigas", "Lajes"),
    "flecha_alfa_peso_proprio": ("Vigas", "Lajes"),
    "flecha_alfa_permanentes": ("Vigas", "Lajes"),
    "fluencia_umidade": ("Vigas", "Lajes"),
    "fluencia_escopo": ("Vigas", "Lajes"),
}
