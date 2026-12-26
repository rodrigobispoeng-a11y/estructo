## 27/11/2026 — Q.7c: grelha e placa × sólido no bloco flexível; casos novos para outros programas

## O que mudou
- `comparacao.quadro_flexivel`: as reações da grelha (R3) e da placa (R4) sobre molas, com a convergência de malha do
  Q.3f, contra as do sólido (R5); a maior diferença em % da maior reação do sólido. Só compara: o projeto continua
  pelo sólido.
- Visualizador do sólido: aba «Grelha e placa» com o botão «Comparar com grelha e placa».
- Validação: casos VF-09 (3 pilares em linha, 8 estacas, 0,70 m) e VF-10 (4 pilares, 12 estacas, vento). Os arquivos
  para outros programas trazem R3 e R4 em todos os casos com mola. Diferenças de 0,2 % a 1,5 % do sólido.
- Testes (`test_blocos_flexivel_modelos.py`): limite rígido à mão (Nokkentved) nos três modelos a 0,5 %; equilíbrio de
  força e de momento à mão nos três; a aba da janela.
- D-650 a) e b) decididas pelo Eng. Rodrigo: As,mín de cima só com |Md| ≥ Md,mín; ancoragem pelo sólido e pela treliça
  com a barra da malha, vale a mais exigente (BLO-19). Croquis do ∩ e do U com dois vãos entre si.

## Pendências
- Ok visual do Eng. Rodrigo no #635; depois, a suíte completa, a label `pronto` e a mescla.
