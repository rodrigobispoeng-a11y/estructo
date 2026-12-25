## 25/12/2026 — MET.12b: solda da mesa comprimida como no CYPE Connect

- `ligacao_mef.py`: cada borda soldada é um tirante só, e a força divide-se entre os cordões presentes em cada ponto (D-3053). A solda que governa a chapa de topo de
  calibração passa de 81,7 % para 96,2 % (93,1 % com malha de 20 mm), contra 92,2 % do CYPE Connect. Sai a rigidez transversal sem fonte.
- Comprimento de conferência da solda: h/5 da viga, entre 50 e 60 mm, em vez de 50 mm.
- Segundo caso, viga girada 7,9° na planta, como teste: parafusos de cima a 3 %, cortes a 0,7 kN, solda da alma a 7 %; a mesa comprimida por fora sai mais carregada que lá.
- `nao_linear.py`: a análise com malha de 20 mm parava sem carga nenhuma, porque o contato pedia 17 iterações e o limite era 16. Quem já está perto do equilíbrio agora segue
  até 40.
- Calculadora: sai o aviso «acima de 85 %, aumente a perna», que existia por causa dessa diferença, e entra o das hipóteses da solda (D-3053), que vai também no memorial. O momento da chapa em
  torno do cordão não é conferido, como na referência e contra a segurança. As ligações já calculadas mudam de aproveitamento nas soldas.
- Revisor: reprovado na 1ª rodada (binário não conferido sem aviso, textos e tabela); corrigido.
- Pendências: MET.12c (protensão, atrito e rasgamento em bloco) e o aceite das tolerâncias.
