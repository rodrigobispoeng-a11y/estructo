## 28/11/2026 — P.6d9: memória de punção para o memorial de cálculo

- O que mudou: `estructo/puncao/memoria_puncao.py` escreve a punção de um pilar no formato `estructo.memoria` (dados,
  esforços por combinação, contornos C e C′ com as contas, armadura com τRd3 e C″, colapso «a conferir» como
  pendência); `memorias_do_pavimento` para o memorial chamar. Só a API de `memoria` da main (compatível com o #720).
- Testes: 2 novos (τSd em C do P5 refeito à mão, u = 140 cm; ida e volta pelo dicionário; uma memória por pilar).
- Pendência: ligar em `aplicacoes.memorias` (grupo «lajes» ou «punção») depois que o #720 mesclar.
