## 25/12/2026 — MET.21a: verificação dos perfis de aço no processamento global

- O processamento verifica pilares, vigas e barras em perfil de aço pela NBR 8800:2024 e, nos dobrados, pela NBR 14762:2010 (D-3075).
- Relatório «Perfis de aço», do pior ao melhor, com a conta de cada peça; o que não atende vai para a Central e para as Ocorrências.
- Critérios novos em Elementos › Metálicas: aço de cada família, γ, travamento lateral e flechas. O aviso ACO-01 saiu.
- Testes com esforços e combinações à mão: `tests/test_verificacao_metalica_met21.py`. Falta comparar um pórtico com outro programa (MET.6).

Correção de 25/12: em edifício com laje, a transferência da grelha deixa momento concentrado no vão da viga, e a verificação dos perfis parava com
«S4-FLECHA-MOMENTO». A flecha agora leva esse momento (derivada da linha de influência da barra biengastada), conferida com o balanço da mão.
