"""Punção em lajes lisas (P.6d, frente de punção, 22/11/2026). Sem Qt.

Ordem do Eng. Rodrigo (22/11/2026): «utilize o punçãoCalc e detalhamentos que ele já gera». O motor do CalcPunc
(`puncao.calcpunc`: parâmetros, contornos, cálculo NBR 6118 19.5, detalhamento em planta, DXF do app) veio sem a
interface, com os testes de oráculo dele em tests/calcpunc; o Estructo só traduz o modelo (`puncao.do_modelo`) e
monta o documento do editor (`aplicacoes.puncao_desenho`).
"""
