## 23/12/2026 — P.12e4: Calculadora de molas de fundação

- `estructo/fundacoes/molas.py`: cinco molas (vertical, duas horizontais, dois giros) da sapata e do bloco rígido sobre 1 a 4
  estacas, a partir da sondagem, por dois modelos lado a lado. Sapata: Steinbrenner em camadas e Winkler com o kv do NSPT. Bloco:
  recalque de Aoki e Lopes com a influência entre as estacas e, ao lado, a ponta presa (E·A/L); horizontal pela estaca no meio de
  Winkler.
- Tela `calculadora_molas.py` no grupo «Fundações», com o perfil da sondagem e a planta vivos e o Memorial PDF.
- Hipóteses: D-2690 (horizontal da sapata) e D-2691 (grupo e acoplamento do bloco).
- Revisão independente: reprovou a 1ª versão. Corrigidos: horizontal na camada finita, sondagem repetida, negativa ou com lacuna,
  NSPT todo zero, rocha como indeslocável, avisos de sondagem curta, de base grande e do acoplamento.
- Testes: `test_molas_fundacao_p12e4.py` (conta à mão, Gazetas, Hetényi, Matlock e Reese) e `test_calculadora_molas_janela.py`.
- Próximo: P.12e6, as molas dos blocos no pórtico. Falta o ok visual do Eng. Rodrigo.
