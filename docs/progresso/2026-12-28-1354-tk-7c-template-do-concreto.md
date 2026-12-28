## 28/12/2026 — TK.7c: template de desenho do concreto no Tekla

- `tools/template_tekla.py --parte concreto` gera os arquivos para viga, pilar, fôrmas e fundação, com a tabela de ferros, as penas, as layers do DWG, a barra
  rebatida, a distribuição dos estribos e o passo a passo.
- Com o ok do Eng. Rodrigo, uma rodada no Tekla 2025, no modelo de teste, com uma viga e um pilar armados provisórios. O modelo foi fechado sem salvar e a pasta dele
  voltou ao que era.
- Corrigido pela folha impressa: nome e comprimento vazios na chamada, título vazio, grupos iguais lidos como 22 barras, nível em cm, resumo repetido por posição,
  comprimento do estribo rebatido (133 em vez de 129) e chamada em cima da medida do trecho.
- A regra da soma em `template_listas.py` vale também para as listas da metálica: o campo somado não ordena mais as linhas.
- Testes: `tests/test_tekla_template_concreto_tk7c.py`. Resultado ponto a ponto: `docs/duvidas/D-4480.md`; o que o Tekla faz: `docs/inventario/TEKLA-TEMPLATE.md`.
- Pendência: TK.7d (fôrmas, fundação, distribuição dos estribos e DWG, sem teste na folha).
- Revisão independente: reprovada por dois textos do passo a passo (vizinhos do pilar e o que ficou sem teste e muda a quantidade de aço); corrigidos e aprovados na segunda.
