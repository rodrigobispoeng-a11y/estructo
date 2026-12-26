## 26/12/2026 — AS.10e: a travessa da escada marinheiro alcança o pilar alto

- No I com a alma de frente, a travessa passa das duas mesas do pilar, mesmo com mais de 60 cm de altura. Antes ela acabava no vazio e a solda saía em aviso.
- No modelo de cálculo ela se prende no meio das mesas, e não mais a 50 mm do eixo. Vale também no pilar baixo, em que o modelo 3D não muda.
- Com a escada fora do eixo do pilar, os parafusos da travessa ficam no meio das meias mesas dele, e a solda e a mesa se conferem com a força fora do centro (D-3812).
- Escada já lançada em pilar alto, ou fora do eixo com parafusos: aplicar a macro de novo; a Central avisa.
- Capturas: `tools/bench/capturar_as10e.py`.
- 1ª revisão independente: reprovada, e corrigido o que ela achou. Com a escada na ponta de uma mesa a macro parafusava entre as mesas; o toco entre a mesa e o braço dava torção
  falsa na travessa; parafusos deixados no lugar antigo passavam sem aviso.
- 2ª revisão independente: reprovada, e corrigido o que ela achou. Com braço largo, os dois apoios da travessa caíam no mesmo ponto e a conta parava.
- 3ª revisão independente: aprovada. Fica a tensão falsa na travessa, a favor da segurança, com braço de 200 mm quase em cima do apoio.
