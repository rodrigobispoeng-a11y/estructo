## 24/12/2026 — Revisão linha a linha do código (2): código sem uso

Funções, métodos e constantes cujo nome não aparece em nenhum outro lugar do programa, dos testes nem das ferramentas foram apagados: cerca
de 170 definições e 1.300 linhas, a maior parte restos das telas dos aplicativos de origem (cortinas, FundaCalc, SapataCalc e VigaCalc).

- Uma cópia solta do leitor de empuxo dentro de `tqs/ldf.py` e duas linhas que não faziam nada também saíram.
- Ficaram os métodos chamados pelo Qt, pelo ezdxf e pelo reportlab, as constantes que registram o formato de arquivos do TQS e os arquivos com
  PR aberto.
- Cerca de 150 nomes usados só por testes ou ferramentas continuam.
- Nenhum resultado, desenho ou tela muda.
