## 27/11/2026 — VI.3a: vigas com fonte A (IBRACON v. 1: flexão, cortante, torção)

Thread «Validar pilares L, U e vazados (VI.2c)», fila seguinte ao VI.2c (#655). Ramo feito sobre o VI.2c (a
infraestrutura da validação ainda não está na main). Não muda desenho nem cálculo: só testes e documentação.

O que mudou:
- `tests/test_vi3_vigas_ibracon.py` (18 testes), contra o IBRACON/ABECE, *Estruturas de concreto armado*, v. 1 (2022):
  - B07 flexão: ex. 1 (domínios 2 e 3, x23 e x34, x do domínio 4), ex. 2 (C70: εcu, αc, λ, ηc, momento com
    x = 0,35d, MRd), ex. 3 (armadura dupla), ex. 4 (MRd com e sem A′s), ex. 5 (seção T no vão e no apoio, carga máxima);
  - B08 cortante: ex. 1 (modelo I), ex. 2 (modelo II, θ = 30°), ex. 3 (mínima, capacidade com estribos dados), ex. 4
    (C25);
  - B09 torção: ex. 1 (armaduras dadas → θ e TRd, TRd2 com sen 2θ), ex. 2 (dimensionamento), ex. 3 (torção, cortante,
    interação e flexão).
- Fichas 17.2.2 (vigas), 17.4.2 e 17.5.1 (novas) em `docs/validacao/matriz-normativa/NBR-6118.md`.
- D-664 (decidida: «aceito» do Eng. Rodrigo, 27/11 16h48): sete divergências do livro, nenhuma no motor.

Achados: o motor reproduz os 3 capítulos. O livro tem arredondamentos (0,175 no C70; 15,3 truncado), uma soma errada
(15,3 em vez de 16,2 cm² no apoio B), valores copiados de um exemplo para outro (B09 ex. 3) e omite o sen 2θ no TRd2 do
B09 ex. 1 (o motor segue a norma).

Testes (só os do item): `tests/test_vi3_vigas_ibracon.py` (18 passam).

Pendências (fila): VI.3b (sapatas e lajes com o IBRACON); VI.2d (IBRACON para L e U; CT-D6); VI.4.
