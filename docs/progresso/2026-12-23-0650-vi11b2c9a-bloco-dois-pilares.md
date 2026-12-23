## 23/12/2026 — VI.11b2c9a (bloco com dois pilares e seção que não equilibra)

- Achado ao rodar a OBRA-4: o passo dos blocos parava inteiro com «cannot access local variable 'erro'» e o edifício ficava sem bloco
  calculado. No bloco com dois ou mais pilares, a recusa da seção armada de um pilar (D-2070) apagava o vetor do momento da
  mudança de cota, usado no pilar seguinte (`fundacoes/blocos/bielas.py`).
- Correção: outro nome para a recusa. O pilar recusado segue com a tensão linear provisória e o aviso, como já era com um pilar só.
- Teste: bloco de quatro estacas com dois pilares, conferido pela estática; falhava antes. Não rodei a suíte completa.
